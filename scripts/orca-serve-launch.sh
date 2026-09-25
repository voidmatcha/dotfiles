#!/bin/bash
set -euo pipefail

# LaunchAgent wrapper for the headless Orca runtime (`orca serve`).
# The desktop app and the headless server both host the Orca runtime, so the
# server is only started while the app is not running. What happens when the app is
# opened after the server is already up has not been verified.
# Reachability is Tailscale Serve -> 127.0.0.1:$ORCA_SERVE_PORT (see services.sh).
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:/usr/bin:/bin:/Applications/Tailscale.app/Contents/MacOS"

ORCA="${ORCA_BIN:-/Applications/Orca.app/Contents/Resources/bin/orca}"
PORT="${ORCA_SERVE_PORT:-1533}"

if [ ! -x "$ORCA" ]; then
  echo "[orca-serve] Orca CLI not found at $ORCA — install the app from https://github.com/stablyai/orca/releases" >&2
  exit 78
fi

while "$ORCA" status 2>/dev/null | grep -q '^appRunning: true'; do
  sleep 60
done

pairing_address="${ORCA_PAIRING_ADDRESS:-}"
if [ -z "$pairing_address" ] && command -v tailscale >/dev/null 2>&1; then
  dns_name="$(tailscale status --json 2>/dev/null \
    | python3 -c 'import json,sys; print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))' 2>/dev/null || true)"
  [ -z "$dns_name" ] || pairing_address="wss://${dns_name}:${PORT}"
fi

args=(serve --port "$PORT")
[ -z "$pairing_address" ] || args+=(--pairing-address "$pairing_address")
exec "$ORCA" "${args[@]}"
