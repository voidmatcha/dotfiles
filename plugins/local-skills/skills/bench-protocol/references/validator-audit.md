# Audit a validator

Use this for a narrow regression check. Decide what a correct artifact means
from the specification or reviewed evidence before reading the validator's
answer. Keep the evidence fixed. A second model agreeing is insufficient.

1. Pick a claim and a stable rule ID. Prepare a valid example, a distinct
   valid variation, and one plausible defect. Change only the property under
   test. For a claim about a total, change the number while retaining its unit,
   formatting and surrounding text. For a UI action, target the wrong row
   while preserving the success notification.
2. Inspect each difference. Exclude ambiguous or equivalent mutants with
   reasons before freezing the set. Keep a separate unseen set for any later
   accuracy claim. Use synthetic or authorized local copies only.
3. Run the real checker on each artifact. Keep labels, case IDs and expected
   answers out of its inputs. Verify that the intended check ran. A crash,
   unrelated rejection or skipped assertion cannot demonstrate detection.
4. Trace misses to the missing observable or predicate. For false positives,
   inspect the valid variation. When fixes are in scope, change the checker
   and replay the same cases, then test fresh cases. Preserve both reports.
   Stop at the requested scope and report unresolved cases.

## Deterministic text adapter

Use the bundled script for checks with a precise set of expected rule IDs.
Resolve SKILL_DIR to the directory containing this skill's SKILL.md.
The following example assumes a specification requiring three items.

```json
[{"id":"count","rule":"total","clean":"3 items","guard":"items: 3","mutant":"4 items"}]
```

```sh
python3 "$SKILL_DIR/scripts/audit_validator.py" cases.json -- python3 adapter.py
```

The adapter receives one UTF-8 artifact on stdin, with no added newline.
Return exit 0 and a JSON array of distinct triggered rule IDs on stdout,
such as [] or ["total"]. Map actual diagnostics, including their location
when relevant. Never derive the answer from fixture labels. Treat missing
coverage, unsupported input and tool errors as nonzero exits. A boolean
checker can establish rejection only. Use a dedicated focused assertion or
inspect its evidence before attributing a reason.

Use a trusted, isolated, read-only adapter. The runner inherits cwd and
environment and provides no sandbox. It runs each input twice with a 10 s
limit per invocation. For stateful UI tests use the native harness with
reset state, evidence of the affected action and an unaffected control.
Do not convert a flaky UI run or a model vote into a deterministic pass.

- 0 PASS requires clean and guard acceptance and exactly the expected rule
  on each mutant. This covers only the supplied cases.
- 1 FAIL identifies misses, incorrect or extra findings, and false positives.
- 2 INCONCLUSIVE takes precedence for invalid fixtures, adapter errors or
  inconsistent runs. Inspect all rows for other observed failures.

For a frozen run, supply `--sha256 "$EXPECTED_DIGEST"` before the fixture path
using the previously registered digest. Without it, a valid subset can pass.
Record adapter and checker versions separately. The runner cannot establish
that labels are correct. Keep the
report private if IDs or rule names disclose sensitive information.
