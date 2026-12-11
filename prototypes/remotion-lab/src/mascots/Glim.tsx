import React from "react";
import { noise3D } from "@remotion/noise";
import { Mouth } from "./Mouth";
import { lerp, moodColor } from "./rig";
import type { CharProps } from "./Sepi";

// GLIM — a spark of light that turns into its own visual aids. Viewbox 600 x 700.
// Palette slots: 0 edge, 1 mid, 2 core, 3 ink, 4 glow
export const GLIM_PALETTES = [
  ["#ff9a1f", "#ffc94a", "#fff4c4", "#3a1d00", "#ffb43a"],
  ["#ff8a3d", "#ffd25a", "#fff7d6", "#3a1d00", "#ffa35a"],
  ["#ff4f9a", "#ffd23f", "#fffbe6", "#3a0d22", "#ff7ab8"],
  ["#1fa8ff", "#8fe3ff", "#effcff", "#062a44", "#4cc2ff"],
  ["#8b5cff", "#c9a8ff", "#f5efff", "#21104a", "#a07bff"],
  ["#c9b866", "#eadf9e", "#fffbe8", "#3a3000", "#d8cc7a"],
];
const N = 144, CX = 300, CY = 340;
type P = [number, number];
const SHAPES: Record<string, P[]> = {
  chart: [[148, 490], [148, 380], [245, 380], [245, 260], [348, 260], [348, 165], [452, 165], [452, 490]],
  bolt: [[338, 130], [196, 365], [292, 365], [246, 560], [418, 300], [318, 300], [384, 130]],
};
function resample(poly: P[]): P[] {
  // orient clockwise on screen, start nearest the left (angle π), resample by arc length
  let area = 0;
  for (let i = 0; i < poly.length; i++) { const a = poly[i], b = poly[(i + 1) % poly.length]; area += a[0] * b[1] - b[0] * a[1]; }
  const pts = area < 0 ? [...poly].reverse() : [...poly];
  const segs = pts.map((a, i) => { const b = pts[(i + 1) % pts.length]; return { a, b, len: Math.hypot(b[0] - a[0], b[1] - a[1]) }; });
  const total = segs.reduce((s, x) => s + x.len, 0);
  const raw: P[] = [];
  for (let k = 0; k < N; k++) {
    let d = (k / N) * total, j = 0;
    while (d > segs[j].len) { d -= segs[j].len; j++; }
    const s = segs[j], t = d / s.len;
    raw.push([lerp(s.a[0], s.b[0], t), lerp(s.a[1], s.b[1], t)]);
  }
  let best = 0, bd = Infinity;
  raw.forEach((p, i) => { const a = Math.atan2(p[1] - CY, p[0] - CX); const dd = Math.abs(Math.abs(a) - Math.PI); if (dd < bd) { bd = dd; best = i; } });
  return raw.slice(best).concat(raw.slice(0, best));
}
const TARGETS: Record<string, P[]> = {
  chart: resample(SHAPES.chart),
  bolt: resample(SHAPES.bolt),
  globe: new Array(N).fill(0).map((_, k) => { const a = -Math.PI + (k / N) * Math.PI * 2; return [CX + Math.cos(a) * 175, CY + Math.sin(a) * 175]; }),
};
const BUMPS: Record<string, { a: number; h: number }[]> = {
  rest: [], point: [{ a: -0.55, h: 70 }], wave: [{ a: -1.1, h: 60 }], think: [{ a: 2.2, h: 45 }], present: [{ a: -0.2, h: 55 }, { a: Math.PI + 0.2, h: 55 }],
};

export const Glim: React.FC<CharProps> = ({ e, v, blink, look, pose, time, talk, id = "glim", morph }) => {
  const edge = moodColor(GLIM_PALETTES, e, 0), mid = moodColor(GLIM_PALETTES, e, 1), core = moodColor(GLIM_PALETTES, e, 2), ink = moodColor(GLIM_PALETTES, e, 3), glow = moodColor(GLIM_PALETTES, e, 4);
  const blob: P[] = new Array(N).fill(0).map((_, k) => {
    const a = -Math.PI + (k / N) * Math.PI * 2;
    let r = 168 + noise3D(id, Math.cos(a) * 0.9, Math.sin(a) * 0.9, time * 0.7) * 14;
    const bump = (list: { a: number; h: number }[], w: number) => list.reduce((s, b) => {
      const wav = pose.to === "wave" || pose.from === "wave" ? Math.sin(time * 9) * 0.25 : 0;
      let d = Math.atan2(Math.sin(a - b.a - wav), Math.cos(a - b.a - wav));
      return s + b.h * w * Math.exp(-((d / 0.28) ** 2));
    }, 0);
    r += bump(BUMPS[pose.from], 1 - pose.t) + bump(BUMPS[pose.to], pose.t);
    return [CX + Math.cos(a) * r * (1 + talk * 0.05), CY + Math.sin(a) * r * (1 - talk * 0.04) + (Math.sin(a) > 0 ? talk * 6 : 0)];
  });
  const shapeAt = (name: string) => (name === "blob" || !TARGETS[name] ? blob : TARGETS[name]);
  const m = morph ?? { from: "blob", to: "blob", t: 1 };
  const A = shapeAt(m.from), B = shapeAt(m.to);
  const pts = blob.map((_, k) => [lerp(A[k][0], B[k][0], m.t), lerp(A[k][1], B[k][1], m.t)] as P);
  const d = `M${pts.map((p) => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" L")} Z`;
  const shapeW = (name: string) => (name === "blob" ? 0 : 1);
  const formed = lerp(shapeW(m.from), shapeW(m.to), m.t);
  const amount = (name: string) => lerp(m.from === name ? 1 : 0, m.to === name ? 1 : 0, m.t);
  const faceScale = 1 - 0.35 * formed;
  const faceY = lerp(0, -10, formed) + amount("bolt") * -20 + amount("chart") * 40;
  const eye = (cx: number, side: "L" | "R") => {
    const open = Math.max(0.04, e.lid * (1 - blink));
    const raise = side === "L" ? e.browL : e.browR;
    const ang = (side === "L" ? 1 : -1) * e.browAngle * 20;
    const ry = 30 * open * (1 - e.squint * 0.45);
    return (
      <g key={side}>
        <ellipse cx={cx + look[0] * 8} cy={300 + look[1] * 8 + e.squint * 6} rx={17 * e.pupil} ry={Math.max(3, ry)} fill={ink} />
        {open > 0.3 && <circle cx={cx - 6 + look[0] * 8} cy={290 + look[1] * 8} r={5.5} fill="#fff" opacity={0.95} />}
        <path transform={`translate(${cx} ${262 - raise * 14}) rotate(${ang})`} d="M-18 4 Q0 -8 18 4" stroke={ink} strokeWidth={7} strokeLinecap="round" fill="none" />
      </g>
    );
  };
  return (
    <g>
      <defs>
        <radialGradient id={`${id}-g`} cx="0.45" cy="0.4" r="0.65"><stop offset="0" stopColor={core} /><stop offset="0.55" stopColor={mid} /><stop offset="1" stopColor={edge} /></radialGradient>
      </defs>
      {[260, 230, 205].map((r, i) => <circle key={r} cx={CX} cy={CY} r={r + Math.sin(time * 2 + i) * 6} fill={glow} opacity={0.07 + i * 0.03} />)}
      {new Array(7).fill(0).map((_, i) => {
        const a = time * (0.6 + i * 0.07) + i * 0.9, r = 230 + 25 * Math.sin(time + i);
        const x = CX + Math.cos(a) * r, y = CY + Math.sin(a) * r * 0.8, s = 7 + (i % 3) * 3;
        return <path key={i} d={`M${x} ${y - s} L${x + s * 0.3} ${y - s * 0.3} L${x + s} ${y} L${x + s * 0.3} ${y + s * 0.3} L${x} ${y + s} L${x - s * 0.3} ${y + s * 0.3} L${x - s} ${y} L${x - s * 0.3} ${y - s * 0.3} Z`} fill={core} opacity={0.85} />;
      })}
      <path d={d} fill={`url(#${id}-g)`} stroke={edge} strokeWidth={6} strokeLinejoin="round" />
      {amount("globe") > 0 && (
        <g opacity={amount("globe")} stroke={edge} strokeWidth={4} fill="none">
          {[-110, -55, 0, 55, 110].map((o) => <ellipse key={o} cx={CX} cy={CY} rx={Math.abs(Math.cos(time * 0.8 + o / 60)) * 175} ry={175} opacity={0.55} />)}
          {[-110, -55, 0, 55, 110].map((y) => <line key={y} x1={CX - Math.sqrt(175 ** 2 - y ** 2)} x2={CX + Math.sqrt(175 ** 2 - y ** 2)} y1={CY + y} y2={CY + y} opacity={0.55} />)}
        </g>
      )}
      {amount("chart") > 0 && <g opacity={amount("chart")} stroke={edge} strokeWidth={6}><line x1={245} y1={380} x2={245} y2={490} /><line x1={348} y1={260} x2={348} y2={490} /></g>}
      <g transform={`translate(300 ${330 + faceY}) scale(${faceScale}) translate(-300 -330)`}>
        {eye(256, "L")}
        {eye(344, "R")}
        <ellipse cx={222} cy={350} rx={20} ry={11} fill="#ff5f7a" opacity={0.4 * e.blush} />
        <ellipse cx={378} cy={350} rx={20} ry={11} fill="#ff5f7a" opacity={0.4 * e.blush} />
        <g transform="translate(300 372)">
          <Mouth id={id} v={v} smile={e.smile} w={66} lipWidth={5} c={{ lip: ink, inner: "#5a2400", tongue: "#ff7a59", teeth: "#fffbe8" }} />
        </g>
      </g>
    </g>
  );
};
