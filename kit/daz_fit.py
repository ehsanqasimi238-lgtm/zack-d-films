"""Fit a Genesis 9 character shape onto an unmorphed import, including every follower figure.

Why: without Daz Studio, Diffeomorphic cannot bake formula-driven character morphs (Ty is a mix of ~37 dial
morphs, so it came out identical to another figure), and separately imported anatomy (eyes, mouth, lashes, tear,
brows), hair and clothes do not follow the morphed body (floating eyes, body poking through the shirt).

How:
1. The body is imported UNMORPHED; the character's morph chain is evaluated from the .dsf formulas (ctrl = 1).
2. The summed vertex deltas are added to every shape key of the body (FACS keys stay relative).
3. Followers get the body displacement by inverse-distance wrap (eyes per side and mouth rigidly, Umeyama fit).
4. Bone rest positions get the ERC center_point deltas (eyes/teeth/tongue take the rigid fit instead).
5. Followers are re-bound to the main rig and their own armatures are removed (one rig to animate).
"""
import glob
import gzip
import json
import urllib.parse

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree


def load(p):
    b = open(p, "rb").read()
    try:
        b = gzip.decompress(b)
    except OSError:
        pass
    return json.loads(b)


def _prop(url):
    frag = urllib.parse.unquote(url.split("#")[-1])
    nid, _, prop = frag.partition("?")
    return nid, prop


def _spline(x, knots):
    pts = sorted((float(k[0]), float(k[1])) for k in knots if isinstance(k, list) and len(k) >= 2)
    if not pts:
        return 0.0
    if x <= pts[0][0]:
        return pts[0][1]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / ((x1 - x0) or 1.0)
    return pts[-1][1]


class Morphs:
    """All Genesis 9 morph files: vertex deltas per (figure, id) and formulas per (node, property)."""

    def __init__(self, data_g9):
        self.deltas, self.F = {}, {}
        for p in glob.glob(data_g9 + "/**/Morphs/**/*.dsf", recursive=True):
            p = p.replace("\\", "/")
            if "/Tools/" in p:
                continue
            fig = p[len(data_g9) + 1:].split("/")[0]
            try:
                d = load(p)
            except Exception:
                continue
            for m in d.get("modifier_library", []):
                dv = ((m.get("morph") or {}).get("deltas") or {}).get("values")
                if dv:
                    self.deltas[(fig, m.get("id"))] = np.asarray(dv, dtype=np.float64)
                for f in m.get("formulas", []):
                    nid, prop = _prop(f.get("output", ""))
                    if prop == "value" or prop.startswith("center_point"):
                        self.F.setdefault((nid, prop), []).append((f.get("operations", []), f.get("stage", "sum")))

    def evaluator(self, fixed):
        memo = {}

        def val(nid, prop="value"):
            k = (nid, prop)
            if k in memo:
                return memo[k]
            memo[k] = 0.0  # cycle guard
            v, mults = (fixed.get(nid, 0.0) if prop == "value" else 0.0), []
            for ops, stage in self.F.get(k, ()):
                r = run(ops)
                if stage == "mult":
                    mults.append(r)
                else:
                    v += r
            for r in mults:
                v *= r
            memo[k] = v
            return v

        def run(ops):
            st = []
            for op in ops:
                o = op.get("op")
                if o == "push":
                    if "url" in op:
                        n, p = _prop(op["url"])
                        st.append(val(n, p) if p == "value" else 0.0)  # pose inputs (rotations) are 0 at rest
                    else:
                        st.append(op.get("val"))
                elif o in ("add", "sub", "mult", "div") and len(st) >= 2:
                    b, a = st.pop(), st.pop()
                    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
                        return 0.0
                    st.append(a + b if o == "add" else a - b if o == "sub" else a * b if o == "mult" else (a / b if b else 0.0))
                elif o and o.startswith("spline") and st:
                    n = int(st.pop())
                    knots = [st.pop() for _ in range(n)][::-1]
                    x = st.pop() if st else 0.0
                    st.append(_spline(float(x), knots))
                else:
                    return 0.0
            r = st[-1] if st else 0.0
            return float(r) if isinstance(r, (int, float)) else 0.0

        return val


def _co(ob):
    me = ob.data
    a = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


def _add_local(ob, d_local):
    """Add a per-vertex offset (object local) to the mesh and to every shape key (keys stay relative)."""
    me = ob.data
    flat = d_local.reshape(-1)
    a = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", a)
    me.vertices.foreach_set("co", a + flat)
    if me.shape_keys:
        for kb in me.shape_keys.key_blocks:
            b = np.empty(len(kb.data) * 3)
            kb.data.foreach_get("co", b)
            kb.data.foreach_set("co", b + flat)
    me.update()


def _m3(ob):
    return np.array(ob.matrix_world.to_3x3())


def _world(ob, P):
    return P @ _m3(ob).T + np.array(ob.matrix_world.translation)


def _similarity(P, Q):
    mp, mq = P.mean(0), Q.mean(0)
    X, Y = P - mp, Q - mq
    U, S, Vt = np.linalg.svd(Y.T @ X / len(P))
    D = np.diag([1.0, 1.0, np.sign(np.linalg.det(U @ Vt)) or 1.0])
    R = U @ D @ Vt
    var = (X ** 2).sum() / len(P)
    s = float((S * np.diag(D)).sum() / var) if var > 0 else 1.0
    return s, R, mq - s * R @ mp


def _apply_sim(T, P):
    s, R, t = T
    return s * P @ R.T + t


def char_controls(duf_path):
    """Character control morphs set in a character preset (e.g. Ty_figure_ctrl_Character = 1)."""
    out = {}
    for m in load(duf_path).get("scene", {}).get("modifiers", []):
        url = m.get("url", "")
        if "figure_ctrl_Character" in url:
            out[_prop(url)[0]] = float(m.get("channel", {}).get("current_value", 1.0) or 0.0)
    return out


def fit_character(ctrl, rig, body, data_g9, log=print):
    """Shape body + followers + rig to the character. Returns a short report dict."""
    M = Morphs(data_g9)
    val = M.evaluator(ctrl)
    V = np.asarray(load(data_g9 + "/Base/Genesis9.dsf")["geometry_library"][0]["vertices"]["values"], dtype=np.float64)
    B = _co(body)
    if len(V) != len(B):
        log("FITFAIL vertex count", len(V), len(B))
        return {"ok": False}
    X = np.c_[V, np.ones(len(V))]
    sol = np.linalg.lstsq(X, B, rcond=None)[0]
    A = sol[:3]  # Daz cm (Y up) -> body local, linear part
    err = float(np.abs(X @ sol - B).max())
    if err > 1e-3:
        log("FITFAIL map error", err)
        return {"ok": False, "map_err": err}

    def figure_delta(fig, n):
        D, used = np.zeros((n, 3)), []
        for (f, mid), dv in M.deltas.items():
            if f != fig:
                continue
            v = val(mid)
            if abs(v) < 1e-6:
                continue
            idx = dv[:, 0].astype(int)
            ok = idx < n
            np.add.at(D, idx[ok], v * dv[ok, 1:4])
            used.append((mid, round(v, 3)))
        return D @ A, used

    Db, used = figure_delta("Base", len(B))
    log("FIT body morphs", len(used), sorted(used, key=lambda u: -abs(u[1]))[:12], "max delta m", round(float(np.abs(Db).max()), 4))
    Pw = _world(body, B)
    Dw = Db @ _m3(body).T
    _add_local(body, Db)
    kd = KDTree(len(Pw))
    for i, p in enumerate(Pw):
        kd.insert(p, i)
    kd.balance()

    def wrap(P, k=8):
        out = np.zeros_like(P)
        for j, p in enumerate(P):
            hits = kd.find_n(p, k)
            w = np.array([1.0 / (h[2] + 1e-4) ** 2 for h in hits])
            out[j] = (w[:, None] * Dw[[h[1] for h in hits]]).sum(0) / w.sum()
        return out

    rigid = {}
    for ob in [o for o in bpy.data.objects if o.type == "MESH" and o is not body]:
        low = ob.name.lower()
        P = _co(ob)
        if not len(P):
            continue
        Pw_o = _world(ob, P)
        inv = np.linalg.inv(_m3(ob))
        is_eyes = "eyes" in low and "brow" not in low and "lash" not in low
        is_mouth = "mouth" in low
        fig = ("Genesis 9 Eyelashes" if "eyelash" in low else "Genesis 9 Tear" if "tear" in low else None)
        if is_eyes or is_mouth:
            Q = Pw_o + wrap(Pw_o)
            if is_eyes:  # each eyeball rigid (keeps it round, pivot = its bone)
                newP = Pw_o.copy()
                for side in (1.0, -1.0):
                    sel = (Pw_o[:, 0] * side) > 0
                    if sel.sum() > 10:
                        T = _similarity(Pw_o[sel], Q[sel])
                        newP[sel] = _apply_sim(T, Pw_o[sel])
                        rigid["eye+" if side > 0 else "eye-"] = T
            else:
                T = _similarity(Pw_o, Q)
                newP = _apply_sim(T, Pw_o)
                rigid["mouth"] = T
            d = newP - Pw_o
            how = "rigid"
        else:
            d, how = None, "wrap"
            if fig:
                Dl, u = figure_delta(fig, len(P))
                if u and np.abs(Dl).max() > 1e-5:
                    d, how = Dl @ _m3(ob).T, "explicit"
            if d is None:
                d = wrap(Pw_o)
        _add_local(ob, d @ inv.T)
        log("FIT follow", ob.name, how, len(P), "max m", round(float(np.abs(d).max()), 4))

    # bones: ERC center deltas (Daz moves joints with the shape); eyes/teeth/tongue follow their rigid fit
    erc = {}
    for (nid, prop) in list(M.F):
        if prop.startswith("center_point/"):
            v = val(nid, prop)
            if abs(v) > 1e-7:
                erc.setdefault(nid, np.zeros(3))["xyz".index(prop[-1])] += v
    Rr = _m3(rig)
    to_rig = np.linalg.inv(Rr)
    rw = rig.matrix_world
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    moved = 0
    for eb in rig.data.edit_bones:  # connected bones would drag their parent's tail and double the offset
        eb.use_connect = False
    for eb in rig.data.edit_bones:
        n = eb.name.lower()
        hw = np.array(rw @ eb.head)
        T = None
        if n in ("l_eye", "r_eye"):
            T = rigid.get("eye+" if hw[0] > 0 else "eye-")
        elif "teeth" in n or "tongue" in n:
            T = rigid.get("mouth")
        if T is not None:
            for attr in ("head", "tail"):
                pw = np.array(rw @ getattr(eb, attr))
                setattr(eb, attr, rw.inverted() @ Vector(_apply_sim(T, pw[None])[0]))
            moved += 1
        elif eb.name in erc:
            dl = Vector((erc[eb.name] @ A) @ _m3(body).T @ to_rig.T)
            eb.head += dl
            eb.tail += dl
            moved += 1
    bpy.ops.object.mode_set(mode="OBJECT")
    log("FIT bones moved", moved, "erc", len(erc), "rigid", sorted(rigid))
    return {"ok": True, "map_err": err, "morphs": len(used), "bones": moved}


def rebind(main):
    """Point every mesh's Armature modifier at the main rig and drop the follower armatures."""
    names = {b.name for b in main.data.bones}
    for ob in [o for o in bpy.data.objects if o.type == "MESH"]:
        arms = [m for m in ob.modifiers if m.type == "ARMATURE"]
        src = arms[0].object if arms else None
        if src is main:
            continue
        for vg in list(ob.vertex_groups):
            if vg.name in names:
                continue
            b = src.data.bones.get(vg.name) if src and src.type == "ARMATURE" else None
            while b and b.name not in names:
                b = b.parent
            tgt = ob.vertex_groups.get(b.name if b else "head") or ob.vertex_groups.new(name=b.name if b else "head")
            gi = vg.index
            for v in ob.data.vertices:
                for g in v.groups:
                    if g.group == gi:
                        tgt.add([v.index], g.weight, "ADD")
            ob.vertex_groups.remove(vg)
        for m in arms:
            m.object = main
        if not arms:
            m = ob.modifiers.new("Armature", "ARMATURE")
            m.object = main
        mw = ob.matrix_world.copy()
        ob.parent = main
        ob.matrix_world = mw
    for a in [o for o in bpy.data.objects if o.type == "ARMATURE" and o is not main]:
        bpy.data.objects.remove(a, do_unlink=True)


def hair_tint(ob, rgb, cap_dark=0.6):
    """Daz hair textures are grey (tinted in Daz): multiply base color by the hair color; untextured parts get it flat."""
    for slot in ob.material_slots:
        m = slot.material
        if not m or not m.node_tree:
            continue
        nt = m.node_tree
        bs = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not bs:
            continue
        low = m.name.lower()
        c = tuple(min(1.0, x * (cap_dark if "cap" in low else 1.0)) for x in rgb) + (1.0,)
        src = bs.inputs["Base Color"].links[0].from_socket if bs.inputs["Base Color"].links else None
        if src:
            mul = nt.nodes.new("ShaderNodeMix")
            mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
            mul.inputs["Factor"].default_value = 1.0
            nt.links.new(src, mul.inputs[6])
            mul.inputs[7].default_value = tuple(min(1.0, x * 1.8) for x in c[:3]) + (1.0,)
            nt.links.new(mul.outputs[2], bs.inputs["Base Color"])
        else:
            bs.inputs["Base Color"].default_value = c
        bs.inputs["Roughness"].default_value = 0.42
        for k in ("Coat Weight", "Subsurface Weight"):  # the pixie cap material is named "Head" and got skin SSS
            try:
                bs.inputs[k].default_value = 0.0
            except KeyError:
                pass


def strands_to_hair(ob, rig, melanin, radius=0.00022):
    """dForce strand hair arrives as an edge-only mesh: turn it into render curves parented to the head bone."""
    me = ob.data
    if len(me.polygons) or not len(me.edges):
        return None
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    for m in list(ob.modifiers):
        if m.type == "ARMATURE":
            ob.modifiers.remove(m)
    bpy.ops.object.convert(target="CURVE")
    cu = ob.data
    cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = radius, 0, False
    mat = bpy.data.materials.new(ob.name + "_hair")
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    try:
        hb = nt.nodes.new("ShaderNodeBsdfHairPrincipled")
        hb.parametrization = "MELANIN"
        hb.inputs["Melanin"].default_value = melanin
        hb.inputs["Roughness"].default_value = 0.35
    except Exception:
        hb = nt.nodes.new("ShaderNodeBsdfPrincipled")
        hb.inputs["Base Color"].default_value = (0.03, 0.02, 0.015, 1)
    nt.links.new(hb.outputs[0], out.inputs[0])
    cu.materials.clear()
    cu.materials.append(mat)
    mw = ob.matrix_world.copy()
    ob.parent, ob.parent_type, ob.parent_bone = rig, "BONE", "head"
    ob.matrix_world = mw
    return sum(len(s.points) for s in cu.splines), len(cu.splines)


def short_hair_gn(ob, melanin, density=90000.0, length=0.011):
    """Fill a hair cap with short strands (Geometry Nodes) when the strand guides are too sparse."""
    ng = bpy.data.node_groups.new("ShortHair", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    dist = N.new("GeometryNodeDistributePointsOnFaces")
    dist.inputs["Density"].default_value = density
    line = N.new("GeometryNodeCurvePrimitiveLine")
    line.inputs["End"].default_value = (0.0, length * 0.85, length * 0.4)
    inst = N.new("GeometryNodeInstanceOnPoints")
    rnd = N.new("FunctionNodeRandomValue")
    rnd.data_type = "FLOAT"
    fl = [i for i in rnd.inputs if i.type == "VALUE" and i.name in ("Min", "Max")]
    if len(fl) >= 2:
        fl[0].default_value, fl[1].default_value = 0.6, 1.25
    real = N.new("GeometryNodeRealizeInstances")
    rad = N.new("GeometryNodeSetCurveRadius")
    rad.inputs["Radius"].default_value = 0.00018
    setm = N.new("GeometryNodeSetMaterial")
    mat = bpy.data.materials.new("ShortHairMat")
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    hb = nt.nodes.new("ShaderNodeBsdfHairPrincipled")
    hb.parametrization = "MELANIN"
    hb.inputs["Melanin"].default_value = melanin
    nt.links.new(hb.outputs[0], out.inputs[0])
    setm.inputs["Material"].default_value = mat
    join = N.new("GeometryNodeJoinGeometry")
    L.new(gi.outputs[0], dist.inputs["Mesh"])
    L.new(dist.outputs["Points"], inst.inputs["Points"])
    L.new(dist.outputs["Rotation"], inst.inputs["Rotation"])
    L.new(line.outputs[0], inst.inputs["Instance"])
    L.new(next(o for o in rnd.outputs if o.type == "VALUE"), inst.inputs["Scale"])
    L.new(inst.outputs[0], real.inputs[0])
    L.new(real.outputs[0], rad.inputs["Curve"])
    L.new(rad.outputs[0], setm.inputs["Geometry"])
    L.new(gi.outputs[0], join.inputs[0])
    L.new(setm.outputs[0], join.inputs[0])
    L.new(join.outputs[0], go.inputs[0])
    mod = ob.modifiers.new("ShortHair", "NODES")
    mod.node_group = ng
    return mod
