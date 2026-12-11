// Voice pipeline for the cast system, all local and free:
// Kokoro-82M (speech) -> Rhubarb Lip Sync (mouth shapes) -> whisper.cpp (word timings).
// Usage: node scripts/cast-voice.mjs [sepi|bramble|glim ...]   Output: public/cast/<id>/
import { KokoroTTS } from "kokoro-js";
import { transcribe, toCaptions } from "@remotion/install-whisper-cpp";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { assignWords } from "./lib/words.mjs";

const cfg = JSON.parse(fs.readFileSync("src/cast/config.json", "utf8"));
const ids = process.argv.slice(2).length ? process.argv.slice(2) : Object.keys(cfg.voices);
const RHUBARB = process.env.RHUBARB || "tools/rhubarb/rhubarb";
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "cast-"));

function wav16(samples, rate) {
  const b = Buffer.alloc(44 + samples.length * 2);
  b.write("RIFF", 0); b.writeUInt32LE(36 + samples.length * 2, 4); b.write("WAVE", 8); b.write("fmt ", 12);
  b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22); b.writeUInt32LE(rate, 24); b.writeUInt32LE(rate * 2, 28);
  b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34); b.write("data", 36); b.writeUInt32LE(samples.length * 2, 40);
  for (let i = 0; i < samples.length; i++) b.writeInt16LE(Math.round(Math.max(-1, Math.min(1, samples[i])) * 32767), 44 + i * 2);
  return b;
}

let t0 = performance.now();
const tts = await KokoroTTS.from_pretrained("onnx-community/Kokoro-82M-v1.0-ONNX", { dtype: "fp32", device: "cpu" });
const loadSec = (performance.now() - t0) / 1000;

for (const id of ids) {
  const v = cfg.voices[id];
  const dir = `public/cast/${id}`;
  fs.mkdirSync(dir, { recursive: true });
  const parts = [], segments = [];
  let rate = 24000, cursor = cfg.leadIn, genSec = 0;
  for (const s of cfg.screenTest) {
    const text = s.text.replaceAll("{N}", v.name);
    t0 = performance.now();
    const a = await tts.generate(text, { voice: v.voice, speed: v.speed });
    genSec += (performance.now() - t0) / 1000;
    rate = a.sampling_rate;
    // trim leading/trailing near-silence so segment boundaries are tight
    let i0 = 0, i1 = a.audio.length - 1;
    while (i0 < i1 && Math.abs(a.audio[i0]) < 0.01) i0++;
    while (i1 > i0 && Math.abs(a.audio[i1]) < 0.01) i1--;
    const clip = a.audio.slice(Math.max(0, i0 - rate * 0.03), Math.min(a.audio.length, i1 + rate * 0.08));
    segments.push({ id: s.id, style: s.style, text, start: +cursor.toFixed(3), end: +(cursor + clip.length / rate).toFixed(3) });
    parts.push({ at: cursor, clip });
    cursor += clip.length / rate + cfg.gap;
  }
  const total = cursor - cfg.gap + cfg.tail;
  const all = new Float32Array(Math.ceil(total * rate));
  for (const p of parts) all.set(p.clip, Math.round(p.at * rate));
  fs.writeFileSync(`${dir}/voice.wav`, wav16(all, rate));
  const dialog = segments.map((s) => s.text).join(" ");
  fs.writeFileSync(`${tmp}/${id}.txt`, dialog);

  t0 = performance.now();
  execFileSync(RHUBARB, ["-q", "-f", "json", "-d", `${tmp}/${id}.txt`, "-o", `${dir}/mouth.json`, `${dir}/voice.wav`]);
  const rhubarbSec = (performance.now() - t0) / 1000;

  t0 = performance.now();
  execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-i", `${dir}/voice.wav`, "-ar", "16000", "-ac", "1", `${tmp}/${id}16.wav`]);
  const out = await transcribe({ inputPath: `${tmp}/${id}16.wav`, whisperPath: "whisper.cpp", whisperCppVersion: "1.5.5", model: "base.en", tokenLevelTimestamps: true });
  const { captions } = toCaptions({ whisperCppOutput: out });
  const whisperSec = (performance.now() - t0) / 1000;
  const tokens = captions.map((c) => ({ text: c.text, start: +(c.startMs / 1000).toFixed(3), end: +(c.endMs / 1000).toFixed(3) }));
  const words = assignWords(tokens, segments);
  const manifest = { id, voice: v, rate, total: +total.toFixed(3), segments, words, tokens, timing: { loadSec: +loadSec.toFixed(2), ttsSec: +genSec.toFixed(2), rhubarbSec: +rhubarbSec.toFixed(2), whisperSec: +whisperSec.toFixed(2) } };
  fs.writeFileSync(`${dir}/manifest.json`, JSON.stringify(manifest, null, 1));
  console.log(id, JSON.stringify(manifest.timing), "audio", total.toFixed(2), "s |", words.map((w) => w.text).join(""));
}
fs.rmSync(tmp, { recursive: true, force: true });
