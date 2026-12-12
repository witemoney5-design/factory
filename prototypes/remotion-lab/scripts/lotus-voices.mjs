// Voice auditions for Lotus (T-031): same two lines, four Kokoro voices, same speed. The owner picks one; it is then locked.
import { KokoroTTS } from "kokoro-js";
import fs from "node:fs";
import { execFileSync } from "node:child_process";
const tts = await KokoroTTS.from_pretrained("onnx-community/Kokoro-82M-v1.0-ONNX", { dtype: "fp32", device: "cpu" });
const text = "At two forty, something knocks on Ren's wall. Every night. Three slow knocks. She still calls every Sunday at six. Now somebody answers. Keep a light on.";
for (const v of [process.argv[2]]) {
  const a = await tts.generate(text, { voice: v, speed: 0.9 });
  await a.save(`out/lotus/voices/${v}.wav`);
  execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-i", `out/lotus/voices/${v}.wav`, "-b:a", "96k", `out/lotus/voices/${v}.mp3`]);
  console.log(v, (a.audio.length / a.sampling_rate).toFixed(1), "s");
}
