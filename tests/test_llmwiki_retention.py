from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parents[1]))

from scripts.llmwiki import digest, retention, snapshot  # noqa: E402

OLD = time.time() - 120 * 86400


def said(text: str, **extra) -> dict:
    return {"type": "user", "cwd": "/work/demo", "timestamp": "2026-08-01T00:00:00Z",
            "message": {"role": "user", "content": text}, **extra}


def reply(*blocks) -> dict:
    return {"type": "assistant", "timestamp": "2026-08-01T00:01:00Z", "message": {"role": "assistant", "content": [
        {"type": "text", "text": b} if isinstance(b, str) else b for b in blocks]}}


def call(ident: str, name: str, **args) -> dict:
    return {"type": "tool_use", "id": ident, "name": name, "input": args}


def result(ident: str, text: str, error: bool = False) -> dict:
    return {"type": "user", "timestamp": "2026-08-01T00:02:00Z", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": ident, "is_error": error, "content": text}]}}


def event(sub: str, **payload) -> dict:
    return {"type": "event_msg", "timestamp": "2026-08-01T00:00:00Z", "payload": {"type": sub, **payload}}


def item(sub: str, **payload) -> dict:
    return {"type": "response_item", "timestamp": "2026-08-01T00:00:00Z", "payload": {"type": sub, **payload}}


CLAUDE = [
    said("<system-reminder>injected</system-reminder>결제 재시도 버그를 고쳐줘. 앞으로 커밋은 영어로 써줘."),
    reply("확인하겠습니다.", call("t1", "Bash", command="npm test")),
    result("t1", "Exit code 1\nexpected 3 retries, got 1", True),
    reply("원인은 재시도 횟수를 매번 초기화한 것입니다.",
          call("t2", "Edit", file_path="/work/demo/pay.ts"), call("t3", "Bash", command="npm test")),
    result("t3", "3 passed"),
    reply(call("t4", "Bash", command="git commit -m x")),
    result("t4", "log line\n" * 4000 + "[main abc1234] Fix retry count\n 1 file changed"),
    said("큐 방식 말고 단순 반복으로 바꿔줘"),
    reply("큐 대신 단순 반복으로 결정했습니다. 부하 시험은 아직 검증하지 못했습니다."),
]

CODEX = [
    {"type": "session_meta", "timestamp": "2026-08-01T00:00:00Z",
     "payload": {"id": "thread-1", "cwd": "/work/demo", "originator": "codex-tui", "source": "cli"}},
    event("task_started"), event("user_message", message="리뷰해줘"),
    item("message", role="user", content=[{"type": "input_text", "text": "# AGENTS.md instructions for x"}]),
    item("function_call", call_id="c1", name="exec_command",
         arguments=json.dumps({"cmd": "apply_patch <<'P'\n*** Begin Patch\n*** Add File: src/a.ts\n+1\n*** End Patch"})),
    item("function_call_output", call_id="c1", output="Process exited with code 0\nDone"),
    item("function_call", call_id="c0", name="exec_command", arguments=json.dumps({"cmd": "make"})),
    item("function_call_output", call_id="c0",
         output="Chunk ID: 1\nProcess exited with code 2\nOriginal token count: 9\nOutput:\nno rule"),
    event("agent_message", message="ACCEPT"),
    item("message", role="assistant", content=[{"type": "output_text", "text": "ACCEPT"}]),
    event("task_started"), event("user_message", message="다시 한 번 봐줘"),
    event("item_completed", item={"type": "CommandExecution", "id": "c2", "command": ["bash", "-lc", "pytest -q"],
                                  "exit_code": 2, "aggregated_output": "ImportError: no module"}),
    event("item_completed", item={"type": "FileChange", "id": "c3", "changes": {"/work/demo/b.ts": {}}}),
    event("agent_message", message="ACCEPT"),
]


class Fixture(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.home, self.claude, self.codex = self.root / "home", self.root / "claude", self.root / "codex"
        self.archive, self.workspace = self.root / "sessions.db", self.root / "workspace.db"
        self.home.mkdir()
        env = mock.patch.dict(os.environ, {"LLMWIKI_VAULT": str(self.root / "vault")})
        env.start()
        self.addCleanup(env.stop)

    def write(self, path: Path, rows: list, mtime: float = OLD) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join((r if isinstance(r, str) else json.dumps(r, ensure_ascii=False)) + "\n" for r in rows))
        os.utime(path, (mtime, mtime))
        return path

    def build(self, **kw) -> dict:
        return retention.build(self.home, self.claude, self.codex, self.archive, workers=1, **kw)

    def only(self) -> tuple[dict, dict]:
        (record,) = retention.load_index(self.home).values()
        return record, retention.read_digest(self.home / record["digest"])

    def agentsview(self, rows=(), messages=(), calls=()) -> None:
        with contextlib.closing(sqlite3.connect(self.archive)) as db, db:
            db.executescript("""
                CREATE TABLE sessions(id, agent, file_path, file_size, message_count, ended_at, deleted_at, cwd,
                    git_branch, entrypoint, parent_session_id, relationship_type);
                CREATE TABLE messages(id, session_id, ordinal, role, content, timestamp, is_system, source_subtype);
                CREATE TABLE tool_calls(id, message_id, session_id, tool_use_id, tool_name, input_json,
                    result_content, file_path);""")
            db.executemany("INSERT INTO sessions VALUES(?,?,?,?,?,'2026-08-01',NULL,'/work/demo','','','','')", rows)
            db.executemany("INSERT INTO messages VALUES(?,?,?,?,?,'2026-08-01T00:00:00Z',0,'')", messages)
            db.executemany("INSERT INTO tool_calls VALUES(?,?,?,?,?,?,?,?)", calls)


class DigestTest(Fixture):
    def test_claude_session_keeps_what_the_original_established(self) -> None:
        self.write(self.claude / "p/s1.jsonl", CLAUDE)
        self.build()
        record, made = self.only()
        self.assertEqual([r["text"] for r in made["requests"]],
                         ["결제 재시도 버그를 고쳐줘. 앞으로 커밋은 영어로 써줘.", "큐 방식 말고 단순 반복으로 바꿔줘"])
        self.assertEqual(made["files"], {"/work/demo/pay.ts": 1})
        self.assertEqual([(c["sha"], c["subject"]) for c in made["commits"]], [("abc1234", "Fix retry count")])
        (failure,) = made["failures"]
        self.assertEqual((failure["command"], failure["error"], failure["resolved"]),
                         ("npm test", "expected 3 retries, got 1", 5))
        self.assertIn("초기화", failure["after"])
        self.assertEqual([(c["command"], c["ok"]) for c in made["checks"]], [("npm test", True)])
        self.assertTrue(any("초기화" in x["text"] for x in made["lessons"]))
        self.assertTrue(any("단순 반복으로 결정" in x["text"] for x in made["decisions"]))
        self.assertTrue(any("검증하지 못했습니다" in x["text"] for x in made["unresolved"]))
        self.assertTrue(any("커밋은 영어로" in x["text"] for x in made["preferences"]))
        self.assertEqual((record["importance"], record["missing"]), ("high", {}))
        # Every item points back to its source line.
        self.assertEqual(made["requests"][1]["line"], 8)
        self.assertEqual(made["source"]["sha256"], record["sha256"])

    def test_codex_session_keeps_patches_failures_and_repeated_answers(self) -> None:
        self.write(self.codex / "2026/08/01/rollout-1.jsonl", CODEX)
        self.build()
        record, made = self.only()
        self.assertEqual([r["text"] for r in made["requests"]], ["리뷰해줘", "다시 한 번 봐줘"])
        self.assertEqual([r["text"] for r in made["outcomes"]], ["ACCEPT", "ACCEPT"])
        self.assertEqual(sorted(made["files"]), ["/work/demo/b.ts", "src/a.ts"])
        self.assertEqual([(f["command"], f["error"]) for f in made["failures"]],
                         [("make", "no rule"), ("pytest -q", "ImportError: no module")])
        self.assertEqual((made["session_id"], record["missing"]), ("thread-1", {}))

    def test_queued_and_peer_messages(self) -> None:
        self.write(self.claude / "p/s1.jsonl", [
            said("시작"), {"type": "attachment", "timestamp": "2026-08-01T00:00:00Z",
                         "attachment": {"type": "queued_command", "prompt": "도중에 추가한 요구"}},
            said('<teammate-message teammate_id="a">{"type":"idle_notification"}</teammate-message>'),
            said('<teammate-message teammate_id="a">항상 이렇게 하세요</teammate-message>'), reply("완료")])
        self.build()
        record, made = self.only()
        self.assertEqual([r.get("by", "user") for r in made["requests"]], ["user", "user", "agent"])
        self.assertEqual(made["requests"][1]["text"], "도중에 추가한 요구")
        self.assertEqual((made["preferences"], record["missing"]), ([], {}))

    def test_secrets_and_contacts_never_reach_the_digest(self) -> None:
        token, jwt = "ghp_" + "a1" * 18, "eyJhbGciOiJI.eyJzdWIiOiIx.sig"
        secrets = [token, jwt, "hunter2secret9", "me@corp.example.com", "010-1234-5678", "pgpass77", "mk99aa88bb77", "basicpw1"]
        text = (f"{token} {jwt} API_KEY=hunter2secret9 me@corp.example.com 010-1234-5678 "
                "postgres://app:pgpass77@db/x VAULT_MASTER_KEY=mk99aa88bb77 curl -s -u " + "bob:basicpw1 x 계속")
        self.write(self.claude / "p/s1.jsonl", [
            said(text), reply(text, call("t", "Bash", command=f"curl -H 'Authorization: Bearer {token}' x")),
            result("t", "Exit code 1\n" + text, True), reply("끝 " + text)])
        self.build()
        record, made = self.only()
        blob = json.dumps(made, ensure_ascii=False)
        for secret in secrets:
            self.assertNotIn(secret, blob)
        self.assertIn("계속", blob)
        self.assertEqual(record["missing"], {})
        self.assertEqual((self.home / record["digest"]).stat().st_mode & 0o077, 0)

    def test_subagent_runs_link_to_their_parent_and_rank_low(self) -> None:
        self.write(self.claude / "p/parent/subagents/agent-1.jsonl", [said("항상 JSON 으로 답해"), reply("{}")])
        self.build()
        record, made = self.only()
        self.assertEqual((record["role"], record["parent"], record["importance"]), ("subagent", "parent", "low"))
        self.assertEqual(made["preferences"], [])


class BuildTest(Fixture):
    def test_rerun_is_a_no_op_and_resumed_session_replaces_its_digest(self) -> None:
        path = self.write(self.claude / "p/s1.jsonl", CLAUDE[:3])
        self.assertEqual(self.build()["digested"], 1)
        before = {p: p.stat().st_mtime_ns for p in (self.home / "digests").rglob("*.gz")}
        self.assertEqual(self.build(), {"seen": 1, "unchanged": 1})
        self.build(force=True)
        self.assertEqual({p: p.stat().st_mtime_ns for p in (self.home / "digests").rglob("*.gz")}, before)
        self.write(path, CLAUDE, OLD + 60)
        self.assertEqual(self.build()["digested"], 1)
        self.assertEqual(len(self.only()[1]["requests"]), 2)

    def test_lost_source_keeps_its_digest(self) -> None:
        path = self.write(self.claude / "p/s1.jsonl", CLAUDE)
        self.build()
        self.write(path, CLAUDE[:3], OLD + 60)
        self.assertEqual(self.build()["shrunk"], 1)
        path.unlink()
        self.build()
        record, made = next(iter(retention.load_index(self.home).values())), None
        made = retention.read_digest(self.home / record["digest"])
        self.assertEqual(len(made["requests"]), 2)

    def test_open_session_waits_and_one_bad_file_does_not_stop_the_rest(self) -> None:
        self.write(self.claude / "p/open.jsonl", CLAUDE, time.time())
        self.write(self.claude / "p/bad.jsonl", CLAUDE)
        self.write(self.claude / "p/good.jsonl", CLAUDE)
        real = digest.claude_entries
        with mock.patch.object(digest, "claude_entries",
                               side_effect=lambda p: 1 / 0 if p.stem == "bad" else real(p)), \
             contextlib.redirect_stderr(io.StringIO()):
            tally = self.build()
        self.assertEqual((tally["seen"], tally["digested"], tally["errors"]), (2, 1, 1))

    def test_session_left_only_in_agentsview_is_digested(self) -> None:
        gone = str(self.claude / "p/gone.jsonl")
        self.agentsview(
            [("gone", "claude", gone, 10, 2), ("obs", "claude", "/x/observer-sessions/o.jsonl", 10, 2)],
            [(1, "gone", 0, "user", "사라진 요청"), (2, "gone", 1, "assistant", "결과")],
            [(1, 2, "gone", "t", "Edit", '{"file_path":"/work/demo/x.ts"}', "", "/work/demo/x.ts")])
        self.assertEqual(self.build()["digested"], 1)
        record, made = self.only()
        self.assertEqual((made["requests"][0]["text"], made["files"], made["source"]["kind"], record["missing"]),
                         ("사라진 요청", {"/work/demo/x.ts": 1}, "agentsview", {}))

    def test_second_reading_reports_what_the_reader_dropped(self) -> None:
        self.write(self.claude / "p/s1.jsonl", CLAUDE)
        real = digest.claude_entries

        def lossy(path):
            return (e for e in real(path) if e[0] not in (4, 7, 8, 9))
        with mock.patch.object(digest, "claude_entries", lossy):
            self.assertEqual(self.build()["incomplete"], 1)
        self.assertEqual(self.only()[0]["missing"], {"requests": [8], "files": [4], "commits": [7], "final": [9]})


class ArchiveSyncTest(Fixture):
    def sync(self, body: str, free: int = 100, **kw) -> tuple[bool, str]:
        stub = self.root / "agentsview"
        stub.write_text(f"#!/bin/sh\n{body}\n")
        stub.chmod(0o755)
        sizes = iter([free] if isinstance(free, int) else free)
        last = [0]

        def usage(_path):
            last[0] = next(sizes, last[0])
            return mock.Mock(free=last[0] * 10**9)
        with mock.patch.dict(os.environ, {"AGENTSVIEW_DATA_DIR": str(self.root)}), \
             mock.patch.object(retention.shutil, "disk_usage", usage):
            return retention.sync_archive(stub, poll=0.05, **kw)

    def test_sync_reports_the_result(self) -> None:
        self.assertEqual(self.sync('[ "$1 $2" = "source sync" ] && [ "$AGENTSVIEW_NO_DAEMON" = 1 ]'), (True, "up to date"))
        self.assertEqual(self.sync("echo broken >&2; exit 3"), (False, "exit 3: broken"))

    def test_rebuild_needs_room_for_a_second_database(self):
        self.archive.touch()
        Path(f"{self.archive}-resync").touch()
        with mock.patch.object(retention, "STOP_FREE", 6 * 10**9):
            self.assertFalse(self.sync("exit 0", free=5)[0])

    def test_sync_stops_only_its_offline_process_at_limits(self):
        for kw, reason in (({"limit": 0}, "time limit"), ({"free": [100, 2]}, "low disk space")):
            self.assertEqual(self.sync("exec sleep 30", **kw), (False, f"stopped: {reason}"))

    def test_stopped_archive_read_fallback_never_ignores_a_wal(self):
        db = mock.MagicMock()
        db.execute.side_effect = sqlite3.OperationalError("unable to open database file")
        with mock.patch.object(retention, "AGENTSVIEW", self.archive), \
             mock.patch.object(sqlite3, "connect", return_value=db) as connect:
            retention._connect(self.archive)
            self.assertIn("immutable=1", connect.call_args.args[0])
            Path(f"{self.archive}-wal").touch()
            with self.assertRaises(sqlite3.OperationalError):
                retention._connect(self.archive)

    def test_sync_does_not_start_on_a_full_disk(self) -> None:
        ran = self.root / "ran"
        self.assertFalse(self.sync(f"touch {ran}", free=4)[0])
        self.assertFalse(ran.exists())

    def test_missing_app_is_not_a_failure(self) -> None:
        with mock.patch.object(retention, "AGENTSVIEW_BIN", self.root / "none"), \
             mock.patch.object(retention.shutil, "which", return_value=None):
            self.assertTrue(retention.sync_archive()[0])


class CandidateTest(Fixture):
    def report(self) -> tuple[dict, list[str]]:
        out = retention.candidates(self.home, 90, self.archive, self.workspace)
        listed = json.loads(Path(out["manifest"]).read_text())["candidates"]
        return out, [Path(c["path"]).name for c in listed]

    def snapshot(self) -> None:
        # The host may be nearly full, and a real snapshot then refuses to run.
        with mock.patch.object(snapshot, "_notify"), \
             mock.patch.object(snapshot, "_free_bytes", return_value=100 * snapshot.GB):
            snapshot.run(self.root / "vault", self.home, self.home / "snapshots",
                         label=f"s{time.time_ns()}")

    def ready(self, name: str = "s1", rows: list | None = None, mtime: float = OLD) -> Path:
        return self.write(self.claude / f"p/{name}.jsonl", rows or CLAUDE, mtime)

    def test_only_verified_backed_up_sessions_are_listed_and_nothing_is_removed(self) -> None:
        paths = [self.ready(), self.ready("recent", mtime=time.time() - 86400),
                 self.ready("bound"), self.ready("nocopy"), self.ready("huge", [said("가" * 30_000), reply("끝")]),
                 self.ready("broken", [*CLAUDE, '{"type":"user","mess'])]
        self.agentsview([(p.stem, "claude", str(p), 1 if p.stem == "nocopy" else p.stat().st_size, 5) for p in paths])
        with contextlib.closing(sqlite3.connect(self.workspace)) as db, db:
            db.executescript("CREATE TABLE tasks(id, status); CREATE TABLE session_tasks(session, task, pending);"
                             "INSERT INTO tasks VALUES('A-1','doing'); INSERT INTO session_tasks VALUES('bound','A-1',0);")
        self.build()
        self.assertEqual(self.report()[0]["kept"]["digest-not-backed-up"]["files"], 1)
        self.snapshot()
        out, listed = self.report()
        self.assertEqual(listed, ["s1.jsonl"])
        self.assertEqual({k: v["files"] for k, v in out["kept"].items()}, {
            "recent": 1, "open-task": 1, "no-agentsview-copy": 1, "request-truncated": 1, "unreadable-lines": 1})
        self.assertTrue(all(p.exists() for p in paths))

    def test_changed_or_incomplete_or_active_family_is_kept(self) -> None:
        changed, lossy = self.ready("changed"), self.ready("lossy")
        child = self.write(self.claude / "p/live/subagents/agent-1.jsonl", CLAUDE)
        live = self.ready("live", mtime=time.time() - 86400)
        self.agentsview([(str(p), "claude", str(p), p.stat().st_size, 5) for p in (changed, lossy, child, live)])
        self.build()
        self.snapshot()
        index = retention.load_index(self.home)
        next(r for r in index.values() if r["source"] == str(lossy))["missing"] = {"final": [1]}
        (self.home / "digests/index.json").write_text(json.dumps(index))
        os.utime(changed, (OLD + 5, OLD + 5))
        out, listed = self.report()
        self.assertEqual(listed, [])
        self.assertEqual(set(out["kept"]), {"recent", "digest-outdated", "digest-incomplete", "active-family"})

    def test_restored_snapshot_digest_reads_back(self) -> None:
        self.ready()
        self.build()
        self.snapshot()
        record, made = self.only()
        (copy,) = (self.home / "snapshots").glob("*/home/digests")
        shutil.rmtree(self.home / "digests")
        shutil.copytree(copy, self.home / "digests")
        self.assertEqual(self.only(), (record, made))
        self.assertEqual(self.build(), {"seen": 1, "unchanged": 1})
        self.assertEqual(retention.search(self.home, "재시도")[0]["line"], 1)


if __name__ == "__main__":
    unittest.main()
