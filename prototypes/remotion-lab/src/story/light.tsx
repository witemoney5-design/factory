// Lighting engine: scenes are drawn in "lit" flat colours, then darkened by a tinted layer
// with soft holes where lights are, plus an additive glow. Flicker uses seeded noise, so every
// frame is deterministic.
import React from "react";
import { noise2D } from "@remotion/noise";

export type Light = { x: number; y: number; r: number; color: string; i?: number; flicker?: number; seed?: string; sy?: number };
export const flick = (seed: string, t: number, amt: number) => 1 - amt * (0.5 + 0.5 * noise2D(seed, t * 9, 0)) * (noise2D(seed + "b", t * 1.3, 0) > 0.1 ? 1 : 0.25);

export const Lighting: React.FC<{ id: string; lights: Light[]; dark: number; tint: string; t: number; flash?: number; W?: number; H?: number }> = ({ id, lights, dark, tint, t, flash = 0, W = 1080, H = 1920 }) => {
  const L = lights.map((l) => ({ ...l, k: (l.i ?? 1) * (l.flicker ? flick(l.seed ?? id, t, l.flicker) : 1) }));
  return (
    <svg width={W} height={H} style={{ position: "absolute", inset: 0 }}>
      <defs>
        {L.map((l, n) => (
          <radialGradient key={n} id={`${id}h${n}`}>
            <stop offset="0" stopColor="#000" stopOpacity={Math.min(1, l.k)} />
            <stop offset="0.55" stopColor="#000" stopOpacity={Math.min(1, l.k) * 0.45} />
            <stop offset="1" stopColor="#000" stopOpacity={0} />
          </radialGradient>
        ))}
        {L.map((l, n) => (
          <radialGradient key={n} id={`${id}g${n}`}>
            <stop offset="0" stopColor={l.color} stopOpacity={0.55 * l.k} />
            <stop offset="1" stopColor={l.color} stopOpacity={0} />
          </radialGradient>
        ))}
        <mask id={`${id}m`}>
          <rect width={W} height={H} fill="#fff" />
          {L.map((l, n) => <ellipse key={n} cx={l.x} cy={l.y} rx={l.r} ry={l.r * (l.sy ?? 1)} fill={`url(#${id}h${n})`} />)}
        </mask>
      </defs>
      <rect width={W} height={H} fill={tint} opacity={dark * (1 - flash * 0.85)} mask={`url(#${id}m)`} />
      <g style={{ mixBlendMode: "screen" }}>
        {L.map((l, n) => <ellipse key={n} cx={l.x} cy={l.y} rx={l.r * 0.8} ry={l.r * 0.8 * (l.sy ?? 1)} fill={`url(#${id}g${n})`} />)}
        {flash > 0 && <rect width={W} height={H} fill="#bcd3ff" opacity={flash * 0.45} />}
      </g>
    </svg>
  );
};

// lightning envelope: a double flicker starting at each strike time
export const lightning = (t: number, strikes: number[]) =>
  Math.min(1, strikes.reduce((s, s0) => {
    const d = t - s0;
    if (d < 0 || d > 0.9) return s;
    return s + Math.exp(-d * 14) + (d > 0.16 ? 0.7 * Math.exp(-(d - 0.16) * 10) : 0);
  }, 0));

// film grain + vignette shared by every shot
export const Grade: React.FC<{ t: number; vignette?: number }> = ({ t, vignette = 0.75 }) => (
  <svg width={1080} height={1920} style={{ position: "absolute", inset: 0 }}>
    <defs>
      <radialGradient id="vig" cx="0.5" cy="0.5" r="0.75">
        <stop offset="0.55" stopColor="#000" stopOpacity={0} />
        <stop offset="1" stopColor="#000" stopOpacity={vignette} />
      </radialGradient>
      <filter id="grain">
        <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves={1} seed={Math.floor(t * 24) % 50} />
        <feColorMatrix values="0 0 0 0 0.5  0 0 0 0 0.5  0 0 0 0 0.5  0 0 0 0.09 0" />
      </filter>
    </defs>
    <rect width={1080} height={1920} fill="url(#vig)" />
    <rect width={1080} height={1920} filter="url(#grain)" style={{ mixBlendMode: "overlay" }} />
  </svg>
);
