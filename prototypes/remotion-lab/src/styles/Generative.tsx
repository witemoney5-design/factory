import { AbsoluteFill, random, useCurrentFrame, useVideoConfig } from "remotion";
import { noise3D } from "@remotion/noise";
import { family } from "./fonts";
const fontFamily = family.PlayfairDisplay;
export const Generative: React.FC<{ seed?: string }> = ({ seed = "factory" }) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const N = 420, STEPS = 28;
  const paths: React.ReactNode[] = [];
  for (let i = 0; i < N; i++) {
    let x = random(`${seed}x${i}`) * width, y = random(`${seed}y${i}`) * height;
    let d = `M${x.toFixed(1)} ${y.toFixed(1)}`;
    for (let k = 0; k < STEPS; k++) {
      const a = noise3D(seed, x * 0.0016, y * 0.0016, frame * 0.006) * Math.PI * 2.4;
      x += Math.cos(a) * 9; y += Math.sin(a) * 9;
      d += `L${x.toFixed(1)} ${y.toFixed(1)}`;
    }
    const hue = 190 + random(`${seed}h${i}`) * 140;
    paths.push(<path key={i} d={d} fill="none" stroke={`hsla(${hue},80%,65%,0.55)`} strokeWidth={2 + random(`${seed}w${i}`) * 3} strokeLinecap="round" />);
  }
  return (
    <AbsoluteFill style={{ background: "#0a0612" }}>
      <svg width={width} height={height}>{paths}</svg>
      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center" }}>
        <div style={{ fontFamily, color: "white", fontSize: 120, fontStyle: "italic", textAlign: "center", textShadow: "0 0 40px #000" }}>The shape<br />of wind</div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
