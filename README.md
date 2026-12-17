# Ascii Flower Bouquet

A spinning 3D flower bouquet that runs right in your terminal. Daisies, tulips, a paper wrap with a ribbon, baby's breath, sparkles, and floating hearts. All drawn with text characters.

Saw it on TikTok? This is the code.

<p align="center">
  <img src="screenshot.png" alt="bouquet3d running in a terminal" width="600">
</p>

## Run it

You just need Python 3. No packages to install.

```bash
git clone https://github.com/YOUR_USERNAME/bouquet3d.git
cd bouquet3d
python3 bouquet3d.py
```

On Windows use `python bouquet3d.py` instead.

Press `Ctrl+C` to stop it.

## Tips

- Make your terminal window big, or zoom out a bit (`Ctrl -` / `Cmd -`). More space means a smoother looking bouquet.
- Use a terminal that supports 256 colors. Most do: macOS Terminal, iTerm2, Windows Terminal, VS Code, and pretty much anything on Linux.
- If the hearts show up as weird boxes, switch your terminal font to something with good Unicode support.

## Make it yours

Open `bouquet3d.py` and change the values at the top:

| Setting | What it does |
| --- | --- |
| `MESSAGE` | The text under the bouquet. Put their name in here. |
| `SPIN_SPEED` | How fast it spins |
| `TILT` | How much you look down at it |
| `CAM_DIST` | Lower number = more dramatic perspective |
| `NUM_HEARTS` | How many hearts float in the background |
| `FPS` | Frame rate |

You can also swap the color lists (`PINK`, `RED`, `PURPLE`, etc.) to change the flowers. They're 256-color terminal codes.

## How it works

Every part of the bouquet is a set of 3D points. Each frame the points get rotated, projected onto the screen with perspective, and shaded based on a light direction. A depth buffer makes sure the closest thing wins each character spot. The flower heads are drawn as flat shapes that always face you so the petals stay readable while it spins.

---

Follow me on TikTok [@alishsharma](https://www.tiktok.com/@alishsharma) for more terminal stuff.

## Almost — reaching hands

Run `python3 tie.py` (it needs numpy: `pip install numpy`). It fills your
terminal and animates until you press `Ctrl+C`: the two hands reach for each
other and drift apart, never quite touching. Each arm glides in and rises or
lowers, the wrist follows a moment later, and every finger bends at all three
of its joints, each joint easing and settling on its own, so the curled
fingers fold and unfurl like real ones. At the closest point the index finger
lifts, stretches and trembles toward the other hand. The left bracelet is
cream and light green beads and the right one black and dark green, each bead
drawn on its own with a round outline, shading and a highlight. Between them
hangs a thick, twisted green cord that sways with the hands, glowing with soft
light and drifting specks, while a shimmer swings along it like a pendulum and
each bracelet glows as it arrives. Make the window big or zoom out for the most
detail. It needs a terminal with true color (Windows Terminal, VS Code, iTerm2
and most Linux terminals). Redirect the output to a file to get a plain ASCII
still; set `TIE_WIDTH` to pick its width.

How it works: every frame, the photo `hands.png` is bent into the new pose and
turned into ASCII from scratch. That's why the motion is continuous instead of
jumping a column at a time. Each character cell is matched against the real
shapes of the characters, so finger outlines, knuckle creases and arm hair
become the strokes that follow them, and the light falls off from white gold
to black. A curled finger can pass over its neighbour, so each finger's bend is
worked out separately and the right one shows. The beads are drawn straight
into the character grid, each in a contact shadow on the wrist.

To change the motion (speed, how far the hands draw back, the finger curl, the
bead colors, the thread), edit the settings at the top of `tie_template.py` and run
`python make_tie.py` (needs Pillow and numpy) to rebuild `tie.py`. The settings
also sit at the top of `tie.py` itself if you only want to experiment.
