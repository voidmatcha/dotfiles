import json
import tempfile
import unittest
from pathlib import Path

from scripts.agent_usage_audit import skill_signals


class SkillSignalsTest(unittest.TestCase):
    def test_claude_split_and_deduplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def event(name, data):
                return json.dumps({"sessionId": "one", "type": "assistant", "message": {
                    "content": [{"type": "tool_use", "name": name, "input": data}]}})
            skill = event("Skill", {"skill": "local-skills:plan"})
            (root / "a.jsonl").write_text("\n".join([
                skill, skill, event("Read", {"file_path": "/tmp/skills/plan/SKILL.md"}),
                '{"type":"user","message":"plan only-catalog"}', "bad json"]))
            (root / "b.jsonl").write_text(skill)
            result = skill_signals(root, "Claude", {"plan", "only-catalog"}, 50)
            self.assertEqual(result["sessions"], 1)
            self.assertEqual(result["calls"], {"plan": 1})
            self.assertEqual(result["reads"], {"plan": 1})
            self.assertEqual(result["invalid"], 1)

    def test_codex_command_is_only_a_hint(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def command(cmd):
                return json.dumps({"type": "response_item", "payload": {
                    "type": "function_call", "name": "exec_command",
                    "arguments": json.dumps({"cmd": cmd})}})
            (root / "c.jsonl").write_text("\n".join([
                command("cat ~/.codex/skills/plan/SKILL.md"),
                command("echo plan"), command("cat ~/.codex/skills/plan-other/SKILL.md"),
                '{"type":"event_msg","payload":{"message":"cat /skills/review/SKILL.md"}}']))
            result = skill_signals(root, "Codex", {"plan", "review"}, 50)
            self.assertEqual(result["calls"], {})
            self.assertEqual(result["reads"], {})
            self.assertEqual(result["command_paths"], {"plan": 1, "<outside-inventory>": 1})

    def test_antigravity_only_full_log_and_model_tools(self):
        from scripts.agent_usage_audit import parse_agent_jsonl
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            logs = root / "one/.system_generated/logs"
            logs.mkdir(parents=True)
            path = "/home/u/.agents/skills/plan/SKILL.md"
            event = {"type": "PLANNER_RESPONSE", "source": "MODEL",
                     "input_tokens": 2, "cache_read_tokens": 8, "output_tokens": 3,
                     "tool_calls": [
                         {"name": "read_file", "args": {"Path": path}},
                         {"name": "run_command", "args": {"CommandLine": "cat " + path}}]}
            ignored = {**event, "type": "USER_INPUT", "source": "USER"}
            ignored["tool_calls"] = [{"name": "read_file", "args": {"Path": "/skills/other/SKILL.md"}}]
            for name in ("transcript_full.jsonl", "transcript.jsonl", "step.jsonl"):
                (logs / name).write_text(json.dumps(event) + "\n" + json.dumps(ignored))
            result = skill_signals(root, "Antigravity", {"plan", "other"}, 50)
            self.assertEqual(result["files"], 1)
            self.assertEqual(result["reads"], {"plan": 1})
            self.assertEqual(result["command_paths"], {"plan": 1})
            rows = {}
            parse_agent_jsonl(root, None, 50, rows, "Antigravity")
            self.assertEqual(rows["Antigravity usage"].exact_tokens, 13)
