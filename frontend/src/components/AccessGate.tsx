import { useState } from "react";
import { cekKode } from "../api";
import { Orb } from "./Orb";

export function AccessGate({ onBerhasil }: { onBerhasil: (kode: string) => void }) {
  const [kode, setKode] = useState("");
  const [galat, setGalat] = useState("");
  const [cek, setCek] = useState(false);

  const kirim = async () => {
    setCek(true);
    setGalat("");
    try {
      if (await cekKode(kode)) onBerhasil(kode);
      else setGalat("Kode akses tidak valid.");
    } catch {
      setGalat("Tidak dapat terhubung ke server.");
    } finally {
      setCek(false);
    }
  };

  return (
    <div className="gerbang">
      <div className="kartu">
        <div className="tengah-orb"><Orb ukuran={84} /></div>
        <h1>Asisten PLN ICON Plus</h1>
        <p className="sub">Halaman demo. Masukkan kode akses yang diberikan.</p>
        <input
          type="password"
          value={kode}
          autoFocus
          placeholder="Kode akses"
          aria-label="Kode akses"
          onChange={(e) => setKode(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && kode && void kirim()}
        />
        {galat && <p className="galat" role="alert">{galat}</p>}
        <button className="tombol lebar" onClick={() => void kirim()} disabled={!kode || cek}>
          {cek ? "Memeriksa..." : "Masuk"}
        </button>
      </div>
    </div>
  );
}
