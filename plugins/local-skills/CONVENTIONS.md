# Local skills conventions

## Ownership: local skills win

Skills under `plugins/local-skills/skills/` are owned by this repo. Upstream
skills pulled by `scripts/skills.sh` are pinned copies that can be re-fetched at
any time. When a name appears on both sides, the local skill wins and the
upstream install is skipped — enforced in `install_upstream_skill_from_url`, not
just documented here.

The asymmetry is deliberate. A local skill has its only original in this repo,
while an upstream skill is one `curl` away from the pinned SHA. Losing the local
one is unrecoverable; skipping the upstream one costs nothing.

Two related guarantees in the same function:

- A locally edited upstream skill is backed up to `SKILL.md.backup` before being
  replaced, and identical content is left untouched so mtimes stay stable.
- Replacing a symlink logs where it pointed first. The install path deletes
  symlinks to swap in a directory, so without that line the target is gone with
  no record.

## Cache propagation

Claude Code reads a cached copy of this plugin, not the working tree, and
invalidates it on `plugin.json`'s `version` alone. Editing a skill without
bumping the version leaves the edit invisible while every command reports
success — measured once at 27 days stale and two skills short. `skills.sh`
detects the divergence and bumps the patch version to force a refresh; commit
the bumped manifests along with the skill change.

## Local-only overrides

Use `*.local.md` for machine-, company-, or project-private instructions that
must not be committed. The repo ignores these files by default.

Allowed locations:

- `plugins/local-skills/CONVENTIONS.local.md` for plugin-wide local policy.
- `plugins/local-skills/skills/<skill>/<skill>.local.md` for one skill.
- `configs/agents/*.local.md`, `configs/commands/*.local.md`, or matching
  tool-owned local paths when a tool explicitly documents that extension point.

Rules:

1. A tracked file must explicitly opt in before reading a local override.
2. Local overrides may add constraints, private routing, examples, or vocabulary.
3. Local overrides must not weaken safety, privacy, provenance, or verification
   requirements from tracked files.
4. Never rely on a local override for behavior required in CI or on a fresh clone.
5. When a local override materially changes behavior, mention that it was applied
   without revealing private contents.

## Local skills — when to use which

Local skills auto-trigger from their `description`; you describe the situation,
not the name. This index is for the judgment-call ones that are easy to forget:

| Situation | Skill |
| --- | --- |
| Review a change, stress-test assumptions and recheck findings | `review-loop` |
| Reassess confidence in a recommendation or decide whether it is worth acting on | `bet-your-life` |
| Assess unclaimed work or prepare an upstream PR | `oss-pr` |
| Practice explaining the reasoning behind a real patch | `oss-tutor` |
| AI output to fact-check before trusting or publishing | `verify-output` |
| Bug / regression / flaky failure — find the cause | `hypothesis-debugging` |
| Need public web/GitHub research beyond local files | `agent-reach` |
| Imported or adapted an external agent asset | [Source provenance](#source-provenance) |
| Decide whether overlapping agent surfaces should be pruned | `agent-usage-audit` |
| Check or review an English-to-Korean translation or a Korean rewrite | `gyojeong` (installed from its own repo, when present) |
| Verify dotfiles or apply requested changes | `dotfiles-sync` |
| Decide continue / compact / clear / hand off | `context-check` |

## Contribution workflows

The three skills are original local procedures. They run independently of Magpie. Use public examples as design references, never as authority for another project's policy.

- Review decisions and counterexamples: [Google's test review guidance](https://github.com/google/eng-practices/blob/master/review/reviewer/looking-for.md), [Superpowers feedback handling](https://github.com/obra/superpowers/tree/main/skills/receiving-code-review) and [Magpie testing fixtures](https://github.com/apache/magpie/tree/main/tools/skill-evals/evals/pr-management-code-review/step-4-testing). Keep failed controls and distinguish test presence from detection.
- Contribution preparation: [Magpie issue gathering](https://github.com/apache/magpie/blob/main/plugins/magpie-issue/skills/triage/state-gather.md), [first PR checks](https://github.com/apache/magpie/tree/main/plugins/magpie-pr-management/skills/pre-first-pr-check) and [GitHub review threads](https://github.com/openai/skills/tree/main/skills/.curated/gh-address-comments). Always state the actual read coverage.
- Tutoring: [grilling](https://github.com/mattpocock/skills/tree/main/skills/productivity/grilling) maps decision dependencies. [BloomTutor](https://github.com/Li-Evan/BloomTutor/tree/main/skills/learn-feynman) elicits explanations. In interview mode wait for the learner's prediction before suggesting an answer.
- When evaluating impact, compare against the same artifacts without the skill and separate routing from outcomes. See [skill-creator](https://github.com/anthropics/skills/tree/main/skills/skill-creator) and the local bench-protocol.

## Source provenance

For imported skills, prompts, scripts and hooks, record the upstream URL, license,
import mode (vendored, adapted or inspired) and local changes beside the asset.
Keep upstream license files. Mark missing facts as unknown and flag them for review.
Use `license` and string-valued `metadata` entries such as
`dotfiles.provenance.upstream`, `dotfiles.provenance.mode` and
`dotfiles.provenance.local-changes` in skill frontmatter.
Run `python3 scripts/source_provenance_audit.py --strict` from the dotfiles root.
