from __future__ import annotations

import importlib.util
import re
import sys
import unicodedata
from datetime import date, datetime, timezone
from pathlib import Path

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


store, vaultio, config = _load("store"), _load("vaultio"), _load("config")

BODY = """## 목표

## 완료 조건

<!-- GEN:progress -->
_아직 기록 없음_
<!-- /GEN:progress -->

## 실패한 시도 (다시 하지 말 것)

## 산출물
"""


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def slugify(title: str) -> str:
    normalized = unicodedata.normalize("NFKD", title)
    cleaned = re.sub(r"[^\w가-힣]+", "-", normalized, flags=re.UNICODE)
    return cleaned.strip("-").lower()[:40] or "task"


def path_for(vault: Path, task_id: str) -> Path:
    folder = vault / "tasks"
    matches = sorted(folder.glob(f"{task_id}*.md")) if folder.exists() else []
    return matches[0] if matches else folder / f"{task_id}.md"


def create(home: Path, vault: Path, project: str, title: str | None = None,
           bind_session: str | None = None, next_steps_hint: str = "",
           cfg=None) -> str:
    if not title:
        first = re.split(r"[.。\n]", next_steps_hint.strip())[0].strip()
        title = first or "제목 없음"
    # Store the canonical identity, never the raw --project string. compile
    # names project pages by that identity and the SessionStart hook filters by
    # it, so a raw value here produced a task no page and no injection matched.
    # Without a cfg the mapping and blocklist are unknown, so apply the half of
    # the identity that carries no configuration.
    project = cfg.project_id(project) if cfg is not None else config.safe_slug(project)
    task_id = store.next_task_id(home / "state.json")
    # A restored vault or a manually numbered page can be ahead of state.json.
    while path_for(vault, task_id).exists():
        task_id = store.next_task_id(home / "state.json")
    meta = {
        "type": "task", "id": task_id, "title": title, "project": project,
        "status": "doing" if bind_session else "queued", "priority": 2, "blocked_by": "",
        "last_active": "", "last_harness": "", "session_count": 0,
        "created": date.today().isoformat(), "updated": date.today().isoformat(),
    }
    vaultio.write_page(vault / "tasks" / f"{task_id}-{slugify(title)}.md", meta, BODY)
    if bind_session:
        bind(home, bind_session, task_id)
    return task_id


def _current(home: Path, session_id: str) -> str | None:
    rows, _ = store.read_json(home / "bindings.ndjson")
    rows.sort(key=lambda r: r.get("at", ""))
    latest = None
    for row in rows:
        if row.get("session_id") == session_id:
            latest = row
    return latest.get("task_id") if latest else None


def bind(home: Path, session_id: str, task_id: str) -> str | None:
    """Return the previous binding's ID if there was one. The caller warns."""
    previous = _current(home, session_id)
    store.append_json(home / "bindings.ndjson", {
        "session_id": session_id, "task_id": task_id, "dismissed": False, "at": _now(),
    })
    return previous if previous and previous != task_id else None


def unbind(home: Path, session_id: str) -> None:
    store.append_json(home / "bindings.ndjson", {
        "session_id": session_id, "task_id": None, "dismissed": False, "at": _now(),
    })


def dismiss(home: Path, session_ids: list[str]) -> int:
    for session_id in session_ids:
        store.append_json(home / "bindings.ndjson", {
            "session_id": session_id, "task_id": None, "dismissed": True, "at": _now(),
        })
    return len(session_ids)


def read_task(vault: Path, task_id: str) -> tuple[Path, dict, str]:
    if not re.fullmatch(r"T-\d{4,}", task_id):
        raise ValueError("Invalid task ID")
    pages = [p for p in (vault / "tasks").glob(f"{task_id}*.md")
             if p.stem == task_id or p.stem.startswith(task_id + "-")]
    if len(pages) != 1 or pages[0].is_symlink():
        raise ValueError(f"Expected one task page for {task_id}")
    page = pages[0]
    meta, body = vaultio.read_page(page)
    if meta.get("id") != task_id or meta.get("type") != "task":
        raise ValueError("Task metadata mismatch")
    return page, meta, body


def checkpoint(vault: Path, task_id: str, verified: str, next_step: str,
               status: str | None = None, blocked_by: str = "") -> None:
    page, meta, body = read_task(vault, task_id)
    if not verified.strip() or not next_step.strip():
        raise ValueError("Supply both the verified result and next step")
    meta.update(verified=" ".join(verified.split()), next_step=" ".join(next_step.split()),
                checkpoint_at=_now(), updated=date.today().isoformat())
    if status:
        meta["status"] = status
    if meta.get("status") == "blocked":
        reason = blocked_by.strip() or str(meta.get("blocked_by", "")).strip()
        if not reason:
            raise ValueError("Supply --blocked-by for a blocked task")
        meta["blocked_by"] = reason
    elif blocked_by:
        raise ValueError("--blocked-by requires blocked status")
    elif status:
        meta["blocked_by"] = ""
    vaultio.write_page(page, meta, body)


def set_status(vault: Path, task_id: str, status: str) -> None:
    page = path_for(vault, task_id)
    meta, body = vaultio.read_page(page)
    meta["status"] = status
    meta["updated"] = date.today().isoformat()
    vaultio.write_page(page, meta, body)
