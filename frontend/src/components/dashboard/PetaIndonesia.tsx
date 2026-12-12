import { useMemo, useRef, useState } from "react";
import { KOORD_KELOMPOK, koordinatKota, namaKelompok } from "../../data/kota";
import { DARATAN, LEBAR, TINGGI, proyeksi } from "../../data/indonesia";
import { angka, desimal, nilaiTampil } from "../../format";
import type { MetrikPeta, WilayahAnalisis } from "../../types";
import { Ikon } from "../Icons";

export interface Kelompok {
  nama: string;
  anggota: string[];
  koordinat: [number, number] | null;
  nilai: Record<string, number | null>;
}

/** Gabungkan kota berdekatan menjadi satu titik: jumlah untuk hitungan dan rupiah, rata-rata berbobot jumlah survei untuk kepuasan. */
export function kelompokkan(wilayah: WilayahAnalisis[], metrik: MetrikPeta[]): Kelompok[] {
  const grup = new Map<string, WilayahAnalisis[]>();
  for (const w of wilayah) {
    const n = namaKelompok(w.nama);
    grup.set(n, [...(grup.get(n) ?? []), w]);
  }
  return [...grup.entries()].map(([nama, ws]) => {
    const nilai: Record<string, number | null> = {};
    for (const m of metrik) {
      const ada = ws.filter((w) => typeof w.nilai[m.id] === "number");
      if (!ada.length) {
        nilai[m.id] = null;
      } else if (m.id === "kepuasan") {
        const bobot = ada.reduce((a, w) => a + (w.nilai.survei_n ?? 1), 0) || 1;
        nilai[m.id] = ada.reduce((a, w) => a + (w.nilai.kepuasan as number) * (w.nilai.survei_n ?? 1), 0) / bobot;
      } else {
        nilai[m.id] = ada.reduce((a, w) => a + (w.nilai[m.id] as number), 0);
      }
    }
    const pertama = ws.map((w) => koordinatKota(w.nama)).find((k) => k !== null) ?? null;
    return { nama, anggota: ws.map((w) => w.nama), koordinat: KOORD_KELOMPOK[nama] ?? pertama, nilai };
  });
}

/** Warna titik menurut metrik: biru bertingkat untuk "makin tinggi makin baik", kuning ke merah bila tinggi itu buruk, merah ke hijau untuk skor kepuasan. */
export function warnaMetrik(m: MetrikPeta, t: number): string {
  const p = Math.round(Math.min(1, Math.max(0, t)) * 100);
  if (m.id === "kepuasan") return `color-mix(in srgb, var(--ok) ${p}%, var(--bahaya))`;
  if (m.lebih_baik === "rendah") return `color-mix(in srgb, var(--bahaya) ${p}%, var(--peringatan))`;
  return `color-mix(in srgb, var(--aksen) ${30 + Math.round(p * 0.7)}%, var(--kaca-3))`;
}

const ZOOM = [1, 1.5, 2, 3, 4];

interface Props {
  kelompok: Kelompok[];
  metrik: MetrikPeta[];
  metrikId: string;
  onMetrik: (id: string) => void;
  terpilih: string | null;
  onPilih: (nama: string | null) => void;
}

export function PetaIndonesia({ kelompok, metrik, metrikId, onMetrik, terpilih, onPilih }: Props) {
  const m = metrik.find((x) => x.id === metrikId) ?? metrik[0];
  const [zi, setZi] = useState(0);
  const [pusat, setPusat] = useState<[number, number]>([LEBAR / 2, TINGGI / 2]);
  const [hover, setHover] = useState<{ nama: string; x: number; y: number } | null>(null);
  const kotak = useRef<HTMLDivElement>(null);
  const geser = useRef<{ x: number; y: number; cx: number; cy: number; jauh: boolean } | null>(null);
  const zoom = ZOOM[zi];
  const w = LEBAR / zoom, h = TINGGI / zoom;
  const x0 = Math.min(Math.max(pusat[0] - w / 2, 0), LEBAR - w), y0 = Math.min(Math.max(pusat[1] - h / 2, 0), TINGGI - h);

  const titik = useMemo(() => {
    if (!m) return [];
    const nilai = kelompok.map((k) => k.nilai[m.id]).filter((v): v is number => typeof v === "number");
    const maks = Math.max(...nilai, 1), min = Math.min(...nilai, 0);
    return kelompok
      .filter((k) => k.koordinat && typeof k.nilai[m.id] === "number")
      .map((k) => {
        const v = k.nilai[m.id] as number;
        const t = m.id === "kepuasan" ? (v - 3) / 2 : (v - min) / ((maks - min) || 1);
        const r = m.id === "kepuasan" ? 10 : 6 + 20 * Math.sqrt(Math.max(0, v) / maks);
        const [x, y] = proyeksi(k.koordinat![0], k.koordinat![1]);
        return { k, v, t, r, x, y };
      })
      .sort((a, b) => b.r - a.r);
  }, [kelompok, m]);

  const tanpaKoordinat = kelompok.filter((k) => !k.koordinat).map((k) => k.nama);
  const total = m && m.id !== "kepuasan" ? kelompok.reduce((a, k) => a + (k.nilai[m.id] ?? 0), 0) : 0;
  const pilihKe = (nama: string, x: number, y: number) => {
    if (geser.current?.jauh) return;
    onPilih(terpilih === nama ? null : nama);
    if (zoom > 1) setPusat([x, y]);
  };
  const ubahZoom = (d: number) => setZi((z) => Math.min(ZOOM.length - 1, Math.max(0, z + d)));
  const info = hover ? titik.find((t) => t.k.nama === hover.nama) : undefined;

  return (
    <div className="peta" ref={kotak}>
      <div className="peta-alat">
        <div className="segmen peta-metrik" role="group" aria-label="Metrik peta">
          {metrik.filter((x) => x.tersedia).map((x) => (
            <button key={x.id} className={x.id === metrikId ? "aktif" : ""} aria-pressed={x.id === metrikId} onClick={() => onMetrik(x.id)}>{x.label}</button>
          ))}
        </div>
        <div className="peta-zoom" role="group" aria-label="Perbesar peta">
          <button onClick={() => ubahZoom(-1)} disabled={zi === 0} aria-label="Perkecil"><Ikon n="minus" ukuran={16} /></button>
          <button onClick={() => ubahZoom(1)} disabled={zi === ZOOM.length - 1} aria-label="Perbesar"><Ikon n="plus_kecil" ukuran={16} /></button>
          <button onClick={() => { setZi(0); setPusat([LEBAR / 2, TINGGI / 2]); }} disabled={zi === 0} aria-label="Atur ulang tampilan"><Ikon n="segarkan" ukuran={16} /></button>
        </div>
      </div>

      <svg
        className={`peta-svg ${zoom > 1 ? "bisa-geser" : ""}`} viewBox={`${x0} ${y0} ${w} ${h}`} role="group" aria-label="Peta Indonesia (disederhanakan)"
        onPointerDown={(e) => { geser.current = { x: e.clientX, y: e.clientY, cx: pusat[0], cy: pusat[1], jauh: false }; }}
        onPointerMove={(e) => {
          const g = geser.current;
          if (!g || e.buttons !== 1 || zoom === 1) return;
          const skala = w / (kotak.current?.clientWidth || LEBAR);
          const dx = e.clientX - g.x, dy = e.clientY - g.y;
          if (Math.abs(dx) + Math.abs(dy) > 4) g.jauh = true;
          setPusat([g.cx - dx * skala, g.cy - dy * skala]);
        }}
        onPointerUp={() => setTimeout(() => { geser.current = null; }, 0)}
        onPointerLeave={() => { geser.current = null; setHover(null); }}
        onClick={(e) => { if ((e.target as Element).tagName === "svg" || (e.target as Element).tagName === "path") onPilih(null); }}
      >
        <g className="daratan">{DARATAN.map((d) => <path key={d.id} d={d.d} className={d.indonesia ? "" : "asing"} />)}</g>
        <g>
          {m && titik.map(({ k, v, t, r, x, y }) => {
            const rr = r / Math.sqrt(zoom);
            return (
              <g
                key={k.nama} className={`titik-peta ${terpilih === k.nama ? "dipilih" : ""}`} transform={`translate(${x} ${y})`} tabIndex={0} role="button"
                aria-label={`${k.nama}: ${m.label} ${nilaiTampil(m.format, v)}`} aria-pressed={terpilih === k.nama}
                onClick={(e) => { e.stopPropagation(); pilihKe(k.nama, x, y); }}
                onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), pilihKe(k.nama, x, y))}
                onPointerMove={(e) => { const b = kotak.current?.getBoundingClientRect(); if (b) setHover({ nama: k.nama, x: e.clientX - b.left, y: e.clientY - b.top }); }}
                onPointerLeave={() => setHover(null)} onBlur={() => setHover(null)}
                onFocus={(e) => {
                  if (!e.currentTarget.matches(":focus-visible")) return;          // fokus dari klik tidak memunculkan tooltip
                  const b = kotak.current?.getBoundingClientRect(), t = e.currentTarget.getBoundingClientRect();
                  if (b) setHover({ nama: k.nama, x: t.left - b.left + t.width / 2, y: t.top - b.top });
                }}
              >
                <circle className="ring" r={rr + 4} />
                <circle className="isi" r={rr} style={{ fill: warnaMetrik(m, t) }} />
              </g>
            );
          })}
        </g>
      </svg>

      {hover && info && m && (
        <div className="peta-tip" style={{ left: Math.min(hover.x + 14, (kotak.current?.clientWidth ?? 600) - 190), top: Math.max(hover.y - 8, 40) }} role="tooltip">
          <b>{info.k.nama}</b>
          {info.k.anggota.length > 1 && <small>{info.k.anggota.length} wilayah: {info.k.anggota.slice(0, 5).join(", ")}{info.k.anggota.length > 5 ? "…" : ""}</small>}
          <span>{m.label}: <b>{nilaiTampil(m.format, info.v)}</b></span>
          {total > 0 && <small>{desimal((info.v / total) * 100, 1)}% dari total ({angka(Math.round(total))})</small>}
        </div>
      )}

      {m && (
        <div className="peta-legenda" aria-hidden="true">
          <span>{m.id === "kepuasan" ? "3,0 (rendah)" : m.lebih_baik === "rendah" ? "rendah" : "kecil"}</span>
          <i style={{ background: `linear-gradient(90deg, ${warnaMetrik(m, 0)}, ${warnaMetrik(m, 1)})` }} />
          <span>{m.id === "kepuasan" ? "5,0 (tinggi)" : m.lebih_baik === "rendah" ? "tinggi (perlu perhatian)" : "besar"}</span>
        </div>
      )}
      <p className="catatan kecil peta-catatan">
        Peta disederhanakan, bukan batas resmi. Besar titik menunjukkan nilai; klik titik untuk rincian. Kota berdekatan digabung (Jabodetabek, Surabaya Raya).
        {tanpaKoordinat.length > 0 && ` Belum ada koordinat untuk: ${tanpaKoordinat.join(", ")}.`}
      </p>
    </div>
  );
}
