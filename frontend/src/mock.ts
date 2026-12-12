/* Data contoh untuk dashboard. Dipakai otomatis hanya bila endpoint backend belum tersedia. */
import { ApiError } from "./api";
import type {
  Analisis, KartuFakta, RingkasanEksekutif, WilayahAnalisis,
  DbDetail, DbDiagnosa, DbHalaman, DbKolom, DbTabelInfo, Dokumen, HasilUnggah, PekerjaanIndeks, PotonganHalaman, Ringkasan, Sel,
} from "./types";

const tunggu = (ms: number) => new Promise((r) => setTimeout(r, ms));

function mulberry32(a: number) {
  return () => {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const rng = (i: number, s: number) => mulberry32(i * 2654435761 + s);
const pilih = <T,>(a: T[], r: () => number): T => a[Math.floor(r() * a.length)];
const pad = (n: number, w = 2) => String(n).padStart(w, "0");
const tgl = (r: () => number) => new Date(Date.UTC(2024, 0, 1) + r() * (Date.UTC(2026, 10, 13) - Date.UTC(2024, 0, 1)));
const hari = (r: () => number) => tgl(r).toISOString().slice(0, 10);
const waktuStr = (r: () => number) => tgl(r).toISOString().slice(0, 19).replace("T", " ");

const WILAYAH: [string, string][] = [
  ["Jakarta Pusat", "DKI Jakarta"], ["Jakarta Selatan", "DKI Jakarta"], ["Jakarta Barat", "DKI Jakarta"],
  ["Jakarta Utara", "DKI Jakarta"], ["Jakarta Timur", "DKI Jakarta"], ["Bandung", "Jawa Barat"],
  ["Bekasi", "Jawa Barat"], ["Depok", "Jawa Barat"], ["Bogor", "Jawa Barat"], ["Tangerang", "Banten"],
  ["Surabaya", "Jawa Timur"], ["Malang", "Jawa Timur"], ["Sidoarjo", "Jawa Timur"], ["Semarang", "Jawa Tengah"],
  ["Yogyakarta", "DI Yogyakarta"], ["Solo", "Jawa Tengah"], ["Medan", "Sumatera Utara"],
  ["Palembang", "Sumatera Selatan"], ["Makassar", "Sulawesi Selatan"], ["Denpasar", "Bali"],
  ["Balikpapan", "Kalimantan Timur"], ["Pontianak", "Kalimantan Barat"], ["Manado", "Sulawesi Utara"],
  ["Batam", "Kepulauan Riau"],
];
const KOTA = WILAYAH.map((w) => w[0]);
const DEPAN = ["Budi", "Siti", "Agus", "Dewi", "Rizky", "Putri", "Andi", "Rina", "Fajar", "Maya", "Hendra", "Lestari", "Yoga", "Nia", "Dimas", "Wulan"];
const BELAKANG = ["Santoso", "Wijaya", "Pratama", "Lestari", "Hidayat", "Saputra", "Kusuma", "Nugroho", "Rahayu", "Siregar", "Purnama", "Firmansyah"];
const KECEPATAN = [20, 30, 50, 100, 150, 200, 300, 500];
const HARGA = [199000, 249000, 299000, 399000, 499000, 599000, 799000, 1099000];
const nama = (r: () => number) => `${pilih(DEPAN, r)} ${pilih(BELAKANG, r)}`;

const K = (n: string, t: string, k?: string): DbKolom => ({ nama: n, tipe: t, komentar: k });

interface Def {
  nama: string; jenis: "tabel" | "view"; baris: number; komentar: string; kolom: DbKolom[];
  buat: (i: number, r: () => number) => Sel[];
}

const DEF: Def[] = [
  { nama: "wilayah", jenis: "tabel", baris: 24, komentar: "Kota layanan dan provinsinya",
    kolom: [K("id_wilayah", "integer", "Kunci utama"), K("kota", "text"), K("provinsi", "text")],
    buat: (i) => [i + 1, WILAYAH[i][0], WILAYAH[i][1]] },
  { nama: "paket_layanan", jenis: "tabel", baris: 8, komentar: "Paket internet yang dijual",
    kolom: [K("id_paket", "integer"), K("nama_paket", "text"), K("kecepatan_mbps", "integer"), K("harga_bulanan", "numeric", "Rupiah per bulan")],
    buat: (i) => [i + 1, `ICONNET ${KECEPATAN[i]} Mbps`, KECEPATAN[i], HARGA[i]] },
  { nama: "site_jaringan", jenis: "tabel", baris: 120, komentar: "Lokasi perangkat jaringan",
    kolom: [K("id_site", "integer"), K("nama_site", "text"), K("id_wilayah", "integer"), K("jenis", "text"), K("kapasitas_port", "integer")],
    buat: (i, r) => [i + 1, `SITE-${pad((i % 24) + 1)}-${pad(Math.floor(i / 24) + 1)}`, (i % 24) + 1, pilih(["OLT", "POP", "ODC"], r), pilih([64, 128, 256, 512], r)] },
  { nama: "teknisi", jenis: "tabel", baris: 60, komentar: "Teknisi lapangan dan NOC",
    kolom: [K("id_teknisi", "integer"), K("nama", "text"), K("id_wilayah", "integer"), K("spesialisasi", "text"), K("aktif", "boolean")],
    buat: (i, r) => [i + 1, nama(r), (i % 24) + 1, pilih(["FTTH", "Backbone", "NOC"], r), r() > 0.1 ? "true" : "false"] },
  { nama: "pelanggan", jenis: "tabel", baris: 5000, komentar: "Pelanggan ICONNET",
    kolom: [K("id_pelanggan", "integer"), K("nama", "text"), K("kota", "text"), K("id_paket", "integer"), K("status", "text", "aktif, nonaktif, atau suspend"), K("tanggal_daftar", "date")],
    buat: (i, r) => { const u = r(); return [i + 1, nama(r), pilih(KOTA, r), 1 + Math.floor(r() * 8), u < 0.82 ? "aktif" : u < 0.96 ? "nonaktif" : "suspend", hari(r)]; } },
  { nama: "langganan", jenis: "tabel", baris: 5616, komentar: "Riwayat langganan paket per pelanggan",
    kolom: [K("id_langganan", "integer"), K("id_pelanggan", "integer"), K("id_paket", "integer"), K("tanggal_mulai", "date"), K("tanggal_selesai", "date"), K("status", "text")],
    buat: (i, r) => { const s = r() > 0.15; return [i + 1, 1 + Math.floor(r() * 5000), 1 + Math.floor(r() * 8), hari(r), s ? null : hari(r), s ? "berjalan" : "selesai"]; } },
  { nama: "tagihan", jenis: "tabel", baris: 79787, komentar: "Tagihan bulanan per langganan",
    kolom: [K("id_tagihan", "integer"), K("id_langganan", "integer"), K("periode", "text", "Format YYYY-MM"), K("jumlah", "numeric"), K("jatuh_tempo", "date"), K("status", "text")],
    buat: (i, r) => [i + 1, 1 + Math.floor(r() * 5616), `${2024 + Math.floor(r() * 3)}-${pad(1 + Math.floor(r() * 12))}`, pilih(HARGA, r), hari(r), r() > 0.04 ? "lunas" : "belum"] },
  { nama: "pembayaran", jenis: "tabel", baris: 76596, komentar: "Pembayaran atas tagihan",
    kolom: [K("id_pembayaran", "integer"), K("id_tagihan", "integer"), K("tanggal_bayar", "date"), K("jumlah", "numeric"), K("metode", "text")],
    buat: (i, r) => [i + 1, 1 + Math.floor(r() * 79787), hari(r), pilih(HARGA, r), pilih(["transfer", "virtual account", "e-wallet", "kartu", "tunai"], r)] },
  { nama: "tiket_gangguan", jenis: "tabel", baris: 3500, komentar: "Tiket gangguan dari pelanggan",
    kolom: [K("id_tiket", "integer"), K("id_pelanggan", "integer"), K("id_teknisi", "integer"), K("dibuka", "timestamp"), K("ditutup", "timestamp"), K("kategori", "text"), K("status", "text")],
    buat: (i, r) => { const t = r() > 0.06; return [i + 1, 1 + Math.floor(r() * 5000), 1 + Math.floor(r() * 60), waktuStr(r), t ? waktuStr(r) : null, pilih(["koneksi putus", "lambat", "perangkat", "tagihan"], r), t ? "selesai" : "terbuka"]; } },
  { nama: "survei_kepuasan", jenis: "tabel", baris: 2142, komentar: "Skor kepuasan setelah tiket ditutup",
    kolom: [K("id_survei", "integer"), K("id_tiket", "integer"), K("skor", "integer", "1 sampai 5"), K("durasi_jam", "numeric", "Lama penanganan tiket")],
    buat: (i, r) => [i + 1, 1 + Math.floor(r() * 3500), 1 + Math.floor(r() * 5), Math.round(r() * 480) / 10] },
  { nama: "insiden_jaringan", jenis: "tabel", baris: 450, komentar: "Insiden pada jaringan",
    kolom: [K("id_insiden", "integer"), K("waktu_mulai", "timestamp"), K("waktu_selesai", "timestamp"), K("penyebab", "text"), K("tingkat", "text", "minor, mayor, kritis"), K("jumlah_pelanggan_terdampak", "integer")],
    buat: (i, r) => [i + 1, waktuStr(r), waktuStr(r), pilih(["cuaca", "listrik", "pemeliharaan", "kabel putus", "perangkat"], r), pilih(["minor", "minor", "mayor", "kritis"], r), Math.floor(r() * 1300)] },
  { nama: "v_pelanggan_aktif_per_kota", jenis: "view", baris: 24, komentar: "Jumlah pelanggan aktif per kota",
    kolom: [K("kota", "text"), K("pelanggan_aktif", "bigint")],
    buat: (i, r) => [KOTA[i], 90 + Math.floor(r() * 400)] },
  { nama: "v_tiket_terbuka_per_kota", jenis: "view", baris: 24, komentar: "Tiket yang belum ditutup per kota",
    kolom: [K("kota", "text"), K("tiket_terbuka", "bigint")],
    buat: (i, r) => [KOTA[i], Math.floor(r() * 14)] },
  { nama: "v_pendapatan_bulanan", jenis: "view", baris: 35, komentar: "Pendapatan dari pembayaran per bulan",
    kolom: [K("bulan", "text"), K("pendapatan", "numeric")],
    buat: (i, r) => [`${2024 + Math.floor(i / 12)}-${pad((i % 12) + 1)}`, Math.round((1.6e9 + r() * 6e8) / 1000) * 1000] },
];

const cariDef = (n: string): Def => {
  const d = DEF.find((x) => x.nama === n);
  if (!d) throw new ApiError(404, "Tabel tidak ditemukan");
  return d;
};
const SEED = 7;

export async function daftarTabel(): Promise<DbTabelInfo[]> {
  await tunggu(180);
  return DEF.map(({ nama: n, jenis, baris, komentar }) => ({ nama: n, jenis, baris, komentar }));
}

export async function detailTabel(n: string): Promise<DbDetail> {
  await tunggu(120);
  const { nama: x, jenis, baris, komentar, kolom } = cariDef(n);
  return { nama: x, jenis, baris, komentar, kolom };
}

export async function barisTabel(
  n: string, p: { hal: number; per: number; cari: string; urut: string; arah: "asc" | "desc" },
): Promise<DbHalaman> {
  await tunggu(150);
  const d = cariDef(n);
  const nama = d.kolom.map((k) => k.nama);
  const iUrut = nama.indexOf(p.urut);
  const q = p.cari.trim().toLowerCase();
  const mulai = (p.hal - 1) * p.per;
  const buat = (i: number) => d.buat(i, rng(i, SEED));

  if (!q && iUrut < 0) {
    const akhir = Math.min(d.baris, mulai + p.per);
    return { kolom: nama, baris: Array.from({ length: Math.max(0, akhir - mulai) }, (_, j) => buat(mulai + j)), total: d.baris, hal: p.hal, per: p.per };
  }
  let semua = Array.from({ length: d.baris }, (_, i) => buat(i));
  if (q) semua = semua.filter((b) => b.some((c) => c !== null && String(c).toLowerCase().includes(q)));
  if (iUrut >= 0) {
    const f = p.arah === "asc" ? 1 : -1;
    semua.sort((a, b) => {
      const x = a[iUrut], y = b[iUrut];
      if (x === y) return 0;
      if (x === null) return 1;
      if (y === null) return -1;
      return (typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y), "id")) * f;
    });
  }
  return { kolom: nama, baris: semua.slice(mulai, mulai + p.per), total: semua.length, hal: p.hal, per: p.per };
}

/* ---------------------------------------------------------------- dokumen */
const lalu = (hariLalu: number, jam = 9) => new Date(Date.now() - hariLalu * 864e5 + jam * 36e5).toISOString();

let DOK: Dokumen[] = [
  ...[2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025].map((th, i): Dokumen => ({
    id: `d${th}`, nama: `keuangan_icon_${th}.pdf`, tahun: th, ukuran_kb: 3600 + i * 430, halaman: 170 + i * 9,
    chunk: 880 + i * 91, status: "terindeks", diunggah: lalu(30 - i), diindeks: lalu(30 - i, 10),
  })),
  { id: "d-rkap", nama: "rkap_icon_2026.pdf", tahun: 2026, ukuran_kb: 2150, halaman: null, chunk: 0, status: "menunggu", diunggah: lalu(1) },
  { id: "d-scan", nama: "lampiran_scan_2019.pdf", tahun: 2019, ukuran_kb: 8400, halaman: 64, chunk: 0, status: "gagal", diunggah: lalu(3),
    galat: "Teks tidak terbaca: PDF hasil pindai tanpa lapisan teks (butuh OCR)." },
];

interface Job { dokId: string; mulai: number; total: number }
const JOB = new Map<string, Job>();
let nomor = 0;
const TAHAP = ["Membaca PDF", "Memecah teks", "Membuat embedding", "Menyimpan ke Milvus"];

function selesaikan() {
  const sekarang = Date.now();
  for (const j of JOB.values()) {
    if (sekarang - j.mulai < j.total) continue;
    const d = DOK.find((x) => x.id === j.dokId);
    if (d && d.status === "memproses") {
      d.status = "terindeks";
      d.chunk = d.chunk || 400 + Math.floor(rng(d.nama.length, SEED)() * 700);
      d.halaman = d.halaman ?? 120 + Math.floor(rng(d.nama.length + 1, SEED)() * 100);
      d.diindeks = new Date().toISOString();
      d.galat = null;
    }
  }
}

export async function daftarDokumen(): Promise<Dokumen[]> {
  await tunggu(160);
  selesaikan();
  return DOK.map((d) => ({ ...d }));
}

export async function potonganDokumen(id: string, hal: number, per: number, cari: string): Promise<PotonganHalaman> {
  await tunggu(140);
  selesaikan();
  const d = DOK.find((x) => x.id === id);
  if (!d) throw new ApiError(404, "Dokumen tidak ditemukan");
  const kalimat = [
    "Ini potongan teks contoh. Isi sebenarnya dari Milvus akan tampil di sini setelah backend tersambung.",
    "Tampilan ini dipakai untuk memeriksa apakah dokumen terpotong dengan baik, termasuk tabel dan teks dua kolom.",
    "Setiap potongan menyimpan nama berkas dan, bila tersedia, nomor halaman sumbernya.",
  ];
  const semua = Array.from({ length: d.status === "terindeks" ? d.chunk : 0 }, (_, i) => ({
    no: i + 1,
    hal: d.halaman ? 1 + Math.floor((i / Math.max(1, d.chunk)) * d.halaman) : null,
    teks: `[Contoh ${d.nama} · potongan ${i + 1}] ${kalimat[i % kalimat.length]}`,
  }));
  const q = cari.trim().toLowerCase();
  const sar = q ? semua.filter((s) => s.teks.toLowerCase().includes(q)) : semua;
  const mulai = (hal - 1) * per;
  return { total: sar.length, hal, per, item: sar.slice(mulai, mulai + per) };
}

export async function hapusDokumen(id: string): Promise<{ ok: boolean }> {
  await tunggu(200);
  DOK = DOK.filter((d) => d.id !== id);
  return { ok: true };
}

export function indeksDokumen(id: string): { pekerjaan_id: string } {
  const d = DOK.find((x) => x.id === id);
  if (!d) throw new ApiError(404, "Dokumen tidak ditemukan");
  d.status = "memproses";
  d.galat = null;
  const pid = `j${++nomor}`;
  JOB.set(pid, { dokId: id, mulai: Date.now(), total: 6500 + Math.round(d.ukuran_kb / 4) });
  return { pekerjaan_id: pid };
}

export async function ambilPekerjaan(id: string): Promise<PekerjaanIndeks> {
  await tunggu(80);
  const j = JOB.get(id);
  if (!j) throw new ApiError(404, "Pekerjaan tidak ditemukan");
  const p = Math.min(1, (Date.now() - j.mulai) / j.total);
  selesaikan();
  if (p >= 1) return { id, dok_id: j.dokId, tahap: "Selesai", persen: 100, status: "selesai" };
  return { id, dok_id: j.dokId, tahap: TAHAP[Math.min(TAHAP.length - 1, Math.floor(p * TAHAP.length))], persen: Math.round(p * 100), status: "jalan" };
}

export async function unggahMock(
  berkas: File, tahun: number | null, indeks: boolean, saatProgres: (persen: number) => void,
): Promise<HasilUnggah> {
  for (let p = 0; p <= 100; p += 20) {
    saatProgres(p);
    await tunggu(180);
  }
  const d: Dokumen = {
    id: `u${++nomor}`, nama: berkas.name, tahun, ukuran_kb: Math.max(1, Math.round(berkas.size / 1024)),
    halaman: null, chunk: 0, status: "menunggu", diunggah: new Date().toISOString(),
  };
  DOK = [d, ...DOK.filter((x) => x.nama !== d.nama)];
  return { dokumen: { ...d }, pekerjaan_id: indeks ? indeksDokumen(d.id).pekerjaan_id : null };
}

export async function ringkasan(): Promise<Ringkasan> {
  await tunggu(160);
  selesaikan();
  const idx = DOK.filter((d) => d.status === "terindeks");
  return {
    dokumen: DOK.length,
    terindeks: idx.length,
    chunk: idx.reduce((a, d) => a + d.chunk, 0),
    tabel: DEF.length,
    baris_db: DEF.filter((d) => d.jenis === "tabel").reduce((a, d) => a + d.baris, 0),
    layanan: [
      { nama: "Database NusaNet", ok: true, ket: "Akun hanya-baca" },
      { nama: "Milvus", ok: true },
      { nama: "Model Qwen", ok: null, ket: "Belum diperiksa" },
      { nama: "Jev (router)", ok: null, ket: "Belum diperiksa" },
      { nama: "Pencarian web", ok: null, ket: "Belum diperiksa" },
    ],
    aktivitas: [
      { waktu: lalu(1), teks: "rkap_icon_2026.pdf diunggah, menunggu indeks" },
      { waktu: lalu(3), teks: "lampiran_scan_2019.pdf gagal diindeks" },
      { waktu: lalu(21, 10), teks: "keuangan_icon_2025.pdf selesai diindeks" },
    ],
  };
}

export async function diagnosa(): Promise<DbDiagnosa> {
  await tunggu(150);
  return { database: "nusanet", pengguna: "agent_ro", skema_dipakai: null, skema: [{ nama: "public", tabel: 11, view: 3, bisa_baca: 14 }] };
}

/* ---------------------------------------------------------------- analisis (data contoh) */
const BOBOT: Record<string, number> = {
  "Jakarta Pusat": 8, "Jakarta Selatan": 10, "Jakarta Barat": 7, "Jakarta Utara": 6, "Jakarta Timur": 8, Bandung: 7, Bekasi: 5, Depok: 4, Bogor: 4,
  Tangerang: 5, Surabaya: 8, Malang: 4, Sidoarjo: 3, Semarang: 4, Yogyakarta: 3, Solo: 2.5, Medan: 5, Palembang: 3, Makassar: 4, Denpasar: 3,
  Balikpapan: 2, Pontianak: 2, Manado: 1.5, Batam: 2.5,
};
const BERHENTI: Record<string, number> = { Surabaya: 32, "Jakarta Selatan": 19, Medan: 9, "Jakarta Pusat": 7, "Jakarta Barat": 7 };
const fmt = (n: number, d = 0) => n.toLocaleString("id-ID", { minimumFractionDigits: d, maximumFractionDigits: d });
const rupiahContoh = (n: number) => (n >= 1e9 ? `Rp ${fmt(n / 1e9, 2)} miliar` : `Rp ${fmt(n / 1e6, 0)} juta`);

export async function analisis(): Promise<Analisis> {
  await tunggu(350);
  const jumlah = Object.values(BOBOT).reduce((a, b) => a + b, 0);
  const bulan = Array.from({ length: 24 }, (_, i) => {
    const k = `${2024 + Math.floor((10 + i) / 12)}-${pad(((10 + i) % 12) + 1)}`;
    const nama = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"][Number(k.slice(5)) - 1];
    return { bulan: k, label: `${nama} ${k.slice(0, 4)}`, nilai: Math.round((1.9e9 + i * 1.1e7 + rng(i, 5)() * 9e7) / 1e5) * 1e5 };
  });
  const p12 = bulan.slice(12).reduce((a, b) => a + b.nilai, 0);
  const p12lalu = bulan.slice(0, 12).reduce((a, b) => a + b.nilai, 0);
  const mentah = KOTA.map((k, i) => {
    const r = rng(i, 99), tot = Math.round((5000 * BOBOT[k]) / jumlah), aktif = Math.round(tot * (0.78 + r() * 0.08));
    const tiket = Math.round(tot * 0.7), kota = k === "Surabaya";
    return { k, tot, aktif, tiket, terbuka: Math.round(tiket * (kota ? 0.09 : 0.02 + r() * 0.05)), puas: kota ? 3.72 : 3.95 + r() * 0.5,
      sn: Math.round(tot * 0.43), dampak: k === "Jakarta Pusat" ? 1214 + Math.round(r() * 200) : Math.round(r() * 420), henti: BERHENTI[k] ?? Math.floor(r() * 5), p: aktif * (0.9 + r() * 0.2) };
  });
  const skalaP = p12 / mentah.reduce((a, b) => a + b.p, 0);
  const wilayah: WilayahAnalisis[] = mentah.map((m, i) => ({
    nama: m.k, provinsi: WILAYAH[i][1],
    nilai: { pelanggan_total: m.tot, pelanggan_aktif: m.aktif, pendapatan: Math.round(m.p * skalaP), tiket_total: m.tiket, tiket_terbuka: m.terbuka,
      kepuasan: Math.round(m.puas * 100) / 100, survei_n: m.sn, insiden_terdampak: m.dampak, insiden: 1 + (i % 4), berhenti: m.henti },
  }));
  const S = (f: (m: (typeof mentah)[number]) => number) => mentah.reduce((a, m) => a + f(m), 0);
  const aktif = S((m) => m.aktif), tot = S((m) => m.tot), terbuka = S((m) => m.terbuka), tiket = S((m) => m.tiket);
  const puas = S((m) => m.puas * m.sn) / S((m) => m.sn), henti = S((m) => m.henti);
  const urut = [...mentah].sort((a, b) => b.aktif - a.aktif), hentiTop = [...mentah].sort((a, b) => b.henti - a.henti).slice(0, 3);
  const g = (p12 / p12lalu - 1) * 100;
  const kartu: KartuFakta[] = [
    { id: "pelanggan_aktif", judul: "Pelanggan aktif", nilai: aktif, format: "angka", ikon: "orang", nada: "netral", ket: `${fmt((aktif / tot) * 100)}% dari ${fmt(tot)} pelanggan terdaftar` },
    { id: "pendapatan", judul: "Pendapatan 12 bulan", nilai: p12, format: "rupiah", ikon: "uang", nada: "baik", ket: "Nov 2025 sampai Okt 2026",
      tren: { arah: "naik", teks: `+${fmt(g, 1)}% dibanding 12 bulan sebelumnya`, baik: true } },
    { id: "kota_terbesar", judul: "Kota terbesar", nilai: null, format: "teks", teks: urut[0].k, ikon: "pin", nada: "netral", ket: `${fmt(urut[0].aktif)} pelanggan aktif, ${fmt((urut[0].aktif / aktif) * 100, 1)}% dari seluruh pelanggan aktif` },
    { id: "kepuasan", judul: "Kepuasan pelanggan", nilai: puas, format: "skor", ikon: "bintang", nada: "netral", ket: `${fmt(S((m) => m.sn))} survei, skor tertinggi pada tiket yang ditangani kurang dari 8 jam` },
    { id: "tiket", judul: "Tiket gangguan terbuka", nilai: terbuka, format: "angka", ikon: "tiket", nada: "netral", ket: `${fmt((terbuka / tiket) * 100, 1)}% dari ${fmt(tiket)} tiket; rata-rata penanganan 14 jam, 21% di atas 24 jam` },
    { id: "insiden", judul: "Insiden terbesar", nilai: 1214, format: "angka", ikon: "petir", nada: "buruk", ket: "cuaca, tingkat kritis, 12-03-2026, berlangsung 26 jam; satuan: pelanggan terdampak" },
    { id: "tagihan", judul: "Tagihan belum lunas", nilai: 6.9, format: "persen", ikon: "dokumen", nada: "netral", ket: "5.502 dari 79.787 tagihan, senilai Rp 1,94 miliar" },
    { id: "berhenti", judul: "Pelanggan berhenti (12 bulan)", nilai: henti, format: "angka", ikon: "tren_turun", nada: "buruk", ket: "Terbanyak di " + hentiTop.map((m) => `${m.k} (${m.henti})`).join(", ") },
  ];
  return {
    diperbarui: new Date().toISOString(), data_hingga: "2026-11-13", periode_12b: "Nov 2025 sampai Okt 2026", kartu, contoh: true,
    peta: {
      metrik: [
        { id: "pelanggan_aktif", label: "Pelanggan aktif", format: "angka", lebih_baik: "tinggi", tersedia: true },
        { id: "pendapatan", label: "Pendapatan 12 bulan", format: "rupiah", lebih_baik: "tinggi", tersedia: true },
        { id: "tiket_terbuka", label: "Tiket terbuka", format: "angka", lebih_baik: "rendah", tersedia: true },
        { id: "kepuasan", label: "Kepuasan", format: "skor", lebih_baik: "tinggi", tersedia: true },
        { id: "insiden_terdampak", label: "Pelanggan terdampak insiden", format: "angka", lebih_baik: "rendah", tersedia: true },
        { id: "berhenti", label: "Pelanggan berhenti", format: "angka", lebih_baik: "rendah", tersedia: true },
      ],
      wilayah,
    },
    grafik: {
      pendapatan_bulanan: bulan,
      paket: [{ label: "ICONNET 50 Mbps", nilai: 1420 }, { label: "ICONNET 100 Mbps", nilai: 1180 }, { label: "ICONNET 30 Mbps", nilai: 960 }, { label: "ICONNET 20 Mbps", nilai: 700 },
        { label: "ICONNET 150 Mbps", nilai: 640 }, { label: "ICONNET 200 Mbps", nilai: 410 }, { label: "ICONNET 300 Mbps", nilai: 190 }, { label: "ICONNET 500 Mbps", nilai: 116 }],
      kepuasan_durasi: [{ label: "kurang dari 8 jam", nilai: 4.39, n: 910 }, { label: "8 sampai 24 jam", nilai: 3.81, n: 760 }, { label: "lebih dari 24 jam", nilai: 2.81, n: 472 }],
      insiden_penyebab: [{ label: "cuaca", nilai: 142 }, { label: "listrik", nilai: 118 }, { label: "pemeliharaan", nilai: 97 }, { label: "kabel putus", nilai: 61 }, { label: "perangkat", nilai: 32 }],
      insiden_tingkat: [{ label: "minor", nilai: 231 }, { label: "mayor", nilai: 176 }, { label: "kritis", nilai: 43 }],
      tiket_kategori: [{ label: "koneksi putus", nilai: 1380 }, { label: "lambat", nilai: 1120 }, { label: "perangkat", nilai: 640 }, { label: "tagihan", nilai: 360 }],
      status_pelanggan: [{ label: "aktif", nilai: 4100 }, { label: "nonaktif", nilai: 700 }, { label: "suspend", nilai: 200 }],
    },
    fakta: [`Pelanggan aktif ${fmt(aktif)} dari ${fmt(tot)}.`, `Pendapatan 12 bulan ${rupiahContoh(p12)}.`],
    catatan: [],
  };
}

export async function ringkasanModel(): Promise<RingkasanEksekutif> {
  await tunggu(1800);
  return {
    judul: "Basis pelanggan tumbuh, kualitas layanan perlu perhatian", contoh: true, model: "contoh", dari_cache: false, dibuat: new Date().toISOString(), peringatan: [], format_bebas: false,
    ringkasan: "Pendapatan 12 bulan terakhir naik dibanding periode sebelumnya, dan sebagian besar pelanggan masih aktif. Skor kepuasan turun tajam pada tiket yang penanganannya lebih dari 24 jam, dan beberapa kota mencatat pelanggan berhenti lebih banyak. Ini adalah teks contoh sampai backend dan model tersambung; data NusaNet bersifat fiktif.",
    temuan: ["Pelanggan aktif sekitar 82% dari seluruh pelanggan terdaftar, dengan Jakarta Selatan sebagai kota terbesar.", "Kepuasan 4,39 untuk tiket di bawah 8 jam, 3,81 untuk 8 sampai 24 jam, dan 2,81 untuk lebih dari 24 jam.",
      "Insiden terbesar berpenyebab cuaca dan berdampak pada 1.214 pelanggan.", "Surabaya mencatat 32 pelanggan berhenti dalam 12 bulan terakhir, tertinggi di antara kota lain."],
    risiko: ["Penanganan tiket yang lama menekan kepuasan pelanggan.", "Konsentrasi pelanggan berhenti di beberapa kota bisa melebar bila tidak diselidiki."],
    rekomendasi: ["Tetapkan target penyelesaian tiket di bawah 24 jam dan pantau mingguan.", "Selidiki penyebab pelanggan berhenti di Surabaya dan Jakarta Selatan.", "Siapkan rencana cadangan untuk gangguan akibat cuaca di kota rawan."],
  };
}
