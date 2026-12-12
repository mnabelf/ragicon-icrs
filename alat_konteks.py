"""Menyalurkan pilihan sumber pengguna (chip di UI) dari API ke tool cari_dokumen di server MCP.

API mengisi ALAT_PERMINTAAN untuk setiap permintaan chat. bungkus_alat() membungkus tool cari_dokumen yang dimuat dari MCP
sehingga argumen `izin` selalu diisi dari ContextVar ini, bukan oleh LLM. Bila pilihan kosong (Otomatis), izin dikosongkan
supaya LLM tidak bisa mengisinya sendiri."""
import sys
from contextvars import ContextVar

ALAT_PERMINTAAN: ContextVar = ContextVar("alat_permintaan", default=())


def _punya_izin(tool) -> bool:
    skema = getattr(tool, "args_schema", None)
    if isinstance(skema, dict):
        return "izin" in (skema.get("properties") or {})
    return "izin" in (getattr(skema, "model_fields", None) or {})


def bungkus_alat(tools):
    hasil = []
    for t in tools:
        asli = getattr(t, "coroutine", None)
        if getattr(t, "name", "") != "cari_dokumen" or asli is None or not _punya_izin(t):
            hasil.append(t)
            continue

        async def suntik(*a, _asli=asli, **kw):
            kw["izin"] = ",".join(ALAT_PERMINTAAN.get())
            return await _asli(*a, **kw)

        try:
            hasil.append(t.model_copy(update={"coroutine": suntik}))
        except Exception as e:                        # versi LangChain berbeda: jangan memutus agent
            print(f"[alat] tool {t.name} tidak dibungkus ({type(e).__name__}: {e}); pilihan sumber tidak berlaku",
                  file=sys.stderr, flush=True)
            hasil.append(t)
    return hasil
