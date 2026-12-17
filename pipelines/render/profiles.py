"""Quality profiles: one JSON (profiles.json), selected by common.settings()['quality_profile']."""
from __future__ import annotations

import json
from pathlib import Path

from pipelines import common

PROFILES_FILE = Path(__file__).with_name("profiles.json")


def load() -> dict:
    return json.loads(PROFILES_FILE.read_text())


def get(name: str | None = None) -> dict:
    """Return the profile dict (with 'name' added). name=None uses the owner's setting, then the file default."""
    data = load()
    name = name or common.settings().get("quality_profile") or data["default"]
    if name not in data["profiles"]:
        common.log("render", "unknown_quality_profile", level="warning", profile=name)
        name = data["default"]
    return {"name": name, **data["profiles"][name]}


def output_size(profile: dict, width: int = 1080, height: int = 1920) -> tuple[int, int]:
    s = float(profile.get("scale", 1))
    return int(round(width * s)), int(round(height * s))


def remotion_args(profile: dict, concurrency: int | None = None) -> list[str]:
    """Remotion CLI flags for a profile (video encoding only; audio is muxed separately)."""
    p = profile
    args = [
        f"--codec={p.get('codec', 'h264')}",
        f"--crf={p['crf']}",
        f"--x264-preset={p['x264_preset']}",
        f"--image-format={p.get('image_format', 'jpeg')}",
        f"--pixel-format={p.get('pixel_format', 'yuv420p')}",
        f"--scale={p.get('scale', 1)}",
        f"--concurrency={concurrency or p.get('concurrency', 2)}",
    ]
    if p.get("image_format", "jpeg") == "jpeg":
        args.append(f"--jpeg-quality={p.get('jpeg_quality', 80)}")
    return args
