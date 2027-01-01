#!/usr/bin/env bats

@test "tap installs the pinned revision and tracks main without a setup branch" {
  unset GIT_DIR GIT_INDEX_FILE GIT_COMMON_DIR GIT_WORK_TREE GIT_PREFIX
  export HOME="$BATS_TEST_TMPDIR/home"
  export GIT_CONFIG_GLOBAL="$HOME/.gitconfig"
  export DOTFILES_DIR="$HOME/dotfiles"
  mkdir -p "$HOME"
  repo="$BATS_TEST_TMPDIR/upstream"
  git init -q -b main "$repo"
  echo 'echo "$SKIP_COMPANY_OVERLAY $*"' > "$repo/install.sh"
  git -C "$repo" add install.sh
  git -C "$repo" -c user.name=Test -c user.email=test@example.org -c commit.gpgsign=false commit -qm initial
  pin=$(git -C "$repo" rev-parse HEAD)
  git -C "$repo" -c user.name=Test -c user.email=test@example.org -c commit.gpgsign=false commit --allow-empty -qm later
  git config --global url."file://$repo".insteadOf https://github.com/voidmatcha/dotfiles.git
  export GIT_ALLOW_PROTOCOL=file
  launcher="$BATS_TEST_TMPDIR/launcher"
  sed "s/__DOTFILES_REVISION__/$pin/" "$BATS_TEST_DIRNAME/../scripts/dotfiles-setup" > "$launcher"

  run bash "$launcher" --dry-run
  [ "$status" -eq 0 ]
  [[ "$output" == *"true --dry-run"* ]]
  [ "$(git -C "$DOTFILES_DIR" rev-parse HEAD)" = "$pin" ]
  [ "$(git -C "$DOTFILES_DIR" rev-parse --abbrev-ref '@{u}')" = origin/main ]
  [ "$(git -C "$DOTFILES_DIR" branch --show-current)" = main ]
  touch "$DOTFILES_DIR/local"
  run bash "$launcher" --dry-run
  [ "$status" -eq 1 ]
  [ -f "$DOTFILES_DIR/local" ]
}

@test "the setup tap ships a pinned launcher and installs the same revision" {
  formula="$BATS_TEST_DIRNAME/../Formula/dotfiles.rb"
  pin=$(sed -n 's|.*dotfiles/\([0-9a-f]\{40\}\)/scripts/dotfiles-setup.*|\1|p' "$formula")
  [ "${#pin}" -eq 40 ]
  grep -Fq "\"__DOTFILES_REVISION__\", \"$pin\"" "$formula"
  expected=$(shasum -a 256 "$BATS_TEST_DIRNAME/../scripts/dotfiles-setup" | cut -d' ' -f1)
  grep -Fq "sha256 \"$expected\"" "$formula"
}
