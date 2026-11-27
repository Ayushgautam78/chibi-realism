# Cameras and rendering

## Camera

```python
import scene_setup as SS
SS.setup(sc, pct=67, samples=48, fps=FPS)          # EEVEE + ray tracing, AgX Punchy, motion blur, accurate DOF
sc.render.motion_blur_position = "START"
cam, tgt = SS.camera(sc, fstop=4)                  # camera tracks an empty; focus follows it
SS.key_cam(cam, tgt, t, position, look_at, lens=40, fps=FPS)
```

- Shots are pairs of keys (start, end) with a slow move between them (push in, drift, crane).  A **cut** is the next
  shot's first key one frame later; make the previous key CONSTANT so the camera jumps (see the templates).
- Lenses: 26-30 wide (show the world), 40 medium, 45-55 close-ups.  f/4 indoors, f/5.6 outdoors; shallow focus
  sells the miniature-real look but a still must show the face sharp.
- Variety: wide establishing -> medium action -> close-up reaction -> over-the-shoulder on what he looks at.
- Aim where the action ends up (leans move the head), and keep foreground objects (lamp arms, his own arm/head)
  out of the line of sight to what the shot is about.  Check every shot's first, middle and last frame in stills.
- Vertical 9:16: set `sc.render.resolution_x, resolution_y = 1080, 1920` after `SS.setup` and frame tighter.

## Render settings and time

- `SS.setup`: EEVEE, 48 samples, ray tracing, jittered DOF (no glow rings around in-focus edges), motion blur.
- `--pct 67` (1286x723 -> 1280x720 output) is the quality/time sweet spot on laptops; 100 % roughly doubles time.
- Measured on a Ryzen 5 laptop with integrated graphics: 15-35 s per frame (screens/close-ups fast, wide sets slow).
  A 30 s film at 20 fps (600 frames) ~ 4-5 h.  Tell the user the estimate before starting.
- Look-check stills at `pct 34`, ~5-10 s each.

## The resumable runner

`python render_film.py --pct 67 --name my_short [--autostart]` from the project folder:
- skips finished frames, deletes and redoes broken ones, retries Blender crashes up to 3 times;
- below-normal priority, 6 threads, `COOLDOWN` seconds of rest per frame (default 3) - keeps laptops from cooking;
- one render at a time (lock file); keeps Windows awake while running;
- `--autostart` (Windows) relaunches it at login until the video exists (closing its window stops it; rerun);
- writes `out/render.log`, then calls `assemble.py`.

Redo a fixed shot: patch `film.py`, delete those `out/frames/f_####.png`, run again (or let a running render's
next pass pick them up).  Progress = count of `out/frames/f_*.png` larger than 10 KB.
