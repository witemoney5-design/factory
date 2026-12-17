// Kokoro narration with exact per-phoneme durations (T-059).
//
// kokoro-js 1.2.1 returns only the waveform. The ONNX graph does predict an integer duration per input
// token; tools/expose_durations.py adds it as a second output (`durations`) without changing any value.
// This script runs that graph with kokoro-js's own phonemiser, tokenizer and voice style, so the audio
// is the same as `tts.generate` (check with --verify) and every phoneme has a start and end time.
//
// Usage (any cwd; kokoro-js is imported read-only from /home/user/my-video/node_modules):
//   node tts_durations.mjs <plan.json> <out_prefix> [--verify]
// plan.json: {"voice": "af_heart", "chunks": [{"text": "...", "speed": 0.88}, ...]}
// Writes <out_prefix>.24k.wav (each chunk concatenated, untrimmed; the Python side places them)
// and <out_prefix>.kokoro.json: per chunk {text, phonemes, speed, sample0, n_samples, tokens: [{p, f0, f1}]}
// where f0/f1 are duration frames. One frame = samples_per_frame samples (measured: n_samples / sum(durations)).
import fs from "node:fs";

const NM = process.env.KOKORO_NODE_MODULES || "/home/user/my-video/node_modules";
const MODEL = process.env.KOKORO_DUR_MODEL || "/home/user/tools/kokoro-dur/model_dur.onnx";
const { KokoroTTS, TextSplitterStream } = await import(`${NM}/kokoro-js/dist/kokoro.js`);
const ort = (await import(`${NM}/onnxruntime-node/dist/index.js`)).default;

const [planPath, outPrefix, ...flags] = process.argv.slice(2);
const plan = JSON.parse(fs.readFileSync(planPath, "utf8"));
const voice = plan.voice || "af_heart";
if (voice !== "af_heart") throw new Error(`voice ${voice} differs from the locked canon voice af_heart`);

const tts = await KokoroTTS.from_pretrained("onnx-community/Kokoro-82M-v1.0-ONNX", { dtype: "fp32", device: "cpu" });
const original = tts.model;
const sess = await ort.InferenceSession.create(MODEL, { intraOpNumThreads: 2 });
let last = null;
const withDurations = async (inp) => {
  const t = (x) => new ort.Tensor(x.type, x.data, x.dims);
  const r = await sess.run({ input_ids: t(inp.input_ids), style: t(inp.style), speed: t(inp.speed) });
  last = { durations: Array.from(r.durations.data, Number), ids: Array.from(inp.input_ids.data, Number) };
  return { waveform: r.waveform };
};

async function synth(text, speed) {
  const s = new TextSplitterStream();
  s.push(text);
  s.close();
  const out = [];
  tts.model = withDurations;
  for await (const r of tts.stream(s, { voice, speed })) out.push({ text: r.text, phonemes: r.phonemes, audio: r.audio.audio, ...last });
  return out;
}

const chunks = [], pcm = [];
let sample0 = 0;
const t0 = Date.now();
for (const c of plan.chunks) {
  for (const r of await synth(c.text, c.speed)) {
    const total = r.durations.reduce((a, b) => a + b, 0);
    const spf = r.audio.length / total;
    // ids = [pad, one id per phoneme character kept by the tokenizer..., pad]
    const chars = [...r.phonemes];
    if (r.ids.length !== chars.length + 2) throw new Error(`token/phoneme count mismatch ${r.ids.length} vs ${chars.length + 2}: ${r.phonemes}`);
    let f = 0;
    const tokens = r.ids.map((id, k) => {
      const p = k === 0 || k === r.ids.length - 1 ? "$" : chars[k - 1];
      const tok = { p, f0: f, f1: f + r.durations[k] };
      f += r.durations[k];
      return tok;
    });
    chunks.push({ text: r.text, phonemes: r.phonemes, speed: c.speed, sample0, n_samples: r.audio.length, samples_per_frame: spf, tokens });
    pcm.push(r.audio);
    sample0 += r.audio.length;
  }
}
const synthSeconds = (Date.now() - t0) / 1000;

if (flags.includes("--verify")) {
  // the unmodified kokoro-js path must give the same samples
  tts.model = original;
  const ref = await tts.generate(plan.chunks[0].text, { voice, speed: plan.chunks[0].speed });
  const a = ref.audio, b = pcm[0];
  let maxd = 0;
  for (let i = 0; i < Math.min(a.length, b.length); i++) maxd = Math.max(maxd, Math.abs(a[i] - b[i]));
  console.error(`verify: original ${a.length} samples, with durations ${b.length}, max |diff| ${maxd}`);
}

const all = new Float32Array(sample0);
let o = 0;
for (const p of pcm) { all.set(p, o); o += p.length; }
const w = Buffer.alloc(44 + all.length * 2);
w.write("RIFF", 0); w.writeUInt32LE(36 + all.length * 2, 4); w.write("WAVEfmt ", 8); w.writeUInt32LE(16, 16); w.writeUInt16LE(1, 20); w.writeUInt16LE(1, 22);
w.writeUInt32LE(24000, 24); w.writeUInt32LE(48000, 28); w.writeUInt16LE(2, 32); w.writeUInt16LE(16, 34); w.write("data", 36); w.writeUInt32LE(all.length * 2, 40);
all.forEach((s, i) => w.writeInt16LE(Math.round(Math.max(-1, Math.min(1, s)) * 32767), 44 + i * 2));
fs.writeFileSync(`${outPrefix}.24k.wav`, w);
fs.writeFileSync(`${outPrefix}.kokoro.json`, JSON.stringify({ engine: "kokoro-js 1.2.1 + exposed durations", voice, rate: 24000, synth_seconds: synthSeconds, chunks }, null, 1));
console.log(JSON.stringify({ chunks: chunks.length, seconds: +(sample0 / 24000).toFixed(3), synth_seconds: synthSeconds }));
