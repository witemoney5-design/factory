import { transcribe, toCaptions } from "@remotion/install-whisper-cpp";
import { execSync } from "node:child_process";
import fs from "node:fs";
const S = "/tmp/claude-0/s/674535328363/scratchpad";
for (const id of ["sepi", "bramble", "glim"]) {
  execSync(`ffmpeg -y -loglevel error -i public/mascots/${id}.wav -ar 16000 -ac 1 ${S}/${id}16.wav`);
  const t = performance.now();
  const out = await transcribe({ inputPath: `${S}/${id}16.wav`, whisperPath: "whisper.cpp", whisperCppVersion: "1.5.5", model: "base.en", tokenLevelTimestamps: true });
  const { captions } = toCaptions({ whisperCppOutput: out });
  fs.writeFileSync(`public/mascots/${id}-captions.json`, JSON.stringify(captions));
  console.log(id, ((performance.now() - t) / 1000).toFixed(2), "s |", captions.map((c) => c.text).join(""));
}
