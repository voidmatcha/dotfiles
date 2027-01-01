---
name: agent-usage-audit
description: "Audit installed Claude/Codex/Antigravity agents, skills, commands, metadata-level reference counts, and source-level token pressure to decide what to prune, keep, or route. This inventory skill does not mine historical correction content or decide the current session's handoff state."
---

# Agent Usage Audit

Prefer deterministic local audit scripts. Do not paste transcript contents, prompts,
raw command output, private paths, or project text.

## Workflows

Resolve the dotfiles checkout explicitly before running its repo-backed helpers:

```bash
DOTFILES_DIR="${DOTFILES_DIR:-$(
  for l in "$HOME/.zshrc" "$HOME/.agent/AGENTS.md" "$HOME/.claude/settings.json"; do
    t=$(readlink "$l" 2>/dev/null) || continue
    r=$(cd "$(dirname "$t")/.." 2>/dev/null && pwd) || continue
    [ -d "$r/scripts" ] && printf '%s' "$r" && break
  done
)}"
test -f "$DOTFILES_DIR/scripts/agent_usage_audit.py"
```

### Install/usage inventory

```bash
python3 "$DOTFILES_DIR/scripts/agent_usage_audit.py"
```

Use this to separate installed local assets, recent usage signals, and gaps where an
install exists but usage is absent or unproven. Counts are references, not successful
outcomes.

### Skill requests by session

Run `python3 "$DOTFILES_DIR/scripts/agent_usage_audit.py" skill-report --max-files 50`
before pruning. Sample recent files separately per provider. Count each skill once
per session per signal, falling back to file identity. Claude Skill and Read requests and Antigravity read_file requests
do not imply success. Shell command paths are weak hints including inspections.
Codex has only command hints here. Do not sum columns or compare provider rates.
Names outside the local inventory share one anonymous bucket per session and signal.
Missing files, malformed records and unobserved tool formats limit coverage.

### Source-level token pressure

```bash
python3 "$DOTFILES_DIR/scripts/agent_usage_audit.py" session-report --since 7d --format markdown --redact
```

Use this when deciding where token pressure is coming from across RTK, Claude local
logs, Codex and Antigravity CLI logs. Antigravity uses one full transcript per session and sums model input, cache reads and output. This is token volume, not billing. The report separates exact counters from estimated
tool-result pressure.

### RTK safety signals

```bash
python3 "$DOTFILES_DIR/scripts/rtk_safety_report.py" --since 30d
```

Use this to inspect fallback, explicit bypass, and repeat-after-compression candidate
counts. Repeat candidates are correlation only: same hashed command and cwd within the
repeat window after a high-compression event.

## Recommendation rules

- Before pruning, distinguish invocation, file inspection and demand for the underlying task. Low name counts alone do not justify deletion. Check overlap, automatic hooks, recovery cost and distinct days or sessions. Report unknowns when only metadata is available.
- If a separate, authorized aggregate of natural-language requests exists, compare the same time window and provider coverage. Keep denominators separate. Check whether removing the busiest sessions reverses the recommendation. Never infer skill efficacy from repeated requests.
- Recommend additions or removals only from observed patterns plus explicit user goals.
- Treat exact provider/local counters separately from heuristic token estimates.
- Treat RTK compression as command-output compression, not total-cost reduction.
- If data-source notes say a log is missing, report the gap instead of inferring from it.
