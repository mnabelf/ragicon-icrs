import type { Alat } from "./types";

export const ALAT: { id: Alat; label: string; ikon: string; ket: string }[] = [
  { id: "db", label: "Database", ikon: "basisdata", ket: "Data pelanggan dan jaringan NusaNet (fiktif)" },
  { id: "dokumen", label: "Laporan tahunan", ikon: "dokumen", ket: "Laporan tahunan PLN ICON Plus" },
  { id: "web", label: "Web", ikon: "globe", ket: "Pencarian web terkait perusahaan" },
];

export const labelAlat = (a: Alat) => ALAT.find((x) => x.id === a)?.label ?? a;
