import React from "react";
import { noise2D } from "@remotion/noise";
import { Mouth } from "./Mouth";
import { lerpPt, moodColor, taper } from "./rig";
import type { CharProps } from "./Sepi";

// BRAMBLE — a pangolin field historian. Viewbox 600 x 700.
// Palette slots: 0 scales, 1 scale edge, 2 skin, 3 brow/fur
export const BRAMBLE_PALETTES = [
  ["#a77b45", "#6d4b26", "#e6c99c", "#4a3020"],
  ["#b98848", "#76512a", "#f0d2a2", "#4a3020"],
  ["#c4914a", "#7c5528", "#f5d6a6", "#4a3020"],
  ["#9c7a4c", "#654a2a", "#e3c89f", "#4a3020"],
  ["#8f6e45", "#5c4226", "#dcc39b", "#3d2818"],
  ["#9a8a6e", "#62553f", "#e2d2b4", "#4a3a2a"],
];
type Pt = [number, number];
const ARMS: Record<string, { L: [Pt, Pt]; R: [Pt, Pt] }> = {
  rest: { L: [[170, 420], [205, 505]], R: [[430, 420], [395, 505]] },
  point: { L: [[170, 420], [205, 505]], R: [[475, 300], [548, 215]] },
  wave: { L: [[170, 420], [205, 505]], R: [[480, 310], [470, 175]] },
  think: { L: [[185, 430], [272, 330]], R: [[430, 420], [395, 505]] },
  present: { L: [[150, 400], [100, 350]], R: [[450, 400], [500, 350]] },
};
const scaleRows = (y0: number, y1: number, step: number, w: number) => {
  const out: { x: number; y: number; k: number }[] = [];
  let r = 0;
  for (let y = y0; y < y1; y += step, r++) for (let x = 60 + (r % 2) * (w / 2); x < 560; x += w) out.push({ x, y, k: (r + Math.round(x / w)) % 3 });
  return out;
};
const BODY_SCALES = scaleRows(250, 680, 34, 46);
const HEAD_SCALES = scaleRows(92, 170, 24, 32);
const TAIL_SCALES = scaleRows(380, 620, 28, 36);
const BODY = "M300 250 C410 250 445 420 432 520 C425 615 360 655 300 655 C240 655 175 615 168 520 C155 420 190 250 300 250 Z";
const scale = (x: number, y: number, w: number, h: number) => `M${x - w / 2} ${y} Q${x - w / 2} ${y + h * 0.85} ${x} ${y + h} Q${x + w / 2} ${y + h * 0.85} ${x + w / 2} ${y} Z`;

export const Bramble: React.FC<CharProps> = ({ e, v, blink, look, pose, time, talk, id = "bramble" }) => {
  const sc = moodColor(BRAMBLE_PALETTES, e, 0), edge = moodColor(BRAMBLE_PALETTES, e, 1), skin = moodColor(BRAMBLE_PALETTES, e, 2), fur = moodColor(BRAMBLE_PALETTES, e, 3);
  const light = (k: number) => (k === 0 ? sc : k === 1 ? `${sc}` : sc);
  const arm = (side: "L" | "R") => {
    const a = ARMS[pose.from][side], b = ARMS[pose.to][side];
    let c = lerpPt(a[0], b[0], pose.t), tip = lerpPt(a[1], b[1], pose.t);
    const waving = (pose.to === "wave" ? pose.t : 0) + (pose.from === "wave" ? 1 - pose.t : 0);
    if (side === "R" && waving > 0) tip = [tip[0] + Math.sin(time * 8) * 26 * waving, tip[1]];
    const sway = noise2D(`b${side}`, time * 0.5, 0) * 6;
    c = [c[0] + sway, c[1]];
    const base: Pt = side === "L" ? [218, 330] : [382, 330];
    const dir = Math.atan2(tip[1] - c[1], tip[0] - c[0]);
    return { d: taper(base, c, tip, 46, 30), tip, dir };
  };
  const A = [arm("L"), arm("R")];
  const tailSway = noise2D("tail", time * 0.4, 0) * 18;
  const eye = (cx: number, side: "L" | "R") => {
    const rx = 24, ry = 27, cy = 196;
    const open = Math.max(0, e.lid * (1 - blink));
    const lidY = cy - ry + (1 - open) * ry * 2;
    const raise = side === "L" ? e.browL : e.browR;
    const ang = (side === "L" ? 1 : -1) * e.browAngle * 18;
    if (e.squint > 0.7 && e.lid < 0.4) return (
      <g key={side}>
        <path d={`M${cx - rx * 0.8} ${cy + 6} Q${cx} ${cy - ry * 0.7} ${cx + rx * 0.8} ${cy + 6}`} stroke={fur} strokeWidth={6} strokeLinecap="round" fill="none" />
      </g>
    );
    return (
      <g key={side}>
        <defs><clipPath id={`${id}-eye${side}`}><ellipse cx={cx} cy={cy} rx={rx} ry={ry} /></clipPath></defs>
        <ellipse cx={cx} cy={cy} rx={rx} ry={ry} fill="#fffdf6" />
        <g clipPath={`url(#${id}-eye${side})`}>
          <g transform={`translate(${cx + look[0] * 7} ${cy + 3 + look[1] * 6}) scale(${e.pupil})`}>
            <ellipse cx={0} cy={0} rx={14} ry={16} fill="#2a1a12" />
            <circle cx={-5} cy={-6} r={4.5} fill="#fff" />
          </g>
          <rect x={cx - rx - 2} y={cy - ry - 40} width={rx * 2 + 4} height={lidY - (cy - ry - 40)} fill={skin} />
          <rect x={cx - rx - 2} y={cy + ry - e.squint * ry * 0.9} width={rx * 2 + 4} height={ry * 2} fill={skin} />
          <path d={`M${cx - rx} ${lidY} Q${cx} ${lidY + 4} ${cx + rx} ${lidY}`} stroke={fur} strokeWidth={3} fill="none" opacity={open < 0.98 ? 1 : 0} />
        </g>
        <ellipse cx={cx} cy={cy} rx={rx} ry={ry} fill="none" stroke={fur} strokeWidth={3} />
        <g transform={`translate(${cx} ${cy - ry - 14 - raise * 12}) rotate(${ang})`}>
          <path d="M-26 6 Q-14 -10 4 -8 Q18 -7 26 2 Q10 -1 -2 2 Q-14 4 -26 6 Z" fill={fur} transform={side === "R" ? "scale(-1 1)" : undefined} />
        </g>
      </g>
    );
  };
  return (
    <g>
      <defs>
        <clipPath id={`${id}-body`}><path d={BODY} /></clipPath>
        <clipPath id={`${id}-head`}><ellipse cx={300} cy={200} rx={108} ry={104} /></clipPath>
        <clipPath id={`${id}-tail`}><path d={taper([395, 590], [540 + tailSway, 600], [520 + tailSway, 395], 110, 26)} /></clipPath>
      </defs>
      {/* tail */}
      <path d={taper([395, 590], [540 + tailSway, 600], [520 + tailSway, 395], 110, 26)} fill={sc} />
      <g clipPath={`url(#${id}-tail)`}>{TAIL_SCALES.map((s, i) => <path key={i} d={scale(s.x, s.y, 36, 30)} fill={sc} stroke={edge} strokeWidth={3} />)}</g>
      {/* legs */}
      <ellipse cx={245} cy={648} rx={48} ry={30} fill={edge} />
      <ellipse cx={355} cy={648} rx={48} ry={30} fill={edge} />
      {[215, 240, 265, 335, 360, 385].map((x) => <path key={x} d={`M${x} 668 q4 14 -6 22`} stroke="#d9c9a3" strokeWidth={7} strokeLinecap="round" fill="none" />)}
      {/* body + scales */}
      <g transform={`translate(300 650) scale(${1 + talk * 0.01} ${1 - talk * 0.008}) translate(-300 -650)`}>
        <path d={BODY} fill={sc} />
        <g clipPath={`url(#${id}-body)`}>
          {BODY_SCALES.map((s, i) => <path key={i} d={scale(s.x, s.y, 46, 40)} fill={light(s.k)} stroke={edge} strokeWidth={3.5} opacity={s.k === 2 ? 0.92 : 1} />)}
          <ellipse cx={300} cy={490} rx={92} ry={160} fill={skin} />
          {new Array(14).fill(0).map((_, i) => <path key={i} d={`M${245 + (i % 7) * 18} ${400 + Math.floor(i / 7) * 120} q4 12 0 22`} stroke={fur} strokeWidth={2.5} opacity={0.3} fill="none" />)}
        </g>
        {/* satchel */}
        <path d="M392 290 L222 572" stroke="#6b3e26" strokeWidth={20} strokeLinecap="round" />
        <rect x={150} y={548} width={110} height={82} rx={14} fill="#7a4a2c" />
        <path d="M150 562 Q205 600 260 562 L260 548 L150 548 Z" fill="#8f5a36" />
        <circle cx={205} cy={586} r={7} fill="#e0b04a" />
        {/* index card peeking */}
        <rect x={172} y={530} width={52} height={34} rx={3} fill="#fbf4e2" transform="rotate(-8 198 547)" />
      </g>
      {/* arms */}
      {A.map((a, i) => (
        <g key={i}>
          <path d={a.d} fill={sc} stroke={edge} strokeWidth={3} />
          {[-0.5, 0, 0.5].map((o) => {
            const ang = a.dir + o;
            const x = a.tip[0] + Math.cos(ang) * 14, y = a.tip[1] + Math.sin(ang) * 14;
            return <path key={o} d={`M${x} ${y} q${Math.cos(ang) * 22} ${Math.sin(ang) * 22} ${Math.cos(ang + 1.1) * 14 + Math.cos(ang) * 14} ${Math.sin(ang + 1.1) * 14 + Math.sin(ang) * 14}`} stroke="#e4d6b4" strokeWidth={8} strokeLinecap="round" fill="none" />;
          })}
          <circle cx={a.tip[0]} cy={a.tip[1]} r={17} fill={skin} />
        </g>
      ))}
      {/* head */}
      <g transform={`rotate(${noise2D("bh", time * 0.3, 0) * 3} 300 280)`}>
        <ellipse cx={205} cy={186} rx={20} ry={24} fill={edge} />
        <ellipse cx={395} cy={186} rx={20} ry={24} fill={edge} />
        <g transform="translate(408 128) rotate(38)">
          <rect x={-5} y={-48} width={11} height={84} rx={2} fill="#f2c230" />
          <rect x={-5} y={-56} width={11} height={10} rx={2} fill="#e98a9a" />
          <path d="M-5 36 L0.5 52 L6 36 Z" fill="#e8d3b0" />
        </g>
        <ellipse cx={300} cy={200} rx={108} ry={104} fill={skin} />
        <g clipPath={`url(#${id}-head)`}>
          {HEAD_SCALES.map((s, i) => <path key={i} d={scale(s.x, s.y, 32, 28)} fill={sc} stroke={edge} strokeWidth={3} />)}
          <rect x={150} y={60} width={300} height={44} fill={sc} />
        </g>
        <ellipse cx={300} cy={200} rx={108} ry={104} fill="none" stroke={edge} strokeWidth={3} opacity={0.5} />
        {eye(256, "L")}
        {eye(344, "R")}
        <path d="M262 222 Q300 208 338 222 Q346 262 318 286 Q300 294 282 286 Q254 262 262 222 Z" fill={skin} />
        <path d="M262 222 Q300 208 338 222 Q346 262 318 286 Q300 294 282 286 Q254 262 262 222 Z" fill="#ffffff" opacity={0.14} stroke={fur} strokeWidth={2} strokeOpacity={0.25} />
        <ellipse cx={300} cy={280} rx={18} ry={12} fill="#3b2a22" />
        <ellipse cx={294} cy={276} rx={6} ry={3.5} fill="#ffffff" opacity={0.6} />
        <ellipse cx={236} cy={250} rx={18} ry={10} fill="#e9907f" opacity={0.5 * e.blush} />
        <ellipse cx={364} cy={250} rx={18} ry={10} fill="#e9907f" opacity={0.5 * e.blush} />
        <g transform="translate(300 306)">
          <Mouth id={id} v={v} smile={e.smile} w={52} lipWidth={4.5} c={{ lip: fur, inner: "#2a1410", tongue: "#d86a6a", teeth: "#fffaf0" }} />
        </g>
      </g>
    </g>
  );
};

// Signature transition: Bramble rolled into a ball of scales.
export const BrambleBall: React.FC<{ rot: number; id?: string }> = ({ rot, id = "ball" }) => {
  const P = BRAMBLE_PALETTES[0];
  return (
    <g>
      <defs><clipPath id={`${id}-c`}><circle cx={300} cy={420} r={170} /></clipPath></defs>
      <circle cx={300} cy={420} r={170} fill={P[0]} />
      <g clipPath={`url(#${id}-c)`} transform={`rotate(${rot} 300 420)`}>
        {scaleRows(230, 620, 34, 46).map((s, i) => <path key={i} d={scale(s.x, s.y, 46, 40)} fill={P[0]} stroke={P[1]} strokeWidth={3.5} />)}
      </g>
      <circle cx={300} cy={420} r={170} fill="none" stroke={P[1]} strokeWidth={5} />
    </g>
  );
};
