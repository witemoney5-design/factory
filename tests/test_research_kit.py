"""Shared fixtures for the research tests (no test cases here): temporary FACTORY_HOME, recorded responses, no network."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from pipelines import common
from pipelines.research.connectors import base

FIX = Path(__file__).parent / "fixtures" / "research"


def fixture(name: str) -> dict:
    return json.loads((FIX / f"{name}.json").read_text())["body"]


class FakeNet:
    """Replaces base._http: routes by URL substring to recorded bodies; records every call."""

    def __init__(self, routes: dict[str, tuple[int, str]] | None = None):
        self.routes = routes or {}
        self.calls: list[str] = []

    def __call__(self, url, data, headers):
        self.calls.append(url)
        self.last_headers = headers
        self.last_data = data
        for frag, (st, body) in self.routes.items():
            if frag in url:
                return st, body
        return 404, "{}"


class ResearchCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="rsc-test-"))
        self._old_home = common.HOME
        common.HOME = self.tmp / "home"
        common.HOME.mkdir()
        os.environ["FACTORY_HOME"] = str(common.HOME)
        self._old = (base._http, base._sleep, base._clock, dict(base._last))
        self.slept: list[float] = []
        base._sleep = self.slept.append
        base._last.clear()
        self.net = FakeNet()
        base._http = self.net

    def tearDown(self):
        base._http, base._sleep, base._clock = self._old[:3]
        base._last.clear()
        common.HOME = self._old_home
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def route(self, mapping: dict):
        self.net.routes.update({k: (200, v if isinstance(v, str) else json.dumps(v)) for k, v in mapping.items()})
