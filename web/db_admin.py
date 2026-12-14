"""Penampil database NusaNet (hanya-baca) untuk dashboard.
Koneksi dari env NUSANET_DSN, contoh: postgresql://agent_ro:KATA_SANDI@host:5432/nusanet  (pakai akun hanya-baca).

Tabel dan view dicari otomatis di semua skema non-sistem. Objek milik ekstensi (mis. view pg_stat_statements) tidak ditampilkan.
Batasi ke skema tertentu dengan NUSANET_SCHEMA (boleh beberapa, dipisah koma). Relasi yang tidak boleh dibaca akun ini tetap
muncul, bertanda tanpa izin. Nama tabel dan kolom tidak pernah disisipkan dari input: keduanya divalidasi terhadap katalog
lalu disusun dengan sql.Identifier. Nilai pencarian selalu parameter."""
import os
import threading
import time
from datetime import date, datetime
from decimal import Decimal

try:
    import psycopg
    from psycopg import sql
    _V3 = True
except ImportError:
    try:
        import psycopg2 as psycopg
        from psycopg2 import sql
        _V3 = False
    except ImportError:
        psycopg = sql = None
        _V3 = False

SKEMA = [s.strip() for s in os.getenv("NUSANET_SCHEMA", "").split(",") if s.strip()]
BATAS_MS = int(os.getenv("NUSANET_TIMEOUT_MS", "90000"))
MAKS_PER = 100
_cache: dict = {}
_kunci = threading.Lock()

_BUKAN_EKSTENSI = "NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.classid = 'pg_class'::regclass AND d.objid = c.oid AND d.deptype = 'e')"
_BUKAN_SISTEM = "left(n.nspname, 3) <> 'pg_' AND n.nspname <> 'information_schema'"


class DbGalat(Exception):
    """Galat yang boleh ditampilkan ke pengguna (konfigurasi, koneksi, izin). putus=True bila koneksinya sendiri yang rusak."""
    def __init__(self, pesan: str, putus: bool = False):
        super().__init__(pesan)
        self.putus = putus


class TidakAda(Exception):
    pass


def _baris1(e: Exception) -> str:
    teks = (str(e).strip().splitlines() or [""])[0]
    return teks[:160]


def _sambung():
    if psycopg is None:
        raise DbGalat("Driver PostgreSQL belum terpasang (pip install psycopg[binary]).")
    dsn = os.getenv("NUSANET_DSN")
    if not dsn:
        raise DbGalat("NUSANET_DSN belum diisi di .env (postgresql://pengguna:sandi@host:port/database).")
    opsi = f"-c statement_timeout={BATAS_MS} -c default_transaction_read_only=on"
    try:
        if _V3:
            return psycopg.connect(dsn, options=opsi, autocommit=True, connect_timeout=6)
        c = psycopg.connect(dsn, options=opsi, connect_timeout=6)
        c.autocommit = True
        return c
    except Exception as e:
        raise DbGalat(f"Database tidak dapat dihubungi ({type(e).__name__}): {_baris1(e)}") from None


# Pool kecil: membuka koneksi lewat jaringan kantor mahal, jadi koneksi dipakai ulang antarpermintaan.
_POOL: list = []
_POOL_KUNCI = threading.Lock()
MAKS_POOL = 3


def _ambil():
    """(koneksi, baru). Pakai koneksi menganggur dari pool bila masih hidup."""
    while True:
        with _POOL_KUNCI:
            conn = _POOL.pop() if _POOL else None
        if conn is None:
            return _sambung(), True
        if not getattr(conn, "closed", False):
            return conn, False


def _tutup(conn) -> None:
    try:
        conn.close()
    except Exception:
        pass


def _kembalikan(conn) -> None:
    if getattr(conn, "closed", False):
        return
    with _POOL_KUNCI:
        if len(_POOL) < MAKS_POOL:
            _POOL.append(conn)
            return
    _tutup(conn)


def _dengan(fn):
    """Jalankan fn(conn) pada koneksi dari pool. Bila koneksi yang dipakai ulang ternyata sudah putus, ulangi sekali dengan koneksi baru."""
    for percobaan in (0, 1):
        conn, baru = _ambil()
        try:
            hasil = fn(conn)
        except DbGalat as e:
            if e.putus:
                _tutup(conn)
            else:
                _kembalikan(conn)
            if baru or percobaan == 1 or not e.putus:
                raise
            continue
        except BaseException:
            _tutup(conn)
            raise
        _kembalikan(conn)
        return hasil


def _jalankan(conn, q, params=None) -> list:
    try:
        with conn.cursor() as cur:
            cur.execute(q, params)
            return cur.fetchall()
    except Exception as e:
        rusak = isinstance(e, (psycopg.OperationalError, psycopg.InterfaceError)) and bool(getattr(conn, "broken", False) or getattr(conn, "closed", False))
        raise DbGalat(f"Query ke database gagal ({type(e).__name__}): {_baris1(e)}", putus=rusak) from None


def escape_like(teks: str) -> str:
    return teks.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def nilai(v):
    """Nilai sel -> tipe JSON. Angka desimal dikirim sebagai teks agar presisinya tidak berubah."""
    if v is None or isinstance(v, (int, float, str)) and not isinstance(v, bool):
        return v
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, Decimal):
        return str(v.to_integral_value()) if v == v.to_integral_value() else str(v)
    if isinstance(v, (datetime, date)):
        return v.isoformat(sep=" ") if isinstance(v, datetime) else v.isoformat()
    if isinstance(v, (bytes, memoryview)):
        return "(biner)"
    return str(v)


# ----------------------------------------------------------------- katalog
def _hitung(conn, daftar: list) -> None:
    """Isi 'baris' untuk relasi yang boleh dibaca: satu query UNION ALL, bila gagal satu per satu, bila gagal juga None."""
    bisa = [t for t in daftar if t["bisa_baca"]]
    if not bisa:
        return
    try:
        q = sql.SQL(" UNION ALL ").join(
            sql.SQL("SELECT {} AS i, count(*) AS c FROM {}").format(sql.Literal(i), sql.Identifier(t["skema"], t["asli"]))
            for i, t in enumerate(bisa))
        for i, c in _jalankan(conn, q):
            bisa[int(i)]["baris"] = int(c)
        return
    except DbGalat:
        pass
    for t in bisa:
        try:
            t["baris"] = int(_jalankan(conn, sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(t["skema"], t["asli"])))[0][0])
        except DbGalat:
            t["baris"] = t["perkiraan"] or None


def _bangun_katalog(conn) -> list:
    q = ("SELECT n.nspname, c.relname, c.oid, CASE WHEN c.relkind IN ('v','m') THEN 'view' ELSE 'tabel' END, "
         "obj_description(c.oid, 'pg_class'), has_table_privilege(c.oid, 'SELECT'), GREATEST(c.reltuples, 0)::bigint "
         "FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
         f"WHERE c.relkind IN ('r','p','v','m') AND {_BUKAN_SISTEM} AND {_BUKAN_EKSTENSI}")
    params = None
    if SKEMA:
        q += " AND n.nspname = ANY(%s)"
        params = [SKEMA]
    q += " ORDER BY (c.relkind IN ('v','m')), n.nspname, c.relname"
    rows = _jalankan(conn, q, params)
    beragam = len({r[0] for r in rows}) > 1
    daftar = [{
        "nama": f"{skema}.{rel}" if beragam and skema != "public" else rel,
        "skema": skema, "asli": rel, "oid": oid, "jenis": jenis, "komentar": komentar,
        "bisa_baca": bool(bisa), "baris": None, "perkiraan": int(perk or 0),
    } for skema, rel, oid, jenis, komentar, bisa, perk in rows]
    _hitung(conn, daftar)
    return daftar


def _katalog(paksa: bool = False) -> list:
    """[{nama, skema, asli, oid, jenis, komentar, bisa_baca, baris, perkiraan}], di-cache 5 menit."""
    c = _cache.get("katalog")
    if c and not paksa and time.time() - c[0] < 300:
        return c[1]
    with _kunci:
        c = _cache.get("katalog")                       # permintaan lain mungkin sudah membangunnya selagi menunggu
        if c and not paksa and time.time() - c[0] < 300:
            return c[1]
        daftar = _dengan(_bangun_katalog)
        _cache["katalog"] = (time.time(), daftar)
    return daftar


def _tabel(nama: str) -> dict:
    for t in _katalog():
        if t["nama"] == nama:
            return t
    raise TidakAda(f"Tabel '{nama}' tidak ditemukan.")


def daftar_tabel() -> list:
    return [{k: t[k] for k in ("nama", "jenis", "baris", "komentar", "bisa_baca")} for t in _katalog()]


def _kolom(conn, t: dict) -> list:
    c = _cache.get(("kolom", t["oid"]))
    if c and time.time() - c[0] < 300:
        return c[1]
    rows = _jalankan(conn,
        "SELECT a.attname, format_type(a.atttypid, a.atttypmod), col_description(a.attrelid, a.attnum) "
        "FROM pg_attribute a WHERE a.attrelid = %s AND a.attnum > 0 AND NOT a.attisdropped ORDER BY a.attnum", (t["oid"],))
    hasil = [{"nama": n, "tipe": tp, "komentar": k} for n, tp, k in rows]
    _cache[("kolom", t["oid"])] = (time.time(), hasil)
    return hasil


def detail_tabel(nama: str) -> dict:
    t = _tabel(nama)
    kolom = _cache[("kolom", t["oid"])][1] if ("kolom", t["oid"]) in _cache and time.time() - _cache[("kolom", t["oid"])][0] < 300 else _dengan(lambda conn: _kolom(conn, t))
    return {"nama": t["nama"], "jenis": t["jenis"], "baris": t["baris"], "komentar": t["komentar"], "bisa_baca": t["bisa_baca"], "kolom": kolom}


def baris_tabel(nama: str, hal: int, per: int, cari: str, urut: str, arah: str) -> dict:
    t = _tabel(nama)
    if not t["bisa_baca"]:
        raise DbGalat(f"Akun database ini tidak punya izin SELECT pada '{t['nama']}'. Minta GRANT SELECT, atau pakai akun lain di NUSANET_DSN.")
    per = max(1, min(per, MAKS_PER))
    hal = max(1, hal)
    sumber = sql.Identifier(t["skema"], t["asli"])
    cari = (cari or "").strip()[:100]

    def kerja(conn):
        kolom = [k["nama"] for k in _kolom(conn, t)]
        where, params = sql.SQL(""), []
        if cari:
            syarat = sql.SQL(" OR ").join(sql.SQL("{}::text ILIKE %s").format(sql.Identifier(k)) for k in kolom)
            where, params = sql.SQL(" WHERE ") + syarat, ["%" + escape_like(cari) + "%"] * len(kolom)
        if urut in kolom:
            order = sql.SQL(" ORDER BY {} {} NULLS LAST").format(sql.Identifier(urut), sql.SQL("DESC" if arah == "desc" else "ASC"))
        else:
            order = sql.SQL(" ORDER BY 1")
        if not cari and t["baris"] is not None:
            total = t["baris"]                                  # sudah dihitung di katalog: hemat satu pemindaian tabel
        else:
            total = int(_jalankan(conn, sql.SQL("SELECT count(*) FROM {}").format(sumber) + where, params or None)[0][0])
        q = sql.SQL("SELECT * FROM {}").format(sumber) + where + order + sql.SQL(" LIMIT %s OFFSET %s")
        rows = _jalankan(conn, q, params + [per, (hal - 1) * per])
        return {"kolom": kolom, "baris": [[nilai(v) for v in r] for r in rows], "total": total, "hal": hal, "per": per}

    return _dengan(kerja)


def ringkasan() -> tuple:
    """(jumlah relasi, total baris semua tabel yang terbaca, jumlah relasi yang bisa dibaca)"""
    k = _katalog()
    return len(k), sum(t["baris"] or 0 for t in k if t["jenis"] == "tabel"), sum(1 for t in k if t["bisa_baca"])


def diagnosa() -> dict:
    """Bantuan saat daftar kosong atau salah: database dan pengguna yang dipakai, serta skema yang ada."""
    def kerja(conn):
        db, pengguna = _jalankan(conn, "SELECT current_database(), current_user")[0]
        rows = _jalankan(conn,
            "SELECT n.nspname, count(*) FILTER (WHERE c.relkind IN ('r','p')), count(*) FILTER (WHERE c.relkind IN ('v','m')), "
            "count(*) FILTER (WHERE has_table_privilege(c.oid, 'SELECT')) "
            "FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
            f"WHERE c.relkind IN ('r','p','v','m') AND {_BUKAN_SISTEM} AND {_BUKAN_EKSTENSI} GROUP BY 1 ORDER BY 1")
        return db, pengguna, rows

    db, pengguna, rows = _dengan(kerja)
    return {"database": db, "pengguna": pengguna, "skema_dipakai": SKEMA or None,
            "skema": [{"nama": n, "tabel": int(t), "view": int(v), "bisa_baca": int(b)} for n, t, v, b in rows]}


def panaskan() -> None:
    """Isi cache katalog di latar saat API start, supaya kunjungan pertama ke dashboard tidak menunggu."""
    try:
        _katalog()
    except Exception:
        pass
