"""The @handler registry (CONTRACT.md, "Engine handler interface") and handler discovery."""
from __future__ import annotations

import importlib
import pkgutil
import traceback
from dataclasses import dataclass, field
from typing import Callable

from pipelines import common


@dataclass
class Handler:
    kind: str
    fn: Callable
    module: str
    pool: str = "default"
    cpu: float = 1.0
    ram_gb: float = 0.5
    heavy: bool = False
    timeout_s: float = 3600.0
    retries: int = 0
    backoff_s: float = 5.0
    cache: bool = False
    version: str = "1"
    # inputs(params) -> list of file paths whose contents go into the cache key
    inputs: Callable[[dict], list] | None = None
    extra: dict = field(default_factory=dict)


REGISTRY: dict[str, Handler] = {}
IMPORT_ERRORS: dict[str, str] = {}
_discovered = False


def handler(kind: str, *, pool: str = "default", cpu: float = 1, ram_gb: float = 0.5, heavy: bool = False,
            timeout_s: float = 3600, retries: int = 0, backoff_s: float = 5, cache: bool = False, version: str = "1",
            inputs: Callable[[dict], list] | None = None):
    """Register `fn(params, ctx) -> dict` as the implementation of task kind `kind`."""
    def deco(fn):
        REGISTRY[kind] = Handler(kind=kind, fn=fn, module=fn.__module__, pool=pool, cpu=float(cpu), ram_gb=float(ram_gb),
                                 heavy=bool(heavy), timeout_s=float(timeout_s), retries=int(retries), backoff_s=float(backoff_s),
                                 cache=bool(cache), version=str(version), inputs=inputs)
        return fn
    return deco


def discover(force: bool = False) -> dict[str, Handler]:
    """Import every pipelines.<subsystem>.handlers module. A module that fails to import is logged and skipped."""
    global _discovered
    if _discovered and not force:
        return REGISTRY
    import pipelines
    for m in sorted(pkgutil.iter_modules(pipelines.__path__), key=lambda m: m.name):
        if not m.ispkg:
            continue
        name = f"pipelines.{m.name}.handlers"
        try:
            if importlib.util.find_spec(name) is None:
                continue
        except Exception:  # broken package __init__
            IMPORT_ERRORS[name] = traceback.format_exc(limit=3)
            common.log("engine", "handler_import_failed", level="error", module=name, error=IMPORT_ERRORS[name])
            continue
        try:
            importlib.import_module(name)
            IMPORT_ERRORS.pop(name, None)
        except Exception:
            IMPORT_ERRORS[name] = traceback.format_exc(limit=3)
            common.log("engine", "handler_import_failed", level="error", module=name, error=IMPORT_ERRORS[name])
    _discovered = True
    return REGISTRY


def get(kind: str, module: str | None = None) -> Handler:
    """Find a handler: import its recorded module first (cheap, used by workers), then full discovery."""
    if kind in REGISTRY:
        return REGISTRY[kind]
    if module:
        try:
            importlib.import_module(module)
        except Exception:
            IMPORT_ERRORS[module] = traceback.format_exc(limit=3)
    if kind not in REGISTRY:
        discover()
    if kind not in REGISTRY:
        raise KeyError(f"no handler registered for task kind {kind!r}")
    return REGISTRY[kind]
