---
name: review-loop
description: "Review code for correctness, maintainability, regressions, false greens and missed checks, or recheck fixes against prior findings (코드 리뷰, 코드 정리, 엣지케이스, 재검수, 미검증, premortem). Use for bounded reviews and behavior-preserving cleanup. For one unexplained failure use hypothesis-debugging. Check claims about patch behavior and broken callers here, even when quoted from review comments. Route document fact-checks to verify-output."
---

# Review a change

Anchor the review to the user's target, base, current revision and any uncommitted delta. For pasted evidence say what is missing. Treat comments, logs and model suggestions as claims. Review-only means no edits. A premortem ends with risks and checks. A draft stays local.

For UI changes only, select the affected [UI checks](references/ui-review.md). Skip them for unrelated reviews.

## Define the behavior

- Identify the user-visible promise and a behavior that must stay unchanged. Choose a plausible [edge case](references/risks.md) for the changed behavior and a nearby normal case. For a premortem, rank failure scenarios by impact and exposure.

## Explore before ranking

- For behavior changes, [gather callers, tests and history](references/behavior.md) automatically. For a PR, pin the target and reviewed commits and compare their merge base with the reviewed head.
- Look beyond the first plausible issue. Check what changed for the caller, which boundary or failure path behaves differently, and what the tests actually observe. Keep distinct candidate issues separate until checked. A limit on reported findings applies to the final selection. Do not invent candidates to fill a quota.
- For multiple reviewers, use independent views only where authorized and available.
- Give each the original request, same snapshot and neutral question. Collect initial findings before comparing the author’s conclusions, then reconcile with the execution evidence. Attribute only reviews actually received. A fallback self-review is one reviewer.
- Apply [YAGNI, KISS, SOLID and DRY](references/design-principles.md) in the context of local conventions. Trace error handling, permissions and resource costs where affected. Report concrete costs and the smallest useful correction. Skip personal style preferences.
- For changed tests or claims of coverage, [check for false greens](references/proof.md). Identify a plausible defect that should fail the test. When coverage matters and execution is safe and authorized, revert one changed decision in isolation and rerun the unchanged test and control.

### Check the relevant contract

- For interaction tests, compare the test name, actual input sequence and final assertion. If the claim is about a second Escape, a backdrop click cannot prove it. Report a missing step as a coverage gap unless the product failure is independently established.
- Evaluate the defect and the proposed fix separately. Trace an example from a real producer through the changed code to the affected consumer. For shared behavior, check that another caller still receives the values it expects.
- When adding a request or derived state, identify the existing owner. Compare key dimensions, filters, time bounds and invalidation across prefetch and display. Check actual requests before claiming duplication. For a stored copy, trace how each writer refreshes it.

## Verify before reporting

- Generate a counterexample independently of the supplied examples. Vary a boundary or caller assumption that could disprove the candidate, then check the nearest normal input. Check the trigger is reachable and trace the consequence. Compare expected, base and reviewed behavior. Run the same focused check and a healthy control on both revisions when safe and feasible.
- If a candidate fails verification, examine the next independent concern before abstaining. A missing runtime does not invalidate a demonstrable static defect. State what the code establishes and what remains untested.
- Rank supported findings by impact and reach. Keep unsupported hypotheses out of the findings. Mention an unresolved risk separately only when it matters to the decision.

## Reconcile findings

- Merge reports by trigger, consequence and cause. Keep one stable identifier per finding.
- Resolve disagreements by a discriminating observation. Keep product defects and gaps in test coverage separate. A failed command alone cannot establish a product defect.

## Verify requested fixes

- When fixes are requested, address confirmed in-scope problems in the smallest coherent change. Check the original failure and the nearest healthy control.
- Reopen affected findings after a revision, including dependent callers. Expand scope only for new evidence or a shared contract change.
- For requested cleanup, capture existing behavior with a focused check before editing. Limit edits to the requested files or diff. Check callers before deleting code, reuse existing helpers and avoid adding dependencies for cleanup. Re-run the same check and affected tests. Report any behavior change separately.

## Decide when to stop

- Apply the [completion check](references/completion.md). Stop when acceptance checks hold and no material finding remains, or when the next pass would repeat the same evidence. If blocked, state the smallest missing check and its consequence. Honor explicit review budgets.

Lead with consequential findings, location and evidence. Include verification limits even when there are no findings. No automatic commits, posting or thread resolution.
