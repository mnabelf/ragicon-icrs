import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { labelAlat } from "../alat";
import type { Pesan } from "../types";
import { Details } from "./Details";
import { Ikon } from "./Icons";
import { Orb } from "./Orb";
import { SourceBadge } from "./SourceBadge";

interface Props {
  p: Pesan;
  onNilai: (pid: string, n: -1 | 1) => void;
}

export function MessageView({ p, onNilai }: Props) {
  const [tersalin, setTersalin] = useState(false);

  if (p.peran === "user") {
    return (
      <div className="baris baris-user">
        <div className="kolom-user">
          <div className="gelembung gelembung-user">{p.teks}</div>
          {p.alat && p.alat.length > 0 && (
            <div className="tag-alat" aria-label="Sumber yang dipilih">
              {p.alat.map((a) => <span key={a}>{labelAlat(a)}</span>)}
            </div>
          )}
        </div>
      </div>
    );
  }

  const mengalir = p.status === "mengalir";
  const langkahTerakhir = p.langkah[p.langkah.length - 1];
  // Kotak jawaban baru muncul setelah ada isi; selama menunggu, hanya indikator berpikir di luar kotak.
  const adaIsi = Boolean(p.teks) || p.sql.length > 0 || p.tabel.length > 0 || p.sumber.length > 0 || p.status !== "mengalir";

  const salin = async () => {
    try {
      await navigator.clipboard.writeText(p.teks);
      setTersalin(true);
      setTimeout(() => setTersalin(false), 1500);
    } catch {
      /* clipboard tidak tersedia */
    }
  };

  return (
    <div className="baris baris-asisten">
      <div className={`avatar ${mengalir ? "berpikir-avatar" : ""}`}><Orb ukuran={32} tebal={3} /></div>
      <div className="kolom-asisten">
        {adaIsi && (
          <div className="gelembung gelembung-asisten">
            {p.rute && <div className="atas"><SourceBadge rute={p.rute} /></div>}

            {p.teks && (
              <div className="markdown">
                <ReactMarkdown remarkPlugins={[remarkGfm]}>{p.teks}</ReactMarkdown>
              </div>
            )}

            {p.status === "galat" && <p className="galat" role="alert">{p.galat}</p>}
            {p.status === "dibatalkan" && <p className="catatan">Dihentikan.</p>}

            <Details p={p} />

            {p.status === "selesai" && (
              <div className="aksi">
                <button className={`ikon ${p.nilai === 1 ? "aktif" : ""}`} onClick={() => onNilai(p.id, 1)} aria-label="Jawaban membantu" aria-pressed={p.nilai === 1} title="Membantu">
                  <Ikon n="jempol" ukuran={16} />
                </button>
                <button className={`ikon ${p.nilai === -1 ? "aktif" : ""}`} onClick={() => onNilai(p.id, -1)} aria-label="Jawaban kurang tepat" aria-pressed={p.nilai === -1} title="Kurang tepat">
                  <Ikon n="jempol" ukuran={16} kelas="balik" />
                </button>
                <button className="ikon teks" onClick={salin}>
                  <Ikon n={tersalin ? "centang" : "salin"} ukuran={15} />
                  <span>{tersalin ? "Tersalin" : "Salin"}</span>
                </button>
                {p.detik !== undefined && <span className="waktu">{p.detik.toFixed(0)} dtk</span>}
              </div>
            )}
          </div>
        )}

        {mengalir && (
          <div className="berpikir" role="status" aria-live="polite">
            {!adaIsi && p.rute && <SourceBadge rute={p.rute} />}
            <span className="titik-tiga" aria-hidden="true"><i /><i /><i /></span>
            <span className="berpikir-teks">{langkahTerakhir ?? "Berpikir..."}</span>
          </div>
        )}
      </div>
    </div>
  );
}
