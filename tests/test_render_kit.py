"""Shared setup for render tests: temporary FACTORY_HOME, scratch dir, tiny ffmpeg-made clips (no real assets)."""
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from pipelines import common


class RenderTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="rnd-test-"))
        self._home, self._env = common.HOME, os.environ.get("FACTORY_HOME")
        common.HOME = self.tmp / "home"
        os.environ["FACTORY_HOME"] = str(common.HOME)

    def tearDown(self):
        common.HOME = self._home
        if self._env is None:
            os.environ.pop("FACTORY_HOME", None)
        else:
            os.environ["FACTORY_HOME"] = self._env
        shutil.rmtree(self.tmp, ignore_errors=True)


def fixture_render(**over) -> dict:
    """A small LotusEpisode-shaped render.json: 3 shots (2 beats), captions, outro."""
    pose = {"src": "lotus/ep/cut/a.png", "frame": "full", "kind": "expression", "w": 600, "h": 1200, "lantern": None,
            "head": [0.3, 0.0, 0.4, 0.2], "touches_bottom": False}
    shot = lambda s, e, plate, beat, part: {"start": s, "end": e, "plate": plate, "cam": "slow-push", "frame": "wide", "lotus": "in_world",
                                           "pose": dict(pose), "lantern": "#ffb45a", "act": "hook" if beat == 0 else "plan", "beat": beat, "part": part}
    d = {"id": "ep", "title": "T", "genre": "g", "series": None, "fps": 30, "total": 6.0,
         "grade": {"sat": 1, "contrast": 1, "tint": "#000", "tint_amt": 0, "vignette": 0, "grain": 0, "bloom": 0},
         "atmosphere": [], "transitions": ["cut"], "voice": {"name": "v"},
         "shots": [shot(0.1, 2.0, "lotus/ep/plates/p1.png", 0, 0), shot(2.0, 4.0, "lotus/ep/plates/p1.png", 0, 1),
                   shot(4.0, 6.0, "lotus/ep/plates/p2.png", 1, 0)],
         "captions": [{"start": 0.2, "end": 1.0, "text": "one"}, {"start": 2.5, "end": 3.5, "text": "two"}, {"start": 4.2, "end": 5.5, "text": "three"}],
         "outro": {"at": 5.0, "ember": 1, "line": None}, "audio": "lotus/ep/mix.wav", "log": []}
    d.update(over)
    return d


def write_public(root: Path, d: dict) -> Path:
    """Fake project with public assets for fixture_render() (files with distinct bytes) and a src/ tree."""
    pub = root / "public"
    for rel in ("lotus/ep/cut/a.png", "lotus/ep/plates/p1.png", "lotus/ep/plates/p2.png"):
        p = pub / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(rel.encode())
    (root / "src").mkdir(parents=True, exist_ok=True)
    (root / "src" / "Comp.tsx").write_text("export const x = 1;\n")
    return pub
