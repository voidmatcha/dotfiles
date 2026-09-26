import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
HELPER = REPO / "plugins/local-skills/skills/project-gist/scripts/project_gist.py"

FAKE_GH = textwrap.dedent("""\
    #!/usr/bin/env python3
    import json, os, sys
    from pathlib import Path
    args = sys.argv[1:]
    log = Path(os.environ["FAKE_GH_LOG"])
    host = args[args.index("--hostname") + 1] if "--hostname" in args else "github.com"
    if args[:2] == ["auth", "status"]:
        sys.exit(0 if host in os.environ.get("FAKE_GH_HOSTS", "").split(",") else 1)
    if args[0] == "api":
        method = args[args.index("--method") + 1]
        endpoint = [a for a in args[1:] if a.startswith("/")][0]
        body = json.loads(sys.stdin.read()) if "--input" in args else None
        with log.open("a") as fh:
            fh.write(json.dumps({"host": host, "method": method, "endpoint": endpoint, "body": body}) + "\\n")
        if method == "POST":
            print(json.dumps({"id": "g1", "html_url": f"https://{host}/gist/g1", "files": body["files"]}))
        elif method == "PATCH":
            print(json.dumps({"id": endpoint.rsplit("/", 1)[1], "html_url": f"https://{host}/gist/g1"}))
        else:
            print(json.dumps({"id": "g1", "html_url": f"https://{host}/gist/g1",
                              "files": {"plan.md": {"content": "hello", "truncated": False}}}))
        sys.exit(0)
    sys.exit(2)
""")


class ProjectGistTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        (bin_dir / "gh").write_text(FAKE_GH)
        (bin_dir / "gh").chmod(0o755)
        self.log = self.root / "gh.log"
        self.env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}",
                    "FAKE_GH_LOG": str(self.log), "FAKE_GH_HOSTS": "github.com,oss.example.com",
                    "PROJECT_GIST_HOME": str(self.root / "state")}
        self.repo = self.root / "repo"
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        self.doc = self.root / "plan.md"
        self.doc.write_text("# plan\n")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def remote(self, url: str) -> None:
        subprocess.run(["git", "-C", str(self.repo), "remote", "add", "origin", url], check=True)

    def helper(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(HELPER), "--path", str(self.repo), *args],
                              capture_output=True, text=True, env=self.env, cwd=self.root)

    def calls(self) -> list[dict]:
        return [json.loads(l) for l in self.log.read_text().splitlines()] if self.log.exists() else []

    def test_first_put_requires_create_then_updates_in_place(self) -> None:
        self.remote("git@github.com:me/tool.git")
        refused = self.helper("put", str(self.doc))
        self.assertEqual(refused.returncode, 1)
        self.assertIn("--create", refused.stderr)
        self.assertEqual(self.calls(), [])

        created = self.helper("put", str(self.doc), "--create")
        self.assertEqual(created.returncode, 0, created.stderr)
        self.assertEqual(json.loads(created.stdout)["action"], "created")
        post = self.calls()[0]
        self.assertEqual((post["method"], post["endpoint"]), ("POST", "/gists"))
        self.assertFalse(post["body"]["public"])
        self.assertEqual(post["body"]["files"], {"plan.md": {"content": "# plan\n"}})

        updated = self.helper("put", str(self.doc), "--as", "status.md")
        self.assertEqual(json.loads(updated.stdout)["action"], "updated")
        patch = self.calls()[-1]
        self.assertEqual((patch["method"], patch["endpoint"]), ("PATCH", "/gists/g1"))
        self.assertIn("status.md", patch["body"]["files"])

        again = self.helper("put", str(self.doc), "--create")
        self.assertEqual(again.returncode, 1)
        self.assertIn("already has gist", again.stderr)

    def test_work_remote_uses_its_own_host(self) -> None:
        self.remote("https://oss.example.com/team/service.git")
        result = self.helper("put", str(self.doc), "--create")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.calls()[0]["host"], "oss.example.com")
        state = json.loads((self.root / "state/gists.json").read_text())
        self.assertIn("oss.example.com:team/service", state)

    def test_missing_login_fails_closed_without_api_calls(self) -> None:
        self.remote("ssh://git@ghe.example.org/team/app.git")
        result = self.helper("put", str(self.doc), "--create")
        self.assertEqual(result.returncode, 1)
        self.assertIn("gh auth login --hostname ghe.example.org", result.stderr)
        self.assertEqual(self.calls(), [])

    def test_no_origin_is_refused(self) -> None:
        result = self.helper("status")
        self.assertEqual(result.returncode, 1)
        self.assertIn("no origin remote", result.stderr)

    def test_dotfile_names_are_refused(self) -> None:
        self.remote("git@github.com:me/tool.git")
        secret = self.root / ".env"
        secret.write_text("TOKEN=x\n")
        result = self.helper("put", str(secret), "--create")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(self.calls(), [])

    def test_get_prints_the_file(self) -> None:
        self.remote("git@github.com:me/tool.git")
        self.helper("put", str(self.doc), "--create")
        result = self.helper("get", "plan.md")
        self.assertEqual(result.stdout, "hello")

    def test_remote_parsing(self) -> None:
        sys.path.insert(0, str(HELPER.parent))
        import project_gist as PG
        cases = {
            "git@github.com:me/tool.git": ("github.com", "me/tool"),
            "https://oss.example.com/team/service": ("oss.example.com", "team/service"),
            "ssh://git@oss.example.com:2222/team/x.git": ("oss.example.com", "team/x"),
        }
        for url, expected in cases.items():
            self.assertEqual(PG.parse_remote(url), expected, url)


if __name__ == "__main__":
    unittest.main()
