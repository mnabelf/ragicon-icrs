import { useSyncExternalStore } from "react";
import { ApiError, header } from "./api";
import * as M from "./mock";
import type {
  Analisis, DbDetail, DbDiagnosa, DbHalaman, DbTabelInfo, Dokumen, HasilUnggah, PekerjaanIndeks, PotonganHalaman, Ringkasan, RingkasanEksekutif,
} from "./types";

/*
 * Lapisan data dashboard. Setiap fungsi memanggil endpoint backend; bila endpoint belum ada
 * (404, 405, 501) atau jaringan gagal, otomatis memakai data contoh dari mock.ts dan
 * menandai `useModeContoh()` supaya UI menampilkan keterangan. Kontrak endpoint: README_UI.md.
 */
let kodeAkses = "";
export const aturKodeData = (k: string) => {
  kodeAkses = k;
};

/* Kode admin untuk unggah, indeks, dan hapus dokumen. Disimpan di sesi browser saja. */
const KUNCI_ADMIN = "rag_icon_admin";
let kodeAdmin = "";
try {
  kodeAdmin = sessionStorage.getItem(KUNCI_ADMIN) ?? "";
} catch {
  /* sessionStorage tidak tersedia */
}
export const adaKodeAdmin = () => kodeAdmin !== "";
export const aturKodeAdmin = (k: string) => {
  kodeAdmin = k;
  try {
    if (k) sessionStorage.setItem(KUNCI_ADMIN, k);
    else sessionStorage.removeItem(KUNCI_ADMIN);
  } catch {
    /* abaikan */
  }
};

let contoh = false;
const dengar = new Set<() => void>();
function tandaiContoh() {
  if (contoh) return;
  contoh = true;
  dengar.forEach((f) => f());
}
export function useModeContoh(): boolean {
  return useSyncExternalStore(
    (s) => {
      dengar.add(s);
      return () => {
        dengar.delete(s);
      };
    },
    () => contoh,
  );
}

/* Beberapa bagian dashboard meminta data yang sama saat dimuat bersamaan: permintaan GET yang identik dan sedang berjalan dipakai bersama. */
const berjalan = new Map<string, Promise<unknown>>();
function ambil<T>(url: string, init?: RequestInit, batas = 90000): Promise<T> {
  const get = !init || !init.method || init.method === "GET";
  if (get) {
    const ada = berjalan.get(url);
    if (ada) return ada as Promise<T>;
  }
  const p = ambilLangsung<T>(url, init, batas);
  if (get) {
    berjalan.set(url, p);
    const lepas = () => {
      berjalan.delete(url);
    };
    p.then(lepas, lepas);
  }
  return p;
}

async function ambilLangsung<T>(url: string, init: RequestInit | undefined, batas: number): Promise<T> {
  let r: Response;
  try {
    r = await fetch(url, {
      ...init,
      signal: AbortSignal.timeout(batas),
      headers: { ...header(kodeAkses), ...(kodeAdmin ? { "X-Admin-Code": kodeAdmin } : {}), ...((init?.headers as Record<string, string>) ?? {}) },
    });
  } catch (e) {
    if (e instanceof DOMException && e.name === "TimeoutError") throw new ApiError(504, `Server tidak merespons dalam ${Math.round(batas / 1000)} detik.`);
    throw e;
  }
  if (!r.ok) {
    let d = r.statusText;
    try {
      d = (await r.json()).detail ?? d;
    } catch {
      /* abaikan */
    }
    throw new ApiError(r.status, String(d));
  }
  return r.json() as Promise<T>;
}

async function atauContoh<T>(nyata: () => Promise<T>, cadangan: () => T | Promise<T>): Promise<T> {
  try {
    return await nyata();
  } catch (e) {
    const boleh = e instanceof ApiError ? [404, 405, 501].includes(e.status) : e instanceof TypeError;
    if (!boleh) throw e;
    tandaiContoh();
    return cadangan();
  }
}

const enc = encodeURIComponent;

export const ambilRingkasan = () => atauContoh(() => ambil<Ringkasan>("/api/ringkasan"), M.ringkasan);

export const ambilAnalisis = (paksa = false) =>
  atauContoh(() => ambil<Analisis>(`/api/analisis${paksa ? "?paksa=true" : ""}`, undefined, 60000), M.analisis);

/** Ringkasan eksekutif oleh model. Model bisa butuh puluhan detik, jadi batas waktunya lebih panjang. */
export const ambilRingkasanModel = (ulang = false) =>
  atauContoh(() => ambil<RingkasanEksekutif>(`/api/analisis/ringkasan?ulang=${ulang}`, { method: "POST" }, 150000), M.ringkasanModel);

export const daftarTabel = () => atauContoh(() => ambil<DbTabelInfo[]>("/api/db/tabel"), M.daftarTabel);

export const diagnosaDb = () => atauContoh(() => ambil<DbDiagnosa>("/api/db/diagnosa"), M.diagnosa);

export const detailTabel = (n: string) =>
  atauContoh(() => ambil<DbDetail>(`/api/db/tabel/${enc(n)}`), () => M.detailTabel(n));

export interface ParamBaris { hal: number; per: number; cari: string; urut: string; arah: "asc" | "desc" }
export const barisTabel = (n: string, p: ParamBaris) => {
  const q = new URLSearchParams({ hal: String(p.hal), per: String(p.per), cari: p.cari, urut: p.urut, arah: p.arah });
  return atauContoh(() => ambil<DbHalaman>(`/api/db/tabel/${enc(n)}/baris?${q}`), () => M.barisTabel(n, p));
};

export const daftarDokumen = () => atauContoh(() => ambil<Dokumen[]>("/api/dokumen"), M.daftarDokumen);

export const potonganDokumen = (id: string, hal: number, per: number, cari: string) => {
  const q = new URLSearchParams({ hal: String(hal), per: String(per), cari });
  return atauContoh(() => ambil<PotonganHalaman>(`/api/dokumen/${enc(id)}/potongan?${q}`), () => M.potonganDokumen(id, hal, per, cari));
};

export const hapusDokumen = (id: string) =>
  atauContoh(() => ambil<{ ok: boolean }>(`/api/dokumen/${enc(id)}`, { method: "DELETE" }), () => M.hapusDokumen(id));

export const indeksDokumen = (id: string) =>
  atauContoh(() => ambil<{ pekerjaan_id: string }>(`/api/dokumen/${enc(id)}/indeks`, { method: "POST" }), () => M.indeksDokumen(id));

export const ambilPekerjaan = (id: string) =>
  atauContoh(() => ambil<PekerjaanIndeks>(`/api/pekerjaan/${enc(id)}`), () => M.ambilPekerjaan(id));

function unggahNyata(berkas: File, tahun: number | null, indeks: boolean, saatProgres: (p: number) => void): Promise<HasilUnggah> {
  return new Promise((res, rej) => {
    const x = new XMLHttpRequest();
    x.open("POST", "/api/dokumen");
    if (kodeAkses) x.setRequestHeader("X-Access-Code", kodeAkses);
    if (kodeAdmin) x.setRequestHeader("X-Admin-Code", kodeAdmin);
    x.upload.onprogress = (e) => {
      if (e.lengthComputable) saatProgres(Math.round((e.loaded / e.total) * 100));
    };
    x.onload = () => {
      if (x.status >= 200 && x.status < 300) {
        try {
          res(JSON.parse(x.responseText) as HasilUnggah);
        } catch {
          rej(new ApiError(500, "Respons server tidak valid"));
        }
        return;
      }
      let d = x.statusText;
      try {
        d = JSON.parse(x.responseText).detail ?? d;
      } catch {
        /* abaikan */
      }
      rej(new ApiError(x.status, String(d)));
    };
    x.onerror = () => rej(new TypeError("Jaringan gagal"));
    const f = new FormData();
    f.append("berkas", berkas);
    if (tahun) f.append("tahun", String(tahun));
    f.append("indeks", indeks ? "true" : "false");
    x.send(f);
  });
}

export const unggahDokumen = (berkas: File, tahun: number | null, indeks: boolean, saatProgres: (p: number) => void) =>
  atauContoh(() => unggahNyata(berkas, tahun, indeks, saatProgres), () => M.unggahMock(berkas, tahun, indeks, saatProgres));
