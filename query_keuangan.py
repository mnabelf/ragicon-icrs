import re

KATA_ANGKA = ("pendapatan", "laba", "rugi", "aset", "ekuitas", "liabilitas", "ebitda",
              "beban", "arus kas", "revenue", "profit", "assets", "equity", "liabilities")
POLA_NAMA = (r"pt\.?\s+indonesia\s+comnets\s+plus", r"pln\s+icon\s+plus",
             r"icon\s*\+", r"\bicon\s+plus\b")


def perkaya_query(q: str) -> str:
    """Pertanyaan angka keuangan: buang nama perusahaan, awali 'Ikhtisar keuangan'."""
    ql = q.lower()
    if "ikhtisar keuangan" in ql or not any(k in ql for k in KATA_ANGKA):
        return q
    bersih = q
    for p in POLA_NAMA:
        bersih = re.sub(p, " ", bersih, flags=re.I)
    bersih = re.sub(r"\s+", " ", bersih).strip(" ?.")
    return f"Ikhtisar keuangan {bersih}"


def retrieve_gabung(retrieve, q: str, pool: int):
    q2 = perkaya_query(q)
    if q2 == q:
        return retrieve(q, n_results=pool), q
    a = retrieve(q2, n_results=pool)
    b = retrieve(q, n_results=pool)
    gabung, lihat = [], set()
    for x, y in zip(a, b):                  # selang-seling
        for h in (x, y):
            if h["teks"] not in lihat:
                lihat.add(h["teks"])
                gabung.append(h)
    return gabung[:pool], q2