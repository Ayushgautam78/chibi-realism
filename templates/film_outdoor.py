"""Starter film.py for an OUTDOOR short (copy into a project folder and edit).
Hill station by default; swap the set line for outdoor.street(sc) or outdoor.forest(sc).
Needs:  python <skill>/scripts/fetch.py preset character hill_station
Stills: blender -b --factory-startup -P film.py -- out/stills 34 1,60,120      (look checks, low res)
Full:   python <skill>/scripts/render_film.py --pct 67 --name my_short       (resumable)"""
import sys, os, math
sys.path[:0] = [os.environ.get("CHIBI_SCRIPTS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")),
                os.path.dirname(os.path.abspath(__file__))]
import bpy
import rig as SM, character as C, scene_setup as SS, outdoor
from timing import FPS, LAST_FRAME, END, WORDS, W

argv = sys.argv[sys.argv.index("--") + 1:]
out = argv[0]; pct = int(argv[1]) if len(argv) > 1 else 67
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc = bpy.context.scene
SS.setup(sc, pct=pct, samples=48, fps=FPS)
sc.render.motion_blur_position = "START"               # no blur streak across hard cuts
sc.view_settings.exposure = -0.3                       # daylight HDRIs are bright; indoor night sets use 0.0

# ---------------------------------------------------------------- set + cast
outdoor.hill_station(sc, hdri_rot=0)                   # turn hdri_rot until the big mountains sit behind the railing (+Y)
J = C.build("guy", loc=(0, -2.0, 0), heading=0)        # stands on the flat terrace, facing the camera (-Y)
A = C.Anim(J, fps=FPS)
cam, tgt = SS.camera(sc, fstop=5.6)

# ---------------------------------------------------------------- performance (times in seconds; with narration,
# cue big moves on words: t = W("mountains") ...)
A.face(0.0, smile=0.6, brow=6, eyes=1.0, gaze=(0, 0))
A.pose(0.0, {"head": (0, 0, 25)}); A.pose(0.8, {"head": (0, 0, -20)}); A.pose(1.5, {"head": (0, 0, 0)})   # looks around
A.blink(1.2)
t = A.walk(1.6, (0, -2.0, 0), (0.4, 3.6, 0), step=0.42, stride=0.26, bob=0.02)                               # walks to the railing
A.pose(t + 0.1, {"heading": 180, "head": (-10, 0, 0)}); A.face(t + 0.1, oh=0.6, brow=14, eyes=1.25)           # takes in the view
A.pose(t + 1.4, {"heading": 0})                                                                               # turns back to us
A.face(t + 1.5, grin=1.0, brow=10, eyes=1.0)
A.pose(t + 1.6, {"sh_R": (-25, 165, 0), "el_R": (-20, 0, -25)})
for i in range(1, 7):                                                                                         # waves
    A.pose(t + 1.6 + i * 0.17, {"el_R": (-20, 0, -25 + (40 if i % 2 else 0))})
for i in range(int(END / 0.9) + 2):                                                                           # breathing
    A.pose(i * 0.9, {"bob": 0.0}); A.pose(i * 0.9 + 0.45, {"bob": 0.006})
SM.finish()

# ---------------------------------------------------------------- cameras: (time, position, look-at, lens); a cut = two keys one frame apart
SHOTS = [
    (0.0, (1.2, -7.5, 1.3), (0, -2, 1.0), 40),          # wide: him on the terrace, valley + mountains behind
    (1.55, (1.0, -6.5, 1.2), (0, -1, 1.0), 40),
    (1.6, (-2.2, -0.5, 1.4), (0.4, 6, 1.6), 30),          # cut: over his shoulder as he walks toward the view
    (t + 0.05, (-1.4, 1.6, 1.5), (0.4, 12, 2.5), 28),
    (t + 0.1, (0.6, 7.0, 1.25), (0.4, 3.6, 1.05), 50),    # cut: reverse angle, his face with the mountains behind us
    (END, (0.5, 6.2, 1.25), (0.4, 3.6, 1.05), 55),
]
for i, (tt, pos, look, lens) in enumerate(SHOTS):
    SS.key_cam(cam, tgt, tt, pos, look, lens=lens, fps=FPS)
for ob in (cam, tgt, cam.data):
    for fc in SM._fcurves(ob.animation_data):
        for k, kp in enumerate(fc.keyframe_points):
            # a key followed by another within 0.1 s is a cut: hold it (CONSTANT) so the camera jumps, no swoosh
            nxt = fc.keyframe_points[k + 1].co.x if k + 1 < len(fc.keyframe_points) else 1e9
            kp.interpolation = "CONSTANT" if nxt - kp.co.x <= 0.1 * FPS else "BEZIER"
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
