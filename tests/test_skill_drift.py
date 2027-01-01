import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/skill_drift.py"


class SkillDriftTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source, self.copy = (Path(tmp.name) / x for x in ("source", "copy"))
        for root in (self.source, self.copy):
            root.mkdir()
            (root / "SKILL.md").write_text('---\nmetadata:\n  version: "1.0"\n---\n')
            (root / "check.py").write_text("original")

    def check_status(self, status, code):
        run = subprocess.run([sys.executable, str(SCRIPT), str(self.source), str(self.copy)],
                             text=True, capture_output=True)
        self.assertEqual(run.returncode, code, run.stderr)
        self.assertEqual(json.loads(run.stdout)["status"], status)

    def test_ignore_generated_cache(self):
        (self.copy / "__pycache__").mkdir()
        (self.copy / "__pycache__/check.pyc").touch()
        self.check_status("match", 0)

    def test_changed_file_same_version(self):
        (self.copy / "check.py").write_text("changed")
        self.check_status("content-drift", 1)
        self.assertEqual((self.copy / "check.py").read_text(), "changed")

    def test_version_change_and_missing_install(self):
        (self.copy / "SKILL.md").write_text("---\nmetadata:\n  version: 0.9\n---\n")
        self.check_status("version-drift", 1)
        (self.copy / "SKILL.md").unlink()
        self.check_status("unavailable", 2)

    def test_missing_file_and_extra_file(self):
        (self.copy / "check.py").rename(self.copy / "other.py")
        self.check_status("content-drift", 1)
