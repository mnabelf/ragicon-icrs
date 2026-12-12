import type { Pesan } from "../types";
import { useSetelan } from "../useSetelan";

function Tabel({ kolom, baris, dipotong }: { kolom: string[]; baris: string[][]; dipotong: boolean }) {
  return (
    <div className="tabel-bungkus">
      <table>
        <thead>
          <tr>{kolom.map((k, i) => <th key={i}>{k}</th>)}</tr>
        </thead>
        <tbody>
          {baris.map((b, i) => (
            <tr key={i}>{b.map((c, j) => <td key={j}>{c}</td>)}</tr>
          ))}
        </tbody>
      </table>
      {dipotong && <p className="catatan">Hanya sebagian baris yang ditampilkan.</p>}
    </div>
  );
}

/** Bagian yang bisa dibuka: query SQL, tabel hasil, dan sumber dokumen/web. */
export function Details({ p }: { p: Pesan }) {
  const [setelan] = useSetelan();
  const buka = setelan.rincianTerbuka;
  const adaSql = p.sql.length > 0;
  const adaTabel = p.tabel.length > 0;
  const adaSumber = p.sumber.length > 0;
  if (!adaSql && !adaTabel && !adaSumber) return null;

  return (
    <div className="rincian">
      {adaTabel && (
        <details open>
          <summary>Hasil query ({p.tabel.length})</summary>
          {p.tabel.map((t, i) => <Tabel key={i} {...t} />)}
        </details>
      )}
      {adaSql && (
        <details open={buka}>
          <summary>Query SQL yang dijalankan</summary>
          {p.sql.map((q, i) => <pre key={i}><code>{q}</code></pre>)}
        </details>
      )}
      {adaSumber && (
        <details open={buka}>
          <summary>Sumber ({p.sumber.length})</summary>
          <ul className="sumber">
            {p.sumber.map((s, i) => (
              <li key={i}>
                {s.startsWith("http") ? <a href={s} target="_blank" rel="noreferrer noopener">{s}</a> : s}
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}
