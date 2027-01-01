"""Merge host defaults without starting T3 or copying account state."""
import json
import os
from pathlib import Path
import re
import tempfile
import subprocess
import sys


def service_env(text):
    # Match T3's service.env records, including quoted multiline values.
    lines = iter(text.splitlines(keepends=True))
    output = []
    for line in lines:
        match = re.match(r"\s*(?:export\s+)?([^\s#=][^=]*)=\s*", line)
        if match:
            key = match[1].rstrip()
            value = line[match.end():]
            quote = value[:1]
            if quote in ('"', "'", "`") and quote not in value[1:]:
                for part in lines:
                    line += part
                    if quote in part:
                        break
                else:
                    raise ValueError("unterminated service.env value")
            if key == "T3CODE_HOST":
                raise ValueError("T3CODE_HOST overrides LAN policy; review service.env")
            if key == "T3CODE_LAN":
                continue
        output.append(line)
    prefix = "".join(output)
    if prefix and not prefix.endswith("\n"):
        prefix += "\n"
    return prefix + "T3CODE_LAN=false\n"


def read(path):
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError(f"expected a regular {path.name}")
    return path.read_bytes() if path.exists() else None


def write(path, original, data):
    if data == original:
        return
    print(f"[t3] {'would update' if DRY_RUN else 'updating'} {path.name}")
    if DRY_RUN:
        return
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        try:
            tmp.write(data)
            tmp.flush()
            if read(path) != original:
                raise ValueError(f"{path.name} changed during setup; retry")
            os.replace(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def check_lan(base):
    runtime = read(base / "userdata/server-runtime.json")
    if not runtime:
        raise ValueError("T3 runtime unavailable; listener unverified")
    state = json.loads(runtime)
    if not isinstance(state, dict):
        raise ValueError("invalid T3 runtime state")
    pid, port = state.get("pid"), state.get("port")
    if type(pid) is not int or pid <= 0 or type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("T3 runtime PID or port unavailable")
    result = subprocess.run(
        ["lsof", "-nP", "-a", "-p", str(pid), f"-iTCP:{port}", "-sTCP:LISTEN", "-Fn"],
        capture_output=True, text=True, timeout=5,
    )
    endpoints = {line[1:] for line in result.stdout.splitlines() if line.startswith("n")}
    if result.returncode or not endpoints:
        raise ValueError("T3 listener unverified; check again after startup")
    if endpoints - {f"127.0.0.1:{port}", f"[::1]:{port}"}:
        raise ValueError("T3 listening beyond loopback; restart after active turns and recheck")
    print("T3 server listening only on loopback")


def main():
    base = Path(os.environ.get("T3CODE_HOME") or Path.home() / ".t3").expanduser()
    if sys.argv[1:] == ["--check-lan"]:
        return check_lan(base)
    if sys.argv[1:]:
        raise ValueError("expected --check-lan or no arguments")
    settings = base / "userdata/settings.json"
    service = base / "service.env"
    raw = read(settings)
    env = read(service)
    data = json.loads(raw) if raw is not None else {}
    if not isinstance(data, dict):
        raise ValueError("expected an object in settings.json")
    updated = service_env((env or b"").decode()).encode()
    if any(data.get(key) is not True for key in ("requireConnectDeviceApproval", "enablePreviewTunnel")):
        data.update(requireConnectDeviceApproval=True, enablePreviewTunnel=True)
        write(settings, raw, (json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode())
    write(service, env, updated)
    if env != updated and not DRY_RUN:
        print("[t3] Restart a running T3 service after active turns finish to apply LAN changes.")


if __name__ == "__main__":
    DRY_RUN = os.environ.get("DRY_RUN") == "true"
    try:
        main()
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        raise SystemExit(f"[t3] {exc}") from None
