#!/bin/bash
set -euo pipefail
# shellcheck source=scripts/lib/common.sh
source "$(cd "$(dirname "$0")" && pwd)/lib/common.sh"

config="$HOME/.gemini/config"

# Leave the separate Tessl-managed ~/.gemini/AGENTS.md untouched.
link_if_free() {
  local src="$1" dst="$2"
  if [ -L "$dst" ] && [ "$(readlink "$dst")" = "$src" ]; then
    return 0
  fi
  if [ -e "$dst" ] || [ -L "$dst" ]; then
    warn "Keeping existing Antigravity override: $dst"
    return 0
  fi
  link_file "$src" "$dst"
}

link_if_free "$DOTFILES_DIR/configs/AGENTS.md" "$config/AGENTS.md"
for name in project-resume local-preview-server review-loop hypothesis-debugging verify-output; do
  skill="${CODEX_HOME:-$HOME/.codex}/skills/$name"
  if [ -f "$skill/SKILL.md" ]; then
    link_if_free "$skill" "$config/skills/$name"
  else
    warn "Missing $skill/SKILL.md; rerun scripts/antigravity.sh after installing $name"
  fi
done

if ! $DRY_RUN; then
  mkdir -p "$config"
  python3 - "$config" "$DOTFILES_DIR/configs/hooks/antigravity-pretool-guard.py" <<'PY'
import json
import os
import shlex
import sys
import tempfile
from pathlib import Path


def load(path):
    text = path.read_text() if path.exists() else ""
    data = json.loads(text) if text.strip() else {}
    if not isinstance(data, dict):
        sys.exit(f"{path} must contain an object")
    return data


def save(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as out:
        json.dump(data, out, indent=2, ensure_ascii=False)
        out.write("\n")
    os.replace(out.name, path)


config, guard = Path(sys.argv[1]), sys.argv[2]

path = (config / "config.json").resolve()
data = load(path)
settings = data.setdefault("userSettings", {})
if not isinstance(settings, dict):
    sys.exit("Antigravity userSettings must be an object")
if settings.get("nativeMemoryEnabled") is not False:
    settings["nativeMemoryEnabled"] = False
    save(path, data)

# Antigravity lets a command through when its hook fails, so a missing script
# or interpreter has to answer with a denial too.
denial = json.dumps({"decision": "deny", "reason": "pretool-guard is unavailable"})
entry = {"PreToolUse": [{"matcher": "run_command", "hooks": [{
    "type": "command",
    "command": f"python3 {shlex.quote(guard)} || echo {shlex.quote(denial)}",
    "timeout": 10,
}]}]}
path = (config / "hooks.json").resolve()
hooks = load(path)
if hooks.get("dotfiles-pretool-guard") != entry:
    hooks["dotfiles-pretool-guard"] = entry
    save(path, hooks)

# The terminal sandbox hides files outside the workspace, and git stops when it
# cannot read a config it includes. Allow reading only those files. The sandbox
# matches exact paths, so list each link and its target.
home = Path.home()
rules = []
for name in (".gitconfig-personal", ".gitconfig-work", ".gitconfig.local", ".gitconfig.local-work",
             ".gitignore_global"):
    file = home / name
    if file.is_file():
        rules += [f"read_file({p})" for p in dict.fromkeys((file, file.resolve()))]
cli = home / ".gemini/antigravity-cli"
if rules and cli.is_dir():
    path = (cli / "settings.json").resolve()
    data = load(path)
    permissions = data.setdefault("permissions", {})
    allow = permissions.setdefault("allow", []) if isinstance(permissions, dict) else None
    if not isinstance(allow, list):
        sys.exit("Antigravity permissions.allow must be a list")
    missing = [rule for rule in rules if rule not in allow]
    if missing:
        allow += missing
        save(path, data)
PY
fi
