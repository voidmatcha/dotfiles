---
name: worktree-open
description: "Open a checkout in browser VS Code (code-server) inside T3 by default for editor requests (에디터 열어줘, 워크트리 열어줘, T3에서 VS Code 열어줘, code-server 링크). Support all worktrees on request. Skip T3 file viewing, chat excerpts, desktop editor launches, and app previews. Route code reviews to review-loop."
---

# Worktree open (code-server)

Use the bundled helper instead of retyping URL logic:

```bash
SKILL_DIR="/absolute/path/to/worktree-open"
python3 "$SKILL_DIR/scripts/worktree_open.py" --t3 /absolute/path/to/checkout
python3 "$SKILL_DIR/scripts/worktree_open.py" --t3 --all /absolute/path/to/repo
```

Set `SKILL_DIR` to the absolute directory containing this `SKILL.md` (use the
path supplied by the skill loader). The bundled helper then works from any cwd.

## Address policy

In T3, use the existing connection and the loopback code-server LaunchAgent. `--t3` emits an `environment-port` target for `preview_open` and ignores external URL overrides. T3 handles the preview tunnel. Keep authentication enabled. Never build an SSH URI, copy a transient tunnel URL, or create a public route for this workflow.

Outside T3, or for a requested URL only, omit `--t3`. The helper discovers the base URL in this order:

1. `CODE_SERVER_BASE_URL` explicit override.
2. Local bind from `~/.config/code-server/config.yaml`, defaulting to `http://127.0.0.1:8088`.

## Target folder

From a T3 scratch session, resolve the actual checkout from the active task and verify its branch and HEAD. Pass that absolute path explicitly. Never substitute the scratch folder or guess between active worktrees. If the request does not identify a checkout and the session has none, ask which one to open.

Run from the target checkout. Omit the path for its Git root (current folder outside Git). Pass `.` only for the exact working directory. Use `--all` only when the user asks for every worktree.

## Deliverable policy

For ordinary source viewing in T3, link the file or show the requested excerpt. For an editor request:

1. Run `preview_status`. Check that code-server responds on the local port in the target environment.
2. Pass the helper's entire JSON object to `preview_open`. Keep the encoded query intact. Do not use the external editor button, which may launch VS Code Remote SSH.
3. Check the title and requested folder or workspace. At a login screen, leave the tab open for the user, report that authentication is pending, and keep credentials out of chat. Do not claim the editor loaded until it has.
4. If the preview tunnel is unavailable, report the limitation. A loopback URL works only on the host. Leave the persistent service running.

## Link modes

- Single folder/worktree: `?folder=<percent-encoded-absolute-path>`.
- All git worktrees: writes a `.code-workspace` under
  `~/.cache/agent-worktrees/` (or `$XDG_CACHE_HOME/agent-worktrees/`) and emits
  `?workspace=<percent-encoded-workspace-path>`.

Never create workspace files or artifacts inside the repo.

## Examples

```bash
# Current worktree
python3 "$SKILL_DIR/scripts/worktree_open.py"

# Specific folder from any current working directory
python3 "$SKILL_DIR/scripts/worktree_open.py" ~/work/some-repo

# Multi-root dashboard for all worktrees in the repo
python3 "$SKILL_DIR/scripts/worktree_open.py" --all ~/work/some-repo
```

If the URL does not respond, code-server may be down. Check:

```bash
launchctl list | grep -i code-server
```
