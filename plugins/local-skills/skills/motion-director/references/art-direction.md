# Film design system and continuity review

## Define the system before animation

Build one small shared style map for the film. Record the intended audience, product identity and primary reading order. Try the longest headline, densest proof and final call to action together before committing to a treatment.

- Define display, heading, body, caption and code roles. Bundle family, weight, size, line height and tracking for each used role. Apply the same role across scenes. Use a limited size scale and consistent weight steps. Keep code punctuation and numbers readable at delivery size.
- Start with one primary family. Add a companion for a specific job, usually code. Compare x-height, stroke weight, numeral forms, baseline and script coverage in the real copy. Match apparent size optically. For developer tools, try a related sans and mono pair. Preserve intentional brand type and check fallback glyphs after fonts load.
- Set a common content grid, baseline rhythm, outer margins and spacing unit. Align recurring labels and commands to stable columns. Use tighter spacing within an idea and a larger gap between ideas. Preserve the typography inside captured product footage.
- Assign canvas, surface, text, muted text, accent and semantic status colors once. Keep meanings stable on inverse backgrounds. When comparing palettes hold copy, timing and layout constant.

## Review continuity

Make a chronological sheet with one readable hold per scene. Look at it at thumbnail and delivery size. Check that the same information has the same visual priority throughout. Follow the viewer's eye across each cut. Compare outgoing and incoming focus, text baselines, margins, whitespace and contrast. Inspect transition midpoints for collisions and unintended jumps. When a moving surface switches to a resting pose, step through the frames immediately before, at and after contact to catch a one-frame change in color, shadow or geometry. For an intended full exit, check the trailing edge of the entire transformed group at the first settled frame and the next hold. Compare the cleared area with a frame before entry. Distinguish brief occlusion during motion from residue that obscures the next read. Fix repeated problems in shared styles, then recheck affected frames. Report visual findings separately from geometry tests.

## Preserve approved motion

For design-only work, keep an untouched baseline. Record frame rate, duration, cue frames, shot order, easing, animated paths, masks, scroll samples, text reveal order and audio. Keep the motion code unchanged. Adjust static type metrics and anchors to fit the approved movement. Check caret, underline and pointer contact after changing fonts. If a style would require retiming or a different trajectory, choose a fitting style instead.

Compare source changes and synchronized before/after frames at the start, midpoint and end of each motion. Verify the frame count and audio stream. Identical duration alone cannot prove identical motion. Document any differences and checks that could not run.

## Design references

These are film adaptations of design-system principles. Use the sources for their respective topics and scale web measurements for the delivery format.

- [Geist](https://vercel.com/geist/typography) and [Atlassian](https://atlassian.design/foundations/typography/) for type roles, weight and mono pairings.
- [IBM Design Language](https://www.ibm.com/design/language/typography/type-scale/) and [Fluent typography](https://fluent2.microsoft.design/typography) for type scales, line height and baseline alignment.
- [BBC GEL typography](https://www.bbc.co.uk/gel/features/typography) and [Fluent motion](https://fluent2.microsoft.design/motion) for consistency across contexts and the order of attention.

## Color and spacing

Preserve the source interface and any specified brand palette. Sample a color tied to the product. Compare three treatments of the same footage and type at the same frame. Try a quiet light field, a dark field and a restrained tint from the product. Judge readability and whether the moving subject draws the eye first. Retain the strongest option across the sequence.

When the footage already contains several saturated colors, use a neutral backdrop and one accent for the surrounding graphics. Let status colors keep their meaning. Check the whole sequence as thumbnails for repeated bright wipes and abrupt temperature changes. Check text contrast against the actual changing background. Aim for at least 4.5:1 for body copy and 3:1 for large display type during readable holds.

## Reference sites

- [Happy Hues](https://www.happyhues.co/) shows color combinations in context. Compare the area covered by background, text and accents.
- [Realtime Colors](https://www.realtimecolors.com/) previews color and font combinations together. Recheck with the film’s actual type and copy locally.
- [Color Hunt](https://colorhunt.co/) offers curated palettes. Pick a starting hue and adapt its companions to the footage.
- [Radix Colors](https://www.radix-ui.com/colors) provides color scales for supporting surfaces, text and subtle dividers.
- [Curated](https://www.curated.design/) shows real sites. Compare visual hierarchy and whitespace in a similar product category.

Use public examples for inspiration. Keep project assets and private details local. No account or external tool is required.

## Optical spacing

Align headings, captions and command text to a common grid. Give related lines less space than separate ideas. Compare the left and right visual weight, including the empty area around an illustration. Keep natural font shaping and word spaces when animating type. Prefer a masked line or word for scripts with joining or complex shaping. Check ascenders, descenders and punctuation at the mask. Inspect the most open and crowded poses of moving artwork, including the path between them.
