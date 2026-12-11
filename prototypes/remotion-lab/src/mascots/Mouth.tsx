import React from "react";
import type { Viseme } from "./rig";

type Colors = { lip: string; inner: string; tongue: string; teeth: string };

// One mouth for every character: 9 Rhubarb visemes, bent by the smile value.
export const Mouth: React.FC<{ id: string; v: Viseme; smile: number; w: number; c: Colors; lipWidth?: number }> = ({ id, v, smile, w, c, lipWidth = 5 }) => {
  const hw = w / 2;
  const lift = smile * w * 0.16;
  if (v === "X" || v === "A") {
    const flat = v === "A" ? 0.55 : 1;
    return <path d={`M${-hw} ${-lift * flat} Q0 ${lift * flat * 1.6} ${hw} ${-lift * flat}`} fill="none" stroke={c.lip} strokeWidth={v === "A" ? lipWidth * 1.4 : lipWidth} strokeLinecap="round" />;
  }
  const spec: Record<Exclude<Viseme, "X" | "A">, { sw: number; h: number; teeth: number; tongue: number; round: number }> = {
    B: { sw: 0.8, h: 0.16, teeth: 1, tongue: 0, round: 0 },
    C: { sw: 0.85, h: 0.34, teeth: 0.5, tongue: 0.3, round: 0 },
    D: { sw: 0.95, h: 0.58, teeth: 0.4, tongue: 0.6, round: 0 },
    E: { sw: 0.6, h: 0.46, teeth: 0.2, tongue: 0.4, round: 0.7 },
    F: { sw: 0.34, h: 0.3, teeth: 0, tongue: 0.2, round: 1 },
    G: { sw: 0.7, h: 0.22, teeth: 1, tongue: 0, round: 0 },
    H: { sw: 0.75, h: 0.4, teeth: 0.4, tongue: 1, round: 0 },
  };
  const s = spec[v];
  const x = hw * s.sw;
  const h = w * s.h;
  const cl = lift * (1 - s.round) * 0.8;
  const top = -h * 0.28 - cl * 0.2;
  const d = s.round > 0.5
    ? `M${-x} ${top + h * 0.35} C${-x} ${top - h * 0.1} ${x} ${top - h * 0.1} ${x} ${top + h * 0.35} C${x} ${h * 1.05} ${-x} ${h * 1.05} ${-x} ${top + h * 0.35} Z`
    : `M${-x} ${-cl} Q0 ${top} ${x} ${-cl} Q${x * 0.6} ${h} 0 ${h} Q${-x * 0.6} ${h} ${-x} ${-cl} Z`;
  return (
    <g>
      <defs><clipPath id={`m-${id}`}><path d={d} /></clipPath></defs>
      <path d={d} fill={c.inner} />
      <g clipPath={`url(#m-${id})`}>
        {s.tongue > 0 && <ellipse cx={0} cy={h * (1.05 - s.tongue * 0.25)} rx={x * 0.75} ry={h * 0.45} fill={c.tongue} />}
        {s.teeth > 0 && <rect x={-x} y={top - 4} width={2 * x} height={h * 0.22 * s.teeth + 6} fill={c.teeth} />}
      </g>
      <path d={d} fill="none" stroke={c.lip} strokeWidth={lipWidth} strokeLinejoin="round" />
    </g>
  );
};
