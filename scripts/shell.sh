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
    (
      installer=$(mktemp)
      trap 'rm -f "$installer"' EXIT
      download_verified "https://raw.githubusercontent.com/ohmyzsh/ohmyzsh/632ed7fc4db05c69070e0aae261a16c0401ce89a/tools/install.sh" \
        e014bc0b327a506de7f9db0d62149b2a41495d8a4630626c026904c2afbd7d6b "$installer" || exit 1
      sh "$installer" --unattended
    )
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

# ── ~/.local/bin ahead of /usr/local/bin in every shell ──
# .zshrc only covers interactive shells; agent tool shells (`zsh -c`, `zsh -lc`)
# skip it. .zshenv covers every zsh, and .zprofile runs after /etc/zprofile's
# path_helper, which would otherwise push ~/.local/bin behind /usr/local/bin.
# Other installers (Codex, rustup) also write these files, so dotfiles owns only
# a marked block instead of symlinking the whole file.
LOCAL_BIN_BLOCK_BEGIN="# >>> dotfiles local-bin >>>"
LOCAL_BIN_BLOCK_END="# <<< dotfiles local-bin <<<"

# replace_rc_file <file> <new-content-file> <backup-suffix>
# Swap a shell startup file for rewritten content. A symlinked rc file belongs
# to another manager (stow, chezmoi, a second repo); renaming over the link
# would silently detach it, so it is left alone. The original mode is kept, and
# a failed backup or rename warns instead of aborting the whole setup.
replace_rc_file() {
  local file="$1" new="$2" suffix="$3" mode
  if [ -L "$file" ]; then
    rm -f "$new"
    warn "$file is a symlink ($(readlink "$file")); not rewriting it — add the change at the link target instead"
    return 1
  fi
  if [ -f "$file" ]; then
    mode="$(stat -f %Lp "$file" 2>/dev/null || echo 644)"
    # Keep the first backup: it is the file as it was before dotfiles touched it.
    if [ ! -e "$file.$suffix" ] && ! cp -p "$file" "$file.$suffix"; then
      rm -f "$new"
      warn "could not back up $file; left it untouched"
      return 1
    fi
  else
    mode=644
  fi
  chmod "$mode" "$new"
  if ! mv "$new" "$file"; then
    rm -f "$new"
    warn "could not replace $file; left it untouched"
    return 1
  fi
}

# ensure_local_bin_block <file> [zsh|bash]
# zsh appends the block (it should run last, after other installers' PATH
# edits). bash prepends it: SDKMAN requires its init line to stay at the end of
# ~/.bash_profile.
ensure_local_bin_block() {
  local file="$1"
  local flavor="${2:-zsh}"
  local tmp rest block awk_status
  if $DRY_RUN; then
    info "[dry-run] ensure ~/.local/bin PATH block in $file"
    return 0
  fi
  tmp="$(mktemp)"
  rest="$(mktemp)"
  block="$(mktemp)"
  if [ -f "$file" ]; then
    # An unterminated block (END marker edited away) would make "skip to END"
    # swallow the rest of the file, so refuse to rewrite rather than guess.
    awk_status=0
    awk -v begin="$LOCAL_BIN_BLOCK_BEGIN" -v end="$LOCAL_BIN_BLOCK_END" '
      $0 == begin { skip = 1; next }
      $0 == end { skip = 0; next }
      !skip { print }
      END { if (skip) exit 3 }
    ' "$file" > "$rest" || awk_status=$?
    if [ "$awk_status" -ne 0 ]; then
      rm -f "$tmp" "$rest" "$block"
      if [ "$awk_status" -eq 3 ]; then
        warn "$file has '$LOCAL_BIN_BLOCK_BEGIN' without '$LOCAL_BIN_BLOCK_END'; left it untouched — restore the END line, then re-run"
      else
        warn "could not read $file (awk exit $awk_status); left it untouched"
      fi
      return 0
    fi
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
  replace_rc_file "$file" "$tmp" pre-dotfiles-local-bin || return 0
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
  if ! awk -v old="$SDKMAN_BASH_INIT_LINE" -v new="$SDKMAN_BASH_INIT_GUARDED" '
    $0 == old { print "# sdkman-init needs Bash 4+; macOS /bin/bash is 3.2."; print new; next }
    { print }
  ' "$file" > "$tmp"; then
    rm -f "$tmp"
    warn "could not read $file; left SDKMAN init unguarded"
    return 0
  fi
  replace_rc_file "$file" "$tmp" pre-dotfiles-sdkman || return 0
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
