// Render the narrator concept sheets and the line-up to out/narrator/.
import { bundle } from "@remotion/bundler";
import { renderStill, selectComposition } from "@remotion/renderer";
import fs from "node:fs";
fs.mkdirSync("out/narrator", { recursive: true });
const serveUrl = await bundle({ entryPoint: "src/index.ts" });
for (const id of process.argv.slice(2).length ? process.argv.slice(2) : ["keeper", "archivist", "host", "lineup"]) {
  const composition = await selectComposition({ serveUrl, id: `Narrator-${id}` });
  await renderStill({ serveUrl, composition, output: `out/narrator/${id}.png`, scale: 1 });
  console.log("ok", id);
}
