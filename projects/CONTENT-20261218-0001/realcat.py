"""Realistic orange tabby cat, built entirely in Blender (no third-party assets).

Organic body and head from metaballs converted to meshes, real fur from a Geometry Nodes hair
generator (thousands of tapered curves rendered with Principled Hair BSDF and a tabby pattern),
glossy eyes with vertical slit pupils, pink nose, inner-ear skin and whiskers.
Local frame: the cat sits facing +Y, its base on the origin; total height ~0.38 m to the ear tips.
"""
import math

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

rad = math.radians
ORANGE, DARK, CREAM = (0.78, 0.36, 0.09), (0.36, 0.13, 0.03), (0.93, 0.82, 0.64)


def _link(o, sc=None):
    (sc or bpy.context.scene).collection.objects.link(o)
    return o


def _empty(name, loc=(0, 0, 0), parent=None, rot=(0, 0, 0)):
    e = _link(bpy.data.objects.new(name, None))
    e.parent, e.location, e.rotation_euler, e.empty_display_size = parent, loc, rot, 0.03
    return e


# ---------------------------------------------------------------- materials
def _tabby_color(nt, scale_axis="Y", stripe=26.0):
    """Orange tabby colour field (object space): wavy dark stripes + cream underside."""
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type, wave.bands_direction = "BANDS", scale_axis
    wave.inputs["Scale"].default_value = stripe
    wave.inputs["Distortion"].default_value = 6.0
    wave.inputs["Detail"].default_value = 3.0
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.35, (*DARK, 1)
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 0.62, (*ORANGE, 1)
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 160.0
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    vary = nt.nodes.new("ShaderNodeMix")
    vary.data_type, vary.blend_type = "RGBA", "MULTIPLY"
    vary.inputs["Factor"].default_value = 0.25
    nt.links.new(ramp.outputs["Color"], vary.inputs["A"])
    nt.links.new(noise.outputs["Color"], vary.inputs["B"])
    # cream chest / belly / muzzle: front-low region (object +Y and low Z)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
    return tc, sep, vary


def mat_fur(name, cream_rule):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    hair = nt.nodes.new("ShaderNodeBsdfPrincipled")   # mesh strands: soft, slightly glossy fibres
    hair.inputs["Roughness"].default_value = 0.42
    if "Sheen Weight" in hair.inputs:
        hair.inputs["Sheen Weight"].default_value = 0.6
        hair.inputs["Sheen Roughness"].default_value = 0.35
    if "Subsurface Weight" in hair.inputs:
        hair.inputs["Subsurface Weight"].default_value = 0.15
    tc, sep, col = _tabby_color(nt)
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["B"].default_value = (*CREAM, 1)
    nt.links.new(col.outputs["Result"], mix.inputs["A"])
    nt.links.new(cream_rule(nt, sep), mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], hair.inputs["Base Color"])
    nt.links.new(hair.outputs[0], out.inputs["Surface"])
    return m


def mat_skin(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = 0.7
    tc, sep, col = _tabby_color(nt)
    nt.links.new(col.outputs["Result"], b.inputs["Base Color"])
    return m


def cream_body(nt, sep):
    """Cream where y > 0.03 (chest/front) and z < 0.2, smooth edges."""
    a = nt.nodes.new("ShaderNodeMapRange")
    a.inputs["From Min"].default_value, a.inputs["From Max"].default_value = 0.072, 0.092
    nt.links.new(sep.outputs["Y"], a.inputs["Value"])
    b = nt.nodes.new("ShaderNodeMapRange")
    b.inputs["From Min"].default_value, b.inputs["From Max"].default_value = 0.2, 0.16
    nt.links.new(sep.outputs["Z"], b.inputs["Value"])
    m = nt.nodes.new("ShaderNodeMath")
    m.operation = "MULTIPLY"
    nt.links.new(a.outputs[0], m.inputs[0])
    nt.links.new(b.outputs[0], m.inputs[1])
    return m.outputs[0]


def cream_head(nt, sep):
    """Cream on the muzzle and chin (front-low of the head)."""
    a = nt.nodes.new("ShaderNodeMapRange")
    a.inputs["From Min"].default_value, a.inputs["From Max"].default_value = 0.035, 0.055
    nt.links.new(sep.outputs["Y"], a.inputs["Value"])
    b = nt.nodes.new("ShaderNodeMapRange")
    b.inputs["From Min"].default_value, b.inputs["From Max"].default_value = -0.004, -0.016
    nt.links.new(sep.outputs["Z"], b.inputs["Value"])
    m = nt.nodes.new("ShaderNodeMath")
    m.operation = "MULTIPLY"
    nt.links.new(a.outputs[0], m.inputs[0])
    nt.links.new(b.outputs[0], m.inputs[1])
    return m.outputs[0]


def cream_none(nt, sep):
    v = nt.nodes.new("ShaderNodeValue")
    v.outputs[0].default_value = 0.0
    return v.outputs[0]


def mat_eye():
    m = bpy.data.materials.new("cat_eye")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    b.inputs["Roughness"].default_value = 0.05
    if "Coat Weight" in b.inputs:
        b.inputs["Coat Weight"].default_value = 1.0
    tc = nt.nodes.new("ShaderNodeTexCoord")
    # iris radius in the eye's local X-Z plane
    vm = nt.nodes.new("ShaderNodeVectorMath")
    vm.operation = "MULTIPLY"
    vm.inputs[1].default_value = (1.0, 0.0, 1.0)
    nt.links.new(tc.outputs["Object"], vm.inputs[0])
    ln = nt.nodes.new("ShaderNodeVectorMath")
    ln.operation = "LENGTH"
    nt.links.new(vm.outputs[0], ln.inputs[0])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, (0.55, 0.42, 0.05, 1)
    els[1].position, els[1].color = 0.0105, (0.62, 0.78, 0.12, 1)
    e = els.new(0.0122)
    e.color = (0.08, 0.1, 0.02, 1)
    nt.links.new(ln.outputs["Value"], ramp.inputs["Fac"])
    # vertical slit pupil
    sl = nt.nodes.new("ShaderNodeVectorMath")
    sl.operation = "MULTIPLY"
    sl.inputs[1].default_value = (5.5, 0.0, 1.0)
    nt.links.new(tc.outputs["Object"], sl.inputs[0])
    sll = nt.nodes.new("ShaderNodeVectorMath")
    sll.operation = "LENGTH"
    nt.links.new(sl.outputs[0], sll.inputs[0])
    pupil = nt.nodes.new("ShaderNodeMath")
    pupil.operation = "LESS_THAN"
    pupil.inputs[1].default_value = 0.0105
    nt.links.new(sll.outputs["Value"], pupil.inputs[0])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["B"].default_value = (0.0, 0.0, 0.0, 1)
    nt.links.new(ramp.outputs["Color"], mix.inputs["A"])
    nt.links.new(pupil.outputs[0], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], b.inputs["Base Color"])
    # faint eye-shine (tapetum) only on the iris
    nt.links.new(mix.outputs["Result"], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = 0.6
    nt.links.new(b.outputs[0], out.inputs["Surface"])
    return m


def mat_plain(name, col, rough=0.5, sss=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = rough
    if sss and "Subsurface Weight" in b.inputs:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = (0.02, 0.006, 0.004)
    return m


# ---------------------------------------------------------------- geometry
def _meta(name, elems, parent, loc, res=0.0045):
    """elems: (kind, co, radius, (sx, sy, sz)) -> metaball converted to a smooth mesh object."""
    mb = bpy.data.metaballs.new(name + "_mb")
    mb.resolution = mb.render_resolution = res
    mb.threshold = 0.6
    for kind, co, r, s in elems:
        e = mb.elements.new()
        # at threshold 0.6 a lone element shows ~0.4 x its radius; neighbours merge and swell, so 1.8x
        # keeps `r` close to the visible radius while still blending the parts together
        e.type, e.co, e.radius = kind, co, r * 1.8
        if kind == "ELLIPSOID":
            e.size_x, e.size_y, e.size_z = s
    mo = _link(bpy.data.objects.new(name + "_mbo", mb))
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(mo.evaluated_get(dg))
    bpy.data.objects.remove(mo, do_unlink=True)
    bpy.data.metaballs.remove(mb)
    o = _link(bpy.data.objects.new(name, me))
    for p in me.polygons:
        p.use_smooth = True
    o.parent, o.location = parent, loc
    sm = o.modifiers.new("smooth", "CORRECTIVE_SMOOTH")
    sm.iterations, sm.factor = 6, 0.5
    return o


def _cone(name, r, h, loc, rot, flat, m, parent):
    bpy.ops.mesh.primitive_cone_add(vertices=20, radius1=r, radius2=0.002, depth=h)
    o = bpy.context.object
    for c in list(o.users_collection):
        c.objects.unlink(o)
    _link(o)
    o.name, o.parent, o.location, o.rotation_euler = name, parent, loc, rot
    o.scale = (1.0, flat, 1.0)
    o.data.materials.append(m)
    for p in o.data.polygons:
        p.use_smooth = True
    return o


def _sphere(name, r, loc, m, parent, scale=(1, 1, 1), seg=32):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, radius=r)
    o = bpy.context.object
    for c in list(o.users_collection):
        c.objects.unlink(o)
    _link(o)
    o.name, o.parent, o.location, o.scale = name, parent, loc, scale
    o.data.materials.append(m)
    for p in o.data.polygons:
        p.use_smooth = True
    return o


def _whisker(name, p0, p1, droop, parent, m):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", 0.00035, 1
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(1)
    a, b = sp.bezier_points
    a.co, b.co = Vector(p0), Vector(p1)
    mid = (Vector(p0) + Vector(p1)) / 2 + Vector((0, 0, droop))
    a.handle_left, a.handle_right = a.co, mid
    b.handle_left, b.handle_right = mid + (Vector(p1) - mid) * 0.5, b.co
    # taper the tip
    a.radius, b.radius = 1.0, 0.2
    cu.materials.append(m)
    o = _link(bpy.data.objects.new(name, cu))
    o.parent = parent
    return o


# ---------------------------------------------------------------- fur (Geometry Nodes hair)
def fur(obj, density, lmin, lmax, comb, mat, excl=(), r0=0.00042, r1=0.00008, normal_w=0.55, seed=0):
    """Tapered straight-ish hair curves on obj's surface (render only). excl: [(point, radius)] bald spots."""
    ng = bpy.data.node_groups.new(obj.name + "_fur", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    dist = N.new("GeometryNodeDistributePointsOnFaces")
    dist.distribute_method = "RANDOM"
    dist.inputs["Density"].default_value = density
    dist.inputs["Seed"].default_value = seed
    L.new(gi.outputs[0], dist.inputs["Mesh"])
    if excl:
        pos = N.new("GeometryNodeInputPosition")
        keep = None
        for p, r in excl:
            d = N.new("ShaderNodeVectorMath")
            d.operation = "DISTANCE"
            d.inputs[1].default_value = p
            L.new(pos.outputs[0], d.inputs[0])
            c = N.new("FunctionNodeCompare")
            c.data_type, c.operation = "FLOAT", "GREATER_THAN"
            c.inputs["B"].default_value = r
            L.new(d.outputs["Value"], c.inputs["A"])
            if keep is None:
                keep = c.outputs[0]
            else:
                a = N.new("FunctionNodeBooleanMath")
                a.operation = "AND"
                L.new(keep, a.inputs[0])
                L.new(c.outputs[0], a.inputs[1])
                keep = a.outputs[0]
        L.new(keep, dist.inputs["Selection"])
    # strand direction = normal * w + comb + jitter
    nw = N.new("ShaderNodeVectorMath")
    nw.operation = "SCALE"
    nw.inputs["Scale"].default_value = normal_w
    L.new(dist.outputs["Normal"], nw.inputs[0])
    cb = N.new("ShaderNodeVectorMath")
    cb.operation = "ADD"
    cb.inputs[1].default_value = comb
    L.new(nw.outputs[0], cb.inputs[0])
    jit = N.new("FunctionNodeRandomValue")
    jit.data_type = "FLOAT_VECTOR"
    next(s for s in jit.inputs if s.name == "Min" and s.type == "VECTOR").default_value = (-0.22, -0.22, -0.22)
    next(s for s in jit.inputs if s.name == "Max" and s.type == "VECTOR").default_value = (0.22, 0.22, 0.22)
    jit.inputs["Seed"].default_value = seed + 3
    dv = N.new("ShaderNodeVectorMath")
    dv.operation = "ADD"
    L.new(cb.outputs[0], dv.inputs[0])
    L.new(next(s for s in jit.outputs if s.type == "VECTOR"), dv.inputs[1])
    # one curve line per point, aligned to the direction, random length
    line = N.new("GeometryNodeCurvePrimitiveLine")
    line.inputs["Start"].default_value = (0, 0, 0)
    line.inputs["End"].default_value = (0, 0, 1)
    res = N.new("GeometryNodeResampleCurve")
    res.inputs["Count"].default_value = 4
    L.new(line.outputs[0], res.inputs["Curve"])
    try:
        al = N.new("FunctionNodeAlignRotationToVector")
        al.axis = "Z"
        L.new(dv.outputs[0], al.inputs["Vector"])
        rot_out = al.outputs[0]
    except RuntimeError:
        al = N.new("FunctionNodeAlignEulerToVector")
        al.axis = "Z"
        L.new(dv.outputs[0], al.inputs["Vector"])
        rot_out = al.outputs[0]
    ln = N.new("FunctionNodeRandomValue")
    ln.data_type = "FLOAT"
    fmin = next(s for s in ln.inputs if s.name == "Min" and s.type == "VALUE")
    fmax = next(s for s in ln.inputs if s.name == "Max" and s.type == "VALUE")
    fmin.default_value, fmax.default_value = lmin, lmax
    ln.inputs["Seed"].default_value = seed + 7
    ln_out = next(s for s in ln.outputs if s.type == "VALUE")
    inst = N.new("GeometryNodeInstanceOnPoints")
    L.new(dist.outputs["Points"], inst.inputs["Points"])
    L.new(res.outputs[0], inst.inputs["Instance"])
    L.new(rot_out, inst.inputs["Rotation"])
    L.new(ln_out, inst.inputs["Scale"])
    real = N.new("GeometryNodeRealizeInstances")
    L.new(inst.outputs[0], real.inputs[0])
    # gentle droop along the strand (gravity), stronger at the tip
    sp = N.new("GeometryNodeSplineParameter")
    sq = N.new("ShaderNodeMath")
    sq.operation = "POWER"
    sq.inputs[1].default_value = 2.0
    L.new(sp.outputs["Factor"], sq.inputs[0])
    drop = N.new("ShaderNodeVectorMath")
    drop.operation = "SCALE"
    drop.inputs[0].default_value = (0, 0, -lmax * 0.35)
    L.new(sq.outputs[0], drop.inputs["Scale"])
    setp = N.new("GeometryNodeSetPosition")
    L.new(real.outputs[0], setp.inputs["Geometry"])
    L.new(drop.outputs[0], setp.inputs["Offset"])
    # taper
    mr = N.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = r0, r1
    L.new(sp.outputs["Factor"], mr.inputs["Value"])
    rad_ = N.new("GeometryNodeSetCurveRadius")
    L.new(setp.outputs[0], rad_.inputs["Curve"])
    L.new(mr.outputs["Result"], rad_.inputs["Radius"])
    # strands as thin 3-sided mesh tubes (GN hair curves do not reach the renderer in this Blender build)
    prof = N.new("GeometryNodeCurvePrimitiveCircle")
    prof.inputs["Resolution"].default_value = 3
    prof.inputs["Radius"].default_value = 1.0
    c2m = N.new("GeometryNodeCurveToMesh")
    L.new(rad_.outputs[0], c2m.inputs["Curve"])
    L.new(prof.outputs["Curve"], c2m.inputs["Profile Curve"])
    if "Scale" in c2m.inputs:
        rin = N.new("GeometryNodeInputRadius")
        L.new(rin.outputs[0], c2m.inputs["Scale"])
    shade = N.new("GeometryNodeSetShadeSmooth")
    L.new(c2m.outputs[0], shade.inputs["Geometry"])
    sm = N.new("GeometryNodeSetMaterial")
    sm.inputs["Material"].default_value = mat
    L.new(shade.outputs[0], sm.inputs["Geometry"])
    join = N.new("GeometryNodeJoinGeometry")
    L.new(gi.outputs[0], join.inputs[0])
    L.new(sm.outputs[0], join.inputs[0])
    L.new(join.outputs[0], go.inputs[0])
    mod = obj.modifiers.new("fur", "NODES")
    mod.node_group = ng
    mod.show_viewport = False   # keep the user's viewport fast; fur renders only
    return mod


# ---------------------------------------------------------------- the cat
def build_cat(name="CH_cat", loc=(0, 0, 0), rot=(0, 0, 0), fur_density=1.0):
    root = _empty(name, loc, rot=rot)
    skin = mat_skin("cat_skin")
    fur_body = mat_fur("cat_fur_body", cream_body)
    fur_head = mat_fur("cat_fur_head", cream_head)
    fur_tail = mat_fur("cat_fur_tail", cream_none)
    pink = mat_plain("cat_pink", (0.85, 0.42, 0.42), 0.45, sss=0.3)
    earin = mat_plain("cat_earin", (0.9, 0.55, 0.5), 0.6, sss=0.5)
    white = mat_plain("cat_whisker", (0.95, 0.95, 0.92), 0.3)
    eye_m = mat_eye()

    E, B = "ELLIPSOID", "BALL"
    body = _meta("cat_body", [
        (E, (0, -0.02, 0.1), 0.085, (0.75, 1.0, 1.15)),
        (B, (0.04, -0.045, 0.05), 0.05, None), (B, (-0.04, -0.045, 0.05), 0.05, None),
        (E, (0, 0.035, 0.14), 0.05, (0.9, 0.85, 1.25)),
        (B, (0, 0.045, 0.2), 0.033, None),
        (B, (0.026, 0.07, 0.12), 0.018, None), (B, (-0.026, 0.07, 0.12), 0.018, None),
        (B, (0.026, 0.075, 0.075), 0.017, None), (B, (-0.026, 0.075, 0.075), 0.017, None),
        (B, (0.026, 0.08, 0.035), 0.016, None), (B, (-0.026, 0.08, 0.035), 0.016, None),
        (E, (0.026, 0.095, 0.01), 0.02, (1.0, 1.3, 0.6)), (E, (-0.026, 0.095, 0.01), 0.02, (1.0, 1.3, 0.6)),
        (E, (0.05, 0.025, 0.01), 0.022, (0.9, 1.7, 0.6)), (E, (-0.05, 0.025, 0.01), 0.022, (0.9, 1.7, 0.6)),
    ], root, (0, 0, 0))
    body.data.materials.append(skin)

    tailroot = _empty("cat_tailroot", (0.0, -0.09, 0.03), root)
    tail = _meta("cat_tail", [
        (B, (0.0, 0.0, 0.0), 0.022, None), (B, (0.035, 0.02, -0.01), 0.021, None),
        (B, (0.07, 0.06, -0.012), 0.02, None), (B, (0.085, 0.11, -0.012), 0.019, None),
        (B, (0.08, 0.16, -0.012), 0.018, None), (B, (0.06, 0.2, -0.01), 0.017, None),
        (B, (0.035, 0.225, -0.008), 0.015, None),
    ], tailroot, (0, 0, 0))
    tail.data.materials.append(skin)

    head = _empty("cat_head", (0, 0.065, 0.27), root)
    skull = _meta("cat_skull", [
        (E, (0, 0, 0), 0.048, (1.1, 1.0, 0.92)),
        (B, (0.026, 0.018, -0.016), 0.024, None), (B, (-0.026, 0.018, -0.016), 0.024, None),
        (B, (0.011, 0.043, -0.019), 0.013, None), (B, (-0.011, 0.043, -0.019), 0.013, None),
        (B, (0, 0.036, -0.03), 0.011, None),
        (B, (0, 0.038, 0.002), 0.015, None),
    ], head, (0, 0, 0), res=0.003)
    skull.data.materials.append(skin)

    # place eyes, ears, nose and whiskers ON the real skull surface (ray casts in head space)
    me = skull.data
    bvh = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons])

    def surf(direction, origin=(0, 0.005, 0.0)):
        d = Vector(direction).normalized()
        hit = bvh.ray_cast(Vector(origin) + d * 0.2, -d)
        return (hit[0], d) if hit[0] is not None else (Vector(origin) + d * 0.045, d)

    eyes, eye_pts = [], []
    for sx in (-1, 1):
        hp, d = surf((sx * 0.5, 1.0, 0.22))
        ec = hp - d * 0.0082
        e = _sphere("cat_eye", 0.0122, ec, eye_m, head, seg=32)
        e.rotation_euler = Vector((0, 1, 0)).rotation_difference(d).to_euler()
        eyes.append(e)
        eye_pts.append(ec)
        hp, d = surf((sx * 0.45, -0.15, 1.0), origin=(sx * 0.02, 0, 0))
        q = Vector((0, 0, 1)).rotation_difference((d + Vector((0, 0.15, 0.6))).normalized()).to_euler()
        _cone("cat_ear", 0.025, 0.058, hp + d * 0.015 - Vector((0, 0, 0.004)), q, 0.36, skin, head)
        _cone("cat_earin", 0.018, 0.044, hp + d * 0.014 + Vector((0, 0.006, -0.004)), q, 0.18, earin, head)
        mp, md = surf((sx * 0.3, 1.0, -0.55))
        for k in range(3):
            p0 = mp + Vector((sx * 0.004, 0.002 * k, 0.004 - 0.004 * k))
            _whisker("cat_whisker", p0, p0 + Vector((sx * (0.085 + 0.01 * k), 0.035, -0.006 + 0.007 * k)), -0.012, head, white)
    np_, nd = surf((0, 1.0, 0.05))
    nose = _sphere("cat_nose", 0.0052, np_ - nd * 0.0012, pink, head, scale=(1.15, 0.55, 0.62))

    d = fur_density
    fur(body, 640000 * d, 0.008, 0.014, (0, -0.6, -0.35), fur_body, seed=1)
    fur(tail, 600000 * d, 0.011, 0.018, (0, 0, 0), fur_tail, seed=2)
    excl = [(p, 0.0128) for p in eye_pts] + [(np_, 0.0065)]
    fur(skull, 620000 * d, 0.005, 0.01, (0, -0.45, 0.05), fur_head, excl=excl, seed=3)
    ears = [o for o in head.children if o.name.startswith("cat_ear") and not o.name.startswith("cat_earin")]
    for k, o in enumerate(ears):
        fur(o, 300000 * d, 0.003, 0.006, (0, 0, 0.3), fur_head, seed=10 + k, normal_w=0.8)
    parts = [body, tail, skull] + ears + eyes + [nose]
    return root, head, tailroot, eyes, parts
