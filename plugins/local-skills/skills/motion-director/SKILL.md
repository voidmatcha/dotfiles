---
name: motion-director
description: Design, render and critique original motion graphics, kinetic typography, product teasers and continuous camera moves from a brief or reference. Use for 모션그래픽, 제품 런칭 영상, 키네틱 타이포 and short motion reels.
---

# Motion director

Start with the one change a viewer should remember. Infer a sensible duration, aspect, language and sound policy from the brief. Preserve requested media, engine and deliverables. Use original or cleared assets. Prefer silent drafts.

## Spoken audio

For narration or dialogue, default to Gemini 3.8 Flash TTS with [the local runner](scripts/gemini-tts.py). Respect silent briefs and explicit voice choices. Send only cleared scripts to the hosted API. Use the personal Bitwarden binding in a personal Git context. Never include keys in prompts, files or logs.

Run `gemini-tts take.wav "First line" "Reply"` or use the bundled Python script directly. Lines alternate Fola and Rami. For direction, pipe a JSON array on stdin with no line arguments, for example `[{"speaker":"A","text":"So what did this company do before?","style":"new hire, asking carefully"},{"speaker":"B","text":"Nobody has handed that over yet.","style":"deadpan"}]`. Each turn can override voice consistently per speaker.

Generate a two-person exchange together. For new work, time cuts to the performance. For locked motion, adjust pauses before retiming speech. Check pronunciation, speaker changes, gaps and sync. Keep the original take. If Gemini is unavailable, label any offline Supertonic draft explicitly.

## Choose the story

For product videos and shorts, select a [story mode](references/story.md) before styling. Use Product Demo, Problem Reveal, Cinematic Showcase, Absurd Comedy or Meta Reveal. Keep the proof distinct from fictional staging.

## Choose the workflow

Default new code-driven product films to React and Remotion with the [production and scene QA workflow](references/remotion.md). Respect a requested engine or existing project. Keep the storyboard and motion ideas from the selected treatment, translating them to frame-driven React components. Retain the HTML workflow for existing canvas cuts and explicit HTML requests.

Choose the treatment from the story. For a Barty-Bart request without a named style, use the brief to select one.

- [Default](references/explainer-default/guide.md) for a 45–90s product walkthrough with quiet UI close-ups.
- [Engaging](../explainer-engaging/SKILL.md) for a 10–30s continuous take following one object.
- [High energy](../explainer-high-energy/SKILL.md) for a 12–20s beat-locked teaser with kinetic type.

Use the selected skill's motion helpers. Use its renderer only when it owns the timeline. Keep palette and type specific to the product unless the user wants the original treatment. For React compositions, reusable templates or an existing Remotion project, load the installed remotion-best-practices skill and its relevant references. Keep Remotion animation frame-driven. The external skill can be installed separately with bash scripts/install-remotion-skill.sh from the dotfiles root. Project runtime dependencies are separate.

When the film includes product UI, use the installed impeccable skill when available to review hierarchy, typography and contrast in representative stills. Preserve the actual interface in captured footage. Separate illustrative examples from measured results, show the scope of each number and hold any install command long enough to read.

## Coordinate animation tools

Pick one time source and one exporter per film. Treat the Barty-Bart skills as alternative treatments. Load only the tool references needed by the shot. A request for a launch film alone does not require a 3D scene.

- For staged tweens read [GSAP core](references/gsap-core/guide.md) and [timelines](references/gsap-timeline/guide.md). Keep the timeline paused for offline capture.
- For depth, camera moves or material lighting read [Three.js fundamentals](../threejs-fundamentals/SKILL.md). Add [Three.js animation](../threejs-animation/SKILL.md) for clips or rigs. Keep animation loops for interactive playback only.
- For clay, plush, fur or other soft 3D characters read [Blender film](../blender-film/SKILL.md). Stay with Three.js for PS1 and toon looks or quick iteration.
- For Remotion use @remotion/gsap useGsapTimeline only for supported DOM and SVG tweens. Avoid callback state, plugin-driven scrolling and plain object targets in that hook. Use the composition frame and fps for numeric state, with the installed Remotion 3D guidance for ThreeCanvas. Prefer frame-derived props. For existing HyperFrames projects use its seek adapters. Let the host render and export. Never start a second renderer on the same canvas.
- For standalone HTML use the project's absolute seek time in seconds. When combining GSAP and Three.js, bundle [seek-scene.mjs](scripts/seek-scene.mjs) with the project. Assign its returned function to window.draw or window.seek as required by the chosen renderer. Supply a paused GSAP timeline, optional Three.js mixers, a renderer, scene and camera. Set up assets and lights once before capture.

Give each property one writer. For example, tween a parent group's position and let the mixer animate the child's bones. Avoid frame deltas, wall clocks, autoplay, independent requestAnimationFrame loops and callback-driven state during export. Test a late frame, an earlier frame, then the late frame again. Verify the two late frames match and the earlier frame differs during visible motion. Check clip looping and end poses separately.

## Separate motion from art direction

When revising a film whose rhythm works, preserve the shot map, cue times, easing, transitions and audio sync. Treat a motion reference such as Barty-Bart as a source of movement. Choose its visual styling only when the brief calls for it.

Before animation or a visual revision, define shared type styles, grid and color roles using the [film design system and continuity review](references/art-direction.md). Apply the [scale and proportion review](references/proportion.md) to reading holds and emphasis peaks. Review all shots together before final export. For a design-only revision, follow the motion preservation checks in that guide. For new Remotion films, include the full-frame spacing scan described in [scene QA](references/remotion.md).

Before animating, compare a product shot, the densest proof frame and the end card. Derive a palette from an identifiable product detail. Give background, text, emphasis and status colors distinct jobs. Keep captured UI and code values faithful. If an accent overwhelms the footage, try a quieter field and reserve the accent for the action. Check contrast on both light and dark shots.

Choose type for the actual copy and script. Try one family at different weights first. Add a second face for a clear role such as fixed-width code. Test casing, spacing and line breaks in motion, including descenders at the mask edge. Recalculate text anchors, cursor positions and transition geometry when metrics change.

For multiple products, put their keyframes side by side with names hidden. If only the hue distinguishes them, revisit the type, composition or recurring shape. For revisions compare matching timestamps with the previous cut and verify the original product claims and beat timing survived.

## Composition

Design one striking still first. Choose a material, a recurring silhouette and a type scale tied to the product. Compose for the smallest intended screen. Check the silhouette in grayscale. Test the longest line using measured glyph widths and reserve margin for overshoot. Treat each word as part of the composition. Avoid generic dashboard chrome, unrelated decorative particles and serial centered title cards.

If given a reference, sample the frames before, at and after cuts at full size. Record timing, focal point, size, direction, depth and easing. Transfer the motion principles to original artwork.

## Compare three directions before final rendering

For a new visual direction, create three low-cost drafts of the actual product. Keep copy, footage, canvas, proof and cue times fixed. Give each draft a different layout, type scale and visual motif. Use a shared scene function with three explicit design configurations or three existing cuts. Skip alternatives when the user has already locked a direction.

Pick the product action, densest proof and end card at settled timestamps. Copy the scripts folder and package files as described below. Run this example with the actual beat times and three local inputs.

    node scripts/directions.mjs board.png 2,8,14 A.html B.html C.html

Columns are A/B/C, rows are the three times in seconds. Use trusted self-contained canvas pages exposing draw(t) or seek(t), or rendered videos including Remotion drafts. The board samples the drafts you design. Check it at phone size, compare readability and brand fit, then choose and explain the best treatment. Continue unless the user asked to select first.

## Direct the eye

Pick a route and write down the beats with times, action, handoff and reading hold before building.

- **Impact teaser** — reveal the problem in the first second. Use a rhythmic grid with contrasting durations. For a 15s example, compress three quick accents into 0–3s, show one unmistakable product action at 3–8s, pay it off with a scale reversal at 8–12s, resolve to the mark and hold. Let a glyph, edge or opening become the next scene's geometry. Change scale while preserving its screen position at the join.
- **Continuous take** — follow one object through stages in a shared world. Plan camera anchors backwards from the final composition. Slow the camera before the viewer needs to read. Use occlusion to hide changes of scale. Tie parallax to distance.
- **Product proof** — show an input, action and result in legible close-up. Let the cursor anticipate the action and the UI react a few frames later. Demonstrate one real benefit per shot.

Build tension with a short opposite movement, accelerate through the change, then give the eye time to catch up. Use overshoot only for elastic materials. Offset secondary motion by 2–5 frames at 30 fps. For a match cut, align tangent, speed and center on both sides. Keep blur local to moving shapes. Check the final mark holds long enough to read.

## Produce and verify

Use the project's renderer where available. For a portable silent HTML film use an inline canvas, local assets and a deterministic window.draw(t) in seconds. Reset transforms, alpha and clipping on each call. Seed procedural detail and derive state from absolute time so scrubbing works. Avoid wall clocks and network dependencies.

For the bundled file-based renderer, embed trusted stills as data URLs and await image decoding before drawing. Export a still from the first image-backed beat before the full encode. A local file can display yet taint the canvas and prevent export.

For draw-based silent films the bundled renderer requires Node, Chrome and FFmpeg. Copy package.json, package-lock.json and scripts/render.mjs into a project working directory preserving the scripts folder. Run npm ci there to install playwright-core outside the skill cache. From that working directory run

    node scripts/render.mjs /absolute/film.html /absolute/out.mp4 15 60 1920 1080
    node scripts/render.mjs /absolute/film.html /absolute/check.png 15 60 1920 1080 4.25

Arguments after output are duration, fps, width, height and optional still time. The page supplies a canvas at that intrinsic size. Use trusted local films only.

Render a draft, inspect individual hero frames and transition boundaries, then review movement at playback speed when available. Fix the most visible break and recheck. Verify duration, cadence, dimensions, blank frames and readability. Report what was actually reviewed. Deliver editable source with the render and note any missing assets or checks.


For each MP4 run the following with the intended seconds, frames per second, dimensions and sound or silent.

    python3 scripts/verify.py output.mp4 15 60 1920x1080 silent

Inspect flagged frame numbers and nearby frames. Flat wipes and held titles can be intentional. Check text clipping, contrast, content accuracy and audio sync by eye and ear where available. Report gaps separately from automated checks.
