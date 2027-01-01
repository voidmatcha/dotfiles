# macOS dotfiles

Set up T3 Code, Claude Code and Codex with shared [agent rules](configs/AGENTS.md)
and [skills](plugins/local-skills/skills), plus [Homebrew packages](Brewfile),
shell tools and macOS preferences.

## First install

Run as your regular user with [Homebrew](https://brew.sh) installed.

```sh
brew install voidmatcha/tap/dotfiles && dotfiles-setup
```

To preview setup, append `--dry-run` to the command. This still installs the
launcher and clones `~/dotfiles`. Keep the checkout in place for linked settings.

## Existing checkout

```sh
cd ~/dotfiles
./scripts/doctor.sh  # Check the current setup
./update.sh --check  # Preview updates
./update.sh          # Apply updates
```

[Setup and troubleshooting](REFERENCE.md) · [Session history](REFERENCE.md#llmwiki) · [Verification](REFERENCE.md#verification)
