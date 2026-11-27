"""Big-head character in the reference's style (round face, hair cap, cowlick, rosy cheeks, small clothed body),
rendered for realism: real eyeballs with iris/pupil/wet cornea and moving lids, strand-clump hair, subsurface skin,
lips/teeth/tongue, four-finger hands, knit hoodie and denim textures.  Joint names and pose conventions come from rig.py (see references/character.md).
Real-world size (~1.2 m standing), faces -Y."""
import math, os
import bpy, bmesh
from mathutils import Vector, Matrix
import rig as SM
import kit

HR = 0.15                     # head radius
K = HR / SM.HEAD_R            # brows/mouth are built at stickman scale under a face empty scaled by K
RE = 0.024                    # eyeball radius
EYE_UP, EYE_OUT = 9, 21       # eye placement on the head (degrees)


def mat(name, col, rough, sss=0.0, coat=0.0, sheen=0.0, bump=0.0, bump_scale=400.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough
    for k, v in (("Subsurface Weight", sss), ("Coat Weight", coat), ("Sheen Weight", sheen)):
        if k in b.inputs:
            b.inputs[k].default_value = v
    if sss:
        b.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.2)
        b.inputs["Subsurface Scale"].default_value = 0.012
    if bump:
        nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = bump_scale; nz.inputs["Detail"].default_value = 6
        bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump; bp.inputs["Distance"].default_value = 0.002
        nt.links.new(nz.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def ellipsoid(name, coll, m, parent, size, loc=(0, 0, 0), seg=32):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    ob = SM._mesh_from_bm(name, bm, coll, m, parent); ob.location = loc
    return ob


def loft(name, coll, m, parent, rings, seg=32, cap_top=True, cap_bottom=True):
    """closed body from (z, rx, ry, y_off) rings"""
    bm = bmesh.new(); loops = []
    for z, rx, ry, yo in rings:
        loops.append([bm.verts.new((rx * math.cos(2 * math.pi * i / seg), yo + ry * math.sin(2 * math.pi * i / seg), z)) for i in range(seg)])
    for a, b in zip(loops, loops[1:]):
        for i in range(seg):
            bm.faces.new((a[i], a[(i + 1) % seg], b[(i + 1) % seg], b[i]))
    if cap_top:
        c = bm.verts.new((0, rings[-1][3], rings[-1][0] + 0.01))
        for i in range(seg):
            bm.faces.new((loops[-1][i], loops[-1][(i + 1) % seg], c))
    if cap_bottom:
        c = bm.verts.new((0, rings[0][3], rings[0][0] - 0.01))
        for i in range(seg):
            bm.faces.new((loops[0][(i + 1) % seg], loops[0][i], c))
    ob = SM._mesh_from_bm(name, bm, coll, m, parent)
    sub = ob.modifiers.new("smooth", "SUBSURF"); sub.levels = sub.render_levels = 2
    return ob


def capsule(name, coll, m, parent, length, r, down=True):
    return SM._capsule(name, coll, m, parent, length, r, down)


def torus(name, coll, m, parent, major, minor, loc, scale=(1, 1, 1), rot=(0, 0, 0)):
    bm = bmesh.new()
    seg, ring = 40, 12
    rows = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        rows.append([bm.verts.new(((major + minor * math.cos(2 * math.pi * j / ring)) * math.cos(a),
                                   (major + minor * math.cos(2 * math.pi * j / ring)) * math.sin(a),
                                   minor * math.sin(2 * math.pi * j / ring))) for j in range(ring)])
    for i in range(seg):
        for j in range(ring):
            bm.faces.new((rows[i][j], rows[(i + 1) % seg][j], rows[(i + 1) % seg][(j + 1) % ring], rows[i][(j + 1) % ring]))
    ob = SM._mesh_from_bm(name, bm, coll, m, parent); ob.location = loc; ob.scale = scale; ob.rotation_euler = rot
    return ob


SKIN = (0.86, 0.62, 0.48)


def skin_mat(color=SKIN, tag=""):
    m = mat("skin" + tag, color, 0.42, sss=0.35)
    if m.get("blush"):
        return m
    m["blush"] = 1; nt = m.node_tree; b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    # rosy cheeks: soft spots around the head-local points (|x|, y, z)
    a, d = math.radians(36), math.radians(-14)
    px, py, pz = HR * math.sin(a) * math.cos(d), -HR * math.cos(a) * math.cos(d), HR * math.sin(d)
    tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ"); ab = nt.nodes.new("ShaderNodeMath"); ab.operation = "ABSOLUTE"
    cb = nt.nodes.new("ShaderNodeCombineXYZ"); dist = nt.nodes.new("ShaderNodeVectorMath"); dist.operation = "DISTANCE"
    dist.inputs[1].default_value = (px, py, pz)
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.01; mr.inputs["From Max"].default_value = 0.055
    mr.inputs["To Min"].default_value = 0.45; mr.inputs["To Max"].default_value = 0.0
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.inputs[6].default_value = (*color, 1); mix.inputs[7].default_value = (0.93, 0.45, 0.42, 1)
    nt.links.new(tc.outputs["Object"], sep.inputs[0]); nt.links.new(sep.outputs["X"], ab.inputs[0])
    nt.links.new(ab.outputs[0], cb.inputs["X"]); nt.links.new(sep.outputs["Y"], cb.inputs["Y"]); nt.links.new(sep.outputs["Z"], cb.inputs["Z"])
    nt.links.new(cb.outputs[0], dist.inputs[0]); nt.links.new(dist.outputs["Value"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], mix.inputs["Factor"]); nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    # pores: very fine bump, and a little roughness breakup
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 2500; nz.inputs["Detail"].default_value = 4
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.06; bp.inputs["Distance"].default_value = 0.0005
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    rr = nt.nodes.new("ShaderNodeMapRange"); rr.inputs["To Min"].default_value = 0.36; rr.inputs["To Max"].default_value = 0.5
    nt.links.new(nz.outputs["Fac"], rr.inputs["Value"]); nt.links.new(rr.outputs["Result"], b.inputs["Roughness"])
    return m


def eye_mat():
    """sclera / limbal ring / brown iris with radial fibres / pupil, under a wet clear coat (object coords, front = -Y)"""
    m = bpy.data.materials.get("eye")
    if m:
        return m
    m = bpy.data.materials.new("eye"); m.use_nodes = True; nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = 0.25; b.inputs["Coat Weight"].default_value = 1.0; b.inputs["Coat Roughness"].default_value = 0.02
    tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    sq = lambda s: (lambda n: (setattr(n, "operation", "POWER"), n.inputs[1].__setattr__("default_value", 2.0), nt.links.new(sep.outputs[s], n.inputs[0]), n)[-1])(nt.nodes.new("ShaderNodeMath"))
    add = nt.nodes.new("ShaderNodeMath"); add.operation = "ADD"; nt.links.new(sq("X").outputs[0], add.inputs[0]); nt.links.new(sq("Z").outputs[0], add.inputs[1])
    rt = nt.nodes.new("ShaderNodeMath"); rt.operation = "SQRT"; nt.links.new(add.outputs[0], rt.inputs[0])
    dv = nt.nodes.new("ShaderNodeMath"); dv.operation = "DIVIDE"; dv.inputs[1].default_value = RE; nt.links.new(rt.outputs[0], dv.inputs[0])
    back = nt.nodes.new("ShaderNodeMath"); back.operation = "GREATER_THAN"; back.inputs[1].default_value = 0.0; nt.links.new(sep.outputs["Y"], back.inputs[0])
    r = nt.nodes.new("ShaderNodeMath"); r.operation = "MAXIMUM"; nt.links.new(dv.outputs[0], r.inputs[0]); nt.links.new(back.outputs[0], r.inputs[1])
    ramp = nt.nodes.new("ShaderNodeValToRGB"); cr = ramp.color_ramp; cr.interpolation = "EASE"
    stops = [(0.0, (0.004, 0.003, 0.003)), (0.165, (0.004, 0.003, 0.003)), (0.19, (0.10, 0.05, 0.02)), (0.33, (0.28, 0.15, 0.06)),
             (0.40, (0.16, 0.08, 0.03)), (0.43, (0.03, 0.02, 0.015)), (0.47, (0.92, 0.89, 0.86)), (0.85, (0.90, 0.84, 0.82)), (1.0, (0.85, 0.7, 0.68))]
    cr.elements[0].position, cr.elements[0].color = stops[0][0], (*stops[0][1], 1)
    cr.elements[1].position, cr.elements[1].color = stops[-1][0], (*stops[-1][1], 1)
    for p, c in stops[1:-1]:
        e = cr.elements.new(p); e.color = (*c, 1)
    nt.links.new(r.outputs[0], ramp.inputs["Fac"])
    # iris fibres: streaky noise multiplies the colour only inside the iris band
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 900; nz.inputs["Detail"].default_value = 8
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    fib = nt.nodes.new("ShaderNodeMapRange"); fib.inputs["To Min"].default_value = 0.55; fib.inputs["To Max"].default_value = 1.5
    nt.links.new(nz.outputs["Fac"], fib.inputs["Value"])
    band = nt.nodes.new("ShaderNodeMapRange"); band.interpolation_type = "SMOOTHSTEP"
    band.inputs["From Min"].default_value = 0.44; band.inputs["From Max"].default_value = 0.47; band.inputs["To Min"].default_value = 0; band.inputs["To Max"].default_value = 1
    nt.links.new(r.outputs[0], band.inputs["Value"])
    fmix = nt.nodes.new("ShaderNodeMix"); fmix.data_type = "FLOAT"
    nt.links.new(band.outputs[0], fmix.inputs["Factor"]); nt.links.new(fib.outputs[0], fmix.inputs[2]); fmix.inputs[3].default_value = 1.0
    mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs["Factor"].default_value = 1.0
    cmb = nt.nodes.new("ShaderNodeCombineColor"); nt.links.new(fmix.outputs[0], cmb.inputs[0]); nt.links.new(fmix.outputs[0], cmb.inputs[1]); nt.links.new(fmix.outputs[0], cmb.inputs[2])
    nt.links.new(ramp.outputs["Color"], mul.inputs[6]); nt.links.new(cmb.outputs[0], mul.inputs[7])
    nt.links.new(mul.outputs[2], b.inputs["Base Color"])
    return m


def hemisphere(name, coll, m, parent, r, upper=True, thick=0.0018):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=20, radius=r)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if (v.co.z < -1e-6 if upper else v.co.z > 1e-6)], context="VERTS")
    ob = SM._mesh_from_bm(name, bm, coll, m, parent)
    so = ob.modifiers.new("thick", "SOLIDIFY"); so.thickness = thick; so.offset = 1
    sub = ob.modifiers.new("smooth", "SUBSURF"); sub.levels = sub.render_levels = 1
    return ob


def lid_angle(openness):
    """upper-lid rotation (deg) for eye openness: 1 normal, ~0.08 shut, 1.3 wide"""
    return 90 - 140 * openness


def build_hair(coll, m, head, R):
    """dark base cap + ~260 tapered strand clumps combed forward/down, plus a cowlick"""
    def in_region(n, margin=0.0):
        ang = math.atan2(n.x, -n.y)
        fringe = 0.035 * math.sin(ang * 5) if n.y < 0.2 else 0.0
        th = (0.5 * -n.y if n.y < 0 else -0.5 * n.y) + 0.1 + fringe
        return n.z > th + margin
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=32, radius=R * 1.005)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not in_region(v.co.normalized(), 0.04)], context="VERTS")
    cap = SM._mesh_from_bm("hair_cap", bm, coll, m, head)
    so = cap.modifiers.new("thick", "SOLIDIFY"); so.thickness = 0.006; so.offset = 1
    cap.modifiers.new("smooth", "SUBSURF").levels = 1
    cd = bpy.data.curves.new("hair_strands", "CURVE"); cd.dimensions = "3D"; cd.bevel_depth = 0.0072; cd.bevel_resolution = 3
    cd.use_fill_caps = True
    golden = math.pi * (3 - math.sqrt(5)); N = 3000; roots = []
    for i in range(N):
        z = 1 - 2 * (i + 0.5) / N; rr = math.sqrt(1 - z * z); th = golden * i
        n = Vector((rr * math.cos(th), rr * math.sin(th), z))
        if in_region(n, 0.06):
            roots.append(n)
    import random
    rnd = random.Random(7)
    for n in roots:
        front = n.y < -0.25
        L = rnd.uniform(0.05, 0.075) if front else rnd.uniform(0.07, 0.1)
        # side-swept fringe (keeps the eyes clear); everything else falls down and back
        comb = Vector((0.9, 0.1, -0.3)) if front else Vector((rnd.uniform(-0.1, 0.1), 0.35, -1.0))
        p = n.copy(); pts = [p * R]
        for k, rad in enumerate((1.05, 1.07, 1.05)):
            t = comb - p * comb.dot(p)
            if t.length < 1e-4:
                t = Vector((0, -1, 0))
            p = (p + t.normalized() * (L / 3) / R).normalized()
            pts.append(p * R * rad)
        sp = cd.splines.new("BEZIER"); sp.bezier_points.add(len(pts) - 1)
        for bp, co, w in zip(sp.bezier_points, pts, (1.0, 0.95, 0.65, 0.12)):
            bp.co = co; bp.handle_left_type = bp.handle_right_type = "AUTO"; bp.radius = w
    st = bpy.data.objects.new("hair_strands", cd); coll.objects.link(st); st.parent = head; cd.materials.append(m)
    # cowlick
    cd2 = bpy.data.curves.new("cowlick", "CURVE"); cd2.dimensions = "3D"; cd2.bevel_depth = 0.009; cd2.use_fill_caps = True
    sp = cd2.splines.new("BEZIER"); sp.bezier_points.add(2)
    for bp, co, w in zip(sp.bezier_points, ((0, -0.02, R + 0.005), (0.01, -0.035, R + 0.06), (0.035, 0.0, R + 0.08)), (1.0, 0.7, 0.15)):
        bp.co = co; bp.handle_left_type = bp.handle_right_type = "AUTO"; bp.radius = w
    cl = bpy.data.objects.new("cowlick", cd2); coll.objects.link(cl); cl.parent = head; cd2.materials.append(m)


def hair_mat(color=(0.045, 0.024, 0.014), tag=""):
    m = mat("hairm" + tag, color, 0.38, coat=0.25)
    if m.get("fibres"):
        return m
    m["fibres"] = 1; nt = m.node_tree; b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    w = nt.nodes.new("ShaderNodeTexWave"); w.wave_type = "BANDS"; w.bands_direction = "Z"
    w.inputs["Scale"].default_value = 160; w.inputs["Distortion"].default_value = 6; w.inputs["Detail"].default_value = 4
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.35
    nt.links.new(w.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def brow(name, coll, m, parent):
    """tapered hair brow along the arch, in the pivot frame (stickman units, scaled by K)"""
    cd = bpy.data.curves.new(name, "CURVE"); cd.dimensions = "3D"; cd.bevel_depth = 0.00105; cd.use_fill_caps = True
    sp = cd.splines.new("BEZIER"); sp.bezier_points.add(3)
    w = 0.0064; y = -SM.HEAD_R - 0.0004
    for bp, (u, rad) in zip(sp.bezier_points, ((-w, 1.15), (-w / 3, 1.2), (w / 3, 0.95), (w, 0.45))):
        x = u if True else -u
        bp.co = (x, y + 0.0004 * (x / w) ** 2, 0.0015 * (1 - (x / w) ** 2)); bp.radius = rad
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    ob = bpy.data.objects.new(name, cd); coll.objects.link(ob); ob.parent = parent; cd.materials.append(m)
    return ob


def mouth_layer(name, coll, m, parent, fn, out):
    """one decal layer of the mouth (lips / interior / tongue / teeth); fn(a, b) -> (top, bottom) per sample"""
    def verts(kind):
        pts = []
        for u, a, b in SM._mouth_shape(kind):
            top, bot = fn(a, b)
            for v in (top, bot):
                pts.append(SM._on_head(u, SM.MOUTH_V0 + v, out))
        return pts
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in verts("basis")]
    for i in range(SM.MOUTH_N - 1):
        bm.faces.new((vs[2 * i], vs[2 * i + 2], vs[2 * i + 3], vs[2 * i + 1]))
    ob = SM._mesh_from_bm(name, bm, coll, m, parent)
    ob.shape_key_add(name="Basis")
    for k in ("smile", "open", "oh", "frown", "grin"):
        sk = ob.shape_key_add(name=k)
        for i, p in enumerate(verts(k)):
            sk.data[i].co = p
    return ob


def build(name="guy", coll=None, loc=(0, 0, 0), heading=0.0, top=(1.0, 0.52, 0.1), pants=(0.55, 0.7, 1.0),
          hair=(0.045, 0.024, 0.014), skin_tone=SKIN):
    """one character.  Give each character its own name; colours tint the real fabric textures:
    top = hoodie tint (mustard by default), pants = denim tint, hair = hair colour, skin_tone = base skin colour.
    Needs: python fetch.py preset character"""
    tag = "" if name == "guy" else "_" + name
    coll = coll or bpy.context.scene.collection
    skin = skin_mat(skin_tone, tag)
    hood = kit.tex_mat("hoodie" + tag, "cotton_jersey", tint=top, scale=7, box=True)
    rib = kit.tex_mat("hoodie_rib" + tag, "cotton_jersey", tint=tuple(c * 0.88 for c in top), scale=14, box=True)
    denim = kit.tex_mat("denim" + tag, "denim_fabric_05", tint=pants, scale=5, box=True)
    hairm = hair_mat(hair, tag)
    shoe = mat("shoe", (0.92, 0.92, 0.9), 0.55, bump=0.1, bump_scale=600)
    shoe2 = mat("shoe_red", (0.75, 0.1, 0.1), 0.5)
    lace = mat("string", (0.95, 0.95, 0.93), 0.7, bump=0.2, bump_scale=2000)
    metal = mat("aglet", (0.8, 0.8, 0.82), 0.25); metal.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 1.0
    J = {}
    J["root"] = SM._empty(name, coll, None, loc); J["root"].rotation_euler.z = heading
    thigh, shin = 0.23, 0.22; leg = thigh + shin + 0.06
    J["hips"] = SM._empty(f"{name}_hips", coll, J["root"], (0, 0, leg)); J["hips"]["z0"] = leg
    loft(f"{name}_pelvis", coll, denim, J["hips"], [(-0.09, 0.115, 0.085, 0), (-0.02, 0.13, 0.095, 0), (0.06, 0.13, 0.095, 0)])
    J["chest"] = SM._empty(f"{name}_chest", coll, J["hips"], (0, 0, 0.0))
    top = 0.36
    loft(f"{name}_torso", coll, hood, J["chest"],
         [(0.02, 0.137, 0.1, 0), (0.12, 0.15, 0.108, 0), (0.25, 0.155, 0.108, 0), (0.32, 0.14, 0.1, 0), (top, 0.085, 0.07, 0.005)])
    torus(f"{name}_waistband", coll, rib, J["chest"], 0.135, 0.018, (0, 0, 0.02), scale=(1.0, 0.75, 1.0))
    torus(f"{name}_hood", coll, hood, J["chest"], 0.085, 0.034, (0, 0.02, top - 0.01), scale=(1.15, 1.0, 0.8))
    for sx in (1, -1):
        s = capsule(f"{name}_string{sx}", coll, lace, J["chest"], 0.085, 0.0045); s.location = (sx * 0.032, -0.102, top - 0.035)
        a = capsule(f"{name}_aglet{sx}", coll, metal, s, 0.014, 0.005); a.location = (0, 0, -0.085)
    J["neck"] = SM._empty(f"{name}_neck", coll, J["chest"], (0, 0, top - 0.01))
    J["head"] = SM._empty(f"{name}_head", coll, J["neck"], (0, 0, 0))
    capsule(f"{name}_neckbar", coll, skin, J["head"], 0.05, 0.042, down=False)
    hc = Vector((0, 0, 0.03 + HR * 0.93))
    head = ellipsoid(f"{name}_headball", coll, skin, J["head"], (HR, HR, HR), hc, seg=96)
    build_hair(coll, hairm, head, HR)
    for sx in (1, -1):
        ellipsoid(f"{name}_ear{sx}", coll, skin, head, (0.022, 0.03, 0.042), (sx * HR * 0.97, 0.01, -0.012), seg=24)
    # real eyes: eyeball (gaze rotates it in place) + upper/lower skin lids
    eyem = eye_mat()
    for side, sx in (("L", 1), ("R", -1)):
        d = Vector((math.sin(math.radians(sx * EYE_OUT)) * math.cos(math.radians(EYE_UP)),
                    -math.cos(math.radians(EYE_OUT)) * math.cos(math.radians(EYE_UP)), math.sin(math.radians(EYE_UP))))
        sock = SM._empty(f"{name}_socket_{side}", coll, J["head"], hc + d * (HR - 0.55 * RE))
        sock.rotation_euler = d.to_track_quat("-Y", "Z").to_euler()
        rot = SM._empty(f"{name}_eye_{side}", coll, sock)
        ellipsoid(f"{name}_eyeball_{side}", coll, eyem, rot, (RE, RE, RE), seg=48)
        lid = SM._empty(f"{name}_lid_{side}", coll, sock); lid.rotation_euler.x = math.radians(lid_angle(1.0))
        hemisphere(f"{name}_lidup_{side}", coll, skin, lid, RE * 1.07)
        low = SM._empty(f"{name}_lidlo_{side}", coll, sock); low.rotation_euler.x = math.radians(62)          # +: the lower lid edge sits low, under the iris
        hemisphere(f"{name}_lidlow_{side}", coll, skin, low, RE * 1.06, upper=False)
        J["eye_" + side], J["lid_" + side] = rot, lid
    face = SM._empty(f"{name}_face", coll, J["head"], hc); face.scale = (K, K, K)
    for side, sx in (("L", 1), ("R", -1)):
        bp = SM._empty(f"{name}_brow_{side}", coll, face)
        bp.rotation_euler = (math.radians(-SM.BROW_UP), 0, math.radians(sx * 22))
        b = brow(f"{name}_browbar_{side}", coll, hairm, bp)
        if sx < 0:
            b.scale.x = -1                                   # mirror so the thick end is always on the inside
        J["brow_" + side] = bp
    ellipsoid(f"{name}_nose", coll, skin, face, (0.0034, 0.0026, 0.0028), tuple(SM._on_head(0, -0.0045, -0.0014)), seg=24)
    clamp = lambda x, lo, hi: max(lo, min(hi, x))
    lips = mouth_layer(f"{name}_lips", coll, mat("lips", (0.78, 0.40, 0.38), 0.35, sss=0.3), face,
                       lambda a, b: (a + 0.00075, b - 0.00075), 0.0002)
    inner = mouth_layer(f"{name}_mouth", coll, mat("mouth_in", (0.16, 0.025, 0.03), 0.6), face, lambda a, b: (a, b), 0.00034)
    tongue = mouth_layer(f"{name}_tongue", coll, mat("tongue", (0.72, 0.26, 0.28), 0.35, sss=0.3), face,
                         lambda a, b: (b + clamp((a - b - 0.002) * 0.35, 0, 0.003), b + 0.00012), 0.0004)
    teeth = mouth_layer(f"{name}_teeth", coll, mat("teeth", (0.93, 0.91, 0.86), 0.25, coat=0.4), face,
                        lambda a, b: (a - 0.0001, a - 0.0001 - clamp((a - b - 0.0008) * 0.5, 0, 0.0026)), 0.00046)
    J["mouth"] = inner; J["mouth_layers"] = [lips, inner, tongue, teeth]
    # arms: knit sleeves, ribbed cuffs, four-finger hands
    upper, fore = 0.18, 0.16
    for side, sx in (("L", 1), ("R", -1)):
        sh = SM._empty(f"{name}_sh_{side}", coll, J["chest"], (sx * 0.15, 0, top - 0.06))
        capsule(f"{name}_upperarm_{side}", coll, hood, sh, upper, 0.045)
        el = SM._empty(f"{name}_el_{side}", coll, sh, (0, 0, -upper))
        capsule(f"{name}_forearm_{side}", coll, hood, el, fore - 0.012, 0.041)
        torus(f"{name}_cuff_{side}", coll, rib, el, 0.034, 0.012, (0, 0, -fore + 0.006))
        capsule(f"{name}_wrist_{side}", coll, skin, el, 0.03, 0.022).location = (0, 0, -fore + 0.01)
        ellipsoid(f"{name}_palm_{side}", coll, skin, el, (0.04, 0.022, 0.044), (0, 0, -fore - 0.04), seg=32)
        for i, fx in enumerate((-0.024, 0.0, 0.024)):
            fb = SM._empty(f"{name}_fing{i}_{side}", coll, el, (fx * sx, -0.002, -fore - 0.074))
            fb.rotation_euler = (math.radians(-22 - 6 * i), math.radians(-sx * (fx * 300)), 0)
            capsule(f"{name}_finger{i}_{side}", coll, skin, fb, 0.042 - 0.004 * abs(i - 1), 0.0115)
        tb = SM._empty(f"{name}_thumbb_{side}", coll, el, (-sx * 0.03, -0.014, -fore - 0.03))
        tb.rotation_euler = (math.radians(-35), math.radians(sx * 40), 0)
        capsule(f"{name}_thumb_{side}", coll, skin, tb, 0.036, 0.012)
        J["sh_" + side], J["el_" + side] = sh, el
    for side, sx in (("L", 1), ("R", -1)):
        hp = SM._empty(f"{name}_hip_{side}", coll, J["hips"], (sx * 0.068, 0, -0.03))
        capsule(f"{name}_thigh_{side}", coll, denim, hp, thigh, 0.058)
        kn = SM._empty(f"{name}_kn_{side}", coll, hp, (0, 0, -thigh))
        capsule(f"{name}_shin_{side}", coll, denim, kn, shin, 0.052)
        ellipsoid(f"{name}_shoe_{side}", coll, shoe, kn, (0.058, 0.105, 0.05), (0, -0.04, -shin - 0.035), seg=32)
        ellipsoid(f"{name}_sole_{side}", coll, shoe2, kn, (0.06, 0.107, 0.018), (0, -0.04, -shin - 0.07), seg=32)
        J["hip_" + side], J["kn_" + side] = hp, kn
    J["sh_L"].rotation_euler.y = math.radians(-8); J["sh_R"].rotation_euler.y = math.radians(8)
    return J


class Anim(SM.Anim):
    """stickman.Anim with real eyes: gaze rotates the eyeballs, openness drives the upper lids; all mouth layers move together"""

    def face(self, t, smile=None, open=None, oh=None, frown=None, grin=None, brow=None, brow_tilt=None, eyes=None, gaze=None):
        fr = self.f(t)
        mouth = (("smile", smile), ("open", open), ("oh", oh), ("frown", frown), ("grin", grin))
        if any(v is not None for _, v in mouth):
            for ob in self.J["mouth_layers"]:
                keys = ob.data.shape_keys.key_blocks
                for k, v in mouth:
                    keys[k].value = v or 0.0; keys[k].keyframe_insert("value", frame=fr)
        for side, sx in (("L", 1), ("R", -1)):
            if brow is not None or brow_tilt is not None:
                b = self.J["brow_" + side]
                if brow is not None:
                    b.rotation_euler.x = math.radians(-SM.BROW_UP - brow)
                if brow_tilt is not None:
                    b.rotation_euler.y = math.radians(-sx * brow_tilt)
                b.keyframe_insert("rotation_euler", frame=fr)
            if gaze is not None:
                e = self.J["eye_" + side]; e.rotation_euler = (math.radians(-gaze[1]), 0, math.radians(gaze[0]))   # gaze y + = look up
                e.keyframe_insert("rotation_euler", frame=fr)
            if eyes is not None:
                lid = self.J["lid_" + side]; lid.rotation_euler.x = math.radians(lid_angle(eyes))
                lid.keyframe_insert("rotation_euler", index=0, frame=fr)


def sit(A, t, extra=None):
    """seated base pose (thighs forward, shins down)"""
    P = {"hip_L": (-88, 0, -4), "hip_R": (-88, 0, 4), "kn_L": (86, 0, 0), "kn_R": (86, 0, 0), "hips": (-4, 0, 0), "chest": (0, 0, 0)}
    P.update(extra or {})
    A.pose(t, P)




