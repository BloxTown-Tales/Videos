"""Sets, looks, props and effects for the bounce renderer (Blender side).

Looks (LOOKS, chosen per set in SET_LOOK, overridable from bake.json "look" or --look):
    day       Roblox Future daylight: warm sun (2 deg penumbra), blue-violet ambient, bloom 0.3, sat 1.1x,
              pale-cyan distance haze from 60 studs, light DOF on mediums/close-ups.
    night     moonlit baseplate: same strong key (the floor stays lime), dark navy ambient, bloom 0.6,
              sat 1.5x + contrast, dark blue haze, heavy DOF.
    interior  pastel high key: +0.7 EV, soft key, sat 0.85, warm-pink lift, bloom on highlights.
Sets
    baseplate        Roblox 2022 baseplate (lime, inset rounded squares) under a cloud sky, voxel pines,
                     stepped grey/lavender pillars, pastel blocks far away.
    baseplate_night  the Forsaken-slap look: same floor, navy sky with grey 4-point stars, lavender stepped
                     pillars, dark voxel pines, a few neon glows.
    driveway         suburban: brick house with a white garage door, concrete driveway, lawn, mulch + bushes,
                     road with double yellow, houses across the street and far rows, low-poly pines, clouds.
Props: dict(kind="box", pos=(x,y,z_bottom), size=(sx,sy,sz), color="#rrggbb", yaw=deg)
Effects (keyed per frame at build time, see build_effects):
    dust     t, pos, n=7, size=0.55, spread=2.0, dur=0.45
    sparkle  t, pos, size=0.8, hold=3 (frames), n=1, area=0 (studs), every=4.5 (frames between stars)
    impact   t, pos, radius=1.6, n=7, style="burst" (radial strokes facing camera) | "ground" (arcs on floor), frames=2
    flash    handled in tools/post.py (t, color="#ffffff", half=3 frames, peak=1.0)
"""
import math
import os
import random
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

# ------------------------------------------------------------------ looks

LOOKS = {
    "day": dict(
        exposure=0.0, sat=1.1, contrast=0.04, lift=(0.0, 0.0, 0.0),
        bloom=0.3, bloom_threshold=0.9, bloom_size=0.55,
        haze=dict(color="#cfe6f4", start=60.0, scale=160.0, max=0.72),
        dof=((18.0, 0.0), (10.0, 3.0), (5.5, 6.0)),           # (framed height studs, background blur px @540)
        sun=dict(energy=2.75, elev=52.0, az=-38.0, color="#fff1dc", angle=2.0),
        ambient=dict(color="#a7aef0", strength=0.62),
    ),
    "night": dict(
        # measured on slap f10/f45: floor (88,196,72) = the plain baseplate colour fully lit, sky (3,12,22),
        # pillars (92,87,140), far pines (15,32,39) = sunk into a dark teal haze. The "1.4-1.6x saturation" is
        # saturated albedos against near-black, not a heavy grade: keep the grade mild.
        exposure=0.0, sat=1.12, contrast=0.1, lift=(0.0, 0.0, 0.0),
        bloom=0.6, bloom_threshold=0.9, bloom_size=0.6,
        haze=dict(color="#0f2029", start=30.0, scale=50.0, max=0.85),
        dof=((18.0, 1.5), (10.0, 6.5), (5.5, 10.0)),
        sun=dict(energy=4.5, elev=50.0, az=35.0, color="#eef0ff", angle=2.0),
        ambient=dict(color="#565cb0", strength=0.36),
    ),
    "interior": dict(
        exposure=0.7, sat=0.85, contrast=-0.06, lift=(0.035, 0.012, 0.02),
        bloom=0.4, bloom_threshold=0.85, bloom_size=0.5,
        haze=None,
        dof=((16.0, 0.0), (10.0, 2.0), (5.5, 4.0)),
        sun=dict(energy=1.8, elev=60.0, az=-20.0, color="#fff4ec", angle=6.0),
        ambient=dict(color="#f2e4ec", strength=0.9),
    ),
}
LOOKS["hall"] = dict(          # school interiors: bright even fluorescent key, clean whites, colour from the props
    exposure=0.05, sat=1.05, contrast=0.04, lift=(0.0, 0.0, 0.0),
    bloom=0.35, bloom_threshold=0.92, bloom_size=0.5, haze=None,
    dof=((16.0, 0.0), (10.0, 2.5), (5.5, 5.0)),
    sun=dict(energy=0.0, elev=70.0, az=-30.0, color="#fff6ea", angle=8.0, shadow=False),
    ambient=dict(color="#eef0ff", strength=0.55), lights=1.0)
LOOKS["hall_night"] = dict(    # same rooms after hours: lights off, moonlight through the windows, exit signs
    exposure=0.0, sat=1.1, contrast=0.08, lift=(0.0, 0.0, 0.0),
    bloom=0.6, bloom_threshold=0.85, bloom_size=0.6, haze=None,
    dof=((16.0, 1.5), (10.0, 5.0), (5.5, 8.0)),
    sun=dict(energy=0.0, elev=40.0, az=40.0, color="#9fb4ff", angle=4.0, shadow=False),
    ambient=dict(color="#5a6cc0", strength=0.9), lights=0.4, night=True)
LOOKS["room"] = dict(          # bedroom: warm lamp + window daylight
    exposure=0.3, sat=1.05, contrast=0.04, lift=(0.01, 0.0, 0.0),
    bloom=0.4, bloom_threshold=0.9, bloom_size=0.5, haze=None,
    dof=((16.0, 0.0), (10.0, 3.0), (5.5, 5.5)),
    sun=dict(energy=0.0, elev=40.0, az=-30.0, color="#fff1dc", angle=4.0, shadow=False),
    ambient=dict(color="#f6ecf0", strength=0.6), lights=1.0)
LOOKS["dusk"] = dict(          # sunset: orange-pink sky, low warm sun, long shadows (the maze gates closing)
    exposure=0.05, sat=1.15, contrast=0.06, lift=(0.01, 0.0, 0.0),
    bloom=0.45, bloom_threshold=0.85, bloom_size=0.6,
    haze=dict(color="#f2a37a", start=50.0, scale=140.0, max=0.7),
    dof=((18.0, 0.0), (10.0, 3.0), (5.5, 6.0)),
    sun=dict(energy=3.2, elev=14.0, az=-70.0, color="#ffb070", angle=2.5),
    ambient=dict(color="#b48ad8", strength=0.55),
    sky=[(0.0, "#ffcf8a"), (0.05, "#ff9a62"), (0.2, "#e2607a"), (0.55, "#6a4aa8"), (1.0, "#2d2a6e")],
    clouds=[(0.5, "#d9879a"), (0.75, "#ffd2a8")])
LOOKS["aerial"] = dict(LOOKS["day"], haze=None,
                       dof=((18.0, 0.0), (10.0, 0.0), (5.5, 0.0)))     # high aerials: no haze wash, no blur
LOOKS["town_night"] = dict(    # small town main street after dark: midnight navy sky, cold moon, #0A101A fog,
    exposure=0.12, sat=1.06, contrast=0.09, lift=(0.004, 0.005, 0.011),    # warm windows and amber streetlights
    bloom=0.55, bloom_threshold=0.82, bloom_size=0.62,
    haze=dict(color="#0A101A", start=18.0, scale=62.0, max=0.80),
    dof=((18.0, 1.5), (10.0, 6.0), (5.5, 10.0)),
    sun=dict(energy=1.15, elev=46.0, az=34.0, color="#9db2ea", angle=3.0),
    ambient=dict(color="#2c3858", strength=0.52),
    sky=[(0.0, "#0b1524"), (0.08, "#060b16"), (0.35, "#04070F"), (1.0, "#04070F")],
    night=True)
SET_LOOK = {"baseplate": "day", "baseplate_night": "night", "driveway": "day", "interior": "interior",
            "school_hall": "hall", "school_hall_night": "hall_night", "cafeteria": "hall", "bedroom": "room",
            "park": "day", "school_front": "day", "town_street": "town_night", "town_street_night": "town_night"}


def look_for(set_name, override=None):
    """Look dict for a set; override: a look name or a dict of keys to replace (from bake.json "look")."""
    base = SET_LOOK.get(set_name, "night" if str(set_name).endswith("night") else "day")
    jp = os.path.join(HERE, "setlib", str(set_name) + ".json")          # saved sets declare their look
    if set_name not in SET_LOOK and os.path.exists(jp):
        import json
        base = json.load(open(jp, encoding="utf8")).get("look", base)
    if isinstance(override, str):
        base, override = override, None
    lk = {k: (dict(v) if isinstance(v, dict) else v) for k, v in LOOKS[base].items()}
    lk["name"] = base
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(lk.get(k), dict):
            lk[k].update(v)
        else:
            lk[k] = v
    return lk


# ------------------------------------------------------------------ basics


def hexcol(h, a=1.0):
    if not isinstance(h, str):
        return tuple(h) if len(h) == 4 else (h[0], h[1], h[2], a)
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c]
    return (c[0], c[1], c[2], a)


def mat(name, color, rough=0.6, emit=0.0, spec=0.35):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = hexcol(color)
    b.inputs["Roughness"].default_value = rough
    try:
        b.inputs["Specular IOR Level"].default_value = spec
    except KeyError:
        pass
    if emit:
        b.inputs["Emission Color"].default_value = hexcol(color)
        b.inputs["Emission Strength"].default_value = emit
    return m


def emit_mat(name, color, strength=1.0, alpha=1.0):
    """Pure emission (effects, glows, stars): no shading, no haze, optional alpha."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = hexcol(color)
    em.inputs["Strength"].default_value = strength
    if alpha < 1.0:
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        mix.inputs[0].default_value = alpha
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
        try:
            m.surface_render_method = "BLENDED"
        except Exception:
            pass
    else:
        nt.links.new(em.outputs[0], out.inputs["Surface"])
    m["no_haze"] = True
    return m


def _link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def box(name, loc, size, material, yaw=0.0, bevel=0.06):
    me = bpy.data.meshes.new(name)
    sx, sy, sz = size[0] / 2, size[1] / 2, size[2] / 2
    v = [(-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz),
         (-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    me.from_pydata(v, [], f)
    me.materials.append(material)
    ob = _link(bpy.data.objects.new(name, me))
    ob.location = loc
    ob.rotation_euler = (0, 0, math.radians(yaw))
    if bevel:
        md = ob.modifiers.new("bevel", "BEVEL")
        md.width = bevel
        md.segments = 2
    return ob


class Batch:
    """Many boxes / prisms merged into one mesh per material (hundreds of set pieces at the cost of a few objects)."""

    def __init__(self, name):
        self.name = name
        self.parts = {}     # material -> (verts, faces)

    def box(self, center, size, material, yaw=0.0):
        cx, cy, cz = center
        sx, sy, sz = size[0] / 2, size[1] / 2, size[2] / 2
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        vs, fs = self.parts.setdefault(material, ([], []))
        o = len(vs)
        for (x, y, z) in ((-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz),
                          (-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)):
            vs.append((cx + x * c - y * s, cy + x * s + y * c, cz + z))
        for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            fs.append(tuple(o + i for i in f))

    def cone(self, center, r0, r1, h, material, sides=7, rot=0.0):
        """Frustum (r1=0: cone) standing on center (bottom centre)."""
        cx, cy, cz = center
        vs, fs = self.parts.setdefault(material, ([], []))
        o = len(vs)
        for k in range(sides):
            a = rot + 2 * math.pi * k / sides
            vs.append((cx + r0 * math.cos(a), cy + r0 * math.sin(a), cz))
        top = []
        if r1 > 1e-4:
            for k in range(sides):
                a = rot + 2 * math.pi * k / sides
                vs.append((cx + r1 * math.cos(a), cy + r1 * math.sin(a), cz + h))
            for k in range(sides):
                k2 = (k + 1) % sides
                fs.append((o + k, o + k2, o + sides + k2, o + sides + k))
            fs.append(tuple(o + sides + k for k in range(sides)))
        else:
            vs.append((cx, cy, cz + h))
            for k in range(sides):
                fs.append((o + k, o + (k + 1) % sides, o + sides))
        fs.append(tuple(o + k for k in reversed(range(sides))))

    def build(self, shadows=True):
        obs = []
        for m, (vs, fs) in self.parts.items():
            me = bpy.data.meshes.new(self.name)
            me.from_pydata(vs, [], fs)
            me.materials.append(m)
            me.update()
            ob = _link(bpy.data.objects.new(self.name, me))
            if not shadows:
                ob.visible_shadow = False
            obs.append(ob)
        return obs


def plane(name, x0, y0, x1, y1, z, material):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)])
    me.materials.append(material)
    return _link(bpy.data.objects.new(name, me))


# ------------------------------------------------------------------ baseplate texture

STUD_PITCH = 1.36  # studs between square centres: slap f10 floor rows give pitch/camera-height 0.38 with h 3.6


def _stud_images(px=256):
    """Colour + height for one tile of the Roblox 2022 baseplate: a lime plate with one inset rounded square
    (48 % of the pitch, corner radius 30 % of its half size), a dark-green groove ring around it, the square
    floor a touch lighter. Measured from slap f10/f45: plate (82,184,72), square (90,199,72), groove ~#2e8f2c."""
    import numpy as np
    y, x = np.mgrid[0:px, 0:px].astype(np.float32) / px
    cx, cy = x - 0.5, y - 0.5
    half, rad = 0.235, 0.075
    qx, qy = np.abs(cx) - (half - rad), np.abs(cy) - (half - rad)
    d = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2) + np.minimum(np.maximum(qx, qy), 0) - rad
    plate = np.array(hexcol("#58bb47")[:3], np.float32)
    floor = np.array(hexcol("#5fc44c")[:3], np.float32)
    groove = np.array(hexcol("#17681a")[:3], np.float32)
    inside = np.clip(0.5 - d / 0.006, 0, 1)[..., None]
    col = floor * inside + plate * (1 - inside)
    ring = np.exp(-((d + 0.011) / 0.019) ** 2)[..., None]          # groove just inside the edge
    col = col * (1 - ring) + groove * ring
    halo = (np.exp(-np.maximum(d, 0) / 0.03) * (d > 0))[..., None]  # soft shade on the plate around the edge
    col = col * (1 - 0.12 * halo)
    # height: plate 1, recess 0 with a short rounded wall
    h = np.clip((d + 0.012) / 0.024, 0, 1)
    h = h * h * (3 - 2 * h)
    rgba = np.concatenate([col, np.ones_like(col[..., :1])], -1)
    img = bpy.data.images.new("stud_col", px, px, alpha=False, float_buffer=True)
    img.pixels.foreach_set(rgba.astype(np.float32).ravel())
    himg = bpy.data.images.new("stud_h", px, px, alpha=False, float_buffer=True)
    hh = np.repeat(h[..., None], 3, -1)
    himg.pixels.foreach_set(np.concatenate([hh, np.ones_like(hh[..., :1])], -1).astype(np.float32).ravel())
    try:
        himg.colorspace_settings.name = "Non-Color"
    except Exception:
        pass
    img.update()
    himg.update()
    return img, himg


def baseplate(size=1600.0, pitch=STUD_PITCH):
    ob = plane("baseplate", -size / 2, -size / 2, size / 2, size / 2, 0, bpy.data.materials.new("baseplate"))
    m = ob.data.materials[0]
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.62
    try:
        b.inputs["Specular IOR Level"].default_value = 0.3
    except KeyError:
        pass
    col, hgt = _stud_images()
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / pitch, 1 / pitch, 1)
    mp.inputs["Location"].default_value = (0.5, 0.5, 0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = col
    tx.interpolation = "Smart"
    th = nt.nodes.new("ShaderNodeTexImage")
    th.image = hgt
    th.interpolation = "Smart"
    for t in (tx, th):
        nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.45
    bump.inputs["Distance"].default_value = 0.05
    nt.links.new(th.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    nt.links.new(tx.outputs["Color"], b.inputs["Base Color"])
    return ob


# ------------------------------------------------------------------ procedural ground materials


def _noise_mat(name, c1, c2, scale=40.0, rough=0.85, speck=None, speck_scale=260.0, bump=0.0, detail=4.0):
    """Two-colour noise material (concrete, asphalt, lawn, mulch); optional dark speckles and bump."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    try:
        b.inputs["Specular IOR Level"].default_value = 0.25
    except KeyError:
        pass
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale / 100.0
    nz.inputs["Detail"].default_value = detail
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = hexcol(c1)
    ramp.color_ramp.elements[1].position = 0.65
    ramp.color_ramp.elements[1].color = hexcol(c2)
    nt.links.new(nz.outputs["Fac"], ramp.inputs[0])
    col = ramp.outputs[0]
    if speck:
        vz = nt.nodes.new("ShaderNodeTexNoise")
        vz.inputs["Scale"].default_value = speck_scale / 100.0 * 10
        vz.inputs["Detail"].default_value = 2.0
        nt.links.new(tc.outputs["Object"], vz.inputs["Vector"])
        r2 = nt.nodes.new("ShaderNodeValToRGB")
        r2.color_ramp.elements[0].position = 0.3
        r2.color_ramp.elements[0].color = (1, 1, 1, 1)
        r2.color_ramp.elements[1].position = 0.36
        r2.color_ramp.elements[1].color = (0, 0, 0, 1)
        nt.links.new(vz.outputs["Fac"], r2.inputs[0])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        nt.links.new(r2.outputs[0], mix.inputs[0])
        nt.links.new(col, mix.inputs[6])
        mix.inputs[7].default_value = hexcol(speck)
        col = mix.outputs[2]
    nt.links.new(col, b.inputs["Base Color"])
    if bump:
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = 0.02
        nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


TEX = os.path.join(ROOT, "assets", "textures")


def tex_mat(name, kind, tile=10.0, tint="#ffffff", tint_mix=0.0, bright=1.0, rough=0.85, normal=0.6):
    """Image-textured ground (assets/textures/<kind>_col.jpg + _nrm.jpg, CC0), tiled every `tile` studs in object
    space (planes/batches sit at the origin, so this is world space), optionally tinted toward a Roblox colour."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    try:
        b.inputs["Specular IOR Level"].default_value = 0.25
    except KeyError:
        pass
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0 / tile, 1.0 / tile, 1.0 / tile)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    col = nt.nodes.new("ShaderNodeTexImage")
    col.image = bpy.data.images.load(os.path.join(TEX, kind + "_col.jpg"), check_existing=True)
    nt.links.new(mp.outputs["Vector"], col.inputs["Vector"])
    out = col.outputs["Color"]
    if tint_mix > 0:
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "COLOR"
        mix.inputs[0].default_value = tint_mix
        nt.links.new(out, mix.inputs[6])
        mix.inputs[7].default_value = hexcol(tint)
        out = mix.outputs[2]
    if abs(bright - 1.0) > 1e-3:
        bc = nt.nodes.new("ShaderNodeBrightContrast")
        bc.inputs["Bright"].default_value = bright - 1.0
        nt.links.new(out, bc.inputs["Color"])
        out = bc.outputs["Color"]
    nt.links.new(out, b.inputs["Base Color"])
    np_ = os.path.join(TEX, kind + "_nrm.jpg")
    if normal and os.path.exists(np_):
        nm = nt.nodes.new("ShaderNodeTexImage")
        nm.image = bpy.data.images.load(np_, check_existing=True)
        nm.image.colorspace_settings.name = "Non-Color"
        nt.links.new(mp.outputs["Vector"], nm.inputs["Vector"])
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = normal
        nt.links.new(nm.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], b.inputs["Normal"])
    return m


def grass_mat(name="grass"):
    return tex_mat(name, "grass", tile=9.0, tint="#7fd13b", tint_mix=0.5, bright=1.28, rough=0.95, normal=0.8)


def concrete_mat(name="concrete", tint="#c9c5cf"):
    return tex_mat(name, "concrete", tile=12.0, tint=tint, tint_mix=0.25, bright=1.0, rough=0.9, normal=0.5)


def asphalt_mat(name="asphalt"):
    return tex_mat(name, "asphalt", tile=10.0, tint="#44444c", tint_mix=0.2, bright=1.0, rough=0.85, normal=0.5)


def _brick_mat(name="brick", c1="#a66a5c", c2="#97604f", mortar="#d4c6c0", scale=1.7):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.85
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    # bricks on vertical faces: use (x + y, z) so walls facing either axis get bricks
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    add = nt.nodes.new("ShaderNodeMath")
    add.operation = "ADD"
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    nt.links.new(sep.outputs["X"], add.inputs[0])
    nt.links.new(sep.outputs["Y"], add.inputs[1])
    nt.links.new(add.outputs[0], comb.inputs["X"])
    nt.links.new(sep.outputs["Z"], comb.inputs["Y"])
    nt.links.new(comb.outputs[0], mp.inputs["Vector"])
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.inputs["Color1"].default_value = hexcol(c1)
    br.inputs["Color2"].default_value = hexcol(c2)
    br.inputs["Mortar"].default_value = hexcol(mortar)
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Mortar Size"].default_value = 0.035
    br.inputs["Brick Width"].default_value = 1.1
    br.inputs["Row Height"].default_value = 0.42
    br.offset = 0.5
    nt.links.new(mp.outputs["Vector"], br.inputs["Vector"])
    nt.links.new(br.outputs["Color"], b.inputs["Base Color"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.35
    bp.inputs["Distance"].default_value = 0.03
    nt.links.new(br.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


# ------------------------------------------------------------------ sky / lights


def sky(scene, kind, lk):
    """World: the camera sees a painted skybox (gradient + clouds, or navy + 4-point stars); everything else is lit
    by a flat ambient colour (blue-violet: that is what tints the shadows)."""
    w = bpy.data.worlds.new("sky")
    scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    L = nt.links.new
    out = nt.nodes.new("ShaderNodeOutputWorld")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nrm = nt.nodes.new("ShaderNodeVectorMath")
    nrm.operation = "NORMALIZE"
    L(tc.outputs["Generated"], nrm.inputs[0])
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    L(nrm.outputs[0], sep.inputs[0])

    def math(op, a, b=None, v=None):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = op
        for i, x in enumerate((a, b)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            else:
                L(x, n.inputs[i])
        return n.outputs[0]

    def ramp(fac, stops):
        r = nt.nodes.new("ShaderNodeValToRGB")
        els = r.color_ramp.elements
        while len(els) < len(stops):
            els.new(0.5)
        for e, (p, c) in zip(els, stops):
            e.position = p
            e.color = hexcol(c)
        L(fac, r.inputs[0])
        return r.outputs[0]

    def mixc(fac, a, b, blend="MIX"):
        n = nt.nodes.new("ShaderNodeMix")
        n.data_type = "RGBA"
        n.blend_type = blend
        for i, x in ((0, fac), (6, a), (7, b)):
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            elif isinstance(x, tuple):
                n.inputs[i].default_value = x
            else:
                L(x, n.inputs[i])
        return n.outputs[2]

    z = sep.outputs["Z"]
    # dome projection for clouds / stars: p = xy / (z + 0.12)
    zc = math("ADD", z, 0.12)
    zc = math("MAXIMUM", zc, 0.02)
    px = math("DIVIDE", sep.outputs["X"], zc)
    py = math("DIVIDE", sep.outputs["Y"], zc)
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    L(px, comb.inputs["X"])
    L(py, comb.inputs["Y"])
    dome = comb.outputs[0]
    if kind == "night":
        col = ramp(z, lk.get("sky") or [(0.0, "#0f2029"), (0.06, "#08141f"), (0.3, "#040c16"), (1.0, "#02060c")])
        # big sparse grey 4-point stars + a few small dots
        rot = nt.nodes.new("ShaderNodeVectorRotate")
        rot.rotation_type = "Z_AXIS"
        rot.inputs["Angle"].default_value = math_rad(17)
        L(dome, rot.inputs["Vector"])
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.voronoi_dimensions = "2D"
        vor.inputs["Scale"].default_value = 1.5
        vor.inputs["Randomness"].default_value = 0.7
        L(rot.outputs[0], vor.inputs["Vector"])
        d = nt.nodes.new("ShaderNodeVectorMath")
        d.operation = "SUBTRACT"
        L(rot.outputs[0], d.inputs[0])
        L(vor.outputs["Position"], d.inputs[1])
        ds = nt.nodes.new("ShaderNodeSeparateXYZ")
        L(d.outputs[0], ds.inputs[0])
        ax = math("POWER", math("ABSOLUTE", ds.outputs["X"]), 0.5)
        ay = math("POWER", math("ABSOLUTE", ds.outputs["Y"]), 0.5)
        astro = math("ADD", ax, ay)                     # astroid-like: small along the axes -> 4 points
        star = math("SUBTRACT", 1.0, math("DIVIDE", astro, 0.42))
        star = math("MAXIMUM", star, 0.0)
        star = math("POWER", star, 1.6)
        # keep only ~35 % of cells, random brightness
        cs = nt.nodes.new("ShaderNodeSeparateColor")
        L(vor.outputs["Color"], cs.inputs[0])
        keep = math("GREATER_THAN", cs.outputs[0], 0.78)
        star = math("MULTIPLY", star, keep)
        star = math("MULTIPLY", star, math("ADD", 0.45, math("MULTIPLY", cs.outputs[1], 0.5)))
        above = math("GREATER_THAN", z, 0.06)
        star = math("MULTIPLY", star, above)
        col = mixc(star, col, hexcol("#8a90b8"))
        # tiny dots
        vor2 = nt.nodes.new("ShaderNodeTexVoronoi")
        vor2.voronoi_dimensions = "2D"
        vor2.inputs["Scale"].default_value = 14.0
        L(dome, vor2.inputs["Vector"])
        dot = math("LESS_THAN", vor2.outputs["Distance"], 0.035)
        cs2 = nt.nodes.new("ShaderNodeSeparateColor")
        L(vor2.outputs["Color"], cs2.inputs[0])
        dot = math("MULTIPLY", dot, math("GREATER_THAN", cs2.outputs[0], 0.7))
        dot = math("MULTIPLY", dot, math("MULTIPLY", above, 0.0))
        col = mixc(dot, col, hexcol("#9aa0c8"))
    else:
        col = ramp(z, lk.get("sky") or [(0.0, "#cfe9f6"), (0.06, "#a9d6f6"), (0.25, "#5aa6f2"), (0.7, "#2a78e6")])
        # cumulus: fbm noise on the dome, thresholded, with a slightly grey-blue underside
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.noise_dimensions = "3D"
        nz.inputs["Scale"].default_value = 0.9
        nz.inputs["Detail"].default_value = 7.0
        nz.inputs["Roughness"].default_value = 0.58
        L(dome, nz.inputs["Vector"])
        cov = ramp(nz.outputs["Fac"], [(0.48, "#000000"), (0.62, "#ffffff")])
        cs = nt.nodes.new("ShaderNodeSeparateColor")
        L(cov, cs.inputs[0])
        cloud = cs.outputs[0]
        fade = math("MULTIPLY", math("SUBTRACT", z, 0.015), 9.0)
        fade = math("MINIMUM", math("MAXIMUM", fade, 0.0), 1.0)
        cloud = math("MULTIPLY", cloud, fade)
        shade = ramp(nz.outputs["Fac"], lk.get("clouds") or [(0.5, "#c8d6ea"), (0.75, "#ffffff")])
        col = mixc(math("MULTIPLY", cloud, 0.95), col, shade)
    cam_bg = nt.nodes.new("ShaderNodeBackground")
    cam_bg.inputs["Strength"].default_value = 1.0
    L(col, cam_bg.inputs["Color"])
    amb = lk["ambient"]
    light_bg = nt.nodes.new("ShaderNodeBackground")
    light_bg.inputs["Color"].default_value = hexcol(amb["color"])
    light_bg.inputs["Strength"].default_value = amb["strength"]
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    L(lp.outputs["Is Camera Ray"], mix.inputs[0])
    L(light_bg.outputs[0], mix.inputs[1])
    L(cam_bg.outputs[0], mix.inputs[2])
    L(mix.outputs[0], out.inputs["Surface"])
    return w


def math_rad(d):
    return math.radians(d)


def sun(energy=2.75, elev=52, az=-38, color="#fff1dc", angle=2.0, shadow=True):
    """az in camera terms: 0 = behind the default camera (+y side), negative = screen-left (+x)."""
    s = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    s.data.energy = energy
    s.data.angle = math.radians(angle)
    s.data.color = hexcol(color)[:3]
    s.data.use_shadow = shadow
    a, e = math.radians(az), math.radians(elev)
    d = Vector((-math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))
    s.rotation_mode = "QUATERNION"
    s.rotation_quaternion = d.to_track_quat("Z", "Y")
    try:
        s.data.shadow_maximum_resolution = 0.02
    except Exception:
        pass
    _link(s)
    return s


def point(loc, color, energy=300.0, radius=0.5):
    L = bpy.data.lights.new("glow", "POINT")
    L.energy = energy
    L.color = hexcol(color)[:3]
    L.shadow_soft_size = radius
    ob = _link(bpy.data.objects.new("glow", L))
    ob.location = loc
    return ob


# ------------------------------------------------------------------ haze


def apply_haze(lk):
    """Distance haze baked into every set material (not actors, not effects): mix toward the haze colour by
    view distance, f = max * (1 - exp(-(d - start) / scale)). Cheap, anti-aliased, leaves the skybox alone."""
    hz = lk.get("haze")
    if not hz:
        return
    for m in list(bpy.data.materials):
        if not m.use_nodes or m.get("no_haze") or m.get("hazed"):
            continue
        nt = m.node_tree
        outs = [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"]
        if not outs or not outs[0].inputs["Surface"].is_linked:
            continue
        o = outs[0]
        src = o.inputs["Surface"].links[0].from_socket
        cam = nt.nodes.new("ShaderNodeCameraData")
        n1 = nt.nodes.new("ShaderNodeMath")
        n1.operation = "SUBTRACT"
        nt.links.new(cam.outputs["View Distance"], n1.inputs[0])
        n1.inputs[1].default_value = hz["start"]
        n2 = nt.nodes.new("ShaderNodeMath")
        n2.operation = "MULTIPLY"
        nt.links.new(n1.outputs[0], n2.inputs[0])
        n2.inputs[1].default_value = -1.0 / hz["scale"]
        n3 = nt.nodes.new("ShaderNodeMath")
        n3.operation = "MINIMUM"
        nt.links.new(n2.outputs[0], n3.inputs[0])
        n3.inputs[1].default_value = 0.0
        n4 = nt.nodes.new("ShaderNodeMath")
        n4.operation = "EXPONENT"
        nt.links.new(n3.outputs[0], n4.inputs[0])
        n5 = nt.nodes.new("ShaderNodeMath")
        n5.operation = "MULTIPLY_ADD"     # (exp * -max) + max
        nt.links.new(n4.outputs[0], n5.inputs[0])
        n5.inputs[1].default_value = -hz["max"]
        n5.inputs[2].default_value = hz["max"]
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = hexcol(hz["color"])
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(n5.outputs[0], mix.inputs[0])
        nt.links.new(src, mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], o.inputs["Surface"])
        m["hazed"] = True


# ------------------------------------------------------------------ dressing


def voxel_pine(B, x, y, s, leaf, trunk, steps=5, rot=0.0):
    """Blocky stepped pine (slap video): a square trunk and 5 stacked square slabs getting narrower."""
    B.box((x, y, 2.0 * s), (1.6 * s, 1.6 * s, 4.0 * s), trunk, rot)
    w0, hstep = 9.0, 2.2
    for i in range(steps):
        w = w0 * (1 - i / (steps + 0.6))
        B.box((x, y, (3.2 + hstep * (i + 0.5)) * s), (w * s, w * s, hstep * s), leaf, rot)
    B.box((x, y, (3.2 + hstep * steps + 0.8) * s), (1.4 * s, 1.4 * s, 1.6 * s), leaf, rot)


def lowpoly_pine(B, x, y, s, leaf, trunk, rot=0.0):
    """Low-poly suburban pine (groceries video): 3 stacked 7-sided cones on a short trunk."""
    B.cone((x, y, 0), 0.45 * s, 0.38 * s, 2.0 * s, trunk, 6, rot)
    for i, (r, z0, h) in enumerate(((2.9, 1.6, 4.2), (2.3, 3.8, 3.8), (1.6, 5.9, 3.6))):
        B.cone((x, y, z0 * s), r * s, 0.0, h * s, leaf, 7, rot + i * 0.4)


def stepped_wall(B, x0, y, length, base_h, material, depth=4.0, yaw=0.0, rng=None, w=(2.5, 4.5)):
    """Row of tall blocks of varying height side by side (the lavender pillars in the slap video)."""
    rng = rng or random.Random(1)
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    u = 0.0
    while u < length:
        bw = rng.uniform(*w)
        h = base_h * rng.uniform(0.55, 1.25)
        cx, cy = x0 + c * (u + bw / 2), y + s * (u + bw / 2)
        B.box((cx, cy, h / 2), (bw, depth * rng.uniform(0.8, 1.2), h), material, yaw)
        u += bw


def ring(rng, r0, r1, n, fn, a0=0.0, a1=2 * math.pi):
    for i in range(n):
        a = rng.uniform(a0, a1)
        r = rng.uniform(r0, r1)
        fn(math.cos(a) * r, math.sin(a) * r, i)


def _clear(x, y, r=14.0):
    """Keep the acting area (origin) free."""
    return math.hypot(x, y) > r


def _behind_ok(x, y):
    """Near dressing must not stand between the default camera (+y, up to ~40 studs out) and the actors."""
    return _lane_ok(x, y, 16.0, 22.0)


def _lane_ok(x, y, half=9.0, r0=22.0):
    """Outside the action radius and outside a lane toward the default camera (+y, az 0)."""
    if math.hypot(x, y) < r0:
        return False
    return not (y > 0 and abs(x) < half + 0.15 * y)


def _midground(B, rng, night):
    """Small Roblox builds between the action and the tree wall: little block houses with pyramid roofs, crate
    stacks, low walls, lamp posts, a spawn pad."""
    if night:
        wallc = [mat("mg_wall%d" % i, c, 0.7) for i, c in enumerate(("#8e88c4", "#7a76a8", "#a69ee0"))]
        roofc = [mat("mg_roof%d" % i, c, 0.7) for i, c in enumerate(("#5a3a6a", "#3a4a6a"))]
    else:
        wallc = [mat("mg_wall%d" % i, c, 0.7) for i, c in enumerate(("#f5f0e6", "#f2c14e", "#7cc3e8", "#e8a0b4",
                                                                      "#b9b5d9"))]
        roofc = [mat("mg_roof%d" % i, c, 0.7) for i, c in enumerate(("#c4473a", "#3b6fb6", "#6b4630"))]
    crate = mat("mg_crate", "#a8743e" if not night else "#7a5a3e", 0.8)
    stone = mat("mg_stone", "#a3a2a5" if not night else "#6e6c88", 0.75)
    lamp = emit_mat("mg_lamp", "#ffe2a0" if not night else "#ff9ae8", 4.0)
    placed = []

    def spot(r0, r1, pad):
        for _ in range(60):
            a = rng.uniform(0, 2 * math.pi)
            r = rng.uniform(r0, r1)
            x, y = math.cos(a) * r, math.sin(a) * r
            if not _lane_ok(x, y):
                continue
            if 0 < x < 50 and -40 < y < -22:
                continue
            if all(math.hypot(x - px, y - py) > pad + pp for px, py, pp in placed):
                placed.append((x, y, pad))
                return x, y
        return None

    for i in range(7):                      # block houses
        p = spot(28, 58, 7)
        if not p:
            continue
        x, y = p
        w, d, h = rng.uniform(7, 11), rng.uniform(7, 10), rng.uniform(5, 7)
        yaw = rng.choice((0, 15, 30, 45, 60, 90))
        B.box((x, y, h / 2), (w, d, h), rng.choice(wallc), yaw)
        B.cone((x, y, h), max(w, d) * 0.78, 0.0, rng.uniform(3, 4.5), rng.choice(roofc), 4,
               math.radians(yaw + 45))
        B.box((x, y, 1.6), (1.8, d + 0.1, 3.2), stone, yaw)          # door strip
    for i in range(8):                      # crate stacks
        p = spot(23, 50, 3)
        if not p:
            continue
        x, y = p
        for k in range(rng.randint(2, 4)):
            B.box((x + rng.uniform(-1.2, 1.2), y + rng.uniform(-1.2, 1.2), 1.0 + 2.0 * (k // 2)), (2, 2, 2), crate,
                  rng.uniform(0, 90))
    for i in range(6):                      # low walls
        p = spot(24, 55, 5)
        if not p:
            continue
        x, y = p
        B.box((x, y, 1.0), (rng.uniform(7, 12), 1.0, 2.0), stone, rng.uniform(0, 180))
    for i in range(8):                      # lamp posts
        p = spot(23, 55, 2)
        if not p:
            continue
        x, y = p
        B.box((x, y, 4.0), (0.45, 0.45, 8.0), stone)
        B.box((x, y, 8.4), (1.0, 1.0, 1.0), lamp)
    p = spot(24, 40, 5)                     # spawn pad
    if p:
        B.box((p[0], p[1], 0.2), (6, 6, 0.4), stone)


def _models():
    sys.path.insert(0, os.path.join(ROOT, "blender"))
    import props as rbx_props   # blender/props.py: converted Roblox models (reused, not modified)
    return rbx_props


# ------------------------------------------------------------------ sets


def _baseplate_set(rng, night):
    bp = baseplate()
    if night:
        bp.data.materials[0]["no_haze"] = True     # slap: the lime floor stays bright to the horizon
    B = Batch("set")
    if night:
        leaf, trunk = mat("leaf", "#2c3e37", 0.85), mat("trunk", "#6a1c24", 0.8)
        pillar, pillar2 = mat("pillar", "#a69ee0", 0.7), mat("pillar2", "#8e88c4", 0.7)
    else:
        leaf, trunk = mat("leaf", "#3f9c3c", 0.8), mat("trunk", "#6b4630", 0.8)
        pillar, pillar2 = mat("pillar", "#b9b5d9", 0.7), mat("pillar2", "#a3a2a5", 0.7)
    # a wall of stepped pillars on screen-left (+x) and behind-left, like the slap arena
    stepped_wall(B, 9.0, -30.0, 34.0, 16.0, pillar, depth=6.0, yaw=0, rng=rng, w=(4.0, 8.0))
    stepped_wall(B, 44.0, -30.0, 40.0, 18.0, pillar2, depth=6.0, yaw=90, rng=rng, w=(4.0, 8.0))
    stepped_wall(B, -40.0, 60.0, 50.0, 18.0, pillar, depth=6.0, yaw=-60, rng=rng, w=(4.0, 8.0))
    stepped_wall(B, -70.0, -50.0, 40.0, 22.0, pillar2, depth=6.0, yaw=20, rng=rng, w=(4.0, 8.0))
    # mid-ground 24-60 studs (clear 22-stud radius around the action, a narrow lane toward the default camera):
    # voxel pines + small Roblox builds, so wides and cameras 30-45 studs out never see bare floor
    for i in range(46):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(26, 60) if i < 30 else rng.uniform(60, 92)
        x, y = math.cos(a) * r, math.sin(a) * r
        if 0 < x < 50 and -40 < y < -6:
            continue            # leave the pillar wall readable (screen-left of the default camera)
        if not _lane_ok(x, y, 11.0):
            continue
        voxel_pine(B, x, y, rng.uniform(1.1, 1.9), leaf, trunk, rot=rng.uniform(-0.3, 0.3))
    _midground(B, rng, night)
    for i in range(90):         # far ring (hazed): fills the horizon everywhere
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(95, 220)
        voxel_pine(B, math.cos(a) * r, math.sin(a) * r, rng.uniform(2.0, 3.6), leaf, trunk)
    if not night:
        cols = ["#f2c14e", "#e86a5c", "#7cc3e8", "#b58be0", "#f5f0e6", "#8fd18b"]
        cm = [mat("bldg%d" % i, c, 0.7) for i, c in enumerate(cols)]
        for i in range(26):
            a = rng.uniform(0, 2 * math.pi)
            r = rng.uniform(140, 260)
            B.box((math.cos(a) * r, math.sin(a) * r, 0), (rng.uniform(12, 26), rng.uniform(12, 26),
                                                          2 * rng.uniform(14, 40)), rng.choice(cm), rng.uniform(0, 90))
    B.build()
    if night:
        # neon glows: a pink gem + magenta lamps that tint the floor (Future-style local lights)
        gem = emit_mat("gem", "#ff4fd8", 6.0)
        for (x, y) in ((-14.0, -16.0), (18.0, 22.0), (-26.0, 10.0)):
            g = box("gem", (x, y, 1.4), (0.9, 0.9, 1.3), gem, yaw=45, bevel=0)
            g.rotation_euler[0] = math.radians(45)
            g.visible_shadow = False
            point((x, y, 1.6), "#ff5ae0", 900.0, 0.3)


def _driveway_set(rng):
    """Suburban driveway. Actors around the origin on the driveway, facing +y (camera side). The house is behind
    them (-y), the street in front (+y)."""
    Bm = Batch("ground")
    lawn = grass_mat("lawn")
    concrete = concrete_mat("concrete", "#bdb6c0")
    asphalt = asphalt_mat("asphalt")
    sidewalk = concrete_mat("sidewalk", "#d0cdd4")
    mulch = _noise_mat("mulch", "#6a3626", "#7d4430", scale=90.0, rough=0.95, bump=0.4)
    yellow = mat("yline", "#f2c230", 0.6)
    white = mat("white", "#f4f4f2", 0.55)
    plane("lawn", -900, -900, 900, 900, 0.0, lawn)
    # driveway: from the garage (y=-26) to the road (y=26), x -8..8
    Bm.box((0.0, 0.0, 0.04), (17.0, 54.0, 0.08), concrete)
    # walk to the front door
    Bm.box((16.0, -18.0, 0.04), (3.0, 12.0, 0.08), concrete)
    # sidewalk, curb, road (double yellow), far sidewalk
    Bm.box((0.0, 24.0, 0.06), (900.0, 5.0, 0.12), sidewalk)
    Bm.box((0.0, 37.0, 0.03), (900.0, 21.0, 0.06), asphalt)
    Bm.box((0.0, 36.75, 0.07), (900.0, 0.25, 0.02), yellow)
    Bm.box((0.0, 37.25, 0.07), (900.0, 0.25, 0.02), yellow)
    Bm.box((0.0, 26.75, 0.07), (900.0, 0.3, 0.02), white)
    Bm.box((0.0, 47.25, 0.07), (900.0, 0.3, 0.02), white)
    Bm.box((0.0, 50.0, 0.06), (900.0, 5.0, 0.12), sidewalk)
    # mulch beds along the house front
    Bm.box((25.5, -27.5, 0.05), (30.0, 3.0, 0.1), mulch)
    Bm.box((-14.0, -30.0, 0.05), (6.0, 8.0, 0.1), mulch)
    Bm.build()
    # ---- the house: a garage block with a front-facing brick gable (groceries f91) + a living wing on screen-left
    brick = _brick_mat()
    trim = mat("trim", "#f2f0ec", 0.6)
    roofm = _noise_mat("roof", "#4f4a52", "#5d5860", scale=120.0, rough=0.9, bump=0.3)
    door = mat("door", "#7a3a2a", 0.6)
    glass = mat("glass", "#9cc8e8", 0.12, emit=0.15, spec=0.8)
    y0 = -26.0
    H = Batch("house")
    gw, gd, gh, pitch = 21.0, 26.0, 11.0, math.radians(32)
    H.box((0.0, y0 - gd / 2, gh / 2), (gw, gd, gh), brick)
    ww, wd, wh = 30.0, 22.0, 10.0                     # wing: x 10.5 .. 40.5, set back 3 studs
    H.box((gw / 2 + ww / 2, y0 - 3 - wd / 2, wh / 2), (ww, wd, wh), brick)
    H.build()
    # garage gable (front + back) and its roof (ridge along y)
    rise = gw / 2 * math.tan(pitch)
    for yy in (y0 + 0.01, y0 - gd - 0.01):
        me = bpy.data.meshes.new("gable")
        me.from_pydata([(gw / 2, yy, gh), (-gw / 2, yy, gh), (0.0, yy, gh + rise)], [], [(0, 1, 2)])
        me.materials.append(brick)
        _link(bpy.data.objects.new("gable", me))
    slab = gw / 2 / math.cos(pitch) + 1.0
    for side in (-1, 1):
        r = box("roof", (side * (gw / 4 + 0.25), y0 - gd / 2, gh + rise / 2 + 0.45), (slab, gd + 1.6, 0.6), roofm, bevel=0)
        r.rotation_euler[1] = side * pitch
    # wing roof (ridge along x, slopes front/back)
    wrise = wd / 2 * math.tan(math.radians(26))
    wslab = wd / 2 / math.cos(math.radians(26)) + 1.0
    for side in (-1, 1):
        r = box("roof", (gw / 2 + ww / 2 + 0.5, y0 - 3 - wd / 2 + side * (wd / 4 + 0.2), wh + wrise / 2 + 0.4),
                (ww + 1.0, wslab, 0.6), roofm, bevel=0)
        r.rotation_euler[0] = -side * math.radians(26)
    for xx in (gw / 2 + ww + 0.01,):
        me = bpy.data.meshes.new("gable")
        me.from_pydata([(xx, y0 - 3, wh), (xx, y0 - 3 - wd, wh), (xx, y0 - 3 - wd / 2, wh + wrise)], [], [(0, 1, 2)])
        me.materials.append(brick)
        _link(bpy.data.objects.new("gable", me))
    # garage door: white panels in a trim frame, a row of small windows, white fascia along the gable
    G = Batch("garage")
    G.box((0.0, y0 + 0.15, 4.45), (17.2, 0.3, 8.9), trim)
    gdoor = mat("garage_door", "#ececea", 0.45)
    for k in range(4):
        G.box((0.0, y0 + 0.35, 0.95 + k * 2.05), (16.0, 0.25, 1.85), gdoor)
    for k in range(4):
        G.box((-5.7 + k * 3.8, y0 + 0.5, 7.0), (3.0, 0.12, 0.85), glass)
    G.box((0.0, y0 + 0.2, gh + 0.2), (gw + 0.4, 0.4, 0.4), trim)
    # wing: front door, two windows with sills
    wy = y0 - 3 + 0.01
    G.box((16.0, wy + 0.2, 3.6), (4.2, 0.3, 7.4), trim)
    G.box((16.0, wy + 0.35, 3.4), (3.4, 0.3, 6.8), door)
    for wx in (24.0, 34.0):
        G.box((wx, wy + 0.2, 5.6), (6.4, 0.3, 4.8), trim)
        G.box((wx, wy + 0.4, 5.6), (5.6, 0.25, 4.0), glass)
        G.box((wx, wy + 0.55, 5.6), (0.3, 0.12, 4.0), trim)
        G.box((wx, wy + 0.3, 3.0), (7.0, 0.8, 0.4), trim)
    G.build()
    # ---- models: bushes on the mulch, houses next door / across the street / far rows, lamps
    P = _models()
    BUSH, BUSH2, LAMP = "1353190583", "5003870763", "15077974482"
    HOUSES = ["8881398029", "9870718323", "8990504731"]
    for bx in (20, 29, 38):
        P.place(BUSH if bx % 2 else BUSH2, (bx, -27.5, 0.1), yaw=bx * 17, scale=0.42)
    P.place(BUSH2, (-14.0, -29.0, 0.1), yaw=40, scale=0.5)

    def house_row(y, yaw, xs, scale=1.0, cheap=False):
        for i, x in enumerate(xs):
            mid = HOUSES[(i + int(abs(y))) % len(HOUSES)]
            r = P.place(mid, (x, y, 0), yaw=yaw, scale=scale)
            if cheap:
                for o in [r] + list(r.children_recursive):
                    try:
                        o.visible_shadow = False
                    except Exception:
                        pass

    house_row(-46.0, 0, (-75.0, 70.0, -130.0, 125.0))                       # next door (beside our house)
    house_row(78.0, 180, (-60.0, -10.0, 40.0, 90.0, -110.0, 140.0))          # across the street
    house_row(-120.0, 0, (-160.0, -100.0, -40.0, 20.0, 80.0, 140.0, 200.0), 1.1, cheap=True)
    house_row(170.0, 180, (-170.0, -100.0, -30.0, 40.0, 110.0, 180.0), 1.1, cheap=True)
    for lx in (-40.0, 30.0, 95.0, -105.0):
        P.place(LAMP, (lx, 22.0, 0.12), yaw=180, scale=0.9)
    for lx in (-70.0, 0.0, 65.0):
        P.place(LAMP, (lx, 52.0, 0.12), yaw=0, scale=0.9)
    # ---- pines: yard edges, behind the houses, far rings (all hazed with distance)
    T = Batch("pines")
    leaf, trunk = mat("pine", "#2f6b48", 0.85), mat("pine_trunk", "#5a3a28", 0.9)
    for (x, y, s) in ((-40.0, -12.0, 1.6), (38.0, -8.0, 1.5), (-52.0, 14.0, 1.3), (46.0, 12.0, 1.4),
                      (-8.0, 64.0, 1.5), (34.0, 62.0, 1.3), (-48.0, 63.0, 1.6), (-20.0, -66.0, 2.2),
                      (24.0, -70.0, 2.4), (60.0, -64.0, 2.0), (-60.0, -70.0, 2.3)):
        lowpoly_pine(T, x, y, s, leaf, trunk, rot=rng.uniform(0, 1))
    for i in range(120):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(110, 320)
        lowpoly_pine(T, math.cos(a) * r, math.sin(a) * r, rng.uniform(2.0, 3.6), leaf, trunk, rot=rng.uniform(0, 1))
    T.build()


# ------------------------------------------------------------------ town street (night)


def _rbox(B, center, size, material, rx=0.0, ry=0.0, rz=0.0):
    """Box rotated by Euler degrees (X then Y then Z), merged into a Batch (Batch.box only does yaw)."""
    cx, cy, cz = center
    sx, sy, sz = size[0] / 2, size[1] / 2, size[2] / 2
    cr, sr = math.cos(math.radians(rx)), math.sin(math.radians(rx))
    cp, sp = math.cos(math.radians(ry)), math.sin(math.radians(ry))
    cw, sw = math.cos(math.radians(rz)), math.sin(math.radians(rz))
    vs, fs = B.parts.setdefault(material, ([], []))
    o = len(vs)
    for (x, y, z) in ((-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz),
                      (-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)):
        y1, z1 = y * cr - z * sr, y * sr + z * cr
        x2, z2 = x * cp + z1 * sp, -x * sp + z1 * cp
        vs.append((cx + x2 * cw - y1 * sw, cy + x2 * sw + y1 * cw, cz + z2))
    for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
        fs.append(tuple(o + i for i in f))


def _frustum(B, center, r0, r1, length, material, axis="x", sides=24):
    """Cylinder/cone/frustum along an axis (x, y or z), centred on center: dials, clock hands hubs, horns."""
    cx, cy, cz = center
    vs, fs = B.parts.setdefault(material, ([], []))
    o = len(vs)
    half = length / 2.0

    def pt(side, r, a):
        u, v = r * math.cos(a), r * math.sin(a)
        if axis == "x":
            return (cx + side * half, cy + u, cz + v)
        if axis == "y":
            return (cx + u, cy + side * half, cz + v)
        return (cx + u, cy + v, cz + side * half)

    for side in (-1, 1):
        for k in range(sides):
            vs.append(pt(side, r0 if side < 0 else r1, 2 * math.pi * k / sides))
    for k in range(sides):
        k2 = (k + 1) % sides
        fs.append((o + k, o + sides + k, o + sides + k2, o + k2))          # side
    fs.append(tuple(o + k for k in range(sides)))                          # -cap
    fs.append(tuple(o + sides + k for k in reversed(range(sides))))        # +cap


def _town_house(B, cx, front_y, w, d, h, wall, door_mat, trim, roof_mat, win_glow, rng,
                rise=None, detailed=True, awning=None, door_x=0.0, brass=None):
    """Suburban house facing +y with a gable roof, glowing warm windows and a dark oak/maroon door."""
    yc = front_y - d / 2.0
    B.box((cx, yc, h / 2.0), (w, d, h), wall)
    rise = rise or (w * 0.30)
    ov = 0.45
    xL, xR = cx - w / 2 - ov, cx + w / 2 + ov
    yF, yB = front_y + ov, front_y - d - ov
    ridge = front_y - d / 2.0
    top = h
    p = B.parts
    rm = p.setdefault(roof_mat, ([], []))
    o = len(rm[0])
    rm[0].extend([(xL, yF, top), (xR, yF, top), (xR, ridge, top + rise), (xL, ridge, top + rise),
                  (xR, yB, top), (xL, yB, top), (xL, ridge, top + rise), (xR, ridge, top + rise)])
    rm[1].extend([(o + 0, o + 3, o + 2, o + 1), (o + 4, o + 7, o + 6, o + 5)])
    wm = p.setdefault(wall, ([], []))
    o = len(wm[0])
    for sx, order in ((-1, (0, 1, 2)), (1, (0, 2, 1))):
        xs = cx + sx * w / 2.0
        base = len(wm[0])
        wm[0].extend([(xs, front_y, top), (xs, front_y - d, top), (xs, ridge, top + rise)])
        a, b, c = order
        wm[1].append((base + a, base + b, base + c))
    # chimney, fascia, door, windows
    cxm = cx + w * 0.28
    B.box((cxm, front_y - d * 0.62, h + rise * 0.72), (0.9, 0.9, 2.6), wall)
    B.box((cxm, front_y - d * 0.62, h + rise * 0.72 + 1.36), (1.05, 1.05, 0.22), trim)
    B.box((cx, front_y + 0.08, h - 0.18), (w + 0.5, 0.35, 0.34), trim)
    if detailed:
        dx = cx + door_x
        B.box((dx, front_y + 0.05, 1.95), (2.35, 0.14, 3.7), trim)
        B.box((dx, front_y + 0.12, 1.78), (1.85, 0.18, 3.4), door_mat)
        B.box((dx + 0.62, front_y + 0.23, 1.85), (0.15, 0.10, 0.15), brass or trim)      # brass knob
        B.box((dx, front_y + 0.06, 4.15), (1.5, 0.12, 0.24), trim)                         # lintel
        B.box((dx, front_y + 0.62, 0.15), (2.6, 1.3, 0.28), trim)                          # front step
        for wx in (cx - w * 0.29, cx + w * 0.29):
            B.box((wx, front_y + 0.04, 4.75), (2.35, 0.12, 2.5), trim)                     # frame
            B.box((wx, front_y + 0.13, 4.75), (1.95, 0.14, 2.1), win_glow)                 # warm glowing glass
            B.box((wx, front_y + 0.22, 4.75), (0.10, 0.08, 2.1), trim)                     # mullion
            B.box((wx, front_y + 0.22, 4.75), (1.95, 0.08, 0.10), trim)
            B.box((wx, front_y + 0.18, 3.42), (2.5, 0.34, 0.16), trim)                     # sill
        # a gable window up in the loft
        B.box((cx, front_y + 0.1, h + rise * 0.42), (1.15, 0.12, 1.15), trim)
        B.box((cx, front_y + 0.18, h + rise * 0.42), (0.88, 0.12, 0.88), win_glow)
        # a side window on each flank so other camera angles are not dead walls
        for sx in (-1, 1):
            B.box((cx + sx * (w / 2.0 + 0.05), yc, 4.75), (0.12, 2.05, 2.3), trim)
            B.box((cx + sx * (w / 2.0 + 0.12), yc, 4.75), (0.12, 1.7, 1.95), win_glow)
        if awning:
            B.box((dx, front_y + 0.55, 3.75), (2.8, 1.3, 0.14), awning)
    else:                                                                                   # distant houses: simple glow
        for wx in (cx - w * 0.27, cx + w * 0.27):
            B.box((wx, front_y + 0.08, 4.6), (1.9, 0.12, 1.9), win_glow)
        B.box((cx, front_y + 0.08, 1.7), (1.7, 0.12, 3.2), door_mat)


def _picket_fence(B, x0, x1, y, mat):
    """White picket fence along x at y (posts, two rails, slim pointed pickets)."""
    L = x1 - x0
    if L <= 0.2:
        return
    B.box(((x0 + x1) / 2, y, 0.34), (L, 0.10, 0.12), mat)
    B.box(((x0 + x1) / 2, y, 0.98), (L, 0.10, 0.12), mat)
    n = max(1, int(round(L / 0.30)))
    for i in range(n + 1):
        px = x0 + i * L / n
        B.box((px, y, 0.68), (0.14, 0.07, 1.22), mat)
    B.box((x0, y, 0.78), (0.24, 0.16, 1.56), mat)
    B.box((x1, y, 0.78), (0.24, 0.16, 1.56), mat)


def _town_lamp(B, x, y, arm, metal, bulb_mat, cone_mat, energy=620.0):
    """6.5m gooseneck streetlight: pole, curved neck, amber bulb, translucent cone and a warm point light."""
    B.box((x, y, 0.26), (0.62, 0.62, 0.52), metal)
    B.box((x, y, 3.30), (0.24, 0.24, 6.1), metal)
    _rbox(B, (x, y + arm * 0.28, 6.25), (0.20, 0.20, 1.15), metal, rx=-34.0 * arm)
    _rbox(B, (x, y + arm * 0.83, 6.62), (0.19, 0.19, 1.05), metal, rx=-72.0 * arm)
    hx, hy, hz = x, y + arm * 1.52, 6.60
    _rbox(B, (hx, hy, hz + 0.10), (0.72, 1.02, 0.28), metal)
    B.box((hx, hy, hz - 0.08), (0.55, 0.82, 0.14), bulb_mat)                         # glowing amber lens
    B.cone((hx, hy, 0.12), 2.75, 0.20, 6.28, cone_mat, sides=18)                     # amber pool / light shaft
    point((hx, hy, 6.1), "#FFAE42", energy, 1.3)


def _town_bench(B, x, y, yaw, wood, metal):
    """Park bench (facing +y before yaw): wooden slats on dark iron legs."""
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    def wp(lx, ly, z):
        return (x + lx * c - ly * s, y + lx * s + ly * c, z)
    for lx in (-0.95, 0.95):
        B.box(wp(lx, 0.0, 0.26), (0.12, 0.62, 0.52), metal, yaw)
        B.box(wp(lx, -0.28, 0.62), (0.12, 0.12, 0.98), metal, yaw)
    for ly in (-0.22, 0.03, 0.28):
        B.box(wp(0.0, ly, 0.54), (2.35, 0.20, 0.10), wood, yaw)
    for z in (0.86, 1.14):
        _rbox(B, wp(0.0, -0.36, z), (2.35, 0.09, 0.22), wood, rx=-10.0, rz=yaw)
    for lx in (-1.12, 1.12):
        B.box(wp(lx, -0.02, 0.55), (0.13, 0.70, 0.09), wood, yaw)


def _town_planter(B, x, y, w, d, stone, soil, shrub, rng):
    """Raised planter box with soil and low shrubs (keeps the plaza edges green)."""
    B.box((x, y, 0.48), (w, d, 0.92), stone)
    B.box((x, y, 0.97), (w + 0.16, d + 0.16, 0.14), stone)
    B.box((x, y, 1.01), (w - 0.26, d - 0.26, 0.08), soil)
    for i in range(4):
        dx = rng.uniform(-w * 0.30, w * 0.30)
        dy = rng.uniform(-d * 0.20, d * 0.20)
        B.cone((x + dx, y + dy, 1.02), rng.uniform(0.32, 0.46), 0.0, rng.uniform(0.55, 0.88), shrub,
               sides=6, rot=rng.uniform(0, 3))


def _town_clock_tower(B, tx, ty, mats, energy=0.0):
    """Aged terracotta brick clock tower: 3-tier concrete plinth, 15m brick shaft with limestone quoins,
    3.2m clock head, 4 emissive cream dials, 4 siren megaphone horns and a copper pyramid roof."""
    brick, stone, copper, concrete, dial, horn = (mats[k] for k in ("brick", "stone", "copper", "concrete",
                                                                     "dial", "horn"))
    # 3-tier concrete plinth (#3A3D40)
    for size, z0, hgt in ((7.4, 0.02, 0.72), (6.3, 0.74, 0.66), (5.2, 1.40, 0.66)):
        B.box((tx, ty, z0 + hgt / 2), (size, size, hgt), concrete)
    # 15m terracotta brick shaft, z 2.06 .. 17.06
    shaft0, shaft1, half = 2.06, 17.06, 2.15
    B.box((tx, ty, (shaft0 + shaft1) / 2), (half * 2, half * 2, shaft1 - shaft0), brick)
    # limestone quoins up the four corners, alternating long/short blocks
    z, k = shaft0 + 0.28, 0
    while z < shaft1 - 0.3:
        for sx in (-1, 1):
            for sy in (-1, 1):
                if k % 2 == 0:
                    B.box((tx + sx * (half - 0.16), ty + sy * (half + 0.03), z), (0.86, 0.34, 0.54), stone)
                else:
                    B.box((tx + sx * (half + 0.03), ty + sy * (half - 0.16), z), (0.34, 0.86, 0.54), stone)
        z += 0.92
        k += 1
    # narrow lancet windows on the shaft (limestone surround, dark glass), two storeys
    for wz in (7.6, 12.6):
        for axis in ("x", "y"):
            for sgn in (-1, 1):
                if axis == "y":
                    B.box((tx, ty + sgn * (half + 0.04), wz), (1.55, 0.16, 2.45), stone)
                    B.box((tx, ty + sgn * (half + 0.10), wz), (1.15, 0.14, 2.05), mats["glass"])
                else:
                    B.box((tx + sgn * (half + 0.04), ty, wz), (0.16, 1.55, 2.45), stone)
                    B.box((tx + sgn * (half + 0.10), ty, wz), (0.14, 1.15, 2.05), mats["glass"])
    # stone cornice at the top of the shaft
    B.box((tx, ty, shaft1 + 0.14), (half * 2 + 0.72, half * 2 + 0.72, 0.32), stone)
    # 3.2m clock head, z 17.20 .. 20.40, slightly wider (5.2 square)
    head0, head1, hh = 17.20, 20.40, 2.60
    B.box((tx, ty, (head0 + head1) / 2), (hh * 2, hh * 2, head1 - head0), brick)
    for sx in (-1, 1):
        for sy in (-1, 1):
            B.box((tx + sx * (hh - 0.12), ty + sy * (hh - 0.12), (head0 + head1) / 2),
                  (0.62, 0.62, head1 - head0), stone)
    B.box((tx, ty, head0 + 0.10), (hh * 2 + 0.34, hh * 2 + 0.34, 0.24), stone)
    B.box((tx, ty, head1 + 0.12), (hh * 2 + 0.52, hh * 2 + 0.52, 0.30), stone)
    # 4 emissive cream clock dials (#EFE8D0) with dark hands
    dz, dr = 18.45, 1.08
    face = hh + 0.04
    for axis, sgn in (("y", 1), ("y", -1), ("x", 1), ("x", -1)):
        if axis == "y":
            c = (tx, ty + sgn * face, dz)
        else:
            c = (tx + sgn * face, ty, dz)
        _frustum(B, c, dr, dr, 0.16, dial, axis, sides=32)
        # dark hands pointing to about 10:10, slightly proud of the dial
        if axis == "y":
            hy = ty + sgn * (face + 0.12)
            B.box((tx, hy, dz + 0.30), (0.12, 0.07, 0.82), horn)
            B.box((tx + sgn * 0.24, hy, dz + 0.02), (0.58, 0.07, 0.12), horn)
            B.box((tx, hy, dz), (0.19, 0.09, 0.19), horn)
        else:
            hx = tx + sgn * (face + 0.12)
            B.box((hx, ty, dz + 0.30), (0.07, 0.12, 0.82), horn)
            B.box((hx, ty - sgn * 0.24, dz + 0.02), (0.07, 0.58, 0.12), horn)
            B.box((hx, ty, dz), (0.09, 0.19, 0.19), horn)
    # 4 siren megaphone horns (#1E2022), one pointing out of each face (proud of the roof overhang)
    hz = 19.80
    for axis, sgn in (("y", 1), ("y", -1), ("x", 1), ("x", -1)):
        r0, r1 = (0.14, 0.50) if sgn > 0 else (0.50, 0.14)
        if axis == "y":
            _frustum(B, (tx, ty + sgn * (hh + 0.68), hz), r0, r1, 1.36, horn, "y", sides=14)
            B.box((tx, ty + sgn * (hh + 0.09), hz), (0.52, 0.20, 0.52), horn)
        else:
            _frustum(B, (tx + sgn * (hh + 0.68), ty, hz), r0, r1, 1.36, horn, "x", sides=14)
            B.box((tx + sgn * (hh + 0.09), ty, hz), (0.20, 0.52, 0.52), horn)
    # copper pyramid roof (#2B3E42) with a small finial
    roof0 = head1 + 0.28
    B.cone((tx, ty, roof0), 6.9 / 2 * math.sqrt(2), 0.0, 3.3, copper, sides=4, rot=math.pi / 4)
    B.box((tx, ty, roof0 + 0.10), (7.0, 7.0, 0.20), copper)
    _frustum(B, (tx, ty, roof0 + 3.5), 0.11, 0.04, 0.9, copper, "z", sides=10)


def _town_street_set(rng, lk, night=True):
    """Main Street and the clock-tower plaza: cobblestone square around the origin, wet asphalt road,
    far sidewalk with white picket fences, glowing suburban houses and pines, amber gooseneck streetlights."""
    # materials
    brick = _brick_mat("town_brick", c1="#4A3B32", c2="#3E332C", mortar="#68594C", scale=1.35)
    stone = mat("town_limestone", "#C8C2B7", 0.82)
    copper = mat("town_copper", "#2B3E42", 0.55)
    concrete = mat("town_plinth", "#3A3D40", 0.85)
    dial = emit_mat("town_dial", "#EFE8D0", 1.5)
    horn = mat("town_horn", "#1E2022", 0.55)
    glass = mat("town_glass_dark", "#161B24", 0.25)
    cobble = _noise_mat("town_cobble", "#757370", "#605E5C", scale=60.0, rough=0.82,
                        speck="#504E4C", speck_scale=150.0, bump=0.6)
    road = tex_mat("town_road", "asphalt", tile=9.0, tint="#1E2024", tint_mix=0.88, bright=0.62,
                   rough=0.24, normal=0.55)                                      # wet asphalt sheen
    yellow = mat("town_line_yellow", "#D4A017", 0.55)
    curb = mat("town_line_white", "#DCDCDC", 0.65)
    sidewalk = concrete_mat("town_sidewalk", "#6E7276")
    lawn = _noise_mat("town_lawn", "#20331F", "#182A1A", scale=40.0, rough=0.95, bump=0.25)
    roof = _noise_mat("town_roof", "#2B3038", "#22262C", scale=75.0, rough=0.92, bump=0.2)
    trim = mat("town_trim", "#D8D4CA", 0.7)
    door_oak = mat("town_door_oak", "#3B2416", 0.6)
    door_maroon = mat("town_door_maroon", "#5A1F26", 0.6)
    win_glow = emit_mat("town_window", "#FF9820", 2.4)
    picket = mat("town_picket", "#E5E5E5", 0.75)
    pine_leaf = mat("town_pine", "#1E331B", 0.9)
    pine_trunk = mat("town_pine_trunk", "#30241C", 0.9)
    lamp_metal = mat("town_lamp", "#1A1C1E", 0.42, spec=0.5)
    lamp_bulb = emit_mat("town_bulb", "#FFAE42", 9.0)
    lamp_cone = emit_mat("town_cone", "#FFAE42", 0.9, alpha=0.09)
    wood = mat("town_bench_wood", "#6B4A2E", 0.7)
    iron = mat("town_bench_iron", "#1E2022", 0.5)
    planter_stone = mat("town_planter", "#44474A", 0.85)
    soil = mat("town_soil", "#2B2119", 0.95)
    shrub = mat("town_shrub", "#243E22", 0.9)
    house_blue = mat("town_house_blue", "#4A6B82", 0.85)        # powder blue
    house_sage = mat("town_house_sage", "#5D7565", 0.85)        # sage green
    house_cream = mat("town_house_cream", "#C4BAA9", 0.85)      # warm cream
    house_dim = mat("town_house_dim", "#3F4E5C", 0.85)
    brass = mat("town_brass", "#C9A24A", 0.35, spec=0.6)

    # ground: dark lawn everywhere, then road, sidewalks and plaza laid on top
    plane("town_lawn", -260, -140, 260, 120, -0.02, lawn)
    plane("town_road", -180, -14, 180, -6, 0.02, road)                              # 8m wet asphalt street
    G = Batch("town_ground")
    # dashed yellow centre line + white curb lines on the road
    x = -140.0
    while x < 140.0:
        G.box((x, -10.0, 0.06), (2.3, 0.22, 0.03), yellow)
        x += 4.0
    G.box((0.0, -13.78, 0.06), (360.0, 0.18, 0.03), curb)
    G.box((0.0, -6.22, 0.06), (360.0, 0.18, 0.03), curb)
    # 2.5m concrete sidewalks on both sides of the road
    G.box((0.0, -4.75, 0.06), (360.0, 2.5, 0.12), sidewalk)                         # near side
    G.box((0.0, -15.25, 0.06), (360.0, 2.5, 0.12), sidewalk)                        # far side
    G.build()
    plane("town_plaza", -27.0, -3.5, 27.0, 24.0, 0.05, cobble)                      # cobblestone plaza (#757370)

    # ---- clock tower on the plaza, screen-left of the default camera (x > 0)
    tx, ty = 17.5, 1.5
    tower_mats = dict(brick=brick, stone=stone, copper=copper, concrete=concrete, dial=dial, horn=horn, glass=glass)
    T = Batch("town_clock_tower")
    _town_clock_tower(T, tx, ty, tower_mats)
    T.build()

    # ---- houses across the street (fronts at y = -19 facing the camera / plaza)
    H = Batch("town_houses")
    front = -19.0
    houses = [
        # cx, front, w, d, h, wall, door, rise, detailed, awning
        (-17.0, front, 11.0, 9.0, 7.8, house_blue, door_maroon, 3.6, True, None),
        (0.0, front, 12.0, 9.5, 8.2, house_sage, door_oak, 3.9, True, None),
        (17.0, front, 11.0, 9.0, 7.6, house_cream, door_maroon, 3.5, True, None),
        (-34.5, front + 1.0, 10.5, 9.0, 7.4, house_sage, door_oak, 3.4, False, None),
        (34.5, front + 1.0, 10.5, 9.0, 7.4, house_blue, door_maroon, 3.4, False, None),
        (-52.0, front - 1.0, 12.0, 9.5, 8.0, house_cream, door_oak, 3.8, False, None),
        (52.0, front - 1.0, 12.0, 9.5, 8.0, house_dim, door_maroon, 3.8, False, None),
        (-24.0, -37.0, 12.0, 9.0, 8.8, house_dim, door_oak, 3.9, False, None),
        (6.0, -38.0, 13.0, 9.0, 9.2, house_blue, door_maroon, 4.1, False, None),
        (34.0, -37.0, 12.0, 9.0, 8.6, house_cream, door_oak, 3.8, False, None),
        (-60.0, -35.0, 13.0, 9.0, 8.8, house_sage, door_oak, 4.0, False, None),
        (64.0, -35.0, 13.0, 9.0, 8.8, house_blue, door_maroon, 4.0, False, None),
    ]
    for cx, fy, w, d, h, wall, door, rise, detailed, awn in houses:
        _town_house(H, cx, fy, w, d, h, wall, door, trim, roof, win_glow, rng,
                    rise=rise, detailed=detailed, awning=awn, brass=brass)
    H.build()

    # front paths from each main door to the far sidewalk
    P = Batch("town_paths")
    for cx in (-17.0, 0.0, 17.0, -34.5, 34.5):
        P.box((cx, -17.75, 0.07), (1.75, 2.5, 0.09), sidewalk)
    P.build()

    # ---- white picket fences in front of the three main houses (with door gaps)
    F = Batch("town_fences")
    for cx, w in ((-17.0, 11.0), (0.0, 12.0), (17.0, 11.0)):
        _picket_fence(F, cx - w / 2, cx - 1.45, -17.15, picket)
        _picket_fence(F, cx + 1.45, cx + w / 2, -17.15, picket)
    F.build()

    # ---- streetlights: 4 on the near sidewalk, 2 on the far sidewalk
    L = Batch("town_lamps")
    for lx, ly, arm in ((-24.0, -4.75, -1), (-8.0, -4.75, -1), (8.0, -4.75, -1), (24.0, -4.75, -1),
                        (-27.0, -15.25, 1), (27.0, -15.25, 1)):
        _town_lamp(L, lx, ly, arm, lamp_metal, lamp_bulb, lamp_cone)
    L.build()

    # ---- plaza furniture: benches and planters around the acting area
    X = Batch("town_plaza_props")
    _town_bench(X, -20.0, 5.0, 20.0, wood, iron)
    _town_bench(X, 20.0, 9.5, -25.0, wood, iron)
    _town_bench(X, 0.0, 15.0, 180.0, wood, iron)
    _town_planter(X, -21.5, 12.0, 2.8, 1.2, planter_stone, soil, shrub, rng)
    _town_planter(X, 21.5, 15.5, 2.8, 1.2, planter_stone, soil, shrub, rng)
    _town_planter(X, -10.0, 15.5, 3.2, 1.2, planter_stone, soil, shrub, rng)
    _town_planter(X, 10.0, 16.5, 3.2, 1.2, planter_stone, soil, shrub, rng)
    X.build()

    # ---- pine trees: between/behind the houses and a dark tree line in the fog all round
    TT = Batch("town_pines")
    near = [(-29.0, -22.0, 1.7), (-25.5, -20.5, 1.25), (-8.6, -22.5, 1.45), (8.7, -22.5, 1.5),
            (25.5, -21.0, 1.35), (29.5, -23.0, 1.8), (-43.0, -20.0, 1.7), (43.0, -21.0, 1.8),
            (-41.0, -10.0, 1.5), (41.0, -9.0, 1.6), (-36.0, 14.0, 1.6), (36.0, 14.0, 1.7),
            (-45.0, 16.0, 1.9), (45.0, 16.0, 1.8), (-30.0, -43.0, 2.2), (-8.0, -43.0, 2.1),
            (22.0, -44.0, 2.3), (46.0, -42.0, 2.2), (-58.0, -42.0, 2.4), (66.0, -42.0, 2.4),
            (0.0, -58.0, 2.6), (-26.0, -60.0, 2.8), (24.0, -59.0, 2.7)]
    for x, y, s in near:
        lowpoly_pine(TT, x, y, s, pine_leaf, pine_trunk, rot=rng.uniform(0, 1))
    for i in range(40):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(55.0, 120.0)
        px, py = math.cos(a) * r, math.sin(a) * r
        if -40 < px < 40 and 26 < py < 55:          # keep the view in front of the plaza open
            continue
        lowpoly_pine(TT, px, py, rng.uniform(2.0, 3.4), pine_leaf, pine_trunk, rot=rng.uniform(0, 1))
    TT.build()


SCHOOL_SETS = ("school_hall", "cafeteria", "bedroom", "park", "school_front")


def build(name, scene, look=None):
    rng = random.Random(7)
    lk = look or look_for(name)
    night = lk["name"] == "night" or bool(lk.get("night"))
    sky(scene, "night" if night else "day", lk)
    s = lk["sun"]
    if s["energy"] > 0:
        sun(s["energy"], s["elev"], s["az"], s["color"], s["angle"], s.get("shadow", True))
    base = name[:-6] if name.endswith("_night") and name != "baseplate_night" else name
    if base == "driveway":
        _driveway_set(rng)
    elif base == "town_street":
        _town_street_set(rng, lk, night)
    elif base in SCHOOL_SETS:
        import sets_school
        sets_school.build(base, rng, lk)
    elif os.path.exists(os.path.join(HERE, "setlib", base + ".py")):
        # saved sets: render/setlib/<name>.py with build(rng, lk) (+ <name>.json metadata for core/setinfo.py)
        import importlib.util
        spec = importlib.util.spec_from_file_location("setlib_" + base, os.path.join(HERE, "setlib", base + ".py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.build(rng, lk)
    else:
        _baseplate_set(rng, night)
    return dict(night=night, look=lk)


def finish(lk):
    """Call after the set and the scene props exist (before actors): haze on everything built so far."""
    apply_haze(lk)


# ------------------------------------------------------------------ cutaways (indoor sets)
# A wall group is hidden on every frame the camera is behind it (outside the room), like a sitcom set, so any
# shot angle works indoors. Register: cutaway(objs, point_on_wall, inward_normal).
CUTAWAYS = []


def cutaway(objs, p, n, margin=0.25):
    CUTAWAYS.append(dict(objs=[o for o in objs if o is not None], p=p, n=n, m=margin))


def _all_children(ob):
    out = [ob]
    for c in ob.children:
        out += _all_children(c)
    return out


OCCLUDERS = []


def occluder(objs, pad=0.15):
    """Free-standing props (tables, benches, lamps, bins): hidden on frames where they stand between the camera
    and the shot's subject (segment camera -> target crosses their box), so a prop never blocks the hero."""
    objs = [o for o in objs if o is not None]
    bpy.context.view_layer.update()
    lo, hi = [1e9] * 3, [-1e9] * 3
    for o in objs:
        for oo in _all_children(o):
            if oo.type != "MESH":
                continue
            for c in oo.bound_box:
                w = oo.matrix_world @ Vector(c)
                for i in range(3):
                    lo[i], hi[i] = min(lo[i], w[i] - pad), max(hi[i], w[i] + pad)
    if lo[0] < hi[0]:
        OCCLUDERS.append(dict(objs=objs, lo=lo, hi=hi))


def _seg_hits_box(a, b, lo, hi):
    t0, t1 = 0.0, 1.0
    for i in range(3):
        d = b[i] - a[i]
        if abs(d) < 1e-9:
            if a[i] < lo[i] or a[i] > hi[i]:
                return False
            continue
        u0, u1 = (lo[i] - a[i]) / d, (hi[i] - a[i]) / d
        if u0 > u1:
            u0, u1 = u1, u0
        t0, t1 = max(t0, u0), min(t1, u1)
        if t0 > t1:
            return False
    return True


MOVERS = []      # animated props (turkeys, vehicles): dict(objs, keys [(t, x, y, z)], half=(hx, hy, hz))


def _mover_pos(keys, t):
    if t <= keys[0][0]:
        return keys[0][1:4]
    for a, b in zip(keys, keys[1:]):
        if a[0] <= t <= b[0]:
            u = (t - a[0]) / max(1e-6, b[0] - a[0])
            return tuple(a[i] + (b[i] - a[i]) * u for i in (1, 2, 3))
    return keys[-1][1:4]


def update_movers(t, cam_pos, target):
    if not MOVERS or target is None:
        return
    d = [target[i] - cam_pos[i] for i in range(3)]
    n = max(1e-6, sum(v * v for v in d) ** 0.5)
    end = [target[i] - d[i] / n * 2.4 for i in range(3)]
    for m in MOVERS:
        x, y, z = _mover_pos(m["keys"], t)
        hx, hy, hz = m["half"]
        lo, hi = (x - hx, y - hy, z), (x + hx, y + hy, z + 2 * hz)
        if ((x - target[0]) ** 2 + (y - target[1]) ** 2) ** 0.5 < 3.0:
            m["blocked"] = False                  # it IS the shot's subject: always visible
            continue
        near = sum((cam_pos[i] - (x, y, z + hz)[i]) ** 2 for i in range(3)) ** 0.5 < 5.0
        block = near or _seg_hits_box(cam_pos, end, lo, hi)
        if block:
            for o in m["objs"]:
                o.hide_render = True
        m["blocked"] = block


def occluder_blocks(g, cam_pos, target):
    d = [target[i] - cam_pos[i] for i in range(3)]
    n = max(1e-6, sum(v * v for v in d) ** 0.5)
    end = [target[i] - d[i] / n * 1.2 for i in range(3)]
    return _seg_hits_box(cam_pos, end, g["lo"], g["hi"])


def mover_blocks(m, t, cam_pos, target):
    x, y, z = _mover_pos(m["keys"], t)
    if ((x - target[0]) ** 2 + (y - target[1]) ** 2) ** 0.5 < 3.0:
        return False
    hx, hy, hz = m["half"]
    if sum((cam_pos[i] - (x, y, z + hz)[i]) ** 2 for i in range(3)) ** 0.5 < 5.0:
        return True
    d = [target[i] - cam_pos[i] for i in range(3)]
    n = max(1e-6, sum(v * v for v in d) ** 0.5)
    end = [target[i] - d[i] / n * 2.4 for i in range(3)]
    return _seg_hits_box(cam_pos, end, (x - hx, y - hy, z), (x + hx, y + hy, z + 2 * hz))


SHOT_HIDE = {}   # ("occ"|"mov", index, cut) -> True: precomputed per shot by precompute_shot_hides()


def precompute_shot_hides(frames, fps):
    SHOT_HIDE.clear()
    for i, fr in enumerate(frames):
        cam, cut = fr["cam"], fr.get("cut", 0)
        tg = cam.get("target")
        if tg is None:
            continue
        for gi, g in enumerate(OCCLUDERS):
            if ("occ", gi, cut) not in SHOT_HIDE and occluder_blocks(g, cam["pos"], tg):
                SHOT_HIDE[("occ", gi, cut)] = True
        for mi, m in enumerate(MOVERS):
            if ("mov", mi, cut) not in SHOT_HIDE and mover_blocks(m, i / fps, cam["pos"], tg):
                SHOT_HIDE[("mov", mi, cut)] = True


def apply_shot_hides(cut, t):
    for gi, g in enumerate(OCCLUDERS):
        hide = SHOT_HIDE.get(("occ", gi, cut), False)
        for o in g["objs"]:
            for oo in _all_children(o):
                oo.hide_render = hide
    for mi, m in enumerate(MOVERS):
        vis = True
        for tv, v in (m.get("vis") or []):
            if t + 1e-6 >= tv:
                vis = v
        hide = (not vis) or SHOT_HIDE.get(("mov", mi, cut), False)
        for o in m["objs"]:
            o.hide_render = hide


def update_cutaways(cam_pos, target=None):
    if target is not None and OCCLUDERS and not SHOT_HIDE and False:
        d = [target[i] - cam_pos[i] for i in range(3)]
        n = max(1e-6, sum(v * v for v in d) ** 0.5)
        end = [target[i] - d[i] / n * 1.2 for i in range(3)]       # stop short of the subject itself
        for g in OCCLUDERS:
            hide = _seg_hits_box(cam_pos, end, g["lo"], g["hi"])
            for o in g["objs"]:
                for oo in _all_children(o):
                    oo.hide_render = hide
    for g in CUTAWAYS:
        d = sum((cam_pos[i] - g["p"][i]) * g["n"][i] for i in range(3))
        hide = d < g["m"]
        for o in g["objs"]:
            for oo in _all_children(o):
                oo.hide_render = hide


def _sign(p, fps):
    """Floating sign (plan "signs"): bold text on a dark rounded panel, facing the +y camera side, pops in."""
    import sets_school
    x, y, z = p["pos"]
    sz = p.get("size", 1.0)
    root = bpy.data.objects.new("sign", None)
    bpy.context.scene.collection.objects.link(root)
    txt = str(p["text"])
    w = max(2.0, 0.85 * len(txt) * sz + 1.0)
    pan = box("sign_panel", (0, 0, 0), (w, 0.25, 1.7 * sz), emit_mat("sign_panel", "#111827", 1.0), bevel=0.35)
    pan.parent = root
    rim = box("sign_rim", (0, -0.03, 0), (w + 0.3, 0.2, 1.7 * sz + 0.3), emit_mat("sign_rim", p.get("color", "#facc15"), 1.5),
              bevel=0.4)
    rim.parent = root
    t = sets_school.text(txt, (0, 0.2, -0.45 * sz), 1.15 * sz, "#ffffff", emit=2.5)
    t.parent = root
    root.location = (x, y, z)
    s0 = p.get("show", 0.0)
    for (tt, sc) in ((max(0.0, s0 - 0.01), 0.001), (s0, 0.2), (s0 + 0.12, 1.2), (s0 + 0.22, 1.0)):
        root.scale = (sc, sc, sc)
        root.keyframe_insert("scale", frame=int(round(tt * fps)) + 1)
    return root


def prop(p, fps=24):
    if p.get("kind") == "sign":
        r = _sign(p, fps)
        obs = _all_children(r)
        for o in obs:
            o.hide_render = not p["vis"][0][1]
            o.keyframe_insert("hide_render", frame=0)
            for t, v in p["vis"]:
                o.hide_render = not v
                o.keyframe_insert("hide_render", frame=int(round(t * fps)) + 1)
        return r
    if p.get("kind") in ("model", "bus", "turkey", "lib"):
        x, y, z = p.get("pos", (0, 0, 0))
        if p.get("kind") == "lib":                    # prop library (render/proplib.py, core/propinfo.py)
            import proplib
            r = proplib.build(p["prop"])
            r.location = (x, y, z)
            r.rotation_euler = (0, 0, math.radians(p.get("yaw", 0)))
            sc = p.get("scale", 1.0)
            r.scale = (sc, sc, sc)
        elif p.get("kind") == "bus":
            import sets_school
            r = sets_school.school_bus((x, y, z), p.get("yaw", 0))
        elif p.get("kind") == "turkey":
            import creatures
            if creatures.is_bug(p.get("style", "turkey")):        # cooties bugs (render/creatures.py)
                r = creatures.build(p["style"], (x, y, z), p.get("yaw", 0), p.get("scale", 1.0))
            else:
                import sets_school
                r = sets_school.turkey((x, y, z), p.get("yaw", 0), p.get("scale", 1.0), p.get("style", "turkey"))
        else:
            r = _models().place(p["id"], (x, y, z), yaw=p.get("yaw", 0), scale=p.get("scale", 1.0),
                                shadows=p.get("shadows", True))
        for key in p.get("path", []):         # animated prop: keys (t, x, y, yaw[, z, pitch]), linear between
            t, px, py, pyaw = key[:4]
            pz = key[4] if len(key) > 4 else z
            pitch = key[5] if len(key) > 5 else 0.0
            r.location = (px, py, pz)
            r.rotation_euler = (math.radians(pitch), 0, math.radians(pyaw))
            f = int(round(t * fps)) + 1
            r.keyframe_insert("location", frame=f)
            r.keyframe_insert("rotation_euler", frame=f)
            if len(key) > 6:                  # 7th value: scale (creatures that grow / shrink)
                r.scale = (key[6],) * 3
                r.keyframe_insert("scale", frame=f)
        wings = [o for o in _all_children(r) if o.name.startswith("bugwing")]
        if wings and p.get("path"):           # buzzing wings: flap on every frame of the path
            t_end = p["path"][-1][0]
            rate = p.get("flap", 7.0)
            for i in range(int(t_end * fps) + 2):
                for w in wings:
                    sx = w.get("side", 1)
                    w.rotation_euler = (0, math.radians(-sx * (30 + 25 * math.sin(i / fps * 2 * math.pi * rate))),
                                        math.radians(sx * 10))           # V-shaped, beating around 30 deg up
                    w.keyframe_insert("rotation_euler", frame=i + 1)
        if p.get("kind") == "turkey" and p.get("path"):
            sc = p.get("scale", 1.0) * (p.get("size_mult", 1.0))
            MOVERS.append(dict(objs=_all_children(r), keys=[(k[0], k[1], k[2], k[4] if len(k) > 4 else z)
                                                             for k in p["path"]], half=(1.6 * sc, 1.6 * sc, 1.9 * sc),
                               vis=p.get("vis")))
        if p.get("vis") and p.get("kind") != "turkey":   # timed visibility keys (turkeys: per-frame, see MOVERS)
            obs = _all_children(r)
            for o in obs:
                o.hide_render = not p["vis"][0][1]
                o.keyframe_insert("hide_render", frame=0)
                for t, v in p["vis"]:
                    o.hide_render = not v
                    o.keyframe_insert("hide_render", frame=int(round(t * fps)) + 1)
                pass                           # constant interpolation is set by blender_render's final pass
        return r
    if p.get("kind", "box") == "box":
        sx, sy, sz = p["size"]
        x, y, z = p["pos"]
        return box(p.get("name") or "prop", (x, y, z + sz / 2), (sx, sy, sz), mat("prop", p.get("color", "#a3a2a5")),
                   p.get("yaw", 0), bevel=p.get("bevel", 0.05))


# ------------------------------------------------------------------ effects
# Every effect is keyed on every frame it lives (no interpolation surprises), hidden outside its life.


def _key_life(ob, f0, f1):
    ob.hide_render = True
    ob.keyframe_insert("hide_render", frame=max(0, f0 - 1))
    ob.hide_render = False
    ob.keyframe_insert("hide_render", frame=f0)
    ob.hide_render = True
    ob.keyframe_insert("hide_render", frame=f1 + 1)


def _star_mesh(name, inner=0.16):
    """Flat 4-point star in XY (points at +-1), facing +Z."""
    v = [(0, 0, 0)]
    for k in range(8):
        a = math.pi / 2 * (k / 2)
        r = 1.0 if k % 2 == 0 else inner
        a = math.pi / 4 * k
        v.append((r * math.cos(a), r * math.sin(a), 0))
    f = [(0, 1 + k, 1 + (k + 1) % 8) for k in range(8)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    return me


def _billboard(ob):
    cam = bpy.context.scene.camera
    if cam is None:
        return
    c = ob.constraints.new("TRACK_TO")
    c.target = cam
    c.track_axis = "TRACK_Z"
    c.up_axis = "UP_Y"


def _ease_out(u):
    return 1 - (1 - u) ** 3


def build_effects(data):
    fps = data["fps"]
    rng = random.Random(3)
    puff = mat("puff", "#eeeae6", rough=1.0, emit=0.35, spec=0.1)
    puff["no_haze"] = True
    spark = emit_mat("sparkle", "#ffffff", 9.0)
    arcs = emit_mat("impact", "#ffffff", 2.2, alpha=0.85)
    star_me = None
    k = fps / 30.0            # effect timings are in 30-fps frames
    for e in data.get("effects", []):
        kind = e["kind"]
        f0 = int(round(e["t"] * fps)) + 1
        if kind == "dust":
            n, size = e.get("n", 7), e.get("size", 0.55)
            spread = e.get("spread", 2.0)
            dur = max(4, int(round(e.get("dur", 0.45) * fps)))
            for i in range(n):
                bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1)
                ob = bpy.context.object
                bpy.ops.object.shade_smooth()
                ob.data.materials.append(puff)
                ob.visible_shadow = False
                a = 2 * math.pi * i / n + rng.uniform(-0.35, 0.35)
                dirv = Vector((math.cos(a), math.sin(a), 0))
                p0 = Vector(e["pos"]) + dirv * 0.45 + Vector((0, 0, 0.25))
                p1 = p0 + dirv * spread * rng.uniform(0.75, 1.15) + Vector((0, 0, rng.uniform(0.35, 0.8)))
                sz = size * rng.uniform(0.75, 1.2)
                _key_life(ob, f0, f0 + dur)
                for f in range(f0, f0 + dur + 1):
                    u = (f - f0) / dur
                    ob.location = p0.lerp(p1, _ease_out(u))
                    grow = min(1.0, 0.45 + u / 0.25 * 0.55)
                    shrink = 1.0 if u < 0.45 else max(0.0, 1 - (u - 0.45) / 0.55) ** 1.5
                    s = sz * grow * shrink
                    ob.scale = (s, s, s * 0.8)
                    ob.keyframe_insert("location", frame=f)
                    ob.keyframe_insert("scale", frame=f)
        elif kind == "sparkle":
            n = e.get("n", 1)
            area = e.get("area", 0.0)
            hold = max(1, int(round(e.get("hold", 3) * k)))
            every = e.get("every", 4.5) * k
            if star_me is None:
                star_me = _star_mesh("star")
                star_me.materials.append(spark)
            for i in range(n):
                fs = f0 + int(round(i * every + (rng.uniform(-1, 1) * k if i else 0)))
                ob = _link(bpy.data.objects.new("sparkle", star_me))
                ob.visible_shadow = False
                _billboard(ob)
                off = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * area if i else Vector()
                ob.location = Vector(e["pos"]) + off
                sz = e.get("size", 0.8) * (rng.uniform(0.6, 1.1) if i else 1.0)
                # pop in at full size, hold, shrink out over 2 frames
                seq = [1.0] * hold + [0.55, 0.22]
                _key_life(ob, fs, fs + len(seq) - 1)
                for j, sc in enumerate(seq):
                    ob.scale = (sz * sc, sz * sc, sz * sc)
                    ob.keyframe_insert("scale", frame=fs + j)
        elif kind == "impact":
            nlines = e.get("n", 7)
            rad = e.get("radius", 1.6)
            frames = max(1, int(round(e.get("frames", 2) * k)))
            style = e.get("style", "burst")
            pos = Vector(e["pos"])
            for i in range(nlines):
                a = 2 * math.pi * (i + rng.uniform(-0.3, 0.3)) / nlines
                span = math.radians(rng.uniform(18, 30))
                me = bpy.data.meshes.new("impact")
                if style == "ground":
                    # thin curved arc lying on the floor
                    seg = 5
                    vs, fs_ = [], []
                    for j in range(seg + 1):
                        t = a - span / 2 + span * j / seg
                        w = 0.07 * math.sin(math.pi * j / seg) + 0.01
                        for rr in (1 - w / 2, 1 + w / 2):
                            vs.append((math.cos(t) * rr, math.sin(t) * rr, 0.0))
                    for j in range(seg):
                        fs_.append((2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2))
                    me.from_pydata(vs, [], fs_)
                else:
                    # radial streak in the camera plane (billboarded group)
                    r0, r1, w = 0.75, 1.35, 0.045
                    c, s = math.cos(a), math.sin(a)
                    vs = [(c * r0, s * r0, 0), (c * r1 - s * w, s * r1 + c * w, 0), (c * r1 + s * w, s * r1 - c * w, 0)]
                    me.from_pydata(vs, [], [(0, 1, 2)])
                me.materials.append(arcs)
                ob = _link(bpy.data.objects.new("impact", me))
                ob.visible_shadow = False
                ob.location = pos + Vector((0, 0, 0.06 if style == "ground" else 0))
                if style != "ground":
                    _billboard(ob)
                _key_life(ob, f0, f0 + frames - 1)
                for j in range(frames):
                    sc = rad * (1.0 + 0.45 * j / max(1, frames - 1))
                    ob.scale = (sc, sc, sc)
                    ob.keyframe_insert("scale", frame=f0 + j)


def update_effects(frame, data, fr):
    pass
