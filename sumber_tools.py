"""Dispatcher sumber data dengan cakupan KETAT: hanya pertanyaan terkait PT Indonesia Comnets Plus.

Router Jev memberi skor untuk tiga sumber (db, dokumen, web). Keputusan akhir (fungsi `putuskan`):
  1. sumber pertama menurut prioritas (db, dokumen, web) yang skornya >= ROUTER_AMBANG menang;
  2. kalau tidak ada yang mencapai ambang tetapi skor tertinggi >= ROUTER_MIN, sumber berskor tertinggi dipakai;
  3. kalau semua skor < ROUTER_MIN -> 'luar_cakupan' (ditolak; TIDAK ADA jalur 'jawab dari pengetahuan umum');
  4. rute web hanya sah bila pertanyaan menyebut perusahaan (gerbang istilah); kalau tidak -> 'luar_cakupan'.
Hasil web juga disaring: hanya yang memuat istilah perusahaan.
"""
import os
import re
import time

ALIAS = {
    "dokumen": "dokumen", "milvus": "dokumen", "doc": "dokumen", "docs": "dokumen",
    "db": "db", "database": "db", "sql": "db", "postgres": "db",
    "web": "web", "websearch": "web", "web_search": "web", "internet": "web",
    # label lama 'tanpa' kini berarti ditolak
    "tanpa": "luar_cakupan", "none": "luar_cakupan", "langsung": "luar_cakupan", "luar_cakupan": "luar_cakupan",
}
PRIORITAS = ("db", "dokumen", "web")             # urutan prioritas dari mentor
AMBANG = float(os.getenv("ROUTER_AMBANG", "1.2"))
RMIN = float(os.getenv("ROUTER_MIN", os.getenv("ROUTER_TANPA_MIN", "0.3")))
ROUTER_TIMEOUT = float(os.getenv("ROUTER_TIMEOUT", "8"))   # normalnya 1-2 detik

PESAN_TOLAK = ("Maaf, pertanyaan itu di luar cakupan saya. Saya hanya dapat membantu pertanyaan seputar "
               "PT Indonesia Comnets Plus (PLN ICON Plus): laporan tahunan dan keuangan, data pelanggan dan jaringan, "
               "serta informasi publik tentang perusahaan.")
KUNCI_TOLAK = ["di luar cakupan", "hanya dapat membantu", "tidak dapat membantu", "tidak bisa membantu", "tidak terkait"]

ISTILAH = [r"icon\s*\+", r"icon\s*plus", r"iconnet", r"icon\s*pln", r"iconpln", r"iconvest", r"icongreen",
           r"comnets", r"nusanet", r"pln\s+icon"]
ISTILAH += [x.strip() for x in os.getenv("ISTILAH_TAMBAHAN", "").split(",") if x.strip()]
_RE_ISTILAH = re.compile("|".join(ISTILAH), re.I)
EXCLUDE_WEB = ["instagram.com", "youtube.com", "tiktok.com", "facebook.com", "x.com", "twitter.com", "pinterest.com"]


def terkait_perusahaan(teks: str) -> bool:
    return bool(_RE_ISTILAH.search(teks or ""))


# ---------------------------------------------------------------- tool: web
def cari_web(query: str, n: int = 6) -> str:
    """Tavily. Hanya hasil yang memuat istilah perusahaan yang dikembalikan."""
    import requests
    key = os.getenv("TAVILY_API_KEY")
    if not key:
        raise RuntimeError("TAVILY_API_KEY belum diisi")
    if not terkait_perusahaan(query):
        query += " PLN ICON Plus"
    payload = {"api_key": key, "query": query, "max_results": n}
    r = requests.post("https://api.tavily.com/search", timeout=15, json={**payload, "exclude_domains": EXCLUDE_WEB})
    if r.status_code == 400:                              # jaga-jaga bila parameter ditolak
        r = requests.post("https://api.tavily.com/search", timeout=15, json=payload)
    r.raise_for_status()
    hasil = [(x.get("title", ""), x.get("url", ""), x.get("content", "")) for x in r.json().get("results", [])]
    hasil = [h for h in hasil if terkait_perusahaan(" ".join(h)) and not any(d in h[1] for d in EXCLUDE_WEB)]
    if not hasil:
        return ""
    return "\n\n".join(f"[Sumber web: {u}]\n{j}\n{b[:600]}" for j, u, b in hasil)


# ---------------------------------------------------------- tool: dokumen
def cari_dokumen_milvus(query: str) -> str:
    from vectorstore_pilih import get_retrieve
    retrieve = get_retrieve()
    from jev_rerank import rerank
    from query_keuangan import retrieve_gabung
    pool = int(os.getenv("RERANK_POOL", "60"))
    top = int(os.getenv("RERANK_TOP", "5"))
    kandidat, q_jev = retrieve_gabung(retrieve, query, pool)
    urutan = rerank(q_jev, [h["teks"] for h in kandidat], top_n=top)
    return "\n\n".join(f"[Sumber: {kandidat[i]['sumber']}]\n{kandidat[i]['teks']}" for i in urutan)


# ------------------------------------------------------------- tool: db
def cari_db(query: str) -> str:
    """Router memilih db: kembalikan skema + petunjuk. Agent menulis SQL lalu memanggil tool jalankan_sql."""
    if os.getenv("DB_SIAP", "0") != "1":
        return ""
    from db_tools import skema_ringkas
    return ("[Sumber: database NusaNet (PostgreSQL, hanya-baca, data fiktif)]\n"
            "Tulis SATU query SELECT untuk menjawab pertanyaan, lalu panggil tool jalankan_sql. "
            "Jawab hanya dari hasil query. Tanggal terakhir data: 2026-11-13.\n\n" + skema_ringkas())


TOOLS = {"dokumen": cari_dokumen_milvus, "web": cari_web, "db": cari_db}


# ------------------------------------------------------- keputusan rute
def putuskan(skor: dict, pertanyaan: str, ambang: float = None, rmin: float = None) -> str:
    """Fungsi murni: skor tiga sumber + teks pertanyaan -> db | dokumen | web | luar_cakupan."""
    ambang = AMBANG if ambang is None else ambang
    rmin = RMIN if rmin is None else rmin
    sumber = next((s for s in PRIORITAS if skor.get(s, 0) >= ambang), None)
    if sumber is None:
        if not skor or max(skor.get(s, 0) for s in PRIORITAS) < rmin:
            return "luar_cakupan"
        sumber = max(PRIORITAS, key=lambda s: skor.get(s, -1))
    if sumber == "web" and not terkait_perusahaan(pertanyaan):
        return "luar_cakupan"
    return sumber


# ------------------------------------------------------- adaptor router Jev
_TERAKHIR = {}   # skor sumber dari panggilan router terakhir


def _skor_dari_dict(d: dict):
    skor = {}
    for k, v in d.items():
        s = ALIAS.get(str(k).lower())
        if s in PRIORITAS and isinstance(v, (int, float)) and not isinstance(v, bool):
            skor[s] = float(v)
    return skor or None


def _ekstrak(hasil):
    """Keluaran router_jev -> (skor dict | None, label | None). Lempar ValueError bila tidak dikenali."""
    asli = hasil
    if isinstance(hasil, (tuple, list)):
        for x in hasil:
            if isinstance(x, dict) and _skor_dari_dict(x):
                return _skor_dari_dict(x), None
        for x in hasil:
            if isinstance(x, str) and x.strip():
                hasil = x
                break
        else:
            raise ValueError(f"tuple/list tanpa skor atau teks: {asli!r:.200}")
    if isinstance(hasil, dict):
        skor = _skor_dari_dict(hasil)
        if not skor:
            raise ValueError(f"dict tanpa skor sumber: {hasil!r:.200}")
        return skor, None
    if not isinstance(hasil, str):
        for attr in ("skor", "skors", "sumber", "pilihan", "label", "keputusan"):
            v = getattr(hasil, attr, None)
            if isinstance(v, (str, dict)) and v:
                return _ekstrak(v)
        raise ValueError(f"objek tidak dikenali: {type(hasil).__name__}")
    s = ALIAS.get(hasil.strip().lower())
    if s is None:
        raise ValueError(f"sumber tidak dikenal: {hasil!r}")
    return None, s


def pilih_sumber_default(pertanyaan: str) -> str:
    """Memanggil fungsi router di router_jev.py. Kalau namanya beda, ganti daftar NAMA."""
    import inspect
    import router_jev
    NAMA = ("pilih_sumber", "route", "rute", "klasifikasi", "klasifikasi_sumber", "skor_sumber", "router")
    for n in NAMA:
        f = getattr(router_jev, n, None)
        if callable(f):
            mentah = f(pertanyaan)
            try:
                skor, label = _ekstrak(mentah)
            except ValueError as e:
                raise ValueError(f"{n}() mengembalikan {type(mentah).__name__}: {e}") from None
            if skor:
                _TERAKHIR.update(skor)
                return putuskan(skor, pertanyaan)
            return "luar_cakupan" if (label == "web" and not terkait_perusahaan(pertanyaan)) else label
    ada = [(n, str(inspect.signature(f))) for n, f in inspect.getmembers(router_jev, inspect.isfunction)]
    raise RuntimeError(f"router_jev.py tidak punya fungsi {NAMA}. Fungsi yang ada: {ada}")


def _pilih_dengan_batas(pilih, pertanyaan):
    from concurrent.futures import ThreadPoolExecutor, TimeoutError as _TO
    ex = ThreadPoolExecutor(max_workers=1)
    try:
        return ex.submit(pilih, pertanyaan).result(timeout=ROUTER_TIMEOUT)
    except _TO:
        raise TimeoutError(f"router melewati {ROUTER_TIMEOUT:.0f}s")
    finally:
        ex.shutdown(wait=False)


def ambil_skor(pertanyaan: str, pilih=pilih_sumber_default):
    """Untuk benchmark: kembalikan (skor dict, detik, galat). Keputusan dihitung terpisah lewat putuskan()."""
    _TERAKHIR.clear()
    t0 = time.time()
    galat = ""
    try:
        _pilih_dengan_batas(pilih, pertanyaan)
    except Exception as e:
        galat = f"{type(e).__name__}: {e}"
    return dict(_TERAKHIR), round(time.time() - t0, 2), galat


# --------------------------------------------------------------- dispatcher
def pesan_tolak_untuk_agent() -> str:
    return ("[LUAR CAKUPAN] Pertanyaan ini tidak terkait PT Indonesia Comnets Plus. Balas HANYA dengan kalimat berikut, "
            "tanpa tambahan, tanpa menjawab pertanyaannya:\n" + PESAN_TOLAK)


def batasi_ke_izin(sumber: str, skor: dict, izin: set) -> str:
    """Pilihan pengguna (izin) membatasi hasil router. Fungsi murni.
    - cakupan tetap dijaga: bila semua skor di bawah RMIN, tetap 'luar_cakupan';
    - sumber dipilih dari izin saja: skor tertinggi, seri dimenangkan urutan PRIORITAS;
    - tanpa skor (router gagal atau hanya memberi label): pakai label bila diizinkan, selain itu sumber pertama di izin."""
    boleh = [s for s in PRIORITAS if s in izin]
    if not boleh:
        return sumber
    if skor:
        if max(skor.get(s, 0) for s in PRIORITAS) < RMIN:
            return "luar_cakupan"
        return max(boleh, key=lambda s: (skor.get(s, -1), -PRIORITAS.index(s)))
    if sumber == "luar_cakupan" or sumber in boleh:
        return sumber
    return boleh[0]


def cari_sumber(pertanyaan: str, pilih=pilih_sumber_default, tools=None, cadangan="dokumen", izin=None):
    """Kembalikan (sumber, teks, info). Router gagal/lambat -> cadangan (dokumen perusahaan).
    izin: himpunan sumber yang dipilih pengguna di UI (kosong/None/semua = otomatis)."""
    tools = tools or TOOLS
    izin = {s for s in (izin or ()) if s in PRIORITAS}
    if len(izin) >= len(PRIORITAS):
        izin = set()
    info = {"router_detik": 0.0, "tool_detik": 0.0, "fallback": "", "error": "", "skor": {}}
    _TERAKHIR.clear()
    t0 = time.time()
    try:
        sumber = _pilih_dengan_batas(pilih, pertanyaan)
    except Exception as e:
        sumber, info["fallback"] = cadangan, f"router: {type(e).__name__}: {e}"
    info["router_detik"] = round(time.time() - t0, 2)
    info["skor"] = {k: round(v, 2) for k, v in _TERAKHIR.items()}
    if izin:
        sumber = batasi_ke_izin(sumber, dict(_TERAKHIR), izin)
        info["izin"] = sorted(izin)

    if sumber == "luar_cakupan":
        return sumber, pesan_tolak_untuk_agent(), info

    t1 = time.time()
    try:
        teks = tools[sumber](pertanyaan)
    except Exception as e:
        teks, info["error"] = "", f"{type(e).__name__}: {e}"
    info["tool_detik"] = round(time.time() - t1, 2)

    if not teks:
        alasan = info["error"] or "hasil kosong"
        if sumber == "db" and os.getenv("DB_SIAP", "0") != "1":
            alasan = "database belum tersambung"
        teks = f"[Sumber '{sumber}' tidak memberi hasil: {alasan}. Katakan terus terang bahwa informasinya tidak ditemukan.]"
    return sumber, teks, info


def gerbang(pertanyaan: str):
    """Opsional, lapisan kedua SEBELUM Qwen. Kembalikan PESAN_TOLAK bila luar cakupan, selain itu None.
    Tempel di awal fungsi yang menerima pesan pengguna:  tolak = gerbang(pesan); if tolak: return tolak"""
    try:
        return PESAN_TOLAK if _pilih_dengan_batas(pilih_sumber_default, pertanyaan) == "luar_cakupan" else None
    except Exception:
        return None