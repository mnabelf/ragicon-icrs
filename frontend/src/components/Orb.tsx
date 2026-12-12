import { Ikon } from "./Icons";

/** Bola cahaya beranimasi (maskot asisten). */
export function Orb({ ukuran = 132, tebal }: { ukuran?: number; tebal?: number }) {
  const gaya = { "--u": `${ukuran}px`, "--tebal": `${tebal ?? Math.max(3, Math.round(ukuran / 15))}px` } as React.CSSProperties;
  return (
    <div className="orb" style={gaya} aria-hidden="true">
      <span className="orb-cincin a" />
      <span className="orb-cincin b" />
      <span className="orb-inti" />
    </div>
  );
}

export function Logo() {
  return (
    <span className="logo" aria-hidden="true">
      <Ikon n="kilau" ukuran={20} />
    </span>
  );
}
