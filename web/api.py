"""Backend web demo RAG chatbot PLN ICON Plus.

Menjalankan agent yang sudah ada (document_chatbot.get_agent) dan mengalirkan prosesnya ke UI lewat SSE:
  langkah   -> status singkat ("Memilih sumber...", "Sumber: Database")
  rute      -> db | dokumen | web | ditolak
  sql       -> query yang ditulis agent
  tabel     -> hasil query (kolom + baris)
  sumber    -> daftar berkas atau URL sumber
  token     -> potongan teks jawaban
  ulang_teks-> hapus teks yang sudah mengalir (bila ternyata itu langkah pemanggilan tool)
  jawaban   -> teks jawaban final
  selesai   -> ringkasan (detik, trace_id, id_pesan)
  galat     -> pesan galat yang ramah

Jalankan (dari folder proyek rag-mcp):  uvicorn web.api:app --host 0.0.0.0 --port 8000
Variabel lingkungan: lihat README_WEB.md
"""
import asyncio
import importlib
import inspect
import json
import logging
import os
import re
import time
import uuid
from collections import defaultdict, deque
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from web.akses import ACCESS_CODE, periksa_kode
from web.dashboard import router as router_dashboard
from alat_konteks import ALAT_PERMINTAAN

log = logging.getLogger("web")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

AGENT_MODUL = os.getenv("AGENT_MODUL", "document_chatbot:get_agent")     # "modul:fungsi"
RATE_PER_MENIT = int(os.getenv("RATE_PER_MENIT", "8"))
MAKS_PARALEL = int(os.getenv("MAKS_PARALEL", "2"))
BATAS_DETIK = float(os.getenv("BATAS_DETIK", "240"))
MAKS_RIWAYAT = int(os.getenv("MAKS_RIWAYAT", "8"))
DATA_DIR = Path(os.getenv("DATA_DIR", "data"))
DIST = Path(os.getenv("FRONTEND_DIST", "frontend/dist"))

CONTOH = [
    {"teks": "Berapa jumlah pelanggan aktif di Surabaya?", "jenis": "db"},
    {"teks": "Insiden jaringan tingkat kritis apa yang terjadi pada Maret 2026?", "jenis": "db"},
    {"teks": "Berapa Laba Usaha PLN ICON Plus pada tahun 2022?", "jenis": "dokumen"},
    {"teks": "Berapa EBITDA absolut PLN ICON Plus pada tahun 2024?", "jenis": "dokumen"},
    {"teks": "Apa berita terbaru tentang PLN ICON Plus?", "jenis": "web"},
    {"teks": "Siapa direktur utama PLN ICON Plus saat ini?", "jenis": "web"},
]

app = FastAPI(title="RAG PLN ICON Plus (demo)", docs_url=None, redoc_url=None)
app.include_router(router_dashboard)          # harus sebelum rute catch-all berkas statis di bawah


@app.on_event("startup")
def _panaskan_dashboard():
    """Isi cache Milvus dan katalog database di latar, supaya kunjungan pertama ke dashboard tidak menunggu."""
    import threading
    from web import db_admin, milvus_admin

    def kerja():
        if os.getenv("MILVUS_URI"):
            milvus_admin.panaskan()
        if os.getenv("NUSANET_DSN"):
            db_admin.panaskan()
            from web import analisis
            analisis.panaskan()
    threading.Thread(target=kerja, daemon=True, name="panaskan-dashboard").start()
_sem = asyncio.Semaphore(MAKS_PARALEL)
_riwayat_ip = defaultdict(deque)
_agent = None
_agent_lock = asyncio.Lock()


# ------------------------------------------------------------------ akses
def periksa_laju(request: Request):
    ip = request.client.host if request.client else "?"      # uvicorn --proxy-headers sudah memulihkan IP asli dari proxy tepercaya; header mentah bisa dipalsukan
    q = _riwayat_ip[ip]
    sekarang = time.time()
    while q and sekarang - q[0] > 60:
        q.popleft()
    if len(q) >= RATE_PER_MENIT:
        raise HTTPException(status_code=429, detail="Terlalu banyak permintaan. Tunggu sebentar lalu coba lagi.")
    q.append(sekarang)


# ------------------------------------------------------------------ agent
async def dapatkan_agent():
    global _agent
    async with _agent_lock:
        if _agent is None:
            nama_modul, nama_fungsi = AGENT_MODUL.split(":")
            fn = getattr(importlib.import_module(nama_modul), nama_fungsi)
            hasil = fn()
            _agent = await hasil if inspect.isawaitable(hasil) else hasil
            log.info("agent siap (%s)", AGENT_MODUL)
    return _agent


def buat_handler():
    try:
        from langfuse.langchain import CallbackHandler
        return CallbackHandler()
    except Exception as e:                      # Langfuse tidak wajib
        log.warning("Langfuse tidak aktif: %s", e)
        return None


# ------------------------------------------------------------------ penguraian
def teks_dari(isi) -> str:
    """Isi pesan LangChain (str atau daftar blok) -> teks."""
    if isi is None:
        return ""
    if isinstance(isi, str):
        return isi
    if isinstance(isi, list):
        return "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in isi)
    return str(isi)


def baca_hasil_tool(nama: str, isi) -> dict:
    """Hasil tool -> event UI. Mengembalikan dict berisi kunci: rute, sumber, tabel, galat (sebagian bisa tidak ada)."""
    t = teks_dari(isi).strip()
    out = {}
    if nama == "jalankan_sql":
        if t.startswith("[SQL"):
            out["galat_sql"] = t
            return out
        baris = [b for b in t.split("\n") if b.strip()]
        dipotong = any(b.startswith("(dipotong") for b in baris)
        baris = [b for b in baris if not b.startswith("(dipotong") and b != "(0 baris)"]
        if baris:
            out["tabel"] = {"kolom": [c.strip() for c in baris[0].split(" | ")],
                            "baris": [[c.strip() for c in b.split(" | ")] for b in baris[1:]],
                            "dipotong": dipotong}
        return out
    # cari_dokumen (pintu masuk router)
    if t.startswith("[LUAR CAKUPAN]"):
        out["rute"] = "ditolak"
    elif "[Sumber web:" in t:
        out["rute"] = "web"
        out["sumber"] = list(dict.fromkeys(re.findall(r"\[Sumber web: (\S+?)\]", t)))
    elif t.startswith("[Sumber: database NusaNet"):
        out["rute"] = "db"
    elif "[Sumber:" in t:
        out["rute"] = "dokumen"
        out["sumber"] = list(dict.fromkeys(s for s in re.findall(r"\[Sumber: ([^\]]+)\]", t) if "NusaNet" not in s))
    elif t.startswith("[Sumber '"):
        m = re.match(r"\[Sumber '(\w+)'", t)
        out["rute"] = m.group(1) if m else "dokumen"
        out["kosong"] = True
    return out


async def _aliran_mentah(agent, inp, cfg):
    """Alirkan (mode, data). Coba 'updates'+'messages' (token mengalir); kalau stream_mode ganda tidak didukung
    (dan belum ada keluaran), ulangi dengan 'updates' saja."""
    mulai = False
    try:
        async for item in agent.astream(inp, cfg, stream_mode=["updates", "messages"]):
            mulai = True
            yield item
        return
    except (TypeError, ValueError) as e:
        if mulai or "stream_mode" not in str(e):
            raise
        log.warning("stream_mode ganda tidak didukung (%s); memakai 'updates' saja", e)
    async for data in agent.astream(inp, cfg, stream_mode="updates"):
        yield ("updates", data)


async def alur_agent(pesan: str, riwayat: list, handler, alat: tuple = ()):
    """Generator event (nama, data). Tidak menyentuh HTTP.
    alat: sumber yang dipilih pengguna; dibaca oleh wrapper tool cari_dokumen lewat ContextVar."""
    ALAT_PERMINTAAN.set(tuple(alat))
    agent = await dapatkan_agent()
    inp = {"messages": [(r["peran_llm"], r["teks"]) for r in riwayat] + [("user", pesan)]}
    cfg = {"callbacks": [handler]} if handler else {}
    ditunda, buffer, jawaban, n_tool = {}, "", "", 0
    rute, ada_hasil_tool = None, False
    yield "langkah", {"teks": "Memilih sumber informasi..."}
    async for mode, data in _aliran_mentah(agent, inp, cfg):
        if mode == "messages":
            potongan, _meta = data
            if getattr(potongan, "tool_call_chunks", None):
                continue
            if type(potongan).__name__ not in ("AIMessageChunk", "AIMessage"):
                continue
            t = teks_dari(potongan.content)
            if t:
                buffer += t
                yield "token", {"teks": t}
            continue
        for _node, upd in (data or {}).items():
            for m in (upd or {}).get("messages", []) or []:
                tipe = getattr(m, "type", "")
                if tipe == "ai" and getattr(m, "tool_calls", None):
                    if buffer:
                        yield "ulang_teks", {}
                        buffer = ""
                    for tc in m.tool_calls:
                        ditunda[tc["id"]] = tc
                        n_tool += 1
                        if tc["name"] == "jalankan_sql":
                            sql = (tc.get("args") or {}).get("sql", "")
                            yield "langkah", {"teks": "Menjalankan query ke database..."}
                            yield "sql", {"teks": sql}
                        else:
                            yield "langkah", {"teks": "Mencari di sumber data..."}
                elif tipe == "tool":
                    tc = ditunda.get(getattr(m, "tool_call_id", ""), {})
                    h = baca_hasil_tool(tc.get("name", getattr(m, "name", "")), m.content)
                    ada_hasil_tool = True
                    if "rute" in h:
                        rute = h["rute"]
                        yield "rute", {"rute": h["rute"]}
                        nama = {"db": "Database", "dokumen": "Laporan tahunan", "web": "Web", "ditolak": "Di luar cakupan"}
                        yield "langkah", {"teks": f"Sumber: {nama.get(h['rute'], h['rute'])}"}
                    if h.get("sumber"):
                        yield "sumber", {"daftar": h["sumber"]}
                    if h.get("tabel"):
                        yield "tabel", h["tabel"]
                    if h.get("galat_sql"):
                        yield "langkah", {"teks": "Query ditolak atau gagal, agent mencoba lagi"}
                    yield "langkah", {"teks": "Menyusun jawaban..."}
                elif tipe == "ai":
                    jawaban = teks_dari(m.content).strip()
    jawaban = jawaban or buffer.strip()
    yield "jawaban", {"teks": jawaban}
    yield "ringkas", {"rute": rute, "jumlah_tool": n_tool, "dari_tool": ada_hasil_tool,
                      "trace_id": getattr(handler, "last_trace_id", None) if handler else None}


# ------------------------------------------------------------------ SSE
def sse(nama: str, data: dict) -> str:
    return f"event: {nama}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


class Riwayat(BaseModel):
    peran: str
    teks: str = Field(max_length=6000)


class PermintaanChat(BaseModel):
    pesan: str = Field(min_length=1, max_length=2000)
    riwayat: list[Riwayat] = []
    alat: list[str] = Field(default_factory=list, max_length=3)      # subset dari db, dokumen, web; kosong = otomatis


def ramah(e: Exception) -> str:
    n = type(e).__name__
    if "Timeout" in n:
        return "Server model sedang lambat dan tidak membalas tepat waktu. Silakan coba lagi sebentar lagi."
    if "Connection" in n:
        return "Tidak dapat menghubungi salah satu layanan (model, database, atau pencarian). Silakan coba lagi."
    return "Terjadi kesalahan saat memproses pertanyaan. Silakan coba lagi."


@app.post("/api/chat", dependencies=[Depends(periksa_kode), Depends(periksa_laju)])
async def chat(req: PermintaanChat, request: Request):
    riwayat = []
    for r in req.riwayat[-MAKS_RIWAYAT:]:
        if r.peran in ("user", "asisten") and r.teks.strip():
            riwayat.append({"peran_llm": "user" if r.peran == "user" else "assistant", "teks": r.teks})
    id_pesan = uuid.uuid4().hex[:12]
    alat = tuple(dict.fromkeys(a for a in req.alat if a in ("db", "dokumen", "web")))
    antrean: asyncio.Queue = asyncio.Queue()

    async def produsen():
        t0 = time.time()

        async def kerja():
            handler = buat_handler()
            async for nama, data in alur_agent(req.pesan, riwayat, handler, alat):
                if nama == "ringkas":
                    data = {**data, "detik": round(time.time() - t0, 1), "id_pesan": id_pesan}
                    await antrean.put(("selesai", data))
                else:
                    await antrean.put((nama, data))

        try:
            if _sem.locked():
                await antrean.put(("langkah", {"teks": "Menunggu giliran (server sedang sibuk)..."}))
            async with _sem:
                await asyncio.wait_for(kerja(), BATAS_DETIK)
        except asyncio.TimeoutError:
            await antrean.put(("galat", {"teks": "Pemrosesan melewati batas waktu. Silakan coba pertanyaan yang lebih singkat atau ulangi."}))
        except asyncio.CancelledError:
            raise
        except Exception as e:
            log.exception("gagal memproses pesan")
            await antrean.put(("galat", {"teks": ramah(e)}))
        finally:
            await antrean.put(("_akhir", {}))

    async def aliran():
        tugas = asyncio.create_task(produsen())
        try:
            while True:
                try:
                    nama, data = await asyncio.wait_for(antrean.get(), timeout=10)
                except asyncio.TimeoutError:
                    if await request.is_disconnected():
                        break
                    yield ": ping\n\n"                      # jaga koneksi tetap hidup lewat proxy
                    continue
                if nama == "_akhir":
                    break
                yield sse(nama, data)
        finally:
            tugas.cancel()

    return StreamingResponse(aliran(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ------------------------------------------------------------------ umpan balik, info, kesehatan
class Umpan(BaseModel):
    id_pesan: str = ""
    trace_id: str | None = None
    nilai: int = Field(ge=-1, le=1)
    komentar: str = Field(default="", max_length=1000)
    pertanyaan: str = Field(default="", max_length=2000)
    jawaban: str = Field(default="", max_length=8000)
    rute: str | None = None


@app.post("/api/feedback", dependencies=[Depends(periksa_kode)])
async def feedback(u: Umpan):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    baris = {**u.model_dump(), "waktu": time.strftime("%Y-%m-%d %H:%M:%S")}
    with open(DATA_DIR / "feedback.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(baris, ensure_ascii=False) + "\n")
    terkirim = False
    if u.trace_id:
        try:
            from langfuse import get_client
            get_client().create_score(trace_id=u.trace_id, name="user-feedback", value=float(u.nilai),
                                      comment=u.komentar or None)
            terkirim = True
        except Exception as e:
            log.warning("skor Langfuse gagal: %s", e)
    return {"ok": True, "langfuse": terkirim}


@app.get("/api/info")
async def info():
    return {"perlu_kode": bool(ACCESS_CODE), "contoh": CONTOH,
            "mode": "router" if os.getenv("ROUTER", "0") == "1" else "dokumen_saja",
            "maks_riwayat": MAKS_RIWAYAT, "vectorstore": os.getenv("VECTORSTORE", "v1")}


@app.get("/api/cek", dependencies=[Depends(periksa_kode)])
async def cek():
    return {"ok": True}


@app.get("/api/health")
async def health():
    return {"status": "ok", "agent_siap": _agent is not None}


# ------------------------------------------------------------------ berkas statis (React hasil build)
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{jalur:path}")
    async def spa(jalur: str):
        if jalur.startswith("api/"):
            raise HTTPException(status_code=404)
        akar = DIST.resolve()
        f = (akar / jalur).resolve()
        aman = bool(jalur) and f.is_file() and akar in f.parents          # cegah ../ keluar dari folder dist
        return FileResponse(f if aman else akar / "index.html")
