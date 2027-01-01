#!/usr/bin/env bats

setup() {
  script="$BATS_TEST_DIRNAME/../plugins/local-skills/skills/review-loop/scripts/context.py"
  test -f "$script"
  cd "$BATS_TEST_TMPDIR"
  git init -q
  git config user.email test@example.invalid
  git config user.name Test
  mkdir -p src tests
  echo 'def choose_item(): pass' > 'src/with spaces.py'
  echo 'choose_item()' > src/client.py
  echo 'assert choose_item()' > tests/test_selection.py
  echo 'choose_item_shadow()' > src/other.py
  git add .
  git commit -qm original
  git rev-parse HEAD > original-revision
}

@test "caller, test and file history follow the requested snapshot" {
  echo 'later_only = choose_item()' > src/client.py
  echo '# later' >> 'src/with spaces.py'
  git commit -qam later
  run python3 "$script" --rev "$(cat original-revision)" 'src/with spaces.py' choose_item
  [ "$status" -eq 0 ]
  [[ "$output" == *'src/client.py:1:choose_item()'* ]]
  [[ "$output" == *'tests/test_selection.py:1:assert choose_item()'* ]]
  [[ "$output" == *original* && "$output" != *later* && "$output" != *shadow* ]]
}

@test "working tree includes unstaged changes and distinguishes missing evidence" {
  echo 'dirty = choose_item()' > src/client.py
  run python3 "$script" 'src/with spaces.py' choose_item
  [ "$status" -eq 0 ]
  [[ "$output" == *dirty* ]]
  run python3 "$script" 'src/with spaces.py' absent_symbol
  [ "$status" -eq 0 ]
  [[ "$output" == *'No matching'* ]]
  [[ "$(git status --porcelain --untracked-files=no)" == ' M src/client.py' ]]
}

@test "unresolved revisions and invalid paths fail closed" {
  run python3 "$script" --rev missing-ref 'src/with spaces.py' choose_item
  [ "$status" -ne 0 ]
  run python3 "$script" ../outside choose_item
  [ "$status" -ne 0 ]
  run python3 "$script" --rev HEAD missing.py choose_item
  [ "$status" -ne 0 ]
}

@test "large matches are marked incomplete and subjects are bounded" {
  python3 - <<'PY'
from pathlib import Path
Path("src/many.py").write_text("choose_item()\n" * 90000)
Path("src/with spaces.py").write_text("# change\n")
PY
  git add src
  git commit -qm "$(printf '%0800d' 1)end_of_subject"
  run python3 "$script" 'src/with spaces.py' choose_item
  [ "$status" -eq 0 ]
  [[ "$output" == *'Search truncated'* ]] || return 1
  [[ "$output" != *end_of_subject* ]]
}

@test "PR context resolves the common ancestor across diverged and stacked commits" {
  base=$(cat original-revision)
  git checkout -qb target
  echo 'target_only' > src/client.py
  git commit -qam target
  git checkout -qb topic "$base"
  echo 'choose_item(0)' > 'src/with spaces.py'
  git commit -qam implementation
  echo '# unrelated' >> tests/test_selection.py
  git commit -qam followup
  run python3 "$script" --target target --rev HEAD 'src/with spaces.py' choose_item
  [ "$status" -eq 0 ]
  [[ "$output" == *"Merge base: $base"* ]] || return 1
  [[ "$output" == *"Target: $(git rev-parse target)"* ]] || return 1
  [[ "$output" == *"Snapshot: $(git rev-parse HEAD)"* ]] || return 1
  [[ "$output" != *target_only* ]] || return 1
}

@test "PR context requires a pinned review and connected histories" {
  run python3 "$script" --target HEAD src/client.py choose_item
  [ "$status" -ne 0 ]
  [[ "$output" == *"requires --rev"* ]] || return 1
  other=$(git commit-tree 'HEAD^{tree}' -m independent)
  run python3 "$script" --rev HEAD --target "$other" src/client.py choose_item
  [ "$status" -ne 0 ]
  [[ "$output" != *"Merge base:"* ]] || return 1
}
