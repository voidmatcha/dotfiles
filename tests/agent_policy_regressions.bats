#!/usr/bin/env bats

setup() {
  REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/.." && pwd)"
}

@test "Claude and Codex leave models unpinned and preserve effort defaults" {
  python3 - "$REPO_ROOT" <<'PY'
import json
import sys
import tomllib
from pathlib import Path

root = Path(sys.argv[1])
claude = json.loads((root / "configs/claude-settings.json").read_text())
codex = tomllib.loads((root / "configs/codex/config.toml").read_text())

assert claude["autoMemoryEnabled"] is False
assert "model" not in claude
assert claude["effortLevel"] == "high"
assert "model" not in codex
assert codex["model_reasoning_effort"] == "medium"
assert codex["features"]["multi_agent_v2"] == {
    "enabled": True,
    "max_concurrent_threads_per_session": 6,
}
assert "default_subagent_model" not in codex["agents"]
assert codex["agents"]["default_subagent_reasoning_effort"] == "medium"
assert "max_depth" not in codex["agents"]
assert "max_threads" not in codex["agents"]
PY
}

@test "always-loaded agent instructions stay concise and scope-bound" {
  run python3 - "$REPO_ROOT" <<'PY'
import sys
from pathlib import Path

root = Path(sys.argv[1])
claude = (root / "configs/CLAUDE.md").read_text()
shared = (root / "configs/AGENTS.md").read_text()
codex = (root / "configs/codex/AGENTS.md").read_text()

assert claude.splitlines()[-1] == "@~/.agent/AGENTS.md"
assert len(claude.splitlines()) <= 8
assert all(".tessl/" not in rules for rules in (claude, shared, codex))
assert all(name not in claude for name in ("Sonnet", "Opus"))
assert "Default to medium" not in shared
assert "two review rounds" not in shared
assert "Zero executed cases" in shared
assert "Zero executed cases" not in codex
assert "agent-workspace dashboard" in shared
assert "never attach files or share paths, asset links" in shared
assert "verified authenticated access before remote preview" in shared
assert "Skip standalone questions" in shared
assert "before editing or delegating" in shared
assert "reuse a matching active ID" in shared
assert "new --project" in shared and "begin ID" in shared
assert "Skip writes for read-only requests" in shared
assert "backlog checkpoint" in shared
assert "agent-workspace target" in shared and "orchestrator_capabilities" in shared
assert "GPT-6" not in codex
assert "Fable is opt-in" in claude
assert "Ultra" not in claude
assert "mem-search" not in shared
assert "Effort changes depth, not scope or authority." in shared
assert len(shared.splitlines()) <= 60
assert "Fable" not in shared
assert "Ultra" not in shared
assert len(codex.splitlines()) <= 48
assert "Ultra is opt-in" in codex
assert "Fable" not in codex
assert "agent metadata" in codex
assert "style-reviewer" not in codex
assert "Bare skill names do not activate skills by themselves." not in codex
assert "zero known errors" not in codex
PY
  [ "$status" -eq 0 ]
}

@test "Claude keeps local session transcripts for long-term recovery" {
  run jq -e '.cleanupPeriodDays == 36500' "$REPO_ROOT/configs/claude-settings.json"
  [ "$status" -eq 0 ]
}

@test "Claude keeps only the deliberate global plugin surface" {
  python3 - "$REPO_ROOT" <<'PY'
import json
import sys
from pathlib import Path

plugins = json.loads(
    (Path(sys.argv[1]) / "configs/claude-settings.json").read_text()
)["enabledPlugins"]

assert plugins == {
    "local-skills@dotfiles-local": True,
    "security-guidance@claude-plugins-official": True,
    "pyright-lsp@claude-plugins-official": True,
    "typescript-lsp@claude-plugins-official": True,
    "jdtls-lsp@claude-plugins-official": True,
}

settings = json.loads(
    (Path(sys.argv[1]) / "configs/claude-settings.json").read_text()
)
assert "alwaysThinkingEnabled" not in settings
PY
}

@test "RTK hook keeps search compression but bypasses zero-value read rewrites" {
  python3 - "$REPO_ROOT" <<'PY'
import sys
import tomllib
from pathlib import Path

root = Path(sys.argv[1])
config = tomllib.loads((root / "configs/rtk-config.toml").read_text())
excluded = set(config["hooks"]["exclude_commands"])

assert {"cat", "head", "tail", "curl", "playwright"} <= excluded
assert {"grep", "rg"}.isdisjoint(excluded)

guide = (root / "configs/RTK.md").read_text()
assert "directional estimate" in guide
assert "rtk read -l aggressive" in guide
assert "cat/head/tail" in guide
PY
}

@test "Claude subagents leave models unpinned and retain role-specific effort" {
  python3 - "$REPO_ROOT" <<'PY'
import sys
from pathlib import Path

root = Path(sys.argv[1]) / "configs/agents"
expected = {
    "critic.md": "high",
    "debugger.md": "high",
    "security-reviewer.md": "high",
    "test-engineer.md": "high",
    "git-master.md": "high",
    "scout.md": "low",
}

for name, effort in expected.items():
    header = (root / name).read_text().split("---", 2)[1]
    assert not any(line.strip().startswith("model:") for line in header.splitlines()), name
    assert f"effort: {effort}\n" in header, name
PY
}

@test "tool installers do not append to always-loaded policy files" {
  dev="$REPO_ROOT/scripts/dev.sh"
  run grep -Fq 'graphify install --platform' "$dev"
  [ "$status" -ne 0 ]
  run grep -Fq 'pip install --user graphifyy' "$dev"
  [ "$status" -ne 0 ]
  grep -Fq 'rtk init --global --hook-only' "$dev"
  run grep -Fq 'rtk init --global;' "$dev"
  [ "$status" -ne 0 ]
  # The external installer owns its policy, hook probe and staging environment.
  run grep -Ei 'ui[_-]clone|UI_CLONE_SKIP_HOOK_PROBE' "$REPO_ROOT/scripts/claude.sh"
  [ "$status" -eq 1 ]
  # Match the removed source text literally.
  # shellcheck disable=SC2016
  run grep -Fq 'rm -rf "$claude_plugin_source/.venv"' "$REPO_ROOT/scripts/claude.sh"
  [ "$status" -ne 0 ]
}

@test "Korean translation review routes through gyojeong" {
  shared="$REPO_ROOT/configs/AGENTS.md"
  readme="$REPO_ROOT/REFERENCE.md"

  grep -Fq 'gyojeong' "$shared"
  grep -Fq 'gyojeong' "$readme"
  ! grep -Fq 'techyunmun' "$shared"
  ! grep -Fq 'korean-tech-humanizer' "$shared"
}

@test "local plugin refreshes its marketplace after an automatic version bump" {
  python3 - "$REPO_ROOT/scripts/skills.sh" <<'PY'
import sys
from pathlib import Path

script = Path(sys.argv[1]).read_text()
start = script.index("if bump_local_plugin_patch_version; then")
update = script.index('claude plugin update "$CLAUDE_PLUGIN_ID"', start)
refresh = script.index(
    'claude plugin marketplace update "$CLAUDE_MARKETPLACE_NAME"', start
)
assert start < refresh < update
PY
}

@test "T3 separates one-off delegation from resumable user-requested threads" {
  rules="$REPO_ROOT/configs/AGENTS.md"
  grep -Fq 'one-off reviews' "$rules"
  grep -Fq 'only when the user requests a separate thread' "$rules"
  grep -Fq 'Reuse matching threads' "$rules"
  grep -Fq 'notifyOnCompletion' "$rules"
  grep -Fq 'after reset' "$rules"
  ! grep -Fq 'always launch a new thread' "$rules"
}
