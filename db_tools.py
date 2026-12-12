"""Tool database NusaNet (PostgreSQL) untuk agent. HANYA-BACA.

Env (di .env laptop):
  DB_URL=postgresql://agent_ro:<sandi>@<host>:<port>/postgres    <- akun baca-saja, bukan admin
Uji mandiri:  python db_tools.py
"""
import os
import re
import socket
import time
from urllib.parse import urlparse

from dotenv import load_dotenv

load_dotenv()
SCHEMA = "nusanet"
MAKS_BARIS = int(os.getenv("DB_MAKS_BARIS", "50"))
TIMEOUT_MS = int(os.getenv("DB_TIMEOUT_MS", "10000"))
_SKEMA = None


def _konek(url=None):
    import psycopg2
    url = url or os.getenv("DB_URL")
    if not url:
        raise RuntimeError("DB_URL belum diisi di .env")
    return psycopg2.connect(url, connect_timeout=10,
                            options=f"-c search_path={SCHEMA} -c statement_timeout={TIMEOUT_MS}")


# ------------------------------------------------------------ penjaga SQL
DILARANG = re.compile(r"\b(insert|update|delete|drop|alter|create|grant|revoke|truncate|copy|call|do|"
                      r"execute|merge|vacuum|analyze|set|reset|listen|notify|lock|comment|refresh|"
                      r"pg_sleep|pg_read_file|pg_ls_dir|lo_import|lo_export|dblink)\b", re.I)


def periksa_sql(sql: str) -> str:
    """Kembalikan SQL bersih, atau lempar ValueError. Lapisan kedua; lapisan utama adalah akun baca-saja."""
    s = re.sub(r"--[^\n]*", " ", sql)
    s = re.sub(r"/\*.*?\*/", " ", s, flags=re.S).strip().rstrip(";").strip()
    if ";" in s:
        raise ValueError("hanya satu perintah yang diizinkan")
    if not re.match(r"^(select|with)\b", s, re.I):
        raise ValueError("hanya SELECT atau WITH yang diizinkan")
    m = DILARANG.search(re.sub(r"'[^']*'", "''", s))   # abaikan isi string literal
    if m:
        raise ValueError(f"kata '{m.group(0)}' tidak diizinkan")
    return s


def jalankan_sql(sql: str) -> str:
    """Jalankan SELECT, kembalikan hasil sebagai teks tabel (maks MAKS_BARIS baris)."""
    try:
        s = periksa_sql(sql)
    except ValueError as e:
        return f"[SQL ditolak: {e}]"
    con = None
    try:
        con = _konek()
        con.set_session(readonly=True, autocommit=True)
        cur = con.cursor()
        cur.execute(s)
        kolom = [d[0] for d in cur.description]
        baris = cur.fetchmany(MAKS_BARIS + 1)
        lebih = len(baris) > MAKS_BARIS
        baris = baris[:MAKS_BARIS]
        teks = " | ".join(kolom) + "\n" + "\n".join(" | ".join("" if v is None else str(v) for v in r) for r in baris)
        if not baris:
            teks += "\n(0 baris)"
        if lebih:
            teks += f"\n(dipotong: hanya {MAKS_BARIS} baris pertama)"
        return teks
    except Exception as e:
        return f"[SQL gagal: {type(e).__name__}: {str(e)[:300]}]"
    finally:
        if con:
            con.close()


def skema_ringkas() -> str:
    """Ringkasan tabel, kolom, dan komentar (di-cache). Dibaca agent untuk menulis SQL."""
    global _SKEMA
    if _SKEMA:
        return _SKEMA
    con = _konek()
    cur = con.cursor()
    cur.execute("""
        SELECT c.relname, c.relkind, obj_description(c.oid, 'pg_class'),
               a.attname, format_type(a.atttypid, a.atttypmod), col_description(c.oid, a.attnum)
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
        WHERE n.nspname = %s AND c.relkind IN ('r', 'v')
        ORDER BY c.relkind, c.relname, a.attnum""", (SCHEMA,))
    out, tabel = [], None
    for rel, kind, ket, kol, tipe, kolket in cur.fetchall():
        if rel != tabel:
            tabel = rel
            out.append(f"\n{'VIEW' if kind == 'v' else 'TABEL'} {rel}" + (f" -- {ket}" if ket else ""))
        out.append(f"  {kol} {tipe}" + (f" -- {kolket}" if kolket else ""))
    cur.execute("""SELECT conrelid::regclass, pg_get_constraintdef(oid) FROM pg_constraint
                   WHERE contype = 'f' AND connamespace = %s::regnamespace""", (SCHEMA,))
    out.append("\nRELASI (foreign key):")
    out += [f"  {a}: {b}" for a, b in cur.fetchall()]
    con.close()
    _SKEMA = "\n".join(out).strip()
    return _SKEMA


# ---------------------------------------------------------- uji mandiri
CEK = {
    "jumlah baris": """SELECT 'pelanggan' t, COUNT(*) FROM pelanggan UNION ALL SELECT 'langganan', COUNT(*) FROM langganan
        UNION ALL SELECT 'tagihan', COUNT(*) FROM tagihan UNION ALL SELECT 'pembayaran', COUNT(*) FROM pembayaran
        UNION ALL SELECT 'tiket_gangguan', COUNT(*) FROM tiket_gangguan UNION ALL SELECT 'survei_kepuasan', COUNT(*) FROM survei_kepuasan
        UNION ALL SELECT 'insiden_jaringan', COUNT(*) FROM insiden_jaringan""",
    "status pelanggan (harapan 82/14/4)": "SELECT status, ROUND(100.0*COUNT(*)/SUM(COUNT(*)) OVER (),1) FROM pelanggan GROUP BY status",
    "pola 1: insiden Maret 2026": """SELECT id_insiden, waktu_mulai, waktu_selesai, penyebab, tingkat, jumlah_pelanggan_terdampak
        FROM insiden_jaringan WHERE waktu_mulai >= DATE '2026-03-01' AND waktu_mulai < DATE '2026-04-01'
        ORDER BY jumlah_pelanggan_terdampak DESC LIMIT 3""",
    "pola 2: pelanggan berhenti Apr-Jun 2026 (Surabaya harus menonjol)": """SELECT w.kota, COUNT(*) FROM pelanggan p JOIN wilayah w USING (id_wilayah)
        WHERE p.tanggal_berhenti BETWEEN DATE '2026-04-01' AND DATE '2026-06-30' GROUP BY w.kota ORDER BY 2 DESC LIMIT 5""",
    "pola 3: skor survei menurut durasi": """SELECT CASE WHEN t.waktu_selesai - t.waktu_dibuat > INTERVAL '24 hours' THEN '>24 jam'
        WHEN t.waktu_selesai - t.waktu_dibuat < INTERVAL '8 hours' THEN '<8 jam' ELSE '8-24 jam' END AS durasi, ROUND(AVG(s.skor),2)
        FROM survei_kepuasan s JOIN tiket_gangguan t USING (id_tiket) GROUP BY 1 ORDER BY 1""",
}


def uji():
    url = os.getenv("DB_URL")
    if not url:
        print("GAGAL: DB_URL belum ada di .env"); return
    u = urlparse(url)
    print(f"akun={u.username} host={u.hostname} port={u.port}")
    if u.username and "admin" in u.username:
        print("PERINGATAN: ini akun admin. Untuk agent pakai akun baca-saja (agent_ro).")
    t = time.time()
    try:
        socket.create_connection((u.hostname, u.port or 5432), timeout=8).close()
        print(f"[OK  {time.time()-t:.1f}s] 1. port terjangkau")
    except Exception as e:
        print(f"[GAGAL] 1. port tidak terjangkau: {type(e).__name__}: {e}\n   -> jaringan/VPN/firewall, bukan masalah kode"); return
    try:
        _konek().close(); print(f"[OK  {time.time()-t:.1f}s] 2. login berhasil")
    except Exception as e:
        print(f"[GAGAL] 2. login: {type(e).__name__}: {str(e)[:200]}"); return
    for judul, sql in CEK.items():
        print(f"\n== {judul}\n{jalankan_sql(sql)}")
    print("\n== tes penjaga (semua harus ditolak)")
    for bad in ("DROP TABLE pelanggan", "SELECT 1; DELETE FROM pelanggan", "UPDATE pelanggan SET nama='x'"):
        print(f"  {bad!r} -> {jalankan_sql(bad)[:60]}")
    print(f"\n[OK  {time.time()-t:.1f}s] skema ringkas: {len(skema_ringkas())} karakter")


if __name__ == "__main__":
    uji()