#!/bin/bash
set -euo pipefail
TAG="services"
# shellcheck source=scripts/lib/common.sh
source "$(cd "$(dirname "$0")" && pwd)/lib/common.sh"

# Installs LaunchAgents for code-server, orca serve, and caffeinate, but skips loading LaunchAgents when dependencies are missing.
# Each installed service runs at
# login and is auto-restarted (KeepAlive=true). code-server binds to 127.0.0.1 (kernel-
# level isolation) and is exposed via `tailscale serve` so the public-facing
# transport is HTTPS over the tailnet (cert from Tailscale, not from the app).

LAUNCH_AGENTS_DIR="$HOME/Library/LaunchAgents"

# Same ownership guard as in macos.sh (kept here too since services.sh can be
# run standalone). See macos.sh for the rationale.
if [ -d "$LAUNCH_AGENTS_DIR" ] && [ ! -w "$LAUNCH_AGENTS_DIR" ]; then
  if $DRY_RUN; then
    info "[dry-run] sudo chown -R $(whoami):staff $LAUNCH_AGENTS_DIR"
  elif sudo_ok "chown $LAUNCH_AGENTS_DIR"; then
    warn "$LAUNCH_AGENTS_DIR is not writable — fixing ownership (sudo)"
    sudo chown -R "$(whoami):$(id -gn)" "$LAUNCH_AGENTS_DIR"
  fi
fi

install_agent() {
  local label="$1"
  local plist_src="$2"
  local wrapper_src="$3"
  local wrapper_dst
  wrapper_dst="$HOME/.local/bin/$(basename "$wrapper_src")"
  local plist_dst="$LAUNCH_AGENTS_DIR/${label}.plist"

  if $DRY_RUN; then
    info "[dry-run] would install wrapper to $wrapper_dst and load $label"
    return 0
  fi

  mkdir -p "$LAUNCH_AGENTS_DIR" "$HOME/Library/Logs" "$HOME/.local/bin"
  install -m 755 "$wrapper_src" "$wrapper_dst"
  sed -e "s|__WRAPPER_PATH__|$wrapper_dst|g" \
      -e "s|__HOME__|$HOME|g" \
      -e "s|__ORCA_SERVE_PORT__|$ORCA_SERVE_PORT|g" \
      -e "s|__ORCA_BIN__|$(printf '%s' "$ORCA_BIN" | sed 's/[&|\\]/\\&/g')|g" \
      "$plist_src" > "$plist_dst"
  if ! plutil -lint "$plist_dst" >/dev/null; then
    warn "Rendered LaunchAgent plist is invalid: $plist_dst"
    return 0
  fi

  launchctl bootout "gui/$(id -u)/$label" 2>/dev/null || true
  local bootstrap_output
  if ! bootstrap_output=$(launchctl bootstrap "gui/$(id -u)" "$plist_dst" 2>&1); then
    # bootout returns before launchd finishes tearing the service down; an
    # immediate bootstrap can race it and fail with "5: Input/output error".
    # One delayed retry clears it.
    sleep 2
    if ! bootstrap_output=$(launchctl bootstrap "gui/$(id -u)" "$plist_dst" 2>&1); then
      warn "LaunchAgent bootstrap failed for $label; leaving plist installed but continuing."
      while IFS= read -r line; do
        [ -n "$line" ] && warn "  $line"
      done <<< "$bootstrap_output"
      warn "Debug manually with: launchctl bootstrap gui/$(id -u) $plist_dst"
      warn "Then check logs: tail -n 80 $HOME/Library/Logs/${label##*.}.err.log"
      return 0
    fi
  fi

  info "LaunchAgent installed: $label"
}

# ── code-server: brew-managed, scaffold config if missing ──
code_server_ready=false
if ! command -v code-server >/dev/null 2>&1; then
  warn "code-server not in PATH. Run 'brew bundle --file=$DOTFILES_DIR/Brewfile' first."
elif $DRY_RUN; then
  code_server_ready=true
else
  code_server_ready=true
fi

CODE_SERVER_CONFIG="$HOME/.config/code-server/config.yaml"
if [ ! -f "$CODE_SERVER_CONFIG" ]; then
  if $DRY_RUN; then
    info "[dry-run] would scaffold $CODE_SERVER_CONFIG"
  else
    mkdir -p "$(dirname "$CODE_SERVER_CONFIG")"
    # Generate a random password so the default install is not unauthenticated.
    pw=$(openssl rand -hex 12)
    cat > "$CODE_SERVER_CONFIG" <<EOF
bind-addr: 127.0.0.1:8088
auth: password
password: $pw
cert: false
EOF
    warn "Scaffolded $CODE_SERVER_CONFIG with a random password."
    warn "View it with: cat $CODE_SERVER_CONFIG"
  fi
elif ! grep -Eq '^[[:space:]]*bind-addr:[[:space:]]*127\.0\.0\.1:8088[[:space:]]*$' "$CODE_SERVER_CONFIG"; then
  warn "$CODE_SERVER_CONFIG does not bind to 127.0.0.1:8088."
  warn "For tailnet-only access, set: bind-addr: 127.0.0.1:8088"
fi

# Always lock the password file down — the chmod inside the scaffold branch
# only runs on a fresh install. Pre-existing files (e.g. from a prior
# code-server install that defaulted to 0644) need this.
if [ -f "$CODE_SERVER_CONFIG" ] && ! $DRY_RUN; then
  chmod 600 "$CODE_SERVER_CONFIG"
fi

if $code_server_ready; then
  install_agent "com.user.code-server" \
                "$DOTFILES_DIR/configs/com.user.code-server.plist" \
                "$DOTFILES_DIR/scripts/code-server-launch.sh"
else
  warn "Skipping code-server LaunchAgent because code-server is not available."
fi

# ── orca: headless runtime server (the app is installed manually: no Homebrew cask) ──
# The LaunchAgent gets this same path, so an Orca.app outside /Applications works.
ORCA_BIN="${ORCA_BIN:-/Applications/Orca.app/Contents/Resources/bin/orca}"
if [ -x "$ORCA_BIN" ] || $DRY_RUN; then
  install_agent "com.user.orca-serve" \
                "$DOTFILES_DIR/configs/com.user.orca-serve.plist" \
                "$DOTFILES_DIR/scripts/orca-serve-launch.sh"
  # Orca's own /usr/local/bin/orca can be a root-owned mode-700 symlink that the
  # user cannot readlink, so the launcher fails to find Orca.app. ~/.local/bin
  # precedes /usr/local/bin on PATH; a user-owned link there shadows it.
  orca_cli="$ORCA_BIN"
  # Only create or refresh a link we own: a missing path, or a symlink already
  # pointing into an Orca.app. Anything else the user put there is kept.
  orca_link="$HOME/.local/bin/orca"
  orca_link_target="$(readlink "$orca_link" 2>/dev/null || true)"
  if [ -e "$orca_link" ] || [ -L "$orca_link" ]; then
    case "$orca_link_target" in
      "$ORCA_BIN"|*/Orca.app/Contents/Resources/bin/orca) orca_link_ours=true ;;
      *) orca_link_ours=false ;;
    esac
  else
    orca_link_ours=true
  fi
  if ! $orca_link_ours; then
    warn "Keeping existing $orca_link (not an Orca.app link); Orca CLI may resolve elsewhere on PATH."
  elif $DRY_RUN; then
    info "[dry-run] ln -sfn $orca_cli $orca_link"
  else
    mkdir -p "$HOME/.local/bin"
    ln -sfn "$orca_cli" "$orca_link"
  fi
else
  warn "Skipping orca-serve LaunchAgent because Orca.app is not installed (no Homebrew cask; get it from https://github.com/stablyai/orca/releases)."
fi

# ── caffeinate: keep the Mac awake on AC for remote access ──
# caffeinate is built into macOS (no install, no sudo). `-s` prevents system sleep
# only on AC power (battery still sleeps), and the assertion exists only while the
# process runs — so this LaunchAgent keeps Tailscale SSH / code-server / orca serve
# reachable without any persistent pmset change. (Lid-closed sleep is not covered;
# that needs `sudo pmset -c disablesleep 1`.)
install_agent "com.user.caffeinate" \
              "$DOTFILES_DIR/configs/com.user.caffeinate.plist" \
              "$DOTFILES_DIR/scripts/caffeinate-launch.sh"

# ── Auto-attach to tailnet via tailscale serve ──
# `tailscale serve` config is persisted by tailscaled, so re-running with the
# same args is a no-op. It is on by default (tailnet-only; Funnel is never used)
# and skipped quietly when Tailscale is missing or logged out. Opt out with
# ENABLE_TAILSCALE_SERVE=0. Keep Tailscale ACLs limited to your own devices.
if $DRY_RUN; then
  info "[dry-run] tailscale serve is on by default; opt out with ENABLE_TAILSCALE_SERVE=0"
  info "[dry-run] tailscale serve --bg --https=$CODE_SERVER_TAILNET_PORT --set-path=/ http://localhost:8088"
  info "[dry-run] tailscale serve --bg --https=$ORCA_SERVE_PORT --set-path=/ http://127.0.0.1:$ORCA_SERVE_PORT"
elif [ "${ENABLE_TAILSCALE_SERVE:-1}" = "1" ] && command -v tailscale >/dev/null 2>&1 && tailscale status >/dev/null 2>&1; then
  tailscale serve --bg --https="$CODE_SERVER_TAILNET_PORT" --set-path=/ http://localhost:8088     || warn "tailscale serve (code-server) failed — run manually after login"
  tailscale serve --bg --https="$ORCA_SERVE_PORT" --set-path=/ "http://127.0.0.1:$ORCA_SERVE_PORT" || warn "tailscale serve (orca) failed — run manually after login"
  info "Tailnet exposure: code-server on :$CODE_SERVER_TAILNET_PORT, orca on :$ORCA_SERVE_PORT (HTTPS via *.ts.net cert)"
else
  if [ "${ENABLE_TAILSCALE_SERVE:-1}" != "1" ]; then
    warn "Skipping tailscale serve config (ENABLE_TAILSCALE_SERVE=0)."
  else
    warn "Tailscale not installed or not logged in — skipping serve config."
  fi
  warn "Run after login if desired:"
  warn "  bash scripts/services.sh"
  warn "  tailscale serve --bg --https=$CODE_SERVER_TAILNET_PORT --set-path=/ http://localhost:8088"
  warn "  tailscale serve --bg --https=$ORCA_SERVE_PORT --set-path=/ http://127.0.0.1:$ORCA_SERVE_PORT"
fi

info "services setup done"
