---
name: blender-film
description: Build and render 3D films, loops and still images in headless Blender from Python, with clay, claymation or plush fur looks and stop-motion timing. Use for 블렌더, 점토 애니메이션, 인형 느낌 3D, 3D 썸네일, and clay or plush characters and props in vertical, wide or square formats. For PS1, toon or interactive browser 3D use threejs-fundamentals.
license: MIT
metadata:
  dotfiles.provenance.upstream: https://github.com/HaktanSaglam/blender-game-style-skills
  dotfiles.provenance.mode: adapted
  dotfiles.provenance.local-changes: "Kept the clay bump and fur settings. Added animated parts, shape keys, fur masks, lighting and a resumable pose renderer."
---

# Blender film

Write the whole film or still as Python and run Blender without a window. No MCP server or add-on is needed. Blender comes from the Brewfile. Check it with `blender --version`. The kit was tested on 5.3.1 with Metal on an M1 Pro.

## Pick the engine first

- Clay, plush, fur, soft light or squashy characters: Blender.
- PS1, toon, interactive or very fast iteration: Three.js.

The kit covers clay, felt and fur. It has no photoreal metal or glass, model import, rigs or physics. Write those per project with Blender's own API and check them on a still first.

The look does not make a weak idea work. Settle the script and timing with small stills before a full render. Prefer an idea that needs the material, such as a clay animal pulling off its own weight.

## Build

Copy [clay_kit.py](scripts/clay_kit.py) from this skill folder into the film folder and import it there. Keep the film's own characters and shots in `film.py`.

```python
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import clay_kit as k
k.start('clay')                                   # or 'plush'
skin = k.material('skin', k.rgb('E8974A'))
root = k.empty((0, 0, 0))                         # squash from the ground, not the centre
body = k.blob('body', (0, 0, 1), (1, .9, 1), skin, root)
k.blob('floor', (0, 0, -.2), (9, 9, .2), k.material('floor', k.rgb('8CC7A1')))
k.studio(); aim = k.camera()
HIT = 1.0                                         # seconds, on a rendered pose
def pose(i):
    t = i / 12
    root.scale.z = 1 - .3 * k.spring(t, HIT)
    aim((0, -10, 2.7), (0, 0, 1.6), 84)
k.render(pose, range(24), sys.argv[sys.argv.index('--') + 1], size=(720, 1280))
```

    blender -b --factory-startup -noaudio -P film.py -- /absolute/frames

- Make every pose a pure function of its index. Any frame can then be checked or rerun alone, and a stopped render resumes.
- Use 12 poses a second and duplicate them to 24 or 60 fps at encode. Put impacts exactly on a pose. A spring that peaks between poses hides the squash.
- Bake sizes into the mesh with `blob` and animate object scale only for squash. Bumps and hair then keep one scale.
- Use shape keys for cheeks and bellies. Round the falloff, since a narrow Gaussian makes a pointed bulge.
- Mask fur around the eyes, nose and mouth with `bare`, or the face disappears.
- Cute proportions: head as wide as the body, large low eyes set far apart with two highlights, short limbs, tiny mouth close to the nose.
- When there is narration, generate it first and take cut times from its caption timestamps.

## Choose the format

Pass the frame size to `k.render` and set the lens to match.

| Output | Final `size` | Draft `size` |
|---|---|---|
| Vertical short | `(1080, 1920)` | `(270, 480)` |
| Wide video or thumbnail | `(1920, 1080)` | `(480, 270)` |
| Square post | `(1080, 1080)` | `(270, 270)` |

- The lens sets the horizontal view. A vertical framing crops the top and bottom when it turns wide, so shorten the lens or move the camera back. To keep the same height, multiply the lens by the old width/height ratio over the new one. An 84 mm shot at 9:16 becomes about 27 mm at 16:9 and 47 mm at 1:1. Reframe each shot instead of cropping the video. Wide shots also show the edge of a small floor, so make it larger.
- For one image, render one pose with `range(1)` and more samples. Skip the encode.
- For a loop, make the pose after the last one equal pose 0. Drive motion with whole sine cycles, since `spring` does not return to its start.
- Render time grows with length. Split a long film into shots with their own pose ranges and reuse finished frames.

## Render

1. Render one still per shot at the draft size and 8 samples. Put them on one contact sheet and look at it.
2. Fix shape, framing and exposure. Time one frame at final size before starting the whole film.
3. For clay pass `engine='BLENDER_EEVEE'` to `k.render`. On the same frames it looked almost the same as Cycles and took less than half the time. Plush needs Cycles for real hair. Render at the final size when the measured time allows it, otherwise at two thirds of it.
4. Render in the background. Avoid mixing it with other heavy jobs, since the time per pose can rise several times over.
5. Encode with BT.709 tags, then check every shot, each impact frame, the duration and the sound.

The example is vertical. Use the chosen final size in `scale`. Without sound drop the second input, `-c:a`, `-b:a` and `-shortest`.

```bash
ffmpeg -framerate 12 -i frames/p%04d.png -i mix.wav \
  -vf "scale=1080:1920:flags=lanczos,fps=24,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p" \
  -c:v libx264 -crf 16 -colorspace bt709 -color_primaries bt709 -color_trc bt709 -c:a aac -b:a 192k -shortest out.mp4
```

State the rendered size when the delivered file is upscaled.

## Known traps

- The first GPU render after installing Blender compiles shaders. It took over 5 minutes once, then about 10 seconds a pose. Do not read that as a hang.
- White fur turns grey with few light bounces. Plush uses 10 and a trace of emission. More emission makes it glow.
- The Standard view transform clips easily. Lower the key light before changing the colours.
- Lights close to the wall leave a hot spot. Limit their spread or remove them.
- Large clay displacement looks like rock. Keep it under a tenth of the part's radius.
- Plush takes several times longer than clay. Use it for one or two characters.

Run only Blender files and Python from trusted sources. Both can execute code. Record the licence of any downloaded model.
