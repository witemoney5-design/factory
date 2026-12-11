import React from "react";
import { random } from "remotion";
import { noise2D } from "@remotion/noise";
import { Mouth } from "./Mouth";
import { lerpPt, moodColor, taper, type Viseme } from "./rig";

// SEPI — a cuttlefish science host. Viewbox 600 x 700, origin top-left.
// Palette slots: 0 body, 1 spots, 2 fin, 3 brow marks
export const SEPI_PALETTES = [
  ["#f4a07f", "#d8665a", "#ffd2b8", "#8a3d3a"], // 0 neutral: coral
  ["#ffb36e", "#ef7a45", "#ffe0a8", "#8f4520"], // 1 happy: apricot
  ["#ff7fae", "#ffd23f", "#ffc2dc", "#8c2453"], // 2 excited: pink + gold
  ["#62c4c6", "#2e8c9a", "#bff0ec", "#1f5a63"], // 3 curious: teal
  ["#9a7cc9", "#644a9c", "#d8c8f2", "#3d2a66"], // 4 skeptical: violet
  ["#e7d8c8", "#b9a593", "#f5ece2", "#6e5d50"], // 5 worried: pale
];
export type SepiPose = "rest" | "point" | "wave" | "think" | "present";
type Pt = [number, number];
const TENT: Record<SepiPose, { L: [Pt, Pt]; R: [Pt, Pt] }> = {
  rest: { L: [[185, 540], [210, 625]], R: [[415, 540], [390, 625]] },
  point: { L: [[185, 540], [210, 625]], R: [[480, 430], [575, 330]] },
  wave: { L: [[185, 540], [210, 625]], R: [[470, 400], [480, 250]] },
  think: { L: [[170, 470], [262, 432]], R: [[415, 540], [390, 625]] },
  present: { L: [[140, 480], [70, 400]], R: [[460, 480], [530, 400]] },
};
const SPOTS = new Array(26).fill(0).map((_, i) => {
  const a = random(`sp-a${i}`) * Math.PI * 2, r = Math.sqrt(random(`sp-r${i}`));
  return { x: 300 + Math.cos(a) * r * 145, y: 250 + Math.sin(a) * r * 140, r: 5 + random(`sp-s${i}`) * 9 };
}).filter((s) => !(s.y > 255 && s.y < 350 && Math.abs(s.x - 300) < 110) && !(s.y > 360 && Math.abs(s.x - 300) < 60));

export type CharProps = { e: ReturnType<typeof import("./rig").exprAt>; v: Viseme; blink: number; look: Pt; pose: { from: string; to: string; t: number }; time: number; talk: number; id?: string; morph?: { from: string; to: string; t: number } };

export const Sepi: React.FC<CharProps> = ({ e, v, blink, look, pose, time, talk, id = "sepi" }) => {
  const body = moodColor(SEPI_PALETTES, e, 0), spot = moodColor(SEPI_PALETTES, e, 1), fin = moodColor(SEPI_PALETTES, e, 2), brow = moodColor(SEPI_PALETTES, e, 3);
  const excite = e.moodTo === 2 ? e.moodT : e.moodFrom === 2 ? 1 - e.moodT : 0;
  // fin ruffle around the mantle
  const fins: string[] = [];
  for (let i = 0; i <= 120; i++) {
    const th = -Math.PI * 0.04 - (i / 120) * Math.PI * 1.08; // from right-bottom over top to left-bottom
    const wave = 7 * Math.sin(i * 0.32 + time * 5) + 3 * Math.sin(i * 0.13 - time * 2);
    const rx = 186 + wave, ry = 196 + wave;
    fins.push(`${(300 + Math.cos(th) * rx).toFixed(1)},${(300 + Math.sin(th) * ry).toFixed(1)}`);
  }
  const finPath = `M${fins.join(" L")} L300,330 Z`;
  const T = (side: "L" | "R") => {
    const a = TENT[pose.from as SepiPose][side], b = TENT[pose.to as SepiPose][side];
    let c = lerpPt(a[0], b[0], pose.t), tip = lerpPt(a[1], b[1], pose.t);
    const waving = (pose.to === "wave" ? pose.t : 0) + (pose.from === "wave" ? 1 - pose.t : 0);
    if (side === "R" && waving > 0) tip = [tip[0] + Math.sin(time * 9) * 30 * waving, tip[1] + Math.cos(time * 9) * 8 * waving];
    const sway = noise2D(`t${side}`, time * 0.6, 0) * 14;
    c = [c[0] + sway, c[1] + sway * 0.5];
    tip = [tip[0] + sway * 0.6, tip[1]];
    const base: Pt = side === "L" ? [240, 455] : [360, 455];
    return { d: taper(base, c, tip, 26, 12), tip };
  };
  const L = T("L"), R = T("R");
  const arms = new Array(8).fill(0).map((_, i) => {
    const bx = 232 + i * 19.5, len = 55 + Math.sin((i / 7) * Math.PI) * 35;
    const sw = noise2D(`arm${i}`, time * 0.9, i) * 18 + (i - 3.5) * 6;
    return taper([bx, 445], [bx + sw * 0.5 + (i - 3.5) * 4, 445 + len * 0.55], [bx + sw + (i - 3.5) * 9, 445 + len], 22, 6);
  });
  const eye = (cx: number, side: "L" | "R") => {
    const rx = 46, ry = 42, cy = 300;
    const open = Math.max(0, Math.min(1, e.lid * 1.18) * (1 - blink));
    const lidY = cy - ry + (1 - open) * ry * 2;
    const sq = cy + ry - e.squint * ry * 0.9;
    const p = e.pupil;
    const raise = side === "L" ? e.browL : e.browR;
    const ang = (side === "L" ? 1 : -1) * e.browAngle * 16;
    if (e.squint > 0.7 && e.lid < 0.4) return (
      <g key={side}>
        <path d={`M${cx - rx * 0.75} ${cy + 8} Q${cx} ${cy - ry * 0.7} ${cx + rx * 0.75} ${cy + 8}`} stroke={brow} strokeWidth={9} strokeLinecap="round" fill="none" />
        <g transform={`translate(${cx} ${cy - ry - 20 - raise * 18}) rotate(${ang})`}><rect x={-30} y={-6} width={60} height={12} rx={6} fill={brow} /></g>
      </g>
    );
    return (
      <g key={side}>
        <defs><clipPath id={`${id}-eye${side}`}><ellipse cx={cx} cy={cy} rx={rx} ry={ry} /></clipPath></defs>
        <ellipse cx={cx} cy={cy} rx={rx + 5} ry={ry + 5} fill={brow} opacity={0.35} />
        <ellipse cx={cx} cy={cy} rx={rx} ry={ry} fill="#fffaf2" />
        <g clipPath={`url(#${id}-eye${side})`}>
          <g transform={`translate(${cx + look[0] * 12} ${cy + 4 + look[1] * 9}) scale(${p})`}>
            <ellipse cx={0} cy={2} rx={27} ry={22} fill="#e8c46a" />
            <path d="M-20,-6 Q-11,14 0,2 Q11,14 20,-6" fill="none" stroke="#1d1420" strokeWidth={10} strokeLinecap="round" strokeLinejoin="round" />
            <circle cx={-10} cy={-11} r={6} fill="#fff" />
            <circle cx={9} cy={-7} r={2.6} fill="#fff" />
          </g>
          <rect x={cx - rx - 2} y={cy - ry - 60} width={rx * 2 + 4} height={lidY - (cy - ry - 60)} fill={body} />
          <path d={`M${cx - rx} ${lidY} Q${cx} ${lidY + 6} ${cx + rx} ${lidY}`} stroke={brow} strokeWidth={4} fill="none" opacity={open < 0.75 ? 1 : 0} />
          <rect x={cx - rx - 2} y={sq} width={rx * 2 + 4} height={ry * 2} fill={body} />
        </g>
        <ellipse cx={cx} cy={cy} rx={rx} ry={ry} fill="none" stroke={brow} strokeWidth={3} opacity={0.6} />
        <g transform={`translate(${cx} ${cy - ry - 20 - raise * 18}) rotate(${ang})`}>
          <rect x={-30} y={-6} width={60} height={12} rx={6} fill={brow} />
        </g>
      </g>
    );
  };
  return (
    <g>
      <defs>
        <radialGradient id={`${id}-shine`} cx="0.35" cy="0.25" r="0.75"><stop offset="0" stopColor="#ffffff" stopOpacity="0.45" /><stop offset="0.5" stopColor="#ffffff" stopOpacity="0" /></radialGradient>
        <clipPath id={`${id}-mantle`}><ellipse cx={300} cy={300} rx={168} ry={172} /></clipPath>
      </defs>
      <path d={finPath} fill={fin} opacity={0.85} />
      {arms.map((d, i) => <path key={i} d={d} fill={spot} opacity={0.95} />)}
      <path d={L.d} fill={spot} />
      <path d={R.d} fill={spot} />
      <ellipse cx={L.tip[0]} cy={L.tip[1]} rx={13} ry={10} fill={body} />
      <ellipse cx={R.tip[0]} cy={R.tip[1]} rx={13} ry={10} fill={body} />
      <g transform={`translate(300 300) scale(${1 + talk * 0.015} ${1 - talk * 0.012}) translate(-300 -300)`}>
        <ellipse cx={300} cy={300} rx={168} ry={172} fill={body} />
        <g clipPath={`url(#${id}-mantle)`}>
          {SPOTS.map((s, i) => <circle key={i} cx={s.x} cy={s.y} r={s.r * (1 + 0.15 * Math.sin(time * 3 + i))} fill={spot} opacity={0.5} />)}
          {excite > 0 && new Array(7).fill(0).map((_, i) => <rect key={i} x={100} y={((i * 70 + time * 260) % 490) + 60} width={400} height={22} fill={spot} opacity={0.35 * excite} transform="rotate(-12 300 300)" />)}
          <ellipse cx={300} cy={300} rx={168} ry={172} fill={`url(#${id}-shine)`} />
        </g>
        {eye(234, "L")}
        {eye(366, "R")}
        <ellipse cx={205} cy={372} rx={24} ry={13} fill="#ff6b8b" opacity={0.45 * e.blush} />
        <ellipse cx={395} cy={372} rx={24} ry={13} fill="#ff6b8b" opacity={0.45 * e.blush} />
        <g transform="translate(300 392)">
          <Mouth id={id} v={v} smile={e.smile} w={74} c={{ lip: brow, inner: "#3a1020", tongue: "#ef6f84", teeth: "#fff8ee" }} />
        </g>
      </g>
    </g>
  );
};
