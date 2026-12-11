import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { family } from "./fonts";
const fontFamily = family.Anton;
const lines = [["EVERY", "SECOND"], ["THE", "SUN", "BURNS"], ["4", "MILLION", "TONNES"], ["OF", "ITSELF"]];
const hot = new Set(["MILLION", "BURNS"]);
export const KineticType: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  let i = 0;
  const hue = interpolate(frame, [0, 150], [18, 40]);
  return (
    <AbsoluteFill style={{ background: `radial-gradient(circle at 50% ${45 + 8 * Math.sin(frame / 18)}%, hsl(${hue},95%,55%) 0%, hsl(${hue + 330},70%,25%) 38%, #07070d 75%)`, justifyContent: "center", alignItems: "center", padding: 70 }}>
      {lines.map((line, li) => (
        <div key={li} style={{ display: "flex", gap: 30, justifyContent: "center" }}>
          {line.map((w) => {
            const start = i++ * 6;
            const s = spring({ frame: frame - start, fps, config: { damping: 11, mass: 0.7 } });
            return (
              <span key={w} style={{ fontFamily, fontSize: hot.has(w) ? 160 : 118, lineHeight: 1.08, color: hot.has(w) ? "#ffe14d" : "white", opacity: Math.min(1, s * 1.5), transform: `translateY(${(1 - s) * 140}px) scale(${0.5 + 0.5 * s}) rotate(${(1 - s) * -10}deg)`, display: "inline-block", textShadow: "0 10px 0 rgba(0,0,0,0.3)" }}>{w}</span>
            );
          })}
        </div>
      ))}
    </AbsoluteFill>
  );
};
