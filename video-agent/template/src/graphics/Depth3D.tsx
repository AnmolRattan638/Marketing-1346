import React from "react";
import { random, useCurrentFrame, useVideoConfig } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { THEME } from "./theme";

// A real 3D backdrop (three.js): faceted solids and rings floating at different depths, lit by the palette, fading into the background colour with distance, the whole set swaying
// a little so the parallax reads. Seeded and driven only by the frame, so every render is identical. Objects keep to the sides and the top/bottom so the centre stays readable.
const KINDS = ["ico", "torus", "octa", "sphere", "dodeca", "knot", "box"] as const;
const WORLD_H = 2 * 12 * Math.tan((35 * Math.PI) / 360);      // visible height at z=0 for the camera below (z=12, fov 35)

const Solid: React.FC<{ kind: (typeof KINDS)[number]; size: number }> = ({ kind, size }) => {
  switch (kind) {
    case "torus": return <torusGeometry args={[size, size * 0.34, 18, 48]} />;
    case "octa": return <octahedronGeometry args={[size * 1.15, 0]} />;
    case "sphere": return <sphereGeometry args={[size * 0.9, 32, 24]} />;
    case "dodeca": return <dodecahedronGeometry args={[size * 1.05, 0]} />;
    case "knot": return <torusKnotGeometry args={[size * 0.7, size * 0.22, 90, 12]} />;
    case "box": return <boxGeometry args={[size * 1.3, size * 1.3, size * 1.3]} />;
    default: return <icosahedronGeometry args={[size * 1.1, 0]} />;
  }
};

// Software WebGL is not always there (Chrome 137+ headless shells refuse the SwiftShader fallback unless asked): without a context three.js throws and the whole render aborts,
// so the backdrop checks first and, when WebGL is missing, draws nothing: the plain gradient behind it carries the scene.
let webgl: boolean | null = null;
const hasWebGL = (): boolean => {
  if (webgl === null) {
    try {
      const c = document.createElement("canvas");
      webgl = !!(c.getContext("webgl2") || c.getContext("webgl"));
    } catch {
      webgl = false;
    }
  }
  return webgl;
};

export const Depth3D: React.FC<{ count?: number }> = (props) => (hasWebGL() ? <Depth3DScene {...props} /> : null);

const Depth3DScene: React.FC<{ count?: number }> = ({ count = 13 }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const t = frame / fps;
  const worldW = WORLD_H * (width / height);
  const cols = [THEME.accent, THEME.accent2, THEME.text, THEME.accent, THEME.hot];
  const items = Array.from({ length: count }, (_, i) => {
    const side = i % 2 ? 1 : -1;
    const z = -7 + random(`z${i}`) * 8.5;                                   // -7 (far) .. 1.5 (near)
    const scale = 1 + (z + 7) * 0.05;                                       // nearer ones are bigger
    const size = (0.22 + random(`s${i}`) * 0.4) * scale;
    const span = WORLD_H + 3;
    const rise = 0.16 + random(`v${i}`) * 0.22;
    const y = ((((random(`y${i}`) * span + t * rise) % span) + span) % span) - span / 2;
    const x = side * (worldW * (0.2 + random(`x${i}`) * 0.3));
    const bob = Math.sin(t * (0.6 + random(`b${i}`) * 0.6) + i) * 0.12;
    return {
      i, kind: KINDS[Math.floor(random(`k${i}`) * KINDS.length)], size, x, y: y + bob, z,
      rx: t * (0.25 + random(`rx${i}`) * 0.5) + random(`ox${i}`) * 6, ry: t * (0.3 + random(`ry${i}`) * 0.6) + random(`oy${i}`) * 6,
      color: cols[Math.floor(random(`c${i}`) * cols.length)], wire: i % 5 === 3,
    };
  });
  return (
    <ThreeCanvas width={width} height={height} camera={{ position: [0, 0, 12], fov: 35 }} gl={{ alpha: true, antialias: true }} style={{ position: "absolute", inset: 0 }}>
      <fog attach="fog" args={[THEME.bgBottom, 11, 21]} />
      <ambientLight intensity={0.7} />
      <directionalLight position={[3, 5, 6]} intensity={1.5} color={THEME.text} />
      <pointLight position={[-4, -3, 4]} intensity={40} color={THEME.accent2} />
      <group rotation={[Math.sin(t * 0.21) * 0.05, Math.sin(t * 0.27) * 0.1, 0]}>
        {items.map((o) => (
          <mesh key={o.i} position={[o.x, o.y, o.z]} rotation={[o.rx, o.ry, 0]}>
            <Solid kind={o.kind} size={o.size} />
            <meshStandardMaterial color={o.color} metalness={0.25} roughness={0.38} flatShading wireframe={o.wire} transparent opacity={o.wire ? 0.7 : 0.95} />
          </mesh>
        ))}
      </group>
    </ThreeCanvas>
  );
};
