# Product films in React

1. Start with product evidence. Trace each claim to a current source. Mark illustrative workflows and verify the real behavior separately. Keep recordings or components editable. Preserve user-provided assets and show only cleared content.
2. Define one ordered shot list. Record the action, its proof, reading hold and handoff. Derive frame numbers from beats or seconds once. Check that adjacent shots vary in framing and scale. Carry a button, shape or movement across a cut where it explains the next shot.
3. Use the installed remotion-best-practices creation and rendering references. Keep Remotion packages on matching versions. Share a frame-driven React scene between the composition and the checks. Copy scripts/motion.tsx for optional beat conversion, masked titles and wipes. Pass the actual fps and tempo to beat and tune animation lengths in frames.
4. Apply the [film design system](art-direction.md) to shared React styles. Produce three design studies using the same product, proof and end frames. Compare type, shape, focal point and line lengths at small size. Choose a coherent direction. Inspect the first full draft and transition boundaries. Check that titles, actions and zooms land in order. Keep product actions legible, including the instant before and after a click.
5. Review a contact sheet of every scene for consistent typography and visual continuity. For design-only revisions compare the original and revised motion at matching frames. Run the checks below, render with the composition ID and inspect the encoded output. Compare the same frames with any supplied baseline. Review font fidelity, contrast, pacing and audio separately. Correct issues in the source and repeat affected checks.

## Test the actual React scene

Copy scripts/qa.mjs to a trusted project with playwright-core and Chrome. Bundle a local qa.html page using the same scene, assets, dimensions and local fonts. Expose an async window.showFrame(frame) that commits the React update, waits for fonts, data and images to settle and returns when ready. For components depending on Remotion context, seek a paused Remotion Player and wait for the requested frame. Network calls are blocked during verification.

Annotate unique elements with data-qa. Put motion.json beside qa.html and run node qa.mjs --self-test in that directory before export. For example:

```json
{
  "viewport": {"width": 1920, "height": 1080},
  "durationInFrames": 300,
  "spacing": {"selector": "[data-spacing]", "marginX": 80, "marginY": 40, "gap": 16},
  "checks": [
    {"frame": 25, "visible": ["item"]},
    {"frame": 50, "hotspot": ["cursor", "remove"]},
    {"frame": 90, "absent": ["item"], "visible": ["receipt"]},
    {"frame": 260, "separate": ["command", "prompt"]}
  ]
}
```

Frames must be ordered and unique. Hotspot tests the cursor box's top left against the target. Separate checks two bounding boxes for overlap. Negative controls deliberately break isolated DOM fixtures. These geometry checks cannot verify every pixel, CSS mask, semantic claim or the actual behavior of a depicted app. Inspect MP4 frames and run product-specific tests when needed. For the final stream use scripts/verify.py as described in SKILL.md.


## Check spacing through motion

Add data-spacing to the visible text boxes for titles, body copy, code lines and commands. Mark the outer label once, excluding nested spans, full-bleed media and intentional overlays. Give labels unique data-qa names for diagnostics. Existing projects may select their peer labels using a CSS selector instead. Keep targeted visibility checks for each important shot since the scan skips hidden and empty elements.

With spacing configured, qa.mjs seeks every frame, including transitions. It checks the selected boxes against the frame edges and requires the minimum gap on at least one axis between any pair. An empty selection across the whole film fails. Without spacing, older projects retain their sampled checks. The example uses CSS pixels at 1920×1080. Adjust margins and gaps to the composition and delivery format. Review reported frame numbers before changing limits. Run --self-test to verify edge detection and both sides of the gap threshold.

Bounding boxes cannot assess optical spacing, cropped artwork or empty space inside a text box. Review the encoded first, middle and last frames of transitions and the smallest delivery size. Keep motion indicators outside captured copy and preserve the source aspect ratio.

Use [proportion checks](proportion.md) for selected label and graphic pairs. Treat out-of-range measurements as prompts for review.
