# Review decision regression

Give an isolated reviewer the current review-loop guide, prompt.md and only
columns 1 and 4 (ID and scenario) of cases.json. Shuffle in the same order
for both arms. Never expose the group, answer, or rationale during a run.
Use the previous and candidate guide with identical prompts and fresh sessions.
Save the returned array outside the checkout.

From this directory run `python3 score.py /path/to/answers.json`.
Each case row contains ID, group, expected decision, scenario and rationale.
Reject missing or repeated IDs. The regression target is every decision correct,
including clean controls. Inspect the reasons separately against column 5.
A correct label alone cannot establish a sound diagnosis.

These are synthetic review judgments. The export, grouped metrics and filtered
list examples adapt prior diagnostic exercises. Do not pool these decisions
with earlier free-response diagnosis scores or infer general effectiveness.

## Reproduce the two batches

Use a guide file from each revision. Keep evaluator sessions independent.
The second batch uses code and traces to test cases where similar patches
need different verdicts. Score the batches separately. For each revision
repeat with seeds 155 and 156 for cases.json and 157 and 158 for code.json.

```sh
python3 run.py /path/to/SKILL.md code.json 157 > /tmp/review-input.txt
# Send only the packet to a fresh evaluator, save its JSON array outside Git.
python3 score.py /path/to/answers.json code.json
```
