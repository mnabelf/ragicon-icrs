import { useCallback, useEffect, useRef, useState } from "react";
import { ambilRingkasan } from "../../data";
import { angka, waktu } from "../../format";
import type { Ringkasan as DataRingkasan, SubDasbor } from "../../types";
import { Ikon } from "../Icons";

export function Ringkasan({ onPindah, aktif }: { onPindah: (s: SubDasbor) => void; aktif: boolean }) {
  const [d, setD] = useState<DataRingkasan | null>(null);
  const [galat, setGalat] = useState("");
  const terakhir = useRef(0);

  const muat = useCallback(() => {
    ambilRingkasan()
      .then((x) => {
        setD(x);
        setGalat("");
        terakhir.current = Date.now();
      })
      .catch((e) => setGalat(e instanceof Error ? e.message : "Gagal memuat ringkasan"));
  }, []);

  // Muat saat pertama dipasang; saat dibuka kembali, segarkan diam-diam hanya bila datanya sudah lebih dari semenit.
  useEffect(() => {
    if (terakhir.current === 0 || (aktif && Date.now() - terakhir.current > 60000)) muat();
  }, [aktif, muat]);

  if (!d) return galat ? <p className="galat">{galat}</p> : <p className="catatan">Memuat...</p>;

  const kartu: { ikon: string; judul: string; nilai: string; ket: string; ke: SubDasbor }[] = [
    { ikon: "dokumen", judul: "Dokumen terindeks", nilai: `${d.terindeks} / ${d.dokumen}`, ket: "dari seluruh berkas", ke: "dokumen" },
    { ikon: "tabel", judul: "Potongan teks", nilai: angka(d.chunk), ket: "tersimpan di Milvus", ke: "dokumen" },
    { ikon: "basisdata", judul: "Tabel dan view", nilai: angka(d.tabel), ket: "di database NusaNet", ke: "database" },
    { ikon: "chat", judul: "Baris data", nilai: angka(d.baris_db), ket: "total baris tabel", ke: "database" },
  ];

  return (
    <div className="ringkasan">
      <div className="kartu-stat-grid">
        {kartu.map((k) => (
          <button key={k.judul} className="kartu-stat" onClick={() => onPindah(k.ke)}>
            <span className="ikon-lingkar"><Ikon n={k.ikon} /></span>
            <span className="stat-nilai">{k.nilai}</span>
            <span className="stat-judul">{k.judul}</span>
            <span className="stat-ket">{k.ket}</span>
          </button>
        ))}
      </div>

      <div className="dua-kolom">
        <section className="blok">
          <h3>Status layanan</h3>
          <ul className="daftar-status">
            {d.layanan.map((l) => (
              <li key={l.nama}>
                <i className={`lampu ${l.ok === true ? "ok" : l.ok === false ? "mati" : "tak"}`} aria-hidden="true" />
                <span className="nm">{l.nama}</span>
                <span className="ket">{l.ok === true ? "Terhubung" : l.ok === false ? "Bermasalah" : "Belum diperiksa"}{l.ket ? ` · ${l.ket}` : ""}</span>
              </li>
            ))}
          </ul>
        </section>
        <section className="blok">
          <h3>Aktivitas terakhir</h3>
          {d.aktivitas.length === 0 ? <p className="catatan">Belum ada aktivitas.</p> : (
            <ul className="daftar-aktivitas">
              {d.aktivitas.map((a, i) => (
                <li key={i}><span className="wkt">{waktu(a.waktu)}</span><span>{a.teks}</span></li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <div className="aksi-cepat">
        <button className="tombol" onClick={() => onPindah("tambah")}><Ikon n="unggah" ukuran={18} /> Tambah dokumen</button>
        <button className="tombol sekunder" onClick={() => onPindah("database")}><Ikon n="basisdata" ukuran={18} /> Lihat database</button>
      </div>
    </div>
  );
}
