"""Remotion CLI wrapper: scratch public dir, cached bundle, frame-range renders.

Nothing in the Remotion project is modified: each run gets a scratch public dir made of symlinks to the project's
public assets plus its own copy of render.json, and is bundled into FACTORY_HOME/cache/render/bundles/.
"""
from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path

from pipelines import common

from . import profiles as prof
from .util import REMOTION_PROJECT, run, sha

COMPOSITION = "LotusEpisode"
NPX = os.environ.get("FACTORY_NPX", "npx")


def prepare_public(episode: str, render: dict | None, dest: Path, project: Path = REMOTION_PROJECT) -> Path:
    """Scratch public dir: symlinks to every project asset, with lotus/<episode>/render.json replaced by `render`."""
    src = Path(project) / "public"
    dest = Path(dest)
    if dest.exists():
        shutil.rmtree(dest)
    ep_dir = dest / "lotus" / episode
    ep_dir.mkdir(parents=True)
    for e in src.iterdir():
        if e.name != "lotus":
            os.symlink(e.resolve(), dest / e.name)
    for e in (src / "lotus").iterdir():
        if e.name != episode:
            os.symlink(e.resolve(), dest / "lotus" / e.name)
    real = src / "lotus" / episode
    for e in real.iterdir():
        if e.name != "render.json":
            os.symlink(e.resolve(), ep_dir / e.name)
    data = render if render is not None else json.loads((real / "render.json").read_text())
    (ep_dir / "render.json").write_text(json.dumps(data, indent=1))
    return dest


def bundle(episode: str, render: dict | None, comp_hash: str, project: Path = REMOTION_PROJECT, keep: int = 4) -> Path:
    """Bundle once per (composition source, render.json). Returns the bundle directory."""
    real = Path(project) / "public" / "lotus" / episode / "render.json"
    data = render if render is not None else json.loads(real.read_text())
    key = sha({"comp": comp_hash, "episode": episode, "render": data})[:24]
    root = common.path("cache", "render", "bundles", "x").parent
    out = root / key
    if (out / "index.html").exists():
        os.utime(out)
        return out
    pub = prepare_public(episode, data, root / f"{key}.public")
    tmp = root / f"{key}.tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    t0 = time.monotonic()
    run([NPX, "remotion", "bundle", "--out-dir", str(tmp), "--public-dir", str(pub), "--log=error"], cwd=project, timeout=900)
    tmp.rename(out)
    shutil.rmtree(pub, ignore_errors=True)
    common.log("render", "bundle", episode=episode, key=key, seconds=round(time.monotonic() - t0, 1))
    # keep only the most recent bundles
    olds = sorted((p for p in root.iterdir() if p.is_dir() and "." not in p.name), key=lambda p: p.stat().st_mtime, reverse=True)
    for p in olds[keep:]:
        shutil.rmtree(p, ignore_errors=True)
    return out


def render_cmd(bundle_dir: Path, episode: str, out: Path, profile: dict, *, frames: tuple[int, int] | None = None,
               concurrency: int | None = None, muted: bool = True, project: Path = REMOTION_PROJECT) -> list[str]:
    cmd = [NPX, "remotion", "render", str(bundle_dir), COMPOSITION, str(out), f"--props={json.dumps({'id': episode})}",
           *prof.remotion_args(profile, concurrency), "--log=error", "--overwrite"]
    if frames is not None:
        cmd.append(f"--frames={frames[0]}-{frames[1]}")
    if muted:
        cmd.append("--muted")
    else:
        cmd += [f"--audio-codec={profile.get('audio_codec', 'aac')}", f"--audio-bitrate={profile.get('audio_bitrate', '320k')}"]
    return cmd


def render(bundle_dir: Path, episode: str, out: Path, profile: dict, *, frames=None, concurrency=None, muted=True,
           project: Path = REMOTION_PROJECT, timeout: int = 3600) -> dict:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = render_cmd(bundle_dir, episode, out, profile, frames=frames, concurrency=concurrency, muted=muted)
    t0 = time.monotonic()
    run(cmd, cwd=project, timeout=timeout)
    return {"file": str(out), "seconds": round(time.monotonic() - t0, 2), "frames": frames}
