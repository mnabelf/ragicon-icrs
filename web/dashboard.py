"""Endpoint dashboard: ringkasan, database (baca-saja), dokumen (daftar, isi, unggah, indeks, hapus)."""
import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from . import analisis, db_admin, dokumen_store as ds, indeks_job as ij, milvus_admin as ma
from .akses import periksa_admin, periksa_kode

router = APIRouter(prefix="/api", dependencies=[Depends(periksa_kode)])
MAKS_UNGGAH_MB = int(os.getenv("MAKS_UNGGAH_MB", "100"))


# ------------------------------------------------------------------ pembantu
def _db(fn, *a):
    try:
        return fn(*a)
    except db_admin.TidakAda as e:
        raise HTTPException(404, str(e))
    except db_admin.DbGalat as e:
        raise HTTPException(503, str(e))


def _milvus(fn, *a):
    try:
        return fn(*a)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(503, f"Milvus tidak dapat dihubungi ({type(e).__name__}: {str(e)[:120]}).")


def _iso(detik: float) -> str:
    return datetime.fromtimestamp(detik, timezone.utc).isoformat(timespec="seconds")


def tentukan_status(chunk: int, m: dict, aktif: bool) -> str:
    """Fungsi murni. aktif = ada pekerjaan indeks berjalan atau antre untuk berkas ini."""
    if aktif:
        return "memproses"
    if chunk == 0:
        return "gagal" if m.get("galat") else "menunggu"
    diunggah, diindeks = m.get("diunggah"), m.get("diindeks")
    if diunggah and (not diindeks or diunggah > diindeks):
        return "menunggu"                      # berkas diganti dan belum diindeks ulang
    return "terindeks"


def _dokumen(nama: str, disk: dict | None, stat: dict | None) -> dict:
    m = ds.meta(nama)
    chunk = (stat or {}).get("chunk", 0)
    halaman = ds.jumlah_halaman(nama, disk) if disk else ((stat or {}).get("halaman_maks") or None)
    return {
        "id": nama, "nama": nama, "tahun": ds.tahun_dari_nama(nama) or None,
        "ukuran_kb": round(disk["ukuran"] / 1024) if disk else 0,
        "halaman": halaman, "chunk": chunk,
        "status": tentukan_status(chunk, m, ij.sedang_diproses(nama) is not None),
        "diunggah": m.get("diunggah") or (_iso(disk["mtime"]) if disk else None),
        "diindeks": m.get("diindeks"), "galat": m.get("galat"),
    }


def _semua_dokumen() -> list:
    disk = ds.daftar_berkas()
    stat = _milvus(ma.statistik)
    nama = sorted(set(disk) | set(stat))
    return [_dokumen(n, disk.get(n), stat.get(n)) for n in nama]


def _satu_dokumen(nama: str) -> dict:
    disk = ds.daftar_berkas().get(nama)
    chunk = _milvus(ma.hitung, nama)
    return _dokumen(nama, disk, {"chunk": chunk} if chunk else None)


# ------------------------------------------------------------------ ringkasan
def _bagian_milvus():
    try:
        dok = _semua_dokumen()
        return ({"dokumen": len(dok), "terindeks": sum(d["status"] == "terindeks" for d in dok), "chunk": sum(d["chunk"] for d in dok)},
                {"nama": "Milvus", "ok": True, "ket": f"koleksi {ma.COLLECTION}"})
    except HTTPException as e:
        return {}, {"nama": "Milvus", "ok": False, "ket": str(e.detail)[:140]}


def _bagian_db():
    try:
        n_rel, n_baris, n_baca = db_admin.ringkasan()
    except db_admin.DbGalat as e:
        return {}, {"nama": "Database NusaNet", "ok": False, "ket": str(e)[:140]}
    if n_baca == 0:
        ket = "terhubung, tetapi tidak ada tabel atau view yang bisa dibaca (lihat Dashboard > Database)"
        return {"tabel": n_rel, "baris_db": n_baris}, {"nama": "Database NusaNet", "ok": False, "ket": ket}
    return ({"tabel": n_rel, "baris_db": n_baris},
            {"nama": "Database NusaNet", "ok": True, "ket": f"{n_baca} dari {n_rel} tabel dan view bisa dibaca"})


@router.get("/ringkasan")
def ringkasan():
    out = {"dokumen": 0, "terindeks": 0, "chunk": 0, "tabel": 0, "baris_db": 0, "layanan": [], "aktivitas": ds.aktivitas()}
    with ThreadPoolExecutor(max_workers=2) as ex:            # Milvus dan database dijalankan bersamaan
        f_m, f_d = ex.submit(_bagian_milvus), ex.submit(_bagian_db)
        (u_m, l_m), (u_d, l_d) = f_m.result(), f_d.result()
    out.update(u_m)
    out.update(u_d)
    lay = out["layanan"]
    lay += [l_m, l_d]
    pakai_v2 = os.getenv("VECTORSTORE", "v1").strip().lower() == "v2"
    lay.append({"nama": "Koleksi untuk chat", "ok": pakai_v2,
                "ket": "v2, sama dengan yang dikelola dashboard" if pakai_v2 else "chat masih memakai v1; dokumen yang diindeks di sini belum terbaca chat (set VECTORSTORE=v2)"})
    for nama, env in (("Model Qwen", "QWEN_API_KEY"), ("Pencarian web", "TAVILY_API_KEY")):
        lay.append({"nama": nama, "ok": None, "ket": "kunci terisi, koneksi belum diperiksa" if os.getenv(env) else f"{env} belum diisi"})
    return out


# ------------------------------------------------------------------ analisis
@router.get("/analisis")
def analisis_data(paksa: bool = False):
    try:
        return analisis.hitung(paksa=paksa)
    except db_admin.DbGalat as e:
        raise HTTPException(503, str(e))
    except Exception as e:
        raise HTTPException(503, f"Analisis gagal ({type(e).__name__}): {str(e)[:140]}")


@router.post("/analisis/ringkasan")
def analisis_ringkasan(ulang: bool = False):
    """Ringkasan eksekutif oleh model. Hasil disimpan per isi data, jadi data yang sama tidak memanggil model lagi."""
    try:
        return analisis.ringkasan_eksekutif(ulang=ulang)
    except PermissionError as e:
        raise HTTPException(429, str(e))
    except db_admin.DbGalat as e:
        raise HTTPException(503, str(e))
    except Exception as e:
        raise HTTPException(502, f"Model tidak dapat menyusun ringkasan ({type(e).__name__}): {str(e)[:140]}")


# ------------------------------------------------------------------ database
@router.get("/db/tabel")
def db_tabel():
    return _db(db_admin.daftar_tabel)


@router.get("/db/diagnosa")
def db_diagnosa():
    return _db(db_admin.diagnosa)


@router.get("/db/tabel/{nama}")
def db_detail(nama: str):
    return _db(db_admin.detail_tabel, nama)


@router.get("/db/tabel/{nama}/baris")
def db_baris(nama: str, hal: int = 1, per: int = 25, cari: str = "", urut: str = "", arah: str = "asc"):
    return _db(db_admin.baris_tabel, nama, hal, per, cari, urut, arah)


# ------------------------------------------------------------------ dokumen
@router.get("/dokumen")
def dokumen_daftar():
    return _semua_dokumen()


@router.get("/dokumen/{nama}/potongan")
def dokumen_potongan(nama: str, hal: int = 1, per: int = 8, cari: str = ""):
    semua = _milvus(ma.potongan, nama)
    q = cari.strip().lower()
    if q:
        semua = [p for p in semua if q in p["teks"].lower()]
    per = max(1, min(per, 50))
    hal = max(1, hal)
    return {"total": len(semua), "hal": hal, "per": per, "item": semua[(hal - 1) * per: hal * per]}


@router.post("/dokumen", dependencies=[Depends(periksa_admin)])
def dokumen_unggah(berkas: UploadFile = File(...), tahun: int | None = Form(default=None), indeks: bool = Form(default=True)):
    try:
        nama = ds.nama_aman(berkas.filename or "", tahun)
    except ValueError as e:
        raise HTTPException(422, str(e))
    if ij.sedang_diproses(nama):
        raise HTTPException(409, f"{nama} sedang diindeks. Tunggu sampai selesai.")
    ds.SOURCE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = ds.SOURCE_DIR / f".unggah-{uuid.uuid4().hex[:8]}.tmp"
    batas, total, kepala = MAKS_UNGGAH_MB * 1048576, 0, b""
    try:
        with open(tmp, "wb") as f:
            while True:
                blok = berkas.file.read(1048576)
                if not blok:
                    break
                if not kepala:
                    kepala = blok[:5]
                total += len(blok)
                if total > batas:
                    raise HTTPException(413, f"Berkas lebih dari {MAKS_UNGGAH_MB} MB.")
                f.write(blok)
        if kepala != b"%PDF-":
            raise HTTPException(422, "Isi berkas bukan PDF.")
        os.replace(tmp, ds.SOURCE_DIR / nama)
    finally:
        if tmp.exists():
            tmp.unlink()
    ds.tandai_unggah(nama)
    pid = ij.ajukan(nama) if indeks else None
    return {"dokumen": _satu_dokumen(nama), "pekerjaan_id": pid}


@router.post("/dokumen/{nama}/indeks", dependencies=[Depends(periksa_admin)])
def dokumen_indeks(nama: str):
    if not ds.nama_valid(nama):
        raise HTTPException(400, "Nama berkas tidak valid.")
    if not ds.path_berkas(nama).is_file():
        raise HTTPException(404, "Berkas PDF tidak ada di server (hanya potongannya yang tersisa di Milvus).")
    return {"pekerjaan_id": ij.ajukan(nama)}


@router.get("/pekerjaan/{pid}")
def pekerjaan(pid: str):
    j = ij.ambil(pid)
    if not j:
        raise HTTPException(404, "Pekerjaan tidak ditemukan (server mungkin dimulai ulang).")
    return j


@router.delete("/dokumen/{nama}", dependencies=[Depends(periksa_admin)])
def dokumen_hapus(nama: str):
    if not ds.nama_valid(nama):
        raise HTTPException(400, "Nama berkas tidak valid.")
    if ij.sedang_diproses(nama):
        raise HTTPException(409, f"{nama} sedang diindeks. Tunggu sampai selesai.")
    _milvus(ma.hapus, nama)
    f = ds.path_berkas(nama)
    if f.is_file():
        f.unlink()
    ds.hapus_meta(nama)
    return {"ok": True}
