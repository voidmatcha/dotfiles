#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["bitwarden-sdk==2.1.0"]
# ///
"""Verify read-only Bitwarden access and register this Mac."""
import argparse
import json
import os
import pwd
import subprocess
import sys
import tempfile
from uuid import UUID

from bitwarden_sdk import BitwardenClient
from lib.personal_secrets import CATALOG, INDEX, SERVICE, fetch, keychain


def checked(result):
    if not result.success:
        raise RuntimeError("Bitwarden request failed")
    return result.data


def index_secrets(client, org):
    projects = checked(client.projects().list(str(org))).data
    ids = {}
    for name in set(CATALOG.values()):
        matches = [p.id for p in projects if p.name == name and str(p.organization_id) == str(org)]
        if len(matches) != 1:
            raise RuntimeError("Missing or ambiguous project")
        ids[name] = matches[0]
    records = checked(client.secrets().list(str(org))).data
    index = {}
    for name, project in CATALOG.items():
        found = [r.id for r in records if r.key == name and ids[project] in r.project_ids]
        if not found and name == "ZEPPELIN_JIRA_ACCESS_TOKEN":
            continue
        if len(found) != 1:
            raise RuntimeError("Missing or ambiguous secret")
        index[name] = {"id": str(found[0]), "project": str(ids[project])}
    return index


def register_reader():
    """Prompt only on a new Mac. Never overwrite an existing Keychain item."""
    item = ["-a", pwd.getpwuid(os.getuid()).pw_name, "-s", SERVICE]
    status = subprocess.run(["/usr/bin/security", "find-generic-password", *item],
                            capture_output=True).returncode
    if status == 0:
        return
    if status != 44 or not sys.stdin.isatty():
        raise RuntimeError("Cannot register a Bitwarden reader")
    print("Enter this Mac's read-only Bitwarden machine token at the Keychain prompt.")
    subprocess.run(["/usr/bin/security", "add-generic-password", *item, "-w"], check=True)


def enroll(org):
    token = keychain()
    client = BitwardenClient()
    checked(client.auth().login_access_token(token))
    index = index_secrets(client, org)
    for name, entry in index.items():
        fetch(name, entry, token)
    INDEX.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.NamedTemporaryFile(mode="w", dir=INDEX.parent, delete=False) as out:
        json.dump(index, out)
    os.replace(out.name, INDEX)
    print("Verified all personal bindings. Bitwarden enabled.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("organization", type=UUID, help="Personal Bitwarden US organization UUID")
    parser.add_argument("--register", action="store_true", help="Prompt for a missing Mac reader in Keychain")
    args = parser.parse_args()
    try:
        if args.register:
            register_reader()
        enroll(args.organization)
    except Exception as exc:
        sys.exit(f"Enrollment failed ({type(exc).__name__}). Check access, projects and duplicate names. "
                 "Local bindings unchanged.")
