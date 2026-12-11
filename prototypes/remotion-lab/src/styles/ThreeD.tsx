import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { family } from "./fonts";
const fontFamily = family.Inter;
export const ThreeD: React.FC = () => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  return (
    <AbsoluteFill style={{ background: "linear-gradient(#13203a, #04070d)" }}>
      <ThreeCanvas width={width} height={height} camera={{ position: [0, 0, 7], fov: 50 }}>
        <ambientLight intensity={0.5} />
        <pointLight position={[4, 5, 6]} intensity={120} />
        <pointLight position={[-5, -3, 2]} intensity={40} color="#4cc9f0" />
        <mesh rotation={[frame * 0.02, frame * 0.03, 0]}>
          <torusKnotGeometry args={[1.3, 0.42, 240, 36]} />
          <meshStandardMaterial color="#ff7a59" roughness={0.25} metalness={0.5} />
        </mesh>
      </ThreeCanvas>
      <div style={{ position: "absolute", bottom: 260, width: "100%", textAlign: "center", color: "white", fontFamily, fontSize: 64, fontWeight: 800 }}>3D with three.js</div>
    </AbsoluteFill>
  );
};
