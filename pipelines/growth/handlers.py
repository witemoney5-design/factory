"""Engine task kinds for growth (thin wrappers; logic lives in packaging.py and requests.py). Light CPU, no heavy lock."""
from __future__ import annotations

from pipelines.engine import handler


@handler("growth.package", pool="default", cpu=1, ram_gb=0.5, timeout_s=900, retries=1, backoff_s=30)
def package(params: dict, ctx) -> dict:
    from pipelines.growth import packaging
    ctx.heartbeat(progress=0.1)
    return packaging.build(params["item_id"], params.get("video"), params.get("story"))


@handler("growth.requests", pool="default", cpu=1, ram_gb=0.5, timeout_s=1800, retries=0)
def requests(params: dict, ctx) -> dict:
    from pipelines.growth import requests as rq
    ctx.heartbeat(progress=0.1)
    return {"processed": rq.process(int(params.get("limit", 20))), "packaged": rq.package_finished_productions()}
