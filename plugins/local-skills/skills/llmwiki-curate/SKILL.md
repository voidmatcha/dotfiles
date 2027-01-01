---
name: llmwiki-curate
description: "Turn verified session mistakes into llmwiki lessons or raw sources into Library notes. Use for 실패한 시도 정리, 교훈 뽑기, 자료를 위키 노트로, raw 위키화, library 정리 or llmwiki 큐레이션. Skip read-only history searches, job refreshes and changes to the wiki software."
---

# Curate llmwiki

Search the vault for existing decisions and duplicates. Read its AGENTS.md before
writing. Keep the vault local and commit before and after bulk writes. For a
review request, list candidates and stop before any write.

Resolve the checkout once. Run subsequent commands there only if status succeeds.

```bash
DOTFILES_DIR="${DOTFILES_DIR:-$(
  for l in "$HOME/.zshrc" "$HOME/.agent/AGENTS.md" "$HOME/.claude/settings.json"; do
    t=$(readlink "$l" 2>/dev/null) || continue
    r=$(cd "$(dirname "$t")/.." 2>/dev/null && pwd) || continue
    [ -d "$r/scripts" ] && printf '%s' "$r" && break
  done
)}"
test -n "$DOTFILES_DIR" && test -f "$DOTFILES_DIR/scripts/llmwiki/__main__.py" &&
  cd "$DOTFILES_DIR" && python3 -m scripts.llmwiki status
```

## Learn from a failed attempt

1. Run `python3 -m scripts.llmwiki lessons list --limit 10`. Narrow by project
   or date when requested. Scores rank candidates but do not establish a mistake.
2. Read the evidence for each candidate. Identify our action, the observed
   consequence and what to do differently next time. A routine failing test or
   someone else's bug alone is insufficient. Leave ambiguous cases pending.
3. Use the exact unique reference from the list. Set `ref` and either `lesson`
   or `reason` from the evidence. Run only the applicable command per decision.
   Write a fresh, specific Korean lesson for `## 실패한 시도 (다시 하지 말 것)`.
   Never paste a session summary or edit the decision ledger directly.

   - Accept with `python3 -m scripts.llmwiki lessons accept "$ref" --text "$lesson"`.
   - Dismiss a confirmed false positive with `python3 -m scripts.llmwiki lessons dismiss "$ref" --reason "$reason"`.

## Curate a Library note

1. Inspect `python3 -m scripts.llmwiki library pending` and the requested raw
   files. Run `python3 -m scripts.llmwiki library ingest` only when importing
   the batch is in scope. Keep originals in `raw/`. Set `slug` from CLI output.
2. For changed material, compare the source and existing note before running
   `python3 -m scripts.llmwiki library resync "$slug"`. This returns the note
   to pending. Review the refreshed source before revising the summary.
3. Edit only human-owned sections outside GEN blocks. In Korean, summarize
   supported claims and exact figures under `## 요약`, explain relevance under
   `## 왜 담았나` and link verified related notes under `## 연결`. Leave uncertain
   material pending. Never hand-edit compiled project pages.
4. After checking the note against the original, run
   `python3 -m scripts.llmwiki library done "$slug"`.

For public URLs use agent-reach. For sensitive or authenticated material use
the assigned private agent-browser profile. Never submit private URLs or text
to hosted readers or search engines. For clearly public pasted text, verify a
distinctive quote on the source page before recording its URL with
`python3 -m scripts.llmwiki library set-origin "$slug" "$url"`. If unconfirmed,
leave origin empty and document how the material arrived.

Run `python3 -m scripts.llmwiki lint` after writes, inspect the affected diff and
report accepted, dismissed and pending items with any unresolved evidence gaps.
