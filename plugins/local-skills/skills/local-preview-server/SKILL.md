---
name: local-preview-server
description: "Preview running web apps, React/Vite dev servers, and static sites needing HTTP in T3 Browser or on loopback. Use for requests such as 서버 켜줘, 미리보기 열어줘, 원격에서 화면 보여줘, or 빌드 결과 띄워줘. Use native rendering for standalone reports and inline HTML. Skip source viewing and browser VS Code."
---

# Local preview server

## Choose the server

For a standalone HTML report or inline visual in T3, use the host’s native HTML preview and render tools. Do not start a server for that request.

- For an app such as React/Vite, reuse the project's dev server or start it with the project's documented command on `127.0.0.1` in the T3 environment that holds the checkout. Verify the actual port and requested path with a local HTTP request. Keep the dev server and its HMR connection running while the user works. Serving a static copy would lose live updates.
- For a static site or file that needs a server, use the helper below. For an inline artifact, follow the host's native HTML rendering rules when available.
- Use loopback by default, including for remote T3 clients. Only use `--lan` or a non-loopback `--bind` when the user explicitly wants LAN access. Never publish, open a firewall port, or relax host checks to make a preview work.

## Open a requested T3 preview

1. Call `preview_status` first. Use the helper's `T3_TARGET` JSON or construct it from the verified dev server port and path. Keep the URL-encoded path, query and fragment. For an HTTPS backend include `"protocol":"https"`.
2. When the user asks to see the running app, automatically call `preview_open` with the target, or `preview_navigate` for an existing matching tab. Preserve unrelated tabs. Example arguments for a new preview:

   ```json
   {"target":{"kind":"environment-port","port":5173,"path":"/"},"reuseExistingTab":false}
   ```

3. Confirm the intended page loaded in T3 Browser. If live updates are requested, verify an intended edit appears without a manual reload before claiming HMR works. A local HTTP check alone cannot confirm remote access. If T3 preview is unavailable, explain the limitation and identify the local URL as machine-local. Outside T3, use `PREFERRED_URL`.
4. Keep the requested preview available. Do not open a browser for server-only or unrelated code changes.

## Static helper

Resolve `scripts/local-preview-server.sh` relative to this skill.

```bash
scripts/local-preview-server.sh start --path ./dist --port 8377
scripts/local-preview-server.sh status --port 8377
scripts/local-preview-server.sh stop --port 8377
```

- A file preview copies only the requested file to a private root. Restart to refresh the copy. Directory previews serve that directory at `/`.
- The detached server records PID and process identity under `${XDG_STATE_HOME:-$HOME/.local/state}/local-preview-server/`. Restart and stop affect only a verified helper process. Unrecognized state is preserved for manual inspection.
- Check `STATUS=ok`, `LISTENER_VERIFY=ok` and `LOCAL_VERIFY=ok`. Use the actual `PORT` in `T3_TARGET` and `STOP_COMMAND`. A busy `REQUESTED_PORT` can cause a fallback to a different port.
- The helper reports `LOCAL_URL`, `PREFERRED_URL`, optional `LAN_URL`, `ROOT`, `TARGET`, `BIND_ADDR`, `SESSION`, `PROCESS_MODE` and `LOG`. Keep private diagnostics local.
