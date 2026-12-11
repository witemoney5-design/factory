// Locked brand kits. One per concept; after approval only the chosen one is kept and never rotated.
// Everything a video needs to look like "the same show" lives here: character, voice, type, colours.
import { family } from "../styles/fonts";
import type { Rig } from "./core";
import { SEPI } from "./chars/Sepi";
import { BRAMBLE } from "./chars/Bramble";
import { GLIM } from "./chars/Glim";
import config from "./config.json";

export type Brand = {
  id: "sepi" | "bramble" | "glim";
  show: string; rig: Rig;
  voice: { name: string; voice: string; speed: number }; // Kokoro-82M preset, locked
  display: string; text: string; // font families
  c: { bg0: string; bg1: string; panel: string; panelInk: string; ink: string; accent: string; accent2: string; good: string; bad: string; grid: string };
  exit: "ink" | "walk" | "flash"; // signature exit
};

export const BRANDS: Record<Brand["id"], Brand> = {
  sepi: {
    id: "sepi", show: "INK & WONDER", rig: SEPI, voice: config.voices.sepi,
    display: family.SpaceGrotesk, text: family.SpaceGrotesk,
    c: { bg0: "#0d4a60", bg1: "#03141f", panel: "#0b3346", panelInk: "#e9fbf8", ink: "#e9fbf8", accent: "#7cf2ff", accent2: "#ff9a8a", good: "#7cf29a", bad: "#ff6b7d", grid: "#2b6f86" },
    exit: "ink",
  },
  bramble: {
    id: "bramble", show: "FIELD NOTES", rig: BRAMBLE, voice: config.voices.bramble,
    display: family.PlayfairDisplay, text: family.PlayfairDisplay,
    c: { bg0: "#3a2818", bg1: "#140c06", panel: "#f1e2bf", panelInk: "#3b2a18", ink: "#fbeed2", accent: "#ffc164", accent2: "#8fc1b5", good: "#6fae6a", bad: "#c9573f", grid: "#6b5034" },
    exit: "walk",
  },
  glim: {
    id: "glim", show: "BRIGHT IDEA", rig: GLIM, voice: config.voices.glim,
    display: family.Anton, text: family.Inter,
    c: { bg0: "#231c5c", bg1: "#07051a", panel: "#1d1850", panelInk: "#ffffff", ink: "#ffffff", accent: "#ffd23f", accent2: "#ff4f9a", good: "#4ee38a", bad: "#ff5f7a", grid: "#3b3290" },
    exit: "flash",
  },
};

// The shared screen-test script lives in config.json (also read by the voice script), so the
// lines, voices and timings cannot drift apart. Identical lines for every concept: a fair comparison.
export const CONFIG = config;
