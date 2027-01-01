"""Probe a deterministic text validator with reviewed, paired fixtures."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate fixture key")
    return obj


def load_cases(raw):
    cases = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
    if not isinstance(cases, list) or not cases:
        raise ValueError("expected a nonempty case array")
    ids, labels = set(), {}
    for i, case in enumerate(cases):
        if (not isinstance(case, dict)
                or set(case) != {"id", "rule", "clean", "guard", "mutant"}
                or any(not isinstance(v, str) or not v.strip() for v in case.values())):
            raise ValueError(f"invalid fields in case {i}")
        if case["id"] in ids or case["clean"] == case["guard"]:
            raise ValueError(f"duplicate id or unchanged guard in case {i}")
        ids.add(case["id"])
        for kind in ("clean", "guard", "mutant"):
            label = case["rule"] if kind == "mutant" else None
            if labels.setdefault(case[kind], label) != label:
                raise ValueError(f"conflicting labels in case {i}")
    return cases


def probe(command, artifact):
    try:
        run = subprocess.run(command, input=artifact.encode("utf-8"),
                             capture_output=True, timeout=10, check=False)
        if run.returncode:
            return {"error": f"exit {run.returncode}"}
        findings = json.loads(run.stdout.decode("utf-8"))
        if (isinstance(findings, list)
                and all(isinstance(x, str) and x.strip() for x in findings)
                and len(set(findings)) == len(findings)):
            return {"rules": sorted(findings)}
    except subprocess.TimeoutExpired:
        return {"error": "timeout"}
    except OSError:
        return {"error": "cannot run adapter"}
    except ValueError:
        pass
    return {"error": "invalid rule list"}


def audit(cases, command):
    rows = []
    for case in cases:
        for kind in ("clean", "guard", "mutant"):
            expected = [case["rule"]] if kind == "mutant" else []
            first, second = (probe(command, case[kind]) for _ in range(2))
            if first != second or "error" in first:
                result = "inconclusive"
            elif first["rules"] == expected:
                result = "detected" if expected else "accepted"
            elif not expected:
                result = "false_positive"
            elif not first["rules"]:
                result = "missed"
            elif case["rule"] in first["rules"]:
                result = "extra_rules"
            else:
                result = "wrong_rule"
            rows.append(dict(id=case["id"], kind=kind, expected=expected,
                             runs=[first, second], result=result))
    outcomes = {row["result"] for row in rows}
    if "inconclusive" in outcomes:
        return 2, rows
    return int(bool(outcomes - {"accepted", "detected"})), rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sha256", help="expected digest of the frozen fixture file")
    parser.add_argument("fixtures", type=Path)
    parser.add_argument("adapter", nargs=argparse.REMAINDER, help="trusted command and args")
    args = parser.parse_args()
    report = {}
    try:
        if not args.adapter:
            raise ValueError("missing adapter")
        raw = args.fixtures.read_bytes()
        report["fixture_sha256"] = hashlib.sha256(raw).hexdigest()
        if args.sha256 is not None and args.sha256 != report["fixture_sha256"]:
            raise ValueError("frozen fixture digest mismatch")
        code, report["rows"] = audit(load_cases(raw), args.adapter)
    except (OSError, ValueError) as exc:
        code = 2
        report["error"] = str(exc)
    report["status"] = ("PASS", "FAIL", "INCONCLUSIVE")[code]
    print(json.dumps(report, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
