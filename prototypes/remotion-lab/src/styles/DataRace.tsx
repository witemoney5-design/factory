import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { family } from "./fonts";
const fontFamily = family.SpaceGrotesk;
// Illustrative demo values only, not real statistics.
const series: { name: string; color: string; v: number[] }[] = [
  { name: "Solar", color: "#f9c74f", v: [10, 30, 70, 140, 230] },
  { name: "Wind", color: "#90be6d", v: [45, 70, 100, 140, 180] },
  { name: "Hydro", color: "#4d96ff", v: [150, 155, 158, 160, 163] },
  { name: "Nuclear", color: "#c77dff", v: [120, 118, 114, 116, 118] },
  { name: "Gas", color: "#f8961e", v: [200, 195, 175, 150, 128] },
  { name: "Coal", color: "#8d99ae", v: [260, 235, 195, 150, 105] },
];
const valueAt = (v: number[], t: number) => { const i = Math.min(Math.floor(t), v.length - 2); const f = t - i; return v[i] + (v[i + 1] - v[i]) * (f * f * (3 - 2 * f)); };
const ranksAt = (t: number) => { const vals = series.map((s) => valueAt(s.v, t)); const order = [...vals.keys()].sort((a, b) => vals[b] - vals[a]); const r = new Array(series.length); order.forEach((idx, rank) => (r[idx] = rank)); return { vals, r }; };
export const DataRace: React.FC = () => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const T = (f: number) => interpolate(f, [0, durationInFrames - 1], [0, 4], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const { vals } = ranksAt(T(frame));
  const smooth = series.map((_, i) => { let sum = 0; for (let k = 0; k < 10; k++) sum += ranksAt(T(frame - k)).r[i]; return sum / 10; });
  const max = Math.max(...vals);
  return (
    <AbsoluteFill style={{ background: "#0d1321", fontFamily, color: "white", padding: 80 }}>
      <div style={{ fontSize: 64, fontWeight: 700, marginTop: 120 }}>Electricity by source</div>
      <div style={{ fontSize: 34, opacity: 0.6, marginTop: 10 }}>Illustrative demo data</div>
      <div style={{ position: "relative", marginTop: 120, height: 1000 }}>
        {series.map((s, i) => (
          <div key={s.name} style={{ position: "absolute", top: smooth[i] * 160, left: 0, right: 0, height: 130, display: "flex", alignItems: "center" }}>
            <div style={{ width: `${(vals[i] / max) * 72}%`, height: 120, background: s.color, borderRadius: 18 }} />
            <div style={{ marginLeft: 24, fontSize: 44 }}><b>{s.name}</b> <span style={{ opacity: 0.7 }}>{Math.round(vals[i])}</span></div>
          </div>
        ))}
      </div>
      <div style={{ position: "absolute", right: 80, bottom: 140, fontSize: 200, fontWeight: 700, opacity: 0.25 }}>{2010 + Math.floor(T(frame) * 3.5)}</div>
    </AbsoluteFill>
  );
};
