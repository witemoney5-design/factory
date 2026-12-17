"""Scene-level rendering of a LotusEpisode: derive scenes, render them in parallel within a CPU budget
(video only), reuse cached scenes, concatenate losslessly and mux the full audio track once.

    python3 -m pipelines.render render comedy-01-ghost-cafe --out /tmp/x.mp4
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pipelines import common

from . import cache, db as rdb, ffm, profiles as prof, remotion, scenes as sc
from .util import REMOTION_PROJECT, ffprobe, stream


def episode_render_json(episode: str, project: Path = REMOTION_PROJECT) -> dict:
    return sc.load(Path(project) / "public" / "lotus" / episode / "render.json")


def plan(episode: str, *, render: dict | None = None, profile: dict | None = None, granularity: str = "shot",
         min_frames: int = 15, project: Path = REMOTION_PROJECT) -> dict:
    """Scenes with cache keys and hit/miss state, without rendering anything."""
    d = render or episode_render_json(episode, project)
    profile = profile or prof.get()
    comp = cache.composition_hash(project)
    pub = Path(project) / "public"
    items = []
    for s in sc.derive(d, granularity, min_frames):
        key = cache.scene_key(d, s, profile, comp, pub)
        items.append({**s, "frames": s["end"] - s["start"] + 1, "key": key, "cached": cache.segment_path(key).exists()})
    return {"episode": episode, "profile": profile["name"], "composition_hash": comp, "frames": sc.total_frames(d), "scenes": items}


def _workers(cpu_budget: int, per_proc: int, n: int) -> int:
    return max(1, min(n, cpu_budget // max(1, per_proc)))


def render_episode(episode: str, out, *, render: dict | None = None, profile: dict | str | None = None,
                   granularity: str = "shot", min_frames: int = 15, cpu_budget: int | None = None,
                   scene_concurrency: int | None = None, use_cache: bool = True, project: Path = REMOTION_PROJECT,
                   progress=None, workdir=None) -> dict:
    """Render an episode scene by scene. Returns a run report (scenes, hits, misses, timings, output)."""
    if common.stopped():
        raise RuntimeError("emergency stop is set (FACTORY_HOME/control/STOP)")
    started, t0 = common.now(), time.monotonic()
    profile = prof.get(profile) if not isinstance(profile, dict) else profile
    d = render or episode_render_json(episode, project)
    cpu_budget = cpu_budget or os.cpu_count() or 2
    per = scene_concurrency or 2
    p = plan(episode, render=d, profile=profile, granularity=granularity, min_frames=min_frames, project=project)
    todo = [s for s in p["scenes"] if not (use_cache and cache.get(s["key"]))]
    hits = len(p["scenes"]) - len(todo)
    work = Path(workdir or tempfile.mkdtemp(prefix="rnd-", dir=common.path("tmp", "x").parent))
    work.mkdir(parents=True, exist_ok=True)
    timings = {}
    try:
        if todo:
            tb = time.monotonic()
            bundle_dir = remotion.bundle(episode, d, p["composition_hash"], project)
            timings["bundle_s"] = round(time.monotonic() - tb, 2)
            done, lock = [0], threading.Lock()

            def one(s):
                seg = work / f"scene-{s['index']:03d}.mp4"
                r = remotion.render(bundle_dir, episode, seg, profile, frames=(s["start"], s["end"]), concurrency=per, project=project)
                got = int(stream(ffprobe(seg), "video").get("nb_read_packets") or 0)
                if got != s["frames"]:
                    raise RuntimeError(f"scene {s['index']}: expected {s['frames']} frames, got {got}")
                cache.put(s["key"], seg, episode=episode, scene=s, profile=profile["name"])
                with lock:
                    done[0] += 1
                    if progress:
                        progress(done[0] / len(todo))
                return s["index"], r["seconds"]

            tr = time.monotonic()
            n_workers = _workers(cpu_budget, per, len(todo))
            with ThreadPoolExecutor(n_workers) as ex:  # longest scenes first
                timings["scene_s"] = dict(ex.map(one, sorted(todo, key=lambda s: -s["frames"])))
            timings["render_s"] = round(time.monotonic() - tr, 2)
            timings["workers"] = n_workers
        tc = time.monotonic()
        segs = [cache.segment_path(s["key"]) for s in p["scenes"]]
        video = ffm.concat(segs, work / "video.mp4", workdir=work)
        audio = Path(project) / "public" / d["audio"]
        out = Path(out)
        out.parent.mkdir(parents=True, exist_ok=True)
        ffm.mux_audio(video, audio, out, audio_bitrate=profile.get("audio_bitrate", "320k"))
        timings["concat_mux_s"] = round(time.monotonic() - tc, 2)
        frames = int(stream(ffprobe(out), "video").get("nb_read_packets") or 0)
        ok = frames == p["frames"]
        report = {"episode": episode, "profile": profile["name"], "mode": f"scenes:{granularity}", "output": str(out),
                  "frames": frames, "expected_frames": p["frames"], "ok": ok, "scenes": len(p["scenes"]),
                  "cache_hits": hits, "cache_misses": len(todo), "rendered": sorted(s["index"] for s in todo),
                  "cpu_budget": cpu_budget, "scene_concurrency": per, "wall_s": round(time.monotonic() - t0, 2), **timings}
        rdb.record_run(episode=episode, profile=profile["name"], mode=report["mode"], started=started, wall_s=report["wall_s"],
                       scenes=len(p["scenes"]), cache_hits=hits, cache_misses=len(todo), output=str(out), ok=ok, detail=report)
        common.log("render", "episode_rendered", **{k: v for k, v in report.items() if k != "scene_s"})
        return report
    finally:
        if workdir is None:
            shutil.rmtree(work, ignore_errors=True)


def render_full(episode: str, out, *, render: dict | None = None, profile: dict | str | None = None, concurrency: int = 2,
                project: Path = REMOTION_PROJECT) -> dict:
    """Single full render with audio, the way the queue renders today (baseline and reference)."""
    started, t0 = common.now(), time.monotonic()
    profile = prof.get(profile) if not isinstance(profile, dict) else profile
    d = render or episode_render_json(episode, project)
    bundle_dir = remotion.bundle(episode, d, cache.composition_hash(project), project)
    r = remotion.render(bundle_dir, episode, Path(out), profile, concurrency=concurrency, muted=False, project=project)
    frames = int(stream(ffprobe(out), "video").get("nb_read_packets") or 0)
    report = {"episode": episode, "profile": profile["name"], "mode": f"full:c{concurrency}", "output": str(out),
              "frames": frames, "expected_frames": sc.total_frames(d), "ok": frames == sc.total_frames(d),
              "render_s": r["seconds"], "wall_s": round(time.monotonic() - t0, 2)}
    rdb.record_run(episode=episode, profile=profile["name"], mode=report["mode"], started=started, wall_s=report["wall_s"],
                   scenes=1, output=str(out), ok=report["ok"], detail=report)
    return report


def verify(reference, test, *, min_ssim_mean: float = 0.98, min_ssim_frame: float = 0.95) -> dict:
    """Frame-accurate check of a scene-assembled render against a single full render."""
    c = ffm.compare(reference, test)
    fails = []
    if c["frames_ref"] != c["frames_test"]:
        fails.append(f"frame count {c['frames_test']} != reference {c['frames_ref']}")
    if abs(c["duration_ref"] - c["duration_test"]) > 1 / 30:
        fails.append(f"duration {c['duration_test']:.3f}s != reference {c['duration_ref']:.3f}s")
    if c["ssim_mean"] is None or c["ssim_mean"] < min_ssim_mean:
        fails.append(f"mean SSIM {c['ssim_mean']} < {min_ssim_mean}")
    if c["ssim_min"] is None or c["ssim_min"] < min_ssim_frame:
        fails.append(f"worst frame SSIM {c['ssim_min']} at frame {c['ssim_min_frame']} < {min_ssim_frame}")
    return {"ok": not fails, "failures": fails, **{k: v for k, v in c.items() if k != "ssim_series"}}
