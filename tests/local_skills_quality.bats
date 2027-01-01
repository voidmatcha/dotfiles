#!/usr/bin/env bats

setup() {
  REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/.." && pwd)"
  TMPDIR_TEST="$(mktemp -d)"
  export LC_ALL=C
  export LANG=C
  export LC_CTYPE=C
}

teardown() {
  rm -rf "$TMPDIR_TEST"
}

@test "unsafe asset improver is quarantined outside the published skill root" {
  [ ! -e "$REPO_ROOT/plugins/local-skills/skills/asset-improver/SKILL.md" ]
  [ -f "$REPO_ROOT/plugins/local-skills/quarantine/asset-improver/SKILL.md" ]
}

@test "project tracking stays local without a published gist helper" {
  [ ! -e "$REPO_ROOT/plugins/local-skills/skills/project-gist" ]
  grep -q 'agent-workspace' "$REPO_ROOT/plugins/local-skills/skills/bench-protocol/SKILL.md"
  ! grep -Fq 'project-gist' "$REPO_ROOT/configs/AGENTS.md"
}

@test "bundled executable skills document cwd-independent script resolution" {
  for skill in context-check worktree-open; do
    file="$REPO_ROOT/plugins/local-skills/skills/$skill/SKILL.md"
    grep -q 'SKILL_DIR=' "$file"
    ! grep -Eq 'python3 (plugins/local-skills|scripts/)' "$file"
  done
}

@test "bundled helpers execute from outside the dotfiles checkout" {
  cd "$TMPDIR_TEST"
  for script in \
    "$REPO_ROOT/plugins/local-skills/skills/context-check/scripts/context_check.py" \
    "$REPO_ROOT/plugins/local-skills/skills/worktree-open/scripts/worktree_open.py"; do
    run python3 "$script" --help
    [ "$status" -eq 0 ]
  done
}

@test "dotfiles-backed skills use an explicit repo root instead of caller cwd" {
  for skill in agent-usage-audit dotfiles-sync source-provenance; do
    file="$REPO_ROOT/plugins/local-skills/skills/$skill/SKILL.md"
    grep -q 'DOTFILES_DIR=' "$file"
    ! grep -Eq "[\`]?python3 scripts/|[\`]?bash scripts/" "$file"
  done
}

@test "Korean prose is limited to intentional bilingual or Korean-specific surfaces" {
  python3 - "$REPO_ROOT/plugins/local-skills" <<'PY'
import re
import sys
from pathlib import Path

root = Path(sys.argv[1])
hangul = re.compile(r"[\u3131-\u318e\uac00-\ud7a3]")
# llmwiki-curate edits a Korean vault. Its section headings ("## 실패한 시도
# (다시 하지 말 것)") and CLI output are Korean, so the instructions have to
# quote those strings verbatim.
# job-watch uses the same vault. The design-note wikilink
# ([[2026-08-15-채용-아카이빙-설계]]) and the view names ("관찰 중 / 지원 예정 /
# 지원함") are Korean, so they are quoted as-is.
allowed_trees = {"job-watch", "llmwiki-curate"}

for path in sorted((root / "skills").rglob("*")):
    if not path.is_file() or path.parts[-2:-1] == ("__pycache__",):
        continue
    relative = path.relative_to(root / "skills")
    if relative.parts[0] in allowed_trees:
        continue
    text = path.read_text(encoding="utf-8", errors="ignore")
    if path.name == "SKILL.md" and text.startswith("---\n"):
        _, _, text = text.split("---\n", 2)
    # This localized direction is sent to the Korean speech model.
    if relative.as_posix() == "motion-director/scripts/gemini-tts.py":
        text = text.replace("자연스러운 한국어 일상 대화. 과장 없이 담담하게.", "", 1)
    assert not hangul.search(text), f"unexpected Korean prose: {relative}"

for manifest in (root / ".claude-plugin/plugin.json", root / ".codex-plugin/plugin.json"):
    assert not hangul.search(manifest.read_text(encoding="utf-8")), manifest
PY
}

@test "every published skill directory has an entrypoint" {
  for skill_dir in "$REPO_ROOT"/plugins/local-skills/skills/*; do
    [ -d "$skill_dir" ] || continue
    [ -f "$skill_dir/SKILL.md" ]
  done
}

@test "published skills reject maintainer homes and destructive Git recovery" {
  run grep -RInE \
    '(/Users/[[:alnum:]_.-]+|/home/[[:alnum:]_.-]+)|git[[:space:]]+(reset[[:space:]]+--hard|clean[[:space:]]+-[^[:space:]]*f)' \
    "$REPO_ROOT/plugins/local-skills/skills"
  [ "$status" -eq 1 ]
  [ -z "$output" ]
}

@test "no plugin file carries a maintainer home path, quarantine included" {
  # The check above only covers the published tree. Quarantined means "not
  # shipped as a skill", not "not published" — this repository is public, so an
  # absolute path in a quarantined file leaks the maintainer's username just as
  # readily. One had been sitting there, and nothing caught it because the scan
  # stopped at skills/.
  #
  # Destructive git patterns are deliberately not checked here: a quarantined
  # tool holding a dangerous command is the reason it is quarantined, not a
  # defect to fix.
  run grep -RInE '/Users/[[:alnum:]_.-]+|/home/[[:alnum:]_.-]+' \
    "$REPO_ROOT/plugins/local-skills"
  [ "$status" -eq 1 ]
  [ -z "$output" ]
}

@test "agent-reach health checks do not invoke its mutating doctor command" {
  skill="$REPO_ROOT/plugins/local-skills/skills/agent-reach/SKILL.md"
  if grep -Eq '(^|&&[[:space:]]*)agent-reach doctor([[:space:]]|$)' "$skill"; then
    return 1
  fi
  grep -q 're-register' "$skill"
}

@test "bench protocol keeps contract checks lean and raw agent runs intact" {
  skill="$REPO_ROOT/plugins/local-skills/skills/bench-protocol/SKILL.md"
  pitfalls="$REPO_ROOT/plugins/local-skills/skills/bench-protocol/references/pitfalls.md"
  grep -q 'Contract check' "$skill"
  grep -q 'do not make unreviewed mutations ground truth' "$skill"
  grep -q 'never replace the raw' "$pitfalls"
  ! grep -q 'strict-majority stable predictions' "$pitfalls"
}

@test "local skills ship lean routing evals for ambiguous boundaries" {
  evals="$REPO_ROOT/plugins/local-skills/evals"
  [ "$(find "$evals" -mindepth 2 -maxdepth 2 -name prompt.md | wc -l | tr -d ' ')" -ge 3 ]
  grep -Rq 'input_match: dotfiles-sync' "$evals/verify-without-sync/graders"
  grep -Rq 'input_match: bench-protocol' "$evals/benchmark-not-fact-check/graders"
  grep -Rq 'input_match: local-preview-server' "$evals/preview-not-editor/graders"
  [ ! -d "$evals/results" ]
}

@test "Claude and Codex local-skill manifests advertise current capabilities" {
  for manifest in \
    "$REPO_ROOT/plugins/local-skills/.claude-plugin/plugin.json" \
    "$REPO_ROOT/plugins/local-skills/.codex-plugin/plugin.json"; do
    python3 - "$manifest" <<'PY'
import json
import sys

manifest = json.load(open(sys.argv[1], encoding="utf-8"))
description = manifest["description"]
keywords = set(manifest["keywords"])
assert "benchmarking" in description
assert {"bench-protocol", "job-watch", "llmwiki-curate"} <= keywords
assert "project-gist" not in keywords
PY
  done
}

@test "local-only Codex sync exposes contribution workflows with working references and leaves other skills alone" {
  home="$TMPDIR_TEST/home"
  target="$home/.codex/skills"
  mkdir -p "$target/personal" "$TMPDIR_TEST/bin"
  printf 'preserve' > "$target/personal/SKILL.md"
  printf '#!/bin/sh\ntouch "$HOME/unwanted-fetch"\nexit 1\n' > "$TMPDIR_TEST/bin/curl"
  chmod +x "$TMPDIR_TEST/bin/curl"
  run env HOME="$home" CODEX_HOME="$home/.codex" DOTFILES_DIR="$REPO_ROOT" DRY_RUN=false \
    PATH="$TMPDIR_TEST/bin:/usr/bin:/bin" bash "$REPO_ROOT/scripts/skills.sh" codex --local-only
  [ "$status" -eq 0 ]
  [ ! -e "$home/unwanted-fetch" ]
  [ "$(cat "$target/personal/SKILL.md")" = preserve ]
  python3 - "$target" "$REPO_ROOT/plugins/local-skills" <<'PY'
from pathlib import Path
import json, re, sys
target, plugin = map(Path, sys.argv[1:])
for name in ("review-loop", "oss-pr", "oss-tutor"):
    folder = target / name
    assert folder.samefile(plugin / "skills" / name)
    links = re.findall(r"\]\((references/[^)]+)\)", (folder / "SKILL.md").read_text())
    assert links and all((folder / ref).is_file() for ref in links)
    for tool in ("claude", "codex"):
        assert name in json.loads((plugin / f".{tool}-plugin/plugin.json").read_text())["keywords"]
PY
}

@test "dotfiles-sync keeps verification separate from applying changes" {
  local skills="$REPO_ROOT/plugins/local-skills/skills"
  local entry="$skills/dotfiles-sync/SKILL.md"
  [ ! -e "$skills/dotfiles-verify" ]
  run sed -n '/^## Verify only/,/^## Apply changes/p' "$entry"
  [[ "$output" == *'verify.sh" --quick'* ]]
  [[ "$output" == *'verify.sh" --full'* ]]
  [[ "$output" == *'skill_drift.py'* ]]
  [[ "$output" != *'update.sh'* ]]
  run sed -n '/^## Apply changes/,$p' "$entry"
  [[ "$output" == *'update.sh" --local-skills-only --check'* ]]
  [[ "$output" == *'doctor.sh'* ]]
}

@test "UI checks are opt-in and resolve from the managed review skill" {
  local skill="$REPO_ROOT/plugins/local-skills/skills/review-loop"
  grep -Fq 'review-loop/references/ui-review.md' "$REPO_ROOT/configs/AGENTS.md"
  grep -Fq '(references/ui-review.md)' "$skill/SKILL.md"
  for ref in ui-stress-cases layout-stability design-decisions; do
    grep -Fq "($ref.md)" "$skill/references/ui-review.md"
    test -s "$skill/references/$ref.md"
  done
  grep -Fq 'scripts/ui-audit' "$skill/references/ui-review.md"
  test -s "$REPO_ROOT/scripts/ui-audit/audit.mjs"
}
