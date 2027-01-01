# Data, state and recovery

Pair a normal fixture with the smallest valid input that could break the changed behavior. Use stable local fixtures and the product's actual limits.

| Trigger | Check |
| --- | --- |
| Long unbroken name, translated label or one-character name | Controls stay reachable. Full values remain discoverable. Distinguish intended table scrolling from page overflow. |
| Zero, large count, missing value or long unit | Precision and units survive. Unknown and zero remain distinct. |
| Empty dataset or filter with zero matches | Explain the state and offer the correct next action. Clearing the filter restores expected rows. |
| Slow response, error, retry or out-of-order completion | No duplicate submission or stale result. Preserve edits and restore usable focus. |

If long translations alone break layout, use `i18n-copy-and-layout`. For grid-specific failures use `large-list-data-grid-contracts`. Resolve these via [UI review](ui-review.md).

For a changed action, verify the rendered outcome and one independent signal such as a request payload, persisted record after reload or regenerated query. Exercise undo or retry where supported. A matching screenshot alone cannot establish persistence. Avoid live side effects. Record which assertions fail on the original defect and pass on the control.
