"""Narration with the locked voice af_heart, exact phoneme timings and word timings.

    python3 -m prototypes.animation.lipsync.narrate --text "..." --genre horror --out /home/user/anim/protoA/audio
    python3 -m prototypes.animation.lipsync.narrate --plan prototypes/animation/lipsync/fixtures/protoA-delivery.json --out ...

Delivery: each sentence is synthesised on its own (kokoro-js, CPU) so that pauses are placed exactly:
a short pause after a sentence, a long one after "...". Speed and pause lengths come from the genre file
(lotus.delivery.speed, pause_mult) or from an explicit plan. Kokoro's own leading/trailing silence is trimmed.
Writes narration.wav (48 kHz mono 16-bit), narration.timing.json (phones + words, seconds).
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

from . import audio, g2p

HERE = Path(__file__).resolve().parent
GENRES = HERE.parent.parent / "storyteller" / "genres"
NODE_SCRIPT = HERE / "tts_durations.mjs"
GENRE_FILE = {"comedy": "comedy-adventure", "fantasy": "dark-fantasy"}
# base pauses (seconds) before the genre's pause_mult: sentence end, ellipsis, question, comma-split
BASE_PAUSE = {".": 0.20, "...": 0.55, "?": 0.24, "!": 0.20, ";": 0.16}


def genre_delivery(genre):
    name = GENRE_FILE.get(genre, genre)
    d = json.loads((GENRES / f"{name}.json").read_text())["lotus"]["delivery"]
    return float(d["speed"]), float(d["pause_mult"])


def split_sentences(text):
    """Sentences, with '...' ending a chunk even when the sentence continues ("side... so stay")."""
    parts = re.findall(r".+?(?:\.\.\.|…|[.!?;]+|$)(?=\s|$)", text.strip())
    out = []
    for p in (x.strip() for x in parts):
        if not p:
            continue
        end = "..." if p.endswith(("...", "…")) else (p[-1] if p[-1] in ".!?;" else ".")
        out.append((p, end))
    return out


def make_plan(text, genre):
    speed, pm = genre_delivery(genre)
    return {"voice": "af_heart", "lead_in_s": 0.25, "tail_s": 0.45,
            "chunks": [{"text": s, "speed": speed, "pause_after_s": round(BASE_PAUSE.get(e, 0.2) * pm, 3)} for s, e in split_sentences(text)]}


def trim_bounds(x, rate, thr=0.01, pre=0.03, post=0.10):
    idx = np.flatnonzero(np.abs(x) >= thr)
    if len(idx) == 0:
        return 0, len(x)
    return max(0, idx[0] - int(pre * rate)), min(len(x), idx[-1] + int(post * rate))


def synthesise(plan, out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    t_start = time.time()
    with tempfile.TemporaryDirectory() as tmp:
        pj = Path(tmp) / "plan.json"
        pj.write_text(json.dumps({"voice": plan.get("voice", "af_heart"), "chunks": [{"text": c["text"], "speed": c["speed"]} for c in plan["chunks"]]}))
        prefix = Path(tmp) / "k"
        subprocess.run(["node", str(NODE_SCRIPT), str(pj), str(prefix)], check=True, stdout=subprocess.DEVNULL)
        raw, rate = audio.read_wav(f"{prefix}.24k.wav")
        k = json.loads(Path(f"{prefix}.kokoro.json").read_text())
    if len(k["chunks"]) != len(plan["chunks"]):
        raise RuntimeError(f"kokoro split the text into {len(k['chunks'])} chunks, plan has {len(plan['chunks'])}")
    cursor = plan.get("lead_in_s", 0.25)
    placed, phones, words, chunk_info = [], [], [], []
    for c, kc in zip(plan["chunks"], k["chunks"]):
        x = raw[kc["sample0"]:kc["sample0"] + kc["n_samples"]]
        a, b = trim_bounds(x, rate)
        clip = x[a:b]
        off = cursor - a / rate
        frame_s = kc["samples_per_frame"] / rate
        ph = g2p.phones_from_chunk(kc, off, frame_s)
        # clip to the kept audio
        lo, hi = cursor, cursor + len(clip) / rate
        ph = [dict(p, t0=max(p["t0"], lo), t1=min(p["t1"], hi)) for p in ph if p["t1"] > lo and p["t0"] < hi]
        w = g2p.words_from_phones(c["text"], ph)
        placed.append((int(round(cursor * rate)), clip))
        phones += ph
        words += w
        chunk_info.append({"text": c["text"], "speed": c["speed"], "t0": round(lo, 3), "t1": round(hi, 3),
                           "pause_after_s": c["pause_after_s"], "phonemes": kc["phonemes"]})
        cursor = hi + c["pause_after_s"]
    total = cursor - plan["chunks"][-1]["pause_after_s"] + plan.get("tail_s", 0.45)
    y = np.zeros(int(round(total * rate)), dtype=np.float32)
    for s0, clip in placed:
        y[s0:s0 + len(clip)] = clip
    tmpwav = out_dir / "narration.24k.wav"
    audio.write_wav(tmpwav, y, rate)
    audio.resample_ffmpeg(tmpwav, out_dir / "narration.wav", 48000)
    tmpwav.unlink()
    elapsed = time.time() - t_start
    timing = {"source": "kokoro-js 1.2.1 af_heart, durations from the model's own duration predictor (25 ms frames)",
              "voice": "af_heart", "duration_s": round(total, 3), "rate": 48000, "synth_seconds": round(elapsed, 2),
              "text": " ".join(c["text"] for c in plan["chunks"]), "chunks": chunk_info,
              "words": [{"t0": round(w["t0"], 3), "t1": round(w["t1"], 3), "w": w["w"]} for w in words],
              "phones": [{"t0": round(p["t0"], 3), "t1": round(p["t1"], 3), "ph": p["ph"], "ipa": p["ipa"], "stress": p["stress"],
                          "w": p.get("word_text")} for p in phones]}
    (out_dir / "narration.timing.json").write_text(json.dumps(timing, indent=1, ensure_ascii=False))
    return timing


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--text")
    ap.add_argument("--plan", help="explicit delivery plan JSON (overrides --text/--genre)")
    ap.add_argument("--genre", default="horror")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    plan = json.loads(Path(a.plan).read_text()) if a.plan else make_plan(a.text, a.genre)
    t = synthesise(plan, a.out)
    print(json.dumps({"duration_s": t["duration_s"], "words": len(t["words"]), "synth_seconds": t["synth_seconds"]}))


if __name__ == "__main__":
    sys.exit(main())
