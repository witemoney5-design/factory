// Render check stills for an episode: one frame per beat (at a chosen fraction) plus a contact sheet.
import { bundle } from "@remotion/bundler";
import { renderStill, selectComposition } from "@remotion/renderer";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
const ep = process.argv[2] || "ep01", frac = +(process.argv[3] || 0.7);
const tl = JSON.parse(fs.readFileSync(`public/story/${ep}/timeline.json`, "utf8"));
const out = `out/story/${ep}/stills`; fs.mkdirSync(out, { recursive: true });
const serveUrl = await bundle({ entryPoint: "src/index.ts" });
const composition = await selectComposition({ serveUrl, id: `Story-${ep}`, inputProps: { ep } });
const files = [];
for (const b of tl.beats) {
  const f = Math.round((b.voice[0] + (b.voice[1] - b.voice[0]) * frac) * 30);
  const file = `${out}/${b.id}.jpg`;
  await renderStill({ serveUrl, composition, frame: f, output: file, imageFormat: "jpeg", inputProps: { ep } });
  files.push(file);
}
execFileSync("ffmpeg", ["-y", "-loglevel", "error", ...files.flatMap((f) => ["-i", f]), "-filter_complex", files.map((_, i) => `[${i}]scale=270:480[s${i}]`).join(";") + ";" + files.map((_, i) => `[s${i}]`).join("") + `hstack=inputs=${files.length}`, `out/story/${ep}/contact.jpg`]);
console.log("ok", files.length);
