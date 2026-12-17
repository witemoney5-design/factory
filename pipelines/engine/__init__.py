"""FACTORY orchestration engine (T-052): persistent task DAG, resource-aware scheduler, content-addressed cache.

Public API (see pipelines/CONTRACT.md):
    from pipelines.engine import handler, submit, cancel, retry
"""
from pipelines.engine.registry import handler, discover, REGISTRY  # noqa: F401
from pipelines.engine.core import submit, cancel, retry, graph, task, QueueFull, init_db  # noqa: F401
