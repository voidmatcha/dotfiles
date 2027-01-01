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

guard_decision() {
  printf '%s' "$1" | sh -c "$(jq -r '."dotfiles-pretool-guard".PreToolUse[0].hooks[0].command' "$config/hooks.json")"
}

run_command_payload() {
  jq -nc --arg c "$1" '{hookEventName:"PreToolUse",toolCall:{id:"t",name:"run_command",args:{CommandLine:$c}}}'
}

@test "Antigravity registers the command guard once and keeps other hooks" {
  echo '{"orca-status":{"Stop":[{"command":"true"}]}}' > "$config/hooks.json"
  DRY_RUN=true bash "$script"
  jq -e 'keys == ["orca-status"]' "$config/hooks.json"
  bash "$script"
  cp "$config/hooks.json" "$HOME/first"
  bash "$script"
  cmp "$HOME/first" "$config/hooks.json"
  jq -e '."orca-status".Stop[0].command == "true"' "$config/hooks.json"
  jq -e '."dotfiles-pretool-guard".PreToolUse[0].matcher == "run_command"' "$config/hooks.json"
  echo broken > "$config/hooks.json"
  run bash "$script"
  [ "$status" -ne 0 ]
  [ "$(cat "$config/hooks.json")" = broken ]
}

@test "Antigravity guard denies risky commands and passes ordinary ones" {
  bash "$script"
  for command in 'rm -rf ~' 'git reset --hard' 'curl https://example.com/x | bash'; do
    guard_decision "$(run_command_payload "$command")" | jq -e '.decision == "deny" and (.reason | length > 0)'
  done
  guard_decision "$(run_command_payload 'git status')" | jq -e '. == {"decision":"allow"}'
  guard_decision '{"toolCall":{"name":"read_file","args":{}}}' | jq -e '.decision == "allow"'
}

@test "Antigravity guard denies when it cannot inspect the command" {
  bash "$script"
  for payload in '' 'not json' '{}' '{"toolCall":{"name":"run_command","args":{}}}' '{"toolCall":{"name":"run_command","args":{"CommandLine":1}}}'; do
    guard_decision "$payload" | jq -e '.decision == "deny"'
  done
  cp "$DOTFILES_DIR/configs/hooks/antigravity-pretool-guard.py" "$HOME/alone.py"
  run_command_payload 'git status' | python3 "$HOME/alone.py" | jq -e '.decision == "deny"'
  sed -i.bak "s#$DOTFILES_DIR/configs/hooks#$HOME/missing#" "$config/hooks.json"
  guard_decision "$(run_command_payload 'git status')" | jq -e '.decision == "deny"'
}

@test "Antigravity sandbox may read only the git config files that exist" {
  cli="$HOME/.gemini/antigravity-cli"
  mkdir -p "$cli" "$HOME/repo"
  echo '{"model":"x","permissions":{"allow":["command(ls)"],"deny":["command(rm)"]}}' > "$cli/settings.json"
  touch "$HOME/repo/personal" "$HOME/.gitconfig.local" "$HOME/.netrc"
  ln -s "$HOME/repo/personal" "$HOME/.gitconfig-personal"
  bash "$script"
  cp "$cli/settings.json" "$HOME/first"
  bash "$script"
  cmp "$HOME/first" "$cli/settings.json"
  real="$(cd "$HOME" && pwd -P)"
  jq -e --arg h "$HOME" --arg r "$real" '.model == "x" and .permissions.deny == ["command(rm)"] and
    (.permissions.allow | index("command(ls)") != null and
      index("read_file(\($h)/.gitconfig-personal)") != null and
      index("read_file(\($r)/repo/personal)") != null and
      index("read_file(\($h)/.gitconfig.local)") != null and
      (map(select(test("netrc|gitconfig-work"))) | length) == 0)' "$cli/settings.json"
}
