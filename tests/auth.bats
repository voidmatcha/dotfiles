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

@test "skills cleanup retires workflow skills from every active skill root" {
  codex_home="$TEST_HOME/.codex"
  agents_skills="$TEST_HOME/.agents/skills"
  claude_skills="$TEST_HOME/.claude/skills"
  retired_skills=(
    autopilot
    ralplan
    ultraqa
    ultrawork
    asset-improver
    cmux-doctor
    cmux-handoff-runner
    cmux
    purplemux-bridge
  )
  mkdir -p "$codex_home/skills/keep-me" "$agents_skills" "$claude_skills"
  touch "$codex_home/skills/keep-me/SKILL.md"
  cat > "$TEST_HOME/.agents/.skill-lock.json" <<'JSON'
{
  "version": 3,
  "skills": {
    "ultrawork": {"source": "yeachan-heo/oh-my-claudecode"},
    "keep-me": {"source": "user/example"}
  }
}
JSON
  for name in "${retired_skills[@]}"; do
    mkdir -p "$codex_home/skills/$name"
    mkdir -p "$agents_skills/$name"
    ln -s "../../.agents/skills/$name" "$claude_skills/$name"
  done

  run env HOME="$TEST_HOME" CODEX_HOME="$codex_home" DOTFILES_DIR="$REPO_ROOT" \
    PATH="/usr/bin:/bin" bash "$REPO_ROOT/scripts/skills.sh" codex --retire-only

  [ "$status" -eq 0 ]
  [ -d "$codex_home/skills/keep-me" ]
  for name in "${retired_skills[@]}"; do
    [ ! -e "$codex_home/skills/$name" ]
    [ ! -e "$agents_skills/$name" ]
    [ ! -L "$claude_skills/$name" ]
    [ -d "$TEST_HOME/.Trash/dotfiles-retired-workflow-skills/codex/$name" ]
    [ -d "$TEST_HOME/.Trash/dotfiles-retired-workflow-skills/agents/$name" ]
    [ -L "$TEST_HOME/.Trash/dotfiles-retired-workflow-skills/claude/$name" ]
  done
  [ "$(python3 -c 'import json,sys; print("ultrawork" in json.load(open(sys.argv[1]))["skills"])' "$TEST_HOME/.agents/.skill-lock.json")" = "False" ]
  [ "$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["skills"]["keep-me"]["source"])' "$TEST_HOME/.agents/.skill-lock.json")" = "user/example" ]
}

@test "skills cleanup uninstalls graphify only when pip owns it" {
  graphify_log="$TEST_ROOT/graphify.log"
  graphify_bin="$TEST_BIN/graphify"
  : > "$graphify_log"
  touch "$graphify_bin"
  chmod +x "$graphify_bin"

  cat > "$TEST_BIN/python3" <<'SH'
#!/bin/bash
printf '%s\n' "$*" >> "$GRAPHIFY_TEST_LOG"
if [ "$*" = "-m pip show graphifyy" ]; then
  exit 0
fi
if [ "$*" = "-m pip uninstall -y graphifyy" ]; then
  rm -f "$GRAPHIFY_TEST_BIN"
  exit 0
fi
exit 2
SH
  chmod +x "$TEST_BIN/python3"

  run env HOME="$TEST_HOME" CODEX_HOME="$TEST_HOME/.codex" \
    DOTFILES_DIR="$REPO_ROOT" PATH="$TEST_BIN:/usr/bin:/bin" \
    GRAPHIFY_TEST_LOG="$graphify_log" GRAPHIFY_TEST_BIN="$graphify_bin" \
    bash "$REPO_ROOT/scripts/skills.sh" codex --retire-only

  [ "$status" -eq 0 ]
  [ ! -e "$graphify_bin" ]
  grep -Fxq -- '-m pip show graphifyy' "$graphify_log"
  grep -Fxq -- '-m pip uninstall -y graphifyy' "$graphify_log"
}

@test "skills cleanup preserves an unmanaged graphify executable" {
  graphify_bin="$TEST_BIN/graphify"
  touch "$graphify_bin"
  chmod +x "$graphify_bin"

  cat > "$TEST_BIN/python3" <<'SH'
#!/bin/bash
[ "$*" != "-m pip show graphifyy" ] || exit 1
exit 2
SH
  chmod +x "$TEST_BIN/python3"

  run env HOME="$TEST_HOME" CODEX_HOME="$TEST_HOME/.codex" \
    DOTFILES_DIR="$REPO_ROOT" PATH="$TEST_BIN:/usr/bin:/bin" \
    bash "$REPO_ROOT/scripts/skills.sh" codex --retire-only

  [ "$status" -eq 0 ]
  [ -e "$graphify_bin" ]
  [[ "$output" == *"not owned by the graphifyy package"* ]]
}
