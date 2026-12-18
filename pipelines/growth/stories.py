"""Story specs for packaging: the storyteller's story JSON, or a minimal production spec for anything else.

A spec needs `id`, `genre` and `title`; packaging also uses `logline`, `hook` (or the beat whose act is "hook"),
`series` {title, episode}, `next_episodes`, `sources` / `facts_checked`, and optional hints:
`thumbnail_text` (the short cover text) and `character_always_on_screen` (true for a narrator-to-camera piece).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from pipelines import common

STORIES = common.ROOT / "prototypes" / "storyteller" / "stories"
DEFAULT_REMOTION = "/home/user/my-video"


def load(story: str | Path | dict) -> dict:
    if isinstance(story, dict):
        spec = dict(story)
    else:
        p = Path(story)
        if not p.exists():
            p = STORIES / f"{story}.json"
        if not p.exists():
            raise FileNotFoundError(f"story {story!r} not found (path or id under {STORIES})")
        spec = json.loads(p.read_text())
        spec.setdefault("_path", str(p))
    for k in ("id", "genre", "title"):
        if not spec.get(k):
            raise ValueError(f"story spec needs {k!r}")
    spec.setdefault("logline", "")
    spec.setdefault("hook", hook_line(spec))
    return spec


def hook_line(spec: dict) -> str:
    for b in spec.get("beats") or []:
        if b.get("act") == "hook" and b.get("line"):
            return b["line"]
    return spec.get("hook") or ""


ABBREV = ("Mr.", "Mrs.", "Ms.", "Dr.", "St.", "Mt.", "Jr.", "Sr.", "vs.", "e.g.", "i.e.")


def first_sentence(text: str) -> str:
    text = (text or "").strip()
    for m in re.finditer(r"[.!?](\s|$)", text):
        head = text[:m.start() + 1]
        if not head.endswith(ABBREV):
            return head.strip()
    return text


def series_label(spec: dict) -> str | None:
    s = spec.get("series") or {}
    if s.get("title") and s.get("episode"):
        return f"{s['title']}, Episode {s['episode']}"
    return None


def next_episode(spec: dict) -> tuple[int, str] | None:
    """(number, title) of the next episode from next_episodes entries like 'Ep 3, What the Eye Sees: ...'."""
    for e in spec.get("next_episodes") or []:
        m = re.match(r"\s*Ep(?:isode)?\.?\s*(\d+)\s*,\s*([^:]+):", e)
        if m:
            return int(m.group(1)), m.group(2).strip()
    return None


def timeline(spec: dict) -> dict | None:
    """The Remotion render timeline (render.json) for this story, if one exists: shot times and Lotus presence."""
    root = Path(common.settings().get("remotion_project") or DEFAULT_REMOTION)
    for p in (common.HOME / "renders" / spec["id"] / "render.json", root / "public" / "lotus" / spec["id"] / "render.json"):
        try:
            if p.exists():
                d = json.loads(p.read_text())
                d["_path"] = str(p)
                return d
        except (OSError, ValueError):
            continue
    return None
