// Story engine renderer: a beat sheet (src/story/episodes/*.json) plus the timeline produced by
// scripts/story-build.mjs become shots with camera moves, transitions, lighting, captions and a mixed
// soundtrack. Adding an episode means writing a new beat sheet, not new code, as long as its sets exist.
import React from "react";
import { AbsoluteFill, Easing, Html5Audio, Sequence, interpolate, staticFile, useCurrentFrame, useVideoConfig, type CalculateMetadataFunction } from "remotion";
import { noise2D } from "@remotion/noise";
import { family } from "../styles/fonts";
import { Grade } from "./light";
import { SETS } from "./sets";
import ep01 from "./episodes/ep01.json";

type Beat = (typeof ep01.beats)[number] & { pre?: number; shake?: number; title?: boolean; text?: string };
type TL = { total: number; beats: { id: string; start: number; voice: [number, number]; end: number }[] };
export type EpisodeProps = { ep: string; tl?: TL };
const EPISODES: Record<string, typeof ep01> = { ep01 };

export const episodeMetadata: CalculateMetadataFunction<EpisodeProps> = async ({ props }) => {
  const tl = (await (await fetch(staticFile(`story/${props.ep}/timeline.json`))).json()) as TL;
  return { durationInFrames: Math.ceil(tl.total * 30), props: { ...props, tl } };
};

const ease = Easing.inOut(Easing.sin);

const Shot: React.FC<{ b: Beat; tl: TL["beats"][number]; next?: Beat }> = ({ b, tl, next }) => {
  const frame = useCurrentFrame(), { fps } = useVideoConfig();
  const t = frame / fps, dur = tl.end - tl.start;
  const k = interpolate(t, [0, dur], [0, 1], { extrapolateRight: "clamp", easing: ease });
  const [a, z] = b.cam as number[][];
  const cx = a[0] + (z[0] - a[0]) * k, cy = a[1] + (z[1] - a[1]) * k, zm = a[2] + (z[2] - a[2]) * k;
  const sh = b.shake ?? 0.6, sx = noise2D("sx", t * 1.1, 0) * sh * 4, sy = noise2D("sy", t * 1.1, 0) * sh * 4;
  const Set = SETS[b.scene];
  const cues = (b.sfx ?? []).map((c) => c.t);
  // transitions: into this beat (black / dip / flash) and out of it when the next beat dips
  const inBlack = b.in === "black" ? interpolate(t, [0, 0.9], [1, 0], { extrapolateRight: "clamp" }) : b.in === "dip" ? interpolate(t, [0, 0.35], [1, 0], { extrapolateRight: "clamp" }) : 0;
  const outBlack = next?.in === "dip" ? interpolate(t, [dur - 0.3, dur], [0, 1], { extrapolateLeft: "clamp" }) : 0;
  const flash = b.in === "flash" ? interpolate(t, [0, 0.3], [1, 0], { extrapolateRight: "clamp" }) : 0;
  return (
    <AbsoluteFill style={{ backgroundColor: "#000", overflow: "hidden" }}>
      <AbsoluteFill style={{ transform: `translate(${540 + sx}px,${960 + sy}px) scale(${zm}) translate(${-cx}px,${-cy}px)`, transformOrigin: "0 0" }}>
        <Set t={t} v0={tl.voice[0] - tl.start} v1={tl.voice[1] - tl.start} cues={cues} fps={fps} />
      </AbsoluteFill>
      <Grade t={t} />
      {b.title && <TitleCard t={t} />}
      <Captions b={b} t={t} v0={tl.voice[0] - tl.start} v1={tl.voice[1] - tl.start} />
      <AbsoluteFill style={{ backgroundColor: "#000", opacity: Math.max(inBlack, outBlack) }} />
      <AbsoluteFill style={{ backgroundColor: "#fff", opacity: flash }} />
    </AbsoluteFill>
  );
};

const TitleCard: React.FC<{ t: number }> = ({ t }) => {
  const o = interpolate(t, [0.3, 0.9, 2.6, 3.2], [0, 1, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ justifyContent: "flex-start", alignItems: "center", paddingTop: 300, opacity: o }}>
      <div style={{ fontFamily: family.Anton, fontSize: 120, color: "#eef3ff", letterSpacing: 22 * (1 + 0.15 * t / 3), textShadow: "0 0 30px #000" }}>{ep01.series}</div>
      <div style={{ fontFamily: family.PlayfairDisplay, fontStyle: "italic", fontSize: 50, color: "#c9d3ea", marginTop: 10 }}>Episode {ep01.episode} · {ep01.title}</div>
    </AbsoluteFill>
  );
};

// Captions: one sentence at a time, timed by its share of characters in the narration.
// (Word-level timing from whisper.cpp is available in the cast pipeline; this pilot keeps it simple.)
const Captions: React.FC<{ b: Beat; t: number; v0: number; v1: number }> = ({ b, t, v0, v1 }) => {
  const text = b.text ?? b.tts;
  const parts = text.split(/(?<=[.!?:])\s+/);
  const total = parts.reduce((s, p) => s + p.length, 0);
  let acc = 0, cur = "";
  for (const p of parts) {
    const s = v0 + ((v1 - v0) * acc) / total; acc += p.length;
    if (t >= s - 0.05) cur = p;
  }
  if (t < v0 - 0.05 || t > v1 + 0.6) cur = "";
  return (
    <AbsoluteFill style={{ justifyContent: "flex-end", alignItems: "center", paddingBottom: 470 }}>
      {cur && <div style={{ maxWidth: 900, textAlign: "center", fontFamily: family.Inter, fontWeight: 800, fontSize: 54, lineHeight: 1.25, color: "#fff", textShadow: "0 3px 0 #000, 0 0 18px #000c" }}>{cur}</div>}
    </AbsoluteFill>
  );
};

export const Episode: React.FC<EpisodeProps> = ({ ep, tl }) => {
  const story = EPISODES[ep];
  if (!tl) return null;
  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      {story.beats.map((b, i) => {
        const s = tl.beats[i];
        return (
          <Sequence key={b.id} from={Math.round(s.start * 30)} durationInFrames={Math.round(s.end * 30) - Math.round(s.start * 30)} name={b.id}>
            <Shot b={b as Beat} tl={s} next={story.beats[i + 1] as Beat | undefined} />
          </Sequence>
        );
      })}
      <EndCard total={tl.total} />
      <Html5Audio src={staticFile(`story/${ep}/mix.wav`)} />
    </AbsoluteFill>
  );
};

const EndCard: React.FC<{ total: number }> = ({ total }) => {
  const frame = useCurrentFrame(), t = frame / 30;
  const o = interpolate(t, [total - 2.4, total - 1.6], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ justifyContent: "flex-end", alignItems: "center", paddingBottom: 330, opacity: o }}>
      <div style={{ fontFamily: family.Anton, fontSize: 84, letterSpacing: 14, color: "#3ddc84" }}>TO BE CONTINUED</div>
      <div style={{ fontFamily: family.Inter, fontSize: 34, color: "#8e9bb8", marginTop: 8 }}>{ep01.series} · Episode {ep01.episode + 1} next</div>
    </AbsoluteFill>
  );
};
