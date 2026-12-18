"""Shared Dush Fable build helpers (extracted from Video 04 "The Molasses Wave" build).

Geometry (boxes/lathe/arc), paper tags, icons, deterministic Geometry Nodes effects (rivets, ballistic spray, appear,
snow), MPFB posing (VIC/DET game rigs: stand, walk, struggle, place, cycle_char, hat, dress).
Import in a project build:  import dushkit as H  (kit/ is on sys.path).
"""
import math
import random

import bmesh
import bpy
from mathutils import Vector

import povkit as K

rad, F = math.radians, K.F
RNG = random.Random(4242)


def nmat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    return m, nt, nt.nodes.new("ShaderNodeOutputMaterial")


def math_node(nt, op, a=None, b=None, va=0.0, vb=0.0):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    n.inputs[0].default_value, n.inputs[1].default_value = va, vb
    if a is not None:
        nt.links.new(a, n.inputs[0])
    if b is not None:
        nt.links.new(b, n.inputs[1])
    return n.outputs[0]


def value_node(nt, name, v):
    n = nt.nodes.new("ShaderNodeValue")
    n.name = n.label = name
    n.outputs[0].default_value = v
    return n


def key_val(nt, name, keys, interp="LINEAR"):
    s = nt.nodes[name].outputs[0]
    for f, v in keys:
        s.default_value = v
        s.keyframe_insert("default_value", frame=max(1, f))
    for fc in K.fcurves(nt):
        if name in fc.data_path:
            for k in fc.keyframe_points:
                k.interpolation = interp


def set_interp(o, mode, path=None):
    for fc in K.fcurves(o):
        if path is None or fc.data_path == path:
            for k in fc.keyframe_points:
                k.interpolation = mode


def track(o, segs, base=None):
    """segs: [(t0, t1, x0, x1)] - linear moves along X inside shots, jumps at cuts."""
    base = Vector(base or o.location)
    for t0, t1, x0, x1 in segs:
        fa, fb = F(t0), F(t1) - 1
        for f in (fa, fb):
            x = x0 + (x1 - x0) * ((f - 1) / K.G["fps"] - t0) / max(1e-3, t1 - t0)
            o.location = base + Vector((x, 0, 0))
            o.keyframe_insert("location", frame=max(1, f))
    set_interp(o, "LINEAR", "location")


def boxes(name, items, mats, parent=None):
    """One mesh from many boxes: items = (x0, x1, y0, y1, z0, z1, material_index)."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    for x0, x1, y0, y1, z0, z1, mi in items:
        r = bmesh.ops.create_cube(bm, size=1.0)
        fs = set()
        for v in r["verts"]:
            v.co.x = x0 + (v.co.x + 0.5) * (x1 - x0)
            v.co.y = y0 + (v.co.y + 0.5) * (y1 - y0)
            v.co.z = z0 + (v.co.z + 0.5) * (z1 - z0)
            fs.update(v.link_faces)
        for f in fs:
            f.material_index = mi
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    o = K.link(bpy.data.objects.new(name, me))
    o.parent = parent
    return o


def lathe(name, prof, m, loc, segs=40, cap=True):
    """Surface of revolution around Z from [(r, z)] (bottom to top)."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    rings = [[bm.verts.new((r * math.cos(2 * math.pi * i / segs), r * math.sin(2 * math.pi * i / segs), z)) for i in range(segs)]
             for r, z in prof]
    for a, b in zip(rings, rings[1:]):
        for i in range(segs):
            bm.faces.new((a[i], a[(i + 1) % segs], b[(i + 1) % segs], b[i]))
    if cap:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    o = K.link(bpy.data.objects.new(name, me))
    o.location = loc
    me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True
    return o


def arc(name, r, a0, a1, z0, z1, m, center, segs=48, origin=None, th=0.06):
    """Curved wall segment (angles in degrees), optional pivot origin (for hinged panels)."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    org = Vector(origin) if origin is not None else Vector(center)
    cols = []
    for i in range(segs + 1):
        a = rad(a0 + (a1 - a0) * i / segs)
        p = Vector(center) + Vector((r * math.cos(a), r * math.sin(a), 0)) - org
        cols.append((bm.verts.new((p.x, p.y, z0)), bm.verts.new((p.x, p.y, z1))))
    for (a, b), (c, d) in zip(cols, cols[1:]):
        bm.faces.new((a, c, d, b))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    o = K.link(bpy.data.objects.new(name, me))
    o.location = org
    me.materials.append(m)
    so = o.modifiers.new("sol", "SOLIDIFY")
    so.thickness, so.offset = th, 0.0
    for p in me.polygons:
        p.use_smooth = True
    return o


def tag(body, at, rz, M, size=0.14, parent=None, ink=None):
    """Paper label tag (cream card, dark ink) with a string."""
    lines = body.split("\n")
    w = max(len(s) for s in lines) * size * 0.62 + size
    h = len(lines) * size * 1.25 + size * 0.6
    root = K.empty("tag", at, parent=parent, rot=(0, 0, rad(rz)))
    th = 0.028 * size
    K.box(-w / 2, w / 2, -th, th, -h / 2, h / 2, M["paper"], parent=root, bevel=min(0.003, th * 0.5), name="tag_card")
    t = K.text3d(body, size, ink or M["ink"], (0, -th - 0.004 * size - 0.0005, 0), (rad(90), 0, 0), parent=root, extrude=0.001 * size * 7)
    t.data.align_y = "CENTER"
    K.prim("C", (0.003 * size * 7, 0.003 * size * 7, 0.25 * size * 7), (0, 0, h / 2 + 0.25 * size * 7), m=M["ink"], parent=root,
           name="tag_string", verts=6)
    return root


def rewind_icon(m, at, rz, s=0.35):
    root = K.empty("rewind", at, rot=(rad(90), 0, rad(rz)))
    for dx in (0.0, 0.55):
        K.poly("rw", [((-0.5 - dx) * s, 0), ((0.5 - dx) * s, 0.55 * s), ((0.5 - dx) * s, -0.55 * s)], 0.03 * s / 0.35, m, parent=root)
    return root


def arrow(m, length, w, parent=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    """Flat arrow along +X in the XY plane (extruded up)."""
    pts = [(0, -w / 2), (length - w * 1.4, -w / 2), (length - w * 1.4, -w * 1.2), (length, 0), (length - w * 1.4, w * 1.2),
           (length - w * 1.4, w / 2), (0, w / 2)]
    return K.poly("arrow", pts, w * 0.3, m, loc=loc, rot=rot, parent=parent)


def gn_points(name, pts, attrs=()):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in pts], [], [])
    for an, typ, vals in attrs:
        a = me.attributes.new(an, typ, "POINT")
        for i, v in enumerate(vals):
            if typ == "FLOAT":
                a.data[i].value = v
            else:
                a.data[i].vector = v
    return K.link(bpy.data.objects.new(name, me))


def gn_tree(o, name):
    ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    mod = o.modifiers.new("gn", "NODES")
    mod.node_group = ng
    return ng.nodes, ng.links, ng.nodes.new("NodeGroupInput"), ng.nodes.new("NodeGroupOutput")


def gm(N, L, op, a, b=None, vb=0.0, clamp=False):
    x = N.new("ShaderNodeMath")
    x.operation, x.use_clamp = op, clamp
    L.new(a, x.inputs[0])
    if b is not None:
        L.new(b, x.inputs[1])
    else:
        x.inputs[1].default_value = vb
    return x.outputs[0]


def gattr(N, name, typ):
    a = N.new("GeometryNodeInputNamedAttribute")
    a.data_type = typ
    a.inputs["Name"].default_value = name
    return a.outputs["Attribute"]


def g_instance(N, L, pts_socket, m, radius=0.05, kind="ico", scale=None, stretch=None, subdiv=1, rot=None):
    if kind == "ico":
        src = N.new("GeometryNodeMeshIcoSphere")
        src.inputs["Radius"].default_value = radius
        src.inputs["Subdivisions"].default_value = subdiv
    elif kind == "card":  # paper note: radius = width (m), 0.42 aspect
        src = N.new("GeometryNodeMeshCube")
        src.inputs["Size"].default_value = (radius, radius * 0.42, 0.0008)
    else:
        src = N.new("GeometryNodeMeshCylinder")
        src.inputs["Vertices"].default_value = 6
        src.inputs["Radius"].default_value = radius
        src.inputs["Depth"].default_value = radius * 0.08
    geo = src.outputs["Mesh"]
    if stretch:
        tr = N.new("GeometryNodeTransform")
        tr.inputs["Scale"].default_value = stretch
        L.new(geo, tr.inputs["Geometry"])
        geo = tr.outputs[0]
    sm = N.new("GeometryNodeSetMaterial")
    sm.inputs["Material"].default_value = m
    L.new(geo, sm.inputs["Geometry"])
    ins = N.new("GeometryNodeInstanceOnPoints")
    L.new(pts_socket, ins.inputs["Points"])
    L.new(sm.outputs[0], ins.inputs["Instance"])
    if scale is not None:
        L.new(scale, ins.inputs["Scale"])
    if rot is not None:
        L.new(rot, ins.inputs["Rotation"])
    return ins.outputs[0]


def rivets(name, pts, m, parent=None, r=0.045):
    o = gn_points(name, pts)
    N, L, gi, go = gn_tree(o, name + "_gn")
    L.new(g_instance(N, L, gi.outputs[0], m, r), go.inputs[0])
    o.parent = parent
    return o


def ballistic(name, pts, m, period=1.0, grav=9.8, r=0.08, seed=0):
    """Spray drops on parabolas, looping per point with a random phase."""
    rr = random.Random(seed)
    o = gn_points(name, pts, [("ph", "FLOAT", [rr.random() for _ in pts]),
                              ("vel", "FLOAT_VECTOR", [(rr.uniform(1.5, 6.0), rr.uniform(-1.2, 1.2), rr.uniform(1.0, 4.5)) for _ in pts]),
                              ("sz", "FLOAT", [rr.uniform(0.4, 1.5) for _ in pts])])
    N, L, gi, go = gn_tree(o, name + "_gn")
    tm = N.new("GeometryNodeInputSceneTime")
    tau = gm(N, L, "FLOORED_MODULO", gm(N, L, "ADD", tm.outputs["Seconds"], gm(N, L, "MULTIPLY", gattr(N, "ph", "FLOAT"), vb=period)), vb=period)
    vs = N.new("ShaderNodeVectorMath")
    vs.operation = "SCALE"
    L.new(gattr(N, "vel", "FLOAT_VECTOR"), vs.inputs[0])
    L.new(tau, vs.inputs["Scale"])
    cz = N.new("ShaderNodeCombineXYZ")
    L.new(gm(N, L, "MULTIPLY", gm(N, L, "MULTIPLY", tau, tau), vb=-grav / 2), cz.inputs[2])
    va = N.new("ShaderNodeVectorMath")
    va.operation = "ADD"
    L.new(vs.outputs[0], va.inputs[0])
    L.new(cz.outputs[0], va.inputs[1])
    sp = N.new("GeometryNodeSetPosition")
    L.new(gi.outputs[0], sp.inputs["Geometry"])
    L.new(va.outputs[0], sp.inputs["Offset"])
    shrink = gm(N, L, "SUBTRACT", gm(N, L, "MULTIPLY", tau, vb=-0.6 / period), vb=-1.0)
    scl = gm(N, L, "MULTIPLY", gattr(N, "sz", "FLOAT"), shrink)
    L.new(g_instance(N, L, sp.outputs[0], m, r, scale=scl, stretch=(1.0, 1.0, 1.6), subdiv=2), go.inputs[0])
    return o


def appear(name, pts, m, t0, spread, r=0.06, seed=0):
    """Flakes (frost) that pop in one by one between t0 and t0 + spread."""
    rr = random.Random(seed)
    o = gn_points(name, pts, [("ph", "FLOAT", [rr.random() for _ in pts])])
    N, L, gi, go = gn_tree(o, name + "_gn")
    tm = N.new("GeometryNodeInputSceneTime")
    st = gm(N, L, "ADD", gm(N, L, "MULTIPLY", gattr(N, "ph", "FLOAT"), vb=spread), vb=t0)
    s = gm(N, L, "MULTIPLY", gm(N, L, "SUBTRACT", tm.outputs["Seconds"], st), vb=3.0, clamp=True)
    L.new(g_instance(N, L, gi.outputs[0], m, r, kind="flake", scale=s), go.inputs[0])
    return o


def snow_gn(name, box_min, box_max, n, m, speed=1.6, wind=0.9, stretch=3.0, size=0.012):
    pts = [(RNG.uniform(box_min[0], box_max[0]), RNG.uniform(box_min[1], box_max[1]), RNG.uniform(box_min[2], box_max[2])) for _ in range(n)]
    o = gn_points(name, pts)
    N, L, gi, go = gn_tree(o, name + "_gn")
    pos = N.new("GeometryNodeInputPosition")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(pos.outputs[0], sep.inputs[0])
    tm = N.new("GeometryNodeInputSceneTime")
    H = box_max[2] - box_min[2]
    Wx = box_max[0] - box_min[0]
    z = gm(N, L, "SUBTRACT", gm(N, L, "SUBTRACT", sep.outputs["Z"], vb=box_min[2]), gm(N, L, "MULTIPLY", tm.outputs["Seconds"], vb=speed))
    z = gm(N, L, "ADD", gm(N, L, "FLOORED_MODULO", z, vb=H), vb=box_min[2])
    x = gm(N, L, "ADD", gm(N, L, "SUBTRACT", sep.outputs["X"], vb=box_min[0]), gm(N, L, "MULTIPLY", tm.outputs["Seconds"], vb=wind))
    x = gm(N, L, "ADD", gm(N, L, "FLOORED_MODULO", x, vb=Wx), vb=box_min[0])
    comb = N.new("ShaderNodeCombineXYZ")
    L.new(x, comb.inputs[0])
    L.new(sep.outputs["Y"], comb.inputs[1])
    L.new(z, comb.inputs[2])
    sp = N.new("GeometryNodeSetPosition")
    L.new(gi.outputs[0], sp.inputs["Geometry"])
    L.new(comb.outputs[0], sp.inputs["Position"])
    L.new(g_instance(N, L, sp.outputs[0], m, size, stretch=(1.0, 1.0, stretch)), go.inputs[0])
    return o


def stripes_mat(name, c1, c2, scale=1.2):
    m, nt, out = nmat(name)
    N, L = nt.nodes, nt.links
    tc = N.new("ShaderNodeTexCoord")
    wv = N.new("ShaderNodeTexWave")
    wv.inputs["Scale"].default_value = scale
    L.new(tc.outputs["Object"], wv.inputs["Vector"])
    cr = N.new("ShaderNodeValToRGB")
    cr.color_ramp.interpolation = "CONSTANT"
    cr.color_ramp.elements[0].color, cr.color_ramp.elements[1].color = (*c1, 1), (*c2, 1)
    cr.color_ramp.elements[1].position = 0.5
    L.new(wv.outputs["Fac"], cr.inputs["Fac"])
    b = N.new("ShaderNodeBsdfPrincipled")
    b.inputs["Roughness"].default_value = 0.8
    L.new(cr.outputs["Color"], b.inputs["Base Color"])
    L.new(b.outputs[0], out.inputs[0])
    return m


def arms_down(a):
    for s, x in ((1, "l"), (-1, "r")):
        K.aim(a, f"upperarm_{x}", (0.14 * s, 0.02, -1))
        K.aim(a, f"lowerarm_{x}", (0.08 * s, -0.18, -1))


def stand(a, lean=0.0):
    K.aim(a, "thigh_l", (0.08, -0.06, -1))
    K.aim(a, "calf_l", (0.05, 0.04, -1))
    K.aim(a, "foot_l", (0.05, -1, -0.25))
    K.aim(a, "thigh_r", (-0.08, 0.04, -1))
    K.aim(a, "calf_r", (-0.04, 0.06, -1))
    K.aim(a, "foot_r", (-0.05, -1, -0.25))
    for b, v in (("spine_01", -0.03), ("spine_02", -0.02), ("spine_03", 0.0)):
        K.aim(a, b, (0, v + lean, 1))


def walk(a, ph):
    s = 1 if ph == 0 else -1
    L_, R_ = ("l", "r") if ph == 0 else ("r", "l")
    sl, sr = (1, -1) if ph == 0 else (-1, 1)
    K.aim(a, f"thigh_{L_}", (0.06 * sl, -0.45, -1))
    K.aim(a, f"calf_{L_}", (0.04 * sl, -0.05, -1))
    K.aim(a, f"foot_{L_}", (0.05 * sl, -1, -0.15))
    K.aim(a, f"thigh_{R_}", (0.06 * sr, 0.35, -1))
    K.aim(a, f"calf_{R_}", (0.04 * sr, 0.6, -1))
    K.aim(a, f"foot_{R_}", (0.05 * sr, -1, -0.55))
    for b, v in (("spine_01", -0.06), ("spine_02", -0.05), ("spine_03", -0.02)):
        K.aim(a, b, (0, v, 1))
    K.aim(a, f"upperarm_{L_}", (0.16 * sl, 0.32, -1))
    K.aim(a, f"lowerarm_{L_}", (0.08 * sl, 0.0, -1))
    K.aim(a, f"upperarm_{R_}", (0.16 * sr, -0.36, -1))
    K.aim(a, f"lowerarm_{R_}", (0.08 * sr, -0.75, -1))
    del s


def struggle(a, ph):
    K.aim(a, "spine_01", (0, -0.18, 1))
    K.aim(a, "spine_02", (0.1 if ph else -0.1, -0.2, 1))
    K.aim(a, "head", (0.25 if ph else -0.2, -0.35, 1))
    hi, lo = (("l", "r") if ph else ("r", "l"))
    sh, sl = (1, -1) if hi == "l" else (-1, 1)
    K.aim(a, f"upperarm_{hi}", (0.45 * sh, -0.35, 0.85))
    K.aim(a, f"lowerarm_{hi}", (0.25 * sh, -0.3, 1))
    K.aim(a, f"upperarm_{lo}", (0.7 * sl, -0.5, 0.15))
    K.aim(a, f"lowerarm_{lo}", (0.4 * sl, -0.8, 0.4))


def dress(ch, coat):
    for o in ch["meshes"]:
        if any(k in o.name.lower() for k in ("suit", "shirt", "pants", "jacket")):
            o.data.materials.clear()
            o.data.materials.append(coat)


def snap(a):
    return {pb.name: pb.rotation_quaternion.copy() for pb in a.pose.bones}


def key_cycle(a, A, B, period, D, ph=0.0):
    t, i = -ph, 0
    while t < D + period:
        q = A if i % 2 == 0 else B
        f = max(1, F(max(0.0, t)))
        for pb in a.pose.bones:
            pb.rotation_quaternion = q[pb.name]
            pb.keyframe_insert("rotation_quaternion", frame=f)
        t += period / 2
        i += 1


def place(ch, at, rz, posefn):
    a = ch["arm"]
    a.rotation_euler = (0, 0, rad(rz))
    K.pose_reset(a)
    posefn(a)
    K.upd()
    pel = K.bone_world(a, "pelvis")
    a.location += Vector(at) - pel
    K.upd()
    return a


def cycle_char(ch, at, rz, fa, fb, period, D, ph=0.0):
    a = place(ch, at, rz, fa)
    A = snap(a)
    K.pose_reset(a)
    fb(a)
    B = snap(a)
    key_cycle(a, A, B, period, D, ph)
    bpy.context.scene.frame_set(1)
    return a


def hat(a, M, kind="bowler"):
    hw = K.bone_world(a, "head")
    ht = K.bone_world(a, "head", tail=True)
    root = K.empty("hat", ht + (ht - hw).normalized() * 0.0 + Vector((0, 0, -0.02)))
    if kind == "bowler":
        K.prim("S", (0.105, 0.115, 0.085), (0, 0, 0.0), m=M["felt"], parent=root, name="bowler", verts=20)
        K.prim("C", (0.16, 0.17, 0.006), (0, 0, -0.015), m=M["felt"], parent=root, name="brim", verts=24)
    else:
        K.prim("S", (0.11, 0.12, 0.055), (0, -0.01, 0.0), m=M["cap"], parent=root, name="cap", verts=20)
        K.prim("S", (0.08, 0.06, 0.012), (0, -0.12, -0.02), m=M["cap"], parent=root, name="visor", verts=16)
    root.rotation_euler = (0, 0, a.rotation_euler.z)
    K.bone_parent(root, a, "head")
    return root


def flutter(name, pts, m, period=2.0, grav=1.2, w=0.156, seed=0, vel=((-0.6, -0.6, 0.6), (0.6, 0.6, 2.2)), spin=6.0):
    """Paper notes thrown on slow parabolas, tumbling (deterministic, loops per point)."""
    rr = random.Random(seed)
    o = gn_points(name, pts, [("ph", "FLOAT", [rr.random() for _ in pts]),
                              ("vel", "FLOAT_VECTOR", [tuple(rr.uniform(vel[0][i], vel[1][i]) for i in range(3)) for _ in pts]),
                              ("r0", "FLOAT_VECTOR", [(rr.uniform(0, 6.3), rr.uniform(0, 6.3), rr.uniform(0, 6.3)) for _ in pts]),
                              ("sp", "FLOAT_VECTOR", [(rr.uniform(-spin, spin), rr.uniform(-spin, spin), rr.uniform(-spin / 2, spin / 2)) for _ in pts])])
    N, L, gi, go = gn_tree(o, name + "_gn")
    tm = N.new("GeometryNodeInputSceneTime")
    tau = gm(N, L, "FLOORED_MODULO", gm(N, L, "ADD", tm.outputs["Seconds"], gm(N, L, "MULTIPLY", gattr(N, "ph", "FLOAT"), vb=period)), vb=period)
    vs = N.new("ShaderNodeVectorMath")
    vs.operation = "SCALE"
    L.new(gattr(N, "vel", "FLOAT_VECTOR"), vs.inputs[0])
    L.new(tau, vs.inputs["Scale"])
    cz = N.new("ShaderNodeCombineXYZ")
    L.new(gm(N, L, "MULTIPLY", gm(N, L, "MULTIPLY", tau, tau), vb=-grav / 2), cz.inputs[2])
    va = N.new("ShaderNodeVectorMath")
    va.operation = "ADD"
    L.new(vs.outputs[0], va.inputs[0])
    L.new(cz.outputs[0], va.inputs[1])
    sp = N.new("GeometryNodeSetPosition")
    L.new(gi.outputs[0], sp.inputs["Geometry"])
    L.new(va.outputs[0], sp.inputs["Offset"])
    rs = N.new("ShaderNodeVectorMath")
    rs.operation = "SCALE"
    L.new(gattr(N, "sp", "FLOAT_VECTOR"), rs.inputs[0])
    L.new(tau, rs.inputs["Scale"])
    ra = N.new("ShaderNodeVectorMath")
    ra.operation = "ADD"
    L.new(gattr(N, "r0", "FLOAT_VECTOR"), ra.inputs[0])
    L.new(rs.outputs[0], ra.inputs[1])
    L.new(g_instance(N, L, sp.outputs[0], m, w, kind="card", rot=ra.outputs[0]), go.inputs[0])
    return o


def scatter_cards(name, pts, rots, m, w=0.156):
    """Static notes (e.g. spread on a table) as GN instances with per-point rotation."""
    o = gn_points(name, pts, [("r0", "FLOAT_VECTOR", rots)])
    N, L, gi, go = gn_tree(o, name + "_gn")
    L.new(g_instance(N, L, gi.outputs[0], m, w, kind="card", rot=gattr(N, "r0", "FLOAT_VECTOR")), go.inputs[0])
    return o


def note_mat(name, base=(0.36, 0.5, 0.34), ink=(0.05, 0.16, 0.08), multi=False, tile=1):
    """Procedural banknote: dark border, guilloche waves, centre oval, corner blocks.
    multi: hue varies per object/instance (Object Info Random) - notes of many different banks."""
    m, nt, out = nmat(name)
    N, L = nt.nodes, nt.links
    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ")
    src = tc.outputs["Generated"]
    if tile > 1:
        mp = N.new("ShaderNodeVectorMath")
        mp.operation = "MULTIPLY"
        mp.inputs[1].default_value = (tile, tile, 1)
        L.new(src, mp.inputs[0])
        fr = N.new("ShaderNodeVectorMath")
        fr.operation = "FRACTION"
        L.new(mp.outputs[0], fr.inputs[0])
        src = fr.outputs[0]
    L.new(src, sep.inputs[0])
    u, v = sep.outputs["X"], sep.outputs["Y"]

    def mn(op, a=None, b=None, va=0.0, vb=0.0):
        return math_node(nt, op, a, b, va, vb)
    du = mn("MINIMUM", u, mn("SUBTRACT", None, u, va=1.0))
    dv = mn("MINIMUM", v, mn("SUBTRACT", None, v, va=1.0))
    border = mn("MAXIMUM", mn("LESS_THAN", du, None, vb=0.05), mn("LESS_THAN", dv, None, vb=0.1))
    frame2 = mn("MULTIPLY", mn("SUBTRACT", None, border, va=1.0),
                mn("MAXIMUM", mn("LESS_THAN", du, None, vb=0.075), mn("LESS_THAN", dv, None, vb=0.15)))
    cx, cy = mn("SUBTRACT", u, None, vb=0.5), mn("MULTIPLY", mn("SUBTRACT", v, None, vb=0.5), None, vb=0.42)
    oval = mn("LESS_THAN", mn("ADD", mn("MULTIPLY", cx, cx), mn("MULTIPLY", cy, cy)), None, vb=0.012)
    wv = N.new("ShaderNodeTexWave")
    wv.inputs["Scale"].default_value = 14.0
    wv.inputs["Distortion"].default_value = 6.0
    L.new(src, wv.inputs["Vector"])
    gl = mn("GREATER_THAN", wv.outputs["Fac"], None, vb=0.72)
    au = mn("ABSOLUTE", mn("SUBTRACT", u, None, vb=0.5))
    corner = mn("MULTIPLY", mn("LESS_THAN", au, None, vb=0.36), mn("SUBTRACT", None, mn("LESS_THAN", au, None, vb=0.3), va=1.0))
    corner = mn("MULTIPLY", corner, mn("LESS_THAN", mn("ABSOLUTE", mn("SUBTRACT", v, None, vb=0.5)), None, vb=0.3))
    inkm = mn("MINIMUM", mn("ADD", mn("ADD", border, frame2), mn("ADD", mn("MULTIPLY", oval, None, vb=0.85), mn("MULTIPLY", gl, None, vb=0.5))), None, vb=1.0)
    inkm = mn("MINIMUM", mn("ADD", inkm, mn("MULTIPLY", corner, None, vb=0.7)), None, vb=1.0)
    mix = N.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    L.new(inkm, mix.inputs["Factor"])
    mix.inputs[6].default_value, mix.inputs[7].default_value = (*base, 1), (*ink, 1)
    col = mix.outputs[2]
    if multi:
        oi = N.new("ShaderNodeObjectInfo")
        hs = N.new("ShaderNodeHueSaturation")
        L.new(mn("ADD", mn("MULTIPLY", oi.outputs["Random"], None, vb=0.9), None, vb=0.05), hs.inputs["Hue"])
        hs.inputs["Saturation"].default_value = 1.25
        L.new(col, hs.inputs["Color"])
        col = hs.outputs["Color"]
    b = N.new("ShaderNodeBsdfPrincipled")
    L.new(col, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.75
    b.inputs["Sheen Weight"].default_value = 0.3
    L.new(b.outputs[0], out.inputs[0])
    return m


def perform(arm, segs):
    """Per-shot acting for a MPFB game-rig character (armature origin on the floor).
    segs: [(t0, t1, p0, p1, rz_deg, poseA, poseB_or_None, period)] - moves p0 -> p1 linearly inside the span,
    alternates poseA/poseB every period/2 (walk, struggle) or holds poseA; jumps at the cuts."""
    for t0, t1, p0, p1, rz, fa, fb, per in segs:
        f0, f1 = max(1, F(t0)), max(1, F(t1) - 1)
        for f, p in ((f0, p0), (f1, p1)):
            arm.location = (p[0], p[1], p[2] if len(p) > 2 else 0.0)
            arm.rotation_euler = (0, 0, rad(rz))
            arm.keyframe_insert("location", frame=f)
            arm.keyframe_insert("rotation_euler", frame=f)
        t, i = t0, 0
        while True:
            K.pose_reset(arm)
            (fa if (i % 2 == 0 or fb is None) else fb)(arm)
            f = min(max(1, F(t)), f1)
            for pb in arm.pose.bones:
                pb.keyframe_insert("rotation_quaternion", frame=f)
            if f >= f1:
                break
            t = min(t + (per / 2 if fb else (t1 - t0)), t1 - 1.0 / K.G["fps"])
            i += 1
    set_interp(arm, "LINEAR", "location")
    set_interp(arm, "LINEAR", "rotation_euler")


def hold_up(a, hand="r", target=(0.0, -0.55, 0.75)):
    """Raise one forearm toward a point in front of the face (armature space direction)."""
    s = 1 if hand == "l" else -1
    K.aim(a, f"upperarm_{hand}", (0.22 * s, -0.55, -0.35))
    K.aim(a, f"lowerarm_{hand}", (target[0] * s - 0.15 * s, target[1], target[2]))


def hands_up(a):
    for s, x in ((1, "l"), (-1, "r")):
        K.aim(a, f"upperarm_{x}", (0.6 * s, -0.15, 0.75))
        K.aim(a, f"lowerarm_{x}", (0.05 * s, -0.1, 1))
    K.aim(a, "head", (0, -0.3, 1))


def kick(a):
    K.aim(a, "thigh_l", (0.08, 0.05, -1))
    K.aim(a, "calf_l", (0.05, 0.1, -1))
    K.aim(a, "thigh_r", (-0.05, -1, -0.2))
    K.aim(a, "calf_r", (-0.05, -1, -0.35))
    K.aim(a, "foot_r", (-0.05, -0.3, 1))
    for b, v in (("spine_01", 0.15), ("spine_02", 0.12), ("spine_03", 0.05)):
        K.aim(a, b, (0, v, 1))
    for s, x in ((1, "l"), (-1, "r")):
        K.aim(a, f"upperarm_{x}", (0.55 * s, 0.1, -0.6))
        K.aim(a, f"lowerarm_{x}", (0.4 * s, -0.4, -0.3))
