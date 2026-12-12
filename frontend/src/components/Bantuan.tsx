import type { Contoh } from "../types";
import { Ikon } from "./Icons";
import { SourceBadge } from "./SourceBadge";

export function Bantuan({ contoh, onChat }: { contoh: Contoh[]; onChat: () => void }) {
  return (
    <section className="panel bantuan" aria-label="Bantuan">
      <div className="dasbor-kepala"><h2>Bantuan</h2></div>
      <div className="dasbor-isi">
        <section className="blok">
          <h3>Cara memakai</h3>
          <ol className="langkah-bantu">
            <li>Ketik pertanyaan di kotak chat, lalu tekan <kbd>Enter</kbd>. Gunakan <kbd>Shift</kbd> + <kbd>Enter</kbd> untuk baris baru.</li>
            <li>Pilih sumber di bawah kotak chat, atau biarkan <b>Otomatis</b> agar router memilih yang paling cocok.</li>
            <li>Buka rincian di bawah jawaban untuk melihat query SQL, tabel hasil, dan sumber dokumen atau web.</li>
            <li>Beri jempol pada jawaban untuk membantu menilai kualitasnya.</li>
          </ol>
        </section>

        <section className="blok">
          <h3>Sumber informasi</h3>
          <ul className="daftar-sumber">
            <li><SourceBadge rute="db" /><span>Data pelanggan, tiket, insiden, dan pembayaran NusaNet. Data ini fiktif untuk demo.</span></li>
            <li><SourceBadge rute="dokumen" /><span>Laporan tahunan PLN ICON Plus, termasuk angka keuangan dan kegiatan perusahaan.</span></li>
            <li><SourceBadge rute="web" /><span>Informasi publik terkini tentang perusahaan, hanya bila pertanyaan menyebut perusahaan.</span></li>
            <li><SourceBadge rute="ditolak" /><span>Pertanyaan yang tidak terkait perusahaan tidak dijawab.</span></li>
          </ul>
        </section>

        <section className="blok">
          <h3>Contoh pertanyaan</h3>
          <ul className="daftar-sumber">
            {contoh.map((c) => <li key={c.teks}><SourceBadge rute={c.jenis} /><span>{c.teks}</span></li>)}
          </ul>
          <button className="tombol" onClick={onChat}><Ikon n="chat" ukuran={18} /> Mulai bertanya</button>
        </section>

        <section className="blok">
          <h3>Batasan</h3>
          <p className="catatan">
            Jawaban dibuat oleh model bahasa dan bisa keliru, jadi periksa sumbernya. Pertanyaan lanjutan yang tidak menyebut
            nama perusahaan bisa ditolak karena percakapan belum dipahami sebagai konteks.
          </p>
        </section>
      </div>
    </section>
  );
}
