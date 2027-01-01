import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class T3Security(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name) / "t3"
        self.settings = self.base / "userdata/settings.json"
        self.service = self.base / "service.env"

    def apply(self, dry=False, ok=True):
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts/t3_security.py")],
            env={**os.environ, "T3CODE_HOME": str(self.base), "DRY_RUN": str(dry).lower()},
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        self.assertNotIn("private-value", result.stdout + result.stderr)

    def test_new_and_repeat(self):
        self.apply(dry=True)
        self.assertFalse(self.base.exists())
        self.apply()
        self.assertEqual(json.loads(self.settings.read_text()), {
            "requireConnectDeviceApproval": True, "enablePreviewTunnel": True,
        })
        self.assertEqual(self.service.read_text(), "T3CODE_LAN=false\n")
        files = (self.settings, self.service)
        before = [p.stat().st_ino for p in files]
        self.apply()
        self.assertEqual(before, [p.stat().st_ino for p in files])
        for path in files:
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_existing(self):
        self.settings.parent.mkdir(parents=True)
        data = {"other": {"name": "private-value"}, "requireConnectDeviceApproval": False,
                "enablePreviewTunnel": False}
        self.settings.write_text(json.dumps(data))
        old = "# local\nOTHER=private-value\nexport T3CODE_LAN=true\nT3CODE_LAN = 1\n"
        self.service.write_text(old)
        self.apply(dry=True)
        self.assertEqual(self.service.read_text(), old)
        self.assertEqual(json.loads(self.settings.read_text()), data)
        self.apply()
        self.assertEqual(self.service.read_text(), "# local\nOTHER=private-value\nT3CODE_LAN=false\n")
        self.assertEqual(json.loads(self.settings.read_text()), dict(
            data, requireConnectDeviceApproval=True, enablePreviewTunnel=True))

    def test_multiline_value(self):
        self.base.mkdir()
        original = 'OTHER="line one\nT3CODE_LAN=true\nline three"\n'
        self.service.write_text(original + "T3CODE_LAN=true\n")
        self.apply()
        self.assertEqual(self.service.read_text(), original + "T3CODE_LAN=false\n")

    def test_invalid_settings(self):
        self.settings.parent.mkdir(parents=True)
        for raw in ("{private-value", "[]", "null"):
            self.settings.write_text(raw)
            self.apply(ok=False)
            self.assertEqual(self.settings.read_text(), raw)
            self.assertFalse(self.service.exists())

    def test_override_and_link(self):
        self.base.mkdir()
        self.service.write_text("T3CODE_HOST=private-value\n")
        self.apply(ok=False)
        self.assertFalse(self.settings.exists())
        self.service.unlink()
        self.service.symlink_to(self.base / "missing")
        self.apply(ok=False)
        self.assertTrue(self.service.is_symlink())
        self.assertFalse(self.settings.exists())
