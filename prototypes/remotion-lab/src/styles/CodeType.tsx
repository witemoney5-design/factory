import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { family } from "./fonts";
const fontFamily = family.JetBrainsMono;
const code = `async function topTrends(feed) {
  const res = await fetch(feed);
  const items = await res.json();
  return items
    .filter((t) => t.growth > 2)
    .sort((a, b) => b.growth - a.growth)
    .slice(0, 10);
}`;
const KW = /\b(async|function|const|await|return)\b/g;
const color = (line: string) => line.split(/(\b(?:async|function|const|await|return)\b|\d+|\.\w+)/g).map((p, i) => <span key={i} style={{ color: KW.test(p) ? (KW.lastIndex = 0, "#ff7edb") : /^\d+$/.test(p) ? "#f9c74f" : /^\.\w+/.test(p) ? "#72f1b8" : "#e6e6e6" }}>{(KW.lastIndex = 0, p)}</span>);
export const CodeType: React.FC = () => {
  const frame = useCurrentFrame();
  const n = Math.floor(interpolate(frame, [10, 120], [0, code.length], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }));
  const shown = code.slice(0, n).split("\n");
  return (
    <AbsoluteFill style={{ background: "#1e1b2e", padding: 70, justifyContent: "center", fontFamily }}>
      <div style={{ color: "#a59bd8", fontSize: 40, marginBottom: 30 }}>// rank trending topics</div>
      <div style={{ background: "#262335", borderRadius: 28, padding: 50, fontSize: 33, lineHeight: 1.6, whiteSpace: "pre", boxShadow: "0 30px 80px rgba(0,0,0,0.5)" }}>
        {shown.map((l, i) => <div key={i}>{color(l)}{i === shown.length - 1 && frame % 30 < 18 ? <span style={{ color: "#fff" }}>▍</span> : null}</div>)}
      </div>
    </AbsoluteFill>
  );
};
