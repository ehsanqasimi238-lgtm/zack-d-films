"""Live-Blender test bench for realcat.py: builds the cat in a CATTEST scene and renders a portrait.
Run from the MCP bridge: exec(open(this).read()); result = run(out_png, fur=True, pct=40).
"""
import importlib
import sys

import bpy

P = r"C:\Users\Zahra Jan\zack D films\projects\CONTENT-20261218-0001"
if P not in sys.path:
    sys.path.insert(0, P)


def run(out_png, fur=True, pct=40, samples=32, cam=(0.42, 0.75, 0.3), aim=(0, 0.02, 0.19), lens=55):
    import povkit as K
    sys.modules.pop("realcat", None)
    import realcat as RC
    main = bpy.context.window.scene
    old = bpy.data.scenes.get("CATTEST")
    if old:
        for o in list(old.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.scenes.remove(old)
    for ng in [g for g in bpy.data.node_groups if g.name.endswith("_fur") or g.name == "dbgfur"]:
        bpy.data.node_groups.remove(ng)
    sc = bpy.data.scenes.new("CATTEST")
    bpy.context.window.scene = sc
    try:
        root, head, tail, eyes, parts = RC.build_cat(fur_density=1.0 if fur else 0.0)
        if not fur:
            for o in sc.objects:
                if "fur" in o.modifiers:
                    o.modifiers["fur"].show_render = False
        w = bpy.data.worlds.new("catw")
        w.use_nodes = True
        bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
        bg.inputs["Color"].default_value = (0.01, 0.025, 0.08, 1)
        sc.world = w
        K.light("AREA", (0.5, 0.6, 0.6), 18, (1.0, 0.8, 0.6), 0.4, name="cat_key", target=(0, 0.05, 0.2))
        K.light("AREA", (-0.5, -0.4, 0.6), 25, (0.4, 0.6, 1.0), 0.3, name="cat_rim", target=(0, 0, 0.25))
        K.light("AREA", (-0.5, 0.7, 0.3), 6, (0.6, 0.7, 1.0), 0.6, name="cat_fill", target=(0, 0, 0.2))
        try:
            sc.view_settings.view_transform = "AgX"
        except TypeError:
            pass
        sc.render.engine = "CYCLES"
        sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = "CPU", samples, True
        sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1080, 1920, pct
        cd = bpy.data.cameras.new("catcam")
        cd.lens = lens
        c = K.link(bpy.data.objects.new("catcam", cd))
        c.location = cam
        c.rotation_euler = K.look(c.location, aim)
        sc.camera = c
        sc.render.filepath = out_png
        bpy.ops.render.render(write_still=True, scene=sc.name)
    finally:
        bpy.context.window.scene = main
    return {"ok": True}
