# Dotfiles reference

macOS setup for AI coding assistants: [Claude Code] and [Codex].

One local operating layer for:

- shared assistant policy
- shared safety hooks and permission policy
- token-pressure measurement with explicit limits
- repeatable setup verification

Start points:

- **Policy**: [`configs/AGENTS.md`](configs/AGENTS.md), [`configs/CLAUDE.md`](configs/CLAUDE.md), [`configs/codex/AGENTS.md`](configs/codex/AGENTS.md), [`configs/codex/config.toml`](configs/codex/config.toml)
- **Measurement**: [Evidence summary](#evidence-summary-2026-07-06), [`configs/RTK.md`](configs/RTK.md)
- **Safety**: [`configs/hooks/pretool-guard.sh`](configs/hooks/pretool-guard.sh), [`plugins/local-skills/skills`](plugins/local-skills/skills)
- **Verification**: [`scripts/verify.sh`](scripts/verify.sh), [`tests/scripts.bats`](tests/scripts.bats), [`scripts/doctor.sh`](scripts/doctor.sh)

## Evidence summary (~2026-07-06)

These are separate counters, not one additive savings total.

| Surface | Current evidence | Safe interpretation |
| --- | --- | --- |
| [RTK] ingress reduction | `rtk gain` records command-output reduction estimates. The hook keeps search rewrites and bypasses `cat`/`head`/`tail`, whose default RTK read path returns full content. | Directional tool-output estimate only. Do not report it as realized token or billing savings. |
| Public usage ledger | [Tokscale]: 93.711B tokens and 95.8% cache-read through 2026-07-05. | Public token-mix snapshot. Not causality proof for one repo change. |
| Headroom proxy health *(retired 2026-08)* | 22,337 routed requests. 18,469 cached (82.7%). 54 failed (0.24%). 0 rate-limited. 1 cache-bust. | Measured while the Headroom proxy was in use. It is proxy telemetry, never a token-savings figure — output-token savings were never claimed, because no baseline or holdout run existed. Kept as a record of what was measured; the layer has since been removed. |

Cross-machine totals are omitted until each machine is refreshed with the same capture window.

## Install

See the [installation guide](README.md) for the Homebrew command.

Run the installer as your regular user. Some steps request administrator approval. The Homebrew launcher skips the private company overlay.

Run from an existing clone:

```bash
cd ~/dotfiles
./install.sh
```

Update an existing machine:

```bash
./update.sh --check # preview: git pull + install.sh --dry-run --upgrade
./update.sh         # git pull --ff-only + install.sh --upgrade
./update.sh --no-pull
```

The default update rerun converges installed package-manager tools and direct
release binaries to the latest release on each configured update channel.
Intentional skill commit pins and the 1.5 GB whisper model are preserved; use
`--setup-only` to skip explicit refreshes of already-installed tools.

Health/status snapshot:

```bash
./scripts/doctor.sh
```

`bootstrap.sh` installs Xcode Command Line Tools when `git` is missing, clones this repo into `~/dotfiles`, and hands off to `./install.sh`. The `company/` overlay runs only when the submodule exists locally.

Setup checks SHA-256 before running downloaded installers for Homebrew, Oh My Zsh, nvm, SDKMAN, pyenv, Claude Code and standalone Codex. It also verifies new Whisper model downloads. GitHub release binaries must match the asset digest before even the version check. These checks cover the direct downloads. Upstream installers manage their own dependencies.

If an installer changes, review the official release and compare its contents with the previous version. Check the publisher's digest or signature when available. Update the pinned URL and digest together in the calling script. Keep the nvm tag aligned with its installer commit. A mismatch blocks execution, including routine changes at an unversioned installer URL.

<details>
<summary>What gets installed</summary>

| Area | Installs/configures | Source |
| --- | --- | --- |
| macOS defaults | Dock, Finder, keyboard, screenshots, firewall. | [`scripts/macos.sh`](scripts/macos.sh) |
| CLI packages | [Homebrew] tools, [Bats], [gitleaks], [uv], [gettext], [Docker CLI] on [colima] (compose, buildx, and the credential helper from Homebrew; no Docker Desktop). | [`Brewfile`](Brewfile), [`scripts/brew.sh`](scripts/brew.sh) |
| Language runtimes | [nvm], [Node.js] LTS, [Corepack], [pyenv], latest [Python] 3, [SDKMAN!], [OpenJDK] LTS, [Maven]. | [`scripts/dev.sh`](scripts/dev.sh) |
| Shell and Git | [Zsh] plugins, [direnv], `~/.local/bin` first on PATH in every zsh and login bash (marked blocks in `~/.zshenv`, `~/.zprofile`, and `~/.bash_profile`, or `~/.profile` when there is no `~/.bash_profile`), personal/work Git identities, SSH signing via [OpenSSH]. | [`scripts/shell.sh`](scripts/shell.sh), [`scripts/git.sh`](scripts/git.sh) |
| Agent CLIs | [Claude Code], [Codex]. | [`scripts/claude.sh`](scripts/claude.sh), [`scripts/codex.sh`](scripts/codex.sh), [`scripts/dev.sh`](scripts/dev.sh) |
| Local services | [OpenSSH], [code-server]. Keep web listeners on loopback. | [`scripts/services.sh`](scripts/services.sh) |

Run a focused installer when full setup is not needed:

```bash
./scripts/brew.sh
./scripts/macos.sh
./scripts/dev.sh
./scripts/shell.sh
./scripts/git.sh
./scripts/codex.sh
./scripts/claude.sh
./scripts/services.sh
```

</details>

## Agent layer

The point is not to make [Claude Code] and [Codex] identical. The point is to keep policy, skills, MCP routing, and verification consistent while each tool keeps its native workflow.

Claude imports `@~/.agent/AGENTS.md` through [`configs/CLAUDE.md`](configs/CLAUDE.md). In plain terms, it imports ~/.agent/AGENTS.md.

Antigravity CLI setup links the shared rules to `~/.gemini/config/AGENTS.md` and the installed Codex `project-resume` and `local-preview-server` skills under `~/.gemini/config/skills/`. It preserves existing overrides and the separate Tessl rules. Run `bash scripts/antigravity.sh` after installing the skill or CLI, then start a new session.

Codex setup writes `~/.codex/config.toml` from [`configs/codex/config.toml`](configs/codex/config.toml). It enables `[features] goals = true`, keeps `mcp_servers` entries in generated TOML, and installs Codex skills with `scripts/skills.sh codex`.
On upgrades, `scripts/codex.sh` updates a standalone Codex installation in place and uses npm otherwise.

Heavy model modes stay harness-specific and opt-in: Claude reserves Fable for
its hardest, longest-running work, while Codex reserves Ultra for large tasks
with independently bounded parallel lanes. Neither mode broadens task scope.

| Surface | Role | Source |
| --- | --- | --- |
| [Claude Code] | Claude execution with shared AGENTS.md rules, hooks, MCP, and [RTK] policy. | [`scripts/claude.sh`](scripts/claude.sh), [`configs/CLAUDE.md`](configs/CLAUDE.md), [`configs/claude-settings.json`](configs/claude-settings.json) |
| [Codex] | Codex execution with goals and native subagents. Automatic memory is disabled for Claude and Codex. | [`scripts/codex.sh`](scripts/codex.sh), [`configs/codex/config.toml`](configs/codex/config.toml) |
| [RTK] | Command-output compression before noisy shell output enters context. | [`configs/RTK.md`](configs/RTK.md), [`configs/rtk-config.toml`](configs/rtk-config.toml) |
| Local skills | Repo-owned procedures for context pressure, handoff, verification, previews, cleanup, and provenance. | [`plugins/local-skills/skills`](plugins/local-skills/skills) |
| [llmwiki](#llmwiki) | Work history from both harnesses compiled into one Obsidian vault. | [`scripts/llmwiki`](scripts/llmwiki), [`configs/llmwiki`](configs/llmwiki) |

### llmwiki

Session history lives in per-harness stores that nothing reads together, so
"what did we decide about X" has no answer a month later. llmwiki imports that
history incrementally and compiles it into an Obsidian vault that both Claude
and Codex write into and a human can edit.

| Piece | What it does |
| --- | --- |
| `ingest` | Deterministically parses Claude Code's and Codex's own native session JSONL logs (`~/.claude/projects`, `~/.codex/sessions`) into an append-only event log — no LLM re-summarization, no external plugin. Then runs `digest build`. |
| `digest` | Keeps the important parts of each session for the long term, checks them against the original and lists originals that are safe to remove. Never deletes a session. |
| `compile` | Rewrites vault views from those events, but only between `GEN:` markers. Everything outside them is human-owned and never touched. |
| `search`, `list-open`, `status` | An `rg` wrapper over the vault plus task queries. Use `digest search` for past sessions. No embeddings, no vector store. |
| `archive-sync` | Updates AgentsView, the backup copy of full sessions. Runs last each night and stops after two hours or when the disk runs low. |
| `serve` | Read-only vault viewer on `127.0.0.1`. |
| `snapshot` | Dated backups of authored vault content and the lesson ledger. Generated sections are cleared in the copy. |
| Hooks | `SessionStart` injects the current project's open tasks (up to 5 tasks and 480 characters, including the latest next step and verified result). A session named `T-0043` selects just that open task, even outside its checkout. `UserPromptSubmit` records cwd changes so work can be attributed to a project. Both fail open, and log their failures. |

Snapshots exclude settings, Git metadata, caches, symlinks, generated indexes,
event logs, session bindings and working directories. Only `lessons.ndjson` and
`digests/` are copied from the runtime directory. Keep original work outside `raw/`, which is
reserved for fetched sources. Only top-level patches, diffs, notebooks and
files named with a draft, experiment or result token are kept there by default.
A vault can also pin individual top-level raw files in `evidence.json`. Version 1
uses `frozen` for relative paths mapped to SHA-256 digests, `required` for editable
file paths and `links` for notes mapped to required local citations. Run
`python3 -m scripts.llmwiki lint` after updates. Snapshots verify the copied
files and citations before expiring older backups. Download
and raw-data folders in `tmp/` are omitted. Malformed generated markers
produce a warning and preserve the affected note intact. Older snapshots expire
under the existing retention policy.

The event log is an index with the opening 200 characters of each session.
`digest build` writes one private compressed file per session under
`~/.local/share/llmwiki/digests`. It holds every distinct request, the answer
that closed each turn, decision, lesson, open-item and preference sentences,
failures with their fix, changed files, commits and check results, each with its
source line. Text is extracted locally without a model and credentials, emails
and phone numbers are masked. Sessions that survive only in AgentsView are read
from its database. Unchanged sessions are skipped, and a digest outlives its
source. After each digest a second reader scans the raw file and records any
request, edited file, commit or final answer the digest lacks.

| Command | Use |
| --- | --- |
| `digest stats` | Counts by importance, missing items and lost sources. |
| `digest search PATTERN --project NAME`, `digest show KEY` | Find and read a digest. |
| `digest candidates --days 90` | Write `retention/candidates-DATE.json`. |

A candidate is older than the limit, matches its digest by size and time, has no
missing items, shortened or dropped user-session items or unreadable lines, belongs to no open
task or recently active session family, has an AgentsView copy and has its
digest in the latest snapshot. The manifest records SHA-256 for a last check
before any removal, which stays a manual and separately approved step. Files
changed by shell redirection appear only through their commits. AgentsView holds the full conversation of each synced
session, but some tool output is missing and a removed session cannot be resumed.
Do not run `agentsview prune` or delete `~/.agentsview/sessions.db`. For sessions
whose original is gone it is the only full copy. Snapshots and AgentsView sit on
the same disk, so they do not protect against losing it.

For historical sessions, run `python3 -m scripts.llmwiki.history --project NAME`
from the dotfiles root. Omit the filter for the complete JSONL index. This reads
the event log on demand and leaves hooks, events and task bindings untouched.
Each row represents one original session/project pair. Optional `history.json`
in the local llmwiki data directory accepts `aliases` (exact old names to
current names) and `topics` (labels to case-insensitive regular expressions).
Labels indicate mentions only. Requests and file contents stay out of the index.

Claude reads the vault convention from [`configs/AGENTS.md`](configs/AGENTS.md);
Codex gets the same text composed into `~/.codex/AGENTS.md` by
[`scripts/codex.sh`](scripts/codex.sh). Collection, compile, and snapshot run
unattended on a schedule; writing lessons and Library notes is manual and goes
through [`llmwiki-curate`](plugins/local-skills/skills/llmwiki-curate/SKILL.md).

For new sessions and imports, subdirectories and linked Git worktrees share
the primary checkout name. Explicit directory mappings and exclusions take
precedence. Old events stay intact. To resume work outside a checkout, run
`python3 -m scripts.llmwiki resume T-0043` from the dotfiles root. To record a
milestone, run `python3 -m scripts.llmwiki checkpoint --task T-0043 --verified
"Tests passed" --next "Check the release diff" --status doing`. Use
`--status blocked --blocked-by "reason"` for a blocker. Completed tasks remain
readable by ID and leave the startup brief. No model calls run in these hooks.

The vault path is configured, not hardcoded — `compile` refuses to run against a
swapped vault without saying what would be lost.

### Installed external skills and plugins

These are installed or enabled in addition to the repo local skills listed below. The `local-skills@dotfiles-local` plugin exposes those local skills to Claude.

| Use case | Item | What it does |
| --- | --- | --- |
| Review security basics. | [`security-guidance`](configs/claude-settings.json) | Adds official security guidance. |
| Check and review Korean translations and rewrites. | `gyojeong` | Runs a deterministic meaning check, a local sentence-level review link, and verified revisions. Installed from its own repo, not by this setup; routing applies only where it is present. |

This setup does not install or update `e2e-skills` or `ui-clone-skills`.
Install either from its own repository when needed; existing local installations
remain independent of dotfiles updates.

## Local skills: why they exist

Local skills turn recurring session decisions into named, checkable procedures. They are listed one-by-one so each can be audited later.

| Use case | Item | What it does |
| --- | --- | --- |
| Plan and verify a motion sequence. | [`motion-director`](plugins/local-skills/skills/motion-director/SKILL.md) | Compare visual directions and check rendered frames. |
| Create a multi-shot explainer. | [`explainer-default`](plugins/local-skills/skills/explainer-default/SKILL.md) | Use a structured sequence of shots. |
| Create a continuous explainer. | [`explainer-engaging`](plugins/local-skills/skills/explainer-engaging/SKILL.md) | Follow one object through a single take. |
| Create a short teaser. | [`explainer-high-energy`](plugins/local-skills/skills/explainer-high-energy/SKILL.md) | Time kinetic type and cuts to the beat. |
| Animate elements with GSAP. | [`gsap-core`](plugins/local-skills/skills/gsap-core/SKILL.md) | Choose tween properties and easing. |
| Sequence GSAP animations. | [`gsap-timeline`](plugins/local-skills/skills/gsap-timeline/SKILL.md) | Coordinate timing, labels and playback. |
| Set up a Three.js scene. | [`threejs-fundamentals`](plugins/local-skills/skills/threejs-fundamentals/SKILL.md) | Configure the camera, scene and renderer. |
| Animate a Three.js scene. | [`threejs-animation`](plugins/local-skills/skills/threejs-animation/SKILL.md) | Control keyframes, clips and mixers. |
| Review a change, stress-test assumptions and recheck findings. | [`review-loop`](plugins/local-skills/skills/review-loop/SKILL.md) | Keep failure evidence, healthy controls and remaining gaps separate. |
| Assess unclaimed work or prepare an upstream PR. | [`oss-pr`](plugins/local-skills/skills/oss-pr/SKILL.md) | Check overlap, project policy and evidence before drafting. |
| Practice explaining the reasoning behind a real patch. | [`oss-tutor`](plugins/local-skills/skills/oss-tutor/SKILL.md) | Predict outcomes and explain tradeoffs in your own words. |
| Need public internet evidence beyond the repo. | [`agent-reach`](plugins/local-skills/skills/agent-reach/SKILL.md) | Routes public web, GitHub, social, video, and RSS research while keeping internal URLs out of hosted readers. |
| Decide what agent surfaces to prune. | [`agent-usage-audit`](plugins/local-skills/skills/agent-usage-audit/SKILL.md) | Audits installed agents, skills, commands, MCPs, and recent usage. |
| Benchmark a tool or a skill's effect, and gate releases on it. | [`bench-protocol`](plugins/local-skills/skills/bench-protocol/SKILL.md) | Seeded-defect ground truth, precision/recall and paired-bootstrap lift, pre-registered PASS/FAIL/INCONCLUSIVE rules, run hygiene, and a `bench:gate` release gate; routes agent evals to skill-creator, `claude plugin eval`, or Inspect. |
| Decide continue, compact, clear, or hand off. | [`context-check`](plugins/local-skills/skills/context-check/SKILL.md) | Reads context, cache, and handoff pressure before changing session state. |
| Verify or apply dotfiles changes. | [`dotfiles-sync`](plugins/local-skills/skills/dotfiles-sync/SKILL.md) | Check hooks, manifests and configuration without syncing. For requested updates, inspect drift and local edits before applying changes through `update.sh`. |
| Debug a bug, regression, or flaky failure. | [`hypothesis-debugging`](plugins/local-skills/skills/hypothesis-debugging/SKILL.md) | Separates facts from assumptions and tracks falsifiable hypotheses. |
| Curate the llmwiki vault by hand. | [`llmwiki-curate`](plugins/local-skills/skills/llmwiki-curate/SKILL.md) | Writes the two things the nightly job cannot: `## 실패한 시도` lessons judged one candidate at a time, and Library notes from material dropped in `raw/`. Collection, compile, and snapshot stay automatic and LLM-free. |
| Track job postings in the llmwiki vault. | [`job-watch`](plugins/local-skills/skills/job-watch/SKILL.md) | Refreshes tracked postings, confirms whether one is still open, registers new ones, and scans target companies. Status refresh is deterministic and script-driven; judgement stays with the reader. |
| Refresh everything the llmwiki vault tracks in one request. | [`vault-refresh`](plugins/local-skills/skills/vault-refresh/SKILL.md) | Reads the vault's private refresh manifest, runs only the areas that are due (job postings through `job-watch`, web areas through parallel research agents), verifies changes at official sources, and ends with one dated synthesis ranked by the user's stated goal. What is tracked stays in the vault. |
| Preview a running app or static site. | [`local-preview-server`](plugins/local-skills/skills/local-preview-server/SKILL.md) | Verifies the local server and opens the requested T3 preview. |
| Track backlogs and handoffs locally. | `project-resume` | Use `~/.local/bin/agent-workspace` for task IDs, decisions and checkpoints. Keep private working notes outside the checkout. |
| Track imported workflow assets. | [`source-provenance`](plugins/local-skills/skills/source-provenance/SKILL.md) | Records standard Agent Skills provenance metadata and audits source, license, import mode, and local modifications. |
| Fact-check README, PR, or report claims. | [`verify-output`](plugins/local-skills/skills/verify-output/SKILL.md) | Extracts claims, tries to refute them, and classifies the result. |
| Open worktrees in browser VS Code. | [`worktree-open`](plugins/local-skills/skills/worktree-open/SKILL.md) | Builds deterministic code-server links for one worktree or all worktrees. |

For a session handoff, save a checkpoint with `agent-workspace` and reuse the task ID in T3.

`asset-improver` is retained under [`plugins/local-skills/quarantine/`](plugins/local-skills/quarantine/) for possible salvage, but it is not published as a skill. Its old workflow depends on skill names that are not portable across the installed runtimes, contains a machine-specific eval path, and can perform destructive Git recovery.

Keep `agent-reach` health checks non-mutating: use `agent-reach --version`, not
`agent-reach doctor`. The upstream doctor can recreate generic copies under
shared skill roots and shadow this repo's public-only adaptation. If upstream
setup is intentionally rerun, reinstall both local targets with
`scripts/skills.sh claude` and `scripts/skills.sh codex`, then restart active
Claude/Codex sessions.

## MCP governance and Tool routing

| Surface | Config | Policy |
| --- | --- | --- |
| [Claude Code] MCP | [`configs/mcp.json`](configs/mcp.json) | Registers [context7] and [Exa]. |
| [Codex] MCP | [`configs/codex/config.toml`](configs/codex/config.toml) | Registers [context7] and [OpenAI Docs MCP]. |
| Company/local fallback | `company/` overlay when present | Uses company-scoped MCP or local browser surfaces when hosted tools are inappropriate. |

Claude setup also removes the repository's explicit retired user-scope MCP
allowlist, including `chrome-devtools`, `figma-developer-mcp` and `zeplin`, on older
machines. It does not prune unknown or independently managed MCP registrations.

Credentials stay outside Git and should not be copied into every client config.
`dotfiles-auth` centralizes browser login, macOS Keychain storage, safe status
checks, repository routing, and process-scoped injection:

```bash
dotfiles-auth status
dotfiles-auth catalog                # names, routes, bindings, and stores; no values
dotfiles-auth setup all               # all OAuth flows + token-management pages
dotfiles-auth setup personal          # gh, Codex, Figma, Atlassian browser login
dotfiles-auth setup social            # X/Twitter, Reddit browser sessions
dotfiles-auth set all                 # personal + work-read credentials
dotfiles-auth register sentry SENTRY_AUTH_TOKEN work-ro
dotfiles-auth set sentry              # Keychain owns the hidden one-time prompt
dotfiles-auth profile set work-ro     # writes only to this repo's .git/config
dotfiles-auth run work-ro -- sentry-cli info
dotfiles-auth run work-rw -- codex    # RW credentials remain command-scoped
```

Zsh completion covers commands, setup scopes, profiles, and registered
environment-token names. Restart the terminal or run `source ~/.zshrc` after
installation, then use `dotfiles-auth <TAB>`; completion reads only the safe
`catalog` metadata and never retrieves Keychain values.

`setup all`, `setup personal`, and `setup work` open the official Figma,
Zeplin, and Atlassian token-management pages after the supported OAuth flows.
Confirm the active browser account before generating a personal or work token;
the command opens an allowlisted page but never reads browser storage or copies
cookies. A failed browser launch is reported without aborting the other login
flows.

The default is `personal-ro`. A repository can select `work-ro` through local
Git config; `work-rw` cannot be persisted. Claude and Codex shell wrappers call
`dotfiles-auth run auto`, so Keychain values reach only the selected child
process. Figma and Zeplin use separate personal/work Keychain entries; the
selected profile exposes only the conventional `FIGMA_API_KEY` and
`ZEPLIN_ACCESS_TOKEN` names for clients that need them. Git HTTPS continues
to use `git-credential-osxkeychain`, `gh auth
login` uses the system credential store, and SSH passphrases use the same
Keychain through `UseKeychain`.

`dotfiles-auth catalog` is the discovery contract for both people and agents.
It reports each credential's kind, profile route, environment binding, and
storage owner—including Git and browser-managed sessions—without retrieving a
secret value. Use it instead of searching Keychain, browser profiles, or shell
files for credentials.

`set personal`, `set work`, and `set all` batch the registered credentials;
`set all` intentionally excludes `work-rw`. Any environment-token consumer—CLI,
SDK, automation, or MCP—can use `register <name> <ENV_VAR> <profile>` without an
auth-script edit. Routing metadata lives at
`~/.config/dotfiles-auth/credentials.tsv`, while the value stays in Keychain.
`unregister <name>` removes both. The consuming program must still support the
declared environment variable; registration does not install or reconfigure it.

Browser sessions are a separate credential kind. [twitter-cli]
uses the signed-in browser directly by default, and [rdt-cli] owns its saved
Reddit session. `dotfiles-auth setup social` orchestrates those supported login
flows and `status` reports their local state, but it never copies raw cookies
into the shared environment. If a different client truly requires literal
token variables, register those variables individually and route them only to
the required profile.

Jira and Confluence use the selected Atlassian identity. The shared setup does
not register Figma, Zeplin or Atlassian MCP servers. Removing these registrations
leaves the separate personal and work credentials in Keychain intact.

Use `personal-ro` for personal Jira/Confluence reads, `work-ro` for company
reads, and `work-rw` only for an explicitly requested mutation. The token scopes
remain the actual read/write boundary.

Keep internal URLs out of hosted readers and search tools such as [Exa] and [Jina Reader]. Use the matching local browser profile.

[agent-browser] is a qualitative token-pressure control for targeted browser observation and authenticated browsing. It is not a numeric savings claim.

### Tool routing

| Task | Default tool | Reason |
| --- | --- | --- |
| Find definitions, references, or type errors in Python, TS/JS, or Java. | Claude Code LSP plugins ([`pyright-lsp`, `typescript-lsp`, `jdtls-lsp`][Claude Code LSP]) | Native LSP tool plus diagnostics after every edit, with no MCP server. Codex has no LSP: it runs `pyright`, `tsc --noEmit`, `shellcheck`, or the Java build per `AGENTS.md`. |
| Clean public web page extraction. | [Jina Reader] or [defuddle] | Fast Markdown extraction for public pages. Example: `defuddle parse <url> --markdown`. |
| Broad public web research. | [Exa] | Public search only, not for sensitive or internal URLs. |
| Authenticated or sensitive browsing. | [agent-browser] with an identity-specific persistent profile | Keeps auth and internal context out of hosted readers without exposing the daily Chrome profile. |
| Throwaway browser automation. | [agent-browser] | Clean browser automation for local targets. |
| Session context policy. | [`context-check`](plugins/local-skills/skills/context-check/SKILL.md) | Returns continue, compact, clear, or handoff advice. |

Web tooling note: [defuddle] is installed with `npm install -g defuddle`.

Authenticated browser state uses separate local-only profiles. Choose the path
that matches the active identity; never combine personal and work sessions:

```bash
agent-browser --profile "$HOME/.local/share/agent-browser/profiles/personal" open <url>
agent-browser --profile "$HOME/.local/share/agent-browser/profiles/work" open <url>
```

These directories contain login state, stay outside Git, and should be used only
on the matching trust surface. Do not attach automation to the daily Chrome
profile or keep a browser debugging endpoint open. Persistent authenticated
profiles also do not provide agent-browser's domain-containment mode; use a
fresh unauthenticated session when strict network containment is required.

When `defuddle` or a direct request returns a bot wall, redirect loop, empty
body, or Cloudflare interstitial, use [agent-browser]. A dead deep link should
be rediscovered from the site's own index before it is recorded as removed.
Use `agent-browser get text <selector>` or `agent-browser eval <js>` to inspect
the page; close an existing daemon first when a different profile matters.

For a byte-exact Claude Bash result, redirect `rtk proxy <cmd>` output to a
temporary file and inspect that file directly; the proxy alone is not evidence
that a surrounding transcript preserved every byte. For an explicit
context-pressure diagnosis, run
`python3 plugins/local-skills/skills/context-check/scripts/context_check.py diagnose --cwd "$PWD"`.

#### Research fact policy

`configs/AGENTS.md` requires external facts to be verified where the research
happens, not where it is reported. The reason is failure-mode specific: a false
claim relayed at report time has already shaped the reasoning that cites it, and
re-checking a finished report is both late and expensive. At research time the
subagent still has its sources open.

Rules a research subagent follows:

- **Facts vs interpretation.** Acquisitions, shutdowns, funding, licence
  changes, product retirements, and version/date claims are facts. "Threat is
  low", "worth borrowing" are interpretation. Report them in separate sections.
- **Evidence bar for facts.** A primary source (company announcement, the
  project's own repo/registry, or a command whose output is quoted) or two
  independent major outlets. A personal blog, SEO roundup, vendor marketing
  page, or aggregator alone is never sufficient — label it unverified or drop it.
- **Refute first.** [`verify-output`](plugins/local-skills/skills/verify-output/SKILL.md)
  searches for disconfirming evidence before accepting a claim. Run it on the
  fact list, not on the prose.
- **Verify hardest what you want to be true.** A claim that supports the
  conclusion already forming gets *more* scrutiny, not less. This is the failure
  that motivated the rule.
- **Subagent output is a draft, not a source.** Never quote an unchecked fact
  claim onward; check the cited link's nature before repeating its content.

## Agent operational tripwires, not security controls

Some local sessions intentionally run with broad filesystem permissions. These tripwires are not a security boundary. They catch common mistakes. Sandboxing, review, and secret management still do the security work.

| Guard | Surface | Catches |
| --- | --- | --- |
| [`pretool-guard`](configs/hooks/pretool-guard.sh) | `PreToolUse` hook for Bash in Claude (settings) and Codex (`~/.codex/hooks.json`, registered by `scripts/codex.sh`). Fails closed when it cannot inspect a command. | Force pushes, `git reset --hard`, recursive deletes of `/` or the home directory, `.env` reads, and downloads piped into a shell. |
| [`skill-md-edit-warn`](configs/hooks/skill-md-edit-warn.sh) | Claude `PostToolUse` warning. | `SKILL.md` edits made after the session already loaded skill instructions. |
| `permissions.deny` | [`configs/claude-settings.json`](configs/claude-settings.json) | Known secret paths and risky hosted-tool surfaces in Claude Code. |

## Safety and local previews

The [Brewfile](Brewfile) installs the official `t3-code` and `t3-code-cli` casks. It preserves a standalone app in `/Applications/T3 Code (Beta).app` and a working CLI at `~/.local/bin/t3` independently.

Install and setup updates run `python3 scripts/t3_security.py` for T3 Code.
It sets `requireConnectDeviceApproval` and `enablePreviewTunnel` to true in
`userdata/settings.json` and `T3CODE_LAN=false` in `service.env` under
`T3CODE_HOME` (default `~/.t3`), even before T3 is installed. Account state,
device approvals and T3 Connect enrollment stay local. A custom `T3CODE_HOST`
in the service file stops setup for review. Preview with
`DRY_RUN=true python3 scripts/t3_security.py`. Restart any running T3 service
after active turns finish for LAN changes to take effect. Run
`python3 scripts/t3_security.py --check-lan` after restart. It checks the actual
server PID and port for loopback-only listeners. A missing listener leaves
the result unverified. The same check runs in `scripts/doctor.sh` when T3
has a runtime file.

In T3, open ordinary source files in the file viewer. Use native HTML rendering for standalone reports. Browser VS Code uses a separate code-server process.

For running apps, start or reuse the development server on the machine running T3. Verify the actual port and path. Call `preview_status` then `preview_open` with `target: {"kind":"environment-port","port":5173,"path":"/"}` using that port and path. Keep Vite running for hot updates. This requires a connected T3 client with preview support. A standalone terminal only returns a local address.

| Need | Default path | Exposure |
| --- | --- | --- |
| Open a browser IDE for a worktree. | [`worktree-open`](plugins/local-skills/skills/worktree-open/SKILL.md) | Run `worktree_open.py --t3 <checkout>` for a T3 environment port backed by the local [code-server] LaunchAgent. Use the task checkout from scratch sessions. The external editor button uses a separate launcher. |
| Serve a static build over HTTP. | [`local-preview-server`](plugins/local-skills/skills/local-preview-server/SKILL.md) | The default bind address is `127.0.0.1`. |
| Gate optional LaunchAgents. | [`scripts/services.sh`](scripts/services.sh) | It skips loading LaunchAgents when dependencies are missing so partial installs stay usable. |

```bash
plugins/local-skills/skills/local-preview-server/scripts/local-preview-server.sh start --path ./dist --port 8377
plugins/local-skills/skills/local-preview-server/scripts/local-preview-server.sh status --port 8377
plugins/local-skills/skills/local-preview-server/scripts/local-preview-server.sh stop --port 8377
```

## Homebrew tap

The [formula](Formula/dotfiles.rb) lives in this repository. Register it as
`voidmatcha/setup` with the explicit URL in the [installation guide](README.md).
If Homebrew requests trust, review the formula, then run
`brew trust --formula voidmatcha/setup/dotfiles` and retry the install.

To migrate an old `voidmatcha/tap` installation, replace only the launcher.
Your linked checkout stays in place.

```sh
brew tap voidmatcha/setup https://github.com/voidmatcha/dotfiles
brew uninstall voidmatcha/tap/dotfiles
brew untap voidmatcha/tap
brew install dotfiles
dotfiles-setup --help
```

For an existing setup, run `./update.sh --check` in `~/dotfiles` before applying
updates. A new install checks out the pinned commit on a local `main` branch
that tracks `origin/main`. The launcher refuses a modified or mismatched checkout.

To release a launcher, commit [the script](scripts/dotfiles-setup) first. Pin
that commit in the formula URL, update the version and SHA-256, then run
`brew test voidmatcha/setup/dotfiles` after installation. Routine dotfiles
updates need no new launcher release.

## Verification

Run the full verifier before claiming installer behavior:

```bash
bash scripts/verify.sh --full
```

To refresh only the bundled Claude plugin and the current Codex home's skill links,
preview the local changes, then apply them. This skips Git pulls and system upgrades.
Start a fresh session to load new skills.

```bash
bash scripts/update.sh --local-skills-only --check
bash scripts/update.sh --local-skills-only
```

Useful focused checks:

```bash
bats tests/
bash scripts/verify.sh --quick
bash scripts/secret-scan.sh --required
bash scripts/doctor.sh
python3 scripts/source_provenance_audit.py --strict --format json
```

When local skill content changes, keep the marketplace, Claude plugin, and
Codex plugin manifest versions aligned before reinstalling. Installation is not
complete until the published `plugins/local-skills/skills/` tree matches the
Claude plugin cache and every corresponding `~/.codex/skills/<name>` directory.
Quarantined assets must remain outside the published `skills/` root.

Pre-push protection is managed by [lefthook]. `install.sh` runs `lefthook install` when available, and `lefthook.yml` runs both `scripts/verify.sh` and required [gitleaks] scans of the worktree plus all commits reachable from local refs (`--all`), including non-checked-out branches and tags. Install missing hook tooling with `./scripts/brew.sh`.

Tests cover shell and Python syntax, ShellCheck, Python unit tests, JSON/TOML/plist parsing, skill/plugin manifests, hook behavior, [Codex] TOML validation, `Brewfile` parsing, outgoing-history secret scans, doctor/status checks, and local skill helpers. `--full` fails closed when ShellCheck or [Bats] is unavailable; use `--quick` only when the complete lint/Bats gate is intentionally out of scope.

## Layout

```text
dotfiles/
├── install.sh
├── Brewfile
├── README.md
├── scripts/
├── configs/
├── plugins/local-skills/
├── tests/
└── company/
```

## Company overlay

For environments with internal package registries, private plugin marketplaces, or scoped MCP configuration, `install.sh` invokes `company/install.sh` when the `company/` submodule exists. Keep company repos under `~/work/` so project-scoped MCP work-scope guidance applies.

```bash
git clone --recurse-submodules https://github.com/voidmatcha/dotfiles.git ~/dotfiles
```

If you cloned first, initialize the overlay later:

```bash
git -C ~/dotfiles submodule update --init
```

See [`company/README.md`](company/README.md) for overlay maintenance.

[agent-browser]: https://github.com/vercel-labs/agent-browser
[Bats]: https://github.com/bats-core/bats-core
[Claude Code]: https://docs.anthropic.com/en/docs/claude-code/overview
[code-server]: https://coder.com/docs/code-server/latest
[Codex]: https://github.com/openai/codex
[context7]: https://github.com/upstash/context7
[Corepack]: https://nodejs.org/api/corepack.html
[defuddle]: https://github.com/kepano/defuddle
[direnv]: https://direnv.net/
[Docker CLI]: https://docs.docker.com/reference/cli/docker/
[colima]: https://github.com/abiosoft/colima
[Exa]: https://exa.ai/
[gettext]: https://www.gnu.org/software/gettext/
[gitleaks]: https://github.com/gitleaks/gitleaks
[Homebrew]: https://brew.sh/
[Jina Reader]: https://jina.ai/reader/
[lefthook]: https://lefthook.dev/
[Maven]: https://maven.apache.org/
[nvm]: https://github.com/nvm-sh/nvm
[Node.js]: https://nodejs.org/
[OpenAI Docs MCP]: https://developers.openai.com/mcp
[OpenJDK]: https://openjdk.org/
[OpenSSH]: https://www.openssh.com/
[pyenv]: https://github.com/pyenv/pyenv
[Python]: https://www.python.org/
[rdt-cli]: https://github.com/jackwener/rdt-cli
[RTK]: https://www.rtk-ai.app/
[SDKMAN!]: https://sdkman.io/
[Claude Code LSP]: https://code.claude.com/docs/en/plugins/code-intelligence
[Tokscale]: https://tokscale.ai/u/voidmatcha
[twitter-cli]: https://github.com/jackwener/twitter-cli
[uv]: https://docs.astral.sh/uv/
[Zsh]: https://www.zsh.org/
