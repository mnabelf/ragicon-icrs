import os
import sys
import time
import requests

JEV_URL = "https://openrouter.ai/api/v1/systemone"
JEV_MODEL = os.getenv("JEV_MODEL", "jev-1.13")
JEV_TIMEOUT = float(os.getenv("JEV_TIMEOUT", "10"))
JEV_ENABLED = os.getenv("JEV_RERANK", "on").lower() == "on"
LEVELS = ["Tidak relevan", "Agak relevan", "Sangat relevan"]


def _log(pesan: str) -> None:
    print(f"[jev] {pesan}", file=sys.stderr, flush=True)


def skor_chunks(query: str, chunks: list[str]):
    """Panggil Jev. Mengembalikan (skor, info). skor = None kalau gagal."""
    info = {"ok": False, "detik": None, "biaya": None, "error": None}
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        info["error"] = "OPENROUTER_API_KEY kosong"
        return None, info

    state = {"pertanyaan_user": query}
    questions = {}
    for i, teks in enumerate(chunks, start=1):
        state[f"chunk_{i}"] = teks
        questions[f"s{i}"] = {
            "type": "score",
            "instructions": (
                f"Seberapa relevan 'chunk_{i}' dalam state untuk menjawab "
                f"'pertanyaan_user' dalam state?"
            ),
            "criteria": LEVELS,
        }

    t0 = time.time()
    try:
        resp = requests.post(
            JEV_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            json={"model": JEV_MODEL, "state": state, "questions": questions},
            timeout=JEV_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        skor = [float(data["answers"][f"s{i}"]["score"]) for i in range(1, len(chunks) + 1)]
    except Exception as e:
        info["error"] = type(e).__name__
        info["detik"] = round(time.time() - t0, 2)
        return None, info

    info.update(ok=True, detik=round(time.time() - t0, 2),
                biaya=(data.get("usage") or {}).get("cost"))
    return skor, info


def urutan_dari_skor(skor: list[float]) -> list[int]:
    # skor tertinggi dulu; kalau seri, ikut urutan Milvus
    return sorted(range(len(skor)), key=lambda k: (-skor[k], k))


def rerank(query: str, chunks: list[str], top_n: int = 3) -> list[int]:
    """Indeks chunk terbaik (maks top_n). Kalau Jev mati atau gagal, urutan Milvus."""
    urutan_asli = list(range(len(chunks)))[:top_n]
    if not JEV_ENABLED or len(chunks) <= 1:
        return urutan_asli
    skor, info = skor_chunks(query, chunks)
    if skor is None:
        _log(f"gagal ({info['error']}), pakai urutan Milvus")
        return urutan_asli
    _log(f"{info['detik']:.2f}s biaya={info['biaya']} skor={[round(s, 2) for s in skor]}")
    return urutan_dari_skor(skor)[:top_n]