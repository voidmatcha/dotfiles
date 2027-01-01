from __future__ import annotations

import contextlib
import fcntl
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

BASE = Path(__file__).parents[1] / "scripts" / "llmwiki"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"llmwiki_{name}", BASE / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


NI = _load("native_ingest")
ST = _load("store")

HOST = "testhost"
OLD_MTIME = time.time() - (NI.QUIET_SECONDS * 3)
FRESH_MTIME = time.time()


def _write_jsonl(path: Path, rows: list[dict], mtime: float) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row) + "\n")
    os.utime(path, (mtime, mtime))


def claude_session_rows(cwd: str, request: str, files_read=(), files_edited=()) -> list[dict]:
    rows = [
        {
            "type": "user",
            "cwd": cwd,
            "timestamp": "2026-09-01T00:00:00.000Z",
            "message": {"role": "user", "content": request},
        }
    ]
    blocks = [
        {"type": "tool_use", "name": "Read", "input": {"file_path": f}} for f in files_read
    ] + [
        {"type": "tool_use", "name": "Edit", "input": {"file_path": f}} for f in files_edited
    ]
    if blocks:
        rows.append(
            {
                "type": "assistant",
                "cwd": cwd,
                "timestamp": "2026-09-01T00:00:05.000Z",
                "message": {"role": "assistant", "content": blocks},
            }
        )
    return rows


def codex_session_rows(session_id: str, cwd: str, request: str) -> list[dict]:
    return [
        {
            "timestamp": "2026-09-01T00:00:00.000Z",
            "type": "session_meta",
            "payload": {"id": session_id, "cwd": cwd},
        },
        {
            "timestamp": "2026-09-01T00:00:01.000Z",
            "type": "event_msg",
            "payload": {"type": "user_message", "message": request},
        },
    ]


class ClaudeEventTest(unittest.TestCase):
    def test_extracts_request_project_and_file_lists(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "sess-uuid-1.jsonl"
            rows = claude_session_rows(
                "/Users/x/Documents/proj-a", "do the thing",
                files_read=["/a/one.py"], files_edited=["/a/two.py"],
            )
            _write_jsonl(path, rows, OLD_MTIME)
            event = NI.claude_event(path, HOST)
            self.assertEqual(event["event_id"], f"claude-native:{HOST}:sess-uuid-1")
            self.assertEqual(event["project"], "proj-a")
            self.assertEqual(event["request"], "do the thing")
            self.assertEqual(event["files_read"], ["/a/one.py"])
            self.assertEqual(event["files_edited"], ["/a/two.py"])
            self.assertEqual(event["harness"], "claude")
            self.assertEqual(event["learned"], "")
            self.assertEqual(event["completed"], "")

    def test_no_rows_returns_none(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "empty.jsonl"
            path.write_text("", encoding="utf-8")
            self.assertIsNone(NI.claude_event(path, HOST))

    def test_trailing_partial_line_is_tolerated(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "partial.jsonl"
            rows = claude_session_rows("/Users/x/Documents/proj-b", "hello")
            with path.open("w", encoding="utf-8") as fh:
                for row in rows:
                    fh.write(json.dumps(row) + "\n")
                fh.write('{"type": "user", "incomple')  # truncated mid-write
            os.utime(path, (OLD_MTIME, OLD_MTIME))
            event = NI.claude_event(path, HOST)
            self.assertIsNotNone(event)
            self.assertEqual(event["project"], "proj-b")


class CodexEventTest(unittest.TestCase):
    def test_both_harnesses_use_repo_identity_and_honor_explicit_mapping(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d) / "alpha"
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            cwd = repo / "nested"
            cwd.mkdir()
            cfg = NI.config.Config(mapping={"nested": "pinned"})
            for parse, rows in [(NI.codex_event, codex_session_rows("s1", str(cwd), "q")),
                                (NI.claude_event, claude_session_rows(str(cwd), "q"))]:
                path = Path(d) / "example.jsonl"
                _write_jsonl(path, rows, OLD_MTIME)
                self.assertEqual(parse(path, HOST)["project"], "alpha")
                self.assertEqual(cfg.project_id(parse(path, HOST, cfg)["project"]), "pinned")


    def test_extracts_session_id_project_and_request(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "rollout-1.jsonl"
            rows = codex_session_rows("codex-sess-1", "/Users/x/Documents/proj-c", "review this")
            _write_jsonl(path, rows, OLD_MTIME)
            event = NI.codex_event(path, HOST)
            self.assertEqual(event["event_id"], f"codex-native:{HOST}:codex-sess-1")
            self.assertEqual(event["project"], "proj-c")
            self.assertEqual(event["request"], "review this")
            self.assertEqual(event["harness"], "codex")
            self.assertEqual(event["files_read"], [])
            self.assertEqual(event["files_edited"], [])

    def test_missing_session_meta_returns_none(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "no-meta.jsonl"
            _write_jsonl(path, [{"type": "event_msg", "payload": {"type": "user_message", "message": "x"}}], OLD_MTIME)
            self.assertIsNone(NI.codex_event(path, HOST))


class RunTest(unittest.TestCase):
    def _make_trees(self, d: Path):
        claude_root = d / "claude-projects"
        codex_root = d / "codex-sessions"
        return claude_root, codex_root

    def test_imports_both_harnesses_and_advances_native_watermark(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            home = d / "home"
            claude_root, codex_root = self._make_trees(d)

            _write_jsonl(
                claude_root / "proj-a" / "sess-1.jsonl",
                claude_session_rows("/Users/x/Documents/proj-a", "req 1"),
                OLD_MTIME,
            )
            _write_jsonl(
                codex_root / "2026" / "09" / "01" / "rollout-1.jsonl",
                codex_session_rows("codex-1", "/Users/x/Documents/proj-b", "req 2"),
                OLD_MTIME,
            )

            result = NI.run(home, host=HOST, claude_root=claude_root, codex_root=codex_root)
            self.assertEqual(result["imported"], 2)
            self.assertEqual(result["skipped"], 0)
            self.assertFalse(result["locked"])

            events, broken = ST.read_json(home / "events.ndjson")
            self.assertEqual(broken, 0)
            event_ids = {e["event_id"] for e in events}
            self.assertIn(f"claude-native:{HOST}:sess-1", event_ids)
            self.assertIn(f"codex-native:{HOST}:codex-1", event_ids)

    def test_invalid_utf8_file_does_not_stall_other_sessions(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            home = d / "home"
            claude_root, codex_root = self._make_trees(d)
            broken = claude_root / "proj-a" / "broken.jsonl"
            broken.parent.mkdir(parents=True)
            broken.write_bytes(b'{"type":"user","message":{"content":"caf\xc3')
            os.utime(broken, (OLD_MTIME, OLD_MTIME))
            _write_jsonl(
                claude_root / "proj-a" / "sess-ok.jsonl",
                claude_session_rows("/Users/x/Documents/proj-a", "req ok"),
                OLD_MTIME,
            )

            result = NI.run(home, host=HOST, claude_root=claude_root, codex_root=codex_root)
            self.assertEqual(result["imported"], 1)
            events, _ = ST.read_json(home / "events.ndjson")
            self.assertIn(f"claude-native:{HOST}:sess-ok", {e["event_id"] for e in events})

    def test_claude_subagent_transcripts_are_not_sessions(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            home = d / "home"
            claude_root, codex_root = self._make_trees(d)
            _write_jsonl(
                claude_root / "proj-a" / "sess-1.jsonl",
                claude_session_rows("/Users/x/Documents/proj-a", "req 1"),
                OLD_MTIME,
            )
            _write_jsonl(
                claude_root / "proj-a" / "sess-1" / "subagents" / "agent-abc.jsonl",
                claude_session_rows("/Users/x/Documents/proj-a", "delegated"),
                OLD_MTIME,
            )

            result = NI.run(home, host=HOST, claude_root=claude_root, codex_root=codex_root)
            self.assertEqual(result["imported"], 1)
            events, _ = ST.read_json(home / "events.ndjson")
            self.assertEqual({e["event_id"] for e in events}, {f"claude-native:{HOST}:sess-1"})

    def test_previously_ingested_subagent_rows_are_pruned(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            home = d / "home"
            home.mkdir()
            claude_root, codex_root = self._make_trees(d)
            events_path = home / "events.ndjson"
            ST.append_json(events_path, {"event_id": f"claude-native:{HOST}:agent-abc", "session_id": "agent-abc"})
            ST.append_json(events_path, {"event_id": f"claude-native:{HOST}:sess-9", "session_id": "sess-9"})
            ST.append_json(events_path, {"event_id": f"codex-native:{HOST}:agent-x", "session_id": "agent-x"})
            with events_path.open("a") as fh:
                fh.write('{"half-written\n')
            sub = str(claude_root / "p" / "s" / "subagents" / "agent-abc.jsonl")
            main = str(claude_root / "p" / "s.jsonl")
            ST.update_state(
                home / "state.json",
                lambda s: s.update({
                    f"native_files:claude-native:{HOST}": {sub: 1.0, main: 1.0},
                    "native_files:claude-native:other-host": {sub: 1.0},
                }),
            )

            result = NI.run(home, host=HOST, claude_root=claude_root, codex_root=codex_root)
            self.assertEqual(result["pruned_subagent_events"], 1)
            rows = ST.read_json_raw(events_path)
            self.assertEqual(
                [p["event_id"] for p, _ in rows if p],
                [f"claude-native:{HOST}:sess-9", f"codex-native:{HOST}:agent-x"],
            )
            self.assertEqual(rows[-1], (None, '{"half-written'))
            state = ST.load_state(home / "state.json")
            self.assertEqual(state[f"native_files:claude-native:{HOST}"], {main: 1.0})
            self.assertEqual(state["native_files:claude-native:other-host"], {})

            before = events_path.stat().st_mtime_ns
            again = NI.run(home, host=HOST, claude_root=claude_root, codex_root=codex_root)
            self.assertEqual(again["pruned_subagent_events"], 0)
            self.assertEqual(events_path.stat().st_mtime_ns, before)

    def test_second_run_is_a_noop(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            home = d / "home"
            claude_root, codex_root = self._make_trees(d)
            _write_jsonl(
                claude_root / "proj-a" / "sess-1.jsonl",
                claude_session_rows("/Users/x/Documents/proj-a", "req 1"),
                OLD_MTIME,
            )
            first = NI.run(home, host=HOST, claude_root=claude_root, codex_root=codex_root)
            self.assertEqual(first["imported"], 1)

            second = NI.run(home, host=HOST, claude_root=claude_root, codex_root=codex_root)
            self.assertEqual(second["imported"], 0)
            self.assertEqual(second["skipped"], 0)

    def test_resumed_session_is_recorded_as_a_revision(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            home = d / "home"
            claude_root, codex_root = self._make_trees(d)
            session = claude_root / "proj-a" / "sess-1.jsonl"
            cwd = "/Users/x/Documents/proj-a"
            _write_jsonl(session, claude_session_rows(cwd, "req 1", files_read=["a.py"]), OLD_MTIME)
            NI.run(home, host=HOST, claude_root=claude_root, codex_root=codex_root)

            _write_jsonl(session, claude_session_rows(cwd, "req 1", files_read=["a.py", "b.py"]), OLD_MTIME + 60)
            second = NI.run(home, host=HOST, claude_root=claude_root, codex_root=codex_root)
            self.assertEqual(second["imported"], 1)
            events, _ = ST.read_json(home / "events.ndjson")
            self.assertEqual(
                [e["event_id"] for e in events],
                [f"claude-native:{HOST}:sess-1", f"claude-native:{HOST}:sess-1@{int(OLD_MTIME + 60)}"],
            )
            self.assertEqual(events[-1]["files_read"], ["a.py", "b.py"])
            self.assertEqual(
                events[-1]["at"],
                time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(int(OLD_MTIME + 60))),
            )

            third = NI.run(home, host=HOST, claude_root=claude_root, codex_root=codex_root)
            self.assertEqual(third["imported"], 0)

    def test_event_id_dedup_survives_a_reset_watermark(self) -> None:
        """Even if the per-file processed-mtime state is wiped, events.ndjson's
        own event_id set still blocks a duplicate append."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            home = d / "home"
            claude_root, codex_root = self._make_trees(d)
            _write_jsonl(
                claude_root / "proj-a" / "sess-1.jsonl",
                claude_session_rows("/Users/x/Documents/proj-a", "req 1"),
                OLD_MTIME,
            )
            NI.run(home, host=HOST, claude_root=claude_root, codex_root=codex_root)

            def _wipe(state: dict) -> None:
                for key in list(state.keys()):
                    if key.startswith("native_files:"):
                        state[key] = {}

            ST.update_state(home / "state.json", _wipe)

            second = NI.run(home, host=HOST, claude_root=claude_root, codex_root=codex_root)
            self.assertEqual(second["imported"], 0)
            self.assertEqual(second["skipped"], 1)
            events, _ = ST.read_json(home / "events.ndjson")
            self.assertEqual(len(events), 1)

    def test_in_progress_session_file_is_skipped_until_stable(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            home = d / "home"
            claude_root, codex_root = self._make_trees(d)
            path = claude_root / "proj-a" / "sess-live.jsonl"
            _write_jsonl(path, claude_session_rows("/Users/x/Documents/proj-a", "req live"), FRESH_MTIME)

            result = NI.run(home, host=HOST, claude_root=claude_root, codex_root=codex_root)
            self.assertEqual(result["imported"], 0)
            events, _ = ST.read_json(home / "events.ndjson")
            self.assertEqual(events, [])

            # Session goes quiet: next run picks it up.
            os.utime(path, (OLD_MTIME, OLD_MTIME))
            result2 = NI.run(home, host=HOST, claude_root=claude_root, codex_root=codex_root)
            self.assertEqual(result2["imported"], 1)

    def test_run_skips_instead_of_crashing_when_the_lock_is_held(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            home = d / "home"
            claude_root, codex_root = self._make_trees(d)
            _write_jsonl(
                claude_root / "proj-a" / "sess-1.jsonl",
                claude_session_rows("/Users/x/Documents/proj-a", "req 1"),
                OLD_MTIME,
            )
            events_path = home / "events.ndjson"
            events_path.parent.mkdir(parents=True, exist_ok=True)
            lock_path = events_path.with_suffix(events_path.suffix + ".lock")
            with lock_path.open("w") as lock:
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
                result = NI.run(home, host=HOST, claude_root=claude_root, codex_root=codex_root)
                self.assertTrue(result["locked"])
                self.assertFalse(events_path.exists())
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)

            # Once released, the row is still importable -- nothing was lost.
            result2 = NI.run(home, host=HOST, claude_root=claude_root, codex_root=codex_root)
            self.assertEqual(result2["imported"], 1)

    def test_missing_source_roots_are_a_clean_noop(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            home = d / "home"
            claude_root, codex_root = d / "no-claude", d / "no-codex"
            result = NI.run(home, host=HOST, claude_root=claude_root, codex_root=codex_root)
            self.assertEqual(result["imported"], 0)
            self.assertFalse(result["locked"])


if __name__ == "__main__":
    unittest.main()
