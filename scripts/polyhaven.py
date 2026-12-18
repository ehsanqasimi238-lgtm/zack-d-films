"""Poly Haven (CC0) helpers for Blender build scripts. Import from inside Blender.

Every asset used is printed as a CREDIT line so it can be copied to CREDITS.md.
"""
import json
import os
import urllib.request

import bpy

API = "https://api.polyhaven.com"
HEADERS = {"User-Agent": "zack-d-films-blender/1.0"}
CACHE = os.environ.get("PH_CACHE", os.path.join(os.environ.get("RUNNER_TEMP", "/tmp"), "polyhaven"))


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def _download(url: str) -> str:
    os.makedirs(CACHE, exist_ok=True)
    dest = os.path.join(CACHE, os.path.basename(url))
    if not os.path.exists(dest):
        tmp = dest + ".part"
        with open(tmp, "wb") as f:
            f.write(_get(url))
        os.replace(tmp, dest)
    return dest


def find(asset_type: str, category: str | None = None, contains: str | None = None) -> str:
    """Return an asset id from the live Poly Haven catalogue."""
    q = f"{API}/assets?t={asset_type}" + (f"&c={category}" if category else "")
    ids = sorted(json.loads(_get(q)))
    if contains:
        hits = [i for i in ids if contains in i]
        if hits:
            return hits[0]
    return ids[0]


def _credit(asset_id: str) -> None:
    print(f"CREDIT polyhaven {asset_id} https://polyhaven.com/a/{asset_id} CC0")


def texture_material(asset_id: str, res: str = "1k", scale: float = 1.0) -> "bpy.types.Material":
    files = json.loads(_get(f"{API}/files/{asset_id}"))

    def pick(key):
        fmt = files.get(key, {}).get(res, {})
        entry = fmt.get("jpg") or fmt.get("png")
        return _download(entry["url"]) if entry else None

    mat = bpy.data.materials.new(asset_id)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (scale, scale, scale)
    nt.links.new(coord.outputs["UV"], mapping.inputs["Vector"])

    def image_node(path, noncolor):
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(path)
        if noncolor:
            tex.image.colorspace_settings.name = "Non-Color"
        nt.links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
        return tex

    diff, rough, nor = pick("Diffuse"), pick("Rough"), pick("nor_gl")
    if diff:
        nt.links.new(image_node(diff, False).outputs["Color"], bsdf.inputs["Base Color"])
    if rough:
        nt.links.new(image_node(rough, True).outputs["Color"], bsdf.inputs["Roughness"])
    if nor:
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(image_node(nor, True).outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    _credit(asset_id)
    return mat


def hdri_world(scene, asset_id: str, res: str = "1k", strength: float = 0.3):
    files = json.loads(_get(f"{API}/files/{asset_id}"))
    path = _download(files["hdri"][res]["hdr"]["url"])
    world = bpy.data.worlds.new(asset_id)
    world.use_nodes = True
    nt = world.node_tree
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(path)
    nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength
    scene.world = world
    _credit(asset_id)
    return world
