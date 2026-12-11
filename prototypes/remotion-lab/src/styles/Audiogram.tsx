import { useEffect, useState } from "react";
import { AbsoluteFill, Html5Audio, cancelRender, continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { useAudioData, visualizeAudio } from "@remotion/media-utils";
import { createTikTokStyleCaptions, type Caption } from "@remotion/captions";
import { family } from "./fonts";
const fontFamily = family.Inter;
const src = staticFile("narration-fp32.wav");
export const Audiogram: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, width } = useVideoConfig();
  const audio = useAudioData(src);
  const [captions, setCaptions] = useState<Caption[] | null>(null);
  const [handle] = useState(() => delayRender("captions"));
  useEffect(() => { fetch(staticFile("captions.json")).then((r) => r.json()).then((c) => { setCaptions(c); continueRender(handle); }).catch((e) => cancelRender(e)); }, [handle]);
  if (!audio || !captions) return null;
  const bars = visualizeAudio({ fps, frame, audioData: audio, numberOfSamples: 64, optimizeFor: "speed" });
  const { pages } = createTikTokStyleCaptions({ captions, combineTokensWithinMilliseconds: 900 });
  const ms = (frame / fps) * 1000;
  const page = pages.find((p) => ms >= p.startMs && ms < p.startMs + p.durationMs);
  return (
    <AbsoluteFill style={{ background: "radial-gradient(circle at 50% 30%, #2b2d42, #0d0e16 70%)", fontFamily, color: "white", alignItems: "center" }}>
      <Html5Audio src={src} />
      <div style={{ marginTop: 200, width: 360, height: 360, borderRadius: 180, background: "conic-gradient(#ef233c,#ffb703,#ef233c)", display: "flex", alignItems: "center", justifyContent: "center", fontSize: 150 }}>☀</div>
      <div style={{ marginTop: 40, fontSize: 44, opacity: 0.7 }}>Local voice · Kokoro-82M</div>
      <div style={{ display: "flex", alignItems: "center", gap: 8, height: 300, marginTop: 60 }}>
        {bars.slice(0, 48).map((v, i) => <div key={i} style={{ width: (width - 300) / 48 - 8, height: 20 + Math.min(1, v * 6) * 260, background: "#ffb703", borderRadius: 10 }} />)}
      </div>
      <div style={{ position: "absolute", bottom: 380, width: "88%", textAlign: "center", fontSize: 88, fontWeight: 900, lineHeight: 1.15, textShadow: "0 6px 0 #000" }}>
        {page?.tokens.map((t) => { const active = ms >= t.fromMs && ms < t.toMs; return <span key={t.fromMs} style={{ color: active ? "#ffb703" : "white" }}>{t.text}</span>; })}
      </div>
    </AbsoluteFill>
  );
};
