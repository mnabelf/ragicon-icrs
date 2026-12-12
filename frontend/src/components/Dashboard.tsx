import { useEffect, useState } from "react";
import { useModeContoh } from "../data";
import type { SubDasbor } from "../types";
import { DbViewer } from "./dashboard/DbViewer";
import { DokViewer } from "./dashboard/DokViewer";
import { Analisis } from "./dashboard/Analisis";
import { Unggah } from "./dashboard/Unggah";
import { Ikon } from "./Icons";

const TAB: { id: SubDasbor; label: string; ikon: string }[] = [
  { id: "analisis", label: "Analisis", ikon: "grafik" },
  { id: "database", label: "Database", ikon: "basisdata" },
  { id: "dokumen", label: "Dokumen", ikon: "dokumen" },
  { id: "tambah", label: "Tambah dokumen", ikon: "unggah" },
];
const KUNCI = "rag_icon_sub";

function awal(): SubDasbor {
  const s = sessionStorage.getItem(KUNCI) as SubDasbor | null;
  return s && TAB.some((t) => t.id === s) ? s : "analisis";
}

export function Dashboard({ aktif }: { aktif: boolean }) {
  const [sub, setSub] = useState<SubDasbor>(awal);
  const [siap, setSiap] = useState(aktif);
  const contoh = useModeContoh();
  useEffect(() => {
    if (aktif) setSiap(true);
  }, [aktif]);
  const tampil = (id: SubDasbor) => aktif && sub === id;
  const pindah = (s: SubDasbor) => {
    setSub(s);
    try {
      sessionStorage.setItem(KUNCI, s);
    } catch {
      /* abaikan */
    }
  };
  return (
    <section className="panel dasbor" aria-label="Dashboard">
      <div className="dasbor-kepala">
        <h2>Dashboard</h2>
        <nav className="pil-nav kecil" aria-label="Bagian dashboard">
          {TAB.map((t) => (
            <button key={t.id} className={`pil ${sub === t.id ? "aktif" : ""}`} aria-current={sub === t.id ? "page" : undefined} onClick={() => pindah(t.id)}>
              <Ikon n={t.ikon} ukuran={16} />
              <span>{t.label}</span>
            </button>
          ))}
        </nav>
      </div>
      {contoh && (
        <div className="banner-contoh" role="status">
          <Ikon n="info" ukuran={18} />
          <span>Menampilkan <b>data contoh</b>: endpoint dashboard di backend belum tersedia. Tampilan dan alurnya sudah bisa dicoba.</span>
        </div>
      )}
      <div className="dasbor-isi">
        {/* Semua bagian dipasang saat dashboard pertama dibuka (data dimuat bersamaan di latar) dan dipertahankan,
            hanya disembunyikan. Pindah tab atau halaman tidak memuat ulang; data yang sudah lama disegarkan diam-diam. */}
        {siap && (
          <>
            <div hidden={!tampil("analisis")}><Analisis aktif={tampil("analisis")} /></div>
            <div hidden={!tampil("database")}><DbViewer aktif={tampil("database")} /></div>
            <div hidden={!tampil("dokumen")}><DokViewer aktif={tampil("dokumen")} /></div>
            <div hidden={!tampil("tambah")}><Unggah onPindah={pindah} /></div>
          </>
        )}
      </div>
    </section>
  );
}
