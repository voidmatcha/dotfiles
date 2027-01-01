# UI review by task

Use only the sections relevant to the change. Respect existing product conventions and the project's test runner. A review request alone authorizes no edits.

- **Design or redesign** — With design or impeccable, identify the primary task, the information needed for the decision and one existing interaction to preserve. Use [design decisions](design-decisions.md) for reusable corrections.
- **Operational screens** — Follow one real task from navigation through the table or form to a result. Check whether units, status, ordering and primary actions are legible together. Keep meaningful density. Question decoration only when it displaces information, obscures hierarchy or invents data.
- **Comparison** — Pin the dataset, role, filters, sort, selection, scroll, viewport, zoom and theme. Capture the same state before and after. Check narrow, intermediate and wide layouts where responsive behavior changes. Report any mismatched conditions.
- **Interaction or E2E** — With e2e-reviewer, select [data and recovery cases](ui-stress-cases.md). Confirm visible feedback and independently observable state after the action. Check keyboard focus and recovery.
- **Loading, motion or geometry** — Use [layout stability](layout-stability.md) for delayed content, fonts, transitions or shifting controls.

## Optional local check

For a running, public-safe loopback test page use the dotfiles checkout's `scripts/ui-audit` directory. Read its README for prerequisites and limits. Run `npm run audit -- http://127.0.0.1:PORT/path` only when appropriate. Use the project's existing checks for authenticated pages and custom interactions. Never feed sensitive pages into this runner.

## Select a specialist after a finding

Use the runner's `guidance` with the observed screen data. Resolve only named guides in the trusted frontend-niche-skills checkout (`FRONTEND_NICHE_DIR` or `~/projects/frontend-niche-skills`, under `skills/<name>/SKILL.md`). For ambiguous symptoms start with `frontend-report-triage`. For clear failures read the relevant specialist directly. Keep at most three follow-ups. If unavailable, continue with local evidence and disclose the gap. Do not install the pack globally.

Use `a11y-contract-testing` for rendered names and state, `semantic-markup-contracts` for headings and landmarks, and `core-web-vitals-performance-contracts` for failed shift budgets. With an observed dialog focus issue use `overlay-focus-scroll-contracts`. A stale view alone does not establish a cache fault. Keep incomplete checks separate and rerun the original trigger and control after fixes.

Report a reproducible trigger, user impact and smallest correction per finding. Separate observed failures, manual checks and untested states. An aesthetic preference alone does not block a change.
