"""CLI for growth and distribution (manual publishing mode; nothing is ever uploaded).

    python3 -m pipelines.growth package ITEM_ID --video V.mp4 --story STORY_ID_OR_JSON [--allow-not-ready]
    python3 -m pipelines.growth requests            # process open Content Inbox requests
    python3 -m pipelines.growth sweep               # package finished engine productions, then process requests
    python3 -m pipelines.growth inbox               # inbox-ready items, reserve, published state (JSON)
    python3 -m pipelines.growth perf                # rebuild and print the performance view
    python3 -m pipelines.growth status
    FACTORY_HOME=/tmp/x python3 -m pipelines.growth sample [--video V.mp4]   # end-to-end sample in a temporary home
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pipelines import common

SAMPLE_VIDEO = "/home/user/anim/protoA/protoA-rig.mp4"
# Prototype A (prototypes/animation/TRACK.md): Lotus speaks to camera. Every field is taken from its narration line.
SAMPLE_SPEC = {
    "id": "protoA-lotus-intro", "genre": "horror", "format": "short",
    "title": "A Door That Only Opens From the Other Side",
    "logline": "Lotus collects the stories nobody finished telling. Tonight's is about a door that only opens from the other side.",
    "hook": "Hello, I'm Lotus. I collect the stories nobody finished telling. Some are kind. Some are not. Tonight's is about a "
            "door that only opens from the other side... so stay near my light, and whatever you hear, don't answer it.",
    "thumbnail_text": "Don't answer it", "character_always_on_screen": True, "dry_run": True,
}


def _print(x):
    print(json.dumps(x, indent=1, default=str))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m pipelines.growth", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("package")
    p.add_argument("item_id"); p.add_argument("--video"); p.add_argument("--story")
    p.add_argument("--allow-not-ready", action="store_true", help="write the package even if inspection or checks fail (marked NOT READY)")
    sub.add_parser("requests"); sub.add_parser("sweep"); sub.add_parser("inbox"); sub.add_parser("perf"); sub.add_parser("status")
    s = sub.add_parser("sample")
    s.add_argument("--video", default=SAMPLE_VIDEO)
    s.add_argument("--force", action="store_true", help="allow the default FACTORY_HOME (not recommended)")
    a = ap.parse_args(argv)
    from pipelines.growth import feed, packaging, performance, requests, status
    if a.cmd == "package":
        story = a.story
        if story and story.endswith(".json") and Path(story).exists():
            story = json.loads(Path(story).read_text()) | {"_path": str(Path(story).resolve())}
        try:
            _print(packaging.build(a.item_id, a.video, story, allow_not_ready=a.allow_not_ready))
        except packaging.NotReady as e:
            print(f"refused: {e}", file=sys.stderr)
            return 2
    elif a.cmd == "requests":
        _print(requests.process())
    elif a.cmd == "sweep":
        _print({"packaged": requests.package_finished_productions(), "requests": requests.process()})
    elif a.cmd == "inbox":
        _print(feed.inbox())
    elif a.cmd == "perf":
        _print({"ingest": performance.ingest(), "view": performance.view()})
    elif a.cmd == "status":
        _print(status.status())
    elif a.cmd == "sample":
        if common.HOME.resolve() == (Path.home() / ".factory").resolve() and not a.force:
            print("refused: run the sample in a temporary home, e.g. FACTORY_HOME=$(mktemp -d) python3 -m pipelines.growth sample",
                  file=sys.stderr)
            return 2
        from pipelines.ops.db import init_db as ops_init
        ops_init().close()
        res = packaging.build(SAMPLE_SPEC["id"], a.video, SAMPLE_SPEC, allow_not_ready=True)
        from pipelines.ops import inbox as ops_inbox
        seen = ops_inbox.items()
        it = next(i for i in seen["items"] if i["item_id"] == SAMPLE_SPEC["id"])
        _print({"home": str(common.HOME), "package": res, "inbox_sees": {
            p: {k: v.get(k) for k in ("version", "title", "recommended_time", "video_path", "thumbnail_path")} | {
                "video_served": bool(ops_inbox.safe_media_path(v.get("video_path"))),
                "thumbnail_served": bool(ops_inbox.safe_media_path(v.get("thumbnail_path")))}
            for p, v in it["packages"].items()}, "feed": feed.inbox()})
    return 0


if __name__ == "__main__":
    sys.exit(main())
