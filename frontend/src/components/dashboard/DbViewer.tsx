import { useCallback, useEffect, useRef, useState } from "react";
import { barisTabel, daftarTabel, detailTabel, diagnosaDb } from "../../data";
import { angka } from "../../format";
import type { DbDetail, DbDiagnosa, DbHalaman, DbTabelInfo } from "../../types";
import { Ikon } from "../Icons";

const pesan = (e: unknown) => (e instanceof Error ? e.message : "Terjadi kesalahan");
const NUMERIK = /int|numeric|decimal|real|double|float|serial/i;
const jml = (n: number | null | undefined) => (n === null || n === undefined ? "—" : angka(n));

/** Saat tidak ada tabel yang bisa ditampilkan: tunjukkan database, pengguna, dan skema yang ditemukan supaya salah setelan mudah dicari. */
function Diagnosa() {
  const [d, setD] = useState<DbDiagnosa | null>(null);
  const [galat, setGalat] = useState("");
  useEffect(() => {
    diagnosaDb().then(setD).catch((e) => setGalat(pesan(e)));
  }, []);
  return (
    <section className="blok db-kosong" aria-live="polite">
      <h3>Tidak ada tabel atau view yang bisa ditampilkan</h3>
      {galat && <p className="galat">{galat}</p>}
      {!d && !galat && <p className="catatan">Memeriksa koneksi...</p>}
      {d && (
        <>
          <p>Terhubung ke database <b className="mono">{d.database}</b> sebagai <b className="mono">{d.pengguna}</b>.</p>
          {d.skema_dipakai && <p className="catatan">NUSANET_SCHEMA membatasi pencarian ke: <span className="mono">{d.skema_dipakai.join(", ")}</span>.</p>}
          {d.skema.length === 0 ? (
            <p>Database ini tidak punya tabel atau view yang bisa dikenali. Kemungkinan nama database di <span className="mono">NUSANET_DSN</span> keliru.</p>
          ) : (
            <>
              <p>Skema yang ditemukan di database ini:</p>
              <ul className="daftar-skema">
                {d.skema.map((s) => (
                  <li key={s.nama}><span className="mono">{s.nama}</span><span>{s.tabel} tabel, {s.view} view, {s.bisa_baca} bisa dibaca</span></li>
                ))}
              </ul>
              <p className="catatan">Bila tabel NusaNet ada di skema lain, isi <span className="mono">NUSANET_SCHEMA</span> di .env. Bila jumlah "bisa dibaca" nol, minta GRANT SELECT untuk akun ini.</p>
            </>
          )}
        </>
      )}
    </section>
  );
}

export function DbViewer({ aktif }: { aktif: boolean }) {
  const [daftar, setDaftar] = useState<DbTabelInfo[] | null>(null);
  const [galat, setGalat] = useState("");
  const [pilih, setPilih] = useState("");
  const [detail, setDetail] = useState<DbDetail | null>(null);
  const [tab, setTab] = useState<"data" | "struktur">("data");
  const [hal, setHal] = useState(1);
  const [per, setPer] = useState(25);
  const [cari, setCari] = useState("");
  const [cariFinal, setCariFinal] = useState("");
  const [urut, setUrut] = useState("");
  const [arah, setArah] = useState<"asc" | "desc">("asc");
  const [data, setData] = useState<DbHalaman | null>(null);
  const [muat, setMuat] = useState(false);
  const [galatData, setGalatData] = useState("");
  const nomor = useRef(0);
  const terakhir = useRef(0);
  const [versi, setVersi] = useState(0);

  const muatDaftar = useCallback(() => {
    daftarTabel()
      .then((d) => {
        setDaftar(d);
        setGalat("");
        setPilih((p) => (p && d.some((t) => t.nama === p) ? p : (d[0]?.nama ?? "")));
        terakhir.current = Date.now();
      })
      .catch((e) => setGalat(pesan(e)));
  }, []);

  // Muat saat pertama dipasang; saat tab dibuka kembali, segarkan diam-diam (pilihan tabel, halaman, dan pencarian tetap) bila sudah lama.
  useEffect(() => {
    if (terakhir.current === 0) muatDaftar();
    else if (aktif && Date.now() - terakhir.current > 120000) {
      muatDaftar();
      setVersi((v) => v + 1);
    }
  }, [aktif, muatDaftar]);

  useEffect(() => {
    if (!pilih) return;
    let batal = false;
    setDetail(null);
    setHal(1);
    setCari("");
    setCariFinal("");
    setUrut("");
    setArah("asc");
    setTab("data");
    detailTabel(pilih).then((d) => !batal && setDetail(d)).catch((e) => !batal && setGalatData(pesan(e)));
    return () => {
      batal = true;
    };
  }, [pilih]);

  useEffect(() => {
    const t = setTimeout(() => {
      setCariFinal(cari);
      setHal(1);
    }, 350);
    return () => clearTimeout(t);
  }, [cari]);

  useEffect(() => {
    if (!pilih) return;
    const id = ++nomor.current;
    setMuat(true);
    setGalatData("");
    barisTabel(pilih, { hal, per, cari: cariFinal, urut, arah })
      .then((d) => {
        if (id !== nomor.current) return;
        setData(d);
        setMuat(false);
      })
      .catch((e) => {
        if (id !== nomor.current) return;
        setGalatData(pesan(e));
        setMuat(false);
      });
  }, [pilih, hal, per, cariFinal, urut, arah, versi]);

  const urutKolom = (k: string) => {
    if (urut === k) setArah(arah === "asc" ? "desc" : "asc");
    else {
      setUrut(k);
      setArah("asc");
    }
    setHal(1);
  };

  if (!daftar) return galat ? <p className="galat">{galat}</p> : <p className="catatan">Memuat daftar tabel...</p>;
  if (daftar.length === 0) return <Diagnosa />;

  const tipe = new Map((detail?.kolom ?? []).map((k) => [k.nama, k.tipe]));
  const total = data?.total ?? 0;
  const halaman = Math.max(1, Math.ceil(total / per));
  const dari = total === 0 ? 0 : (hal - 1) * per + 1;
  const sampai = Math.min(total, hal * per);
  const kelompok = (jenis: "tabel" | "view") => daftar.filter((t) => t.jenis === jenis);

  return (
    <div className="db-tata">
      <aside className="db-daftar" aria-label="Daftar tabel">
        {(["tabel", "view"] as const).map((j) => (
          <section key={j}>
            <h3>{j === "tabel" ? "Tabel" : "View"}</h3>
            <ul>
              {kelompok(j).map((t) => (
                <li key={t.nama}>
                  <button className={`${t.nama === pilih ? "aktif" : ""} ${t.bisa_baca === false ? "terkunci" : ""}`} onClick={() => setPilih(t.nama)}
                    title={t.bisa_baca === false ? "Akun database ini tidak punya izin membaca isinya" : (t.komentar ?? undefined)}>
                    <Ikon n={t.bisa_baca === false ? "kunci" : j === "tabel" ? "tabel" : "dasbor"} ukuran={16} />
                    <span className="nm">{t.nama}</span>
                    <span className="jml">{jml(t.baris)}</span>
                  </button>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </aside>

      <div className="db-isi">
        <select className="db-pilih" value={pilih} onChange={(e) => setPilih(e.target.value)} aria-label="Pilih tabel">
          {daftar.map((t) => <option key={t.nama} value={t.nama}>{t.nama} ({jml(t.baris)})</option>)}
        </select>

        <div className="db-judul">
          <div>
            <h3>{pilih}</h3>
            {detail?.komentar && <p className="catatan">{detail.komentar}</p>}
          </div>
          <div className="chips-info">
            <span className="tag">{detail ? jml(detail.baris) : "…"} baris</span>
            <span className="tag">{detail ? detail.kolom.length : "…"} kolom</span>
            {detail?.bisa_baca === false
              ? <span className="tag"><Ikon n="kunci" ukuran={13} /> tanpa izin baca</span>
              : <span className="tag aman"><Ikon n="centang" ukuran={13} /> hanya-baca</span>}
          </div>
        </div>

        <div className="tab-kecil" role="tablist">
          <button role="tab" aria-selected={tab === "data"} className={tab === "data" ? "aktif" : ""} onClick={() => setTab("data")}>Data</button>
          <button role="tab" aria-selected={tab === "struktur"} className={tab === "struktur" ? "aktif" : ""} onClick={() => setTab("struktur")}>Struktur</button>
        </div>

        {galatData && <p className="galat" role="alert">{galatData}</p>}

        {tab === "struktur" ? (
          <div className="grid-data">
            <table>
              <thead><tr><th>Kolom</th><th>Tipe</th><th>Keterangan</th></tr></thead>
              <tbody>
                {(detail?.kolom ?? []).map((k) => (
                  <tr key={k.nama}><td className="mono">{k.nama}</td><td className="mono">{k.tipe}</td><td>{k.komentar ?? "—"}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <>
            <div className="bilah-alat">
              <label className="kotak-cari">
                <Ikon n="cari" ukuran={16} />
                <input value={cari} onChange={(e) => setCari(e.target.value)} placeholder="Cari di semua kolom..." aria-label="Cari di tabel" />
              </label>
              <label className="pilih-kecil">
                <span>Baris</span>
                <select value={per} onChange={(e) => { setPer(Number(e.target.value)); setHal(1); }}>
                  {[25, 50, 100].map((n) => <option key={n} value={n}>{n}</option>)}
                </select>
              </label>
            </div>

            <div className={`grid-data ${muat ? "memuat" : ""}`} aria-busy={muat}>
              <table>
                <thead>
                  <tr>
                    {(data?.kolom ?? []).map((k) => (
                      <th key={k} className={NUMERIK.test(tipe.get(k) ?? "") ? "angka" : ""} aria-sort={urut === k ? (arah === "asc" ? "ascending" : "descending") : "none"}>
                        <button onClick={() => urutKolom(k)} title="Urutkan">
                          {k}
                          {urut === k && <span className="panah-urut">{arah === "asc" ? "↑" : "↓"}</span>}
                        </button>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {(data?.baris ?? []).map((b, i) => (
                    <tr key={i}>
                      {b.map((c, j) => (
                        <td key={j} className={NUMERIK.test(tipe.get(data?.kolom[j] ?? "") ?? "") ? "angka" : ""} title={c === null ? "NULL" : String(c)}>
                          {c === null ? <span className="nol">NULL</span> : String(c)}
                        </td>
                      ))}
                    </tr>
                  ))}
                  {data && data.baris.length === 0 && (
                    <tr><td className="kosong-tabel" colSpan={Math.max(1, data.kolom.length)}>Tidak ada baris yang cocok.</td></tr>
                  )}
                </tbody>
              </table>
            </div>

            <div className="pager">
              <span className="catatan">Menampilkan {angka(dari)}–{angka(sampai)} dari {angka(total)} baris</span>
              <div className="pager-tombol">
                <button onClick={() => setHal(1)} disabled={hal <= 1} aria-label="Halaman pertama"><Ikon n="kiri" ukuran={16} /><Ikon n="kiri" ukuran={16} kelas="rapat" /></button>
                <button onClick={() => setHal(hal - 1)} disabled={hal <= 1} aria-label="Sebelumnya"><Ikon n="kiri" ukuran={16} /></button>
                <span>Hal. {angka(hal)} / {angka(halaman)}</span>
                <button onClick={() => setHal(hal + 1)} disabled={hal >= halaman} aria-label="Berikutnya"><Ikon n="kanan" ukuran={16} /></button>
                <button onClick={() => setHal(halaman)} disabled={hal >= halaman} aria-label="Halaman terakhir"><Ikon n="kanan" ukuran={16} /><Ikon n="kanan" ukuran={16} kelas="rapat" /></button>
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
