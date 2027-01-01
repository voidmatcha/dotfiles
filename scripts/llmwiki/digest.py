"""Deterministic long-term digest of one Claude Code or Codex session.

Runs locally without a model, so it extracts and never paraphrases: every kept
item is redacted source text plus the line it came from. The goal is that the
original can be removed later without losing requests, decisions, failures,
changed files, commits or checks.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

SCHEMA = 1

# A request is the one thing nobody can reconstruct, so its cap is generous.
# Anything longer is marked `truncated` and blocks cleanup of that session.
REQUEST_MAX = 20_000
DELEGATED_MAX = 4_000       # prompts written by another agent or a script
FINAL_MAX = 6_000
TURN_MAX = 1_500
SUMMARY_MAX = 12_000
SENTENCE_MAX = 400
LIMITS = {"decisions": 40, "lessons": 40, "unresolved": 40, "preferences": 40,
          "failures": 60, "checks": 60, "outcomes": 80}
USER_LIMIT_FACTOR = 20      # user sessions run for days; hitting this blocks cleanup

_SECRET_KEY = (r"(?:[\w-]*(?:api[_-]?key|secret|token|passw(?:or)?d|credential|private[_-]?key"
               r"|authorization|cookie|(?:session|master|access|signing|encryption|service)[_-]?key)[\w-]*)")
_REDACTIONS = [
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)", re.S), "[redacted:key]"),
    (re.compile(r"\beyJ[\w-]{8,}\.[\w-]{8,}(?:\.[\w-]*)?"), "[redacted:jwt]"),
    (re.compile(r"\b(?:sk|pk|rk)[-_][\w-]{16,}|\bgh[pousr]_\w{20,}|\bgithub_pat_\w{20,}|\bglpat-[\w-]{16,}"
                r"|\bxox[a-z]-[\w-]{10,}|\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|\bAIza[\w-]{30,}|\bnpm_\w{30,}"
                r"|\bhf_\w{20,}|\bfigd_[\w-]{20,}|\bATATT[\w=-]{20,}|\bya29\.[\w-]{20,}|\bGOCSPX-[\w-]{20,}"), "[redacted:token]"),
    (re.compile(r"(?i)\b(bearer|basic)\s+[\w.~+/=-]{12,}"), r"\1 [redacted]"),
    (re.compile(r"(\b[a-z][a-z0-9+.-]*://)[^\s/:@]+:[^\s/@]+@", re.I), r"\1[redacted]@"),
    (re.compile(r"(\bcurl\b[^\n]*?\s(?:-u|--user)[ =]?[\"']?)[^\s:\"']+:[^\s\"']+"), r"\1[redacted]"),
    (re.compile(r"(?i)([?&](?:code|sig|signature|key|access_token|token|auth)=)[^&\s\"']{8,}"), r"\1[redacted]"),
    (re.compile(r"(?i)(\b" + _SECRET_KEY + r"[\"']?\s*[:=]\s*[\"']?)(?!\[redacted|\$|<|process\.|os\.)"
                r"(?=[^\s\"',;]*[0-9])[^\s\"',;]{8,}"), r"\1[redacted]"),
    (re.compile(r"(?i)(\bpassw(?:or)?d[\"']?\s*[:=]\s*[\"'])[^\s\"']{6,}"), r"\1[redacted]"),
    (re.compile(r"(?<![\w.+-])[\w.+-]+@(?!v?\d)[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}\b", re.I), "[email]"),
    (re.compile(r"\b\d{6}-[1-4]\d{6}\b"), "[redacted:id]"),
    (re.compile(r"\b01[016789][- ]?\d{3,4}[- ]?\d{4}\b"), "[phone]"),
]


def redact(text: str) -> str:
    for pattern, replacement in _REDACTIONS:
        text = pattern.sub(replacement, text)
    return text


def clip(text: str, limit: int) -> str:
    """Keep both ends: conclusions and open items sit at the end of a message."""
    if len(text) <= limit:
        return text
    head = limit * 2 // 3
    return f"{text[:head]}\n[... {len(text) - limit} chars omitted ...]\n{text[-(limit - head):]}"


_STRIP = re.compile(r"<(system-reminder|local-command-stdout|local-command-stderr|local-command-caveat|"
                    r"environment_context|user_instructions|INSTRUCTIONS|turn_aborted|permissions instructions)>"
                    r".*?(?:</\1>|\Z)", re.S)
_COMMAND = re.compile(r"<command-name>(.*?)</command-name>", re.S)
_COMMAND_ARGS = re.compile(r"<command-args>(.*?)</command-args>", re.S)
_INJECTED = ("# AGENTS.md instructions", "Caveat: The messages below", "<task-notification>",
             "<subagent_notification>", "<skill>", "Base directory for this skill:",
             "[Request interrupted", "Stop hook feedback:", "<user_shell_command>",
             "<recommended_plugins>", "<hook_prompt")
# Messages from another agent reach the session through the user slot.
_PEER = ("<teammate-message", "Another Claude session sent a message", "[T3 Code: the agent", "Message Type:")
_IDLE = re.compile(r'"type"\s*:\s*"idle_notification"')
_CONTINUED = "This session is being continued from a previous conversation"


def human_text(raw: str) -> str:
    """What the requester wrote, without text the harness put in the same slot."""
    text = _STRIP.sub("", raw).strip()
    if name := _COMMAND.search(text):
        args = _COMMAND_ARGS.search(text)
        return f"{name[1].strip()} {args[1].strip() if args else ''}".strip()
    if text.startswith(_INJECTED) or (text.startswith(_PEER) and len(text) < 1000 and _IDLE.search(text)):
        return ""
    return text


def text_of(content) -> str:
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    parts = [b.get("text") for b in content if isinstance(b, dict)
             and b.get("type") in ("text", "Text", "input_text", "output_text")]
    return "\n".join(p for p in parts if isinstance(p, str))


# --- readers ---------------------------------------------------------------
# Each yields (line, timestamp, kind, payload). Kinds: meta, human, assistant,
# summary, tool {id,name,input}, result {id,text,error}, files [paths].

# Bulky record types that carry no session facts. Checked on the line head so
# that gigabytes of token counts and request replays are never parsed.
_SKIP = re.compile(rb'"type":\s*"(?:api-request[\w-]*|token_count|token_usage_record|world_state|reasoning|'
                   rb'data-flow-records|file-history-snapshot|atis-latch|cost-state|progress)"')


def rows(path: Path) -> Iterator[tuple[int, dict | None]]:
    with path.open("rb") as fh:
        for number, line in enumerate(fh, 1):
            if _SKIP.search(line, 0, 200):
                continue
            if not line.strip():
                continue
            try:
                row = json.loads(line.decode("utf-8", "replace"))
            except ValueError:
                yield number, None
                continue
            yield number, row if isinstance(row, dict) else None


def claude_entries(path: Path) -> Iterator[tuple]:
    for n, row in rows(path):
        if row is None:
            yield n, "", "bad", None
            continue
        at, kind = row.get("timestamp") or "", row.get("type")
        if row.get("cwd"):
            yield n, at, "meta", {"cwd": row["cwd"], "branch": row.get("gitBranch"),
                                  "entrypoint": row.get("entrypoint")}
        message = row.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if kind == "user":
            if isinstance(content, list):
                for block in content:
                    if isinstance(block, dict) and block.get("type") == "tool_result":
                        yield n, at, "result", {"id": block.get("tool_use_id"), "text": text_of(block.get("content")),
                                                "error": bool(block.get("is_error"))}
            text = text_of(content)
            if row.get("isCompactSummary") or text.startswith(_CONTINUED):
                yield n, at, "summary", text
            elif text and not row.get("isMeta"):
                yield n, at, "human", text
        elif kind == "assistant" and isinstance(content, list):
            if text := text_of(content):
                yield n, at, "assistant", text
            for block in content:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    yield n, at, "tool", {"id": block.get("id"), "name": block.get("name"),
                                          "input": block.get("input") or {}}
        elif kind == "attachment":
            attached = row.get("attachment") or {}
            # A message typed while the agent was busy arrives only here.
            if attached.get("type") == "queued_command" and attached.get("commandMode") in (None, "prompt"):
                yield n, at, "human", text_of(attached.get("prompt"))


_EXIT = re.compile(r"(?:Process exited with code|Exit code:?|\"exit_code\":)\s*(-?\d+)")


def _codex_command(value) -> str:
    if isinstance(value, list):
        return str(value[-1]) if value else ""
    return value if isinstance(value, str) else ""


def codex_entries(path: Path) -> Iterator[tuple]:
    seen: set[tuple[str, str]] = set()
    fallback: list[tuple] = []
    asked = False
    meta_seen = False

    def fresh(kind: str, text: str) -> bool:
        # Codex logs a message as an event, an item and a response_item.
        # Compare within a turn only: two turns can both end in "ACCEPT".
        key = kind, hashlib.sha1(text.strip().encode()).hexdigest()
        return not (key in seen or seen.add(key))

    for n, row in rows(path):
        if row is None:
            yield n, "", "bad", None
            continue
        at, kind = row.get("timestamp") or "", row.get("type")
        p = row.get("payload")
        if not isinstance(p, dict):
            continue
        sub = p.get("type")
        if kind == "turn_context" or sub in ("task_started", "user_message"):
            seen.clear()
        if kind == "session_meta" and not meta_seen:
            # A forked child repeats its parent's metadata; only the first row is its own.
            meta_seen = True
            source = p.get("source")
            spawn = source.get("subagent") if isinstance(source, dict) else None
            spawn = spawn.get("thread_spawn") if isinstance(spawn, dict) else None
            yield n, at, "meta", {
                "id": p.get("id"), "cwd": p.get("cwd"), "branch": (p.get("git") or {}).get("branch"),
                "entrypoint": p.get("originator"), "exec": source == "exec",
                "subagent": isinstance(source, dict) or p.get("thread_source") == "subagent",
                "parent": (spawn or {}).get("parent_thread_id") or p.get("forked_from_id")}
        elif kind == "compacted" and isinstance(p.get("message"), str) and p["message"].strip():
            yield n, at, "summary", p["message"]
        elif kind == "event_msg" and sub == "item_completed":
            item = p.get("item") or {}
            what = item.get("type")
            if what in ("UserMessage", "AgentMessage"):
                role, text = ("human" if what == "UserMessage" else "assistant"), text_of(item.get("content"))
                asked |= role == "human" and bool(human_text(text))
                if text and (role == "human" or fresh(role, text)):
                    yield n, at, role, text
            elif what == "CommandExecution":
                yield n, at, "tool", {"id": item.get("id"), "name": "shell",
                                      "input": {"command": _codex_command(item.get("command"))}}
                yield n, at, "result", {"id": item.get("id"), "text": item.get("aggregated_output") or "",
                                        "error": item.get("exit_code") not in (0, None)}
            elif what == "FileChange" and isinstance(item.get("changes"), dict):
                yield n, at, "files", list(item["changes"])
        elif kind == "event_msg" and sub == "user_message" and isinstance(p.get("message"), str):
            asked |= bool(human_text(p["message"]))
            yield n, at, "human", p["message"]
        elif kind == "event_msg" and sub == "agent_message" and isinstance(p.get("message"), str):
            if fresh("assistant", p["message"]):
                yield n, at, "assistant", p["message"]
        elif kind == "event_msg" and sub == "patch_apply_end" and isinstance(p.get("changes"), dict):
            if p.get("success", True):
                yield n, at, "files", list(p["changes"])
        elif kind == "response_item" and sub == "message":
            text = text_of(p.get("content"))
            if p.get("role") == "assistant" and text and fresh("assistant", text):
                yield n, at, "assistant", text
            elif p.get("role") == "user" and text and len(fallback) < 200:
                fallback.append((n, at, "human", text))
        elif kind == "response_item" and sub == "agent_message":
            if (text := text_of(p.get("content"))) and len(fallback) < 200:
                fallback.append((n, at, "human", text))
        elif kind == "response_item" and sub in ("function_call", "custom_tool_call"):
            raw = p.get("arguments") if sub == "function_call" else p.get("input")
            args: dict = {}
            if sub == "function_call" and isinstance(raw, str):
                try:
                    args = json.loads(raw)
                except ValueError:
                    pass
            if not isinstance(args, dict):
                args = {}
            command = _codex_command(args.get("cmd") or args.get("command"))
            # exec_command can carry a patch too; digest() reads that from the command.
            patch = raw if not command and isinstance(raw, str) and "*** Begin Patch" in raw else ""
            yield n, at, "tool", {"id": p.get("call_id"), "name": p.get("name"),
                                  "input": {"command": command, "patch": patch}}
        elif kind == "response_item" and sub in ("function_call_output", "custom_tool_call_output"):
            out = p.get("output")
            text = out if isinstance(out, str) else text_of(out)
            code = _EXIT.search(text[:600])
            yield n, at, "result", {"id": p.get("call_id"), "text": text,
                                    "error": bool(code and code[1] != "0")}
    if not asked:
        # Only delegated runs lack a user event. Their task sits in the model input.
        yield from fallback


def agentsview_entries(db, session_id: str) -> Iterator[tuple]:
    """Read a session whose original file is already gone. `line` is the ordinal."""
    row = db.execute("SELECT cwd, git_branch, entrypoint, parent_session_id, relationship_type "
                     "FROM sessions WHERE id=?", (session_id,)).fetchone()
    yield 0, "", "meta", {"cwd": row[0], "branch": row[1], "entrypoint": row[2], "parent": row[3],
                          "subagent": row[4] == "subagent"}
    calls: dict[int, list] = {}
    for message, *call in db.execute(
            "SELECT message_id, COALESCE(tool_use_id, id), tool_name, input_json, result_content "
            "FROM tool_calls WHERE session_id=? ORDER BY id", (session_id,)):
        calls.setdefault(message, []).append(call)
    for mid, n, role, text, at, system, subtype in db.execute(
            "SELECT id, ordinal, role, content, timestamp, is_system, source_subtype FROM messages "
            "WHERE session_id=? ORDER BY ordinal", (session_id,)):
        if subtype == "compact_boundary" or text.startswith(_CONTINUED):
            yield n, at or "", "summary", text
        elif not system and text:
            yield n, at or "", "human" if role == "user" else "assistant", text
        for call_id, name, raw, result in calls.get(mid, []):
            try:
                args = json.loads(raw or "{}")
            except ValueError:
                args = {}
            yield n, at or "", "tool", {"id": call_id, "name": name, "input": args if isinstance(args, dict) else {}}
            if result:
                code = _EXIT.search(result[:600])
                yield n, at or "", "result", {"id": call_id, "text": result,
                                              "error": bool(code and code[1] != "0")}


# --- digest ----------------------------------------------------------------

_EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
_PATCH_FILE = re.compile(r"^\*\*\* (?:Add|Update|Delete) File: (.+?)(?:\\n|$)", re.M)
_COMMIT = re.compile(r"^\[[^\]\n]*?\b([0-9a-f]{7,40})\] (.+)$", re.M)
_COMMIT_RTK = re.compile(r"^ok\b\W*([0-9a-f]{7,40})\b(.*)$", re.M)
_PULL = re.compile(r"https://[\w.-]+/[\w.-]+/[\w.-]+/(?:pull|merge_requests)/\d+")
_CHECK = re.compile(r"\b(?:pytest|unittest|bats|vitest|jest|playwright test|cypress run|tsc|eslint|ruff|mypy|"
                    r"shellcheck|cargo (?:test|clippy|check)|go (?:test|vet)|mvn|gradlew?|verify\.sh|"
                    r"(?:npm|pnpm|yarn|bun)(?: run)? (?:test|lint|build|typecheck|check)[\w:-]*)\b")
_QUIET_FAIL = re.compile(r"^\s*(?:rg|grep|test|\[|diff|ls|find|which|command -v)\b")

_SENTENCE = re.compile(r"(?<=[.!?。])\s+|\n+")
_SIGNALS = {
    "decisions": re.compile(r"결정|선택했|하기로|채택|대신 |이유는|때문에|\bdecid|\bchose\b|\binstead of\b|\bbecause\b|\brationale\b|\btrade-?off", re.I),
    "lessons": re.compile(r"원인은|원인:|근본 원인|교훈|알고 보니|주의할|함정|root cause|turns? out|lesson|gotcha|the (?:real )?(?:bug|cause|problem) (?:is|was)|caused by", re.I),
    "unresolved": re.compile(r"미해결|미완료|미검증|남은 |남아 있|아직 |후속|확인하지 못|못했습니다|하지 않았습니다|보류|"
                             r"\bTODO\b|not (?:yet |been )?(?:verified|tested|run|done|fixed)|unverified|unresolved|remaining|follow-?up|next steps?|blocked", re.I),
}
_PREFERENCE = re.compile(r"항상|앞으로|하지\s?마|하지\s?말|말고|금지|반드시|꼭 |선호|싫|원칙|\balways\b|\bnever\b|\bdon'?t\b|\bprefer|\bfrom now on\b|\bmust\b", re.I)
_SCRATCH = re.compile(r"^(?:/private)?/(?:tmp|var/folders)/")
_AUTOMATED_CWD = re.compile(r"^(?:/private)?/(?:tmp|var/folders)/|observer-sessions|/scratch/loop-")


def _sentences(text: str, pattern: re.Pattern) -> Iterator[str]:
    fenced = re.sub(r"```.*?(?:```|\Z)", "", text, flags=re.S)
    for part in _SENTENCE.split(fenced):
        part = part.strip(" -*#>|\t")
        if 12 <= len(part) and pattern.search(part):
            yield part[:SENTENCE_MAX]


def _command_key(command: str) -> str:
    return " ".join(command.split())[:300]


def digest(entries: Iterator[tuple]) -> dict | None:
    """Fold one session's entries into its digest, or None when it has no turns."""
    meta: dict = {}
    counts: Counter = Counter()
    first = last = ""
    requests: list[dict] = []
    outcomes: list[dict] = []
    summaries: list[dict] = []
    found: dict[str, list[dict]] = {k: [] for k in ("decisions", "lessons", "unresolved", "preferences")}
    known: dict[str, set] = {k: set() for k in found}
    files: Counter = Counter()
    commits: dict[str, dict] = {}
    pulls: dict[str, int] = {}
    checks: dict[str, dict] = {}
    failures: list[dict] = []
    pending: dict = {}
    settled: set = set()
    reply: dict | None = None
    request_keys: set[str] = set()

    def note(kind: str, n: int, text: str, pattern: re.Pattern) -> None:
        for sentence in _sentences(text, pattern):
            if sentence not in known[kind]:
                known[kind].add(sentence)
                found[kind].append({"line": n, "text": sentence})

    for n, at, kind, value in entries:
        if at:
            first, last = min(first or at, at), max(last, at)
        if kind == "bad":
            counts["bad_lines"] += 1
        elif kind == "meta":
            for key, item in value.items():
                if item and not meta.get(key):
                    meta[key] = item
        elif kind == "human":
            text = redact(human_text(value))
            if not text:
                counts["injected"] += 1
                continue
            counts["human"] += 1
            key = hashlib.sha1(text.encode()).hexdigest()
            if key in request_keys:
                counts["repeated"] += 1
                continue
            request_keys.add(key)
            if reply:
                outcomes.append(reply)
                reply = None
            requests.append({"line": n, "at": at, "text": text})
            if text.startswith(_PEER):
                requests[-1]["by"] = "agent"
            else:
                note("preferences", n, text, _PREFERENCE)
        elif kind == "assistant":
            text = redact(value).strip()
            if not text:
                continue
            counts["assistant"] += 1
            reply = {"line": n, "at": at, "text": text}
            if failures and "after" not in failures[-1]:
                failures[-1]["after"] = clip(text, 300)
            for name, pattern in _SIGNALS.items():
                note(name, n, text, pattern)
        elif kind == "summary":
            summaries.append({"line": n, "text": clip(redact(value).strip(), SUMMARY_MAX)})
        elif kind == "files":
            files.update(value)
        elif kind == "tool":
            args = value["input"]
            path = args.get("file_path") or args.get("notebook_path")
            counts["tools"] += 1
            if value["name"] in _EDIT_TOOLS and isinstance(path, str):
                files[path] += 1
            command = args.get("command") if isinstance(args.get("command"), str) else ""
            patch = args.get("patch") or (command if "*** Begin Patch" in command else "")
            if patch:
                files.update(m.strip().strip('"') for m in _PATCH_FILE.findall(patch))
            pending[value["id"]] = n, value["name"] or "", command
        elif kind == "result":
            origin = pending.pop(value["id"], None)
            if origin is None:
                continue
            start, name, command = origin
            output = value["text"]
            shown = redact(_command_key(command)) or name
            if "git" in command:
                for pattern in (_COMMIT, _COMMIT_RTK):
                    if pattern is _COMMIT_RTK and "commit" not in command:
                        continue
                    for sha, subject in pattern.findall(output):
                        commits.setdefault(sha, {"line": n, "sha": sha, "subject": redact(subject.strip())[:200]})
            if "pr create" in command or "pull_request_create" in name:
                for url in _PULL.findall(output):
                    pulls.setdefault(url, n)
            if _CHECK.search(command):
                checks.pop(shown, None)
                checks[shown] = {"line": n, "command": shown, "ok": not value["error"]}
            if value["error"]:
                detail = re.sub(r"^(?:Exit code:? \d+|Chunk ID:.*|Wall time:.*|Process exited.*|Original token count:.*|Output:)\s*", "",
                                output[:20_000], flags=re.M).strip()
                if _QUIET_FAIL.match(command) and len(detail) < 5:
                    continue
                counts["failures"] += 1
                failures.append({"line": n, "command": clip(shown, 300), "error": clip(redact(detail), 500)})
            elif command:
                for item in failures:
                    if item["command"] == clip(shown, 300) and "resolved" not in item:
                        item["resolved"] = n
    if reply:
        outcomes.append(reply)
    if not requests and not outcomes:
        return None

    cwd = str(meta.get("cwd") or "")
    role = ("subagent" if meta.get("subagent") else
            "automated" if meta.get("exec") or _AUTOMATED_CWD.search(cwd) or not requests else "user")
    for item in requests:
        cap = REQUEST_MAX if role == "user" and "by" not in item else DELEGATED_MAX
        if len(item["text"]) > cap:
            item.update(truncated=len(item["text"]), text=clip(item["text"], cap))
    for item in outcomes[:-1]:
        item["text"] = clip(item["text"], TURN_MAX)
    if outcomes:
        outcomes[-1]["text"] = clip(outcomes[-1]["text"], FINAL_MAX)
    if role != "user":
        # A prompt another agent wrote says nothing about what the user prefers.
        found["preferences"] = []
    dropped = {}
    lists = {**found, "outcomes": outcomes, "failures": failures, "checks": list(checks.values())}
    for name, items in lists.items():
        limit = LIMITS[name] * (USER_LIMIT_FACTOR if role == "user" else 1)
        if len(items) > limit:
            # Keep the opening and, mostly, the end state.
            dropped[name] = len(items) - limit
            lists[name] = items[:limit // 4] + items[-(limit - limit // 4):]
    result = {
        "schema": SCHEMA, "session_id": meta.get("id") or "", "parent": meta.get("parent") or "",
        "role": role, "cwd": cwd, "branch": meta.get("branch") or "", "entrypoint": meta.get("entrypoint") or "",
        "started": first, "ended": last, "requests": requests,
        "summaries": summaries if role == "user" else summaries[-4:], **lists,
        "files": dict(sorted(files.items())), "commits": list(commits.values()), "pulls": sorted(pulls),
        "counts": dict(sorted(counts.items())), "dropped": dropped,
    }
    result["importance"], result["reasons"] = classify(result)
    return result


def classify(d: dict) -> tuple[str, list[str]]:
    """high: user work with durable effects. low: nothing beyond a delegated or one-off answer."""
    kept_files = [f for f in d["files"] if not _SCRATCH.match(f)]
    reasons = [name for name, hit in (
        ("commits", d["commits"]), ("pull-requests", d["pulls"]), ("files", kept_files),
        ("preferences", d["preferences"]), ("decisions", len(d["decisions"]) >= 3),
        ("multi-turn", d["role"] == "user" and sum("by" not in r for r in d["requests"]) >= 4), ("lessons", d["lessons"])) if hit]
    durable = {"commits", "pull-requests", "files", "preferences", "decisions", "multi-turn"} & set(reasons)
    if d["role"] == "user":
        return ("high" if durable else "medium"), reasons or ["user-request"]
    if {"commits", "pull-requests", "files"} & set(reasons):
        return "medium", reasons
    return "low", reasons or [d["role"]]
