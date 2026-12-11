import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { family } from "../styles/fonts";
import { EXPRESSIONS, exprAt, type ExprName, type Viseme } from "./rig";
import { Sepi } from "./Sepi";
import { Bramble } from "./Bramble";
import { Glim } from "./Glim";

export const CHARS = { sepi: Sepi, bramble: Bramble, glim: Glim } as const;
export type CharId = keyof typeof CHARS;

const cells: { label: string; expr: ExprName; v: Viseme; pose: string; look: [number, number] }[] = [
  { label: "neutral", expr: "neutral", v: "X", pose: "rest", look: [0, 0] },
  { label: "happy", expr: "happy", v: "C", pose: "present", look: [0, 0] },
  { label: "excited", expr: "excited", v: "D", pose: "wave", look: [0, -0.3] },
  { label: "curious", expr: "curious", v: "X", pose: "point", look: [0.8, -0.4] },
  { label: "thinking", expr: "thinking", v: "A", pose: "think", look: [-0.6, -0.7] },
  { label: "skeptical", expr: "skeptical", v: "X", pose: "rest", look: [0.6, 0] },
  { label: "surprised", expr: "surprised", v: "E", pose: "present", look: [0, 0] },
  { label: "worried", expr: "worried", v: "B", pose: "rest", look: [-0.3, 0.3] },
  { label: "laughing", expr: "laughing", v: "D", pose: "present", look: [0, 0] },
];

// Expression sheet: 9 expressions, then the 9 mouth shapes.
export const MascotSheet: React.FC<{ char: CharId; title: string; bg: string; ink: string }> = ({ char, title, bg, ink }) => {
  const C = CHARS[char];
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const time = frame / fps + 0.4;
  return (
    <AbsoluteFill style={{ background: bg, fontFamily: family.SpaceGrotesk, color: ink }}>
      <div style={{ position: "absolute", left: 60, top: 40, fontSize: 64, fontWeight: 700 }}>{title}</div>
      <div style={{ position: "absolute", left: 60, top: 120, fontSize: 30, opacity: 0.7 }}>Expression and pose sheet · mouth shapes (Rhubarb visemes) · concept prototype</div>
      <svg width={1920} height={1080} viewBox="0 0 1920 1080" style={{ position: "absolute", top: 0 }}>
        {cells.map((c, i) => {
          const x = 40 + (i % 5) * 370, y = 170 + Math.floor(i / 5) * 445;
          const e = exprAt(0, fps, [{ t: 0, v: c.expr }]);
          return (
            <g key={c.label} transform={`translate(${x} ${y})`}>
              <rect x={0} y={0} width={350} height={425} rx={24} fill="#ffffff" opacity={0.08} />
              <g transform="translate(12 -8) scale(0.54)"><C e={e} v={c.v} blink={0} look={c.look} pose={{ from: c.pose, to: c.pose, t: 1 }} time={time + i} talk={0} id={`${char}${i}`} /></g>
              <text x={175} y={404} textAnchor="middle" fill={ink} fontSize={30} fontFamily={family.SpaceGrotesk} fontWeight={700}>{c.label}</text>
            </g>
          );
        })}
        <g transform="translate(1520 615)">
          <rect x={0} y={0} width={350} height={425} rx={24} fill="#ffffff" opacity={0.08} />
          <text x={175} y={404} textAnchor="middle" fill={ink} fontSize={30} fontFamily={family.SpaceGrotesk} fontWeight={700}>mouth shapes</text>
          {(["X", "A", "B", "C", "D", "E", "F", "G", "H"] as Viseme[]).map((v, i) => (
            <g key={v} transform={`translate(${70 + (i % 3) * 105} ${60 + Math.floor(i / 3) * 112})`}>
              <MouthOnly char={char} v={v} />
              <text x={0} y={62} textAnchor="middle" fill={ink} fontSize={22} opacity={0.7} fontFamily={family.JetBrainsMono}>{v}</text>
            </g>
          ))}
        </g>
      </svg>
    </AbsoluteFill>
  );
};

import { Mouth } from "./Mouth";
const MOUTH_COLORS: Record<CharId, { lip: string; inner: string; tongue: string; teeth: string }> = {
  sepi: { lip: "#8a3d3a", inner: "#3a1020", tongue: "#ef6f84", teeth: "#fff8ee" },
  bramble: { lip: "#4a3020", inner: "#2a1410", tongue: "#d86a6a", teeth: "#fffaf0" },
  glim: { lip: "#7a3a00", inner: "#5a2400", tongue: "#ff7a59", teeth: "#fffbe8" },
};
const MouthOnly: React.FC<{ char: CharId; v: Viseme }> = ({ char, v }) => <Mouth id={`sheet-${char}-${v}`} v={v} smile={EXPRESSIONS.neutral.smile} w={70} c={MOUTH_COLORS[char]} />;
