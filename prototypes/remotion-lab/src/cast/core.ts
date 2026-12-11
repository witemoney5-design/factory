// FACTORY cast system: pure, frame-deterministic maths shared by every character and scene.
// Nothing here draws. Scenes and characters call these functions, so the same frame always
// produces the same pose, and scenes can ask where a hand or a head will be.
import React from "react";
import { Easing, interpolate } from "remotion";
import { noise2D } from "@remotion/noise";
import { EXPRESSIONS, OPENNESS, blinkAt, exprAt, lerp, visemeAt, type ExprName, type MouthCue, type Viseme } from "../mascots/rig";

export type Pt = [number, number];
export type Side = "L" | "R";
export const add = (a: Pt, b: Pt): Pt => [a[0] + b[0], a[1] + b[1]];
export const sub = (a: Pt, b: Pt): Pt => [a[0] - b[0], a[1] - b[1]];
export const mul = (a: Pt, k: number): Pt => [a[0] * k, a[1] * k];
export const len = (a: Pt) => Math.hypot(a[0], a[1]);
export const norm = (a: Pt): Pt => { const l = len(a) || 1; return [a[0] / l, a[1] / l]; };
export const lerpP = (a: Pt, b: Pt, t: number): Pt => [lerp(a[0], b[0], t), lerp(a[1], b[1], t)];
const clamp01 = (x: number) => Math.max(0, Math.min(1, x));

// ---------- gestures ----------
export type Gesture = "rest" | "point" | "reach" | "wave" | "chin" | "explain" | "cheer" | "shrug" | "present" | "hold";
// A target is a world point, the id of a scene target, or nothing.
export type Target = Pt | string | undefined;
export type Hand = { p: Pt; open: number };
export const OPEN: Record<Gesture, number> = { rest: 0.5, point: 0.1, reach: 0.8, wave: 1, chin: 0.3, explain: 1, cheer: 0.2, shrug: 1, present: 1, hold: 0.4 };

export type BodyProps = {
  e: ReturnType<typeof exprAt>; v: Viseme; blink: number; look: Pt; time: number; talk: number; id: string;
  hands: Record<Side, Hand>; walk: { phase: number; amt: number }; turn: number; headTilt: number; morph?: { from: string; to: string; t: number };
  lantern?: { on: number; color: string };
};

// Everything the system needs to know about a character. Coordinates are the character's own
// 600 x 700 drawing space, facing the viewer.
export type Rig = {
  id: string; name: string;
  foot: Pt; // ground contact point
  head: Pt; // face centre (camera close-ups and gaze origin)
  chin: Pt; chest: Pt;
  shoulders: Record<Side, Pt>; reach: number;
  height: number; // character units from top of head to the ground point
  stride: number; // world units per walk cycle at scale 1
  bob: number; lean: number; hover: number; // walk bounce, walk lean (deg), idle hover amplitude
  gesture?: Partial<Record<Gesture, (side: Side, sx: number) => Pt>>; // per-character overrides
  Body: React.FC<BodyProps>;
};

export function handTarget(rig: Rig, side: Side, g: Gesture, at: Pt | undefined, time: number, talk: number): Pt {
  const S = rig.shoulders[side], R = rig.reach, sx = side === "L" ? -1 : 1;
  const o = rig.gesture?.[g];
  const base = o ? o(side, sx) : null;
  switch (g) {
    case "point": return at ? add(S, mul(norm(sub(at, S)), R * 0.97)) : add(S, [sx * 0.9 * R, -0.35 * R]);
    case "reach": { if (!at) return add(S, [sx * 0.9 * R, -0.2 * R]); const d = sub(at, S); return len(d) > R ? add(S, mul(norm(d), R)) : at; }
    case "wave": return add(base ?? add(S, [sx * 0.35 * R, -0.85 * R]), [Math.sin(time * 9) * 0.16 * R, Math.cos(time * 9) * 0.04 * R]);
    case "chin": return base ?? add(rig.chin, [sx * 0.1 * R, 0.12 * R]);
    case "explain": { const beat = Math.sin(time * 5.5 + (side === "L" ? 0 : 1.7)) * 0.06 * R - talk * 0.1 * R; return add(base ?? add(S, [sx * 0.62 * R, 0.05 * R]), [0, beat]); }
    case "cheer": return add(base ?? add(S, [sx * 0.42 * R, -0.95 * R]), [Math.sin(time * 14 + sx) * 0.05 * R, 0]);
    case "shrug": return base ?? add(S, [sx * 0.8 * R, -0.12 * R]);
    case "present": return base ?? add(S, [sx * 0.88 * R, -0.32 * R]);
    case "hold": return base ?? add(rig.chest, [sx * 0.22 * R, 0.12 * R]);
    default: return base ?? add(S, [sx * 0.22 * R, 0.85 * R]);
  }
}

// Bent limb from shoulder to hand whose curve keeps roughly the limb's length: a quadratic
// whose control point bulges outward and down. Returns base, control, tip.
export function limbCurve(S: Pt, H: Pt, R: number, side: Side): [Pt, Pt, Pt] {
  const d = sub(H, S), c = len(d) || 1, mid = lerpP(S, H, 0.5);
  const sag = Math.sqrt(Math.max(0, R * R - c * c)) * 0.62;
  let n: Pt = [-d[1] / c, d[0] / c];
  const sx = side === "L" ? -1 : 1;
  if (n[0] * sx + n[1] * 0.6 < 0) n = mul(n, -1);
  return [S, add(mid, mul(n, sag)), H];
}

// ---------- tracks ----------
export type K<T> = { t: number } & T; // t in seconds, relative to the scene
function seg<T extends { t: number }>(track: T[], t: number) {
  let i = 0;
  while (i + 1 < track.length && track[i + 1].t <= t) i++;
  return i;
}
export function blendKey<T extends { t: number }>(track: T[], t: number, dur = 0.3, ease = Easing.inOut(Easing.cubic)) {
  const i = seg(track, t);
  const k = i === 0 ? 1 : interpolate(t, [track[i].t, track[i].t + dur], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease });
  return { from: track[Math.max(0, i - 1)], to: track[i], k };
}
// Numeric track with eased segments between keys (position, turn, zoom ...).
export function numAt(track: { t: number; v: number; ease?: "in" | "out" | "inOut" | "linear" }[], t: number) {
  if (t <= track[0].t) return track[0].v;
  for (let i = 0; i + 1 < track.length; i++) {
    const a = track[i], b = track[i + 1];
    if (t < b.t) {
      const e = b.ease === "linear" ? Easing.linear : b.ease === "in" ? Easing.in(Easing.cubic) : b.ease === "out" ? Easing.out(Easing.cubic) : Easing.inOut(Easing.cubic);
      return lerp(a.v, b.v, e((t - a.t) / (b.t - a.t)));
    }
  }
  return track[track.length - 1].v;
}

// ---------- actor script ----------
export type Beat = "hop" | "recoil" | "nod" | "shake" | "bounce";
export type ActorScript = {
  rig: Rig; scale: number; // world px per character unit
  x: { t: number; v: number; ease?: "in" | "out" | "inOut" | "linear" }[];
  y: number | { t: number; v: number; ease?: "in" | "out" | "inOut" | "linear" }[]; // ground line (world)
  face?: { t: number; v: 1 | -1 }[]; // 1 = facing right of screen, auto from motion if absent
  turn?: { t: number; v: number }[]; // -1 … 1, three-quarter view
  expr: { t: number; v: ExprName }[];
  arms: { L: { t: number; g: Gesture; at?: Target }[]; R: { t: number; g: Gesture; at?: Target }[] };
  look?: { t: number; at: Target | "cam" }[];
  beats?: { t: number; b: Beat }[];
  morph?: { t: number; v: string }[];
  lantern?: { t: number; on: number; color: string }[];
  speechOffset: number; // scene time at which this scene's speech starts in the global mouth track
};
export type Targets = Record<string, Pt | ((t: number) => Pt)>;
const resolve = (tg: Target | "cam", targets: Targets, t: number): Pt | undefined =>
  tg === undefined || tg === "cam" ? undefined : typeof tg === "string" ? (typeof targets[tg] === "function" ? (targets[tg] as (t: number) => Pt)(t) : (targets[tg] as Pt)) : tg;

export type ActorState = {
  pos: Pt; scale: number; face: 1 | -1; turn: number; walk: { phase: number; amt: number };
  rootY: number; rootRot: number; rootSquash: number; headTilt: number;
  toWorld: (p: Pt) => Pt; toLocal: (p: Pt) => Pt; headW: Pt; chestW: Pt;
  body: BodyProps;
};

function beatAt(beats: { t: number; b: Beat }[] | undefined, t: number) {
  const out = { y: 0, rot: 0, squash: 0, tilt: 0 };
  for (const { t: bt, b } of beats ?? []) {
    const u = (t - bt) / 0.6;
    if (u < -0.15 || u > 1) continue;
    if (b === "hop") { if (u < 0) out.squash += -0.08 * (1 + u / 0.15); else { out.y += -Math.sin(Math.PI * u) * 120; out.squash += 0.1 * Math.sin(Math.PI * u) - (u > 0.85 ? 0.08 * Math.sin(Math.PI * (u - 0.85) / 0.15) : 0); } }
    if (b === "recoil") { const k = u < 0 ? 0 : Math.sin(Math.PI * Math.min(1, u * 1.4)) * (1 - u * 0.3); out.rot += -9 * k; out.y += -18 * k; }
    if (b === "nod" && u >= 0) out.tilt += Math.sin(u * Math.PI * 3) * 7 * (1 - u);
    if (b === "shake" && u >= 0) out.rot += Math.sin(u * Math.PI * 6) * 4 * (1 - u);
    if (b === "bounce" && u >= 0) out.squash += Math.sin(u * Math.PI * 4) * 0.05 * (1 - u);
  }
  return out;
}

const pathLen = (track: { t: number; v: number }[], t: number, dt = 1 / 30) => { let s = 0, prev = numAt(track as never, 0); for (let u = dt; u <= t; u += dt) { const v = numAt(track as never, u); s += Math.abs(v - prev); prev = v; } return s; };

export function actorAt(a: ActorScript, t: number, fps: number, targets: Targets, mouth: MouthCue[], frameGlobal: number): ActorState {
  const { rig, scale } = a;
  const x = numAt(a.x, t);
  const ytr = typeof a.y === "number" ? [{ t: 0, v: a.y }] : a.y;
  const y = numAt(ytr, t);
  const vx = (numAt(a.x, t + 0.05) - numAt(a.x, t - 0.05)) / 0.1;
  const speed = Math.abs(vx);
  const walkAmt = clamp01(speed / (120 * scale));
  const dist = pathLen(a.x, t);
  const phase = dist / (rig.stride * scale);
  let face: 1 | -1 = 1;
  if (a.face) face = a.face[seg(a.face, t)].v;
  else { for (let u = t; u >= 0; u -= 0.1) { const v = numAt(a.x, u + 0.05) - numAt(a.x, u - 0.05); if (Math.abs(v) > 1) { face = v > 0 ? 1 : -1; break; } } }
  const turn = a.turn ? numAt(a.turn.map((k) => ({ ...k })), t) : 0;
  const bt = beatAt(a.beats, t);
  const bob = -Math.abs(Math.sin(phase * Math.PI)) * rig.bob * walkAmt + Math.sin(t * 2.1) * rig.hover * (1 - walkAmt);
  const rootRot = rig.lean * walkAmt * face + bt.rot * face + noise2D(`${rig.id}-sway`, t * 0.4, 0) * 1.2;
  const pos: Pt = [x, y];
  // local (character units, facing right = unflipped) <-> world
  const rad = (rootRot * Math.PI) / 180;
  const toWorld = (p: Pt): Pt => {
    let q: Pt = sub(p, rig.foot);
    q = [q[0] * face, q[1] + bob + bt.y];
    q = [q[0] * Math.cos(rad) - q[1] * Math.sin(rad), q[0] * Math.sin(rad) + q[1] * Math.cos(rad)];
    return add(pos, mul(q, scale));
  };
  const toLocal = (w: Pt): Pt => {
    let q = mul(sub(w, pos), 1 / scale);
    q = [q[0] * Math.cos(-rad) - q[1] * Math.sin(-rad), q[0] * Math.sin(-rad) + q[1] * Math.cos(-rad)];
    q = [q[0] * face, q[1] - bob - bt.y];
    return add(q, rig.foot);
  };
  // speech
  const st = t - a.speechOffset;
  const sf = Math.round(st * fps);
  const v: Viseme = st < 0 ? "X" : visemeAt(sf, fps, mouth);
  const talk = OPENNESS[v];
  // expression (blend in seconds -> frames)
  const e = exprAt(Math.round(t * fps), fps, a.expr.map((k) => ({ t: k.t, v: k.v })));
  // arms: blend between gesture targets, both resolved at the current time
  const hands = {} as Record<Side, Hand>;
  for (const side of ["L", "R"] as Side[]) {
    const tr = a.arms[side];
    const { from, to, k } = blendKey(tr, t, 0.32, Easing.out(Easing.back(1.3)));
    const res = (g: { g: Gesture; at?: Target }) => { const w = resolve(g.at, targets, t); return handTarget(rig, side, g.g, w ? toLocal(w) : undefined, t, talk); };
    const restW = (from.g === "rest" ? 1 - k : 0) + (to.g === "rest" ? k : 0);
    const swing = Math.sin(phase * Math.PI + (side === "L" ? 0 : Math.PI)) * 0.22 * rig.reach * walkAmt * restW;
    hands[side] = { p: add(lerpP(res(from), res(to), k), [swing, -Math.abs(swing) * 0.2]), open: lerp(OPEN[from.g], OPEN[to.g], k) };
  }
  // when mirrored, the character's own left hand is on screen right: swap so "R" stays screen-right in local space
  // (local space is already unflipped, so no swap is needed: gestures were solved in local space)
  // gaze
  let look: Pt = [0, 0];
  if (a.look) {
    const { from, to, k } = blendKey(a.look, t, 0.25);
    const g = (l: { at: Target | "cam" }): Pt => { const w = resolve(l.at, targets, t); if (!w) return [0, 0]; const d = sub(toLocal(w), rig.head); const n = norm(d); const m = Math.min(1, len(d) / 260); return [n[0] * m, n[1] * m]; };
    look = lerpP(g(from), g(to), k);
  }
  const morph = a.morph ? (() => { const { from, to, k } = blendKey(a.morph!, t, 0.35); return { from: from.v, to: to.v, t: k }; })() : undefined;
  const blink = blinkAt(frameGlobal, rig.id);
  void EXPRESSIONS;
  return {
    pos, scale, face, turn, walk: { phase, amt: walkAmt }, rootY: bob + bt.y, rootRot, rootSquash: bt.squash, headTilt: bt.tilt,
    toWorld, toLocal, headW: toWorld(rig.head), chestW: toWorld(rig.chest),
    body: { e, v, blink, look, time: t, talk, id: rig.id, hands, walk: { phase, amt: walkAmt }, turn: turn * face, headTilt: bt.tilt, morph, lantern: lanternAt(a.lantern, t) },
  };
}

function lanternAt(tr: { t: number; on: number; color: string }[] | undefined, t: number) {
  if (!tr) return undefined;
  const { from, to, k } = blendKey(tr, t, 0.6);
  const hx = (c: string) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16));
  const A = hx(from.color), B = hx(to.color);
  return { on: lerp(from.on, to.on, k), color: "#" + A.map((v, i) => Math.round(lerp(v, B[i], k)).toString(16).padStart(2, "0")).join("") };
}

// ---------- camera ----------
// Shots frame the actor or the scene. Between keys the camera eases; a little handheld drift on top.
export type Shot = { t: number; c: Pt | "actor" | "head" | "scene"; zoom: number; rot?: number; tilt?: number; dur?: number };
export type Cam = { c: Pt; zoom: number; rot: number; tilt: number };
export function camAt(shots: Shot[], t: number, actorAtT: (t: number) => ActorState | null, W: number, H: number): Cam {
  const point = (s: Shot, u: number): Pt => {
    if (s.c === "scene") return [W / 2, H / 2];
    if (s.c === "actor" || s.c === "head") {
      const st = actorAtT(u);
      if (!st) return [W / 2, H / 2];
      return s.c === "head" ? st.headW : st.chestW;
    }
    return s.c;
  };
  const i = seg(shots, t);
  const cur = shots[i], prev = shots[Math.max(0, i - 1)];
  const k = i === 0 ? 1 : interpolate(t, [cur.t, cur.t + (cur.dur ?? 0.8)], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.inOut(Easing.cubic) });
  const c = lerpP(point(prev, t), point(cur, t), k);
  const zoom = Math.exp(lerp(Math.log(prev.zoom), Math.log(cur.zoom), k));
  return {
    c: add(c, [noise2D("camx", t * 0.3, 0) * 10, noise2D("camy", t * 0.3, 1) * 8]),
    zoom, rot: lerp(prev.rot ?? 0, cur.rot ?? 0, k) + noise2D("camr", t * 0.2, 2) * 0.25, tilt: lerp(prev.tilt ?? 0, cur.tilt ?? 0, k),
  };
}
// SVG transform for a layer at parallax depth d (1 = moves with the actors, 0 = fixed sky).
export function camTransform(cam: Cam, W: number, H: number, d = 1) {
  const z = Math.pow(cam.zoom, d);
  const c = lerpP([W / 2, H / 2], cam.c, d);
  return `translate(${W / 2} ${H / 2}) rotate(${cam.rot * d}) scale(${z}) translate(${-c[0]} ${-c[1]})`;
}
