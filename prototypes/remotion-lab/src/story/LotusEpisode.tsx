// Lotus episode renderer. Generated art only: plates and Lotus cut-outs come from the studio pipeline.
// Code does camera, parallax, compositing light, genre grade, atmosphere (behind Lotus only),
// captions, transitions and the ember outro. It never draws or recolours the character:
// scene tint on Lotus is capped at the canon lighting budget (12%).
import React from "react";
import { AbsoluteFill, Html5Audio, Img, Sequence, interpolate, staticFile, useCurrentFrame, Easing, CalculateMetadataFunction } from "remotion";
import { noise2D } from "@remotion/noise";
import { family } from "../styles/fonts";

type Pose = { src: string; frame: string; w: number; h: number; lantern: [number, number] | null; head: number[] | null; touches_bottom: boolean };
type Shot = { start: number; end: number; plate: string | null; cam: string; frame: string; lotus: string; pose: Pose | null; lantern: string; act: string; beat: number; part: number; indoor?: boolean };
type Render = { id: string; title: string; genre: string; series: { title: string; episode: number } | null; fps: number; total: number;
  grade: { sat: number; contrast: number; tint: string; tint_amt: number; vignette: number; grain: number; bloom: number };
  atmosphere: string[]; transitions: string[]; shots: Shot[]; captions: { start: number; end: number; text: string }[];
  outro: { at: number; ember: number; line: string | null }; audio: string };
export type LotusProps = { id: string; data?: Render };

const W = 1080, H = 1920, LIGHT_BUDGET = 0.12;
const ease = Easing.inOut(Easing.sin);

export const calcLotus: CalculateMetadataFunction<LotusProps> = async ({ props }) => {
  const data: Render = await (await fetch(staticFile(`lotus/${props.id}/render.json`))).json();
  return { durationInFrames: Math.ceil(data.total * 30), props: { ...props, data } };
};

// camera moves: [x, y, zoom, rotate] at start and end (plate centre offsets in output px)
const MOVES: Record<string, (k: number, t: number) => [number, number, number, number]> = {
  "slow-push": (k) => [0, 0, 1 + 0.14 * k, 0],
  "static-hold": (k) => [0, 0, 1.04 + 0.01 * k, 0],
  "orbit-drift": (k) => [-50 + 100 * k, 0, 1.1, 0],
  rise: (k) => [0, 90 - 160 * k, 1.08, 0],
  "parallax-glide": (k) => [60 - 120 * k, 0, 1.1, 0],
  "creep-track": (k) => [-40 * k, 0, 1 + 0.1 * k, 0],
  "dutch-drift": (k) => [0, 0, 1.08, 2.8 * k],
  "snap-zoom": (k, t) => [0, 0, 1 + 0.22 * Math.min(1, t / 0.25), 0],
  "crane-down": (k) => [0, -110 + 150 * k, 1.1, 0],
  "pan-reveal": (k) => [-120 + 180 * k, 0, 1.12, 0],
  "rack-detail": (k) => [0, 0, 1.15 + 0.08 * k, 0],
  drift: (k, t) => [noise2D("dx", t * 0.2, 0) * 30, noise2D("dy", t * 0.2, 0) * 20, 1.06, 0],
  "whip-pan": (k, t) => [Math.max(0, 1 - t / 0.25) * 600, 0, 1.06, 0],
  shake: (k, t) => [noise2D("sx", t * 6, 0) * 14, noise2D("sy", t * 6, 0) * 10, 1.08, 0],
};
const cam = (s: Shot, t: number) => (MOVES[s.cam] || MOVES["static-hold"])(ease(Math.min(1, t / Math.max(0.1, s.end - s.start))), t);

// where Lotus stands: height in px, x centre, bottom y. Alternates sides so she never blocks the subject.
function place(s: Shot, p: Pose) {
  // Foreground staging: generated plates have no known floor, so she is anchored to the frame edges
  // (feet just below the bottom edge; close-up heads never show the pose image's top edge).
  const side = s.beat % 2 ? 1 : -1;
  const isUpper = p.frame === "upper" || p.frame === "face";
  const headTop = p.head ? p.head[1] : 0;
  if (isUpper) {
    // if the head touches the image top, push the image top 3% above the frame
    const top = headTop < 0.01 ? -H * 0.03 : H * 0.12;
    // the pose image is cut at the waist: its bottom edge must sit below the frame (camera moves included)
    const h = Math.max(s.lotus === "narrate" ? H * 0.86 : H * 0.8, H * 1.08 - top);
    return { h, x: W / 2 + (s.lotus === "narrate" ? 0 : side * 150), bottom: top + h, blurBg: s.lotus === "narrate" ? 9 : 3 };
  }
  if (s.lotus === "witness") return { h: H * 0.62, x: W / 2 + side * 290, bottom: H * 1.03, blurBg: 1 };
  if (s.lotus === "narrate") return { h: H * 1.25, x: W / 2, bottom: H * 1.45, blurBg: 9 };
  if (s.frame === "cowboy" || s.frame === "upper" || s.frame === "detail") return { h: H * 1.15, x: W / 2 + side * 210, bottom: H * 1.32, blurBg: 3 };
  return { h: H * 0.74, x: W / 2 + side * 230, bottom: H * 1.04, blurBg: 1 };
}

const Plate: React.FC<{ s: Shot; t: number; blur: number; g: Render["grade"] }> = ({ s, t, blur, g }) => {
  const [x, y, z, r] = cam(s, t);
  const sc = (H / 1216) * z;
  if (!s.plate) return <AbsoluteFill style={{ background: "radial-gradient(circle at 50% 40%, #1b2530, #05070a)" }} />;
  return (
    <AbsoluteFill style={{ filter: `saturate(${g.sat}) contrast(${g.contrast}) blur(${blur}px)`, transform: `rotate(${r}deg)` }}>
      <Img src={staticFile(s.plate)} style={{ position: "absolute", width: 832 * sc, height: 1216 * sc, left: W / 2 - 416 * sc + x, top: H / 2 - 608 * sc + y }} />
      <AbsoluteFill style={{ background: g.tint, opacity: g.tint_amt, mixBlendMode: "soft-light" }} />
    </AbsoluteFill>
  );
};

const Lotus: React.FC<{ s: Shot; t: number; g: Render["grade"] }> = ({ s, t, g }) => {
  const p = s.pose!;
  const L = place(s, p);
  const [cx, cy, z] = cam(s, t);
  const h = L.h * (0.96 + 0.04 * z), w = (h * p.w) / p.h;
  const breathe = 1 + 0.007 * Math.sin((t * 2 * Math.PI) / 3.8);
  const sway = 0.35 * Math.sin((t * 2 * Math.PI) / 5.3);
  // fade in only when a beat starts; a beat split into several shots keeps her on screen (no flicker at the cut)
  const enter = s.part > 0 ? 1 : interpolate(t, [0, 0.35], [0, 1], { extrapolateRight: "clamp" });
  const walk = s.pose?.src.includes("--walk--") ? interpolate(t, [0, s.end - s.start], [-30, 30]) : 0;
  const left = L.x - w / 2 + cx * 1.18 + walk, top = L.bottom - h + cy * 1.18 + (1 - enter) * 24;
  const flame = 0.8 + 0.2 * noise2D("fl" + s.beat, t * 7, 0);
  const lx = p.lantern ? left + p.lantern[0] * w : 0, ly = p.lantern ? top + p.lantern[1] * h : 0;
  const mask = { WebkitMaskImage: `url(${staticFile(p.src)})`, WebkitMaskSize: "100% 100%", maskImage: `url(${staticFile(p.src)})`, maskSize: "100% 100%" } as React.CSSProperties;
  return (
    <AbsoluteFill style={{ opacity: enter }}>
      {!p.touches_bottom || L.bottom < H ? <div style={{ position: "absolute", left: L.x - w * 0.35 + cx, top: L.bottom - h * 0.025 + cy, width: w * 0.7, height: h * 0.05, borderRadius: "50%", background: "rgba(0,0,0,0.45)", filter: "blur(14px)" }} /> : null}
      <div style={{ position: "absolute", left, top, width: w, height: h, transform: `scale(${breathe}) rotate(${sway}deg)`, transformOrigin: "50% 100%" }}>
        <Img src={staticFile(p.src)} style={{ width: "100%", height: "100%", filter: `drop-shadow(0 0 5px ${s.lantern}55)` }} />
        {/* scene light on Lotus, capped by the identity lighting budget */}
        <div style={{ position: "absolute", inset: 0, background: g.tint, opacity: Math.min(LIGHT_BUDGET, g.tint_amt * 0.6), mixBlendMode: "multiply", ...mask }} />
        <div style={{ position: "absolute", inset: 0, background: `linear-gradient(${s.beat % 2 ? 260 : 100}deg, ${s.lantern}00 55%, ${s.lantern} 100%)`, opacity: 0.1, mixBlendMode: "screen", ...mask }} />
      </div>
      {p.lantern ? <div style={{ position: "absolute", left: lx - 260, top: ly - 260, width: 520, height: 520, borderRadius: "50%", background: `radial-gradient(circle, ${s.lantern}cc 0%, ${s.lantern}33 30%, transparent 65%)`, opacity: 0.55 * flame * (0.5 + g.bloom), mixBlendMode: "screen" }} /> : null}
    </AbsoluteFill>
  );
};

// atmosphere: behind Lotus only, so weather and particles can never alter her look
const PRESET: Record<string, { n: number; col: string; size: [number, number]; vy: number; vx: number; streak?: boolean; glow?: boolean }> = {
  rain: { n: 140, col: "#a9c4e8", size: [1.4, 2.2], vy: 2600, vx: -200, streak: true }, "rain-window": { n: 60, col: "#a9c4e8", size: [1.2, 2], vy: 1400, vx: 0, streak: true },
  dust: { n: 60, col: "#e8dcc0", size: [1.5, 3.5], vy: -20, vx: 15 }, "dust-motes": { n: 70, col: "#fff3d6", size: [1.5, 4], vy: -15, vx: 10, glow: true },
  embers: { n: 45, col: "#ff9a4a", size: [2, 4.5], vy: -110, vx: 25, glow: true }, sparkles: { n: 40, col: "#fff4b0", size: [2, 5], vy: -40, vx: 0, glow: true },
  "falling-ash": { n: 70, col: "#b8b2aa", size: [2, 4], vy: 70, vx: 20 }, "falling-petals": { n: 35, col: "#ffc4d6", size: [4, 8], vy: 90, vx: 40 },
  confetti: { n: 60, col: "#ffd25a", size: [4, 8], vy: 160, vx: 30 }, "dust-puffs": { n: 18, col: "#f2e6d0", size: [8, 18], vy: -30, vx: 10 },
  stars: { n: 90, col: "#ffffff", size: [1, 2.5], vy: 0, vx: 0, glow: true }, starfield: { n: 120, col: "#dfe9ff", size: [1, 2.6], vy: 0, vx: -12, glow: true },
  "floating-particles": { n: 50, col: "#e9f2ff", size: [1.5, 3.5], vy: -12, vx: 6, glow: true }, smoke: { n: 14, col: "#9aa3ad", size: [60, 140], vy: -25, vx: 10 },
  sand: { n: 90, col: "#e2c48a", size: [1, 2.4], vy: 10, vx: 260, streak: true },
};
const WEATHER = new Set(["rain", "snow", "sand", "falling-ash", "falling-petals"]);
const Atmosphere: React.FC<{ kinds: string[]; t: number }> = ({ kinds, t }) => (
  <AbsoluteFill style={{ pointerEvents: "none" }}>
    {kinds.map((k) => {
      if (k === "fog" || k === "mist") return <AbsoluteFill key={k} style={{ background: "linear-gradient(0deg, rgba(200,210,220,0.22), transparent 45%)", transform: `translateX(${Math.sin(t * 0.2) * 40}px)` }} />;
      if (k === "flicker" || k === "hologram-flicker") return <AbsoluteFill key={k} style={{ background: "#000", opacity: Math.max(0, noise2D(k, t * 8, 0) - 0.55) * 0.9 }} />;
      if (k === "light-leaks") return <AbsoluteFill key={k} style={{ background: "radial-gradient(circle at 85% 15%, rgba(255,180,90,0.35), transparent 50%)", mixBlendMode: "screen" }} />;
      const p = PRESET[k];
      if (!p) return null;
      return Array.from({ length: p.n }, (_, i) => {
        const r = (s: string) => (noise2D(k + s, i * 13.7, 0) + 1) / 2;
        const sz = p.size[0] + (p.size[1] - p.size[0]) * r("s");
        const x = ((r("x") * W + p.vx * t) % W + W) % W, y = ((r("y") * H + p.vy * t * (0.6 + 0.6 * r("v"))) % H + H) % H;
        const tw = p.glow ? 0.5 + 0.5 * Math.sin(t * 3 + i) : 1;
        return <div key={k + i} style={{ position: "absolute", left: x, top: y, width: sz, height: p.streak ? sz * 18 : sz, borderRadius: p.streak ? 2 : "50%", background: p.col, opacity: (0.35 + 0.4 * r("o")) * tw, boxShadow: p.glow ? `0 0 ${sz * 3}px ${p.col}` : undefined, transform: p.streak ? `rotate(${Math.atan2(-p.vx, p.vy)}rad)` : undefined }} />;
      });
    })}
  </AbsoluteFill>
);

const Finish: React.FC<{ g: Render["grade"]; t: number }> = ({ g, t }) => (
  <svg width={W} height={H} style={{ position: "absolute", inset: 0 }}>
    <defs>
      <radialGradient id="lv" cx="0.5" cy="0.5" r="0.75"><stop offset="0.5" stopColor="#000" stopOpacity={0} /><stop offset="1" stopColor="#000" stopOpacity={g.vignette} /></radialGradient>
      <filter id="lg"><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves={1} seed={Math.floor(t * 24) % 50} /><feColorMatrix values={`0 0 0 0 0.5  0 0 0 0 0.5  0 0 0 0 0.5  0 0 0 ${g.grain} 0`} /></filter>
    </defs>
    <rect width={W} height={H} fill="url(#lv)" /><rect width={W} height={H} filter="url(#lg)" style={{ mixBlendMode: "overlay" }} />
  </svg>
);

const ShotView: React.FC<{ s: Shot; d: Render }> = ({ s, d }) => {
  const t = useCurrentFrame() / 30;
  const L = s.pose && s.lotus !== "absent" ? place(s, s.pose) : null;
  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      <Plate s={s} t={t} blur={L?.blurBg ?? 0} g={d.grade} />
      <Atmosphere kinds={s.indoor ? d.atmosphere.filter((k) => !WEATHER.has(k)) : d.atmosphere} t={t + s.start} />
      {L ? <Lotus s={s} t={t} g={d.grade} /> : null}
    </AbsoluteFill>
  );
};

// transition into a shot: first beat of each act gets the genre's transition; twists get the second one
function transition(d: Render, s: Shot, t: number) {
  if (s.part > 0 || s.beat === 0) return null;
  const kind = ["twist", "reveal", "cliffhanger", "turn"].includes(s.act) ? d.transitions[Math.min(1, d.transitions.length - 1)] : d.transitions[0];
  const k = t - s.start;
  if (k < 0 || k > 0.4) return null;
  if (kind === "dip-black" || kind === "fade-white" || kind === "dissolve") return <AbsoluteFill style={{ background: kind === "fade-white" ? "#fff" : "#000", opacity: interpolate(k, [0, 0.4], [kind === "dissolve" ? 0.6 : 1, 0]) }} />;
  if (kind === "flash-cut") return <AbsoluteFill style={{ background: "#fff", opacity: interpolate(k, [0, 0.12], [0.9, 0], { extrapolateRight: "clamp" }) }} />;
  if (kind === "glitch") return <AbsoluteFill style={{ background: "repeating-linear-gradient(0deg, rgba(120,220,255,0.18) 0 3px, transparent 3px 7px)", opacity: interpolate(k, [0, 0.25], [1, 0], { extrapolateRight: "clamp" }), transform: `translateX(${Math.sin(k * 90) * 12}px)` }} />;
  return null;
}

export const LotusEpisode: React.FC<LotusProps> = ({ data: d }) => {
  const f = useCurrentFrame(), t = f / 30;
  if (!d) return null;
  const cap = d.captions.find((c) => t >= c.start && t < c.end + 0.08);
  const o = d.outro;
  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      {d.shots.map((s, i) => (
        <Sequence key={i} from={Math.round(s.start * 30)} durationInFrames={Math.max(1, Math.round((i === d.shots.length - 1 ? d.total : s.end) * 30) - Math.round(s.start * 30))}>
          <ShotView s={s} d={d} />
        </Sequence>
      ))}
      {d.shots.map((s, i) => <React.Fragment key={"tr" + i}>{transition(d, s, t)}</React.Fragment>)}
      <Finish g={d.grade} t={t} />
      {d.series && t > 0.8 && t < 4 ? <div style={{ position: "absolute", top: 150, width: W, textAlign: "center", fontFamily: family.Inter, fontWeight: 700, fontSize: 30, letterSpacing: 6, color: "#e9efe9", opacity: interpolate(t, [0.8, 1.2, 3.5, 4], [0, 0.85, 0.85, 0]) }}>{d.series.title.toUpperCase()} · EPISODE {d.series.episode}</div> : null}
      {cap ? (
        <AbsoluteFill style={{ justifyContent: "flex-end", alignItems: "center", paddingBottom: 430 }}>
          <div style={{ maxWidth: 900, textAlign: "center", fontFamily: family.Inter, fontWeight: 800, fontSize: 58, lineHeight: 1.15, color: "#fff", textShadow: "0 3px 0 #000, 0 0 22px #000d" }}>{cap.text}</div>
        </AbsoluteFill>
      ) : null}
      {t > o.at ? <Outro t={t - o.at} n={o.ember} line={o.line} /> : null}
      <Html5Audio src={staticFile(d.audio)} />
    </AbsoluteFill>
  );
};

// ember outro: a spark rises and settles; the ember counter is the recurring lore beat
const Outro: React.FC<{ t: number; n: number; line: string | null }> = ({ t, n, line }) => {
  const k = interpolate(t, [0, 1.4], [0, 1], { extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
  return (
    <AbsoluteFill>
      <AbsoluteFill style={{ background: "#000", opacity: interpolate(t, [0, 0.6], [0, 0.65], { extrapolateRight: "clamp" }) }} />
      <div style={{ position: "absolute", left: W / 2 - 14 + Math.sin(t * 5) * 30 * (1 - k), top: 1500 - 560 * k, width: 28, height: 28, borderRadius: "50%", background: "#bfffd2", boxShadow: "0 0 40px 18px #5fe38f88" }} />
      <div style={{ position: "absolute", top: 1660, width: W, textAlign: "center", fontFamily: family.Inter, fontWeight: 700, fontSize: 32, letterSpacing: 8, color: "#cfe9d6", opacity: k, textShadow: "0 2px 8px #000" }}>EMBER {String(n).padStart(3, "0")}</div>
      {line ? <div style={{ position: "absolute", top: 1720, width: W, textAlign: "center", fontFamily: family.Inter, fontWeight: 600, fontSize: 40, color: "#fff", opacity: k }}>{line}</div> : null}
    </AbsoluteFill>
  );
};
