---
name: local-preview-server
description: "Serve local files, HTML reports, static directories, dashboards, or build artifacts through verified private/tailnet browser URLs. Use when asked to serve, preview, expose, share, or make generated local web output accessible, including 서버 켜줘, 접속 가능하게 해줘, 웹에서 볼 수 있게 해줘, or HTML 보여줘. Do not use to browse source code or open an existing git worktree in code-server."
---

# Local / Tailnet Preview Server

Use this skill to serve a local file, HTML page, generated report, dashboard,
static directory, build output, or lightweight web artifact through a verified
private URL.

## Security posture

- The server always binds **localhost** (`127.0.0.1`).
- Default is **tailnet-first**: when Tailscale is connected the helper also
  runs **Tailscale Serve** and `PREFERRED_URL` is the tailnet URL; if Tailscale
  is missing or disconnected it stays localhost-only. Tailscale enforces
  tailnet identity/ACLs. `--tailscale-serve` makes tailnet mandatory,
  `--no-tailscale-serve` (or `LOCAL_PREVIEW_TAILSCALE_SERVE=0`) forces
  localhost-only.
- When you give the user a link, use `PREFERRED_URL` (the tailnet URL), not
  `LOCAL_URL`, unless the helper reports no tailnet URL.
- Do **not** bind to `0.0.0.0` by default. Use `--lan` or `--bind 0.0.0.0`
  only when LAN exposure is explicitly intended and the host firewall/trust
  boundary is understood.
- Do **not** create public internet exposure by default. Only use ngrok,
  Cloudflare Tunnel, Tailscale Funnel, Vercel/Netlify, or other public
  publishing when the user explicitly requests public exposure.

## Commands

Resolve the helper relative to this `SKILL.md`; for installed copies,
`scripts/local-preview-server.sh` is next to the skill.

```bash
scripts/local-preview-server.sh start --path ./report.html --port 8377
scripts/local-preview-server.sh start --path ./dist --tailscale-serve
scripts/local-preview-server.sh start --path ./dist --lan   # explicit LAN bind
scripts/local-preview-server.sh status --port 8377
scripts/local-preview-server.sh stop --port 8377
```

## Workflow

1. Resolve the target path.
   - File target: copy only the requested file into a private per-port serving root, then report its encoded URL; sibling files are never exposed.
   - Directory target: report `/` and rely on `index.html` if present.
2. Start or restart a durable server.
   - The server runs detached in its own session (`setsid`), so it outlives the
     agent shell that started it; no tmux is required.
   - Ownership is tracked by PID plus a recorded process identity in private state files.
   - Logs and private JSON state go to `${XDG_STATE_HOME:-$HOME/.local/state}/local-preview-server/` by default.
3. Verify before reporting success.
   - Confirm the known PID exists.
   - Confirm the port accepts local connections.
   - Curl the exact localhost URL.
   - When a tailnet URL is reported, curl it and report failure rather than
     claiming it works.
4. Report the parseable key/value output from the helper:
   - `STATUS`, `PREFERRED_URL`, `LOCAL_URL`, optional `LAN_URL`/`TAILNET_URL`
   - `ROOT`, `TARGET`, `PORT`, `BIND_ADDR`, `SESSION`, `PROCESS_MODE`, `LOG`
   - `STOP_COMMAND`

## Operational notes

- Restarting a port stops only the process whose PID and identity match the
  recorded state; it never broadly kills listeners. Old tmux-mode state is
  cleaned only when its port is closed; a live listener is refused.
- If the requested port is occupied by an unrelated process, the helper chooses
  the next free port and reports `REQUESTED_PORT` plus the actual `PORT`.
- `stop --port PORT` clears only the known helper state/PID for that
  port. If the preview created a Tailscale Serve rule, stop also removes that
  helper-owned rule.
- Use `--clear-tailscale-serve-conflict` only when a stale Tailscale Serve rule
  for that preview port is known to conflict.
