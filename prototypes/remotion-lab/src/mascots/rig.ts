// Shared character rig: expressions, blinks, visemes, poses, colour helpers.
import { Easing, interpolate, random } from "remotion";

export type Viseme = "A" | "B" | "C" | "D" | "E" | "F" | "G" | "H" | "X";
export type MouthCue = { start: number; end: number; value: Viseme };

// Numeric expression model shared by every character.
export type Expr = {
  browL: number; // -1 lowered … 1 raised
  browR: number;
  browAngle: number; // + angry (inner ends down), - worried (inner ends up)
  lid: number; // upper lid openness 0 closed … 1 wide
  squint: number; // lower lid raise 0 … 1
  pupil: number; // pupil scale
  smile: number; // -1 frown … 1 big smile
  blush: number; // 0 … 1
  mood: number; // index into a character's palette list
};

export const EXPRESSIONS = {
  neutral: { browL: 0, browR: 0, browAngle: 0, lid: 0.85, squint: 0, pupil: 1, smile: 0.25, blush: 0, mood: 0 },
  happy: { browL: 0.35, browR: 0.35, browAngle: 0, lid: 0.8, squint: 0.4, pupil: 1.05, smile: 0.95, blush: 0.6, mood: 1 },
  excited: { browL: 0.9, browR: 0.9, browAngle: 0, lid: 1, squint: 0, pupil: 1.2, smile: 1, blush: 0.8, mood: 2 },
  curious: { browL: 0.2, browR: 0.85, browAngle: 0, lid: 0.95, squint: 0.1, pupil: 1.1, smile: 0.35, blush: 0, mood: 3 },
  thinking: { browL: -0.2, browR: 0.5, browAngle: 0.2, lid: 0.6, squint: 0.2, pupil: 0.9, smile: 0, blush: 0, mood: 3 },
  skeptical: { browL: -0.45, browR: 0.75, browAngle: 0.35, lid: 0.55, squint: 0.35, pupil: 0.85, smile: -0.25, blush: 0, mood: 4 },
  surprised: { browL: 1, browR: 1, browAngle: -0.2, lid: 1, squint: 0, pupil: 0.7, smile: 0, blush: 0, mood: 2 },
  worried: { browL: 0.45, browR: 0.45, browAngle: -0.9, lid: 0.8, squint: 0.15, pupil: 0.9, smile: -0.6, blush: 0, mood: 5 },
  laughing: { browL: 0.5, browR: 0.5, browAngle: 0, lid: 0.08, squint: 1, pupil: 1, smile: 1, blush: 1, mood: 1 },
  scared: { browL: 0.8, browR: 0.8, browAngle: -1, lid: 1, squint: 0, pupil: 0.55, smile: -0.7, blush: 0, mood: 5 },
  sad: { browL: 0.3, browR: 0.3, browAngle: -0.9, lid: 0.55, squint: 0.2, pupil: 0.95, smile: -0.55, blush: 0.2, mood: 5 },
  sly: { browL: -0.3, browR: 0.5, browAngle: 0.3, lid: 0.6, squint: 0.3, pupil: 0.9, smile: 0.6, blush: 0, mood: 4 },
} satisfies Record<string, Expr>;
export type ExprName = keyof typeof EXPRESSIONS;

export type Key<T extends string> = { t: number; v: T }; // t in seconds

const keys = Object.keys(EXPRESSIONS.neutral) as (keyof Expr)[];
export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;

// Blended expression at a frame, easing over `blend` frames after each key.
export function exprAt(frame: number, fps: number, track: Key<ExprName>[], blend = 7): Expr & { moodFrom: number; moodTo: number; moodT: number } {
  let i = 0;
  while (i + 1 < track.length && track[i + 1].t * fps <= frame) i++;
  const cur = EXPRESSIONS[track[i].v];
  const prev = EXPRESSIONS[track[Math.max(0, i - 1)].v];
  const t = i === 0 ? 1 : interpolate(frame, [track[i].t * fps, track[i].t * fps + blend], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.inOut(Easing.cubic) });
  const out = {} as Expr;
  for (const k of keys) out[k] = lerp(prev[k], cur[k], t);
  return { ...out, moodFrom: prev.mood, moodTo: cur.mood, moodT: t };
}

// Pose track: returns the two poses and the blend between them.
export function poseAt<T extends string>(frame: number, fps: number, track: Key<T>[], blend = 9) {
  let i = 0;
  while (i + 1 < track.length && track[i + 1].t * fps <= frame) i++;
  const to = track[i].v;
  const from = track[Math.max(0, i - 1)].v;
  const t = i === 0 ? 1 : interpolate(frame, [track[i].t * fps, track[i].t * fps + blend], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.inOut(Easing.cubic) });
  return { from, to, t };
}

// Seeded natural blinking: 0 open … 1 closed.
export function blinkAt(frame: number, seed: string) {
  let f = 20 + Math.floor(random(seed) * 40);
  let n = 0;
  while (f + 8 < frame) {
    n++;
    const double = random(`${seed}-d${n}`) < 0.15;
    f += (double ? 10 : 55 + Math.floor(random(`${seed}-${n}`) * 110));
  }
  const d = frame - f;
  if (d < 0 || d > 7) return 0;
  return d <= 2 ? d / 2 : d <= 4 ? 1 : 1 - (d - 4) / 3;
}

export function visemeAt(frame: number, fps: number, cues: MouthCue[]): Viseme {
  const t = frame / fps;
  for (const c of cues) if (t >= c.start && t < c.end) return c.value;
  return "X";
}

// Talking energy 0…1 from visemes (used for head bob and squash).
export const OPENNESS: Record<Viseme, number> = { X: 0, A: 0, B: 0.25, C: 0.55, D: 1, E: 0.7, F: 0.4, G: 0.3, H: 0.5 };

const hex = (c: string) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16));
export function mix(a: string, b: string, t: number) {
  const A = hex(a), B = hex(b);
  return "#" + A.map((v, i) => Math.round(lerp(v, B[i], t)).toString(16).padStart(2, "0")).join("");
}
export function moodColor(palettes: string[][], e: { moodFrom: number; moodTo: number; moodT: number }, slot: number) {
  return mix(palettes[e.moodFrom][slot], palettes[e.moodTo][slot], e.moodT);
}

// Tapered limb along a quadratic curve: base → control → tip.
export function taper(p0: [number, number], p1: [number, number], p2: [number, number], w0: number, w1: number, n = 14) {
  const pts: [number, number][] = [];
  const nrm: [number, number][] = [];
  for (let i = 0; i <= n; i++) {
    const t = i / n;
    const x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0];
    const y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1];
    const dx = 2 * (1 - t) * (p1[0] - p0[0]) + 2 * t * (p2[0] - p1[0]);
    const dy = 2 * (1 - t) * (p1[1] - p0[1]) + 2 * t * (p2[1] - p1[1]);
    const len = Math.hypot(dx, dy) || 1;
    pts.push([x, y]);
    nrm.push([-dy / len, dx / len]);
  }
  const L = pts.map((p, i) => { const w = lerp(w0, w1, i / n) / 2; return `${(p[0] + nrm[i][0] * w).toFixed(1)},${(p[1] + nrm[i][1] * w).toFixed(1)}`; });
  const R = pts.map((p, i) => { const w = lerp(w0, w1, i / n) / 2; return `${(p[0] - nrm[i][0] * w).toFixed(1)},${(p[1] - nrm[i][1] * w).toFixed(1)}`; }).reverse();
  return `M${L.join(" L")} L${R.join(" L")} Z`;
}
export const lerpPt = (a: [number, number], b: [number, number], t: number): [number, number] => [lerp(a[0], b[0], t), lerp(a[1], b[1], t)];
