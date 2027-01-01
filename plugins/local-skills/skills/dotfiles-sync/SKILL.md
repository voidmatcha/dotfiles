---
name: dotfiles-sync
description: "Verify dotfiles, hooks, manifests and config, or apply requested updates to this machine. Use for dotfiles 검증, hook 등록 확인, plugin drift, skill pins, dotfiles 반영 or sync. Verification alone never authorizes changes."
---

# Verify or sync dotfiles

Use **Verify only** for checks, audits and ambiguous requests. Use **Apply changes** only when the user asks to install, update or sync. Resolve the checkout first, regardless of the current directory.

Scripts execute and verify. This skill interprets and decides. Never hand-roll an
install command — delegate to the repo's own entry points.

```bash
DOTFILES_DIR="${DOTFILES_DIR:-$(
  for l in "$HOME/.zshrc" "$HOME/.agent/AGENTS.md" "$HOME/.claude/settings.json"; do
    t=$(readlink "$l" 2>/dev/null) || continue
    r=$(cd "$(dirname "$t")/.." 2>/dev/null && pwd) || continue
    [ -d "$r/scripts" ] && printf '%s' "$r" && break
  done
)}"
test -f "$DOTFILES_DIR/scripts/doctor.sh" && test -f "$DOTFILES_DIR/scripts/verify.sh"
```

## Verify only

Do not install, sync, repair or edit files in this mode. If tools are limited to reading files, inspect the requested scope and identify checks you could not execute.

- Run `bash "$DOTFILES_DIR/scripts/verify.sh" --quick` for syntax, available ShellCheck, Python tests, manifests, hook settings, configuration parsing and diff whitespace.
- For full smoke validation use `bash "$DOTFILES_DIR/scripts/verify.sh" --full`. This requires ShellCheck and Bats and includes the complete Bats suite.
- For installed skill drift, compare the source with the copy actually selected by the host. Run `python3 "$DOTFILES_DIR/scripts/skill_drift.py" "$source_skill" "$installed_skill"`. Read its JSON and exit code together. Code 0 means identical, 1 means version or content drift, 2 means unavailable. Report intentional pins separately. Never infer the active copy from cache directory order.

Report the command, outcome and gaps, then stop. Do not claim install safety from static inspection alone. If repairs are separately requested, make the smallest relevant fix and repeat the same check.

## Apply changes

1. **Read state before changing it.**
   - `bash "$DOTFILES_DIR/scripts/doctor.sh"` — health plus the `-- llm tooling --`
     section (plugin drift, marketplace age, session capture, codex hooks, skill pins)
   - `git -C "$DOTFILES_DIR" status --porcelain` — uncommitted work blocks `git pull`
   - `bash "$DOTFILES_DIR/scripts/update.sh" --check` — preview, changes nothing
   - For a bundled-skills-only request use `bash "$DOTFILES_DIR/scripts/update.sh" --local-skills-only --check` instead of the general preview. Check cache differences against the source and HEAD before applying. This path skips pull and unrelated upgrades.
2. **Decide direction per divergence.** See "Which side wins" below.
3. **Apply** through the same update entry point without `--check`. Keep `--local-skills-only` for the narrow path. Verify which CODEX_HOME received links, inspect the active Claude cache against the source and report any untouched profiles. A cached current session can still need reopening.
4. **Verify** with `bash "$DOTFILES_DIR/scripts/verify.sh" --quick` and re-run
   `doctor.sh`. Compare the `llm tooling` section against step 1.
5. **Report restarts.** Source `scripts/lib/sync-map.sh` and call
   `restart_notes_since <last-applied-commit>`. Never restart an agent session
   yourself — an interrupted session cannot be undone.

## Which side wins

The repo is the source of truth only where the installed path is a symlink into it.

- **Symlinked** (`~/.zshrc`, `~/.claude/settings.json`, `~/.agent/AGENTS.md`,
  verified Codex skill links): edits already affect the checkout. Preserve uncommitted work.
- **Claude plugin cache**: compare cached files to the checkout and the prior version. Use the local skills sync path for source changes. Preserve any cache-only edits before updating.
- **Real files** (`~/.codex/config.toml`, `~/.codex/hooks.json`, `~/.codex/AGENTS.md`):
  both the machine and the scripts write here. A local edit that is not represented
  in the repo will be absent on the next machine and may be lost when a script
  rewrites the file. When the local copy is ahead, **capture it back into the repo
  first**, then apply. Do not let a script overwrite an unrecorded local change.
- **Both changed**: stop and ask. Do not merge silently.

## Judgment this skill owns

Scripts cannot make these calls, which is why they land here:

- **Version drift is a proxy; capture is the outcome.** `session-capture` showing
  `codex: 0 sessions in 7d` after known Codex activity is evidence that capture may
  be broken even when every version reads current. With no evidence of activity,
  report the observation instead of diagnosing a failure.
- **Whether an upgrade is worth taking.** Read release notes and open issues for
  anything far behind before recommending it.
- **Back up mutable state before upgrading its owner.** Locate ownership through the
  documented catalog, inspect the tool's state contract, and snapshot non-rebuildable
  data before a version jump.
- **Repair versus reinstall.** Idempotent re-runs fix drift, not corruption. When a
  plugin cache holds several versions, a symlink points somewhere unexpected, or a
  hook is registered but rejected at runtime, uninstall and reinstall through the
  repo's scripts rather than patching around it.
- **Whether a pinned SHA should move.** `skill-pin` entries are deliberate. Bumping
  one is a decision, not maintenance.

## Landing rule

For changes to skill routing, hook policy, selection, script output or side effects, reproduce the failure and a healthy control before editing. Exercise both paths again with the updated artifact. Distinguish static checks from observed behavior.

When a finding exposes a repeatable contract gap inside the requested scope, capture
it in the smallest durable script, check, fixture, or test. One-off observations and
uncertain hypotheses may remain in the report; do not expand a verification request
into implementation merely to preserve them.

## Notes

- `update.sh` refuses to pull with a dirty checkout. That guard is correct; commit or
  stash rather than bypassing it.
- `doctor.sh` exits non-zero only on `fail`, not on `warn`. Read the warnings.
- Do not claim a sync succeeded without fresh `doctor.sh` output taken after the run.
