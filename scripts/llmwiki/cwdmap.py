from __future__ import annotations

import importlib.util
import sys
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


store = _load("store")


def record(home: Path, session_id: str, cwd: str, at: str) -> bool:
    """Record only when cwd changed, so the file does not grow per prompt hook."""
    owner = home / "workspace-owner"
    try:
        target = Path(owner.read_text().strip())
    except FileNotFoundError:
        return False
    if not target.is_absolute() or not (target / "capture.json").is_file():
        raise RuntimeError("Workspace session store unavailable")
    path = target / "cwd.ndjson"
    rows, _ = store.read_json(path)
    for row in reversed(rows):
        if row.get("session_id") == session_id:
            if row.get("cwd") == cwd:
                return False
            break
    store.append_json(path, {"session_id": session_id, "cwd": cwd, "at": at})
    return True


def build(home: Path) -> dict[str, list[tuple[str, str]]]:
    rows, _ = store.read_json(home / "cwd.ndjson")
    index: dict[str, list[tuple[str, str]]] = {}
    for row in rows:
        index.setdefault(row["session_id"], []).append((row["at"], row["cwd"]))
    for entries in index.values():
        entries.sort()
    return index
