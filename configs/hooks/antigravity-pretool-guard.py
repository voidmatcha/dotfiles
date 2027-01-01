#!/usr/bin/env python3
"""Run pretool-guard.sh for Antigravity's run_command tool.

Antigravity ignores a PreToolUse hook that crashes, times out or exits
non-zero, so every path here exits 0 with an explicit decision and any
inspection failure denies the command.
"""
import json
from pathlib import Path
import subprocess
import sys

GUARD = Path(__file__).resolve().with_name("pretool-guard.sh")


def decide(raw):
    call = json.loads(raw)["toolCall"]
    if call["name"] != "run_command":
        return {"decision": "allow"}
    command = call["args"]["CommandLine"]
    if not isinstance(command, str):
        raise ValueError("CommandLine is not a string")
    payload = {"hook_event_name": "PreToolUse", "tool_name": "Bash",
               "tool_input": {"command": command}}
    # Stay under the 10 second limit registered by scripts/antigravity.sh.
    result = subprocess.run(["/bin/bash", str(GUARD)], input=json.dumps(payload),
                            capture_output=True, text=True, timeout=8, check=True)
    if not result.stdout.strip():
        return {"decision": "allow"}
    verdict = json.loads(result.stdout)["hookSpecificOutput"]
    if verdict["permissionDecision"] == "allow":
        return {"decision": "allow"}
    return {"decision": "deny", "reason": verdict["permissionDecisionReason"]}


if __name__ == "__main__":
    try:
        answer = decide(sys.stdin.read())
    except Exception as exc:  # A crash would let the command through.
        answer = {"decision": "deny",
                  "reason": f"pretool-guard could not inspect this command ({type(exc).__name__})"}
    print(json.dumps(answer))
