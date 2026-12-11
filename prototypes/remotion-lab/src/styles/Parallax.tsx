import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { noise2D } from "@remotion/noise";
import { family } from "./fonts";
const fontFamily = family.Inter;
const ridge = (seed: string, w: number, base: number, amp: number, offset: number) => {
  let d = `M0 1920 L0 ${base}`;
  for (let x = 0; x <= w; x += 20) d += ` L${x} ${(base + noise2D(seed, (x + offset) * 0.002, 0) * amp).toFixed(1)}`;
  return d + ` L${w} 1920 Z`;
};
export const Parallax: React.FC = () => {
  const frame = useCurrentFrame();
  const { width } = useVideoConfig();
  const layers = [
    { seed: "a", base: 900, amp: 220, speed: 0.6, color: "#7b8cde" },
    { seed: "b", base: 1100, amp: 180, speed: 1.4, color: "#5465b5" },
    { seed: "c", base: 1300, amp: 150, speed: 2.6, color: "#33408a" },
    { seed: "d", base: 1520, amp: 110, speed: 4.5, color: "#1b2357" },
  ];
  return (
    <AbsoluteFill style={{ background: "linear-gradient(#ffb385 0%, #ff7f7f 35%, #9d8df1 70%)" }}>
      <div style={{ position: "absolute", left: width / 2 - 170, top: 520 - frame * 0.4, width: 340, height: 340, borderRadius: 170, background: "#fff1c1", boxShadow: "0 0 120px #fff1c1" }} />
      <svg width={width} height={1920} style={{ position: "absolute" }}>
        {layers.map((l) => <path key={l.seed} d={ridge(l.seed, width, l.base, l.amp, frame * l.speed * 6)} fill={l.color} />)}
      </svg>
      <div style={{ position: "absolute", top: 220, width: "100%", textAlign: "center", fontFamily, color: "white", fontSize: 76, fontWeight: 800, textShadow: "0 4px 20px rgba(0,0,0,0.3)" }}>Procedural 2.5D parallax</div>
    </AbsoluteFill>
  );
};
