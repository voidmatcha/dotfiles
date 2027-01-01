#!/usr/bin/env bats

setup() {
  REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/.." && pwd)"
  TEST_HOME="$BATS_TEST_TMPDIR/home"
  TEST_ROOT="$BATS_TEST_TMPDIR"
  TEST_BIN="$TEST_ROOT/bin"
  mkdir -p "$TEST_HOME" "$TEST_BIN"
}

@test "personal bindings install idempotently without enrolling this Mac" {
  mkdir -p "$TEST_HOME/.local/bin"
  printf '#!/bin/sh\necho mock-bws\n' > "$TEST_HOME/.local/bin/bws"
  chmod +x "$TEST_HOME/.local/bin/bws"
  for pass in 1 2; do
    run env HOME="$TEST_HOME" DOTFILES_DIR="$REPO_ROOT" bash "$REPO_ROOT/scripts/install-bws.sh"
    [ "$status" -eq 0 ]
    [ ! -e "$TEST_HOME/.config/dotfiles/bitwarden.json" ]
    [ -x "$TEST_HOME/.local/bin/zeppelin-merge" ]
    [ -x "$TEST_HOME/.local/bin/with-exa" ]
    [ -L "$TEST_HOME/.local/bin/gemini-tts" ]
    [ -f "$TEST_HOME/.local/share/dotfiles/personal_secrets.py" ]
  done
}

@test "work Git include blocks personal Exa even with a local email override" {
  printf '[include]\n path = ~/.gitconfig-personal\n[includeIf "hasconfig:remote.*.url:https://work.example/**"]\n path = ~/.gitconfig-work\n' > "$TEST_HOME/.gitconfig"
  printf '[user]\n email = personal@example.org\n' > "$TEST_HOME/.gitconfig-personal"
  printf '[user]\n email = work@example.org\n' > "$TEST_HOME/.gitconfig-work"
  cd "$TEST_HOME"
  git init -q
  git remote add origin https://work.example/repo
  git config user.email override@example.org
  run env HOME="$TEST_HOME" python3 "$REPO_ROOT/scripts/lib/personal_secrets.py" /usr/bin/true
  [ "$status" -ne 0 ]
  [[ "$output" == *"requires a personal Git context"* ]]
  git remote remove origin
  run env HOME="$TEST_HOME" python3 "$REPO_ROOT/scripts/lib/personal_secrets.py" /usr/bin/true
  [ "$status" -ne 0 ]
  [[ "$output" == *"Check Bitwarden enrollment"* ]]
}

@test "Gemini does not use an inherited API key without enrollment" {
  run env HOME="$TEST_HOME" GEMINI_API_KEY=fixture python3 -c '
import runpy, sys
runpy.run_path(sys.argv[1])["key"]()
' "$REPO_ROOT/plugins/local-skills/skills/motion-director/scripts/gemini-tts.py"
  [ "$status" -ne 0 ]
  [[ "$output" == *"Install the dotfiles Bitwarden bindings"* ]]
}

@test "local skill sync leaves unrelated skills and lock metadata alone" {
  home="$TEST_HOME"
  mkdir -p "$home/.codex/skills/autopilot" "$home/.agents"
  echo personal > "$home/.codex/skills/autopilot/SKILL.md"
  echo '{"skills":{"ultrawork":{"source":"yeachan-heo/oh-my-claudecode"}}}' > "$home/.agents/.skill-lock.json"
  cp "$home/.agents/.skill-lock.json" "$home/expected"
  run env HOME="$home" CODEX_HOME="$home/.codex" DOTFILES_DIR="$REPO_ROOT" bash "$REPO_ROOT/scripts/skills.sh" codex
  [ "$status" -eq 0 ]
  [ -L "$home/.codex/skills/agent-reach" ]
  grep -qx personal "$home/.codex/skills/autopilot/SKILL.md"
  cmp "$home/expected" "$home/.agents/.skill-lock.json"
}
