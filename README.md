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
Keep that checkout in place for linked settings. If Homebrew asks for trust,
[review the formula](REFERENCE.md#homebrew-tap) before granting it.

### Bitwarden on a new Mac (optional)

Setup installs the Secrets Manager CLI. To use [personal API keys](REFERENCE.md#personal-secrets-on-macos),
create a read-only machine account for this Mac, then run the following from the checkout.
Replace `ORG_UUID` with your organization ID and enter the machine token at the hidden prompt.

```sh
cd ~/dotfiles
uv run --script scripts/setup-secrets.py ORG_UUID --register
```

The token stays in macOS Keychain. Run `./scripts/doctor.sh` to check local setup offline.

## Existing checkout

```sh
cd ~/dotfiles
./scripts/doctor.sh  # Check the current setup
./update.sh --check  # Preview updates
./update.sh          # Apply updates
```

Homebrew upgrades packages in the [Brewfile](Brewfile) to the latest stable
release available for each formula or cask. Versioned formulas such as
`python@3.12` and `postgresql@18` stay on their selected release lines.
Run `brew outdated --verbose` to compare installed and available versions across Homebrew.

[Setup and troubleshooting](REFERENCE.md) · [Session history](REFERENCE.md#llmwiki) · [Verification](REFERENCE.md#verification)
