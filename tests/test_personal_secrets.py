"""Local fixtures only. Never use the login Keychain or a live vault."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace as Obj
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
with patch.dict(sys.modules, bitwarden_sdk=Obj(BitwardenClient=Mock())):
    with patch.object(sys, "path", [str(SCRIPTS), *sys.path]):
        from lib import personal_secrets as secrets
        spec = importlib.util.spec_from_file_location("setup_secrets", SCRIPTS / "setup-secrets.py")
        setup = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(setup)


def ok(data):
    return Obj(success=True, data=data)


class Bindings(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "index.json"
        self.org = uuid4()
        self.projects = {p: uuid4() for p in set(secrets.CATALOG.values())}
        self.client = Mock()
        self.client.projects().list.return_value = ok(Obj(data=[
            Obj(name=n, id=i, organization_id=self.org) for n, i in self.projects.items()
        ]))
        self.records = [Obj(key=n, id=uuid4(), project_ids=[self.projects[p]])
                        for n, p in secrets.CATALOG.items()]
        self.client.secrets().list.return_value = ok(Obj(data=self.records))
        self.client.auth().login_access_token.return_value = ok(None)

    def test_new_reader_uses_hidden_prompt_without_overwrite(self):
        with patch.object(setup.subprocess, "run") as run, patch.object(setup.sys.stdin, "isatty", return_value=True), patch("builtins.print"):
            run.return_value.returncode = 44
            setup.register_reader()
            self.assertEqual(run.call_count, 2)
            find, add = run.call_args_list
            self.assertNotIn("-w", find.args[0])
            self.assertEqual(add.args[0][1], "add-generic-password")
            self.assertEqual(add.args[0][-1], "-w")
            self.assertNotIn("-U", add.args[0])
            self.assertTrue(add.kwargs["check"])

    def test_existing_reader_is_reused(self):
        with patch.object(setup.subprocess, "run") as run:
            run.return_value.returncode = 0
            setup.register_reader()
            run.assert_called_once()
            self.assertEqual(run.call_args.args[0][1], "find-generic-password")

    def test_locked_or_noninteractive_keychain_never_writes(self):
        for status, tty in [(1, True), (44, False)]:
            with patch.object(setup.subprocess, "run") as run, patch.object(setup.sys.stdin, "isatty", return_value=tty):
                run.return_value.returncode = status
                with self.assertRaises(RuntimeError):
                    setup.register_reader()
                run.assert_called_once()

    def test_only_requested_id_and_machine_token_reach_bws(self):
        item = self.records[0]
        entry = dict(id=str(item.id), project=str(item.project_ids[0]))
        record = dict(id=entry["id"], key=item.key, projectId=entry["project"], value="example")
        with patch.object(secrets.subprocess, "run") as run:
            run.return_value = Obj(returncode=0, stdout=json.dumps(record))
            self.assertEqual(secrets.fetch(item.key, entry, "fixture"), "example")
            args, kwargs = run.call_args
            self.assertEqual(args[0][1:4], ["secret", "get", entry["id"]])
            self.assertNotIn("fixture", args[0])
            self.assertEqual(set(kwargs["env"]), {"HOME", "PATH", "BWS_ACCESS_TOKEN"})
            with self.assertRaises(RuntimeError):
                secrets.fetch("WRONG_KEY", entry, "fixture")

    def test_missing_index_never_reads_keychain(self):
        with patch.object(secrets, "INDEX", self.path), patch.object(secrets, "keychain") as read:
            with self.assertRaises(RuntimeError):
                secrets.lookup("EXA_API_KEY")
            read.assert_not_called()

    def test_revocation_stops_lookup(self):
        self.path.write_text('{"EXA_API_KEY":{}}')
        with patch.object(secrets, "INDEX", self.path), patch.object(secrets, "fetch") as fetch, \
                patch.object(secrets, "keychain", side_effect=RuntimeError()):
            with self.assertRaises(RuntimeError):
                secrets.lookup("EXA_API_KEY")
            fetch.assert_not_called()

    def test_optional_jira_does_not_require_vault_writes(self):
        self.records[:] = [r for r in self.records if r.key != "ZEPPELIN_JIRA_ACCESS_TOKEN"]
        self.assertEqual(set(setup.index_secrets(self.client, self.org)),
                         {"EXA_API_KEY", "GEMINI_API_KEY", "TYPECAST_API_KEY", "ELEVENLABS_API_KEY"})
        self.client.secrets().create.assert_not_called()

    def test_missing_or_duplicate_required_entry_blocks_enrollment(self):
        original = self.records.pop(0)
        for count in [0, 2]:
            self.records.extend([original] * count)
            with self.assertRaises(RuntimeError):
                setup.index_secrets(self.client, self.org)
        self.client.secrets().create.assert_not_called()

    @patch("builtins.print")
    def test_activate_only_after_all_readbacks(self, _print):
        self.path.write_text("old")
        with patch.object(setup, "INDEX", self.path), patch.object(setup, "keychain", return_value="token"), \
                patch.object(setup, "BitwardenClient", return_value=self.client), \
                patch.object(setup, "fetch", side_effect=["private"] * (len(setup.CATALOG) - 1) + [RuntimeError()]) as fetch:
            with self.assertRaises(RuntimeError):
                setup.enroll(self.org)
            self.assertEqual(self.path.read_text(), "old")
            fetch.side_effect = None
            fetch.return_value = "private"
            setup.enroll(self.org)
            self.assertEqual(set(json.loads(self.path.read_text())), set(setup.CATALOG))
            self.assertNotIn("private", self.path.read_text())
            self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
            self.client.secrets().create.assert_not_called()


if __name__ == "__main__":
    unittest.main()
