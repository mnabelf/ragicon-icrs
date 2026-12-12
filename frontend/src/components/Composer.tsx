import { useEffect, useRef } from "react";
import { ALAT } from "../alat";
import type { Alat } from "../types";
import { Ikon } from "./Icons";

interface Props {
  teks: string;
  onTeks: (t: string) => void;
  onKirim: () => void;
  onBatal: () => void;
  mengalir: boolean;
  alat: Alat[];
  onAlat: (a: Alat[]) => void;
  besar?: boolean;
  /** Naikkan angka ini untuk memindahkan fokus ke kotak teks. */
  fokus?: number;
}

const MAKS = 2000;

export function Composer({ teks, onTeks, onKirim, onBatal, mengalir, alat, onAlat, besar, fokus }: Props) {
  const ref = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = Math.min(el.scrollHeight, 200) + "px";
  }, [teks]);

  useEffect(() => {
    if (!mengalir && window.matchMedia("(min-width: 901px)").matches) ref.current?.focus();
  }, [mengalir]);

  useEffect(() => {
    if (fokus) ref.current?.focus();
  }, [fokus]);

  const ganti = (id: Alat) => onAlat(alat.includes(id) ? alat.filter((x) => x !== id) : [...alat, id]);
  const otomatis = alat.length === 0;

  return (
    <div className={`composer ${besar ? "besar" : ""}`}>
      <div className="composer-teks">
        <Ikon n="kilau" ukuran={18} kelas="hias" />
        <textarea
          ref={ref}
          rows={1}
          value={teks}
          maxLength={MAKS}
          placeholder="Tanyakan seputar PLN ICON Plus..."
          aria-label="Pertanyaan"
          onChange={(e) => onTeks(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              onKirim();
            }
          }}
        />
      </div>
      <div className="composer-bawah">
        <div className="alat" role="group" aria-label="Pilih sumber informasi">
          <button
            className={`chip-alat ${otomatis ? "aktif" : ""}`}
            aria-pressed={otomatis}
            onClick={() => onAlat([])}
            title="Router memilih sumber yang paling cocok"
          >
            <Ikon n="kilau" ukuran={16} />
            <span>Otomatis</span>
          </button>
          {ALAT.map((a) => (
            <button
              key={a.id}
              className={`chip-alat ${alat.includes(a.id) ? "aktif" : ""}`}
              aria-pressed={alat.includes(a.id)}
              onClick={() => ganti(a.id)}
              title={a.ket}
            >
              <Ikon n={a.ikon} ukuran={16} />
              <span>{a.label}</span>
            </button>
          ))}
        </div>
        <div className="kirim-kelompok">
          {teks.length > 1500 && <span className="hitung">{teks.length}/{MAKS}</span>}
          {mengalir ? (
            <button className="bulat-kirim henti" onClick={onBatal} aria-label="Hentikan jawaban" title="Hentikan"><Ikon n="henti" ukuran={18} /></button>
          ) : (
            <button className="bulat-kirim" onClick={onKirim} disabled={!teks.trim()} aria-label="Kirim" title="Kirim (Enter)"><Ikon n="kirim" ukuran={20} /></button>
          )}
        </div>
      </div>
    </div>
  );
}
