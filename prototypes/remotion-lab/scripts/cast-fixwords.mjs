import fs from "node:fs";
import { assignWords } from "./lib/words.mjs";
for (const id of ["sepi", "bramble", "glim"]) {
  const f = `public/cast/${id}/manifest.json`, m = JSON.parse(fs.readFileSync(f, "utf8"));
  m.words = assignWords(m.tokens ?? m.words, m.segments);
  fs.writeFileSync(f, JSON.stringify(m, null, 1));
  console.log(id, m.words.length, m.words.map((w) => `${w.seg}${w.text}`).join(""));
}
