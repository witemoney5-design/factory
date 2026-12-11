import React from "react";
import type { Caption } from "@remotion/captions";
import type { ActorState, Rig } from "./core";
import type { Brand } from "./brand";

// Draws a character at its actor state, in world coordinates.
export const ActorView: React.FC<{ st: ActorState; rig: Rig; shadow?: boolean; uid?: string }> = ({ st, rig, shadow = true, uid }) => {
  const sq = st.rootSquash;
  return (
    <g>
      {shadow && <ellipse cx={st.pos[0]} cy={st.pos[1] + 4} rx={rig.height * 0.32 * st.scale * (1 - Math.min(0.5, -st.rootY / 400))} ry={rig.height * 0.045 * st.scale} fill="#000" opacity={0.28} />}
      <g transform={`translate(${st.pos[0]} ${st.pos[1]}) scale(${st.scale}) rotate(${st.rootRot}) translate(0 ${st.rootY}) scale(${st.face * (1 + sq * 0.6)} ${1 - sq}) translate(${-rig.foot[0]} ${-rig.foot[1]})`}>
        <rig.Body {...st.body} id={uid ?? st.body.id} />
      </g>
    </g>
  );
};

export type Word = { text: string; start: number; end: number; seg: number };

// Word captions in the brand style, highlighted word by word (screen space, top safe area).
export const Captions: React.FC<{ words: Word[]; t: number; brand: Brand }> = ({ words, t, brand }) => {
  // pages of up to ~22 characters that stay together
  const pages: Word[][] = [];
  for (const w of words) {
    const p = pages[pages.length - 1];
    const chars = p ? p.map((x) => x.text).join("").length : 0;
    if (!p || chars + w.text.length > 24 || w.seg !== p[0].seg || w.start - p[p.length - 1].end > 0.6) pages.push([w]);
    else p.push(w);
  }
  const page = pages.find((p, i) => t >= p[0].start - 0.05 && t < (pages[i + 1]?.[0].start ?? p[p.length - 1].end + 0.6));
  if (!page) return null;
  return (
    <div style={{ position: "absolute", top: 210, left: 60, right: 60, textAlign: "center", fontFamily: brand.display, fontWeight: 700, fontSize: brand.id === "glim" ? 84 : 72, lineHeight: 1.12, color: brand.c.ink, textShadow: "0 5px 0 rgba(0,0,0,.6), 0 0 22px rgba(0,0,0,.55)", letterSpacing: brand.id === "glim" ? 1 : 0 }}>
      {page.map((w, i) => <span key={i} style={{ color: t >= w.start && t < w.end + 0.05 ? brand.c.accent : brand.c.ink }}>{w.text}</span>)}
    </div>
  );
};

export const BrandBug: React.FC<{ brand: Brand; label?: string }> = ({ brand, label = "concept test · not for publication" }) => (
  <>
    <div style={{ position: "absolute", left: 50, top: 60, padding: "12px 24px", borderRadius: 16, background: "rgba(0,0,0,.35)", color: brand.c.accent, fontFamily: brand.display, fontWeight: 700, fontSize: 32, letterSpacing: 4 }}>{brand.show}</div>
    <div style={{ position: "absolute", right: 50, top: 74, color: "rgba(255,255,255,.6)", fontFamily: brand.text, fontSize: 24 }}>{label}</div>
  </>
);

// Small corner tag used on illustrative visuals so nothing reads as a real statistic.
export const Tag: React.FC<{ brand: Brand; children: React.ReactNode }> = ({ brand, children }) => (
  <div style={{ position: "absolute", left: 50, bottom: 70, padding: "8px 18px", borderRadius: 12, background: "rgba(0,0,0,.45)", color: "rgba(255,255,255,.8)", fontFamily: brand.text, fontSize: 26 }}>{children}</div>
);

export type Caps = Caption[];
