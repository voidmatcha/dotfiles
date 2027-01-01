"""Score saved decisions without sending an answer key to the reviewer."""
import json
import sys
from pathlib import Path

cases = json.loads(Path(__file__).with_name(sys.argv[2] if len(sys.argv) > 2 else 'cases.json').read_text())
expected = {key: (group, label) for key, group, label, _, _ in cases}
if len(cases) != len(expected) or not expected:
    raise ValueError("Empty corpus or repeated case ID")
labels = {'accept', 'change', 'gap'}
rows = json.loads(Path(sys.argv[1]).read_text())
answers = {}
for key, decision, reason in rows:
    if key in answers or decision not in labels or not isinstance(reason, str) or not reason.strip():
        raise ValueError(f"Invalid answer for {key}")
    answers[key] = decision
if answers.keys() != expected.keys():
    raise ValueError("Missing or extra case IDs")
errors = {key: [label, answers[key]] for key, (_, label) in expected.items() if answers[key] != label}
print(json.dumps({
    'correct': len(answers) - len(errors),
    'total': len(answers),
    'errors': errors,
    'false_alarms': [key for key, (label, _) in errors.items() if label == 'accept'],
    'missed_defects': [key for key, (label, _) in errors.items() if label == 'change'],
}))
sys.exit(int(bool(errors)))
