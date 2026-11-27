"""No-render self-test: builds sets + a character inside Blender and checks the rig moves.  Takes seconds.
  blender -b --factory-startup -P <skill>/scripts/selftest.py -- room|hill_station|street|forest|character"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import rig as SM, character as C, scene_setup as SS

which = sys.argv[sys.argv.index("--") + 1:] or ["character"]
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc = bpy.context.scene
SS.setup(sc, pct=25, samples=8, fps=24)
for w in which:
    if w == "room":
        import room; room.build(sc)
    elif w in ("hill_station", "street", "forest"):
        import outdoor; getattr(outdoor, w)(sc)
J = C.build("guy", loc=(0, 0, 0))
A = C.Anim(J, fps=24)
A.pose(0, {"sh_R": (0, 8, 0)}); A.pose(1, {"sh_R": (-25, 165, 0)}); A.face(1, grin=1, brow=10, eyes=1.0, gaze=(5, 5))
t = A.walk(1.2, (0, 0, 0), (0, 2, 0), step=0.42, stride=0.26, bob=0.02)
SM.finish()
sc.frame_set(1); z0 = J["el_R"].matrix_world.translation.z
sc.frame_set(25); z1 = J["el_R"].matrix_world.translation.z
sc.frame_set(int(t * 24)); y_end = J["root"].location.y
assert z1 > z0 + 0.1, f"wave pose did not raise the arm ({z0:.2f} -> {z1:.2f})"
assert abs(y_end - 2) < 0.05, f"walk did not arrive ({y_end:.2f})"
n = len([o for o in bpy.data.objects if o.type == "MESH"])
print(f"SELFTEST OK: {which} built, {n} meshes, arm raised {z0:.2f}->{z1:.2f} m, walked to y={y_end:.2f}")
