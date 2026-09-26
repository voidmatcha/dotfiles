---
name: project-gist
description: "Keep a project's working documents (plans, research notes, handoff notes, decision logs, review write-ups) in one secret gist per repository instead of new Markdown files in the checkout. The gist lives on the origin remote's host, so work repositories stay on the work GitHub Enterprise and personal ones on github.com. Use when writing or updating such a document for the current repository, or when the user asks to save, share, or look up project notes — including '문서 gist에 올려줘', '계획 정리해서 저장해줘', '프로젝트 메모 남겨줘'. Do not use for files the repository itself needs (README, docs/ the project ships, code comments) or for secrets."
---

# Project gist

Working documents about a repository go into that repository's gist, not into
the checkout. One secret gist per repository; files are added or updated in
place.

```bash
SKILL_DIR="/absolute/path/to/project-gist"
python3 "$SKILL_DIR/scripts/project_gist.py" status
python3 "$SKILL_DIR/scripts/project_gist.py" put plan.md [notes.md ...]
python3 "$SKILL_DIR/scripts/project_gist.py" put draft.md --as 2026-09-26-plan.md
python3 "$SKILL_DIR/scripts/project_gist.py" list
python3 "$SKILL_DIR/scripts/project_gist.py" get plan.md
```

Set `SKILL_DIR` to the absolute directory containing this `SKILL.md` (use the
path supplied by the skill loader). Run from inside the repository, or pass
`--path <dir>` before the subcommand.

## Workflow

1. Run `status`. It prints the repository key (`host:owner/repo`), the host
   taken from the `origin` remote, whether gh is logged in there, and the
   mapped gist if one exists.
2. Write the document to a scratch file outside the repository, never as a
   new file inside the checkout.
3. Run `put <file>`. An existing gist is updated: a file with the same name is
   replaced, a new name is added.
4. With no gist yet, `put` stops. Tell the user the host and that a secret gist
   will be created, and only after they agree rerun with `--create`. Later
   updates need no further confirmation.
5. Report the gist URL from the output.

## Rules

- The host comes from `origin`. When gh is not logged in to that host the
  helper stops; do not retry with `--host` pointing at another account. Give
  the user the `gh auth login --hostname <host>` command instead.
- `--host` exists only for an origin that uses an SSH alias instead of the
  real hostname, and only with the user's say-so.
- Gists are secret, never public. Secret still means anyone with the link (and
  access to that host) can read it, so never put credentials, tokens, customer
  data, or `.env` content in a file.
- File names are flat. Prefer dated names (`2026-09-26-migration-plan.md`) for
  documents that should not overwrite each other, and a stable name for a
  living document (`status.md`).
- `get` prints one file; use it to read a previous note before updating it
  instead of keeping a copy in the checkout.
- The mapping lives in `~/.local/share/project-gist/gists.json` (override with
  `PROJECT_GIST_HOME`). It is keyed by host and owner/repo, so every clone and
  worktree of a repository shares one gist.
