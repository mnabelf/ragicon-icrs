import { useSyncExternalStore } from "react";
import type { Setelan } from "./types";

const KUNCI = "rag_icon_setelan_v1";
const BAWAAN: Setelan = { tema: "sistem", alatBawaan: [], rincianTerbuka: false, gerakan: true, sidebarMini: false };

function baca(): Setelan {
  try {
    return { ...BAWAAN, ...JSON.parse(localStorage.getItem(KUNCI) || "{}") };
  } catch {
    return BAWAAN;
  }
}

let nilai: Setelan = baca();
const pendengar = new Set<() => void>();
const sistemGelap = typeof window !== "undefined" && window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;

export function temaEfektif(s: Setelan): "terang" | "gelap" {
  if (s.tema === "sistem") return sistemGelap?.matches ? "gelap" : "terang";
  return s.tema;
}

function terapkan() {
  const el = document.documentElement;
  el.dataset.tema = temaEfektif(nilai);
  el.dataset.gerakan = nilai.gerakan ? "ya" : "tidak";
}

function umumkan() {
  pendengar.forEach((f) => f());
}

terapkan();
sistemGelap?.addEventListener("change", () => {
  if (nilai.tema !== "sistem") return;
  nilai = { ...nilai };
  terapkan();
  umumkan();
});

export function ubahSetelan(p: Partial<Setelan>) {
  nilai = { ...nilai, ...p };
  try {
    localStorage.setItem(KUNCI, JSON.stringify(nilai));
  } catch {
    /* penyimpanan penuh: abaikan */
  }
  terapkan();
  umumkan();
}

export function useSetelan(): [Setelan, typeof ubahSetelan] {
  const s = useSyncExternalStore(
    (sub) => {
      pendengar.add(sub);
      return () => {
        pendengar.delete(sub);
      };
    },
    () => nilai,
  );
  return [s, ubahSetelan];
}
