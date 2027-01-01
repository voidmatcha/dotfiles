"""Exercise the installed validator audit contract through its CLI."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

RUNNER = (Path(__file__).resolve().parents[1] /
          "plugins/local-skills/skills/bench-protocol/scripts/audit_validator.py")
CASE = dict(id="count", rule="total", clean="3 items", guard="items: 3", mutant="4 items")
CHECK = """import sys, json
text = sys.stdin.read()
print(json.dumps([] if '3' in text else ['total']))
"""


class AuditTest(unittest.TestCase):
    def invoke(self, code, adapter=CHECK, cases=None, flags=()):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cases.json"
            path.write_text(json.dumps([CASE] if cases is None else cases))
            proc = subprocess.run(
                [sys.executable, str(RUNNER), *flags, str(path), "--",
                 sys.executable, "-c", adapter],
                cwd=tmp, capture_output=True, text=True, timeout=20)
            self.assertEqual(proc.returncode, code, proc.stderr or proc.stdout)
            report = json.loads(proc.stdout)
            self.assertEqual(report["status"], ["PASS", "FAIL", "INCONCLUSIVE"][code])
            return report

    def test_reference_and_frozen_subset(self):
        digest = hashlib.sha256(json.dumps([CASE]).encode()).hexdigest()
        report = self.invoke(0, flags=["--sha256", digest])
        self.assertEqual([r["result"] for r in report["rows"]],
                         ["accepted", "accepted", "detected"])
        self.assertTrue(all(len(r["runs"]) == 2 for r in report["rows"]))
        self.assertIn("mismatch", self.invoke(2, flags=["--sha256", "0"*64])["error"])

    def test_weak_checkers(self):
        for adapter, outcome in [
            ("print('[]')", "missed"),
            (CHECK.replace("total", "format"), "wrong_rule"),
            (CHECK.replace("'total'", "'total','format'"), "extra_rules"),
            (CHECK.replace("'3' in text", "text == '3 items'"), "false_positive"),
        ]:
            with self.subTest(outcome=outcome):
                summary = self.invoke(1, adapter)
                self.assertIn(outcome, [r["result"] for r in summary["rows"]])

    def test_bad_inputs(self):
        for cases in ([], [CASE, CASE], [dict(CASE, mutant=CASE["clean"])],
                      [dict(CASE, guard=CASE["clean"])], [{}]):
            with self.subTest(cases=cases):
                self.assertIn("error", self.invoke(2, cases=cases))

    def test_inconclusive(self):
        alternating = """from pathlib import Path
p = Path('counter')
n = int(p.read_text()) if p.exists() else 0
p.write_text(str(n+1))
print('[]' if n % 2 else '["total"]')
"""
        for adapter in ("raise SystemExit(1)", "print('null')", alternating):
            with self.subTest(adapter=adapter):
                report = self.invoke(2, adapter)
                self.assertTrue(all(r["result"] == "inconclusive" for r in report["rows"]))


if __name__ == "__main__":
    unittest.main()
