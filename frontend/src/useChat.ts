import { useCallback, useEffect, useRef, useState } from "react";
import { alirkanChat, ApiError, kirimUmpan } from "./api";
import type { Alat, Pesan, Sesi } from "./types";

const KUNCI = "rag_icon_sesi_v1";
const buatId = () => Math.random().toString(36).slice(2, 10) + Date.now().toString(36).slice(-4);

function muat(): Sesi[] {
  try {
    const s = JSON.parse(localStorage.getItem(KUNCI) || "[]") as Sesi[];
    // pesan yang sedang mengalir saat halaman ditutup dianggap terputus
    return s.map((x) => ({
      ...x,
      pesan: x.pesan.map((p) => (p.status === "mengalir" ? { ...p, status: "dibatalkan" as const } : p)),
    }));
  } catch {
    return [];
  }
}

function pesanBaru(peran: Pesan["peran"], teks: string): Pesan {
  return {
    id: buatId(), peran, teks, status: peran === "user" ? "selesai" : "mengalir",
    langkah: [], sql: [], tabel: [], sumber: [], nilai: 0,
  };
}

export function useChat(kode: string, maksRiwayat: number, onKodeDitolak?: () => void) {
  const [sesi, setSesi] = useState<Sesi[]>(muat);
  const [aktifId, setAktifId] = useState<string | null>(() => muat()[0]?.id ?? null);
  const kontrol = useRef<AbortController | null>(null);

  useEffect(() => {
    try {
      localStorage.setItem(KUNCI, JSON.stringify(sesi.slice(0, 30)));
    } catch {
      /* penyimpanan penuh: abaikan */
    }
  }, [sesi]);

  const aktif = sesi.find((s) => s.id === aktifId) ?? null;
  const sedangMengalir = aktif?.pesan.some((p) => p.status === "mengalir") ?? false;

  const ubahPesan = useCallback((sid: string, pid: string, f: (p: Pesan) => Pesan) => {
    setSesi((all) => all.map((s) => (s.id !== sid ? s : { ...s, pesan: s.pesan.map((p) => (p.id === pid ? f(p) : p)) })));
  }, []);

  const baru = useCallback(() => setAktifId(null), []);

  const hapus = useCallback((sid: string) => {
    setSesi((all) => all.filter((s) => s.id !== sid));
    setAktifId((a) => (a === sid ? null : a));
  }, []);

  const hapusSemua = useCallback(() => {
    setSesi([]);
    setAktifId(null);
  }, []);

  const batal = useCallback(() => kontrol.current?.abort(), []);

  const kirim = useCallback(
    async (teks: string, alat: Alat[] = []) => {
      const isi = teks.trim();
      if (!isi || sedangMengalir) return;

      let sid = aktifId;
      const pengguna: Pesan = { ...pesanBaru("user", isi), alat: alat.length ? alat : undefined };
      const asisten = pesanBaru("asisten", "");
      const riwayat = (aktif?.pesan ?? [])
        .filter((p) => p.status === "selesai" && p.teks.trim())
        .slice(-maksRiwayat)
        .map((p) => ({ peran: p.peran, teks: p.teks }));

      if (!sid || !aktif) {
        sid = buatId();
        const s: Sesi = { id: sid, judul: isi.slice(0, 48), dibuat: Date.now(), pesan: [pengguna, asisten] };
        setSesi((all) => [s, ...all]);
        setAktifId(sid);
      } else {
        const id = sid;
        setSesi((all) => all.map((s) => (s.id === id ? { ...s, pesan: [...s.pesan, pengguna, asisten] } : s)));
      }
      const s = sid;
      const a = asisten.id;
      const ctrl = new AbortController();
      kontrol.current = ctrl;
      let selesai = false;

      const saat = (nama: string, d: any) => {
        switch (nama) {
          case "langkah":
            ubahPesan(s, a, (p) => ({ ...p, langkah: [...p.langkah, d.teks] }));
            break;
          case "rute":
            ubahPesan(s, a, (p) => ({ ...p, rute: d.rute }));
            break;
          case "sql":
            ubahPesan(s, a, (p) => ({ ...p, sql: [...p.sql, d.teks] }));
            break;
          case "tabel":
            ubahPesan(s, a, (p) => ({ ...p, tabel: [...p.tabel, d] }));
            break;
          case "sumber":
            ubahPesan(s, a, (p) => ({ ...p, sumber: d.daftar }));
            break;
          case "token":
            ubahPesan(s, a, (p) => ({ ...p, teks: p.teks + d.teks }));
            break;
          case "ulang_teks":
            ubahPesan(s, a, (p) => ({ ...p, teks: "" }));
            break;
          case "jawaban":
            if (d.teks) ubahPesan(s, a, (p) => ({ ...p, teks: d.teks }));
            break;
          case "selesai":
            selesai = true;
            ubahPesan(s, a, (p) => ({
              ...p, status: "selesai", detik: d.detik, traceId: d.trace_id, idPesan: d.id_pesan,
              rute: p.rute ?? d.rute ?? undefined,
              teks: p.teks || "Maaf, tidak ada jawaban yang dihasilkan.",
            }));
            break;
          case "galat":
            selesai = true;
            ubahPesan(s, a, (p) => ({ ...p, status: "galat", galat: d.teks }));
            break;
        }
      };

      try {
        await alirkanChat({ pesan: isi, riwayat, ...(alat.length ? { alat } : {}) }, kode, saat, ctrl.signal);
        if (!selesai) ubahPesan(s, a, (p) => ({ ...p, status: "galat", galat: "Koneksi terputus sebelum jawaban selesai." }));
      } catch (e) {
        if (ctrl.signal.aborted) {
          ubahPesan(s, a, (p) => ({ ...p, status: "dibatalkan" }));
        } else {
          if (e instanceof ApiError && e.status === 401) onKodeDitolak?.();
          const msg = e instanceof ApiError ? (e.status === 429 ? e.message : e.status === 401 ? "Kode akses tidak valid." : e.message) : "Tidak dapat terhubung ke server.";
          ubahPesan(s, a, (p) => ({ ...p, status: "galat", galat: msg }));
        }
      } finally {
        kontrol.current = null;
      }
    },
    [aktif, aktifId, kode, maksRiwayat, sedangMengalir, ubahPesan, onKodeDitolak],
  );

  const beriNilai = useCallback(
    (pid: string, nilai: -1 | 1) => {
      if (!aktif) return;
      const idx = aktif.pesan.findIndex((p) => p.id === pid);
      const p = aktif.pesan[idx];
      if (!p) return;
      const pertanyaan = aktif.pesan[idx - 1]?.teks ?? "";
      const baruNilai = p.nilai === nilai ? 0 : nilai;
      ubahPesan(aktif.id, pid, (x) => ({ ...x, nilai: baruNilai }));
      if (baruNilai !== 0) {
        void kirimUmpan(kode, {
          id_pesan: p.idPesan ?? p.id, trace_id: p.traceId, nilai: baruNilai, pertanyaan, jawaban: p.teks, rute: p.rute,
        }).catch(() => undefined);
      }
    },
    [aktif, kode, ubahPesan],
  );

  return { sesi, aktif, aktifId, setAktifId, sedangMengalir, kirim, batal, baru, hapus, hapusSemua, beriNilai };
}
