import { useEffect, useRef, useState } from "react";
import type { Alat, InfoServer } from "../types";
import type { useChat } from "../useChat";
import { useSetelan } from "../useSetelan";
import { Composer } from "./Composer";
import { MessageView } from "./MessageView";
import { Orb } from "./Orb";
import { SourceBadge } from "./SourceBadge";

function salam(): string {
  const j = new Date().getHours();
  return j < 11 ? "Selamat pagi" : j < 15 ? "Selamat siang" : j < 19 ? "Selamat sore" : "Selamat malam";
}

interface Props {
  c: ReturnType<typeof useChat>;
  info: InfoServer;
}

export function ChatPage({ c, info }: Props) {
  const [setelan] = useSetelan();
  const [alat, setAlat] = useState<Alat[]>(setelan.alatBawaan);
  const [teks, setTeks] = useState("");
  const [fokus, setFokus] = useState(0);
  const dasar = useRef<HTMLDivElement>(null);
  const dekatDasar = useRef(true);

  useEffect(() => setAlat(setelan.alatBawaan), [setelan.alatBawaan]);

  const jumlah = c.aktif?.pesan.length ?? 0;
  const teksTerakhir = c.aktif?.pesan[jumlah - 1]?.teks;
  useEffect(() => {
    if (dekatDasar.current) dasar.current?.scrollIntoView({ block: "end" });
  }, [jumlah, teksTerakhir]);

  const kirim = () => {
    if (!teks.trim() || c.sedangMengalir) return;
    void c.kirim(teks, alat);
    setTeks("");
  };

  const composer = (besar: boolean) => (
    <Composer teks={teks} onTeks={setTeks} onKirim={kirim} onBatal={c.batal} mengalir={c.sedangMengalir} alat={alat} onAlat={setAlat} besar={besar} fokus={fokus} />
  );

  return (
    <section className="panel chat" aria-label="Percakapan">
      <div className="chat-kepala">
        <span className="pil-asisten"><Orb ukuran={30} /> <b>Asisten ICON+</b></span>
        <span className="chat-ket">{c.aktif ? c.aktif.judul : "Percakapan baru"}</span>
      </div>

      {!c.aktif ? (
        <div className="gulir">
          <div className="hero">
            <Orb ukuran={128} />
            <h1>{salam()}! Ada yang bisa saya bantu?</h1>
            <p className="sub">
              Tanyakan seputar laporan tahunan, data pelanggan dan jaringan (data fiktif NusaNet), serta informasi
              publik perusahaan. Pilih sumber di bawah, atau biarkan otomatis.
            </p>
            {composer(true)}
            <div className="contoh">
              {info.contoh.map((x) => (
                <button key={x.teks} className="chip" onClick={() => { setTeks(x.teks); setFokus((f) => f + 1); }} title="Isi ke kotak pertanyaan">
                  <SourceBadge rute={x.jenis} />
                  <span>{x.teks}</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      ) : (
        <>
          <div
            className="gulir"
            role="log"
            onScroll={(e) => {
              const el = e.currentTarget;
              dekatDasar.current = el.scrollHeight - el.scrollTop - el.clientHeight < 120;
            }}
          >
            <div className="isi">
              {c.aktif.pesan.map((p) => <MessageView key={p.id} p={p} onNilai={c.beriNilai} />)}
              <div ref={dasar} />
            </div>
          </div>
          <div className="bawah">
            <div className="isi">
              {composer(false)}
              <p className="catatan kecil tengah">
                Data database bersifat fiktif. Jawaban bisa keliru, periksa sumber dan query yang ditampilkan.
              </p>
            </div>
          </div>
        </>
      )}
    </section>
  );
}
