"""The `ctx` object handed to every handler (CONTRACT.md): task_id, workdir, log, heartbeat, cache, params_hash."""
from __future__ import annotations

import os
import subprocess
import threading
import time
from collections import deque
from pathlib import Path

from pipelines import common
from pipelines.engine import db
from pipelines.engine.cache import Cache


class TaskFailed(RuntimeError):
    pass


class Context:
    def __init__(self, row: dict, token: str | None, deps: dict | None = None):
        self.task_id = row["id"]
        self.kind = row["kind"]
        self.params_hash = row["params_hash"]
        self.attempt = row["attempts"]
        self.production_id = row.get("production_id")
        self.scene = row.get("scene")
        self.deps = deps or {}             # outputs of dependencies, by dependency task name
        self.workdir = common.HOME / "work" / self.task_id.replace("/", "__")
        self.workdir.mkdir(parents=True, exist_ok=True)
        self.cache = Cache(kind=self.kind)
        self._token = token
        self._last_hb = 0.0
        self._lock = threading.Lock()

    def log(self, event: str, **f) -> None:
        common.log("engine-tasks", event, task_id=self.task_id, kind=self.kind, **f)

    def heartbeat(self, progress: float | None = None, *, force: bool = False) -> None:
        """Record liveness (and optional progress 0..1). Writes at most once a second."""
        t = time.time()
        with self._lock:
            if not force and t - self._last_hb < 1.0:
                return
            self._last_hb = t
        if self._token is None:
            return
        con = db.connect()
        try:
            con.execute("UPDATE eng_tasks SET heartbeat_at=?, progress=COALESCE(?, progress) WHERE id=? AND lease_token=?",
                        (t, progress, self.task_id, self._token))
        finally:
            con.close()

    def run(self, cmd: list, *, cwd=None, env=None, name: str = "cmd", heartbeat_s: float = 15, ok_codes=(0,)) -> str:
        """Run a command in this task's process group; its output goes to workdir/<name>.log. Heartbeats while
        it runs. Returns the output tail; raises TaskFailed on a non-zero exit."""
        logp = self.workdir / f"{name}.log"
        tail: deque[str] = deque(maxlen=40)
        full_env = {**os.environ, **(env or {})}
        self.log("cmd_start", cmd=[str(c) for c in cmd], cwd=str(cwd or ""))
        with open(logp, "w") as lf:
            p = subprocess.Popen([str(c) for c in cmd], cwd=cwd, env=full_env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 text=True, errors="replace", bufsize=1)
            last = time.time()
            for line in p.stdout:
                lf.write(line)
                tail.append(line.rstrip("\n"))
                if time.time() - last > heartbeat_s:
                    self.heartbeat(force=True)
                    last = time.time()
            rc = p.wait()
        out = "\n".join(tail)
        self.log("cmd_end", rc=rc, log=str(logp))
        if rc not in ok_codes:
            raise TaskFailed(f"{Path(str(cmd[0])).name} exited {rc}; log {logp}\n{out[-2000:]}")
        return out
