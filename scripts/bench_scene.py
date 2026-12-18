"""Benchmark Cycles CPU on the CI runner at 1080x1920.

Run: blender -b -P scripts/bench_scene.py -- <samples> <max_bounces>
Renders 3 frames; frame 1 includes one-time startup (BVH, denoiser load),
frames 2-3 show the sustained per-frame time used for animation estimates.
Prints: BENCH samples=S bounces=B first=<s> sustained=<s>
"""
import sys
import time

import bpy

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
samples = int(args[0]) if len(args) > 0 else 16
bounces = int(args[1]) if len(args) > 1 else 12

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.resolution_x, scene.render.resolution_y = 1080, 1920
scene.render.resolution_percentage = 100
scene.render.filepath = "/tmp/bench.png"
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = samples
scene.cycles.use_denoising = True
scene.cycles.max_bounces = bounces
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.03 if bounces <= 4 else 0.01


def mat(color, rough):
    m = bpy.data.materials.new("m")
    m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = rough
    return m


bpy.ops.mesh.primitive_plane_add(size=30)
bpy.context.object.data.materials.append(mat((0.6, 0.5, 0.35, 1), 0.7))
spheres = []
for x, c in [(-1.6, (0.1, 0.4, 0.9, 1)), (0, (0.9, 0.2, 0.1, 1)), (1.6, (0.1, 0.8, 0.3, 1))]:
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.7, location=(x, 0, 0.7), segments=64, ring_count=32)
    bpy.ops.object.shade_smooth()
    bpy.context.object.data.materials.append(mat(c, 0.25))
    spheres.append(bpy.context.object)
bpy.ops.object.light_add(type="SUN", location=(4, -4, 8))
bpy.context.object.data.energy = 4.0
bpy.ops.object.camera_add(location=(0, -7, 2.2), rotation=(1.35, 0, 0))
scene.camera = bpy.context.object
world = bpy.data.worlds.new("w")
world.use_nodes = True
next(n for n in world.node_tree.nodes if n.type == "BACKGROUND").inputs["Color"].default_value = (0.25, 0.45, 0.9, 1)
scene.world = world

times = []
for i in range(3):
    spheres[1].location.z = 0.7 + 0.3 * i  # move something so frames differ
    t0 = time.time()
    bpy.ops.render.render(write_still=False)
    times.append(time.time() - t0)
sustained = sum(times[1:]) / 2
print(f"BENCH samples={samples} bounces={bounces} first={times[0]:.2f} sustained={sustained:.2f}")
