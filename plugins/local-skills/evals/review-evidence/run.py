"""Build a blind input packet for a selected corpus and guide."""
import json
import random
import sys
from pathlib import Path

root = Path(__file__).parent
guide, corpus, seed = sys.argv[1:]
cases = json.loads((root / corpus).read_text())
ordered = random.Random(int(seed)).sample(cases, len(cases))
print(Path(guide).read_text() + '\n\n' + (root / 'prompt.md').read_text() + '\n' +
      json.dumps([[row[0], row[3]] for row in ordered], indent=1), end='')
