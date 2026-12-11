import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { geoGraticule10, geoInterpolate, geoOrthographic, geoPath } from "d3-geo";
import { feature } from "topojson-client";
import { family } from "./fonts";

import world from "world-atlas/countries-110m.json";
const fontFamily = family.Inter;
const countries = (feature(world as any, (world as any).objects.countries) as any).features as any[];
const from: [number, number] = [-47.9, -15.8]; // Brasilia
const to: [number, number] = [139.7, 35.7]; // Tokyo
export const GlobeMap: React.FC = () => {
  const frame = useCurrentFrame();
  const { width, durationInFrames } = useVideoConfig();
  const p = interpolate(frame, [15, durationInFrames - 30], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.inOut(Easing.cubic) });
  const route = geoInterpolate(from, to);
  const center = route(p);
  const R = 470;
  const proj = geoOrthographic().scale(R).translate([width / 2, 900]).rotate([-center[0], -center[1] * 0.6]).clipAngle(90);
  const path = geoPath(proj);
  const arc = { type: "LineString", coordinates: Array.from({ length: 60 }, (_, k) => route((k / 59) * p)) } as any;
  const head = proj(route(p));
  return (
    <AbsoluteFill style={{ background: "radial-gradient(circle at 50% 47%, #12305a 0%, #050b16 60%)", fontFamily }}>
      <svg width={width} height={1920}>
        <circle cx={width / 2} cy={900} r={R} fill="#0b2545" stroke="#4cc9f0" strokeOpacity={0.4} strokeWidth={3} />
        <path d={path(geoGraticule10()) ?? ""} fill="none" stroke="#4cc9f0" strokeOpacity={0.12} />
        {countries.map((c) => (
          <path key={c.id} d={path(c) ?? ""} fill={c.id === "076" || c.id === "392" ? "#ffd166" : "#1f6f8b"} stroke="#0b2545" strokeWidth={1} />
        ))}
        <path d={path(arc) ?? ""} fill="none" stroke="#ff006e" strokeWidth={8} strokeLinecap="round" />
        {head ? <circle cx={head[0]} cy={head[1]} r={16} fill="#ff006e" /> : null}
      </svg>
      <div style={{ position: "absolute", top: 180, width: "100%", textAlign: "center", color: "white", fontSize: 70, fontWeight: 800 }}>Brasília → Tokyo</div>
      <div style={{ position: "absolute", top: 280, width: "100%", textAlign: "center", color: "#a9d6e5", fontSize: 40 }}>Great-circle route, d3-geo on SVG</div>
    </AbsoluteFill>
  );
};
