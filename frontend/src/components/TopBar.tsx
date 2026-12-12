import type { Halaman, InfoServer } from "../types";
import { temaEfektif, useSetelan } from "../useSetelan";
import { Ikon } from "./Icons";

const PIL: { id: Halaman; label: string }[] = [
  { id: "chat", label: "AI Chat" },
  { id: "dashboard", label: "Dashboard" },
  { id: "bantuan", label: "Bantuan" },
];

interface Props {
  halaman: Halaman;
  mode: InfoServer["mode"];
  onHalaman: (h: Halaman) => void;
  onMenu: () => void;
}

export function TopBar({ halaman, mode, onHalaman, onMenu }: Props) {
  const [s, ubah] = useSetelan();
  const efektif = temaEfektif(s);
  return (
    <header className="topbar">
      <button className="ikon-bulat hanya-mobile" onClick={onMenu} aria-label="Buka menu"><Ikon n="menu" /></button>
      <nav className="pil-nav" aria-label="Halaman">
        {PIL.map((p) => (
          <button
            key={p.id}
            className={`pil ${halaman === p.id ? "aktif" : ""}`}
            aria-current={halaman === p.id ? "page" : undefined}
            onClick={() => onHalaman(p.id)}
          >
            {p.label}
          </button>
        ))}
      </nav>
      <div className="topbar-kanan">
        <span className={`mode ${mode}`} title="Mode agent di server">
          <i aria-hidden="true" />
          <span>{mode === "router" ? "Router aktif" : "Dokumen saja"}</span>
        </span>
        <div className="saklar-tema" role="group" aria-label="Tema tampilan">
          <button className={efektif === "terang" ? "aktif" : ""} aria-pressed={efektif === "terang"} aria-label="Mode terang" title="Mode terang" onClick={() => ubah({ tema: "terang" })}>
            <Ikon n="matahari" ukuran={18} />
          </button>
          <button className={efektif === "gelap" ? "aktif" : ""} aria-pressed={efektif === "gelap"} aria-label="Mode gelap" title="Mode gelap" onClick={() => ubah({ tema: "gelap" })}>
            <Ikon n="bulan" ukuran={18} />
          </button>
        </div>
      </div>
    </header>
  );
}
