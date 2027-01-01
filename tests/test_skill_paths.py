import contextlib
import io
import json
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

SKILLS = Path(__file__).resolve().parents[1] / "plugins/local-skills/skills"


class SkillPathTests(unittest.TestCase):
    def test_job_history_in_explicit_vault(self):
        main = runpy.run_path(str(SKILLS / "job-watch/scripts/check.py"))["main"]
        with tempfile.TemporaryDirectory() as root, contextlib.redirect_stdout(io.StringIO()):
            vault = Path(root)
            note = vault / "jobs/example.md"
            note.parent.mkdir()
            note.write_text("---\ntype: job\ntitle: Example\ncompany: Example\nstatus: watching\n"
                            "track: sample\nsource: https://example.invalid/\nsource_kind: direct\n"
                            "checked: 2026-01-01\n---\nKeep my notes\n")
            snapshots = vault / "library/jobs/example"

            def check(body, *args):
                with patch.object(sys, "argv", ["check.py", "--vault", root, *args]), \
                        patch.dict(main.__globals__, fetch=lambda _: (body, "ok")):
                    self.assertEqual(main(), 0)

            check("a" * 810)
            first = next(snapshots.glob("*.md"))
            old = first.read_bytes()
            check("b" * 810, "--dry-run")
            self.assertEqual(list(snapshots.glob("*.md")), [first])
            check("b" * 810)
            check("b" * 810)
            self.assertEqual(first.read_bytes(), old)
            files = list(snapshots.glob("*.md"))
            self.assertEqual(len(files), 2)
            self.assertTrue(any("b" * 810 in f.read_text() for f in files))
            for f in files:
                self.assertEqual(note.read_text().count(f"[[library/jobs/example/{f.stem}|"), 1)
            self.assertIn("Keep my notes", note.read_text())

    def test_default_worktree_and_explicit_subfolder(self):
        helper = SKILLS / "worktree-open/scripts/worktree_open.py"
        with tempfile.TemporaryDirectory() as root:
            repo = Path(root).resolve()
            subprocess.run(["git", "init", "-q", root], check=True)
            child = repo / "sub folder"
            child.mkdir()

            def folder(*args):
                output = subprocess.check_output([sys.executable, helper, *args], cwd=child, text=True)
                return parse_qs(urlsplit(output.strip()).query)["folder"][0]

            self.assertEqual(folder("."), str(child))
            self.assertEqual(folder(), str(repo))

    def test_t3_editor_uses_local_port_and_encoded_target(self):
        helper = SKILLS / "worktree-open/scripts/worktree_open.py"
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            cfg = home / ".config/code-server/config.yaml"
            cfg.parent.mkdir(parents=True)
            cfg.write_text("bind-addr: 127.0.0.1:9091\n")
            repo = home / "한글 & #50% + demo"
            repo.mkdir()
            subprocess.run(["git", "init", "-q", repo], check=True)
            env = dict(os.environ, HOME=str(home), XDG_CACHE_HOME=str(home / "cache"),
                       CODE_SERVER_BASE_URL="https://editor.example.invalid")

            def invoke(*args):
                return subprocess.run([sys.executable, helper, "--t3", *args], cwd=home,
                                      env=env, text=True, capture_output=True)

            for option, key in [([], "folder"), (["--all"], "workspace")]:
                result = invoke(*option, repo)
                self.assertEqual(result.returncode, 0, result.stderr)
                request = json.loads(result.stdout)
                self.assertFalse(request["reuseExistingTab"])
                target = request["target"]
                self.assertEqual(target["port"], 9091)
                self.assertEqual(target["kind"], "environment-port")
                query = urlsplit(target["path"])
                self.assertEqual(query.path, "/")
                self.assertFalse(query.fragment)
                path = Path(parse_qs(query.query)[key][0])
                if option:
                    self.assertEqual(json.loads(path.read_text())["folders"][0]["path"], str(repo))
                else:
                    self.assertEqual(path, repo)
            cfg.write_text("bind-addr: host.example.invalid:1234\n")
            self.assertNotEqual(invoke(repo).returncode, 0)

    def test_implicit_scratch_is_not_a_worktree(self):
        helper = SKILLS / "worktree-open/scripts/worktree_open.py"
        with tempfile.TemporaryDirectory() as tmp:
            scratch = Path(tmp) / ".t3/scratch/test"
            scratch.mkdir(parents=True)
            env = dict(os.environ, HOME=tmp, T3CODE_HOME=str(Path(tmp) / ".t3"))
            result = subprocess.run([sys.executable, helper], cwd=scratch, env=env,
                                    text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("checkout", result.stderr)
            self.assertFalse(result.stdout)
