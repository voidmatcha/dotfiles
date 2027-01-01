from __future__ import annotations

import importlib.util
import json
import os
import sys
import time
from pathlib import Path
from typing import Callable

_HERE = Path(__file__).parent


def _load(name: str):
    """Reuse an already-loaded module.

    Without the cache, mutual imports turn into infinite recursion. It actually
    hung on the structure where compiler calls queries and queries calls compiler.
    """
    key = f"llmwiki_{name}"
    if key in sys.modules:
        return sys.modules[key]
    spec = importlib.util.spec_from_file_location(key, _HERE / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[key] = module
    spec.loader.exec_module(module)
    return module


store = _load("store")
config = _load("config")
digest = _load("digest")

CLAUDE_SOURCE = "claude-native"
CODEX_SOURCE = "codex-native"

CLAUDE_ROOT = Path.home() / ".claude" / "projects"
CODEX_ROOT = Path.home() / ".codex" / "sessions"

# A session file must not have been touched for this long before it is treated
# as finished. Without this, a still-open session would be captured mid-write
# (partial request/file lists) and never revisited, since event_id dedup would
# then hide the rest of the session forever.
QUIET_SECONDS = 600

# Claude Code tool names that read vs. write a file, from the transcript's own
# tool_use blocks (message.content[].type == "tool_use").
FILE_TOOLS_READ = {"Read"}
FILE_TOOLS_EDIT = {"Edit", "Write", "MultiEdit", "NotebookEdit"}

REQUEST_TRUNCATE = 200


def watermark_key(source: str, host: str) -> str:
    return f"{source}:{host}"


def _read_jsonl(path: Path) -> list[dict]:
    """Tolerant JSONL reader: skip unparsable/partial lines instead of raising.

    A still-open session file's last line can be mid-write; treating that as
    fatal would poison the whole run over one in-progress session.
    """
    out: list[dict] = []
    try:
        # errors="replace": one invalid byte (a session killed mid-write can
        # end on a split multibyte char, and the file then never changes)
        # would otherwise raise UnicodeDecodeError and abort the whole run.
        with path.open("r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    parsed = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(parsed, dict):
                    out.append(parsed)
    except OSError:
        return []
    return out


def _is_stable(path: Path, now: float, quiet_seconds: int = QUIET_SECONDS) -> bool:
    try:
        return (now - path.stat().st_mtime) >= quiet_seconds
    except OSError:
        return False


def is_subagent_transcript(path: Path, root: Path) -> bool:
    """Claude writes delegated runs to <project>/<session>/subagents/*.jsonl.

    They are part of their parent session, not sessions of their own.
    """
    try:
        return "subagents" in path.relative_to(root).parts[:-1]
    except ValueError:
        return False


def _claude_session_files(root: Path) -> list[Path]:
    if not root.exists():
        return []
    return sorted(p for p in root.rglob("*.jsonl") if not is_subagent_transcript(p, root))


def _codex_session_files(root: Path) -> list[Path]:
    if not root.exists():
        return []
    return sorted(root.rglob("*.jsonl"))


def claude_event(path: Path, host: str, cfg=None) -> dict | None:
    """Deterministic per-session summary from a Claude Code transcript.

    This is the index row: who, when, where and the opening request. learned/
    investigated/completed/next_steps stay empty by design, because a filled
    next_steps queues the session as unclassified work. Requests, decisions,
    failures, commits and checks are kept in full by retention.build.
    """
    rows = _read_jsonl(path)
    if not rows:
        return None

    session_id = path.stem
    cwd = ""
    at = ""
    request = ""
    files_read: list[str] = []
    files_edited: list[str] = []
    seen_read: set[str] = set()
    seen_edited: set[str] = set()

    for row in rows:
        row_cwd = row.get("cwd")
        if row_cwd and not cwd:
            cwd = row_cwd
        ts = row.get("timestamp")
        if ts and not at:
            at = ts

        if row.get("type") == "user" and not request:
            msg = row.get("message") or {}
            if not row.get("isMeta"):
                request = digest.human_text(digest.text_of(msg.get("content")))[:REQUEST_TRUNCATE]

        if row.get("type") == "assistant":
            msg = row.get("message") or {}
            content = msg.get("content")
            if isinstance(content, list):
                for block in content:
                    if not isinstance(block, dict) or block.get("type") != "tool_use":
                        continue
                    name = block.get("name")
                    file_path = (block.get("input") or {}).get("file_path")
                    if not file_path:
                        continue
                    if name in FILE_TOOLS_READ and file_path not in seen_read:
                        files_read.append(file_path)
                        seen_read.add(file_path)
                    elif name in FILE_TOOLS_EDIT and file_path not in seen_edited:
                        files_edited.append(file_path)
                        seen_edited.add(file_path)

    if not at:
        return None

    project = config.project_from_cwd(cwd, cfg) if cwd else config.UNFILED

    return {
        "event_id": f"{CLAUDE_SOURCE}:{host}:{session_id}",
        "host": host,
        "session_id": session_id,
        "harness": "claude",
        "project": project,
        "at": at,
        "request": request,
        "investigated": "",
        "learned": "",
        "completed": "",
        "next_steps": "",
        "notes": "(deterministic capture, no LLM summary)",
        "files_read": files_read,
        "files_edited": files_edited,
    }


def codex_event(path: Path, host: str, cfg=None) -> dict | None:
    """Deterministic per-session summary from a Codex rollout transcript.

    File-level read/edit tracking is not attempted for Codex: tool calls are
    shell commands, not structured Read/Edit ops, so extracting file paths
    reliably would require parsing arbitrary shell syntax. Left empty rather
    than guessed.
    """
    rows = _read_jsonl(path)
    if not rows:
        return None

    session_id = ""
    cwd = ""
    at = ""
    request = ""

    for row in rows:
        if row.get("type") == "session_meta":
            payload = row.get("payload") or {}
            session_id = payload.get("id") or session_id
            cwd = payload.get("cwd") or cwd
            if not at:
                at = row.get("timestamp") or payload.get("timestamp") or ""
        elif row.get("type") == "event_msg" and not request:
            payload = row.get("payload") or {}
            if payload.get("type") == "user_message":
                msg = payload.get("message")
                if isinstance(msg, str):
                    request = digest.human_text(msg)[:REQUEST_TRUNCATE]

    if not session_id or not at:
        return None

    project = config.project_from_cwd(cwd, cfg) if cwd else config.UNFILED

    return {
        "event_id": f"{CODEX_SOURCE}:{host}:{session_id}",
        "host": host,
        "session_id": session_id,
        "harness": "codex",
        "project": project,
        "at": at,
        "request": request,
        "investigated": "",
        "learned": "",
        "completed": "",
        "next_steps": "",
        "notes": "(deterministic capture, no LLM summary; file changes not tracked for codex)",
        "files_read": [],
        "files_edited": [],
    }


def _scan_source(
    *,
    host: str,
    files: list[Path],
    to_event: Callable[[Path, str], dict | None],
    processed: dict[str, float],
    seen: set[str],
    events_path: Path,
) -> tuple[int, int]:
    """One pass over a source's session files.

    Each file's event is written (if new) before its mtime is recorded in
    `processed`. A crash mid-loop leaves at most one file
    unmarked, and event_id dedup absorbs the rerun rather than losing or
    duplicating anything.
    """
    imported = skipped = 0
    now = time.time()
    for path in files:
        str_path = str(path)
        try:
            mtime = path.stat().st_mtime
        except OSError:
            continue
        if not _is_stable(path, now):
            continue  # still being written; picked up once it goes quiet
        if processed.get(str_path) == mtime:
            continue  # unchanged since it was last processed
        try:
            event = to_event(path, host)
        except Exception as exc:  # one odd file must not stall capture for every session
            print(f"native_ingest: skipped {path}: {type(exc).__name__}: {exc}", file=sys.stderr)
            continue  # not marked processed, so a later fix picks it up
        if event is None:
            processed[str_path] = mtime
            continue
        if event["event_id"] in seen and str_path in processed:
            # A session resumed after it went quiet changed since its first
            # capture. Record the later state as a revision; merge folds the
            # rows by session, and the same mtime dedups a rerun. A file with no
            # watermark (state wiped) keeps plain dedup instead of re-adding all.
            event["event_id"] = f"{event['event_id']}@{int(mtime)}"
            # `at` is the session start; the revision marks when it was last active.
            event["at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(mtime))
        if event["event_id"] in seen:
            skipped += 1
        else:
            store.append_json(events_path, event)
            seen.add(event["event_id"])
            imported += 1
        processed[str_path] = mtime
    return imported, skipped


def _prune_subagent_events(events_path: Path, state: dict) -> tuple[int, int]:
    """Drop subagent rows that older ingests captured before the path filter.

    Claude names subagent transcripts agent-<id>.jsonl while real sessions are
    UUIDs, so the session id alone identifies them. Rewrites only when needed.
    """
    def is_subagent(row: dict | None) -> bool:
        return (
            row is not None
            and str(row.get("event_id", "")).startswith(f"{CLAUDE_SOURCE}:")
            and str(row.get("session_id", "")).startswith("agent-")
        )

    rows = store.read_json_raw(events_path)
    kept = [raw for parsed, raw in rows if not is_subagent(parsed)]
    dropped_events = len(rows) - len(kept)
    if dropped_events:
        tmp = events_path.with_suffix(events_path.suffix + ".tmp")
        tmp.write_text("".join(line + "\n" for line in kept), encoding="utf-8")
        os.replace(tmp, events_path)

    dropped_files = 0
    for key, files in state.items():
        if key.startswith(f"native_files:{CLAUDE_SOURCE}:") and isinstance(files, dict):
            stale = [f for f in files if "/subagents/" in f]
            for f in stale:
                del files[f]
            dropped_files += len(stale)
    return dropped_events, dropped_files


def run(
    home: Path,
    host: str | None = None,
    claude_root: Path = CLAUDE_ROOT,
    codex_root: Path = CODEX_ROOT,
) -> dict:
    home.mkdir(parents=True, exist_ok=True)
    # A managed projection has one external writer, including during outages.
    if (home / "workspace-owner").is_file():
        return {"managed_by": "agent-workspace", "imported": 0, "skipped": 0}
    host = host or config.host()
    events_path, state_path = home / "events.ndjson", home / "state.json"

    with store.lock_file(events_path, blocking=False) as acquired:
        if not acquired:
            return {"imported": 0, "skipped": 0, "host": host, "locked": True}

        state = store.load_state(state_path)
        pruned_events, _ = _prune_subagent_events(events_path, state)
        existing, _ = store.read_json(events_path)
        seen = {e["event_id"] for e in existing}

        claude_key = f"native_files:{watermark_key(CLAUDE_SOURCE, host)}"
        codex_key = f"native_files:{watermark_key(CODEX_SOURCE, host)}"
        claude_processed: dict[str, float] = dict(state.get(claude_key, {}))
        codex_processed: dict[str, float] = dict(state.get(codex_key, {}))

        cfg = config.load(home)
        claude_imported, claude_skipped = _scan_source(
            host=host,
            files=_claude_session_files(claude_root),
            to_event=lambda path, host: claude_event(path, host, cfg),
            processed=claude_processed,
            seen=seen,
            events_path=events_path,
        )
        codex_imported, codex_skipped = _scan_source(
            host=host,
            files=_codex_session_files(codex_root),
            to_event=lambda path, host: codex_event(path, host, cfg),
            processed=codex_processed,
            seen=seen,
            events_path=events_path,
        )

        def _commit(s: dict) -> None:
            for key, files in state.items():
                if key.startswith("native_files:") and key not in (claude_key, codex_key):
                    s[key] = files
            s[claude_key] = claude_processed
            s[codex_key] = codex_processed

        store.update_state(state_path, _commit)

        return {
            "imported": claude_imported + codex_imported,
            "skipped": claude_skipped + codex_skipped,
            "claude_native": {"imported": claude_imported, "skipped": claude_skipped},
            "codex_native": {"imported": codex_imported, "skipped": codex_skipped},
            "pruned_subagent_events": pruned_events,
            "host": host,
            "locked": False,
        }
