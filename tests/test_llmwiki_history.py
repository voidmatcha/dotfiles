import unittest
from unittest.mock import patch

from scripts.llmwiki import config, history


class HistoryTest(unittest.TestCase):
    def test_scope_and_privacy(self):
        cfg = config.Config(mapping={"ship2": "pinned"}, blocklist=frozenset({"tmp"}))
        paths = {"a": [(1, "/one/ship")], "b": [(1, "/two/ship")],
                 "c": [(1, "/one/ship"), (2, "/two/ship")]}
        rows = [dict(session_id=s, project=p, at="2026-01-02", event_id=str(i),
                     request="private text", files_edited=[])
                for i, (s, p) in enumerate([("a", "ship"), ("b", "ship"), ("c", "ship"),
                                           ("a", "ship2"), ("a", "tmp"), ("b", "old/wt"),
                                           ("a", "ship"), ("d", "ship")])]
        with patch.object(history.config, "project_from_cwd", side_effect=lambda p, _: p.split("/")[1]):
            out = history.group(rows, paths, cfg, {"old/wt": "new", "tmp": "wrong"})
        self.assertEqual(sorted(x["project"] for x in out),
                         ["new", "one", "pinned", "ship", "ship", "two", "unfiled"])
        self.assertNotIn("private text", str(out))
        self.assertEqual(rows[0]["project"], "ship")

    def test_previous_name_and_topic_scope(self):
        cfg = config.Config(mapping={"old/tree": "old"}, blocklist=frozenset({"tmp"}))
        events = [dict(project=name, session_id="same", at="2026-12-01",
                       event_id=name, request="Private Release draft")
                  for name in ("old/tree", "tmp", "old-other")]
        rows = history.group(events, {}, cfg, {"old": "new"}, {"ship": "release"})
        self.assertEqual([(r["project"], r["topics"]) for r in rows],
                         [("new", ["ship"]), ("old-other", ["ship"]), ("unfiled", [])])
        self.assertNotIn("Private", str(rows))
