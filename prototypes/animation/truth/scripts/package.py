"""Package the Christmas truce video for the owner's manual uploads (youtube_shorts, tiktok, instagram_reels).

    python3 prototypes/animation/truth/scripts/package.py [--video PATH] [--note TEXT]

v2: also writes the cut's timeline (shots, every on-screen text interval, the end card as outro) to
FACTORY_HOME/renders/<id>/render.json, the file pipelines.growth.thumbnails reads, so the cover is taken from a
frame with no caption, quote source line or archival caption on it.

Builds the research spec (sources from the dossier, verification report, media licences) with
pipelines.research.delivery.package_spec, then writes the packages with pipelines.growth.packaging.build.
Nothing is uploaded.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from pipelines import common  # noqa: E402
from pipelines.growth import packaging  # noqa: E402
from pipelines.research import delivery  # noqa: E402

CID = "1914-christmas-truce"
VIDEO = "/home/user/anim/truth/1914-christmas-truce-v2.mp4"
EDL = Path(__file__).resolve().parents[1] / "edl.json"
SDXL = "generated with Animagine XL 4.0 Opt (CreativeML Open RAIL++-M) by FACTORY; shown with the label 'AI recreation'"

ASSETS = [
    {"asset": "Photograph of the Author. St. Yvon, Christmas Day, 1914 (frontispiece photograph, Bruce Bairnsfather, Bullets & Billets, 1916)",
     "origin": "https://www.gutenberg.org/ebooks/11232 (image img13.jpg of the HTML edition)",
     "licence": "Public domain in the US (published 1916); Project Gutenberg marks the eBook 'Public domain in the USA.' and asks "
                "readers outside the US to check local law. Shown resized only, labelled archival.",
     "ai_generated": False},
    *[{"asset": f"recreation plate: {d}", "origin": "generated for this video", "licence": SDXL, "ai_generated": True} for d in (
        "night parapet with candles (S01, S04; graded to dawn in S12; blurred backdrop of S03, S13)", "candle on a sandbag (S02)",
        "soldier in a flooded trench (S05)",
        "British (khaki) and German (field grey) soldiers shaking hands (S06, S07; uniform colours retouched by field_grey.py)",
        "close-up of a handshake (S08b)", "a German soldier in fog walking toward two others (S10)",
        "round leather football in the frost (S09)", "another sector, fires (S11)")],
    {"asset": "Lotus in the trench (S03; iris colour and mouth shapes retouched to canon) and at dawn (S13)",
     "origin": "generated for this video from FACTORY's own canon reference",
     "licence": "Animagine XL 4.0 Opt (CreativeML Open RAIL++-M) with IP-Adapter Plus (Apache-2.0); original character", "ai_generated": True},
    {"asset": "narration (Lotus)", "origin": "Kokoro-82M TTS, voice af_heart", "licence": "Apache-2.0 model; synthetic voice", "ai_generated": True},
    {"asset": "carol melody: Stille Nacht (Franz Gruber, 1818)", "origin": "performed synthetically by scripts/sound.py (no recording)",
     "licence": "composition in the public domain; synthesis is FACTORY's own code", "ai_generated": False},
    {"asset": "wind, boots in mud, distant guns", "origin": "synthesised by scripts/sound.py", "licence": "FACTORY's own code, no samples", "ai_generated": False},
    {"asset": "caption font Inter", "origin": "system font /usr/share/fonts/opentype/inter", "licence": "SIL Open Font License 1.1", "ai_generated": False},
    {"asset": "processing models", "origin": "Real-ESRGAN (BSD-3-Clause) upscaling of generated plates; Depth-Anything-V2-Small (Apache-2.0) depth; "
                                          "anime-seg ISNet (Apache-2.0) matte; Rhubarb (MIT) and whisper.cpp (MIT) timing",
     "licence": "see origin; never applied to the archival photograph", "ai_generated": False},
]


def write_timeline():
    """Shots and text intervals of the cut in the render.json shape thumbnails.candidate_times reads."""
    e = json.loads(EDL.read_text())
    shots = [{"start": s["at"], "end": round(s["at"] + s["dur"], 3), "lotus": "present" if s["lotus"] else "absent",
              "act": s["id"], "beat": s["clip"]} for s in e["shots"] if s["clip"] != "endcard"]
    text = [(c["t0"], c["t1"]) for c in e["captions"]]                       # word-timed captions
    text += [(q["t0"] - 0.1, q["t1"] + 0.3) for q in e["quotes"]]           # quote source line
    text += [(s["at"], s["at"] + s["dur"]) for s in e["shots"] if s["clip"] == "archival"]  # archival caption
    outro = next(s["at"] for s in e["shots"] if s["clip"] == "endcard")
    tl = {"shots": shots, "captions": [{"start": a, "end": b} for a, b in sorted(text)], "outro": {"at": outro},
          "source": str(EDL)}
    p = common.HOME / "renders" / CID / "render.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(tl, indent=1))
    return p


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--video", default=VIDEO); ap.add_argument("--note")
    a = ap.parse_args()
    print("timeline", write_timeline())
    spec = delivery.package_spec(CID, {"title": "The Christmas Truce, 1914", "language": "en"}, assets=ASSETS)
    # The dossier lists Bullets & Billets twice (rsc S2767, S2772: same Gutenberg URL); one line per URL in the description.
    # Its "eBook #11232" also trips packaging's '#1' clickbait check (substring of '#11232'), so write "eBook 11232";
    # the chapter note drops its "Christmas 1914" (source titles alone hit the 5-per-caption keyword cap on TikTok/Reels).
    seen, srcs = set(), []
    for line in spec["sources"]:
        url = line.rsplit(" ", 1)[-1]
        if url not in seen:
            seen.add(url); srcs.append(line.replace("eBook #", "eBook ").replace("(ch. VIII, Christmas 1914)", "(ch. VIII)"))
    spec["sources"] = srcs
    res = packaging.build(CID, a.video, spec, note=a.note)
    print(json.dumps({k: res[k] for k in res if k in ("version", "platforms", "ready", "not_ready", "item_id")} or res, indent=1, default=str)[:3000])


if __name__ == "__main__":
    main()
