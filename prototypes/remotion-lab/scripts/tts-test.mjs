import { KokoroTTS } from "kokoro-js";
const text = "Every second, the Sun turns four million tonnes of matter into pure energy. That light takes eight minutes to reach you. But the energy inside it began its journey about a hundred thousand years ago, bouncing through the Sun's dense core.";
for (const dtype of ["q8", "fp32"]) {
  const t0 = performance.now();
  const tts = await KokoroTTS.from_pretrained("onnx-community/Kokoro-82M-v1.0-ONNX", { dtype, device: "cpu" });
  const t1 = performance.now();
  const audio = await tts.generate(text, { voice: "af_heart" });
  const t2 = performance.now();
  const secs = audio.audio.length / audio.sampling_rate;
  await audio.save(`public/narration-${dtype}.wav`);
  console.log(JSON.stringify({ dtype, loadSec: ((t1 - t0) / 1000).toFixed(1), genSec: ((t2 - t1) / 1000).toFixed(2), audioSec: secs.toFixed(2), realtimeFactor: (secs / ((t2 - t1) / 1000)).toFixed(2) }));
}
