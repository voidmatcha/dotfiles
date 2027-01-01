#!/bin/bash
set -euo pipefail

# Read hook payload from stdin with a 5s timeout. Claude Code has had reports
# of stdin not being closed (issues #240, #459) which would hang bash hooks
# forever. We use bash builtin `read -t` rather than coreutils `timeout(1)`
# because the latter isn't on stock macOS. On EOF (success path for hook
# input) `read -rd ''` exits non-zero but payload still contains the data;
# on timeout the exit code is >128 and payload is empty/partial.
payload=""
if ! IFS= read -rd '' -t 5 payload; then
  rc=$?
  if [ "$rc" -gt 128 ]; then
    echo "pretool-guard: stdin read timed out after 5s — allowing tool call" >&2
    exit 0
  fi
fi
if [ -z "$payload" ]; then
  echo "pretool-guard: empty stdin — allowing tool call" >&2
  exit 0
fi

# The checks live in a separate file and the payload goes through a pipe, so the
# guard never needs a temporary file. Bash writes one for every heredoc and
# here-string; on a full disk that failed and denied every command, including
# the ones that would have freed space. A pipe also avoids the argv size limit.
# This script runs through a symlink in ~/.claude/hooks, so follow it first.
source_path="${BASH_SOURCE[0]}"
while [ -L "$source_path" ]; do
  link_target="$(readlink "$source_path")"
  case "$link_target" in
    /*) source_path="$link_target" ;;
    *) source_path="$(dirname "$source_path")/$link_target" ;;
  esac
done
guard="$(dirname "$source_path")/pretool_guard.py"

# Any inspection failure denies.
if ! guard_output="$(printf '%s' "$payload" | python3 -I "$guard")"; then
  printf '%s\n' '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"pretool-guard could not inspect this command"}}'
  exit 0
fi
[ -z "$guard_output" ] || printf '%s\n' "$guard_output"
