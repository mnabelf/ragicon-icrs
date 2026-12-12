"""Indexer v2 (simpan di folder proyek, sejajar dengan index_documents.py).

Contoh:
  python index_v2.py --file keuangan_icon_2022.pdf --dry --cek 797.500 4.047.904
  python index_v2.py --file keuangan_icon_2022.pdf
  python index_v2.py --semua
"""
import argparse
import os
import re
from collections import Counter

import pdfplumber
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

SOURCE_DIR = os.getenv("SOURCE_DIR", "source_documents")
CHUNK = int(os.getenv("CHUNK_SIZE", "800"))
OVERLAP = int(os.getenv("CHUNK_OVERLAP", "100"))
X_TOL = float(os.getenv("X_TOL", "3"))                      # toleransi spasi antarkata pdfplumber
MIN_BARIS_TABEL = int(os.getenv("MIN_BARIS_TABEL", "4"))    # minimal baris "label + angka" agar halaman dianggap tabel
MAKS_TABEL = int(os.getenv("MAKS_KARAKTER_TABEL", "900"))
# Percobaan embedding berbasis label tabel: pada uji 2022 hasilnya LEBIH BURUK, jadi dimatikan.
EMBED_LABEL = os.getenv("EMBED_LABEL", "0") == "1"

splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK, chunk_overlap=OVERLAP)

ANGKA = re.compile(r"\(?\d{1,3}(?:[.,]\d{3})+\)?|\d+[.,]\d+%|\d+%")
TAHUN_RE = re.compile(r"(?:20\d\d\s+){2,}20\d\d")
KONTEKS_RE = re.compile(r"Rupiah|Juta|million|Laporan|Statement|Neraca|Financial|Posisi", re.I)

ANGKA_TUNGGAL = re.compile(r"\(?[\d.,]+%?\)?")

ID_KATA = {"yang", "dan", "dengan", "untuk", "dari", "pada", "sebesar", "tahun", "perseroan",
           "adalah", "dalam", "atau", "sebagai", "oleh", "juga", "telah", "mengalami", "dibandingkan"}
EN_KATA = {"the", "and", "of", "for", "with", "was", "were", "from", "as", "by", "in", "to",
           "company", "year", "compared", "increase", "which"}


def deteksi_bahasa(teks: str) -> str:
    kata = re.findall(r"[a-z]+", teks.lower())
    i = sum(k in ID_KATA for k in kata)
    e = sum(k in EN_KATA for k in kata)
    if i + e < 3:
        return "netral"
    if i >= 2 * e:
        return "id"
    if e >= 2 * i:
        return "en"
    return "campuran"


def baris_tabel(baris: str) -> bool:
    """Baris yang punya label (huruf) dan minimal dua angka."""
    return bool(re.search(r"[A-Za-z]{3}", baris)) and len(ANGKA.findall(baris)) >= 2


def halaman_grafik(teks: str) -> bool:
    """Halaman data grafik: banyak baris berisi satu angka saja, angka dan tahun terpisah."""
    baris = [b.strip() for b in teks.splitlines() if b.strip()]
    tunggal = sum(1 for b in baris if ANGKA_TUNGGAL.fullmatch(b))
    return tunggal >= 15 and tunggal / len(baris) >= 0.4


def tahun_dari_nama(nama: str) -> int:
    m = re.search(r"(20\d\d)", nama)
    return int(m.group(1)) if m else 0


def ekstrak_halaman(path: str):
    """Hasil: daftar (nomor_halaman, tipe, teks). Tipe 'tabel' memakai pdfplumber per baris."""
    hasil = []
    reader = PdfReader(path)
    with pdfplumber.open(path) as pdf:
        for i, page in enumerate(reader.pages):
            teks = page.extract_text() or ""
            tipe = "teks"
            if len(ANGKA.findall(teks)) >= 15:               # halaman padat angka
                tp = pdf.pages[i].extract_text(x_tolerance=X_TOL) or ""
                if sum(baris_tabel(b) for b in tp.splitlines()) >= MIN_BARIS_TABEL:
                    teks, tipe = tp, "tabel"
            if tipe == "teks" and halaman_grafik(teks):
                tipe = "grafik"
            hasil.append((i + 1, tipe, teks.strip()))
    return hasil


def pecah_narasi(teks: str, tag: str) -> list[str]:
    return [f"{tag}\n{c}" for c in splitter.split_text(teks) if len(c.strip()) >= 60]


def label_baris(baris: str) -> str:
    """Bagian label sebuah baris tabel: teks sebelum angka pertama."""
    m = ANGKA.search(baris)
    return (baris[:m.start()] if m else baris).strip().rstrip(" ([-")


def pecah_tabel(teks: str, tag: str) -> list[tuple[str, str]]:
    """Hasil: daftar (teks_tersimpan, teks_untuk_embedding).
    Embedding hanya memakai judul dan label baris, tanpa angka, karena vektor dari
    baris yang penuh angka tidak menangkap isi tabel."""
    baris = [b for b in teks.splitlines() if b.strip()]
    awal = next((k for k, b in enumerate(baris) if baris_tabel(b)), 0)
    konteks = [b for b in baris[:awal] if KONTEKS_RE.search(b) or TAHUN_RE.search(b)][-4:]
    kepala = tag + ("\n" + "\n".join(konteks) if konteks else "")
    kelompok, cur = [], []
    for b in baris[awal:]:
        if cur and sum(len(x) + 1 for x in cur) + len(b) > MAKS_TABEL:
            kelompok.append(cur)
            cur = []
        cur.append(b)
    if cur:
        kelompok.append(cur)
    hasil = []
    for grp in kelompok:
        isi = kepala + "\n" + "\n".join(grp)
        label = [l for l in (label_baris(b) for b in grp) if len(l) >= 3]
        hasil.append((isi, kepala + "\nBaris tabel: " + "; ".join(label)))
    return hasil


def bangun_records(path: str) -> list[dict]:
    nama = os.path.basename(path)
    tahun = tahun_dari_nama(nama)
    records = []
    for hal, tipe, teks in ekstrak_halaman(path):
        if len(teks) < 40:
            continue
        if tipe == "tabel":
            akhir = " | tabel]"
        elif tipe == "grafik":
            akhir = " | grafik: urutan angka dan tahun belum tentu sejajar]"
        else:
            akhir = "]"
        tag = f"[Laporan Tahunan ICON+ {tahun} | halaman {hal}{akhir}"
        if tipe == "tabel":
            potongan = pecah_tabel(teks, tag)
        else:
            potongan = [(c, None) for c in pecah_narasi(teks, tag)]
        for k, (p, emb) in enumerate(potongan):
            rec = {
                "id": f"{nama}-h{hal}-{k}", "teks": p, "sumber": nama,
                "tahun": tahun, "halaman": hal, "tipe": tipe, "bahasa": deteksi_bahasa(p),
            }
            if emb and EMBED_LABEL:
                rec["teks_embed"] = emb
            records.append(rec)
    return records


def ringkas(records: list[dict], cek: list[str]) -> None:
    if not records:
        print("Tidak ada chunk.")
        return
    pj = [len(r["teks"]) for r in records]
    tabel = sorted({r["halaman"] for r in records if r["tipe"] == "tabel"})
    print(f"\nTotal chunk: {len(records)}")
    print("per tipe   :", dict(Counter(r["tipe"] for r in records)))
    print("per bahasa :", dict(Counter(r["bahasa"] for r in records)))
    print(f"panjang karakter: rata-rata {sum(pj) / len(pj):.0f}, maks {max(pj)}")
    print(f"halaman bertipe tabel ({len(tabel)}): {tabel[:60]}")
    grafik = sorted({r["halaman"] for r in records if r["tipe"] == "grafik"})
    print(f"halaman bertipe grafik ({len(grafik)}): {grafik[:60]}")
    for kunci in cek:
        kn = kunci.replace(".", "").replace(",", "")
        cocok = [r for r in records if kn in r["teks"].replace(".", "").replace(",", "")]
        print(f"\n'{kunci}': {len(cocok)} chunk")
        for r in cocok[:3]:
            print(f"--- halaman {r['halaman']} | {r['tipe']} | {r['bahasa']}\n{r['teks'][:700]}")


def daftar_file(args) -> list[str]:
    if args.semua:
        return sorted(os.path.join(SOURCE_DIR, f) for f in os.listdir(SOURCE_DIR) if f.endswith(".pdf"))
    return [os.path.join(SOURCE_DIR, args.file)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", help="nama file di source_documents, contoh keuangan_icon_2022.pdf")
    ap.add_argument("--semua", action="store_true", help="indeks seluruh PDF di source_documents")
    ap.add_argument("--dry", action="store_true", help="hanya tampilkan hasil pemecahan, tidak menulis ke Milvus")
    ap.add_argument("--cek", nargs="*", default=[], help="angka yang ingin dicari di hasil chunk (mode dry)")
    args = ap.parse_args()
    if not args.file and not args.semua:
        ap.error("pilih --file atau --semua")

    if not args.dry:
        from rag import vectorstore_v2 as vs          # memuat model, hanya saat benar-benar menulis

    for path in daftar_file(args):
        nama = os.path.basename(path)
        print(f"\n=== {nama} ===")
        records = bangun_records(path)
        if args.dry:
            ringkas(records, args.cek)
            continue
        vs.hapus_file(nama)
        vs.add_chunks(records)
        n = vs.client.query(collection_name=vs.COLLECTION_V2, filter=f'sumber == "{nama}"',
                            output_fields=["count(*)"])
        print(f"Terverifikasi di Milvus: {n[0]['count(*)'] if n else 0} chunk untuk {nama}")


if __name__ == "__main__":
    main()