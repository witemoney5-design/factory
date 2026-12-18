// Performance track (prototypes/animation/TRACK.md v1) and rig description (rig.json from build.py).
export type Key = { t: number };
export type Track = {
  version: number; fps: number; duration_s: number; audio: string; text?: string;
  visemes: (Key & { v: string; amt?: number })[];
  blinks: (Key & { dur: number })[];
  brows: (Key & { v: string; amt: number })[];
  gaze: (Key & { x: number; y: number })[];
  head: (Key & { yaw: number; pitch: number; roll: number })[];
  breath: (Key & { phase: "in" | "out" | string; dur?: number; amt?: number })[];
  expression: (Key & { v: string; mood?: string; blend?: number })[];
  gesture: (Key & { v: string; dur: number; peak?: number; base?: boolean })[];
  emphasis: (Key & { strength: number })[];
};
export type Rect = [number, number, number, number];
export type Sprite = { file: string; rect: Rect };
export type Rig = {
  size: [number, number];
  layers: { plate: string; body: string; head: string };
  maps: { w1: string; w2: string; w3: string; w4: string };
  sprites: Record<string, Sprite>;
  mouth: Record<string, string | null>; // viseme -> sprite id (null = base)
  mouth_rest: Record<string, string | null>; // mood -> sprite id for X
  eyes: Record<string, string | null>; // half, closed, knowing, ominous
  pivots: { neck: [number, number]; head_center: [number, number]; head_size: [number, number]; lantern?: [number, number]; eye?: [number, number, number, number] };
  sclera: [number, number, number];
  params: Record<string, number>;
};
