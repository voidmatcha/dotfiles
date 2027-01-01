# Pitfalls seen in real skill benchmarks

Each item happened in a real benchmark and cost a rerun or a wrong conclusion.

## Conclusions

- **Run-to-run variance read as a regression.** One run per case moves by more
  than a typical lift. Retain every run and choose repetitions from the pilot
  variance, decision, and budget. Reduce runs to a majority or pass@k metric
  only when that reducer matches the product decision; never replace the raw
  treatment/control observations before a paired case-cluster analysis.
- **Ceiling effect.** When the no-skill baseline already finds every seeded
  defect, a shorter or cheaper skill variant looks free. Keep cases the
  baseline misses, or the comparison cannot fail.
- **Underpowered corpus.** A lift of +0.05 needed roughly 190 cases at the
  observed variance. Compute the minimum detectable effect first.
- **Formalising rules is not free.** Embedding a formal model of the rules in
  the prompt lowered F1 (the top-severity rule was over-applied). Keep formal
  models as developer-side consistency checks unless a benchmark shows lift.

## Corpus

- **Contamination.** Fixing the skill against a holdout spends that holdout.
  Mark it contaminated and claim results only on a fresh one.
- **Mutation runs touching real files.** A swap mode that replaces the original
  file with a mutant, run next to another eval on the same checkout, made the
  other eval review mutants. Refuse to start while a swap backup exists, and
  hash files before and after each cell.
- **Real-case mining yields little.** Of 273 mined fix commits only 17 were the
  kind of fix under study. Budget for classification, and sample with a
  seeded, recorded procedure that never replaces a drawn case.

## Harness and hosts

- **Output shape.** Asking for JSON-only in the prompt failed on most runs for
  one host. Normalising fences helped; enforcing the CLI's JSON schema flag
  fixed it.
- **Scorer bugs.** A heading regex that matched only one level silently
  dropped findings. Test the scorer on hand-made outputs before trusting it.
- **Host truncation.** One host kept only the head and tail of long tool
  output, hiding the middle of a scanner report. Split large outputs into
  files and read them explicitly.
- **Sandbox differences.** A Unix socket that worked locally failed under a
  host's sandbox; a FIFO worked. Probe each host with a tiny run first.
- **Pinned CLI builds disappear.** A pinned build rotated away and the result
  could not be rerun. Record the runner path and a minimum version instead.
- **Lost reports.** Results written to a temporary directory vanished. Refuse
  to write results to volatile paths.
- **Failure censoring.** Subscription quotas and transport failures can end
  runs mid-way, but a treatment can also cause a turn-limit or wall-clock
  timeout. Retry only failures independently attributable to infrastructure.
  Keep every attempt, count agent deadline exhaustion in that arm's reliability
  metric, and report timeout/error rates separately.
- **Agent history pollution.** A different cwd per cell created hundreds of
  per-directory entries in the agent's project history even with session
  persistence off. Run cells from one stable scratch directory, and clean up
  after the benchmark.

## Judging

- Keep LLM judges blind to arm and host, version the adjudication rules, and
  keep superseded adjudications instead of overwriting them.
- Report label agreement; model-only labels are development evidence, not a
  public claim.
