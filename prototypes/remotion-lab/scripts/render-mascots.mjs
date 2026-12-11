import { bundle } from "@remotion/bundler";
import { renderMedia, selectComposition } from "@remotion/renderer";
import fs from "node:fs";
const conc = Number(process.env.CONC || 4);
let t = performance.now();
const serveUrl = await bundle({ entryPoint: "src/index.ts" });
const res = { bundleSec: +((performance.now() - t) / 1000).toFixed(1), concurrency: conc };
for (const id of ["EpSepi", "EpBramble", "EpGlim"]) {
  const composition = await selectComposition({ serveUrl, id });
  t = performance.now();
  await renderMedia({ composition, serveUrl, codec: "h264", outputLocation: `out/mascots/${id}.mp4`, concurrency: conc, crf: 20 });
  const sec = (performance.now() - t) / 1000;
  const vsec = composition.durationInFrames / composition.fps;
  res[id] = { videoSec: +vsec.toFixed(2), renderSec: +sec.toFixed(1), perVideoSec: +(sec / vsec).toFixed(2) };
  console.log(id, JSON.stringify(res[id]));
}
fs.writeFileSync("out/mascots/render-times.json", JSON.stringify(res, null, 1));
