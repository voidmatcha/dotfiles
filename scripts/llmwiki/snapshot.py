from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from scripts.llmwiki import evidence, markers

# A Git object pack would also retain excluded settings, logs and source dumps.
_VAULT_ONLY_EXCLUSIONS = {
    ".agents", ".claude", ".codex", ".omx", ".impeccable", ".obsidian",
    ".gitignore", ".llmwiki-vault", ".ui-re-continuation", "AGENTS.md", "CLAUDE.md", "bases",
    "index.md", "log.md", "config.toml",
}

# Heavy, rebuildable directories that never belong in a nightly backup.
_REBUILDABLE = {"node_modules", ".venv", "venv", ".pnpm-store", "__pycache__",
                ".mypy_cache", ".pytest_cache", ".ruff_cache", ".turbo", ".next", ".cache", "cache", ".git", ".DS_Store"}


MAX_TMP_FILE = 100_000_000   # larger files under tmp/ are models or dumps; logs and
                             # databases written here have reached 80 MB


_WRITTEN = (".md", ".patch", ".diff", ".txt", ".html", ".pdf", ".docx", ".csv", ".ipynb")


def _is_fetched(names: list[str]) -> bool:
    """A clone, a virtualenv, or a folder pip installed packages into.

    One .dist-info can sit next to handwritten files, so a folder counts as
    installed packages only when it holds no document or patch at its top level.
    """
    if ".git" in names or "pyvenv.cfg" in names:
        return True
    return (any(n.endswith(".dist-info") for n in names)
            and not any(n.lower().endswith(_WRITTEN) for n in names))


def _vault_ignore(vault: Path, skipped: list[str] | None = None):
    """Keep authored files without importing linked trees or fetched dependencies."""
    root = vault.resolve()
    manifest = evidence.load(root)
    pinned = manifest['frozen'] if manifest else {}
    tmp = (vault / "tmp").resolve()

    def ignore(directory: str, names: list[str]) -> set[str]:
        here = Path(directory).resolve()
        in_tmp = here == tmp or tmp in here.parents
        if in_tmp and here != tmp and _is_fetched(names):
            return set(names)
        out = set(names) & _REBUILDABLE
        if here == root:
            out.update(_VAULT_ONLY_EXCLUSIONS.intersection(names))
        # Never follow links into excluded directories or outside the vault.
        out.update(name for name in names if (here / name).is_symlink())
        if here == root / "raw":
            # Fetched trees may themselves contain patches and "results" files.
            # Rescue only individual authored exports at the top of raw/.
            for name in set(names) - out:
                path = here / name
                exported = path.suffix.lower() in {".patch", ".diff", ".ipynb"} or re.search(
                    r"(?:^|[-_. ])(?:drafts?|experiments?|results?|초안|실험)(?:$|[-_. ])",
                    name, re.I,
                )
                if (not exported and f"raw/{name}" not in pinned) or not path.is_file():
                    out.add(name)
        if in_tmp:
            out.update(n for n in names if n in {
                ".ui-re-external-browse", ".npm", "events.ndjson", "bindings.ndjson", "cwd.ndjson",
            } or n.endswith("-project-history.md"))
            out.update(n for n in names if re.fullmatch(
                r"(?:downloads?|raw|cache|caches|fetched)(?:[-_].*)?", n, re.I
            ) and (here / n).is_dir())
            out |= {n for n in names if n.endswith((".app", ".framework"))}
            for name in set(names) - out:
                path = here / name
                if path.is_file() and path.stat().st_size > MAX_TMP_FILE:
                    out.add(name)
                    if skipped is not None:
                        skipped.append(str(path))
        return out

    return ignore


def _fetched_in_tmp(vault: Path) -> list[str]:
    """Clones and installs under the vault's tmp/, which belong outside it."""
    found = []
    tmp = vault / "tmp"
    for here, dirs, files in os.walk(tmp):
        if Path(here) != tmp and _is_fetched(dirs + files):
            found.append(here)
            dirs.clear()
            continue
        found += [os.path.join(here, d) for d in dirs if d in {"node_modules", ".pnpm-store"}]
        dirs[:] = [d for d in dirs if d not in _REBUILDABLE or d in {".venv", "venv"}]
    return sorted(found)


def _same_content(src: Path, old: Path) -> bool:
    # Restores and sync tools can preserve even nanosecond timestamps.
    with src.open("rb") as current, old.open("rb") as previous:
        while chunk := current.read(1024 * 1024):
            if chunk != previous.read(len(chunk)):
                return False
        return not previous.read(1)


def _linker(src_root: Path, prev_root: Path | None):
    """Use metadata to shortlist files, then verify bytes before hard-linking."""
    def copy(src: str, dst: str) -> str:
        relative = Path(src).relative_to(src_root)
        if relative.suffix == ".md" and (
            relative.parts[0] in {"projects", "tasks"} or relative == Path("dashboard.md")
        ):
            # Always filter the source before considering earlier unfiltered snapshots.
            text = Path(src).read_text(encoding="utf-8")
            if markers.validate(text):
                print(f"llmwiki snapshot: invalid GEN markers, kept original: {relative}", file=sys.stderr)
            else:
                for tag in markers.OPEN.findall(text):
                    text = markers.replace(text, tag, "")
                if relative.parts[0] == "projects" and markers.OPEN.search(text):
                    body = re.sub(r"\A---\n.*?\n---(?:\n|$)", "", text, count=1, flags=re.S)
                    body = markers.CLOSE.sub("", markers.OPEN.sub("", body))
                    skeleton = {"## 지금 상태", "## 실패한 시도 (다시 하지 말 것)", "## 결정과 근거"}
                    if not set(body.splitlines()).difference(skeleton, {""}):
                        return dst
            Path(dst).write_text(text, encoding="utf-8")
            shutil.copystat(src, dst)
            return dst
        if prev_root is not None:
            old = prev_root / Path(src).relative_to(src_root)
            try:
                a, b = Path(src).stat(), old.stat()
                if (a.st_size == b.st_size and a.st_mtime_ns == b.st_mtime_ns
                        and _same_content(Path(src), old)):
                    Path(dst).hardlink_to(old)
                    return dst
            except OSError:
                pass
        return shutil.copy2(src, dst)

    return copy


GB = 1_000_000_000
SKIP_BELOW_FREE = 5 * GB   # do not write a snapshot that could fill the disk
WARN_BELOW_FREE = 20 * GB
WARN_NEW_BYTES = 1 * GB    # a normal night writes tens of MB


def _notify(message: str) -> None:
    """Say it where the user will see it: stderr for the launchd log, and a
    macOS notification. The snapshot grew to 57 GB unnoticed because nothing
    said anything until the disk was full."""
    print(f"llmwiki snapshot: {message}", file=sys.stderr)
    if sys.platform == "darwin":
        script = f'display notification "{message}" with title "llmwiki snapshot"'
        subprocess.run(["osascript", "-e", script], check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _free_bytes(path: Path) -> int:
    while not path.exists():
        path = path.parent
    return shutil.disk_usage(path).free


def _new_bytes(root: Path) -> int:
    """Bytes this snapshot stored on its own (files not linked to an older one)."""
    total = 0
    for dirpath, _, files in os.walk(root):
        for name in files:
            st = os.lstat(os.path.join(dirpath, name))
            if st.st_nlink == 1:
                total += st.st_size
    return total


def run(vault: Path, home: Path, dest: Path, keep: int = 14, label: str | None = None) -> Path | None:
    fetched = _fetched_in_tmp(vault)
    if fetched:
        for path in fetched:
            print(f"llmwiki snapshot: clone or install in tmp/: {path}", file=sys.stderr)
        _notify(f"{len(fetched)} clones or installs in the vault tmp/; move or delete them")
    free = _free_bytes(dest)
    if free < SKIP_BELOW_FREE:
        _notify(f"skipped, only {free / GB:.1f} GB free on disk")
        return None
    stamp = label or datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    target = dest / stamp
    previous = sorted((p for p in dest.iterdir() if p.is_dir() and p.name != stamp),
                      key=lambda p: p.name) if dest.exists() else []
    prev = previous[-1] if previous else None
    if not (vault / "evidence.json").is_file() and any(
            (old / "vault/evidence.json").is_file() for old in previous):
        raise ValueError("missing evidence manifest in vault")
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    if vault.exists():
        skipped: list[str] = []
        shutil.copytree(vault, target / "vault", ignore=_vault_ignore(vault, skipped),
                        copy_function=_linker(vault, prev / "vault" if prev else None))
        if skipped:
            (target / "skipped-large-files.txt").write_text("\n".join(sorted(skipped)) + "\n")
            _notify(f"{len(skipped)} files over {MAX_TMP_FILE // 1_000_000} MB in the vault tmp/ "
                    f"were not backed up; see skipped-large-files.txt in {stamp}")
    # The lesson ledger records human decisions. Event replicas, bindings,
    # working directories, settings and any future runtime files stay local.
    ledger = home / "lessons.ndjson"
    if ledger.is_file() and not ledger.is_symlink():
        (target / "home").mkdir()
        shutil.copy2(ledger, target / "home" / ledger.name)
    # Digests outlive the sessions they describe, so they need a second copy.
    digests = home / "digests"
    if digests.is_dir() and not digests.is_symlink():
        shutil.copytree(digests, target / "home" / "digests",
                        ignore=shutil.ignore_patterns("*.tmp", "*.lock"),
                        copy_function=_linker(digests, prev / "home" / "digests" if prev else None))
    if vault.exists():
        evidence.verify(target / "vault", original=vault)
    existing = sorted((p for p in dest.iterdir() if p.is_dir()), key=lambda p: p.name)
    for stale in existing[:-keep] if keep > 0 else []:
        shutil.rmtree(stale)
    new, free = _new_bytes(target), _free_bytes(dest)
    if new > WARN_NEW_BYTES:
        _notify(f"{stamp} stored {new / GB:.1f} GB of new files; check the vault for clones or dumps")
    if free < WARN_BELOW_FREE:
        _notify(f"only {free / GB:.1f} GB free on disk after {stamp}")
    return target
