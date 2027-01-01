# Layout stability

Compare the same route, data and scroll position under matching viewport, cache and network conditions. Observe narrow and wide loads with delayed data or fonts. Reserve space for late content and check whether the active control moves under the pointer.

Use the project's performance budget. The optional local runner uses a laboratory mobile CLS limit of 0.1 and reports three measurements and their median verdict. This is a regression signal, not a field percentile. Compare both revisions and inspect individual values. Investigate outliers before attributing changes.

For a regression, use the performance guide selected by [UI review](ui-review.md) for attribution. Separately exercise input-driven changes and focus restoration. Record the moving element, trigger and affected widths.
