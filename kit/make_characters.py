"""Build the reusable MPFB (MakeHuman, CC0 assets) cast once and save it as kit/characters .blend.

Run (Actions, kit.yml): blender -b --python-exit-code 1 -P kit/make_characters.py -- <outdir> <cast.json>
Each character lands in its own collection CH_<ID> (armature + body + clothes + hair + eyes ...),
with images packed, so build.py files can append it without MPFB installed.
Also renders front / side / close-up reference images (CLAUDE.md Section 6) and prints rig info.
"""
import importlib
import json
import math
import os
import sys
from pathlib import Path

import addon_utils
import bpy
from mathutils import Vector

out, cast_path = sys.argv[sys.argv.index("--") + 1:][:2]
os.makedirs(out, exist_ok=True)
cast = json.load(open(cast_path, encoding="utf-8"))

mod = next((m.__name__ for m in addon_utils.modules() if m.__name__.split(".")[-1] == "mpfb"), None)
print("MPFB_MODULE", mod)
addon_utils.enable(mod, default_set=True)
HS = importlib.import_module(mod + ".services.humanservice").HumanService
AS = importlib.import_module(mod + ".services.assetservice").AssetService
TS = importlib.import_module(mod + ".services.targetservice").TargetService
print("ROOTS", AS.get_available_data_roots())

SUBS = ["clothes", "hair", "eyebrows", "eyelashes", "eyes", "teeth", "tongue"]
LIST = {s: [Path(p) for p in AS.list_mhclo_assets(s)] for s in SUBS}
LIST["skins"] = [Path(p) for p in AS.list_mhmat_assets("skins")]
for k, v in LIST.items():
    print("LIST", k, len(v), sorted({p.stem for p in v}))


def frag(p: Path, sub: str) -> str:
    parts = p.as_posix().split(f"/{sub}/")
    return parts[-1] if len(parts) > 1 else p.name


def pick(sub, keys, avoid=()):
    """First asset whose file stem contains a key (keys in priority order)."""
    for k in keys:  # exact stem first, then substring
        for p in LIST[sub]:
            if p.stem.lower() == k.lower():
                return frag(p, sub)
        for p in sorted(LIST[sub], key=lambda q: q.stem):
            s = p.stem.lower()
            if k.lower() in s and not any(a in s for a in avoid):
                return frag(p, sub)
    print("WARN no", sub, "for", keys)
    return ""


bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
report = {}
for ch in cast:
    hi = HS._create_default_human_info_dict()
    ph = hi["phenotype"]
    for k, v in ch.get("macro", {}).items():
        if k in ("african", "asian", "caucasian"):
            ph.setdefault("race", {})[k] = v
        else:
            ph[k] = v
    hi["name"] = ch["id"]
    hi["rig"] = ch.get("rig", "game_engine")
    hi["alternative_materials"] = {}
    for bp in ("eyes", "eyebrows", "eyelashes", "teeth", "tongue", "hair"):
        keys = ch.get(bp)
        hi[bp] = pick(bp if bp != "hair" else "hair", keys) if keys else ""
    hi["clothes"] = [c for c in (pick("clothes", keys, tuple(ch.get("avoid", []))) for keys in ch.get("clothes", [])) if c]
    hi["skin_mhmat"] = pick("skins", ch.get("skin", ["default"]))
    hi["skin_material_type"] = "ENHANCED_SSS"
    hi["eyes_material_type"] = "PROCEDURAL_EYES"
    print("PICK", ch["id"], json.dumps({k: hi[k] for k in ("eyes", "eyebrows", "eyelashes", "hair", "clothes", "skin_mhmat")}))
    st = HS.get_default_deserialization_settings()
    st["subdiv_levels"] = 1
    before = set(bpy.data.objects)
    try:
        base = HS.deserialize_from_dict(hi, st)
    except Exception as e:  # retry with MAKESKIN eyes if procedural eyes are not available
        print("WARN deserialize", repr(e))
        for o in set(bpy.data.objects) - before:
            bpy.data.objects.remove(o, do_unlink=True)
        hi["eyes_material_type"] = "MAKESKIN"
        base = HS.deserialize_from_dict(hi, st)
    objs = set(bpy.data.objects) - before
    col = bpy.data.collections.new("CH_" + ch["id"])
    sc.collection.children.link(col)
    for o in objs:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)
    arm = next((o for o in objs if o.type == "ARMATURE"), None)
    root = arm or base
    root.name = "RIG_" + ch["id"]
    root.location.x = ch.get("x", 0.0)
    bpy.context.view_layer.update()
    zs = [(o.matrix_world @ Vector(c)).z for o in objs if o.type == "MESH" for c in o.bound_box]
    report[ch["id"]] = {"objects": sorted(o.name for o in objs), "height": round(max(zs) - min(zs), 3)}
    print("CHAR", ch["id"], json.dumps(report[ch["id"]]))
    if arm:
        print("BONES", ch["id"], [b.name for b in arm.data.bones])
        for bn in ("head", "neck_01", "upperarm_r", "lowerarm_r", "hand_r", "index_01_r", "thumb_01_r", "spine_03", "pelvis"):
            b = arm.data.bones.get(bn)
            if b:
                m = b.matrix_local
                print("BONE", ch["id"], bn, "head", tuple(round(x, 3) for x in b.head_local), "tail",
                      tuple(round(x, 3) for x in b.tail_local),
                      "x", tuple(round(x, 2) for x in m.col[0][:3]), "z", tuple(round(x, 2) for x in m.col[2][:3]))

# ---- reference renders (front / side / close-up) for every character
sc.render.engine = "CYCLES"
sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = "CPU", 24, True
sc.render.resolution_x, sc.render.resolution_y = 540, 960
w = bpy.data.worlds.new("w")
w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.4
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.35, 0.4, 0.5, 1)
sc.world = w
for nm, loc, en, col in (("key", (-1.8, -2.6, 2.6), 500, (1, 0.9, 0.8)), ("rim", (1.8, 2.2, 2.4), 700, (0.5, 0.7, 1))):
    ld = bpy.data.lights.new(nm, "AREA")
    ld.energy, ld.color, ld.size = en, col, 1.5
    lo = bpy.data.objects.new(nm, ld)
    sc.collection.objects.link(lo)
    lo.location = loc
    tt = lo.constraints.new("TRACK_TO")
    tgt = bpy.data.objects.new(nm + "_t", None)
    sc.collection.objects.link(tgt)
    tgt.location = (0, 0, 1.2)
    tt.target, tt.track_axis, tt.up_axis = tgt, "TRACK_NEGATIVE_Z", "UP_Y"
cd = bpy.data.cameras.new("cam")
cam = bpy.data.objects.new("cam", cd)
sc.collection.objects.link(cam)
sc.camera = cam
aim = bpy.data.objects.new("aim", None)
sc.collection.objects.link(aim)
tc = cam.constraints.new("TRACK_TO")
tc.target, tc.track_axis, tc.up_axis = aim, "TRACK_NEGATIVE_Z", "UP_Y"
for ch in cast:
    for c in bpy.data.collections:
        if c.name.startswith("CH_"):
            c.hide_render = c.name != "CH_" + ch["id"]
    x, h = ch.get("x", 0.0), report[ch["id"]]["height"]
    views = (("front", (x, -4.2, h * 0.55), (x, 0, h * 0.52), 50),
                               ("side", (x + 4.2, 0, h * 0.55), (x, 0, h * 0.52), 50),
                               ("close", (x + 0.25, -0.9, h * 0.94), (x, 0, h * 0.93), 70))
    for view, cl, al, lens in views[:1] if ch.get("preview_only") else views:
        cam.location, aim.location, cd.lens = cl, al, lens
        sc.render.filepath = os.path.join(out, f"{ch['id']}_{view}.png")
        bpy.ops.render.render(write_still=True)
        print("REF", ch["id"], view)
for c in bpy.data.collections:
    c.hide_render = False

# ---- keep only the real cast (drop wardrobe previews), pack images, save
for o in list(sc.collection.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for ch in cast:
    if ch.get("preview_only"):
        c = bpy.data.collections["CH_" + ch["id"]]
        for o in list(c.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.collections.remove(c)
        report.pop(ch["id"], None)
bpy.ops.outliner.orphans_purge(do_recursive=True) if hasattr(bpy.ops.outliner, "orphans_purge") else None
try:
    bpy.ops.file.pack_all()
except Exception as e:
    print("WARN pack", e)
path = os.path.join(out, "characters.blend")
bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
json.dump(report, open(os.path.join(out, "characters.json"), "w"), indent=1)
print("SAVED", path, os.path.getsize(path))
