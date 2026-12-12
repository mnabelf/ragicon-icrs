import { useCallback, useEffect, useRef, useState } from "react";
import { daftarDokumen, hapusDokumen, indeksDokumen, potonganDokumen } from "../../data";
import { angka, tanggal, ukuran, waktu } from "../../format";
import type { Dokumen, PotonganHalaman, StatusDok } from "../../types";
import { Ikon } from "../Icons";

const LABEL: Record<StatusDok, string> = { terindeks: "Terindeks", menunggu: "Menunggu", memproses: "Memproses", gagal: "Gagal" };
const pesan = (e: unknown) => (e instanceof Error ? e.message : "Terjadi kesalahan");

export function StatusBadge({ s }: { s: StatusDok }) {
  return <span className={`status status-${s}`}>{s === "memproses" && <i className="titik" aria-hidden="true" />}{LABEL[s]}</span>;
}

function Rincian({ dok, onTutup, onUbah }: { dok: Dokumen; onTutup: () => void; onUbah: () => Promise<void> }) {
  const [hal, setHal] = useState(1);
  const [cari, setCari] = useState("");
  const [cariFinal, setCariFinal] = useState("");
  const [data, setData] = useState<PotonganHalaman | null>(null);
  const [galat, setGalat] = useState("");
  const [sibuk, setSibuk] = useState(false);
  const PER = 8;

  useEffect(() => {
    const t = setTimeout(() => {
      setCariFinal(cari);
      setHal(1);
    }, 350);
    return () => clearTimeout(t);
  }, [cari]);

  useEffect(() => {
    setHal(1);
    setCari("");
    setCariFinal("");
  }, [dok.id]);

  useEffect(() => {
    if (dok.status !== "terindeks") {
      setData(null);
      return;
    }
    let batal = false;
    potonganDokumen(dok.id, hal, PER, cariFinal)
      .then((d) => !batal && setData(d))
      .catch((e) => !batal && setGalat(pesan(e)));
    return () => {
      batal = true;
    };
  }, [dok.id, dok.status, hal, cariFinal]);

  const indeks = async () => {
    setSibuk(true);
    setGalat("");
    try {
      await indeksDokumen(dok.id);
      await onUbah();
    } catch (e) {
      setGalat(pesan(e));
    } finally {
      setSibuk(false);
    }
  };

  const hapus = async () => {
    if (!window.confirm(`Hapus "${dok.nama}" beserta potongan teksnya dari indeks? Berkas PDF di server ikut terhapus dan tindakan ini tidak bisa dibatalkan.`)) return;
    setSibuk(true);
    try {
      await hapusDokumen(dok.id);
      onTutup();
      await onUbah();
    } catch (e) {
      setGalat(pesan(e));
      setSibuk(false);
    }
  };

  const halaman = data ? Math.max(1, Math.ceil(data.total / PER)) : 1;
  const meta: [string, string][] = [
    ["Tahun", dok.tahun ? String(dok.tahun) : "—"],
    ["Halaman", dok.halaman ? angka(dok.halaman) : "—"],
    ["Potongan", angka(dok.chunk)],
    ["Ukuran", ukuran(dok.ukuran_kb)],
    ["Diunggah", tanggal(dok.diunggah)],
    ["Diindeks", dok.diindeks ? waktu(dok.diindeks) : "—"],
  ];

  return (
    <aside className="rincian-dok" aria-label={`Rincian ${dok.nama}`}>
      <div className="rd-kepala">
        <div>
          <h3 title={dok.nama}>{dok.nama}</h3>
          <StatusBadge s={dok.status} />
        </div>
        <button className="ikon-bulat kecil" onClick={onTutup} aria-label="Tutup rincian"><Ikon n="silang" ukuran={16} /></button>
      </div>

      <dl className="meta">
        {meta.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}
      </dl>

      {dok.galat && <p className="galat" role="alert">{dok.galat}</p>}
      {galat && <p className="galat" role="alert">{galat}</p>}

      <div className="rd-aksi">
        <button className="tombol" onClick={indeks} disabled={sibuk || dok.status === "memproses"}>
          <Ikon n="segarkan" ukuran={16} /> {dok.status === "terindeks" ? "Indeks ulang" : "Indeks sekarang"}
        </button>
        <button className="tombol bahaya" onClick={hapus} disabled={sibuk || dok.status === "memproses"}>
          <Ikon n="sampah" ukuran={16} /> Hapus
        </button>
      </div>

      <h4>Isi terindeks</h4>
      {dok.status === "memproses" && <p className="catatan">Sedang diindeks. Daftar potongan muncul setelah selesai.</p>}
      {(dok.status === "menunggu" || dok.status === "gagal") && <p className="catatan">Belum ada potongan teks. Jalankan indeks untuk membuatnya.</p>}
      {dok.status === "terindeks" && (
        <>
          <label className="kotak-cari">
            <Ikon n="cari" ukuran={16} />
            <input value={cari} onChange={(e) => setCari(e.target.value)} placeholder="Cari di potongan teks..." aria-label="Cari di potongan" />
          </label>
          <ol className="potongan" start={(hal - 1) * PER + 1}>
            {(data?.item ?? []).map((p) => (
              <li key={p.no}>
                <span className="no">#{angka(p.no)}{p.hal ? ` · hal. ${p.hal}` : ""}</span>
                <p>{p.teks}</p>
              </li>
            ))}
            {data && data.item.length === 0 && <li className="catatan">Tidak ada potongan yang cocok.</li>}
          </ol>
          <div className="pager">
            <span className="catatan">{data ? angka(data.total) : "…"} potongan</span>
            <div className="pager-tombol">
              <button onClick={() => setHal(hal - 1)} disabled={hal <= 1} aria-label="Sebelumnya"><Ikon n="kiri" ukuran={16} /></button>
              <span>{hal} / {halaman}</span>
              <button onClick={() => setHal(hal + 1)} disabled={hal >= halaman} aria-label="Berikutnya"><Ikon n="kanan" ukuran={16} /></button>
            </div>
          </div>
        </>
      )}
    </aside>
  );
}

export function DokViewer({ aktif }: { aktif: boolean }) {
  const [dok, setDok] = useState<Dokumen[] | null>(null);
  const [galat, setGalat] = useState("");
  const [status, setStatus] = useState<"semua" | StatusDok>("semua");
  const [cari, setCari] = useState("");
  const [terpilih, setTerpilih] = useState<string | null>(null);

  const terakhir = useRef(0);
  const muat = useCallback(async () => {
    try {
      setDok(await daftarDokumen());
      setGalat("");
      terakhir.current = Date.now();
    } catch (e) {
      setGalat(pesan(e));
    }
  }, []);

  // Muat saat pertama dipasang; saat dibuka kembali, segarkan diam-diam bila datanya sudah lebih dari setengah menit.
  useEffect(() => {
    if (terakhir.current === 0 || (aktif && Date.now() - terakhir.current > 30000)) void muat();
  }, [aktif, muat]);

  const adaProses = dok?.some((d) => d.status === "memproses") ?? false;
  useEffect(() => {
    if (!adaProses || !aktif) return;
    const t = setInterval(() => void muat(), 2000);
    return () => clearInterval(t);
  }, [adaProses, aktif, muat]);

  if (galat && !dok) return <p className="galat">{galat}</p>;
  if (!dok) return <p className="catatan">Memuat daftar dokumen...</p>;

  const q = cari.trim().toLowerCase();
  const tampil = dok
    .filter((d) => (status === "semua" || d.status === status) && (!q || d.nama.toLowerCase().includes(q) || String(d.tahun ?? "").includes(q)))
    .sort((a, b) => (b.tahun ?? 0) - (a.tahun ?? 0) || a.nama.localeCompare(b.nama));
  const hitung = (s: StatusDok) => dok.filter((d) => d.status === s).length;
  const terbuka = dok.find((d) => d.id === terpilih) ?? null;

  return (
    <div className={`dok-tata ${terbuka ? "ada-rincian" : ""}`}>
      <div className="dok-utama">
        <div className="bilah-alat">
          <label className="kotak-cari">
            <Ikon n="cari" ukuran={16} />
            <input value={cari} onChange={(e) => setCari(e.target.value)} placeholder="Cari nama atau tahun..." aria-label="Cari dokumen" />
          </label>
          <div className="filter-status" role="group" aria-label="Filter status">
            {(["semua", "terindeks", "menunggu", "memproses", "gagal"] as const).map((s) => (
              <button key={s} className={status === s ? "aktif" : ""} aria-pressed={status === s} onClick={() => setStatus(s)}>
                {s === "semua" ? `Semua (${dok.length})` : `${LABEL[s]} (${hitung(s)})`}
              </button>
            ))}
          </div>
        </div>
        {galat && <p className="galat" role="alert">{galat}</p>}

        <div className="grid-data">
          <table className="tabel-dok">
            <thead>
              <tr><th>Berkas</th><th className="angka">Tahun</th><th className="angka">Hal.</th><th className="angka">Potongan</th><th className="angka">Ukuran</th><th>Status</th><th>Diindeks</th></tr>
            </thead>
            <tbody>
              {tampil.map((d) => (
                <tr key={d.id} className={d.id === terpilih ? "dipilih" : ""} onClick={() => setTerpilih(d.id)} tabIndex={0}
                  onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), setTerpilih(d.id))} aria-selected={d.id === terpilih}>
                  <td><span className="nama-berkas"><Ikon n="dokumen" ukuran={16} />{d.nama}</span></td>
                  <td className="angka">{d.tahun ?? "—"}</td>
                  <td className="angka">{d.halaman ?? "—"}</td>
                  <td className="angka">{d.chunk ? angka(d.chunk) : "—"}</td>
                  <td className="angka">{ukuran(d.ukuran_kb)}</td>
                  <td><StatusBadge s={d.status} /></td>
                  <td>{d.diindeks ? tanggal(d.diindeks) : "—"}</td>
                </tr>
              ))}
              {tampil.length === 0 && <tr><td className="kosong-tabel" colSpan={7}>Tidak ada dokumen yang cocok.</td></tr>}
            </tbody>
          </table>
        </div>
        <p className="catatan">Klik baris untuk melihat isi terindeks, mengindeks ulang, atau menghapus.</p>
      </div>
      {terbuka && <Rincian dok={terbuka} onTutup={() => setTerpilih(null)} onUbah={muat} />}
    </div>
  );
}
