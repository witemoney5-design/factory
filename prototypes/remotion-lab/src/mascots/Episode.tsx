import React, { useEffect, useState } from "react";
import { AbsoluteFill, Html5Audio, Sequence, cancelRender, continueRender, delayRender, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig, Easing } from "remotion";
import { noise2D } from "@remotion/noise";
import { createTikTokStyleCaptions, type Caption } from "@remotion/captions";
import { family } from "../styles/fonts";
import { OPENNESS, blinkAt, exprAt, poseAt, visemeAt, type ExprName, type Key, type MouthCue } from "./rig";
import { CHARS, type CharId } from "./Sheet";
import { BrambleBall } from "./Bramble";
import { Archive, NightGrid, SeaLab } from "./Scenes";

type Cfg = {
  id: CharId; show: string; offset: number; bg: React.FC<{ t: number; cam: number }>;
  font: string; capColor: string; capHi: string; capStyle: React.CSSProperties;
  expr: Key<ExprName>[]; pose: Key<string>[]; look: Key<string>[]; morph?: Key<string>[];
  card: { at: number; node: (t: number) => React.ReactNode };
};
const LOOKS: Record<string, [number, number]> = { cam: [0, 0], card: [0.7, -0.8], up: [0, -0.8], side: [-0.7, -0.2] };

const Card: React.FC<{ t: number; children: React.ReactNode; bg: string; border: string; tilt?: number }> = ({ t, children, bg, border, tilt = 0 }) => (
  <div style={{ position: "absolute", left: 90, top: 170, width: 900, height: 560, borderRadius: 36, background: bg, border: `6px solid ${border}`, overflow: "hidden", transform: `scale(${t}) rotate(${(1 - t) * -6 + tilt}deg)`, opacity: Math.min(1, t * 1.5), boxShadow: "0 30px 80px rgba(0,0,0,.45)" }}>{children}</div>
);

const SEPI: Cfg = {
  id: "sepi", show: "INK & WONDER", offset: 0.6, bg: SeaLab, font: family.SpaceGrotesk, capColor: "#ffffff", capHi: "#7cf2ff", capStyle: { fontWeight: 700 },
  expr: [{ t: 0, v: "happy" }, { t: 1.5, v: "curious" }, { t: 2.8, v: "excited" }, { t: 4.4, v: "happy" }, { t: 5.2, v: "excited" }, { t: 5.6, v: "curious" }, { t: 6.0, v: "skeptical" }, { t: 6.4, v: "happy" }, { t: 7.0, v: "surprised" }, { t: 8.3, v: "happy" }, { t: 9.3, v: "curious" }, { t: 10.9, v: "thinking" }, { t: 11.7, v: "excited" }, { t: 12.6, v: "laughing" }],
  pose: [{ t: 0, v: "wave" }, { t: 1.5, v: "rest" }, { t: 2.8, v: "present" }, { t: 4.6, v: "rest" }, { t: 9.4, v: "point" }, { t: 12.6, v: "present" }],
  look: [{ t: 0, v: "cam" }, { t: 9.4, v: "card" }, { t: 10.6, v: "cam" }, { t: 10.9, v: "up" }, { t: 11.6, v: "cam" }],
  card: { at: 9.3, node: (t) => (
    <svg width={900} height={560} viewBox="0 0 900 560">
      <defs><radialGradient id="pl" cx="0.35" cy="0.35" r="0.7"><stop offset="0" stopColor="#6fd3ff" /><stop offset="1" stopColor="#123f8a" /></radialGradient></defs>
      {new Array(40).fill(0).map((_, i) => <circle key={i} cx={(i * 97) % 900} cy={(i * 53) % 560} r={1.6} fill="#fff" opacity={0.5} />)}
      <circle cx={300} cy={290} r={190} fill="url(#pl)" />
      {[0, 1, 2].map((b) => <ellipse key={b} cx={300} cy={230 + b * 60} rx={185 - b * 10} ry={14} fill="#9fe6ff" opacity={0.18} />)}
      {new Array(26).fill(0).map((_, i) => { const x = ((i * 61 + t * 900) % 700) + 20, y = ((i * 89 + t * 400) % 420) + 80; return <line key={i} x1={x} y1={y} x2={x + 46} y2={y + 14} stroke="#e8fbff" strokeWidth={4} strokeLinecap="round" opacity={0.75} />; })}
      <text x={540} y={250} fill="#e8fbff" fontSize={64} fontFamily={family.SpaceGrotesk} fontWeight={700}>Glass rain?</text>
      <text x={540} y={310} fill="#9fe6ff" fontSize={34} fontFamily={family.SpaceGrotesk}>Exoplanet HD 189733 b</text>
    </svg>
  ) },
};
const BRAMBLE: Cfg = {
  id: "bramble", show: "FIELD NOTES", offset: 1.1, bg: Archive, font: family.PlayfairDisplay, capColor: "#fbeed2", capHi: "#ffc164", capStyle: { fontWeight: 700 },
  expr: [{ t: 0, v: "neutral" }, { t: 0.2, v: "happy" }, { t: 2.2, v: "curious" }, { t: 3.3, v: "thinking" }, { t: 4.4, v: "curious" }, { t: 5.8, v: "happy" }, { t: 7.3, v: "happy" }, { t: 9.4, v: "skeptical" }, { t: 10.3, v: "curious" }, { t: 11.9, v: "surprised" }, { t: 12.9, v: "happy" }],
  pose: [{ t: 0, v: "rest" }, { t: 0.2, v: "wave" }, { t: 2.0, v: "rest" }, { t: 3.3, v: "think" }, { t: 5.6, v: "present" }, { t: 7.3, v: "rest" }, { t: 10.3, v: "point" }, { t: 12.9, v: "rest" }],
  look: [{ t: 0, v: "cam" }, { t: 3.3, v: "up" }, { t: 4.4, v: "cam" }, { t: 10.3, v: "card" }, { t: 11.5, v: "cam" }],
  card: { at: 10.3, node: (t) => {
    const tide = 0.5 + 0.5 * Math.sin(t * 2.2);
    return (
      <svg width={900} height={560} viewBox="0 0 900 560">
        <rect width={900} height={560} fill="#f1e2bf" />
        <rect x={18} y={18} width={864} height={524} fill="none" stroke="#8a6a3a" strokeWidth={3} strokeDasharray="10 8" />
        <path d="M120 380 Q260 300 330 220 Q360 170 400 210 Q470 280 620 380 Z" fill="#cdb88a" stroke="#5a4020" strokeWidth={4} />
        <path d="M120 380 L760 380" stroke="#5a4020" strokeWidth={3} />
        <path d={`M40 ${400 - tide * 50} Q200 ${385 - tide * 50} 360 ${400 - tide * 50} T680 ${400 - tide * 50} T900 ${400 - tide * 50} L900 560 L0 560 L0 ${400 - tide * 50} Z`} fill="#7fa7a8" opacity={0.75} />
        <path d="M620 382 L860 382" stroke="#7a5a30" strokeWidth={8} strokeDasharray="14 10" opacity={1 - tide} />
        <text x={60} y={100} fill="#3b2a18" fontSize={58} fontFamily={family.PlayfairDisplay} fontWeight={700}>Cut off by the tide</text>
        <text x={60} y={150} fill="#6a4e2a" fontSize={30} fontFamily={family.PlayfairDisplay}>a tidal island and its causeway</text>
      </svg>
    );
  } },
};
const GLIM: Cfg = {
  id: "glim", show: "BRIGHT IDEA", offset: 0.6, bg: NightGrid, font: family.Anton, capColor: "#ffffff", capHi: "#ffd23f", capStyle: { letterSpacing: 1 },
  expr: [{ t: 0, v: "excited" }, { t: 0.8, v: "happy" }, { t: 2.2, v: "curious" }, { t: 4.4, v: "excited" }, { t: 7.5, v: "curious" }, { t: 8.3, v: "thinking" }, { t: 10.2, v: "happy" }],
  pose: [{ t: 0, v: "wave" }, { t: 1.0, v: "rest" }, { t: 2.4, v: "present" }, { t: 4.4, v: "rest" }, { t: 7.6, v: "point" }, { t: 10.2, v: "wave" }],
  look: [{ t: 0, v: "cam" }, { t: 7.6, v: "card" }, { t: 9.0, v: "up" }, { t: 9.8, v: "cam" }],
  morph: [{ t: 0, v: "blob" }, { t: 4.85, v: "chart" }, { t: 5.5, v: "globe" }, { t: 6.25, v: "bolt" }, { t: 7.2, v: "blob" }],
  card: { at: 7.5, node: (t) => (
    <svg width={900} height={560} viewBox="0 0 900 560">
      <rect width={900} height={560} fill="#140f3a" />
      <circle cx={260} cy={290} r={170} fill="#1f6fd1" />
      <path d="M150 220 Q220 180 260 230 Q300 280 230 320 Q170 350 140 300 Z M300 160 Q360 170 380 230 Q350 250 320 220 Z M300 360 Q370 340 400 380 Q360 430 310 420 Z" fill="#3fb56a" />
      {[0, 1, 2, 3, 4].map((i) => { const on = Math.sin(t * 13 + i * 2.1) > 0.75; const a = i * 1.3; const x = 260 + Math.cos(a) * 120, y = 290 + Math.sin(a) * 110; return on ? <path key={i} d={`M${x} ${y - 30} L${x - 12} ${y} L${x + 4} ${y} L${x - 6} ${y + 30} L${x + 18} ${y - 6} L${x + 2} ${y - 6} Z`} fill="#fff27a" /> : null; })}
      <text x={470} y={250} fill="#ffd23f" fontSize={70} fontFamily={family.Anton}>? per second</text>
      <text x={470} y={305} fill="#cfc8ff" fontSize={28} fontFamily={family.SpaceGrotesk}>lightning flashes on Earth</text>
    </svg>
  ) },
};
export const CONFIGS = { sepi: SEPI, bramble: BRAMBLE, glim: GLIM };

function useJson<T>(file: string) {
  const [data, setData] = useState<T | null>(null);
  const [h] = useState(() => delayRender(file));
  useEffect(() => { fetch(staticFile(file)).then((r) => r.json()).then((d) => { setData(d); continueRender(h); }).catch((e) => cancelRender(e)); }, [file, h]);
  return data;
}

export const MascotEpisode: React.FC<{ char: CharId }> = ({ char }) => {
  const cfg = CONFIGS[char];
  const C = CHARS[char];
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const mouth = useJson<{ mouthCues: MouthCue[] }>(`mascots/${char}-mouth.json`);
  const caps = useJson<Caption[]>(`mascots/${char}-captions.json`);
  if (!mouth || !caps) return null;
  const t = frame / fps;
  const ts = t - cfg.offset; // speech time
  const sf = Math.round(ts * fps);
  const e = exprAt(sf, fps, cfg.expr);
  const pose = poseAt(sf, fps, cfg.pose);
  const lk = poseAt(sf, fps, cfg.look, 12);
  const look: [number, number] = [LOOKS[lk.from][0] + (LOOKS[lk.to][0] - LOOKS[lk.from][0]) * lk.t, LOOKS[lk.from][1] + (LOOKS[lk.to][1] - LOOKS[lk.from][1]) * lk.t];
  const morph = cfg.morph ? poseAt(sf, fps, cfg.morph, 10) : undefined;
  const v = ts < 0 ? "X" : visemeAt(sf, fps, mouth.mouthCues);
  const talk = OPENNESS[v];
  const blink = blinkAt(frame, char);
  const cardT = spring({ frame: sf - cfg.card.at * fps, fps, config: { damping: 14 } });
  const end = durationInFrames - 0.9 * fps;
  // camera: push in while talking, pull back for the card, handheld drift
  const push = interpolate(t, [0, cfg.card.at + cfg.offset - 0.3, cfg.card.at + cfg.offset + 0.4, 99], [1, 1.1, 1.0, 1.04], { extrapolateRight: "clamp", easing: Easing.inOut(Easing.cubic) });
  const camX = noise2D("cx", t * 0.25, 0) * 14, camY = noise2D("cy", t * 0.25, 1) * 10;
  const camShift = cardT * 1;
  // entrances and exits
  const enter = spring({ frame, fps, config: { damping: 15 }, durationInFrames: 24 });
  let charStyle: React.CSSProperties = {};
  let extra: React.ReactNode = null;
  const bob = Math.sin(t * 2.2) * 10 + noise2D("bob", t * 0.7, 0) * 8 - talk * 6;
  if (char === "sepi") charStyle = { transform: `translateY(${(1 - enter) * 900 + bob}px) rotate(${(1 - enter) * -12 + noise2D("tilt", t * 0.5, 0) * 3}deg)` };
  if (char === "glim") { const pop = spring({ frame, fps, config: { damping: 9, stiffness: 140 } }); charStyle = { transform: `translateY(${bob * 1.4}px) scale(${pop})` }; }
  if (char === "bramble") {
    const unf = interpolate(t, [0.85, 1.05], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    const out = interpolate(frame, [end, end + 8], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    const rollIn = interpolate(t, [0, 0.85], [-900, 0], { extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
    const rollOut = interpolate(frame, [end + 6, durationInFrames], [0, 1100], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.in(Easing.cubic) });
    const ball = Math.max(1 - unf, out);
    charStyle = { transform: `translateY(${bob * 0.4}px)`, opacity: 1 - ball };
    extra = ball > 0 ? (
      <svg width={1080} height={1920} style={{ position: "absolute" }}>
        <g transform={`translate(${90 + rollIn + rollOut} ${640}) scale(1.5)`} opacity={ball}><BrambleBall rot={(rollIn + rollOut) * 0.55} /></g>
      </svg>
    ) : null;
  }
  // captions
  const { pages } = createTikTokStyleCaptions({ captions: caps, combineTokensWithinMilliseconds: 700 });
  const ms = ts * 1000;
  const page = pages.find((p) => ms >= p.startMs && ms < p.startMs + p.durationMs + 250);
  // signature exits: Sepi ink cloud, Glim flash
  const exitT = interpolate(frame, [end, durationInFrames], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const introT = interpolate(t, [0, 0.5], [1, 0], { extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ overflow: "hidden", background: "#000" }}>
      <Sequence from={Math.round(cfg.offset * fps)}><Html5Audio src={staticFile(`mascots/${char}.wav`)} /></Sequence>
      <AbsoluteFill style={{ transform: `translate(${camX - camShift * 0}px, ${camY}px) scale(${push})`, transformOrigin: "50% 62%" }}>
        <cfg.bg t={t} cam={camShift} />
        {cardT > 0.01 && <Card t={cardT} bg={char === "bramble" ? "#f1e2bf" : char === "sepi" ? "#062b44" : "#140f3a"} border={char === "bramble" ? "#8a6a3a" : char === "sepi" ? "#7cf2ff" : "#ffd23f"}>{cfg.card.node(ts - cfg.card.at)}</Card>}
        <div style={{ position: "absolute", left: 90, top: 640 + cardT * 90, width: 900, height: 1050, transform: `scale(${1 - cardT * 0.12})`, transformOrigin: "50% 100%", ...charStyle }}>
          <svg width={900} height={1050} viewBox="0 0 600 700"><C e={e} v={v} blink={blink} look={look} pose={pose} time={t} talk={talk} id={`${char}-ep`} morph={morph} /></svg>
        </div>
        {extra}
      </AbsoluteFill>
      <div style={{ position: "absolute", left: 60, top: 60, padding: "14px 26px", borderRadius: 18, background: "rgba(0,0,0,.35)", color: cfg.capHi, fontFamily: family.SpaceGrotesk, fontWeight: 700, fontSize: 34, letterSpacing: 4 }}>{cfg.show}</div>
      <div style={{ position: "absolute", right: 60, top: 70, color: "rgba(255,255,255,.6)", fontFamily: family.SpaceGrotesk, fontSize: 26 }}>concept test · not for publication</div>
      <div style={{ position: "absolute", bottom: 150, left: 70, right: 70, textAlign: "center", fontFamily: cfg.font, fontSize: char === "glim" ? 92 : 78, lineHeight: 1.15, color: cfg.capColor, textShadow: "0 5px 0 rgba(0,0,0,.65), 0 0 24px rgba(0,0,0,.5)", ...cfg.capStyle }}>
        {page?.tokens.map((tk) => <span key={tk.fromMs} style={{ color: ms >= tk.fromMs && ms < tk.toMs ? cfg.capHi : cfg.capColor }}>{tk.text}</span>)}
      </div>
      {char === "sepi" && exitT > 0 && (
        <svg width={1080} height={1920} style={{ position: "absolute" }}>
          {new Array(9).fill(0).map((_, i) => <circle key={i} cx={540 + Math.cos(i * 0.7) * 160 * exitT} cy={1150 + Math.sin(i * 1.3) * 200 * exitT} r={Math.pow(exitT, 1.4) * (900 + i * 60)} fill="#0b0716" opacity={0.92} />)}
        </svg>
      )}
      {char === "glim" && exitT > 0 && <AbsoluteFill style={{ background: "#fff6d0", opacity: Math.sin(exitT * Math.PI) }} />}
      {introT > 0 && <AbsoluteFill style={{ background: char === "glim" ? "#fff6d0" : "#000", opacity: introT }} />}
    </AbsoluteFill>
  );
};
