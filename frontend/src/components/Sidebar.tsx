import type { Halaman, Sesi } from "../types";
import { temaEfektif, useSetelan } from "../useSetelan";
import { Ikon } from "./Icons";
import { Logo } from "./Orb";

interface Props {
  sesi: Sesi[];
  aktifId: string | null;
  halaman: Halaman;
  mini: boolean;
  bukaMobile: boolean;
  bisaKeluar: boolean;
  onPilih: (id: string) => void;
  onBaru: () => void;
  onHapus: (id: string) => void;
  onHalaman: (h: Halaman) => void;
  onMini: () => void;
  onTutupMobile: () => void;
  onKeluar: () => void;
}

function kelompok(sesi: Sesi[]) {
  const n = new Date();
  const awal = new Date(n.getFullYear(), n.getMonth(), n.getDate()).getTime();
  const hari = 86400000;
  const g: { judul: string; item: Sesi[] }[] = [
    { judul: "Hari ini", item: [] }, { judul: "Kemarin", item: [] },
    { judul: "7 hari terakhir", item: [] }, { judul: "Lebih lama", item: [] },
  ];
  for (const s of sesi) {
    const k = s.dibuat >= awal ? 0 : s.dibuat >= awal - hari ? 1 : s.dibuat >= awal - 7 * hari ? 2 : 3;
    g[k].item.push(s);
  }
  return g.filter((x) => x.item.length > 0);
}

function ItemNav({ n, label, aktif, onKlik }: { n: string; label: string; aktif?: boolean; onKlik: () => void }) {
  return (
    <button className={`item-nav ${aktif ? "aktif" : ""}`} onClick={onKlik} title={label} aria-current={aktif ? "page" : undefined}>
      <Ikon n={n} />
      <span className="label">{label}</span>
    </button>
  );
}

export function Sidebar(p: Props) {
  const tutup = p.onTutupMobile;
  const [setelan, ubahTema] = useSetelan();
  const efektif = temaEfektif(setelan);
  return (
    <>
      {p.bukaMobile && <div className="tirai" onClick={tutup} aria-hidden="true" />}
      <aside className={`samping ${p.mini ? "mini" : ""} ${p.bukaMobile ? "buka" : ""}`} aria-label="Navigasi dan riwayat">
        <div className="samping-kepala">
          <Logo />
          <span className="label nama-app"><b>Asisten</b><small>PLN ICON Plus</small></span>
          <button
            className="ikon-bulat kecil sembunyi-mobile"
            onClick={p.onMini}
            aria-label={p.mini ? "Perluas sidebar" : "Ciutkan sidebar"}
            title={p.mini ? "Perluas sidebar" : "Ciutkan sidebar"}
          >
            <Ikon n={p.mini ? "kanan" : "kiri"} ukuran={18} />
          </button>
        </div>

        <button className="tombol-baru" onClick={() => { p.onBaru(); p.onHalaman("chat"); tutup(); }} title="Chat baru">
          <Ikon n="plus" />
          <span className="label">Chat baru</span>
        </button>

        <nav className="menu-samping" aria-label="Menu utama">
          <ItemNav n="chat" label="AI Chat" aktif={p.halaman === "chat"} onKlik={() => { p.onHalaman("chat"); tutup(); }} />
          <ItemNav n="dasbor" label="Dashboard" aktif={p.halaman === "dashboard"} onKlik={() => { p.onHalaman("dashboard"); tutup(); }} />
          <ItemNav n="bantuan" label="Bantuan" aktif={p.halaman === "bantuan"} onKlik={() => { p.onHalaman("bantuan"); tutup(); }} />
        </nav>

        <div className="riwayat">
          <button className="item-nav hanya-mini" onClick={p.onMini} title="Riwayat chat (perluas)">
            <Ikon n="riwayat" />
          </button>
          <div className="riwayat-isi">
            <p className="riwayat-judul">Riwayat chat</p>
            {p.sesi.length === 0 && <p className="kosong">Belum ada percakapan</p>}
            {kelompok(p.sesi).map((g) => (
              <section key={g.judul} aria-label={g.judul}>
                <h3>{g.judul}</h3>
                <ul>
                  {g.item.map((s) => (
                    <li key={s.id} className={s.id === p.aktifId && p.halaman === "chat" ? "aktif" : ""}>
                      <button className="judul" onClick={() => { p.onPilih(s.id); p.onHalaman("chat"); tutup(); }} title={s.judul}>
                        <Ikon n="chat" ukuran={16} />
                        <span>{s.judul || "Percakapan"}</span>
                      </button>
                      <button className="hapus" onClick={() => p.onHapus(s.id)} aria-label={`Hapus percakapan ${s.judul}`} title="Hapus">
                        <Ikon n="sampah" ukuran={15} />
                      </button>
                    </li>
                  ))}
                </ul>
              </section>
            ))}
            <p className="catatan kecil">Riwayat tersimpan hanya di browser ini.</p>
          </div>
        </div>

        <div className="samping-kaki">
          <div className="tema-penuh" role="group" aria-label="Mode warna">
            <button className={efektif === "terang" ? "aktif" : ""} aria-pressed={efektif === "terang"} onClick={() => ubahTema({ tema: "terang" })}>
              <Ikon n="matahari" ukuran={16} /> Terang
            </button>
            <button className={efektif === "gelap" ? "aktif" : ""} aria-pressed={efektif === "gelap"} onClick={() => ubahTema({ tema: "gelap" })}>
              <Ikon n="bulan" ukuran={16} /> Gelap
            </button>
          </div>
          <button
            className="item-nav hanya-mini"
            onClick={() => ubahTema({ tema: efektif === "terang" ? "gelap" : "terang" })}
            title={efektif === "terang" ? "Ganti ke mode gelap" : "Ganti ke mode terang"}
            aria-label="Ganti mode warna"
          >
            <Ikon n={efektif === "terang" ? "matahari" : "bulan"} />
          </button>
          <ItemNav n="setelan" label="Pengaturan" aktif={p.halaman === "pengaturan"} onKlik={() => { p.onHalaman("pengaturan"); tutup(); }} />
          {p.bisaKeluar && <ItemNav n="keluar" label="Keluar" onKlik={p.onKeluar} />}
        </div>
      </aside>
    </>
  );
}
