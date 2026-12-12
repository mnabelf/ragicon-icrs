import { useState } from "react";
import { angka, desimal, rupiah, rupiahSumbu } from "../../format";
import type { TitikGrafik } from "../../types";

/** Garis dan area untuk deret bulanan (rupiah). Arahkan kursor atau fokus pada titik untuk melihat nilainya. */
export function GarisBulanan({ data }: { data: { label: string; nilai: number }[] }) {
  const [i, setI] = useState<number | null>(null);
  if (data.length < 2) return <p className="catatan">Data belum cukup.</p>;
  const W = 600, H = 220, ml = 46, mr = 12, mt = 14, mb = 28;
  const maks = Math.max(...data.map((d) => d.nilai)) * 1.08, min = 0;
  const x = (k: number) => ml + (k * (W - ml - mr)) / (data.length - 1);
  const y = (v: number) => mt + (1 - (v - min) / (maks - min || 1)) * (H - mt - mb);
  const garis = data.map((d, k) => `${k ? "L" : "M"}${x(k).toFixed(1)},${y(d.nilai).toFixed(1)}`).join("");
  const area = `${garis}L${x(data.length - 1).toFixed(1)},${H - mb}L${ml},${H - mb}Z`;
  const tick = [0, 0.25, 0.5, 0.75, 1].map((t) => min + t * (maks - min));
  return (
    <div className="grafik-garis">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Pendapatan bulanan" onPointerLeave={() => setI(null)}>
        <defs>
          <linearGradient id="gArea" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="var(--aksen)" stopOpacity=".38" /><stop offset="100%" stopColor="var(--aksen)" stopOpacity="0" /></linearGradient>
        </defs>
        {tick.map((v) => (
          <g key={v}><line x1={ml} x2={W - mr} y1={y(v)} y2={y(v)} className="grid" /><text x={ml - 6} y={y(v) + 3} textAnchor="end" className="sumbu">{rupiahSumbu(v)}</text></g>
        ))}
        {data.map((d, k) => (k % 4 === 0 || k === data.length - 1) && <text key={d.label} x={x(k)} y={H - 8} textAnchor="middle" className="sumbu">{d.label}</text>)}
        <path d={area} fill="url(#gArea)" />
        <path d={garis} className="garis" />
        {data.map((d, k) => (
          <g key={d.label} tabIndex={0} role="img" aria-label={`${d.label}: ${rupiah(d.nilai)}`} onPointerEnter={() => setI(k)} onFocus={() => setI(k)} onBlur={() => setI(null)}>
            <rect x={x(k) - (W - ml - mr) / (data.length - 1) / 2} y={mt} width={(W - ml - mr) / (data.length - 1)} height={H - mt - mb} fill="transparent" />
            {i === k && <><line x1={x(k)} x2={x(k)} y1={mt} y2={H - mb} className="pemandu" /><circle cx={x(k)} cy={y(d.nilai)} r="4.5" className="titik-garis" /></>}
          </g>
        ))}
      </svg>
      {i !== null && <div className="grafik-tip"><b>{data[i].label}</b><span>{rupiah(data[i].nilai)}</span></div>}
    </div>
  );
}

/** Batang horizontal dengan label dan nilai; nilai ditampilkan oleh pemanggil lewat `tampil`. */
export function Batang({ data, tampil, maks, nada }: { data: TitikGrafik[]; tampil?: (n: number) => string; maks?: number; nada?: (t: TitikGrafik) => string }) {
  if (!data.length) return <p className="catatan">Belum ada data.</p>;
  const m = maks ?? Math.max(...data.map((d) => d.nilai), 1);
  return (
    <ul className="batang">
      {data.map((d) => (
        <li key={d.label}>
          <span className="b-label" title={d.label}>{d.label}</span>
          <span className="b-lintasan"><i style={{ width: `${Math.max(2, (d.nilai / m) * 100)}%`, background: nada?.(d) }} /></span>
          <span className="b-nilai">{tampil ? tampil(d.nilai) : angka(Math.round(d.nilai))}{d.n !== undefined && <small> n={angka(d.n)}</small>}</span>
        </li>
      ))}
    </ul>
  );
}

export const skor = (n: number) => desimal(n, 2);
