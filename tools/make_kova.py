"""Cut the custom character Kova (coordinated charcoal hoodie, glowing cyan cube logo, black pants,
white sneakers, spiky charcoal hair and silver goggles on the forehead) offline, without Roblox installed.

    python tools/make_kova.py

Writes avatars_classic/kova.json and assets/avatars_classic/kova/ (avatar.json, body.png, face.png and the
accessory textures). The R6 body UVs/geometry are borrowed from an existing built character (remy); the clothing
atlas is painted with rbx/outfit.py's hoodie/jeans shading plus an isometric cyan cube logo on the chest, and
the catalog accessories (remy's messy hair, skye's forehead glasses) are recoloured to match the reference.
"""
import json
import os
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from rbx import outfit  # noqa: E402

NAME = "kova"
DONOR = "remy"
SKIN = "#E8C19A"
ATLAS_W, ATLAS_H, SCALE = 1024, 512, 2
PARTS = {"Torso": "torso", "Left Arm": "left_arm", "Right Arm": "right_arm",
         "Left Leg": "left_leg", "Right Leg": "right_leg"}

# reference colours
HAIR_COLOR = "#1E1E22"
GOGGLE_COLOR = "#8A8E94"
LOGO_COLOR = "#66F0FF"

SPEC = {
    "name": NAME,
    "role": "classmate",
    "height": 1.0,
    "body_colors": {p: SKIN for p in ("head", "torso", "left_arm", "right_arm", "left_leg", "right_leg")},
    "face": "assets/generated/faces_classic/neutral.png",
    "outfit": {
        "top": {"style": "hoodie", "color": "#4E5156"},
        "bottom": {"style": "jeans", "color": "#161618", "shoes": "#E8EAED", "sole": "#F2F2F2"},
        "logo": {"style": "isometric_cube", "color": LOGO_COLOR, "center": [0.0, 0.13], "size": 0.31},
    },
    "accessories": [139952763739095, 13395037201],
}


def rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])


def _proj(X, Y, Z, cx, cy):
    """Isometric projection of a cube corner (X, Y, Z in studs) onto the torso front."""
    return (X - Y) * 0.8660254 + cx, Z - (X + Y) * 0.5 + cy


def _quad_mask(px, py, quad):
    """Inside test for a convex quad [(x, y) x4]."""
    inside = np.ones(px.shape, bool)
    for i in range(4):
        x0, y0 = quad[i]
        x1, y1 = quad[(i + 1) % 4]
        inside &= (x1 - x0) * (py - y0) - (y1 - y0) * (px - x0) >= 0
    return inside


def _hex_sdf(px, py, cx, cy, a):
    """Signed distance-ish (positive outside) to a regular flat-row hexagon of radius a centred (cx, cy)."""
    dx, dy = px - cx, py - cy
    return np.maximum.reduce((np.abs(dx) * 0.8660254 + np.abs(dy) * 0.5,
                              np.abs(dy))) - a * 0.8660254


def _cube_logo(px, py, center, a, color):
    """Isometric cube made of 3 x 3 beveled tiles on the three visible faces; returns (mask, glow, colour)."""
    cx, cy = center
    col = rgb(color)
    base = np.zeros(px.shape + (3,))
    glow = np.exp(-np.maximum(_hex_sdf(px, py, cx, cy, a) - a * 0.06, 0.0) / 0.045) * 0.55
    glow *= (_hex_sdf(px, py, cx, cy, a) < a * 0.45)
    in_hex = _hex_sdf(px, py, cx, cy, a) <= 0.0
    # faces: (normal axis, screen brightness)
    faces = [
        ("top", lambda u, v: _proj(u * a, v * a, a, cx, cy), 1.28),           # top: brightest
        ("right", lambda u, v: _proj(a, u * a, v * a, cx, cy), 1.05),         # right
        ("left", lambda u, v: _proj(u * a, a, v * a, cx, cy), 0.78),          # left
    ]
    n = 3
    gap = 0.07 / n
    for _, corners, bright in faces:
        for i in range(n):
            for j in range(n):
                u0, u1 = i / n + gap, (i + 1) / n - gap
                v0, v1 = j / n + gap, (j + 1) / n - gap
                quad = [corners(u0, v0), corners(u1, v0), corners(u1, v1), corners(u0, v1)]
                m = _quad_mask(px, py, quad)
                if not m.any():
                    continue
                shade = bright + (0.05 if (i + j) % 2 else 0.0)
                base[m] = np.clip(col * shade + 0.06, 0, 1)
    # gaps between tiles glow dark cyan; only paint inside the cube's hexagon
    painted = base.sum(-1) > 0
    base[in_hex & ~painted] = col * 0.55
    return base, glow


def paint_body(parts_geo):
    W, H = ATLAS_W * SCALE, ATLAS_H * SCALE
    img = np.zeros((H, W, 3))
    filled = np.zeros((H, W), dtype=bool)
    rnd = np.random.RandomState(7)
    S = dict(skin=SKIN, top=SPEC["outfit"]["top"], bottom=SPEC["outfit"]["bottom"])
    logo = SPEC["outfit"]["logo"]
    lcol = rgb(logo["color"])
    for pname, part in PARTS.items():
        g = parts_geo[pname]
        V = np.array(g["verts"], dtype=np.float64)
        N = np.array(g["normals"], dtype=np.float64)
        T = np.array(g["uvs"], dtype=np.float64)
        P = T * np.array([W, H])
        fn = outfit._top if part in ("torso", "left_arm", "right_arm") else outfit._bottom
        for f in g["faces"]:
            (x0, y0), (x1, y1), (x2, y2) = P[f[0]], P[f[1]], P[f[2]]
            area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
            if abs(area) < 1e-9:
                continue
            xa, xb = max(int(np.floor(min(x0, x1, x2))) - 1, 0), min(int(np.ceil(max(x0, x1, x2))) + 1, W)
            ya, yb = max(int(np.floor(min(y0, y1, y2))) - 1, 0), min(int(np.ceil(max(y0, y1, y2))) + 1, H)
            gx, gy = np.meshgrid(np.arange(xa, xb) + 0.5, np.arange(ya, yb) + 0.5)
            w1 = ((gx - x0) * (y2 - y0) - (x2 - x0) * (gy - y0)) / area
            w2 = ((x1 - x0) * (gy - y0) - (gx - x0) * (y1 - y0)) / area
            w0 = 1 - w1 - w2
            mask = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)
            if not mask.any():
                continue
            b0, b1, b2 = w0[mask][:, None], w1[mask][:, None], w2[mask][:, None]
            pos = b0 * V[f[0]] + b1 * V[f[1]] + b2 * V[f[2]]
            nrm = N[f[0]]
            col = fn(part, pos[:, 0], pos[:, 1], pos[:, 2], np.full(len(pos), nrm[2]),
                     np.full(len(pos), nrm[1]), S)
            k = 1.0 - 0.10 * (1 - (pos[:, 1] + 1) / 2) - (0.05 if abs(nrm[0]) > 0.5 else 0.0)
            col = col * k[:, None]
            if part == "torso" and nrm[2] < -0.5:            # glowing cyan isometric cube on the chest
                lx, ly = pos[:, 0], pos[:, 1]
                base, glow = _cube_logo(lx, ly, logo["center"], logo["size"], logo["color"])
                halo = np.exp(-np.maximum(_hex_sdf(lx, ly, logo["center"][0], logo["center"][1], logo["size"]) -
                                          logo["size"] * 0.06, 0.0) / 0.045) * 0.4
                halo *= (_hex_sdf(lx, ly, logo["center"][0], logo["center"][1], logo["size"]) < logo["size"] * 0.5)
                col = col * (1 - halo[:, None] * 0.6) + lcol * (halo[:, None] * 0.6)
                on = base.sum(-1) > 0
                col[on] = base[on]
            yy, xx = np.nonzero(mask)
            img[yy + ya, xx + xa] = col
            filled[yy + ya, xx + xa] = True
    img += rnd.normal(0, 0.005, img.shape[:2])[:, :, None] * filled[:, :, None]
    for _ in range(8):                                       # bleed into empty texels
        if filled.all():
            break
        acc, cnt = np.zeros_like(img), np.zeros(filled.shape)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            sh = np.roll(filled, (dy, dx), (0, 1))
            acc += np.roll(img, (dy, dx), (0, 1)) * sh[:, :, None]
            cnt += sh
        new = (~filled) & (cnt > 0)
        img[new] = acc[new] / cnt[new][:, None]
        filled |= new
    return Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").convert("RGBA")


def recolor_hair(src, dst, color=HAIR_COLOR):
    """Remy's black messy hair, pushed to the reference's spiky charcoal (#1E1E22) with the strand shading kept."""
    im = np.asarray(Image.open(src).convert("RGBA")).astype(np.float32)
    lum = im[..., :3].mean(-1)
    ref = max(np.percentile(lum, 95), 1.0)
    target = np.array([int(color[i:i + 2], 16) for i in (1, 3, 5)], np.float32)
    shade = 0.45 + 0.75 * np.clip(lum / ref, 0, 1.4)
    im[..., :3] = np.clip(shade[..., None] * target, 0, 255)
    Image.fromarray(im.astype(np.uint8), "RGBA").save(dst)


def recolor_goggles(src, dst, color=GOGGLE_COLOR):
    """Skye's forehead glasses: grey metal reshaded to silver (#8A8E94), black lenses kept dark."""
    im = np.asarray(Image.open(src).convert("RGBA")).astype(np.float32)
    lum = im[..., :3].mean(-1)
    metal = lum > 22
    target = np.array([int(color[i:i + 2], 16) for i in (1, 3, 5)], np.float32)
    ref = max(lum[metal].mean() if metal.any() else 1.0, 1.0)
    shade = 0.55 + 0.65 * np.clip(lum / ref, 0, 1.6)
    out = im.copy()
    out[..., :3][metal] = np.clip(shade[..., None] * target, 0, 255)[metal]
    dark = ~metal
    out[..., :3][dark] = np.clip(im[..., :3][dark] * 0.6 + 6, 0, 32)
    Image.fromarray(out.astype(np.uint8), "RGBA").save(dst)


def main():
    donor = json.load(open(os.path.join(ROOT, "assets", "avatars_classic", DONOR, "avatar.json")))
    out_dir = os.path.join(ROOT, "assets", "avatars_classic", NAME)
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(os.path.join(ROOT, "avatars_classic"), exist_ok=True)

    # spec
    json.dump(SPEC, open(os.path.join(ROOT, "avatars_classic", NAME + ".json"), "w"), indent=2)

    # body atlas
    paint_body(donor["parts"]).save(os.path.join(out_dir, "body.png"))

    # face (classic smiley, same drawn decal the other classic avatars use)
    Image.open(os.path.join(ROOT, "assets", "generated", "faces_classic", "neutral.png")).save(
        os.path.join(out_dir, "face.png"))

    # parts: R6 geometry from the donor, fresh textures
    parts = {}
    for name, p in donor["parts"].items():
        q = dict(p)
        q["texture"] = "face.png" if name == "Head" else "body.png"
        if name == "Head":
            q["color"] = [v / 255.0 for v in (232, 193, 154)]        # #E8C19A
        parts[name] = q

    # accessories: donor hair + skye's forehead glasses, recoloured for the reference
    remy = json.load(open(os.path.join(ROOT, "assets", "avatars_classic", "remy", "avatar.json")))
    skye = json.load(open(os.path.join(ROOT, "assets", "avatars_classic", "skye", "avatar.json")))
    hair = next(a for a in remy["accessories"] if str(a["id"]) == "139952763739095")
    goggles = next(a for a in skye["accessories"] if str(a["id"]) == "13395037201")
    hair = dict(hair, texture="acc_139952763739095.png")
    goggles = dict(goggles, texture="acc_13395037201.png")
    recolor_hair(os.path.join(ROOT, "assets", "avatars_classic", "remy", hair["texture"]),
                 os.path.join(out_dir, hair["texture"]))
    recolor_goggles(os.path.join(ROOT, "assets", "avatars_classic", "skye", goggles["texture"]),
                    os.path.join(out_dir, goggles["texture"]))
    # goggles sit forward on the forehead, over the hair like the reference
    goggles["verts"] = [[v[0], v[1] - 0.06, v[2] - 0.34] for v in goggles["verts"]]

    avatar = dict(name=NAME, rig="R6", height=1.0, parts=parts, accessories=[hair, goggles])
    json.dump(avatar, open(os.path.join(out_dir, "avatar.json"), "w"))
    print("built Kova ->", out_dir)


if __name__ == "__main__":
    main()
