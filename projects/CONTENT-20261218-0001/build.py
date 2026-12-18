"""CONTENT-20261218-0001 "Your Shadow Stopped Following You" - POV clue-chain comedy (real shadow optics).

One location: a night sidewalk beside a cobalt-painted brick wall, lit by ONE amber lantern streetlamp.
An orange cat sits on a bracket just beside and below the bulb, so Cycles casts a real, ~7x magnified
cat silhouette across the sidewalk and up the wall (ears on top). You walk away; it stays. Mechanism shots
use a dark demo block sliding toward the bulb so its real shadow grows. Reveal: the cat, judging you.
Everything is built from primitives + Poly Haven CC0 textures/HDRI; captions + hook via the kit.
"""
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
for _p in (HERE, os.path.join(ROOT, "kit"), os.path.join(ROOT, "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import polyhaven as ph  # noqa: E402
import povkit as K  # noqa: E402
import timeline as tl  # noqa: E402

rad, F, V = math.radians, K.F, Vector
BULB = V((1.2, 0.0, 3.6))
CATP = V((0.82, 0.0, 3.05))        # where the cat sits on the bracket
WALL_X = -2.2
WALK = [0.0, 11.0, -0.4, 6.0]      # t0, t1, y0, y1 of your walk along +Y at x = 0 (t1 re-timed to the voice in build)
DEMO = (V((-1.3, -0.9, 2.1)), V((0.72, -0.55, 3.2)))
AMBER = (1.0, 0.6, 0.28)
G_S, _IDS = {}, {}


def S(n):
    return G_S[n]


def Y(t):
    t0, t1, y0, y1 = WALK
    u = min(max((t - t0) / (t1 - t0), 0.0), 1.0)
    return y0 + (y1 - y0) * u


# ---------------------------------------------------------------- Poly Haven (CC0) with safe fallbacks
def ph_id(kind, keys):
    if kind not in _IDS:
        _IDS[kind] = sorted(json.loads(ph._get(f"{ph.API}/assets?t={kind}")))
    for k in keys:
        hits = [i for i in _IDS[kind] if k in i]
        if hits:
            return hits[0]
    raise LookupError(f"{kind}: {keys}")


def phm(keys, scale, fallback, tint=None):
    try:
        return K.phmat(ph_id("textures", keys), scale, tint)
    except Exception as e:  # offline / catalogue change: keep building with a plain PBR colour
        print("WARN polyhaven", keys, e)
        return K.mat("fb_" + keys[0], fallback, 0.85)


def world(sc):
    try:
        w = ph.hdri_world(sc, ph_id("hdris", ["moonless_golf", "satara_night", "night"]), "1k", strength=0.06)
        nt = w.node_tree
        bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
        src = bg.inputs["Color"].links[0].from_socket
        mul = nt.nodes.new("ShaderNodeVectorMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = (0.25, 0.45, 1.0)
        nt.links.new(src, mul.inputs[0])
        nt.links.new(mul.outputs[0], bg.inputs["Color"])
    except Exception as e:
        print("WARN hdri", e)
        w = bpy.data.worlds.new("night")
        w.use_nodes = True
        bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
        bg.inputs["Color"].default_value = (0.004, 0.012, 0.05, 1)
        sc.world = w


# ---------------------------------------------------------------- small builders
def cone(r, h, loc, rot, m, parent, name):
    bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=r, radius2=0.0, depth=h)
    o = bpy.context.object
    o.name, o.parent, o.location, o.rotation_euler = name, parent, loc, rot
    o.data.materials.append(m)
    for p in o.data.polygons:
        p.use_smooth = True
    return o


def ray(name, p0, p1, m, dash=0.14, gap=0.09, r=0.012):
    """Dashed glowing line p0 -> p1; origin at p0, local +Z along the ray, so scale-Z keys build it on."""
    p0, p1 = V(p0), V(p1)
    L = (p1 - p0).length
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    z = 0.0
    while z < L - 1e-3:
        d = min(dash, L - z)
        bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=r, radius2=r, depth=d,
                              matrix=Matrix.Translation((0, 0, z + d / 2)))
        z += dash + gap
    bm.to_mesh(me)
    bm.free()
    o = K.link(bpy.data.objects.new(name, me))
    me.materials.append(m)
    o.location = p0
    o.rotation_euler = (p1 - p0).to_track_quat("Z", "Y").to_euler()
    for a in ("visible_shadow", "visible_diffuse", "visible_glossy", "visible_transmission"):
        setattr(o, a, False)
    return o


def build_on(o, t0, t1=None, dur=0.35):
    keys = [(1, (1, 1, 0.001)), (F(t0) - 1, (1, 1, 0.001)), (F(t0 + dur), (1, 1, 1))]
    if t1:
        keys += [(F(t1) - 1, (1, 1, 1)), (F(t1), (1, 1, 0.001))]
    K.kscale(o, keys)


def on_wall(p):
    """Where the ray from the bulb through p hits the wall plane (or the ground first)."""
    d = V(p) - BULB
    t = (WALL_X - BULB.x) / d.x
    hit = BULB + d * t
    if hit.z < 0:
        hit = BULB + d * (-BULB.z / d.z)
    return hit


def cam_visible(objs, spans):
    for ob in objs:
        ob.visible_camera = False
        ob.keyframe_insert("visible_camera", frame=1)
        for t0, t1 in spans:
            ob.visible_camera = True
            ob.keyframe_insert("visible_camera", frame=max(1, F(t0) - 0.5) if t0 > 0 else 1)
            ob.visible_camera = False
            ob.keyframe_insert("visible_camera", frame=F(t1) - 0.5)
        for fc in K.fcurves(ob):
            for k in fc.keyframe_points:
                k.interpolation = "CONSTANT"


def frame_rect(name, center, w, h, m, th=0.035):
    """Neon rectangle standing on the wall (faces +X)."""
    root = K.empty(name, loc=center)
    for y0, y1, z0, z1 in ((-w / 2, w / 2, h / 2 - th, h / 2), (-w / 2, w / 2, -h / 2, -h / 2 + th),
                           (-w / 2, -w / 2 + th, -h / 2, h / 2), (w / 2 - th, w / 2, -h / 2, h / 2)):
        K.box(-0.01, 0.01, y0, y1, z0, z1, m, parent=root, bevel=0)
    for c in root.children:
        for a in ("visible_shadow", "visible_diffuse", "visible_glossy"):
            setattr(c, a, False)
    return root


# ---------------------------------------------------------------- environment + lamp
def environment():
    side = phm(["concrete_pavement", "concrete_floor", "concrete"], 0.5, (0.32, 0.33, 0.36))
    road = phm(["asphalt", "road"], 0.35, (0.05, 0.05, 0.06))
    brick = phm(["painted_brick", "brick_wall", "red_brick", "brick"], 0.6, (0.05, 0.18, 0.7), tint=(0.25, 0.42, 1.0))
    curb = K.mat("curb", (0.45, 0.45, 0.47), 0.8)
    K.box(WALL_X, 1.45, -15, 25, -0.05, 0.0, side, bevel=0, name="ENV_sidewalk")
    K.box(1.45, 1.65, -15, 25, -0.15, 0.0, curb, bevel=0.01, name="ENV_curb")
    K.box(1.65, 14, -15, 25, -0.25, -0.15, road, bevel=0, name="ENV_road")
    K.box(WALL_X - 0.3, WALL_X, -15, 25, 0, 4.6, brick, bevel=0, name="ENV_wall")
    # far side of the street: dark facades with warm windows (bokeh)
    fac = K.mat("facade", (0.02, 0.04, 0.12), 0.7)
    win = K.emis("window", (1.0, 0.62, 0.3), 3.5)
    for i, y in enumerate(range(-12, 26, 7)):
        K.box(14, 16, y, y + 6.4, -0.2, 9 + (i % 3) * 2.5, fac, bevel=0, name=f"ENV_bld{i}")
        for wz in (2.0, 4.6, 7.2):
            for wy in (y + 1.0, y + 3.6):
                if (i + int(wz) + int(wy)) % 3:
                    K.box(13.95, 14.0, wy, wy + 1.3, wz, wz + 1.5, win, bevel=0)


def lamp():
    metal = K.mat("lampmetal", (0.03, 0.035, 0.04), 0.35, metal=0.8)
    root = K.empty("PROP_lamp")
    K.prim("C", (0.13, 0.13, 0.12), (1.2, 0, 0.12), m=metal, parent=root, name="lamp_base")
    K.prim("C", (0.055, 0.055, 1.65), (1.2, 0, 1.65), m=metal, parent=root, name="lamp_pole")
    K.prim("T", (0.14, 0.012), (1.2, 0, 3.35), m=metal, parent=root, name="lamp_ring")
    for sx in (-1, 1):
        for sy in (-1, 1):
            K.box(1.2 + sx * 0.12 - 0.008, 1.2 + sx * 0.12 + 0.008, sy * 0.12 - 0.008, sy * 0.12 + 0.008,
                  3.35, 3.86, metal, parent=root, bevel=0)
    capm = K.prim("C", (0.2, 0.2, 0.06), (1.2, 0, 3.92), rot=(0, 0, rad(45)), m=metal, parent=root, verts=4, name="lamp_cap")
    capm.scale.z = 1.0
    K.prim("S", (0.035, 0.035, 0.035), (1.2, 0, 4.02), m=metal, parent=root, name="lamp_finial")
    # bracket the cat sits on (toward the wall), with a brace
    K.box(0.62, 1.2, -0.03, 0.03, 3.0, 3.04, metal, parent=root, bevel=0.004, name="lamp_bracket")
    bulb = K.prim("S", (0.05, 0.05, 0.06), BULB, m=K.emis("bulb", AMBER, 45.0), parent=root, name="lamp_bulb")
    for a in ("visible_shadow", "visible_diffuse", "visible_glossy"):
        setattr(bulb, a, False)
    L = K.light("POINT", BULB, 320, AMBER, 0.004, name="L_lamp")   # tiny source = crisp, readable cat shadow
    L.parent = root
    return root


def lights():
    moon = K.light("SUN", (0, 0, 10), 0.05, (0.45, 0.6, 1.0), name="L_moon", rot=(rad(35), rad(-25), rad(30)))
    moon.data.angle = rad(8)
    fill = K.light("AREA", (6, 4, 7), 60, (0.35, 0.5, 1.0), (10, 30), name="L_fill", target=(0, 4, 0))
    try:
        fill.data.use_shadow = False
    except Exception:
        pass


# ---------------------------------------------------------------- characters
# The man: CC0 MakeHuman (MPFB) character from the kit release, rigged. Armature space: front -Y, up +Z,
# character right -X. He walks along +Y (armature turned 180 deg), then turns back to face the lamp (-Y).
MAN_ID, MAN_TAG = "AST", "kit-chars-v2"


def clean_outfit(ch):
    """Remove the printed logo/trim from the casual T-shirt texture (no logos on screen) and set brown eyes."""
    import numpy as np
    mats = [s.material for o in ch["meshes"] for s in o.material_slots if s.material and s.material.node_tree]
    imgs = [n.image for m in mats if "casualsuit" in m.name for n in m.node_tree.nodes
            if n.type == "TEX_IMAGE" and n.image and "diffuse" in n.image.name]
    for img in imgs[:1]:
        w, h = img.size
        px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
        r, g, b = px[..., 0], px[..., 1], px[..., 2]
        shirt = (b > r + 0.15) & (b > 0.45) & (np.abs(g - (r + b) / 2) < 0.2)
        base = np.median(px[shirt][:, :3], axis=0) if shirt.any() else np.array([0.24, 0.38, 0.46])
        lum = (r + g + b) / 3
        logo = ((r > b + 0.06) & (r > 0.3)) | ((lum > 0.5) & (b - r < 0.1))
        px[logo, :3] = base
        img.pixels = px.ravel()
        img.pack()
    for m in mats:
        if "high-poly" in m.name:
            g = next((n for n in m.node_tree.nodes if n.type == "GROUP"), None)
            if g and "IrisMajorColor" in g.inputs:
                g.inputs["IrisMajorColor"].default_value = (0.32, 0.17, 0.06, 1)
                g.inputs["IrisMinorColor"].default_value = (0.1, 0.05, 0.02, 1)


def man():
    ch = K.char(MAN_ID, MAN_TAG)
    clean_outfit(ch)
    arm = ch["arm"]
    arm.location = (0, WALK[2], 0.025)
    return arm


def _arms_down(arm):
    K.aim(arm, "upperarm01.L", (0.14, 0.02, -1))
    K.aim(arm, "upperarm01.R", (-0.14, 0.02, -1))
    K.aim(arm, "lowerarm01.L", (0.06, -0.18, -1))
    K.aim(arm, "lowerarm01.R", (-0.06, -0.18, -1))


def _walk_pose(s, c):
    """s = sin(phase), c = cos(phase): legs swing about X (negative = forward), knees bend on the back swing."""
    def f(arm):
        _arms_down(arm)
        K.turn(arm, "upperleg01.L", (1, 0, 0), -24 * s)
        K.turn(arm, "upperleg01.R", (1, 0, 0), 24 * s)
        K.turn(arm, "lowerleg01.L", (1, 0, 0), 30 * max(0.0, s) + 6)
        K.turn(arm, "lowerleg01.R", (1, 0, 0), 30 * max(0.0, -s) + 6)
        K.turn(arm, "upperarm01.L", (1, 0, 0), 18 * s)
        K.turn(arm, "upperarm01.R", (1, 0, 0), -18 * s)
        K.turn(arm, "spine03", (0, 0, 1), 4 * s)
    return f


def _wave_pose(k):
    def f(arm):
        _arms_down(arm)
        K.aim(arm, "upperarm01.R", (-0.55, -0.25, 0.8))
        K.aim(arm, "lowerarm01.R", (-0.45 if k % 2 else 0.15, -0.3, 0.9))
        K.turn(arm, "head", (1, 0, 0), -6)
    return f


def animate_man(arm, D):
    t0, t1, y0, y1 = WALK
    arm.rotation_euler = (0, 0, math.pi)
    arm.keyframe_insert("rotation_euler", frame=1)
    for t, y in ((t0, y0), (t1, y1)):
        arm.location = (0, y, 0.025)
        arm.keyframe_insert("location", frame=F(t))
    for fc in K.fcurves(arm):
        if fc.data_path == "location":
            for k in fc.keyframe_points:
                k.interpolation = "LINEAR"
    # walk cycle (1 s stride, 2 steps), keyed every 1/8 s
    t = t0
    while t <= t1 + 1e-6:
        ph = 2 * math.pi * t
        K.pose_reset(arm)
        _walk_pose(math.sin(ph), math.cos(ph))(arm)
        K.pose_key(arm, F(t))
        arm.location.z = 0.025 + 0.018 * abs(math.cos(ph))
        arm.keyframe_insert("location", index=2, frame=F(t))
        t += 0.125
    # stop and stand
    K.pose_reset(arm)
    _arms_down(arm)
    K.pose_key(arm, F(t1 + 0.35))
    arm.location.z = 0.025
    arm.keyframe_insert("location", index=2, frame=F(t1 + 0.35))
    # turn round to face the lamp / the shadow (-Y)
    arm.rotation_euler = (0, 0, math.pi)
    arm.keyframe_insert("rotation_euler", frame=F(t1 + 0.2))
    arm.rotation_euler = (0, 0, 0)
    arm.keyframe_insert("rotation_euler", frame=F(t1 + 0.8))
    # wave with the right hand
    a, _ = S("wave")
    _, b = S("nowave")
    K.pose_reset(arm)
    _arms_down(arm)
    K.pose_key(arm, F(a - 0.2))
    t, k = a + 0.05, 0
    while t < b:
        K.pose_reset(arm)
        _wave_pose(k)(arm)
        K.pose_key(arm, F(t))
        t += 0.18
        k += 1
    K.pose_reset(arm)
    _arms_down(arm)
    K.pose_key(arm, F(b + 0.4))
    K.pose_key(arm, F(D + 1))


def cat():
    import realcat as RC
    return RC.build_cat("CH_cat", loc=CATP, rot=(0, 0, rad(90)))   # local +Y faces world -X (toward the wall)


def animate_cat(head, tail, eyes, D):
    t = 0.0
    i = 0
    while t < D + 0.5:  # lazy tail sway
        tail.rotation_euler = (0, rad(10 if i % 2 else -10), 0)
        tail.keyframe_insert("rotation_euler", frame=F(t))
        t += 1.3
        i += 1
    c0 = S("cat")[0]
    head.rotation_euler = (0, 0, 0)
    head.keyframe_insert("rotation_euler", frame=F(c0) - 1)
    head.rotation_euler = (rad(-12), 0, rad(-70))       # turn to look down at you (+Y)
    head.keyframe_insert("rotation_euler", frame=F(c0 + 0.35))
    j0 = S("judging")[0]
    for e in eyes:  # half-lidded "judging" + one slow blink
        for tt, sz in ((j0 - 0.05, 1.0), (j0 + 0.1, 0.45), (j0 + 0.55, 0.45), (j0 + 0.75, 0.06),
                       (j0 + 0.95, 0.06), (j0 + 1.15, 0.45)):
            e.scale = (1, 1, sz)
            e.keyframe_insert("scale", frame=F(tt))


# ---------------------------------------------------------------- annotations
def annotations(sc, D, cat_parts, you_root):
    red = K.emis("neon_red", (1.0, 0.08, 0.05), 12.0)
    grn = K.emis("neon_green", (0.15, 1.0, 0.25), 9.0)
    redray = K.emis("ray_red", (1.0, 0.1, 0.05), 9.0)

    # red frame round the big shadow on the wall
    fr = frame_rect("ANN_frame", (WALL_X + 0.03, 0.0, 1.3), 2.1, 2.6, red)
    K.show(fr, [(S("stop")[0] + 0.25, S("stays")[1]), S("size"), S("monster")])
    K.pop(fr, S("stop")[0] + 0.25)
    # green frame = your height (1.7 m), set beside the red one for "twice your size"
    yf = frame_rect("ANN_youframe", (WALL_X + 0.03, 1.45, 0.86), 0.6, 1.72, grn)
    K.show(yf, [S("size")])
    K.pop(yf, S("size")[0] + 0.3)
    # red rings round each shadow ear: ear tips projected from the bulb onto the wall (before the head turns)
    red_soft = K.emis("neon_red_soft", (1.0, 0.08, 0.05), 4.5)   # dimmer, so its glow doesn't wash out the ears
    for k, tip in enumerate(ear_tips(frame=1)):
        w = on_wall(tip)
        ring = K.prim("T", (0.3, 0.011), (WALL_X + 0.04, w.y * 1.1, w.z - 0.13), rot=(0, rad(90), 0), m=red_soft,
                      name=f"ANN_earring{k}")
        K.show(ring, [S("ears")])
        K.pop(ring, S("ears")[0] + 0.15 + 0.12 * k)
    # red question mark beside the "monster"
    q = K.text3d("?", 0.5, red, (WALL_X + 0.4, 0.65, 1.3), rot=(rad(90), 0, rad(140)), extrude=0.03)
    q.name = "ANN_q"
    K.show(q, [S("monster")])
    K.pop(q, S("monster")[0] + 0.1)

    # green rays: bulb past your head onto the ground ("the light is behind you")
    a, b = S("behind")
    yy = Y(a + 0.3)
    for k, (dx, dz) in enumerate(((0.0, 1.7), (-0.2, 1.45), (0.2, 1.45))):
        p = V((dx, yy, dz))
        end = BULB + (p - BULB) * ((BULB.z - 0.01) / (BULB.z - p.z))
        r = ray(f"ANN_ray_you{k}", BULB, end, grn)
        K.show(r, [(a, b)])
        build_on(r, a + 0.05 * k)

    # green rays falling to the wall; one red ray stopped by the demo block
    a, b = S("blocked")
    for k, ty in enumerate((-0.3, -1.4, -2.4)):
        r = ray(f"ANN_ray_wall{k}", BULB, V((WALL_X, ty, 0.6 + 0.4 * k)), grn)
        K.show(r, [(a, b)])
        build_on(r, a + 0.06 * k)
    r = ray("ANN_ray_blocked", BULB, DEMO[0] + (BULB - DEMO[0]).normalized() * 0.2, redray)
    K.show(r, [(a, b)])
    build_on(r, a + 0.25)

    # demo block: dark cube with a green outline, slides toward the bulb (its real shadow grows)
    blk = K.prim("B", (0.13, 0.13, 0.13), DEMO[0], m=K.mat("demo", (0.03, 0.03, 0.035), 0.5), name="DEMO_block", bevel=0.01)
    K.hull(blk, K.fx("demo_outline", (0.15, 1.0, 0.25), 8.0), 0.012)
    c0, c1 = S("closer")
    blk.location = DEMO[0]
    blk.keyframe_insert("location", frame=F(c0 + 0.1))
    blk.location = DEMO[1]
    blk.keyframe_insert("location", frame=F(c1 + 0.4))
    K.show(blk, [(S("blocked")[0], S("bigger")[1])])

    # green reveal: outline on the cat + rays bulb -> ears -> wall
    cg = K.fx("cat_outline", (0.15, 1.0, 0.25), 7.0)
    for o in cat_parts:
        if o.type != "MESH" or o.name.startswith(("cat_eye", "cat_nose")):
            continue
        h = K.hull(o, cg, 0.017)          # outside the fur
        for md in [md for md in h.modifiers if md.type == "NODES"]:
            h.modifiers.remove(md)
    c0 = S("cat")[0]
    j0 = S("judging")[0]
    K.vis(cg, [(1, 0.0), (F(c0 + 0.15) - 1, 0.0), (F(c0 + 0.15), 1.0), (F(j0) - 1, 1.0), (F(j0), 0.0)])
    a, b = S("onlamp")
    tips = ear_tips()
    for k, tip in enumerate(tips):
        r = ray(f"ANN_ray_cat{k}", BULB, on_wall(tip), grn)
        K.show(r, [(a, b)])
        build_on(r, a + 0.1 + 0.08 * k, dur=0.5)


def upd():
    bpy.context.view_layer.update()


def ear_tips(frame=None):
    """World positions of the two outer-ear cone tips (cone depth 0.058 -> tip at local z = +0.029)."""
    sc = bpy.context.scene
    if frame is not None:
        cur = sc.frame_current
        sc.frame_set(frame)
    upd()
    ears = sorted((o for o in sc.objects if o.name.startswith("cat_ear") and not o.name.startswith("cat_earin")),
                  key=lambda o: (o.matrix_world.translation.y, o.name))
    tips = [o.matrix_world @ V((0, 0, 0.029)) for o in ears]
    if frame is not None:
        sc.frame_set(cur)
    return tips


# ---------------------------------------------------------------- cameras
def cameras():
    def sh(n):
        return S(n)

    a, b = sh("hook")
    K.cam_shot("hook", a, b, [(0.0, V((1.9, Y(a) - 3.2, 3.6)), V((-1.2, Y(a) + 0.6, 1.0))),
                              (1.0, V((1.6, Y(b) - 2.6, 3.2)), V((-1.3, Y(b) + 0.2, 1.0)))],
               lens=(22, 24), fstop=5.6, focus=V((0, Y(a), 1.0)), noise=0.8)
    a, b = sh("feet")
    K.cam_shot("feet", a, b, [(0.0, V((0.45, Y(a) + 2.1, 0.16)), V((-0.5, Y(a) - 0.6, 0.25))),
                              (1.0, V((0.45, Y(b) + 2.0, 0.16)), V((-0.6, Y(b) - 0.7, 0.3)))],
               lens=(18, 18), fstop=2.8, focus=[(0.0, V((0, Y(a), 0.1))), (1.0, V((0, Y(b), 0.1)))], whip_in=60)
    a, b = sh("stop")
    K.cam_shot("stop", a, b, [(0.0, V((2.4, Y(a) - 0.6, 1.25)), V((-0.9, Y(a) - 0.9, 1.0))),
                              (1.0, V((2.3, Y(b) - 0.4, 1.2)), V((-0.9, Y(b) - 1.3, 1.0)))],
               lens=(28, 28), crash=(42, 28, 8), fstop=4.0, focus=V((0, Y(a), 1.0)), whip_in=-60)
    a, b = sh("keep")
    K.cam_shot("keep", a, b, [(0.0, V((0.4, Y(a) + 3.2, 1.5)), V((-1.0, Y(a) - 2.2, 0.9))),
                              (1.0, V((0.4, Y(b) + 2.6, 1.45)), V((-1.1, Y(b) - 2.6, 0.9)))],
               lens=(26, 26), fstop=3.2, focus=[(0.0, V((0, Y(a), 1.4))), (1.0, V((0, Y(b), 1.4)))], whip_in=70)
    a, b = sh("stays")
    K.cam_shot("stays", a, b, [(0.0, V((4.5, 2.6, 6.5)), V((-1.8, 1.2, 0.8))),
                               (1.0, V((4.0, 2.9, 6.0)), V((-1.8, 1.2, 0.8)))],
               lens=(22, 24), fstop=8.0, focus=V((-1.5, 0.5, 0.8)), whip_in=-70, shake=(a + 0.2,))
    a, b = sh("lamp")
    K.cam_shot("lamp", a, b, [(0.0, V((2.3, -1.5, 2.25)), BULB + V((0, 0, -0.15))),
                              (1.0, V((2.1, -1.25, 2.5)), BULB)],
               lens=(30, 32), fstop=2.8, focus=BULB, whip_in=70)
    a, b = sh("behind")
    K.cam_shot("behind", a, b, [(0.0, V((0.7, Y(a) + 4.5, 1.6)), V((0.5, 0.0, 2.1))),
                                (1.0, V((0.7, Y(b) + 3.9, 1.6)), V((0.5, 0.0, 2.2)))],
               lens=(24, 26), fstop=4.0, focus=V((0, Y(a), 1.5)), whip_in=-70)
    a, b = sh("size")
    K.cam_shot("size", a, b, [(0.0, V((1.9, 0.9, 1.5)), V((WALL_X, 0.45, 1.35))),
                              (1.0, V((1.6, 0.8, 1.45)), V((WALL_X, 0.45, 1.35)))],
               lens=(20, 22), fstop=8.0, focus=V((WALL_X, 0.4, 1.3)), whip_in=70)
    a, b = sh("ears")
    K.cam_shot("ears", a, b, [(0.0, V((0.1, 0.2, 2.05)), V((WALL_X, 0.0, 2.05))),
                              (1.0, V((-0.3, 0.15, 2.05)), V((WALL_X, 0.0, 2.1)))],
               lens=(24, 26), crash=(40, 24, 6), fstop=5.6, focus=V((WALL_X, 0, 2.1)), whip_in=-60, shake=(a + 0.3,))
    a, b = sh("wave")
    K.cam_shot("wave", a, b, [(0.0, V((-0.2, WALK[3] + 1.5, 2.1)), V((-1.6, 0.5, 1.2))),
                              (1.0, V((-0.2, WALK[3] + 1.35, 2.05)), V((-1.6, 0.5, 1.2)))],
               lens=(24, 24), fstop=4.0, focus=V((WALL_X, 0, 1.5)), whip_in=70)
    a, b = sh("nowave")
    K.cam_shot("nowave", a, b, [(0.0, V((4.0, 9.5, 3.0)), V((-1.3, 2.5, 0.8))),
                                (1.0, V((3.95, 9.45, 2.98)), V((-1.3, 2.5, 0.8)))],
               lens=(20, 20), fstop=11.0, focus=V((-1.0, 3.0, 0.5)), noise=0.3)
    a, b = sh("monster")
    K.cam_shot("monster", a, b, [(0.0, V((-0.9, 1.7, 0.25)), V((WALL_X, 0.0, 1.6))),
                                 (1.0, V((-1.15, 1.25, 0.25)), V((WALL_X, 0.0, 1.7)))],
               lens=(18, 18), fstop=5.6, focus=V((WALL_X, 0, 1.5)), whip_in=-60, shake=(a + 0.8,))
    a, b = sh("no")
    K.cam_shot("no", a, b, [(0.0, V((4.0, -4.5, 3.5)), V((-1.0, 1.5, 1.2))),
                            (1.0, V((4.1, -4.6, 3.55)), V((-1.0, 1.5, 1.2)))],
               lens=(22, 22), crash=(70, 22, 5), fstop=8.0, focus=V((0, 1, 1)))
    a, b = sh("blocked")
    K.cam_shot("blocked", a, b, [(0.0, V((4.2, -2.8, 2.4)), V((-0.5, -0.9, 2.1))),
                                 (1.0, V((4.0, -2.5, 2.5)), V((-0.5, -0.9, 2.2)))],
               lens=(22, 24), fstop=8.0, focus=DEMO[0], whip_in=70)
    a, b = sh("closer")
    K.cam_shot("closer", a, b, [(0.0, V((3.0, -2.6, 2.6)), V((-0.6, -0.8, 2.3))),
                                (1.0, V((2.8, -2.1, 3.0)), V((0.4, -0.6, 3.0)))],
               lens=(26, 28), fstop=4.0, focus=[(0.0, DEMO[0]), (1.0, DEMO[1])], whip_in=-60)
    a, b = sh("bigger")
    K.cam_shot("bigger", a, b, [(0.0, V((2.5, -3.3, 2.0)), V((WALL_X, -2.4, 1.2))),
                                (1.0, V((2.9, -3.6, 2.2)), V((WALL_X, -2.6, 1.2)))],
               lens=(22, 20), fstop=8.0, focus=V((WALL_X, -2.5, 1.0)), whip_in=60)
    a, b = sh("lookup")
    eye = V((0.0, WALK[3] - 0.17, 1.8))
    K.cam_shot("lookup", a, b, [(0.0, eye, V((WALL_X, 0.2, 1.2))),
                                (0.6, eye, CATP + V((0, 0, 0.3))),
                                (1.0, eye + V((0, 0, 0.02)), CATP + V((0, 0, 0.3)))],
               lens=(24, 30), fstop=4.0, focus=CATP + V((0, 0, 0.3)), noise=1.2)
    a, b = sh("cat")
    K.cam_shot("cat", a, b, [(0.0, V((-0.2, 0.95, 2.45)), CATP + V((0, 0, 0.2))),
                             (1.0, V((-0.05, 0.75, 2.6)), CATP + V((0, 0, 0.25)))],
               lens=(35, 38), fstop=2.8, focus=CATP + V((-0.06, 0.03, 0.27)), whip_in=-70)
    a, b = sh("onlamp")
    K.cam_shot("onlamp", a, b, [(0.0, V((4.8, 4.6, 2.6)), V((-0.8, 0.0, 2.0))),
                                (1.0, V((4.1, 5.3, 2.4)), V((-0.8, 0.0, 2.0)))],
               lens=(20, 20), fstop=8.0, focus=V((0, 0, 2.5)), whip_in=70)
    a, b = sh("judging")
    hp = CATP + V((-0.065, 0.0, 0.27))
    K.cam_shot("judging", a, b, [(0.0, hp + V((-0.3, 0.95, -0.12)), hp + V((0.02, 0, 0))),
                                 (1.0, hp + V((-0.26, 0.82, -0.1)), hp + V((0.02, 0, 0)))],
               lens=(45, 50), fstop=2.8, focus=hp + V((0, 0.08, 0)), noise=0.5)


# ---------------------------------------------------------------- build
def build(profile, fps, live=False):
    if live:  # inside the user's open Blender: build into a fresh scene, keep everything else
        old = bpy.data.scenes.get("SHADOW")
        if old:
            bpy.data.scenes.remove(old)
        for s in [s for s in bpy.data.scenes if s.name.startswith(("CAP", "CATTEST", "CHARTEST"))]:
            for o in list(s.objects):
                if len(o.users_scene) <= 1:
                    bpy.data.objects.remove(o, do_unlink=True)
            bpy.data.scenes.remove(s)
        sys.modules.pop("realcat", None)
        sc = bpy.data.scenes.new("SHADOW")
        bpy.context.window.scene = sc
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene
    K._MC.clear()
    K.G["shots"].clear()
    K.G["font"] = K.font()
    proj = json.load(open(os.path.join(HERE, "project.json"), encoding="utf-8"))
    W = tl.load(HERE)
    D = float(proj["duration_s"])
    G_S.clear()
    G_S.update(tl.shot_times(proj, W))
    WALK[1] = S("size")[0] - 0.1   # you stop (and turn round) as the "twice your size" shot starts
    K.scene_setup(sc, fps, D)
    sc.view_settings.exposure = -0.2
    world(sc)
    environment()
    lamp()
    lights()
    yr = man()
    animate_man(yr, D)
    cr, head, tail, eyes, parts = cat()
    animate_cat(head, tail, eyes, D)
    # the cat is hidden from camera (its shadow stays) until the reveal; a tiny cameo in the wide "behind" shot
    cam_visible([cr] + list(cr.children_recursive), [S("behind"), (S("lookup")[0], D + 1)])
    annotations(sc, D, parts, yr)
    cameras()
    cap = K.captions_ref(sc, W, D, proj.get("hook_text", ""), ("SHADOW",), 3.0)
    K.compositor(sc, cap)
    print(f"BUILD_OK objects={len(bpy.data.objects)} frames={sc.frame_end} D={D} shots={len(K.G['shots'])}")
    return sc
