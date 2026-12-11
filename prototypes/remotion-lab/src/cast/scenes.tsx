// The seven launch styles as scene kits the character performs in. Each scene is a pure function
// of (brand, duration, word timings): it returns the actor's blocking, the camera shots, named
// targets the actor can point at, and world layers at parallax depths. Same direction for every
// concept, so the concepts are compared like actors at a screen test.
import React from "react";
import { random, spring } from "remotion";
import { noise2D } from "@remotion/noise";
import { geoGraticule10, geoOrthographic, geoPath } from "d3-geo";
import { feature } from "topojson-client";
import world from "world-atlas/countries-110m.json";
import type { ActorScript, ActorState, Cam, Pt, Shot, Targets } from "./core";
import { numAt } from "./core";
import type { Brand } from "./brand";
import type { Word } from "./Stage";

export type Layer = { d: number; node: React.ReactNode; html?: boolean; front?: boolean };
export type SceneIn = { brand: Brand; dur: number; words: Word[]; fps: number; W: number; H: number };
export type SceneOut = {
  actor: ActorScript; shots: Shot[]; targets: Targets;
  layers: (t: number, st: ActorState, cam: Cam) => Layer[];
  overlay?: (t: number) => React.ReactNode; captions?: boolean; tag?: string;
};
type SceneFn = (i: SceneIn) => SceneOut;

const clean = (s: string) => s.toLowerCase().replace(/[^a-z']/g, "");
// time of the first word starting with q (scene time), or a fallback fraction of the scene
const wordAt = (words: Word[], dur: number) => (q: string, frac: number, after = 0) => {
  const w = words.find((x) => x.start >= after && clean(x.text).startsWith(q));
  return w ? w.start : frac * dur;
};
const sz = (b: Brand, h: number) => h / b.rig.height;
const base = (b: Brand, scale: number, speech: number): Pick<ActorScript, "rig" | "scale" | "speechOffset"> => ({ rig: b.rig, scale, speechOffset: speech });

// ---------- shared brand backdrop (same in every scene = consistent identity) ----------
export const backdrop = (b: Brand, t: number, W: number, H: number, wide = 1): Layer[] => {
  const span = W * wide;
  const motes = new Array(46).fill(0).map((_, i) => {
    const x = (random(`m${i}`) * span * 1.3 + noise2D("mx", i, t * 0.15) * 60) - span * 0.15, y = ((random(`y${i}`) * H + t * (10 + random(`v${i}`) * 20) * (b.id === "glim" ? -1 : 1)) % H + H) % H;
    const r = 1.5 + random(`r${i}`) * 3.5;
    return b.id === "glim"
      ? <circle key={i} cx={x} cy={y} r={r * 0.8} fill="#fff" opacity={0.25 + 0.5 * Math.abs(Math.sin(t * 1.5 + i))} />
      : <circle key={i} cx={x} cy={y} r={r} fill={b.id === "sepi" ? "#d8fbff" : "#ffe7b8"} opacity={0.18 + random(`o${i}`) * 0.25} />;
  });
  const sky = (
    <g>
      <defs><linearGradient id={`bg-${b.id}`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={b.c.bg0} /><stop offset="1" stopColor={b.c.bg1} /></linearGradient></defs>
      <rect x={-W * 2} y={-H} width={W * 6 * wide} height={H * 3} fill={`url(#bg-${b.id})`} />
      {b.id === "sepi" && new Array(6).fill(0).map((_, i) => { const x = 60 + i * 190 + noise2D("ray", i, t * 0.2) * 50; return <polygon key={i} points={`${x},-200 ${x + 70},-200 ${x + 260},${H} ${x + 60},${H}`} fill="#bff6ff" opacity={0.05 + 0.04 * noise2D("ro", i, t * 0.5)} />; })}
      {b.id === "glim" && <g opacity={0.35}>{new Array(Math.ceil(span / 120) + 8).fill(0).map((_, i) => <line key={i} x1={-480 + i * 120} y1={H * 0.62} x2={(-480 + i * 120 - W / 2) * 3 + W / 2} y2={H * 1.6} stroke={b.c.grid} strokeWidth={2} />)}{new Array(10).fill(0).map((_, i) => { const y = H * 0.62 + Math.pow(i / 10 + ((t * 0.15) % 0.1) * 10 / 10, 2) * H; return <line key={i} x1={-W * 2} x2={W * 4} y1={y} y2={y} stroke={b.c.grid} strokeWidth={2} />; })}</g>}
      {b.id === "bramble" && <g opacity={0.12}>{new Array(Math.ceil(span / 90) + 4).fill(0).map((_, i) => <line key={i} x1={-200 + i * 90} x2={-200 + i * 90} y1={-200} y2={H + 200} stroke="#000" strokeWidth={3} />)}</g>}
    </g>
  );
  return [{ d: 0, node: sky }, { d: 0.3, node: <g>{motes}</g> }];
};

const card = (b: Brand): React.CSSProperties => ({ position: "absolute", background: b.c.panel, color: b.c.panelInk, borderRadius: 34, boxShadow: "0 26px 70px rgba(0,0,0,.45)", border: `5px solid ${b.c.accent}`, fontFamily: b.text });

// ---------- 1. kinetic typography ----------
const kinetic: SceneFn = ({ brand: b, dur, words, W, H, fps }) => {
  const at = wordAt(words, dur);
  const tQ = at("question", 0.55), tE = at("every", 0.25), tT = at("true", 0.85), tS = at("story", 0.92);
  const name = clean(b.rig.name);
  // greedy lines of the spoken words
  const lines: Word[][] = [];
  for (const w of words) { const l = lines[lines.length - 1]; const n = l ? l.map((x) => x.text).join("").length : 99; if (n + w.text.length > 13) lines.push([w]); else l.push(w); }
  const qLine = Math.max(0, lines.findIndex((l) => l.some((w) => clean(w.text).startsWith("question"))));
  const hot = (w: Word) => ["question", "true", "story", name].some((k) => clean(w.text).startsWith(k));
  const lineY = (i: number, t: number) => {
    const cur = lines.reduce((n, l, k) => (l[0].start <= t ? k : n), 0);
    const first = Math.max(0, cur - 2);
    const prevFirst = Math.max(0, cur - 3);
    const k = cur > 2 ? spring({ frame: Math.round((t - lines[cur][0].start) * fps), fps, config: { damping: 16 } }) : 1;
    const f = prevFirst + (first - prevFirst) * k;
    return 420 + (i - f) * 165;
  };
  return {
    actor: {
      ...base(b, sz(b, 600), 0), x: [{ t: 0, v: 540 }], y: 1770,
      expr: [{ t: 0, v: "happy" }, { t: tE, v: "excited" }, { t: tQ, v: "curious" }, { t: tT, v: "happy" }],
      arms: { L: [{ t: 0, g: "rest" }, { t: tE, g: "explain" }, { t: tT, g: "present" }], R: [{ t: 0, g: "wave" }, { t: tE, g: "explain" }, { t: tQ, g: "point", at: "q" }, { t: tT, g: "present" }] },
      look: [{ t: 0, at: "cam" }, { t: tQ, at: "q" }, { t: tQ + 0.9, at: "cam" }],
      turn: [{ t: 0, v: 0 }, { t: tQ, v: 0.35 }, { t: tT, v: 0 }],
      beats: [{ t: 0.12, b: "hop" }, { t: tS, b: "nod" }],
    },
    shots: [{ t: 0, c: "head", zoom: 1.6 }, { t: tE - 0.1, c: [540, 1050], zoom: 1, dur: 0.9 }, { t: tT, c: [540, 1080], zoom: 1.07, dur: 1.2 }],
    targets: { q: (t) => [540, lineY(qLine, t)] },
    captions: false,
    layers: (t) => [...backdrop(b, t, W, H), {
      d: 0.85, html: true, node: (
        <div style={{ position: "absolute", left: 0, top: 0, width: W, height: H }}>
          {lines.map((l, i) => l[0].start - 0.05 > t ? null : (
            <div key={i} style={{ position: "absolute", left: 0, width: W, top: lineY(i, t) - 80, display: "flex", justifyContent: "center", gap: 26, fontFamily: b.display, fontWeight: 700, fontSize: b.id === "glim" ? 138 : 118, lineHeight: 1, opacity: Math.min(1, Math.max(0, (lineY(i, t) - 200) / 200)) }}>
              {l.map((w, j) => {
                const s = spring({ frame: Math.round((t - w.start) * fps), fps, config: { damping: 11, stiffness: 160 } });
                const r = (random(`kw${i}-${j}`) - 0.5) * 16;
                return t < w.start - 0.03 ? <span key={j} style={{ opacity: 0 }}>{w.text.trim()}</span> : (
                  <span key={j} style={{ display: "inline-block", color: hot(w) ? b.c.accent : b.c.ink, transform: `translateY(${(1 - s) * 70}px) scale(${(hot(w) ? 1.12 : 1) * (0.4 + 0.6 * s)}) rotate(${r * (1 - s)}deg)`, textShadow: "0 6px 0 rgba(0,0,0,.45)" }}>{w.text.trim()}</span>
                );
              })}
            </div>
          ))}
        </div>
      ),
    }],
  };
};

// ---------- 2. data story ----------
const data: SceneFn = ({ brand: b, dur, words, W, H }) => {
  const at = wordAt(words, dur);
  const tM = at("move", 0.3), tW = at("walk", 0.45), tC = at("changed", 0.75), tY = at("why", 0.92);
  const v0 = [42, 58, 35, 66, 50], v1 = [61, 54, 92, 63, 47];
  const BX = (i: number) => 190 + i * 175, BASE = 1560, K = 7.2;
  const val = (i: number, t: number) => numAt([{ t: 0, v: v0[i] }, { t: tM, v: v0[i] }, { t: tM + 1.3, v: v1[i] }], t);
  return {
    actor: {
      ...base(b, sz(b, 380), 0),
      x: [{ t: 0, v: -160 }, { t: 1.0, v: 150, ease: "out" }, { t: tW, v: 150 }, { t: tC + 0.1, v: 720 }], y: 1690,
      face: [{ t: 0, v: 1 }, { t: tC - 0.05, v: -1 }],
      expr: [{ t: 0, v: "happy" }, { t: tM, v: "excited" }, { t: tW, v: "happy" }, { t: tC, v: "curious" }, { t: tY, v: "thinking" }],
      arms: { L: [{ t: 0, g: "rest" }, { t: tM, g: "present" }, { t: tW, g: "rest" }, { t: tY, g: "chin" }], R: [{ t: 0, g: "rest" }, { t: tM, g: "point", at: "top2" }, { t: tW, g: "rest" }, { t: tC, g: "point", at: "top2" }, { t: tY, g: "shrug" }] },
      look: [{ t: 0, at: "cam" }, { t: tM, at: "top2" }, { t: tW, at: "cam" }, { t: tC, at: "top2" }, { t: tY + 0.2, at: "cam" }],
      turn: [{ t: 0, v: 0.3 }, { t: tC, v: -0.4 }, { t: tY, v: 0 }],
      beats: [{ t: tM + 1.2, b: "recoil" }, { t: tY, b: "shake" }],
    },
    shots: [{ t: 0, c: [540, 1150], zoom: 0.96 }, { t: tW, c: "actor", zoom: 1.18, dur: 0.8 }, { t: tC, c: [600, 1180], zoom: 0.98, dur: 0.6 }, { t: tY, c: "head", zoom: 1.75, dur: 0.6 }],
    targets: { top2: (t) => [BX(2), BASE - val(2, t) * K] },
    tag: "Illustrative data",
    layers: (t) => [...backdrop(b, t, W, H), {
      d: 1, node: (
        <g fontFamily={b.text}>
          <rect x={-400} y={BASE} width={W + 800} height={700} fill="#000" opacity={0.25} />
          {[20, 40, 60, 80, 100].map((g) => <line key={g} x1={80} x2={1000} y1={BASE - g * K} y2={BASE - g * K} stroke={b.c.grid} strokeWidth={2} opacity={0.6} />)}
          {v0.map((_, i) => {
            const v = val(i, t), h = v * K, hot = i === 2 && t > tC - 0.1;
            return (
              <g key={i}>
                <rect x={BX(i) - 60} y={BASE - h} width={120} height={h} rx={14} fill={i === 2 ? b.c.accent : b.c.accent2} opacity={i === 2 ? 1 : 0.75} stroke={hot ? "#fff" : "none"} strokeWidth={hot ? 6 + Math.sin(t * 8) * 2 : 0} />
                <text x={BX(i)} y={BASE - h - 22} textAnchor="middle" fontSize={46} fontWeight={700} fill={b.c.ink}>{Math.round(v)}</text>
                <text x={BX(i)} y={BASE + 56} textAnchor="middle" fontSize={40} fill={b.c.ink} opacity={0.8}>{"ABCDE"[i]}</text>
              </g>
            );
          })}
          <line x1={80} x2={1000} y1={BASE} y2={BASE} stroke={b.c.ink} strokeWidth={4} />
        </g>
      ),
    }],
  };
};

// ---------- 3. map and globe ----------
const countries = (feature(world as never, (world as never as { objects: { countries: never } }).objects.countries) as unknown as { features: { id: string }[] }).features;
const map: SceneFn = ({ brand: b, dur, words, W, H }) => {
  const at = wordAt(words, dur);
  const tWh = at("where", 0.3), tS = at("spinning", 0.75);
  const PIN: [number, number] = [-9.14, 38.72]; // a sample location: no claim is made about it
  const C: Pt = [540, 840], R = 380;
  const lon = (t: number) => numAt([{ t: 0, v: 70 }, { t: tWh, v: PIN[0] }, { t: tS, v: PIN[0] }, { t: tS + 1.5, v: PIN[0] - 360 }], t);
  const proj = (t: number) => geoOrthographic().scale(R).translate(C).rotate([-lon(t), -PIN[1] * 0.6]).clipAngle(90);
  const pinAt = (t: number): Pt => (proj(t)(PIN) as Pt) ?? C;
  return {
    actor: {
      ...base(b, sz(b, 430), 0),
      x: [{ t: 0, v: 1260 }, { t: 0.9, v: 850, ease: "out" }], y: 1770, face: [{ t: 0, v: -1 }],
      expr: [{ t: 0, v: "curious" }, { t: tWh, v: "happy" }, { t: tS, v: "excited" }],
      arms: { L: [{ t: 0, g: "rest" }, { t: tS, g: "explain" }], R: [{ t: 0, g: "rest" }, { t: tWh + 0.1, g: "point", at: "pin" }, { t: tS, g: "present" }] },
      look: [{ t: 0, at: "cam" }, { t: tWh, at: "pin" }, { t: tS + 0.3, at: "cam" }],
      turn: [{ t: 0, v: -0.45 }, { t: tS, v: 0 }],
      beats: [{ t: tS + 0.2, b: "bounce" }],
    },
    shots: [{ t: 0, c: C, zoom: 1.22 }, { t: tWh - 0.2, c: [620, 1130], zoom: 0.95, dur: 0.9 }, { t: tS, c: [560, 1030], zoom: 1.05, tilt: 7, dur: 0.8 }],
    targets: { pin: (t) => { const p = pinAt(t); return [p[0], p[1] - 40]; } },
    layers: (t) => {
      const p = proj(t), path = geoPath(p), pin = pinAt(t);
      const drop = spring({ frame: Math.round((t - tWh) * 30), fps: 30, config: { damping: 9 } });
      const vis = Math.cos(((lon(t) - PIN[0]) * Math.PI) / 180) > 0.15;
      return [...backdrop(b, t, W, H), {
        d: 1, node: (
          <g>
            <circle cx={C[0]} cy={C[1]} r={R + 26} fill={b.c.accent} opacity={0.08} />
            <circle cx={C[0]} cy={C[1]} r={R} fill={b.c.panel} stroke={b.c.accent} strokeOpacity={0.6} strokeWidth={4} />
            <path d={path(geoGraticule10()) ?? ""} fill="none" stroke={b.c.accent} strokeOpacity={0.15} />
            {countries.map((c) => <path key={c.id} d={path(c as never) ?? ""} fill={b.c.accent2} opacity={0.85} stroke={b.c.panel} strokeWidth={1} />)}
            {t > tWh - 0.05 && vis && (
              <g transform={`translate(${pin[0]} ${pin[1] - (1 - drop) * 220})`}>
                <circle r={22 + ((t * 40) % 40)} fill="none" stroke={b.c.accent} strokeWidth={4} opacity={1 - ((t * 40) % 40) / 40} />
                <path d="M0 0 C-26 -34 -30 -48 -30 -62 A30 30 0 1 1 30 -62 C30 -48 26 -34 0 0 Z" fill={b.c.accent} stroke="#000" strokeOpacity={0.25} strokeWidth={3} />
                <circle cy={-62} r={11} fill={b.c.panel} />
              </g>
            )}
            <rect x={-400} y={1770} width={W + 800} height={600} fill="#000" opacity={0.22} />
          </g>
        ),
      }];
    },
  };
};

// ---------- 4. quiz ----------
const quiz: SceneFn = ({ brand: b, dur, words, W, H }) => {
  const at = wordAt(words, dur);
  const tQ = at("question", 0.2), tC = at("cheer", 0.6), tR = at("right", 0.85);
  const opts = ["Shark", "Dolphin", "Tuna"], OY = (i: number) => 700 + i * 150;
  const reveal = (t: number) => Math.max(0, Math.min(1, (t - tC + 0.05) / 0.25));
  return {
    actor: {
      ...base(b, sz(b, 440), 0), x: [{ t: 0, v: 800 }], y: 1800, face: [{ t: 0, v: -1 }],
      expr: [{ t: 0, v: "thinking" }, { t: tQ, v: "curious" }, { t: tQ + 0.6, v: "skeptical" }, { t: tQ + 1.1, v: "curious" }, { t: tC, v: "excited" }, { t: tR, v: "laughing" }],
      arms: { L: [{ t: 0, g: "chin" }, { t: tC, g: "cheer" }], R: [{ t: 0, g: "rest" }, { t: tQ, g: "point", at: "o0" }, { t: tQ + 0.55, g: "point", at: "o2" }, { t: tQ + 1.1, g: "point", at: "o1" }, { t: tC, g: "cheer" }] },
      look: [{ t: 0, at: "o1" }, { t: tQ, at: "o0" }, { t: tQ + 0.55, at: "o2" }, { t: tQ + 1.1, at: "o1" }, { t: tC + 0.2, at: "cam" }],
      turn: [{ t: 0, v: -0.4 }, { t: tC, v: 0 }],
      beats: [{ t: tC, b: "hop" }, { t: tR + 0.1, b: "hop" }],
    },
    shots: [{ t: 0, c: [540, 1080], zoom: 1 }, { t: tC - 0.05, c: [600, 1150], zoom: 1.18, rot: -3, tilt: 6, dur: 0.45 }],
    targets: { o0: [680, OY(0)], o1: [680, OY(1)], o2: [680, OY(2)] },
    layers: (t) => [...backdrop(b, t, W, H), {
      d: 1, html: true, node: (
        <div style={{ ...card(b), left: 90, top: 400, width: 900, height: 820, padding: 50, boxSizing: "border-box" }}>
          <div style={{ fontFamily: b.display, fontWeight: 700, fontSize: 62, lineHeight: 1.1 }}>Which of these is a mammal?</div>
          <svg width={110} height={110} style={{ position: "absolute", right: 40, top: 150 }}>
            <circle cx={55} cy={55} r={44} fill="none" stroke={b.c.grid} strokeWidth={10} />
            <circle cx={55} cy={55} r={44} fill="none" stroke={b.c.accent} strokeWidth={10} strokeDasharray={276} strokeDashoffset={276 * Math.min(1, t / tC)} transform="rotate(-90 55 55)" />
          </svg>
          {opts.map((o, i) => {
            const r = reveal(t), good = i === 1;
            const bg = r > 0 ? (good ? b.c.good : b.c.bad) : "rgba(255,255,255,.08)";
            return (
              <div key={o} style={{ position: "absolute", left: 50, top: OY(i) - 400 - 60, width: 640, height: 120, borderRadius: 24, background: bg, opacity: r > 0 && !good ? 1 - r * 0.6 : 1, display: "flex", alignItems: "center", padding: "0 34px", boxSizing: "border-box", fontSize: 54, fontWeight: 700, gap: 28, transform: `scale(${good ? 1 + r * 0.06 : 1})`, border: `4px solid ${b.c.accent}` }}>
                <span style={{ opacity: 0.6 }}>{"ABC"[i]}</span>{o}{good && r > 0.5 ? " ✓" : ""}
              </div>
            );
          })}
        </div>
      ),
    }],
  };
};

// ---------- 5. timeline ----------
const timeline: SceneFn = ({ brand: b, dur, words, W, H }) => {
  const LINE = 1460, X = (k: number) => 360 + k * 420, YEARS = [1900, 1920, 1940, 1960, 1980, 2000, 2020];
  const end = Math.max(1.6, dur - 0.7);
  const ax = (t: number) => numAt([{ t: 0, v: 160 }, { t: end, v: X(6) - 40, ease: "linear" }], t);
  return {
    actor: {
      ...base(b, sz(b, 380), 0), x: [{ t: 0, v: 160 }, { t: end, v: X(6) - 40, ease: "linear" }], y: LINE,
      expr: [{ t: 0, v: "happy" }, { t: dur * 0.5, v: "curious" }, { t: end, v: "happy" }],
      arms: { L: [{ t: 0, g: "rest" }, { t: end, g: "present" }], R: [{ t: 0, g: "rest" }, { t: dur * 0.35, g: "point", at: "ahead" }, { t: dur * 0.62, g: "rest" }, { t: end, g: "explain" }] },
      look: [{ t: 0, at: "cam" }, { t: dur * 0.3, at: "ahead" }, { t: end - 0.2, at: "cam" }],
      turn: [{ t: 0, v: 0.5 }, { t: end, v: 0.5 }, { t: end + 0.3, v: 0 }],
      face: [{ t: 0, v: 1 }],
    },
    shots: [{ t: 0, c: "actor", zoom: 1.2 }, { t: end, c: "head", zoom: 1.6, dur: 0.6 }],
    targets: { ahead: (t) => [ax(t) + 420, LINE - 260] },
    tag: "Timeline demo: years only",
    layers: (t, st) => [...backdrop(b, t, W, H, 3.2),
      { d: 0.45, node: <path d={`M-400 ${LINE - 120} ${new Array(40).fill(0).map((_, i) => `Q${-300 + i * 120} ${LINE - 220 - random(`h${i}`) * 160} ${-240 + i * 120} ${LINE - 120}`).join(" ")} L4400 ${LINE + 900} L-400 ${LINE + 900} Z`} fill={b.c.grid} opacity={0.35} /> },
      {
        d: 1, node: (
          <g fontFamily={b.display}>
            <rect x={-600} y={LINE} width={5000} height={700} fill="#000" opacity={0.22} />
            <line x1={-600} x2={4400} y1={LINE} y2={LINE} stroke={b.c.accent} strokeWidth={10} />
            {YEARS.map((y, k) => {
              const passed = Math.max(0, Math.min(1, (st.pos[0] - X(k) + 260) / 160));
              return (
                <g key={y} transform={`translate(${X(k)} ${LINE})`}>
                  <circle r={18 + passed * 8} fill={passed > 0.5 ? b.c.accent : b.c.bg1} stroke={b.c.accent} strokeWidth={6} />
                  <g transform={`translate(0 ${-480}) scale(${0.6 + passed * 0.4})`} opacity={0.35 + passed * 0.65}>
                    <rect x={-120} y={-60} width={240} height={100} rx={20} fill={b.c.panel} stroke={b.c.accent} strokeWidth={4} />
                    <text y={10} textAnchor="middle" fontSize={62} fontWeight={700} fill={b.c.panelInk}>{y}</text>
                  </g>
                  <line y1={-18} y2={-420} stroke={b.c.accent} strokeWidth={3} opacity={0.5 * passed} strokeDasharray="8 10" />
                </g>
              );
            })}
          </g>
        ),
      }],
  };
};

// ---------- 6. scale and comparison ----------
const scaleScene: SceneFn = ({ brand: b, dur, words, W, H }) => {
  const at = wordAt(words, dur);
  const tB = at("big", 0.45), tR = at("really", 0.7);
  const M = 230, G = 1780, cm = { char: 0.4, person: 1.7, giraffe: 5 };
  const XP = 560, XG = 1020;
  const giraffe = (h: number) => {
    const u = h / 5;
    return (
      <g fill={b.c.accent2}>
        <rect x={-0.55 * u} y={-2.2 * u} width={1.3 * u} height={0.75 * u} rx={0.3 * u} />
        {[-0.45, -0.2, 0.45, 0.65].map((x, i) => <rect key={i} x={x * u} y={-1.6 * u} width={0.13 * u} height={1.6 * u} rx={0.05 * u} />)}
        <path d={`M${0.45 * u} ${-2.1 * u} L${0.8 * u} ${-4.6 * u} L${1.05 * u} ${-4.6 * u} L${0.75 * u} ${-2.0 * u} Z`} />
        <ellipse cx={1.0 * u} cy={-4.7 * u} rx={0.32 * u} ry={0.16 * u} />
        <rect x={0.82 * u} y={-5.0 * u} width={0.05 * u} height={0.2 * u} /><rect x={0.95 * u} y={-5.0 * u} width={0.05 * u} height={0.2 * u} />
      </g>
    );
  };
  const person = (h: number) => (
    <g fill={b.c.grid}>
      <circle cy={-h * 0.92} r={h * 0.075} />
      <rect x={-h * 0.11} y={-h * 0.83} width={h * 0.22} height={h * 0.42} rx={h * 0.06} />
      <rect x={-h * 0.1} y={-h * 0.45} width={h * 0.085} height={h * 0.45} rx={h * 0.03} /><rect x={h * 0.015} y={-h * 0.45} width={h * 0.085} height={h * 0.45} rx={h * 0.03} />
    </g>
  );
  const ruler = (x: number, h: number, label: string, t: number, t0: number) => {
    const k = Math.max(0, Math.min(1, (t - t0) / 0.6));
    return (
      <g opacity={k} fontFamily={b.text}>
        <line x1={x} x2={x} y1={G} y2={G - h * k} stroke={b.c.accent} strokeWidth={5} />
        <line x1={x - 18} x2={x + 18} y1={G - h * k} y2={G - h * k} stroke={b.c.accent} strokeWidth={5} />
        <text x={x + 26} y={G - h * k + 16} fontSize={44} fontWeight={700} fill={b.c.ink}>{label}</text>
      </g>
    );
  };
  return {
    actor: {
      ...base(b, sz(b, cm.char * M), 0), x: [{ t: 0, v: 300 }], y: G,
      expr: [{ t: 0, v: "happy" }, { t: tB, v: "surprised" }, { t: tR, v: "excited" }],
      arms: { L: [{ t: 0, g: "explain" }, { t: tB, g: "rest" }], R: [{ t: 0, g: "explain" }, { t: tR, g: "point", at: "ghead" }] },
      look: [{ t: 0, at: "cam" }, { t: tB, at: "ghead" }],
      turn: [{ t: 0, v: 0 }, { t: tB, v: 0.5 }],
      beats: [{ t: tB + 0.1, b: "recoil" }],
    },
    shots: [{ t: 0, c: "head", zoom: 5 }, { t: Math.max(0.5, tB - 0.5), c: [700, 1230], zoom: 0.8, dur: 1.0 }],
    targets: { ghead: [XG + (5 * M) / 5, G - 4.7 * M] },
    tag: "Approximate sizes",
    layers: (t) => [...backdrop(b, t, W, H, 1.6), {
      d: 1, node: (
        <g>
          <rect x={-800} y={G} width={4000} height={900} fill="#000" opacity={0.25} />
          <g transform={`translate(${XG} ${G})`}>{giraffe(cm.giraffe * M)}</g>
          <g transform={`translate(${XP} ${G})`}>{person(cm.person * M)}</g>
          {ruler(220, cm.char * M, `${b.rig.name} 40 cm`, t, tB + 0.4)}
          {ruler(XP - 120, cm.person * M, "1.7 m", t, tB + 0.7)}
          {ruler(XG - 140, cm.giraffe * M, "≈ 5 m", t, tB + 1.0)}
        </g>
      ),
    }],
  };
};

// ---------- 7. generative-art essay ----------
const wonder: SceneFn = ({ brand: b, dur, words, W, H }) => {
  const at = wordAt(words, dur);
  const tS = at("stop", 0.45), tW = at("wonder", 0.75);
  const seeds = new Array(170).fill(0).map((_, i) => [random(`gx${i}`) * (W + 400) - 200, random(`gy${i}`) * (H + 200) - 100] as Pt);
  return {
    actor: {
      ...base(b, sz(b, 760), 0), x: [{ t: 0, v: 540 }], y: 2080,
      expr: [{ t: 0, v: "happy" }, { t: tS, v: "curious" }, { t: tW, v: "happy" }],
      arms: { L: [{ t: 0, g: "rest" }], R: [{ t: 0, g: "rest" }, { t: 0.4, g: "present" }, { t: tW, g: "reach", at: "float" }] },
      look: [{ t: 0, at: "cam" }, { t: 0.5, at: "hand" }, { t: tS, at: "float" }, { t: tW + 0.6, at: "cam" }],
      turn: [{ t: 0, v: 0.25 }],
    },
    shots: [{ t: 0, c: "head", zoom: 1.15 }, { t: 0.3, c: "head", zoom: 1.35, dur: dur }],
    targets: { float: (t) => [820 + Math.sin(t) * 30, 820 + Math.cos(t * 0.8) * 30], hand: [800, 1000] },
    captions: true,
    layers: (t, st) => {
      const hand = st.toWorld(st.body.hands.R.p);
      const trails = seeds.map((s0, i) => {
        let p: Pt = [s0[0] + t * 18, s0[1]];
        const pts: string[] = [];
        for (let k = 0; k < 14; k++) {
          let a = noise2D("flow", p[0] * 0.0022, p[1] * 0.0022 + t * 0.06) * Math.PI * 2;
          const d = Math.hypot(p[0] - hand[0], p[1] - hand[1]);
          const sw = Math.exp(-((d / 300) ** 2)) * 1.6;
          a = a * (1 - Math.min(1, sw)) + (Math.atan2(p[1] - hand[1], p[0] - hand[0]) + Math.PI / 2) * Math.min(1, sw);
          p = [p[0] + Math.cos(a) * 22, p[1] + Math.sin(a) * 22];
          pts.push(`${p[0].toFixed(0)},${p[1].toFixed(0)}`);
        }
        return <polyline key={i} points={pts.join(" ")} fill="none" stroke={i % 3 === 0 ? b.c.accent : i % 3 === 1 ? b.c.accent2 : b.c.ink} strokeWidth={7} strokeLinecap="round" opacity={0.45 + 0.25 * Math.sin(t * 2 + i)} />;
      });
      return [...backdrop(b, t, W, H), { d: 1, node: <g>{trails}</g> }];
    },
  };
};

// ---------- 8. outro / brand card ----------
const outro: SceneFn = ({ brand: b, dur, words, W, H, fps }) => {
  const at = wordAt(words, dur);
  const tSee = at("see", 0.4), tEnd = dur - 1.0;
  const walkOff = b.exit === "walk";
  return {
    actor: {
      ...base(b, sz(b, 560), 0),
      x: walkOff ? [{ t: 0, v: 540 }, { t: tEnd, v: 540 }, { t: dur, v: 1400, ease: "in" }] : [{ t: 0, v: 540 }], y: 1760,
      expr: [{ t: 0, v: "happy" }, { t: tSee, v: "excited" }, { t: tEnd - 0.4, v: "laughing" }],
      arms: { L: [{ t: 0, g: "rest" }, { t: tSee, g: "present" }, { t: tEnd, g: "rest" }], R: [{ t: 0, g: "explain" }, { t: tSee, g: "wave" }, { t: tEnd + 0.4, g: "rest" }] },
      look: [{ t: 0, at: "cam" }],
      beats: [{ t: tSee, b: "hop" }],
      turn: walkOff ? [{ t: 0, v: 0 }, { t: tEnd, v: 0 }, { t: tEnd + 0.3, v: 0.6 }] : [{ t: 0, v: 0 }],
    },
    shots: [{ t: 0, c: "head", zoom: 1.45 }, { t: tSee - 0.2, c: [540, 1000], zoom: 1, dur: 0.8 }],
    targets: {},
    captions: true,
    layers: (t) => [...backdrop(b, t, W, H), {
      d: 0.8, html: true, node: (
        <div style={{ position: "absolute", left: 0, top: 560, width: W, textAlign: "center", fontFamily: b.display, fontWeight: 700, color: b.c.accent, fontSize: b.id === "glim" ? 170 : 140, letterSpacing: 6, lineHeight: 1 }}>
          {b.show.split("").map((ch, i) => { const s = spring({ frame: Math.round((t - tSee + 0.3 - i * 0.04) * fps), fps, config: { damping: 12 } }); return <span key={i} style={{ display: "inline-block", transform: `translateY(${(1 - s) * 120}px)`, opacity: s }}>{ch === " " ? " " : ch}</span>; })}
          <div style={{ fontFamily: b.text, fontSize: 46, color: b.c.ink, letterSpacing: 2, marginTop: 30, opacity: Math.max(0, Math.min(1, (t - tSee - 0.6) / 0.4)) }}>with {b.rig.name} · new episode every week</div>
        </div>
      ),
    }],
  };
};

export const SCENES: Record<string, SceneFn> = { kinetic, data, map, quiz, timeline, scale: scaleScene, generative: wonder, outro };
