import type { Rute } from "../types";

const LABEL: Record<Rute, string> = {
  db: "Database",
  dokumen: "Laporan tahunan",
  web: "Web",
  ditolak: "Di luar cakupan",
};

export function SourceBadge({ rute }: { rute: Rute }) {
  return <span className={`badge badge-${rute}`}>{LABEL[rute] ?? rute}</span>;
}
