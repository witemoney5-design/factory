"""Shared fixtures for the growth tests (no test cases here): a temporary FACTORY_HOME and small synthetic videos."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from pipelines import common

HAVE_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))

SPEC = {
    "id": "test-knocks", "genre": "horror", "title": "Three Slow Knocks",
    "logline": "A man who lives in a corner flat hears knocking from a wall with nothing behind it.",
    "hook": "At 2:40, something knocks on Ren's wall. Every night. Three slow knocks.",
}


def make_video(path: Path, *, w=360, h=640, seconds=4.0, dark_until: float = 0.0) -> Path:
    """A small synthetic clip (testsrc2 pattern plus a tone); optionally black for the first `dark_until` seconds."""
    vf = f"drawbox=x=0:y=0:w=iw:h=ih:color=black:t=fill:enable='lt(t,{dark_until})'" if dark_until else "null"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s={w}x{h}:r=30:d={seconds}",
                    "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}", "-vf", vf, "-c:v", "libx264", "-preset", "ultrafast",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)], check=True, capture_output=True, timeout=60)
    return path


class GrowthCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="grw-test-"))
        self._old_home = common.HOME
        self._old_env = {k: os.environ.get(k) for k in ("FACTORY_HOME", "FACTORY_MEDIA_DIRS", "YT_TOKEN_FILE", "LOTUS_ANALYTICS_DB")}
        common.HOME = self.tmp / "home"
        common.HOME.mkdir()
        os.environ["FACTORY_HOME"] = str(common.HOME)
        os.environ.pop("FACTORY_MEDIA_DIRS", None)
        os.environ["YT_TOKEN_FILE"] = str(self.tmp / "no-token.json")
        os.environ["LOTUS_ANALYTICS_DB"] = str(self.tmp / "no-analytics.db")
        from pipelines.ops.db import init_db as ops_init
        ops_init().close()   # T-055's tables, created here only inside the temporary home

    def tearDown(self):
        common.HOME = self._old_home
        for k, v in self._old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(self.tmp, ignore_errors=True)

    def passed_inspection(self, video: Path) -> None:
        """Record a passing technical inspection for `video` (render's table, inside the temporary home only)."""
        from pipelines.render import db as rdb
        rdb.init_db()
        con = common.db()
        con.execute("INSERT INTO rnd_inspections(file, kind, ts, ok, failures, report) VALUES(?,?,?,?,?,?)",
                            (str(video.resolve()), "media", common.now(), 1, 0, '{"ok": true, "failures": []}'))
        con.close()
