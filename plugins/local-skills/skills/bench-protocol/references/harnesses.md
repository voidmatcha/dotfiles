# Harnesses

Pick the smallest harness that measures what the decision needs. Check the
linked documentation for current flags; these tools change quickly.

## Plain scorer script (mode A default)

A script in the tool's repository reads the corpus, runs the tool, compares
against the labels, and exits non-zero when a threshold fails.

- No model calls, no cost, reproducible anywhere the repo builds.
- Output a machine-readable summary (JSON) plus a short table for humans.
- Keep the scorer versioned next to the corpus; a scorer change is a change
  to the benchmark and gets its own log entry.

## skill-creator eval mode (iterate on one skill)

Anthropic's skill-creator skill (`anthropics/skills`, also in the
`claude-plugins-official` marketplace) runs each prompt with and without the
skill, grades assertions, aggregates pass rate, time, and tokens as mean and
standard deviation with the delta, and opens a review viewer.

- Good for improving a skill inside one conversation.
- Pass rate only: no precision/recall, no exit code for CI.

## `claude plugin eval` (CI gate for agent behaviour)

Built into Claude Code (documentation: https://code.claude.com/docs/en/plugin-evals).

- Cases are `evals/<case>/prompt.md` (or `case.yaml`) with `graders/*.md`.
- Graders: `regex`, `tool_used`, `tool_order`, `file_exists`, `llm`, `baseline`.
- Each case runs several times (default 3) and is compared with a run without
  the plugin. `--threshold` gates each case's with-plugin mean score; the
  reported with-minus-without delta does not affect the exit code. Use this as
  a behavioural regression gate, not as proof that the plugin adds value.
- For a plugin-effect claim, write JSON with `--json`, retain every run, and
  apply the preregistered lift/CI rule in a separate scorer. The built-in
  threshold alone can pass when both arms score equally.
- Pass `--no-publish` by default. A direct shell run under a supported
  claude.ai account can otherwise publish the HTML report as a private
  artifact containing prompts and grader evidence. Publishing is a separate,
  explicitly authorized step after reviewing the report's contents.
- `claude plugin eval init` interviews you to draft a suite.
- Its case format is not interchangeable with skill-creator's `evals.json`.
- Use it for "does the agent call the skill, in the right order, and stop when
  it should", not for a deterministic tool's accuracy.

## Inspect (many agents or models, sandboxed)

UK AI Security Institute's `inspect_ai` (https://inspect.aisi.org.uk/):
a Task is a dataset of Samples, a solver, and a scorer; custom scorers and
metrics are ordinary Python, sandboxes are Docker or Kubernetes, and
`inspect view` shows each transcript with its score. `inspect_swe` runs Claude
Code or Codex as the solver.

- Worth it when comparing several hosts or models, when a sandbox is required,
  or when custom metrics need raw repeated scores. Treat epochs as repeated
  measurements and keep the case/sample as the independent unit.
- A custom solver can shell out to a subscription CLI (`claude -p`,
  `codex exec`) instead of an API model, but then Inspect contributes logs,
  retries, and scoring, not its providers or sandboxes. In that setup keep the
  authoritative run in the repo's own runner and use Inspect for exploration.

## Others (checked less closely)

promptfoo (assertion suites with CI integration and an agent SDK provider),
DeepEval (pytest-style LLM metrics), and mutation-testing tools such as
Stryker (the model for seeded-defect scoring: killed versus surviving mutants).
Verify their current documentation before relying on them.
