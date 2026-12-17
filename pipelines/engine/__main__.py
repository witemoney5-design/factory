"""CLI: python3 -m pipelines.engine run|submit|status|cancel|retry|graph

  run      [--until-idle] [--max-seconds S] [--pools a,b] [--cpu N] [--ram-gb G] [--id NAME] [--lease-s S]
  submit   --kind K [--params JSON] [--name N] [--priority P] [--key KEY]
           | --graph FILE.json   ({"key":..., "production_id":..., "tasks":[...]})
           | --production STORY [--project DIR] [--chunk N] [--frames a-b] [--priority P]
  status   [--json]
  cancel   TARGET      (task id, graph id or production id)
  retry    TARGET
  graph    TARGET [--dot]
"""
from __future__ import annotations

import argparse
import json
import sys
import time

from pipelines import common


def _fmt_status(s: dict) -> str:
    v = lambda x: x["value"] if isinstance(x, dict) else x  # noqa: E731
    lines = [f"active {v(s['active'])}  queued {v(s['queued'])}  done {v(s['done'])}  failed {v(s['failed'])}  "
             f"blocked {v(s['blocked'])}  cancelled {v(s['cancelled'])}  runners {v(s['runners'])}  "
             f"cache hit rate {v(s['cache_hit_rate'])}  {'STOPPED' if s['stopped'] else ''}"]
    for p, d in s["pools"].items():
        lines.append(f"  pool {p:<8} active {v(d['active'])}/{v(d['limit'])}  queued {v(d['queued'])}")
    for k, d in s["avg_task_s_by_kind"].items():
        lines.append(f"  {k:<18} avg {v(d['avg_s'])} s over {v(d['runs'])} runs")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m pipelines.engine", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--until-idle", action="store_true")
    r.add_argument("--max-seconds", type=float)
    r.add_argument("--pools")
    r.add_argument("--cpu", type=float)
    r.add_argument("--ram-gb", type=float)
    r.add_argument("--id")
    r.add_argument("--tick", type=float, default=0.2)
    r.add_argument("--lease-s", type=float, default=30.0)
    s = sub.add_parser("submit")
    s.add_argument("--kind")
    s.add_argument("--params", default="{}")
    s.add_argument("--name")
    s.add_argument("--priority", type=int, default=0)
    s.add_argument("--key")
    s.add_argument("--graph")
    s.add_argument("--production")
    s.add_argument("--project")
    s.add_argument("--chunk", type=int, default=2)
    s.add_argument("--frames")
    st = sub.add_parser("status")
    st.add_argument("--json", action="store_true")
    for name in ("cancel", "retry"):
        sub.add_parser(name).add_argument("target")
    g = sub.add_parser("graph")
    g.add_argument("target")
    g.add_argument("--dot", action="store_true")
    a = ap.parse_args(argv)

    from pipelines.engine import core, db
    db.init_db()
    if a.cmd == "run":
        from pipelines.engine.runner import Runner
        if common.stopped():
            print("emergency stop is set (HOME/control/STOP): the runner will start nothing until it is removed", file=sys.stderr)
        stats = Runner(a.id, cpu=a.cpu, ram_gb=a.ram_gb, tick=a.tick, lease_s=a.lease_s, pools=a.pools.split(",") if a.pools else None).run(
            until_idle=a.until_idle, max_seconds=a.max_seconds)
        print(json.dumps(stats))
        return 0
    if a.cmd == "submit":
        try:
            if a.production:
                from pipelines.engine.production import submit_production
                opts = {"chunk": a.chunk, "priority": a.priority}
                if a.project:
                    opts["project"] = a.project
                if a.frames:
                    opts["render_frames"] = a.frames
                res = submit_production(a.production, **opts)
            elif a.graph:
                spec = json.loads(open(a.graph).read())
                res = core.submit(spec["tasks"], key=spec.get("key"), production_id=spec.get("production_id"), meta=spec.get("meta"))
            elif a.kind:
                res = core.submit([{"name": a.name or a.kind.replace(".", "-"), "kind": a.kind, "params": json.loads(a.params),
                                    "priority": a.priority, "deps": []}], key=a.key)
            else:
                ap.error("submit needs --kind, --graph or --production")
        except core.QueueFull as e:
            print(f"queue full: {e}", file=sys.stderr)
            return 3
        print(json.dumps(res, indent=1))
        return 0
    if a.cmd == "status":
        from pipelines.engine.status import status
        s = status()
        print(json.dumps(s, indent=1) if a.json else _fmt_status(s))
        return 0
    if a.cmd == "cancel":
        print(f"cancelled {core.cancel(a.target)} tasks")
        return 0
    if a.cmd == "retry":
        print(f"requeued {core.retry(a.target)} tasks")
        return 0
    if a.cmd == "graph":
        rows = core.graph(a.target)
        if a.dot:
            print("digraph G {\n  rankdir=LR;")
            for t in rows:
                print(f'  "{t["id"]}" [label="{t["name"]}\\n{t["kind"]}\\n{t["state"]}"];')
                for d in t["deps"]:
                    print(f'  "{d}" -> "{t["id"]}";')
            print("}")
        else:
            for t in rows:
                dur = f"{t['finished_at'] - t['started_at']:.2f}s" if t["finished_at"] and t["started_at"] else ""
                deps = ",".join(d.split("/")[-1] for d in t["deps"])
                print(f"{t['name']:<28} {t['kind']:<18} {t['state']:<9} {dur:>9} {'cache' if t['cache_hit'] else '':<5} <- {deps}")
                if t["error"] and t["state"] in ("failed", "blocked"):
                    print(f"    {t['error'].splitlines()[0][:160]}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
