import os
import time

import requests

JEV_URL = os.getenv("JEV_URL", "https://openrouter.ai/api/v1/systemone")
JEV_MODEL = os.getenv("JEV_MODEL", "jev-1.13")
URUTAN = ["db", "dokumen", "web"]            # urutan prioritas: DB > dokumen > web
LEVEL = ["Tidak cocok", "Cocok sebagian", "Sangat cocok"]
SUMBER = {
    "db": ("database operasional NusaNet (penyedia internet fiber): jumlah dan status pelanggan, paket, "
           "tagihan, pembayaran, tiket gangguan, insiden jaringan, site, teknisi, survei kepuasan"),
    "dokumen": ("Laporan Tahunan dan laporan keuangan PT Indonesia Comnets Plus / PLN ICON Plus / ICON+ "
                "tahun 2016-2025: pendapatan, laba, aset, ekuitas, EBITDA, RUPS, dividen, aksi korporasi, "
                "tata kelola"),
    "web": "informasi terkini atau eksternal di internet: kurs, harga saham, berita, cuaca, regulasi terbaru",
}


def skor_sumber(pertanyaan, timeout=15):
    """Satu panggilan Jev, tiga pertanyaan skor (satu per sumber). Mengembalikan (skor, info)."""
    key = os.getenv("JEV_API_KEY") or os.getenv("OPENROUTER_API_KEY")
    if not key:
        return None, {"error": "kunci kosong", "detik": 0.0, "biaya": None}
    questions = {
        f"s_{t}": {
            "type": "score",
            "instructions": (f"Seberapa cocok sumber data '{t}' untuk menjawab 'pertanyaan_user' dalam state? "
                             f"Sumber '{t}' berisi: {SUMBER[t]}. Beri 'Sangat cocok' hanya jika jawaban "
                             f"pertanyaan itu memang ada di sumber tersebut."),
            "criteria": LEVEL,
        }
        for t in URUTAN
    }
    t0 = time.time()
    try:
        r = requests.post(JEV_URL, headers={"Authorization": f"Bearer {key}"},
                          json={"model": JEV_MODEL, "state": {"pertanyaan_user": pertanyaan},
                                "questions": questions}, timeout=timeout)
        r.raise_for_status()
        data = r.json()
        skor = {t: float(data["answers"][f"s_{t}"]["score"]) for t in URUTAN}
    except Exception as e:
        return None, {"error": type(e).__name__, "detik": round(time.time() - t0, 2), "biaya": None}
    return skor, {"error": "", "detik": round(time.time() - t0, 2),
                  "biaya": (data.get("usage") or {}).get("cost")}


def pilih_prioritas(skor, ambang=1.2):
    """Sumber pertama (menurut urutan prioritas) yang skornya mencapai ambang; kalau tidak ada: 'tanpa'."""
    for t in URUTAN:
        if skor[t] >= ambang:
            return t
    return "tanpa"


def pilih_argmax(skor, ambang=1.2):
    """Pembanding: sumber dengan skor tertinggi (seri: ikut prioritas), 'tanpa' bila di bawah ambang."""
    t = max(URUTAN, key=lambda x: (skor[x], -URUTAN.index(x)))
    return t if skor[t] >= ambang else "tanpa"


def pilih(pertanyaan, ambang=None):
    """Untuk dipakai di agent. Mengembalikan (pilihan, skor, info); pilihan None bila Jev gagal."""
    skor, info = skor_sumber(pertanyaan)
    if skor is None:
        return None, None, info
    return pilih_prioritas(skor, ambang or float(os.getenv("ROUTER_AMBANG", "1.2"))), skor, info