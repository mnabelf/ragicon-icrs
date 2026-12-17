#!/usr/bin/env python3
"""isi_data_nusanet.py - pengisi data otomatis untuk DB NusaNet (Postgres).

Skrip membaca skema sendiri (tabel, tipe, PK, FK, unique, check, enum), jadi
tidak perlu tahu nama kolom lebih dulu. Kualitas isian ditentukan dari nama
kolom (nama, kota, status, harga, rating, ...). Pakai --info untuk melihat
strategi yang dipilih per kolom, dan --konfig untuk menimpanya.

Contoh:
  python isi_data_nusanet.py --info                       # lihat rencana, tanpa menulis
  python isi_data_nusanet.py --dry                        # buat baris, tidak disimpan
  python isi_data_nusanet.py --ya                         # isi satu siklus
  python isi_data_nusanet.py --ya --interval 10           # isi terus tiap 10 detik
  python isi_data_nusanet.py --ya --tabel tiket,tagihan --per-siklus 3

Koneksi: NUSANET_WRITE_DSN (akun yang punya INSERT, BUKAN agent_ro).
"""
import argparse
import json
import os
import random
import re
import signal
import sys
import time
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal

try:
    import psycopg2 as _pg
except ImportError:  # pragma: no cover
    import psycopg as _pg

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # pragma: no cover
    pass


JENDELA_MENIT = 1440  # seberapa jauh ke belakang waktu baris yang sudah selesai (diubah lewat --jendela)


class TidakDidukung(Exception):
    pass


# ----------------------------------------------------------------- data acuan
NAMA_DEPAN = ["Budi", "Siti", "Agus", "Dewi", "Rizky", "Putri", "Andi", "Rina", "Eko", "Wulan",
              "Fajar", "Sari", "Hendra", "Maya", "Yoga", "Indah", "Bayu", "Lestari", "Dian", "Nanda",
              "Rudi", "Ayu", "Taufik", "Fitri", "Joko", "Citra", "Arif", "Nia", "Dimas", "Rahma"]
NAMA_BELAKANG = ["Santoso", "Wijaya", "Pratama", "Lestari", "Hidayat", "Saputra", "Kusuma", "Nugroho",
                 "Siregar", "Harahap", "Lubis", "Nasution", "Simanjuntak", "Gunawan", "Setiawan",
                 "Rahayu", "Purnama", "Wibowo", "Utami", "Maulana", "Hakim", "Permana", "Susanto"]
KOTA_PROVINSI = {
    "Jakarta": "DKI Jakarta", "Surabaya": "Jawa Timur", "Bandung": "Jawa Barat", "Medan": "Sumatera Utara",
    "Makassar": "Sulawesi Selatan", "Semarang": "Jawa Tengah", "Palembang": "Sumatera Selatan",
    "Denpasar": "Bali", "Balikpapan": "Kalimantan Timur", "Yogyakarta": "DI Yogyakarta",
    "Manado": "Sulawesi Utara", "Pontianak": "Kalimantan Barat", "Banjarmasin": "Kalimantan Selatan",
    "Batam": "Kepulauan Riau", "Padang": "Sumatera Barat", "Pekanbaru": "Riau", "Jayapura": "Papua",
    "Mataram": "Nusa Tenggara Barat", "Kupang": "Nusa Tenggara Timur", "Ambon": "Maluku",
}
KOTA = list(KOTA_PROVINSI)
JALAN = ["Merdeka", "Sudirman", "Diponegoro", "Ahmad Yani", "Gatot Subroto", "Pahlawan", "Melati", "Kenanga"]
PAKET = ["Home 10 Mbps", "Home 20 Mbps", "Home 50 Mbps", "Home 100 Mbps", "Bisnis 200 Mbps", "Dedicated 500 Mbps"]
PERUSAHAAN = ["Maju Jaya", "Nusantara Digital", "Karya Mandiri", "Sinar Abadi", "Cakra Teknik", "Bumi Sejahtera"]
KATEGORI_TIKET = ["gangguan koneksi", "kecepatan lambat", "tagihan", "instalasi", "perangkat rusak", "pindah alamat"]
PENYEBAB = ["kabel putus", "listrik padam", "perangkat rusak", "gangguan upstream", "cuaca ekstrem", "pekerjaan galian"]
KALIMAT = ["Koneksi terputus sejak pagi", "Kecepatan turun saat jam sibuk", "Mohon cek tagihan bulan ini",
           "Router sering restart sendiri", "Permintaan pemasangan baru", "Lampu indikator berwarna merah",
           "Pelanggan melaporkan ping tinggi", "Perangkat perlu diganti"]
SELESAI_KATA = re.compile(r"selesai|lunas|closed|resolved|ditutup|tutup|paid|done|berhenti|nonaktif", re.I)
KW_AKHIR = re.compile(r"selesai|tutup|closed|resolved|akhir|berakhir|end|pulih|restor|bayar|paid|berhenti|"
                      r"jatuh_tempo|due|expire|kadaluarsa", re.I)
KW_AKHIR_MASA_DEPAN = re.compile(r"jatuh_tempo|due|expire|kadaluarsa|berakhir", re.I)
KW_AKHIR_OPSIONAL = re.compile(r"selesai|tutup|closed|resolved|pulih|restor|bayar|paid|berhenti", re.I)


def q(x):
    return '"' + x.replace('"', '""') + '"'


def slug(s):
    return re.sub(r"[^a-z0-9]+", ".", s.lower()).strip(".")


def token(n=4):
    return uuid.uuid4().hex[:n]


# ---------------------------------------------------------------- struktur
@dataclass
class Kolom:
    nama: str
    tipe: str
    udt: str
    nullable: bool
    default: str
    maxlen: int
    prec: int
    skala: int
    identity: bool
    generated: bool
    strategi: str = ""


@dataclass
class Tabel:
    nama: str
    kolom: list = field(default_factory=list)
    pk: list = field(default_factory=list)
    unik: list = field(default_factory=list)
    fk: list = field(default_factory=list)       # {"kolom": [...], "ref": tabel, "ref_kolom": [...]}
    cek: dict = field(default_factory=dict)      # kolom -> {"pilihan": [...], "min": x, "max": y}
    dirujuk: set = field(default_factory=set)    # tuple kolom yang dirujuk tabel lain


class Dunia:
    """Skema hasil introspeksi + cache induk."""

    def __init__(self, conn, skema):
        self.conn, self.skema = conn, skema
        self.tabel, self.enum, self.induk = {}, {}, {}
        self.counter = {}

    def cur(self):
        return self.conn.cursor()

    def ambil(self, sql, args=None):
        c = self.cur()
        c.execute(sql, args)
        r = c.fetchall()
        c.close()
        return r

    def baca_skema(self):
        s = self.skema
        for r in self.ambil(
            "SELECT c.table_name,c.column_name,c.data_type,c.udt_name,c.is_nullable,c.column_default,"
            "c.character_maximum_length,c.numeric_precision,c.numeric_scale,c.is_identity,c.is_generated "
            "FROM information_schema.columns c JOIN information_schema.tables t "
            "ON t.table_schema=c.table_schema AND t.table_name=c.table_name "
            "WHERE c.table_schema=%s AND t.table_type='BASE TABLE' ORDER BY c.table_name,c.ordinal_position", (s,)):
            tn = r[0]
            t = self.tabel.setdefault(tn, Tabel(tn))
            t.kolom.append(Kolom(r[1], r[2], r[3], r[4] == "YES", r[5] or "", r[6], r[7], r[8],
                                 r[9] == "YES", r[10] == "ALWAYS"))
        for tn, lab in self.ambil(
            "SELECT t.typname,array_agg(e.enumlabel::text ORDER BY e.enumsortorder) "
            "FROM pg_type t JOIN pg_enum e ON e.enumtypid=t.oid GROUP BY t.typname"):
            self.enum[tn] = list(lab)
        for tipe, tn, kol, ref, refkol in self.ambil(
            "SELECT con.contype,cl.relname,"
            "(SELECT array_agg(a.attname::text ORDER BY k.o) FROM unnest(con.conkey) WITH ORDINALITY k(n,o) "
            " JOIN pg_attribute a ON a.attrelid=con.conrelid AND a.attnum=k.n),"
            "fcl.relname,"
            "(SELECT array_agg(a.attname::text ORDER BY k.o) FROM unnest(con.confkey) WITH ORDINALITY k(n,o) "
            " JOIN pg_attribute a ON a.attrelid=con.confrelid AND a.attnum=k.n) "
            "FROM pg_constraint con JOIN pg_class cl ON cl.oid=con.conrelid "
            "JOIN pg_namespace ns ON ns.oid=cl.relnamespace LEFT JOIN pg_class fcl ON fcl.oid=con.confrelid "
            "WHERE ns.nspname=%s AND con.contype IN ('p','u','f')", (s,)):
            t = self.tabel.get(tn)
            if not t:
                continue
            if tipe == "p":
                t.pk = list(kol)
            elif tipe == "u":
                t.unik.append(list(kol))
            else:
                t.fk.append({"kolom": list(kol), "ref": ref, "ref_kolom": list(refkol)})
                if ref in self.tabel:
                    self.tabel[ref].dirujuk.add(tuple(refkol))
        for tn, d, kol in self.ambil(
            "SELECT cl.relname,pg_get_constraintdef(con.oid),"
            "(SELECT array_agg(a.attname::text) FROM unnest(con.conkey) k JOIN pg_attribute a "
            " ON a.attrelid=con.conrelid AND a.attnum=k) "
            "FROM pg_constraint con JOIN pg_class cl ON cl.oid=con.conrelid "
            "JOIN pg_namespace ns ON ns.oid=cl.relnamespace WHERE ns.nspname=%s AND con.contype='c'", (s,)):
            t = self.tabel.get(tn)
            if not t or len(kol) != 1:
                continue
            b = t.cek.setdefault(kol[0], {})
            lit = re.findall(r"'([^']*)'::", d)
            if lit:
                b["pilihan"] = lit
            m = re.search(r">=\s*\(?(-?\d+(?:\.\d+)?)", d)
            if m:
                b["min"] = float(m.group(1))
            m = re.search(r">\s*\(?(-?\d+(?:\.\d+)?)", d.replace(">=", ""))
            if m:
                b["min"] = float(m.group(1)) + 1
            m = re.search(r"<=\s*\(?(-?\d+(?:\.\d+)?)", d)
            if m:
                b["max"] = float(m.group(1))
            m = re.search(r"<\s*\(?(-?\d+(?:\.\d+)?)", d.replace("<=", ""))
            if m:
                b["max"] = float(m.group(1)) - 1

    def bisa_insert(self):
        return {r[0] for r in self.ambil(
            "SELECT tablename FROM pg_tables WHERE schemaname=%s AND "
            "has_table_privilege(quote_ident(schemaname)||'.'||quote_ident(tablename),'INSERT')", (self.skema,))}

    def urutan(self, nama):
        """Urut topologis: induk dulu. Rujukan ke diri sendiri/tabel lain diabaikan."""
        sisa, hasil = set(nama), []
        while sisa:
            siap = sorted(n for n in sisa if all(f["ref"] == n or f["ref"] not in sisa
                                                 for f in self.tabel[n].fk))
            if not siap:
                siap = sorted(sisa)  # siklus: lanjutkan saja, FK yang kosong akan dicatat
            for n in siap:
                hasil.append(n)
                sisa.discard(n)
        return hasil

    def sampel_induk(self, ref, kolom, segarkan=False):
        kunci = (ref, tuple(kolom))
        if segarkan or kunci not in self.induk:
            kol = ",".join(q(k) for k in kolom)
            cond = " AND ".join(f"{q(k)} IS NOT NULL" for k in kolom)
            self.induk[kunci] = [tuple(r) for r in self.ambil(
                f"SELECT {kol} FROM {q(self.skema)}.{q(ref)} WHERE {cond} ORDER BY random() LIMIT 300")]
        return self.induk[kunci]

    def maks(self, tabel, kolom):
        k = (tabel, kolom)
        if k not in self.counter:
            self.counter[k] = self.ambil(
                f"SELECT COALESCE(MAX({q(kolom)}),0) FROM {q(self.skema)}.{q(tabel)}")[0][0]
        self.counter[k] += 1
        return self.counter[k]


# ---------------------------------------------------------------- generator
def _final(p):
    s = str(p).lower()
    return not re.search(r"belum|tidak|not_|not ", s) and bool(SELESAI_KATA.search(s))


def _pilih_status(pilihan, selesai):
    akhir = [p for p in pilihan if _final(p)]
    awal = [p for p in pilihan if p not in akhir]
    if akhir and awal:
        return random.choice(akhir if selesai else awal)
    return random.choice(pilihan)


def _angka(t, k, n, batas, cfg):
    desimal = k.tipe in ("numeric", "real", "double precision")
    ov = cfg.get(f"{t.nama}.{k.nama}")
    if isinstance(ov, dict):
        lo, hi = ov.get("min", 0), ov.get("max", 100)
        k.strategi = f"konfig {lo}..{hi}"
    elif re.search(r"rating|skor|score|nilai_kepuasan|csat|kepuasan|bintang", n):
        lo, hi, k.strategi = 1, 5, "rating 1-5"
    elif re.search(r"persen|percent|uptime|sla", n):
        lo, hi, k.strategi = (90, 100, "persen 90-100") if re.search(r"uptime|sla", n) else (0, 100, "persen 0-100")
    elif re.search(r"umur|usia|age", n):
        lo, hi, k.strategi = 18, 65, "umur"
    elif re.search(r"tahun|year", n):
        lo, hi, k.strategi = date.today().year, date.today().year, "tahun ini"
    elif re.search(r"bulan|month", n):
        lo, hi, k.strategi = 1, 12, "bulan"
    elif re.search(r"menit|minute|durasi|lama|respon", n):
        lo, hi, k.strategi = 5, 720, "durasi menit"
    elif re.search(r"jam|hour", n):
        lo, hi, k.strategi = 1, 72, "durasi jam"
    elif re.search(r"detik|second", n):
        lo, hi, k.strategi = 1, 600, "durasi detik"
    elif re.search(r"kecepatan|speed|mbps|bandwidth|kapasitas", n):
        k.strategi = "kecepatan Mbps"
        return random.choice([10, 20, 30, 50, 100, 200]), k.strategi
    elif re.search(r"terdampak|dampak|affected", n):
        lo, hi, k.strategi = 5, 2000, "pelanggan terdampak"
    elif re.search(r"harga|tarif|biaya|tagihan|total|nominal|amount|pendapatan|revenue|denda|pajak|price|cost|fee|bayar", n) \
            or (n in ("jumlah", "nilai") and re.search(r"tagih|invoice|bayar|transaksi|pembayaran", t.nama.lower())):
        lo, hi, k.strategi = 100_000, 3_000_000, "rupiah"
    else:
        lo, hi, k.strategi = 1, 1000, "acak 1-1000"
    lo, hi = max(lo, batas.get("min", lo)), min(hi, batas.get("max", hi))
    if lo > hi:
        lo = hi
    if k.tipe == "numeric" and k.prec:
        hi = min(hi, 10 ** (k.prec - (k.skala or 0)) - 1)
        lo = min(lo, hi)
    if k.tipe == "smallint":
        hi = min(hi, 32767)
    elif k.tipe == "integer":
        hi = min(hi, 2_000_000_000)
    if desimal:
        v = random.uniform(lo, hi)
        if k.strategi == "rupiah":
            v = round(v, -3)
        return Decimal(str(round(v, k.skala if k.skala is not None else 2))), k.strategi
    v = random.randint(int(lo), int(hi))
    if k.strategi == "rupiah":
        v = max(int(lo), v // 1000 * 1000)
    return v, k.strategi


def _teks(t, k, n, ctx, cfg):
    tn = t.nama.lower()
    if re.search(r"email|surel", n):
        s, st = f"{slug(ctx.setdefault('nama', _orang()))}.{token(3)}@contoh.id", "email unik"
    elif re.search(r"telepon|telp|phone|hp|whatsapp|wa$", n):
        s, st = "08" + "".join(random.choice("0123456789") for _ in range(10)), "telepon"
    elif re.search(r"provinsi|province", n):
        s, st = None, "provinsi mengikuti kota"
    elif re.search(r"kota|city|kabupaten|wilayah|cabang", n) or (n in ("nama", "name") and re.search(r"kota|wilayah|cabang", tn)):
        ctx["kota"] = random.choice(KOTA)
        s, st = ctx["kota"], "kota"
    elif re.search(r"alamat|address", n):
        s, st = f"Jl. {random.choice(JALAN)} No. {random.randint(1, 200)}, {random.choice(KOTA)}", "alamat"
    elif re.search(r"perusahaan|company|instansi", n):
        s, st = f"PT {random.choice(PERUSAHAAN)}", "perusahaan"
    elif re.search(r"paket|plan|produk", n) or (n in ("nama", "name") and re.search(r"paket|plan|produk", tn)):
        s, st = random.choice(PAKET), "paket"
    elif re.search(r"nama|name", n):
        ctx["nama"] = _orang()
        s, st = ctx["nama"], "nama orang"
    elif re.search(r"penyebab|cause", n):
        s, st = random.choice(PENYEBAB), "penyebab insiden"
    elif re.search(r"tingkat|severity|prioritas|level", n):
        s, st = random.choice(["rendah", "sedang", "tinggi", "kritis"]), "tingkat"
    elif re.search(r"status", n):
        if re.search(r"tiket|ticket|insiden|incident", tn):
            p = ["terbuka", "diproses", "selesai", "ditutup"]
        elif re.search(r"tagih|invoice|bayar", tn):
            p = ["lunas", "belum lunas", "terlambat"]
        else:
            p = ["aktif", "aktif", "aktif", "nonaktif", "ditangguhkan"]
        s, st = _pilih_status(p, ctx["selesai"]), "status tebakan"
    elif re.search(r"kategori|category|jenis|tipe|type", n):
        s, st = random.choice(PENYEBAB if re.search(r"insiden|incident", tn) else
                              KATEGORI_TIKET if re.search(r"tiket|ticket", tn) else ["umum", "teknis", "administrasi"]), "kategori"
    elif re.search(r"metode|method", n):
        s, st = random.choice(["transfer", "virtual account", "kartu kredit", "e-wallet"]), "metode bayar"
    elif re.search(r"channel|saluran", n):
        s, st = random.choice(["telepon", "whatsapp", "email", "aplikasi"]), "saluran"
    elif re.search(r"deskripsi|keterangan|catatan|judul|subjek|description|notes|title|isi|pesan", n):
        s, st = random.choice(KALIMAT), "kalimat"
    elif re.search(r"kode|nomor|^no_|_no$|number|invoice", n):
        s, st = f"{tn[:3].upper()}-{datetime.now():%y%m%d}-{token(5).upper()}", "kode unik"
    else:
        s, st = f"{n}-{token(5)}", "token"
    k.strategi = st
    if s is not None and k.maxlen:
        s = s[: k.maxlen]
    return s


def _orang():
    return f"{random.choice(NAMA_DEPAN)} {random.choice(NAMA_BELAKANG)}"


def _waktu(t, k, n, ctx, cfg):
    sekarang = ctx["sekarang"]
    if re.search(r"lahir|birth", n):
        d = sekarang - timedelta(days=random.randint(18 * 365, 60 * 365))
        k.strategi = "tanggal lahir"
    elif KW_AKHIR.search(n):
        if k.nullable and KW_AKHIR_OPSIONAL.search(n) and not ctx["selesai"]:
            k.strategi = "akhir (NULL jika belum selesai)"
            return None
        if KW_AKHIR_MASA_DEPAN.search(n):
            d = ctx["mulai"] + timedelta(days=random.randint(7, 30))
        else:
            d = ctx["mulai"] + (sekarang - ctx["mulai"]) * random.uniform(0.1, 1.0)
        k.strategi = "akhir = mulai + selisih"
    else:
        d = ctx["mulai"]
        k.strategi = "sekitar sekarang"
    return d.date() if k.tipe == "date" else d


def nilai(t, k, ctx, cfg, enum):
    n = k.nama.lower()
    ov = cfg.get(f"{t.nama}.{k.nama}")
    batas = t.cek.get(k.nama, {})
    if isinstance(ov, list):
        k.strategi = "konfig daftar"
        return random.choice(ov)
    if k.udt in enum:
        k.strategi = "enum"
        return _pilih_status(enum[k.udt], ctx["selesai"]) if re.search("status", n) else random.choice(enum[k.udt])
    if batas.get("pilihan"):
        k.strategi = "check IN (...)"
        return _pilih_status(batas["pilihan"], ctx["selesai"]) if re.search("status", n) else random.choice(batas["pilihan"])
    tp = k.tipe
    if k.nullable and not ctx["selesai"] and re.search(r"rating|kepuasan|csat|bintang|feedback|ulasan", n):
        k.strategi = "NULL jika belum selesai"
        return None
    if tp in ("integer", "bigint", "smallint", "numeric", "real", "double precision"):
        v, _ = _angka(t, k, n, batas, cfg)
        return v
    if tp in ("character varying", "character", "text", "citext"):
        return _teks(t, k, n, ctx, cfg)
    if tp == "boolean":
        k.strategi = "boolean"
        return random.random() < 0.7
    if tp in ("timestamp without time zone", "timestamp with time zone", "date"):
        return _waktu(t, k, n, ctx, cfg)
    if tp == "uuid":
        k.strategi = "uuid"
        return str(uuid.uuid4())
    if tp in ("json", "jsonb"):
        k.strategi = "json kosong"
        return "{}"
    if k.nullable:
        k.strategi = f"NULL (tipe {tp} tidak didukung)"
        return None
    raise TidakDidukung(f"{t.nama}.{k.nama}: tipe {tp}")


def lewati_kolom(k):
    d = k.default.lower()
    return k.identity or k.generated or d.startswith("nextval(") or \
        ("now()" in d or "current_timestamp" in d or "current_date" in d or "gen_random_uuid" in d
         or "uuid_generate" in d)


def buat_baris(dunia, t, cfg, ctx_dasar=None):
    """Kembalikan (kolom, nilai, cast). Berhenti dengan TidakDidukung bila tak bisa dibuat."""
    now = datetime.now()
    selesai = random.random() < 0.6
    mundur = timedelta(minutes=random.randint(10, JENDELA_MENIT)) if selesai else timedelta(seconds=random.randint(0, 300))
    ctx = {"sekarang": now, "mulai": now - mundur, "selesai": selesai}
    nilai_kolom, fk_kolom = {}, {}
    for f in t.fk:
        daftar = dunia.sampel_induk(f["ref"], f["ref_kolom"])
        if not daftar and getattr(dunia, "info", False):
            daftar = [tuple(0 for _ in f["kolom"])]  # hanya untuk menampilkan strategi
        if not daftar or (f["ref"] == t.nama and random.random() < 0.5):
            if all(next(c for c in t.kolom if c.nama == x).nullable for x in f["kolom"]):
                for x in f["kolom"]:
                    nilai_kolom[x] = None
                continue
            raise TidakDidukung(f"tabel induk {f['ref']} kosong")
        for x, v in zip(f["kolom"], random.choice(daftar)):
            nilai_kolom[x] = v
            fk_kolom[x] = True
    for k in t.kolom:
        if k.nama in nilai_kolom:
            k.strategi = "FK -> contoh induk"
            continue
        if lewati_kolom(k):
            k.strategi = "default DB"
            continue
        if k.nama in t.pk and k.tipe in ("integer", "bigint", "smallint"):
            nilai_kolom[k.nama] = dunia.maks(t.nama, k.nama)
            k.strategi = "PK = max+1"
            continue
        nilai_kolom[k.nama] = nilai(t, k, ctx, cfg, dunia.enum)
    # pasangan kota -> provinsi
    for k in t.kolom:
        if re.search(r"provinsi|province", k.nama.lower()) and k.nama not in fk_kolom and k.tipe in ("character varying", "text", "character"):
            nilai_kolom[k.nama] = KOTA_PROVINSI.get(ctx.get("kota")) or random.choice(list(KOTA_PROVINSI.values()))
    cols, vals, casts = [], [], []
    for k in t.kolom:
        if k.nama not in nilai_kolom:
            continue
        cols.append(k.nama)
        vals.append(nilai_kolom[k.nama])
        if k.udt in dunia.enum:
            casts.append(f"::{q(dunia.skema)}.{q(k.udt)}")
        elif k.tipe in ("json", "jsonb"):
            casts.append(f"::{k.tipe}")
        else:
            casts.append("")
    return cols, vals, casts


# ----------------------------------------------------------------- siklus
def kode_error(e):
    return getattr(e, "pgcode", None) or getattr(e, "sqlstate", None) or ""


def isi_tabel(dunia, t, jumlah, dry, cfg, log):
    kolom_ret = sorted({c for key in t.dirujuk for c in key})
    ok = gagal = 0
    galat = {}
    c = dunia.cur()
    for _ in range(jumlah):
        for percobaan in range(4):
            try:
                cols, vals, casts = buat_baris(dunia, t, cfg)
            except TidakDidukung as e:
                c.close()
                return ok, gagal, f"dilewati: {e}"
            if dry:
                ok += 1
                if ok == 1:
                    log("    contoh: " + ", ".join(f"{a}={v!r}" for a, v in zip(cols, vals)))
                break
            sql = (f"INSERT INTO {q(dunia.skema)}.{q(t.nama)} ({','.join(q(x) for x in cols)}) "
                   f"VALUES ({','.join('%s' + cs for cs in casts)})")
            if not cols:
                sql = f"INSERT INTO {q(dunia.skema)}.{q(t.nama)} DEFAULT VALUES"
            if kolom_ret:
                sql += " RETURNING " + ",".join(q(x) for x in kolom_ret)
            c.execute("SAVEPOINT s")
            try:
                c.execute(sql, vals if cols else None)
                if kolom_ret:
                    row = dict(zip(kolom_ret, c.fetchone()))
                    for key in t.dirujuk:
                        dunia.induk.setdefault((t.nama, key), []).append(tuple(row[x] for x in key))
                c.execute("RELEASE SAVEPOINT s")
                ok += 1
                break
            except _pg.Error as e:
                c.execute("ROLLBACK TO SAVEPOINT s")
                kd = kode_error(e)
                pesan = str(e).strip().splitlines()[0][:160]
                if kd == "42501":  # tidak ada izin
                    c.close()
                    return ok, gagal, f"tidak punya izin INSERT ({pesan})"
                galat[pesan] = galat.get(pesan, 0) + 1
                if percobaan == 3:
                    gagal += 1
    c.close()
    ket = "; ".join(f"{m} (x{n})" for m, n in list(galat.items())[:3]) if galat else ""
    return ok, gagal, ket


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dsn", help="default: env NUSANET_WRITE_DSN")
    ap.add_argument("--skema", default=os.getenv("NUSANET_SCHEMA", "public"))
    ap.add_argument("--tabel", help="daftar tabel dipisah koma (default: semua yang boleh di-INSERT)")
    ap.add_argument("--abaikan", default="alembic_version,schema_migrations", help="tabel yang dilewati")
    ap.add_argument("--per-siklus", type=int, default=5, help="baris per tabel daun tiap siklus")
    ap.add_argument("--interval", type=float, default=0, help="detik antar siklus; 0 = sekali jalan")
    ap.add_argument("--maks-siklus", type=int, default=0, help="0 = tanpa batas")
    ap.add_argument("--maks-total", type=int, default=0, help="berhenti setelah sekian baris (0 = tanpa batas)")
    ap.add_argument("--konfig", help="JSON penimpa: {\"tabel.kolom\": [\"a\",\"b\"] | {\"min\":1,\"max\":5}}")
    ap.add_argument("--jendela", type=int, default=1440, help="menit ke belakang untuk baris yang sudah selesai")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--info", action="store_true", help="tampilkan rencana & strategi kolom, tanpa menulis")
    ap.add_argument("--dry", action="store_true", help="buat baris tapi tidak disimpan")
    ap.add_argument("--ya", action="store_true", help="konfirmasi menulis ke database")
    a = ap.parse_args()

    dsn = a.dsn or os.getenv("NUSANET_WRITE_DSN")
    if not dsn:
        sys.exit("Isi NUSANET_WRITE_DSN (akun dengan izin INSERT) atau pakai --dsn.")
    global JENDELA_MENIT
    JENDELA_MENIT = max(11, a.jendela)
    if a.seed is not None:
        random.seed(a.seed)
    cfg = json.load(open(a.konfig, encoding="utf-8")) if a.konfig else {}

    conn = _pg.connect(dsn, connect_timeout=10)
    conn.autocommit = False
    dunia = Dunia(conn, a.skema)
    db, usr = dunia.ambil("SELECT current_database(), current_user")[0]
    print(f"Terhubung: database={db} pengguna={usr} skema={a.skema}")
    dunia.baca_skema()

    boleh = dunia.bisa_insert()
    pilih = [x.strip() for x in a.tabel.split(",")] if a.tabel else sorted(boleh)
    abaikan = {x.strip() for x in a.abaikan.split(",")}
    tidak_ada = [x for x in pilih if x not in dunia.tabel]
    if tidak_ada:
        sys.exit(f"Tabel tidak ditemukan di skema {a.skema}: {', '.join(tidak_ada)}")
    pilih = [x for x in pilih if x not in abaikan]
    tanpa_izin = [x for x in pilih if x not in boleh]
    pilih = [x for x in pilih if x in boleh]
    if tanpa_izin:
        print(f"Dilewati (akun {usr} tidak punya INSERT): {', '.join(tanpa_izin)}")
    if not pilih:
        sys.exit("Tidak ada tabel yang bisa diisi. Pakai akun penulis di NUSANET_WRITE_DSN, bukan agent_ro.")
    urut = dunia.urutan(pilih)
    print("Urutan isi (induk dulu): " + " -> ".join(urut))

    if a.info:
        dunia.info = True
        for tn in urut:
            t = dunia.tabel[tn]
            print(f"\n[{tn}] pk={t.pk or '-'} unik={t.unik or '-'}")
            for f in t.fk:
                print(f"   FK {f['kolom']} -> {f['ref']}{f['ref_kolom']}")
            try:
                buat_baris(dunia, t, cfg)  # mengisi k.strategi
            except TidakDidukung as e:
                print(f"   (!) {e}")
            for k in t.kolom:
                print(f"   {k.nama:<24}{k.tipe:<28}{'NULL ' if k.nullable else 'WAJIB'} {k.strategi}")
        conn.rollback()
        return
    if not a.dry and not a.ya:
        sys.exit("Skrip akan MENULIS ke database di atas. Tambahkan --ya untuk melanjutkan (atau --dry untuk uji).")

    berhenti = {"v": False}
    signal.signal(signal.SIGINT, lambda *_: berhenti.__setitem__("v", True))
    total, siklus = 0, 0
    while not berhenti["v"]:
        siklus += 1
        mulai = time.time()
        print(f"\n== siklus {siklus} {datetime.now():%H:%M:%S} ==")
        for tn in urut:
            t = dunia.tabel[tn]
            jumlah = max(1, a.per_siklus // 5) if t.dirujuk and not a.tabel else a.per_siklus
            ok, gagal, ket = isi_tabel(dunia, t, jumlah, a.dry, cfg, print)
            total += ok
            print(f"  {tn:<22} +{ok}" + (f" gagal {gagal}" if gagal else "") + (f"  | {ket}" if ket else ""))
            (conn.rollback if a.dry else conn.commit)()
            if a.maks_total and total >= a.maks_total:
                berhenti["v"] = True
                break
        if not a.interval or (a.maks_siklus and siklus >= a.maks_siklus):
            break
        for key in list(dunia.induk):  # buang sebagian sampel agar baris lama ikut terpilih lagi
            if random.random() < 0.3:
                dunia.induk.pop(key, None)
        sisa = a.interval - (time.time() - mulai)
        while sisa > 0 and not berhenti["v"]:
            time.sleep(min(0.5, sisa))
            sisa -= 0.5
    print(f"\nSelesai. Total baris {'(dry) ' if a.dry else ''}dibuat: {total}")
    conn.close()


if __name__ == "__main__":
    main()