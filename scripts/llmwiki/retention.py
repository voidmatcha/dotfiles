"""Keep session digests for the long term and list originals that are safe to remove.

Nothing here deletes, moves or rewrites a session file. `candidates` only
writes a manifest. Digests are private, stay under LLMWIKI_HOME and never enter
the vault or this repository.
"""
from __future__ import annotations

import contextlib
import gzip
import hashlib
import json
import os
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

from scripts.llmwiki import config, digest, evidence, store, tasks

CLAUDE_ROOT = Path.home() / ".claude" / "projects"
CODEX_ROOT = Path.home() / ".codex" / "sessions"
QUIET_SECONDS = 600
AGENTSVIEW = Path.home() / ".agentsview" / "sessions.db"
WORKSPACE = Path.home() / ".local/share/agent-workspace/workspace.db"
RAW_DAYS = 90
# claude-mem's own model calls. What they produced is already in events.ndjson.
OBSERVER = "observer-sessions"
OPEN = {"doing", "queued", "blocked", "review", "partial"}


def folder(home: Path) -> Path:
    return home / "digests"


def load_index(home: Path) -> dict[str, dict]:
    path = folder(home) / "index.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _write(path: Path, data: bytes) -> None:
    """Replace atomically, and leave identical files alone so backups can link them."""
    if path.exists() and path.read_bytes() == data:
        return
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)
    os.replace(tmp, path)


def read_digest(path: Path) -> dict:
    return json.loads(gzip.decompress(path.read_bytes()))


def _connect(path: Path) -> sqlite3.Connection:
    uri = f"{path.as_uri()}?mode=ro"
    db = sqlite3.connect(uri, uri=True, timeout=30)
    try:
        db.execute("PRAGMA schema_version").fetchone()
    except sqlite3.OperationalError as exc:
        db.close()
        # A stopped WAL archive can lack the sidecars needed for read-only
        # access. Never ignore a live WAL or an unfinished transaction.
        if (path != AGENTSVIEW or "unable to open database file" not in str(exc)
                or any(Path(f"{path}-{suffix}").exists() for suffix in ("wal", "shm", "journal"))):
            raise
        return sqlite3.connect(uri + "&immutable=1", uri=True, timeout=30)
    return db


# --- verification ----------------------------------------------------------
# A second reading of the source that shares only redact() with the extractor.
# It looks at raw records without the reader, so a reader that stops
# recognising a format shows up as missing items instead of an empty digest.

_TAGGED = re.compile(r"<([a-zA-Z][\w-]*)[^>]*>.*?</\1>", re.S)
_RAW_COMMIT = re.compile(r"^\[[\w./-]+(?: \([\w -]+\))? ([0-9a-f]{7,40})\] ", re.M)
_RAW_PATCH = re.compile(r"\*\*\* (?:Add|Update|Delete) File: ([^\n\\\"]+)")


def _flat(text: str) -> str:
    return " ".join(text.split())


def _probe(text: str) -> str:
    return _flat(digest.redact(text))[:120]


def _dict(value) -> dict:
    return value if isinstance(value, dict) else {}


def _ask(want: dict, n: int, text: str) -> None:
    """Text that is nothing but tagged blocks was added by the harness."""
    idle = len(text) < 1000 and '"idle_notification"' in text
    if not idle and (bare := _probe(_TAGGED.sub("", text))):
        want["requests"].setdefault((bare, _probe(text)), n)


def _texts(content) -> list[str]:
    if isinstance(content, str):
        return [content]
    return [b["text"] for b in content or [] if isinstance(b, dict) and isinstance(b.get("text"), str)
            and b.get("type") != "tool_result"]


def _expected(path: Path, harness: str) -> dict[str, dict]:
    want: dict[str, dict] = {"requests": {}, "files": {}, "commits": {}, "final": {}}
    final = (0, "")
    with path.open("rb") as fh:
        for n, line in enumerate(fh, 1):
            if not (b'"user' in line or b'"assistant"' in line or b"queued_command" in line or b"UserMessage" in line
                    or b"AgentMessage" in line or b"File: " in line or b'"changes"' in line or b"git" in line):
                continue
            try:
                row = json.loads(line.decode("utf-8", "replace"))
            except ValueError:
                continue
            if not isinstance(row, dict):
                continue
            asked: list[str] = []
            if harness == "claude":
                message = row.get("message") if row.get("type") in ("user", "assistant") else None
                content = message.get("content") if isinstance(message, dict) else None
                if row.get("type") == "user" and not row.get("isMeta"):
                    asked = _texts(content)
                    for block in content if isinstance(content, list) else []:
                        if isinstance(block, dict) and block.get("type") == "tool_result":
                            for text in _texts(block.get("content")):
                                for sha in _RAW_COMMIT.findall(text):
                                    want["commits"].setdefault(sha, n)
                elif row.get("type") == "assistant":
                    if text := "\n".join(_texts(content)).strip():
                        final = n, text
                    for block in content if isinstance(content, list) else []:
                        args = block.get("input") if isinstance(block, dict) else None
                        if isinstance(args, dict) and block.get("name") in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
                            if target := args.get("file_path") or args.get("notebook_path"):
                                want["files"].setdefault(target, n)
                elif (row.get("attachment") or {}).get("type") == "queued_command":
                    if row["attachment"].get("commandMode") in (None, "prompt"):
                        asked = _texts(row["attachment"].get("prompt"))
            else:
                p = _dict(row.get("payload"))
                item = _dict(p.get("item"))
                if p.get("type") == "user_message":
                    asked = [p.get("message") or ""]
                elif item.get("type") == "UserMessage":
                    asked = ["\n".join(_texts(item.get("content")))]
                elif p.get("type") == "agent_message" and row.get("type") == "event_msg":
                    final = n, p.get("message") or final[1]
                elif item.get("type") == "AgentMessage" or (
                        row.get("type") == "response_item" and p.get("role") == "assistant"):
                    final = n, "\n".join(_texts(item.get("content") or p.get("content"))).strip() or final[1]
                if p.get("success", True):
                    for target in (p.get("changes") or item.get("changes") or {}):
                        want["files"].setdefault(target, n)
                if p.get("type") in ("custom_tool_call", "function_call") and p.get("name") != "exec":
                    for target in _RAW_PATCH.findall(p.get("input") or p.get("arguments") or ""):
                        want["files"].setdefault(target.strip(), n)
                if item.get("type") == "CommandExecution" and "git" in str(item.get("command")):
                    for sha in _RAW_COMMIT.findall(item.get("aggregated_output") or ""):
                        want["commits"].setdefault(sha, n)
            for text in asked:
                _ask(want, n, text)
    if probe := _probe(final[1]):
        want["final"][probe] = final[0]
    return want


def _expected_archive(db, session_id: str) -> dict[str, dict]:
    want: dict[str, dict] = {"requests": {}, "files": {}, "commits": {}, "final": {}}
    for n, role, text in db.execute("SELECT ordinal, role, content FROM messages WHERE session_id=? AND is_system=0 "
                                    "AND content<>'' ORDER BY ordinal", (session_id,)):
        if role == "user":
            _ask(want, n, text)
        elif probe := _probe(text):
            want["final"] = {probe: n}
    for target, in db.execute("SELECT DISTINCT file_path FROM tool_calls WHERE session_id=? AND file_path<>'' "
                              "AND tool_name IN ('Edit','Write','MultiEdit','NotebookEdit')", (session_id,)):
        want["files"][target] = 0
    return want


def missing(want: dict, made: dict) -> dict[str, list]:
    """Items the second reading found that the digest does not hold, with lines."""
    asked = _flat("\n".join(r["text"] for r in made["requests"] + made["summaries"]))
    said = _flat("\n".join(r["text"] for r in made["outcomes"] + made["summaries"]))
    shas = {c["sha"] for c in made["commits"]}
    lost = {
        "requests": [n for (bare, whole), n in want["requests"].items()
                     if bare not in asked and whole not in asked
                     and not bare.startswith(digest._INJECTED)],
        "files": [n for target, n in want["files"].items() if target not in made["files"]],
        "commits": [n for sha, n in want["commits"].items() if sha not in shas],
        "final": [n for probe, n in want["final"].items() if probe not in said],
    }
    return {k: v for k, v in lost.items() if v}


# --- build -----------------------------------------------------------------

def _name(stem: str, scope: str) -> str:
    return f"{re.sub(r'[^A-Za-z0-9._-]+', '-', stem)}-{hashlib.sha1(scope.encode()).hexdigest()[:8]}"


def _process(job: dict) -> dict:
    """Digest and verify one session in a worker. Returns its index record."""
    try:
        return _digest_one(job)
    except Exception as exc:  # one odd session must not stop the others
        return {"key": job["key"], "error": f"{type(exc).__name__}: {exc}"[:200]}


def _digest_one(job: dict) -> dict:
    record = {"key": job["key"], "harness": job["harness"], "source": job["source"], "stamp": job["stamp"],
              "schema": digest.SCHEMA}
    if job.get("archive"):
        with contextlib.closing(_connect(Path(job["archive"]))) as db:
            made = digest.digest(digest.agentsview_entries(db, job["session"]))
            want = _expected_archive(db, job["session"])
        origin = {"kind": "agentsview", "id": job["session"], "path": job["source"]}
    else:
        path = Path(job["source"])
        sha = evidence.digest(path)
        reader = digest.claude_entries if job["harness"] == "claude" else digest.codex_entries
        made = digest.digest(reader(path))
        want = _expected(path, job["harness"])
        now = path.stat()
        if [now.st_size, now.st_mtime_ns] != job["stamp"]:
            return {"key": job["key"], "changed": True}
        origin = {"kind": "file", "path": job["source"], "size": now.st_size, "mtime_ns": now.st_mtime_ns,
                  "sha256": sha}
        record["sha256"] = sha
        if job["harness"] == "claude" and "/subagents/" in job["source"] and made:
            made["role"], made["parent"] = "subagent", made["parent"] or path.parts[path.parts.index("subagents") - 1]
            made["preferences"] = []
            made["importance"], made["reasons"] = digest.classify(made)
    if made is None:
        # Nothing was said. Any item the second reading still sees is a reader gap.
        return {**record, "empty": True, "missing": {k: list(v.values()) for k, v in want.items() if v}}
    made["session_id"] = made["session_id"] or job["session"]
    made = {**made, "harness": job["harness"], "project": _project(job["home"], made["cwd"]), "source": origin}
    target = folder(Path(job["home"])) / job["harness"] / (made["started"][:7] or "undated") / f"{job['name']}.json.gz"
    if target.exists():
        old = read_digest(target)
        if old["counts"].get("human", 0) > made["counts"].get("human", 0) and old["schema"] == digest.SCHEMA:
            # The source lost content. The earlier digest is now the better record.
            return {**record, "shrunk": True, "digest": str(target.relative_to(job["home"]))}
    _write(target, gzip.compress(json.dumps(made, ensure_ascii=False, sort_keys=True).encode(), 6, mtime=0))
    return {**record, "digest": str(target.relative_to(job["home"])), "missing": missing(want, made),
            **{k: made[k] for k in ("session_id", "parent", "role", "project", "importance", "started", "ended")},
            "truncated": sum("truncated" in r and "by" not in r for r in made["requests"]) if made["role"] == "user" else 0,
            "dropped": sum(made["dropped"].values()) if made["role"] == "user" else 0,
            "bad_lines": made["counts"].get("bad_lines", 0)}


@lru_cache(None)
def _config(home: str):
    return config.load(Path(home))


@lru_cache(None)
def _project(home: str, cwd: str) -> str:
    cfg = _config(home)
    return cfg.project_id(config.project_from_cwd(cwd, cfg)) if cwd else config.UNFILED


def _jobs(home: Path, claude_root: Path, codex_root: Path, archive: Path | None) -> list[dict]:
    jobs = []
    now = time.time()
    for harness, root in (("claude", claude_root), ("codex", codex_root)):
        for path in sorted(root.rglob("*.jsonl")) if root.exists() else []:
            try:
                st = path.lstat()
            except OSError:
                continue
            if not stat.S_ISREG(st.st_mode) or now - st.st_mtime < QUIET_SECONDS:
                continue
            # Codex moves a file when a thread is archived, but its name is unique.
            scope = str(path.relative_to(root)) if harness == "claude" else path.name
            name = _name(path.stem, scope)
            jobs.append({"key": f"{harness}:{name}", "name": name, "harness": harness, "session": path.stem,
                         "source": str(path), "stamp": [st.st_size, st.st_mtime_ns], "home": str(home)})
    if archive and archive.exists():
        with contextlib.closing(_connect(archive)) as db:
            for sid, agent, path, *stamp in db.execute(
                    "SELECT id, agent, file_path, message_count, ended_at FROM sessions "
                    "WHERE agent IN ('claude','codex') AND message_count>0 AND deleted_at IS NULL"):
                if not path or OBSERVER in path or Path(path).exists():
                    continue
                name = _name(sid, f"agentsview:{sid}")
                jobs.append({"key": f"{agent}:{name}", "name": name, "harness": agent, "session": sid, "source": path,
                             "stamp": stamp, "home": str(home), "archive": str(archive)})
    return jobs


def build(home: Path, claude_root: Path = CLAUDE_ROOT, codex_root: Path = CODEX_ROOT,
          archive: Path | None = AGENTSVIEW, workers: int | None = None, force: bool = False) -> dict:
    """Digest every new or changed session. Rerunning without changes does nothing."""
    base = folder(home)
    base.mkdir(parents=True, exist_ok=True, mode=0o700)
    with store.lock_file(base / "index.json", blocking=False) as acquired:
        if not acquired:
            return {"locked": True}
        index = load_index(home)
        jobs = _jobs(home, claude_root, codex_root, archive)
        todo = [j for j in jobs if force or (old := index.get(j["key"])) is None or old.get("stamp") != j["stamp"]
                or old.get("schema") != digest.SCHEMA or ("digest" in old and not (home / old["digest"]).exists())]
        tally: Counter = Counter(seen=len(jobs), unchanged=len(jobs) - len(todo))
        # Largest first, so one huge transcript does not run alone at the end.
        todo.sort(key=lambda j: j["stamp"][0] or 0, reverse=True)
        workers = workers or max(1, min(6, (os.cpu_count() or 2) - 2))
        with (ProcessPoolExecutor(workers) if workers > 1 and len(todo) > 8
              else contextlib.nullcontext()) as pool:
            for record in pool.map(_process, todo, chunksize=4) if pool else map(_process, todo):
                key = record.pop("key")
                if record.get("changed"):
                    tally["changed_while_reading"] += 1
                elif "error" in record:
                    tally["errors"] += 1
                    print(f"digest: skipped {key}: {record['error']}", file=sys.stderr)
                else:
                    index[key] = record
                    tally["empty" if record.get("empty") else "shrunk" if record.get("shrunk") else "digested"] += 1
                    tally["incomplete"] += bool(record.get("missing"))
        # Records of vanished sources stay: their digest may be all that is left.
        _write(base / "index.json", json.dumps(index, ensure_ascii=False, sort_keys=True).encode())
        return dict(tally)


# --- cleanup candidates ----------------------------------------------------

def _open_sessions(home: Path, workspace: Path) -> set[str]:
    """Sessions tied to unfinished work in either task tracker."""
    found = set()
    vault = config.vault(home)
    for row in store.read_json(home / "bindings.ndjson")[0]:
        try:
            status = tasks.read_task(vault, row["task_id"])[1].get("status") if row.get("task_id") else None
        except (ValueError, OSError):
            status = "doing"  # unknown state: keep
        if status in OPEN:
            found.add(row["session_id"])
    if workspace.exists():
        with contextlib.closing(_connect(workspace)) as db:
            marks = ",".join("?" * len(OPEN))
            found |= {s for s, in db.execute(
                f"SELECT session FROM session_tasks JOIN tasks ON tasks.id=task WHERE pending OR status IN ({marks})",
                sorted(OPEN))}
    return found


def _archived(archive: Path) -> dict[str, tuple[int, int]]:
    """Path -> (file size AgentsView last read, its message count)."""
    if not archive.exists():
        return {}
    with contextlib.closing(_connect(archive)) as db:
        return {p: (size or 0, count) for p, size, count in db.execute(
            "SELECT file_path, MAX(file_size), SUM(message_count) FROM sessions "
            "WHERE file_path<>'' AND deleted_at IS NULL GROUP BY file_path")}


def candidates(home: Path, days: int = RAW_DAYS, archive: Path = AGENTSVIEW, workspace: Path = WORKSPACE) -> dict:
    """Sort originals into removable and kept, with the reason for every kept one."""
    index = load_index(home)
    cutoff = time.time() - days * 86400
    busy, copies = _open_sessions(home, workspace), _archived(archive)
    snapshots = sorted(p for p in (home / "snapshots").glob("*") if (p / "home/digests").is_dir())
    backup = snapshots[-1] / "home" if snapshots else None
    files = {k: r for k, r in index.items() if "sha256" in r and Path(r["source"]).exists()}
    # One recent member keeps the whole family: resuming a parent needs its children.
    active = set()
    for r in files.values():
        if r["stamp"][1] / 1e9 > cutoff:
            active |= {r.get("session_id"), r.get("parent")} - {None, ""}
    ready, kept = [], Counter()
    kept_bytes: Counter = Counter()
    for key, r in sorted(files.items()):
        st = Path(r["source"]).stat()
        family = {r.get("session_id"), r.get("parent")} - {None, ""}
        copy = copies.get(r["source"])
        reason = next((name for name, hit in (
            ("recent", st.st_mtime > cutoff),
            ("digest-outdated", [st.st_size, st.st_mtime_ns] != r["stamp"] or r["schema"] != digest.SCHEMA),
            ("digest-incomplete", bool(r.get("missing")) or r.get("shrunk")),
            ("request-truncated", r.get("truncated")),
            ("items-dropped", r.get("dropped")),
            ("unreadable-lines", r.get("bad_lines")),
            ("open-task", family & busy),
            ("active-family", family & active),
            ("no-agentsview-copy", not r.get("empty") and (not copy or not copy[1] or copy[0] != st.st_size)),
            ("digest-not-backed-up", not r.get("empty") and not (
                backup and (backup / r["digest"]).is_file()
                and (backup / r["digest"]).read_bytes() == (home / r["digest"]).read_bytes())),
        ) if hit), None)
        if reason:
            kept[reason] += 1
            kept_bytes[reason] += st.st_size
        else:
            ready.append({"path": r["source"], "size": st.st_size, "mtime_ns": st.st_mtime_ns, "sha256": r["sha256"],
                          "digest": r.get("digest"), "importance": r.get("importance", "empty"),
                          "role": r.get("role", "empty"), "project": r.get("project", "")})
    groups: dict[str, dict] = {}
    for item in ready:
        group = groups.setdefault(f"{item['importance']}/{item['role']}", {"files": 0, "bytes": 0})
        group["files"] += 1
        group["bytes"] += item["size"]
    report = {"created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "days": days,
              "note": "후보 목록일 뿐이며 삭제는 사용자 확인 후 별도로 한다. 삭제 직전에 sha256 을 다시 대조한다.",
              "backup": str(backup) if backup else "", "files": len(ready), "bytes": sum(i["size"] for i in ready),
              "groups": groups, "kept": {k: {"files": n, "bytes": kept_bytes[k]} for k, n in kept.most_common()},
              "candidates": ready}
    target = home / "retention" / f"candidates-{time.strftime('%Y%m%d')}.json"
    _write(target, json.dumps(report, ensure_ascii=False, indent=1).encode())
    return {**{k: v for k, v in report.items() if k != "candidates"}, "manifest": str(target)}


# --- AgentsView as the second copy -----------------------------------------

AGENTSVIEW_BIN = Path("/Applications/AgentsView.app/Contents/MacOS/agentsview")
START_FREE, STOP_FREE = 5_000_000_000, 3_000_000_000
SYNC_SECONDS = 2 * 3600


def sync_archive(binary: Path | None = None, limit: float = SYNC_SECONDS, poll: float = 15) -> tuple[bool, str]:
    """Bring AgentsView up to date, so it can stand in for a lost original.

    An app upgrade can trigger a rebuild that runs for hours and needs room for
    a second database. Stop it before it fills the disk or blocks the next
    night. SQLite rolls an interrupted write back.
    """
    found = binary or next((p for p in (AGENTSVIEW_BIN, Path(shutil.which("agentsview") or "")) if p.is_file()), None)
    if found is None:
        return True, "AgentsView not installed, skipped"

    archive = Path(os.environ.get("AGENTSVIEW_DATA_DIR", AGENTSVIEW.parent)) / "sessions.db"
    volume = archive.parent if archive.parent.exists() else Path.home()
    available = shutil.disk_usage(volume).free
    required = START_FREE
    if Path(f"{archive}-resync").exists() and archive.is_file():
        required = max(required, archive.stat().st_size + STOP_FREE)
    if available < required:
        return False, f"skipped: {available / 1e9:.1f} GB free, need {required / 1e9:.1f} GB"

    # The default sync starts a web daemon that can keep rebuilding after
    # the client exits. Bound only this offline child, never a user's server.
    deadline = time.monotonic() + limit
    with tempfile.TemporaryFile("w+") as log, subprocess.Popen(
        [str(found), "source", "sync"], env={**os.environ, "AGENTSVIEW_NO_DAEMON": "1"},
        stdout=subprocess.DEVNULL, stderr=log,
    ) as proc:
        while True:
            try:
                code = proc.wait(timeout=poll)
            except subprocess.TimeoutExpired:
                if time.monotonic() >= deadline:
                    reason = "time limit"
                elif shutil.disk_usage(volume).free < STOP_FREE:
                    reason = "low disk space"
                else:
                    continue
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                return False, f"stopped: {reason}"
            if code == 0:
                return True, "up to date"
            log.seek(0)
            return False, f"exit {code}: {log.read()[-500:].strip()}"


# --- reading ---------------------------------------------------------------

def search(home: Path, pattern: str, project: str | None = None, limit: int = 20) -> list[dict]:
    want = re.compile(pattern, re.I)
    hits = []
    for key, r in sorted(load_index(home).items(), key=lambda kv: kv[1].get("ended") or "", reverse=True):
        if "digest" not in r or (project and r.get("project") != project):
            continue
        made = read_digest(home / r["digest"])
        for field in ("requests", "decisions", "lessons", "unresolved", "preferences", "outcomes", "summaries",
                      "failures", "commits"):
            match = next((i for i in made[field] if want.search(json.dumps(i, ensure_ascii=False))), None)
            if match:
                text = _flat(match.get("text") or match.get("command") or match.get("subject") or "")
                spot = want.search(text)
                start = max(0, spot.start() - 60) if spot else 0
                hits.append({"key": key, "project": r.get("project"), "ended": (r.get("ended") or "")[:10],
                             "importance": r.get("importance"), "field": field, "line": match["line"],
                             "text": text[start:start + 200]})
                break
        if len(hits) >= limit:
            break
    return hits


def stats(home: Path) -> dict:
    index = load_index(home)
    made = [r for r in index.values() if "digest" in r]
    return {"records": len(index), "digests": len(made),
            "importance": dict(Counter(f"{r.get('importance')}/{r.get('role')}" for r in made)),
            "source_gone": sum(not Path(r["source"]).exists() for r in made),
            "empty": sum(bool(r.get("empty")) for r in index.values()),
            "incomplete": sum(bool(r.get("missing")) for r in index.values()),
            "truncated_requests": sum(bool(r.get("truncated")) for r in made),
            "bytes": sum((home / r["digest"]).stat().st_size for r in made)}
