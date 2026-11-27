"""Indoor set: photoreal night desk room from Poly Haven assets (python fetch.py preset room).
Desk top at z = DESK_Z; the character sits behind the desk at SEAT_Y facing the camera (-Y); back wall at +Y."""
import glob, math, os
import bpy
from mathutils import Vector, Matrix
from kit import asset, tex_mat, plane, flat, emit_mat, light, hdri_world, SKILL_ASSETS
from paths import p
DESK_Z = 0.8
WALL_Y = 1.35          # back wall, behind the character
SEAT_Y = 0.62          # where the character sits (behind the desk, facing -Y)
FRONT_Y = -2.0         # wall behind the main camera


def fairy_lights(x0, x1, z_top, sag, y, n=26):
    bulb_cols = [(1.0, 0.55, 0.2), (1.0, 0.25, 0.35), (0.35, 0.8, 1.0), (0.5, 1.0, 0.45), (1.0, 0.85, 0.35)]
    mats = [emit_mat(f"bulb{i}", c, 30) for i, c in enumerate(bulb_cols)]
    wire = flat("wire", (0.02, 0.02, 0.02), 0.4)
    pts = []
    for i in range(n):
        u = i / (n - 1); x = x0 + (x1 - x0) * u
        z = z_top - sag * 4 * u * (1 - u)
        pts.append((x, y, z))
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.009, location=(x, y - 0.004, z - 0.012), segments=12, ring_count=8)
        b = bpy.context.object; b.scale = (1, 1, 1.5); b.data.materials.append(mats[i % len(mats)])
    cd = bpy.data.curves.new("fairy_wire", "CURVE"); cd.dimensions = "3D"; cd.bevel_depth = 0.0012
    sp = cd.splines.new("POLY"); sp.points.add(len(pts) - 1)
    for p, q in zip(sp.points, pts):
        p.co = (*q, 1)
    ob = bpy.data.objects.new("fairy_wire", cd); bpy.context.scene.collection.objects.link(ob); cd.materials.append(wire)
    for k in range(3):                                           # a few real lights so the wall glows
        u = (k + 0.5) / 3
        light("POINT", f"fairy_l{k}", (x0 + (x1 - x0) * u, y - 0.06, z_top - sag * 4 * u * (1 - u) - 0.02),
              1.2, bulb_cols[k * 2 % 5], size=0.05)


def build(scene, screen_dir=None, laptop_screen=True):
    """returns the laptop screen object (or None).  screen_dir: folder of s_####.png frames for the screen"""
    # world: dim HDRI for believable reflections
    hdri_world("art_studio", strength=0.035)
    # shell
    floor = tex_mat("floor", "wood_floor", tint=(0.75, 0.6, 0.48), scale=1.0)
    wallm = tex_mat("wall", "painted_plaster_wall", tint=(0.34, 0.40, 0.52), scale=1.0)
    plane("floor", (6, 6), (0, 0, 0), (0, 0, 0), floor, uv_scale=0.6)
    plane("wall_back", (6, 3.2), (0, WALL_Y, 1.6), (math.radians(90), 0, 0), wallm, uv_scale=0.7)
    plane("wall_left", (6, 3.2), (-1.7, 0, 1.6), (math.radians(90), 0, math.radians(90)), wallm, uv_scale=0.7)
    # front wall (seen in the over-the-shoulder screen shots): night window + shelf
    plane("wall_front", (6, 3.2), (0, FRONT_Y, 1.6), (math.radians(90), 0, math.radians(180)), wallm, uv_scale=0.7)
    win = emit_mat("window", (1, 1, 1), 1.0); wn = win.node_tree
    wi = wn.nodes.new("ShaderNodeTexImage"); wi.image = bpy.data.images.load(os.path.join(SKILL_ASSETS, "window_night.png"))
    wn.links.new(wi.outputs["Color"], next(n for n in wn.nodes if n.type == "EMISSION").inputs["Color"])
    plane("window", (1.2, 0.9), (-0.45, FRONT_Y + 0.01, 1.45), (math.radians(90), 0, math.radians(180)), win)
    frm = flat("window_frame", (0.85, 0.84, 0.8), 0.4)
    for sx, sz, px, pz in ((1.28, 0.05, 0, 0.47), (1.28, 0.05, 0, -0.47), (0.05, 0.98, 0.62, 0), (0.05, 0.98, -0.62, 0), (0.035, 0.9, 0, 0)):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.45 + px, FRONT_Y + 0.03, 1.45 + pz)); o = bpy.context.object
        o.scale = (sx, 0.05, sz); o.data.materials.append(frm)
    asset("wooden_bookshelf_worn", (0.9, FRONT_Y + 0.3, 0), rot_z=180)
    asset("potted_plant_02", (-1.3, FRONT_Y + 0.4, 0), rot_z=10)
    # furniture + props: the character sits behind the desk (+Y side) facing the camera (-Y), like the reference
    asset("wooden_table_02", (0, 0, 0))
    asset("modern_arm_chair_01", (0, SEAT_Y + 0.08, 0), rot_z=0, scale=0.95)
    screen = laptop((0.0, 0.1, DESK_Z), rot_z=180, seq_dir=screen_dir) if laptop_screen else None
    asset("desk_lamp_arm_01", (0.47, 0.18, DESK_Z), rot_z=210)
    asset("decorative_book_set_01", (0.5, -0.12, DESK_Z), rot_z=90, scale=0.9)
    asset("stationery_supplies", (0.36, -0.22, DESK_Z + 0.074), rot_z=15)
    asset("standing_picture_frame_01", (-0.3, -0.18, DESK_Z), rot_z=160)
    asset("office_notepads", (0.32, -0.05, DESK_Z), rot_z=-10, keep=["note_stack", "note_sheet"])
    asset("potted_plant_02", (1.0, 0.9, 0), rot_z=40)
    asset("wooden_bookshelf_worn", (-1.2, WALL_Y - 0.32, 0), rot_z=0)
    asset("wall_clock", (-0.55, WALL_Y, 1.75), rot_z=0)
    corkboard(0.25, WALL_Y, 1.55)
    fairy_lights(-1.0, 1.0, 2.05, 0.22, WALL_Y - 0.015)
    # lights: warm desk lamp on him, cool laptop glow on his face, blue rim from behind, soft front fill
    light("SPOT", "lamp_key", (0.38, 0.12, DESK_Z + 0.55), 35, (1.0, 0.70, 0.42), size=0.05, spot=110,
          target=(0.0, SEAT_Y, 1.05))
    light("AREA", "screen_glow", (0.0, 0.16, DESK_Z + 0.14), 6, (1.0, 0.97, 0.9), size=0.28, target=(0.0, SEAT_Y, 1.2))   # light-theme screen
    light("AREA", "rim", (0.7, WALL_Y - 0.15, 1.6), 25, (0.45, 0.55, 1.0), size=0.8, target=(0.0, SEAT_Y, 1.1))
    light("AREA", "fill", (0.3, -1.8, 1.4), 18, (1.0, 0.85, 0.7), size=1.5, target=(0, SEAT_Y, 1.0))
    return screen


def laptop(loc, rot_z=0.0, seq_dir=None, W=0.32, D=0.22, H=0.014, LIDH=0.205, tilt=15):
    """modern aluminium laptop, user side -Y (before rot_z).  The screen plays screen/s_####.png (one per film frame)."""
    root = bpy.data.objects.new("laptop", None); bpy.context.scene.collection.objects.link(root)
    alu = bpy.data.materials.new("alu"); alu.use_nodes = True
    b = next(n for n in alu.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (0.62, 0.63, 0.65, 1); b.inputs["Metallic"].default_value = 1.0; b.inputs["Roughness"].default_value = 0.3
    keym = flat("keys", (0.025, 0.025, 0.028), 0.55); bez = flat("bezel", (0.01, 0.01, 0.012), 0.15); pad = flat("trackpad", (0.5, 0.51, 0.53), 0.35)
    def box(name, size, loc_, mat_, parent, bevel=0.003):
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc_); o = bpy.context.object; o.name = name; o.scale = size
        bpy.ops.object.transform_apply(scale=True)
        bv = o.modifiers.new("bevel", "BEVEL"); bv.width = bevel; bv.segments = 3
        o.data.materials.append(mat_); o.parent = parent
        for p in o.data.polygons:
            p.use_smooth = True
        return o
    box("lap_base", (W, D, H), (0, 0, H / 2), alu, root, 0.004)
    # keyboard: 5 rows x 13 keys + space bar, set toward the hinge; trackpad toward the user
    kw, kp = 0.0175, 0.0205
    for r in range(5):
        for c in range(13):
            box(f"key{r}_{c}", (kw, kw, 0.003), (-6 * kp + c * kp, 0.07 - r * kp, H + 0.0012), keym, root, 0.0012)
    box("space", (kp * 6 - 0.003, kw, 0.003), (0, 0.07 - 5 * kp, H + 0.0012), keym, root, 0.0012)
    box("pad", (0.115, 0.07, 0.0008), (0, -0.068, H + 0.0002), pad, root, 0.001)
    # lid hinged at the back edge
    hinge = bpy.data.objects.new("lap_hinge", None); bpy.context.scene.collection.objects.link(hinge)
    hinge.parent = root; hinge.location = (0, D / 2 - 0.004, H); hinge.rotation_euler.x = math.radians(-tilt)
    box("lap_lid", (W, 0.006, LIDH), (0, 0.003, LIDH / 2), alu, hinge, 0.004)
    box("lap_bezel", (W - 0.008, 0.0012, LIDH - 0.008), (0, -0.0003, LIDH / 2), bez, hinge, 0.001)
    sw, sh = 0.29, 0.29 * 900 / 1440
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, -0.0011, LIDH / 2 + 0.004), rotation=(math.radians(90), 0, 0))
    scr = bpy.context.object; scr.name = "lap_screen"; scr.scale = (sw, sh, 1); scr.parent = hinge
    m = bpy.data.materials.new("screen"); m.use_nodes = True; nt = m.node_tree
    sb = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    sb.inputs["Base Color"].default_value = (0, 0, 0, 1); sb.inputs["Roughness"].default_value = 0.08
    sb.inputs["Coat Weight"].default_value = 0.6; sb.inputs["Coat Roughness"].default_value = 0.03
    im = nt.nodes.new("ShaderNodeTexImage")
    d = seq_dir or p("screen")
    if os.path.exists(os.path.join(d, "s_0001.png")):          # an animated screen; otherwise a soft blank glow
        im.image = bpy.data.images.load(os.path.join(d, "s_0001.png")); im.image.source = "SEQUENCE"
        n = len(glob.glob(os.path.join(d, "s_*.png")))
        im.image_user.frame_duration = n; im.image_user.frame_start = 1; im.image_user.use_auto_refresh = True
        nt.links.new(im.outputs["Color"], sb.inputs["Emission Color"])
    else:
        sb.inputs["Emission Color"].default_value = (0.92, 0.92, 0.9, 1)
    sb.inputs["Emission Strength"].default_value = 0.85
    scr.data.materials.append(m)
    root.location = loc; root.rotation_euler.z = math.radians(rot_z)
    return scr


def corkboard(x, y, z, w=0.7, h=0.48):
    cork = bpy.data.materials.new("cork"); cork.use_nodes = True
    b = next(n for n in cork.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); nt = cork.node_tree
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 180; nz.inputs["Detail"].default_value = 8
    ramp = nt.nodes.new("ShaderNodeValToRGB"); ramp.color_ramp.elements[0].color = (0.25, 0.14, 0.07, 1); ramp.color_ramp.elements[1].color = (0.55, 0.36, 0.2, 1)
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.9
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.3
    nt.links.new(nz.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    frame = flat("cork_frame", (0.12, 0.07, 0.04), 0.5)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y - 0.012, z)); o = bpy.context.object; o.scale = (w + 0.04, 0.02, h + 0.04)
    o.data.materials.append(frame)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y - 0.024, z)); o = bpy.context.object; o.scale = (w, 0.008, h)
    o.data.materials.append(cork)
    import random
    rnd = random.Random(4)
    cols = [(1.0, 0.85, 0.3), (1.0, 0.5, 0.6), (0.5, 0.85, 1.0), (0.6, 0.95, 0.5), (1.0, 0.65, 0.3)]
    for i in range(9):
        px = x - w / 2 + 0.08 + (i % 3) * (w - 0.16) / 2 + rnd.uniform(-0.04, 0.04)
        pz = z + h / 2 - 0.1 - (i // 3) * (h - 0.2) / 2 + rnd.uniform(-0.03, 0.03)
        m = bpy.data.materials.new(f"note{i}"); m.use_nodes = True
        nb = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); nb.inputs["Base Color"].default_value = (*cols[i % 5], 1)
        nb.inputs["Roughness"].default_value = 0.8
        bpy.ops.mesh.primitive_plane_add(size=0.1, location=(px, y - 0.03, pz), rotation=(math.radians(90), rnd.uniform(-0.15, 0.15), 0))
        n = bpy.context.object; n.data.materials.append(m)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.006, location=(px, y - 0.033, pz + 0.04), segments=10, ring_count=6)
        pin = bpy.context.object; pm = flat(f"pin{i}", (0.8, 0.08, 0.08), 0.25)
        pin.data.materials.append(pm)
