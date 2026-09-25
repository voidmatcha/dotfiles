#!/bin/bash
set -euo pipefail

# Print one concise label for the current agent surface.
#
# Priority:
#   1. Explicit AGENT_SESSION_LABEL override
#   2. Agent runtime session IDs
#   3. Current directory basename

max_len="${AGENT_SESSION_LABEL_MAX:-80}"
case "$max_len" in
  ''|*[!0-9]*) max_len=80 ;;
esac

clean_label() {
  local value="$1"
  # Keep status lines compact and single-line. macOS sed/cut are enough here.
  value="$(printf '%s' "$value" | tr '\r\n\t' '   ' | sed -E 's/[[:space:]]+/ /g; s/^ //; s/ $//')"
  if [ "${#value}" -gt "$max_len" ]; then
    value="${value:0:max_len}"
  fi
  printf '%s\n' "$value"
}

if [ -n "${AGENT_SESSION_LABEL:-}" ]; then
  clean_label "$AGENT_SESSION_LABEL"
  exit 0
fi

if [ -n "${CODEX_SESSION_ID:-}" ]; then
  clean_label "codex:${CODEX_SESSION_ID}"
  exit 0
fi
if [ -n "${CLAUDE_SESSION_ID:-}" ]; then
  clean_label "claude:${CLAUDE_SESSION_ID}"
  exit 0
fi

clean_label "dir:$(basename "${PWD:-$HOME}")"
