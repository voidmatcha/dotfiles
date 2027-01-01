# macOS dotfiles

Set up T3 Code, Claude Code and Codex with shared [agent rules](configs/AGENTS.md)
and [skills](plugins/local-skills/skills), plus [Homebrew packages](Brewfile),
shell tools and macOS preferences.

## First install

Run as your regular user with [Homebrew](https://brew.sh) installed.

```sh
brew tap voidmatcha/setup https://github.com/voidmatcha/dotfiles
brew install dotfiles
dotfiles-setup
```

Use `dotfiles-setup --dry-run` to preview changes. It still clones `~/dotfiles`.
Keep that checkout in place for linked settings. See [tap migration](REFERENCE.md#homebrew-tap)
if you used the old tap or Homebrew asks for trust.

## Existing checkout

```sh
cd ~/dotfiles
./scripts/doctor.sh  # Check the current setup
./update.sh --check  # Preview updates
./update.sh          # Apply updates
```

[Setup and troubleshooting](REFERENCE.md) · [Session history](REFERENCE.md#llmwiki) · [Verification](REFERENCE.md#verification)
