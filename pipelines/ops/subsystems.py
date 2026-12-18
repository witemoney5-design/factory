"""Lazy, failure-proof access to every subsystem's status() (CONTRACT.md "Status interface").

A subsystem that is missing, raises, returns a non-dict or takes longer than TIMEOUT_S is reported
as unavailable with the reason; the dashboard never breaks because another package is absent.
"""
from __future__ import annotations

import importlib, threading, time

from pipelines import common

# name -> candidate modules exposing status(); first importable wins
SUBSYSTEMS = {
    "engine": ("pipelines.engine.status",),
    "render": ("pipelines.render.status",),
    "growth": ("pipelines.growth.status",),
    "business": ("pipelines.business.status",),
    "registry": ("pipelines.registry.status", "skills.status", "pipelines.skills.status"),
    "ops": ("pipelines.ops.status",),
    "research": ("pipelines.research.status",),
}
LABELS = {"engine": "Engine: queue and workers", "render": "Render", "growth": "Distribution: reserve and releases",
          "business": "Business objectives", "registry": "Skill and experiment registry", "ops": "Operations", "research": "True-story research"}
TIMEOUT_S = 3.0
_overrides: dict = {}  # tests inject fake modules here: name -> callable


def unavailable(reason: str) -> dict:
    return {"available": False, "reason": reason}


def _call(name: str) -> dict:
    if name in _overrides:
        fn = _overrides[name]
        if fn is None:
            return unavailable("not installed (test override)")
        return fn()
    errors = []
    for mod in SUBSYSTEMS[name]:
        try:
            m = importlib.import_module(mod)
        except ModuleNotFoundError as e:
            errors.append(f"{mod}: not installed" if e.name and mod.startswith(e.name) else f"{mod}: {e}")
            continue
        except Exception as e:  # broken package: report, do not crash
            errors.append(f"{mod}: import failed: {type(e).__name__}: {e}")
            continue
        fn = getattr(m, "status", None)
        if not callable(fn):
            errors.append(f"{mod}: no status()")
            continue
        return fn()
    return unavailable("; ".join(errors) or "not installed")


def one(name: str, timeout: float = TIMEOUT_S) -> dict:
    box: dict = {}

    def run():
        t = time.monotonic()
        try:
            r = _call(name)
            box["r"] = r if isinstance(r, dict) else unavailable(f"status() returned {type(r).__name__}, not dict")
        except Exception as e:
            box["r"] = unavailable(f"status() raised {type(e).__name__}: {e}")
        box["ms"] = round((time.monotonic() - t) * 1000)

    th = threading.Thread(target=run, daemon=True, name=f"status-{name}")
    th.start()
    th.join(timeout)
    if "r" not in box:
        common.log("ops", "status_timeout", level="warning", subsystem=name, timeout_s=timeout)
        return unavailable(f"status() took longer than {timeout:.0f} s")
    return box["r"]


def all_status(timeout: float = TIMEOUT_S) -> dict:
    """Call every subsystem in parallel; total wall time is bounded by `timeout`."""
    out: dict = {}
    threads = []
    for name in SUBSYSTEMS:
        th = threading.Thread(target=lambda n=name: out.__setitem__(n, one(n, timeout)), daemon=True)
        th.start()
        threads.append(th)
    deadline = time.monotonic() + timeout + 0.5
    for th in threads:
        th.join(max(0.0, deadline - time.monotonic()))
    for name in SUBSYSTEMS:
        out.setdefault(name, unavailable("status() did not return in time"))
    return out
