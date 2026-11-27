"""Outdoor sets at the same realism as the room: a real HDRI sky (distant mountains / city come from the photo),
generated terrain with photo-scanned grass + rock blended by slope, scattered real tree/rock models, textured houses,
railings, paths and low mist.  Runs inside Blender.  Coordinates: the action pad is around the origin, flat, at z = 0;
the main camera usually looks toward +Y, so put the scenery you want behind the character at +Y (rotate the HDRI with
hdri_world(rot_z=...) until its mountains sit there).

Ready-made: hill_station(), street(), forest()  (python fetch.py preset hill_station|street|forest first).
Building blocks: terrain(), ground_height(), scatter(), house(), railing(), path(), mist()."""
import math, random
import bpy, bmesh
from mathutils import Vector, noise
import kit

_T = {"amp": 0.0, "flat_r": 6.0, "scale": 60.0, "seed": 1, "rise": 0.0}


def ground_height(x, y):
    """terrain height at (x, y): flat pad near the origin, rolling slopes beyond, rising away from the camera side"""
    if _T["amp"] == 0 and _T["rise"] == 0:
        return 0.0
    r = math.hypot(x, y)
    w = min(1.0, max(0.0, (r - _T["flat_r"]) / (_T["flat_r"] * 1.5)))      # 0 on the pad, 1 well outside it
    w = w * w * (3 - 2 * w)
    p = Vector((x / _T["scale"] + _T["seed"] * 17.3, y / _T["scale"] - _T["seed"] * 5.1, 0.0))
    n = sum(noise.noise(p * (2 ** o)) / (2 ** o) for o in range(5))
    return w * (_T["amp"] * n + _T["rise"] * max(0.0, y) / 100.0 * r / 40.0)


def _texset(nt, tdir, vec, tint=(1, 1, 1)):
    """colour / roughness / normal sockets of a downloaded PBR texture"""
    import glob, os
    def img(pat, color=True):
        f = glob.glob(os.path.join(kit.A, tdir, f"*{pat}*"))
        if not f:
            raise FileNotFoundError(f"texture {tdir} not downloaded: run  python fetch.py texture {tdir}")
        n = nt.nodes.new("ShaderNodeTexImage"); n.image = bpy.data.images.load(f[0])
        if not color:
            n.image.colorspace_settings.name = "Non-Color"
        nt.links.new(vec, n.inputs["Vector"]); return n
    d = img("diff"); r = img("rough", False); nm = img("nor_gl", False)
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"; mix.inputs["Factor"].default_value = 1
    nt.links.new(d.outputs["Color"], mix.inputs[6]); mix.inputs[7].default_value = (*tint, 1)
    nn = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(nm.outputs["Color"], nn.inputs["Color"])
    return mix.outputs[2], r.outputs["Color"], nn.outputs["Normal"]


def terrain(size=400.0, res=200, amp=14.0, flat_r=6.0, scale=60.0, seed=1, rise=30.0,
            grass="aerial_grass_rock", rock="cliff_side", tex_scale=0.25, grass_tint=(0.9, 1.0, 0.85)):
    """displaced ground grid; grass on gentle slopes, rock on steep ones (blend driven by the surface normal)"""
    _T.update(amp=amp, flat_r=flat_r, scale=scale, seed=seed, rise=rise)
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=res, y_segments=res, size=size / 2)
    for v in bm.verts:
        v.co.z = ground_height(v.co.x, v.co.y)
    me = bpy.data.meshes.new("terrain"); bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new("terrain", me); bpy.context.scene.collection.objects.link(ob)
    m = bpy.data.materials.new("terrain"); m.use_nodes = True; nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (tex_scale,) * 3
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    gc, gr, gn = _texset(nt, grass, mp.outputs["Vector"], grass_tint)
    rc, rr, rn = _texset(nt, rock, mp.outputs["Vector"])
    geo = nt.nodes.new("ShaderNodeNewGeometry"); sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(geo.outputs["Normal"], sep.inputs[0])
    slope = nt.nodes.new("ShaderNodeMapRange"); slope.interpolation_type = "SMOOTHSTEP"
    slope.inputs["From Min"].default_value = 0.93; slope.inputs["From Max"].default_value = 0.78     # steep -> rock
    nt.links.new(sep.outputs["Z"], slope.inputs["Value"])
    def mix(a, c, kind="RGBA"):
        x = nt.nodes.new("ShaderNodeMix"); x.data_type = kind
        nt.links.new(slope.outputs[0], x.inputs["Factor"])
        i = {"RGBA": (6, 7, 2), "FLOAT": (2, 3, 0), "VECTOR": (4, 5, 1)}[kind]
        nt.links.new(a, x.inputs[i[0]]); nt.links.new(c, x.inputs[i[1]]); return x.outputs[i[2]]
    nt.links.new(mix(gc, rc), b.inputs["Base Color"])
    nt.links.new(mix(gr, rr, "RGBA"), b.inputs["Roughness"])
    nt.links.new(mix(gn, rn, "VECTOR"), b.inputs["Normal"])
    me.materials.append(m)
    return ob


def scatter(model_id, count, area, seed=0, scale=(0.8, 1.3), height=None, avoid=((0, 0, 8),), min_gap=2.0, keep=None, z_off=0.0):
    """real model copies (sharing mesh data, so memory stays low) on the ground.
    area: (x0, x1, y0, y1).  avoid: circles (x, y, r) kept clear, e.g. the action pad and paths.
    height=(lo, hi) metres sizes each copy to a target height instead of `scale` - lets a light sapling model
    stand in for a full tree (full Poly Haven trees are 0.5-1 GB and crash laptop GPUs)."""
    root, objs = kit.asset(model_id, keep=keep)
    bpy.context.view_layer.update()
    zs = [(o.matrix_world @ Vector(c)).z for o in objs if o.type == "MESH" for c in o.bound_box]
    h0 = max(zs) - min(zs) if zs else 1.0
    root.hide_render = True; root.hide_viewport = True
    for o in objs:
        o.hide_render = True; o.hide_viewport = True
    rnd = random.Random(seed); placed = []
    tries = 0
    while len(placed) < count and tries < count * 40:
        tries += 1
        x, y = rnd.uniform(area[0], area[1]), rnd.uniform(area[2], area[3])
        if any(math.hypot(x - ax, y - ay) < ar for ax, ay, ar in avoid) or any(math.hypot(x - px, y - py) < min_gap for px, py in placed):
            continue
        placed.append((x, y))
        inst = bpy.data.objects.new(f"{model_id}_i{len(placed)}", None); bpy.context.scene.collection.objects.link(inst)
        for o in objs:
            if o.parent is root:
                c = o.copy(); bpy.context.scene.collection.objects.link(c); c.parent = inst
                c.hide_render = False; c.hide_viewport = False
                for ch in o.children:
                    cc = ch.copy(); bpy.context.scene.collection.objects.link(cc); cc.parent = c; cc.hide_render = False
        s = rnd.uniform(*height) / h0 if height else rnd.uniform(*scale)
        inst.location = (x, y, ground_height(x, y) + z_off); inst.rotation_euler.z = rnd.uniform(0, 2 * math.pi); inst.scale = (s, s, s)
    return placed


def _box(name, size, loc, mat, parent=None, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot); o = bpy.context.object; o.name = name; o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    o.data.materials.append(mat); o.parent = parent
    return o


def house(loc, w=6.0, d=5.0, h=3.2, rot_z=0.0, floors=1, wall="clay_plaster", wall_tint=(0.95, 0.85, 0.75),
          roof="corrugated_iron", roof_tint=(0.75, 0.2, 0.15), roof_kind="gable", lit=False, name="house"):
    """cottage / town house: textured walls, recessed windows with frames, a door, gable or flat roof.
    Placed on the ground at loc (z is taken from the terrain).  lit=True gives warm glowing windows (evening)."""
    x, y = loc[0], loc[1]; z = ground_height(x, y) - 0.3          # sink the base so slopes never show a gap
    root = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(root)
    root.location = (x, y, z); root.rotation_euler.z = math.radians(rot_z)
    H = h * floors + 0.3
    wm = kit.tex_mat(f"{name}_wall", wall, tint=wall_tint, scale=0.5, box=True)
    rm = kit.tex_mat(f"{name}_roof", roof, tint=roof_tint, scale=0.5, box=True)
    trim = kit.flat(f"{name}_trim", (0.92, 0.9, 0.86), 0.5)
    glass = kit.emit_mat(f"{name}_glow", (1.0, 0.72, 0.4), 6.0) if lit else kit.flat(f"{name}_glass", (0.03, 0.04, 0.05), 0.05)
    _box(f"{name}_walls", (w, d, H), (0, 0, H / 2), wm, root)
    # windows on the long sides, a door on the front (-Y)
    nx = max(1, int(w // 2.2))
    for f in range(floors):
        zc = 0.3 + f * h + h * 0.55
        for side in (-1, 1):
            for i in range(nx):
                wx = -w / 2 + (i + 0.5) * w / nx
                if f == 0 and side == -1 and i == nx // 2:
                    _box(f"{name}_door", (0.95, 0.06, 2.0), (wx, -d / 2 - 0.01, 0.3 + 1.0), kit.flat(f"{name}_doorm", (0.25, 0.12, 0.07), 0.5), root)
                    continue
                _box(f"{name}_win{f}{side}{i}", (0.9, 0.04, 1.1), (wx, side * (d / 2 + 0.005), zc), glass, root)
                _box(f"{name}_frm{f}{side}{i}", (1.05, 0.03, 0.08), (wx, side * (d / 2 + 0.03), zc - 0.58), trim, root)
                _box(f"{name}_frt{f}{side}{i}", (1.05, 0.03, 0.08), (wx, side * (d / 2 + 0.03), zc + 0.58), trim, root)
    if lit:
        kit.light("POINT", f"{name}_inside", (0, 0, 0.3 + h * 0.5), 120, (1.0, 0.7, 0.4), size=0.5).parent = root
    if roof_kind == "flat":
        _box(f"{name}_roof", (w + 0.3, d + 0.3, 0.2), (0, 0, H + 0.1), rm, root)
    else:
        pitch = math.radians(28); half = d / 2 + 0.45; L = half / math.cos(pitch)
        for side in (-1, 1):
            _box(f"{name}_roof{side}", (w + 0.6, L, 0.08), (0, side * half / 2, H + half / 2 * math.tan(pitch)),
                 rm, root, rot=(side * -pitch, 0, 0))
        gable = bmesh.new()                                         # triangular gable ends
        for gx in (-w / 2, w / 2):
            vs = [gable.verts.new((gx, -d / 2, H)), gable.verts.new((gx, d / 2, H)), gable.verts.new((gx, 0, H + d / 2 * math.tan(pitch)))]
            gable.faces.new(vs)
        me = bpy.data.meshes.new(f"{name}_gable"); gable.to_mesh(me); gable.free()
        g = bpy.data.objects.new(f"{name}_gable", me); bpy.context.scene.collection.objects.link(g); g.parent = root
        me.materials.append(wm)
        g.modifiers.new("t", "SOLIDIFY").thickness = 0.15
    return root


def railing(points, height=1.0, post_gap=1.6, wood="brown_planks_05"):
    """wooden viewpoint railing along a polyline [(x, y), ...] on the ground"""
    m = kit.tex_mat("rail_wood", wood, tint=(0.8, 0.65, 0.5), scale=2.0, box=True)
    pts = [Vector((x, y, ground_height(x, y))) for x, y in points]
    for a, b in zip(pts, pts[1:]):
        seg = b - a; n = max(1, int(seg.length // post_gap))
        for i in range(n + 1):
            p = a + seg * (i / n)
            _box("post", (0.09, 0.09, height), (p.x, p.y, p.z + height / 2), m)
        for hz in (height * 0.5, height):
            mid = (a + b) / 2; ang = math.atan2(seg.y, seg.x)
            _box("rail", (seg.length, 0.06, 0.07), (mid.x, mid.y, mid.z + hz), m, rot=(0, 0, ang))


def path(points, width=2.0, tex="cobblestone_floor_01", tint=(1, 1, 1)):
    """a paved strip following the ground"""
    bm = bmesh.new(); left, right = [], []
    P = [Vector((x, y, 0)) for x, y in points]
    for i, p in enumerate(P):
        t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized(); nrm = Vector((-t.y, t.x, 0)) * width / 2
        for lst, q in ((left, p + nrm), (right, p - nrm)):
            lst.append(bm.verts.new((q.x, q.y, ground_height(q.x, q.y) + 0.03)))
    for i in range(len(P) - 1):
        bm.faces.new((left[i], right[i], right[i + 1], left[i + 1]))
    me = bpy.data.meshes.new("path"); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new("path", me); bpy.context.scene.collection.objects.link(ob)
    me.materials.append(kit.tex_mat("path", tex, tint=tint, scale=0.5, box=True))
    return ob


def mist(density=0.004, height=25.0, size=600.0, color=(0.85, 0.9, 1.0)):
    """low valley haze (aerial perspective).  A box volume, not a world volume: a world volume would black out the sky."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, height / 2 - 2)); o = bpy.context.object; o.name = "mist"
    o.scale = (size, size, height)
    m = bpy.data.materials.new("mist"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); v = nt.nodes.new("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value = (*color, 1); v.inputs["Density"].default_value = density
    nt.links.new(v.outputs[0], out.inputs["Volume"]); o.data.materials.append(m)
    o.visible_shadow = False
    return o


# ------------------------------------------------------------------ ready-made sets
def hill_station(scene, hdri="alps_field", hdri_rot=0.0, evening=False, seed=3):
    """mountain viewpoint: flat terrace at the origin with a wooden railing on the valley side (+Y), cottages with
    tin roofs on the slopes, pines everywhere, a cobbled path, low mist.  Character stands near (0, 0, 0)."""
    kit.hdri_world(hdri, strength=0.6 if evening else 1.0, rot_z=hdri_rot)
    kit.sun(energy=1.2 if evening else 3.5, elevation=8 if evening else 35, azimuth=-40,
            color=(1.0, 0.7, 0.45) if evening else (1.0, 0.95, 0.88))
    terrain(amp=16, flat_r=7, rise=35, seed=seed)
    path([(-30, -4), (-12, -3), (0, -2.5), (12, -3), (30, -6)], width=2.2)
    railing([(-6, 4.5), (-2, 5.2), (2, 5.2), (6, 4.5)])
    rnd = random.Random(seed)
    for i, (x, y) in enumerate(((-18, 14), (-9, 22), (10, 18), (21, 11), (-26, 30), (28, 34), (4, 40))):
        house((x, y), w=rnd.uniform(5, 8), d=rnd.uniform(4.5, 6), rot_z=rnd.uniform(-25, 25), floors=rnd.choice((1, 1, 2)),
              wall=rnd.choice(("clay_plaster", "blue_plaster_weathered")),
              wall_tint=rnd.choice(((1.0, 0.92, 0.8), (0.85, 0.95, 1.0), (1.0, 0.85, 0.85), (0.9, 1.0, 0.88))),
              roof_tint=rnd.choice(((0.75, 0.18, 0.14), (0.2, 0.45, 0.3), (0.25, 0.35, 0.6))), lit=evening, name=f"cottage{i}")
    pad = ((0, 0, 9), (-12, -3, 3), (12, -3, 3))
    scatter("fir_sapling", 70, (-90, 90, 8, 160), seed=seed, height=(7, 13), avoid=pad, min_gap=4)
    scatter("pine_sapling_small", 40, (-90, 90, -60, 160), seed=seed + 1, height=(6, 11), avoid=pad + ((0, 25, 12),), min_gap=5)
    scatter("fir_sapling", 25, (-30, 30, -20, 40), seed=seed + 2, height=(1.2, 3), avoid=pad, min_gap=2)
    scatter("shrub_02", 30, (-25, 25, -15, 30), seed=seed + 5, height=(0.5, 1.2), avoid=pad, min_gap=1.5)
    scatter("boulder_01", 15, (-40, 40, -25, 40), seed=seed + 3, scale=(0.4, 1.2), avoid=pad, min_gap=3)
    scatter("grass_medium_01", 120, (-14, 14, -10, 10), seed=seed + 4, scale=(0.8, 1.5), avoid=((0, 0, 2.5),), min_gap=0.7)
    kit.asset("painted_wooden_bench", (3.5, 3.6, 0), rot_z=180)
    mist(density=0.0025 if not evening else 0.004)


def street(scene, hdri="german_town_street", hdri_rot=0.0, evening=False, seed=5, length=80.0):
    """town street along Y: asphalt road at x in [-4, 4], pavements, a row of textured buildings each side,
    street lamps and props.  Character stands on the pavement near (5.5, 0, 0.15) or on the road at the origin."""
    kit.hdri_world(hdri, strength=0.7 if evening else 1.0, rot_z=hdri_rot)
    kit.sun(energy=1.0 if evening else 3.2, elevation=10 if evening else 40, azimuth=30)
    road = kit.tex_mat("road", "asphalt_02", scale=0.25, box=True)
    walk = kit.tex_mat("pavement", "concrete_pavement", scale=0.5, box=True)
    _box("road", (8, length, 0.1), (0, 0, -0.05), road)
    for sx in (-1, 1):
        _box(f"pavement{sx}", (3, length, 0.3), (sx * 5.5, 0, 0.0), walk)
        _box(f"kerb{sx}", (0.2, length, 0.32), (sx * 4.05, 0, 0.0), kit.flat("kerb", (0.6, 0.6, 0.58), 0.7))
    rnd = random.Random(seed); y = -length / 2 + 4
    i = 0
    while y < length / 2 - 4:
        w = rnd.uniform(7, 11)
        for sx in (-1, 1):
            floors = rnd.choice((2, 3, 3, 4))
            house((sx * 11.5, y + w / 2), w=w - 0.4, d=8, h=3.1, rot_z=90 * sx, floors=floors,
                  wall=rnd.choice(("brick_wall_02", "clay_plaster", "concrete_wall_003")),
                  wall_tint=rnd.choice(((1, 1, 1), (1.0, 0.9, 0.8), (0.9, 0.95, 1.0), (1.0, 0.85, 0.75))),
                  roof="clay_roof_tiles", roof_tint=(1, 1, 1), roof_kind=rnd.choice(("gable", "flat")), lit=evening, name=f"bldg{i}")
            i += 1
        y += w
    for k, yy in enumerate(range(int(-length / 2) + 6, int(length / 2), 14)):
        kit.asset("street_lamp_01", (4.5 if k % 2 else -4.5, yy, 0.15), rot_z=90 if k % 2 else -90)
    kit.asset("fire_hydrant", (4.8, -3, 0.15)); kit.asset("Barrel_01", (6.5, 7, 0.15))
    kit.asset("modular_street_seating", (6.2, 3, 0.15), rot_z=90)
    mist(density=0.0012, height=40, size=300)


def forest(scene, hdri="forest_slope", hdri_rot=0.0, seed=7):
    """forest clearing: flat clearing at the origin, dense firs and pines around, boulders, ferns, dappled sun"""
    kit.hdri_world(hdri, strength=0.9, rot_z=hdri_rot)
    kit.sun(energy=3.0, elevation=50, azimuth=-20)
    terrain(amp=6, flat_r=6, rise=10, seed=seed, grass="forest_ground_04", rock="cliff_side", tex_scale=0.35)
    pad = ((0, 0, 7),)
    scatter("fir_sapling", 90, (-70, 70, -70, 90), seed=seed, height=(8, 16), avoid=pad, min_gap=3.5)
    scatter("pine_sapling_small", 50, (-70, 70, -70, 90), seed=seed + 1, height=(7, 13), avoid=pad, min_gap=4)
    scatter("island_tree_02", 12, (-40, 40, -40, 60), seed=seed + 2, height=(6, 10), avoid=pad, min_gap=6)
    scatter("shrub_01", 30, (-20, 20, -20, 25), seed=seed + 6, height=(0.6, 1.4), avoid=((0, 0, 3),), min_gap=1.5)
    scatter("fern_02", 80, (-20, 20, -20, 25), seed=seed + 3, avoid=((0, 0, 3),), min_gap=1.2)
    scatter("boulder_01", 12, (-25, 25, -25, 30), seed=seed + 4, scale=(0.5, 1.5), avoid=pad, min_gap=3)
    scatter("dead_tree_trunk", 4, (-15, 15, -15, 20), seed=seed + 5, avoid=pad, min_gap=5)
    mist(density=0.006, height=18, size=250, color=(0.8, 0.9, 0.85))
