import type { Contoh } from "../types";
import { SourceBadge } from "./SourceBadge";

export function Starters({ contoh, onPilih }: { contoh: Contoh[]; onPilih: (t: string) => void }) {
  return (
    <div className="awal">
      <h1>Asisten PLN ICON Plus</h1>
      <p className="sub">
        Tanyakan seputar laporan tahunan, data pelanggan dan jaringan (data fiktif NusaNet), serta informasi publik
        perusahaan. Pertanyaan di luar itu akan ditolak.
      </p>
      <div className="contoh">
        {contoh.map((c) => (
          <button key={c.teks} className="chip" onClick={() => onPilih(c.teks)}>
            <SourceBadge rute={c.jenis} />
            <span>{c.teks}</span>
          </button>
        ))}
      </div>
    </div>
  );
}
