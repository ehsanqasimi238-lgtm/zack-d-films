"""Draft pass: build a project scene and render its key frames small and fast.

Run: blender -b --python-exit-code 1 -P scripts/draft_render.py -- <project> <outdir>

Frames come from the main scene's "draft_times" property (seconds) set by build.py
(hook frames every 0.5 s for 0-4 s, then one per shot). 45% size (486x864), 10 spp.
"""
import os
import runpy
import sys

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
project, outdir = sys.argv[sys.argv.index("--") + 1:][:2]
prof = {"engine": "CYCLES", "samples": 10, "max_bounces": 6, "denoise": True, "motion_blur": False, "render_fps": 60}
runpy.run_path(os.path.join(ROOT, "projects", project, "build.py"))["build"](prof, 60)

sc = bpy.context.scene
for s in bpy.data.scenes:
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 1080, 1920, 45
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = 10
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 6
os.makedirs(outdir, exist_ok=True)
for i, t in enumerate(sc.get("draft_times", [0.0])):
    sc.frame_set(int(round(t * 60)) + 1)
    sc.render.filepath = os.path.join(outdir, f"d_{i:03d}.png")
    bpy.ops.render.render(write_still=True)
    print(f"DRAFT {i} t={t:.2f}")
