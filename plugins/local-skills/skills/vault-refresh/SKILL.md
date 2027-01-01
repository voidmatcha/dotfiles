---
name: vault-refresh
description: "Refresh the llmwiki tracking list or a named area in that list (llmwiki 전체 갱신, 위키 정기 목록 비자 정책 갱신). Use a short follow-up like 업데이트해줘 only when the conversation already identifies the vault refresh. Without a clear target, clarify before running anything. Route public opening searches and posting checks to job-watch. Exclude personal application and interview updates. Route raw notes and lessons to llmwiki-curate. Skip software updates, vault code changes, translation, history lookups and one-off research."
---

# vault-refresh

One request refreshes every area the vault tracks. **What is tracked lives in the
vault, not here.** This repository is public, and the list of watched companies,
programs and countries reveals the user's plans, so this skill stays generic.

## 0. Before anything

1. Read the vault's `AGENTS.md`. Its rules win over this skill.
2. Read the refresh manifest. The vault's `AGENTS.md` names its path. It holds:
   - the user's **top goal**, which decides every ranking below;
   - one row per area: `id`, cadence in days, last checked date, method, previous note;
   - areas that are switched off.
3. Pick the areas to run:
   - the user named areas -> only those;
   - the user asked for everything, in any language -> every enabled area;
   - otherwise -> enabled areas whose `last checked + cadence <= today`, plus the
     areas the manifest marks as running every time.
   Tell the user in one line which areas will run and which are skipped and why.
4. Commit the vault before writing (vault rule: commit before and after bulk writes).

## 1. Run the areas

| Area type | How |
| --- | --- |
| Tracked job postings, ATS sweeps | Follow the `job-watch` skill exactly: dry run, run, translate changed snapshots, read diffs. Never change `fit` or any status other than `closed`. Sweeps present candidates only. |
| Web areas (CFPs, programs, residencies, events, policy pages, monthly hiring threads) | One research subagent per area, in parallel. Keep the total under 10. |
| Pipeline (the user's own applications) | Read it yourself from the vault. No web access. |

Brief for each web subagent. It knows only what you put here:

- read the vault `AGENTS.md` and the area's previous note;
- re-check **every item in the previous note** at its official source, then look for
  new items the area's method describes;
- write **one new file**, `raw/<today>-<area-id>.md`, and edit nothing else, no commit;
- each fact gets URL, UTC time checked and a verbatim quote under 15 words;
- deadlines carry a time zone only when the source gives one, otherwise
  "time not stated"; prices are never estimated;
- anything not opened at the official page is marked unverified; aggregators are
  leads, not proof;
- Chrome: own tab only, never touch other tabs, close it after; do not work around
  a denied `curl` or a bot wall; never sign up, log in, apply or submit;
- final reply: **only what changed** since the previous note (new, changed, closed,
  still unverified), with URLs.

## 2. Verify before writing notes

Subagent output is a draft. For every change that would move a ranking or a date
(deadline, price, eligibility, visa line, closure), open the cited source yourself
and compare the quote. Fix or drop what does not match, and say so in the note.

Then write a dated `library/` note per area that changed, in the vault's note format,
and update `last checked` in the manifest for each area that ran.

## 3. Synthesis

Write `library/<today>-update.md` (with its `raw/` source) ranked by the manifest's
top goal. Sections, in this order:

1. **This week**: at most five actions, each tied to the top goal. Applications and
   follow-ups come before research.
2. **Due soon**: deadlines in the next 14 days with time zone as the source gives it.
3. **Pipeline**: follow-ups whose date has passed, unanswered referral requests,
   applications without a recorded next step. If nothing has been submitted, say so
   plainly.
4. **Decisions for the user**: closures awaiting approval, candidates to register,
   conflicts between plans.
5. **What changed**: per area, one line each, linking the area note.
6. **Unverified**: what could not be opened and why.

Render the note to HTML, serve it with `local-preview-server`, and open the requested preview in T3 or return the local URL. Lint the vault, commit, and report in the user's language.

## Never

- Apply, submit, send, post, sign up or log in on the user's behalf.
- Record a submission or reply that the user has not confirmed.
- Change `fit`, gap analyses, or job status other than `closed`.
- Edit previous dated notes; write new ones.
- Put tracked company, program or country names into this repository.
