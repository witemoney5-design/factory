import React from "react";
import { random } from "remotion";
import { noise2D } from "@remotion/noise";
import { Mouth } from "../../mascots/Mouth";
import { moodColor, taper } from "../../mascots/rig";
import { SEPI_PALETTES } from "../../mascots/Sepi";
import { limbCurve, type BodyProps, type Rig } from "../core";

// SEPI v2 — same locked design as the concept sheet, now driven by the cast system:
// hands go anywhere (tentacles), walks on its lower arms, three-quarter turn, head tilt.
const SPOTS = new Array(26).fill(0).map((_, i) => {
  const a = random(`sp-a${i}`) * Math.PI * 2, r = Math.sqrt(random(`sp-r${i}`));
  return { x: 300 + Math.cos(a) * r * 145, y: 250 + Math.sin(a) * r * 140, r: 5 + random(`sp-s${i}`) * 9 };
}).filter((s) => !(s.y > 255 && s.y < 350 && Math.abs(s.x - 300) < 110) && !(s.y > 360 && Math.abs(s.x - 300) < 60));

const SepiBody: React.FC<BodyProps> = ({ e, v, blink, look, time, talk, id, hands, walk, turn, headTilt }) => {
  const body = moodColor(SEPI_PALETTES, e, 0), spot = moodColor(SEPI_PALETTES, e, 1), fin = moodColor(SEPI_PALETTES, e, 2), brow = moodColor(SEPI_PALETTES, e, 3);
  const excite = e.moodTo === 2 ? e.moodT : e.moodFrom === 2 ? 1 - e.moodT : 0;
  const fx = turn * 34; // face shift for three-quarter view
  const fins: string[] = [];
  for (let i = 0; i <= 120; i++) {
    const th = -Math.PI * 0.04 - (i / 120) * Math.PI * 1.08;
    const wave = 7 * Math.sin(i * 0.32 + time * (5 + walk.amt * 6)) + 3 * Math.sin(i * 0.13 - time * 2);
    fins.push(`${(300 + Math.cos(th) * (186 + wave) * (1 - Math.abs(turn) * 0.06)).toFixed(1)},${(300 + Math.sin(th) * (196 + wave)).toFixed(1)}`);
  }
  const finPath = `M${fins.join(" L")} L300,330 Z`;
  const tent = (side: "L" | "R") => {
    const [b, c, tip] = limbCurve(side === "L" ? [244, 452] : [356, 452], hands[side].p, 245, side);
    const sway = noise2D(`t${side}`, time * 0.6, 0) * 10;
    return { d: taper(b, [c[0] + sway, c[1] + sway * 0.5], tip, 26, 12), tip, dir: Math.atan2(tip[1] - c[1], tip[0] - c[0]) };
  };
  const L = tent("L"), R = tent("R");
  // eight short arms: drift when idle, step in pairs when walking (Sepi "walks" on its arms)
  const arms = new Array(8).fill(0).map((_, i) => {
    const bx = 232 + i * 19.5, ln = 55 + Math.sin((i / 7) * Math.PI) * 35;
    const step = Math.sin(walk.phase * Math.PI * 2 + (i % 2) * Math.PI);
    const sw = noise2D(`arm${i}`, time * 0.9, i) * 18 * (1 - walk.amt) + (i - 3.5) * 6 + step * 26 * walk.amt;
    const lift = Math.max(0, step) * 16 * walk.amt;
    return taper([bx, 445], [bx + sw * 0.5 + (i - 3.5) * 4, 445 + ln * 0.55 - lift], [bx + sw + (i - 3.5) * 9, 445 + ln - lift], 22, 6);
  });
  const eye = (cx: number, side: "L" | "R") => {
    const far = (side === "L" && turn > 0) || (side === "R" && turn < 0);
    const kx = far ? 1 - Math.abs(turn) * 0.28 : 1;
    const rx = 46 * kx, ry = 42, cy = 300;
    const open = Math.max(0, Math.min(1, e.lid * 1.18) * (1 - blink));
    const lidY = cy - ry + (1 - open) * ry * 2;
    const sq = cy + ry - e.squint * ry * 0.9;
    const raise = side === "L" ? e.browL : e.browR;
    const ang = (side === "L" ? 1 : -1) * e.browAngle * 16;
    if (e.squint > 0.7 && e.lid < 0.4) return (
      <g key={side}>
        <path d={`M${cx - rx * 0.75} ${cy + 8} Q${cx} ${cy - ry * 0.7} ${cx + rx * 0.75} ${cy + 8}`} stroke={brow} strokeWidth={9} strokeLinecap="round" fill="none" />
        <g transform={`translate(${cx} ${cy - ry - 20 - raise * 18}) rotate(${ang})`}><rect x={-30 * kx} y={-6} width={60 * kx} height={12} rx={6} fill={brow} /></g>
      </g>
    );
    return (
      <g key={side}>
        <defs><clipPath id={`${id}-eye${side}`}><ellipse cx={cx} cy={cy} rx={rx} ry={ry} /></clipPath></defs>
        <ellipse cx={cx} cy={cy} rx={rx + 5} ry={ry + 5} fill={brow} opacity={0.35} />
        <ellipse cx={cx} cy={cy} rx={rx} ry={ry} fill="#fffaf2" />
        <g clipPath={`url(#${id}-eye${side})`}>
          <g transform={`translate(${cx + look[0] * 12 * kx + turn * 6} ${cy + 4 + look[1] * 9}) scale(${e.pupil * kx} ${e.pupil})`}>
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
        <g transform={`translate(${cx} ${cy - ry - 20 - raise * 18}) rotate(${ang})`}><rect x={-30 * kx} y={-6} width={60 * kx} height={12} rx={6} fill={brow} /></g>
      </g>
    );
  };
  const club = (h: { tip: [number, number]; dir: number }, open: number) => (
    <g transform={`translate(${h.tip[0]} ${h.tip[1]}) rotate(${(h.dir * 180) / Math.PI})`}>
      <ellipse cx={4} cy={0} rx={14 + open * 5} ry={10 + open * 4} fill={body} />
      {open > 0.6 && [-1, 0, 1].map((k) => <ellipse key={k} cx={18} cy={k * 7} rx={7} ry={3.5} fill={body} />)}
    </g>
  );
  const mantleRx = 168 * (1 - Math.abs(turn) * 0.05);
  return (
    <g>
      <defs>
        <radialGradient id={`${id}-shine`} cx={0.35 + turn * 0.1} cy="0.25" r="0.75"><stop offset="0" stopColor="#ffffff" stopOpacity="0.45" /><stop offset="0.5" stopColor="#ffffff" stopOpacity="0" /></radialGradient>
        <clipPath id={`${id}-mantle`}><ellipse cx={300} cy={300} rx={mantleRx} ry={172} /></clipPath>
      </defs>
      <path d={finPath} fill={fin} opacity={0.85} />
      {arms.map((d, i) => <path key={i} d={d} fill={spot} opacity={0.95} />)}
      <g transform={`rotate(${headTilt} 300 450) translate(300 300) scale(${1 + talk * 0.015} ${1 - talk * 0.012}) translate(-300 -300)`}>
        <ellipse cx={300} cy={300} rx={mantleRx} ry={172} fill={body} />
        <g clipPath={`url(#${id}-mantle)`}>
          {SPOTS.map((s, i) => <circle key={i} cx={s.x + turn * 14} cy={s.y} r={s.r * (1 + 0.15 * Math.sin(time * 3 + i))} fill={spot} opacity={0.5} />)}
          {excite > 0 && new Array(7).fill(0).map((_, i) => <rect key={i} x={100} y={((i * 70 + time * 260) % 490) + 60} width={400} height={22} fill={spot} opacity={0.35 * excite} transform="rotate(-12 300 300)" />)}
          <ellipse cx={300} cy={300} rx={mantleRx} ry={172} fill={`url(#${id}-shine)`} />
        </g>
        {eye(234 + fx, "L")}
        {eye(366 + fx, "R")}
        <ellipse cx={205 + fx * 1.1} cy={372} rx={24} ry={13} fill="#ff6b8b" opacity={0.45 * e.blush} />
        <ellipse cx={395 + fx * 1.1} cy={372} rx={24} ry={13} fill="#ff6b8b" opacity={0.45 * e.blush} />
        <g transform={`translate(${300 + fx * 1.15} 392) scale(${1 - Math.abs(turn) * 0.12} 1)`}>
          <Mouth id={id} v={v} smile={e.smile} w={74} c={{ lip: brow, inner: "#3a1020", tongue: "#ef6f84", teeth: "#fff8ee" }} />
        </g>
      </g>
      <path d={L.d} fill={spot} />
      <path d={R.d} fill={spot} />
      {club(L, hands.L.open)}
      {club(R, hands.R.open)}
    </g>
  );
};

export const SEPI: Rig = {
  id: "sepi", name: "Sepi",
  foot: [300, 545], head: [300, 310], chin: [300, 420], chest: [300, 440],
  shoulders: { L: [244, 452], R: [356, 452] }, reach: 235,
  height: 460, stride: 140, bob: 10, lean: 4, hover: 9,
  gesture: { chin: (s, sx) => [300 + sx * 70, 470], rest: (s, sx) => [300 + sx * 120, 560], hold: (s, sx) => [300 + sx * 60, 500], cheer: (s, sx) => [300 + sx * 250, 170], wave: (s, sx) => [300 + sx * 240, 230] },
  Body: SepiBody,
};
