import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ambilAnalisis, ambilRingkasanModel } from "../../data";
import { angka, desimal, nilaiTampil, tanggal, waktu } from "../../format";
import type { Analisis as DataAnalisis, KartuFakta, MetrikPeta, RingkasanEksekutif } from "../../types";
import { Ikon } from "../Icons";
import { Batang, GarisBulanan } from "./Grafik";
import { PetaIndonesia, kelompokkan, warnaMetrik } from "./PetaIndonesia";
import type { Kelompok } from "./PetaIndonesia";

const pesan = (e: unknown) => (e instanceof Error ? e.message : "Terjadi kesalahan");

function KartuFaktaView({ k }: { k: KartuFakta }) {
  return (
    <article className={`kartu-fakta nada-${k.nada}`}>
      <div className="kf-atas">
        <span className="ikon-lingkar"><Ikon n={k.ikon} /></span>
        <span className="kf-judul">{k.judul}</span>
      </div>
      <div className="kf-nilai">{nilaiTampil(k.format, k.nilai, k.teks)}{k.format === "skor" && k.nilai !== null && <small> / 5</small>}</div>
      {k.tren && (
        <span className={`kf-tren ${k.tren.baik === false ? "buruk" : "baik"}`}>
          <Ikon n={k.tren.arah === "turun" ? "tren_turun" : "tren_naik"} ukuran={14} /> {k.tren.teks}
        </span>
      )}
      <p className="kf-ket">{k.ket}</p>
    </article>
  );
}

type StatusRingkas = { status: "memuat" } | { status: "siap"; data: RingkasanEksekutif } | { status: "galat"; galat: string };

function Daftar({ judul, butir, ikon }: { judul: string; butir: string[]; ikon: string }) {
  if (!butir.length) return null;
  return (
    <div className="rm-daftar">
      <h4><Ikon n={ikon} ukuran={16} /> {judul}</h4>
      <ul>{butir.map((b, i) => <li key={i}>{b}</li>)}</ul>
    </div>
  );
}

function RingkasanModel({ s, onUlang }: { s: StatusRingkas; onUlang: () => void }) {
  return (
    <section className="blok ringkas-model" aria-label="Ringkasan eksekutif">
      <div className="rm-kepala">
        <h3><Ikon n="kilau" ukuran={18} /> Ringkasan eksekutif</h3>
        {s.status === "siap" && <span className="tag">{s.data.contoh ? "teks contoh" : `oleh model ${s.data.model}`}</span>}
        <button className="tombol sekunder rm-ulang" onClick={onUlang} disabled={s.status === "memuat"}>
          <Ikon n="segarkan" ukuran={16} /> {s.status === "memuat" ? "Menyusun..." : "Buat ulang"}
        </button>
      </div>
      {s.status === "memuat" && (
        <div className="rm-kerangka" role="status" aria-live="polite">
          <p className="catatan">Model sedang menyusun ringkasan dari data analisis. Ini bisa memakan waktu hingga satu menit; halaman lain tetap bisa dipakai.</p>
          <i /><i /><i />
        </div>
      )}
      {s.status === "galat" && <p className="galat" role="alert">{s.galat}</p>}
      {s.status === "siap" && (
        <>
          {s.data.judul && <h4 className="rm-judul">{s.data.judul}</h4>}
          <p className="rm-ringkasan">{s.data.ringkasan}</p>
          <div className="rm-kolom">
            <Daftar judul="Temuan utama" butir={s.data.temuan} ikon="grafik" />
            <Daftar judul="Risiko" butir={s.data.risiko} ikon="peringatan" />
            <Daftar judul="Rekomendasi" butir={s.data.rekomendasi} ikon="centang" />
          </div>
          {s.data.format_bebas && <p className="catatan">Model tidak mengikuti format yang diminta, jadi teksnya ditampilkan apa adanya.</p>}
          {s.data.peringatan.length > 0 && (
            <p className="peringatan-angka" role="alert">
              <Ikon n="peringatan" ukuran={16} /> Angka berikut belum bisa dicocokkan dengan data: <b>{s.data.peringatan.join(", ")}</b>. Periksa sebelum dipakai.
            </p>
          )}
          <p className="catatan kecil">
            Disusun {waktu(s.data.dibuat)}{s.data.dari_cache ? ", disimpan karena data tidak berubah" : ""}. Ringkasan dibuat model dari data di halaman ini; selalu cocokkan angkanya.
          </p>
        </>
      )}
    </section>
  );
}

function Samping({ kelompok, metrik, metrikId, terpilih, onPilih }: { kelompok: Kelompok[]; metrik: MetrikPeta[]; metrikId: string; terpilih: string | null; onPilih: (n: string | null) => void }) {
  const m = metrik.find((x) => x.id === metrikId);
  const k = kelompok.find((x) => x.nama === terpilih);
  const urut = useMemo(() => (m ? kelompok.filter((x) => typeof x.nilai[m.id] === "number").sort((a, b) => (b.nilai[m.id] as number) - (a.nilai[m.id] as number)) : []), [kelompok, m]);
  if (k) {
    return (
      <aside className="peta-samping" aria-label={`Rincian ${k.nama}`}>
        <div className="ps-kepala">
          <div><h4>{k.nama}</h4>{k.anggota.length > 1 && <p className="catatan kecil">{k.anggota.join(", ")}</p>}</div>
          <button className="ikon-bulat kecil" onClick={() => onPilih(null)} aria-label="Tutup rincian"><Ikon n="silang" ukuran={16} /></button>
        </div>
        <ul className="ps-baris">
          {metrik.filter((x) => x.tersedia && typeof k.nilai[x.id] === "number").map((x) => {
            const daftar = kelompok.filter((y) => typeof y.nilai[x.id] === "number").sort((a, b) => (b.nilai[x.id] as number) - (a.nilai[x.id] as number));
            const peringkat = daftar.findIndex((y) => y.nama === k.nama) + 1;
            const jumlah = x.id === "kepuasan" ? 0 : daftar.reduce((a, y) => a + (y.nilai[x.id] as number), 0);
            return (
              <li key={x.id}>
                <span>{x.label}</span>
                <b>{nilaiTampil(x.format, k.nilai[x.id])}</b>
                <small>#{peringkat} dari {daftar.length}{jumlah > 0 ? `, ${desimal(((k.nilai[x.id] as number) / jumlah) * 100, 1)}% dari total` : ""}</small>
              </li>
            );
          })}
        </ul>
      </aside>
    );
  }
  return (
    <aside className="peta-samping" aria-label="Peringkat wilayah">
      <h4>Peringkat: {m?.label}</h4>
      <ol className="peringkat">
        {urut.slice(0, 10).map((x, i) => {
          const v = x.nilai[m!.id] as number, maks = (urut[0].nilai[m!.id] as number) || 1;
          return (
            <li key={x.nama}>
              <button onClick={() => onPilih(x.nama)}>
                <span className="no">{i + 1}</span><span className="nm">{x.nama}</span><b>{nilaiTampil(m!.format, v)}</b>
                <i style={{ width: `${Math.max(3, m!.id === "kepuasan" ? ((v - 3) / 2) * 100 : (v / maks) * 100)}%`, background: warnaMetrik(m!, m!.id === "kepuasan" ? (v - 3) / 2 : v / maks) }} />
              </button>
            </li>
          );
        })}
      </ol>
      <p className="catatan kecil">Klik wilayah di peta atau di daftar untuk melihat rincian.</p>
    </aside>
  );
}

export function Analisis({ aktif }: { aktif: boolean }) {
  const [d, setD] = useState<DataAnalisis | null>(null);
  const [galat, setGalat] = useState("");
  const [segar, setSegar] = useState(false);
  const [ringkas, setRingkas] = useState<StatusRingkas>({ status: "memuat" });
  const [metrikId, setMetrikId] = useState("pelanggan_aktif");
  const [terpilih, setTerpilih] = useState<string | null>(null);
  const terakhir = useRef(0);
  const mulaiRingkas = useRef(false);

  const muatRingkasan = useCallback((ulang: boolean) => {
    setRingkas({ status: "memuat" });
    ambilRingkasanModel(ulang).then((data) => setRingkas({ status: "siap", data })).catch((e) => setRingkas({ status: "galat", galat: pesan(e) }));
  }, []);

  const muat = useCallback((paksa: boolean) => {
    setSegar(true);
    return ambilAnalisis(paksa)
      .then((x) => {
        setD(x);
        setGalat("");
        terakhir.current = Date.now();
        setMetrikId((id) => (x.peta.metrik.some((m) => m.id === id && m.tersedia) ? id : (x.peta.metrik.find((m) => m.tersedia)?.id ?? id)));
        return true;
      })
      .catch((e) => {
        setGalat(pesan(e));
        return false;
      })
      .finally(() => setSegar(false));
  }, []);

  // Muat saat pertama dipasang; saat dibuka kembali, segarkan diam-diam bila datanya sudah lebih dari dua menit.
  useEffect(() => {
    if (terakhir.current === 0 || (aktif && Date.now() - terakhir.current > 120000)) void muat(false);
  }, [aktif, muat]);

  // Ringkasan model diminta sekali setelah data pertama tiba; server memakai hasil tersimpan bila data tidak berubah.
  useEffect(() => {
    if (d && !mulaiRingkas.current) {
      mulaiRingkas.current = true;
      muatRingkasan(false);
    }
  }, [d, muatRingkasan]);

  const kelompok = useMemo(() => (d ? kelompokkan(d.peta.wilayah, d.peta.metrik) : []), [d]);

  if (!d) return galat ? <p className="galat" role="alert">{galat}</p> : <p className="catatan">Menghitung analisis dari database...</p>;
  const g = d.grafik;
  const segarkan = () => void muat(true).then((ok) => ok && muatRingkasan(false));

  return (
    <div className="analisis">
      <div className="a-kepala">
        <div>
          <h3>Analisis database NusaNet</h3>
          <p className="catatan">
            Data hingga {tanggal(d.data_hingga)}{d.periode_12b ? `, periode 12 bulan: ${d.periode_12b}` : ""}. Dihitung {waktu(d.diperbarui)}. Data fiktif untuk demo.
          </p>
        </div>
        <button className="tombol sekunder" onClick={segarkan} disabled={segar}><Ikon n="segarkan" ukuran={16} /> {segar ? "Menghitung..." : "Segarkan"}</button>
      </div>
      {galat && <p className="galat" role="alert">{galat}</p>}

      <div className="kartu-fakta-grid">{d.kartu.map((k) => <KartuFaktaView key={k.id} k={k} />)}</div>

      <RingkasanModel s={ringkas} onUlang={() => muatRingkasan(true)} />

      <section className="blok peta-blok">
        <h3><Ikon n="pin" ukuran={18} /> Peta sebaran per wilayah</h3>
        {d.peta.metrik.some((m) => m.tersedia) ? (
          <div className="peta-tata">
            <PetaIndonesia kelompok={kelompok} metrik={d.peta.metrik} metrikId={metrikId} onMetrik={setMetrikId} terpilih={terpilih} onPilih={setTerpilih} />
            <Samping kelompok={kelompok} metrik={d.peta.metrik} metrikId={metrikId} terpilih={terpilih} onPilih={setTerpilih} />
          </div>
        ) : <p className="catatan">Belum ada metrik per wilayah yang bisa dihitung dari database ini.</p>}
      </section>

      <div className="grafik-grid">
        {g.pendapatan_bulanan && <section className="blok lebar"><h3>Pendapatan bulanan</h3><GarisBulanan data={g.pendapatan_bulanan} /></section>}
        {g.kepuasan_durasi && (
          <section className="blok">
            <h3>Kepuasan menurut lama penanganan tiket</h3>
            <Batang data={g.kepuasan_durasi} maks={5} tampil={(n) => desimal(n, 2)} nada={(t) => warnaMetrik({ id: "kepuasan", label: "", format: "skor", lebih_baik: "tinggi", tersedia: true }, (t.nilai - 3) / 2)} />
            <p className="catatan kecil">Skor 1 sampai 5; n adalah jumlah survei.</p>
          </section>
        )}
        {g.paket && <section className="blok"><h3>Langganan per paket</h3><Batang data={g.paket} /></section>}
        {g.insiden_penyebab && <section className="blok"><h3>Insiden menurut penyebab</h3><Batang data={g.insiden_penyebab} /></section>}
        {g.insiden_tingkat && <section className="blok"><h3>Insiden menurut tingkat</h3><Batang data={g.insiden_tingkat} /></section>}
        {g.tiket_kategori && <section className="blok"><h3>Tiket menurut kategori</h3><Batang data={g.tiket_kategori} /></section>}
        {g.status_pelanggan && <section className="blok"><h3>Status pelanggan</h3><Batang data={g.status_pelanggan} tampil={(n) => `${angka(n)}`} /></section>}
      </div>

      {d.catatan.length > 0 && (
        <details className="blok catatan-analisis">
          <summary>Bagian yang tidak bisa dihitung ({d.catatan.length})</summary>
          <p className="catatan">Biasanya nama tabel atau kolom di database berbeda dari dugaan, atau akun tidak punya izin baca. Bagian lain tetap dihitung.</p>
          <ul>{d.catatan.map((c) => <li key={c}>{c}</li>)}</ul>
        </details>
      )}
    </div>
  );
}
