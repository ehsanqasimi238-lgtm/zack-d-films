"""Low-res test stills of chosen shots (inside the user's Blender), joined into one strip PNG."""
import os

import bpy
import numpy as np


def tile(scene, name, out_dir, pct=22, samples=12, u=0.5):
    sc = bpy.data.scenes[scene]
    for s in bpy.data.scenes:
        s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 1080, 1920, pct
    sc.render.engine = "CYCLES"
    sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = "CPU", samples, True
    mk = sorted((m.frame, m.name[2:]) for m in sc.timeline_markers)
    span = {n: (f, mk[i + 1][0] if i + 1 < len(mk) else sc.frame_end) for i, (f, n) in enumerate(mk)}
    a, b = span[name]
    sc.frame_set(int(a + (b - a) * u))
    p = os.path.join(out_dir, f"t_{name}.png")
    sc.render.filepath = p
    bpy.ops.render.render(write_still=True, scene=sc.name)
    return p


def join(paths, out_png):
    tiles = []
    for p in paths:
        im = bpy.data.images.load(p)
        w, h = im.size
        tiles.append(np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4))
        bpy.data.images.remove(im)
    st = np.concatenate(tiles, axis=1)
    H, W = st.shape[:2]
    img = bpy.data.images.new("strip", W, H)
    img.pixels = st.ravel()
    img.filepath_raw, img.file_format = out_png, "PNG"
    img.save()
    bpy.data.images.remove(img)
    return out_png
