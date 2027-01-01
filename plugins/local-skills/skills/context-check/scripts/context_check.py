#!/usr/bin/env python3
"""Advisory context/cache policy for Claude and Codex sessions.

Run on demand with prompt-size evidence and optional usage probes.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

PROMPT_WARN_CHARS = 8_000
PROMPT_RED_CHARS = 20_000


@dataclass
class Signal:
    name: str
    status: str
    detail: str
    severity: str = "info"  # info|warn|red


@dataclass
class Recommendation:
    action: str
    confidence: str
    reason: str
    if_new_or_disposable: str = "clear"
    if_same_task: str = "continue"
    if_cross_tool_or_poisoned: str = "handover"


def _severity_rank(severity: str) -> int:
    return {"info": 0, "warn": 1, "red": 2}.get(severity, 0)


def _run_command(cmd: list[str], timeout: int = 8) -> tuple[int | None, str, str]:
    try:
        proc = subprocess.run(cmd, text=True, capture_output=True, timeout=timeout, check=False)
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except FileNotFoundError:
        return None, "", "not installed"
    except subprocess.TimeoutExpired:
        return None, "", f"timed out after {timeout}s"
    except Exception as exc:  # pragma: no cover - defensive fail-open
        return None, "", str(exc)


def _find_numeric_keys(obj: Any, interesting: tuple[str, ...], found: list[tuple[str, float]]) -> None:
    if isinstance(obj, dict):
        for key, value in obj.items():
            lower = str(key).lower()
            if isinstance(value, (int, float)) and any(part in lower for part in interesting):
                found.append((str(key), float(value)))
            elif isinstance(value, (dict, list)):
                _find_numeric_keys(value, interesting, found)
    elif isinstance(obj, list):
        for item in obj[:50]:
            _find_numeric_keys(item, interesting, found)


def _collect_agentsview_signal() -> Signal:
    binary = shutil.which("agentsview")
    if not binary:
        return Signal("agentsview", "unavailable", "agentsview not found", "info")
    code, stdout, stderr = _run_command([binary, "stats", "--format", "json"], timeout=8)
    if code is None:
        return Signal("agentsview", "unavailable", stderr or "agentsview unavailable", "info")
    if code != 0:
        return Signal("agentsview", "error", stderr[:240] or f"agentsview exited {code}", "warn")
    try:
        parsed = json.loads(stdout)
    except Exception:
        return Signal("agentsview", "observed", "stats command returned non-JSON output", "warn")

    numeric: list[tuple[str, float]] = []
    _find_numeric_keys(parsed, ("peak", "context", "cache", "token", "session"), numeric)
    top = sorted(numeric, key=lambda item: abs(item[1]), reverse=True)[:4]
    if top:
        detail = ", ".join(f"{key}={value:,.0f}" for key, value in top)
    else:
        detail = "stats JSON parsed; no obvious context/cache numeric keys found"
    return Signal("agentsview", "observed", detail, "info")


def _collect_ccusage_signal() -> Signal:
    binary = shutil.which("ccusage")
    if not binary:
        return Signal("ccusage", "unavailable", "ccusage not found", "info")
    code, stdout, stderr = _run_command([binary, "daily", "--json"], timeout=8)
    if code is None:
        return Signal("ccusage", "unavailable", stderr or "ccusage unavailable", "info")
    if code != 0:
        return Signal("ccusage", "error", stderr[:240] or f"ccusage exited {code}", "warn")
    try:
        parsed = json.loads(stdout)
    except Exception:
        return Signal("ccusage", "observed", "daily command returned non-JSON output", "warn")
    rows = parsed.get("daily") or parsed.get("data") or parsed.get("days") if isinstance(parsed, dict) else None
    if isinstance(rows, list):
        return Signal("ccusage", "observed", f"{len(rows)} daily usage rows available (historical spend signal only)", "info")
    return Signal("ccusage", "observed", "daily JSON parsed (historical spend signal only)", "info")


def _pick_recommendation(signals: list[Signal], intent: str) -> Recommendation:
    max_severity = max((_severity_rank(signal.severity) for signal in signals), default=0)
    red_names = {signal.name for signal in signals if signal.severity == "red"}
    warn_names = {signal.name for signal in signals if signal.severity == "warn"}

    if intent == "handover":
        return Recommendation("handover", "high", "handover intent was explicit", if_same_task="handover")
    if intent in {"new-task", "disposable"} and max_severity >= 1:
        return Recommendation("clear", "medium", "context is not worth preserving for a new/disposable task", if_same_task="compact")

    if red_names:
        reason = "red signal(s): " + ", ".join(sorted(red_names))
        return Recommendation("compact", "medium", reason, if_same_task="compact")
    if warn_names:
        reason = "warning signal(s): " + ", ".join(sorted(warn_names))
        return Recommendation("continue-with-checkpoint", "low", reason, if_same_task="compact if important context must be preserved")
    if not any(signal.name == "prompt_size" and signal.status == "observed" for signal in signals):
        return Recommendation("continue", "low", "live prompt pressure is unknown")
    return Recommendation("continue", "medium", "no high-pressure signal found")


def _format_text_report(reco: Recommendation, signals: list[Signal]) -> str:
    lines = [
        "Context Check",
        f"Recommendation: {reco.action} ({reco.confidence} confidence)",
        f"Reason: {reco.reason}",
        "",
        "Policy:",
        f"- Same task with useful context: {reco.if_same_task}",
        f"- New/disposable task: {reco.if_new_or_disposable}",
        f"- Cross-tool/tab transfer or poisoned context: {reco.if_cross_tool_or_poisoned}",
        "",
        "Evidence:",
    ]
    for signal in signals:
        lines.append(f"- {signal.name}: {signal.status}; {signal.detail}; severity={signal.severity}")
    lines.append("")
    lines.append("Note: this is advisory; do not auto-run /clear, /compact, or a handoff.")
    return "\n".join(lines)


def cmd_diagnose(args: argparse.Namespace) -> int:
    cwd = str(Path(args.cwd or os.getcwd()).expanduser())
    signals: list[Signal] = []
    if args.prompt:
        size = len(args.prompt)
        severity = "red" if size >= PROMPT_RED_CHARS else "warn" if size >= PROMPT_WARN_CHARS else "info"
        signals.append(Signal("prompt_size", "observed", f"current prompt is {size:,} chars", severity))
    else:
        signals.append(Signal("prompt_size", "unknown", "no current prompt provided"))
    if not args.local_only:
        signals.append(_collect_agentsview_signal())
        if args.include_ccusage:
            signals.append(_collect_ccusage_signal())

    reco = _pick_recommendation(signals, args.intent)
    if args.json:
        print(
            json.dumps(
                {
                    "recommendation": asdict(reco),
                    "signals": [asdict(signal) for signal in signals],
                    "cwd": cwd,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(_format_text_report(reco, signals))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Advisory context/cache decision helper for Claude and Codex.")
    sub = parser.add_subparsers(dest="command", required=True)

    diagnose = sub.add_parser("diagnose", help="manual diagnosis; may call agentsview and ccusage when installed")
    diagnose.add_argument("--cwd", default=None)
    diagnose.add_argument("--intent", choices=["current", "new-task", "disposable", "handover"], default="current")
    diagnose.add_argument("--prompt", default="", help="optional prompt text to include in prompt-size analysis")
    diagnose.add_argument("--local-only", action="store_true", help="skip agentsview/ccusage probes")
    diagnose.add_argument("--include-ccusage", action="store_true", help="also run ccusage; slower and historical, so disabled by default")
    diagnose.add_argument("--json", action="store_true")
    diagnose.set_defaults(func=cmd_diagnose)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
