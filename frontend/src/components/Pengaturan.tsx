import { useEffect, useState } from "react";
import { ALAT } from "../alat";
import { adaKodeAdmin, ambilRingkasan, aturKodeAdmin } from "../data";
import type { Alat, InfoServer, Ringkasan, Tema } from "../types";
import { useSetelan } from "../useSetelan";
import { Ikon } from "./Icons";

function Saklar({ nyala, onUbah, label }: { nyala: boolean; onUbah: (v: boolean) => void; label: string }) {
  return (
    <button role="switch" aria-checked={nyala} aria-label={label} className={`saklar ${nyala ? "nyala" : ""}`} onClick={() => onUbah(!nyala)}>
      <i />
    </button>
  );
}

interface Props {
  jumlahSesi: number;
  onHapusSemua: () => void;
  info: InfoServer;
  bisaKeluar: boolean;
  onKeluar: () => void;
}

const TEMA: { id: Tema; label: string; ikon: string }[] = [
  { id: "terang", label: "Terang", ikon: "matahari" },
  { id: "gelap", label: "Gelap", ikon: "bulan" },
  { id: "sistem", label: "Ikuti sistem", ikon: "setelan" },
];

export function Pengaturan({ jumlahSesi, onHapusSemua, info, bisaKeluar, onKeluar }: Props) {
  const [s, ubah] = useSetelan();
  const [kode, setKode] = useState("");
  const [tersimpan, setTersimpan] = useState(adaKodeAdmin());
  const [status, setStatus] = useState<Ringkasan | null>(null);
  const [galatStatus, setGalatStatus] = useState("");
  useEffect(() => {
    ambilRingkasan().then(setStatus).catch((e) => setGalatStatus(e instanceof Error ? e.message : "Gagal memuat status"));
  }, []);
  const ganti = (id: Alat) => ubah({ alatBawaan: s.alatBawaan.includes(id) ? s.alatBawaan.filter((x) => x !== id) : [...s.alatBawaan, id] });

  return (
    <section className="panel pengaturan" aria-label="Pengaturan">
      <div className="dasbor-kepala"><h2>Pengaturan</h2></div>
      <div className="dasbor-isi">
        <section className="blok">
          <h3>Tampilan</h3>
          <div className="baris-set">
            <div><b>Tema</b><p className="catatan">Pilih terang, gelap, atau ikuti pengaturan perangkat.</p></div>
            <div className="segmen" role="group" aria-label="Tema">
              {TEMA.map((t) => (
                <button key={t.id} className={s.tema === t.id ? "aktif" : ""} aria-pressed={s.tema === t.id} onClick={() => ubah({ tema: t.id })}>
                  <Ikon n={t.ikon} ukuran={16} /> {t.label}
                </button>
              ))}
            </div>
          </div>
          <div className="baris-set">
            <div><b>Animasi</b><p className="catatan">Matikan untuk mengurangi gerakan (bola cahaya, indikator).</p></div>
            <Saklar nyala={s.gerakan} onUbah={(v) => ubah({ gerakan: v })} label="Animasi" />
          </div>
          <div className="baris-set">
            <div><b>Sidebar diciutkan</b><p className="catatan">Tampilkan sidebar sebagai deretan ikon saja.</p></div>
            <Saklar nyala={s.sidebarMini} onUbah={(v) => ubah({ sidebarMini: v })} label="Sidebar diciutkan" />
          </div>
        </section>

        <section className="blok">
          <h3>Chat</h3>
          <div className="baris-set">
            <div><b>Sumber bawaan</b><p className="catatan">Dipilih otomatis di setiap chat baru. Kosongkan semua untuk mode otomatis.</p></div>
            <div className="alat">
              {ALAT.map((a) => (
                <button key={a.id} className={`chip-alat ${s.alatBawaan.includes(a.id) ? "aktif" : ""}`} aria-pressed={s.alatBawaan.includes(a.id)} onClick={() => ganti(a.id)} title={a.ket}>
                  <Ikon n={a.ikon} ukuran={16} /> <span>{a.label}</span>
                </button>
              ))}
            </div>
          </div>
          <div className="baris-set">
            <div><b>Buka rincian otomatis</b><p className="catatan">Query SQL dan daftar sumber langsung terbuka di setiap jawaban.</p></div>
            <Saklar nyala={s.rincianTerbuka} onUbah={(v) => ubah({ rincianTerbuka: v })} label="Buka rincian otomatis" />
          </div>
        </section>

        <section className="blok">
          <h3>Data</h3>
          <div className="baris-set">
            <div><b>Riwayat chat</b><p className="catatan">{jumlahSesi} percakapan tersimpan di browser ini.</p></div>
            <button
              className="tombol bahaya" disabled={jumlahSesi === 0}
              onClick={() => window.confirm("Hapus semua riwayat chat di browser ini?") && onHapusSemua()}
            >
              <Ikon n="sampah" ukuran={16} /> Hapus semua
            </button>
          </div>
          {bisaKeluar && (
            <div className="baris-set">
              <div><b>Kode akses</b><p className="catatan">Keluar dan masukkan kode akses lagi.</p></div>
              <button className="tombol sekunder" onClick={onKeluar}><Ikon n="keluar" ukuran={16} /> Keluar</button>
            </div>
          )}
        </section>

        <section className="blok">
          <h3>Akses admin</h3>
          <div className="baris-set">
            <div>
              <b>Kode admin</b>
              <p className="catatan">
                Dibutuhkan untuk unggah, indeks, dan hapus dokumen. Disimpan hanya selama sesi browser ini.
                {tersimpan ? " Kode sudah tersimpan." : ""}
              </p>
            </div>
            <form className="form-admin" onSubmit={(e) => { e.preventDefault(); aturKodeAdmin(kode.trim()); setTersimpan(kode.trim() !== ""); setKode(""); }}>
              <input type="password" autoComplete="off" value={kode} onChange={(e) => setKode(e.target.value)} placeholder="Kode admin" aria-label="Kode admin" />
              <button type="submit" className="tombol" disabled={!kode.trim()}>Simpan</button>
              {tersimpan && <button type="button" className="tombol sekunder" onClick={() => { aturKodeAdmin(""); setTersimpan(false); }}>Hapus</button>}
            </form>
          </div>
        </section>

        <section className="blok">
          <h3>Status sistem</h3>
          {galatStatus && <p className="galat">{galatStatus}</p>}
          {!status && !galatStatus && <p className="catatan">Memeriksa...</p>}
          {status && (
            <>
              <ul className="daftar-status">
                {status.layanan.map((l) => (
                  <li key={l.nama}>
                    <i className={`lampu ${l.ok === true ? "ok" : l.ok === false ? "mati" : "tak"}`} aria-hidden="true" />
                    <span className="nm">{l.nama}</span>
                    <span className="ket">{l.ok === true ? "Terhubung" : l.ok === false ? "Bermasalah" : "Belum diperiksa"}{l.ket ? ` · ${l.ket}` : ""}</span>
                  </li>
                ))}
              </ul>
              <p className="catatan">Dokumen: {status.terindeks} dari {status.dokumen} terindeks ({status.chunk} potongan teks). Tabel dan view database: {status.tabel}.</p>
            </>
          )}
        </section>

        <section className="blok">
          <h3>Tentang</h3>
          <p className="catatan">Riwayat percakapan yang dikirim ke model: {info.maks_riwayat} pesan terakhir.</p>
        </section>
      </div>
    </section>
  );
}
