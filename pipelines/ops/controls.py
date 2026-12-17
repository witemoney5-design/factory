"""Owner controls: thin, validated wrappers around common.update_settings and the STOP file.

Every change passes the actor through to common.update_settings, which refuses OWNER_ONLY keys
(public_publishing_approved, budget_usd_monthly) unless actor == "owner". The dashboard never offers
those two keys; they are shown read-only and changed by the owner by hand (see infrastructure/README.md).
"""
from __future__ import annotations

from pipelines import common

QUALITY_PROFILES = ("draft", "standard", "cinematic")
KNOWN_POOLS = ("cpu", "render", "heavy", "io", "gpu")  # display hints; any pool name the engine reports is accepted
GENRES = ("sci-fi", "horror", "comedy", "dark fantasy", "mystery", "emotional",
          "history and myth", "philosophical", "series")  # CREATIVE-DIRECTION.md genre modules


def _clean_int(v, lo, hi, name):
    try:
        n = int(v)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a whole number")
    if not lo <= n <= hi:
        raise ValueError(f"{name} must be between {lo} and {hi}")
    return n


def validate(changes: dict) -> dict:
    """Return a cleaned copy of changes; raise ValueError on bad values."""
    out = {}
    for k, v in changes.items():
        if k == "publishing_paused":
            out[k] = bool(v)
        elif k == "quality_profile":
            if v not in QUALITY_PROFILES:
                raise ValueError(f"quality_profile must be one of {QUALITY_PROFILES}")
            out[k] = v
        elif k == "pool_overrides":
            if not isinstance(v, dict):
                raise ValueError("pool_overrides must be a mapping pool -> concurrency")
            out[k] = {str(p): _clean_int(n, 0, 16, f"concurrency of {p}") for p, n in v.items()}
        elif k == "priorities":
            if not isinstance(v, dict):
                raise ValueError("priorities must be a mapping item -> priority")
            out[k] = {str(p): _clean_int(n, -100, 100, f"priority of {p}") for p, n in v.items() if str(p).strip()}
        elif k == "preferred_genres":
            if not isinstance(v, list) or not all(isinstance(g, str) for g in v):
                raise ValueError("preferred_genres must be a list of genre names")
            out[k] = [g.strip() for g in v if g.strip()][:20]
        elif k == "cadence_videos_per_day":  # planned publishing cadence (owner publishes manually)
            try:
                c = float(v)
            except (TypeError, ValueError):
                raise ValueError("cadence must be a number of videos per day, e.g. 1 or 0.5")
            if not 0 < c <= 20:
                raise ValueError("cadence must be between 0 and 20 videos per day")
            out[k] = c
        elif k in common.OWNER_ONLY:
            out[k] = v  # common.update_settings enforces the actor
        elif k == "timezone":
            from zoneinfo import ZoneInfo
            try:
                ZoneInfo(str(v))
            except Exception:
                raise ValueError(f"unknown time zone {v!r}")
            out[k] = str(v)
        else:
            raise ValueError(f"unknown control {k!r}")
    return out


def apply(changes: dict, *, actor: str) -> dict:
    """Validate then write through common.update_settings (PermissionError for non-owner OWNER_ONLY keys)."""
    clean = validate(changes)
    s = common.update_settings(clean, actor=actor)
    common.log("ops", "controls_applied", actor=actor, keys=sorted(clean))
    return s


def emergency_stop(*, actor: str, reason: str = "") -> None:
    p = common.path("control", "STOP")
    p.write_text(f"{common.now()} {actor}: {reason}\n")
    common.log("ops", "emergency_stop", level="warning", actor=actor, reason=reason)


def resume(*, actor: str) -> None:
    """Only the owner lifts an emergency stop."""
    if actor != "owner":
        common.log("ops", "resume_refused", level="warning", actor=actor)
        raise PermissionError("only the owner may lift the emergency stop")
    p = common.path("control", "STOP")
    if p.exists():
        p.unlink()
    common.log("ops", "emergency_resume", actor=actor)


def stop_reason() -> str:
    p = common.path("control", "STOP")
    try:
        return p.read_text().strip() if p.exists() else ""
    except OSError:
        return "STOP file present (unreadable)"
