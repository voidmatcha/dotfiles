#!/bin/bash
set -euo pipefail

# LaunchAgent has a minimal PATH; restore Homebrew.
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"

if ! command -v code-server >/dev/null 2>&1; then
  echo "[code-server] code-server not found in PATH — install with 'brew install code-server'" >&2
  exit 78
fi

# code-server reads ~/.config/code-server/config.yaml (bind-addr, auth, password).
exec code-server
