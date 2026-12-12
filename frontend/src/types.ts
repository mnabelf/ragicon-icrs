export type Rute = "db" | "dokumen" | "web" | "ditolak";
/** Sumber yang bisa dipilih pengguna dari awal. Daftar kosong = otomatis (router yang memilih). */
export type Alat = "db" | "dokumen" | "web";

export interface Tabel {
  kolom: string[];
  baris: string[][];
  dipotong: boolean;
}

export interface Pesan {
  id: string;
  peran: "user" | "asisten";
  teks: string;
  status: "mengalir" | "selesai" | "galat" | "dibatalkan";
  langkah: string[];          // status singkat selama memproses
  rute?: Rute;
  alat?: Alat[];              // alat yang dipilih pengguna untuk pertanyaan ini
  sql: string[];
  tabel: Tabel[];
  sumber: string[];
  detik?: number;
  traceId?: string | null;
  idPesan?: string;
  nilai: -1 | 0 | 1;          // umpan balik pengguna
  galat?: string;
}

export interface Sesi {
  id: string;
  judul: string;
  dibuat: number;
  pesan: Pesan[];
}

export interface Contoh {
  teks: string;
  jenis: Rute;
}

export interface InfoServer {
  perlu_kode: boolean;
  contoh: Contoh[];
  mode: "router" | "dokumen_saja";
  maks_riwayat: number;
}

/* ---------- navigasi dan setelan ---------- */
export type Halaman = "chat" | "dashboard" | "bantuan" | "pengaturan";
export type SubDasbor = "analisis" | "database" | "dokumen" | "tambah";
export type Tema = "terang" | "gelap" | "sistem";

export interface Setelan {
  tema: Tema;
  alatBawaan: Alat[];
  rincianTerbuka: boolean;
  gerakan: boolean;
  sidebarMini: boolean;
}

/* ---------- dashboard: database ---------- */
export interface DbKolom { nama: string; tipe: string; komentar?: string }
export interface DbTabelInfo { nama: string; jenis: "tabel" | "view"; baris: number | null; komentar?: string | null; bisa_baca?: boolean }
export interface DbDetail extends DbTabelInfo { kolom: DbKolom[] }
export interface DbDiagnosa {
  database: string;
  pengguna: string;
  skema_dipakai: string[] | null;
  skema: { nama: string; tabel: number; view: number; bisa_baca: number }[];
}
export type Sel = string | number | null;
export interface DbHalaman { kolom: string[]; baris: Sel[][]; total: number; hal: number; per: number }

/* ---------- dashboard: dokumen ---------- */
export type StatusDok = "terindeks" | "menunggu" | "memproses" | "gagal";
export interface Dokumen {
  id: string;
  nama: string;
  tahun: number | null;
  ukuran_kb: number;
  halaman: number | null;
  chunk: number;
  status: StatusDok;
  diunggah: string;            // ISO
  diindeks?: string | null;    // ISO
  galat?: string | null;
}
export interface Potongan { no: number; hal: number | null; teks: string }
export interface PotonganHalaman { total: number; hal: number; per: number; item: Potongan[] }
export interface PekerjaanIndeks {
  id: string;
  dok_id: string;
  tahap: string;
  persen: number;
  status: "jalan" | "selesai" | "gagal";
  pesan?: string | null;
}
export interface HasilUnggah { dokumen: Dokumen; pekerjaan_id: string | null }

export interface Ringkasan {
  dokumen: number;
  terindeks: number;
  chunk: number;
  tabel: number;
  baris_db: number;
  layanan: { nama: string; ok: boolean | null; ket?: string }[];
  aktivitas: { waktu: string; teks: string }[];
}

/* ---------- dashboard: analisis ---------- */
export type FormatNilai = "angka" | "rupiah" | "skor" | "persen" | "teks";
export interface KartuFakta {
  id: string;
  judul: string;
  nilai: number | null;
  format: FormatNilai;
  teks?: string;
  ket: string;
  ikon: string;
  nada: "baik" | "buruk" | "netral";
  tren?: { arah: "naik" | "turun" | "tetap"; teks: string; baik: boolean | null } | null;
}
export interface MetrikPeta { id: string; label: string; format: FormatNilai; lebih_baik: "tinggi" | "rendah"; tersedia: boolean }
export interface WilayahAnalisis { nama: string; provinsi: string | null; nilai: Record<string, number | null | undefined> }
export interface TitikGrafik { label: string; nilai: number; n?: number }
export interface Analisis {
  diperbarui: string;
  data_hingga: string | null;
  periode_12b?: string;
  kartu: KartuFakta[];
  peta: { metrik: MetrikPeta[]; wilayah: WilayahAnalisis[] };
  grafik: {
    pendapatan_bulanan?: { bulan: string; label: string; nilai: number }[];
    paket?: TitikGrafik[];
    kepuasan_durasi?: TitikGrafik[];
    insiden_penyebab?: TitikGrafik[];
    insiden_tingkat?: TitikGrafik[];
    tiket_kategori?: TitikGrafik[];
    status_pelanggan?: TitikGrafik[];
  };
  fakta: string[];
  catatan: string[];
  contoh?: boolean;
}
export interface RingkasanEksekutif {
  judul: string;
  ringkasan: string;
  temuan: string[];
  risiko: string[];
  rekomendasi: string[];
  dibuat: string;
  model: string;
  dari_cache: boolean;
  peringatan: string[];
  format_bebas?: boolean;
  contoh?: boolean;
}
