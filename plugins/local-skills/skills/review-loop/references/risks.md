# Before changing behavior

Assume a user reported a regression tomorrow. Which existing workflow would reproduce it? Establish why the old behavior exists from tests, history or documentation. Label intent unknown when only inferred. Compare leaving it alone with a narrower fix.

Select cases the caller can actually reach. Vary one condition at a time and state the expected result for each side.

- Boundaries and defaults — compare absent, empty and single values, first and last positions, or either side of a limit. Include zero or false when they have distinct meanings.
- Recovery — retry after partial failure or repeat a completed action. Check for duplicate effects, lost state and leaked resources.
- Concurrency — pause one operation, replace or cancel its target, then release it. Check which instance owns the final state. Use explicit synchronization when ordering matters. A same-thread callback can miss lock contention.
- Changed defaults or data shape — compare persisted and newly written input. Include round trips and mixed client versions.
- Shared UI — check the primary route and another consumer. Check keyboard focus, localization or remounting when affected.
- Async work — compare normal delivery with late or out-of-order responses after navigation. Check duplicate effects and cancellation.
- Performance — compare realistic and small inputs. Check result equivalence before comparing cost.

For each material concern give the triggering condition, observable harm, evidence for and against it, and the cheapest test that could rule it out. Rank by impact and plausible exposure. Keep hypothetical risks separate from reproduced defects.
