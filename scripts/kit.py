"""Generic scene kit (runs inside Blender): Poly Haven models + PBR textures, HDRI world, lights, planes.
Every set (room.py, outdoor.py, your own) builds on these."""
import glob, math, os
import bpy
from mathutils import Vector
from paths import ASSETS as A, SCRIPTS

SKILL_ASSETS = os.path.join(os.path.dirname(SCRIPTS), "assets")


def asset(aid, loc=(0, 0, 0), rot_z=0.0, scale=1.0, keep=None, drop=None):
    """import a downloaded model under one empty; keep/drop filter mesh names by substring"""
    before = set(bpy.data.objects)
    d = os.path.join(A, aid)
    if not os.path.isdir(d):
        raise FileNotFoundError(f"asset {aid} not downloaded: run  python fetch.py model {aid}")
    g = glob.glob(os.path.join(d, "*.gltf")); b = glob.glob(os.path.join(d, "*.blend"))
    if g:
        bpy.ops.import_scene.gltf(filepath=g[0])
    else:
        with bpy.data.libraries.load(b[0]) as (src, dst):
            dst.objects = src.objects
        for o in dst.objects:
            if o:
                bpy.context.scene.collection.objects.link(o)
    new = [o for o in bpy.data.objects if o not in before]
    for o in list(new):
        if o.type == "MESH" and ((keep and not any(k in o.name for k in keep)) or (drop and any(k in o.name for k in drop))):
            new.remove(o); bpy.data.objects.remove(o)
    root = bpy.data.objects.new(aid, None); bpy.context.scene.collection.objects.link(root)
    for o in new:
        if o.parent is None:
            o.parent = root
    root.location = loc; root.rotation_euler.z = math.radians(rot_z); root.scale = (scale,) * 3
    return root, new


def tex_mat(name, tdir, tint=(1, 1, 1), scale=1.0, rough_mul=1.0, box=False):
    """box=True: tri-planar mapping from object coords (for procedural meshes without UVs)"""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (scale,) * 3
    nt.links.new(tc.outputs["Object" if box else "UV"], mp.inputs["Vector"])
    def img(pat, color=True):
        f = glob.glob(os.path.join(A, tdir, f"*{pat}*"))
        if not f:
            return None
        n = nt.nodes.new("ShaderNodeTexImage"); n.image = bpy.data.images.load(f[0])
        if box:
            n.projection = "BOX"; n.projection_blend = 0.3
        if not color:
            n.image.colorspace_settings.name = "Non-Color"
        nt.links.new(mp.outputs["Vector"], n.inputs["Vector"]); return n
    d = img("diff"); r = img("rough", False); nm = img("nor_gl", False)
    if d:
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"; mix.inputs["Factor"].default_value = 1
        nt.links.new(d.outputs["Color"], mix.inputs[6]); mix.inputs[7].default_value = (*tint, 1)
        nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    if r:
        mm = nt.nodes.new("ShaderNodeMath"); mm.operation = "MULTIPLY"; mm.inputs[1].default_value = rough_mul
        nt.links.new(r.outputs["Color"], mm.inputs[0]); nt.links.new(mm.outputs[0], b.inputs["Roughness"])
    if nm:
        nn = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(nm.outputs["Color"], nn.inputs["Color"]); nt.links.new(nn.outputs["Normal"], b.inputs["Normal"])
    return m


def plane(name, size, loc, rot, mat, uv_scale=1.0):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object; o.name = name; o.scale = (size[0], size[1], 1)
    bpy.ops.object.transform_apply(scale=True)
    for l in o.data.uv_layers.active.data:
        l.uv = (l.uv[0] * size[0] * uv_scale, l.uv[1] * size[1] * uv_scale)
    o.data.materials.append(mat); return o


def flat(name, col, rough):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough
    return m


def emit_mat(name, col, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial"); e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*col, 1); e.inputs["Strength"].default_value = strength
    nt.links.new(e.outputs[0], o.inputs["Surface"]); return m


def light(kind, name, loc, energy, col, size=0.05, rot=(0, 0, 0), spot=None, target=None):
    ld = bpy.data.lights.new(name, kind); ld.energy = energy; ld.color = col
    if kind == "AREA":
        ld.size = size
    else:
        ld.shadow_soft_size = size
    if spot:
        ld.spot_size = math.radians(spot); ld.spot_blend = 0.6
    ob = bpy.data.objects.new(name, ld); bpy.context.scene.collection.objects.link(ob)
    ob.location = loc; ob.rotation_euler = rot
    if target:
        ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob




def hdri_world(name, strength=1.0, rot_z=0.0, background=True):
    """world lit by a downloaded HDRI (python fetch.py hdri <name>).  strength ~1 outdoors by day, ~0.03 for a dim
    night interior (reflections only).  rot_z turns the sky so the sun / mountains sit where the shot needs them."""
    w = bpy.context.scene.world or bpy.data.worlds.new("world"); bpy.context.scene.world = w; w.use_nodes = True
    nt = w.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld"); bg = nt.nodes.new("ShaderNodeBackground"); env = nt.nodes.new("ShaderNodeTexEnvironment")
    hits = glob.glob(os.path.join(A, f"{name}*.hdr")) + glob.glob(os.path.join(A, f"{name}*.exr"))
    if not hits:
        raise FileNotFoundError(f"HDRI {name} not downloaded: run  python fetch.py hdri {name}")
    env.image = bpy.data.images.load(hits[0])
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value[2] = math.radians(rot_z)
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
    bg.inputs["Strength"].default_value = strength
    nt.links.new(env.outputs["Color"], bg.inputs["Color"]); nt.links.new(bg.outputs[0], out.inputs["Surface"])
    if not background:                       # light from the HDRI but show a plain dark backdrop to camera
        lp = nt.nodes.new("ShaderNodeLightPath"); mix = nt.nodes.new("ShaderNodeMixShader"); dark = nt.nodes.new("ShaderNodeBackground")
        dark.inputs["Color"].default_value = (0.01, 0.01, 0.012, 1)
        nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0]); nt.links.new(bg.outputs[0], mix.inputs[1]); nt.links.new(dark.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return env


def sun(energy=3.5, elevation=35, azimuth=-40, color=(1.0, 0.95, 0.88), angle=1.5):
    """sun lamp for crisp outdoor shadows; match elevation/azimuth to the sun in the HDRI"""
    ld = bpy.data.lights.new("sun", "SUN"); ld.energy = energy; ld.color = color; ld.angle = math.radians(angle)
    ob = bpy.data.objects.new("sun", ld); bpy.context.scene.collection.objects.link(ob)
    ob.rotation_euler = (math.radians(90 - elevation), 0, math.radians(azimuth))
    return ob
