# Does the test detect the defect?

Identify the smallest assertion that distinguishes the intended outcome from a plausible broken one. Check that it executes and observes the promised boundary. A disappearing spinner can coexist with a still-running job. For persistence, read from an independent loaded view.

## Trace a passing test

- Follow the fixture through the real caller to the assertion. Check discovery, skips, early returns, missing awaits, empty collections and retries. Verify that mocks leave the decision under test in real code.
- Compare old and new assertions, fixtures and snapshots. Check whether relaxing an expectation or changing the input removed the original failure. A call count alone cannot establish a saved value or visible result.
- Isolate independent conditions. If a reply must match both item and version, test a wrong item with the same version, a wrong version with the same item, and a valid match. Mismatching both can hide a missing guard.

Choose a distinguishing input before calling a test weak. For example, if a batch test only fails on the final item, a loop that abandons later work on the first error could pass. Check the promised error policy and try a failure followed by a valid item. If only the excerpt is available, limit the claim to that example.

## Check sensitivity

Where permitted, run the same candidate test against an isolated baseline and the corrected version with matching inputs and dependencies. Keep the new test on both sides. Never revert a user's working tree. If a baseline is unavailable, distinguish static reasoning from an executed simulation.

- Fails for the predicted assertion before and passes after, healthy neighbor passes: evidence for that path.
- Both pass: check reproduction, skips, retries, stale builds and selector reachability. A false green requires independently observed incorrect behavior while the assertion passes.
- Both fail or only the new version fails: inspect the first relevant failure and compare controls. Broken setup, compilation or missing fixtures give no behavioral verdict.
- Mixed repeats: retain first-attempt outcomes and mark flaky. A passing retry cannot erase them.

For a targeted mutation, predict which assertion should fail. When temporary edits and execution are authorized, use a disposable copy of the reviewed revision and change only one production decision, such as removing a guard or shifting a boundary. Prefer restoring just the changed branch from the PR merge base. Keep other fixes and the test unchanged. Run the original and mutated versions with the same inputs and a healthy control. Never mutate the user's checkout.

If the test fails, confirm it failed at the predicted assertion. A broken build or unrelated failure gives no evidence of sensitivity. If the test survives, run the fresh counterexample on the reviewed and mutated copies. Independently verify that the changed path ran and produced the wrong result. Equivalent behavior, a missed path or an environment failure cannot prove a false green. If execution is unavailable, describe the suspected gap and the smallest check that would settle it. Label it unverified.

Report the specific case and assertion, including unrelated snapshot or setup failures. Keep the original review intact. Use bench-protocol for aggregate detection claims.
