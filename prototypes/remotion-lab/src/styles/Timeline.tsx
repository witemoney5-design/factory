import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { family } from "./fonts";
const fontFamily = family.PlayfairDisplay;
const events = [
  { y: 1959, t: "Luna 2 reaches the Moon" },
  { y: 1966, t: "Luna 9: first soft landing" },
  { y: 1969, t: "Apollo 11: first crew lands" },
  { y: 1972, t: "Apollo 17: last crewed visit" },
  { y: 2019, t: "Chang'e 4 lands on the far side" },
  { y: 2023, t: "Chandrayaan-3 near the south pole" },
];
export const Timeline: React.FC = () => {
  const frame = useCurrentFrame();
  const { durationInFrames, height } = useVideoConfig();
  const pos = interpolate(frame, [0, durationInFrames], [0, events.length - 1], { easing: Easing.inOut(Easing.quad) });
  const gap = 520;
  return (
    <AbsoluteFill style={{ background: "#f4efe6", fontFamily, color: "#1d1d1d" }}>
      
      <div style={{ position: "absolute", left: 200, top: 0, bottom: 0, width: 6, background: "#c9b79c" }} />
      {events.map((e, i) => {
        const y = height / 2 + (i - pos) * gap;
        const focus = 1 - Math.min(1, Math.abs(i - pos));
        return (
          <div key={e.y} style={{ position: "absolute", top: y - 60, left: 170, display: "flex", alignItems: "center", gap: 50, opacity: 0.35 + 0.65 * focus }}>
            <div style={{ width: 66, height: 66, borderRadius: 33, background: focus > 0.5 ? "#d1495b" : "#c9b79c" }} />
            <div><div style={{ fontSize: 110 + 40 * focus, fontWeight: 700, lineHeight: 1 }}>{e.y}</div><div style={{ fontSize: 46, maxWidth: 700 }}>{e.t}</div></div>
          </div>
        );
      })}
      <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: 330, background: "linear-gradient(#f4efe6 70%, rgba(244,239,230,0))", display: "flex", alignItems: "center", justifyContent: "center", fontSize: 76, fontWeight: 700 }}>Landing on the Moon</div>
    </AbsoluteFill>
  );
};
