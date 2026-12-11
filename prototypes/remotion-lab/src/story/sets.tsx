// Sets for the story-engine pilot. Flat cel-shaded colours with one hard shadow shape per form;
// darkness, glow and lightning come from the lighting engine. All motion is a function of time.
import React from "react";
import { interpolate, spring, Easing } from "remotion";
import { noise2D } from "@remotion/noise";
import { family } from "../styles/fonts";
import { Lighting, Light, lightning, flick } from "./light";

export type SetProps = { t: number; v0: number; v1: number; cues: number[]; fps: number };
const W = 1080, H = 1920;
const ease = Easing.inOut(Easing.sin);
const Svg: React.FC<{ children: React.ReactNode }> = ({ children }) => <svg width={W} height={H} style={{ position: "absolute", inset: 0 }}>{children}</svg>;
const on = (t: number, at: number, fps: number) => spring({ frame: Math.max(0, (t - at) * fps), fps, config: { damping: 16 } });

const PhoneScreen: React.FC<{ t: number; lit: number; card: number; play?: number }> = ({ t, lit, card, play }) => (
  <g>
    <rect x={-200} y={-400} width={400} height={800} rx={52} fill="#0d0f14" />
    <path d="M-200,-300 L-200,-348 Q-200,-400 -148,-400 L120,-400 Z" fill="#2a2e38" />
    <rect x={-184} y={-384} width={368} height={768} rx={38} fill={lit > 0 ? "#122038" : "#050608"} />
    <g opacity={lit}>
      <rect x={-184} y={-384} width={368} height={768} rx={38} fill="url(#scr)" />
      <text x={0} y={-215} textAnchor="middle" fill="#eef3ff" fontFamily={family.Inter} fontWeight={400} fontSize={118}>3:12</text>
      <text x={0} y={-165} textAnchor="middle" fill="#a9b8d6" fontFamily={family.Inter} fontSize={28}>Thursday</text>
      {play === undefined ? (
        <g transform={`translate(0,${(1 - card) * 40})`} opacity={card}>
          <rect x={-165} y={-60} width={330} height={140} rx={26} fill="#ffffff" fillOpacity={0.16} />
          <circle cx={-110} cy={10} r={32} fill="#3ddc84" />
          <path d="M-124,-4 q14,30 30,30 l6,-8 -10,-8 -6,6 q-10,-6 -14,-16 l6,-6 -8,-10 z" fill="#0d2a18" />
          <text x={-62} y={-2} fill="#fff" fontFamily={family.Inter} fontWeight={800} fontSize={30}>Voicemail</text>
          <text x={-62} y={38} fill="#d6def0" fontFamily={family.Inter} fontSize={26}>Mara (mobile) · now</text>
        </g>
      ) : (
        <g>
          <text x={0} y={-40} textAnchor="middle" fill="#d6def0" fontFamily={family.Inter} fontSize={26}>Voicemail · Mara (mobile)</text>
          {Array.from({ length: 22 }, (_, i) => {
            const a = play > 0 ? 18 + 60 * Math.abs(noise2D("wf", i * 0.4, t * 3)) : 6;
            return <rect key={i} x={-154 + i * 14} y={40 - a / 2} width={8} height={a} rx={4} fill="#3ddc84" />;
          })}
          <rect x={-154} y={110} width={308} height={6} rx={3} fill="#ffffff33" />
          <rect x={-154} y={110} width={308 * Math.min(1, play)} height={6} rx={3} fill="#3ddc84" />
        </g>
      )}
    </g>
  </g>
);

// 1. hook: top-down nightstand, phone wakes
export const PhoneSet: React.FC<SetProps> = ({ t, v0, cues, fps }) => {
  const b = v0 + cues[0];
  const lit = t > b ? 1 : 0, card = on(t, b + 0.1, fps);
  const jitter = (t > b && (t - b) % 1.15 < 0.4) || (t > v0 + cues[1] && (t - v0 - cues[1]) % 1.15 < 0.4) ? Math.sin(t * 160) * 3 : 0;
  const lights: Light[] = lit ? [{ x: 540, y: 1040, r: 760, color: "#9ec4ff", i: 0.95 }] : [];
  return (
    <>
      <Svg>
        <defs><linearGradient id="scr" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#25406e" /><stop offset="1" stopColor="#0d1424" /></linearGradient></defs>
        <rect width={W} height={H} fill="#6a4632" />
        {Array.from({ length: 14 }, (_, i) => <path key={i} d={`M0,${i * 150 + 40} C300,${i * 150 + 10} 700,${i * 150 + 80} 1080,${i * 150 + 30}`} stroke="#573826" strokeWidth={6} fill="none" />)}
        <path d="M0,0 L170,0 C150,500 210,900 160,1920 L0,1920 Z" fill="#34415e" />
        <path d="M120,0 C100,500 170,900 120,1920 L160,1920 C210,900 150,500 170,0 Z" fill="#283350" />
        <ellipse cx={850} cy={470} rx={100} ry={100} fill="#a9c0d6" fillOpacity={0.35} stroke="#d5e2ee" strokeWidth={6} />
        <ellipse cx={830} cy={450} rx={40} ry={26} fill="#fff" fillOpacity={0.35} />
        <rect x={700} y={1500} width={240} height={160} rx={10} fill="#c9b892" transform="rotate(12 820 1580)" />
        <path d="M720,1520 L930,1560" stroke="#a8986f" strokeWidth={5} transform="rotate(12 820 1580)" />
        <g transform={`translate(${552 + jitter},1066) rotate(-10)`}><rect x={-200} y={-400} width={400} height={800} rx={52} fill="#000" opacity={0.35} /></g>
        <g transform={`translate(${540 + jitter},1050) rotate(-10)`}><PhoneScreen t={t} lit={lit} card={card} /></g>
      </Svg>
      <Lighting id="ph" t={t} lights={lights} dark={0.93} tint="#03050b" />
    </>
  );
};

// 2. setup: bedroom wide, rain, lightning, Mara sits up lit by the phone
const Rain: React.FC<{ t: number; x: number; y: number; w: number; h: number; n?: number }> = ({ t, x, y, w, h, n = 40 }) => (
  <g>
    {Array.from({ length: n }, (_, i) => {
      const px = x + ((i * 97) % w), sp = 900 + ((i * 53) % 400), py = y + ((t * sp + i * 211) % (h + 80)) - 80;
      return <line key={i} x1={px} y1={py} x2={px - 6} y2={py + 60} stroke="#9fb8e0" strokeOpacity={0.45} strokeWidth={3} />;
    })}
  </g>
);
export const BedroomSet: React.FC<SetProps> = ({ t, v0, cues }) => {
  const fl = lightning(t, cues.map((c) => v0 + c));
  return (
    <>
      <Svg>
        <rect width={W} height={H} fill="#2a3550" />
        <rect y={1400} width={W} height={520} fill="#1f2638" />
        <rect x={640} y={360} width={360} height={640} fill="#0d1830" />
        <rect x={640} y={360} width={360} height={640} fill="#c9dcff" opacity={fl * 0.9} />
        <Rain t={t} x={650} y={370} w={340} h={620} />
        <path d="M640,360 h360 v640 h-360 Z M812,360 v640 M640,680 h360" stroke="#141a28" strokeWidth={18} fill="none" />
        <polygon points="640,1000 1000,1000 860,1920 160,1920" fill="#9cb6e8" opacity={0.08 + fl * 0.25} />
        <rect x={70} y={880} width={110} height={520} rx={14} fill="#3e2c28" />
        <rect x={70} y={1170} width={600} height={230} rx={20} fill="#e2ddd3" />
        <rect x={70} y={1300} width={600} height={100} fill="#b7b0a5" />
        <path d="M300,1150 C420,1120 560,1150 690,1180 L700,1400 L260,1400 Z" fill="#46557e" />
        <path d="M300,1290 C420,1270 560,1300 700,1320 L700,1400 L260,1400 Z" fill="#36436a" />
        {/* Mara: silhouette sitting up, rim-lit by the phone */}
        <path d="M250,1210 C240,1110 270,1030 330,1015 C400,1030 420,1110 410,1210 Z" fill="#191c26" />
        <circle cx={330} cy={950} r={64} fill="#191c26" />
        <path d="M262,960 C258,880 300,860 336,862 C392,866 410,910 400,975 C392,940 372,912 330,910 C300,912 278,930 262,960 Z" fill="#0f1118" />
        <path d="M372,920 C392,940 398,975 386,1000 C378,985 374,960 372,920 Z" fill="#a9c6ff" opacity={0.7} />
        <rect x={360} y={1060} width={46} height={80} rx={8} fill="#cfe0ff" transform="rotate(-20 383 1100)" />
        <rect x={720} y={1230} width={170} height={170} fill="#3e2c28" />
        <rect x={720} y={1230} width={170} height={24} fill="#4d3832" />
        <path d="M770,1230 L790,1140 L820,1140 L840,1230 Z" fill="#6b5a4c" />
      </Svg>
      <Lighting id="bd" t={t} flash={fl} dark={0.86} tint="#03060f" lights={[
        { x: 385, y: 1060, r: 420, color: "#9ec4ff", i: 0.9 },
        { x: 820, y: 700, r: 520, color: "#6f8fc8", i: 0.55 },
        { x: 640, y: 1500, r: 420, color: "#6f8fc8", i: 0.3, sy: 0.4 },
      ]} />
    </>
  );
};

// 3. clue: kitchen, two mugs, one still steaming, chair pulled out, clock at 3:12
export const KitchenSet: React.FC<SetProps> = ({ t }) => (
  <>
    <Svg>
      <rect width={W} height={H} fill="#2c3346" />
      {Array.from({ length: 7 }, (_, i) => <line key={i} x1={0} y1={820 + i * 40} x2={W} y2={820 + i * 40} stroke="#363e54" strokeWidth={3} />)}
      <rect y={1100} width={W} height={820} fill="#211f27" />
      <rect x={0} y={960} width={W} height={140} fill="#3a3340" />
      <rect x={0} y={950} width={W} height={20} fill="#4b4352" />
      <rect x={60} y={360} width={300} height={380} fill="#0f1a30" />
      <path d="M60,360 h300 v380 h-300 Z M210,360 v380 M60,550 h300" stroke="#151a26" strokeWidth={16} fill="none" />
      <circle cx={170} cy={450} r={34} fill="#dfe8ff" opacity={0.8} />
      <g transform="translate(800,520)">
        <circle r={96} fill="#e9e4d8" stroke="#141720" strokeWidth={12} />
        <path d="M-96,0 A96,96 0 0 0 96,0 Z" fill="#cfc9bb" />
        {Array.from({ length: 12 }, (_, i) => <line key={i} x1={0} y1={-80} x2={0} y2={-68} stroke="#141720" strokeWidth={6} transform={`rotate(${i * 30})`} />)}
        <line x1={0} y1={0} x2={0} y2={-46} stroke="#141720" strokeWidth={10} strokeLinecap="round" transform="rotate(96)" />
        <line x1={0} y1={0} x2={0} y2={-70} stroke="#141720" strokeWidth={6} strokeLinecap="round" transform="rotate(72)" />
      </g>
      {/* back chair, tucked in */}
      <path d="M300,1040 v-200 h170 v200" stroke="#4a3427" strokeWidth={22} fill="none" />
      {/* table */}
      <polygon points="150,1180 930,1180 1010,1420 70,1420" fill="#6e4a33" />
      <polygon points="70,1420 1010,1420 1010,1460 70,1460" fill="#4c3122" />
      <rect x={120} y={1460} width={30} height={330} fill="#4c3122" />
      <rect x={930} y={1460} width={30} height={330} fill="#4c3122" />
      {/* chair pulled out, turned towards the camera */}
      <g transform="rotate(-9 820 1560)">
        <path d="M700,1300 v-260 h200 v260" stroke="#5a3e2e" strokeWidth={24} fill="none" />
        <polygon points="680,1500 940,1500 960,1560 660,1560" fill="#5a3e2e" />
        <rect x={672} y={1560} width={22} height={260} fill="#45301f" /><rect x={930} y={1560} width={22} height={260} fill="#45301f" />
      </g>
      {/* her mug (cold) and the other mug (warm, red) */}
      <g transform="translate(400,1250)"><rect x={-58} y={-90} width={116} height={110} rx={14} fill="#e8e3d8" /><rect x={10} y={-90} width={48} height={110} rx={10} fill="#c4beb1" /><path d="M58,-64 c40,0 40,54 0,54" stroke="#e8e3d8" strokeWidth={14} fill="none" /><ellipse cy={-90} rx={58} ry={14} fill="#3b2a20" /></g>
      <g transform="translate(640,1290)"><rect x={-58} y={-90} width={116} height={110} rx={14} fill="#b94a3c" /><rect x={10} y={-90} width={48} height={110} rx={10} fill="#8e3529" /><path d="M-58,-64 c-40,0 -40,54 0,54" stroke="#b94a3c" strokeWidth={14} fill="none" /><ellipse cy={-90} rx={58} ry={14} fill="#3b2a20" />
        {[0, 1, 2].map((k) => {
          const ph = (t * 0.45 + k / 3) % 1, y = -110 - ph * 240, x = 18 * noise2D("st" + k, ph * 2, t * 0.3);
          return <path key={k} d={`M${x - 10},${y + 60} C${x + 30},${y + 30} ${x - 30},${y - 10} ${x + 8},${y - 50}`} stroke="#e6ecff" strokeWidth={10} strokeLinecap="round" fill="none" opacity={Math.sin(ph * Math.PI) * 0.55} />;
        })}
      </g>
    </Svg>
    <Lighting id="kt" t={t} dark={0.84} tint="#040611" lights={[
      { x: 210, y: 560, r: 520, color: "#7d95c9", i: 0.7 },
      { x: 520, y: 1260, r: 460, color: "#8aa3d6", i: 0.55, sy: 0.6 },
      { x: 800, y: 520, r: 220, color: "#8aa3d6", i: 0.35 },
    ]} />
  </>
);

// 4/5. escalation: hallway in one-point perspective; light under the front door; feet in the gap
export const HallSet: React.FC<SetProps & { door?: boolean }> = ({ t, v0, v1, cues, door }) => {
  const knocks = door ? [0, 0.38, 0.74].map((k) => v0 + cues[0] + k) : [];
  const jolt = knocks.reduce((s, k) => s + (t > k && t < k + 0.18 ? Math.sin((t - k) * 90) * 6 * (1 - (t - k) / 0.18) : 0), 0);
  const feet = door && t > v0 - 0.2;
  const play = door ? undefined : Math.max(0, (t - v0) / Math.max(0.1, v1 - v0));
  const strip = door ? 0.9 : flick("hall", t, 0.6);
  return (
    <>
      <Svg>
        <polygon points="0,0 1080,0 700,620 380,620" fill="#1d1a20" />
        <polygon points="0,0 380,620 380,1120 0,1920" fill="#3b3442" />
        <polygon points="1080,0 700,620 700,1120 1080,1920" fill="#2f2936" />
        <polygon points="0,1920 380,1120 700,1120 1080,1920" fill="#2a221f" />
        <polygon points="250,1920 470,1120 610,1120 830,1920" fill="#5b2c2c" />
        <polygon points="330,1920 492,1120 588,1120 750,1920" fill="#6b3534" />
        <rect x={380} y={620} width={320} height={500} fill="#2c2731" />
        <g transform={`translate(${jolt},0)`}>
          <rect x={430} y={700} width={220} height={410} fill="#4d3b30" />
          <rect x={430} y={700} width={40} height={410} fill="#3c2d24" />
          <rect x={455} y={730} width={170} height={150} fill="none" stroke="#3c2d24" strokeWidth={8} />
          <rect x={455} y={920} width={170} height={160} fill="none" stroke="#3c2d24" strokeWidth={8} />
          <circle cx={625} cy={920} r={9} fill="#b89a5a" />
          <circle cx={540} cy={790} r={6} fill="#ffe2a8" opacity={door ? 0 : 0.8} />
        </g>
        <rect x={430} y={1106} width={220} height={8} fill="#ffd28c" opacity={strip} />
        {feet && <><rect x={478} y={1106} width={42} height={8} fill="#0a0a0d" /><rect x={556} y={1106} width={42} height={8} fill="#0a0a0d" /></>}
        <polygon points="110,720 250,760 250,880 110,860" fill="#c8b48a" transform="rotate(-6 180 800)" />
        <polygon points="124,736 236,768 236,866 124,848" fill="#5c6b7d" transform="rotate(-6 180 800)" />
        <polygon points="850,760 960,720 960,860 850,880" fill="#c8b48a" />
        <polygon points="862,774 948,742 948,848 862,866" fill="#7b5d6a" />
        {!door && <g transform="translate(800,1540) rotate(8) scale(0.6)"><PhoneScreen t={t} lit={1} card={1} play={play} /></g>}
      </Svg>
      <Lighting id={door ? "dr" : "hl"} t={t} dark={0.82} tint="#04030a" lights={[
        { x: 540, y: 1112, r: 330, color: "#ffcf8a", i: strip, sy: 0.35 },
        { x: 540, y: 1300, r: 360, color: "#ffcf8a", i: strip * 0.5, sy: 0.5 },
        ...(door ? [] : [{ x: 800, y: 1540, r: 460, color: "#9ec4ff", i: 0.8 }]),
      ]} />
    </>
  );
};

// 6. twist: the voicemail details, full screen
export const DetailsSet: React.FC<SetProps> = ({ t, v0, v1, cues, fps }) => {
  const at = (f: number) => v0 + (v1 - v0) * f; // position in the narration (character share, approximate)
  const rec = on(t, at(0.62), fps), sting = v0 + cues[0], red = t > sting ? 1 : 0, stamp = on(t, sting, fps);
  const Row: React.FC<{ y: number; k: string; v: string; hot?: number; o: number }> = ({ y, k, v, hot = 0, o }) => (
    <g opacity={o} transform={`translate(0,${(1 - o) * 30})`}>
      <text x={120} y={y} fill="#8e9bb8" fontFamily={family.Inter} fontSize={40}>{k}</text>
      <text x={960} y={y} textAnchor="end" fill={hot ? "#ff5a4e" : "#eef3ff"} fontFamily={family.Inter} fontWeight={800} fontSize={48}>{v}</text>
      <line x1={120} y1={y + 40} x2={960} y2={y + 40} stroke="#ffffff22" strokeWidth={2} />
    </g>
  );
  return (
    <>
      <Svg>
        <rect width={W} height={H} fill="#0b0f18" />
        <rect width={W} height={H} fill="#5a0d0d" opacity={red * (0.25 + 0.1 * Math.sin(t * 6))} />
        <text x={120} y={420} fill="#eef3ff" fontFamily={family.Inter} fontWeight={800} fontSize={64}>Voicemail</text>
        <circle cx={190} cy={600} r={70} fill="#3ddc84" />
        <text x={190} y={624} textAnchor="middle" fill="#0d2a18" fontFamily={family.Inter} fontWeight={900} fontSize={64}>M</text>
        <text x={300} y={590} fill="#eef3ff" fontFamily={family.Inter} fontWeight={800} fontSize={48}>Mara (mobile)</text>
        <text x={300} y={640} fill="#8e9bb8" fontFamily={family.Inter} fontSize={34}>This phone</text>
        <Row y={820} k="Received" v="Thu 3:12 AM" o={on(t, at(0.2), fps)} />
        <Row y={940} k="Recorded" v="Fri 3:12 AM" hot={red} o={rec} />
        <Row y={1060} k="Length" v="0:09" o={rec} />
        <text x={120} y={1220} opacity={on(t, at(0.2), fps)} fill="#c9d3ea" fontFamily={family.PlayfairDisplay} fontStyle="italic" fontSize={46}>“…don’t open the door.”</text>
        <g opacity={stamp} transform={`translate(700,1360) rotate(-8) scale(${1.6 - 0.6 * stamp})`}>
          <rect x={-200} y={-58} width={400} height={116} rx={10} fill="none" stroke="#ff5a4e" strokeWidth={8} />
          <text x={0} y={22} textAnchor="middle" fill="#ff5a4e" fontFamily={family.Anton} fontSize={70} letterSpacing={6}>TOMORROW</text>
        </g>
      </Svg>
      <Lighting id="dt" t={t} dark={0.35} tint="#000" lights={[{ x: 540, y: 900, r: 900, color: red ? "#ff6a5a" : "#9ec4ff", i: 0.6 }]} />
    </>
  );
};

// 7. narrator placeholder: a storyteller silhouette whose lantern colour follows the story's mood.
// This is a stand-in for the permanent narrator, not a final design.
export const NarratorSet: React.FC<SetProps> = ({ t, v0, v1 }) => {
  const k = interpolate(t, [v0 + (v1 - v0) * 0.45, v0 + (v1 - v0) * 0.7], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease });
  const mix = (a: number[], b: number[]) => "#" + a.map((x, i) => Math.round(x + (b[i] - x) * k).toString(16).padStart(2, "0")).join("");
  const c = mix([255, 181, 74], [61, 220, 132]);
  const sway = Math.sin(t * 1.6) * 4;
  return (
    <>
      <Svg>
        <rect width={W} height={H} fill="#141c26" />
        <rect y={1500} width={W} height={420} fill="#0e141c" />
        {[0, 1, 2].map((i) => <ellipse key={i} cx={540 + 300 * noise2D("fog" + i, t * 0.08, 0)} cy={1420 + i * 90} rx={700} ry={90} fill="#5c6c80" opacity={0.12} />)}
        <path d="M540,820 C470,820 440,880 445,960 C380,1010 360,1200 330,1505 L750,1505 C720,1200 700,1010 635,960 C640,880 610,820 540,820 Z" fill="#232b38" />
        <path d="M600,840 C630,870 640,910 635,960 C700,1010 720,1200 750,1505 L660,1505 C670,1250 660,1060 610,990 Z" fill="#323d4f" />
        <path d="M600,1000 C650,1040 690,1080 700,1130" stroke="#232b38" strokeWidth={34} strokeLinecap="round" fill="none" />
        <g transform={`rotate(${sway} 705 1130)`}>
          <line x1={705} y1={1130} x2={705} y2={1170} stroke="#2a2a2a" strokeWidth={6} />
          <rect x={675} y={1170} width={60} height={86} rx={10} fill={c} />
          <rect x={675} y={1170} width={60} height={86} rx={10} fill="none" stroke="#1d1d1d" strokeWidth={8} />
          <path d="M675,1170 L705,1150 L735,1170 Z" fill="#1d1d1d" />
        </g>
        <path d="M512,935 C525,925 555,925 568,935" stroke={c} strokeWidth={5} opacity={0.6} fill="none" />
      </Svg>
      <Lighting id="nr" t={t} dark={0.88} tint="#03050a" lights={[
        { x: 705, y: 1210, r: 520, color: c, i: flick("lan", t, 0.25) },
        { x: 600, y: 1500, r: 380, color: c, i: 0.5, sy: 0.3 },
      ]} />
    </>
  );
};

export const SETS: Record<string, React.FC<SetProps>> = {
  phone: PhoneSet, bedroom: BedroomSet, kitchen: KitchenSet, hallway: HallSet,
  door: (p) => <HallSet {...p} door />, details: DetailsSet, narrator: NarratorSet,
};
