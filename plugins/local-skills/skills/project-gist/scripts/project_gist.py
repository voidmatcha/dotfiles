#!/usr/bin/env python3
"""Keep a project's working documents in one secret gist per repository.

The gist lives on the same host as the repository's origin remote, so a work
repository's notes stay on the work GitHub Enterprise instance and a personal
repository's notes stay on github.com. The helper never falls back to another
host or account: when gh is not logged in to the origin's host it stops.

The repository -> gist mapping is local state outside every checkout, keyed by
host and owner/repo, so all clones and worktrees of a repository share a gist.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

STATE_ENV = "PROJECT_GIST_HOME"
DEFAULT_STATE_DIR = Path.home() / ".local" / "share" / "project-gist"


class GistError(Exception):
    pass


def state_file() -> Path:
    base = Path(os.environ.get(STATE_ENV) or DEFAULT_STATE_DIR)
    return base / "gists.json"


def load_map() -> dict:
    path = state_file()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise GistError(f"mapping file is not valid JSON: {path} ({exc})") from exc
    return data if isinstance(data, dict) else {}


def save_map(data: dict) -> None:
    path = state_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".gists.", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, sort_keys=True)
        fh.write("\n")
    os.replace(tmp, path)


def run(cmd: list[str], *, stdin: str | None = None, check: bool = True) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, input=stdin, capture_output=True, text=True)
    if check and proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        raise GistError(f"{' '.join(cmd[:3])} failed: {detail}")
    return proc


REMOTE_PATTERNS = (
    re.compile(r"^(?:https?|ssh)://(?:[^@/]+@)?(?P<host>[^/:]+)(?::\d+)?/(?P<path>.+?)(?:\.git)?/?$"),
    re.compile(r"^(?:[^@]+@)?(?P<host>[^:/]+):(?P<path>[^/].+?)(?:\.git)?/?$"),
)


def parse_remote(url: str) -> tuple[str, str]:
    for pattern in REMOTE_PATTERNS:
        match = pattern.match(url.strip())
        if match:
            path = match.group("path").strip("/")
            if path.count("/") >= 1:
                return match.group("host").lower(), path
    raise GistError(f"cannot read host and owner/repo from origin remote: {url}")


def resolve_project(path: str, host_override: str | None) -> dict:
    top = run(["git", "-C", path, "rev-parse", "--show-toplevel"], check=False)
    if top.returncode != 0:
        raise GistError(f"not inside a git repository: {path}")
    origin = run(["git", "-C", top.stdout.strip(), "remote", "get-url", "origin"], check=False)
    if origin.returncode != 0:
        raise GistError("the repository has no origin remote; its host decides where the gist lives")
    host, repo = parse_remote(origin.stdout.strip())
    host = (host_override or host).lower()
    return {"host": host, "repo": repo, "key": f"{host}:{repo}", "root": top.stdout.strip()}


def require_login(host: str) -> None:
    status = run(["gh", "auth", "status", "--hostname", host], check=False)
    if status.returncode != 0:
        raise GistError(
            f"gh is not logged in to {host}; not falling back to another account. "
            f"Log in first: gh auth login --hostname {host}")


def gh_api(host: str, method: str, endpoint: str, body: dict | None = None) -> dict:
    cmd = ["gh", "api", "--hostname", host, "--method", method, endpoint]
    if body is not None:
        cmd += ["--input", "-"]
    proc = run(cmd, stdin=json.dumps(body) if body is not None else None, check=False)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        if "404" in detail or "Not Found" in detail:
            raise GistError(f"gist not found on {host}: {endpoint}")
        raise GistError(f"gh api {method} {endpoint} failed: {detail}")
    return json.loads(proc.stdout) if proc.stdout.strip() else {}


def read_files(paths: list[str], rename: str | None) -> dict[str, dict]:
    if rename and len(paths) != 1:
        raise GistError("--as renames exactly one file")
    files: dict[str, dict] = {}
    for raw in paths:
        path = Path(raw)
        if not path.is_file():
            raise GistError(f"not a file: {raw}")
        name = rename or path.name
        if "/" in name or name.startswith("."):
            raise GistError(f"gist file names are flat and visible: {name}")
        files[name] = {"content": path.read_text(encoding="utf-8")}
    return files


def cmd_status(args) -> dict:
    project = resolve_project(args.path, args.host)
    entry = load_map().get(project["key"])
    logged_in = run(["gh", "auth", "status", "--hostname", project["host"]], check=False).returncode == 0
    return {**project, "logged_in": logged_in, "gist": entry}


def cmd_put(args) -> dict:
    project = resolve_project(args.path, args.host)
    require_login(project["host"])
    files = read_files(args.files, args.rename)
    mapping = load_map()
    entry = mapping.get(project["key"])

    if entry and not args.create:
        gist = gh_api(project["host"], "PATCH", f"/gists/{entry['id']}", {"files": files})
        action = "updated"
    elif entry and args.create:
        raise GistError(f"{project['key']} already has gist {entry['url']}; drop --create to update it")
    elif not args.create:
        raise GistError(
            f"{project['key']} has no gist yet. Confirm with the user, then rerun with --create "
            f"(creates a secret gist on {project['host']})")
    else:
        description = args.desc or f"{project['repo']} working docs"
        gist = gh_api(project["host"], "POST", "/gists",
                      {"description": description, "public": False, "files": files})
        mapping[project["key"]] = {"id": gist["id"], "url": gist.get("html_url", "")}
        save_map(mapping)
        action = "created"

    return {"action": action, "key": project["key"], "id": gist.get("id"),
            "url": gist.get("html_url"), "files": sorted(files)}


def cmd_list(args) -> dict:
    project = resolve_project(args.path, args.host)
    entry = load_map().get(project["key"])
    if not entry:
        return {"key": project["key"], "gist": None, "files": []}
    require_login(project["host"])
    gist = gh_api(project["host"], "GET", f"/gists/{entry['id']}")
    return {"key": project["key"], "url": gist.get("html_url"),
            "files": sorted((gist.get("files") or {}).keys())}


def cmd_get(args) -> dict:
    project = resolve_project(args.path, args.host)
    entry = load_map().get(project["key"])
    if not entry:
        raise GistError(f"{project['key']} has no gist yet")
    require_login(project["host"])
    gist = gh_api(project["host"], "GET", f"/gists/{entry['id']}")
    file = (gist.get("files") or {}).get(args.name)
    if not file:
        raise GistError(f"{args.name} is not in {entry['url']}")
    if file.get("truncated"):
        raise GistError(f"{args.name} is too large for the API response; open {entry['url']}")
    return {"name": args.name, "content": file.get("content", "")}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--path", default=".", help="any path inside the repository (default: cwd)")
    parser.add_argument("--host", help="override the gh host taken from the origin remote")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("status", help="show the repository key, host, login, and mapped gist")
    put = sub.add_parser("put", help="add or update files in the project's gist")
    put.add_argument("files", nargs="+")
    put.add_argument("--as", dest="rename", help="gist file name for a single file")
    put.add_argument("--create", action="store_true",
                     help="create the secret gist; only after the user confirmed")
    put.add_argument("--desc", help="description for a new gist")
    sub.add_parser("list", help="list the files in the project's gist")
    get = sub.add_parser("get", help="print one file from the project's gist")
    get.add_argument("name")

    args = parser.parse_args(argv)
    handler = {"status": cmd_status, "put": cmd_put, "list": cmd_list, "get": cmd_get}[args.command]
    try:
        result = handler(args)
    except GistError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1
    if args.command == "get":
        sys.stdout.write(result["content"])
    else:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
