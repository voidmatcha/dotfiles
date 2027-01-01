"""Exercise the credential boundary without contacting Jira, GitHub or a vault."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch
from types import SimpleNamespace

spec = importlib.util.spec_from_file_location(
    "zeppelin_merge", Path(__file__).resolve().parents[1] / "scripts/zeppelin-merge.py")
wrapper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wrapper)


class FakeMerge:
    def __init__(self, args):
        self.token = args.jira_token


class TestMerge(unittest.TestCase):
    def invoke(self, resolve=False, token=""):
        args = SimpleNamespace(resolve_jira=resolve, jira_token=token)
        merger = SimpleNamespace(MergePR=FakeMerge)

        def parse_options():
            merger.result = merger.MergePR(args)

        merger.main = parse_options
        wrapper.run(merger)
        return merger.result.token

    @patch.object(wrapper.personal_secrets, "lookup", return_value="fixture")
    @patch.object(wrapper, "verify_jira", create=True)
    def test_only_explicit_resolution_reads_one_binding(self, verify, lookup):
        self.assertEqual(self.invoke(), "")
        lookup.assert_not_called()
        verify.assert_not_called()
        self.assertEqual(self.invoke(True), "fixture")
        lookup.assert_called_once_with("ZEPPELIN_JIRA_ACCESS_TOKEN")
        verify.assert_called_once_with("fixture")

    @patch.object(wrapper.personal_secrets, "lookup", return_value="fixture")
    @patch("http.client.HTTPSConnection")
    def test_rejected_jira_stops_before_merge(self, connection, _lookup):
        connection.return_value.getresponse.return_value.status = 401
        with self.assertRaisesRegex(SystemExit, "401"):
            self.invoke(True)
        connection.return_value.close.assert_called_once()

    @patch.object(wrapper.personal_secrets, "lookup", return_value="fixture")
    @patch("http.client.HTTPSConnection")
    def test_valid_jira_identity(self, connection, _lookup):
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"name": "test-user"}'
        self.assertEqual(self.invoke(True), "fixture")
        self.assertEqual(connection.return_value.request.call_args.args[:2],
                         ("GET", "/jira/rest/api/2/myself"))
        response.read.return_value = b'{}'
        with self.assertRaises(SystemExit):
            self.invoke(True)

    @patch.object(wrapper.personal_secrets, "lookup", side_effect=RuntimeError("private"))
    def test_missing_access_fails_closed_before_run(self, lookup):
        with self.assertRaises(SystemExit) as failure:
            self.invoke(True)
        self.assertNotIn("private", str(failure.exception))

    def test_no_command_line_token(self):
        with self.assertRaises(SystemExit):
            self.invoke(True, "fixture")

    @patch.object(wrapper, "git", side_effect=["/tmp", "origin", "https://github.com/example/zeppelin"])
    def test_unrelated_repo_rejected(self, git):
        with self.assertRaises(SystemExit):
            wrapper.load_merger()


if __name__ == "__main__":
    unittest.main()
