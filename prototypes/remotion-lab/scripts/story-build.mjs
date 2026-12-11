// Story engine audio build, all local and free:
// beat sheet (JSON) -> Kokoro narration per beat -> timeline.json -> procedural SFX (FFmpeg) -> mix.wav
// Usage: node scripts/story-build.mjs ep01      Output: public/story/<ep>/{narration.wav,timeline.json,mix.wav}
import { KokoroTTS } from "kokoro-js";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import { SFX } from "./lib/sfx.mjs";

const ep = process.argv[2] || "ep01";
const story = JSON.parse(fs.readFileSync(`src/story/episodes/${ep}.json`, "utf8"));
const dir = `public/story/${ep}`, lib = "public/story/sfx";
fs.mkdirSync(dir, { recursive: true }); fs.mkdirSync(lib, { recursive: true });
const ff = (...a) => execFileSync("ffmpeg", ["-y", "-loglevel", "error", ...a]);
const timing = {};
let t0 = performance.now();

// 1. narration
const tts = await KokoroTTS.from_pretrained("onnx-community/Kokoro-82M-v1.0-ONNX", { dtype: "fp32", device: "cpu" });
timing.loadSec = (performance.now() - t0) / 1000; t0 = performance.now();
let rate = 24000, cursor = 0;
const parts = [], beats = [];
for (const b of story.beats) {
  const a = await tts.generate(b.tts, { voice: story.voice.voice, speed: story.voice.speed });
  rate = a.sampling_rate;
  let i0 = 0, i1 = a.audio.length - 1;
  while (i0 < i1 && Math.abs(a.audio[i0]) < 0.01) i0++;
  while (i1 > i0 && Math.abs(a.audio[i1]) < 0.01) i1--;
  const clip = a.audio.slice(Math.max(0, i0 - rate * 0.03), Math.min(a.audio.length, i1 + rate * 0.1));
  const start = cursor, vStart = start + (b.pre ?? 0.25), vEnd = vStart + clip.length / rate, end = vEnd + (b.hold ?? 0.6);
  parts.push({ at: vStart, clip });
  beats.push({ id: b.id, start: +start.toFixed(3), voice: [+vStart.toFixed(3), +vEnd.toFixed(3)], end: +end.toFixed(3) });
  cursor = end;
}
timing.ttsSec = (performance.now() - t0) / 1000;
const total = cursor;
const all = new Float32Array(Math.ceil(total * rate));
for (const p of parts) all.set(p.clip, Math.round(p.at * rate));
const w = Buffer.alloc(44 + all.length * 2);
w.write("RIFF", 0); w.writeUInt32LE(36 + all.length * 2, 4); w.write("WAVEfmt ", 8); w.writeUInt32LE(16, 16); w.writeUInt16LE(1, 20); w.writeUInt16LE(1, 22);
w.writeUInt32LE(rate, 24); w.writeUInt32LE(rate * 2, 28); w.writeUInt16LE(2, 32); w.writeUInt16LE(16, 34); w.write("data", 36); w.writeUInt32LE(all.length * 2, 40);
all.forEach((s, i) => w.writeInt16LE(Math.round(Math.max(-1, Math.min(1, s)) * 32767), 44 + i * 2));
fs.writeFileSync(`${dir}/narration.wav`, w);

// 2. procedural sound library (built once, cached)
t0 = performance.now();
for (const [name, args] of Object.entries(SFX)) if (!fs.existsSync(`${lib}/${name}.wav`)) ff(...args, "-ar", "48000", "-ac", "1", `${lib}/${name}.wav`);
timing.sfxSec = (performance.now() - t0) / 1000;

// 3. mix: narration + rain/drone beds with per-beat levels + timed cues
t0 = performance.now();
const lvl = (key) => story.beats.map((b, i) => `between(t,${beats[i].start},${beats[i].end})*${b[key] ?? 0}`).join("+");
const cues = story.beats.flatMap((b, i) => (b.sfx || []).map((c) => ({ s: c.s, at: beats[i].voice[0] + c.t, gain: c.gain ?? 1 })));
const inputs = ["-i", `${dir}/narration.wav`, "-stream_loop", "-1", "-i", `${lib}/rain.wav`, "-stream_loop", "-1", "-i", `${lib}/drone.wav`];
cues.forEach((c) => inputs.push("-i", `${lib}/${c.s}.wav`));
const f = [
  `[0]aresample=48000,volume=1.0[n]`,
  `[1]atrim=0:${total},volume='${lvl("rain")}':eval=frame[r]`,
  `[2]atrim=0:${total},volume='${lvl("drone")}':eval=frame[d]`,
  ...cues.map((c, k) => `[${k + 3}]adelay=${Math.round(c.at * 1000)}:all=1,volume=${c.gain}[c${k}]`),
  `[n][r][d]${cues.map((_, k) => `[c${k}]`).join("")}amix=inputs=${3 + cues.length}:normalize=0:duration=first,alimiter=limit=0.9[out]`,
];
ff(...inputs, "-filter_complex", f.join(";"), "-map", "[out]", "-ar", "48000", "-ac", "2", `${dir}/mix.wav`);
timing.mixSec = (performance.now() - t0) / 1000;
for (const k in timing) timing[k] = +timing[k].toFixed(2);
fs.writeFileSync(`${dir}/timeline.json`, JSON.stringify({ ep, total: +total.toFixed(3), beats, cues, timing }, null, 1));
console.log(ep, "duration", total.toFixed(2), "s", JSON.stringify(timing));
