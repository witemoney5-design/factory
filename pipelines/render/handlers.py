"""Engine task kinds for the render subsystem (thin wrappers; the logic lives in plain functions).

Kinds: render.scene, render.concat, render.episode, media.inspect, media.visual_qc, audio.master.
pipelines.engine is imported lazily: without it these stay plain callables (params: dict, ctx=None) -> dict.
"""
from __future__ import annotations

from pathlib import Path

from . import cache, db as rdb, ffm, profiles as prof, remotion


def _beat(ctx, p=None):
    if ctx is not None and hasattr(ctx, "heartbeat"):
        ctx.heartbeat(progress=p)


def render_scene(params: dict, ctx=None) -> dict:
    """Render one scene (params: episode, index, profile?, granularity?) into the scene cache unless cached."""
    from . import pipeline
    p = pipeline.plan(params["episode"], profile=prof.get(params.get("profile")), granularity=params.get("granularity", "shot"))
    s = next(x for x in p["scenes"] if x["index"] == int(params["index"]))
    if cache.get(s["key"]):
        return {"key": s["key"], "file": str(cache.segment_path(s["key"])), "cached": True}
    profile = prof.get(params.get("profile"))
    d = pipeline.episode_render_json(params["episode"])
    bundle_dir = remotion.bundle(params["episode"], d, p["composition_hash"])
    work = Path(getattr(ctx, "workdir", None) or cache.segment_path(s["key"]).parent)
    seg = work / f"scene-{s['index']:03d}.mp4"
    _beat(ctx, 0.1)
    remotion.render(bundle_dir, params["episode"], seg, profile, frames=(s["start"], s["end"]), concurrency=params.get("concurrency", 2))
    cache.put(s["key"], seg, episode=params["episode"], scene=s, profile=profile["name"])
    return {"key": s["key"], "file": str(cache.segment_path(s["key"])), "cached": False}


def render_concat(params: dict, ctx=None) -> dict:
    """Assemble cached scenes (params: episode, out, profile?, granularity?) and mux the episode audio once."""
    from . import pipeline
    p = pipeline.plan(params["episode"], profile=prof.get(params.get("profile")), granularity=params.get("granularity", "shot"))
    missing = [s["index"] for s in p["scenes"] if not s["cached"]]
    if missing:
        raise RuntimeError(f"scenes not rendered yet: {missing}")
    work = Path(getattr(ctx, "workdir", None) or Path(params["out"]).parent)
    video = ffm.concat([cache.segment_path(s["key"]) for s in p["scenes"]], work / "video.mp4", workdir=work)
    d = pipeline.episode_render_json(params["episode"])
    audio = remotion.REMOTION_PROJECT / "public" / d["audio"]
    out = ffm.mux_audio(video, audio, params["out"], audio_bitrate=prof.get(params.get("profile")).get("audio_bitrate", "320k"))
    return {"file": str(out), "scenes": len(p["scenes"])}


def render_episode(params: dict, ctx=None) -> dict:
    from . import pipeline
    return pipeline.render_episode(params["episode"], params["out"], profile=params.get("profile"),
                                   granularity=params.get("granularity", "shot"), cpu_budget=params.get("cpu_budget"),
                                   scene_concurrency=params.get("scene_concurrency"), progress=lambda x: _beat(ctx, x))


def media_inspect(params: dict, ctx=None) -> dict:
    from .inspect import inspect
    r = inspect(params["file"], targets_override=params.get("targets"),
                profile=prof.get(params["profile"]) if params.get("profile") else None)
    rdb.record_inspection(params["file"], "media", r)
    return r


def media_visual_qc(params: dict, ctx=None) -> dict:
    """params: file, mouth_track?, char_track?, face_track?, visemes?, speech_audio?, lotus_render_json?"""
    from . import visual_qc
    kw = {k: params.get(k) for k in ("mouth_track", "char_track", "face_track", "visemes", "speech", "speech_audio")}
    if params.get("lotus_render_json"):
        import json
        from . import lotus_track
        d = json.loads(Path(params["lotus_render_json"]).read_text())
        kw["mouth_track"] = kw["mouth_track"] or lotus_track.mouth_track(d)
        kw["char_track"] = kw["char_track"] or lotus_track.char_track(d)
        kw["face_track"] = kw["face_track"] or lotus_track.face_track(d)
    r = visual_qc.qc(params["file"], **kw)
    rdb.record_inspection(params["file"], "visual_qc", {k: v for k, v in r.items() if k != "checks"})
    return r


def audio_master(params: dict, ctx=None) -> dict:
    from .master import master
    return master(params["src"], params["dst"], lufs=params.get("lufs", -14.0), tp=params.get("tp", -1.0))


KINDS = {
    "render.scene": (render_scene, dict(pool="render", cpu=2, ram_gb=3, timeout_s=1800, retries=2)),
    "render.concat": (render_concat, dict(pool="render", cpu=1, ram_gb=0.5, timeout_s=600, retries=1)),
    "render.episode": (render_episode, dict(pool="render", cpu=4, ram_gb=6, timeout_s=3600, retries=1)),
    "media.inspect": (media_inspect, dict(pool="default", cpu=1, ram_gb=0.5, timeout_s=900, retries=1)),
    "media.visual_qc": (media_visual_qc, dict(pool="default", cpu=1, ram_gb=1.5, timeout_s=1800, retries=1)),
    "audio.master": (audio_master, dict(pool="default", cpu=1, ram_gb=0.5, timeout_s=600, retries=1)),
}

try:  # register with the engine when it is installed (T-052)
    from pipelines.engine import handler as _handler
except ImportError:  # pragma: no cover
    _handler = None
if _handler is not None:
    for _kind, (_fn, _opts) in KINDS.items():
        _handler(_kind, **_opts)(_fn)
