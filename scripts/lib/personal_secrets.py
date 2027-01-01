#!/usr/bin/env python3
"""Per-service Bitwarden lookup. Never print values or pass them as arguments."""
import json
import os
from pathlib import Path
import pwd
import subprocess
import tempfile
from uuid import UUID

ROOT = Path(__file__).resolve().parents[2]
CATALOG = json.loads((ROOT / "configs/secrets.json").read_text())
INDEX = Path.home() / ".config/dotfiles/bitwarden.json"
SERVICE = "io.voidmatcha.dotfiles.bitwarden"


def keychain():
    result = subprocess.run(
        ["/usr/bin/security", "find-generic-password", "-a", pwd.getpwuid(os.getuid()).pw_name,
         "-s", SERVICE, "-w"], capture_output=True, text=True, timeout=30)
    if result.returncode or not result.stdout.strip():
        raise RuntimeError("Required Keychain item unavailable")
    return result.stdout.strip()


def fetch(name, entry, token):
    secret_id = str(UUID(entry["id"]))
    # Avoid ambient profiles, alternate servers, debug logs and persistent CLI state.
    with tempfile.TemporaryDirectory() as directory:
        result = subprocess.run(
            [str(Path.home() / ".local/bin/bws"), "secret", "get", secret_id, "--output", "json"],
            env={"HOME": directory, "BWS_ACCESS_TOKEN": token, "PATH": "/usr/bin:/bin"},
            capture_output=True, timeout=35)
    if result.returncode:
        raise RuntimeError("Bitwarden lookup failed")
    record = json.loads(result.stdout)
    if (record["id"] != secret_id or record["key"] != name
            or record["projectId"] != entry["project"] or not record["value"]):
        raise RuntimeError("Bitwarden identity mismatch")
    return record["value"]


def personal_context():
    """Honor the personal and work includes selected by Git for this directory."""
    result = subprocess.run(
        ["git", "config", "--show-origin", "--get-all", "user.email"],
        text=True, capture_output=True, timeout=5)
    if result.returncode:
        return False
    origins = {Path(line.split("\t", 1)[0]).name for line in result.stdout.splitlines()}
    return ".gitconfig-personal" in origins and ".gitconfig-work" not in origins


def lookup(name):
    if name not in CATALOG:
        raise ValueError("Unknown personal binding")
    if not INDEX.is_file():
        raise RuntimeError("Bitwarden enrollment required")
    return fetch(name, json.loads(INDEX.read_text())[name], keychain())


if __name__ == "__main__":
    # Opt-in launcher. Only Exa reaches this personal tool process.
    import sys
    if len(sys.argv) < 2:
        sys.exit("Usage: with-exa COMMAND [ARG ...]")
    if not personal_context():
        sys.exit("Personal Exa requires a personal Git context.")
    env = {k: v for k, v in os.environ.items() if k not in CATALOG and k not in ("BWS_ACCESS_TOKEN", "JIRA_ACCESS_TOKEN")}
    try:
        env["EXA_API_KEY"] = lookup("EXA_API_KEY")
    except Exception:
        sys.exit("Exa unavailable. Check Bitwarden enrollment.")
    os.execvpe(sys.argv[1], sys.argv[1:], env)
