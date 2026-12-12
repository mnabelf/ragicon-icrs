/* Koordinat kota untuk peta analisis (bujur, lintang) dan pengelompokan kota yang berdekatan jadi satu titik. */
export type Koordinat = [number, number];

const K: Record<string, Koordinat> = {
  "jakarta pusat": [106.83, -6.18], "jakarta selatan": [106.81, -6.26], "jakarta barat": [106.75, -6.17], "jakarta utara": [106.88, -6.12],
  "jakarta timur": [106.9, -6.23], jakarta: [106.85, -6.2], bekasi: [106.99, -6.24], depok: [106.82, -6.4], bogor: [106.8, -6.6],
  tangerang: [106.63, -6.18], "tangerang selatan": [106.71, -6.29], bandung: [107.61, -6.91], cimahi: [107.54, -6.88], cirebon: [108.56, -6.73],
  tasikmalaya: [108.22, -7.33], karawang: [107.31, -6.31], serang: [106.15, -6.12], cilegon: [106.05, -6.0], semarang: [110.42, -6.99],
  yogyakarta: [110.37, -7.8], solo: [110.82, -7.57], surakarta: [110.82, -7.57], magelang: [110.22, -7.47], tegal: [109.14, -6.87],
  purwokerto: [109.24, -7.43], surabaya: [112.75, -7.25], sidoarjo: [112.72, -7.45], malang: [112.63, -7.98], kediri: [112.01, -7.82],
  jember: [113.7, -8.17], banyuwangi: [114.37, -8.22], medan: [98.67, 3.6], palembang: [104.75, -2.99], padang: [100.36, -0.95],
  pekanbaru: [101.45, 0.51], batam: [104.03, 1.13], jambi: [103.61, -1.61], bengkulu: [102.26, -3.79], "bandar lampung": [105.26, -5.43],
  "banda aceh": [95.32, 5.55], "pangkal pinang": [106.11, -2.13], "tanjung pinang": [104.45, 0.92], makassar: [119.41, -5.15],
  manado: [124.84, 1.49], palu: [119.87, -0.9], kendari: [122.51, -3.97], gorontalo: [123.06, 0.54], denpasar: [115.22, -8.65],
  mataram: [116.12, -8.58], kupang: [123.6, -10.17], balikpapan: [116.83, -1.24], samarinda: [117.15, -0.5], banjarmasin: [114.59, -3.32],
  pontianak: [109.34, -0.03], palangkaraya: [113.92, -2.21], tarakan: [117.58, 3.3], ambon: [128.18, -3.7], ternate: [127.38, 0.79],
  jayapura: [140.72, -2.53], sorong: [131.26, -0.88], manokwari: [134.08, -0.86], merauke: [140.4, -8.49],
};

const bersih = (n: string) => n.toLowerCase().replace(/^(kota|kab\.?|kabupaten)\s+/, "").trim();

export const koordinatKota = (nama: string): Koordinat | null => K[bersih(nama)] ?? null;

const JABODETABEK = new Set(["jakarta pusat", "jakarta selatan", "jakarta barat", "jakarta utara", "jakarta timur", "jakarta", "bekasi", "depok", "bogor", "tangerang", "tangerang selatan"]);
const SURABAYA_RAYA = new Set(["surabaya", "sidoarjo"]);

/** Kota yang jaraknya kurang dari satu derajat digabung supaya titiknya tidak bertumpuk di peta nasional. */
export function namaKelompok(nama: string): string {
  const n = bersih(nama);
  if (JABODETABEK.has(n)) return "Jabodetabek";
  if (SURABAYA_RAYA.has(n)) return "Surabaya Raya";
  return nama;
}

export const KOORD_KELOMPOK: Record<string, Koordinat> = { Jabodetabek: [106.86, -6.3], "Surabaya Raya": [112.74, -7.33] };
