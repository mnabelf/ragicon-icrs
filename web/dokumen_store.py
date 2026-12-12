"""Berkas PDF di SOURCE_DIR dan catatan kecil (data/dokumen.json): jumlah halaman, waktu unggah/indeks, galat, aktivitas.
Sumber kebenaran jumlah chunk tetap Milvus; catatan ini hanya melengkapi."""
import json
import os
import re
import threading
from datetime import datetime, timezone
from pathlib import Path

SOURCE_DIR = Path(os.getenv("SOURCE_DIR", "source_documents"))
DATA_DIR = Path(os.getenv("DATA_DIR", "data"))
_KUNCI = threading.RLock()
_NAMA_AMAN = re.compile(r"^[^\"'\\/\x00-\x1f]{1,150}$")    # tanpa kutip, garis miring, karakter kontrol (dipakai di filter Milvus)


def sekarang() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def tahun_dari_nama(nama: str) -> int:
    m = re.search(r"(20\d\d)", nama)          # sama dengan index_v2.py
    return int(m.group(1)) if m else 0


def nama_valid(nama: str) -> bool:
    return bool(_NAMA_AMAN.match(nama or "")) and nama.lower().endswith(".pdf") and nama not in (".", "..")


def nama_aman(nama_asli: str, tahun: int | None = None) -> str:
    """Nama berkas unggahan -> nama yang aman di disk dan di filter Milvus, dan memuat tahun (dibaca index_v2.py dari nama)."""
    base = os.path.basename((nama_asli or "").replace("\\", "/"))
    stem, ext = os.path.splitext(base)
    if ext.lower() != ".pdf":
        raise ValueError("Hanya berkas PDF yang diterima.")
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", stem)
    stem = re.sub(r"_+", "_", stem).strip("._-")[:80]
    if not stem:
        raise ValueError("Nama berkas tidak valid.")
    t_nama = tahun_dari_nama(stem)
    if tahun is not None:
        if not 2000 <= tahun <= 2099:
            raise ValueError("Tahun harus antara 2000 dan 2099.")
        if t_nama and t_nama != tahun:
            raise ValueError(f"Tahun di nama berkas ({t_nama}) berbeda dengan kolom tahun ({tahun}).")
        if not t_nama:
            stem = f"{stem}_{tahun}"
    elif not t_nama:
        raise ValueError("Nama berkas harus memuat tahun (contoh: keuangan_icon_2025.pdf) atau isi kolom tahun.")
    return stem + ".pdf"


def path_berkas(nama: str) -> Path:
    if not nama_valid(nama):
        raise ValueError("Nama berkas tidak valid.")
    return SOURCE_DIR / nama


def daftar_berkas() -> dict:
    """{nama: {"ukuran": byte, "mtime": detik}} untuk semua PDF di SOURCE_DIR."""
    hasil = {}
    if SOURCE_DIR.is_dir():
        for f in SOURCE_DIR.iterdir():
            if f.is_file() and f.name.lower().endswith(".pdf") and nama_valid(f.name):
                st = f.stat()
                hasil[f.name] = {"ukuran": st.st_size, "mtime": st.st_mtime}
    return hasil


# ----------------------------------------------------------------- catatan
def _baca() -> dict:
    try:
        with open(DATA_DIR / "dokumen.json", encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict):
            d.setdefault("berkas", {})
            d.setdefault("aktivitas", [])
            return d
    except (OSError, ValueError):
        pass
    return {"berkas": {}, "aktivitas": []}


def _tulis(d: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = DATA_DIR / "dokumen.json.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, DATA_DIR / "dokumen.json")


def _ubah(fn) -> None:
    with _KUNCI:
        d = _baca()
        fn(d)
        _tulis(d)


def meta(nama: str) -> dict:
    with _KUNCI:
        return dict(_baca()["berkas"].get(nama, {}))


def aktivitas(n: int = 8) -> list:
    with _KUNCI:
        return list(reversed(_baca()["aktivitas"][-n:]))


def catat(teks: str) -> None:
    def f(d):
        d["aktivitas"].append({"waktu": sekarang(), "teks": teks})
        d["aktivitas"] = d["aktivitas"][-40:]
    _ubah(f)


def tandai_unggah(nama: str) -> None:
    def f(d):
        m = d["berkas"].setdefault(nama, {})
        m["diunggah"] = sekarang()
        m["galat"] = None
        m.pop("halaman", None)
        m.pop("halaman_kunci", None)
    _ubah(f)
    catat(f"{nama} diunggah")


def tandai_indeks(nama: str, chunk: int) -> None:
    def f(d):
        m = d["berkas"].setdefault(nama, {})
        m["diindeks"], m["galat"], m["chunk"] = sekarang(), None, chunk
    _ubah(f)
    catat(f"{nama} selesai diindeks ({chunk} potongan)")


def tandai_gagal(nama: str, pesan: str) -> None:
    def f(d):
        d["berkas"].setdefault(nama, {})["galat"] = pesan[:300]
    _ubah(f)
    catat(f"{nama} gagal diindeks")


def hapus_meta(nama: str) -> None:
    _ubah(lambda d: d["berkas"].pop(nama, None))
    catat(f"{nama} dihapus")


def jumlah_halaman(nama: str, info: dict) -> int | None:
    """Jumlah halaman PDF, dihitung sekali per versi berkas (ukuran + waktu ubah) lalu disimpan."""
    kunci = f"{info['ukuran']}-{int(info['mtime'])}"
    m = meta(nama)
    if m.get("halaman_kunci") == kunci:
        return m.get("halaman")
    try:
        from pypdf import PdfReader
        n = len(PdfReader(str(SOURCE_DIR / nama)).pages)
    except Exception:
        return None

    def f(d):
        e = d["berkas"].setdefault(nama, {})
        e["halaman"], e["halaman_kunci"] = n, kunci
    _ubah(f)
    return n
