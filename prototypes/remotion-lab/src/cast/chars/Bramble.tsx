import React from "react";
import { noise2D } from "@remotion/noise";
import { Mouth } from "../../mascots/Mouth";
import { moodColor, taper } from "../../mascots/rig";
import { BRAMBLE_PALETTES } from "../../mascots/Bramble";
import { limbCurve, type BodyProps, type Rig } from "../core";

// BRAMBLE v2 — locked concept design on the cast system: free arms, walking legs, 3/4 turn.
const scaleRows = (y0: number, y1: number, step: number, w: number) => {
  const out: { x: number; y: number }[] = [];
  let r = 0;
  for (let y = y0; y < y1; y += step, r++) for (let x = 60 + (r % 2) * (w / 2); x < 560; x += w) out.push({ x, y });
  return out;
};
const BODY_SCALES = scaleRows(250, 680, 34, 46);
const HEAD_SCALES = scaleRows(92, 170, 24, 32);
const TAIL_SCALES = scaleRows(380, 620, 28, 36);
const BODY = "M300 250 C410 250 445 420 432 520 C425 615 360 655 300 655 C240 655 175 615 168 520 C155 420 190 250 300 250 Z";
const scale = (x: number, y: number, w: number, h: number) => `M${x - w / 2} ${y} Q${x - w / 2} ${y + h * 0.85} ${x} ${y + h} Q${x + w / 2} ${y + h * 0.85} ${x + w / 2} ${y} Z`;

const BrambleBody: React.FC<BodyProps> = ({ e, v, blink, look, time, talk, id, hands, walk, turn, headTilt }) => {
  const sc = moodColor(BRAMBLE_PALETTES, e, 0), edge = moodColor(BRAMBLE_PALETTES, e, 1), skin = moodColor(BRAMBLE_PALETTES, e, 2), fur = moodColor(BRAMBLE_PALETTES, e, 3);
  const fx = turn * 30;
  const arm = (side: "L" | "R") => {
    const [b, c, tip] = limbCurve(side === "L" ? [218, 330] : [382, 330], hands[side].p, 210, side);
    const sway = noise2D(`b${side}`, time * 0.5, 0) * 5;
    return { d: taper(b, [c[0] + sway, c[1]], tip, 46, 30), tip, dir: Math.atan2(tip[1] - c[1], tip[0] - c[0]), open: hands[side].open };
  };
  const A = [arm("L"), arm("R")];
  const tailSway = noise2D("tail", time * 0.4, 0) * 18 + Math.sin(walk.phase * Math.PI * 2) * 20 * walk.amt;
  const tail = taper([395, 590], [540 + tailSway, 600], [520 + tailSway, 395], 110, 26);
  const foot = (side: number) => {
    const ph = walk.phase * Math.PI * 2 + (side > 0 ? Math.PI : 0);
    return { x: 300 + side * 55 + Math.sin(ph) * 34 * walk.amt, y: 648 - Math.max(0, Math.cos(ph)) * 22 * walk.amt };
  };
  const eye = (cx: number, side: "L" | "R") => {
    const far = (side === "L" && turn > 0) || (side === "R" && turn < 0);
    const kx = far ? 1 - Math.abs(turn) * 0.3 : 1;
    const rx = 24 * kx, ry = 27, cy = 196;
    const open = Math.max(0, e.lid * (1 - blink));
    const lidY = cy - ry + (1 - open) * ry * 2;
    const raise = side === "L" ? e.browL : e.browR;
    const ang = (side === "L" ? 1 : -1) * e.browAngle * 18;
    if (e.squint > 0.7 && e.lid < 0.4) return <path key={side} d={`M${cx - rx * 0.8} ${cy + 6} Q${cx} ${cy - ry * 0.7} ${cx + rx * 0.8} ${cy + 6}`} stroke={fur} strokeWidth={6} strokeLinecap="round" fill="none" />;
    return (
      <g key={side}>
        <defs><clipPath id={`${id}-eye${side}`}><ellipse cx={cx} cy={cy} rx={rx} ry={ry} /></clipPath></defs>
        <ellipse cx={cx} cy={cy} rx={rx} ry={ry} fill="#fffdf6" />
        <g clipPath={`url(#${id}-eye${side})`}>
          <g transform={`translate(${cx + look[0] * 7 * kx + turn * 4} ${cy + 3 + look[1] * 6}) scale(${e.pupil * kx} ${e.pupil})`}>
            <ellipse cx={0} cy={0} rx={14} ry={16} fill="#2a1a12" />
            <circle cx={-5} cy={-6} r={4.5} fill="#fff" />
          </g>
          <rect x={cx - rx - 2} y={cy - ry - 40} width={rx * 2 + 4} height={lidY - (cy - ry - 40)} fill={skin} />
          <rect x={cx - rx - 2} y={cy + ry - e.squint * ry * 0.9} width={rx * 2 + 4} height={ry * 2} fill={skin} />
          <path d={`M${cx - rx} ${lidY} Q${cx} ${lidY + 4} ${cx + rx} ${lidY}`} stroke={fur} strokeWidth={3} fill="none" opacity={open < 0.98 ? 1 : 0} />
        </g>
        <ellipse cx={cx} cy={cy} rx={rx} ry={ry} fill="none" stroke={fur} strokeWidth={3} />
        <g transform={`translate(${cx} ${cy - ry - 14 - raise * 12}) rotate(${ang}) scale(${kx} 1)`}>
          <path d="M-26 6 Q-14 -10 4 -8 Q18 -7 26 2 Q10 -1 -2 2 Q-14 4 -26 6 Z" fill={fur} transform={side === "R" ? "scale(-1 1)" : undefined} />
        </g>
      </g>
    );
  };
  const snout = `M${262 + fx} 222 Q${300 + fx} 208 ${338 + fx} 222 Q${346 + fx * 1.3} 262 ${318 + fx * 1.3} 286 Q${300 + fx * 1.3} 294 ${282 + fx * 1.3} 286 Q${254 + fx} 262 ${262 + fx} 222 Z`;
  const F = [foot(-1), foot(1)];
  return (
    <g>
      <defs>
        <clipPath id={`${id}-body`}><path d={BODY} /></clipPath>
        <clipPath id={`${id}-head`}><ellipse cx={300} cy={200} rx={108 * (1 - Math.abs(turn) * 0.05)} ry={104} /></clipPath>
        <clipPath id={`${id}-tail`}><path d={tail} /></clipPath>
      </defs>
      <path d={tail} fill={sc} />
      <g clipPath={`url(#${id}-tail)`}>{TAIL_SCALES.map((s, i) => <path key={i} d={scale(s.x, s.y, 36, 30)} fill={sc} stroke={edge} strokeWidth={3} />)}</g>
      {F.map((f, i) => (
        <g key={i}>
          <ellipse cx={f.x} cy={f.y} rx={48} ry={30} fill={edge} />
          {[-30, -5, 20].map((o) => <path key={o} d={`M${f.x + o * (i ? 1 : -1) * -1} ${f.y + 20} q4 14 -6 22`} stroke="#d9c9a3" strokeWidth={7} strokeLinecap="round" fill="none" />)}
        </g>
      ))}
      <g transform={`translate(300 650) scale(${1 + talk * 0.01} ${1 - talk * 0.008}) translate(-300 -650)`}>
        <path d={BODY} fill={sc} />
        <g clipPath={`url(#${id}-body)`}>
          {BODY_SCALES.map((s, i) => <path key={i} d={scale(s.x + turn * 10, s.y, 46, 40)} fill={sc} stroke={edge} strokeWidth={3.5} />)}
          <ellipse cx={300 + turn * 26} cy={490} rx={92} ry={160} fill={skin} />
        </g>
        <path d="M392 290 L222 572" stroke="#6b3e26" strokeWidth={20} strokeLinecap="round" />
        <rect x={150} y={548} width={110} height={82} rx={14} fill="#7a4a2c" />
        <path d="M150 562 Q205 600 260 562 L260 548 L150 548 Z" fill="#8f5a36" />
        <circle cx={205} cy={586} r={7} fill="#e0b04a" />
        <rect x={172} y={530} width={52} height={34} rx={3} fill="#fbf4e2" transform="rotate(-8 198 547)" />
      </g>
      <g transform={`rotate(${noise2D("bh", time * 0.3, 0) * 3 + headTilt} 300 280)`}>
        <ellipse cx={205 + fx * 0.5} cy={186} rx={20} ry={24} fill={edge} />
        <ellipse cx={395 + fx * 0.5} cy={186} rx={20} ry={24} fill={edge} />
        <g transform="translate(408 128) rotate(38)">
          <rect x={-5} y={-48} width={11} height={84} rx={2} fill="#f2c230" />
          <rect x={-5} y={-56} width={11} height={10} rx={2} fill="#e98a9a" />
          <path d="M-5 36 L0.5 52 L6 36 Z" fill="#e8d3b0" />
        </g>
        <ellipse cx={300} cy={200} rx={108 * (1 - Math.abs(turn) * 0.05)} ry={104} fill={skin} />
        <g clipPath={`url(#${id}-head)`}>
          {HEAD_SCALES.map((s, i) => <path key={i} d={scale(s.x + turn * 12, s.y, 32, 28)} fill={sc} stroke={edge} strokeWidth={3} />)}
          <rect x={150} y={60} width={300} height={44} fill={sc} />
        </g>
        <ellipse cx={300} cy={200} rx={108} ry={104} fill="none" stroke={edge} strokeWidth={3} opacity={0.5} />
        {eye(256 + fx, "L")}
        {eye(344 + fx, "R")}
        <path d={snout} fill={skin} />
        <path d={snout} fill="#ffffff" opacity={0.14} stroke={fur} strokeWidth={2} strokeOpacity={0.25} />
        <ellipse cx={300 + fx * 1.3} cy={280} rx={18} ry={12} fill="#3b2a22" />
        <ellipse cx={294 + fx * 1.3} cy={276} rx={6} ry={3.5} fill="#ffffff" opacity={0.6} />
        <ellipse cx={236 + fx} cy={250} rx={18} ry={10} fill="#e9907f" opacity={0.5 * e.blush} />
        <ellipse cx={364 + fx} cy={250} rx={18} ry={10} fill="#e9907f" opacity={0.5 * e.blush} />
        <g transform={`translate(${300 + fx * 1.2} 306) scale(${1 - Math.abs(turn) * 0.12} 1)`}>
          <Mouth id={id} v={v} smile={e.smile} w={52} lipWidth={4.5} c={{ lip: fur, inner: "#2a1410", tongue: "#d86a6a", teeth: "#fffaf0" }} />
        </g>
      </g>
      {A.map((a, i) => (
        <g key={i}>
          <path d={a.d} fill={sc} stroke={edge} strokeWidth={3} />
          {[-0.5, 0, 0.5].map((o) => {
            const spread = 0.4 + a.open * 0.8;
            const ang = a.dir + o * spread;
            const x = a.tip[0] + Math.cos(ang) * 14, y = a.tip[1] + Math.sin(ang) * 14;
            return <path key={o} d={`M${x} ${y} q${Math.cos(ang) * 22} ${Math.sin(ang) * 22} ${Math.cos(ang + 1.1) * 14 + Math.cos(ang) * 14} ${Math.sin(ang + 1.1) * 14 + Math.sin(ang) * 14}`} stroke="#e4d6b4" strokeWidth={8} strokeLinecap="round" fill="none" />;
          })}
          <circle cx={a.tip[0]} cy={a.tip[1]} r={17} fill={skin} />
        </g>
      ))}
    </g>
  );
};

export const BRAMBLE: Rig = {
  id: "bramble", name: "Bramble",
  foot: [300, 678], head: [300, 205], chin: [300, 300], chest: [300, 400],
  shoulders: { L: [218, 330], R: [382, 330] }, reach: 205,
  height: 590, stride: 170, bob: 12, lean: 3, hover: 0,
  gesture: { chin: (s, sx) => [300 + sx * 40, 318], rest: (s, sx) => [300 + sx * 100, 500] },
  Body: BrambleBody,
};
