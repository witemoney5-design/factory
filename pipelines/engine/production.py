"""Production template: one story id -> the full task DAG.

    compile ─┬─ plates-1..k (heavy) ───────────────────────┐
             └─ poses-1..m (heavy) ── expr-<body> (heavy) ─┴─ build ── render ── probe

The plate, pose and expression fan-out is known before compile runs: the template compiles the story once into a
temporary directory (compile.py is pure Python and takes milliseconds) and splits the jobs into chunks of `chunk`
shots, so each heavy task holds the flock for a bounded time (about 20 minutes at ~155 s per candidate image,
Measured from gen.py's gen_s in /home/user/studio/out-all11.log and out-all9.log: 68 images, mean 154.6 s).
Heavy tasks of all productions share one heavy slot; compile, build, render and probe of other productions run
beside them, so independent stages of different productions overlap.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from pipelines import common
from pipelines.engine import core
from pipelines.engine.cache import canonical
from pipelines.engine.handlers import STORYTELLER, _story_path

DEFAULT_PROJECT = "/home/user/my-video"


def _dry_compile(story: str) -> dict:
    with tempfile.TemporaryDirectory(prefix="eng-dry-") as tmp:
        p = subprocess.run([sys.executable, str(STORYTELLER / "compile.py"), str(_story_path(story)), "--out", tmp],
                           cwd=STORYTELLER, capture_output=True, text=True, timeout=60)
        d = next(Path(tmp).iterdir(), None)
        if d is None:
            raise RuntimeError(f"dry compile of {story} wrote nothing: {p.stdout[-500:]} {p.stderr[-500:]}")
        return {"id": d.name, "plates": [s["id"] for s in json.loads((d / "job-plates.json").read_text())["shots"]],
                "poses": [s["id"] for s in json.loads((d / "job-poses.json").read_text())["shots"]],
                "expressions": json.loads((d / "job-expressions.json").read_text()), "lint": json.loads((d / "lint.json").read_text())}


def _chunks(xs: list, n: int) -> list[list]:
    return [xs[i:i + n] for i in range(0, len(xs), n)]


def production_tasks(story: str, *, project: str | None = None, assets_root: str | None = None, render_root: str | None = None,
                     chunk: int = 2, priority: int = 0, render_frames: str | None = None, render_concurrency: int = 2,
                     build_out: str | None = None) -> tuple[str, list[dict]]:
    """Return (story_id, tasks) for one production. Defaults keep generated assets and renders under FACTORY_HOME;
    `project` is the Remotion project that lotus-build writes public/lotus/<id>/ into."""
    dry = _dry_compile(story)
    sid = dry["id"]
    project = project or common.settings().get("remotion_project") or DEFAULT_PROJECT
    assets = Path(assets_root or common.HOME / "assets") / sid
    render = Path(render_root or common.HOME / "renders") / f"{sid}.mp4"
    build_root = build_out or str(STORYTELLER / "build")  # lotus-build.mjs reads episode.json from here
    job_dir = Path(build_root) / sid
    T = []
    add = lambda **t: T.append({"priority": priority, "production_id": sid, **t}) or t["name"]  # noqa: E731

    add(name="compile", kind="story.compile", params={"story": story, "out": build_root}, deps=[])
    images = []
    for i, ids in enumerate(_chunks(dry["plates"], chunk), 1):
        images.append(add(name=f"plates-{i}", kind="image.generate", deps=["compile"], scene=",".join(ids),
                          params={"job": str(job_dir / "job-plates.json"), "out": str(assets / "plates"), "shots": ids}))
    pose_task = {}
    for i, ids in enumerate(_chunks(dry["poses"], chunk), 1):
        n = add(name=f"poses-{i}", kind="image.generate", deps=["compile"], scene=",".join(ids),
                params={"job": str(job_dir / "job-poses.json"), "out": str(assets / "poses"), "shots": ids})
        images.append(n)
        pose_task.update({b: n for b in ids})
    for body, exprs in sorted(dry["expressions"].items()):
        if exprs and body in pose_task:
            images.append(add(name=f"expr-{body}", kind="image.expressions", deps=[pose_task[body]], scene=body,
                              params={"pose": str(assets / "poses" / f"{body}.png"), "out": str(assets / "expr"),
                                      "expressions": exprs, "frame": body.split("--")[-1]}))
    add(name="build", kind="episode.build", deps=images, params={"story": sid, "assets": str(assets), "project": str(project)})
    rp = {"story": sid, "project": str(project), "out": str(render), "concurrency": render_concurrency}
    if render_frames:
        rp["frames"] = render_frames
    add(name="render", kind="episode.render", deps=["build"], params=rp, cpu=render_concurrency)
    add(name="probe", kind="media.probe", deps=["render"], params={"file": str(render)})
    return sid, T


def submit_production(story: str, **opts) -> dict:
    """Submit one production. Idempotent: the same story with the same options is queued once."""
    sid, tasks = production_tasks(story, **opts)
    key = f"production:{sid}:" + canonical({k: v for k, v in sorted(opts.items())})
    return core.submit(tasks, key=key, production_id=sid, meta={"template": "production", "story": story, "opts": opts})
