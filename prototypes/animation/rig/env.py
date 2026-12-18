"""Environment regions of a painted scene (window, candles, lamps) by visual grounding.

Model: Qwen3-VL-2B-Instruct (Apache-2.0), CPU, asked for JSON boxes in its native 0-1000 coordinates.
Boxes are refined with SAM (parts.Segmenter) into masks. Run under heavy.lock (about 1-2 min on 4 CPUs).
Usage: python -m prototypes.animation.rig.env <image> <out.json>
"""
import json, re, sys, time
from pathlib import Path
from PIL import Image

MODEL = "Qwen/Qwen3-VL-2B-Instruct"
ASK = ("Locate every window and every candle flame or small light source in this picture. "
       "Answer only with JSON: [{\"label\": \"window\" or \"candle\" or \"lamp\", \"bbox_2d\": [x1, y1, x2, y2]}].")


def ground(path, max_side=896):
    import torch
    from transformers import AutoModelForImageTextToText, AutoProcessor
    torch.set_num_threads(4)
    im = Image.open(path).convert("RGB"); W, H = im.size
    s = max_side / max(W, H); small = im.resize((int(W * s) // 32 * 32, int(H * s) // 32 * 32))
    proc = AutoProcessor.from_pretrained(MODEL)
    model = AutoModelForImageTextToText.from_pretrained(MODEL, torch_dtype=torch.float32).eval()
    msgs = [{"role": "user", "content": [{"type": "image", "image": small}, {"type": "text", "text": ASK}]}]
    inp = proc.apply_chat_template(msgs, tokenize=True, add_generation_prompt=True, return_dict=True, return_tensors="pt")
    with torch.inference_mode():
        out = model.generate(**inp, max_new_tokens=400, do_sample=False)
    txt = proc.batch_decode(out[:, inp["input_ids"].shape[1]:], skip_special_tokens=True)[0]
    m = re.search(r"\[.*\]", txt, re.S)
    items = json.loads(m.group(0)) if m else []
    res = []
    for it in items:
        b = it.get("bbox_2d") or it.get("bbox")
        if not b or len(b) != 4: continue
        res.append({"label": str(it.get("label", "")).lower(), "box": [round(b[0] / 1000 * W), round(b[1] / 1000 * H), round(b[2] / 1000 * W), round(b[3] / 1000 * H)]})
    return {"raw": txt, "items": res}


if __name__ == "__main__":
    t = time.time(); r = ground(sys.argv[1]); r["sec"] = round(time.time() - t, 1)
    Path(sys.argv[2]).write_text(json.dumps(r, indent=1)); print(json.dumps(r, indent=1))
