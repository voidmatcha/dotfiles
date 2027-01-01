# Scale, proportion and visual balance

Start with one question for each readable hold. What must viewers read first, and what detail must they still be able to verify? Label the primary element, supporting evidence and context. For each composition and delivery format, measure at least the densest hold and the largest emphasis. Compare with an approved frame of the same role. Record both dimensions as well as their ratio.

## Choosing a reference

- [IBM type scale](https://www.ibm.com/design/language/typography/type-scale/) links type size and leading. [Utopia](https://utopia.fyi/type/calculator/) lets designers choose scales for different widths. Choose a few steps for the film and map roles to them. A step between adjacent sizes does not specify a universal title-to-code multiplier.
- [USWDS typography](https://designsystem.digital.gov/components/typography/) suggests 1–1.35 line height for short headings and at least 1.5 for long text, with more space above a heading than below. These are web starting points. Check actual glyphs, punctuation and scripts on screen.
- [Material choreography](https://m1.material.io/motion/choreography.html) shows how one shared element can carry focus through a transition. [Fluent motion](https://fluent2.microsoft.design/motion) uses order of animation to establish priority. [IBM animation](https://www.ibm.com/design/language/animation/overview/) distinguishes productive and expressive motion. In an explanatory sequence, let a changing value lead while the evidence stays readable. Check the approach, peak and landing separately.

## Review the composition

1. **Readable holds.** Compare title versus supporting copy and data versus label. Estimate apparent type size at the smallest intended player width using font size × displayed content width / source width. Inspect a downscaled frame for code punctuation, Korean glyphs and small labels. When reshaping lettering, compare counters and gaps between strokes before compression, at the tightest pose and after landing in the downscaled encode. If strokes merge, adjust their weight or placement while preserving the intended silhouette. A good ratio can still hide two undersized elements.
2. **Graphic and label.** Compare text extent to the relevant graphic. For text inside a dial, allow for ticks and the widest changing digits. For text below it, judge competing emphasis and alignment. A full-width layout box can be much wider than its text. Use a tight wrapper or a DOM Range on settled text and inspect the rendered result. For icons beside text, compare the visible mark with the cap height and baseline.
3. **Grouping.** Compare the space within a group with the gap to the next idea. Check the occupied area and remaining whitespace on both sides. Test the longest line and largest number. A single oversized figure can be intentional if the next thing to read remains obvious.
4. **Animation.** Keep full-frame collision and edge checks. Evaluate role proportions on settled holds. During an intentional zoom or overshoot, compare the peak to the hold, explain the emphasis and check recovery before the next reading beat. Preserve approved timing and trajectories in design-only revisions.
5. **Decision.** Log the frame, roles, dimensions, intended focus, preview size and keep or revise decision. Use project-specific ranges when justified. Do not infer a universal pass band from one example. Fix the smallest offending style and repeat checks at the same frames.

## Optional measurements in Remotion QA

Add a ratios array to a selected check in motion.json. Use existing data-qa names. This illustrative range belongs to a hypothetical approved reference.

```json
{"frame":120,"ratios":[
  {"pair":["heading","code"],"metric":"fontSize","range":[2,3]},
  {"pair":["timer","dial"],"metric":"width"},
  {"pair":["hero","caption"],"metric":"fontSize","range":[2,3],"intent":"Emphasize the final saving"}
]}
```

Run node qa.mjs --self-test as described in [scene QA](remotion.md). Each ratio log reports the first value divided by the second. fontSize uses computed CSS pixels on the selected element. width and height use transformed bounding boxes. Target actual text runs for mixed styles. Parent scaling, clipped descendants and glyph ink can change perceived size. Inspect encoded frames separately.

A missing or hidden target or malformed range fails measurement. A value outside a range reports review, or emphasis when an intent is supplied. Both require a visual decision. No range gives measured, and a value inside a range gives within. Only a successful measurement is counted as a frame check. A passing exit code does not approve the design.
