"""python3 -m pipelines.research {discover [--category X] [--limit N] [--enrich N] | enrich [N] | score | report ID | import PATH | status | sources}"""
from __future__ import annotations

import argparse
import json
import sys


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m pipelines.research")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("discover")
    d.add_argument("--category")
    d.add_argument("--limit", type=int)
    d.add_argument("--enrich", type=int, default=0, help="also fetch source-hit counts for up to N leads")
    e = sub.add_parser("enrich")
    e.add_argument("limit", type=int, nargs="?", default=100)
    sub.add_parser("score")
    r = sub.add_parser("report")
    r.add_argument("id")
    i = sub.add_parser("import")
    i.add_argument("path")
    sub.add_parser("status")
    sub.add_parser("sources")
    a = ap.parse_args(argv)
    from . import db as rdb
    if a.cmd == "discover":
        from . import discover
        rep = discover.discover(a.category, a.limit)
        con = rdb.connect()
        sf = discover.derive_sound_fake(con)
        con.close()
        out = {"added": rep["added"], "sound_fake_reassigned": sf, "by_category": {c: v["added"] for c, v in rep["categories"].items()},
               "unavailable": rep["unavailable"]}
        if a.enrich:
            out["enrich"] = discover.enrich(a.enrich)
        print(json.dumps(out, indent=1))
    elif a.cmd == "enrich":
        from . import discover
        print(json.dumps(discover.enrich(a.limit), indent=1))
    elif a.cmd == "score":
        from . import score
        print(json.dumps(score.score_all(), indent=1))
    elif a.cmd == "report":
        from . import verify
        print(verify.report(a.id))
    elif a.cmd == "import":
        from . import verify
        print(json.dumps(verify.import_dossier(a.path), indent=1))
    elif a.cmd == "status":
        from .status import status
        print(json.dumps(status(), indent=1, default=str))
    elif a.cmd == "sources":
        from . import discover
        print(json.dumps(discover.source_status(), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
