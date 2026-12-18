"""python3 -m pipelines.render <command>

  plan EPISODE [--profile P] [--granularity shot|beat]   scenes, cache keys, cache state (renders nothing)
  render EPISODE OUT [--profile P] [--cpu N] [--scene-concurrency N] [--granularity shot|beat] [--no-cache]
  full EPISODE OUT [--profile P] [--concurrency N]        single Remotion render (baseline/reference)
  verify REFERENCE TEST                                   frame count, duration, SSIM/PSNR
  inspect FILE...                                         technical media inspection   (= python3 -m pipelines.render.inspect)
  qc FILE [...]                                           strict visual QC             (= python3 -m pipelines.render.visual_qc)
  master SRC DST [--lufs -14 --tp -1]                     loudness mastering           (= python3 -m pipelines.render.master)
  status                                                  dashboard status JSON
"""
from __future__ import annotations

import argparse
import json
import sys


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd, rest = argv[0], argv[1:]
    if cmd == "inspect":
        from .inspect import main as m
        return m(rest)
    if cmd == "qc":
        from .visual_qc import main as m
        return m(rest)
    if cmd == "master":
        from .master import main as m
        return m(rest)
    if cmd == "status":
        from .status import status
        print(json.dumps(status(), indent=1, default=str))
        return 0
    from . import pipeline
    ap = argparse.ArgumentParser(prog=f"pipelines.render {cmd}")
    if cmd == "verify":
        ap.add_argument("reference")
        ap.add_argument("test")
        a = ap.parse_args(rest)
        r = pipeline.verify(a.reference, a.test)
        print(json.dumps(r, indent=1))
        return 0 if r["ok"] else 1
    ap.add_argument("episode")
    if cmd != "plan":
        ap.add_argument("out")
    ap.add_argument("--profile")
    ap.add_argument("--granularity", default="shot", choices=["shot", "beat"])
    ap.add_argument("--cpu", type=int)
    ap.add_argument("--scene-concurrency", type=int)
    ap.add_argument("--concurrency", type=int, default=2)
    ap.add_argument("--no-cache", action="store_true")
    a = ap.parse_args(rest)
    from . import profiles as prof
    if cmd == "plan":
        r = pipeline.plan(a.episode, profile=prof.get(a.profile), granularity=a.granularity)
    elif cmd == "render":
        r = pipeline.render_episode(a.episode, a.out, profile=a.profile, granularity=a.granularity, cpu_budget=a.cpu,
                                    scene_concurrency=a.scene_concurrency, use_cache=not a.no_cache)
    elif cmd == "full":
        r = pipeline.render_full(a.episode, a.out, profile=a.profile, concurrency=a.concurrency)
    else:
        print(__doc__)
        return 2
    print(json.dumps(r, indent=1, default=str))
    return 0 if r.get("ok", True) else 1


if __name__ == "__main__":
    sys.exit(main())
