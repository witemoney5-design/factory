"""Task subprocess: `python3 -m pipelines.engine.worker <task_id> <lease_token> <result_path>`.

Runs one handler in its own process group (crash isolation). Heavy tasks take the heavy flock first; the
timeout clock starts only once the lock is held (state 'running'). A watchdog kills the whole process group if
the runner that leased the task dies, so an expired lease can be re-run elsewhere without a duplicate.
"""
from __future__ import annotations

import json
import os
import signal
import sys
import threading
import time
import traceback

from pipelines import common
from pipelines.engine import db, registry, resources
from pipelines.engine.context import Context


def _watchdog(parent: int, ctx: Context, stop: threading.Event) -> None:
    while not stop.wait(1.0):
        if os.getppid() != parent:  # runner is gone: nobody will renew our lease or commit our result
            common.log("engine", "worker_orphaned", level="warning", task_id=ctx.task_id, pid=os.getpid())
            os.killpg(os.getpgrp(), signal.SIGKILL)
        if time.time() - ctx._last_hb > 20:
            try:
                ctx.heartbeat(force=True)
            except Exception:
                pass


def main(argv: list[str]) -> int:
    task_id, token, result_path = argv
    parent = os.getppid()
    con = db.connect()
    row = con.execute("SELECT * FROM eng_tasks WHERE id=?", (task_id,)).fetchone()
    if not row or row["lease_token"] != token:
        print(f"lease for {task_id} is not ours", file=sys.stderr)
        return 3
    row = dict(row)
    deps = {}
    for d in con.execute("SELECT p.name, p.id, p.outputs FROM eng_deps x JOIN eng_tasks p ON p.id=x.dep_id WHERE x.task_id=?", (task_id,)):
        deps[d["name"] if d["name"] not in deps else d["id"]] = db.loads(d["outputs"], {})
    con.close()
    ctx = Context(row, token, deps)
    stop = threading.Event()
    threading.Thread(target=_watchdog, args=(parent, ctx, stop), daemon=True).start()

    def finish(payload: dict, code: int) -> int:
        tmp = result_path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(payload, f, default=str)
        os.replace(tmp, result_path)
        stop.set()
        return code

    try:
        h = registry.get(row["kind"], row["module"])
        lock_fd = None
        if row["heavy"]:
            ctx.log("heavy_lock_wait", lock=resources.heavy_lock_path())
            lock_fd = resources.acquire_heavy()
            ctx.log("heavy_lock_acquired")
        con = db.connect()
        n = con.execute("UPDATE eng_tasks SET state='running', started_at=?, pid=?, heartbeat_at=?, updated_at=? WHERE id=? AND lease_token=?",
                        (time.time(), os.getpid(), time.time(), time.time(), task_id, token)).rowcount
        con.close()
        if n != 1:
            return finish({"error": "lease lost before start"}, 3)
        params = json.loads(row["params"])
        out = h.fn(params, ctx)
        if out is None:
            out = {}
        json.dumps(out)  # outputs must be JSON-serialisable
        if lock_fd is not None:
            os.close(lock_fd)
        return finish({"outputs": out}, 0)
    except Exception as e:  # noqa: BLE001 - every failure is recorded on the task
        return finish({"error": f"{type(e).__name__}: {e}", "traceback": traceback.format_exc(limit=8)}, 1)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
