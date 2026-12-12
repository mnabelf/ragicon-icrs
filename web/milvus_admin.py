"""Akses Milvus ringan untuk dashboard (tanpa model embedding): hitung, daftar potongan, hapus per berkas.
Koleksi yang dikelola: COLLECTION_V2 (sama dengan rag/vectorstore_v2.py)."""
import os
import re
import threading
import time

COLLECTION = os.getenv("COLLECTION_V2", "icon_reports_v2")
_AMAN = re.compile(r"^[^\"'\\\x00-\x1f]{1,150}$")
_klien = None
_kunci = threading.Lock()
_cache: dict = {}


def _client():
    global _klien
    with _kunci:
        if _klien is None:
            from pymilvus import MilvusClient
            if not os.getenv("MILVUS_URI"):
                raise RuntimeError("MILVUS_URI belum diisi di .env")
            _klien = MilvusClient(uri=os.getenv("MILVUS_URI"), token=os.getenv("MILVUS_TOKEN"), db_name=os.getenv("DB_NAME"))
    return _klien


def _cek(nama: str) -> str:
    if not _AMAN.match(nama or ""):
        raise ValueError("Nama berkas tidak valid.")
    return nama


def _filter(nama: str) -> str:
    return f'sumber == "{_cek(nama)}"'


def buang_cache() -> None:
    _cache.clear()


def koleksi_ada() -> bool:
    return bool(_client().has_collection(COLLECTION))


_sedang_segar = False


def statistik(paksa: bool = False, ttl: float = 120.0) -> dict:
    """{sumber: {"chunk": n, "halaman_maks": m}} untuk seluruh koleksi.
    Data kedaluwarsa tetap dikembalikan seketika dan diperbarui di latar (stale-while-revalidate); setelah buang_cache()
    atau saat pertama kali, panggilan menunggu hasil baru."""
    global _sedang_segar
    c = _cache.get("stat")
    if c and not paksa:
        if time.time() - c[0] >= ttl and not _sedang_segar:
            _sedang_segar = True

            def latar():
                global _sedang_segar
                try:
                    _muat_statistik()
                except Exception:
                    pass
                finally:
                    _sedang_segar = False
            threading.Thread(target=latar, daemon=True).start()
        return c[1]
    return _muat_statistik()


def _muat_statistik() -> dict:
    cl = _client()
    hasil: dict = {}
    if cl.has_collection(COLLECTION):
        def tambah(r):
            s = r.get("sumber")
            if not s:
                return
            e = hasil.setdefault(s, {"chunk": 0, "halaman_maks": 0})
            e["chunk"] += 1
            e["halaman_maks"] = max(e["halaman_maks"], int(r.get("halaman") or 0))
        try:
            it = cl.query_iterator(collection_name=COLLECTION, batch_size=2000, filter="", output_fields=["sumber", "halaman"])
            while True:
                baris = it.next()
                if not baris:
                    it.close()
                    break
                for r in baris:
                    tambah(r)
        except (AttributeError, TypeError):          # pymilvus lama tanpa query_iterator
            for r in cl.query(collection_name=COLLECTION, filter="", output_fields=["sumber", "halaman"], limit=16384):
                tambah(r)
    _cache["stat"] = (time.time(), hasil)
    return hasil


def hitung(nama: str) -> int:
    r = _client().query(collection_name=COLLECTION, filter=_filter(nama), output_fields=["count(*)"])
    return int(r[0]["count(*)"]) if r else 0


def _urut(r: dict):
    m = re.search(r"-h(\d+)-(\d+)$", r.get("doc_id") or "")
    return (int(r.get("halaman") or 0), int(m.group(2)) if m else 0)


def potongan(nama: str, ttl: float = 60.0) -> list:
    """Semua potongan satu berkas, urut halaman lalu urutan: [{no, hal, teks}]."""
    kunci = ("pot", nama)
    c = _cache.get(kunci)
    if c and time.time() - c[0] < ttl:
        return c[1]
    baris = _client().query(collection_name=COLLECTION, filter=_filter(nama),
                            output_fields=["text", "halaman", "doc_id"], limit=16384)
    baris.sort(key=_urut)
    hasil = [{"no": i + 1, "hal": (int(r["halaman"]) if r.get("halaman") else None), "teks": r.get("text", "")}
             for i, r in enumerate(baris)]
    _cache[kunci] = (time.time(), hasil)
    return hasil


def hapus(nama: str) -> None:
    _client().delete(collection_name=COLLECTION, filter=_filter(nama))
    buang_cache()


def panaskan() -> None:
    try:
        statistik()
    except Exception:
        pass
