"""Production task kinds. Each wraps existing, working code as a subprocess; heavy ones hold the heavy flock.

  story.compile      prototypes/storyteller/compile.py        (plain Python, milliseconds)
  image.generate     /home/user/studio/gen.py job              (diffusion: heavy)
  image.expressions  /home/user/studio/expressions.py          (diffusion inpainting: heavy)
  episode.build      node scripts/lotus-build.mjs              (Kokoro TTS + ffmpeg, in a Remotion project)
  episode.render     npx remotion render LotusEpisode          (headless Chrome + ffmpeg)
  media.probe        ffprobe                                   (inspection of a rendered file)
"""
from __future__ import annotations

import fcntl
import json
import os
import subprocess
import sys
from pathlib import Path

from pipelines import common
from pipelines.engine import handler

STORYTELLER = common.ROOT / "prototypes" / "storyteller"
STUDIO = Path(os.environ.get("FACTORY_STUDIO", "/home/user/studio"))
VENV_PY = Path(os.environ.get("FACTORY_STUDIO_PYTHON", str(STUDIO / ".venv" / "bin" / "python")))


def _story_path(story: str) -> Path:
    p = Path(story)
    if p.suffix == ".json" and p.exists():
        return p.resolve()
    p = STORYTELLER / "stories" / f"{story}.json"
    if not p.exists():
        raise FileNotFoundError(f"story {story!r} not found ({p})")
    return p


# ---------------------------------------------------------------- story.compile
def _compile_inputs(params: dict) -> list:
    files = [_story_path(params["story"]), STORYTELLER / "compile.py", STORYTELLER / "canon" / "lotus.json",
             STORYTELLER / "lore" / "universe.json", STORYTELLER / "structures.json"]
    return files + sorted((STORYTELLER / "genres").glob("*.json"))


@handler("story.compile", pool="story", cpu=1, ram_gb=0.3, timeout_s=120, retries=1, backoff_s=2, cache=True, inputs=_compile_inputs)
def story_compile(params: dict, ctx) -> dict:
    """params: story (id or path), out (default prototypes/storyteller/build), allow_lint_errors (default False)."""
    story = _story_path(params["story"])
    out_root = Path(params.get("out") or STORYTELLER / "build")
    ctx.run([sys.executable, STORYTELLER / "compile.py", story, "--out", out_root], cwd=STORYTELLER, name="compile", ok_codes=(0, 1))
    sid = json.loads(story.read_text())["id"]
    d = (out_root / sid).resolve()
    lint = json.loads((d / "lint.json").read_text())
    if lint["errors"] and not params.get("allow_lint_errors"):
        raise ValueError(f"{sid}: {len(lint['errors'])} lint errors: {lint['errors'][:3]}")
    return {"story_id": sid, "dir": str(d), "episode": str(d / "episode.json"), "job_plates": str(d / "job-plates.json"),
            "job_poses": str(d / "job-poses.json"), "job_expressions": str(d / "job-expressions.json"),
            "lint": str(d / "lint.json"), "errors": len(lint["errors"]), "warnings": len(lint["warnings"]),
            "est_duration_s": lint["est_duration_s"], "plates": lint["plates"], "poses": lint["poses"], "shots": lint["shots"]}


# ---------------------------------------------------------------- image.generate (heavy)
def _merge_manifest(out: Path, before: dict | None) -> dict:
    """gen.py rewrites manifest.json with only the shots of its own job. Chunked jobs share one output dir, so keep
    the earlier shots that this run did not touch."""
    m = json.loads((out / "manifest.json").read_text())
    if before:
        new_ids = {s["id"] for s in m["shots"]}
        m["shots"] = [s for s in before.get("shots", []) if s["id"] not in new_ids] + m["shots"]
        tmp = out / "manifest.json.tmp"
        tmp.write_text(json.dumps(m, indent=1))
        tmp.replace(out / "manifest.json")
    return m


@handler("image.generate", pool="heavy", cpu=4, ram_gb=10, heavy=True, timeout_s=2700, retries=1, backoff_s=60)
def image_generate(params: dict, ctx) -> dict:
    """params: job (gen.py job file), out (dir), shots (optional list of shot ids: run only those)."""
    job = json.loads(Path(params["job"]).read_text())
    if params.get("shots"):
        want = list(params["shots"])
        have = {s["id"]: s for s in job["shots"]}
        missing = [s for s in want if s not in have]
        if missing:
            raise KeyError(f"shots {missing} not in {params['job']} (story changed since the graph was submitted? resubmit)")
        job["shots"] = [have[s] for s in want]
    jobfile = ctx.workdir / "job.json"
    jobfile.write_text(json.dumps(job, indent=1))
    out = Path(params["out"])
    out.mkdir(parents=True, exist_ok=True)
    with open(out / ".manifest.lock", "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        mp = out / "manifest.json"
        before = json.loads(mp.read_text()) if mp.exists() else None
        ctx.run([VENV_PY, "gen.py", jobfile, out], cwd=STUDIO, name="gen")
        m = _merge_manifest(out, before)
    ids = {s["id"] for s in job["shots"]}
    shots = [s for s in m["shots"] if s["id"] in ids]
    return {"out": str(out), "manifest": str(out / "manifest.json"),
            "images": {s["id"]: str(out / f"{s['id']}.png") for s in shots},
            "rejected": [s["id"] for s in shots if s["best"].get("rejected")]}


# ---------------------------------------------------------------- image.expressions (heavy)
@handler("image.expressions", pool="heavy", cpu=4, ram_gb=10, heavy=True, timeout_s=2700, retries=1, backoff_s=60)
def image_expressions(params: dict, ctx) -> dict:
    """params: pose (approved pose png), out (dir), expressions (list or comma string), frame (default from the pose id),
    canon (default storyteller canon). Expressions that already exist are skipped (resume)."""
    pose = Path(params["pose"])
    out = Path(params["out"])
    names = params["expressions"]
    names = names.split(",") if isinstance(names, str) else list(names)
    frame = params.get("frame") or pose.stem.split("--")[-1]
    canon = params.get("canon") or str(STORYTELLER / "canon" / "lotus.json")
    manifest = pose.parent / "manifest.json"
    if manifest.exists():
        rec = {s["id"]: s for s in json.loads(manifest.read_text())["shots"]}.get(pose.stem)
        if rec and rec["best"].get("rejected"):
            return {"out": str(out), "files": {}, "skipped": f"pose {pose.stem} was rejected by gen.py"}
    todo = [n for n in names if n != "calm" and not (out / f"{pose.stem}--{n}.png").exists()]
    if todo:
        ctx.run([VENV_PY, "expressions.py", pose, out, canon, ",".join(todo), frame], cwd=STUDIO, name="expressions")
    files = {n: str(out / f"{pose.stem}--{n}.png") for n in names if (out / f"{pose.stem}--{n}.png").exists()}
    return {"out": str(out), "files": files, "missing": [n for n in names if n != "calm" and n not in files]}


# ---------------------------------------------------------------- episode.build
@handler("episode.build", pool="build", cpu=2, ram_gb=2, timeout_s=1800, retries=1, backoff_s=30)
def episode_build(params: dict, ctx) -> dict:
    """params: story (id), assets (dir with plates/ poses/ expr/), project (Remotion project dir).
    Kokoro TTS (82M parameters) is under the 2 GB heavy threshold, so this is not a heavy task (Assumption on its RAM)."""
    project = Path(params["project"])
    sid = params["story"]
    ctx.run(["node", "scripts/lotus-build.mjs", sid, params["assets"]], cwd=project, name="lotus-build")
    d = project / "public" / "lotus" / sid
    if not (d / "render.json").exists():
        raise FileNotFoundError(f"lotus-build did not write {d / 'render.json'}")
    return {"story_id": sid, "dir": str(d), "render_json": str(d / "render.json"), "mix": str(d / "mix.wav")}


# ---------------------------------------------------------------- episode.render
def _render_inputs(params: dict) -> list:
    p = Path(params["project"])
    return [p / "public" / "lotus" / params["story"], p / "public" / "lotus" / "sfx", p / "src"]


@handler("episode.render", pool="render", cpu=2, ram_gb=3, timeout_s=3600, retries=1, backoff_s=30, cache=True, inputs=_render_inputs)
def episode_render(params: dict, ctx) -> dict:
    """params: project, story, out (mp4 path), concurrency (default 2), frames (optional "a-b")."""
    out = Path(params["out"])
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["npx", "remotion", "render", "LotusEpisode", str(out), "--props=" + json.dumps({"id": params["story"]}),
           f"--concurrency={int(params.get('concurrency', 2))}", "--log=error"]
    if params.get("frames"):
        cmd.append(f"--frames={params['frames']}")
    ctx.run(cmd, cwd=params["project"], name="remotion-render", heartbeat_s=10)
    if not out.exists() or out.stat().st_size == 0:
        raise FileNotFoundError(f"remotion did not write {out}")
    return {"file": str(out.resolve()), "bytes": out.stat().st_size}


# ---------------------------------------------------------------- media.probe
@handler("media.probe", pool="media", cpu=0.5, ram_gb=0.2, timeout_s=120, retries=1, backoff_s=2, cache=True,
         inputs=lambda p: [p["file"]])
def media_probe(params: dict, ctx) -> dict:
    """params: file. ffprobe format and streams, plus basic checks (video and audio present, non-zero duration)."""
    f = Path(params["file"])
    if not f.exists():
        raise FileNotFoundError(f)
    p = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(f)],
                       capture_output=True, text=True, timeout=110)
    if p.returncode:
        raise RuntimeError(f"ffprobe exited {p.returncode}: {p.stderr[-1000:]}")
    info = json.loads(p.stdout)
    v = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), None)
    a = next((s for s in info.get("streams", []) if s.get("codec_type") == "audio"), None)
    dur = float(info.get("format", {}).get("duration") or 0)
    res = {"file": str(f.resolve()), "size_bytes": f.stat().st_size, "duration_s": dur, "format": info.get("format", {}).get("format_name"),
           "video": v and {"codec": v.get("codec_name"), "width": v.get("width"), "height": v.get("height"),
                           "fps": v.get("avg_frame_rate"), "frames": int(v["nb_frames"]) if v.get("nb_frames") else None},
           "audio": a and {"codec": a.get("codec_name"), "sample_rate": a.get("sample_rate"), "channels": a.get("channels")}}
    res["checks"] = {"has_video": v is not None, "has_audio": a is not None, "duration_ok": dur > 0}
    if params.get("require_audio", True) and not a:
        raise ValueError(f"{f.name}: no audio stream")
    return res

