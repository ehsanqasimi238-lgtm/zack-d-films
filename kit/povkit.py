"""POV deduction-short KIT (CLAUDE.md Section 8 KIT + Section 14 rules). Import from build.py inside Blender.

Helpers: primitives with bevels, PBR/emission/neon materials, Poly Haven CC0 models as collection
instances, MPFB characters appended from the kit release (.blend), direction-based posing, per-shot
cameras (CAM_RIG_<shot> empty + camera with F-curve noise, markers switch cameras, whip pans,
crash zooms, DOF focus empties), captions + stopper text (Section 3.8/3.9) and the compositor.
"""
import json
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

import polyhaven as ph

rad = math.radians
R = random.Random(7)
G = {"fps": 30, "shots": {}}
_MC = {}
_PHM = {}
CHAR_URL = "https://github.com/tahseen-javed/zack-d-films-blender/releases/download/{tag}/characters.blend"
FONT_URL = "https://github.com/JulietaUla/Montserrat/raw/master/fonts/ttf/Montserrat-ExtraBold.ttf"


def F(t):
    return int(round(t * G["fps"])) + 1


def upd():
    bpy.context.view_layer.update()


# ---------------------------------------------------------------- primitives
def link(o, scene=None):
    (scene or bpy.context.scene).collection.objects.link(o)
    return o


def empty(name, loc=(0, 0, 0), parent=None, rot=(0, 0, 0), size=0.1):
    e = link(bpy.data.objects.new(name, None))
    e.parent, e.location, e.rotation_euler, e.empty_display_size = parent, loc, rot, size
    return e


def prim(kind, dims, loc=(0, 0, 0), rot=(0, 0, 0), m=None, parent=None, sub=0, bevel=0.0, smooth=True, name=None, verts=32):
    if kind == "S":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=verts, ring_count=verts // 2, radius=1)
    elif kind == "C":
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=1, depth=2)
    elif kind == "T":
        bpy.ops.mesh.primitive_torus_add(major_radius=dims[0], minor_radius=dims[1], major_segments=64, minor_segments=12)
    else:
        bpy.ops.mesh.primitive_cube_add(size=2)
    o = bpy.context.object
    if kind != "T":
        o.scale = dims
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if name:
        o.name = name
    o.parent, o.location, o.rotation_euler = parent, loc, rot
    if m:
        o.data.materials.append(m)
    if bevel:
        b = o.modifiers.new("bev", "BEVEL")
        b.width, b.segments, b.limit_method = bevel, 3, "ANGLE"
    if sub:
        s = o.modifiers.new("sub", "SUBSURF")
        s.levels = s.render_levels = sub
    for p in o.data.polygons:
        p.use_smooth = smooth
    if bevel and smooth and kind == "B":
        for p in o.data.polygons:
            p.use_smooth = False
    return o


def box(x0, x1, y0, y1, z0, z1, m, parent=None, bevel=0.006, name=None):
    return prim("B", ((x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2),
                m=m, parent=parent, bevel=bevel, smooth=False, name=name)


def poly(name, pts, depth, m, loc=(0, 0, 0), rot=(0, 0, 0), parent=None, bevel=0.0):
    """Extruded 2D outline (x, y) along +Z."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    f = bm.faces.new([bm.verts.new((x, y, 0)) for x, y in pts])
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    for v in ext["geom"]:
        if isinstance(v, bmesh.types.BMVert):
            v.co.z += depth
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    o = link(bpy.data.objects.new(name, me))
    o.parent, o.location, o.rotation_euler = parent, loc, rot
    me.materials.append(m)
    if bevel:
        b = o.modifiers.new("bev", "BEVEL")
        b.width, b.segments = bevel, 2
    return o


def star_pts(n, r1, r2):
    return [(math.sin(i * math.pi / n) * (r1 if i % 2 == 0 else r2), math.cos(i * math.pi / n) * (r1 if i % 2 == 0 else r2))
            for i in range(2 * n)]


def check_pts(s=1.0):
    return [(x * s, y * s) for x, y in ((-0.5, 0.05), (-0.3, 0.25), (-0.12, 0.05), (0.35, 0.55), (0.55, 0.35), (-0.12, -0.35))]


def x_pts(s=1.0, w=0.16):
    pts = []
    for a in range(4):  # CCW: arm outer corners, then the inner corner before the next arm
        c, sn = math.cos(rad(45 + 90 * a)), math.sin(rad(45 + 90 * a))
        for px, py in ((0.5, -w / 2), (0.5, w / 2), (w / 2, w / 2)):
            pts.append(((px * c - py * sn) * s, (px * sn + py * c) * s))
    return pts


# ---------------------------------------------------------------- materials
def mat(name, col, rough=0.5, metal=0.0, coat=0.0, trans=0.0):
    if name in _MC:
        return _MC[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if coat:
        b.inputs["Coat Weight"].default_value = coat
    if trans:
        b.inputs["Transmission Weight"].default_value = trans
    _MC[name] = m
    return m


def _nodes(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    return m, nt, nt.nodes.new("ShaderNodeOutputMaterial")


def emis(name, col, s):
    m, nt, out = _nodes(name)
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*col, 1)
    e.inputs["Strength"].default_value = s
    nt.links.new(e.outputs[0], out.inputs["Surface"])
    return m


def fx(name, col, s, kind="hull", blend=0.45, alpha=None):
    """hull: inverted-hull neon outline; ghost: fresnel see-through; flat: emission*alpha.
    Every fx material has a 'vis' multiplier (0 = invisible) for keyframing."""
    m, nt, out = _nodes(name)
    mix = nt.nodes.new("ShaderNodeMixShader")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*col, 1)
    em.inputs["Strength"].default_value = s
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = 1.0
    if kind == "hull":
        nt.links.new(nt.nodes.new("ShaderNodeNewGeometry").outputs["Backfacing"], mul.inputs[0])
    elif kind == "ghost":
        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = blend
        nt.links.new(lw.outputs["Facing"], mul.inputs[0])
    else:
        mul.inputs[0].default_value = alpha if alpha is not None else 1.0
    nt.links.new(mul.outputs[0], mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    m["vis"] = mul.name
    return m


def phmat(aid, scale=1.0, tint=None, rough_mul=None):
    m = ph.texture_material(aid, "1k", scale)
    nt = m.node_tree
    tc = next(n for n in nt.nodes if n.type == "TEX_COORD")
    mp = next(n for n in nt.nodes if n.type == "MAPPING")
    for lk in list(nt.links):
        if lk.from_node == tc:
            nt.links.remove(lk)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    for n in nt.nodes:
        if n.type == "TEX_IMAGE":
            n.projection, n.projection_blend = "BOX", 0.3
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    if tint and b.inputs["Base Color"].links:
        src = b.inputs["Base Color"].links[0].from_socket
        vm = nt.nodes.new("ShaderNodeVectorMath")
        vm.operation = "MULTIPLY"
        vm.inputs[1].default_value = tuple(tint)[:3]
        nt.links.new(src, vm.inputs[0])
        nt.links.new(vm.outputs[0], b.inputs["Base Color"])
    return m


def kin(sock, keys):
    for f, v in keys:
        sock.default_value = v
        sock.keyframe_insert("default_value", frame=max(1, f))


def vis(m, keys):
    kin(m.node_tree.nodes[m["vis"]].inputs[1], keys)


def glow(m, keys):
    kin(next(n for n in m.node_tree.nodes if n.type == "EMISSION").inputs["Strength"], keys)


def hull(o, m, th=0.012):
    h = link(o.copy())
    h.parent = o
    h.location, h.rotation_euler, h.scale = (0, 0, 0), (0, 0, 0), (1, 1, 1)
    h.matrix_parent_inverse.identity()
    for s in h.material_slots:
        s.link, s.material = "OBJECT", m
    d = h.modifiers.new("hull", "DISPLACE")
    d.strength, d.mid_level = th, 0.0
    for a in ("visible_shadow", "visible_diffuse", "visible_glossy", "visible_transmission"):
        setattr(h, a, False)
    return h


def hull_char(meshes, m, th=0.012, skip=("eyebrow", "eyelash", "high-poly", "low-poly", "teeth", "tongue", "short", "hair")):
    """Outline a MPFB character: hull copies keep the armature deform (modifiers are copied)."""
    out = []
    for o in meshes:
        if any(k in o.name.lower() for k in skip):
            continue
        h = o.copy()
        for c in o.users_collection:
            c.objects.link(h)
        for s in h.material_slots:
            s.link, s.material = "OBJECT", m
        d = h.modifiers.new("hull", "DISPLACE")
        d.strength, d.mid_level = th, 0.0
        for a in ("visible_shadow", "visible_diffuse", "visible_glossy", "visible_transmission"):
            setattr(h, a, False)
        out.append(h)
    return out


# ---------------------------------------------------------------- animation helpers
def fcurves(idb):
    ad = idb.animation_data
    if not ad or not ad.action:
        return []
    try:
        from bpy_extras import anim_utils
        cb = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
        return list(cb.fcurves) if cb else []
    except Exception:
        return list(getattr(ad.action, "fcurves", []))


def interp_at(idb, frame, mode, path=None):
    for fc in fcurves(idb):
        if path and not fc.data_path.endswith(path):
            continue
        for k in fc.keyframe_points:
            if abs(k.co.x - frame) < 0.01:
                k.interpolation = mode


def kscale(o, keys):
    for f, s in sorted(keys):
        o.scale = (s, s, s) if not isinstance(s, tuple) else s
        o.keyframe_insert("scale", frame=max(1, f))


def pop(o, t0, t1=None, s=1.0):
    """Scale-pop an object in at t0 (and out at t1)."""
    f0 = F(t0)
    keys = [(1, 0.0), (f0 - 1, 0.0), (f0, 0.3 * s), (f0 + 3, 1.15 * s), (f0 + 6, s)]
    if t1:
        keys += [(F(t1) - 1, s), (F(t1), 0.0)]
    kscale(o, keys)


def show(o, spans):
    """Render-visibility of an object and all its children for time spans [(t0, t1)]; hidden elsewhere."""
    objs = [o] + list(o.children_recursive)
    for ob in objs:
        ob.hide_render = True
        ob.keyframe_insert("hide_render", frame=1)
        for t0, t1 in spans:
            ob.hide_render = False
            ob.keyframe_insert("hide_render", frame=max(1, F(t0) - 0.5) if t0 > 0 else 1)
            ob.hide_render = True
            ob.keyframe_insert("hide_render", frame=F(t1) - 0.5)
        for fc in fcurves(ob):
            if fc.data_path == "hide_render":
                for k in fc.keyframe_points:
                    k.interpolation = "CONSTANT"


def hide_during(o, spans):
    objs = [o] + list(o.children_recursive)
    for ob in objs:
        ob.hide_render = False
        ob.keyframe_insert("hide_render", frame=1)
        for t0, t1 in spans:
            ob.hide_render = True
            ob.keyframe_insert("hide_render", frame=max(1, F(t0) - 0.5))
            ob.hide_render = False
            ob.keyframe_insert("hide_render", frame=F(t1) - 0.5)
        for fc in fcurves(ob):
            if fc.data_path == "hide_render":
                for k in fc.keyframe_points:
                    k.interpolation = "CONSTANT"


def place_track(o, segs):
    """segs: [(t_start, loc, rot_z_deg)] - object jumps at cut times (between frames, outside the shutter)."""
    for t, loc, rz in segs:
        f = 1 if t <= 0 else F(t) - 0.5
        o.location = loc
        o.rotation_euler = (0, 0, rad(rz))
        o.keyframe_insert("location", frame=f)
        o.keyframe_insert("rotation_euler", frame=f)
    for fc in fcurves(o):
        if fc.data_path in ("location", "rotation_euler"):
            for k in fc.keyframe_points:
                k.interpolation = "CONSTANT"


# ---------------------------------------------------------------- lights
def light(kind, loc, energy, col, size=0.1, rot=(0, 0, 0), name="L", target=None, spot=None):
    ld = bpy.data.lights.new(name, kind)
    ld.energy, ld.color = energy, col
    if kind == "AREA":
        ld.shape = "RECTANGLE"
        ld.size, ld.size_y = (size, size) if not isinstance(size, tuple) else size
    elif kind in ("POINT", "SPOT"):
        ld.shadow_soft_size = size
    if kind == "SPOT" and spot:
        ld.spot_size, ld.spot_blend = rad(spot), 0.4
    o = link(bpy.data.objects.new(name, ld))
    o.location, o.rotation_euler = loc, rot
    o.visible_camera = False
    if target is not None:
        d = Vector(target) - Vector(loc)
        o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return o


def three_point(name, subj, front_dir, key=120, rim_col=(1, 0.2, 0.1), key_col=(1, 0.86, 0.72), h=1.6):
    """Key (45 deg front-left), coloured rim (behind, 2.5x key), fill (25%). front_dir: unit xy the subject faces."""
    s, f = Vector(subj), Vector((front_dir[0], front_dir[1], 0)).normalized()
    side = Vector((-f.y, f.x, 0))
    tgt = s + Vector((0, 0, h * 0.55))
    light("AREA", s + (f + side) * 1.6 + Vector((0, 0, h + 0.5)), key, key_col, 0.8, name=name + "_key", target=tgt)
    light("SPOT", s - f * 1.4 - side * 0.5 + Vector((0, 0, h + 0.4)), key * 2.5, rim_col, 0.08, name=name + "_rim",
          target=tgt + Vector((0, 0, h * 0.25)), spot=32)
    light("AREA", s + (f - side) * 1.8 + Vector((0, 0, h * 0.7)), key * 0.25, (0.6, 0.72, 1.0), 1.2, name=name + "_fill", target=tgt)


# ---------------------------------------------------------------- Poly Haven models (CC0) as instances
def dl(url, dest):
    if not os.path.exists(dest):
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        tmp = dest + ".part"
        with open(tmp, "wb") as fh:
            fh.write(ph._get(url))
        os.replace(tmp, dest)
    return dest


def ph_col(aid, res="1k"):
    if aid in _PHM:
        return _PHM[aid]
    files = json.loads(ph._get(f"{ph.API}/files/{aid}"))
    e = files["blend"][res]["blend"]
    d = os.path.join(ph.CACHE, "models", aid)
    path = dl(e["url"], os.path.join(d, os.path.basename(e["url"].split("?")[0])))
    for rel, inc in e.get("include", {}).items():
        dl(inc["url"], os.path.join(d, rel))
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = list(src.objects)
    col = bpy.data.collections.new("PH_" + aid)
    for o in dst.objects:
        if o is not None and o.type not in ("LIGHT", "CAMERA"):
            col.objects.link(o)
    pts = [o.matrix_world @ Vector(c) for o in col.objects if o.type == "MESH" for c in o.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    col["mn"], col["mx"] = list(mn), list(mx)
    ph._credit(aid)
    _PHM[aid] = col
    return col


def put(aid, loc, rotz=0.0, scale=1.0, height=None, width=None, anchor="bottom", name=None, parent=None):
    """Instance a Poly Haven model. anchor bottom: base centre at loc; back: back face (max y) centre at loc."""
    try:
        col = ph_col(aid)
    except Exception as ex:
        print("WARN model", aid, ex)
        return None
    mn, mx = Vector(col["mn"]), Vector(col["mx"])
    c = (mn + mx) / 2
    off = {"bottom": (c.x, c.y, mn.z), "back": (c.x, mx.y, c.z), "top": (c.x, c.y, mx.z)}[anchor]
    s = scale
    if height:
        s = height / max(1e-4, mx.z - mn.z)
    if width:
        s = width / max(1e-4, mx.x - mn.x)
    P = empty(name or "P_" + aid, loc, parent, (0, 0, rad(rotz)))
    P.scale = (s, s, s)
    inst = link(bpy.data.objects.new("I_" + aid, None))
    inst.instance_type, inst.instance_collection = "COLLECTION", col
    inst.parent, inst.location = P, (-off[0], -off[1], -off[2])
    G.setdefault("props", []).append(aid)
    return P


# ---------------------------------------------------------------- MPFB characters
def char(cid, tag):
    path = dl(CHAR_URL.format(tag=tag), os.path.join(ph.CACHE, tag, "characters.blend"))
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.collections = [n for n in src.collections if n == "CH_" + cid]
    col = dst.collections[0]
    bpy.context.scene.collection.children.link(col)
    arm = next(o for o in col.objects if o.type == "ARMATURE")
    meshes = [o for o in col.objects if o.type == "MESH"]
    arm.location = (0, 0, 0)
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
    print("CHAR_OK", cid, arm.name, len(meshes))
    return {"arm": arm, "meshes": meshes, "col": col, "id": cid}


def mesh_of(ch, key):
    return next((o for o in ch["meshes"] if key in o.name.lower()), None)


def pose_reset(arm):
    for pb in arm.pose.bones:
        pb.rotation_quaternion, pb.location, pb.scale = (1, 0, 0, 0), (0, 0, 0), (1, 1, 1)
    upd()


def aim(arm, bn, d, roll=0.0):
    """Point bone `bn` (Y axis) along direction d (armature space: front -Y, up +Z, char right -X)."""
    pb = arm.pose.bones.get(bn)
    if pb is None:
        print("WARN no bone", bn)
        return
    upd()
    M = pb.matrix.copy()
    h = M.translation.copy()
    dv = Vector(d).normalized()
    Rm = M.col[1].xyz.normalized().rotation_difference(dv).to_matrix().to_4x4()
    if roll:
        Rm = Matrix.Rotation(rad(roll), 4, dv) @ Rm
    pb.matrix = Matrix.Translation(h) @ Rm @ Matrix.Translation(-h) @ M
    upd()


def turn(arm, bn, axis, deg):
    """Rotate bone about an armature-space axis through its head."""
    pb = arm.pose.bones.get(bn)
    if pb is None:
        return
    upd()
    M = pb.matrix.copy()
    h = M.translation.copy()
    pb.matrix = Matrix.Translation(h) @ Matrix.Rotation(rad(deg), 4, Vector(axis)) @ Matrix.Translation(-h) @ M
    upd()


def curl(arm, bones, deg, axis=(1, 0, 0)):
    for bn in bones:
        pb = arm.pose.bones.get(bn)
        if pb:
            pb.rotation_quaternion = pb.rotation_quaternion @ Quaternion(axis, rad(deg))
    upd()


def pose_key(arm, frame, constant=False):
    for pb in arm.pose.bones:
        pb.keyframe_insert("rotation_quaternion", frame=frame)
    if constant:
        interp_at(arm, frame, "CONSTANT")


def pose_track(arm, segs):
    """segs: [(t0, t1, poseA, poseB|None)] poses are functions(arm). Holds between shots, jumps at cuts."""
    for t0, t1, a, b in segs:
        fa, fb = (1 if t0 <= 0 else F(t0) - 0.45), F(t1) - 0.55
        pose_reset(arm)
        a(arm)
        pose_key(arm, fa)
        pose_reset(arm)
        (b or a)(arm)
        pose_key(arm, fb, constant=True)


def bone_world(arm, bn, tail=False):
    upd()
    pb = arm.pose.bones[bn]
    return arm.matrix_world @ (pb.tail if tail else pb.head)


def bone_parent(o, arm, bn):
    """Parent o to a bone, keeping its current world transform."""
    upd()
    mw = o.matrix_world.copy()
    o.parent, o.parent_type, o.parent_bone = arm, "BONE", bn
    upd()
    o.matrix_world = mw


# ---------------------------------------------------------------- cameras (Section 14 step 2)
def look(p, a, prev=None):
    q = (Vector(a) - Vector(p)).to_track_quat("-Z", "Y")
    return q.to_euler("XYZ", prev) if prev else q.to_euler("XYZ")


def cam_shot(name, t0, t1, keys, lens=(24, 24), fstop=4.0, focus=None, whip_in=0, whip_out=0, crash=None,
             ortho=None, noise=1.0, extend=0.25, shake=()):
    """keys: [(u, pos, aim_or_euler)] with u in 0..1 over the shot; aim is a point, or ('E', euler_deg).
    focus: point or [(u, point)] for a rack focus. crash: (lens_a, lens_b, frames) at shot start.
    whip_in / whip_out: signed yaw degrees hidden in motion blur at the cut. ortho: (scale_a, scale_b)."""
    sc = bpy.context.scene
    if not G.get("handheld", False):  # user rule (2026-12-18): no camera shake / handheld jitter, smooth moves only
        noise, shake = 0.0, ()
        whip_in = whip_out = 0      # 3-frame whips read as a jolt at 60 fps without motion blur
        crash = None                # no sudden lens snaps either; slow push-ins only
    rig = empty(f"CAM_RIG_{name}")
    cd = bpy.data.cameras.new(f"CAM_{name}")
    cd.sensor_width, cd.sensor_fit, cd.clip_start, cd.clip_end = 36, "AUTO", 0.01, 300
    cam = link(bpy.data.objects.new(f"CAM_{name}", cd))
    cam.parent = rig
    if shake:  # impact shake on an extra empty so the move curves stay clean
        sh = empty(f"SHAKE_{name}", parent=rig)
        cam.parent = sh
        for ts in shake:
            fs = F(ts)
            sh.location = (0, 0, 0)
            sh.keyframe_insert("location", frame=fs - 1)
            for i in range(0, 10, 2):
                k = (1 - i / 10) * 0.03
                sh.location = (R.uniform(-k, k), R.uniform(-k, k), R.uniform(-k, k) * 0.5) if i < 8 else (0, 0, 0)
                sh.keyframe_insert("location", frame=fs + i)
    f0, f1 = F(t0), F(t1) - 1
    n = max(1, f1 - f0)

    def at(u, p, a, prev):
        if isinstance(a, tuple) and len(a) == 2 and a[0] == "E":
            from mathutils import Euler
            e = Euler([rad(x) for x in a[1]], "XYZ")
            if prev:
                e.make_compatible(prev)
            return Vector(p), e
        return Vector(p), look(p, a, prev)

    pts, prev = [], None
    for u, p, a in keys:
        pv, e = at(u, p, a, prev)
        prev = e
        pts.append([u, pv, e])
    # extend the move beyond the cut so every shot starts and ends already in motion (eased curves)
    if extend and len(pts) >= 2:
        (u0, p0, e0), (u1, p1, e1) = pts[0], pts[1]
        (ua, pa, ea), (ub, pb, eb) = pts[-2], pts[-1]
        k0, k1 = extend / max(1e-3, u1 - u0), extend / max(1e-3, ub - ua)
        from mathutils import Euler
        if not whip_in:
            pts.insert(0, [u0 - extend, p0 + (p0 - p1) * k0, Euler([e0[i] + (e0[i] - e1[i]) * k0 for i in range(3)])])
        if not whip_out:
            pts.append([ub + extend, pb + (pb - pa) * k1, Euler([eb[i] + (eb[i] - ea[i]) * k1 for i in range(3)])])
    for u, pv, e in pts:
        fr = f0 + u * n
        if whip_in and abs(u - keys[0][0]) < 1e-6:
            fr = f0 + 3
        if whip_out and abs(u - keys[-1][0]) < 1e-6:
            fr = f1 - 3
        rig.location, rig.rotation_euler = pv, e
        rig.keyframe_insert("location", frame=fr)
        rig.keyframe_insert("rotation_euler", frame=fr)
    if whip_in:
        u0, pv, e = pts[0]
        rig.location, rig.rotation_euler = pv, (e[0], e[1], e[2] + rad(whip_in))
        rig.keyframe_insert("location", frame=f0 - 1)
        rig.keyframe_insert("rotation_euler", frame=f0 - 1)
    if whip_out:
        u1, pv, e = pts[-1]
        rig.location, rig.rotation_euler = pv, (e[0], e[1], e[2] + rad(whip_out))
        rig.keyframe_insert("location", frame=f1 + 1)
        rig.keyframe_insert("rotation_euler", frame=f1 + 1)
    # lens / ortho
    if ortho:
        cd.type = "ORTHO"
        for fr, v in ((f0 - 1, ortho[0]), (f1 + 1, ortho[1])):
            cd.ortho_scale = v
            cd.keyframe_insert("ortho_scale", frame=fr)
    else:
        lk = [(f0 - 1, lens[0]), (f1 + 1, lens[1])]
        if isinstance(lens, list):
            lk = [(f0 + u * n, v) for u, v in lens]
        elif crash:
            lk = [(f0 - 1, crash[0]), (f0 + crash[2], crash[1]), (f1 + 1, lens[1])]
        for fr, v in lk:
            cd.lens = v
            cd.keyframe_insert("lens", frame=fr)
    # depth of field on a focus empty (rack focus = moving empty)
    fe = empty(f"FOCUS_{name}", size=0.03)
    if focus is not None and not ortho:
        fk = focus if isinstance(focus, list) else [(0.0, focus)]
        for u, p in fk:
            fe.location = p
            fe.keyframe_insert("location", frame=f0 + u * n)
        cd.dof.use_dof, cd.dof.focus_object, cd.dof.aperture_fstop = True, fe, fstop
    # handheld life: F-curve noise on the camera (child of the rig)
    cam.keyframe_insert("rotation_euler", frame=f0)
    cam.keyframe_insert("location", frame=f0)
    for fc in (fcurves(cam) if noise > 0 else []):
        mod = fc.modifiers.new("NOISE")
        mod.scale, mod.phase = R.uniform(8, 15), R.uniform(0, 100)
        if fc.data_path == "rotation_euler":
            mod.strength = 0.0 if (ortho and fc.array_index < 2) else rad(1.6) * noise
        else:
            mod.strength = 0.02 * noise
    m = sc.timeline_markers.new(f"M_{name}", frame=f0)
    m.camera = cam
    if f0 == 1:
        sc.camera = cam
    G["shots"][name] = {"t0": t0, "t1": t1, "cam": cam, "rig": rig}
    return cam


def anchor_to_cams(o, names):
    """Make o follow whichever of the given shot cameras is live (Copy Transforms, influence switched at cuts)."""
    cons = []
    for nm in names:
        c = o.constraints.new("COPY_TRANSFORMS")
        c.target = G["shots"][nm]["cam"]
        cons.append((nm, c))
    for nm, c in cons:
        s = G["shots"][nm]
        for fr, v in ((1, 0.0), (F(s["t0"]) - 0.5, 1.0), (F(s["t1"]) - 0.5, 0.0)):
            c.influence = v
            c.keyframe_insert("influence", frame=max(1, fr))
    for fc in fcurves(o):
        for k in fc.keyframe_points:
            k.interpolation = "CONSTANT"


# ---------------------------------------------------------------- text, captions, stopper (Section 3.8 / 3.9)
def font():
    try:
        return bpy.data.fonts.load(ph._download(FONT_URL))
    except Exception as e:
        print("WARN font download failed:", e)
        p = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        return bpy.data.fonts.load(p) if os.path.exists(p) else bpy.data.fonts.load("<builtin>")


def text3d(body, size, m, loc=(0, 0, 0), rot=(0, 0, 0), parent=None, align="CENTER", extrude=0.0, scene=None):
    cu = bpy.data.curves.new("txt", "FONT")
    cu.body, cu.font, cu.size, cu.align_x, cu.align_y, cu.extrude = body, G["font"], size, align, "CENTER", extrude
    cu.materials.append(m)
    o = bpy.data.objects.new("txt", cu)
    (scene or bpy.context.scene).collection.objects.link(o)
    o.location, o.rotation_euler, o.parent = loc, rot, parent
    return o


def captions(main, W, D, clue, danger, emph, stopper, stop_t1, norm):
    """Caption scene CAP (ortho, 1 unit = 1000 px): captions 1-3 words, 105 px em, centred at 78% height,
    white + 8 px black stroke + soft shadow; stopper 3-6 words, yellow, 11 px stroke, 60% black rounded backing,
    inside the top 12-22% band."""
    cap = bpy.data.scenes.new("CAP")
    try:
        cap.render.engine = "CYCLES"
    except TypeError as e:
        print("WARN", e)
    cap.cycles.samples, cap.cycles.use_denoising, cap.cycles.device = 16, False, "CPU"
    cap.render.film_transparent = True
    cap.render.resolution_x, cap.render.resolution_y = 1080, 1920
    cap.frame_start, cap.frame_end, cap.render.fps = main.frame_start, main.frame_end, main.render.fps
    cap.world = bpy.data.worlds.new("capw")
    cd = bpy.data.cameras.new("capcam")
    cd.type, cd.ortho_scale = "ORTHO", 1.92
    cc = bpy.data.objects.new("capcam", cd)
    cap.collection.objects.link(cc)
    cc.location = (0, 0, 5)
    cap.camera = cc
    white, green, red, yellow = (emis("capW", (1, 1, 1), 6.0), emis("capG", (0.2, 1, 0.3), 3.2),
                                 emis("capR", (1, 0.13, 0.08), 3.4), emis("capY", (1, 0.82, 0.12), 4.0))
    black = emis("capK", (0, 0, 0), 0.0)
    shadow = fx("capS", (0, 0, 0), 0.0, "flat", alpha=0.45)
    backing = fx("capB", (0, 0, 0), 0.0, "flat", alpha=0.6)

    def group(name, y, body, sz, mats, fmt, stroke):
        g = bpy.data.objects.new(name, None)
        cap.collection.objects.link(g)
        g.location = (0, y, 0)
        for dx, dy, off, m, z in ((0.007, -0.011, stroke + 0.004, shadow, -0.004), (0, 0, stroke, black, -0.002)):
            t = text3d(body, sz, m, (dx, dy, z), parent=g, scene=cap)
            t.data.offset = off
        t = text3d(body, sz, mats[0], (0, 0, 0), parent=g, scene=cap)
        for m in mats[1:]:
            t.data.materials.append(m)
        if fmt:
            for i, mi in enumerate(fmt):
                t.data.body_format[i].material_index = mi
        return g, t

    chunks, cur = [], []
    for i, w in enumerate(W):
        cur.append(w)
        nxt = W[i + 1] if i + 1 < len(W) else None
        ln = len(" ".join(x["w"] for x in cur))
        if w["w"][-1] in ".?!," or len(cur) >= 3 or (nxt and ln + 1 + len(nxt["w"]) > 13):
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    for k, ch in enumerate(chunks):
        words = [x["w"].upper().rstrip(".,!") for x in ch]
        fmt = []
        for j, w in enumerate(words):
            nw = norm(w)
            fmt += [1 if nw in clue else 2 if nw in danger else 3 if nw in emph else 0] * len(w) + ([0] if j < len(words) - 1 else [])
        t0 = 0.0 if k == 0 else ch[0]["t0"]
        t1 = chunks[k + 1][0]["t0"] if k + 1 < len(chunks) else D
        if t1 - ch[-1]["t1"] > 0.6:
            t1 = ch[-1]["t1"] + 0.25
        g, _ = group(f"cap{k:02d}", (0.5 - 0.78) * 1.92, " ".join(words), 0.105, [white, green, red, yellow], fmt, 0.008)
        f0, f1 = F(t0), F(t1)
        keys = [(1, 0.0)] + ([(f0 - 1, 0.0)] if f0 > 1 else []) + [(f0, 0.88), (f0 + 2, 1.05), (f0 + 4, 1.0), (f1 - 1, 1.0), (f1, 0.0)]
        if k == 0:
            keys = [(1, 1.0), (f1 - 1, 1.0), (f1, 0.0)]
        kscale(g, keys)
    # stopper text + rounded 60% backing
    sy = (0.5 - 0.17) * 1.92
    st, txt = group("stopper", sy, stopper, 0.084, [yellow], None, 0.011)
    upd_scene = bpy.context.view_layer
    txt.data.space_line = 0.95
    bw, bh = 0.9, 0.25 if "\n" in stopper else 0.14
    me = bpy.data.meshes.new("backing")
    bm = bmesh.new()
    bm.faces.new([bm.verts.new((x * bw / 2, y * bh / 2, 0)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    bm.to_mesh(me)
    bm.free()
    bk = bpy.data.objects.new("backing", me)
    cap.collection.objects.link(bk)
    me.materials.append(backing)
    bv = bk.modifiers.new("round", "BEVEL")
    bv.affect, bv.width, bv.segments = "VERTICES", 0.035, 6
    bk.parent, bk.location = st, (0, 0, -0.01)
    kscale(st, [(1, 1.1), (4, 1.0), (F(stop_t1) - 1, 1.0), (F(stop_t1), 0.0)])
    return cap


def captions_ref(main, W, D, hook, hook_yellow=(), hook_t1=3.0):
    """REFERENCE_12 captions (CLAUDE.md 15.4) + 3-second hook text (15.14) in caption scene CAP (1 unit = 1000 px).
    Captions: DejaVu Sans Bold ~64 px, white, 3 px black outline, hard 4-5 px shadow down-right, sentence case as
    spoken, no punctuation, 1-3 words (<= 20 chars), instant switch on word timing, centred at 78% height.
    Hook: ALL CAPS ~100 px, white + yellow keywords, thick outline + hard shadow, upper third, 0 -> hook_t1 s."""
    p = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    fnt = bpy.data.fonts.load(p) if os.path.exists(p) else G["font"]
    cap = bpy.data.scenes.new("CAP")
    try:
        cap.render.engine = "CYCLES"
    except TypeError as e:
        print("WARN", e)
    cap.cycles.samples, cap.cycles.use_denoising, cap.cycles.device = 16, False, "CPU"
    cap.render.film_transparent = True
    cap.render.resolution_x, cap.render.resolution_y = 1080, 1920
    cap.frame_start, cap.frame_end, cap.render.fps = main.frame_start, main.frame_end, main.render.fps
    cap.world = bpy.data.worlds.new("capw")
    cd = bpy.data.cameras.new("capcam")
    cd.type, cd.ortho_scale = "ORTHO", 1.92
    cc = bpy.data.objects.new("capcam", cd)
    cap.collection.objects.link(cc)
    cc.location = (0, 0, 5)
    cap.camera = cc
    white, yellow = emis("capW2", (1, 1, 1), 6.0), emis("capY2", (1, 0.84, 0.1), 5.0)
    black = emis("capK2", (0, 0, 0), 0.0)
    shadow = fx("capS2", (0, 0, 0), 0.0, "flat", alpha=0.85)

    def txt(body, size, m, loc, parent):
        cu = bpy.data.curves.new("t", "FONT")
        cu.body, cu.font, cu.size, cu.align_x, cu.align_y = body, fnt, size, "CENTER", "CENTER"
        cu.materials.append(m)
        o = bpy.data.objects.new("t", cu)
        cap.collection.objects.link(o)
        o.location, o.parent = loc, parent
        return o

    def group(name, y, body, size, stroke, shadow_off, mats=None, fmt=None):
        g = bpy.data.objects.new(name, None)
        cap.collection.objects.link(g)
        g.location = (0, y, 0)
        sh = txt(body, size, shadow, (shadow_off, -shadow_off, -0.004), g)
        sh.data.offset = stroke
        ol = txt(body, size, black, (0, 0, -0.002), g)
        ol.data.offset = stroke
        t = txt(body, size, (mats or [white])[0], (0, 0, 0), g)
        for m in (mats or [])[1:]:
            t.data.materials.append(m)
        if fmt:
            for i, mi in enumerate(fmt):
                t.data.body_format[i].material_index = mi
        return g

    chunks, cur = [], []
    for i, w in enumerate(W):
        cur.append(w)
        nxt = W[i + 1] if i + 1 < len(W) else None
        ln = len(" ".join(x["w"] for x in cur))
        if w["w"][-1] in ".?!,:;" or len(cur) >= 3 or (nxt and ln + 1 + len(nxt["w"]) > 20):
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    for k, ch in enumerate(chunks):
        body = " ".join(x["w"].strip(".,!?;:\"") for x in ch)
        t0 = 0.0 if k == 0 else ch[0]["t0"]
        t1 = chunks[k + 1][0]["t0"] if k + 1 < len(chunks) else D
        if t1 - ch[-1]["t1"] > 0.6:
            t1 = ch[-1]["t1"] + 0.3
        g = group(f"cap{k:02d}", (0.5 - 0.78) * 1.92, body, 0.074, 0.003, 0.0045)
        f0, f1 = F(t0), F(t1)
        keys = ([(1, 0.0), (f0 - 1, 0.0)] if f0 > 1 else []) + [(f0, 1.0), (f1 - 1, 1.0), (f1, 0.0)]
        kscale(g, keys)
        for fc in fcurves(g):
            for kp in fc.keyframe_points:
                kp.interpolation = "CONSTANT"
    if hook:
        lines = hook.split("\n")
        body = "\n".join(lines)
        fmt = []
        for li, line in enumerate(lines):
            words = line.split(" ")
            for j, w in enumerate(words):
                fmt += [1 if w.strip(".,!?") in hook_yellow else 0] * len(w) + ([0] if j < len(words) - 1 else [])
            if li < len(lines) - 1:
                fmt += [0]
        hg = group("hook", (0.5 - 0.19) * 1.92, body, 0.1, 0.009, 0.007, [white, yellow], fmt)
        for c in hg.children:
            c.data.space_line = 0.92
        f1 = F(hook_t1)
        kscale(hg, [(1, 1.0), (f1 - 3, 1.0), (f1 - 1, 1.12), (f1, 0.0)])
    return cap


def _setp(node, names, value):
    for nm in names:
        if hasattr(node, nm):
            try:
                setattr(node, nm, value)
                return True
            except Exception:
                pass
        s = node.inputs.get(nm) if hasattr(node.inputs, "get") else None
        if s is not None:
            try:
                s.default_value = value
                return True
            except Exception:
                pass
    return False


def compositor(scene, cap):
    try:
        tree = bpy.data.node_groups.new("COMP", "CompositorNodeTree")
        scene.compositing_node_group = tree
        new_api = True
    except Exception:
        scene.use_nodes = True
        tree = scene.node_tree
        tree.nodes.clear()
        new_api = False
    N, L = tree.nodes, tree.links
    rl = N.new("CompositorNodeRLayers")
    rl.scene = scene
    rc = N.new("CompositorNodeRLayers")
    rc.scene = cap
    gl = N.new("CompositorNodeGlare")
    ok = _setp(gl, ["glare_type"], "BLOOM") or _setp(gl, ["Type"], "Bloom") or _setp(gl, ["Type"], "BLOOM")
    _setp(gl, ["threshold", "Highlights Threshold", "Threshold"], 1.0)
    _setp(gl, ["mix", "Strength"], 0.75 if new_api else 0.0)
    ao = N.new("CompositorNodeAlphaOver")
    cols = [s for s in ao.inputs if s.type == "RGBA"]
    if new_api:
        tree.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        out = N.new("NodeGroupOutput")
    else:
        out = N.new("CompositorNodeComposite")
    L.new(rl.outputs["Image"], gl.inputs["Image"])
    L.new(gl.outputs["Image"], cols[0])
    L.new(rc.outputs["Image"], cols[1])
    L.new(ao.outputs["Image"], out.inputs[0])
    print(f"COMP new_api={new_api} bloom={ok}")


def scene_setup(sc, fps, D, look="AgX - Medium High Contrast"):
    G["fps"] = fps
    sc.render.fps = fps
    sc.frame_start, sc.frame_end = 1, int(round(D * fps))
    sc.render.use_persistent_data = True
    try:
        sc.view_settings.view_transform = "AgX"
    except TypeError:
        pass
    for lk in (look, look.replace("AgX - ", ""), "AgX - Punchy"):
        try:
            sc.view_settings.look = lk
            print("LOOK", lk)
            break
        except TypeError:
            pass
    sc.view_settings.exposure = -0.6
    c = sc.cycles
    c.caustics_reflective = c.caustics_refractive = False
    c.transparent_max_bounces = 32
    c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces = 2, 2, 4
    c.volume_bounces, c.sample_clamp_indirect = 0, 3.0
    try:
        c.volume_step_rate, c.volume_max_steps = 4.0, 96
    except Exception:
        pass
