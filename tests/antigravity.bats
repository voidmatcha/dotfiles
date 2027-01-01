#!/usr/bin/env bats

setup() {
  export DOTFILES_DIR="$(cd "$BATS_TEST_DIRNAME/.." && pwd)"
  export HOME="$BATS_TEST_TMPDIR/home"
  export CODEX_HOME="$HOME/.codex"
  export DRY_RUN=false
  script="$DOTFILES_DIR/scripts/antigravity.sh"
  config="$HOME/.gemini/config"
  skill="$CODEX_HOME/skills/project-resume"
  mkdir -p "$config" "$skill"
  echo tessl > "$HOME/.gemini/AGENTS.md"
  echo resume > "$skill/SKILL.md"
}

@test "Antigravity links shared rules and live skill twice without changing Tessl" {
  bash "$script"
  bash "$script"
  [ "$(readlink "$config/AGENTS.md")" = "$DOTFILES_DIR/configs/AGENTS.md" ]
  [ "$(readlink "$config/skills/project-resume")" = "$skill" ]
  [ "$(cat "$HOME/.gemini/AGENTS.md")" = tessl ]
}

@test "Antigravity preview writes nothing and missing skills leave no dangling links" {
  DRY_RUN=true bash "$script"
  [ ! -e "$config/AGENTS.md" ]
  [ ! -e "$config/skills" ]
  rm "$skill/SKILL.md"
  bash "$script"
  [ -f "$config/AGENTS.md" ]
  [ ! -L "$config/skills/project-resume" ]
}

@test "Antigravity preserves local overrides and unrelated links" {
  echo local > "$config/AGENTS.md"
  mkdir "$config/skills"
  ln -s other "$config/skills/project-resume"
  bash "$script"
  [ "$(cat "$config/AGENTS.md")" = local ]
  [ "$(readlink "$config/skills/project-resume")" = other ]
}

@test "Antigravity discovers the T3 preview skill and keeps its override" {
  preview="$CODEX_HOME/skills/local-preview-server"
  mkdir -p "$preview"
  echo preview > "$preview/SKILL.md"
  bash "$script"
  [ "$(readlink "$config/skills/local-preview-server")" = "$preview" ]
  rm "$config/skills/local-preview-server"
  mkdir "$config/skills/local-preview-server"
  bash "$script"
  [ ! -L "$config/skills/local-preview-server" ]
}

@test "Antigravity disables native memory without replacing unrelated settings" {
  printf '%s\n' '{"plugins":{"example":true},"userSettings":{"theme":"dark","nativeMemoryEnabled":true}}' > "$config/config.json"
  DRY_RUN=true bash "$script"
  jq -e '.userSettings.nativeMemoryEnabled == true' "$config/config.json"
  bash "$script"
  bash "$script"
  jq -e '. == {"plugins":{"example":true},"userSettings":{"theme":"dark","nativeMemoryEnabled":false}}' "$config/config.json"
}

@test "Antigravity creates missing settings and refuses malformed JSON" {
  bash "$script"
  jq -e '.userSettings.nativeMemoryEnabled == false' "$config/config.json"
  echo broken > "$config/config.json"
  run bash "$script"
  [ "$status" -ne 0 ]
  [ "$(cat "$config/config.json")" = broken ]
}
