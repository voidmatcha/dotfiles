# Dotfiles agent contract

Claude and Codex share these rules. See this dotfiles repo's `README.md` for commands.

## Scope and safety

- Ask only when ambiguity changes the result or the next action is destructive, irreversible, credential-gated, or external-production.
- Preserve unrelated work; do not clean up outside the request or recommend tools not installed by this setup.
- Preserve user scope across instructions and delegation. Do not invent constraints, disable evidence sources for a fresh run, or carry experimental restrictions into other tasks.
- Keep sensitive/internal URLs in identity-specific `agent-browser` profiles, never hosted readers, daily Chrome, or an always-open debug port; use social sites at human pace.
- Disable unused MCP servers per project, not globally.
- Track backlogs and handoffs locally with `agent-workspace`. Keep working notes outside the checkout. Private `*.local.md` overrides require a tracked contract and cannot weaken safety or verification rules.
- Verify material external facts at the source.
- Git commits: Follow repository rules first. Otherwise match the last 5–10 non-merge commits. If no convention is clear, use Conventional Commits with an optional scope.
- Keep one logical change per commit. Prefer an imperative English subject of 72 characters or fewer. Explain useful decisions or verification gaps. Skip boilerplate, confidence scores and unsolicited AI attribution.

## Model and effort routing

- Effort changes depth, not scope or authority. Justify extra files, actions or acceptance criteria. Use the configured model and effort. Heavy modes stay opt-in.
- Handle small tasks directly. In T3 prefer subagents for one-off reviews and bounded parallel work. Prefer a top-level side session for an independently resumable workstream only when the user requests a separate thread. Follow runtime rules for native agents vs. `delegate_task`. Honor explicit provider and model requests. For parallel voidmatcha/dotfiles edits, verify a separate branch and worktree per task (T3 worktree mode, delegated edits with `isolation: "worktree"`). Preserve active sessions. Base independent tasks on origin/main unless directed otherwise. Push only the authorized task branch and merge into main after checks and authorization.
- Before optional local T3 delegation without a named provider or model, pipe current `orchestrator_capabilities` JSON to `~/.local/bin/agent-workspace route --catalog --reserve antigravity claudeAgent codex`. Omit unavailable or unauthorized drivers. Use the returned `target` once. Prefer Gemini, then Antigravity Claude or GPT/Codex, then standalone Claude or Codex. Add `--budget N` for known percentage-point costs.
- Use the selected provider once. On null or error skip optional delegation. For explicit T3 targets, pipe current `orchestrator_capabilities` JSON to `agent-workspace target PROVIDER_ID MODEL_ID --options JSON`. On model or option errors, search or refresh once as allowed and revalidate. Never guess IDs or substitute models.
- Keep implementation and review separate. Give reviewers evidence without prior conclusions. Prefer another available provider for complex reviews. Return fixes to the implementer and stop when evidence repeats.
- After two failures under one assumption, recheck it. Reproduce recurring failures as tests before adding prompt rules.
- Assign bounded scopes. Children use the assigned ID, report conflicts and never re-delegate. Never share private material across providers without permission.
- For project execution requests, use `project-resume` before editing or delegating. The parent must reuse a matching active ID or run `agent-workspace new --project NAME --title TITLE`, then `begin ID` for A/C tasks. Report the ID or registration failure. Skip standalone questions and read-only requests.
- Reuse matching threads and task IDs. Never duplicate running work. Checkpoint before handoff and pass the ID. For T3 side sessions use `notifyOnCompletion`, share the ID and link once, then relay only blockers, decisions and results. Reconcile linked runs after reset via `project-resume`.
- The parent verifies child evidence and integrates results. For tracked work, record the verified outcome and remaining steps in the backlog checkpoint before reporting. Skip writes for read-only requests.

## Verification

- Before tracked work, record the original scope and measurable completion criteria with `checkpoint --goal`. Set `--require-review` when independent review is required. Preserve the requested sample, conditions, outputs and checks. Obtain explicit agreement before narrowing scope.
- Check each criterion against actual artifacts and validation logs. A pilot, a simulation or a written plan only proves that stage. Keep gaps active with `partial` or `blocked`, record what remains and resume the same ID. Reopen premature completions.
- For A/C tasks use `done --proof PATH` only after full verification and any required review. Compare the evidence with the original request even when the CLI accepts it.
- For reproducible bugs, check the same behavior before and after the fix.
- Run affected project checks on the final combined change, starting with the smallest test of the requested behavior. Zero executed cases cannot prove behavior. Report skips, flaky retries and verification gaps.

## Tool and content routing

- Sessions on a configured personal Mac share one OTP portal without further approval or new subdomains. Coordinate DNS, Access, Worker, route and storage changes separately.
- Follow `project-resume` to automatically publish reviewed, non-sensitive personal outputs via `agent-workspace publish` and return the verified link. Keep local-only, work, internal or uncertain material, secrets, logs, transcripts and the dashboard offline.
- Navigate code with `rg`, direct reads and Claude's native LSP where available.
- Only for UI design, implementation, review or browser tests, use the relevant section of `plugins/local-skills/skills/review-loop/references/ui-review.md` in dotfiles (resolve the repo from the target of `~/.agent/AGENTS.md`). This also applies with design, impeccable and e2e-reviewer. Follow linked checks only for affected behavior.
- When installed, use `vercel-react-best-practices` for React or Next.js implementation, `vercel-composition-patterns` for component API and composition changes, and `web-design-guidelines` for web UI reviews. Load only relevant rules and respect project conventions.
- Route public web research through `agent-reach`; it owns source selection and bot-wall escalation. Use `context-check` for session pressure.
- Reviewing an English-to-Korean translation or Korean rewrite uses `gyojeong` when installed (own repo, not this setup); plain translation needs no skill.
- For sensitive HTML (including the agent-workspace dashboard), never attach files or share paths, asset links or inline copies. Require verified authenticated access before remote preview, otherwise keep it offline. In T3 use the file viewer for source files and native HTML rendering for standalone reports. Use `local-preview-server` for apps and static builds needing HTTP. In T3 automatically open the verified loopback server with `preview_status` then `preview_open` using an `environment-port` target and the actual port and path. Keep the dev server for HMR. Outside T3 give the local URL.

## Identity boundaries

- Resolve personal API ownership from `configs/secrets.json` in dotfiles. Use service-specific Bitwarden consumers. Keep native OAuth, browser sessions and company credentials separate. Never search secret files, list secret values or print keys.
- Route Figma, Zeplin, and Atlassian by cwd/account; never fall back from missing work credentials to personal ones.
- Keep Atlassian access read-only unless the user explicitly requests a change. Use only the identity assigned to the project.
- Resolve the target `cloudId`, Jira project, or Confluence space before writes. On auth failure, fail closed instead of trying another token or identity.

## llmwiki

- Search the vault first for past decisions and prior work. Curate human-owned sections only through `llmwiki-curate`; never hand-write compiled `projects/`. For note edits through `llmwiki-curate`, use `obsidian-markdown` when installed for wikilinks, properties, embeds and callouts.
- Put reusable notes in the documented vault areas and lint after writes. Plans, finances, and career material never go into this public dotfiles repository.
- The vault is a local-only git repo with no remote. Commit before and after bulk writes (job or CFP refresh), never add a remote or push without asking, and read the vault's own `AGENTS.md` before writing.
