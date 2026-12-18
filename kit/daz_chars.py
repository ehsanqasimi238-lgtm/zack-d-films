"""Import Daz Genesis 9 characters with Diffeomorphic (headless), add FACS, render a review sheet per character.

blender -b --python-exit-code 1 -P kit/daz_chars.py -- <content_dir> <out_dir> [char names...]

Daz content is licensed (Standard EULA): only PNG previews may be published. The .blend that this script saves
holds Daz geometry and must be encrypted before upload (see .github/workflows/dazkit.yml).
"""
import glob
import json
import math
import re
import os
import urllib.parse
import sys
import time

import addon_utils
import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
CONTENT, OUT = argv[0], argv[1]
WANT = argv[2:] or ["Amala", "Fabrice", "Kat", "Laura", "Matt", "Ty", "Kin"]
os.makedirs(OUT, exist_ok=True)
for m in ("import_daz",):
    addon_utils.enable(m, default_set=True)
from import_daz.settings import GS  # noqa: E402
try:  # daz.load_uv lives in the optional "Mesh Tools" feature, which is off by default
    import import_daz.mesh_tools as _daz_mesh_tools  # noqa: E402
    _daz_mesh_tools.register()
except Exception as e:
    print("MESHTOOLS", e, flush=True)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import daz_fit  # noqa: E402

MALE = ("Fabrice", "Matt", "Ty")
# hair colour (RGB tint for card hair, melanin for strand hair) per character
HAIR = {"Amala": ((0.045, 0.028, 0.018), 0.9), "Kat": ((0.32, 0.11, 0.04), 0.45), "Laura": ((0.3, 0.19, 0.09), 0.5),
        "Kin": ((0.05, 0.035, 0.025), 0.85), "Fabrice": ((0.015, 0.012, 0.01), 0.97), "Matt": ((0.06, 0.04, 0.025), 0.75),
        "Ty": ((0.02, 0.015, 0.012), 0.92)}

GS.contentDirs = [CONTENT]
GS.mdlDirs, GS.cloudDirs = [], []
GS.silentMode = True
GS.verbosity = 1
GS.setRootPaths()
G9 = CONTENT + "/People/Genesis 9/"


def find(pattern):
    r = sorted(glob.glob(G9 + pattern, recursive=True), key=len)
    return r[0].replace("\\", "/") if r else None


# expressions as FACS recipes (reference shorts: big readable acting)
EXPR = {
    "neutral": {},
    "creepy_grin": {"MouthSmile": 1.0, "EyeWide": 0.7, "BrowInnerUp": 0.5, "CheekSquint": 0.3},
    "pain_wince": {"EyeSquint": 1.0, "BrowDown": 0.9, "NoseSneer": 0.8, "MouthStretch": 0.7, "MouthFrown": 0.6, "JawOpen": 0.2},
    "shock": {"EyeWide": 1.0, "BrowInnerUp": 1.0, "BrowOuterUp": 0.9, "JawOpen": 0.55, "MouthFunnel": 0.3},
    "suspicious": {"EyeSquint": 0.6, "BrowDown": 0.5, "MouthPress": 0.6, "EyeLookOut": 0.6, "MouthSmile": 0.15},
}


def set_expr(rig, recipe):
    keys = [k for k in rig.keys() if k.lower().startswith("facs_")]
    for k in keys:
        if isinstance(rig[k], float):
            rig[k] = 0.0
    n = 0
    for k in keys:
        low = k.lower()
        for unit, v in recipe.items():
            u = unit.lower()
            if ("_" + u) in low and not any(x in low for x in ("counter", "ctrl")):
                rig[k] = v
                n += 1
    rig.update_tag()
    bpy.context.view_layer.update()
    return n


def setup_scene():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 32
    sc.cycles.use_denoising = True
    sc.cycles.transparent_max_bounces = 64  # layered hair cards (bangs) went black at the default 8
    sc.render.resolution_x, sc.render.resolution_y = 540, 960
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    w = bpy.data.worlds.new("W")
    if w.node_tree is None:
        w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.12, 0.42, 0.62, 1)  # reference cyan/sky backdrop
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.3
    sc.view_settings.exposure = -0.4
    sc.world = w
    return sc


def light(name, loc, energy, target, color=(1, 1, 1), size=1.2):
    L = bpy.data.objects.new(name, bpy.data.lights.new(name, "AREA"))
    L.data.energy, L.data.size, L.data.color = energy, size, color
    L.location = loc
    bpy.context.scene.collection.objects.link(L)
    L.rotation_euler = (Vector(loc) - Vector(target)).to_track_quat("Z", "Y").to_euler()
    return L


SUFFIX = {"base": ("_D_", "_Diffuse", "_diffuse", "_BaseColor", "_Base_Color", "_Col", "_col", "_Color", "_D."),
          "rough": ("_R_", "_Roughness", "_roughness", "_R."),
          "normal": ("_NM_", "_Normal", "_normal", "_N_", "_NM."),
          "alpha": ("_O_", "_Opacity", "_opacity", "_Alpha", "_alpha", "_Trans", "_O.", "_Op_", "_T_"),
          "sss": ("_SSS_", "_SSS.")}
TEXB = CONTENT + "/Runtime/Textures/DAZ/Characters/Genesis9/Base/"
EYE_TEX = [TEXB + "Eyes/G9_Eyes03_D.jpg", TEXB + "Eyes/G9_Eyes03_NM.jpg"]
LASH_TEX = TEXB + "Eyelashes/Genesis9_Eyelashes01_C.jpg"
BROW_TEX = {"base": TEXB + "Eyebrows/AlbedoVariation02_Medium_Thick.jpg", "alpha": TEXB + "Eyebrows/OpacityCutout02_Thick.jpg",
            "normal": TEXB + "Eyebrows/NormalMap02_Thick.jpg"}
CLEAR = ("cornea", "moisture", "tear", "occlusion", "eyemoist", "refraction")
SKIN = ("skin", "head", "body", "arms", "legs", "face", "lips", "ears", "torso", "mouth", "gums", "nails")


def sibling_maps(paths):
    """From any texture of a material, find base/rough/normal/alpha/sss siblings in the same folder."""
    found = {}
    for path in paths:
        d, f = os.path.split(path)
        if not os.path.isdir(d):
            continue
        stem = f
        for keys in SUFFIX.values():
            for k in keys:
                if k in f:
                    stem = f.split(k)[0]
        for g in os.listdir(d):
            if not g.startswith(stem) or not g.lower().endswith((".jpg", ".jpeg", ".png", ".tif", ".tga")):
                continue
            for kind, keys in SUFFIX.items():
                if kind not in found and any(k in g for k in keys):
                    found[kind] = os.path.join(d, g)
    return found


DUF_MAPS = {}  # surface name -> {kind: texture} read straight from material presets (PBRSkin shader missing on Linux)


def duf_maps(paths):
    out = {}
    for path in paths:
        try:
            mats = daz_fit.load(path).get("scene", {}).get("materials", [])
        except Exception as e:
            print("DUFMAPFAIL", os.path.basename(path), str(e)[:120], flush=True)
            continue
        for m in mats:
            found = {}
            img = ((m.get("diffuse") or {}).get("channel") or {}).get("image_file")
            if img:
                found["base"] = img
            for ex in m.get("extra", []) or []:
                for ch in ex.get("channels", []) or []:
                    c = ch.get("channel", ch)
                    cid, img = (c.get("id", "") + " " + c.get("label", "")).lower(), c.get("image_file")
                    if not img:
                        continue
                    kind = ("alpha" if "opacity" in cid or "cutout" in cid else "normal" if "normal" in cid else
                            "rough" if "rough" in cid else "base" if any(k in cid for k in ("base color", "diffuse", "albedo")) else None)
                    if kind:
                        found.setdefault(kind, img)
            found = {k: CONTENT + urllib.parse.unquote(v) for k, v in found.items()}
            found = {k: v for k, v in found.items() if os.path.exists(v)}
            if "base" in found:
                for k, v in sibling_maps([found["base"]]).items():
                    found.setdefault(k, v)
            for g in m.get("groups", []) or []:
                if found:
                    out[g.lower()] = found
        anim = {}  # "All MAT" presets set textures as channel overrides: #materials/Head:?diffuse/image_file
        for an in daz_fit.load(path).get("scene", {}).get("animations", []):
            u = urllib.parse.unquote(an.get("url", ""))
            k = (an.get("keys") or [[0, None]])[0][1]
            if not (u.endswith("/image_file") and "#materials/" in u and isinstance(k, str) and k):
                continue
            g, ch = u.split("#materials/")[1].split(":")[0].lower(), u.split("?", 1)[-1].lower()
            kind = ("base" if ch.startswith("diffuse/") else "alpha" if "cutout opacity" in ch else
                    "normal" if "normal map" in ch and "detail" not in ch else "dnormal" if "detail normal" in ch else
                    "rough" if "lobe 1 roughness" in ch or "glossy roughness" in ch else None)
            if kind:
                anim.setdefault(g, {})[kind] = CONTENT + urllib.parse.unquote(k)
        for g, f in anim.items():
            if "dnormal" in f:
                f.setdefault("normal", f.pop("dnormal"))
            f = {k: v for k, v in f.items() if os.path.exists(v)}
            if f:
                out.setdefault(g, {}).update(f)
    print("DUFMAPS", {k: {kk: os.path.basename(vv) for kk, vv in v.items()} for k, v in out.items()}, flush=True)
    return out


def fix_materials():
    """Rebuild every Daz material as a clean Principled BSDF (robust on Linux without Daz built-in shaders)."""
    done = 0
    skinmats = {sl.material.name for o in bpy.data.objects if o.type == "MESH"
                and not any(k in o.name.lower() for k in ("hair", "pixie", "shirt", "shorts")) for sl in o.material_slots if sl.material}
    for m in bpy.data.materials:
        if not m.node_tree:
            continue
        nodes, links = m.node_tree.nodes, m.node_tree.links
        paths = [bpy.path.abspath(n.image.filepath) for n in nodes if n.type == "TEX_IMAGE" and n.image]
        low = m.name.lower()
        maps = sibling_maps(paths)
        for n in nodes:  # what each texture fed in the importer's graph
            if n.type != "TEX_IMAGE" or not n.image:
                continue
            path = bpy.path.abspath(n.image.filepath)
            fn = os.path.basename(path).lower()
            socks = " ".join(l.to_socket.name.lower() for o in n.outputs for l in o.links)
            stem_cs = os.path.splitext(os.path.basename(path))[0]
            kind = ("alpha" if any(k in socks for k in ("alpha", "opacity", "cutout")) or stem_cs.endswith("T") or stem_cs.endswith("_O")
                    or "trans" in fn or "opacity" in fn else
                    "normal" if "normal" in socks or fn.startswith("no_") or "normal" in fn or "_nm" in fn else
                    "rough" if "rough" in socks or "_r_" in fn else
                    "base" if any(k in socks for k in ("color", "diffuse", "base")) or not socks else None)
            if kind and kind not in maps and "_sss" not in fn and "slw" not in fn:
                maps[kind] = path
        if any(k in low for k in ("hair", "bang", "cap")):  # Daz hair: classify by file name (NO_ normal, *T alpha)
            hm = {}
            for path in paths:
                fn = os.path.basename(path).lower()
                k = ("normal" if fn.startswith("no_") or "normal" in fn else
                     "alpha" if "hairt" in fn or "opacity" in fn or "hair cap" in fn else "base")
                hm.setdefault(k, path)
            maps = hm
        if ("hair" in low or "cap" in low) and "base" not in maps:
            rest = [bpy.path.abspath(n.image.filepath) for n in nodes if n.type == "TEX_IMAGE" and n.image
                    and bpy.path.abspath(n.image.filepath) not in maps.values()]
            if rest:
                maps["base"] = rest[0]
        key = re.sub(r"-\d+$", "", m.name).lower()
        if m.name in skinmats and key in DUF_MAPS:  # preset textures the importer could not attach
            for k, v in DUF_MAPS[key].items():
                maps.setdefault(k, v)
        if not maps:  # G9 eyes/lashes/brows: Daz shader lost their maps; use the shipped Genesis 9 textures
            if low.startswith("eye left") or low.startswith("eye right") or "iris" in low or "sclera" in low:
                maps = {"base": EYE_TEX[0], "normal": EYE_TEX[1]}
            elif "eyelash" in low:
                maps = {"alpha": LASH_TEX}
            elif "eyebrow" in low:
                maps = dict(BROW_TEX)
        print("MATDBG", m.name, [os.path.basename(x) for x in paths][:4], {k: os.path.basename(v) for k, v in maps.items()}, flush=True)
        for n in list(nodes):
            nodes.remove(n)
        out = nodes.new("ShaderNodeOutputMaterial")
        bs = nodes.new("ShaderNodeBsdfPrincipled")
        links.new(bs.outputs[0], out.inputs[0])
        if any(c in low for c in CLEAR):  # cornea / eye moisture / tear: clear glass
            bs.inputs["Alpha"].default_value = 0.0 if ("occlusion" in low or "moisture" in low or "tear" in low) else 1.0
            bs.inputs["Roughness"].default_value = 0.02
            bs.inputs["Transmission Weight"].default_value = 1.0
            bs.inputs["IOR"].default_value = 1.376
            m.blend_method = "HASHED" if hasattr(m, "blend_method") else None
            done += 1
            continue

        def img(kind, noncolor=False):
            if kind not in maps:
                return None
            t = nodes.new("ShaderNodeTexImage")
            t.image = bpy.data.images.load(maps[kind], check_existing=True)
            if noncolor:
                t.image.colorspace_settings.name = "Non-Color"
            return t
        b = img("base")
        if b and "eyebrow" in low:  # brow albedo is a light variation map: tint it dark brown
            mul = nodes.new("ShaderNodeMix")
            mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
            mul.inputs["Factor"].default_value = 1.0
            mul.inputs[7].default_value = (0.09, 0.055, 0.035, 1)
            links.new(b.outputs["Color"], mul.inputs[6])
            links.new(mul.outputs[2], bs.inputs["Base Color"])
        elif b:
            links.new(b.outputs["Color"], bs.inputs["Base Color"])
        elif "hair" in low or "cap" in low:
            bs.inputs["Base Color"].default_value = (0.06, 0.035, 0.02, 1)
        if "teeth" in low:
            bs.inputs["Base Color"].default_value = (0.75, 0.7, 0.62, 1)
        r = img("rough", True)
        if r:
            links.new(r.outputs["Color"], bs.inputs["Roughness"])
        else:
            bs.inputs["Roughness"].default_value = 0.45
        nm = img("normal", True)
        if nm:
            nmap = nodes.new("ShaderNodeNormalMap")
            nmap.inputs["Strength"].default_value = 0.6
            links.new(nm.outputs["Color"], nmap.inputs["Color"])
            links.new(nmap.outputs["Normal"], bs.inputs["Normal"])
        if "eyelash" in low and not b:
            bs.inputs["Base Color"].default_value = (0.015, 0.01, 0.008, 1)
        a = img("alpha", True)
        if a:
            links.new(a.outputs["Color"], bs.inputs["Alpha"])
            try:
                m.blend_method = "HASHED"
            except Exception:
                pass
        if any(k in low for k in SKIN) and "eyelash" not in low and "brow" not in low:
            bs.inputs["Subsurface Weight"].default_value = 0.18
            bs.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.2)
            bs.inputs["Subsurface Scale"].default_value = 0.008
            if b:
                links.new(b.outputs["Color"], bs.inputs["Base Color"])
        done += 1
    print("FIXMAT", done, flush=True)


report = {}
for name in WANT:
    t0 = time.time()
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.armatures, bpy.data.node_groups):
        for b in list(coll):
            if b.users == 0 or coll is bpy.data.materials or coll is bpy.data.images:
                try:
                    coll.remove(b)
                except Exception:
                    pass
    preset = (find("Characters/EG Kin.duf") if name == "Kin" else find(f"Characters/{name} for Genesis 9.duf"))
    base = G9 + "Genesis 9.duf"
    male = name in MALE
    hair = (find("Hair/**/G9 Base dForce Pixie Hair.duf") if male else find("Hair/**/Kin Hair.duf"))
    shirt = find("Clothing/**/G9 Base Shirt.duf")
    shorts = find("Clothing/**/G9 Base Shorts.duf")
    ctrl = daz_fit.char_controls(preset) if preset else {}
    print("CHAR", name, os.path.basename(preset or "?"), ctrl, flush=True)

    def imp(path, **kw):  # every figure unmorphed; the character shape is fitted afterwards (kit/daz_fit.py)
        return bpy.ops.daz.easy_import_daz(filepath=path, files=[{"name": os.path.basename(path)}], directory=os.path.dirname(path) + "/",
                                           fitMeshes="UNIQUE", useMergeRigs=False, useEliminateEmpties=True, **kw)
    r = imp(base, useMergeMaterials=False, useFacs=True, useFacsexpr=True)  # merging folded Head/Body/Arms into Legs
    body_rig = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
    body_mesh = next((o for o in bpy.data.objects if o.type == "MESH" and o.parent == body_rig), None)
    body_rig.name, body_mesh.name = name, name + " Body"
    brows = find("Anatomy/**/G9 Eyebrows Card Style 01.duf")  # EG Kin Eyebrows is a full-figure shell (black patches)
    anatomy = [find(f"Anatomy/**/Genesis 9 {p}.duf") for p in ("Eyes", "Mouth", "Eyelashes", "Tear")] + [brows]
    for part in [a for a in anatomy if a]:  # G9 eyes/mouth/lashes/tear/brows are separate figures
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        body_rig.select_set(True)
        bpy.context.view_layer.objects.active = body_rig
        try:
            ra = imp(part, useTransferFace=True)
        except Exception as e:
            ra = str(e)[:150]
        print("ANAT", name, os.path.basename(part), ra, flush=True)
    char_meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    uvf = CONTENT + "/data/Daz 3D/Genesis 9/Base/UV Sets/Daz 3D/Base/Base Multi UDIM.dsf"
    if os.path.exists(uvf):  # every G9 skin preset uses Multi UDIM; the base figure loads another set
        for o in bpy.context.view_layer.objects:
            o.select_set(o is body_mesh)
        bpy.context.view_layer.objects.active = body_mesh
        try:
            before = {u.name for u in body_mesh.data.uv_layers}
            print("UV", name, bpy.ops.daz.load_uv(filepath=uvf), flush=True)
            new = [u for u in body_mesh.data.uv_layers if u.name not in before] or                   [u for u in body_mesh.data.uv_layers if "multi" in u.name.lower()]
            if new:
                body_mesh.data.uv_layers.active = new[0]
                new[0].active_render = True
            print("UVS", name, [(u.name, u.active_render) for u in body_mesh.data.uv_layers], flush=True)
        except Exception as e:
            print("UVFAIL", name, str(e)[:200], flush=True)
    mats = ([preset] if name == "Kin" else
            [find(f"Characters/**/{name} G9 All MAT.duf"), find(f"Characters/**/{name} G9 Eyes.duf"), find(f"Characters/**/{name} G9 Eyelashes.duf")])
    for mat in [m for m in mats if m]:  # skin, eyes, lashes, brows textures (the figure preset carries shape only)
        for o in bpy.context.view_layer.objects:
            o.select_set(o in char_meshes)
        bpy.context.view_layer.objects.active = body_mesh
        try:
            print("MAT", name, os.path.basename(mat), bpy.ops.daz.import_daz_materials(filepath=mat), flush=True)
            DUF_MAPS.update(duf_maps([mat]))
        except Exception as e:
            print("MATFAIL", name, str(e)[:200], flush=True)
    for wear in [hair, shirt, shorts]:  # wearables one by one onto the selected figure
        if not wear:
            continue
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        body_rig.select_set(True)
        bpy.context.view_layer.objects.active = body_rig
        try:
            rw = imp(wear, useTransferClothes=True, useTransferHair=True)
        except Exception as e:  # keep going; report what failed
            rw = str(e)[:200]
        print("WEAR", name, os.path.basename(wear), rw, flush=True)
    for o in bpy.data.objects:
        if o.type == "MESH":
            me = o.data
            print("MESH", name, o.name, len(me.vertices), len(me.edges), len(me.polygons),
                  len(me.shape_keys.key_blocks) if me.shape_keys else 0, flush=True)
    fit = daz_fit.fit_character(ctrl, body_rig, body_mesh, CONTENT + "/data/Daz 3D/Genesis 9",
                                log=lambda *a: print(*a, flush=True)) if ctrl else {"ok": False}
    daz_fit.rebind(body_rig)
    fix_materials()
    hc = HAIR.get(name, ((0.05, 0.035, 0.025), 0.8))
    strands = False
    for o in sorted(bpy.data.objects, key=lambda o: "cap" in o.name.lower()):  # strand meshes first, caps last
        low = o.name.lower()
        if o.type != "MESH" or not any(k in low for k in ("hair", "pixie")):
            continue
        st = daz_fit.strands_to_hair(o, body_rig, hc[1]) if not len(o.data.polygons) else None
        if st:
            print("STRANDS", name, o.name, st, flush=True)
            strands = True
            continue
        daz_fit.hair_tint(o, hc[0])
        if male and "cap" in low and not strands:  # only when no strand hair came through
            daz_fit.short_hair_gn(o, hc[1])
            print("SHORTHAIR", name, o.name, flush=True)
    print("FIT", name, fit, flush=True)
    imgs = [(im.name, im.filepath, os.path.exists(bpy.path.abspath(im.filepath)), tuple(im.size)) for im in bpy.data.images]
    print("IMAGES", name, len(imgs), "missing", sum(1 for i in imgs if not i[2]), imgs[:6], flush=True)
    if body_mesh:
        for m in body_mesh.data.materials[:4]:
            tex = [n.image.name for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image] if m and m.node_tree else []
            print("MATNODES", name, m.name if m else None, len(m.node_tree.nodes) if m and m.node_tree else 0, tex[:4], flush=True)
    objs = {o.name: o.type for o in bpy.data.objects}
    print("OBJS", name, objs, flush=True)
    rig = next((o for o in bpy.data.objects if o.type == "ARMATURE" and o.name.startswith(name)), None)         or next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
    if not rig:
        report[name] = "no rig"
        continue
    sc = setup_scene()
    head = rig.pose.bones.get("head")
    hp = rig.matrix_world @ head.head if head else Vector((0, 0, 1.6))
    cam = bpy.data.objects.new("CAM", bpy.data.cameras.new("CAM"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    light("key", hp + Vector((-1.0, -1.3, 0.6)), 110, hp)
    light("rim", hp + Vector((1.0, 1.0, 0.5)), 220, hp, (0.6, 0.85, 1.0))
    light("fill", hp + Vector((1.3, -1.0, -0.2)), 30, hp)
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = 2.8
    shots = []
    for ex, recipe in EXPR.items():
        n = set_expr(rig, recipe)
        cam.data.lens = 85
        cam.location = hp + Vector((0, -0.85, 0.03))
        cam.rotation_euler = (math.radians(90), 0, 0)
        cam.data.dof.focus_distance = 0.85
        sc.render.filepath = f"{OUT}/{name}_{ex}.png"
        bpy.ops.render.render(write_still=True)
        shots.append(sc.render.filepath)
        print("EXPR", name, ex, "units", n, flush=True)
    set_expr(rig, EXPR["creepy_grin"])
    cam.data.lens = 35
    cam.location = hp + Vector((0, -3.0, -0.65))
    cam.rotation_euler = (math.radians(90), 0, 0)
    cam.data.dof.focus_distance = 3.0
    sc.render.filepath = f"{OUT}/{name}_body.png"
    bpy.ops.render.render(write_still=True)
    pose = find("Poses/**/KP - Base Pose 05 Standing.duf")  # body-motion check: a Kin Pose on the fitted rig
    if pose:
        for o in bpy.context.view_layer.objects:
            o.select_set(o is rig)
        bpy.context.view_layer.objects.active = rig
        try:
            print("POSE", name, bpy.ops.daz.import_pose(filepath=pose, files=[{"name": os.path.basename(pose)}],
                                                         directory=os.path.dirname(pose) + "/"), flush=True)
            bpy.context.view_layer.update()
            sc.render.filepath = f"{OUT}/{name}_pose.png"
            bpy.ops.render.render(write_still=True)
        except Exception as e:
            print("POSEFAIL", name, str(e)[:200], flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=f"{OUT}/{name}.blend", compress=True)
    report[name] = {"objects": objs, "secs": round(time.time() - t0)}
RP = f"{OUT}/report.json"  # one Blender process per character (no importer cache between figures): merge reports
old = json.load(open(RP)) if os.path.exists(RP) else {}
old.update(report)
json.dump(old, open(RP, "w"), indent=1)
print("DAZ_CHARS_DONE", flush=True)
