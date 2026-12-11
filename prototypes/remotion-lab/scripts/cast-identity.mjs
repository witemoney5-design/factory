// Identity lock: the character's look and voice must not drift between videos.
//   node scripts/cast-identity.mjs lock    record hashes + reference sheets (owner-approved design only)
//   node scripts/cast-identity.mjs check   fail if any design file, voice setting or rendered look changed
// The look check renders each capability sheet and compares it with the stored reference (PSNR via
// FFmpeg). Design files are hashed so a change is caught even before rendering.
import { execFileSync } from "node:child_process";
import crypto from "node:crypto";
import fs from "node:fs";
const mode = process.argv[2] || "check";
const LOCK = "src/cast/identity.lock.json";
const cfg = JSON.parse(fs.readFileSync("src/cast/config.json", "utf8"));
const files = {
  sepi: ["src/cast/chars/Sepi.tsx", "src/mascots/Sepi.tsx"],
  bramble: ["src/cast/chars/Bramble.tsx", "src/mascots/Bramble.tsx"],
  glim: ["src/cast/chars/Glim.tsx", "src/mascots/Glim.tsx"],
};
const shared = ["src/mascots/Mouth.tsx", "src/mascots/rig.ts", "src/cast/core.ts"];
const sha = (f) => crypto.createHash("sha256").update(fs.readFileSync(f)).digest("hex").slice(0, 16);
const ids = Object.keys(files);
const now = {};
for (const id of ids) {
  const sheet = `out/cast/identity-${id}.png`;
  execFileSync("npx", ["remotion", "still", `CastSheet-${id}`, sheet, "--log=error"]);
  now[id] = { files: Object.fromEntries([...files[id], ...shared].map((f) => [f, sha(f)])), voice: cfg.voices[id], sheet };
}
if (mode === "lock") {
  fs.mkdirSync("src/cast/reference", { recursive: true });
  for (const id of ids) { fs.copyFileSync(now[id].sheet, `src/cast/reference/${id}-sheet.png`); now[id].sheet = `src/cast/reference/${id}-sheet.png`; }
  fs.writeFileSync(LOCK, JSON.stringify({ lockedAt: new Date().toISOString().slice(0, 10), characters: now }, null, 1));
  console.log("locked", ids.join(", "));
} else {
  const lock = JSON.parse(fs.readFileSync(LOCK, "utf8")).characters;
  let ok = true;
  for (const id of ids) {
    const issues = [];
    for (const [f, h] of Object.entries(lock[id].files)) if (now[id].files[f] !== h) issues.push(`changed: ${f}`);
    if (JSON.stringify(lock[id].voice) !== JSON.stringify(now[id].voice)) issues.push("voice settings changed");
    const err = execFileSync("sh", ["-c", `ffmpeg -i ${now[id].sheet} -i ${lock[id].sheet} -lavfi psnr -f null - 2>&1 | grep -o 'average:[a-z0-9.]*'`]).toString().trim();
    const psnr = err.includes("inf") ? Infinity : Number(err.split(":")[1]);
    if (psnr < 40) issues.push(`look changed: PSNR ${psnr.toFixed(1)} dB vs reference (needs >= 40)`);
    console.log(`${id}: ${issues.length ? "DRIFT\n  " + issues.join("\n  ") : `ok (PSNR ${psnr === Infinity ? "identical" : psnr.toFixed(1) + " dB"})`}`);
    if (issues.length) ok = false;
  }
  process.exit(ok ? 0 : 1);
}
