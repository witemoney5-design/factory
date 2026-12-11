import { bundle } from "@remotion/bundler";
import { renderMedia, renderStill, selectComposition } from "@remotion/renderer";
import fs from "node:fs";
import path from "node:path";
const ids = process.argv.slice(2);
const conc = Number(process.env.CONC ?? 2);
const t0 = performance.now();
const serveUrl = await bundle({ entryPoint: path.resolve("src/index.ts") });
console.error("bundle s", ((performance.now() - t0) / 1000).toFixed(1));
fs.mkdirSync("out", { recursive: true });
const results = [];
for (const id of ids) {
  const gl = id === "ThreeD" ? "swangle" : null;
  const composition = await selectComposition({ serveUrl, id, chromiumOptions: { gl } });
  const frames = 90;
  const t = performance.now();
  await renderMedia({ serveUrl, composition, codec: "h264", outputLocation: `out/${id}.mp4`, frameRange: [0, frames - 1], concurrency: conc, chromiumOptions: { gl } });
  const sec = (performance.now() - t) / 1000;
  const stillFrame = { KineticType: 110, DataRace: 225, GlobeMap: 110, Generative: 60, ThreeD: 40, Quiz: 130, CodeType: 120, Timeline: 70, Parallax: 80, Audiogram: 75 }[id] ?? 60;
  await renderStill({ serveUrl, composition, output: `out/${id}.png`, frame: stillFrame, chromiumOptions: { gl }, scale: 0.5 });
  const r = { id, frames, concurrency: conc, renderSec: +sec.toFixed(1), secPerVideoSec: +(sec / (frames / 30)).toFixed(2), sizeKB: Math.round(fs.statSync(`out/${id}.mp4`).size / 1024) };
  results.push(r);
  console.log(JSON.stringify(r));
}
fs.writeFileSync(`out/bench-c${conc}.json`, JSON.stringify(results, null, 1));
