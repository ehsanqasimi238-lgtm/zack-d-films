"""Render a frame range of a project in headless Blender (Cycles CPU).

Run: blender -b -P scripts/render_chunk.py -- <project> <profile> <start> <end> <outdir>

projects/<project>/build.py must define build(profile: dict, fps: int) which creates
the whole scene from scratch (so any chunk can be rendered on any machine).
Finished frames are skipped on re-run (crash-safe resume).
"""
import json
import os
import runpy
import sys

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

project, profile_name, start, end, outdir = sys.argv[sys.argv.index("--") + 1:][:5]
start, end = int(start), int(end)

prof = json.load(open(os.path.join(ROOT, "profiles.json")))[profile_name]
proj = json.load(open(os.path.join(ROOT, "projects", project, "project.json")))
fps = prof["render_fps"]

runpy.run_path(os.path.join(ROOT, "projects", project, "build.py"))["build"](prof, fps)

scene = bpy.context.scene
scene.render.fps = fps
scene.render.resolution_x, scene.render.resolution_y = 1080, 1920
scene.render.resolution_percentage = int(prof.get("resolution_pct", 100))
for s in bpy.data.scenes:  # caption scene must match the main render size
    s.render.resolution_percentage = scene.render.resolution_percentage
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = int(proj.get("samples_override", prof["samples"]))
scene.cycles.use_denoising = bool(prof["denoise"])
scene.cycles.max_bounces = int(prof["max_bounces"])
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = float(prof["adaptive_threshold"])
scene.render.use_motion_blur = bool(prof["motion_blur"])
scene.render.motion_blur_shutter = float(prof.get("shutter", 0.5))

scene.frame_start, scene.frame_end = start, end
scene.render.image_settings.file_format = "PNG"
scene.render.use_overwrite = False
scene.render.use_placeholder = True
os.makedirs(outdir, exist_ok=True)
scene.render.filepath = os.path.join(outdir, "f_")

bpy.ops.render.render(animation=True)
print(f"CHUNK_DONE {project} frames {start}-{end} samples={scene.cycles.samples}")
