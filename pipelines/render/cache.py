"""Scene cache: re-render only scenes whose inputs changed.

key = sha256(scene render.json slice + sha256 of every referenced asset + composition source hash + profile).
Rendered segments live in HOME/cache/render/segments/<key>.mp4; bookkeeping in table rnd_scene_cache.
"""
from __future__ import annotations

import shutil
from pathlib import Path

from pipelines import common

from . import db as rdb
from . import scenes as sc
from .util import REMOTION_PROJECT, file_hash, sha, tree_hash

# Files of the Remotion project that can change what a frame looks like.
SOURCE_PATHS = ["src", "public/fonts", "remotion.config.ts", "package-lock.json"]

KEY_VERSION = 1


def composition_hash(project: Path = REMOTION_PROJECT) -> str:
    return tree_hash([Path(project) / p for p in SOURCE_PATHS])


def scene_key(d: dict, scene: dict, profile: dict, comp_hash: str, public_dir: Path) -> str:
    sl = sc.scene_slice(d, scene)
    assets = {}
    for a in sc.scene_assets(d, sl):
        p = Path(public_dir) / a
        assets[a] = file_hash(p) if p.exists() else "missing"
    prof = {k: v for k, v in profile.items() if k not in ("description", "concurrency")}
    return sha({"v": KEY_VERSION, "slice": sl, "assets": assets, "composition": comp_hash, "profile": prof})


def segment_path(key: str) -> Path:
    return common.path("cache", "render", "segments", f"{key}.mp4")


def get(key: str) -> Path | None:
    p = segment_path(key)
    con = rdb.connect()
    if p.exists() and p.stat().st_size > 0:
        con.execute("UPDATE rnd_scene_cache SET hits = hits + 1, last_used = ? WHERE key = ?", (common.now(), key))
        return p
    con.execute("DELETE FROM rnd_scene_cache WHERE key = ?", (key,))
    return None


def put(key: str, file: Path, *, episode: str, scene: dict, profile: str) -> Path:
    dst = segment_path(key)
    tmp = dst.with_suffix(".tmp")
    shutil.copyfile(file, tmp)
    tmp.replace(dst)
    con = rdb.connect()
    con.execute(
        "INSERT OR REPLACE INTO rnd_scene_cache(key, episode, scene_index, frame_start, frame_end, profile, file, bytes, created, last_used, hits)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,0)",
        (key, episode, scene["index"], scene["start"], scene["end"], profile, str(dst), dst.stat().st_size, common.now(), common.now()),
    )
    return dst


def stats() -> dict:
    con = rdb.connect()
    r = con.execute("SELECT COUNT(*) n, COALESCE(SUM(bytes),0) b, COALESCE(SUM(hits),0) h FROM rnd_scene_cache").fetchone()
    runs = con.execute("SELECT COALESCE(SUM(cache_hits),0) h, COALESCE(SUM(cache_misses),0) m FROM rnd_runs").fetchone()
    return {"entries": r["n"], "bytes": r["b"], "entry_hits": r["h"], "run_hits": runs["h"], "run_misses": runs["m"]}


def prune(max_bytes: int = 5 << 30) -> int:
    """Drop least recently used segments above max_bytes. Returns the number removed."""
    con = rdb.connect()
    rows = con.execute("SELECT key, file, bytes FROM rnd_scene_cache ORDER BY last_used DESC").fetchall()
    total, removed = 0, 0
    for r in rows:
        total += r["bytes"]
        if total > max_bytes:
            Path(r["file"]).unlink(missing_ok=True)
            con.execute("DELETE FROM rnd_scene_cache WHERE key = ?", (r["key"],))
            removed += 1
    return removed
