from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "scripts" / "llmwiki" / "cwdmap.py"
SPEC = importlib.util.spec_from_file_location("llmwiki_cwdmap", SCRIPT)
assert SPEC and SPEC.loader
CW = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = CW
SPEC.loader.exec_module(CW)


class CwdMapTest(unittest.TestCase):
    def workspace(self, home):
        owner = home / "workspace"
        owner.mkdir()
        (owner / "capture.json").write_text("{}")
        (home / "workspace-owner").write_text(str(owner))
        return owner

    def test_no_local_capture_without_owner(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            self.assertFalse(CW.record(home, "s1", "/w/a", "now"))
            self.assertFalse((home / "cwd.ndjson").exists())

    def test_record_skips_consecutive_duplicates(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            owner = self.workspace(home)
            self.assertTrue(CW.record(home, "s1", "/w/a", "2026-08-01T00:00:00Z"))
            self.assertFalse(CW.record(home, "s1", "/w/a", "2026-08-01T00:01:00Z"))
            self.assertTrue(CW.record(home, "s1", "/w/b", "2026-08-01T00:02:00Z"))
            lines = (owner / "cwd.ndjson").read_text(encoding="utf-8").strip().split("\n")
            self.assertEqual(len(lines), 2)

    def test_build_orders_directories_by_time(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            owner = self.workspace(home)
            CW.record(home, "s1", "/w/beta", "2026-08-01T05:00:00Z")
            CW.record(home, "s1", "/w/alpha", "2026-08-01T00:00:00Z")
            self.assertEqual(CW.build(owner), {"s1": [
                ("2026-08-01T00:00:00Z", "/w/alpha"), ("2026-08-01T05:00:00Z", "/w/beta")]})


if __name__ == "__main__":
    unittest.main()
