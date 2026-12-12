import type { Alat, InfoServer } from "./types";

export class ApiError extends Error {
  status: number;
  constructor(status: number, pesan: string) {
    super(pesan);
    this.status = status;
  }
}

export function header(kode: string): Record<string, string> {
  return kode ? { "X-Access-Code": kode } : {};
}

export async function ambilInfo(): Promise<InfoServer> {
  const r = await fetch("/api/info");
  if (!r.ok) throw new ApiError(r.status, "Server tidak merespons");
  return r.json();
}

export async function cekKode(kode: string): Promise<boolean> {
  const r = await fetch("/api/cek", { headers: header(kode) });
  return r.ok;
}

export interface BodyChat {
  pesan: string;
  riwayat: { peran: "user" | "asisten"; teks: string }[];
  /** Sumber yang dipilih pengguna; dihilangkan bila otomatis. */
  alat?: Alat[];
}

/** Membaca aliran SSE dari POST /api/chat. Memanggil `saat(nama, data)` untuk tiap event. */
export async function alirkanChat(
  body: BodyChat,
  kode: string,
  saat: (nama: string, data: any) => void,
  sinyal: AbortSignal,
): Promise<void> {
  const res = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json", ...header(kode) },
    body: JSON.stringify(body),
    signal: sinyal,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      detail = (await res.json()).detail ?? detail;
    } catch {
      /* abaikan */
    }
    throw new ApiError(res.status, String(detail));
  }
  if (!res.body) throw new ApiError(500, "Browser tidak mendukung streaming");

  const pembaca = res.body.getReader();
  const dekoder = new TextDecoder();
  let sisa = "";
  for (;;) {
    const { done, value } = await pembaca.read();
    if (done) break;
    sisa += dekoder.decode(value, { stream: true });
    let i: number;
    while ((i = sisa.indexOf("\n\n")) >= 0) {
      const blok = sisa.slice(0, i);
      sisa = sisa.slice(i + 2);
      let nama = "pesan";
      const data: string[] = [];
      for (const baris of blok.split("\n")) {
        if (baris.startsWith("event:")) nama = baris.slice(6).trim();
        else if (baris.startsWith("data:")) data.push(baris.slice(5).trim());
      }
      if (data.length) {
        try {
          saat(nama, JSON.parse(data.join("\n")));
        } catch {
          /* blok rusak: lewati */
        }
      }
    }
  }
}

export async function kirimUmpan(
  kode: string,
  u: { id_pesan: string; trace_id?: string | null; nilai: number; komentar?: string; pertanyaan: string; jawaban: string; rute?: string },
): Promise<void> {
  await fetch("/api/feedback", {
    method: "POST",
    headers: { "Content-Type": "application/json", ...header(kode) },
    body: JSON.stringify(u),
  });
}
