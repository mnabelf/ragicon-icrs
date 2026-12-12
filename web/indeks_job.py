"""Antrean pengindeksan. Satu pekerjaan berjalan pada satu waktu (RAM server terbatas). Setiap pekerjaan menjalankan
`index_v2.py --file <nama>` sebagai proses terpisah, jadi model embedding tidak dimuat di proses API, dan progresnya
dibaca dari keluaran skrip ("=== nama ===", "  n/total chunk", "Terverifikasi di Milvus: N chunk")."""
import os
import queue
import re
import subprocess
import sys
import threading
import time
import uuid

from . import dokumen_store as ds

SKRIP = os.getenv("INDEXER_SCRIPT", "index_v2.py")
BATAS_DETIK = int(os.getenv("INDEKS_BATAS_DETIK", "1800"))
_JOBS: dict = {}
_ANTREAN: "queue.Queue[str]" = queue.Queue()
_KUNCI = threading.Lock()
_pekerja_jalan = False

_RE_PROGRES = re.compile(r"^\s*(\d+)/(\d+) chunk")
_RE_VERIF = re.compile(r"Terverifikasi di Milvus: (\d+) chunk")


def baca_baris(job: dict, baris: str) -> None:
    """Perbarui tahap dan persen pekerjaan dari satu baris keluaran skrip."""
    if baris.startswith("==="):
        job.update(tahap="Membaca dan memecah PDF", persen=15)
    m = _RE_PROGRES.match(baris)
    if m:
        n, total = int(m.group(1)), max(1, int(m.group(2)))
        job.update(tahap="Membuat embedding dan menyimpan", persen=min(95, 30 + int(65 * n / total)))
    m = _RE_VERIF.search(baris)
    if m:
        job["chunk"] = int(m.group(1))


def _pesan_galat(terakhir: list) -> str:
    for b in reversed(terakhir):
        if re.search(r"Error|Exception|Traceback|gagal", b, re.I):
            return b.strip()[:300]
    return (terakhir[-1].strip()[:300] if terakhir else "Proses indeks berhenti tanpa pesan.")


def _selesai(job: dict, ok: bool, pesan: str | None = None) -> None:
    nama = job["dok_id"]
    if ok:
        job.update(status="selesai", tahap="Selesai", persen=100, pesan=None)
        ds.tandai_indeks(nama, job.get("chunk", 0))
    else:
        job.update(status="gagal", tahap="Gagal", pesan=pesan)
        ds.tandai_gagal(nama, pesan or "Pengindeksan gagal")
    try:
        from . import milvus_admin
        milvus_admin.buang_cache()
    except Exception:
        pass


def _jalankan(jid: str) -> None:
    job = _JOBS[jid]
    nama = job["dok_id"]
    try:
        if not ds.path_berkas(nama).is_file():
            return _selesai(job, False, "Berkas PDF tidak ada di server.")
        job.update(tahap="Memuat model embedding", persen=5)
        env = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8", "SOURCE_DIR": str(ds.SOURCE_DIR)}
        proc = subprocess.Popen([sys.executable, "-u", SKRIP, "--file", nama], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, encoding="utf-8", errors="replace", env=env, cwd=os.getcwd(), bufsize=1)
        habis = threading.Timer(BATAS_DETIK, proc.kill)
        habis.start()
        terakhir: list = []
        try:
            for baris in proc.stdout:
                b = baris.rstrip()
                if b.strip():
                    terakhir = (terakhir + [b])[-12:]
                baca_baris(job, b)
            kode = proc.wait()
        finally:
            habis.cancel()
        if kode == 0 and job.get("chunk", 0) > 0:
            _selesai(job, True)
        elif kode == 0:
            _selesai(job, False, "Tidak ada teks yang terbaca. PDF hasil pindai tanpa lapisan teks butuh OCR dulu.")
        elif kode < 0:
            _selesai(job, False, f"Proses melewati batas waktu {BATAS_DETIK} detik dan dihentikan.")
        else:
            _selesai(job, False, _pesan_galat(terakhir))
    except Exception as e:
        _selesai(job, False, f"{type(e).__name__}: {e}"[:300])


def _pekerja() -> None:
    while True:
        jid = _ANTREAN.get()
        _jalankan(jid)
        _ANTREAN.task_done()


def sedang_diproses(nama: str) -> dict | None:
    with _KUNCI:
        for j in _JOBS.values():
            if j["dok_id"] == nama and j["status"] == "jalan":
                return j
    return None


def ajukan(nama: str) -> str:
    global _pekerja_jalan
    with _KUNCI:
        for j in _JOBS.values():
            if j["dok_id"] == nama and j["status"] == "jalan":
                return j["id"]
        jid = uuid.uuid4().hex[:10]
        _JOBS[jid] = {"id": jid, "dok_id": nama, "tahap": "Menunggu antrean", "persen": 0, "status": "jalan", "pesan": None,
                      "waktu": time.time()}
        for lama in sorted(_JOBS.values(), key=lambda j: j["waktu"])[:-50]:
            if lama["status"] != "jalan":
                _JOBS.pop(lama["id"], None)
        _ANTREAN.put(jid)
        if not _pekerja_jalan:
            threading.Thread(target=_pekerja, daemon=True, name="pekerja-indeks").start()
            _pekerja_jalan = True
    return jid


def ambil(jid: str) -> dict | None:
    j = _JOBS.get(jid)
    if not j:
        return None
    return {k: j.get(k) for k in ("id", "dok_id", "tahap", "persen", "status", "pesan")}
