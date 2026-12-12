"""Pemeriksaan akses. Kode demo (X-Access-Code) untuk semua penonton; kode admin (X-Admin-Code) untuk mengubah data."""
import hmac
import os

from fastapi import Header, HTTPException

ACCESS_CODE = os.getenv("DEMO_ACCESS_CODE", "")
ADMIN_CODE = os.getenv("ADMIN_CODE", "")


def periksa_kode(x_access_code: str = Header(default="")):
    if ACCESS_CODE and not hmac.compare_digest(x_access_code.encode(), ACCESS_CODE.encode()):
        raise HTTPException(status_code=401, detail="Kode akses salah")


def periksa_admin(x_admin_code: str = Header(default="")):
    """Unggah, indeks, dan hapus dokumen mengubah data bersama, jadi dimatikan bila ADMIN_CODE belum diisi."""
    if not ADMIN_CODE:
        raise HTTPException(status_code=403, detail="Fitur ubah data dimatikan: ADMIN_CODE belum diisi di server (.env).")
    if not hmac.compare_digest(x_admin_code.encode(), ADMIN_CODE.encode()):
        raise HTTPException(status_code=403, detail="Butuh kode admin yang benar. Masukkan di Pengaturan, bagian Akses admin.")
