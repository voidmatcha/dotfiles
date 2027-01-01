---
name: bench-protocol
description: "Benchmark a deterministic tool or measure an Agent Skill's effect against a baseline. Audit a validator, grader, or release gate with seeded defects, clean controls and meaning-preserving variants. Use for missed defects, false positives, benchmark design, skill comparisons, and release thresholds (검증기 검증, 벤치 만들어줘, 스킬 효과 측정, 배포 게이트). For a single claim use verify-output. For a single failing test use hypothesis-debugging."
license: MIT
metadata:
  dotfiles.provenance.upstream: https://github.com/chrisryugj/kordoc
  dotfiles.provenance.mode: inspired-by
---

# Bench protocol

A benchmark is only worth its decision rule. Decide what result would change
what you ship before you run anything, freeze the inputs, and report every run
including the ones that fail.

Provenance: Mode: inspired-by; Upstream: https://github.com/chrisryugj/kordoc
(its unmodified-scorer comparison and `bench:gate` release gate); License: MIT
for this local skill text. The skill-effect protocol comes from this owner's own
skill benchmarks. No upstream code or text was copied.

## 1. Pick the mode

| What is measured | Mode | Default harness |
| --- | --- | --- |
| A deterministic tool's own output (same input, same output) | A: tool bench | A plain scorer script in the tool's repo |
| Whether an agent does better with a skill than without it | B: skill-effect eval | The repo's own runner, with arms and repetitions |
| Whether an agent triggers and follows a skill (tool order, stop conditions) | B, behavioural | `claude plugin eval` (CI gate) or skill-creator's eval mode (iteration) |
| Many agents or models side by side in a sandbox | B, comparative | Inspect (`inspect_ai`, `inspect_swe`) |

A deterministic tool needs no LLM judge and no eval framework. Reach for a
framework only when an agent is part of what is measured. Details and commands
for each harness are in [`references/harnesses.md`](references/harnesses.md).

When the checker itself is under review, follow the
[validator audit](references/validator-audit.md) before scoring. Test whether
it rejects a faulty artifact for the intended reason and accepts equivalent
valid artifacts. Use the bundled runner for deterministic text adapters only.
For a stochastic judge use repeated mode B runs against independent labels.

## 2. Use the smallest evidence that supports the claim

- **Contract check:** for a deterministic helper, start with input/output
  fixtures, exit codes, side effects, and fail-closed cases. This is a test, not
  an accuracy benchmark, and needs no effect size or LLM judge.
- **Behavioural regression:** when an agent must trigger, avoid triggering, use
  a tool, or stop at a boundary, begin with a few realistic positive and
  negative cases. Gate the invariant; do not claim the skill caused a quality
  lift from that gate alone.
- **Quality or effect claim:** use the full corpus, metrics, frozen protocol,
  and treatment/control design below only when publishing a performance number
  or deciding whether the skill improves outcomes.

Escalate evidence when the claim grows. Do not turn every small helper change
into a stochastic study.

## 3. Ground truth before code

- **Seeded defects (mode A, and mode B recall):** start from clean cases and
  inject one known defect per variant with deterministic mutation operators
  (drop a number, flip "must not" to "may", change one character of a URL,
  flag, or code span, swap a term). Validate each operator's preconditions and
  inspect representative outputs to prove it creates exactly the intended
  defect. The operator and location make labels cheaper and reproducible; they
  do not make unreviewed mutations ground truth.
- **Guards:** keep clean cases and meaning-preserving paraphrases that must
  pass. A tool that flags everything scores perfect recall; the guard set is
  what exposes it.
- **Real cases:** freeze a manifest of real inputs (commits, documents, specs)
  with content hashes. Real cases catch what mutation operators cannot imagine.
- **Public benchmarks:** when one exists, run its scorer unmodified and rescore
  a published competitor to prove the harness reproduces the public numbers.
- **Labels by models:** when humans cannot label every case, use blind labelers
  (they do not see the arm or host), an arbiter for disagreements, and report
  agreement (Krippendorff alpha). Say plainly that no human labeled it.

## 4. Metrics

- Mode A contract checks: fixture pass/fail, expected exit codes and side
  effects, plus determinism where the contract requires it.
- Mode A quality or performance claims: per check type TP/FP/FN, precision,
  recall, F1; false-positive rate on the guard set; undecidable rate; p50/p95
  latency; and a determinism check (hash the output of two runs).
- Mode B: retain every run-level result and report the task metric per arm,
  treatment-minus-control lift, timeout/error rate, tokens, and tool calls.
  Reduce repetitions per case only for a clearly named reliability metric; do
  not replace the raw results with a majority vote.
- For an effect claim, aggregate within each case, pair treatment and control
  by case, and bootstrap case clusters (stratified by preregistered case type)
  for a 95% CI. Repetitions are repeated measurements, not extra independent
  cases.
- Before collecting, estimate variance from a pilot or prior frozen run and
  compute the minimum detectable effect from the number of independent cases,
  alpha, and target power. If those inputs are unavailable, label power
  unknown instead of inventing a precise sample-size claim.

## 5. Pre-register and freeze

Before the first run used for a comparative, public, or release decision, write
a registration file. For a deterministic regression gate, the checked-in
fixtures and explicit thresholds are the registration.

- hypothesis, primary comparison, and the decision rule (for example "lift at
  least +0.03, CI lower bound above 0, no rise in guard hits"),
- the arms, hosts, model and CLI versions, repetitions, retry policy,
- SHA-256 of the corpus, the skill or tool build, and the protocol.

The outcome is exactly one of PASS, FAIL, or INCONCLUSIVE. A missing cell, an
unscored run, or a changed hash makes it INCONCLUSIVE, never a quiet PASS.
Never edit a frozen result; supersede it with a new version and keep the old
one.

## 6. Run hygiene (mode B)

Read [`references/pitfalls.md`](references/pitfalls.md) before the first run.
The short version:

- Arms: treatment and no-skill are the minimum for lift. Add a reduced or
  component-ablation arm only when the preregistered question needs it; an
  extra arm without a decision rule adds cost but no evidence.
- Contamination: a corpus used to change the skill is spent; mark it and hold
  out a fresh one for the claim.
- Isolate each call: no user config, no session persistence, strict MCP
  config, an explicit tool allowlist, and a stable scratch cwd outside the
  agent's project history.
- Enforce output shape with the CLI's JSON schema flag instead of hoping.
- Retry only failures independently attributable to service, quota, transport,
  or harness infrastructure, a bounded number of times. A case hitting its
  preregistered turn or wall-clock limit is an agent outcome: keep it, count it
  in the arm's reliability metric, and report the timeout rate.

## 7. Gate releases on it

- Wire deterministic tool metrics and fixed behavioural invariants into
  `bench:gate` (or the language's equivalent), for example `prepublishOnly` or
  the CI job that tags a release. Run expensive stochastic lift studies on a
  scheduled or explicit release-candidate path unless their cost and variance
  are acceptable on every change.
- Commit the corpus, or fail the gate when it is missing. A gate that skips on
  a missing corpus passes on every machine that lacks it.
- Thresholds are floors and ceilings (recall at least X, false-positive rate at
  most Y), checked per check type, not only in aggregate.
- Do not mistake a treatment score gate for an effect gate. If the harness exit
  code ignores treatment-minus-control lift, post-process its machine-readable
  output with the preregistered lift and CI rule.
- When the scorer or a rule changes, log the old score, the new scorer's score
  on the same output, and the score after the fix, so a scorer change is never
  mistaken for an improvement.

## 8. Report

Report the registration, the frozen hashes, the outcome, the numbers with
their intervals, and every failed or inconclusive run. Link where to rerun it
(one command). Record the task checkpoint in `agent-workspace` and keep
private working notes outside the checkout. Check any claim before publishing it with `verify-output`.
