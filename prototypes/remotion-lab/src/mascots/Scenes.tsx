import React from "react";
import { random } from "remotion";
import { noise2D } from "@remotion/noise";

// Animated environments, one per concept. All procedural: no stock footage.
export const SeaLab: React.FC<{ t: number; cam: number }> = ({ t, cam }) => (
  <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute" }}>
    <defs>
      <linearGradient id="sea" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#0d5872" /><stop offset="0.55" stopColor="#063049" /><stop offset="1" stopColor="#021522" /></linearGradient>
      <linearGradient id="ray" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#bff6ff" stopOpacity="0.35" /><stop offset="1" stopColor="#bff6ff" stopOpacity="0" /></linearGradient>
    </defs>
    <rect width={1080} height={1920} fill="url(#sea)" />
    {new Array(7).fill(0).map((_, i) => {
      const x = 80 + i * 160 + noise2D("rx", i, t * 0.2) * 60 - cam * 30;
      return <polygon key={i} points={`${x},-20 ${x + 70},-20 ${x + 260},1500 ${x + 60},1500`} fill="url(#ray)" opacity={0.35 + 0.3 * noise2D("ro", i, t * 0.5)} />;
    })}
    {[0, 1, 2, 3, 4, 5].map((i) => {
      const x = i < 3 ? 40 + i * 70 : 860 + (i - 3) * 70, h = 700 + random(`kh${i}`) * 500;
      const sway = (y: number) => Math.sin(t * 1.1 + i + y / 180) * (20 + y / 40);
      const pts = new Array(12).fill(0).map((_, k) => { const y = 1920 - (k / 11) * h; return `${x + sway(1920 - y) * 0.6 - cam * 60},${y}`; });
      return <polyline key={i} points={pts.join(" ")} stroke="#04283a" strokeWidth={34 - i * 2} strokeLinecap="round" fill="none" opacity={0.9} />;
    })}
    <path d="M0 1780 Q270 1720 540 1770 T1080 1750 L1080 1920 L0 1920 Z" fill="#0a2a33" />
    {new Array(70).fill(0).map((_, i) => {
      const x = (random(`ms${i}`) * 1180 + noise2D("mx", i, t * 0.15) * 80 - cam * 40) % 1080, y = (random(`my${i}`) * 1920 + t * (14 + random(`mv${i}`) * 22)) % 1920;
      return <circle key={i} cx={x} cy={y} r={1.5 + random(`mr${i}`) * 3} fill="#d8fbff" opacity={0.25 + random(`mo${i}`) * 0.35} />;
    })}
  </svg>
);

export const Archive: React.FC<{ t: number; cam: number }> = ({ t, cam }) => {
  const shelves = [260, 560, 860, 1160, 1460];
  return (
    <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute" }}>
      <defs>
        <linearGradient id="wall" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#3b2416" /><stop offset="1" stopColor="#1c100a" /></linearGradient>
        <radialGradient id="lamp" cx="0.22" cy="0.25" r="0.75"><stop offset="0" stopColor="#ffcf7a" stopOpacity="0.45" /><stop offset="0.6" stopColor="#ffb45a" stopOpacity="0.06" /><stop offset="1" stopColor="#000" stopOpacity="0" /></radialGradient>
      </defs>
      <rect width={1080} height={1920} fill="url(#wall)" />
      <g transform={`translate(${-cam * 40} 0)`}>
        {shelves.map((y, r) => {
          let x = -40;
          const books: React.ReactNode[] = [];
          for (let b = 0; x < 1180; b++) {
            const w = 26 + random(`bw${r}-${b}`) * 34, h = 150 + random(`bh${r}-${b}`) * 110;
            const hue = ["#7a2e22", "#2f4a3a", "#8a6a2a", "#3a3550", "#5a3a22", "#6e5a40", "#244050"][Math.floor(random(`bc${r}-${b}`) * 7)];
            const lean = random(`bl${r}-${b}`) < 0.06 ? 8 : 0;
            books.push(<g key={b} transform={`rotate(${lean} ${x + w} ${y})`}><rect x={x} y={y - h} width={w - 3} height={h} rx={3} fill={hue} opacity={0.85} /><rect x={x + 4} y={y - h + 18} width={w - 11} height={5} fill="#d9b36a" opacity={0.5} /></g>);
            x += w;
          }
          return <g key={y}>{books}<rect x={-60} y={y} width={1200} height={26} fill="#2a170c" /></g>;
        })}
      </g>
      <rect width={1080} height={1920} fill="url(#lamp)" />
      <rect y={1640} width={1080} height={280} fill="#24150c" />
      {[0, 1, 2, 3, 4, 5].map((i) => <line key={i} x1={i * 200 - 40 - cam * 70} y1={1640} x2={i * 260 - 300 - cam * 120} y2={1920} stroke="#3a2416" strokeWidth={4} />)}
      {new Array(45).fill(0).map((_, i) => {
        const x = 60 + random(`dx${i}`) * 700 + noise2D("dmx", i, t * 0.2) * 60, y = 200 + ((random(`dy${i}`) * 1300 - t * (8 + random(`dv${i}`) * 10)) % 1300 + 1300) % 1300;
        return <circle key={i} cx={x} cy={y} r={1.5 + random(`dr${i}`) * 2.5} fill="#ffe2a8" opacity={0.3 + 0.4 * Math.abs(noise2D("dmo", i, t))} />;
      })}
    </svg>
  );
};

export const NightGrid: React.FC<{ t: number; cam: number }> = ({ t, cam }) => (
  <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute" }}>
    <defs>
      <linearGradient id="night" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#1b1450" /><stop offset="0.6" stopColor="#0d0a2a" /><stop offset="1" stopColor="#06051a" /></linearGradient>
    </defs>
    <rect width={1080} height={1920} fill="url(#night)" />
    {new Array(26).fill(0).map((_, i) => {
      const x = random(`bx${i}`) * 1080 - cam * 50, y = random(`by${i}`) * 1300 + Math.sin(t * 0.6 + i) * 20, r = 20 + random(`br${i}`) * 70;
      return <circle key={i} cx={x} cy={y} r={r} fill={["#ffb43a", "#ff4f9a", "#4cc2ff", "#a07bff"][i % 4]} opacity={0.07 + 0.06 * Math.sin(t + i)} />;
    })}
    {new Array(15).fill(0).map((_, i) => { const x = 540 + (i - 7) * 160; return <line key={`v${i}`} x1={540 + (x - 540) * 0.25 - cam * 30} y1={1180} x2={x * 1.6 - 324 - cam * 80} y2={1920} stroke="#6a5cff" strokeOpacity={0.35} strokeWidth={2} />; })}
    {new Array(10).fill(0).map((_, i) => { const p = ((i + (t * 0.6) % 1) / 10); const y = 1180 + Math.pow(p, 2.2) * 740; return <line key={`h${i}`} x1={0} x2={1080} y1={y} y2={y} stroke="#6a5cff" strokeOpacity={0.15 + p * 0.3} strokeWidth={2} />; })}
  </svg>
);
