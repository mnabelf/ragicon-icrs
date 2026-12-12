
import hashlib
import os
import re

from dotenv import load_dotenv
from pymilvus import MilvusClient
from sentence_transformers import SentenceTransformer

load_dotenv()

client = MilvusClient(
    uri=os.getenv("MILVUS_URI"),
    token=os.getenv("MILVUS_TOKEN"),
    db_name=os.getenv("DB_NAME"),
)
COLLECTION_V2 = os.getenv("COLLECTION_V2", "icon_reports_v2")
MODEL_NAME = "intfloat/multilingual-e5-small"

model = SentenceTransformer(MODEL_NAME)
DIM = model.get_embedding_dimension()


def _id_angka(id_str: str) -> int:
    return int(hashlib.md5(id_str.encode()).hexdigest()[:15], 16)


def buat_collection_jika_belum_ada():
    if not client.has_collection(COLLECTION_V2):
        client.create_collection(collection_name=COLLECTION_V2, dimension=DIM)


def embed_dokumen(teks: list[str]) -> list[list[float]]:
    return model.encode(
        ["passage: " + t for t in teks],
        batch_size=32, normalize_embeddings=True, show_progress_bar=False,
    ).tolist()


def embed_query(q: str) -> list[list[float]]:
    return model.encode(["query: " + q], normalize_embeddings=True).tolist()


def hapus_file(nama: str) -> None:
    """Hapus semua chunk milik satu file, supaya indexing ulang tidak meninggalkan sisa."""
    if client.has_collection(COLLECTION_V2):
        try:
            client.delete(collection_name=COLLECTION_V2, filter=f'sumber == "{nama}"')
        except Exception as e:
            print(f"  peringatan: gagal menghapus chunk lama ({type(e).__name__})")


def add_chunks(records: list[dict], batch_size: int = 100) -> None:
    """records: dict dengan kunci id, teks, sumber, tahun, halaman, tipe, bahasa."""
    buat_collection_jika_belum_ada()
    total = len(records)
    for i in range(0, total, batch_size):
        batch = records[i:i + batch_size]
        emb = embed_dokumen([r.get("teks_embed") or r["teks"] for r in batch])
        data = [
            {
                "id": _id_angka(r["id"]),
                "vector": e,
                "text": r["teks"],
                "doc_id": r["id"],
                "sumber": r["sumber"],
                "tahun": r["tahun"],
                "halaman": r["halaman"],
                "tipe": r["tipe"],
                "bahasa": r["bahasa"],
            }
            for r, e in zip(batch, emb)
        ]
        client.upsert(collection_name=COLLECTION_V2, data=data)
        print(f"  {min(i + batch_size, total)}/{total} chunk", flush=True)


def tahun_dari_query(q: str) -> list[int]:
    return sorted({int(t) for t in re.findall(r"\b(20[12]\d)\b", q)})


def _cari(query_vector, n_results: int, tahun: list[int] | None):
    kwargs = {}
    if tahun:
        # tahun yang disebut + laporan tahun berikutnya (memuat angka pembanding)
        semua = sorted({t for y in tahun for t in (y, y + 1)})
        kwargs["filter"] = "tahun in [" + ",".join(str(t) for t in semua) + "]"
    hasil = client.search(
        collection_name=COLLECTION_V2,
        data=query_vector,
        limit=n_results,
        output_fields=["text", "sumber", "tahun", "halaman", "tipe"],
        **kwargs,
    )
    return hasil[0]


def retrieve(query: str, n_results: int = 3) -> list[dict]:
    qv = embed_query(query)
    tahun = tahun_dari_query(query)
    hasil = _cari(qv, n_results, tahun or None)
    if tahun and len(hasil) < n_results:      # filter terlalu sempit, ulangi tanpa filter
        hasil = _cari(qv, n_results, None)
    return [
        {
            "teks": h["entity"]["text"],
            "sumber": h["entity"]["sumber"],
            "tahun": h["entity"].get("tahun"),
            "halaman": h["entity"].get("halaman"),
            "tipe": h["entity"].get("tipe"),
        }
        for h in hasil
    ]