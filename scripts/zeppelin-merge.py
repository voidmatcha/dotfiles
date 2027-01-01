#!/usr/bin/env -S python3 -I
"""Run the Apache Zeppelin merger without exporting a Jira token to Git."""
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from types import ModuleType

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import personal_secrets

JIRA_API = "https://issues.apache.org/jira/rest/api/2"


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout.strip()


def load_merger():
    try:
        root = Path(git("rev-parse", "--show-toplevel"))
        upstream = next((name for name in git("remote").splitlines() if re.fullmatch(
            r"(?:https://github.com/|git@github.com:|ssh://git@github.com/)apache/zeppelin(?:\.git)?",
            git("remote", "get-url", name))), None)
        if not upstream:
            raise SystemExit("Run inside the Apache Zeppelin checkout.")
        os.chdir(root)
        # Use the upstream copy even on a PR branch. Do not execute checkout edits with a token.
        source = git("show", f"refs/remotes/{upstream}/master:dev/merge_pr.py")
    except subprocess.CalledProcessError:
        raise SystemExit("Fetch Apache Zeppelin master before running zeppelin-merge.") from None
    merger = ModuleType("zeppelin_merger")
    exec(compile(source, "dev/merge_pr.py", "exec"), merger.__dict__)
    if merger.JIRA_API_BASE != JIRA_API:
        raise SystemExit("Unexpected Jira endpoint.")
    return merger


def verify_jira(token):
    """Check identity before any PR changes. Never follow redirects with the token."""
    conn = http.client.HTTPSConnection("issues.apache.org", timeout=20)
    try:
        conn.request("GET", "/jira/rest/api/2/myself",
                     headers={"Authorization": "Bearer " + token, "Accept": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise SystemExit(f"Apache Jira HTTP {response.status}. Merge not started.")
        identity = json.loads(response.read())
        if not isinstance(identity, dict) or not identity.get("name"):
            raise SystemExit("No authenticated Apache Jira identity. Merge not started.")
    except (OSError, http.client.HTTPException, ValueError):
        raise SystemExit("Cannot verify Apache Jira identity. Merge not started.") from None
    finally:
        conn.close()


def run(merger):
    class ScopedMerge(merger.MergePR):
        def __init__(self, args):
            if args.jira_token:
                raise SystemExit("Use the Bitwarden binding instead of --jira-token.")
            if args.resolve_jira:
                try:
                    args.jira_token = personal_secrets.lookup("ZEPPELIN_JIRA_ACCESS_TOKEN")
                except Exception:
                    raise SystemExit("Zeppelin Jira unavailable. Check Bitwarden enrollment.") from None
                verify_jira(args.jira_token)
            super().__init__(args)

    merger.MergePR = ScopedMerge
    merger.main()


if __name__ == "__main__":
    os.environ.pop("ZEPPELIN_JIRA_ACCESS_TOKEN", None)
    os.environ.pop("JIRA_ACCESS_TOKEN", None)
    os.environ.pop("BWS_ACCESS_TOKEN", None)
    run(load_merger())
