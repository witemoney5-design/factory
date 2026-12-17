"""Shared fixtures for the engine tests (no test cases here).

Test task kinds do small but real work (write files, sleep, hash, spawn processes) so the engine's own behaviour
(ordering, leases, timeouts, locks, cache) is what the tests observe. Every test uses a temporary FACTORY_HOME and a
temporary heavy-lock path; nothing touches ~/.factory or /home/user/studio/heavy.lock.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from pipelines import common
from pipelines.engine import handler, resources

ROOT = common.ROOT


def _record(params: dict, what: str, **extra) -> None:
    """Append one JSON line to params['log'] (O_APPEND writes of one line are atomic between processes)."""
    if params.get("log"):
        with open(params["log"], "a") as f:
            f.write(json.dumps({"what": what, "t": time.time(), "pid": os.getpid(), **extra}) + "\n")


@handler("test.write", pool="default", cpu=1, ram_gb=0.1, timeout_s=20)
def t_write(params, ctx):
    _record(params, "start", name=params.get("name"), task=ctx.task_id)
    time.sleep(params.get("sleep", 0))
    out = Path(params["out"])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(params.get("text", ctx.task_id))
    _record(params, "end", name=params.get("name"), task=ctx.task_id)
    return {"file": str(out)}


@handler("test.sleep", pool="default", cpu=1, ram_gb=0.1, timeout_s=60)
def t_sleep(params, ctx):
    _record(params, "start", task=ctx.task_id)
    if params.get("spawn"):  # a grandchild in the same process group, to check that timeouts kill the group
        p = subprocess.Popen(["sleep", "120"])
        Path(params["spawn"]).write_text(str(p.pid))
    end = time.time() + params["seconds"]
    while time.time() < end:
        time.sleep(0.05)
        ctx.heartbeat(progress=1 - (end - time.time()) / params["seconds"])
    _record(params, "end", task=ctx.task_id)
    return {"slept": params["seconds"]}


@handler("test.flaky", pool="default", cpu=1, ram_gb=0.1, timeout_s=20, retries=3, backoff_s=0.2)
def t_flaky(params, ctx):
    _record(params, "attempt", attempt=ctx.attempt)
    if ctx.attempt < params["succeed_on"]:
        raise RuntimeError(f"planned failure on attempt {ctx.attempt}")
    return {"attempt": ctx.attempt}


@handler("test.heavy", pool="heavy", cpu=1, ram_gb=0.1, heavy=True, timeout_s=20)
def t_heavy(params, ctx):
    held = resources.heavy_lock_held_elsewhere()  # a new open file description conflicts even with our own lock
    _record(params, "start", task=ctx.task_id, lock_held=held)
    time.sleep(params.get("sleep", 0.3))
    _record(params, "end", task=ctx.task_id)
    return {"lock_held": held}


@handler("test.hash", pool="default", cpu=1, ram_gb=0.1, timeout_s=20, cache=True, inputs=lambda p: [p["file"]])
def t_hash(params, ctx):
    _record(params, "run", task=ctx.task_id)
    digest = hashlib.sha256(Path(params["file"]).read_bytes()).hexdigest()
    out = ctx.workdir / "digest.txt"
    out.write_text(digest)
    return {"digest": digest, "file": str(out)}


@handler("test.upper", pool="default", cpu=1, ram_gb=0.1, timeout_s=20, cache=True)
def t_upper(params, ctx):
    """Depends on a test.write task; reads the file it produced (via ctx.deps)."""
    _record(params, "run", task=ctx.task_id)
    src = next(iter(ctx.deps.values()))["file"]
    out = ctx.workdir / "upper.txt"
    out.write_text(Path(src).read_text().upper())
    return {"file": str(out), "text": out.read_text()}


class EngineTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eng-test-"))
        self._old_home = common.HOME
        self._old_env = {k: os.environ.get(k) for k in ("FACTORY_HOME", "FACTORY_HEAVY_LOCK")}
        common.HOME = self.tmp / "home"
        os.environ["FACTORY_HOME"] = str(common.HOME)
        os.environ["FACTORY_HEAVY_LOCK"] = str(self.tmp / "heavy.lock")
        self.log = self.tmp / "events.jsonl"

    def tearDown(self):
        common.HOME = self._old_home
        for k, v in self._old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(self.tmp, ignore_errors=True)

    def events(self, what=None):
        if not self.log.exists():
            return []
        ev = [json.loads(x) for x in self.log.read_text().splitlines() if x.strip()]
        return [e for e in ev if what is None or e["what"] == what]

    def runner(self, **kw):
        from pipelines.engine.runner import Runner
        kw.setdefault("cpu", 4)
        kw.setdefault("ram_gb", 8)
        kw.setdefault("ram_reserve_gb", 0)
        kw.setdefault("tick", 0.02)
        return Runner(**kw)

    def run_engine(self, max_seconds=20, **kw):
        return self.runner(**kw).run(until_idle=True, max_seconds=max_seconds)

    def cli(self, *args, **kw):
        """Start `python3 -m pipelines.engine ...` in this test's FACTORY_HOME; returns the Popen."""
        return subprocess.Popen([sys.executable, "-m", "pipelines.engine", *args], cwd=str(ROOT), env={**os.environ},
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, **kw)

    def state(self, task_id):
        from pipelines.engine import core
        return core.task(task_id)["state"]

    def wait_for(self, cond, timeout=10, step=0.02):
        end = time.time() + timeout
        while time.time() < end:
            if cond():
                return True
            time.sleep(step)
        return False


# Workers import a handler's module by name. Discovery may load this file as top-level `test_engine_kit` (no
# tests/__init__.py); record the importable dotted name so worker subprocesses started from the repo root find it.
from pipelines.engine import registry as _registry  # noqa: E402

for _k in ("test.write", "test.sleep", "test.flaky", "test.heavy", "test.hash", "test.upper"):
    _registry.REGISTRY[_k].module = "tests.test_engine_kit"
