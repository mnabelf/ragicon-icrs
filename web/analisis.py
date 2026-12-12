"""Analisis detail dari database NusaNet: kartu fakta, data peta per kota, grafik, dan ringkasan eksekutif oleh model.

Skema NusaNet dibaca dari katalog Postgres. Nama kolom dicocokkan lewat daftar kandidat (PERAN) supaya tidak bergantung pada
satu penamaan. Setiap metrik dihitung terpisah: bila tabel atau kolomnya tidak cocok, hanya metrik itu yang dilewati dan
alasannya dicatat di hasil["catatan"], bukan seluruh analisis yang gagal. Semua nama tabel dan kolom berasal dari katalog
(bukan input pengguna) dan di-quote sebelum disisipkan ke SQL. SQL sengaja memakai bagian yang portabel (CAST ... AS text, substr,
CASE) dan pengolahan tanggal dilakukan di Python."""
import hashlib
import json
import math
import os
import re
import threading
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from . import dokumen_store as ds

# ----------------------------------------------------------------- pencocokan skema
def _id(t):  # kandidat kunci utama
    return [f"id_{t}", "id"]

PERAN = {
    "wilayah": {"id": ["id_wilayah", "id"], "kota": ["kota", "nama_kota", "nama_wilayah", "nama"], "provinsi": ["provinsi", "propinsi"]},
    "paket_layanan": {"id": ["id_paket", "id"], "nama": ["nama_paket", "nama", "paket"], "harga": ["harga_bulanan", "harga", "tarif"]},
    "site_jaringan": {"id": ["id_site", "id"], "wilayah_id": ["id_wilayah", "wilayah_id"]},
    "pelanggan": {"id": ["id_pelanggan", "id"], "status": ["status", "status_pelanggan"], "wilayah_id": ["id_wilayah", "wilayah_id"],
                  "kota": ["kota"], "paket_id": ["id_paket", "paket_id"], "berhenti": ["tanggal_berhenti", "tgl_berhenti", "tanggal_nonaktif", "tanggal_putus"]},
    "langganan": {"id": ["id_langganan", "id"], "pelanggan_id": ["id_pelanggan", "pelanggan_id"], "paket_id": ["id_paket", "paket_id"],
                  "status": ["status", "status_langganan"], "selesai": ["tanggal_selesai", "tanggal_berhenti", "tgl_selesai"]},
    "tagihan": {"id": ["id_tagihan", "id"], "langganan_id": ["id_langganan", "langganan_id"], "jumlah": ["jumlah", "nominal", "total_tagihan", "total"],
                "status": ["status", "status_bayar", "status_tagihan"]},
    "pembayaran": {"id": ["id_pembayaran", "id"], "tagihan_id": ["id_tagihan", "tagihan_id"], "tanggal": ["tanggal_bayar", "tgl_bayar", "tanggal", "waktu_bayar"],
                   "jumlah": ["jumlah", "nominal", "jumlah_bayar"]},
    "tiket_gangguan": {"id": ["id_tiket", "id"], "pelanggan_id": ["id_pelanggan", "pelanggan_id"], "wilayah_id": ["id_wilayah", "wilayah_id"],
                       "buka": ["waktu_buka", "dibuka", "tanggal_buka", "waktu_dibuat", "tanggal_dibuat", "waktu_lapor", "tanggal_lapor"],
                       "tutup": ["waktu_tutup", "ditutup", "tanggal_tutup", "waktu_selesai", "tanggal_selesai"],
                       "kategori": ["kategori", "jenis", "jenis_gangguan"], "status": ["status", "status_tiket"]},
    "survei_kepuasan": {"tiket_id": ["id_tiket", "tiket_id"], "skor": ["skor", "nilai", "rating"]},
    "insiden_jaringan": {"id": ["id_insiden", "id"], "wilayah_id": ["id_wilayah", "wilayah_id"], "site_id": ["id_site", "site_id"],
                         "mulai": ["waktu_mulai", "mulai", "tanggal_mulai"], "selesai": ["waktu_selesai", "selesai", "tanggal_selesai"],
                         "penyebab": ["penyebab"], "tingkat": ["tingkat", "severity", "level"],
                         "terdampak": ["jumlah_pelanggan_terdampak", "pelanggan_terdampak", "terdampak"]},
}
KATA_KUNCI = {("pelanggan", "berhenti"): ["berhenti", "nonaktif", "putus"], ("pembayaran", "jumlah"): ["jumlah", "nominal"],
              ("tagihan", "jumlah"): ["jumlah", "nominal", "total"], ("tiket_gangguan", "buka"): ["buka", "dibuat", "lapor"],
              ("tiket_gangguan", "tutup"): ["tutup", "selesai"], ("insiden_jaringan", "terdampak"): ["terdampak"]}
SUDAH_SELESAI = {"selesai", "closed", "ditutup", "tutup", "resolved", "done", "lunas", "paid", "dibayar"}


class TidakCocok(Exception):
    """Tabel atau kolom yang dibutuhkan metrik tidak ditemukan."""


def q(x: str) -> str:
    return '"' + x.replace('"', '""') + '"'


class Peta:
    """Pencocok skema. katalog: {nama_tabel_huruf_kecil: {"skema", "asli", "kolom": [...]}}"""
    def __init__(self, katalog: dict):
        self.kat = katalog

    def ada(self, tabel: str) -> bool:
        return tabel in self.kat

    def ref(self, tabel: str) -> str:
        if not self.ada(tabel):
            raise TidakCocok(f"tabel {tabel} tidak ditemukan")
        t = self.kat[tabel]
        return (q(t["skema"]) + "." if t["skema"] else "") + q(t["asli"])

    def kol_opsional(self, tabel: str, peran: str):
        if not self.ada(tabel):
            return None
        kolom = self.kat[tabel]["kolom"]
        kecil = {k.lower(): k for k in kolom}
        for kand in PERAN.get(tabel, {}).get(peran, []):
            if kand in kecil:
                return kecil[kand]
        for kw in KATA_KUNCI.get((tabel, peran), []):
            for k in kolom:
                if kw in k.lower():
                    return k
        return None

    def kol(self, tabel: str, peran: str) -> str:
        k = self.kol_opsional(tabel, peran)
        if not k:
            raise TidakCocok(f"kolom {peran} pada tabel {tabel} tidak ditemukan (kolom yang ada: {', '.join(self.kat.get(tabel, {}).get('kolom', [])[:12]) or 'tabel tidak ada'})")
        return k


def ekspresi_kota(P: Peta, tabel: str, alias: str, dalam: int = 0):
    """(join_sql, ekspresi_kota) untuk tabel apa pun yang punya jalur ke kota: kolom kota, id_wilayah, atau lewat
    pelanggan, langganan, tagihan, atau site."""
    if dalam > 4:
        raise TidakCocok(f"{tabel}: jalur ke kota terlalu panjang")
    k = P.kol_opsional(tabel, "kota")
    if k:
        return "", f"{alias}.{q(k)}"
    if tabel != "wilayah":
        wid = P.kol_opsional(tabel, "wilayah_id")
        if wid and P.ada("wilayah"):
            return (f" JOIN {P.ref('wilayah')} wl ON wl.{q(P.kol('wilayah', 'id'))} = {alias}.{q(wid)}", f"wl.{q(P.kol('wilayah', 'kota'))}")
    rantai = [("pembayaran", "tagihan_id", "tagihan", "tg"), ("tagihan", "langganan_id", "langganan", "lg"),
              ("langganan", "pelanggan_id", "pelanggan", "pl"), ("tiket_gangguan", "pelanggan_id", "pelanggan", "pl"),
              ("insiden_jaringan", "site_id", "site_jaringan", "st"), ("survei_kepuasan", "tiket_id", "tiket_gangguan", "tk")]
    for asal, fk, tujuan, al in rantai:
        if tabel == asal:
            kolfk = P.kol_opsional(tabel, fk)
            if kolfk and P.ada(tujuan):
                j, e = ekspresi_kota(P, tujuan, al, dalam + 1)
                return f" JOIN {P.ref(tujuan)} {al} ON {al}.{q(P.kol(tujuan, 'id'))} = {alias}.{q(kolfk)}" + j, e
    raise TidakCocok(f"{tabel}: tidak ada jalur ke kota")


# ----------------------------------------------------------------- pembantu angka dan waktu
def f(x) -> float:
    return float(x) if x is not None else 0.0


def waktu(s):
    if s is None:
        return None
    s = str(s).strip()
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "").replace("T", " ")[:26].split("+")[0].strip())
    except ValueError:
        try:
            return datetime.strptime(s[:10], "%Y-%m-%d")
        except ValueError:
            return None


def tambah_bulan(d: datetime, n: int) -> datetime:
    i = d.year * 12 + d.month - 1 + n
    return d.replace(year=i // 12, month=i % 12 + 1, day=1, hour=0, minute=0, second=0, microsecond=0)


def kunci_bulan(d: datetime) -> str:
    return f"{d.year:04d}-{d.month:02d}"


BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]


def label_bulan(k: str) -> str:
    return f"{BULAN[int(k[5:7]) - 1]} {k[:4]}"


def rp(n: float) -> str:
    n = abs(n)
    for batas, sat in ((1e12, "triliun"), (1e9, "miliar"), (1e6, "juta")):
        if n >= batas:
            return "Rp" + f"{n / batas:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".") + f" {sat}"
    return "Rp" + f"{n:,.0f}".replace(",", ".")


def num(n, d=0) -> str:
    return f"{n:,.{d}f}".replace(",", "_").replace(".", ",").replace("_", ".")


# ----------------------------------------------------------------- perhitungan
def hitung_dari(sumber) -> dict:
    """sumber.katalog() -> dict katalog; sumber.jalankan(sql) -> list[tuple]."""
    P = Peta(sumber.katalog())
    J = sumber.jalankan
    catatan: list = []
    wil: dict = defaultdict(dict)                      # kota -> {metrik: nilai}
    prov: dict = {}
    hasil = {"kartu": [], "grafik": {}, "fakta": []}

    def coba(nama, fn):
        try:
            return fn()
        except TidakCocok as e:
            catatan.append(f"{nama}: {e}")
        except Exception as e:                           # galat query (izin, timeout, tipe) hanya melewati metrik ini
            catatan.append(f"{nama}: query gagal ({type(e).__name__}: {str(e).splitlines()[0][:120] if str(e) else ''})")
        return None

    # ---- tanggal acuan: data terakhir, bukan tanggal hari ini
    def tanggal_acuan():
        for tabel, peran in (("pembayaran", "tanggal"), ("tiket_gangguan", "buka"), ("insiden_jaringan", "mulai")):
            k = P.kol_opsional(tabel, peran)
            if k:
                r = J(f"SELECT MAX(CAST({q(k)} AS text)) FROM {P.ref(tabel)}")
                d = waktu(r[0][0]) if r and r[0][0] else None
                if d:
                    return d
        raise TidakCocok("tidak ada kolom tanggal untuk menentukan data terakhir")
    acuan = coba("tanggal acuan", tanggal_acuan) or datetime.now()
    akhir_bulan_penuh = acuan.replace(day=1)
    if (acuan + timedelta(days=1)).month == acuan.month:      # bulan acuan belum selesai: pakai bulan sebelumnya
        akhir_bulan_penuh = tambah_bulan(akhir_bulan_penuh, -1)
    mulai12 = tambah_bulan(akhir_bulan_penuh, -11)             # 12 bulan penuh terakhir
    mulai12_lalu = tambah_bulan(mulai12, -12)
    batas = tambah_bulan(akhir_bulan_penuh, 1)
    s_mulai12, s_batas, s_lalu = (x.strftime("%Y-%m-%d") for x in (mulai12, batas, mulai12_lalu))
    hasil["data_hingga"] = acuan.strftime("%Y-%m-%d")
    hasil["periode_12b"] = f"{label_bulan(kunci_bulan(mulai12))} sampai {label_bulan(kunci_bulan(akhir_bulan_penuh))}"

    # ---- daftar wilayah
    def muat_wilayah():
        t = "wilayah"
        r = J(f"SELECT {q(P.kol(t, 'kota'))}, {('' + q(P.kol_opsional(t, 'provinsi')) if P.kol_opsional(t, 'provinsi') else 'NULL')} FROM {P.ref(t)}")
        for kota, pv in r:
            wil[str(kota)]
            prov[str(kota)] = pv
    coba("wilayah", muat_wilayah)

    # ---- pelanggan per kota, distribusi status, berhenti
    status_dist = {}
    def pelanggan():
        j, e = ekspresi_kota(P, "pelanggan", "p")
        st = P.kol("pelanggan", "status")
        r = J(f"SELECT {e}, COUNT(*), SUM(CASE WHEN LOWER(CAST(p.{q(st)} AS text)) = 'aktif' THEN 1 ELSE 0 END) FROM {P.ref('pelanggan')} p{j} GROUP BY {e}")
        for kota, tot, akt in r:
            w = wil[str(kota)]
            w["pelanggan_total"], w["pelanggan_aktif"] = int(tot), int(akt or 0)
        for s, n in J(f"SELECT LOWER(CAST({q(st)} AS text)), COUNT(*) FROM {P.ref('pelanggan')} GROUP BY 1"):
            status_dist[str(s)] = int(n)
    coba("pelanggan", pelanggan)

    def berhenti():
        kb = P.kol_opsional("pelanggan", "berhenti")
        if kb:
            j, e = ekspresi_kota(P, "pelanggan", "p")
            r = J(f"SELECT {e}, COUNT(*) FROM {P.ref('pelanggan')} p{j} WHERE CAST(p.{q(kb)} AS text) >= '{s_mulai12}' AND CAST(p.{q(kb)} AS text) < '{s_batas}' GROUP BY {e}")
        else:
            ks = P.kol("langganan", "selesai")
            j, e = ekspresi_kota(P, "langganan", "l")
            r = J(f"SELECT {e}, COUNT(*) FROM {P.ref('langganan')} l{j} WHERE CAST(l.{q(ks)} AS text) >= '{s_mulai12}' AND CAST(l.{q(ks)} AS text) < '{s_batas}' GROUP BY {e}")
        for kota, n in r:
            wil[str(kota)]["berhenti"] = int(n)
        for k in wil:
            wil[k].setdefault("berhenti", 0)
    coba("pelanggan berhenti", berhenti)

    # ---- pendapatan: deret bulanan dan per kota (12 bulan penuh terakhir)
    seri: list = []
    def pendapatan():
        kt, kj = P.kol("pembayaran", "tanggal"), P.kol("pembayaran", "jumlah")
        r = J(f"SELECT substr(CAST({q(kt)} AS text), 1, 7), SUM({q(kj)}) FROM {P.ref('pembayaran')} GROUP BY 1 ORDER BY 1")
        seri.extend({"bulan": str(b), "nilai": f(n)} for b, n in r if b)
    coba("pendapatan bulanan", pendapatan)

    def pendapatan_kota():
        kt, kj = P.kol("pembayaran", "tanggal"), P.kol("pembayaran", "jumlah")
        j, e = ekspresi_kota(P, "pembayaran", "pb")
        for kota, n in J(f"SELECT {e}, SUM(pb.{q(kj)}) FROM {P.ref('pembayaran')} pb{j} WHERE CAST(pb.{q(kt)} AS text) >= '{s_mulai12}' AND CAST(pb.{q(kt)} AS text) < '{s_batas}' GROUP BY {e}"):
            wil[str(kota)]["pendapatan"] = f(n)
    coba("pendapatan per kota", pendapatan_kota)

    # ---- tagihan
    tagihan = {}
    def tagihan_():
        ks, kj = P.kol("tagihan", "status"), P.kol("tagihan", "jumlah")
        for s, n, jml in J(f"SELECT LOWER(CAST({q(ks)} AS text)), COUNT(*), SUM({q(kj)}) FROM {P.ref('tagihan')} GROUP BY 1"):
            tagihan[str(s)] = (int(n), f(jml))
    coba("tagihan", tagihan_)

    # ---- tiket
    tiket_rows: list = []
    def tiket():
        t = "tiket_gangguan"
        kb, kt, ks, kk = P.kol_opsional(t, "buka"), P.kol_opsional(t, "tutup"), P.kol_opsional(t, "status"), P.kol_opsional(t, "kategori")
        if not (kt or ks):
            raise TidakCocok("tiket_gangguan: tidak ada kolom tutup atau status")
        try:
            j, e = ekspresi_kota(P, t, "t")
        except TidakCocok:
            j, e = "", "NULL"
        cols = [e] + [f"CAST(t.{q(k)} AS text)" if k else "NULL" for k in (kb, kt, ks, kk)]
        for kota, b, tt, s, kat in J(f"SELECT {', '.join(cols)} FROM {P.ref(t)} t{j}"):
            tiket_rows.append((kota, waktu(b), waktu(tt), (str(s).lower() if s else None), kat))
        for kota, b, tt, s, kat in tiket_rows:
            if kota is None:
                continue
            w = wil[str(kota)]
            w["tiket_total"] = w.get("tiket_total", 0) + 1
            terbuka = (tt is None) if kt else (s not in SUDAH_SELESAI)
            w["tiket_terbuka"] = w.get("tiket_terbuka", 0) + (1 if terbuka else 0)
    coba("tiket", tiket)

    # ---- survei kepuasan (skor per kota, per durasi tiket)
    survei_rows: list = []
    def survei():
        t = "survei_kepuasan"
        ksk = P.kol(t, "skor")
        kid = P.kol(t, "tiket_id")
        tk = "tiket_gangguan"
        kb, kt = P.kol_opsional(tk, "buka"), P.kol_opsional(tk, "tutup")
        try:
            j, e = ekspresi_kota(P, t, "sv")
        except TidakCocok:
            j, e = "", "NULL"
        sel = [e, f"sv.{q(ksk)}"]
        join_tiket = ""
        if kb and kt and P.ada(tk):
            join_tiket = f" JOIN {P.ref(tk)} tj ON tj.{q(P.kol(tk, 'id'))} = sv.{q(kid)}"
            sel += [f"CAST(tj.{q(kb)} AS text)", f"CAST(tj.{q(kt)} AS text)"]
        else:
            sel += ["NULL", "NULL"]
        for kota, skor, b, tt in J(f"SELECT {', '.join(sel)} FROM {P.ref(t)} sv{j}{join_tiket}"):
            survei_rows.append((kota, f(skor), waktu(b), waktu(tt)))
    coba("survei kepuasan", survei)
    per_kota = defaultdict(list)
    for kota, skor, b, tt in survei_rows:
        if kota is not None:
            per_kota[str(kota)].append(skor)
    for kota, v in per_kota.items():
        wil[kota]["kepuasan"], wil[kota]["survei_n"] = round(sum(v) / len(v), 2), len(v)

    # ---- insiden
    insiden_rows: list = []
    def insiden():
        t = "insiden_jaringan"
        km, ks, kp, kl, kd = (P.kol_opsional(t, x) for x in ("mulai", "selesai", "penyebab", "tingkat", "terdampak"))
        if not (km and kd):
            raise TidakCocok("insiden_jaringan: kolom waktu mulai atau pelanggan terdampak tidak ditemukan")
        try:
            j, e = ekspresi_kota(P, t, "i")
        except TidakCocok:
            j, e = "", "NULL"
        cols = [e] + [f"CAST(i.{q(k)} AS text)" if k else "NULL" for k in (km, ks, kp, kl)] + [f"i.{q(kd)}"]
        for kota, m, s, pen, tg, n in J(f"SELECT {', '.join(cols)} FROM {P.ref(t)} i{j}"):
            insiden_rows.append((kota, waktu(m), waktu(s), pen, tg, int(n or 0)))
    coba("insiden", insiden)
    for kota, m, s, pen, tg, n in insiden_rows:
        if kota is not None and m and s_mulai12 <= m.strftime("%Y-%m-%d") < s_batas:
            w = wil[str(kota)]
            w["insiden"] = w.get("insiden", 0) + 1
            w["insiden_terdampak"] = w.get("insiden_terdampak", 0) + n

    # ---- paket
    paket: list = []
    def paket_():
        kp = P.kol("langganan", "paket_id")
        npk = P.kol("paket_layanan", "nama")
        ks = P.kol_opsional("langganan", "status")
        kend = f" WHERE LOWER(CAST(l.{q(ks)} AS text)) IN ('aktif', 'berjalan')" if ks else ""
        r = J(f"SELECT pk.{q(npk)}, COUNT(*) FROM {P.ref('langganan')} l JOIN {P.ref('paket_layanan')} pk ON pk.{q(P.kol('paket_layanan', 'id'))} = l.{q(kp)}{kend} GROUP BY pk.{q(npk)} ORDER BY 2 DESC")
        paket.extend({"nama": str(n), "jumlah": int(c)} for n, c in r)
    coba("paket", paket_)

    # ---------------------------------------------------------------- rakit hasil
    kartu, fakta, grafik = hasil["kartu"], hasil["fakta"], hasil["grafik"]
    tot = {k: sum(w.get(k, 0) or 0 for w in wil.values()) for k in ("pelanggan_total", "pelanggan_aktif", "berhenti", "tiket_total", "tiket_terbuka")}

    if tot["pelanggan_total"]:
        aktif, total = tot["pelanggan_aktif"], tot["pelanggan_total"]
        kartu.append({"id": "pelanggan_aktif", "judul": "Pelanggan aktif", "nilai": aktif, "format": "angka", "ikon": "orang", "nada": "netral",
                      "ket": f"{num(aktif / total * 100, 0)}% dari {num(total)} pelanggan terdaftar"})
        fakta.append(f"Pelanggan aktif {num(aktif)} dari {num(total)} pelanggan ({num(aktif / total * 100, 1)}%).")
        urut = sorted(((k, w["pelanggan_aktif"]) for k, w in wil.items() if "pelanggan_aktif" in w), key=lambda x: -x[1])
        if urut and aktif:
            k1, n1 = urut[0]
            kartu.append({"id": "kota_terbesar", "judul": "Kota terbesar", "nilai": None, "format": "teks", "teks": k1, "ikon": "pin", "nada": "netral",
                          "ket": f"{num(n1)} pelanggan aktif, {num(n1 / aktif * 100, 1)}% dari seluruh pelanggan aktif"})
            fakta.append(f"Kota dengan pelanggan aktif terbanyak: {k1} ({num(n1)}, {num(n1 / aktif * 100, 1)}%); tiga teratas: " + ", ".join(f"{k} ({num(n)})" for k, n in urut[:3]) + ".")
    if status_dist:
        grafik["status_pelanggan"] = [{"label": k, "nilai": v} for k, v in sorted(status_dist.items(), key=lambda x: -x[1])]

    if seri:
        bulan_ada = {s["bulan"]: s["nilai"] for s in seri}
        deret = [(kunci_bulan(tambah_bulan(mulai12_lalu, i)), bulan_ada.get(kunci_bulan(tambah_bulan(mulai12_lalu, i)))) for i in range(24)]
        grafik["pendapatan_bulanan"] = [{"bulan": b, "label": label_bulan(b), "nilai": v} for b, v in deret if v is not None]
        now12 = sum(v for b, v in deret[12:] if v)
        lalu12 = sum(v for b, v in deret[:12] if v)
        if now12:
            tren = None
            if lalu12:
                g = (now12 / lalu12 - 1) * 100
                tren = {"arah": "naik" if g > 0.5 else "turun" if g < -0.5 else "tetap", "teks": f"{g:+.1f}% dibanding 12 bulan sebelumnya".replace(".", ","), "baik": g >= 0}
                fakta.append(f"Pendapatan 12 bulan penuh terakhir ({hasil['periode_12b']}) {rp(now12)}, {num(abs(g), 1)}% {'lebih tinggi' if g >= 0 else 'lebih rendah'} dari 12 bulan sebelumnya ({rp(lalu12)}).")
            else:
                fakta.append(f"Pendapatan 12 bulan penuh terakhir ({hasil['periode_12b']}) {rp(now12)}.")
            kartu.append({"id": "pendapatan", "judul": "Pendapatan 12 bulan", "nilai": now12, "format": "rupiah", "ikon": "uang", "nada": "baik" if (tren and tren["baik"]) else "netral",
                          "ket": hasil["periode_12b"], "tren": tren})
        puncak = max(deret[12:], key=lambda x: x[1] or 0, default=None)
        if puncak and puncak[1]:
            fakta.append(f"Bulan dengan pendapatan tertinggi dalam 12 bulan terakhir: {label_bulan(puncak[0])} ({rp(puncak[1])}).")

    if tagihan:
        total_n = sum(n for n, _ in tagihan.values())
        belum = [(s, n, j) for s, (n, j) in tagihan.items() if s not in SUDAH_SELESAI]
        bn, bj = sum(n for _, n, _ in belum), sum(j for _, _, j in belum)
        if total_n:
            kartu.append({"id": "tagihan", "judul": "Tagihan belum lunas", "nilai": bn / total_n * 100, "format": "persen", "ikon": "dokumen", "nada": "buruk" if bn / total_n > 0.1 else "netral",
                          "ket": f"{num(bn)} dari {num(total_n)} tagihan, senilai {rp(bj)}"})
            fakta.append(f"Tagihan belum lunas {num(bn)} dari {num(total_n)} ({num(bn / total_n * 100, 1)}%), senilai {rp(bj)}.")

    if survei_rows:
        skor = [s for _, s, _, _ in survei_rows]
        rata = sum(skor) / len(skor)
        tinggi = sum(1 for s in skor if s >= 4) / len(skor) * 100
        kartu.append({"id": "kepuasan", "judul": "Kepuasan pelanggan", "nilai": rata, "format": "skor", "ikon": "bintang", "nada": "baik" if rata >= 4 else "buruk" if rata < 3.5 else "netral",
                      "ket": f"{num(tinggi, 0)}% bernilai 4 sampai 5 dari {num(len(skor))} survei"})
        fakta.append(f"Skor kepuasan rata-rata {num(rata, 2)} dari 5 ({num(len(skor))} survei, {num(tinggi, 1)}% bernilai 4 sampai 5).")
        buckets = [("kurang dari 8 jam", lambda h: h < 8), ("8 sampai 24 jam", lambda h: 8 <= h <= 24), ("lebih dari 24 jam", lambda h: h > 24)]
        isi = []
        for label, cek in buckets:
            v = [s for _, s, b, tt in survei_rows if b and tt and cek((tt - b).total_seconds() / 3600)]
            if v:
                isi.append({"label": label, "nilai": round(sum(v) / len(v), 2), "n": len(v)})
        if isi:
            grafik["kepuasan_durasi"] = isi
            fakta.append("Skor kepuasan menurut lama penanganan tiket: " + "; ".join(f"{x['label']} {num(x['nilai'], 2)} ({num(x['n'])} survei)" for x in isi) + ".")

    if tiket_rows:
        terbuka = tot["tiket_terbuka"] if tot["tiket_total"] else sum(1 for r in tiket_rows if r[2] is None)
        total_t = tot["tiket_total"] or len(tiket_rows)
        durasi = [(tt - b).total_seconds() / 3600 for _, b, tt, _, _ in tiket_rows if b and tt]
        ket = f"{num(terbuka / total_t * 100, 1)}% dari {num(total_t)} tiket"
        if durasi:
            rata_d = sum(durasi) / len(durasi)
            lama = sum(1 for d in durasi if d > 24) / len(durasi) * 100
            ket += f"; rata-rata penanganan {num(rata_d, 1)} jam, {num(lama, 0)}% di atas 24 jam"
            fakta.append(f"Rata-rata penanganan tiket {num(rata_d, 1)} jam; {num(lama, 1)}% tiket butuh lebih dari 24 jam.")
        kartu.append({"id": "tiket", "judul": "Tiket gangguan terbuka", "nilai": terbuka, "format": "angka", "ikon": "tiket", "nada": "netral", "ket": ket})
        fakta.append(f"Tiket gangguan terbuka {num(terbuka)} dari {num(total_t)} tiket.")
        kat = defaultdict(int)
        for r in tiket_rows:
            if r[4]:
                kat[str(r[4])] += 1
        if kat:
            grafik["tiket_kategori"] = [{"label": k, "nilai": v} for k, v in sorted(kat.items(), key=lambda x: -x[1])]
        buka_kota = sorted(((k, w.get("tiket_terbuka", 0)) for k, w in wil.items() if w.get("tiket_terbuka")), key=lambda x: -x[1])
        if buka_kota:
            fakta.append("Tiket terbuka terbanyak di " + ", ".join(f"{k} ({num(n)})" for k, n in buka_kota[:3]) + ".")

    if insiden_rows:
        dalam = [r for r in insiden_rows if r[1] and s_mulai12 <= r[1].strftime("%Y-%m-%d") < s_batas]
        terbesar = max(insiden_rows, key=lambda r: r[5])
        kota, m, s, pen, tg, n = terbesar
        durasi_i = f", berlangsung {num((s - m).total_seconds() / 3600, 0)} jam" if (m and s) else ""
        kartu.append({"id": "insiden", "judul": "Insiden terbesar", "nilai": n, "format": "angka", "ikon": "petir", "nada": "buruk",
                      "ket": f"{pen or 'penyebab tidak dicatat'}, tingkat {tg or '-'}, {m.strftime('%d-%m-%Y') if m else '-'}{durasi_i}; satuan: pelanggan terdampak"})
        fakta.append(f"Insiden jaringan terbesar: {num(n)} pelanggan terdampak, penyebab {pen}, tingkat {tg}, mulai {m.strftime('%Y-%m-%d') if m else '-'}{durasi_i}" + (f" di {kota}." if kota else "."))
        fakta.append(f"Dalam 12 bulan penuh terakhir tercatat {num(len(dalam))} insiden dengan total {num(sum(r[5] for r in dalam))} pelanggan terdampak.")
        for kunci, idx in (("insiden_penyebab", 3), ("insiden_tingkat", 4)):
            d = defaultdict(int)
            for r in insiden_rows:
                if r[idx]:
                    d[str(r[idx])] += 1
            if d:
                grafik[kunci] = [{"label": k, "nilai": v} for k, v in sorted(d.items(), key=lambda x: -x[1])]

    if tot["berhenti"]:
        top = sorted(((k, w.get("berhenti", 0)) for k, w in wil.items()), key=lambda x: -x[1])[:3]
        kartu.append({"id": "berhenti", "judul": "Pelanggan berhenti (12 bulan)", "nilai": tot["berhenti"], "format": "angka", "ikon": "tren_turun", "nada": "buruk",
                      "ket": "Terbanyak di " + ", ".join(f"{k} ({num(n)})" for k, n in top)})
        fakta.append(f"Pelanggan berhenti dalam 12 bulan penuh terakhir: {num(tot['berhenti'])}; terbanyak di " + ", ".join(f"{k} ({num(n)})" for k, n in top) + ".")

    if paket:
        grafik["paket"] = [{"label": p["nama"], "nilai": p["jumlah"]} for p in paket]
        fakta.append(f"Paket terlaris: {paket[0]['nama']} ({num(paket[0]['jumlah'])} langganan).")

    # ---- peta
    metrik = [
        {"id": "pelanggan_aktif", "label": "Pelanggan aktif", "format": "angka", "lebih_baik": "tinggi"},
        {"id": "pendapatan", "label": "Pendapatan 12 bulan", "format": "rupiah", "lebih_baik": "tinggi"},
        {"id": "tiket_terbuka", "label": "Tiket terbuka", "format": "angka", "lebih_baik": "rendah"},
        {"id": "kepuasan", "label": "Kepuasan", "format": "skor", "lebih_baik": "tinggi"},
        {"id": "insiden_terdampak", "label": "Pelanggan terdampak insiden", "format": "angka", "lebih_baik": "rendah"},
        {"id": "berhenti", "label": "Pelanggan berhenti", "format": "angka", "lebih_baik": "rendah"},
    ]
    for m in metrik:
        m["tersedia"] = any(m["id"] in w for w in wil.values())
    hasil["peta"] = {"metrik": metrik, "wilayah": [{"nama": k, "provinsi": prov.get(k), "nilai": v} for k, v in sorted(wil.items())]}
    hasil["catatan"] = catatan
    hasil["diperbarui"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return hasil


# ----------------------------------------------------------------- sumber produksi (Postgres) dan cache
class SumberPg:
    def katalog(self) -> dict:
        from . import db_admin as D
        hasil: dict = {}
        for t in D._katalog():
            if not t["bisa_baca"]:
                continue
            kol = D._dengan(lambda conn, t=t: D._kolom(conn, t))
            kunci = t["asli"].lower()
            if kunci in hasil and not (t["skema"].lower() == "nusanet" and hasil[kunci]["skema"].lower() != "nusanet") and not (hasil[kunci]["jenis"] == "view" and t["jenis"] == "tabel"):
                continue
            hasil[kunci] = {"skema": t["skema"], "asli": t["asli"], "kolom": [k["nama"] for k in kol], "jenis": t["jenis"]}
        return hasil

    def jalankan(self, sql_teks: str) -> list:
        from . import db_admin as D
        return D._dengan(lambda conn: D._jalankan(conn, sql_teks))


_cache: dict = {}
_kunci = threading.Lock()
_sedang_segar = False
TTL = float(os.getenv("ANALISIS_TTL", "600"))


def _bangun(sumber=None) -> dict:
    h = hitung_dari(sumber or SumberPg())
    _cache["data"] = (time.time(), h)
    return h


def hitung(paksa: bool = False, sumber=None) -> dict:
    """Hasil analisis. Data kedaluwarsa tetap dijawab seketika dan diperbarui di latar; pertama kali atau paksa=True menunggu."""
    global _sedang_segar
    c = _cache.get("data")
    if c and not paksa:
        if time.time() - c[0] >= TTL and not _sedang_segar:
            _sedang_segar = True

            def latar():
                global _sedang_segar
                try:
                    _bangun(sumber)
                except Exception:
                    pass
                finally:
                    _sedang_segar = False
            threading.Thread(target=latar, daemon=True).start()
        return c[1]
    with _kunci:
        c = _cache.get("data")
        if c and not paksa:
            return c[1]
        return _bangun(sumber)


def panaskan() -> None:
    try:
        hitung()
    except Exception:
        pass


# ----------------------------------------------------------------- ringkasan eksekutif oleh model
_RINGKAS = ds.DATA_DIR / "analisis_ringkasan.json"
_k_ringkas = threading.Lock()
_terakhir_buat = 0.0
JEDA_ULANG = float(os.getenv("ANALISIS_JEDA_ULANG", "20"))

PROMPT_SISTEM = """Kamu analis bisnis untuk PT Indonesia Comnets Plus (ICONNET, PLN ICON Plus). Tugasmu menulis ringkasan eksekutif dari data analisis database NusaNet yang diberikan pengguna.
ATURAN:
- Pakai HANYA angka dan fakta yang ada di data. Jangan mengarang angka, jangan menghitung ulang angka baru selain pembulatan wajar, jangan menyebut data di luar yang diberikan.
- Penyebab suatu pola hanya boleh ditulis sebagai dugaan yang perlu diperiksa, bukan fakta.
- Data ini fiktif untuk demo. Sebut itu satu kali, di akhir ringkasan.
- Bahasa Indonesia formal yang ringkas untuk direksi. Tanpa markdown.
- Jawab HANYA dengan satu objek JSON tanpa teks lain, dengan kunci: "judul" (maks 10 kata), "ringkasan" (2 sampai 3 kalimat), "temuan" (4 sampai 6 butir, tiap butir satu kalimat berisi angka), "risiko" (2 sampai 3 butir), "rekomendasi" (3 butir, tindakan konkret)."""


def bahan_model(h: dict) -> dict:
    """Data ringkas untuk model: kartu, fakta, lima teratas tiap metrik peta, dan grafik terpangkas."""
    peta = {}
    for m in h.get("peta", {}).get("metrik", []):
        if not m["tersedia"]:
            continue
        baris = [(w["nama"], w["nilai"].get(m["id"])) for w in h["peta"]["wilayah"] if w["nilai"].get(m["id"]) is not None]
        baris.sort(key=lambda x: -x[1])
        peta[m["label"]] = [{"kota": k, "nilai": v} for k, v in baris[:5]]
    return {"data_hingga": h.get("data_hingga"), "periode_12_bulan": h.get("periode_12b"),
            "kartu": [{k: c.get(k) for k in ("judul", "nilai", "teks", "ket", "tren") if c.get(k) is not None} for c in h.get("kartu", [])],
            "fakta": h.get("fakta", []), "lima_teratas_per_metrik": peta,
            "grafik": {k: v[-12:] if k == "pendapatan_bulanan" else v[:8] for k, v in h.get("grafik", {}).items()},
            "metrik_tidak_tersedia": h.get("catatan", [])}


def _kanonik(d) -> str:
    return json.dumps(d, sort_keys=True, ensure_ascii=False, default=str)


def _angka_di(obj, out: set):
    if isinstance(obj, bool) or obj is None:
        return
    if isinstance(obj, (int, float, Decimal)):
        out.add(float(obj))
    elif isinstance(obj, str):
        for t in _token_angka(obj):
            out.add(t)
    elif isinstance(obj, dict):
        for v in obj.values():
            _angka_di(v, out)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _angka_di(v, out)


def _ke_float(tok: str):
    tok = tok.strip(".,")
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", tok):            # 1.214 atau 1.234.567 (titik ribuan)
        return float(tok.replace(".", ""))
    if re.fullmatch(r"\d+,\d+", tok):                       # 2,81 (koma desimal)
        return float(tok.replace(",", "."))
    if re.fullmatch(r"\d{1,3}(\.\d{3})+,\d+", tok):         # 1.234,5
        return float(tok.replace(".", "").replace(",", "."))
    if re.fullmatch(r"\d+\.\d+", tok):                      # 2.81 (titik desimal)
        return float(tok)
    if re.fullmatch(r"\d+", tok):
        return float(tok)
    return None


def _token_angka(teks: str) -> list:
    hasil = []
    for m in re.finditer(r"\d[\d.,]*\d|\d", teks):
        v = _ke_float(m.group(0))
        if v is not None:
            hasil.append(v)
    return hasil


def angka_tak_dikenal(teks: str, bahan: dict) -> list:
    """Angka dalam teks model yang tidak bisa dicocokkan dengan data (bukan tahun atau bilangan kecil tanpa satuan).
    Pembulatan, persen, dan satuan juta/miliar/triliun diperbolehkan."""
    ada: set = set()
    _angka_di(bahan, ada)
    bank = set()
    for v in ada:
        bank.add(v)
        for skala in (1e3, 1e6, 1e9, 1e12):
            bank.add(v / skala)
    bank |= {float(x) for x in range(0, 13)}               # bilangan kecil: hitungan kata (3 kota, 12 bulan)
    tak = []
    for m in re.finditer(r"\d[\d.,]*\d|\d", teks):
        tok = m.group(0)
        v = _ke_float(tok)
        if v is None or (1990 <= v <= 2100 and float(v).is_integer()):
            continue
        sisa = teks[m.end(): m.end() + 12].lower()
        persen = sisa.lstrip().startswith("%") or sisa.lstrip().startswith("persen")
        if v <= 31 and float(v).is_integer() and not persen:   # tanggal atau hitungan kecil
            continue
        cocok = any(abs(v - b) <= max(0.06, abs(b) * 0.006) for b in bank) or \
            (persen and any(abs(v - b) <= 0.6 for b in bank))
        if not cocok:
            tak.append(tok)
    return list(dict.fromkeys(tak))


def _bersihkan(teks: str) -> str:
    teks = re.sub(r"<think>.*?</think>", "", teks, flags=re.S | re.I).strip()
    teks = re.sub(r"^```(?:json)?\s*|\s*```$", "", teks.strip(), flags=re.I)
    return teks.strip()


def urai_ringkasan(teks: str) -> dict:
    teks = _bersihkan(teks)
    m = re.search(r"\{.*\}", teks, flags=re.S)
    if m:
        try:
            d = json.loads(m.group(0))
            if isinstance(d, dict) and d.get("ringkasan"):
                lst = lambda k: [str(x).strip() for x in (d.get(k) or []) if str(x).strip()][:8]
                return {"judul": str(d.get("judul") or "").strip(), "ringkasan": str(d["ringkasan"]).strip(),
                        "temuan": lst("temuan"), "risiko": lst("risiko"), "rekomendasi": lst("rekomendasi"), "format_bebas": False}
        except ValueError:
            pass
    return {"judul": "", "ringkasan": teks, "temuan": [], "risiko": [], "rekomendasi": [], "format_bebas": True}


def llm_fabrik():
    """Model yang sama dengan agent chat (document_chatbot.llm). Diganti saat pengujian."""
    from document_chatbot import llm
    return llm


def _teks_jawaban(r) -> str:
    c = getattr(r, "content", r)
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return "\n".join(p if isinstance(p, str) else p.get("text", "") for p in c)
    return str(c)


def _baca_cache() -> dict:
    try:
        with open(_RINGKAS, encoding="utf-8") as fh:
            d = json.load(fh)
            return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def ringkasan_eksekutif(ulang: bool = False, data: dict | None = None, llm=None) -> dict:
    """Ringkasan eksekutif untuk data analisis saat ini. Hasil disimpan per isi data, jadi data yang sama tidak memanggil model lagi.
    ulang=True memaksa model menulis ulang (dibatasi satu kali per JEDA_ULANG detik)."""
    global _terakhir_buat
    h = data or hitung()
    bahan = bahan_model(h)
    kunci = hashlib.sha256(_kanonik(bahan).encode("utf-8")).hexdigest()[:20]
    with _k_ringkas:
        simpan = _baca_cache()
        if kunci in simpan and not ulang:
            return {**simpan[kunci], "dari_cache": True}
        sisa = JEDA_ULANG - (time.time() - _terakhir_buat)
        if sisa > 0:
            raise PermissionError(f"Tunggu {math.ceil(sisa)} detik sebelum membuat ulang.")
        _terakhir_buat = time.time()
        model = llm or llm_fabrik()
        r = model.invoke([("system", PROMPT_SISTEM), ("human", "Data analisis (JSON):\n" + _kanonik(bahan))])
        isi = urai_ringkasan(_teks_jawaban(r))
        semua = " ".join([isi["judul"], isi["ringkasan"], *isi["temuan"], *isi["risiko"], *isi["rekomendasi"]])
        hasil = {**isi, "dibuat": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 "model": str(getattr(model, "model_name", None) or getattr(model, "model", None) or "model"),
                 "peringatan": angka_tak_dikenal(semua, bahan)}
        simpan = {kunci: hasil}                              # hanya simpan versi terbaru
        ds.DATA_DIR.mkdir(parents=True, exist_ok=True)
        tmp = _RINGKAS.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(simpan, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, _RINGKAS)
        return {**hasil, "dari_cache": False}
