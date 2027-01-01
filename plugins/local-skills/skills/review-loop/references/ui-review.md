# UI review by task

Use only the sections relevant to the change. Respect existing product conventions and the project's test runner. A review request alone authorizes no edits.

- **Design or redesign** — With design or impeccable, identify the primary task, the information needed for the decision and one existing interaction to preserve. Use [design decisions](design-decisions.md) for reusable corrections.
- **Operational screens** — Follow one real task from navigation through the table or form to a result. Check whether units, status, ordering and primary actions are legible together. Keep meaningful density. Question decoration only when it displaces information, obscures hierarchy or invents data.
- **Comparison** — Pin the dataset, role, filters, sort, selection, scroll, viewport, zoom and theme. Capture the same state before and after. Check narrow, intermediate and wide layouts where responsive behavior changes. Report any mismatched conditions.
- **Interaction or E2E** — With e2e-reviewer, select [data and recovery cases](ui-stress-cases.md). Confirm visible feedback and independently observable state after the action. Check keyboard focus and recovery.
- **Loading, motion or geometry** — Use [layout stability](layout-stability.md) for delayed content, fonts, transitions or shifting controls.

## Check published guidelines

For a design, redesign or UI review where a layout, filter, list, form, keyboard or status choice is in doubt, find the problem on the rendered screen first. Then open only the guideline that covers it. Product conventions win over outside guidance.

| Question | Source to read |
|---|---|
| Filters, search, status, empty or loading states | IBM Carbon: `https://raw.githubusercontent.com/carbon-design-system/carbon-website/main/src/pages/patterns/<name>/index.mdx` with `filtering`, `search-pattern`, `status-indicator-pattern`, `empty-states-pattern` or `loading-pattern` |
| Dense admin consoles: tables, property filters, split panels, unsaved changes | AWS Cloudscape: find the page in `https://cloudscape.design/llms.txt`, then open its `index.html.md` link |
| Form validation and error messages | GOV.UK [validation](https://design-system.service.gov.uk/patterns/validation/) and [error message](https://design-system.service.gov.uk/components/error-message/) |
| Keys and focus for a custom widget | W3C APG: `https://www.w3.org/WAI/ARIA/apg/patterns/<name>/` with `combobox`, `tabs`, `dialog-modal` or `menu-button` |
| Lists, split views, color | Apple HIG: `https://developer.apple.com/tutorials/data/design/human-interface-guidelines/<name>.json` with `lists-and-tables`, `split-views` or `color`. Extract the text under `primaryContentSections`; the rest of the JSON is mostly metadata |
| Width breakpoints | Android [window size classes](https://developer.android.com/develop/ui/compose/layouts/adaptive/use-window-size-classes) |
| Chips and other Material components | `https://m3.material.io/components/<name>/guidelines`. It needs a JavaScript browser because a plain fetch returns no guidance |

Quote or link the rule actually read and keep its strength, so a suggestion is not reported as a requirement. When sources disagree, follow the product or its platform and do not mix them. If a source does not open, say so and do not cite it from memory. Tie each guideline-based change to an observed problem, then check the result on the rendered screen at the affected widths.

## Optional local check

For a running, public-safe loopback test page use the dotfiles checkout's `scripts/ui-audit` directory. Read its README for prerequisites and limits. Run `npm run audit -- http://127.0.0.1:PORT/path` only when appropriate. Use the project's existing checks for authenticated pages and custom interactions. Never feed sensitive pages into this runner.

## Select a specialist after a finding

Use the runner's `guidance` with the observed screen data. Resolve only named guides in the trusted frontend-niche-skills checkout (`FRONTEND_NICHE_DIR` or `~/projects/frontend-niche-skills`, under `skills/<name>/SKILL.md`). For ambiguous symptoms start with `frontend-report-triage`. For clear failures read the relevant specialist directly. Keep at most three follow-ups. If unavailable, continue with local evidence and disclose the gap. Do not install the pack globally.

Use `a11y-contract-testing` for rendered names and state, `semantic-markup-contracts` for headings and landmarks, and `core-web-vitals-performance-contracts` for failed shift budgets. With an observed dialog focus issue use `overlay-focus-scroll-contracts`. A stale view alone does not establish a cache fault. Keep incomplete checks separate and rerun the original trigger and control after fixes.

Report a reproducible trigger, user impact and smallest correction per finding. Separate observed failures, manual checks and untested states. An aesthetic preference alone does not block a change.
