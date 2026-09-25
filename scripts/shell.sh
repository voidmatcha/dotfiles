#!/bin/bash
set -euo pipefail
TAG="shell"
# shellcheck source=scripts/lib/common.sh
source "$(cd "$(dirname "$0")" && pwd)/lib/common.sh"

ZSH_CUSTOM="${ZSH_CUSTOM:-$HOME/.oh-my-zsh/custom}"

# ── Oh My Zsh ──
if [ -d "$HOME/.oh-my-zsh" ]; then
  if $UPGRADE; then
    info "Updating Oh My Zsh..."
    git_pull_if_clean "$HOME/.oh-my-zsh"
  else
    info "Oh My Zsh already installed"
  fi
else
  info "Installing Oh My Zsh..."
  if $DRY_RUN; then
    info "[dry-run] Skipping Oh My Zsh install"
  else
    sh -c "$(curl -fsSL https://raw.githubusercontent.com/ohmyzsh/ohmyzsh/master/tools/install.sh)" "" --unattended
  fi
fi

# ── Plugins ──
install_plugin() {
  local name="$1"
  local repo="$2"
  local dest="$ZSH_CUSTOM/plugins/$name"

  if [ -d "$dest" ]; then
    if $UPGRADE; then
      info "Updating $name..."
      git_pull_if_clean "$dest"
    else
      info "$name already installed"
    fi
    return
  fi

  info "Installing $name..."
  if $DRY_RUN; then
    info "[dry-run] Skipping $name install"
  else
    git clone --depth=1 "$repo" "$dest"
  fi
}

install_plugin "zsh-autosuggestions" "https://github.com/zsh-users/zsh-autosuggestions.git"
install_plugin "zsh-syntax-highlighting" "https://github.com/zsh-users/zsh-syntax-highlighting.git"
install_plugin "zsh-completions" "https://github.com/zsh-users/zsh-completions.git"

# ── ~/.local/bin first in every zsh ──
# .zshrc only covers interactive shells; agent tool shells (`zsh -c`, `zsh -lc`)
# skip it. .zshenv covers every zsh, and .zprofile runs after /etc/zprofile's
# path_helper, which would otherwise push ~/.local/bin behind /usr/local/bin.
# Other installers (Codex, rustup) also write these files, so dotfiles owns only
# a marked block instead of symlinking the whole file.
LOCAL_BIN_BLOCK_BEGIN="# >>> dotfiles local-bin >>>"
LOCAL_BIN_BLOCK_END="# <<< dotfiles local-bin <<<"

# ensure_local_bin_block <file> [zsh|bash]
# zsh appends the block (it should run last, after other installers' PATH
# edits). bash prepends it: SDKMAN requires its init line to stay at the end of
# ~/.bash_profile.
ensure_local_bin_block() {
  local file="$1"
  local flavor="${2:-zsh}"
  local tmp rest block
  if $DRY_RUN; then
    info "[dry-run] ensure ~/.local/bin PATH block in $file"
    return 0
  fi
  tmp="$(mktemp)"
  rest="$(mktemp)"
  block="$(mktemp)"
  if [ -f "$file" ]; then
    awk -v begin="$LOCAL_BIN_BLOCK_BEGIN" -v end="$LOCAL_BIN_BLOCK_END" '
      $0 == begin { skip = 1; next }
      $0 == end { skip = 0; next }
      !skip { print }
    ' "$file" > "$rest"
  fi
  {
    printf '%s\n' "$LOCAL_BIN_BLOCK_BEGIN"
    # shellcheck disable=SC2016 # written literally for the shell to expand later
    if [ "$flavor" = "bash" ]; then
      printf '%s\n' 'export PATH="$HOME/.local/bin:$PATH"'
    else
      printf '%s\n' 'path=("$HOME/.local/bin" ${path:#$HOME/.local/bin})' 'export PATH'
    fi
    printf '%s\n' "$LOCAL_BIN_BLOCK_END"
  } > "$block"
  if [ "$flavor" = "bash" ]; then
    cat "$block" "$rest" > "$tmp"
  else
    cat "$rest" "$block" > "$tmp"
  fi
  rm -f "$rest" "$block"
  if [ -f "$file" ] && cmp -s "$tmp" "$file"; then
    rm -f "$tmp"
    return 0
  fi
  [ ! -f "$file" ] || cp "$file" "$file.pre-dotfiles-local-bin"
  chmod 644 "$tmp"
  mv "$tmp" "$file"
  info "Ensured ~/.local/bin PATH block in $file"
}

ensure_local_bin_block "$HOME/.zshenv"
ensure_local_bin_block "$HOME/.zprofile"
# SDKMAN's installer (dev.sh, which runs before this) appends an init line to
# the bash startup files, but sdkman-init needs Bash 4+ and macOS /bin/bash is
# 3.2, so every login bash printed "bad substitution". Guard only that exact
# line in place; its position stays last, as SDKMAN requires.
SDKMAN_BASH_INIT_LINE='[[ -s "$HOME/.sdkman/bin/sdkman-init.sh" ]] && source "$HOME/.sdkman/bin/sdkman-init.sh"'
SDKMAN_BASH_INIT_GUARDED='[[ "${BASH_VERSINFO[0]:-0}" -ge 4 && -s "$HOME/.sdkman/bin/sdkman-init.sh" ]] && source "$HOME/.sdkman/bin/sdkman-init.sh"'

guard_sdkman_bash_init() {
  local file="$1" tmp
  [ -f "$file" ] && grep -qxF "$SDKMAN_BASH_INIT_LINE" "$file" || return 0
  if $DRY_RUN; then
    info "[dry-run] guard SDKMAN init for Bash 4+ in $file"
    return 0
  fi
  tmp="$(mktemp)"
  awk -v old="$SDKMAN_BASH_INIT_LINE" -v new="$SDKMAN_BASH_INIT_GUARDED" '
    $0 == old { print "# sdkman-init needs Bash 4+; macOS /bin/bash is 3.2."; print new; next }
    { print }
  ' "$file" > "$tmp"
  cp "$file" "$file.pre-dotfiles-sdkman"
  chmod 644 "$tmp"
  mv "$tmp" "$file"
  info "Guarded SDKMAN init for Bash 4+ in $file"
}

guard_sdkman_bash_init "$HOME/.bash_profile"
guard_sdkman_bash_init "$HOME/.bashrc"

# Login bash runs /etc/profile's path_helper first. Creating ~/.bash_profile on
# a machine that only has ~/.profile would stop bash from reading ~/.profile, so
# use whichever file bash actually reads.
if [ -f "$HOME/.bash_profile" ]; then
  ensure_local_bin_block "$HOME/.bash_profile" bash
else
  ensure_local_bin_block "$HOME/.profile" bash
fi

info "Shell setup done"
