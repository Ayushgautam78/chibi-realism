"""Rig + animation core shared by every character (build() here is a plain classic stickman; character.py is the
chibi character).  Expressive 3D stickman, built from an empty-joint hierarchy (no armature: every joint rotates in its parent's
world-aligned frame, so poses are plain (rx, ry, rz) degrees).
Facing -Y.  +rx on a hanging limb swings it BACK, -rx swings it FORWARD.  Character's left is +X:
left arm sideways out = sh_L ry negative; right arm out = sh_R ry positive.
Face: brows (raise/tilt), eyes (blink/wide/gaze), mouth shape keys: smile, open, oh, frown, grin."""
import math
import bpy, bmesh
from mathutils import Vector, Matrix, Euler

S = 1.0          # overall scale factor (figure is ~0.25 m tall at S=1)
R_LIMB = 0.0048
HEAD_R = 0.031
BROW_UP = 20          # brow height on the head (degrees above the face centre)
JOINTS = ["root", "hips", "chest", "neck", "head", "sh_L", "el_L", "sh_R", "el_R", "hip_L", "kn_L", "hip_R", "kn_R",
          "eye_L", "eye_R", "brow_L", "brow_R"]


def _mat(name, col, rough, coat=0.0, emit=None):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough
    for k in ("Coat Weight", "Coat"):
        if k in b.inputs:
            b.inputs[k].default_value = coat; break
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = 1.0
    return m


def _link(ob, coll):
    coll.objects.link(ob); return ob


def _empty(name, coll, parent=None, loc=(0, 0, 0)):
    e = _link(bpy.data.objects.new(name, None), coll); e.empty_display_size = 0.01
    e.parent = parent; e.location = loc; e.rotation_mode = "XYZ"
    return e


def _mesh_from_bm(name, bm, coll, mat, parent, smooth=True):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = smooth
    ob = _link(bpy.data.objects.new(name, me), coll); ob.data.materials.append(mat); ob.parent = parent
    return ob


def _capsule(name, coll, mat, parent, length, r, down=True):
    """tube from the parent joint origin along -Z (down=True) or +Z, with round caps (joint spheres hide seams)"""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, segments=20, radius1=r, radius2=r, depth=length)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, -length / 2 if down else length / 2))
    for z in (0, -length if down else length):
        s = bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=r)
        bmesh.ops.translate(bm, verts=s["verts"], vec=(0, 0, z))
    return _mesh_from_bm(name, bm, coll, mat, parent)


def _sphere(name, coll, mat, parent, r, loc=(0, 0, 0), scale=(1, 1, 1), seg=40):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=r)
    ob = _mesh_from_bm(name, bm, coll, mat, parent); ob.location = loc; ob.scale = scale
    return ob


def _on_head(u, v, out=0.0):
    """face-plane coords (u right-of-viewer = +X, v up) -> point on the head sphere surface (facing -Y)"""
    R = HEAD_R + out
    y = -math.sqrt(max(R * R - u * u - v * v, 1e-9))
    return Vector((u, y, v))


MOUTH_N = 18
MOUTH_V0 = -0.0105                       # mouth centre height on the face


def _mouth_shape(kind):
    """returns (upper, lower) v-offsets at MOUTH_N u-samples across width w"""
    shapes = {   # w, upper(t), lower(t) with t in [-1, 1]
        "basis": (0.0072, lambda t: 0.0006 - 0.0016 * (1 - t * t), lambda t: -0.0006 - 0.0016 * (1 - t * t)),
        "smile": (0.0105, lambda t: 0.0008 + 0.0042 * t * t - 0.0042, lambda t: -0.0008 + 0.0042 * t * t - 0.0050),
        "open":  (0.0080, lambda t: 0.0020 * math.sqrt(1 - t * t), lambda t: -0.0075 * math.sqrt(1 - t * t)),
        "oh":    (0.0045, lambda t: 0.0040 * math.sqrt(1 - t * t), lambda t: -0.0055 * math.sqrt(1 - t * t)),
        "frown": (0.0090, lambda t: 0.0006 - 0.0035 * t * t + 0.0010, lambda t: -0.0006 - 0.0035 * t * t + 0.0010),
        "grin":  (0.0118, lambda t: 0.0010 + 0.0030 * t * t - 0.0030, lambda t: 0.0010 + 0.0030 * t * t - 0.0030 - 0.0085 * (1 - t * t) ** 0.7),
    }
    w, up, lo = shapes[kind]
    ts = [-1 + 2 * i / (MOUTH_N - 1) for i in range(MOUTH_N)]
    return [(t * w, up(t), lo(t)) for t in ts]


def _mouth(coll, mat, head):
    def verts(kind):
        pts = []
        for u, a, b in _mouth_shape(kind):
            for v in (a, b):
                pts.append(_on_head(u, MOUTH_V0 + v, 0.00035))
        return pts
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in verts("basis")]
    for i in range(MOUTH_N - 1):
        bm.faces.new((vs[2 * i], vs[2 * i + 2], vs[2 * i + 3], vs[2 * i + 1]))
    ob = _mesh_from_bm("mouth", bm, coll, mat, head)
    ob.shape_key_add(name="Basis")
    for k in ("smile", "open", "oh", "frown", "grin"):
        sk = ob.shape_key_add(name=k)
        for i, p in enumerate(verts(k)):
            sk.data[i].co = p
    return ob


def _brow(name, coll, mat, parent):
    """small arched bar; its pivot empty sits at the brow centre on the head surface"""
    bm = bmesh.new()
    n = 10; w = 0.0064; r = 0.00135
    prev = None
    pts = [Vector((-w + 2 * w * i / (n - 1), 0, 0.0016 * (1 - ((i / (n - 1)) * 2 - 1) ** 2))) for i in range(n)]
    for p in pts:
        s = bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=r)
        bmesh.ops.translate(bm, verts=s["verts"], vec=p)
    # bridge with short cylinders
    for a, b in zip(pts, pts[1:]):
        d = b - a
        c = bmesh.ops.create_cone(bm, cap_ends=False, segments=10, radius1=r, radius2=r, depth=d.length)
        rot = d.to_track_quat("Z", "Y").to_matrix().to_4x4()
        bmesh.ops.transform(bm, verts=c["verts"], matrix=Matrix.Translation((a + b) / 2) @ rot)
    return _mesh_from_bm(name, bm, coll, mat, parent)


def build(name="stick", coll=None, loc=(0, 0, 0), heading=0.0):
    """returns dict of joint empties + 'mouth' object; root at the feet"""
    coll = coll or bpy.context.scene.collection
    body = _mat("stick_body", (0.018, 0.018, 0.02), 0.38, coat=0.35)
    skin = _mat("stick_head", (0.93, 0.90, 0.84), 0.42, coat=0.25)
    ink = _mat("stick_ink", (0.006, 0.006, 0.007), 0.12, coat=1.0)
    mouthm = _mat("stick_mouth", (0.10, 0.012, 0.015), 0.5)
    J = {}
    J["root"] = _empty(name, coll, None, loc); J["root"].rotation_euler.z = heading
    thigh, shin = 0.056, 0.054; leg = thigh + shin + R_LIMB
    J["hips"] = _empty(f"{name}_hips", coll, J["root"], (0, 0, leg)); J["hips"]["z0"] = leg
    J["chest"] = _empty(f"{name}_chest", coll, J["hips"], (0, 0, 0))       # spine pivots at the hips
    spine = 0.068
    _capsule(f"{name}_spine", coll, body, J["chest"], spine, R_LIMB * 1.15, down=False)
    J["neck"] = _empty(f"{name}_neck", coll, J["chest"], (0, 0, spine))
    J["head"] = _empty(f"{name}_head", coll, J["neck"], (0, 0, 0))
    _capsule(f"{name}_neckbar", coll, body, J["head"], 0.012, R_LIMB, down=False)
    hc = Vector((0, 0, 0.012 + HEAD_R * 0.92))
    headball = _sphere(f"{name}_headball", coll, skin, J["head"], HEAD_R, loc=hc, seg=64)
    face = _empty(f"{name}_face", coll, J["head"], hc)                    # face features live around the head centre
    for side, sx in (("L", 1), ("R", -1)):
        piv = _empty(f"{name}_eye_{side}", coll, face)
        piv.rotation_euler = (math.radians(-12), 0, math.radians(sx * 21))   # place on sphere: up 12 deg, out 21 deg
        _sphere(f"{name}_eyeball_{side}", coll, ink, piv, 1.0, loc=(0, -HEAD_R + 0.0012, 0), scale=(0.0044, 0.0022, 0.0062), seg=24)
        J["eye_" + side] = piv
        bp = _empty(f"{name}_brow_{side}", coll, face)
        bp.rotation_euler = (math.radians(-28), 0, math.radians(sx * 22))
        b = _brow(f"{name}_browbar_{side}", coll, ink, bp); b.location = (0, -HEAD_R - 0.0003, 0)
        J["brow_" + side] = bp
    J["mouth"] = _mouth(coll, mouthm, face)
    # arms (shoulders at the top of the spine)
    upper, fore = 0.046, 0.044
    for side, sx in (("L", 1), ("R", -1)):
        sh = _empty(f"{name}_sh_{side}", coll, J["chest"], (sx * 0.004, 0, spine - 0.006))
        _capsule(f"{name}_upperarm_{side}", coll, body, sh, upper, R_LIMB)
        el = _empty(f"{name}_el_{side}", coll, sh, (0, 0, -upper))
        _capsule(f"{name}_forearm_{side}", coll, body, el, fore, R_LIMB)
        _sphere(f"{name}_hand_{side}", coll, body, el, R_LIMB * 1.55, loc=(0, 0, -fore))
        J["sh_" + side], J["el_" + side] = sh, el
        hp = _empty(f"{name}_hip_{side}", coll, J["hips"], (sx * 0.006, 0, 0))
        _capsule(f"{name}_thigh_{side}", coll, body, hp, thigh, R_LIMB * 1.1)
        kn = _empty(f"{name}_kn_{side}", coll, hp, (0, 0, -thigh))
        _capsule(f"{name}_shin_{side}", coll, body, kn, shin, R_LIMB * 1.1)
        ft = _sphere(f"{name}_foot_{side}", coll, body, kn, 1.0, loc=(0, -0.006, -shin - R_LIMB * 0.2), scale=(0.0062, 0.0115, 0.0042))
        J["hip_" + side], J["kn_" + side] = hp, kn
    # rest pose: arms slightly away from body
    J["sh_L"].rotation_euler.y = math.radians(-8); J["sh_R"].rotation_euler.y = math.radians(8)
    return J


# ---------------------------------------------------------------- animation
class Anim:
    """keyframe helper: pose(frame, {joint: (rx, ry, rz)}), face(frame, ...), with smooth Bezier keys"""

    def __init__(self, J, fps=30):
        self.J, self.fps = J, fps

    def f(self, t):
        return t * self.fps + 1

    def rot(self, frame, joint, deg):
        ob = self.J[joint]
        ob.rotation_euler = [math.radians(d) for d in deg]
        ob.keyframe_insert("rotation_euler", frame=frame)

    def pose(self, t, P):
        fr = self.f(t)
        for j, d in P.items():
            if j == "loc":
                self.J["root"].location = d; self.J["root"].keyframe_insert("location", frame=fr)
            elif j == "heading":
                self.J["root"].rotation_euler.z = math.radians(d); self.J["root"].keyframe_insert("rotation_euler", index=2, frame=fr)
            elif j == "bob":
                self.J["hips"].location.z = self.J["hips"]["z0"] + d; self.J["hips"].keyframe_insert("location", index=2, frame=fr)
            else:
                self.rot(fr, j, d)

    def face(self, t, smile=None, open=None, oh=None, frown=None, grin=None, brow=None, brow_tilt=None, eyes=None, gaze=None):
        """brow: raise in degrees (+ = up); brow_tilt: + = worried (inner up), - = angry; eyes: open scale (1 normal,
        0.1 shut, 1.3 wide); gaze: (dx, dy) degrees eye shift"""
        fr = self.f(t)
        keys = self.J["mouth"].data.shape_keys.key_blocks
        mouth = (("smile", smile), ("open", open), ("oh", oh), ("frown", frown), ("grin", grin))
        if any(v is not None for _, v in mouth):           # a mouth change keys every shape (unset ones -> 0)
            for k, v in mouth:
                keys[k].value = v or 0.0; keys[k].keyframe_insert("value", frame=fr)
        for side, sx in (("L", 1), ("R", -1)):
            if brow is not None or brow_tilt is not None:
                b = self.J["brow_" + side]
                if brow is not None:
                    b.rotation_euler.x = math.radians(-BROW_UP - brow)
                if brow_tilt is not None:
                    b.rotation_euler.y = math.radians(-sx * brow_tilt)
                b.keyframe_insert("rotation_euler", frame=fr)
            e = self.J["eye_" + side]
            if gaze is not None:
                e.rotation_euler.x = math.radians(-12 - gaze[1]); e.rotation_euler.z = math.radians(sx * 21 + gaze[0])
                e.keyframe_insert("rotation_euler", frame=fr)
            if eyes is not None:
                ball = e.children[0]; ball.scale.z = 0.0062 * eyes; ball.keyframe_insert("scale", index=2, frame=fr)

    def blink(self, t):
        self.face(t - 0.06, eyes=1.0); self.face(t, eyes=0.08); self.face(t + 0.07, eyes=1.0)

    def walk(self, t0, p0, p1, step=0.34, stride=0.036, arms=True, bob=0.0035):
        """walk from p0 to p1 (x, y, z ground) starting at t0; returns the end time. Eases in/out.
        Sizes are for the tiny stickman; for the chibi character use step=0.42, stride=0.26, bob=0.02."""
        p0, p1 = Vector(p0), Vector(p1)
        d = (p1 - p0); dist = d.length
        heading = math.degrees(math.atan2(d.x, -d.y))          # facing -Y at heading 0
        n = max(2, round(dist / stride))
        T = n * step
        self.pose(t0, {"loc": tuple(p0), "heading": heading})
        q = 8                                                   # keys per step
        for i in range(n * q + 1):
            k = i / q; t = t0 + k * step
            s = _ease(k / n, 1 / n)
            ph = 2 * math.pi * k / 2                            # one full cycle per two steps
            sw = math.sin(ph)
            amp = min(1, k * 1.5, (n - k) * 1.5)                # ramp the swing in and out
            P = {"loc": tuple(p0 + d * s),
                 "hip_L": (-26 * sw * amp, 0, 0), "hip_R": (26 * sw * amp, 0, 0),
                 "kn_L": (max(0, math.sin(ph + 1.2)) * 42 * amp + 4, 0, 0),
                 "kn_R": (max(0, math.sin(ph + 1.2 + math.pi)) * 42 * amp + 4, 0, 0),
                 "bob": (abs(math.cos(ph)) - 0.43) * bob * amp,
                 "hips": (-4 * amp, 0, 4 * sw * amp), "chest": (-3 * amp, 0, -6 * sw * amp)}
            if arms:
                P.update({"sh_L": (24 * sw * amp, -8, 0), "sh_R": (-24 * sw * amp, 8, 0),
                          "el_L": (-18 - 10 * max(0, -sw) * amp, 0, 0), "el_R": (-18 - 10 * max(0, sw) * amp, 0, 0)})
            self.pose(t, P)
        return t0 + T


def _ease(u, a):
    """trapezoid velocity: accelerate over the first fraction a, cruise, decelerate over the last a"""
    a = min(a, 0.5); c = 1 / (1 - a)
    if u < a:
        return c * u * u / (2 * a)
    if u > 1 - a:
        return 1 - c * (1 - u) ** 2 / (2 * a)
    return c * (u - a / 2)


def finish():
    """make every fcurve smooth (auto-clamped Bezier)"""
    for ob in bpy.data.objects:
        for owner in (ob, getattr(ob.data, "shape_keys", None) if ob.data else None):
            ad = owner.animation_data if owner else None
            if not ad or not ad.action:
                continue
            for fc in _fcurves(ad):
                for kp in fc.keyframe_points:
                    kp.interpolation = "BEZIER"; kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
                fc.update()


def _fcurves(ad):
    act = ad.action
    if hasattr(act, "fcurves") and len(getattr(act, "fcurves", [])):
        return list(act.fcurves)
    out = []                                            # Blender 5 layered actions
    for layer in getattr(act, "layers", []):
        for strip in layer.strips:
            for cb in strip.channelbags:
                out.extend(cb.fcurves)
    return out


