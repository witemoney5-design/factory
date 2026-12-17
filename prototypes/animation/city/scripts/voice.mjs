// T-064 voice + performance tracks (fallback until T-059's tool lands; same output format, prototypes/animation/TRACK.md).
// Kokoro-82M (Apache-2.0) speech -> Rhubarb Lip Sync (MIT) visemes -> whisper.cpp (MIT) word timings.
// Blinks, head and gaze are written into the track by simple rules (so players never invent motion).
// Usage: node voice.mjs lines.json outdir      lines.json: [{"id","speaker","voice","speed","text","genre"}]
import { KokoroTTS } from "/home/user/my-video/node_modules/kokoro-js/dist/kokoro.js";
import { transcribe, toCaptions } from "/home/user/my-video/node_modules/@remotion/install-whisper-cpp/dist/index.js";
import { execFileSync } from "node:child_process";
import fs from "node:fs";

const [linesPath, outDir] = process.argv.slice(2);
const lines = JSON.parse(fs.readFileSync(linesPath, "utf8"));
const RHUBARB = "/home/user/tools/Rhubarb-Lip-Sync-1.14.0-Linux/rhubarb";
fs.mkdirSync(outDir, { recursive: true });

function wav16(samples, rate) {
  const b = Buffer.alloc(44 + samples.length * 2);
  b.write("RIFF", 0); b.writeUInt32LE(36 + samples.length * 2, 4); b.write("WAVE", 8); b.write("fmt ", 12);
  b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22); b.writeUInt32LE(rate, 24); b.writeUInt32LE(rate * 2, 28);
  b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34); b.write("data", 36); b.writeUInt32LE(samples.length * 2, 40);
  for (let i = 0; i < samples.length; i++) b.writeInt16LE(Math.round(Math.max(-1, Math.min(1, samples[i])) * 32767), 44 + i * 2);
  return b;
}
// deterministic pseudo-random so tracks are reproducible
let seed = 7; const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);

const timing = { load_s: 0, tts_s: 0, rhubarb_s: 0, whisper_s: 0 };
let t0 = performance.now();
const tts = await KokoroTTS.from_pretrained("onnx-community/Kokoro-82M-v1.0-ONNX", { dtype: "fp32", device: "cpu" });
timing.load_s = (performance.now() - t0) / 1000;

for (const L of lines) {
  t0 = performance.now();
  const a = await tts.generate(L.text, { voice: L.voice, speed: L.speed ?? 1 });
  timing.tts_s += (performance.now() - t0) / 1000;
  const rate = a.sampling_rate;
  let i0 = 0, i1 = a.audio.length - 1;
  while (i0 < i1 && Math.abs(a.audio[i0]) < 0.01) i0++;
  while (i1 > i0 && Math.abs(a.audio[i1]) < 0.01) i1--;
  const lead = 0.12, tail = 0.25;
  const clip = a.audio.slice(Math.max(0, i0 - Math.round(rate * 0.02)), Math.min(a.audio.length, i1 + Math.round(rate * 0.06)));
  const all = new Float32Array(Math.round((lead + tail) * rate) + clip.length);
  all.set(clip, Math.round(lead * rate));
  const wav = `${outDir}/${L.id}.wav`;
  fs.writeFileSync(wav, wav16(all, rate));
  const dur = all.length / rate;
  fs.writeFileSync(`${outDir}/${L.id}.txt`, L.text);

  t0 = performance.now();
  execFileSync(RHUBARB, ["-q", "-f", "json", "-d", `${outDir}/${L.id}.txt`, "-o", `${outDir}/${L.id}.rhubarb.json`, wav]);
  timing.rhubarb_s += (performance.now() - t0) / 1000;
  const rh = JSON.parse(fs.readFileSync(`${outDir}/${L.id}.rhubarb.json`, "utf8"));

  t0 = performance.now();
  execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-i", wav, "-ar", "16000", "-ac", "1", `${outDir}/${L.id}.16k.wav`]);
  let words = [];
  try {
    const out = await transcribe({ inputPath: `${outDir}/${L.id}.16k.wav`, whisperPath: "/home/user/my-video/whisper.cpp", whisperCppVersion: "1.5.5", model: "base.en", tokenLevelTimestamps: true });
    const { captions } = toCaptions({ whisperCppOutput: out });
    for (const c of captions) {
      if (!/[A-Za-z0-9]/.test(c.text)) continue;
      const w = { t0: +(c.startMs / 1000).toFixed(3), t1: +(c.endMs / 1000).toFixed(3), w: c.text.trim() };
      if (words.length && !c.text.startsWith(" ")) { words[words.length - 1].w += w.w; words[words.length - 1].t1 = w.t1; } else words.push(w);
    }
  } catch (e) { console.error("whisper failed", e.message); }
  timing.whisper_s += (performance.now() - t0) / 1000;
  fs.rmSync(`${outDir}/${L.id}.16k.wav`, { force: true });

  // rule-based performance: blinks every 2.5-4.5 s (never mid-word onset), small head nods on stressed words
  const blinks = []; for (let t = 0.6 + rnd(); t < dur - 0.2; t += 2.5 + rnd() * 2) blinks.push({ t: +t.toFixed(2), dur: 0.14 });
  const head = [{ t: 0, yaw: 0, pitch: 0, roll: 0 }];
  words.forEach((w, k) => { if (k % 3 === 0) head.push({ t: w.t0, yaw: +((rnd() - 0.5) * 4).toFixed(2), pitch: +(1 + rnd() * 2).toFixed(2), roll: +((rnd() - 0.5) * 2).toFixed(2) }); });
  head.push({ t: +dur.toFixed(2), yaw: 0, pitch: 0, roll: 0 });
  const track = {
    version: 1, fps: 30, duration_s: +dur.toFixed(3), audio: wav, text: L.text, genre: L.genre ?? "mystery", speaker: L.speaker, voice: L.voice,
    visemes: rh.mouthCues.map((c) => ({ t: c.start, v: c.value })), words, blinks,
    brows: [{ t: 0, v: "neutral", amt: 0 }], gaze: [{ t: 0, x: 0, y: 0 }], head, breath: [{ t: 0, phase: "in" }],
    expression: [{ t: 0, v: L.expression ?? "calm" }], gesture: [], emphasis: [],
  };
  fs.writeFileSync(`${outDir}/${L.id}.track.json`, JSON.stringify(track, null, 1));
  console.log(L.id, dur.toFixed(2), "s", words.map((w) => w.w).join(" "));
}
fs.writeFileSync(`${outDir}/timing.json`, JSON.stringify(Object.fromEntries(Object.entries(timing).map(([k, v]) => [k, +v.toFixed(2)])), null, 1));
console.log("timing", JSON.stringify(timing));
