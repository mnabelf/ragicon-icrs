import { useEffect, useRef, useState } from "react";
import { ambilPekerjaan, daftarDokumen, unggahDokumen } from "../../data";
import { ukuran } from "../../format";
import type { SubDasbor } from "../../types";
import { Ikon } from "../Icons";

type Tahap = "siap" | "unggah" | "indeks" | "selesai" | "gagal";
interface Butir {
  kunci: string;
  berkas: File;
  tahun: number | null;
  tahap: Tahap;
  persen: number;
  ket: string;
  pekerjaan?: string;
  sudahAda: boolean;
}

const MAKS_MB = 100;
const tebakTahun = (n: string) => {
  const m = n.match(/(?:19|20)\d{2}/);
  return m ? Number(m[0]) : null;
};
const adalahPdf = (f: File) => f.type === "application/pdf" || /\.pdf$/i.test(f.name);

export function Unggah({ onPindah }: { onPindah: (s: SubDasbor) => void }) {
  const [butir, setButir] = useState<Butir[]>([]);
  const [indeksOtomatis, setIndeksOtomatis] = useState(true);
  const [ditolak, setDitolak] = useState<string[]>([]);
  const [berjalan, setBerjalan] = useState(false);
  const [namaAda, setNamaAda] = useState<Set<string>>(new Set());
  const [seret, setSeret] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const terbaru = useRef(butir);
  terbaru.current = butir;

  useEffect(() => {
    daftarDokumen().then((d) => setNamaAda(new Set(d.map((x) => x.nama)))).catch(() => undefined);
  }, []);

  const ubah = (k: string, p: Partial<Butir>) => setButir((b) => b.map((x) => (x.kunci === k ? { ...x, ...p } : x)));

  const tambah = (files: FileList | File[]) => {
    const baru: Butir[] = [];
    const tolak: string[] = [];
    for (const f of Array.from(files)) {
      if (!adalahPdf(f)) { tolak.push(`${f.name}: bukan berkas PDF`); continue; }
      if (f.size > MAKS_MB * 1048576) { tolak.push(`${f.name}: lebih dari ${MAKS_MB} MB`); continue; }
      baru.push({
        kunci: `${f.name}-${f.size}-${Math.random().toString(36).slice(2, 7)}`,
        berkas: f, tahun: tebakTahun(f.name), tahap: "siap", persen: 0, ket: "Siap diunggah", sudahAda: namaAda.has(f.name),
      });
    }
    setDitolak(tolak);
    if (baru.length) setButir((b) => [...b, ...baru]);
  };

  const mulai = async () => {
    setBerjalan(true);
    for (const b of terbaru.current.filter((x) => x.tahap === "siap" || x.tahap === "gagal")) {
      ubah(b.kunci, { tahap: "unggah", persen: 0, ket: "Mengunggah..." });
      try {
        const h = await unggahDokumen(b.berkas, b.tahun, indeksOtomatis, (p) => ubah(b.kunci, { persen: p }));
        if (h.pekerjaan_id) ubah(b.kunci, { tahap: "indeks", persen: 0, ket: "Menunggu antrean indeks...", pekerjaan: h.pekerjaan_id });
        else ubah(b.kunci, { tahap: "selesai", persen: 100, ket: "Terunggah, belum diindeks" });
      } catch (e) {
        ubah(b.kunci, { tahap: "gagal", persen: 0, ket: e instanceof Error ? e.message : "Gagal mengunggah" });
      }
    }
    setBerjalan(false);
  };

  const adaIndeks = butir.some((b) => b.tahap === "indeks");
  useEffect(() => {
    if (!adaIndeks) return;
    const t = setInterval(() => {
      for (const b of terbaru.current) {
        if (b.tahap !== "indeks" || !b.pekerjaan) continue;
        const k = b.kunci;
        ambilPekerjaan(b.pekerjaan)
          .then((j) => {
            if (j.status === "selesai") ubah(k, { tahap: "selesai", persen: 100, ket: "Selesai diindeks" });
            else if (j.status === "gagal") ubah(k, { tahap: "gagal", persen: 0, ket: j.pesan || "Pengindeksan gagal" });
            else ubah(k, { persen: j.persen, ket: j.tahap });
          })
          .catch(() => undefined);
      }
    }, 1200);
    return () => clearInterval(t);
  }, [adaIndeks]);

  const siap = butir.filter((b) => b.tahap === "siap" || b.tahap === "gagal").length;
  const sibuk = berjalan || adaIndeks;
  const semuaSelesai = butir.length > 0 && butir.every((b) => b.tahap === "selesai");

  return (
    <div className="unggah">
      <div
        className={`dropzone ${seret ? "seret" : ""}`}
        role="button"
        tabIndex={0}
        aria-label="Pilih atau seret berkas PDF"
        onClick={() => inputRef.current?.click()}
        onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), inputRef.current?.click())}
        onDragOver={(e) => { e.preventDefault(); setSeret(true); }}
        onDragLeave={() => setSeret(false)}
        onDrop={(e) => { e.preventDefault(); setSeret(false); tambah(e.dataTransfer.files); }}
      >
        <span className="ikon-lingkar besar"><Ikon n="unggah" ukuran={26} /></span>
        <strong>Seret berkas PDF ke sini, atau klik untuk memilih</strong>
        <span className="catatan">Laporan tahunan dalam format PDF, maksimal {MAKS_MB} MB per berkas. Beberapa berkas sekaligus boleh.</span>
        <input
          ref={inputRef} type="file" accept="application/pdf,.pdf" multiple hidden
          onChange={(e) => { if (e.target.files) tambah(e.target.files); e.target.value = ""; }}
        />
      </div>

      {ditolak.length > 0 && (
        <div className="galat" role="alert">
          <b>Tidak ditambahkan:</b>
          <ul>{ditolak.map((d) => <li key={d}>{d}</li>)}</ul>
        </div>
      )}

      {butir.length > 0 && (
        <ul className="daftar-unggah">
          {butir.map((b) => (
            <li key={b.kunci} className={`u-${b.tahap}`}>
              <div className="u-baris">
                <Ikon n="dokumen" />
                <div className="u-nama">
                  <span title={b.berkas.name}>{b.berkas.name}</span>
                  <small>
                    {ukuran(Math.max(1, Math.round(b.berkas.size / 1024)))}
                    {b.sudahAda && <span className="peringatan-kecil"> · nama sudah ada, akan menggantikan</span>}
                  </small>
                </div>
                <label className="tahun">
                  <span>Tahun</span>
                  <input
                    type="number" min={2000} max={2099} value={b.tahun ?? ""} disabled={b.tahap !== "siap"}
                    onChange={(e) => ubah(b.kunci, { tahun: e.target.value ? Number(e.target.value) : null })}
                  />
                </label>
                {b.tahap === "siap" && (
                  <button className="ikon-bulat kecil" onClick={() => setButir((x) => x.filter((y) => y.kunci !== b.kunci))} aria-label={`Hapus ${b.berkas.name} dari daftar`}>
                    <Ikon n="silang" ukuran={16} />
                  </button>
                )}
                {b.tahap === "selesai" && <span className="u-centang"><Ikon n="centang" ukuran={18} /></span>}
              </div>
              {(b.tahap === "unggah" || b.tahap === "indeks") && (
                <div className="progres" role="progressbar" aria-valuenow={b.persen} aria-valuemin={0} aria-valuemax={100}>
                  <i style={{ width: `${b.persen}%` }} />
                </div>
              )}
              <p className={`u-ket ${b.tahap === "gagal" ? "gagal" : ""}`}>
                {b.tahap === "unggah" ? `Mengunggah ${b.persen}%` : b.tahap === "indeks" ? `${b.ket} (${b.persen}%)` : b.ket}
              </p>
            </li>
          ))}
        </ul>
      )}

      <div className="unggah-kaki">
        <label className="centang-label">
          <input type="checkbox" checked={indeksOtomatis} onChange={(e) => setIndeksOtomatis(e.target.checked)} disabled={sibuk} />
          <span>Langsung indeks setelah diunggah</span>
        </label>
        <div className="aksi-kanan">
          {semuaSelesai && <button className="tombol sekunder" onClick={() => onPindah("dokumen")}>Lihat daftar dokumen</button>}
          <button className="tombol" onClick={() => void mulai()} disabled={siap === 0 || sibuk}>
            <Ikon n="unggah" ukuran={18} /> {sibuk ? "Memproses..." : siap > 0 ? `Unggah ${siap} berkas` : "Unggah"}
          </button>
        </div>
      </div>
      <p className="catatan">Tahapan: unggah, baca PDF, pecah teks, buat embedding, simpan ke Milvus. Pengindeksan PDF besar bisa memakan beberapa menit.</p>
    </div>
  );
}
