import React from "react";
import { noise3D } from "@remotion/noise";
import { Mouth } from "../../mascots/Mouth";
import { lerp, moodColor } from "../../mascots/rig";
import { GLIM_PALETTES } from "../../mascots/Glim";
import { len, sub, type BodyProps, type Rig, type Pt } from "../core";

// GLIM v2 — the hands are pseudopods: a bump of light grows toward each hand target.
// Walking grows two small feet; idle hovers. Morphs into chart / globe / bolt as before.
const N = 144, CX = 300, CY = 340;
const SHAPES: Record<string, Pt[]> = {
  chart: [[148, 490], [148, 380], [245, 380], [245, 260], [348, 260], [348, 165], [452, 165], [452, 490]],
  bolt: [[338, 130], [196, 365], [292, 365], [246, 560], [418, 300], [318, 300], [384, 130]],
  pin: [[300, 560], [190, 330], [200, 230], [250, 175], [350, 175], [400, 230], [410, 330]],
};
function resample(poly: Pt[]): Pt[] {
  let area = 0;
  for (let i = 0; i < poly.length; i++) { const a = poly[i], b = poly[(i + 1) % poly.length]; area += a[0] * b[1] - b[0] * a[1]; }
  const pts = area < 0 ? [...poly].reverse() : [...poly];
  const segs = pts.map((a, i) => { const b = pts[(i + 1) % pts.length]; return { a, b, len: Math.hypot(b[0] - a[0], b[1] - a[1]) }; });
  const total = segs.reduce((s, x) => s + x.len, 0);
  const raw: Pt[] = [];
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
const TARGETS: Record<string, Pt[]> = {
  chart: resample(SHAPES.chart), bolt: resample(SHAPES.bolt), pin: resample(SHAPES.pin),
  globe: new Array(N).fill(0).map((_, k) => { const a = -Math.PI + (k / N) * Math.PI * 2; return [CX + Math.cos(a) * 175, CY + Math.sin(a) * 175] as Pt; }),
};

const GlimBody: React.FC<BodyProps> = ({ e, v, blink, look, time, talk, id, hands, walk, turn, headTilt, morph }) => {
  const edge = moodColor(GLIM_PALETTES, e, 0), mid = moodColor(GLIM_PALETTES, e, 1), core = moodColor(GLIM_PALETTES, e, 2), ink = moodColor(GLIM_PALETTES, e, 3), glow = moodColor(GLIM_PALETTES, e, 4);
  const bumps = (["L", "R"] as const).map((s) => {
    const d = sub(hands[s].p, [CX, CY]);
    const ext = Math.max(0, Math.min(1, (len(d) - 175) / 70));
    return { a: Math.atan2(d[1], d[0]), h: Math.max(0, Math.min(95, len(d) - 175)), w: 0.17 + hands[s].open * 0.05, ext, p: hands[s].p };
  });
  const hop = Math.abs(Math.sin(walk.phase * Math.PI)) * walk.amt;
  const blob: Pt[] = new Array(N).fill(0).map((_, k) => {
    const a = -Math.PI + (k / N) * Math.PI * 2;
    let r = 168 + noise3D(id, Math.cos(a) * 0.9, Math.sin(a) * 0.9, time * 0.7) * 14;
    for (const b of bumps) { const d = Math.atan2(Math.sin(a - b.a), Math.cos(a - b.a)); r += b.h * Math.exp(-((d / b.w) ** 2)); }
    const sx = 1 + talk * 0.05 - hop * 0.06, sy = 1 - talk * 0.04 + hop * 0.08;
    return [CX + Math.cos(a) * r * sx, CY + Math.sin(a) * r * sy + (Math.sin(a) > 0 ? talk * 6 : 0)];
  });
  const m = morph ?? { from: "blob", to: "blob", t: 1 };
  const shapeAt = (n: string) => (TARGETS[n] ? TARGETS[n] : blob);
  const A = shapeAt(m.from), B = shapeAt(m.to);
  const pts = blob.map((_, k) => [lerp(A[k][0], B[k][0], m.t), lerp(A[k][1], B[k][1], m.t)] as Pt);
  const d = `M${pts.map((p) => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" L")} Z`;
  const amount = (n: string) => lerp(m.from === n ? 1 : 0, m.to === n ? 1 : 0, m.t);
  const shaped = Math.max(0, Math.min(1, (TARGETS[m.to] ? m.t : 0) + (TARGETS[m.from] ? 1 - m.t : 0)));
  const faceScale = 1 - 0.35 * shaped;
  const faceY = -10 * shaped + amount("bolt") * -20 + amount("chart") * 40 + amount("pin") * -60;
  const fx = turn * 40;
  const eye = (cx: number, side: "L" | "R") => {
    const far = (side === "L" && turn > 0) || (side === "R" && turn < 0);
    const kx = far ? 1 - Math.abs(turn) * 0.3 : 1;
    const open = Math.max(0.04, e.lid * (1 - blink));
    const raise = side === "L" ? e.browL : e.browR;
    const ang = (side === "L" ? 1 : -1) * e.browAngle * 20;
    const ry = 30 * open * (1 - e.squint * 0.45);
    return (
      <g key={side}>
        <ellipse cx={cx + look[0] * 8} cy={300 + look[1] * 8 + e.squint * 6} rx={17 * e.pupil * kx} ry={Math.max(3, ry)} fill={ink} />
        {open > 0.3 && <circle cx={cx - 6 * kx + look[0] * 8} cy={290 + look[1] * 8} r={5.5} fill="#fff" opacity={0.95} />}
        <path transform={`translate(${cx} ${262 - raise * 14}) rotate(${ang}) scale(${kx} 1)`} d="M-18 4 Q0 -8 18 4" stroke={ink} strokeWidth={7} strokeLinecap="round" fill="none" />
      </g>
    );
  };
  const feet = walk.amt > 0.02 ? [-1, 1].map((s) => {
    const ph = walk.phase * Math.PI * 2 + (s > 0 ? Math.PI : 0);
    return <ellipse key={s} cx={CX + s * 60 + Math.sin(ph) * 26} cy={522 - Math.max(0, Math.cos(ph)) * 18} rx={30} ry={16} fill={edge} opacity={walk.amt} />;
  }) : null;
  return (
    <g transform={`rotate(${headTilt} 300 500)`}>
      <defs>
        <radialGradient id={`${id}-g`} cx={0.45 + turn * 0.08} cy="0.4" r="0.65"><stop offset="0" stopColor={core} /><stop offset="0.55" stopColor={mid} /><stop offset="1" stopColor={edge} /></radialGradient>
      </defs>
      {[260, 230, 205].map((r, i) => <circle key={r} cx={CX} cy={CY} r={r + Math.sin(time * 2 + i) * 6} fill={glow} opacity={0.07 + i * 0.03} />)}
      {new Array(7).fill(0).map((_, i) => {
        const a = time * (0.6 + i * 0.07) + i * 0.9, r = 230 + 25 * Math.sin(time + i);
        const x = CX + Math.cos(a) * r, y = CY + Math.sin(a) * r * 0.8, s = 7 + (i % 3) * 3;
        return <path key={i} d={`M${x} ${y - s} L${x + s * 0.3} ${y - s * 0.3} L${x + s} ${y} L${x + s * 0.3} ${y + s * 0.3} L${x} ${y + s} L${x - s * 0.3} ${y + s * 0.3} L${x - s} ${y} L${x - s * 0.3} ${y - s * 0.3} Z`} fill={core} opacity={0.85} />;
      })}
      {feet}
      <path d={d} fill={`url(#${id}-g)`} stroke={edge} strokeWidth={6} strokeLinejoin="round" />
      {bumps.map((b, i) => b.ext > 0.05 && (
        <g key={i} opacity={b.ext * (1 - shaped)}>
          <circle cx={b.p[0]} cy={b.p[1]} r={30} fill={glow} opacity={0.35} />
          <circle cx={b.p[0]} cy={b.p[1]} r={17} fill={core} stroke={edge} strokeWidth={5} />
        </g>
      ))}
      {amount("globe") > 0 && (
        <g opacity={amount("globe")} stroke={edge} strokeWidth={4} fill="none">
          {[-110, -55, 0, 55, 110].map((o) => <ellipse key={o} cx={CX} cy={CY} rx={Math.abs(Math.cos(time * 0.8 + o / 60)) * 175} ry={175} opacity={0.55} />)}
          {[-110, -55, 0, 55, 110].map((y) => <line key={y} x1={CX - Math.sqrt(175 ** 2 - y ** 2)} x2={CX + Math.sqrt(175 ** 2 - y ** 2)} y1={CY + y} y2={CY + y} opacity={0.55} />)}
        </g>
      )}
      {amount("chart") > 0 && <g opacity={amount("chart")} stroke={edge} strokeWidth={6}><line x1={245} y1={380} x2={245} y2={490} /><line x1={348} y1={260} x2={348} y2={490} /></g>}
      <g transform={`translate(300 ${330 + faceY}) scale(${faceScale}) translate(-300 -330)`}>
        {eye(256 + fx, "L")}
        {eye(344 + fx, "R")}
        <ellipse cx={222 + fx} cy={350} rx={20} ry={11} fill="#ff5f7a" opacity={0.4 * e.blush} />
        <ellipse cx={378 + fx} cy={350} rx={20} ry={11} fill="#ff5f7a" opacity={0.4 * e.blush} />
        <g transform={`translate(${300 + fx * 1.1} 372) scale(${1 - Math.abs(turn) * 0.12} 1)`}>
          <Mouth id={id} v={v} smile={e.smile} w={66} lipWidth={5} c={{ lip: ink, inner: "#5a2400", tongue: "#ff7a59", teeth: "#fffbe8" }} />
        </g>
      </g>
    </g>
  );
};

export const GLIM: Rig = {
  id: "glim", name: "Glim",
  foot: [300, 540], head: [300, 320], chin: [300, 410], chest: [300, 360],
  shoulders: { L: [210, 350], R: [390, 350] }, reach: 230,
  height: 400, stride: 150, bob: 26, lean: 5, hover: 12,
  gesture: {
    rest: (s, sx) => [300 + sx * 90, 400], chin: (s, sx) => [300 + sx * 60, 420], hold: (s, sx) => [300 + sx * 120, 420],
  },
  Body: GlimBody,
};
