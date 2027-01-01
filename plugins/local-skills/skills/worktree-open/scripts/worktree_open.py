#!/usr/bin/env python3
"""Build code-server URLs for git worktrees or arbitrary folders."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote, urlsplit

LOCAL_FALLBACK = "http://127.0.0.1:8088"


def run(cmd: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(cmd, cwd=cwd, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except FileNotFoundError as exc:
        return subprocess.CompletedProcess(cmd, 127, "", str(exc))


def local_bind_base() -> str:
    cfg = Path.home() / ".config/code-server/config.yaml"
    addr = ""
    try:
        for line in cfg.read_text().splitlines():
            if line.startswith("bind-addr:"):
                addr = line.split(":", 1)[1].strip()
                break
    except FileNotFoundError:
        pass
    if addr.startswith("0.0.0.0:"):
        addr = "127.0.0.1:" + addr.split(":", 1)[1]
    return f"http://{addr}" if addr else LOCAL_FALLBACK


def base_url() -> str:
    explicit = os.environ.get("CODE_SERVER_BASE_URL", "").strip()
    if explicit:
        return explicit.rstrip("/")
    return local_bind_base().rstrip("/")


def git_root(path: Path) -> Path | None:
    result = run(["git", "rev-parse", "--show-toplevel"], cwd=path)
    if result.returncode == 0 and result.stdout.strip():
        return Path(result.stdout.strip()).resolve()
    return None


def parse_worktrees(root: Path) -> list[dict[str, str]]:
    result = run(["git", "worktree", "list", "--porcelain"], cwd=root)
    if result.returncode != 0:
        raise SystemExit(result.stderr.strip() or "git worktree list failed")
    records: list[dict[str, str]] = []
    cur: dict[str, str] = {}
    for line in result.stdout.splitlines():
        if not line:
            if cur:
                records.append(cur)
                cur = {}
            continue
        key, _, value = line.partition(" ")
        cur[key] = value or "true"
    if cur:
        records.append(cur)
    return [
        r for r in records
        if "worktree" in r and "bare" not in r and "prunable" not in r
        and Path(r["worktree"]).is_dir()
    ]


def folder_url(path: Path, base: str) -> str:
    return f"{base}/?folder={quote(str(path.resolve()), safe='')}"


def workspace_url(root: Path, base: str) -> str:
    records = parse_worktrees(root)
    if not records:
        raise SystemExit("no git worktrees found")
    folders = []
    for record in records:
        path = Path(record["worktree"]).resolve()
        branch = record.get("branch", "").removeprefix("refs/heads/") or "detached"
        folders.append({"name": f"{path.name} [{branch}]", "path": str(path)})
    cache_root = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "agent-worktrees"
    cache_root.mkdir(parents=True, exist_ok=True)
    first = Path(records[0]["worktree"]).resolve()
    ws = cache_root / f"{first.name}.worktrees.code-workspace"
    ws.write_text(json.dumps({"folders": folders, "settings": {"git.openRepositoryInParentFolders": "always"}}, indent=2))
    return f"{base}/?workspace={quote(str(ws), safe='')}"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", help="Folder (defaults to the current Git root or cwd)")
    parser.add_argument("--all", action="store_true", help="Build a multi-root workspace URL for all git worktrees")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--t3", action="store_true", help="Print T3 preview_open arguments for the local server")
    output.add_argument("--base", action="store_true", help="Print only the detected code-server base URL")
    args = parser.parse_args(argv)

    # The T3 client forwards a port on this environment, not an external URL.
    base = local_bind_base() if args.t3 else base_url()
    if args.t3:
        endpoint = urlsplit(base)
        try:
            port = endpoint.port
        except ValueError as exc:
            parser.error(str(exc))
        if endpoint.hostname not in {"127.0.0.1", "localhost", "::1"} or not port:
            parser.error("T3 requires a local code-server bind address and port")
    if args.base:
        print(base)
        return 0

    path = Path(args.path).expanduser().resolve() if args.path is not None else Path.cwd()
    if not path.is_dir():
        parser.error("expected an existing folder or checkout")
    if args.path is None:
        root = git_root(path)
        t3_home = Path(os.environ.get("T3CODE_HOME") or Path.home() / ".t3").expanduser()
        if root is None and (t3_home / "scratch").resolve() in path.parents:
            parser.error("T3 scratch has no Git checkout; pass the active checkout path explicitly")
        path = root or path
    if args.all:
        root = git_root(path)
        if root is None:
            raise SystemExit(f"not inside a git repo: {path}")
        url = workspace_url(root, base)
    else:
        url = folder_url(path, base)
    if args.t3:
        target = {"kind": "environment-port", "port": port, "path": url[len(base):]}
        print(json.dumps({"target": target, "reuseExistingTab": False}))
    else:
        print(url)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
