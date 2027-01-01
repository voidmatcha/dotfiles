from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "scripts" / "llmwiki" / "snapshot.py"
SPEC = importlib.util.spec_from_file_location("llmwiki_snapshot", SCRIPT)
assert SPEC and SPEC.loader
SN = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = SN
SPEC.loader.exec_module(SN)


def _touch(path: Path, text: str = "x") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


class SnapshotTest(unittest.TestCase):
    def setUp(self) -> None:
        # Content and rotation fixtures need space even on a low-disk host.
        # The low-space tests explicitly override this value.
        space = mock.patch.object(SN, "_free_bytes", return_value=100 * SN.GB)
        space.start()
        self.addCleanup(space.stop)

    def test_missing_tmp_cache_link_does_not_lose_lesson_backup(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            vault = root / "vault"
            _touch(vault / "tmp" / "study" / "note.md")
            link = vault / "tmp" / "study" / "browser"
            link.symlink_to(root / "gone")
            _touch(root / "home" / "lessons.ndjson", "{}")
            target = SN.run(vault, root / "home", root / "backups", keep=0)
            self.assertTrue(link.is_symlink())
            self.assertTrue((target / "home/lessons.ndjson").exists())
            self.assertTrue((target / "vault/tmp/study/note.md").exists())
            self.assertFalse((target / "vault/tmp/study/browser").exists())

    def test_keeps_notes_and_drafts_but_skips_clones_and_deps(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            vault = root / "vault"
            _touch(vault / "library" / "note.md")
            _touch(vault / ".git" / "HEAD")
            _touch(vault / "tmp" / "study" / "draft.md")
            _touch(vault / "tmp" / "study" / "fix.patch")
            _touch(vault / "tmp" / "study" / "clone" / ".git" / "HEAD")
            _touch(vault / "tmp" / "study" / "clone" / "src" / "big.py")
            _touch(vault / "tmp" / "study" / "app" / "node_modules" / "pkg" / "index.js")
            _touch(vault / "tmp" / "study" / "app" / "package.json")
            _touch(vault / "library" / "node_modules" / "x.js")
            home = root / "home"
            _touch(home / "lessons.ndjson")

            target = SN.run(vault, home, root / "snaps", keep=3, label="s1")
            v = target / "vault"

            self.assertTrue((v / "library" / "note.md").exists())
            self.assertFalse((v / ".git").exists())
            self.assertTrue((v / "tmp" / "study" / "draft.md").exists())
            self.assertTrue((v / "tmp" / "study" / "fix.patch").exists())
            self.assertTrue((v / "tmp" / "study" / "app" / "package.json").exists())
            self.assertEqual(list((v / "tmp" / "study" / "clone").iterdir()), [])
            self.assertFalse((v / "tmp" / "study" / "app" / "node_modules").exists())
            self.assertFalse((v / "library" / "node_modules").exists())
            self.assertTrue((target / "home" / "lessons.ndjson").exists())

    def test_skips_installs_and_large_files_only_under_tmp(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            vault = root / "vault"
            _touch(vault / "tmp" / "study" / "report.md")
            _touch(vault / "tmp" / "study" / "env" / "pyvenv.cfg")
            _touch(vault / "tmp" / "study" / "env" / "lib" / "a.py")
            _touch(vault / "tmp" / "study" / "deps5" / "numpy-2.dist-info" / "RECORD")
            _touch(vault / "tmp" / "study" / "deps5" / "numpy" / "a.py")
            _touch(vault / "tmp" / "study" / "model.bin", "x" * 50)
            _touch(vault / "tmp" / "study" / "webkit" / "WebCore.framework" / "WebCore")
            _touch(vault / "library" / "talk.pdf", "x" * 50)
            _touch(vault / "tmp" / "mixed" / "tool-1.dist-info" / "RECORD")
            _touch(vault / "tmp" / "mixed" / "report.md")
            seen: list[str] = []
            with mock.patch.object(SN, "MAX_TMP_FILE", 20), \
                 mock.patch.object(SN, "_notify", seen.append):
                target = SN.run(vault, root / "home", root / "snaps", label="s1")
            study = target / "vault" / "tmp" / "study"
            self.assertTrue((study / "report.md").exists())
            self.assertEqual(list((study / "env").iterdir()), [])
            self.assertEqual(list((study / "deps5").iterdir()), [])
            self.assertFalse((study / "model.bin").exists())
            self.assertEqual(list((study / "webkit").iterdir()), [])
            self.assertTrue((target / "vault" / "tmp" / "mixed" / "report.md").exists())
            self.assertTrue(any("not backed up" in m for m in seen))
            self.assertIn("model.bin", (target / "skipped-large-files.txt").read_text())
            self.assertTrue((target / "vault" / "library" / "talk.pdf").exists())

    def test_reports_clones_and_installs_even_when_the_backup_is_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            vault = root / "vault"
            _touch(vault / ".git" / "HEAD")
            _touch(vault / "tmp" / "note.md")
            _touch(vault / "library" / "node_modules" / "x.js")
            seen: list[str] = []
            with mock.patch.object(SN, "_free_bytes", lambda p: SN.GB), \
                 mock.patch.object(SN, "_notify", seen.append):
                SN.run(vault, root / "home", root / "snaps", label="s1")
                self.assertFalse(any("clones" in m for m in seen))
                seen.clear()
                _touch(vault / "tmp" / "a" / "clone" / ".git" / "HEAD")
                _touch(vault / "tmp" / "a" / ".venv" / "pyvenv.cfg")
                _touch(vault / "tmp" / "a" / "app" / "node_modules" / "p" / "i.js")
                SN.run(vault, root / "home", root / "snaps", label="s2")
            self.assertIn("3 clones or installs", seen[0])

    def test_prunes_to_keep(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            _touch(root / "vault" / "a.md")
            dest = root / "snaps"
            for label in ["s1", "s2", "s3"]:
                SN.run(root / "vault", root / "home", dest, keep=2, label=label)
            self.assertEqual(sorted(p.name for p in dest.iterdir()), ["s2", "s3"])

    def test_same_size_edits_in_one_second_are_preserved(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            note = root / "vault/library/note.md"
            stamp = 1700000000100000000
            for label, text, ns in (("s1", "v1", stamp), ("s2", "v2", stamp + 100000000),
                                    ("s3", "v3", stamp + 100000000)):
                _touch(note, text)
                os.utime(note, ns=(ns, ns))
                SN.run(root / "vault", root / "home", root / "snaps", label=label)
            for i in range(1, 4):
                with self.subTest(version=i):
                    saved = root / f"snaps/s{i}/vault/library/note.md"
                    self.assertEqual(saved.read_text(), f"v{i}")

    def test_snapshot_cli_reports_skip_to_scheduler(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            _touch(root / "vault/note.md")
            code = """
import sys
from scripts.llmwiki import __main__ as cli
sn = cli._load("snapshot")
sn._free_bytes = lambda path: int(sys.argv[1]) * sn.GB
sn._notify = lambda message: print(message, file=sys.stderr)
raise SystemExit(cli.main(["snapshot"]))
"""
            for free in (1, 100):
                with self.subTest(free=free):
                    result = subprocess.run(
                        [sys.executable, "-c", code, str(free)], cwd=SCRIPT.parents[2],
                        env={**os.environ, "LLMWIKI_HOME": str(root / "home"),
                             "LLMWIKI_VAULT": str(root / "vault")},
                        capture_output=True, text=True,
                    )
                    if free == 1:
                        self.assertIn("skipped", result.stderr)
                        self.assertNotEqual(result.returncode, 0)
                        self.assertFalse(result.stdout.strip())
                        self.assertFalse((root / "home/snapshots").exists())
                    else:
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertTrue((Path(result.stdout.strip()) / "vault/note.md").is_file())

    def test_unchanged_files_share_storage_with_previous_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            vault = root / "vault"
            _touch(vault / "same.md", "same")
            _touch(vault / "edited.md", "v1")
            dest = root / "snaps"
            s1 = SN.run(vault, root / "home", dest, keep=5, label="s1")
            (vault / "edited.md").write_text("version two")
            s2 = SN.run(vault, root / "home", dest, keep=5, label="s2")
            self.assertEqual((s1 / "vault" / "same.md").stat().st_ino,
                             (s2 / "vault" / "same.md").stat().st_ino)
            self.assertNotEqual((s1 / "vault" / "edited.md").stat().st_ino,
                                (s2 / "vault" / "edited.md").stat().st_ino)
            self.assertEqual((s1 / "vault" / "edited.md").read_text(), "v1")
            self.assertEqual((s2 / "vault" / "edited.md").read_text(), "version two")

    def test_only_curated_ledger_and_authored_vault_material(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            home, vault = root / "home", root / "vault"
            for name in ("config.toml", "events.ndjson", "events.ndjson.gz", "bindings.ndjson",
                         "cwd.ndjson", "history.json", "state.json", "workspace-owner", "lessons.ndjson"):
                _touch(home / name)
            excluded = ["raw/feed/data.json", "raw/source.md", ".git/config", ".claude/settings.json",
                        "index.md", "log.md", "tmp/.cache/file", "AGENTS.md", "bases/view.base",
                        ".ui-re-continuation/session.lock", "tmp/study/downloads-1/web.pdf",
                        "tmp/study/raw/response.json", "tmp/2026-12-31-project-history.md",
                        "tmp/study/events.ndjson", "tmp/.ui-re-external-browse/state.json"]
            kept = ["career/cv.pdf", "tasks/T-001.md", "library/note.md", "tmp/experiment.csv",
                    "raw/example.patch", "raw/application-drafts.html", "records/notes.md"]
            for name in excluded + kept:
                _touch(vault / name)
            (vault / "alias").symlink_to(vault / "raw", target_is_directory=True)
            old = home / "snapshots" / "s1"
            _touch(old / "home/events.ndjson", "old")
            target = SN.run(vault, home, home / "snapshots", label="s2")
            self.assertEqual([p.name for p in (target / "home").iterdir()], ["lessons.ndjson"])
            self.assertEqual((old / "home/events.ndjson").read_text(), "old")
            for name in excluded + ["alias"]:
                self.assertFalse((target / "vault" / name).exists(), name)
                self.assertTrue((vault / name).exists(), name)
            for name in kept:
                self.assertEqual((target / "vault" / name).read_text(), "x")

    def test_session_digests_are_backed_up_and_linked_when_unchanged(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            home, vault = root / "home", root / "vault"
            _touch(vault / "records/notes.md")
            kept, changed = "digests/codex/2026-09/a.json.gz", "digests/codex/2026-09/b.json.gz"
            for name in (kept, changed, "digests/index.json.lock", "digests/x.1.tmp"):
                _touch(home / name)
            first = SN.run(vault, home, home / "snapshots", label="s1")
            _touch(home / changed, "longer")
            second = SN.run(vault, home, home / "snapshots", label="s2")
            self.assertEqual((first / "home" / kept).stat().st_ino, (second / "home" / kept).stat().st_ino)
            self.assertEqual((first / "home" / changed).read_text(), "x")
            self.assertEqual((second / "home" / changed).read_text(), "longer")
            self.assertEqual([p.name for p in (second / "home/digests").iterdir()], ["codex"])

    def test_generated_views_do_not_replace_human_sections(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            vault = root / "vault"
            for name, tag in [("projects/a.md", "timeline"), ("tasks/task.md", "progress"),
                              ("dashboard.md", "activity")]:
                block = f"<!-- GEN:{tag} -->\nprivate event\n<!-- /GEN:{tag} -->"
                _touch(vault / name, "decision\n" + block + "\nhandoff")
            _touch(vault / "projects/empty.md", "<!-- GEN:timeline -->\nexcluded\n<!-- /GEN:timeline -->")
            _touch(vault / "projects/broken.md", "decision\n<!-- GEN:timeline -->\nnotes")
            for label in ("s1", "s2"):
                target = SN.run(vault, root / "home", root / "backups", label=label)
                for name in ["projects/a.md", "tasks/task.md", "dashboard.md"]:
                    saved = (target / "vault" / name).read_text()
                    self.assertIn("decision", saved)
                    self.assertIn("handoff", saved)
                    self.assertNotIn("private event", saved)
                    self.assertIn("private event", (vault / name).read_text())
                self.assertFalse((target / "vault/projects/empty.md").exists())
                self.assertIn("notes", (target / "vault/projects/broken.md").read_text())

    def test_skips_and_warns_when_disk_is_nearly_full(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            _touch(root / "vault" / "a.md")
            seen: list[str] = []
            with mock.patch.object(SN, "_free_bytes", lambda p: SN.GB), \
                 mock.patch.object(SN, "_notify", seen.append):
                SN.run(root / "vault", root / "home", root / "snaps", label="s1")
            self.assertFalse((root / "snaps" / "s1").exists())
            self.assertIn("skipped", seen[0])

    def test_warns_when_a_night_stores_too_much(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            _touch(root / "vault" / "big.bin", "x" * 50)
            seen: list[str] = []
            with mock.patch.object(SN, "WARN_NEW_BYTES", 10), \
                 mock.patch.object(SN, "_free_bytes", lambda p: 100 * SN.GB), \
                 mock.patch.object(SN, "_notify", seen.append):
                SN.run(root / "vault", root / "home", root / "snaps", label="s1")
                self.assertTrue(any("new files" in m for m in seen))
                seen.clear()
                SN.run(root / "vault", root / "home", root / "snaps", label="s2")
                self.assertEqual(seen, [])  # unchanged file is linked, nothing new


if __name__ == "__main__":
    unittest.main()
