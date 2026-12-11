// Contact sheet: one still from the middle of every scene, for each concept.
import { bundle } from "@remotion/bundler";
import { renderStill, selectComposition } from "@remotion/renderer";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
const ids = process.argv.slice(2).length ? process.argv.slice(2) : ["sepi", "bramble", "glim"];
const at = Number(process.env.AT ?? 0.6); // position inside each scene, 0..1
const serveUrl = await bundle({ entryPoint: "src/index.ts" });
fs.mkdirSync("out/cast/stills", { recursive: true });
for (const id of ids) {
  const m = JSON.parse(fs.readFileSync(`public/cast/${id}/manifest.json`, "utf8"));
  const comp = await selectComposition({ serveUrl, id: `Cast-${id}`, inputProps: { char: id } });
  const files = [];
  for (const [k, s] of m.segments.entries()) {
    const vs = k === 0 ? 0 : (m.segments[k - 1].end + s.start) / 2;
    const ve = k + 1 < m.segments.length ? (s.end + m.segments[k + 1].start) / 2 : m.total;
    const frame = Math.round((vs + (ve - vs) * at) * 30);
    const out = `out/cast/stills/${id}-${k}.png`;
    await renderStill({ composition: comp, serveUrl, frame, output: out, inputProps: { char: id }, scale: 0.4 });
    files.push(out);
  }
  execFileSync("ffmpeg", ["-y", "-loglevel", "error", ...files.flatMap((f) => ["-i", f]), "-filter_complex", `${files.map((_, i) => `[${i}:v]`).join("")}hstack=inputs=${files.length}`, `out/cast/stills/${id}-strip.png`]);
  console.log(id, "ok");
}
