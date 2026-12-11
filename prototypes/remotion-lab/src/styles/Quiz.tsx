import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { family } from "./fonts";
const fontFamily = family.SpaceGrotesk;
const options = ["Earth", "Mars", "Jupiter", "Neptune"];
const correct = 2;
export const Quiz: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const reveal = 120;
  const timeLeft = interpolate(frame, [30, reveal], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const r = 90, C = 2 * Math.PI * r;
  return (
    <AbsoluteFill style={{ background: "linear-gradient(160deg,#3a0ca3,#7209b7 50%,#f72585)", fontFamily, color: "white", padding: 80, alignItems: "center" }}>
      <div style={{ marginTop: 160, fontSize: 44, letterSpacing: 6, opacity: 0.8 }}>QUIZ · SPACE</div>
      <div style={{ marginTop: 40, fontSize: 84, fontWeight: 700, textAlign: "center", lineHeight: 1.15 }}>Which planet has the shortest day?</div>
      <svg width={240} height={240} style={{ marginTop: 60 }}>
        <circle cx={120} cy={120} r={r} stroke="rgba(255,255,255,0.25)" strokeWidth={18} fill="none" />
        <circle cx={120} cy={120} r={r} stroke="white" strokeWidth={18} fill="none" strokeDasharray={C} strokeDashoffset={C * (1 - timeLeft)} transform="rotate(-90 120 120)" strokeLinecap="round" />
        <text x={120} y={140} textAnchor="middle" fill="white" fontSize={64} fontWeight={700}>{Math.ceil(timeLeft * 3)}</text>
      </svg>
      <div style={{ marginTop: 60, width: "100%", display: "flex", flexDirection: "column", gap: 28 }}>
        {options.map((o, i) => {
          const s = spring({ frame: frame - 10 - i * 6, fps, config: { damping: 14 } });
          const after = frame >= reveal;
          const ok = i === correct;
          return (
            <div key={o} style={{ transform: `translateX(${(1 - s) * 900}px)`, background: after ? (ok ? "#06d6a0" : "rgba(255,255,255,0.12)") : "rgba(255,255,255,0.18)", opacity: after && !ok ? 0.45 : 1, borderRadius: 30, padding: "34px 44px", fontSize: 60, fontWeight: 700, display: "flex", justifyContent: "space-between" }}>
              <span>{String.fromCharCode(65 + i)}. {o}</span><span>{after && ok ? "≈10 h" : ""}</span>
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
