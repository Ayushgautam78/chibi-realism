"""Worked example: the 30 s "Claude Code + Blender" short (indoor room set, seated acting, an animated laptop screen).
Render:   python <skill>/scripts/render_film.py --pct 67 --name claude_blender_short      (CHIBI_FPS=20)
Stills:   blender -b --factory-startup -P film.py -- out/stills 34 40,140,228      (only when no other render runs)
Resumable: existing frames are kept (use_overwrite off), so re-running continues where it stopped."""
import sys, os, math
sys.path[:0] = [os.environ.get("CHIBI_SCRIPTS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts")),
                os.path.dirname(os.path.abspath(__file__))]
import bpy
import room, rig as SM, character as toon, scene_setup as SS
from timing import W, FPS, LAST_FRAME, frame
from shots import SHOTS, EV

argv = sys.argv[sys.argv.index("--") + 1:]
out = argv[0]; pct = int(argv[1]) if len(argv) > 1 else 67
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc = bpy.context.scene
SS.setup(sc, pct=pct, samples=48, fps=FPS)
sc.render.motion_blur_position = "START"          # shutter opens on the frame: no blur streak across a cut
room.build(sc, screen_dir=os.path.join(os.getcwd(), "screen"))
J = toon.build("guy", loc=(0, room.SEAT_Y, 0.2))
A = toon.Anim(J, fps=FPS)
cam, tgt = SS.camera(sc, fstop=4)
S = dict(SHOTS)
Z = room.DESK_Z

# ------------------------------------------------------------------ poses
TYPE = {"chest": (8, 0, 0), "head": (14, 0, 0), "sh_L": (-58, -6, 0), "sh_R": (-58, 6, 0), "el_L": (-42, 0, 0), "el_R": (-42, 0, 0)}
REST = {"chest": (0, 0, 0), "head": (0, 0, 0), "sh_L": (-30, -8, 0), "sh_R": (-30, 8, 0), "el_L": (-50, 0, 0), "el_R": (-50, 0, 0), "hips": (-4, 0, 0)}
FOLD = {"sh_L": (-50, -5, 0), "sh_R": (-50, 5, 0), "el_L": (-80, 0, -60), "el_R": (-80, 0, 60), "chest": (-6, 0, 0), "hips": (-8, 0, 0)}
SHRUG = {"sh_L": (-20, -62, 0), "sh_R": (-20, 62, 0), "el_L": (-105, 0, -20), "el_R": (-105, 0, 20), "head": (0, 14, 0), "chest": (-2, 0, 0), "hips": (-4, 0, 0)}
PRESENT = {"sh_L": (-35, -55, 0), "sh_R": (-35, 55, 0), "el_L": (-60, 0, -35), "el_R": (-60, 0, 35), "chest": (-4, 0, 0), "head": (-4, 0, 0)}
RELAX = {"sh_L": (-10, -140, 0), "sh_R": (-10, 140, 0), "el_L": (90, 0, 100), "el_R": (90, 0, -100), "chest": (-14, 0, 0), "hips": (-14, 0, 0), "head": (-12, 0, 0)}


def typing(t0, t1, base=TYPE, rate=0.11):
    """alternating key taps between t0 and t1"""
    toon.sit(A, t0, base); t = t0; i = 0
    while t < t1:
        s = 1 if i % 2 else -1
        A.pose(t, {"el_L": (base["el_L"][0] - 8 * s, 0, 0), "el_R": (base["el_R"][0] + 8 * s, 0, 0)}); t += rate; i += 1
    A.pose(t1, {"el_L": base["el_L"], "el_R": base["el_R"]})


def nod(t, amt=10):
    A.pose(t, {"head": (amt, 0, 0)}); A.pose(t + 0.16, {"head": (-2, 0, 0)}); A.pose(t + 0.3, {"head": (2, 0, 0)})


# hook 0 - 3.93: types, notices the camera, waves, smug head-shake, shrug
typing(0.0, 0.7)
A.face(0, smile=0.15, brow=-3, brow_tilt=-5, eyes=0.85, gaze=(0, -12))
A.pose(0.8, {"head": (-4, 0, 6), "chest": (2, 0, 0), "el_L": (-50, 0, 0), "el_R": (-48, 0, 0)})
A.face(0.75, oh=0.7, brow=16, eyes=1.25, gaze=(0, 0))
A.blink(1.05)
A.face(1.25, grin=1.0, brow=10, eyes=0.95)
A.pose(1.25, {"head": (0, 6, 0), "sh_R": (-25, 165, 0), "el_R": (-20, 0, -25), "sh_L": (-55, -8, 0), "el_L": (-45, 0, 0)})
for i in range(1, 6):
    A.pose(1.25 + i * 0.16, {"el_R": (-20, 0, -25 + (40 if i % 2 else 0))})
A.pose(2.3, {**FOLD, "head": (-4, -8, 0)}); A.face(2.3, smile=0.85, brow=4, brow_tilt=-8, eyes=0.8, gaze=(6, 0))
for i, rz in enumerate((14, -14, 11, -7, 0)):
    A.pose(2.42 + i * 0.12, {"head": (-4, -8, rz)})
A.pose(3.05, SHRUG); A.face(3.05, oh=0.35, smile=0.4, brow=16, brow_tilt=5, eyes=1.15)
A.face(3.55, grin=0.9, brow=10, eyes=1.0)

# room 3.93 - 9.96: presents the room, pats the desk, points at the lamp, at the camera, little seated dance
t = S["room"]
A.pose(t + 0.35, PRESENT); A.face(t + 0.3, smile=0.9, brow=8, eyes=1.05, gaze=(0, 0))
A.pose(t + 1.6, {**PRESENT, "head": (0, 0, 18)}); A.pose(t + 2.2, {**PRESENT, "head": (0, 0, -15)})
td = W("desk")
pat = {"sh_L": (-62, -10, 0), "sh_R": (-62, 10, 0), "el_L": (-20, 0, 0), "el_R": (-20, 0, 0), "chest": (10, 0, 0), "head": (16, 0, 0)}
A.pose(td - 0.25, {**pat, "el_L": (-50, 0, 0), "el_R": (-50, 0, 0)}); A.pose(td, pat)
A.pose(td + 0.12, {**pat, "el_L": (-40, 0, 0), "el_R": (-40, 0, 0)}); A.pose(td + 0.24, pat)
tl = W("lights")
A.pose(tl - 0.1, {"sh_L": (-150, -35, 0), "el_L": (-10, 0, 0), "sh_R": (-30, 8, 0), "el_R": (-50, 0, 0), "chest": (-6, 0, 10), "head": (-22, 0, 25)})
A.face(tl - 0.1, oh=0.5, brow=14, eyes=1.2, gaze=(14, 14))
tc = W("camera")
A.pose(tc, {"sh_L": (-30, -8, 0), "el_L": (-50, 0, 0), "sh_R": (-95, 10, 0), "el_R": (-5, 0, 0), "chest": (4, 0, 0), "head": (0, 0, 0)})
A.face(tc, grin=0.8, brow=10, eyes=1.0, gaze=(0, 0))
ts = W("every")
for i in range(6):                                          # seated groove on "every step he takes"
    s = 1 if i % 2 else -1
    A.pose(ts + i * 0.18, {"sh_L": (-40, -20, 0), "sh_R": (-40, 20, 0), "el_L": (-90, 0, 0), "el_R": (-90, 0, 0),
                           "chest": (0, 6 * s, 0), "head": (0, -8 * s, 0), "hips": (-4, 0, 0), "bob": 0.012 if i % 2 else 0.0})
A.face(ts, grin=1.0, brow=12, eyes=0.95)
# lamp flicker on "the lights"
lamp = bpy.data.objects["lamp_key"].data
for tt, e in ((tl - 0.35, 35), (tl - 0.25, 0), (tl - 0.12, 30), (tl - 0.05, 0), (tl + 0.1, 45), (tl + 0.5, 35)):
    lamp.energy = e; lamp.keyframe_insert("energy", frame=A.f(tt))

# trick 9.96 - 12.76: leans in, conspiratorial whisper, raises his hand on "two"
t = S["trick"]
A.pose(t + 0.05, {**REST, "chest": (14, 0, 0), "head": (6, 0, -6), "sh_R": (-40, 40, 0), "el_R": (-120, 0, -30)})
A.face(t + 0.05, smile=0.7, brow=6, brow_tilt=-10, eyes=0.75, gaze=(-12, 0))
A.face(W("trick") + 0.05, smile=0.9, brow=14, eyes=1.0, gaze=(0, 0))
A.pose(W("two"), {"sh_R": (-30, 120, 0), "el_R": (-60, 0, -40), "head": (2, 0, 0), "chest": (10, 0, 0)})
A.pose(W("repositories"), {"sh_R": (-30, 125, 0), "el_R": (-55, 0, -30)})

# repo1 12.76 - 17.64: types "install this", pastes, sends; watches; nods at "Done"
t = S["repo1"]
typing(t + 0.05, EV["p1_paste"] - 0.05)
A.face(t + 0.05, smile=0.3, brow=2, eyes=0.95, gaze=(0, -14))
A.pose(EV["p1_send"] - 0.05, {"el_R": (-60, 0, 0)}); A.pose(EV["p1_send"], {"el_R": (-38, 0, 0)})   # hits Enter
toon.sit(A, EV["p1_send"] + 0.35, {**REST, "chest": (6, 0, 0), "head": (10, 0, 0)})
nod(EV["r1_done"]); A.face(EV["r1_done"], smile=0.8, brow=10, eyes=1.05, gaze=(0, -12))

# repo2 17.64 - 22.93: second link, then nods along with each item
t = S["repo2"]
typing(t + 0.1, EV["p2_paste"] - 0.05)
A.pose(EV["p2_send"] - 0.05, {"el_R": (-60, 0, 0)}); A.pose(EV["p2_send"], {"el_R": (-38, 0, 0)})
toon.sit(A, EV["p2_send"] + 0.3, {**REST, "chest": (6, 0, 0), "head": (10, 0, 0)})
for i in range(4):
    nod(EV[f"chip{i}"], 8)
A.face(EV["chip3"], grin=0.9, brow=12, eyes=1.0, gaze=(0, -10))

# oneline 22.93 - 24.98: types the one line, presses Enter with a flourish
t = S["oneline"]
typing(t + 0.12, EV["p3_send"] - 0.25, rate=0.09)
A.face(t + 0.1, smile=0.4, brow=0, brow_tilt=-6, eyes=0.85, gaze=(0, -16))
A.pose(EV["p3_send"] - 0.22, {"sh_R": (-80, 20, 0), "el_R": (-90, 0, 0)}); A.pose(EV["p3_send"], {"sh_R": (-58, 6, 0), "el_R": (-38, 0, 0)})

# leanback 24.98 - 26.70: hands behind his head, eyes closed, content
t = S["leanback"]
toon.sit(A, t + 0.45, RELAX); A.face(t + 0.4, smile=0.9, brow=6, eyes=0.12)
A.pose(t + 1.4, {"head": (-14, 0, 6)})

# render 26.70 - 28.03: sits up to watch the bar
t = S["render"]
toon.sit(A, t + 0.05, {**REST, "chest": (10, 0, 0), "head": (12, 0, 0)}); A.face(t + 0.05, oh=0.4, brow=12, eyes=1.15, gaze=(0, -12))

# finale 28.03 - end: grins and waves to camera
t = S["finale"]
A.face(t + 0.05, grin=1.0, brow=12, eyes=1.0, gaze=(0, 0))
A.pose(t + 0.1, {"head": (0, 6, 0), "chest": (0, 0, 0), "sh_R": (-25, 160, 0), "el_R": (-20, 0, -25), "sh_L": (-40, -8, 0), "el_L": (-50, 0, 0), "hips": (-4, 0, 0)})
for i in range(1, 9):
    A.pose(t + 0.1 + i * 0.17, {"el_R": (-20, 0, -25 + (40 if i % 2 else 0))})
# blinks + breathing everywhere
for tb in (1.9, 5.2, 7.9, 11.3, 14.2, 16.8, 19.0, 22.2, 24.0, 27.2, 29.0):
    A.blink(tb)
toon.sit(A, 0)                                         # legs stay seated all film
for i in range(int(LAST_FRAME / FPS / 0.9) + 2):
    A.pose(i * 0.9, {"bob": 0.0}); A.pose(i * 0.9 + 0.45, {"bob": 0.004})
SM.finish()

# ------------------------------------------------------------------ cameras (cut = constant key at the shot's last frame)
HEAD = (0, room.SEAT_Y, 1.3)
SCREEN = (0.0, 0.0, 0.93)
CAMS = {   # shot: (pos0, look0, pos1, look1, lens)
    "hook":     ((0.22, -1.25, 1.32), (-0.02, room.SEAT_Y - 0.1, 1.2), (0.09, -0.98, 1.33), (0, room.SEAT_Y, 1.2), 40),
    "room":     ((1.05, -1.75, 1.6), (0, 0.35, 1.05), (-0.75, -1.7, 1.45), (0, 0.35, 1.05), 26),
    "trick":    ((0.06, -0.78, 1.33), (0, room.SEAT_Y - 0.12, 1.21), (0.03, -0.64, 1.31), (0, room.SEAT_Y - 0.12, 1.2), 45),   # he leans in: aim lower
    "repo1":    ((-0.62, 0.72, 1.26), SCREEN, (-0.52, 0.62, 1.21), SCREEN, 50),
    "repo2":    ((-0.47, 0.88, 1.42), SCREEN, (-0.42, 0.8, 1.38), SCREEN, 46),   # high, left of his head
    "oneline":  ((-0.34, 0.5, 1.12), (0, 0.02, 0.92), (-0.3, 0.45, 1.1), (0, 0.02, 0.92), 42),
    "leanback": ((-0.15, -1.3, 1.25), (0, room.SEAT_Y, 1.2), (-0.06, -1.15, 1.28), (0, room.SEAT_Y, 1.22), 40),
    "render":   ((-0.42, 0.58, 1.12), SCREEN, (-0.36, 0.5, 1.09), SCREEN, 45),
    "finale":   ((0.05, -0.95, 1.33), (0, room.SEAT_Y, 1.22), (0.03, -0.8, 1.34), (0, room.SEAT_Y, 1.24), 42),
}
ends = [t for _, t in SHOTS[1:]] + [LAST_FRAME / FPS + 0.05]
for (sid, t0), t1 in zip(SHOTS, ends):
    p0, l0, p1, l1, lens = CAMS[sid]
    SS.key_cam(cam, tgt, t0, p0, l0, lens=lens, fps=FPS)
    SS.key_cam(cam, tgt, t1 - 1.0 / FPS, p1, l1, lens=lens, fps=FPS)
for ob in (cam, tgt, cam.data):
    for fc in SM._fcurves(ob.animation_data):
        kps = fc.keyframe_points
        for i, kp in enumerate(kps):
            # odd keys end a shot: hold until the next shot's key (hard cut); within a shot: smooth ease
            kp.interpolation = "CONSTANT" if i % 2 == 1 else "BEZIER"
            kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"

sc.frame_start, sc.frame_end = 1, LAST_FRAME
sc.render.use_overwrite = False; sc.render.use_placeholder = True
if len(argv) > 2:
    for f in map(int, argv[2].split(",")):
        sc.frame_set(f); sc.render.filepath = os.path.join(out, f"s_{f:04d}.png"); bpy.ops.render.render(write_still=True)
else:
    cool = float(os.environ.get("COOLDOWN", "0"))
    if cool:
        import time
        bpy.app.handlers.render_post.append(lambda *a: time.sleep(cool))
    sc.render.filepath = os.path.join(out, "f_")
    bpy.ops.render.render(animation=True)
