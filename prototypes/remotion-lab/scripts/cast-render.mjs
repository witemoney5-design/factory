// Render the three screen tests and measure time, CPU and memory.
// Memory = peak total resident memory of all processes (container is otherwise idle) minus the
// idle baseline; CPU = average utilisation of all cores during the render, from /proc/stat.
import { bundle } from "@remotion/bundler";
import { renderMedia, selectComposition } from "@remotion/renderer";
import { execSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
const ids = process.argv.slice(2).length ? process.argv.slice(2) : ["sepi", "bramble", "glim"];
const conc = Number(process.env.CONC || os.cpus().length);
const rssMB = () => execSync("ps -eo rss=").toString().split("\n").reduce((s, x) => s + (Number(x) || 0), 0) / 1024;
const cpu = () => { const f = fs.readFileSync("/proc/stat", "utf8").split("\n")[0].split(/\s+/).slice(1).map(Number); const idle = f[3] + f[4]; return { idle, total: f.reduce((a, b) => a + b, 0) }; };
let t = performance.now();
const serveUrl = await bundle({ entryPoint: "src/index.ts" });
const res = { machine: `${os.cpus().length} x ${os.cpus()[0].model.trim()}, ${Math.round(os.totalmem() / 2 ** 30)} GB RAM, no GPU`, concurrency: conc, bundleSec: +((performance.now() - t) / 1000).toFixed(1), renders: {} };
fs.mkdirSync("out/cast", { recursive: true });
for (const id of ids) {
  const composition = await selectComposition({ serveUrl, id: `Cast-${id}`, inputProps: { char: id } });
  const base = rssMB();
  let peak = base;
  const c0 = cpu();
  const timer = setInterval(() => { peak = Math.max(peak, rssMB()); }, 500);
  t = performance.now();
  const out = `out/cast/ScreenTest-${id}.mp4`;
  await renderMedia({ composition, serveUrl, codec: "h264", outputLocation: out, concurrency: conc, crf: 20, inputProps: { char: id } });
  const sec = (performance.now() - t) / 1000;
  clearInterval(timer);
  const c1 = cpu();
  const vsec = composition.durationInFrames / composition.fps;
  res.renders[id] = {
    videoSec: +vsec.toFixed(2), frames: composition.durationInFrames, renderSec: +sec.toFixed(1), renderPerVideoSec: +(sec / vsec).toFixed(2),
    msPerFrame: +((sec * 1000) / composition.durationInFrames).toFixed(0), cpuAvgPct: +(100 * (1 - (c1.idle - c0.idle) / (c1.total - c0.total))).toFixed(0),
    cpuCoreSec: +((1 - (c1.idle - c0.idle) / (c1.total - c0.total)) * sec * os.cpus().length).toFixed(0), peakExtraMemMB: Math.round(peak - base), fileMB: +(fs.statSync(out).size / 2 ** 20).toFixed(1),
  };
  console.log(id, JSON.stringify(res.renders[id]));
}
fs.writeFileSync("out/cast/render-metrics.json", JSON.stringify(res, null, 1));
