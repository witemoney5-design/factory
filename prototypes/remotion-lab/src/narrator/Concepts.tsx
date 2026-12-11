// Narrator concepts v2: original characters in the owner's reference style (anime cel shading,
// black / green / white palette, model-sheet layout). Style only: no design is taken from the reference.
import React from "react";
import { AbsoluteFill } from "remotion";
import { family } from "../styles/fonts";

export type Expr = "neutral" | "smile" | "curious" | "scared" | "sad" | "surprised";
export type ConceptId = "keeper" | "archivist" | "host";
const INK = "#1b1b21", SKIN = "#f7dcc4", SKIN_S = "#e8b999", HAIR = "#17181d", HAIR_HI = "#3b3e4a";
const G1 = "#1f4d34", G2 = "#2f7a4c", G3 = "#5fbf7f", G4 = "#a9e3b8", WHITE = "#f7f8fa", WHITE_S = "#d6dce5";
const ln = { stroke: INK, strokeWidth: 3, strokeLinejoin: "round" as const, strokeLinecap: "round" as const };

// ---------- face ----------
const EXPR: Record<Expr, { brow: number; browY: number; open: number; pupil: number; mouth: string; mouthFill?: string; blush?: number; gloom?: number; sweat?: number }> = {
  neutral: { brow: 0, browY: 0, open: 1, pupil: 1, mouth: "M-10,88 Q0,91 10,88" },
  smile: { brow: -4, browY: -3, open: 0.82, pupil: 1, mouth: "M-17,82 Q0,100 17,82 Q0,90 -17,82 Z", mouthFill: "#7a2e2e", blush: 1 },
  curious: { brow: 6, browY: 2, open: 0.9, pupil: 1, mouth: "M-13,90 Q4,93 16,82" },
  scared: { brow: -16, browY: -6, open: 1.12, pupil: 0.55, mouth: "M-11,96 Q-6,84 0,92 Q6,84 11,96 Q0,104 -11,96 Z", mouthFill: "#5a1f22", gloom: 1, sweat: 1 },
  sad: { brow: -14, browY: 0, open: 0.7, pupil: 0.95, mouth: "M-12,94 Q0,86 12,94" },
  surprised: { brow: -8, browY: -10, open: 1.18, pupil: 0.7, mouth: "M0,82 C14,82 14,106 0,106 C-14,106 -14,82 0,82 Z", mouthFill: "#5a1f22" },
};

const Eye: React.FC<{ uid: string; e: (typeof EXPR)[Expr]; side: 1 | -1 }> = ({ uid, e, side }) => {
  const o = e.open;
  const sclera = `M-28,0 C-22,${-24 * o} 14,${-28 * o} 24,${-8 * o} C24,${8 * o} 12,${22 * o} -4,${22 * o} C-18,${22 * o} -26,${12 * o} -28,0 Z`;
  return (
    <g transform={`translate(${-44 * side},12) scale(${side},1)`}>
      <clipPath id={`${uid}${side}`}><path d={sclera} /></clipPath>
      <path d={sclera} fill="#fff" />
      <g clipPath={`url(#${uid}${side})`}>
        <ellipse cx={-1} cy={3} rx={17} ry={23} fill={`url(#${uid}iris)`} />
        <ellipse cx={-1} cy={4} rx={8 * e.pupil} ry={11 * e.pupil} fill="#0c2416" />
        <path d={`M-28,${-30 * o} L28,${-30 * o} L28,${-14 * o} Q0,${-4 * o} -28,${-10 * o} Z`} fill="#000" opacity={0.18} />
        <circle cx={-8 * side} cy={-7} r={5.5} fill="#fff" />
        <circle cx={6 * side} cy={11} r={2.6} fill="#fff" />
      </g>
      <path d={`M-31,2 C-23,${-26 * o} 13,${-31 * o} 25,${-9 * o}`} fill="none" {...ln} strokeWidth={6.5} />
      <path d="M-31,2 L-37,7" {...ln} strokeWidth={4} />
      <path d={`M-20,${20 * o} Q-4,${25 * o} 12,${19 * o}`} fill="none" {...ln} strokeWidth={2.2} />
      <g transform={`translate(0,${-40 + e.browY}) rotate(${e.brow})`}>
        <path d="M-26,2 Q-6,-8 20,0 Q-4,-3 -26,2 Z" fill={INK} stroke={INK} strokeWidth={3} strokeLinejoin="round" />
      </g>
    </g>
  );
};

const Face: React.FC<{ uid: string; expr: Expr }> = ({ uid, expr }) => {
  const e = EXPR[expr];
  return (
    <g>
      <defs>
        <linearGradient id={`${uid}iris`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={G1} /><stop offset="0.6" stopColor={G2} /><stop offset="1" stopColor={G3} /></linearGradient>
      </defs>
      <path d="M-26,105 L-28,178 L28,178 L26,105 Z" fill={SKIN} {...ln} />
      <path d="M-27,112 Q0,146 27,112 L27,140 Q0,156 -27,140 Z" fill={SKIN_S} />
      <path d="M-90,-2 C-110,-8 -112,32 -86,42 Z" fill={SKIN} {...ln} />
      <path d="M90,-2 C110,-8 112,32 86,42 Z" fill={SKIN} {...ln} />
      <path d="M-92,-70 L-92,8 C-90,58 -60,98 -12,124 Q0,131 12,124 C60,98 90,58 92,8 L92,-70 Z" fill={SKIN} {...ln} />
      <path d="M40,105 C70,80 86,50 90,10 L92,-40 C80,20 70,70 40,105 Z" fill={SKIN_S} />
      {e.blush && <><ellipse cx={-50} cy={52} rx={18} ry={7} fill="#f08f8f" opacity={0.45} /><ellipse cx={50} cy={52} rx={18} ry={7} fill="#f08f8f" opacity={0.45} /></>}
      {e.gloom && <g opacity={0.5}>{[-50, -30, -10, 10, 30, 50].map((x) => <line key={x} x1={x} y1={-60} x2={x} y2={-20 - Math.abs(x) * 0.2} stroke="#5a6fb0" strokeWidth={3} />)}</g>}
      <Eye uid={uid} e={e} side={1} />
      <Eye uid={uid} e={e} side={-1} />
      <path d="M2,50 L-3,60 L4,61" fill="none" {...ln} strokeWidth={2.2} />
      <path d={e.mouth} fill={e.mouthFill ?? "none"} {...ln} strokeWidth={2.8} />
      {e.sweat && <path d="M86,-30 C80,-16 78,-6 86,-2 C94,-6 92,-16 86,-30 Z" fill="#cfe6ff" {...ln} strokeWidth={2} />}
    </g>
  );
};

// ---------- hair (back layer, front layer) per concept ----------
const HAIRS: Record<ConceptId, { back: React.ReactNode; front: React.ReactNode }> = {
  // long side-swept fringe over one eye, jaw-length side locks, low tail; one green streak
  keeper: {
    back: (
      <g>
        <path d="M60,80 C120,110 132,200 106,290 L96,220 L84,262 C92,180 78,130 46,100 Z" fill={HAIR} {...ln} />
        <path d="M-116,-30 C-124,-150 -40,-196 14,-192 C96,-186 128,-120 116,-30 L118,70 L100,40 L102,110 L84,60 L-84,60 L-102,110 L-100,40 L-118,70 Z" fill={HAIR} {...ln} />
      </g>
    ),
    front: (
      <g>
        <path d="M-98,-36 C-112,24 -108,84 -86,128 L-80,62 C-76,30 -82,0 -88,-30 Z" fill={HAIR} {...ln} />
        <path d="M98,-36 C112,24 108,84 86,128 L80,62 C76,30 82,0 88,-30 Z" fill={HAIR} {...ln} />
        <path d="M104,-96 C66,-160 -64,-156 -104,-64 C-112,-30 -104,12 -94,46 L-80,-6 C-72,22 -60,40 -40,52 L-46,0 C-28,-24 4,-36 30,-46 L38,-16 C56,-38 70,-52 86,-60 L94,-20 C104,-50 108,-78 104,-96 Z" fill={HAIR} {...ln} />
        <path d="M-36,-118 C-70,-96 -86,-54 -80,-6 L-62,-58 C-56,-84 -48,-102 -36,-118 Z" fill={G3} {...ln} strokeWidth={2} />
        <path d="M-70,-112 C-30,-140 30,-140 70,-116" fill="none" stroke={HAIR_HI} strokeWidth={9} strokeLinecap="round" />
      </g>
    ),
  },
  // soft rounded bob with a green under-layer, round glasses
  archivist: {
    back: (
      <g>
        <path d="M-118,10 C-122,50 -116,90 -104,112 C-90,96 -70,104 -60,90 L60,90 C70,104 90,96 104,112 C116,90 122,50 118,10 Z" fill={G2} {...ln} />
        <path d="M-116,-20 C-126,-140 -40,-186 0,-186 C40,-186 126,-140 116,-20 C118,30 112,64 100,80 C88,66 72,74 62,62 L-62,62 C-72,74 -88,66 -100,80 C-112,64 -118,30 -116,-20 Z" fill={HAIR} />
      </g>
    ),
    front: (
      <g>
        <path d="M-104,-60 C-100,-150 100,-150 104,-60 C106,-36 102,-20 98,-8 C90,-30 80,-40 66,-44 C62,-30 54,-22 44,-18 C40,-34 30,-44 18,-48 C12,-30 2,-22 -10,-18 C-14,-34 -24,-44 -38,-48 C-42,-32 -52,-24 -64,-22 C-70,-34 -80,-40 -92,-38 C-96,-30 -100,-20 -102,-8 Z" fill={HAIR} {...ln} />
        <path d="M-60,-110 C-20,-132 30,-132 64,-112" fill="none" stroke={HAIR_HI} strokeWidth={9} strokeLinecap="round" />
        <g fill="none" stroke="#2b2b33" strokeWidth={3.5}>
          <circle cx={-44} cy={14} r={34} /><circle cx={44} cy={14} r={34} />
          <path d="M-10,8 Q0,2 10,8" /><path d="M-78,8 L-92,0" /><path d="M78,8 L92,0" />
        </g>
        <path d="M-66,-2 L-52,-14 M-60,8 L-42,-8" stroke="#fff" strokeWidth={3} opacity={0.8} />
        <path d="M22,-2 L36,-14 M28,8 L46,-8" stroke="#fff" strokeWidth={3} opacity={0.8} />
      </g>
    ),
  },
  // short undercut, one swept quiff that falls back, green tips; no radial spikes
  host: {
    back: (
      <g>
        <path d="M-100,-20 C-108,-120 -40,-176 10,-176 C80,-176 118,-120 104,-20 L96,30 L-94,30 Z" fill={HAIR} {...ln} />
      </g>
    ),
    front: (
      <g>
        <path d="M-92,-40 C-96,-10 -94,10 -90,20 C-80,0 -80,-20 -82,-40 Z M92,-40 C96,-10 94,10 90,20 C80,0 80,-20 82,-40 Z" fill="#3a3d47" {...ln} strokeWidth={2} />
        <path d="M-96,-56 C-116,-150 -10,-214 98,-178 C140,-164 150,-128 128,-100 C112,-120 82,-126 50,-118 C70,-104 84,-86 90,-66 C60,-90 20,-100 -10,-98 C-40,-96 -70,-80 -96,-56 Z" fill={HAIR} {...ln} />
        <path d="M98,-178 C140,-164 150,-128 128,-100 C120,-112 108,-120 96,-124 C112,-140 112,-160 98,-178 Z" fill={G3} {...ln} strokeWidth={2} />
        <path d="M-14,-100 C-40,-70 -40,-36 -16,-12 C-22,-44 -10,-74 8,-96 Z" fill={HAIR} {...ln} />
        <path d="M-16,-12 C-22,-26 -24,-34 -22,-44 C-14,-30 -12,-22 -16,-12 Z" fill={G3} />
        <path d="M-60,-140 C-10,-176 50,-170 96,-150" fill="none" stroke={HAIR_HI} strokeWidth={9} strokeLinecap="round" />
      </g>
    ),
  },
};

export const Head: React.FC<{ id: ConceptId; expr: Expr; uid: string }> = ({ id, expr, uid }) => (
  <g>
    {HAIRS[id].back}
    <Face uid={uid} expr={expr} />
    {HAIRS[id].front}
  </g>
);

// ---------- bodies (front view, sheet coordinates relative to the neck base at 0,0) ----------
const Hand: React.FC<{ x: number; y: number }> = ({ x, y }) => <path d={`M${x - 15},${y - 12} C${x - 20},${y + 14} ${x - 8},${y + 30} ${x + 4},${y + 28} C${x + 18},${y + 24} ${x + 18},${y + 4} ${x + 14},${y - 12} Z`} fill={SKIN} {...ln} />;
const Lantern: React.FC<{ x: number; y: number; uid: string }> = ({ x, y, uid }) => (
  <g>
    <defs><radialGradient id={`${uid}lg`}><stop offset="0" stopColor="#c8ffd9" /><stop offset="0.5" stopColor={G3} stopOpacity={0.5} /><stop offset="1" stopColor={G3} stopOpacity={0} /></radialGradient></defs>
    <circle cx={x} cy={y + 64} r={95} fill={`url(#${uid}lg)`} />
    <path d={`M${x},${y} L${x},${y + 16}`} {...ln} />
    <path d={`M${x - 18},${y + 26} L${x},${y + 14} L${x + 18},${y + 26} Z`} fill="#2b2d35" {...ln} />
    <rect x={x - 20} y={y + 26} width={40} height={64} rx={6} fill="#c8ffd9" {...ln} />
    <path d={`M${x - 20},${y + 48} h40 M${x},${y + 26} v64`} stroke="#2b2d35" strokeWidth={3} />
    <rect x={x - 24} y={y + 88} width={48} height={10} rx={3} fill="#2b2d35" {...ln} />
  </g>
);

// Trousers as two legs with a crotch, and shoes, so figures read as people rather than columns.
const Legs: React.FC<{ hip: number; crotch: number; ankle?: number; hw: number; fill: string; shoe: string; sole?: string }> = ({ hip, crotch, ankle = 920, hw, fill, shoe, sole }) => (
  <g>
    {[1, -1].map((k) => (
      <g key={k} transform={`scale(${k},1)`}>
        <path d={`M${-hw},${hip} L2,${hip} L-3,${crotch} L-20,${ankle} L-62,${ankle} C${-hw - 6},${crotch + 160} ${-hw - 4},${crotch} ${-hw},${hip} Z`} fill={fill} {...ln} />
        <path d={`M-40,${crotch + 40} C-46,${crotch + 200} -50,${ankle - 100} -54,${ankle}`} stroke="#000" strokeOpacity={0.18} strokeWidth={10} fill="none" />
        <path d={`M-68,${ankle - 6} L-18,${ankle - 6} L-14,${ankle + 34} L-86,${ankle + 34} Q-88,${ankle + 10} -68,${ankle - 6} Z`} fill={shoe} {...ln} />
        {sole && <path d={`M-86,${ankle + 34} L-14,${ankle + 34} L-14,${ankle + 44} L-88,${ankle + 44} Z`} fill={sole} {...ln} strokeWidth={2} />}
      </g>
    ))}
  </g>
);

const BODIES: Record<ConceptId, (uid: string) => React.ReactNode> = {
  keeper: (uid) => (
    <g>
      <path d="M-78,18 C-96,-30 -40,-50 0,-50 C40,-50 96,-30 78,18 Z" fill={WHITE} {...ln} /><path d="M-60,12 C-70,-22 -30,-36 0,-36 C30,-36 70,-22 60,12 Z" fill={G2} />
      <Legs hip={380} crotch={440} hw={58} fill="#2c3038" shoe={HAIR} />
      <path d="M-30,0 L30,0 L44,200 L-44,200 Z" fill="#2c3038" {...ln} />
      <path d="M-30,0 L-100,26 C-112,200 -122,420 -138,620 L-12,620 L-14,60 Z" fill={WHITE} {...ln} />
      <path d="M30,0 L100,26 C112,200 122,420 138,620 L12,620 L14,60 Z" fill={WHITE} {...ln} />
      <path d="M60,140 C80,300 90,460 100,620 L138,620 C122,420 112,200 100,26 Z" fill={WHITE_S} />
      <path d="M-14,60 L-12,620 M14,60 L12,620 M-138,612 L-12,612 M138,612 L12,612" stroke={G3} strokeWidth={9} />
      <path d="M-30,0 L-14,60 L-4,8 Z M30,0 L14,60 L4,8 Z" fill={G3} {...ln} strokeWidth={2} />
      <path d="M-100,26 C-126,140 -132,260 -130,380 L-94,380 C-92,260 -86,140 -76,60 Z" fill={WHITE} {...ln} />
      <path d="M100,26 C126,140 132,260 130,380 L94,380 C92,260 86,140 76,60 Z" fill={WHITE} {...ln} />
      <path d="M-131,356 L-93,356 L-94,380 L-130,380 Z M131,356 L93,356 L94,380 L130,380 Z" fill={G3} {...ln} strokeWidth={2} />
      <path d="M-104,226 L104,226 L106,256 L-106,256 Z" fill={G1} {...ln} />
      <path d="M-30,252 L-44,330 L-26,330 L-16,256 Z" fill={G1} {...ln} />
      <Hand x={-112} y={396} /><Hand x={112} y={396} />
      <Lantern x={114} y={414} uid={uid} />
    </g>
  ),
  archivist: () => (
    <g>
      <Legs hip={310} crotch={420} hw={64} fill="#3d424c" shoe={HAIR} />
      <path d="M-26,-6 L26,-6 L30,24 L-30,24 Z" fill={WHITE} {...ln} />
      <path d="M-30,20 L-96,40 C-104,140 -100,240 -84,330 L84,330 C100,240 104,140 96,40 L30,20 Z" fill={WHITE} {...ln} />
      <path d="M-60,40 L60,40 L70,330 L-70,330 Z" fill={G1} {...ln} />
      <path d="M-60,40 L0,120 L60,40" fill="none" {...ln} />
      {[150, 200, 250, 300].map((y) => <circle key={y} cx={0} cy={y} r={5} fill={G4} />)}
      <path d="M30,300 L40,330 L70,330 L66,300 Z" fill="#163826" />
      <path d="M-34,10 C-56,20 -58,40 -50,60 L-58,290 L-34,292 L-28,64 Z" fill={G3} {...ln} /><path d="M-26,14 C-14,30 -10,60 -16,80 L-6,240 L14,236 L4,78 C10,50 2,24 -26,14 Z" fill={G2} {...ln} /><path d="M-36,-4 C-20,20 20,20 36,-4 L34,18 C20,34 -20,34 -34,18 Z" fill={G3} {...ln} />
      <path d="M-96,40 C-118,140 -124,260 -120,380 L-86,380 C-84,260 -80,140 -70,70 Z M96,40 C118,140 124,260 120,380 L86,380 C84,260 80,140 70,70 Z" fill={WHITE} {...ln} />
      <path d="M70,120 C84,220 88,300 86,380 L120,380 C124,260 118,140 96,40 Z" fill={WHITE_S} />
      <Hand x={-103} y={396} /><Hand x={103} y={396} />
      <g transform="translate(-140,350) rotate(-8)"><rect width={64} height={88} rx={4} fill={G2} {...ln} /><rect x={6} y={4} width={10} height={80} fill={G1} /><path d="M24,30 h30 M24,42 h24" stroke={G4} strokeWidth={4} /></g>
    </g>
  ),
  host: () => (
    <g>
      <Legs hip={380} crotch={450} hw={70} fill="#202228" shoe={WHITE} sole={G3} />
      <path d="M-96,6 C-60,-10 60,-10 96,6 C80,40 -80,40 -96,6 Z" fill={WHITE_S} {...ln} />
      <path d="M-36,0 L-110,34 C-116,160 -112,300 -96,410 L96,410 C112,300 116,160 110,34 L36,0 Q0,24 -36,0 Z" fill={WHITE} {...ln} />
      <path d="M60,60 C80,200 84,320 82,410 L96,410 C112,300 116,160 110,34 Z" fill={WHITE_S} />
      <path d="M-56,280 L56,280 L64,370 L-64,370 Z" fill={WHITE} {...ln} />
      <path d="M-12,18 L-16,110 M12,18 L16,110" stroke={G3} strokeWidth={5} strokeLinecap="round" />
      <circle cx={-16} cy={114} r={6} fill={G2} /><circle cx={16} cy={114} r={6} fill={G2} />
      <path d="M-110,34 C-134,160 -140,280 -136,390 L-100,390 C-98,280 -94,160 -84,80 Z M110,34 C134,160 140,280 136,390 L100,390 C98,280 94,160 84,80 Z" fill={WHITE} {...ln} />
      <path d="M-122,60 C-132,170 -134,280 -130,380 M122,60 C132,170 134,280 130,380" stroke={G3} strokeWidth={7} fill="none" />
      <path d="M-137,372 L-99,372 L-100,396 L-136,396 Z M137,372 L99,372 L100,396 L136,396 Z" fill={G3} {...ln} strokeWidth={2} />
      <Hand x={-118} y={410} /><Hand x={118} y={410} />
      <path d="M-58,-6 C-60,36 60,36 58,-6" fill="none" stroke={G2} strokeWidth={9} />
      <ellipse cx={-60} cy={4} rx={18} ry={26} fill={G2} {...ln} /><ellipse cx={60} cy={4} rx={18} ry={26} fill={G2} {...ln} />
      <ellipse cx={-60} cy={4} rx={8} ry={14} fill={G4} /><ellipse cx={60} cy={4} rx={8} ry={14} fill={G4} />
    </g>
  ),
};

export const INFO: Record<ConceptId, { title: string; line: string; traits: string[]; prop: string }> = {
  keeper: { title: "The Lantern Keeper", line: "Keeps the stories nobody else would. Quiet, kind, a little uncanny.", traits: ["Calm, low voice; never rushes a scare", "Long side fringe over one eye, low tail", "White long coat with green trim and a hood"], prop: "Mood lantern: amber for safe, green for mystery, red for danger" },
  archivist: { title: "The Night Archivist", line: "Catalogues strange true-feeling tales in a library that only opens after dark.", traits: ["Curious, warm, nerdy; leans in at clues", "Soft bob with a green under-layer, round glasses", "Dark green vest, white shirt, long green scarf"], prop: "A green book whose pages light up when a story begins" },
  host: { title: "The After-Hours Host", line: "Broadcasts stories from a late-night radio show nobody can find on the dial.", traits: ["Easy charm, dry humour, sincere in sad moments", "Undercut with one swept quiff, green tips", "Oversized white hoodie, green headphones"], prop: "Green headphones and an on-air light that flickers with the mood" },
};

export const Figure: React.FC<{ id: ConceptId; uid: string; x: number; y: number; s: number; expr?: Expr; silhouette?: boolean }> = ({ id, uid, x, y, s, expr = "neutral", silhouette }) => (
  <g transform={`translate(${x},${y}) scale(${s})`} style={silhouette ? { filter: "brightness(0)" } : undefined}>
    <g transform="translate(0,0)">{BODIES[id](uid)}</g>
    <g transform="translate(0,-84) scale(0.5)"><Head id={id} expr={expr} uid={uid + "h"} /></g>
  </g>
);

const EXPRS: Expr[] = ["neutral", "smile", "curious", "scared", "sad", "surprised"];
export const ConceptSheet: React.FC<{ id: ConceptId; n: number }> = ({ id, n }) => {
  const info = INFO[id];
  return (
    <AbsoluteFill style={{ backgroundColor: "#e8e9ed" }}>
      <svg width={1600} height={1000}>
        <Figure id={id} uid={`f${id}`} x={300} y={168} s={0.78} />
        <Figure id={id} uid={`s${id}`} x={565} y={560} s={0.36} silhouette />
        <text x={565} y={960} textAnchor="middle" fontFamily={family.Inter} fontSize={18} fill="#6b6f7a">silhouette</text>
        {EXPRS.map((e, i) => (
          <g key={e} transform={`translate(${790 + (i % 3) * 270},${450 + Math.floor(i / 3) * 268})`}>
            <clipPath id={`c${id}${e}`}><rect x={-125} y={-125} width={250} height={250} rx={14} /></clipPath>
            <rect x={-125} y={-125} width={250} height={250} rx={14} fill="#f4f5f7" stroke="#cfd2d9" />
            <g clipPath={`url(#c${id}${e})`}><g transform="translate(0,0) scale(0.56)"><Head id={id} expr={e} uid={`${id}${e}`} /></g></g>
            <rect x={-124} y={92} width={248} height={32} fill="#f4f5f7" />
            <text x={0} y={115} textAnchor="middle" fontFamily={family.Inter} fontWeight={800} fontSize={20} fill="#3a3d47">{e.toUpperCase()}</text>
          </g>
        ))}
        <text x={680} y={92} fontFamily={family.Anton} fontSize={64} fill={INK}>HOSHI</text>
        <text x={860} y={92} fontFamily={family.Inter} fontWeight={800} fontSize={30} fill={G2}>concept {n} · {info.title}</text>
        <text x={680} y={140} fontFamily={family.Inter} fontSize={24} fill="#3a3d47">{info.line}</text>
        {info.traits.map((t, i) => <text key={t} x={680} y={180 + i * 32} fontFamily={family.Inter} fontSize={21} fill="#555a66">• {t}</text>)}
        <text x={680} y={180 + 3 * 32} fontFamily={family.Inter} fontSize={21} fill="#555a66">• {info.prop}</text>
        {[INK, G1, G2, G3, G4, WHITE, SKIN, "#8b909c"].map((c, i) => <circle key={c} cx={700 + i * 40} cy={980} r={14} fill={c} stroke="#9a9ea8" />)}
        <text x={1570} y={36} textAnchor="end" fontFamily={family.Inter} fontSize={18} fill="#6b6f7a">Original concept, code-drawn draft · not final · style reference only</text>
      </svg>
    </AbsoluteFill>
  );
};

export const ConceptLineup: React.FC = () => (
  <AbsoluteFill style={{ backgroundColor: "#e8e9ed" }}>
    <svg width={1600} height={1000}>
      {(["keeper", "archivist", "host"] as ConceptId[]).map((id, i) => (
        <g key={id}>
          <Figure id={id} uid={`l${id}`} x={270 + i * 530} y={160} s={0.76} />
          <text x={270 + i * 530} y={975} textAnchor="middle" fontFamily={family.Inter} fontWeight={800} fontSize={28} fill={INK}>{i + 1} · {INFO[id].title}</text>
        </g>
      ))}
    </svg>
  </AbsoluteFill>
);
