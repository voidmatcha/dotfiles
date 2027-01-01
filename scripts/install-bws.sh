#!/usr/bin/env bash
# Install the upstream Bitwarden Secrets Manager CLI on macOS.
set -euo pipefail
source "$(cd "$(dirname "$0")" && pwd)/lib/common.sh"
if $DRY_RUN; then
  info "[dry-run] Install bws and link personal secret consumers"
  exit 0
fi
install_cli() {
  version=2.1.0
  case "$(uname -sm)" in
    "Darwin arm64") arch=aarch64; digest=9cb1c1c6e6164d83b2e339883ba02b4cbb37188ce9a484b1ce8249443163e066 ;;
    "Darwin x86_64") arch=x86_64; digest=6f626b3971368902af1b9847c02791a1b4666969d7561e2047681cded7997537 ;;
    *) echo "Install bws from Bitwarden for this platform." >&2; exit 1 ;;
  esac
  target="$HOME/.local/bin/bws"
  if [[ -e "$target" || -L "$target" ]]; then
    "$target" --version
    return 0
  fi
  tmp=$(mktemp -d)
  trap 'rm -rf "$tmp"' EXIT
  url="https://github.com/bitwarden/sdk-sm/releases/download/bws-v$version/bws-$arch-apple-darwin-$version.zip"
  curl -fsSL --retry 2 --max-time 120 "$url" -o "$tmp/bws.zip"
  printf '%s  %s\n' "$digest" "$tmp/bws.zip" | shasum -a 256 -c -
  unzip -p "$tmp/bws.zip" bws > "$tmp/bws"
  mkdir -p "$HOME/.local/bin"
  install -m 755 "$tmp/bws" "$target"
  "$target" --version
}
install_cli
link_file "$DOTFILES_DIR/scripts/lib/personal_secrets.py" "$HOME/.local/share/dotfiles/personal_secrets.py"
link_file "$DOTFILES_DIR/scripts/lib/personal_secrets.py" "$HOME/.local/bin/with-exa"
link_file "$DOTFILES_DIR/plugins/local-skills/skills/motion-director/scripts/gemini-tts.py" "$HOME/.local/bin/gemini-tts"
link_file "$DOTFILES_DIR/scripts/zeppelin-merge.py" "$HOME/.local/bin/zeppelin-merge"
