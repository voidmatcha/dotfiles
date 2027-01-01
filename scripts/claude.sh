#!/bin/bash
set -euo pipefail
TAG="claude"
# shellcheck source=scripts/lib/common.sh
source "$(cd "$(dirname "$0")" && pwd)/lib/common.sh"

info "Setting up Claude Code..."

# ── Claude Code binary (native install) ──
# Install the native build into ~/.local instead of via Homebrew. The cask
# lags upstream and is shadowed by ~/.local/bin on PATH anyway, while the
# native build self-manages versions through `claude update`. Provision by
# downloading the official installer and running it from disk — curl-pipe-bash
# is denied by our pretool-guard, and download-then-run lets the script be
# inspected first. An explicit --upgrade checks an installed binary; setup-only
# reruns preserve it. A missing binary uses the stable installer.
install_claude_code() {
  if command -v claude &>/dev/null; then
    info "claude present ($(claude --version 2>/dev/null | awk '{print $1}'))"
    if $UPGRADE; then
      if $DRY_RUN; then
        info "[dry-run] claude update"
      else
        with_timeout 120 claude update </dev/null \
          || warn "claude update failed/timed out (continuing with the installed build)"
      fi
    fi
    return 0
  fi

  if $DRY_RUN; then
    info "[dry-run] download https://claude.ai/install.sh and run it (native build, stable channel)"
    return 0
  fi

  local installer
  installer=$(mktemp)
  if download_verified "https://claude.ai/install.sh" \
      2c5506d110560bf618bbe88f678f2c2a0047c86a9c6585fc84976120b1de0b44 "$installer" && bash "$installer"; then
    info "Installed Claude Code native build to ~/.local"
  else
    warn "Claude Code native install failed — install manually: https://docs.claude.com/en/docs/claude-code/setup"
  fi
  rm -f "$installer"

  # The native installer drops the binary in ~/.local/bin; make it visible to
  # the rest of this script (claude plugin / mcp …) even if PATH wasn't
  # refreshed in this shell.
  command -v claude &>/dev/null || export PATH="$HOME/.local/bin:$PATH"
  if ! command -v claude &>/dev/null; then
    warn "Claude Code is still unavailable after the native install attempt"
    return 1
  fi
}
install_claude_code

# npm 11.x breaks npx for packages not in package.json.
ensure_npm_global_latest "skills" "skills" \
  || warn "skills CLI install/update failed — continuing with the installed version"

# Repo-local skills/plugin bundle. This keeps locally-authored skills in this
# repository and installs them through the same setup path instead of scattering
# copies under ~/.claude or ~/.codex.
if [ -x "$DOTFILES_DIR/scripts/skills.sh" ]; then
  bash "$DOTFILES_DIR/scripts/skills.sh" claude
fi

remove_tracked_claude_local_marketplace() {
  local settings_file="$DOTFILES_DIR/configs/claude-settings.json"
  [ -f "$settings_file" ] || return 0

  if ! command -v python3 &>/dev/null; then
    warn "python3 not found — cannot clean machine-local Claude marketplace entry"
    return 0
  fi

  local changed
  changed=$(python3 - "$settings_file" <<'PY'
import json
import sys
from pathlib import Path

path = Path(sys.argv[1])
cfg = json.loads(path.read_text())
marketplaces = cfg.get("extraKnownMarketplaces")
if not isinstance(marketplaces, dict):
    raise SystemExit(0)

# Any directory-source marketplace with a home-anchored path is machine-local
# pollution: `claude plugin marketplace add` persists such registrations into
# settings.json, and when that lands in the tracked file it breaks installs on
# other machines/usernames. Repo-local skills.sh re-registers its marketplace
# on every install, so stripping these paths from tracked settings loses nothing.
home_prefixes = ("/" + "Users" + "/", "/" + "home" + "/")
stale = [
    name for name, entry in marketplaces.items()
    if isinstance(entry, dict)
    and isinstance(entry.get("source"), dict)
    and entry["source"].get("source") == "directory"
    and entry["source"].get("path", "").startswith(home_prefixes)
]
if stale:
    for name in stale:
        del marketplaces[name]
    if not marketplaces:
        del cfg["extraKnownMarketplaces"]
    path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n")
    print("changed")
PY
)

  if [ "$changed" = "changed" ]; then
    info "Removed machine-local Claude marketplace path from shared settings"
  fi
}

if ! $DRY_RUN; then
  remove_tracked_claude_local_marketplace
fi

PLUGINS=(
  "security-guidance@claude-plugins-official"
  # Native code intelligence: automatic diagnostics after edits plus the LSP
  # tool (definition, references, hover, symbols). Binaries come from the
  # Brewfile (pyright, typescript-language-server, jdtls).
  "pyright-lsp@claude-plugins-official"
  "typescript-lsp@claude-plugins-official"
  "jdtls-lsp@claude-plugins-official"
)

info "Installing Claude Code Plugins..."

# `claude plugin` is interactive when the marketplace/plugin is already
# registered (confirmation prompt) — and stdin redirect doesn't bypass it
# because Claude Code reads from /dev/tty. So we check state JSON first and
# route to install or update accordingly. 180s timeout is the last-resort
# safety net for first-time installs that legitimately stall.
INSTALLED_PLUGINS_JSON="$HOME/.claude/plugins/installed_plugins.json"
# A plugin key can hold entries from several project/user scopes. Setup owns
# only the user entry; project installations belong to those projects.
# shellcheck disable=SC2016 # jq variables are passed via --arg.
INSTALLED_PLUGIN_FILTER='any(.plugins[$p][]?; .scope == "user")'

# Refresh every registered marketplace before the install/update pass. Without
# this, `claude plugin update` compares against a stale cached manifest and
# reports "already up to date" even when upstream has newer releases. Bare
# `marketplace update` refreshes all of them.
if $DRY_RUN; then
  info "[dry-run] claude plugin marketplace update"
else
  with_timeout 180 claude plugin marketplace update </dev/null >/dev/null \
    || warn "marketplace refresh failed/timed out — plugin updates may be stale"
fi

# Keep installed plugins current as well as installing missing ones.
for plugin in "${PLUGINS[@]}"; do
  if $DRY_RUN; then
    info "[dry-run] claude plugin install-or-update $plugin"
  elif json_entry_exists "$INSTALLED_PLUGINS_JSON" "$INSTALLED_PLUGIN_FILTER" --arg p "$plugin"; then
    if with_timeout 300 claude plugin update "$plugin" </dev/null; then
      info "Checked for updates: $plugin"
    else
      warn "Update check failed for $plugin (timeout or error — re-run manually if needed)"
    fi
  else
    if with_timeout 180 claude plugin install "$plugin" </dev/null; then
      info "Installed plugin: $plugin"
    else
      info "⚠️  Failed plugin: $plugin (timeout or error — re-run manually if needed)"
    fi
  fi
done

if $DRY_RUN; then
  info "[dry-run] claude plugin list"
else
  with_timeout 30 claude plugin list </dev/null || warn "claude plugin list failed/timed out — verify plugin activation manually"
fi

# ── MCP servers (user scope) ──
# Claude Code stores user-scope MCP entries in ~/.claude.json (managed via
# `claude mcp add-json`). Symlinking configs/mcp.json into ~/.claude/.mcp.json
# does NOT work — verified: `claude mcp add --scope user` writes to
# ~/.claude.json directly.
restore_mcp_entry() {
  local name="$1" entry="$2"
  with_timeout 30 claude mcp remove --scope user "$name" >/dev/null 2>&1 || true
  with_timeout 30 claude mcp add-json --scope user "$name" "$entry" >/dev/null 2>&1 || return 1
  # shellcheck disable=SC2016 # jq variables are passed via --arg/--argjson.
  json_entry_exists "$HOME/.claude.json" '.mcpServers[$n] == $e' \
    --arg n "$name" --argjson e "$entry"
}

register_mcp_from_file() {
  local mcp_file="$1"
  if [ ! -f "$mcp_file" ]; then
    return 0
  fi
  if $DRY_RUN; then
    local preview_names preview_name
    if command -v python3 &>/dev/null; then
      preview_names=$(python3 - "$mcp_file" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as handle:
    data = json.load(handle)
servers = data.get("mcpServers")
if not isinstance(servers, dict) or not all(isinstance(name, str) and name for name in servers):
    raise SystemExit("mcpServers must be an object with non-empty string keys")
if not all(isinstance(entry, dict) for entry in servers.values()):
    raise SystemExit("every MCP entry must be an object")
for name in sorted(servers):
    print(name)
PY
      ) || {
        warn "invalid MCP configuration: $mcp_file"
        return 1
      }
      while IFS= read -r preview_name; do
        [ -z "$preview_name" ] || \
          info "[dry-run] claude mcp add-json --scope user $preview_name '<redacted>'"
      done <<< "$preview_names"
    else
      info "[dry-run] register user-scope MCP servers from $mcp_file (entry JSON hidden)"
    fi
    return 0
  fi
  if ! command -v jq &>/dev/null || ! command -v claude &>/dev/null; then
    warn "jq or claude not available — cannot register MCPs from $mcp_file"
    return 1
  fi

  local names registration_failed=0
  names=$(jq -r '.mcpServers | keys[]' "$mcp_file" 2>/dev/null)
  while IFS= read -r name; do
    [ -z "$name" ] && continue
    local raw_entry entry old_entry install_status rollback_status
    # Use --arg to safely pass the key (avoids jq filter string-interpolation
    # injection). Validate the source object before replacing a working entry.
    raw_entry=$(jq -c --arg n "$name" '.mcpServers[$n]' "$mcp_file")
    if ! printf '%s' "$raw_entry" | jq -e 'type == "object"' >/dev/null 2>&1; then
      warn "Invalid MCP $name: entry must be a JSON object (keeping existing config)"
      registration_failed=1
      continue
    fi
    # Claude Code expands ${VAR} placeholders when it starts. Store those
    # references verbatim so credentials stay in Keychain/process scope instead
    # of being rendered into ~/.claude.json during installation.
    entry="$raw_entry"
    if ! printf '%s' "$entry" | jq -e . >/dev/null 2>&1; then
      warn "Skipping MCP $name: entry is invalid JSON (keeping existing config)"
      registration_failed=1
      continue
    fi
    # Already registered with the exact same config → leave it alone. This is
    # the common path on re-runs, and it avoids the remove→add window below,
    # which drops a working entry whenever the add fails (policy block,
    # CLI hang). add-json stores the entry verbatim, so equality is reliable.
    # shellcheck disable=SC2016 # jq variables are passed via --arg/--argjson.
    if json_entry_exists "$HOME/.claude.json" '.mcpServers[$n] == $e' \
        --arg n "$name" --argjson e "$entry"; then
      info "MCP already registered: $name"
      continue
    fi

    # Back up the exact old entry before remove (add-json refuses to overwrite).
    # If the replacement fails, immediately restore this JSON instead of
    # leaving the user with no working registration.
    old_entry=$(jq -cer --arg n "$name" '.mcpServers[$n] // empty' \
      "$HOME/.claude.json" 2>/dev/null) || old_entry=""
    if [ -n "$old_entry" ]; then
      info "Backing up existing MCP config before replacement: $name"
      if ! with_timeout 30 claude mcp remove --scope user "$name" >/dev/null 2>&1; then
        registration_failed=1
        if json_entry_exists "$HOME/.claude.json" '.mcpServers[$n] == $e' \
            --arg n "$name" --argjson e "$old_entry"; then
          warn "Failed to remove existing MCP: $name (verified existing config is intact)"
        elif restore_mcp_entry "$name" "$old_entry"; then
          warn "MCP remove failed after mutating config; restored and verified previous config: $name"
        else
          warn "CRITICAL: MCP remove failed and previous config could not be restored: $name"
        fi
        continue
      fi
    fi

    # 30s timeout: `claude` CLI subcommands have been observed to hang on
    # certain machines/versions; don't let MCP setup stall install.sh. The CLI
    # exit code is not sufficient: verify the user config postcondition too.
    local replacement_ok=0
    if with_timeout 30 claude mcp add-json --scope user "$name" "$entry" >/dev/null 2>&1; then
      # shellcheck disable=SC2016 # jq variables are passed via --arg/--argjson.
      if json_entry_exists "$HOME/.claude.json" '.mcpServers[$n] == $e' \
          --arg n "$name" --argjson e "$entry"; then
        replacement_ok=1
        info "Registered and verified MCP: $name"
      else
        warn "Failed to verify registered MCP postcondition: $name"
      fi
    else
      install_status=$?
      # add-json can receive credential-bearing JSON. Never echo its diagnostics
      # because a failing CLI may print the full rejected argument back.
      warn "Failed to register MCP: $name (exit $install_status; CLI output suppressed to protect credentials)"
    fi

    if [ "$replacement_ok" -ne 1 ]; then
      registration_failed=1
      if [ -n "$old_entry" ]; then
        # A failed/lying add may still have left a partial entry. Restore the
        # exact backup through the same verified transaction helper.
        rollback_status=0
        if restore_mcp_entry "$name" "$old_entry"; then
          warn "MCP replacement failed; restored and verified previous config: $name"
        else
          rollback_status=$?
          warn "CRITICAL: MCP rollback failed verification for $name (exit $rollback_status; CLI output suppressed to protect credentials)"
        fi
      else
        # No prior entry existed, so remove any unverified partial registration.
        with_timeout 30 claude mcp remove --scope user "$name" >/dev/null 2>&1 || true
      fi
    fi
  done <<< "$names"

  return "$registration_failed"
}

info "Registering user-scope MCP servers from configs/mcp.json..."
register_mcp_from_file "$DOTFILES_DIR/configs/mcp.json"

# Claude marks superseded plugin versions as orphaned but never reclaims them.
# Keep a seven-day grace period so an already-running session can finish using
# its loaded version, then remove only exact-depth cache entries carrying the
# marker Claude wrote itself.
cache_prune_args=(
  --root "$HOME/.claude/plugins/cache"
  --min-age-days 7
)
$DRY_RUN && cache_prune_args+=(--dry-run)
if cache_prune_output=$(python3 "$DOTFILES_DIR/scripts/prune_claude_plugin_cache.py" \
    "${cache_prune_args[@]}"); then
  info "$cache_prune_output"
else
  warn "Could not prune old orphaned Claude plugin caches"
fi

info "Claude Code setup done"
