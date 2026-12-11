import React, { useEffect, useMemo, useState } from "react";
import { AbsoluteFill, Easing, Html5Audio, cancelRender, continueRender, delayRender, interpolate, staticFile, useCurrentFrame, useVideoConfig, type CalculateMetadataFunction } from "remotion";
import "../styles/fonts";
import type { MouthCue } from "../mascots/rig";
import { actorAt, camAt, camTransform, type ActorScript, type Cam } from "./core";
import { BRANDS, type Brand } from "./brand";
import { SCENES, type SceneOut } from "./scenes";
import { ActorView, BrandBug, Captions, Tag, type Word } from "./Stage";

type Manifest = { total: number; segments: { id: string; style: string; text: string; start: number; end: number }[]; words: Word[] };
type CharId = Brand["id"];

function useJson<T>(file: string) {
  const [data, setData] = useState<T | null>(null);
  const [h] = useState(() => delayRender(file));
  useEffect(() => { fetch(staticFile(file)).then((r) => r.json()).then((d) => { setData(d); continueRender(h); }).catch((e) => cancelRender(e)); }, [file, h]);
  return data;
}
export const castMetadata: CalculateMetadataFunction<{ char: CharId }> = async ({ props }) => {
  const m = (await (await fetch(staticFile(`cast/${props.char}/manifest.json`))).json()) as Manifest;
  return { durationInFrames: Math.ceil(m.total * 30) };
};

const css = (cam: Cam, W: number, H: number, d: number) => {
  const z = Math.pow(cam.zoom, d), cx = W / 2 + (cam.c[0] - W / 2) * d, cy = H / 2 + (cam.c[1] - H / 2) * d;
  return `translate(${W / 2}px, ${H / 2}px) rotate(${cam.rot * d}deg) scale(${z}) translate(${-cx}px, ${-cy}px)`;
};

// One scene rendered at scene time ts: world layers at their parallax depth, the actor, captions.
const SceneView: React.FC<{ scene: SceneOut; brand: Brand; ts: number; mouth: MouthCue[]; frame: number; uid: string }> = ({ scene, brand, ts, mouth, frame, uid }) => {
  const { fps, width: W, height: H } = useVideoConfig();
  const st = actorAt(scene.actor, ts, fps, scene.targets, mouth, frame);
  const cam = camAt(scene.shots, ts, (u) => actorAt(scene.actor, u, fps, scene.targets, mouth, frame), W, H);
  const layers = scene.layers(ts, st, cam);
  const draw = (l: (typeof layers)[number], i: number) => l.html
    ? <div key={i} style={{ position: "absolute", left: 0, top: 0, width: W, height: H, transformOrigin: "0 0", transform: css(cam, W, H, l.d) }}>{l.node}</div>
    : <svg key={i} width={W} height={H} style={{ position: "absolute", overflow: "visible" }}><g transform={camTransform(cam, W, H, l.d)}>{l.node}</g></svg>;
  return (
    <AbsoluteFill style={{ transform: `perspective(1800px) rotateX(${cam.tilt}deg) scale(${1 + Math.abs(cam.tilt) * 0.018})`, transformOrigin: "50% 55%" }}>
      {layers.filter((l) => !l.front).map(draw)}
      <svg width={W} height={H} style={{ position: "absolute", overflow: "visible" }}><g transform={camTransform(cam, W, H, 1)}><ActorView st={st} rig={brand.rig} uid={uid} /></g></svg>
      {layers.filter((l) => l.front).map(draw)}
    </AbsoluteFill>
  );
};

// The screen test: the same eight lines, one per launch style, performed by one concept.
export const CastScreenTest: React.FC<{ char: CharId }> = ({ char }) => {
  const brand = BRANDS[char];
  const frame = useCurrentFrame();
  const { fps, width: W, height: H, durationInFrames } = useVideoConfig();
  const m = useJson<Manifest>(`cast/${char}/manifest.json`);
  const mouth = useJson<{ mouthCues: MouthCue[] }>(`cast/${char}/mouth.json`);
  const scenes = useMemo(() => {
    if (!m) return [];
    return m.segments.map((s, k) => {
      const vs = k === 0 ? 0 : (m.segments[k - 1].end + s.start) / 2;
      const ve = k + 1 < m.segments.length ? (s.end + m.segments[k + 1].start) / 2 : m.total;
      const words = m.words.filter((w) => w.seg === k).map((w) => ({ ...w, start: w.start - vs, end: w.end - vs }));
      const sc = SCENES[s.style]({ brand, dur: ve - vs, words, fps, W, H });
      const actor: ActorScript = { ...sc.actor, speechOffset: -vs };
      return { vs, ve, sc: { ...sc, actor } };
    });
  }, [m, brand, fps, W, H]);
  if (!m || !mouth) return null;
  const t = frame / fps;
  const k = Math.max(0, scenes.findIndex((s) => t >= s.vs && t < s.ve));
  const cur = scenes[k];
  const WHIP = 0.32;
  const p = k > 0 ? Math.min(1, (t - cur.vs) / WHIP) : 1;
  const e = Easing.inOut(Easing.cubic)(p);
  const endT = interpolate(frame, [durationInFrames - 0.8 * fps, durationInFrames], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ background: brand.c.bg1, overflow: "hidden" }}>
      <Html5Audio src={staticFile(`cast/${char}/voice.wav`)} />
      {p < 1 && (
        <AbsoluteFill style={{ transform: `translateX(${-e * W}px)` }}>
          <SceneView scene={scenes[k - 1].sc} brand={brand} ts={t - scenes[k - 1].vs} mouth={mouth.mouthCues} frame={frame} uid={`${char}-s${k - 1}`} />
        </AbsoluteFill>
      )}
      <AbsoluteFill style={{ transform: `translateX(${(1 - e) * W}px)` }}>
        <SceneView scene={cur.sc} brand={brand} ts={t - cur.vs} mouth={mouth.mouthCues} frame={frame} uid={`${char}-s${k}`} />
      </AbsoluteFill>
      {p < 1 && (
        <svg width={W} height={H} style={{ position: "absolute" }} opacity={Math.sin(p * Math.PI)}>
          {new Array(14).fill(0).map((_, i) => <rect key={i} x={((i * 263) % W) - 200} y={(i * 137) % H} width={500 + (i % 4) * 200} height={6 + (i % 3) * 5} fill={brand.c.accent} opacity={0.35} />)}
        </svg>
      )}
      {cur.sc.captions !== false && <Captions words={m.words} t={t} brand={brand} />}
      {cur.sc.tag && <Tag brand={brand}>{cur.sc.tag}</Tag>}
      <BrandBug brand={brand} />
      {brand.exit === "ink" && endT > 0 && (
        <svg width={W} height={H} style={{ position: "absolute" }}>
          {new Array(9).fill(0).map((_, i) => <circle key={i} cx={540 + Math.cos(i * 0.7) * 160 * endT} cy={1250 + Math.sin(i * 1.3) * 200 * endT} r={Math.pow(endT, 1.4) * (900 + i * 60)} fill="#0b0716" opacity={0.92} />)}
        </svg>
      )}
      {brand.exit === "flash" && endT > 0 && <AbsoluteFill style={{ background: "#fff6d0", opacity: Math.sin(endT * Math.PI * 0.5) }} />}
      {brand.exit === "walk" && endT > 0 && <AbsoluteFill style={{ background: "#000", opacity: endT * 0.9 }} />}
      {t < 0.3 && <AbsoluteFill style={{ background: "#000", opacity: 1 - t / 0.3 }} />}
    </AbsoluteFill>
  );
};

// Capability sheet (also the identity-lock reference): turnaround, gestures, walk cycle, reactions.
export const CastSheet: React.FC<{ char: CharId }> = ({ char }) => {
  const brand = BRANDS[char], rig = brand.rig;
  const { fps } = useVideoConfig();
  const cell = (key: string, label: string, x: number, y: number, s: Partial<ActorScript> & { tt?: number }) => {
    const a: ActorScript = { rig, scale: 300 / rig.height, x: [{ t: 0, v: x }], y, expr: [{ t: 0, v: "neutral" }], arms: { L: [{ t: 0, g: "rest" }], R: [{ t: 0, g: "rest" }] }, speechOffset: 99, face: [{ t: 0, v: 1 }], ...s };
    const st = actorAt(a, s.tt ?? 1.2, fps, { up: [x + 260, y - 520], side: [x + 300, y - 260] }, [], 1);
    return (
      <g key={key}>
        <ActorView st={st} rig={rig} uid={`${char}-${key}`} />
        <text x={x} y={y + 52} textAnchor="middle" fontSize={26} fill={brand.c.ink} opacity={0.8} fontFamily={brand.text}>{label}</text>
      </g>
    );
  };
  const row1 = [-1, -0.5, 0, 0.5, 1].map((tv, i) => cell(`t${i}`, `turn ${tv}`, 130 + i * 205, 470, { scale: 250 / rig.height, turn: [{ t: 0, v: tv }] }));
  const gestures = (["point", "wave", "chin", "explain", "cheer", "shrug", "present"] as const).map((g, i) => cell(`g${g}`, g, 170 + i * 262, 960, {
    scale: 250 / rig.height, arms: { L: [{ t: 0, g: g === "point" || g === "wave" ? "rest" : g }], R: [{ t: 0, g, at: g === "point" ? "side" : undefined }] },
    expr: [{ t: 0, v: g === "chin" ? "thinking" : g === "cheer" ? "excited" : g === "shrug" ? "skeptical" : "happy" }],
  }));
  const walk = [0, 0.25, 0.5, 0.75].map((ph, i) => cell(`w${i}`, `walk ${ph}`, 1170 + i * 205, 470, { scale: 250 / rig.height, x: [{ t: 0, v: 1170 + i * 205 - 200 }, { t: 2, v: 1170 + i * 205 + 200, ease: "linear" }], tt: 1 + (ph * rig.stride * (250 / rig.height)) / 200 }));
  return (
    <AbsoluteFill style={{ background: `linear-gradient(${brand.c.bg0}, ${brand.c.bg1})` }}>
      <svg width={1920} height={1080}>
        <text x={60} y={80} fontSize={46} fontWeight={700} fill={brand.c.accent} fontFamily={brand.display}>{brand.show} · {rig.name} · capability sheet</text>
        {row1}{gestures}{walk}
        <text x={1100} y={1040} fontSize={24} fill={brand.c.ink} opacity={0.6} fontFamily={brand.text}>concept test · not for publication</text>
      </svg>
    </AbsoluteFill>
  );
};
