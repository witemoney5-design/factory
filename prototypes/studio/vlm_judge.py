"""VLM second opinion for character renders (T-044, research prototype, CPU).

Runs a small vision-language model on renders that the rule-based gates (identity.py) ALREADY PASSED
and asks fixed two-choice questions about things the gates miss: extra people, hair ornaments, both
eyes visible (Lotus shows one), face cut off by the frame, malformed hands, coat colours, streak colour.
Each answer is a probability read from the model's next-token logits (one forward pass per question,
no free-text generation), so thresholds can be tuned and nothing has to be parsed.

Usage (ALWAYS under the shared lock; the script refuses to load a model if nobody holds it):
    flock /home/user/studio/heavy.lock python vlm_judge.py img1.png img2.png --out judge.json
Options:
    --model qwen3vl|smolvlm  (default qwen3vl = Qwen/Qwen3-VL-2B-Instruct, Apache-2.0, bf16, ~4.3 GB)
    --budget SECONDS         stop cleanly after this long (default 780 = 13 min; lock windows stay short)
    --questions a,b,...|all  question keys (default: the ones the verdict uses)
    Results already in --out (same model) are reused, so a long list can be processed in several
    locked runs: just repeat the same command until it prints "remaining 0".

Verdict per image (only meaningful for gate-passed images):
    reject  a critical question answered "bad" with p >= REJECT_P
    review  a critical or soft question answered "bad" with p >= REVIEW_P
    pass    otherwise
Thresholds are first guesses from a 47-image calibration (calib/vlm-eval/eval.md); not tuned on held-out data.
"""
import argparse, fcntl, json, os, resource, sys, time
from pathlib import Path

LOCK = "/home/user/studio/heavy.lock"
MODELS = {
    "qwen3vl": "Qwen/Qwen3-VL-2B-Instruct",          # Apache-2.0
    "smolvlm": "HuggingFaceTB/SmolVLM-500M-Instruct",  # Apache-2.0
}
# key: (question, [option the character should get, option that is a defect], role, region)
#   role   reject: a confident defect answer rejects;  review: flags for a human;  info: recorded, not used
#   region full: whole image;  head: crop around the largest detected head (more pixels on hair and eyes)
QUESTIONS = {
    "multiple_people": ("Is there more than one person or more than one face in this image, including "
                        "partial, faded or background figures? Answer yes or no.", ["no", "yes"], "reject", "full"),
    "hair_ornament": ("Is there a hair clip, hairpin, hair band or any other hair ornament or accessory "
                      "in her hair? Answer yes or no.", ["no", "yes"], "reject", "full"),
    "hair_ornament_head": ("Is there a hair clip, hairpin, hair band or any other hair ornament or accessory "
                           "in her hair? Answer yes or no.", ["no", "yes"], "info", "head"),
    "both_eyes": ("Look at her face. Is one of her eyes hidden behind her hair, or are both of her eyes "
                  "visible? Answer 'one' or 'both'.", ["one", "both"], "info", "full"),
    "one_eye_hidden_head": ("Is one of her eyes covered by her hair? Answer yes or no.", ["yes", "no"], "info", "head"),
    "eye_count_head": ("How many of her eyes can you see? Answer 1 or 2.", ["1", "2"], "info", "head"),
    "face_cut_off": ("Is her face partly cut off by the edge of the image, so that her eyes or mouth are "
                     "outside the picture? Answer yes or no.", ["no", "yes"], "info", "full"),
    "eyes_in_frame": ("Can you see at least one of her eyes in this picture? Answer yes or no.",
                      ["yes", "no"], "review", "full"),
    "hands_malformed": ("Are any of the visible hands malformed, for example with extra fingers, missing "
                        "fingers, fused fingers or twisted shapes? Answer yes or no.", ["no", "yes"], "info", "full"),
    "coat_white_green": ("Is she wearing a white coat with green trim? Answer yes or no.", ["yes", "no"], "review", "full"),
    "green_streak": ("Does her black hair have a green streak? Answer yes or no.", ["yes", "no"], "info", "full"),
    "streak_colour_head": ("Her black hair has one streak of a lighter colour. Is that streak green or white? "
                           "Answer green or white.", ["green", "white"], "info", "head"),
}
REJECT_P, REVIEW_P = 0.80, 0.50


def lock_held_by_someone():
    """True if heavy.lock is currently held (by our `flock` parent, we assume)."""
    try:
        fd = os.open(LOCK, os.O_RDONLY)
    except OSError:
        return False
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(fd, fcntl.LOCK_UN)
        return False
    except BlockingIOError:
        return True
    finally:
        os.close(fd)


def rss_gb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6  # Linux: kB -> GB


def resize(im, max_pixels):
    w, h = im.size
    s = min(1.0, (max_pixels / (w * h)) ** 0.5)
    w2, h2 = max(32, int(w * s) // 32 * 32), max(32, int(h * s) // 32 * 32)
    return im.resize((w2, h2)) if (w2, h2) != (w, h) else im


class Judge:
    def __init__(self, model="qwen3vl", max_pixels=512 * 768, threads=4):
        import torch
        torch.set_num_threads(threads)
        self.torch, self.kind, self.max_pixels = torch, model, max_pixels
        t = time.time()
        rid = MODELS[model]
        if model == "qwen3vl":
            # Built by hand: AutoProcessor for Qwen3-VL also builds a video processor that needs torchvision.
            from transformers import AutoImageProcessor, AutoTokenizer, Qwen3VLForConditionalGeneration
            self.improc, self.tok = AutoImageProcessor.from_pretrained(rid), AutoTokenizer.from_pretrained(rid)
            self.model = Qwen3VLForConditionalGeneration.from_pretrained(rid, dtype=torch.bfloat16)
        else:
            from transformers import AutoProcessor, AutoModelForImageTextToText
            self.proc = AutoProcessor.from_pretrained(rid)
            self.tok = self.proc.tokenizer
            self.model = AutoModelForImageTextToText.from_pretrained(rid, dtype=torch.bfloat16)
        self.model.eval()
        self.load_s = time.time() - t
        self.load_rss_gb = rss_gb()
        tok = self.tok
        self._ids = {}  # per question: first-token ids of each option (case / leading-space variants)
        for key, (q, opts, *_) in QUESTIONS.items():
            sets = []
            for o in opts:
                ids = set()
                for v in (o, o.capitalize(), " " + o, " " + o.capitalize()):
                    e = tok.encode(v, add_special_tokens=False)
                    if e and tok.decode(e[:1]).strip(): ids.add(e[0])  # skip a bare-space first token
                sets.append(ids)
            shared = sets[0] & sets[1]
            self._ids[key] = [sorted(x - shared) for x in sets]

    def _inputs(self, im, q):
        if self.kind == "qwen3vl":
            if getattr(self, "_im", None) is not im:  # pixel values are the same for every question
                self._im, self._pix = im, self.improc(images=[im], return_tensors="pt")
            n = int(self._pix["image_grid_thw"].prod()) // self.improc.merge_size ** 2
            text = ("<|im_start|>user\n<|vision_start|>" + "<|image_pad|>" * n + "<|vision_end|>" + q
                    + "<|im_end|>\n<|im_start|>assistant\n")
            ids = self.tok(text, return_tensors="pt")
            pad = self.tok.convert_tokens_to_ids("<|image_pad|>")
            ids["mm_token_type_ids"] = (ids["input_ids"] == pad).long()  # 1 = image token, for M-RoPE positions
            return {**ids, "pixel_values": self._pix["pixel_values"].to(self.torch.bfloat16),
                    "image_grid_thw": self._pix["image_grid_thw"]}
        msgs = [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": q}]}]
        prompt = self.proc.apply_chat_template(msgs, add_generation_prompt=True)
        x = self.proc(text=prompt, images=[im], return_tensors="pt", do_image_splitting=True,
                      size={"longest_edge": 1024})
        x["pixel_values"] = x["pixel_values"].to(self.torch.bfloat16)
        return x

    def ask(self, im, key):
        q, opts, *_ = QUESTIONS[key]
        inp = self._inputs(im, q)
        with self.torch.inference_mode():
            logits = self.model(**inp).logits[0, -1].float()
        lp = self.torch.log_softmax(logits, -1)
        s = [self.torch.logsumexp(lp[ids], 0) for ids in self._ids[key]]
        good, bad = s
        p_bad = float(self.torch.sigmoid(bad - good))
        mass = float(self.torch.exp(good).item() + self.torch.exp(bad).item())  # how much the model followed the format
        return {"p_defect": round(p_bad, 4), "answer": opts[1] if p_bad >= 0.5 else opts[0],
                "option_mass": round(mass, 3)}

    def judge(self, path, keys):
        from PIL import Image
        t = time.time()
        full = Image.open(path).convert("RGB")
        im = resize(full, self.max_pixels)
        r = {"size": list(im.size)}
        head = None
        if any(QUESTIONS[k][3] == "head" for k in keys):
            head, r["head_box"] = head_crop(full)
            head = resize(head, self.max_pixels // 2) if head is not None else im
        r["answers"] = {k: self.ask(head if QUESTIONS[k][3] == "head" else im, k) for k in keys}
        r["seconds"] = round(time.time() - t, 2)
        return r


def head_crop(im, pad=0.35):
    """Largest head from the anime head detector already used by the gates (dghs-imgutils, MIT; ONNX)."""
    from imgutils.detect import detect_heads
    heads = detect_heads(im)
    if not heads:
        return None, None
    (x0, y0, x1, y1), _, _ = max(heads, key=lambda h: (h[0][2] - h[0][0]) * (h[0][3] - h[0][1]))
    w, h = x1 - x0, y1 - y0
    box = (max(0, int(x0 - w * pad)), max(0, int(y0 - h * pad)), min(im.width, int(x1 + w * pad)), min(im.height, int(y1 + h * pad)))
    return im.crop(box), list(box)


def verdict(answers):
    reasons, level = [], "pass"
    for k, a in answers.items():
        role = QUESTIONS[k][2] if k in QUESTIONS else "info"
        if role == "info": continue
        crit = role == "reject"
        p = a["p_defect"]
        if crit and p >= REJECT_P:
            level = "reject"; reasons.append(f"{k} p={p:.2f}")
        elif p >= REVIEW_P:
            if level == "pass": level = "review"
            reasons.append(f"{k} p={p:.2f}" + ("" if crit else " (soft)"))
    return {"verdict": level, "reasons": reasons}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("images", nargs="+")
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="qwen3vl", choices=list(MODELS))
    ap.add_argument("--max-pixels", type=int, default=512 * 768)
    ap.add_argument("--budget", type=float, default=780)
    ap.add_argument("--questions", default=",".join(k for k, v in QUESTIONS.items() if v[2] != "info"),
                    help="comma list; default = the questions used by the verdict; 'all' = every question")
    ap.add_argument("--no-lock-check", action="store_true", help="skip the heavy.lock check (do not use on the shared box)")
    a = ap.parse_args()
    keys = list(QUESTIONS) if a.questions == "all" else [k for k in a.questions.split(",") if k]
    out = Path(a.out)
    res = json.loads(out.read_text()) if out.exists() else {}
    meta = res.setdefault("_meta", {})
    if meta.get("model") not in (None, MODELS[a.model]) or meta.get("max_pixels") not in (None, a.max_pixels):
        sys.exit(f"{out} holds results for {meta.get('model')} @ {meta.get('max_pixels')} px; use another --out")
    imgs = res.setdefault("images", {})
    todo = [p for p in a.images if p not in imgs or set(keys) - set(imgs[p]["answers"])]
    if not todo:
        print("remaining 0"); return
    if not a.no_lock_check and not lock_held_by_someone():
        sys.exit(f"refusing to load a model outside the lock: run as  flock {LOCK} python vlm_judge.py ...")
    t0 = time.time()
    j = Judge(a.model, a.max_pixels)
    meta.update(model=MODELS[a.model], max_pixels=a.max_pixels, dtype="bfloat16", threads=4,
                questions={k: {"q": v[0], "options_good_bad": v[1], "role": v[2], "region": v[3]} for k, v in QUESTIONS.items()},
                thresholds={"reject": REJECT_P, "review": REVIEW_P})
    meta.setdefault("runs", []).append({"load_s": round(j.load_s, 1), "rss_after_load_gb": round(j.load_rss_gb, 2)})
    print(f"loaded {MODELS[a.model]} in {j.load_s:.1f}s, rss {j.load_rss_gb:.2f} GB", flush=True)
    done = 0
    for p in todo:
        if time.time() - t0 > a.budget:
            break
        r = j.judge(p, keys)
        r["timed"] = {"questions": len(keys), "seconds": r["seconds"]}
        if p in imgs:
            r["answers"] = {**imgs[p]["answers"], **r["answers"]}
            r["timed_runs"] = imgs[p].get("timed_runs", [{"questions": len(imgs[p]["answers"]), "seconds": imgs[p]["seconds"]}])
        r.setdefault("timed_runs", []).append(r.pop("timed"))
        r.update(verdict(r["answers"]))
        imgs[p] = r; done += 1
        meta["runs"][-1].update(peak_rss_gb=round(rss_gb(), 2), images=done)
        out.write_text(json.dumps(res, indent=1))
        print(f"{r['verdict']:6s} {r['seconds']:6.1f}s {p} {'; '.join(r['reasons'])}", flush=True)
    print(f"done {done}, remaining {len(todo) - done}, peak rss {rss_gb():.2f} GB")


if __name__ == "__main__":
    main()
