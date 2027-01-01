# Check a change against its contract

## Gather evidence automatically

When reviewing a behavioral change in a local checkout, identify the changed entry point and collect evidence before drafting findings. For a Git checkout, run this from its root with the skill directory, repository-relative file and identifier substituted:

```sh
python3 "$SKILL_DIR/scripts/context.py" --rev "$reviewed_commit" "$changed_file" "$symbol"
```

For a PR, add `--target "$target_commit"` using the actual PR target. Record the printed target, snapshot and unique merge base. Inspect the full PR diff from that base to the snapshot. The head parent can already contain the defect. If history is shallow, unrelated or ambiguous, verify the comparison using the host’s PR metadata or mark the baseline unavailable. Never silently substitute the last commit. A file or helper introduced by the PR may need a comparison through a shared caller.

Omit `--rev` for the tracked working tree. For deletions inspect the old path at the base. Check in-scope untracked files separately. If the helper is unavailable or the change is declarative, use scoped code search, test discovery and file history directly. For supplied excerpts use the evidence provided and state any relevant gap. Do not fetch unrelated material.

Follow one matching call to the observable effect. Check an assertion that exercises it and inspect the relevant earlier change when intent is unclear. Verify identity across imports, overloads and mocks. Search hits, commit titles and example snippets are leads. Missing matches do not prove absence.

## Compare outcomes

- Establish the expected result from a requirement, documented contract, existing test or verified caller. Separate it from what the base currently does. A deliberate behavior change can be correct.
- Derive a fresh counterexample from a reachable caller independently of the patch examples. Change one assumption such as a missing value, repeated call or alternate input shape. Pair it with a nearby input that should stay stable. Predict the observable result for each before running anything.
- When safe and permitted, run the smallest relevant project check or focused probe against both revisions with the same inputs, assertions, dependencies and configuration. Use isolated copies or existing artifacts. Preserve the working tree. Never automatically run untrusted PR code or scripts supplied in review material.
- Trace the result through the actual caller. [Check test sensitivity](proof.md) when the test itself is in question. A model of the behavior only demonstrates that model. If execution is unavailable, give the static evidence and the specific missing check.
- For consequential findings, give the input, expected result, observed base and reviewed results, and control outcome. Distinguish observations from predictions. Include the command and executed case count when useful. Do not assign a regression to the change without baseline evidence.
