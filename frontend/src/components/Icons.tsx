const JALUR: Record<string, string> = {
  plus: "M12 5v14|M5 12h14",
  kirim: "M22 2 11 13|M22 2l-7 20-4-9-9-4 20-7Z",
  henti: "M7 7h10v10H7z",
  matahari: "M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8Z|M12 2v2|M12 20v2|M4.9 4.9l1.4 1.4|M17.7 17.7l1.4 1.4|M2 12h2|M20 12h2|M4.9 19.1l1.4-1.4|M17.7 6.3l1.4-1.4",
  bulan: "M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8Z",
  menu: "M4 6h16|M4 12h16|M4 18h16",
  kiri: "M15 18l-6-6 6-6",
  kanan: "M9 18l6-6-6-6",
  chat: "M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12Z",
  dasbor: "M4 4h7v7H4z|M13 4h7v4h-7z|M13 10h7v10h-7z|M4 13h7v7H4z",
  basisdata: "M12 8c4.4 0 8-1.3 8-3s-3.6-3-8-3-8 1.3-8 3 3.6 3 8 3Z|M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5|M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3",
  dokumen: "M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z|M14 2v6h6|M8 13h8|M8 17h6",
  globe: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20Z|M2 12h20|M12 2a15 15 0 0 1 0 20 15 15 0 0 1 0-20Z",
  kilau: "M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z|M19 17l.7 1.8 1.8.7-1.8.7L19 22l-.7-1.8-1.8-.7 1.8-.7z",
  sampah: "M3 6h18|M8 6V4h8v2|M6 6l1 14h10l1-14|M10 11v6|M14 11v6",
  cari: "M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16Z|M21 21l-4.3-4.3",
  unggah: "M12 16V4|M7 9l5-5 5 5|M4 20h16",
  segarkan: "M21 12a9 9 0 1 1-3-6.7|M21 4v5h-5",
  centang: "M5 12l5 5 9-10",
  silang: "M6 6l12 12|M18 6 6 18",
  riwayat: "M3 12a9 9 0 1 0 3-6.7|M3 4v5h5|M12 7v5l3 2",
  bantuan: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20Z|M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.7.4-1 1-1 1.7|M12 17h.01",
  keluar: "M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4|M16 17l5-5-5-5|M21 12H9",
  setelan: "M21 4h-7|M10 4H3|M21 12h-9|M8 12H3|M21 20h-5|M12 20H3|M14 2v4|M8 10v4|M16 18v4",
  tabel: "M3 3h18v18H3z|M3 9h18|M3 15h18|M9 3v18",
  jempol: "M7 10v11H3V10z|M7 10l4-8a2 2 0 0 1 2 2v4h6a2 2 0 0 1 2 2.3l-1.4 8A2 2 0 0 1 17.6 21H7",
  salin: "M9 9h11v11H9z|M5 15H4V4h11v1",
  info: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20Z|M12 16v-4|M12 8h.01",
  peringatan: "M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z|M12 9v4|M12 17h.01",
  panah: "M5 12h14|M13 6l6 6-6 6",
  kunci: "M6 11h12v9H6z|M8 11V8a4 4 0 0 1 8 0v3",
  orang: "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2|M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8Z|M22 21v-2a4 4 0 0 0-3-3.9|M16 3.1a4 4 0 0 1 0 7.8",
  uang: "M2 6h20v12H2z|M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z|M6 10v.01|M18 14v.01",
  bintang: "M12 2l3.1 6.3 6.9 1-5 4.9 1.2 6.8-6.2-3.3-6.2 3.3L7 14.2 2 9.3l6.9-1z",
  tiket: "M3 9a2 2 0 0 0 0 6v3h18v-3a2 2 0 0 1 0-6V6H3z|M13 6v12",
  petir: "M13 2 3 14h9l-1 8 10-12h-9z",
  pin: "M12 22s7-6.2 7-12a7 7 0 1 0-14 0c0 5.8 7 12 7 12Z|M12 12.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5Z",
  grafik: "M3 3v18h18|M7 15l4-4 3 3 5-6",
  tren_naik: "M3 17l6-6 4 4 8-8|M15 7h6v6",
  tren_turun: "M3 7l6 6 4-4 8 8|M15 17h6v-6",
  plus_kecil: "M12 6v12|M6 12h12",
  minus: "M6 12h12",
};

export function Ikon({ n, ukuran = 20, kelas }: { n: string; ukuran?: number; kelas?: string }) {
  return (
    <svg
      className={kelas ? `ikon-svg ${kelas}` : "ikon-svg"}
      width={ukuran} height={ukuran} viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false"
    >
      {(JALUR[n] ?? "").split("|").map((d, i) => <path key={i} d={d} />)}
    </svg>
  );
}
