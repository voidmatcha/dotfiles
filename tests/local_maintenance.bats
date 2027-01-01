#!/usr/bin/env bats
setup() {
  repo="$(cd "$BATS_TEST_DIRNAME/.." && pwd)"
  export HOME="$BATS_TEST_TMPDIR/home"
  mkdir -p "$HOME"
  export CODEX_HOME="$HOME/.codex" DOTFILES_DIR="$repo"
}

@test "local skills preview stays local and leaves the home untouched" {
  run bash "$repo/scripts/update.sh" --local-skills-only --check
  [ "$status" -eq 0 ]
  grep -Fq "local-skills@dotfiles-local" <<<"$output"
  grep -Fq "local Codex skill" <<<"$output"
  if grep -Eq 'install\.sh|github\.com' <<<"$output"; then return 1; fi
  [ ! -e "$CODEX_HOME/skills" ]
}

@test "local sync rejects inconsistent plugin versions before install" {
  mkdir -p "$HOME/copy/.claude-plugin"
  ln -s "$repo/plugins" "$HOME/copy/plugins"
  sed 's/"version": "[^"]*"/"version": "9.9.9"/' "$repo/.claude-plugin/marketplace.json" > "$HOME/copy/.claude-plugin/marketplace.json"
  run env DOTFILES_DIR="$HOME/copy" bash "$repo/scripts/skills.sh" --local-only --dry-run
  [ "$status" -ne 0 ]
  grep -Fq "manifest version drift" <<<"$output"
  [ ! -e "$CODEX_HOME/skills" ]
}
