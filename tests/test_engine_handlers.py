"""Real task kinds (story.compile, media.probe), the production template, handler discovery and status()."""
import importlib
import json
import shutil
import subprocess
import unittest
from unittest import mock

from pipelines.engine import core, registry
from pipelines.engine.production import production_tasks
from pipelines.engine.status import status
from tests.test_engine_kit import EngineTestCase

STORY = "horror-01-knocks"


class HandlerTests(EngineTestCase):
    def test_story_compile_real(self):
        out = self.tmp / "build"
        g = core.submit([{"name": "c", "kind": "story.compile", "params": {"story": STORY, "out": str(out)}}])
        self.run_engine()
        t = core.task(g["tasks"]["c"])
        self.assertEqual(t["state"], "done", t["error"])
        ep = json.loads((out / STORY / "episode.json").read_text())
        self.assertEqual(ep["id"], STORY)
        self.assertEqual(t["outputs"]["errors"], 0)
        self.assertGreater(t["outputs"]["shots"], 0)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg not installed")
    def test_media_probe_real(self):
        f = self.tmp / "clip.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=160x90:rate=10:duration=1",
                        "-f", "lavfi", "-i", "sine=frequency=440:duration=1", "-shortest", "-pix_fmt", "yuv420p", str(f)], check=True)
        g = core.submit([{"name": "p", "kind": "media.probe", "params": {"file": str(f)}}])
        self.run_engine()
        t = core.task(g["tasks"]["p"])
        self.assertEqual(t["state"], "done", t["error"])
        o = t["outputs"]
        self.assertEqual((o["video"]["width"], o["video"]["height"]), (160, 90))
        self.assertTrue(o["checks"]["has_audio"])
        self.assertAlmostEqual(o["duration_s"], 1.0, delta=0.2)

    def test_production_template(self):
        sid, tasks = production_tasks(STORY, project=str(self.tmp / "proj"), assets_root=str(self.tmp / "assets"),
                                      render_root=str(self.tmp / "renders"), chunk=2)
        self.assertEqual(sid, STORY)
        by = {t["name"]: t for t in tasks}
        self.assertEqual(by["compile"]["deps"], [])
        gens = [n for n, t in by.items() if t["kind"] == "image.generate"]
        exprs = [n for n, t in by.items() if t["kind"] == "image.expressions"]
        self.assertTrue(gens and exprs)
        for n in gens:
            self.assertEqual(by[n]["deps"], ["compile"])
            self.assertLessEqual(len(by[n]["params"]["shots"]), 2)
        for n in exprs:  # each expression task waits for the pose chunk that renders its body
            dep = by[by[n]["deps"][0]]
            self.assertIn(n.removeprefix("expr-"), dep["params"]["shots"])
        self.assertEqual(sorted(by["build"]["deps"]), sorted(gens + exprs))
        self.assertEqual(by["render"]["deps"], ["build"])
        self.assertEqual(by["probe"]["deps"], ["render"])
        self.assertTrue(all(t["production_id"] == STORY for t in tasks))
        g = core.submit(tasks, key="prod")  # the graph is valid for the engine (kinds, cycles)
        self.assertEqual(self.state(g["tasks"]["compile"]), "ready")
        self.assertEqual(self.state(g["tasks"]["build"]), "pending")

    def test_discovery_tolerates_broken_modules(self):
        real = importlib.import_module

        def fake(name, *a, **k):
            if name == "pipelines.engine.handlers":
                raise SyntaxError("simulated broken subsystem")
            return real(name, *a, **k)
        with mock.patch("importlib.import_module", side_effect=fake):
            registry.discover(force=True)
        self.assertIn("pipelines.engine.handlers", registry.IMPORT_ERRORS)
        logp = self.tmp / "home" / "logs" / "engine.jsonl"
        self.assertIn("handler_import_failed", logp.read_text())
        registry.discover(force=True)
        self.assertNotIn("pipelines.engine.handlers", registry.IMPORT_ERRORS)

    def test_status_metrics(self):
        core.submit([{"name": "c", "kind": "story.compile", "params": {"story": STORY, "out": str(self.tmp / "b")}}])
        s = status()
        self.assertTrue(s["available"])
        self.assertEqual(s["queued"], {"value": 1, "source": "measured"})
        self.run_engine()
        s = status()
        self.assertEqual(s["done"]["value"], 1)
        self.assertIn("story.compile", s["avg_task_s_by_kind"])
        self.assertEqual(s["avg_task_s_by_kind"]["story.compile"]["avg_s"]["source"], "measured")
        for p in s["pools"].values():
            self.assertIn(p["utilisation"]["source"], ("measured", "unavailable"))


if __name__ == "__main__":
    unittest.main()
