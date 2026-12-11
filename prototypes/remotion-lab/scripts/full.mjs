import { bundle } from "@remotion/bundler";
import { renderMedia, selectComposition } from "@remotion/renderer";
import path from "node:path";
const serveUrl = await bundle({ entryPoint: path.resolve("src/index.ts") });
for (const conc of [2, 4]) {
  const composition = await selectComposition({ serveUrl, id: "Audiogram" });
  const t = performance.now();
  await renderMedia({ serveUrl, composition, codec: "h264", outputLocation: `out/Audiogram-full-c${conc}.mp4`, concurrency: conc });
  const s = (performance.now() - t) / 1000;
  console.log(JSON.stringify({ id: "Audiogram full 15 s", concurrency: conc, renderSec: +s.toFixed(1), secPerVideoSec: +(s / 15).toFixed(2) }));
}
