# Closing a review

Keep a small ledger for repeat passes: ID, affected path, old evidence, current evidence, disposition, next action. Carry it in the response when useful. Never mark an item fixed solely because a thread closed.

Use separate dimensions: check outcome (pass, fail, flaky, blocked, untested) and origin (pre-existing, introduced, unknown). Baseline evidence is required to assign origin. A pre-existing failure can still block validation. An untested risk is not a finding by itself.

Before recommending approval, revisit the relevant design tradeoffs, boundary cases and regression controls. For each material coverage claim, identify the defect the assertion would catch and whether sensitivity was demonstrated or inferred. Record any mutation actually tried and its outcome. Keep the report proportional to the risk. A principle alone or an optional check left unrun is insufficient grounds to block.

Before closing, compare the final delta to the reviewed revision. For each required check, trace the changed inputs through callers, fixtures and shared configuration. Reuse a documented pass only if the check, its dependencies and environment are unchanged. Rerun affected checks and any whose coverage or prior result is uncertain. Honor required full runs. Label prior evidence, new results and unavailable checks separately. A missing execution log leaves the result unverified. Track local, CI and production separately. Report remaining unknowns and what would settle each. Preserve an explicit partial result when a required environment is missing.

For multi-part requests, match each requested outcome to the implementation
and its evidence. Check for missing behavior outside the diff. Separate
confirmed omissions from missing verification. State the scope, reviewer
independence and checks actually run, even when no defects were found.
