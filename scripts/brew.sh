#!/bin/bash
set -euo pipefail
TAG="brew"
# shellcheck source=scripts/lib/common.sh
source "$(cd "$(dirname "$0")" && pwd)/lib/common.sh"

# Install Homebrew
if ! command -v brew &>/dev/null; then
  info "Installing Homebrew..."
  if $DRY_RUN; then
    info "[dry-run] Skipping Homebrew install"
  else
    /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

    # Set up path for Apple Silicon
    if [[ "$(uname -m)" == "arm64" ]]; then
      eval "$(/opt/homebrew/bin/brew shellenv)"
    fi
  fi
else
  info "Homebrew already installed"
fi

# Remove only explicitly retired tools before the current bundle is applied.
# This prevents old casks/formulae from blocking their replacements while
# preserving packages the user installed independently.
bash "$DOTFILES_DIR/scripts/retire.sh"

# Run Brewfile
info "Installing packages from Brewfile..."
if $DRY_RUN; then
  if $UPGRADE; then
    info "[dry-run] would: brew bundle --file=$DOTFILES_DIR/Brewfile"
  else
    info "[dry-run] would: brew bundle --file=$DOTFILES_DIR/Brewfile --no-upgrade"
  fi
  info "[dry-run] Packages that would be installed:"
  cat "$DOTFILES_DIR/Brewfile"
else
  # Trust only the Bun formula rather than the whole tap.
  if brew trust --help >/dev/null 2>&1; then
    brew trust --formula oven-sh/bun/bun || warn "Failed to trust oven-sh/bun/bun formula; brew may warn during outdated checks"
  fi

  brew update
  # docker formula now ships its own shell completions; a leftover
  # docker-completion keg owns etc/bash_completion.d/docker and makes
  # `brew link docker` fail mid-bundle. Remove it before bundling.
  if brew list --formula docker-completion &>/dev/null; then
    info "Removing docker-completion (conflicts with docker formula's bundled completions)"
    brew uninstall --force docker-completion
  fi
  brew_bundle_args=(--file="$DOTFILES_DIR/Brewfile")
  # brew bundle already upgrades outdated entries declared in the Brewfile.
  # Setup-only explicitly disables that behavior; never call bare `brew
  # upgrade`, which would mutate unrelated formulae and casks on the machine.
  $UPGRADE || brew_bundle_args+=(--no-upgrade)
  brew bundle "${brew_bundle_args[@]}"
fi

# ── docker CLI plugins from Homebrew ──
# Without Docker Desktop, `docker compose` / `docker buildx` resolve only from
# cliPluginsExtraDirs; Homebrew links both plugins under lib/docker/cli-plugins.
# Merge the key into ~/.docker/config.json and leave every other key alone.
docker_plugin_dir="$(brew --prefix 2>/dev/null || echo /opt/homebrew)/lib/docker/cli-plugins"
if $DRY_RUN; then
  info "[dry-run] ensure $docker_plugin_dir in ~/.docker/config.json cliPluginsExtraDirs"
elif [ -d "$docker_plugin_dir" ]; then
  # Docker Desktop's uninstall leaves ~/.docker/cli-plugins links into the
  # removed Docker.app; a dangling one shadows the Homebrew plugin of that name.
  for plugin_link in "$HOME/.docker/cli-plugins"/*; do
    if [ -L "$plugin_link" ] && [ ! -e "$plugin_link" ]; then
      case "$(readlink "$plugin_link")" in
        /Applications/Docker.app/*) rm -f "$plugin_link" && info "Removed dangling Docker Desktop plugin link: $plugin_link" ;;
      esac
    fi
  done
  python3 - "$HOME/.docker/config.json" "$docker_plugin_dir" <<'PY'
import json, sys
from pathlib import Path

path, plugin_dir = Path(sys.argv[1]), sys.argv[2]
try:
    config = json.loads(path.read_text()) if path.is_file() and path.read_text().strip() else {}
except ValueError:
    print(f"brew: {path} is not valid JSON; leaving it untouched", file=sys.stderr)
    raise SystemExit(0)
import shutil

changes = []
dirs = config.get("cliPluginsExtraDirs") or []
if plugin_dir not in dirs:
    config["cliPluginsExtraDirs"] = [*dirs, plugin_dir]
    changes.append(f"added {plugin_dir} to cliPluginsExtraDirs")
# Docker Desktop's defaults outlive its uninstall: credsStore "desktop" points
# at a helper that no longer exists (docker pull/login then fail), and the
# desktop-linux context points at its socket. Repoint only those two values.
if (config.get("credsStore") == "desktop" and not shutil.which("docker-credential-desktop")
        and shutil.which("docker-credential-osxkeychain")):
    config["credsStore"] = "osxkeychain"
    changes.append("credsStore desktop -> osxkeychain")
if config.get("currentContext") == "desktop-linux" and not Path("/Applications/Docker.app").exists():
    del config["currentContext"]
    changes.append("dropped the removed desktop-linux context")
if changes:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(config, indent=2) + "\n")
    print(f"{path}: " + "; ".join(changes))
PY
fi

info "Homebrew setup done"
