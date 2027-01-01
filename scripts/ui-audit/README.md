# Local UI audit entry point

Use a trusted full checkout of frontend-niche-skills v0.2.0 or later. The default is `~/projects/frontend-niche-skills`. Set `FRONTEND_NICHE_DIR` only to another trusted checkout because this wrapper runs its code.

Follow `tools/ui-audit/README.md` there to install dependencies, browsers and run the full suite. This directory has no dependencies. Here `npm test` runs the load smoke test. For a disposable public-safe loopback page run:

```sh
UI_BROWSERS=chromium,firefox,webkit UI_READY_TEXT='Runs' npm run audit -- http://127.0.0.1:3000/
```

Apply the review-loop UI review guidance before proposing a change. Never use private or authenticated pages. Keep application interactions in the project's own tests.
