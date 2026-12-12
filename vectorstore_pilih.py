"""Memilih koleksi pencarian dokumen lewat env VECTORSTORE: v1 (MiniLM, rag/vectorstore.py) atau v2 (e5-small, rag/vectorstore_v2.py).

Kedua modul menyediakan retrieve(query, n_results). Modul hanya dimuat satu kali (import di-cache Python),
jadi model embedding tidak dimuat dua kali."""
import os


def get_retrieve():
    if os.getenv("VECTORSTORE", "v1").strip().lower() == "v2":
        from rag.vectorstore_v2 import retrieve
    else:
        from rag.vectorstore import retrieve
    return retrieve
