import { KokoroTTS } from "kokoro-js";
import fs from "node:fs";
const lines = {
  sepi: { voice: "af_heart", speed: 1.05, text: "Hi! I'm Sepi. I'm a cuttlefish, so I have three hearts, blue blood, and skin that changes colour in a blink. When something amazes me, you'll see it. Today: a planet where, scientists think, it rains glass. Let's dive in." },
  bramble: { voice: "bm_fable", speed: 0.95, text: "Good evening. I'm Bramble. I'm a pangolin, which means my scales are made of keratin, the same stuff as your fingernails. I collect stories the way other people collect stamps. Tonight: the island you can only walk to when the tide is out." },
  glim: { voice: "am_puck", speed: 1.1, text: "Hey! Glim here! I'm a little spark of light, and I can turn into almost anything. Watch. A chart. A globe. A lightning bolt! Today's question: how often does lightning strike the Earth? Stick around." },
};
const t0 = performance.now();
const tts = await KokoroTTS.from_pretrained("onnx-community/Kokoro-82M-v1.0-ONNX", { dtype: "fp32", device: "cpu" });
const load = (performance.now() - t0) / 1000;
const out = { loadSec: +load.toFixed(1) };
for (const [id, l] of Object.entries(lines).filter(([k]) => !process.env.ONLY || k === process.env.ONLY)) {
  const t = performance.now();
  const a = await tts.generate(l.text, { voice: l.voice, speed: l.speed });
  const gen = (performance.now() - t) / 1000;
  await a.save(`public/mascots/${id}.wav`);
  fs.writeFileSync(`public/mascots/${id}.txt`, l.text);
  out[id] = { voice: l.voice, speed: l.speed, audioSec: +(a.audio.length / a.sampling_rate).toFixed(2), genSec: +gen.toFixed(2) };
  console.log(id, JSON.stringify(out[id]));
}
const prev = fs.existsSync("public/mascots/voices.json") ? JSON.parse(fs.readFileSync("public/mascots/voices.json")) : {};
fs.writeFileSync("public/mascots/voices.json", JSON.stringify({ ...prev, ...out }, null, 1));
