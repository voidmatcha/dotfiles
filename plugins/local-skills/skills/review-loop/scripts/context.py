"""Print bounded local review leads from one Git snapshot. Never run project code."""

import argparse
from pathlib import Path
import re
import subprocess
from threading import Timer


def git(*args):
    result = subprocess.run(
        ["git", "--literal-pathspecs", *args], stdout=subprocess.PIPE,
        text=True, errors="replace", timeout=30,
    )
    if result.returncode:
        raise SystemExit(f"git {args[0]} failed ({result.returncode})")
    return result.stdout


def search(symbol, rev):
    # A common identifier can match millions of lines. Stop the producer too.
    limit = 1024 * 1024
    cmd = ["git", "grep", "-I", "-n", "-w", "-F", "-e", symbol, *rev, "--"]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as process:
        timer = Timer(30, process.kill)
        timer.start()
        try:
            data = process.stdout.read(limit + 1)
            if len(data) > limit:
                process.kill()
                print("Search truncated at 1 MiB. Check narrower paths separately.")
                data = data[:limit].rpartition(b"\n")[0]
            elif process.wait() not in (0, 1):
                raise SystemExit("git grep failed or timed out")
        finally:
            timer.cancel()
    return data.decode(errors="replace")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rev", help="reviewed commit, defaults to tracked working tree")
    parser.add_argument("--target", help="PR target commit for merge-base comparison")
    parser.add_argument("file", type=Path, help="repository-relative path")
    parser.add_argument("symbol", help="changed identifier")
    args = parser.parse_args()
    if git("rev-parse", "--show-prefix").strip():
        parser.error("run from the repository root")
    if args.file.is_absolute() or ".." in args.file.parts or not args.file.name:
        parser.error("expected a repository-relative file")
    if not re.fullmatch(r"[\w$]+", args.symbol):
        parser.error("supply one identifier")

    path = str(args.file)
    commit = git("rev-parse", "--verify", "--end-of-options",
                 (args.rev or "HEAD") + "^{commit}").strip()
    if args.target is not None:
        if not args.target or not args.rev:
            parser.error("--target requires --rev and a nonempty target")
        target = git("rev-parse", "--verify", "--end-of-options",
                     args.target + "^{commit}").strip()
        bases = git("merge-base", "--all", target, commit).splitlines()
        if len(bases) != 1:
            parser.error("ambiguous merge base, verify the PR comparison manually")
        print("Target:", target)
        print("Merge base:", bases[0])
    if args.rev:
        if git("cat-file", "-t", f"{commit}:{path}").strip() != "blob":
            parser.error("expected a file at the reviewed revision")
    else:
        git("ls-files", "--error-unmatch", "--", path)
        if not args.file.is_file():
            parser.error("missing working file, use --rev for the previous snapshot")

    print("Snapshot:", commit if args.rev else "tracked working tree")
    print("File history through", commit)
    print(git("log", "-3", "--format=%h %cs %<(160,trunc)%s", commit, "--", path).rstrip()
          or "No matching history")
    rev = [commit] if args.rev else []
    matches = search(args.symbol, rev)
    groups = {"References": [], "Possible tests": []}
    for line in matches.splitlines():
        line = line.removeprefix(commit + ":")
        name = line.partition(":")[0]
        test = re.search(r"(?i)(?:^|[/_.-])(?:tests?|specs?|__tests__|fixtures?)(?:[/_.-]|$)|(?:test|spec|suite)\.", name)
        group = groups["Possible tests" if test else "References"]
        if len(group) < 8:
            group.append(line[:280])
    for label, lines in groups.items():
        print(label + " (up to 8):")
        print("\n".join(lines) or "No matching lines in the scanned output")


if __name__ == "__main__":
    main()
