"""On-demand historical index. Never writes events or changes live task bindings."""
from __future__ import annotations

import argparse
import json
import re
from functools import lru_cache
from pathlib import Path

from . import config, cwdmap, merge, store


def group(events, paths, cfg, aliases, topics=None):
    rules = {label: re.compile(pattern, re.I) for label, pattern in (topics or {}).items()}

    @lru_cache(None)
    def checkout(path):
        return config.project_from_cwd(path, cfg)

    result = []
    for row in merge.by_session_project(events):
        raw, sid = row["project"], row["session_id"]
        project = cfg.project_id(raw)
        source = "recorded"
        if project == config.UNFILED:
            source = "config"
        elif raw in cfg.mapping:
            project = cfg.project_id(aliases.get(project, project))
            source = "config"
        elif raw in aliases:
            project, source = cfg.project_id(aliases[raw]), "alias"
        else:
            locations = {p for _, p in paths.get(sid, [])}
            if len(locations) == 1:
                path = next(iter(locations))
                if Path(path).name == raw:
                    project = cfg.project_id(checkout(path))
                    if project != cfg.project_id(raw):
                        source = "checkout"
            elif locations:
                source = "multiple-cwd"
        # Labels describe mentions, never completion or ownership. Keep the raw
        # pair as provenance even if two aliases point at the same checkout.
        body = "\n".join(row[k] or "" for k in ("request", "completed", "investigated"))
        result.append(dict(project=project, original=cfg.project_id(raw), session_id=sid,
                           date=row["at"][:10], source=source,
                           evidence=bool(body.strip() or row["files_edited"]),
                           topics=[k for k, pattern in rules.items() if pattern.search(body)]
                           if project != config.UNFILED else []))
    return sorted(result, key=lambda x: (x["project"], x["date"], x["session_id"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", help="only print this group's records")
    args = parser.parse_args()
    home = config.home()
    rules = home / "history.json"
    settings = json.loads(rules.read_text(encoding="utf-8")) if rules.exists() else {}
    events, broken = store.read_json(home / "events.ndjson")
    if broken:
        parser.error(f"{broken} unreadable events")
    rows = group(events, cwdmap.build(home), config.load(home),
                 settings.get("aliases", {}), settings.get("topics"))
    for row in rows:
        if not args.project or row["project"] == args.project:
            print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
