"""Live-Blender preview strips of chosen shots (mid-shot frame, or an offset in seconds into the shot)."""
import os

import bpy
import numpy as np


def strip(names, out_png, pct=20, samples=12, offsets=None):
    sc = bpy.data.scenes["SHADOW"]
    for s in bpy.data.scenes:
        s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 1080, 1920, pct
    sc.render.engine = "CYCLES"
    sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = "CPU", samples, True
    mk = sorted((m.frame, m.name[2:]) for m in sc.timeline_markers)
    span = {}
    for i, (f, n) in enumerate(mk):
        span[n] = (f, mk[i + 1][0] if i + 1 < len(mk) else sc.frame_end)
    tiles = []
    for n in names:
        a, b = span[n]
        f = (a + b) // 2 if not offsets or n not in offsets else a + int(offsets[n] * sc.render.fps)
        sc.frame_set(f)
        p = os.path.join(os.path.dirname(out_png), f"t_{n}.png")
        sc.render.filepath = p
        bpy.ops.render.render(write_still=True, scene=sc.name)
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
    return {"size": [W, H]}
