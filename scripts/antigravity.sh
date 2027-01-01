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
for name in project-resume local-preview-server; do
  skill="${CODEX_HOME:-$HOME/.codex}/skills/$name"
  if [ -f "$skill/SKILL.md" ]; then
    link_if_free "$skill" "$config/skills/$name"
  else
    warn "Missing $skill/SKILL.md; rerun scripts/antigravity.sh after installing $name"
  fi
done

if ! $DRY_RUN; then
  mkdir -p "$config"
  python3 - "$config/config.json" <<'PY'
import json
import os
import sys
import tempfile
from pathlib import Path

path = Path(sys.argv[1]).resolve()
data = json.loads(path.read_text()) if path.exists() else {}
settings = data.setdefault("userSettings", {})
if not isinstance(settings, dict):
    sys.exit("Antigravity userSettings must be an object")
if settings.get("nativeMemoryEnabled") is not False:
    settings["nativeMemoryEnabled"] = False
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as out:
        json.dump(data, out, indent=2, ensure_ascii=False)
        out.write("\n")
    os.replace(out.name, path)
PY
fi
