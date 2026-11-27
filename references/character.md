# Characters

## Building one

```python
import rig as SM, character as C
J = C.build("guy", loc=(0, -2, 0), heading=0,               # feet at loc, facing -Y when heading=0 (degrees)
            top=(1.0, 0.52, 0.1), pants=(0.55, 0.7, 1.0),    # tints over real knit / denim textures
            hair=(0.045, 0.024, 0.014), skin_tone=(0.86, 0.62, 0.48))
A = C.Anim(J, fps=FPS)
```

Give every character a unique name (it prefixes materials).  Size: ~1.2 m standing, head radius 0.15 m, hips at
0.51 m.  Seated on a chair: `loc=(x, y, 0.2)` and call `C.sit(A, t, {...})` (thighs forward, knees bent).
`rig.build()` is a plain classic stickman (0.25 m) if the user wants one; it uses the same animation API.

What makes him read as "real": eyeballs with iris/pupil/wet coat and skin lids, ~260 strand-clump hairs over a cap,
subsurface skin with pore bump and blush, lips/teeth/tongue decals, knit hoodie with ribbed cuffs, metal aglets.
Keep it.  Don't add ink outlines (they read as cartoon) and don't use flat colours.

## Joints and pose conventions

Joints: `root hips chest neck head sh_L el_L sh_R el_R hip_L kn_L hip_R kn_R` (+ face: `eye_*`, `lid_*`, `brow_*`).
Every joint is an empty rotated in its parent's frame, values in degrees `(rx, ry, rz)`:

- Facing -Y.  Character's **left is +X**.
- Hanging limb: **-rx swings it forward**, +rx back.  Elbow `el_* rx` negative bends the forearm forward/up.
- Arm sideways out/up: `sh_L ry` **negative**, `sh_R ry` **positive** (±90 horizontal, ±160 straight up).
- `chest`/`hips` rx + leans forward; rz turns the torso; `head` (rx nod, ry tilt, rz turn).
- Special keys in `A.pose`: `"loc"` (root position), `"heading"` (degrees), `"bob"` (hip height offset, metres).

`A.pose(t, {joint: (rx, ry, rz), ...})` keys only the joints you give; poses ease (auto-clamped Bezier).
Call `SM.finish()` after all keys.  Hold a pose by keying it again later; a move takes 0.2-0.5 s.

## Face

```python
A.face(t, smile=.8, open=0, oh=0, frown=0, grin=0,   # mouth shapes (keys all five when any is given)
       brow=10,          # raise in degrees (+ up, - down)
       brow_tilt=-8,     # + worried (inner ends up), - angry/smug
       eyes=1.0,         # lid openness: 1 normal, 1.25 wide, 0.8 relaxed, 0.1 closed
       gaze=(x, y))      # eyeball rotation in degrees: + right(his left), + up
A.blink(t)
```

Keep `eyes` at 0.95-1.05 on smiles: lower looks sleepy.  Blink every 2-4 s and right after big head moves.

## Pose library (seated / standing)

```python
TYPE  = {"chest": (8,0,0), "head": (14,0,0), "sh_L": (-58,-6,0), "sh_R": (-58,6,0), "el_L": (-42,0,0), "el_R": (-42,0,0)}
REST  = {"chest": (0,0,0), "head": (0,0,0), "sh_L": (-30,-8,0), "sh_R": (-30,8,0), "el_L": (-50,0,0), "el_R": (-50,0,0)}
FOLD  = {"sh_L": (-50,-5,0), "sh_R": (-50,5,0), "el_L": (-80,0,-60), "el_R": (-80,0,60), "chest": (-6,0,0)}   # arms folded
SHRUG = {"sh_L": (-20,-62,0), "sh_R": (-20,62,0), "el_L": (-105,0,-20), "el_R": (-105,0,20), "head": (0,14,0)}
PRESENT = {"sh_L": (-35,-55,0), "sh_R": (-35,55,0), "el_L": (-60,0,-35), "el_R": (-60,0,35)}               # "look at this"
WAVE_UP = {"sh_R": (-25,165,0), "el_R": (-20,0,-25)}       # then alternate el_R rz -25 / +15 every 0.17 s
POINT_FWD = {"sh_R": (-95,10,0), "el_R": (-5,0,0)}          # at the camera
POINT_UP_LEFT = {"sh_L": (-150,-35,0), "el_L": (-10,0,0)}
RELAX_BACK = {"sh_L": (-10,-140,0), "sh_R": (-10,140,0), "el_L": (90,0,100), "el_R": (90,0,-100), "chest": (-14,0,0), "hips": (-14,0,0)}
```

Hands behind the head is hard with this rig (it tangled in tests); use RELAX_BACK.  Always look-check a new pose
from the front *and* the side before using it.

## Walking

`t_end = A.walk(t0, (x0, y0, z), (x1, y1, z), step=0.42, stride=0.26, bob=0.02)` turns to face the direction,
eases in and out, swings arms.  On terrain use `z = outdoor.ground_height(x, y)` (the action pad is flat at 0).
Turn afterwards with `A.pose(t, {"heading": deg})` (0 faces the camera side -Y, 180 faces away).

## Acting that reads

- Something physical on every narrated line: typing, presenting, pointing at what is named, nodding on each listed
  item, a lean-in for a secret, a shrug, a lean-back to finish.
- Anticipate: a small opposite move 0.1-0.2 s before a big one (pull the hand back before pressing Enter).
- Overlap: head leads, body follows 0.1 s later; add a little settle after big moves.
- Breathing (`bob` ±0.004 every 0.9 s) and blinks keep him alive during holds.
- Fast moves (head shakes, waves) blur at low fps - that's fine; jerky snaps from missing in-between keys are not.
