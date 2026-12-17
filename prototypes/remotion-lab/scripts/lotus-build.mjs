// Lotus episode build (local, free): compiled episode.json + studio assets -> narration, timeline, cut-outs, mix.
// Usage: node scripts/lotus-build.mjs <story-id> <studio-assets-dir> [voice]
// Output: public/lotus/<id>/{render.json, mix.wav, plates/, cut/}
import { KokoroTTS } from "kokoro-js";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { BEDS, FX } from "./lib/genre-sfx.mjs";
import { SFX } from "./lib/sfx.mjs";

const [id, assets, voiceArg] = process.argv.slice(2);
const SB = "/home/user/factory/prototypes/storyteller";
const STUDIO = "/home/user/studio";
const ep = JSON.parse(fs.readFileSync(`${SB}/build/${id}/episode.json`, "utf8"));
const lore = JSON.parse(fs.readFileSync(`${SB}/lore/universe.json`, "utf8"));
const dir = `public/lotus/${id}`, lib = "public/lotus/sfx";
for (const d of [dir, `${dir}/plates`, `${dir}/cut`, lib]) fs.mkdirSync(d, { recursive: true });
const ff = (...a) => execFileSync("ffmpeg", ["-y", "-loglevel", "error", ...a]);
const py = (...a) => execFileSync(`${STUDIO}/.venv/bin/python`, a, { cwd: STUDIO, stdio: ["ignore", "pipe", "ignore"] }).toString();
// T-031: Lotus's voice is locked in canon/lotus.json and never rotates between videos. An override is for tests only.
const VOICE = ep.voice?.id || "af_heart";
if (voiceArg && voiceArg !== VOICE) throw new Error(`voice ${voiceArg} differs from the locked canon voice ${VOICE}`);
const MOOD = { amber: "#ffb45a", green: "#5fe38f", red: "#ff4a3d", blue: "#6aa8ff", violet: "#b58cff", white: "#f4f7ff" };
const log = [];
const manifestOk = (m, idd) => { const s = m?.shots?.find((x) => x.id === idd); return s && !s.best?.rejected; };
const readM = (p) => (fs.existsSync(p) ? JSON.parse(fs.readFileSync(p, "utf8")) : null);
const mPoses = readM(`${assets}/poses/manifest.json`), mPlates = readM(`${assets}/plates/manifest.json`);

// 1. assets: plates as-is; Lotus poses cut out (expression variant if it passed the identity gates, else the body pose)
const cutMeta = {};
function cut(poseId) {
  if (cutMeta[poseId] !== undefined) return cutMeta[poseId];
  const [, gesture, frame, expr] = poseId.split("--");
  const body = `lotus--${gesture}--${frame}`;
  // chest-up and face prompts carry no gesture (hands are out of frame), so another passing pose of the same framing
  // is an equivalent substitute; prefer one that has the wanted expression
  const same = (frame === "upper" || frame === "face") ? (mPoses?.shots || []).filter((x) => x.id.endsWith(`--${frame}`) && x.id !== body && !x.best?.rejected).map((x) => x.id) : [];
  const cands = [[`${assets}/expr/${poseId}.png`, "expression"], [manifestOk(mPoses, body) ? `${assets}/poses/${body}.png` : null, "body pose (calm face)"],
    ...same.map((b) => [`${assets}/expr/${b}--${expr}.png`, `substitute ${b} with expression`]),
    ...same.map((b) => [`${assets}/poses/${b}.png`, `substitute ${b} (calm face)`]),
    // a rejected cowboy pose falls back to the same gesture at full body (placed as a full shot) before the generic reference
    [frame === "cowboy" && manifestOk(mPoses, `lotus--${gesture}--full`) ? `${assets}/poses/lotus--${gesture}--full.png` : null, "same gesture, full body"],
    [`${STUDIO}/characters/lotus/reference.png`, "reference (fallback)"]];
  const [src, kind] = cands.find(([p]) => p && fs.existsSync(p));
  if (kind !== "expression") log.push(`${poseId}: using ${kind}`);
  const meta = JSON.parse(py("cutout.py", path.resolve(src), path.resolve(`${dir}/cut/${poseId}.png`)));
  return (cutMeta[poseId] = { src: `lotus/${id}/cut/${poseId}.png`, frame: (kind.startsWith("reference") || kind.startsWith("same gesture")) ? "full" : frame, kind, ...meta });
}

// 2. narration (Kokoro, Apache 2.0, CPU)
const tts = await KokoroTTS.from_pretrained("onnx-community/Kokoro-82M-v1.0-ONNX", { dtype: "fp32", device: "cpu" });
let rate = 24000, cursor = 0.15;
const parts = [], beats = [];
const speed = ep.delivery.speed, pm = ep.delivery.pause_mult;
for (const [i, b] of ep.beats.entries()) {
  const a = await tts.generate(b.line, { voice: VOICE, speed });
  rate = a.sampling_rate;
  let i0 = 0, i1 = a.audio.length - 1;
  while (i0 < i1 && Math.abs(a.audio[i0]) < 0.01) i0++;
  while (i1 > i0 && Math.abs(a.audio[i1]) < 0.01) i1--;
  const clip = a.audio.slice(Math.max(0, i0 - rate * 0.03), Math.min(a.audio.length, i1 + rate * 0.1));
  const twist = ["twist", "reveal", "cliffhanger", "turn", "release"].includes(b.act);
  const pre = i === 0 ? 0 : twist ? ep.pause_before_twist_s : 0.18 * pm;
  const start = cursor, vStart = start + pre, vEnd = vStart + clip.length / rate, end = vEnd + 0.32 * pm;
  parts.push({ at: vStart, clip });
  beats.push({ act: b.act, start, voice: [vStart, vEnd], end, silentPre: twist && ep.sound.silence_before_twist ? [start, vStart] : null });
  cursor = end;
}
const outroAt = cursor, total = cursor + 2.4;

// 3. timeline: shots split each beat evenly; captions in short chunks timed by characters
// interiors get no weather (rain, snow, sand, falling ash or petals): judged from the plate's own prompt
let platePrompts = {};
try { for (const x of JSON.parse(fs.readFileSync(`${SB}/build/${id}/job-plates.json`, "utf8")).shots) platePrompts[x.id] = x.prompt; } catch {}
const INDOOR = /\b(indoors|interior|room|bedroom|hallway|corridor|cafe|café|kitchen|library|office|workshop|workbench|laboratory|stairwell|attic|basement|shop|classroom)\b/i;
const shots = ep.shots.map((s) => {
  const b = beats[s.beat], span = (b.end - b.start) / s.of;
  const plateFile = `${assets}/plates/${s.plate}.png`;
  let plate = null;
  if (fs.existsSync(plateFile) && manifestOk(mPlates, s.plate)) { fs.copyFileSync(plateFile, `${dir}/plates/${s.plate}.png`); plate = `lotus/${id}/plates/${s.plate}.png`; }
  else log.push(`${s.plate}: plate missing or rejected, dark fallback`);
  return { start: +(b.start + span * s.part).toFixed(3), end: +(b.start + span * (s.part + 1)).toFixed(3), plate, cam: s.cam, frame: s.frame,
    lotus: s.lotus, pose: s.pose ? cut(s.pose) : null, lantern: MOOD[s.lantern] || MOOD.green, act: s.act, beat: s.beat, part: s.part, indoor: INDOOR.test(platePrompts[s.plate] || "") };
});
const captions = ep.beats.flatMap((b, i) => {
  const chunks = b.line.match(/[^,.;:!?]+[,.;:!?]*/g).flatMap((c) => { const w = c.trim().split(/\s+/); const out = []; for (let k = 0; k < w.length; k += 5) out.push(w.slice(k, k + 5).join(" ")); return out; });
  const [v0, v1] = beats[i].voice, n = chunks.reduce((s, c) => s + c.length, 0);
  let t = v0;
  return chunks.map((c) => { const d = ((v1 - v0) * c.length) / n; const r = { start: +t.toFixed(3), end: +(t + d).toFixed(3), text: c }; t += d; return r; });
});

// 4. sound: narration + genre beds (ducked in the silence before a twist) + cues + ember chime
const all = new Float32Array(Math.ceil(total * rate));
for (const p of parts) all.set(p.clip, Math.round(p.at * rate));
const w = Buffer.alloc(44 + all.length * 2);
w.write("RIFF", 0); w.writeUInt32LE(36 + all.length * 2, 4); w.write("WAVEfmt ", 8); w.writeUInt32LE(16, 16); w.writeUInt16LE(1, 20); w.writeUInt16LE(1, 22);
w.writeUInt32LE(rate, 24); w.writeUInt32LE(rate * 2, 28); w.writeUInt16LE(2, 32); w.writeUInt16LE(16, 34); w.write("data", 36); w.writeUInt32LE(all.length * 2, 40);
all.forEach((s, i) => w.writeInt16LE(Math.round(Math.max(-1, Math.min(1, s)) * 32767), 44 + i * 2));
fs.writeFileSync(`${dir}/narration.wav`, w);
const LIB = { ...SFX, ...BEDS, ...FX };
const need = new Set([...ep.sound.bed, ...ep.beats.flatMap((b) => b.sfx), "ember"]);
for (const n of need) {
  if (!LIB[n]) { log.push(`sound ${n}: no preset, skipped`); continue; }
  if (!fs.existsSync(`${lib}/${n}.wav`)) ff(...LIB[n], "-ar", "48000", "-ac", "1", `${lib}/${n}.wav`);
}
const beds = ep.sound.bed.filter((n) => LIB[n]);
const duck = beats.filter((b) => b.silentPre).map((b) => `between(t,${b.silentPre[0].toFixed(2)},${b.silentPre[1].toFixed(2)})`).join("+") || "0";
const cues = ep.beats.flatMap((b, i) => b.sfx.filter((s) => LIB[s]).map((s, k) => ({ s, at: beats[i].voice[0] + k * 0.9 + (b.act === "hook" ? 0.1 : 0.4) })));
cues.push({ s: "ember", at: outroAt + 0.3 });
const inputs = ["-i", `${dir}/narration.wav`];
beds.forEach((n) => inputs.push("-stream_loop", "-1", "-i", `${lib}/${n}.wav`));
cues.forEach((c) => inputs.push("-i", `${lib}/${c.s}.wav`));
const f = [`[0]aresample=48000,volume=1.0[n]`,
  ...beds.map((_, k) => `[${k + 1}]atrim=0:${total},volume='0.32*(1-0.95*(${duck}))':eval=frame,afade=t=out:st=${(total - 1.2).toFixed(2)}:d=1.2[b${k}]`),
  ...cues.map((c, k) => `[${k + 1 + beds.length}]adelay=${Math.round(c.at * 1000)}:all=1,volume=0.8[c${k}]`),
  `[n]${beds.map((_, k) => `[b${k}]`).join("")}${cues.map((_, k) => `[c${k}]`).join("")}amix=inputs=${1 + beds.length + cues.length}:normalize=0:duration=first,alimiter=limit=0.9[out]`];
ff(...inputs, "-filter_complex", f.join(";"), "-map", "[out]", "-ar", "48000", "-ac", "2", `${dir}/mix.wav`);

const render = { id, title: ep.title, genre: ep.genre, series: ep.series, fps: 30, total: +total.toFixed(3), grade: ep.grade, atmosphere: ep.atmosphere,
  transitions: ep.transitions, voice: { name: VOICE, locked: true }, shots, captions, outro: { at: +outroAt.toFixed(3), ember: lore.continuity_state.ember_count + 1, line: ep.outro.line },
  audio: `lotus/${id}/mix.wav`, log };
fs.writeFileSync(`${dir}/render.json`, JSON.stringify(render, null, 1));
console.log(id, "duration", total.toFixed(1), "s; shots", shots.length, "; notes:", log.length ? "\n  " + log.join("\n  ") : "none");
