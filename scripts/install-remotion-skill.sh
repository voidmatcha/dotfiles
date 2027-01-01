#!/bin/bash
# Optional external skill. Keep the upstream code outside the dotfiles plugin.
set -euo pipefail
ref=82b4a2d87e24bab5384976b91a8aa2ed3da4162a
name=remotion-best-practices
root="$HOME/.agents/skills"
dest="$root/$name"
link="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/$name"
installer="${CODEX_HOME:-$HOME/.codex}/skills/.system/skill-installer/scripts/install-skill-from-github.py"
if [[ -e "$link" || -L "$link" ]] && [[ ! "$link" -ef "$dest" ]]; then
  echo "Existing Claude installation at $link left intact" >&2
  exit 1
fi
if [[ ! -e "$dest" && ! -L "$dest" ]]; then
  mkdir -p "$root"
  tmp=$(mktemp -d "$root/.remotion.XXXXXXXX")
  trap 'rm -rf "$tmp"' EXIT
  python3 "$installer" --repo remotion-dev/skills --ref "$ref" --path "skills/$name" --dest "$tmp"
  curl -fsSL "https://raw.githubusercontent.com/remotion-dev/skills/$ref/LICENSE.md" -o "$tmp/$name/LICENSE.md"
  echo "$ref" > "$tmp/$name/.upstream-ref"
  mv "$tmp/$name" "$dest"
fi
[[ -f "$dest/SKILL.md" && -f "$dest/remotion-create/REFERENCE.md" && -f "$dest/remotion-render/REFERENCE.md" && "$(cat "$dest/.upstream-ref")" == "$ref" ]] || {
  echo "Check existing installation at $dest" >&2
  exit 1
}
mkdir -p "$(dirname "$link")"
if [[ ! "$link" -ef "$dest" ]]; then ln -s "$dest" "$link"; fi
echo "$name @ $ref installed for Codex and Claude"
