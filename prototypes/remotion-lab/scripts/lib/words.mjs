// Turn whisper.cpp tokens into clean words attached to script segments.
// Tokens that do not start with a space continue the previous word ("We" + "'ll").
// Non-speech markers ([BLANK_AUDIO]) and stray punctuation are dropped; each word is
// attached to the nearest segment and clamped inside it (whisper edges drift ~0.3 s).
export function assignWords(tokens, segments) {
  const words = [];
  let skip = false;
  for (const tk of tokens) {
    const raw = tk.text;
    if (raw.includes("[")) skip = true;
    if (skip) { if (raw.includes("]")) skip = false; continue; }
    if (!/[A-Za-z0-9]/.test(raw)) { if (words.length) words[words.length - 1].text += raw.trim(); continue; }
    const start = tk.start, end = tk.end;
    if (words.length && !raw.startsWith(" ") && start - words[words.length - 1].end < 0.25) {
      const w = words[words.length - 1]; w.text += raw; w.end = end; continue;
    }
    words.push({ text: raw.startsWith(" ") ? raw : " " + raw, start, end });
  }
  // When whisper heard the same number of words as the script has, assign by order (exact);
  // otherwise fall back to the nearest segment in time.
  const counts = segments.map((s) => s.text.split(/\s+/).filter(Boolean).length);
  if (counts.reduce((a, b) => a + b, 0) === words.length) {
    let k = 0;
    return counts.flatMap((n, seg) => words.slice(k, (k += n)).map((w) => clampTo(w, segments[seg], seg)));
  }
  return words.map((w) => {
    const mid = (w.start + w.end) / 2;
    let seg = 0, best = Infinity;
    segments.forEach((s, i) => { const d = mid < s.start ? s.start - mid : mid > s.end ? mid - s.end : 0; if (d < best) { best = d; seg = i; } });
    return clampTo(w, segments[seg], seg);
  });
}
function clampTo(w, s, seg) {
  const start = Math.min(Math.max(w.start, s.start), s.end - 0.05);
  return { text: w.text, start: +start.toFixed(3), end: +Math.max(start + 0.05, Math.min(w.end, s.end)).toFixed(3), seg };
}
