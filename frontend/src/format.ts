const ID = "id-ID";
export const angka = (n: number) => n.toLocaleString(ID);

export function waktu(iso?: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (isNaN(d.getTime())) return iso;
  return d.toLocaleString(ID, { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

export function tanggal(iso?: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (isNaN(d.getTime())) return iso;
  return d.toLocaleDateString(ID, { day: "2-digit", month: "short", year: "numeric" });
}

export function ukuran(kb: number): string {
  if (kb >= 1024) return (kb / 1024).toLocaleString(ID, { maximumFractionDigits: 1 }) + " MB";
  return kb.toLocaleString(ID) + " KB";
}

export const desimal = (n: number, d = 1) => n.toLocaleString(ID, { minimumFractionDigits: d, maximumFractionDigits: d });

/** Rupiah ringkas: "Rp 1,62 miliar", "Rp 850 juta". */
export function rupiah(n: number): string {
  const a = Math.abs(n);
  for (const [batas, satuan] of [[1e12, "triliun"], [1e9, "miliar"], [1e6, "juta"]] as const) {
    if (a >= batas) return `Rp ${desimal(n / batas, 2)} ${satuan}`;
  }
  return `Rp ${angka(Math.round(n))}`;
}

/** Rupiah sangat ringkas untuk label sumbu: "1,6 M", "850 jt". */
export function rupiahSumbu(n: number): string {
  if (n >= 1e9) return `${desimal(n / 1e9, 1)} M`;
  if (n >= 1e6) return `${desimal(n / 1e6, 0)} jt`;
  return angka(Math.round(n));
}

export function nilaiTampil(format: "angka" | "rupiah" | "skor" | "persen" | "teks", n: number | null | undefined, teks?: string): string {
  if (format === "teks") return teks ?? "—";
  if (n === null || n === undefined || Number.isNaN(n)) return "—";
  if (format === "rupiah") return rupiah(n);
  if (format === "skor") return desimal(n, 2);
  if (format === "persen") return `${desimal(n, 1)}%`;
  return angka(Math.round(n));
}
