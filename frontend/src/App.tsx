import { useCallback, useEffect, useState } from "react";
import { ambilInfo } from "./api";
import { aturKodeData } from "./data";
import { AccessGate } from "./components/AccessGate";
import { Bantuan } from "./components/Bantuan";
import { ChatPage } from "./components/ChatPage";
import { Dashboard } from "./components/Dashboard";
import { Pengaturan } from "./components/Pengaturan";
import { Sidebar } from "./components/Sidebar";
import { Ikon } from "./components/Icons";
import type { Halaman, InfoServer } from "./types";
import { useChat } from "./useChat";
import { ubahSetelan, useSetelan } from "./useSetelan";

const KUNCI_KODE = "rag_icon_kode";
const DAFTAR: Halaman[] = ["chat", "dashboard", "bantuan", "pengaturan"];

function dariHash(): Halaman {
  const h = location.hash.replace("#", "").split("/")[0] as Halaman;
  return DAFTAR.includes(h) ? h : "chat";
}

function useHalaman(): [Halaman, (h: Halaman) => void] {
  const [h, setH] = useState<Halaman>(dariHash);
  useEffect(() => {
    const f = () => setH(dariHash());
    window.addEventListener("hashchange", f);
    return () => window.removeEventListener("hashchange", f);
  }, []);
  const pindah = useCallback((x: Halaman) => {
    if (location.hash !== "#" + x) location.hash = x;
    setH(x);
  }, []);
  return [h, pindah];
}

interface CangkangProps {
  info: InfoServer;
  kode: string;
  onKodeDitolak: () => void;
  onKeluar: () => void;
}

function Cangkang({ info, kode, onKodeDitolak, onKeluar }: CangkangProps) {
  aturKodeData(kode);
  const c = useChat(kode, info.maks_riwayat, onKodeDitolak);
  const [halaman, pindah] = useHalaman();
  const [setelan] = useSetelan();
  const [laci, setLaci] = useState(false);
  const [dashAda, setDashAda] = useState(halaman === "dashboard");
  useEffect(() => {
    if (halaman === "dashboard") setDashAda(true);
  }, [halaman]);

  useEffect(() => {
    if (!laci) return;
    const f = (e: KeyboardEvent) => e.key === "Escape" && setLaci(false);
    window.addEventListener("keydown", f);
    return () => window.removeEventListener("keydown", f);
  }, [laci]);

  return (
    <div className="dasar">
      <div className="bingkai">
        <Sidebar
          sesi={c.sesi} aktifId={c.aktifId} halaman={halaman} mini={setelan.sidebarMini} bukaMobile={laci}
          bisaKeluar={info.perlu_kode}
          onPilih={c.setAktifId} onBaru={c.baru} onHapus={c.hapus} onHalaman={pindah}
          onMini={() => ubahSetelan({ sidebarMini: !setelan.sidebarMini })}
          onTutupMobile={() => setLaci(false)} onKeluar={onKeluar}
        />
        <div className="kolom-utama">
          <button className="ikon-bulat tombol-menu hanya-mobile" onClick={() => setLaci(true)} aria-label="Buka menu"><Ikon n="menu" /></button>
          <main className="konten">
            {/* Chat tetap terpasang (hanya disembunyikan) supaya ketikan dan pilihan alat tidak hilang. */}
            <div className="halaman" hidden={halaman !== "chat"}><ChatPage c={c} info={info} /></div>
            {dashAda && <div className="halaman" hidden={halaman !== "dashboard"}><Dashboard aktif={halaman === "dashboard"} /></div>}
            {halaman === "bantuan" && <div className="halaman"><Bantuan contoh={info.contoh} onChat={() => pindah("chat")} /></div>}
            {halaman === "pengaturan" && (
              <div className="halaman">
                <Pengaturan
                  jumlahSesi={c.sesi.length} onHapusSemua={c.hapusSemua} info={info}
                  bisaKeluar={info.perlu_kode} onKeluar={onKeluar}
                />
              </div>
            )}
          </main>
        </div>
      </div>
    </div>
  );
}

export default function App() {
  const [info, setInfo] = useState<InfoServer | null>(null);
  const [galat, setGalat] = useState("");
  const [kode, setKode] = useState<string | null>(() => sessionStorage.getItem(KUNCI_KODE));

  useEffect(() => {
    ambilInfo().then(setInfo).catch(() => setGalat("Server tidak dapat dihubungi. Coba muat ulang halaman."));
  }, []);

  if (galat) return <div className="gerbang"><div className="kartu"><p className="galat">{galat}</p></div></div>;
  if (!info) return <div className="gerbang"><p className="catatan">Memuat...</p></div>;
  if (info.perlu_kode && kode === null) {
    return <AccessGate onBerhasil={(k) => { sessionStorage.setItem(KUNCI_KODE, k); setKode(k); }} />;
  }
  const keluar = () => {
    sessionStorage.removeItem(KUNCI_KODE);
    if (info.perlu_kode) setKode(null);
  };
  return <Cangkang info={info} kode={kode ?? ""} onKodeDitolak={keluar} onKeluar={keluar} />;
}
