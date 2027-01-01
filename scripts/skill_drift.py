"""Read-only comparison of an explicit development skill and its installed copy."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re

from agent_tooling_doctor import SKIP_DIRS, SKIP_NAMES, SKIP_SUFFIXES


def fail(error):
    raise error


def snapshot(root):
    root = root.resolve(strict=True)
    files = {}
    for directory, dirs, names in os.walk(root, onerror=fail):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in dirs + names:
            path = Path(directory) / name
            if path.is_symlink():
                raise ValueError(f"nested symlink cannot be compared: {path}")
        for name in names:
            path = Path(directory) / name
            if name in SKIP_NAMES or path.suffix in SKIP_SUFFIXES:
                continue
            if not path.is_file():
                raise ValueError(f"not a regular file: {path}")
            files[str(path.relative_to(root))] = hashlib.sha256(path.read_bytes()).hexdigest()
    if "SKILL.md" not in files:
        raise ValueError(f"missing SKILL.md in {root}")
    text = (root / "SKILL.md").read_text(encoding="utf-8")
    header = text.split("\n---", 1)[0] if text.startswith("---\n") else ""
    match = re.search(r"""(?m)^[ \t]*version:[ \t]*['"]?([^'"\s#]+)""", header)
    return files, match[1] if match else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("installed", type=Path)
    args = parser.parse_args()
    try:
        src, source_version = snapshot(args.source)
        dst, installed_version = snapshot(args.installed)
    except (OSError, ValueError, RuntimeError) as error:
        print(json.dumps({"status": "unavailable", "reason": str(error)}))
        return 2
    changed = sorted(key for key in src.keys() | dst.keys() if src.get(key) != dst.get(key))
    status = "match"
    if changed:
        status = "version-drift" if source_version != installed_version else "content-drift"
    print(json.dumps({"skill": args.source.name, "status": status,
                      "source_version": source_version, "installed_version": installed_version,
                      "changed_files": changed}))
    return int(bool(changed))


if __name__ == "__main__":
    raise SystemExit(main())
