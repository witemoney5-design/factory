// Turns a performance track into per-frame rig parameters. Everything here is a pure function of the
// track and the frame number (Remotion renders frames out of order on several tabs), so the spring
// simulation runs once over the whole timeline and is memoised.
import type { Rig, Track } from "./types";

const ease = (x: number) => (x <= 0 ? 0 : x >= 1 ? 1 : x * x * (3 - 2 * x));
const clamp = (x: number, a = 0, b = 1) => Math.max(a, Math.min(b, x));

// index of the last key with k.t <= t (-1 if none)
function at<T extends { t: number }>(keys: T[], t: number) {
  let lo = 0, hi = keys.length - 1, r = -1;
  while (lo <= hi) { const m = (lo + hi) >> 1; if (keys[m].t <= t) { r = m; lo = m + 1; } else hi = m - 1; }
  return r;
}

// smooth 1D value noise, deterministic
function hash(n: number) { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); }
export function noise1(x: number) { const i = Math.floor(x), f = x - i; const u = f * f * (3 - 2 * f); return (hash(i) * (1 - u) + hash(i + 1) * u) * 2 - 1; }

// mouth openness per Rhubarb shape (used for the jaw when the track gives no `amt`); Assumption, tuned by eye
const OPEN: Record<string, number> = { A: 0, B: 0.25, C: 0.6, D: 1, E: 0.7, F: 0.35, G: 0.2, H: 0.5, X: 0 };
const MOOD_OF: Record<string, string> = { calm: "warm", amused: "warm", laughing: "warm", curious: "warm", knowing: "knowing", concerned: "ominous", afraid: "ominous", sad: "ominous", determined: "ominous", awed: "warm" };

export type Slot = { id: string | null; w: number };
export type FrameState = {
  t: number;
  mouth: [Slot, Slot]; jaw: number;
  eyes: Slot[]; // expression slots then blink slots, composited in order
  gaze: [number, number]; brow: number;
  yaw: number; pitch: number; roll: number; // degrees
  headT: [number, number]; hair: [number, number]; coat: [number, number];
  breath: number; lantern: [number, number]; flicker: number; glow: number; mood: Record<string, number>;
};

function interpHead(tr: Track, t: number) {
  const k = tr.head; const i = at(k, t);
  if (i < 0) return { yaw: 0, pitch: 0, roll: 0 };
  if (i >= k.length - 1) return k[k.length - 1];
  const a = k[i], b = k[i + 1]; const u = ease((t - a.t) / Math.max(1e-3, b.t - a.t));
  return { yaw: a.yaw + (b.yaw - a.yaw) * u, pitch: a.pitch + (b.pitch - a.pitch) * u, roll: a.roll + (b.roll - a.roll) * u };
}

function interpGaze(tr: Track, t: number): [number, number] {
  const k = tr.gaze; const i = at(k, t);
  if (i < 0) return [0, 0];
  const a = k[i]; const b = k[Math.min(k.length - 1, i + 1)];
  // saccades are fast: 60 ms transitions, then hold
  const u = ease((t - b.t + 0.06) / 0.06);
  const c = i + 1 < k.length && t > b.t - 0.06 ? [a.x + (b.x - a.x) * u, a.y + (b.y - a.y) * u] : [a.x, a.y];
  return [c[0], c[1]];
}

function browAt(tr: Track, t: number) {
  // brows: signed amount, + raised, - furrowed; 120 ms transitions between keys
  const k = tr.brows; const i = at(k, t);
  const val = (j: number) => (j < 0 ? 0 : (k[j].v.startsWith("raise") ? 1 : k[j].v === "furrow" ? -1 : 0) * k[j].amt);
  if (i < 0) return 0;
  const u = ease((t - k[i].t) / 0.12);
  return val(i - 1) + (val(i) - val(i - 1)) * u;
}

function breathAt(tr: Track, t: number) {
  // phase "in" rises to amt over dur, "out" falls to 0 over dur (ease); value 0..1
  let v = 0;
  for (const b of tr.breath) {
    if (b.t > t) break;
    const dur = b.dur ?? 1, target = b.phase === "in" ? (b.amt ?? 0.4) : 0;
    const u = ease((t - b.t) / dur); const start = v;
    v = start + (target - start) * u;
  }
  return v;
}

function moodWeights(tr: Track, t: number) {
  const w: Record<string, number> = { warm: 1, knowing: 0, ominous: 0 };
  let cur = "warm";
  for (const e of tr.expression) {
    if (e.t > t) break;
    const m = e.mood ?? MOOD_OF[e.v] ?? "warm"; const dur = Math.max(0.05, e.blend ?? 0.4);
    const u = ease((t - e.t) / dur);
    for (const k of Object.keys(w)) w[k] = w[k] * (1 - u) + (k === m ? u : 0);
    cur = m;
  }
  return { w, cur };
}

function gestureAt(tr: Track, t: number): [number, number] {
  // lantern displacement in rig px (scaled by rig params in the player). raise: up; shield: up and toward the chest
  let x = 0, y = 0;
  for (const g of tr.gesture) {
    if (g.base || t < g.t || t > g.t + g.dur + 0.6) continue;
    const peak = g.peak ?? g.t + g.dur * 0.4; const end = g.t + g.dur;
    const up = ease((t - g.t) / Math.max(0.1, peak - g.t)); const down = 1 - ease((t - end + 0.1) / 0.6);
    const a = Math.min(up, down);
    if (g.v === "raise" || g.v === "offer") { y -= a; }
    else if (g.v === "shield") { y -= 0.6 * a; x -= 0.35 * a; }
  }
  return [x, y];
}

export function evaluate(tr: Track, rig: Rig, fps: number) {
  const P = rig.params;
  const n = Math.ceil(tr.duration_s * fps) + 2;
  const sub = 4, dt = 1 / (fps * sub);
  // spring state: hair (follows head), coat (follows breath + lantern)
  let hx = 0, hy = 0, hvx = 0, hvy = 0, cx = 0, cy = 0, cvx = 0, cvy = 0;
  const out: FrameState[] = [];
  const kH = P.hair_k ?? 70, dH = P.hair_damp ?? 5, kC = P.coat_k ?? 40, dC = P.coat_damp ?? 6;
  for (let f = 0; f < n; f++) {
    const t = f / fps;
    let st: { yaw: number; pitch: number; roll: number; headT: [number, number]; br: number; lan: [number, number] } | null = null;
    for (let s = 0; s < sub; s++) {
      const ts = t + s * dt;
      const h = interpHead(tr, ts); const br = breathAt(tr, ts); const lan = gestureAt(tr, ts);
      const yawPx = Math.sin((h.yaw * Math.PI) / 180) * P.depth_px, pitchPx = Math.sin((h.pitch * Math.PI) / 180) * P.depth_px;
      const headT: [number, number] = [yawPx * 0.18, pitchPx * 0.25 - br * P.breath_px * 0.6];
      // hair root moves with the head (translation + rotation at the hair's height); the tips lag on a spring
      const rollPx = Math.sin((h.roll * Math.PI) / 180) * P.head_h * 0.6;
      const rootX = headT[0] + yawPx * 0.4 - rollPx, rootY = headT[1] + pitchPx * 0.3;
      const idleX = noise1(ts * 0.35 + 3.1) * P.hair_idle_px, idleY = noise1(ts * 0.27 + 9.2) * P.hair_idle_px * 0.3;
      const ax = -kH * (hx - rootX - idleX) - dH * hvx, ay = -kH * (hy - rootY - idleY) - dH * hvy;
      hvx += ax * dt; hvy += ay * dt; hx += hvx * dt; hy += hvy * dt;
      const ctx = lan[0] * P.lantern_px * 0.3 + noise1(ts * 0.3 + 17) * P.coat_idle_px, cty = -br * P.breath_px * 0.3 + lan[1] * P.lantern_px * 0.15;
      const bx = -kC * (cx - ctx) - dC * cvx, by = -kC * (cy - cty) - dC * cvy;
      cvx += bx * dt; cvy += by * dt; cx += cvx * dt; cy += cvy * dt;
      if (s === 0) st = { ...h, headT, br, lan };
    }
    const s0 = st!;
    const yawPx = Math.sin((s0.yaw * Math.PI) / 180) * P.depth_px, pitchPx = Math.sin((s0.pitch * Math.PI) / 180) * P.depth_px;
    const rollPx = Math.sin((s0.roll * Math.PI) / 180) * P.head_h * 0.6;
    const rootX = s0.headT[0] + yawPx * 0.4 - rollPx, rootY = s0.headT[1] + pitchPx * 0.3;
    // mouth
    const { w: mood, cur } = moodWeights(tr, t);
    const vk = tr.visemes; const i = at(vk, t);
    const spriteOf = (v: string) => (v === "X" ? rig.mouth_rest[cur] ?? null : rig.mouth[v] ?? null);
    const XF = (P.viseme_xfade_frames ?? 2) / fps;
    let mouth: [Slot, Slot] = [{ id: null, w: 0 }, { id: null, w: 0 }], jaw = 0;
    if (i >= 0) {
      const curS = spriteOf(vk[i].v); const prevS = i > 0 ? spriteOf(vk[i - 1].v) : null;
      const u = clamp((t - vk[i].t) / XF);
      mouth = curS && prevS ? [{ id: prevS, w: 1 }, { id: curS, w: u }] : [{ id: prevS, w: prevS ? 1 - u : 0 }, { id: curS, w: curS ? u : 0 }];
      const o = (j: number) => (vk[j].amt ?? OPEN[vk[j].v] ?? 0);
      jaw = i > 0 ? o(i - 1) + (o(i) - o(i - 1)) * ease((t - vk[i].t) / (XF * 1.5)) : o(i);
    }
    // eyes: expression sprites then blink (half -> closed -> half)
    const eyes: Slot[] = [];
    for (const m of ["knowing", "ominous"]) eyes.push({ id: rig.eyes[m] ?? null, w: mood[m] });
    let close = 0;
    for (const b of tr.blinks) {
      if (t < b.t || t > b.t + b.dur + 0.1) continue;
      const u = (t - b.t) / Math.max(0.06, b.dur + 0.06);
      close = Math.max(close, u < 0.35 ? u / 0.35 : u < 0.55 ? 1 : 1 - (u - 0.55) / 0.45);
    }
    close = clamp(close);
    eyes.push({ id: rig.eyes.half ?? null, w: clamp(close * 2.2) });
    eyes.push({ id: rig.eyes.closed ?? null, w: clamp((close - 0.5) * 2.5) });
    // flame flicker: slow-ish components only (a 23 Hz term read as frame noise on the face in the v2 review)
    const flicker = 0.6 * noise1(t * 2.3 + 1) + 0.3 * noise1(t * 5.1 + 7) + 0.1 * noise1(t * 11 + 3);
    const glow = 0.5 + 0.5 * Math.sin(t * 2 * Math.PI * 0.25) * 0.6 + 0.2 * noise1(t * 3 + 5);
    out.push({
      t, mouth, jaw, eyes, gaze: interpGaze(tr, t), brow: browAt(tr, t), yaw: s0.yaw, pitch: s0.pitch, roll: s0.roll,
      headT: s0.headT, hair: [hx - rootX, hy - rootY], coat: [cx, cy], breath: s0.br, lantern: s0.lan, flicker, glow, mood,
    });
  }
  return out;
}
