"""Shared render/camera setup (imported inside Blender)."""
import math
import bpy
from mathutils import Vector


def setup(sc, pct=100, samples=48, fps=30):
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1920, 1080, pct
    sc.render.fps = fps
    ee = sc.eevee; ee.taa_render_samples = samples
    for a, v in (("use_raytracing", True), ("use_shadows", True), ("fast_gi_method", "GLOBAL_ILLUMINATION")):
        try:
            setattr(ee, a, v)
        except Exception:
            pass
    for a, v in (("use_bokeh_jittered", True), ("bokeh_overblur", 0.0)):     # accurate DOF: no glow ring around in-focus edges
        try:
            setattr(ee, a, v)
        except Exception:
            pass
    sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
    sc.view_settings.view_transform = "AgX"; sc.view_settings.exposure = 0.0
    try:
        sc.view_settings.look = "AgX - Punchy"
    except TypeError:
        pass
    sc.render.image_settings.file_format = "PNG"


def camera(sc, fstop=2.8):
    cd = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
    cd.dof.use_dof = True; cd.dof.aperture_fstop = fstop; cd.clip_start = 0.01
    tgt = bpy.data.objects.new("cam_target", None); sc.collection.objects.link(tgt)
    tc = cam.constraints.new("TRACK_TO"); tc.target = tgt; tc.track_axis = "TRACK_NEGATIVE_Z"; tc.up_axis = "UP_Y"
    cd.dof.focus_object = tgt
    return cam, tgt


def key_cam(cam, tgt, t, pos, look, lens=None, fps=30):
    fr = t * fps + 1
    cam.location = pos; cam.keyframe_insert("location", frame=fr)
    tgt.location = look; tgt.keyframe_insert("location", frame=fr)
    if lens:
        cam.data.lens = lens; cam.data.keyframe_insert("lens", frame=fr)


