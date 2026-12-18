"""CONTENT-20261218-0002 "His Cat Stared at the Same Corner Every Night" - third-person creepy twist.

One location: a small bedroom at night. Moonlight comes through window blinds (real slat shadows), a red
alarm clock reads 3:07, a door stands ajar. A realistic fur cat sits on the bed staring at the empty
back-right corner. The man (CC0 MakeHuman/MPFB, rigged) sleeps, sets up a security camera, then watches
the footage in the morning. Footage shots are the same room seen from the security camera, graded to
infrared night vision in the compositor (mono green + grain + vignette) with a REC/timestamp HUD.
Twist: a second, identical man (same CC0 character, loaded twice) stays standing in the corner.
No camera shake (kit rule), narration only + soft whooshes on push-in shots (project.json "sfx").
"""
import json
import math
import os
import sys

import bpy
from mathutils import Euler, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
for _p in (HERE, os.path.join(ROOT, "kit"), os.path.join(ROOT, "scripts"),
           os.path.join(ROOT, "projects", "CONTENT-20261218-0001")):   # realcat.py lives with video 1
    if _p not in sys.path:
        sys.path.insert(0, _p)
import polyhaven as ph  # noqa: E402
import povkit as K  # noqa: E402
import timeline as tl  # noqa: E402

rad, F, V = math.radians, K.F, Vector
X0, X1, Y0, Y1, H = -2.2, 2.2, -2.4, 2.2, 2.6          # room box (m); back wall y=Y1, door on the right wall
MATT = 0.58                                            # mattress top
D0, D1, DH = -1.3, -0.45, 2.05                         # door opening on the right wall
W0, W1, WZ0, WZ1 = -0.6, 0.55, 0.95, 2.05              # window opening on the left wall (above the bed foot)
NVCAM = V((-1.06, -1.885, 1.21))                       # security-camera lens (on the dresser)
CAT_A = (V((-1.02, 0.36, MATT + 0.035)), -63.7)        # on the bed, facing the corner
CAT_B = (V((-0.98, 0.30, MATT + 0.035)), 16.9)         # on the bed, facing the man's head (last night)
STAND_CORNER = (1.72, 1.72, 135.0)
G_S, _IDS, OBJ = {}, {}, {}
NV_SHOTS = ("nv_sit", "nv_stand", "nv_forty", "nv_back", "nv_twist", "nv_end")
MORNING = ("morning", "relief", "fear")


def S(n):
    return G_S[n]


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
    except Exception as e:
        print("WARN polyhaven", keys, e)
        return K.mat("fb_" + keys[0], fallback, 0.85)


def world(sc):
    w = bpy.data.worlds.new("night_room")
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.01, 0.022, 0.06, 1)
    bg.inputs["Strength"].default_value = 0.4
    sc.world = w
    OBJ["world_bg"] = bg


def no_shadow(o):
    for a in ("visible_shadow",):
        setattr(o, a, False)


# ---------------------------------------------------------------- set
def room():
    floor = phm(["wood_floor", "laminate_floor", "wood_planks", "wood"], 0.45, (0.2, 0.12, 0.07))
    wall = phm(["painted_plaster_wall", "plaster_wall", "white_plaster", "plaster"], 0.9, (0.5, 0.52, 0.56),
               tint=(0.74, 0.78, 0.88))
    ceil = K.mat("ceiling", (0.55, 0.56, 0.6), 0.9)
    trim = K.mat("trim", (0.72, 0.72, 0.7), 0.45)
    b = K.box
    b(X0, X1, Y0, Y1, -0.05, 0, floor, bevel=0, name="ENV_floor")
    b(X0, X1, Y0, Y1, H, H + 0.05, ceil, bevel=0, name="ENV_ceil")
    b(X0 - .1, X1 + .1, Y1, Y1 + .1, 0, H, wall, bevel=0, name="ENV_wall_back")
    b(X0 - .1, X1 + .1, Y0 - .1, Y0, 0, H, wall, bevel=0, name="ENV_wall_front")
    b(X1, X1 + .1, Y0, D0, 0, H, wall, bevel=0, name="ENV_wall_r1")
    b(X1, X1 + .1, D1, Y1, 0, H, wall, bevel=0, name="ENV_wall_r2")
    b(X1, X1 + .1, D0, D1, DH, H, wall, bevel=0, name="ENV_wall_r3")
    b(X0 - .1, X0, Y0, W0, 0, H, wall, bevel=0, name="ENV_wall_l1")
    b(X0 - .1, X0, W1, Y1, 0, H, wall, bevel=0, name="ENV_wall_l2")
    b(X0 - .1, X0, W0, W1, 0, WZ0, wall, bevel=0, name="ENV_wall_l3")
    b(X0 - .1, X0, W0, W1, WZ1, H, wall, bevel=0, name="ENV_wall_l4")
    for a in ((X0, X1, Y1 - .015, Y1, 0, .09), (X0, X1, Y0, Y0 + .015, 0, .09), (X1 - .015, X1, Y0, D0, 0, .09),
              (X1 - .015, X1, D1, Y1, 0, .09), (X0, X0 + .015, Y0, Y1, 0, .09)):
        b(*a, trim, bevel=0.002)
    # window: frame, sill, tilted blinds (real moonlight slats), night-sky card outside
    for a in ((X0 - .02, X0 + .04, W0 - .06, W0, WZ0, WZ1), (X0 - .02, X0 + .04, W1, W1 + .06, WZ0, WZ1),
              (X0 - .02, X0 + .04, W0 - .06, W1 + .06, WZ1, WZ1 + .06), (X0 - .02, X0 + .09, W0 - .1, W1 + .1, WZ0 - .04, WZ0)):
        b(*a, trim, bevel=0.004)
    blind = K.mat("blind", (0.78, 0.77, 0.74), 0.55)
    z = WZ0 + 0.05
    while z < WZ1 - 0.02:
        K.prim("B", (0.022, (W1 - W0) / 2 - 0.01, 0.0025), (X0 + 0.07, (W0 + W1) / 2, z), rot=(0, rad(-38), 0), m=blind)
        z += 0.055
    sky = K.emis("nightsky", (0.03, 0.07, 0.18), 1.0)
    OBJ["sky_mat"] = sky
    no_shadow(b(X0 - 1.6, X0 - 1.55, W0 - 1.5, W1 + 1.5, WZ0 - 1.5, WZ1 + 1.5, sky, bevel=0, name="ENV_sky"))
    # door ajar (hinge on the -y side), dark hallway behind
    for a in ((X1 - .03, X1 + .02, D0 - .06, D0, 0, DH + .06), (X1 - .03, X1 + .02, D1, D1 + .06, 0, DH + .06),
              (X1 - .03, X1 + .02, D0 - .06, D1 + .06, DH, DH + .06)):
        b(*a, trim, bevel=0.003)
    hinge = K.empty("door_hinge", (X1 - 0.03, D0 + 0.01, 0), rot=(0, 0, rad(24)))
    door = K.mat("door", (0.62, 0.6, 0.56), 0.5)
    K.prim("B", (0.02, 0.42, 1.015), (0, 0.42, 1.02), m=door, parent=hinge, bevel=0.004, name="door_slab")
    K.prim("S", (0.025, 0.025, 0.025), (-0.04, 0.76, 1.0), m=K.mat("brass", (0.6, 0.45, 0.2), 0.3, metal=1.0),
           parent=hinge, name="door_knob")
    hall = K.mat("hall", (0.02, 0.02, 0.025), 0.9)
    b(X1 + .1, X1 + 2.5, D0 - 1, D1 + 1, -0.05, 0, hall, bevel=0)
    b(X1 + 2.5, X1 + 2.6, D0 - 1, D1 + 1, 0, H, hall, bevel=0)


def furniture():
    wood = phm(["dark_wood", "wood_table", "wooden_table", "wood_cabinet", "plywood"], 0.6, (0.16, 0.09, 0.05))
    sheet = phm(["fabric_pattern", "denim_fabric", "fabric"], 0.35, (0.3, 0.34, 0.42), tint=(0.62, 0.68, 0.85))
    linen = K.mat("linen", (0.7, 0.7, 0.72), 0.9)
    dark = K.mat("gap", (0.02, 0.015, 0.01), 0.7)
    b = K.box
    # bed (head at the back wall, against the left wall)
    b(-2.17, -0.73, -0.02, 2.17, 0.1, 0.34, wood, bevel=0.01, name="bed_frame")
    for x, y in ((-2.13, 0.02), (-0.77, 0.02)):
        b(x - .03, x + .03, y - .03, y + .03, 0, 0.1, wood, bevel=0.003)
    b(-2.13, -0.77, 0.0, 2.13, 0.34, MATT, linen, bevel=0.035, name="bed_mattress")
    b(-2.19, -0.71, 2.1, 2.2, 0.1, 1.18, wood, bevel=0.012, name="bed_head")
    K.prim("B", (0.3, 0.16, 0.065), (-1.45, 1.87, MATT + 0.06), m=linen, sub=2, name="bed_pillow")
    K.prim("B", (0.73, 0.8, 0.02), (-1.45, 0.72, MATT + 0.02), m=sheet, sub=1, bevel=0.015, name="bed_blanket")
    b(-0.75, -0.715, -0.03, 1.52, 0.27, MATT + 0.035, sheet, bevel=0.01, name="bed_drape_side")
    b(-2.17, -0.715, -0.06, -0.02, 0.27, MATT + 0.035, sheet, bevel=0.01, name="bed_drape_foot")
    OBJ["lump_full"] = K.prim("B", (0.27, 0.56, 0.17), (-1.45, 0.98, MATT + 0.1), m=sheet, sub=2, name="bed_lump_full")
    OBJ["lump_legs"] = K.prim("B", (0.22, 0.5, 0.075), (-1.45, 0.55, MATT + 0.06), m=sheet, sub=2, name="bed_lump_legs")
    # nightstand, alarm clock (3:07 / 7:14), table lamp
    b(-0.68, -0.18, 1.7, 2.17, 0, 0.56, wood, bevel=0.008, name="ns")
    b(-0.66, -0.2, 1.695, 1.7, 0.30, 0.31, dark, bevel=0)
    K.prim("S", (0.015, 0.015, 0.015), (-0.43, 1.69, 0.42), m=K.mat("brass", (0.6, 0.45, 0.2), 0.3, metal=1.0))
    b(-0.53, -0.33, 1.87, 1.97, 0.56, 0.645, K.mat("clockplastic", (0.02, 0.02, 0.022), 0.35), bevel=0.008, name="clock")
    red = K.emis("clockred", (1.0, 0.05, 0.02), 9.0)
    OBJ["clock_txt"] = {}
    for body in ("3:07", "7:14", "11:52"):
        t = K.text3d(body, 0.052, red, loc=(-0.43, 1.868, 0.602), rot=(rad(90), 0, 0))
        t.name = "clock_" + body
        OBJ["clock_txt"][body] = t
    OBJ["L_clock"] = K.light("POINT", (-0.43, 1.8, 0.6), 0.25, (1.0, 0.06, 0.03), 0.03, name="L_clock")
    shade = K.emis("lampshade", (1.0, 0.62, 0.32), 0.0)
    OBJ["shade_mat"] = shade
    K.prim("C", (0.06, 0.06, 0.012), (-0.62, -2.17, 1.132), m=K.mat("lampbase", (0.08, 0.07, 0.06), 0.3, metal=0.6))
    K.prim("C", (0.008, 0.008, 0.12), (-0.62, -2.17, 1.26), m=K.mat("lampbase", (0.08, 0.07, 0.06), 0.3, metal=0.6))
    K.prim("C", (0.1, 0.1, 0.08), (-0.62, -2.17, 1.43), m=shade, name="lamp_shade")
    OBJ["L_lamp"] = K.light("POINT", (-0.62, -2.12, 1.38), 0.0, (1.0, 0.6, 0.3), 0.05, name="L_lamp")
    # dresser on the front wall + security camera with red LED
    b(-1.75, -0.4, -2.4, -1.93, 0, 1.12, wood, bevel=0.01, name="dresser")
    for zz in (0.37, 0.74):
        b(-1.73, -0.42, -1.935, -1.93, zz, zz + 0.01, dark, bevel=0)
    for xx in (-1.3, -0.85):
        for zz in (0.2, 0.55, 0.92):
            K.prim("S", (0.012, 0.012, 0.012), (xx, -1.925, zz), m=K.mat("brass", (0.6, 0.45, 0.2), 0.3, metal=1.0))
    cam = K.mat("campl", (0.9, 0.9, 0.88), 0.35)
    b(-1.12, -1.0, -2.05, -1.93, 1.12, 1.26, cam, bevel=0.012, name="seccam")
    K.prim("C", (0.03, 0.03, 0.012), (NVCAM.x, -1.922, 1.2), rot=(rad(90), 0, 0),
           m=K.mat("lensglass", (0.01, 0.01, 0.015), 0.05, metal=0.2), name="seccam_lens")
    led = K.prim("S", (0.004, 0.004, 0.004), (-1.02, -1.928, 1.24), m=K.emis("led", (1.0, 0.03, 0.02), 30.0), name="seccam_led")
    no_shadow(led)
    # rug + two dark prints (no text, no logos)
    rug = phm(["fabric_pattern_05", "rug", "carpet", "fabric_pattern"], 0.6, (0.25, 0.12, 0.08), tint=(0.8, 0.55, 0.45))
    b(-0.55, 1.35, -1.35, 0.9, 0, 0.012, rug, bevel=0.004, name="rug")
    art = K.mat("print", (0.05, 0.07, 0.1), 0.6)
    frm = K.mat("frame", (0.03, 0.025, 0.02), 0.4)
    b(-1.75, -1.15, 2.17, 2.2, 1.45, 1.9, frm, bevel=0.004)
    b(-1.72, -1.18, 2.165, 2.17, 1.48, 1.87, art, bevel=0)
    b(2.17, 2.2, 0.1, 0.55, 1.35, 1.75, frm, bevel=0.004)
    b(2.165, 2.17, 0.13, 0.52, 1.38, 1.72, art, bevel=0)
    # phone (shown in the morning shots, parented to the right hand later)
    ph_ = K.prim("B", (0.036, 0.0045, 0.075), (0, 0, 0), m=K.mat("phonebody", (0.02, 0.02, 0.025), 0.25, metal=0.5),
                 bevel=0.004, name="phone")
    scr = K.prim("B", (0.033, 0.001, 0.071), (0, -0.0045, 0), m=K.emis("phonescreen", (0.55, 0.75, 1.0), 2.5),
                 parent=ph_, name="phone_screen")
    no_shadow(scr)
    OBJ["phone"] = ph_


def lights():
    """Motivated night key = moonlight through the blinds; tiny cool fill; red clock; warm lamp (evening);
    morning daylight; IR illuminator at the security camera (footage shots only); cool phone light on the face."""
    d = V((0.78, -0.12, -0.6)).normalized()
    moon = K.light("SUN", (0, 0, 5), 1.6, (0.55, 0.68, 1.0), name="L_moon",
                   rot=d.to_track_quat("-Z", "Y").to_euler())
    moon.data.angle = rad(1.2)
    OBJ["L_moon"] = moon
    fill = K.light("AREA", (0.4, -0.8, 2.5), 6, (0.4, 0.5, 1.0), (2.5, 2.5), name="L_fill", target=(0, 0.3, 0))
    OBJ["L_fill"] = fill
    rim = K.light("AREA", (-2.0, 0.0, 1.6), 12, (0.45, 0.6, 1.0), (0.4, 0.8), name="L_rim", target=(1.4, 1.5, 1.1))
    OBJ["L_rim"] = rim
    ir = K.light("POINT", NVCAM + V((0, 0.08, 0.06)), 0.0, (1.0, 1.0, 1.0), 0.05, name="L_ir")
    OBJ["L_ir"] = ir
    pl = K.light("AREA", (0, 0, 0), 0.0, (0.6, 0.78, 1.0), (0.06, 0.12), name="L_phone")
    OBJ["L_phone"] = pl
    OBJ["L_key"] = K.light("AREA", (0.25, 0.35, 1.85), 0.0, (1.0, 0.94, 0.86), (0.8, 0.8), name="L_key",
                           target=(-0.9, 0.95, 1.3))   # soft window key for the morning face close-ups


LOOKS = {   # light energies per look
    "night":   {"L_moon": 3.0, "L_fill": 6, "L_rim": 12, "L_ir": 0, "L_lamp": 0, "L_phone": 0, "L_key": 0, "world": 0.4, "sky": 1.0, "shade": 0.0},
    "lamp":    {"L_moon": 0.9, "L_fill": 3, "L_rim": 6, "L_ir": 0, "L_lamp": 18, "L_phone": 0, "L_key": 0, "world": 0.4, "sky": 1.0, "shade": 6.0},
    "morning": {"L_moon": 5.5, "L_fill": 45, "L_rim": 20, "L_ir": 0, "L_lamp": 0, "L_phone": 1.6, "L_key": 22, "world": 3.0, "sky": 9.0, "shade": 0.0},
    "nv":      {"L_moon": 1.0, "L_fill": 4, "L_rim": 0, "L_ir": 110, "L_lamp": 0, "L_phone": 0, "L_key": 0, "world": 0.3, "sky": 1.0, "shade": 0.0},
}
MORNING_COL = (1.0, 0.92, 0.82)


def key_looks():
    for name, (t0, t1) in G_S.items():
        lk = "nv" if name in NV_SHOTS else "morning" if name in MORNING else "lamp" if name == "setup" else "night"
        f = 1 if t0 <= 0 else F(t0) - 0.5
        L = LOOKS[lk]
        for ln in ("L_moon", "L_fill", "L_rim", "L_ir", "L_lamp", "L_phone", "L_key"):
            o = OBJ[ln]
            o.data.energy = L[ln]
            o.data.keyframe_insert("energy", frame=f)
        mc = OBJ["L_moon"].data
        mc.color = MORNING_COL if lk == "morning" else (0.55, 0.68, 1.0)
        mc.keyframe_insert("color", frame=f)
        K.kin(OBJ["world_bg"].inputs["Strength"], [(f, L["world"])])
        K.glow(OBJ["sky_mat"], [(f, L["sky"])])
        K.glow(OBJ["shade_mat"], [(f, L["shade"])])
    for idb in [OBJ[n].data for n in ("L_moon", "L_fill", "L_rim", "L_ir", "L_lamp", "L_phone", "L_key")] + \
               [bpy.context.scene.world.node_tree, OBJ["sky_mat"].node_tree, OBJ["shade_mat"].node_tree]:
        for fc in K.fcurves(idb):
            for k in fc.keyframe_points:
                k.interpolation = "CONSTANT"


# ---------------------------------------------------------------- characters
MAN_ID, MAN_TAG = "AST", "kit-chars-v2"
LID = {"axis": (1, 0, 0), "deg": 28.0}   # orbicularis03 (upper lid) rotation that closes the eye


def clean_outfit(ch):
    """Remove the printed logo/trim from the casual T-shirt texture and set brown eyes (same as video 1)."""
    import numpy as np
    mats = [s.material for o in ch["meshes"] for s in o.material_slots if s.material and s.material.node_tree]
    imgs = [n.image for m in mats if "casualsuit" in m.name for n in m.node_tree.nodes
            if n.type == "TEX_IMAGE" and n.image and "diffuse" in n.image.name]
    for img in imgs[:1]:
        if img.get("cleaned"):
            continue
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
        img["cleaned"] = 1
    for m in mats:
        if "high-poly" in m.name:
            g = next((n for n in m.node_tree.nodes if n.type == "GROUP"), None)
            if g and "IrisMajorColor" in g.inputs:
                g.inputs["IrisMajorColor"].default_value = (0.32, 0.17, 0.06, 1)
                g.inputs["IrisMinorColor"].default_value = (0.1, 0.05, 0.02, 1)


def load_man(tag):
    ch = K.char(MAN_ID, MAN_TAG)
    clean_outfit(ch)
    arm = ch["arm"]
    hip = (arm.data.bones["pelvis.L"].head_local.z + arm.data.bones["pelvis.R"].head_local.z) / 2
    piv = K.empty(f"PIV_{tag}", (0, 0, hip))
    arm.parent = piv
    arm.location = (0, 0, -hip)
    ch["piv"], ch["hip"] = piv, hip
    return ch


def _arms_down(arm):
    K.aim(arm, "upperarm01.L", (0.14, 0.02, -1))
    K.aim(arm, "upperarm01.R", (-0.14, 0.02, -1))
    K.aim(arm, "lowerarm01.L", (0.06, -0.18, -1))
    K.aim(arm, "lowerarm01.R", (-0.06, -0.18, -1))


def eyelids(arm, close):
    for s in ("L", "R"):
        K.turn(arm, f"orbicularis03.{s}", LID["axis"], LID["deg"] * close)


def p_lying(open_eyes=False):
    def f(arm):
        _arms_down(arm)
        for s in ("L", "R"):
            K.aim(arm, f"foot.{s}", (0, -0.4, -1))     # toes relaxed (pointing to the bed foot) under the blanket
        K.turn(arm, "neck01", (1, 0, 0), 10)
        K.turn(arm, "head", (1, 0, 0), 12)
        if not open_eyes:
            eyelids(arm, 1.0)
    return f


def p_situp(arm):
    for s, x in (("L", 0.04), ("R", -0.04)):
        K.aim(arm, f"upperleg01.{s}", (x, -1, -0.04))
        K.aim(arm, f"lowerleg01.{s}", (x, -1, -0.04))
    K.turn(arm, "spine03", (1, 0, 0), 10)
    K.aim(arm, "upperarm01.L", (0.2, -0.3, -1))
    K.aim(arm, "upperarm01.R", (-0.2, -0.3, -1))
    K.aim(arm, "lowerarm01.L", (-0.05, -1, -0.3))
    K.aim(arm, "lowerarm01.R", (0.05, -1, -0.3))
    K.turn(arm, "head", (1, 0, 0), 8)
    eyelids(arm, 0.55)


def p_stand_wall(arm):
    _arms_down(arm)
    K.turn(arm, "neck01", (1, 0, 0), 6)
    K.turn(arm, "head", (1, 0, 0), 8)


def p_place_cam(arm):
    K.turn(arm, "spine03", (1, 0, 0), 8)
    K.aim(arm, "upperarm01.L", (0.12, -0.75, -0.65))
    K.aim(arm, "upperarm01.R", (-0.12, -0.75, -0.65))
    K.aim(arm, "lowerarm01.L", (-0.25, -1, -0.15))
    K.aim(arm, "lowerarm01.R", (0.25, -1, -0.15))
    K.turn(arm, "head", (1, 0, 0), 22)


def p_edge(expr="calm", blink=0.0):
    """Sitting on the bed edge, phone in both hands, looking down at it."""
    def f(arm):
        for s, x in (("L", 0.08), ("R", -0.08)):
            K.aim(arm, f"upperleg01.{s}", (x, -1, -0.28))
            K.aim(arm, f"lowerleg01.{s}", (x * 0.5, -0.12, -1))
        K.turn(arm, "spine03", (1, 0, 0), 9)
        K.aim(arm, "upperarm01.L", (0.12, -0.5, -1))
        K.aim(arm, "upperarm01.R", (-0.12, -0.5, -1))
        K.aim(arm, "lowerarm01.L", (-0.5, -1, 0.8))
        K.aim(arm, "lowerarm01.R", (0.5, -1, 0.8))
        for s in ("L", "R"):    # fingers wrap the phone, thumbs on the screen edge
            K.curl(arm, [f"finger{i}-{j}.{s}" for i in (2, 3, 4, 5) for j in (1, 2, 3)], 38)
            K.curl(arm, [f"finger1-{j}.{s}" for j in (2, 3)], 18)
        K.turn(arm, "neck01", (1, 0, 0), 6)
        K.turn(arm, "head", (1, 0, 0), {"calm": 10, "relief": 4, "fear": -2}[expr])
        lid = {"calm": 0.18, "relief": 0.42, "fear": 0.0}[expr]
        eyelids(arm, max(lid, blink))
        if expr == "fear":
            K.turn(arm, "jaw", (1, 0, 0), -14)
        if expr == "relief":
            K.turn(arm, "jaw", (1, 0, 0), -2.5)
    return f


def _walk_pose(s, amp=0.8):
    def f(arm):
        _arms_down(arm)
        K.turn(arm, "upperleg01.L", (1, 0, 0), -24 * s * amp)
        K.turn(arm, "upperleg01.R", (1, 0, 0), 24 * s * amp)
        K.turn(arm, "lowerleg01.L", (1, 0, 0), 30 * max(0.0, s) * amp + 6)
        K.turn(arm, "lowerleg01.R", (1, 0, 0), 30 * max(0.0, -s) * amp + 6)
        K.turn(arm, "upperarm01.L", (1, 0, 0), 8 * s * amp)
        K.turn(arm, "upperarm01.R", (1, 0, 0), -8 * s * amp)
        K.turn(arm, "head", (1, 0, 0), 8)
    return f


def place(o, keys, interp="CONSTANT"):
    """keys: [(frame, loc, euler_deg)]"""
    for fr, loc, e in keys:
        o.location = loc
        o.rotation_euler = Euler([rad(a) for a in e])
        o.keyframe_insert("location", frame=fr)
        o.keyframe_insert("rotation_euler", frame=fr)
    for fc in K.fcurves(o):
        if fc.data_path in ("location", "rotation_euler"):
            for k in fc.keyframe_points:
                if any(abs(k.co.x - fr) < 0.01 for fr, _, _ in keys):
                    k.interpolation = interp


def at_cut(t):
    return 1 if t <= 0 else F(t) - 0.5


def animate_man_a(ch, D):
    arm, piv, hip = ch["arm"], ch["piv"], ch["hip"]
    LYING = ((-1.45, 1.04, MATT + 0.13), (-90, 0, 0))
    SITUP = ((-1.45, 1.04, MATT + 0.06), (0, 0, 0))
    EDGE = ((-0.98, 0.95, MATT + 0.1), (0, 0, 90))
    DRESS = ((-1.08, -1.42, hip), (0, 0, 0))
    CORN = ((STAND_CORNER[0], STAND_CORNER[1], hip), (0, 0, STAND_CORNER[2]))
    seq = {"eye": LYING, "wide": LYING, "clock": LYING, "nothim": LYING, "door": LYING, "corner": LYING,
           "setup": DRESS, "morning": EDGE, "nv_sit": LYING, "nv_forty": CORN, "relief": EDGE,
           "nv_twist": LYING, "fear": EDGE, "nv_end": LYING, "lastnight": LYING, "bed": LYING}
    keys = [(at_cut(S(n)[0]), V(p[0]), p[1]) for n, p in seq.items()]
    place(piv, keys)
    # nv_sit: lying -> sitting up (pivot at the hips), 0.3 s in, 1.1 s long
    a, b = S("nv_sit")
    place(piv, [(F(a + 0.3), V(LYING[0]), LYING[1]), (F(a + 1.4), V(SITUP[0]), SITUP[1])], interp="BEZIER")
    # nv_stand: walks from the bed side into the corner, then stands still
    a, b = S("nv_stand")
    p0, p1 = V((0.05, 1.25, hip)), V((STAND_CORNER[0], STAND_CORNER[1], hip))
    tw = a + min(2.0, (b - a) * 0.7)
    yaw = math.degrees(math.atan2(-(p1 - p0).x, (p1 - p0).y)) + 180.0
    place(piv, [(at_cut(a), p0, (0, 0, yaw)), (F(tw), p1, (0, 0, yaw)), (F(tw + 0.5), p1, (0, 0, STAND_CORNER[2]))],
          interp="LINEAR")
    # nv_back: walks from the corner back to the bed side
    a, b = S("nv_back")
    q0, q1 = V((STAND_CORNER[0] - 0.25, STAND_CORNER[1] - 0.2, hip)), V((-0.5, 1.0, hip))
    yaw2 = math.degrees(math.atan2(-(q1 - q0).x, (q1 - q0).y)) + 180.0
    place(piv, [(at_cut(a), q0, (0, 0, yaw2)), (F(b) - 1, q1, (0, 0, yaw2))], interp="LINEAR")

    # poses per shot (held), with walk cycles and blinks
    def held(n, pose):
        t0, t1 = S(n)
        K.pose_reset(arm)
        pose(arm)
        K.pose_key(arm, at_cut(t0))
        K.pose_key(arm, F(t1) - 1)

    for n in ("eye", "wide", "clock", "nothim", "door", "corner", "nv_twist", "nv_end"):
        held(n, p_lying(False))
    for n in ("lastnight", "bed"):
        held(n, p_lying(True))
    held("setup", p_place_cam)
    held("nv_forty", p_stand_wall)
    for n, ex in (("morning", "calm"), ("relief", "relief"), ("fear", "fear")):
        t0, t1 = S(n)
        held(n, p_edge(ex))
        t = t0 + 0.9
        while t < t1 - 0.4:          # natural blinks every ~2.5 s (fear: wide eyes, one blink)
            for dt, bl in ((0.0, 0.0), (0.06, 1.0), (0.16, 0.0)):
                K.pose_reset(arm)
                p_edge(ex, bl)(arm)
                K.pose_key(arm, F(t + dt))
            t += 2.5
    a, b = S("nv_sit")
    K.pose_reset(arm)
    p_lying(False)(arm)
    K.pose_key(arm, at_cut(a))
    K.pose_key(arm, F(a + 0.3))
    K.pose_reset(arm)
    p_situp(arm)
    K.pose_key(arm, F(a + 1.4))
    K.pose_key(arm, F(b) - 1)
    for n, t_end in (("nv_stand", None), ("nv_back", None)):
        a, b = S(n)
        tw = (a + min(2.0, (b - a) * 0.7)) if n == "nv_stand" else b
        t = a
        while t <= tw + 1e-6:
            K.pose_reset(arm)
            _walk_pose(math.sin(2 * math.pi * t / 1.25))(arm)
            K.pose_key(arm, F(t) if t > a else at_cut(a))
            t += 1.25 / 8
        if n == "nv_stand":
            K.pose_reset(arm)
            p_stand_wall(arm)
            K.pose_key(arm, F(tw + 0.45))
            K.pose_key(arm, F(b) - 1)
    for n in ("eye", "nv_sit", "setup", "morning", "nv_forty", "relief", "nv_twist", "fear", "nv_end", "lastnight",
              "nv_stand", "nv_back"):
        K.interp_at(arm, at_cut(S(n)[0]), "CONSTANT")
        K.interp_at(arm, F(S(n)[1]) - 1, "CONSTANT")
    return arm


def attach_phone(ch):
    """Pose the man in the morning edge pose, put the phone between his hands facing his face, bone-parent it."""
    arm = ch["arm"]
    sc = bpy.context.scene
    sc.frame_set(F(S("morning")[0]) + 2)
    K.upd()
    wl, wr = K.bone_world(arm, "finger3-1.L"), K.bone_world(arm, "finger3-1.R")
    head = K.bone_world(arm, "head", tail=False)
    mid = (wl + wr) / 2 + V((0, 0, 0.02))
    ph_ = OBJ["phone"]
    ph_.location = mid
    to_face = (head - mid).normalized()
    ph_.rotation_euler = (-to_face).to_track_quat("Y", "Z").to_euler()   # screen side (-Y local) faces the face
    K.upd()
    K.bone_parent(ph_, arm, "wrist.R")
    pl = OBJ["L_phone"]
    pl.location = mid + to_face * 0.04
    pl.rotation_euler = to_face.to_track_quat("-Z", "Y").to_euler()
    K.bone_parent(pl, arm, "wrist.R")
    K.show(ph_, [S(n) for n in MORNING])


def cat():
    import realcat as RC
    return RC.build_cat("CH_cat", loc=CAT_A[0], rot=(0, 0, rad(CAT_A[1])))


def animate_cat(root, tail, D):
    keys = []
    for n in G_S:
        loc, rz = CAT_B if n in ("lastnight", "bed") else CAT_A
        keys.append((at_cut(S(n)[0]), loc, (0, 0, rz)))
    place(root, keys)
    t, i = 0.0, 0
    while t < D + 0.5:
        tail.rotation_euler = (0, rad(9 if i % 2 else -9), 0)
        tail.keyframe_insert("rotation_euler", frame=max(1, F(t)))
        t += 1.6
        i += 1


# ---------------------------------------------------------------- footage look: compositor + HUD
def compositor(sc, cap):
    tree = bpy.data.node_groups.new("COMP", "CompositorNodeTree")
    sc.compositing_node_group = tree
    N, L = tree.nodes, tree.links
    rl = N.new("CompositorNodeRLayers")
    rl.scene = sc
    rc = N.new("CompositorNodeRLayers")
    rc.scene = cap
    gl = N.new("CompositorNodeGlare")
    K._setp(gl, ["glare_type"], "BLOOM") or K._setp(gl, ["Type"], "Bloom") or K._setp(gl, ["Type"], "BLOOM")
    K._setp(gl, ["threshold", "Highlights Threshold", "Threshold"], 1.0)
    K._setp(gl, ["mix", "Strength"], 0.6)
    L.new(rl.outputs["Image"], gl.inputs["Image"])
    # night vision branch: luminance -> green ramp, + animated grain, x vignette
    bw = N.new("CompositorNodeRGBToBW")
    L.new(gl.outputs["Image"], bw.inputs[0])
    gain = N.new("ShaderNodeMath")
    gain.operation = "MULTIPLY"
    gain.inputs[1].default_value = 2.6
    L.new(bw.outputs[0], gain.inputs[0])
    ramp = N.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position, cr.elements[0].color = 0.0, (0.004, 0.012, 0.004, 1)
    cr.elements[1].position, cr.elements[1].color = 1.0, (0.78, 1.0, 0.72, 1)
    e = cr.elements.new(0.35)
    e.color = (0.09, 0.26, 0.08, 1)
    L.new(gain.outputs[0], ramp.inputs[0])
    co = N.new("CompositorNodeImageCoordinates")
    L.new(rl.outputs["Image"], co.inputs[0])
    wn = N.new("ShaderNodeTexWhiteNoise")
    wn.noise_dimensions = "4D"
    L.new(co.outputs[0], wn.inputs["Vector"])
    K.kin(wn.inputs["W"], [(1, 0.0), (6000, 6000.0)])
    grain = N.new("ShaderNodeMix")
    grain.data_type, grain.blend_type = "RGBA", "LINEAR_LIGHT"
    grain.inputs["Factor"].default_value = 0.018
    L.new(ramp.outputs["Color"], grain.inputs[6])
    L.new(wn.outputs["Value"], grain.inputs[7])
    el = N.new("CompositorNodeEllipseMask")
    K._setp(el, ["Size"], (1.3, 1.15))
    bl = N.new("CompositorNodeBlur")
    K._setp(bl, ["Size"], (260, 260))
    L.new(el.outputs[0], bl.inputs["Image"])
    vig = N.new("ShaderNodeMix")
    vig.data_type, vig.blend_type = "RGBA", "MULTIPLY"
    vig.inputs["Factor"].default_value = 0.85
    L.new(grain.outputs[2], vig.inputs[6])
    L.new(bl.outputs[0], vig.inputs[7])
    sw = N.new("ShaderNodeMix")
    sw.data_type = "RGBA"
    L.new(gl.outputs["Image"], sw.inputs[6])
    L.new(vig.outputs[2], sw.inputs[7])
    OBJ["nv_switch"] = sw.inputs["Factor"]
    ao = N.new("CompositorNodeAlphaOver")
    cols = [s for s in ao.inputs if s.type == "RGBA"]
    tree.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    out = N.new("NodeGroupOutput")
    L.new(sw.outputs[2], cols[0])
    L.new(rc.outputs["Image"], cols[1])
    L.new(ao.outputs["Image"], out.inputs[0])
    keys = []
    for n, (t0, t1) in G_S.items():
        keys.append((at_cut(t0), 1.0 if n in NV_SHOTS else 0.0))
    K.kin(OBJ["nv_switch"], keys)
    for fc in K.fcurves(tree):
        if "Factor" in fc.data_path or "inputs[0]" in fc.data_path:
            for k in fc.keyframe_points:
                k.interpolation = "CONSTANT"
        else:
            for k in fc.keyframe_points:
                k.interpolation = "LINEAR"


def hud(cap):
    """Security-camera overlay in the caption scene (1 unit = 1000 px): REC dot, CAM label, ticking timestamp."""
    wht = K.emis("hudW", (1, 1, 1), 3.0)
    red = K.emis("hudR", (1, 0.05, 0.03), 6.0)
    G = K.empty("HUD")
    bpy.context.scene.collection.objects.unlink(G)
    cap.collection.objects.link(G)

    def txt(body, size, m, loc, align="LEFT"):
        o = K.text3d(body, size, m, loc=loc, align=align, scene=cap)
        o.parent = G
        return o

    dot = K.prim("S", (0.016, 0.016, 0.001), (-0.47, 0.86, 0), m=red)
    for c in dot.users_collection:
        c.objects.unlink(dot)
    cap.collection.objects.link(dot)
    dot.parent = G
    txt("REC", 0.042, wht, (-0.44, 0.86, 0))
    txt("CAM 01  IR", 0.034, wht, (-0.47, 0.81, 0))
    spans = [S(n) for n in NV_SHOTS]
    K.show(G, spans)

    def stamp(t0, t1, clock_s, step_s=1.0, rate=1.0):
        """Timestamp objects, one per displayed value, each shown for its own slice of the shot."""
        t = t0
        while t < t1 - 1e-3:
            tt = min(t + step_s, t1)
            c = int(clock_s + (t - t0) * rate)
            body = f"{c // 3600:02d}:{c // 60 % 60:02d}:{c % 60:02d}"
            o = txt(body, 0.042, wht, (0.47, 0.86, 0), align="RIGHT")
            K.show(o, [(t, tt)])
            t = tt

    base = {"nv_sit": 3 * 3600 + 7 * 60 + 10, "nv_stand": 3 * 3600 + 8 * 60 + 2, "nv_back": 3 * 3600 + 47 * 60 + 3,
            "nv_twist": 3 * 3600 + 47 * 60 + 31, "nv_end": 3 * 3600 + 59 * 60 + 52}
    for n, c0 in base.items():
        a, b = S(n)
        stamp(a, b, c0)
    a, b = S("nv_forty")                       # fast-forward 03:08 -> 03:46:58
    c0, c1 = 3 * 3600 + 8 * 60 + 40, 3 * 3600 + 46 * 60 + 58
    stamp(a, b, c0, step_s=1 / 15, rate=(c1 - c0) / max(0.1, b - a))
    ff = txt(">> x64", 0.05, wht, (0.0, 0.3, 0), align="CENTER")
    K.show(ff, [(a, b)])
    a, b = S("nv_end")
    endt = txt("END OF RECORDING", 0.05, wht, (0.0, 0.25, 0), align="CENTER")
    K.show(endt, [(a + 0.35, b)])


# ---------------------------------------------------------------- cameras
def upd():
    bpy.context.view_layer.update()


def cat_points(frame):
    sc = bpy.context.scene
    sc.frame_set(frame)
    upd()
    eyes = OBJ["cat_eyes"]
    em = sum((o.matrix_world @ (sum((V(c) for c in o.bound_box), V()) / 8) for o in eyes), V()) / max(1, len(eyes))
    root = OBJ["cat_root"]
    fwd = (root.matrix_world.to_3x3() @ V((0, 1, 0)))
    fwd.z = 0
    return em, fwd.normalized()


def man_head(ch, frame, tail=False):
    bpy.context.scene.frame_set(frame)
    upd()
    return K.bone_world(ch["arm"], "head", tail=tail)


def cameras(A):
    def sh(n):
        return S(n)

    a, b = sh("eye")
    em, fw = cat_points(F(a) + 2)
    side = V((-fw.y, fw.x, 0))
    K.cam_shot("eye", a, b, [(0.0, em + fw * 0.34 + side * 0.02 + V((0, 0, 0.01)), em + V((0, 0, -0.004))),
                             (1.0, em + fw * 0.25 + side * 0.014 + V((0, 0, 0.008)), em + V((0, 0, -0.004)))],
               lens=(100, 100), fstop=11.0, focus=em)
    a, b = sh("wide")
    em, fw = cat_points(F(a) + 2)
    K.cam_shot("wide", a, b, [(0.0, V((0.62, 1.02, 0.36)), em), (1.0, V((0.5, 0.95, 0.38)), em)],
               lens=(24, 24), fstop=4.0, focus=em)
    a, b = sh("clock")
    ck = V((-0.43, 1.868, 0.6))
    K.cam_shot("clock", a, b, [(0.0, V((-0.29, 1.34, 0.7)), ck), (1.0, V((-0.32, 1.46, 0.68)), ck)],
               lens=(65, 65), fstop=2.8, focus=ck)
    a, b = sh("nothim")
    hd = man_head(A, F(a) + 2)
    aim = hd.lerp(V((-1.1, 0.5, 0.8)), 0.35)
    K.cam_shot("nothim", a, b, [(0.0, V((-1.22, -0.42, 0.92)), aim), (1.0, V((-1.2, -0.36, 0.92)), aim)],
               lens=(26, 26), fstop=4.0, focus=hd)
    a, b = sh("door")
    dg = V((2.12, -0.95, 1.05))
    K.cam_shot("door", a, b, [(0.0, V((-0.3, 0.55, 1.15)), dg), (1.0, V((-0.3, 0.38, 1.15)), dg)],
               lens=(35, 35), fstop=4.0, focus=dg)
    a, b = sh("corner")
    cn = V((2.2, 2.2, 1.05))
    K.cam_shot("corner", a, b, [(0.0, V((0.2, 0.05, 1.3)), cn), (1.0, V((0.62, 0.48, 1.26)), cn)],
               lens=(35, 35), fstop=5.6, focus=cn)
    a, b = sh("setup")
    dv = V((-1.06, -1.98, 1.2))
    K.cam_shot("setup", a, b, [(0.0, V((0.38, -1.18, 1.45)), dv), (1.0, V((0.24, -1.24, 1.42)), dv)],
               lens=(40, 40), fstop=2.8, focus=dv)
    a, b = sh("morning")
    hd = man_head(A, F(a) + 2)
    K.cam_shot("morning", a, b, [(0.0, V((0.85, 0.15, 1.18)), hd + V((0, 0, -0.25))),
                                 (1.0, V((0.78, 0.25, 1.15)), hd + V((0, 0, -0.25)))],
               lens=(40, 40), fstop=4.0, focus=hd)
    for n, aim, lens in (("nv_sit", V((-1.35, 1.3, 0.85)), (26, 26)), ("nv_stand", V((0.15, 1.35, 0.95)), (18, 21)),
                         ("nv_forty", V((0.15, 1.35, 0.95)), (21, 21)), ("nv_back", V((-0.35, 1.1, 0.95)), (26, 26)),
                         ("nv_twist", V((-0.1, 1.48, 0.9)), (18, 19)), ("nv_end", V((-0.1, 1.48, 0.9)), (18, 18))):
        a, b = sh(n)
        K.cam_shot(n, a, b, [(0.0, NVCAM, aim), (1.0, NVCAM, aim)], lens=lens, fstop=16.0, focus=V((0.2, 1.2, 0.9)),
                   extend=0.0)
    for n, d0, d1 in (("relief", 1.15, 1.05), ("fear", 1.1, 0.9)):
        a, b = sh(n)
        man_head(A, F(a) + 2)
        eyes = (K.bone_world(A["arm"], "eye.L") + K.bone_world(A["arm"], "eye.R")) / 2
        aim_pt = eyes + V((0, 0, -0.12))
        K.cam_shot(n, a, b, [(0.0, eyes + V((d0, 0.03, -0.06)), aim_pt), (1.0, eyes + V((d1, 0.02, -0.05)), aim_pt)],
                   lens=(50, 50), fstop=2.8, focus=eyes)
    a, b = sh("lastnight")
    em, fw = cat_points(F(a) + 2)
    K.cam_shot("lastnight", a, b, [(0.0, V((0.95, -0.55, 1.55)), V((-1.2, 1.0, 0.75))),
                                   (1.0, V((0.78, -0.38, 1.5)), V((-1.22, 1.02, 0.75)))],
               lens=(24, 24), fstop=5.6, focus=em)
    a, b = sh("bed")
    em, fw = cat_points(F(a) + 2)
    K.cam_shot("bed", a, b, [(0.0, V((-1.22, 1.05, 0.86)), em), (1.0, V((-1.31, 1.6, 0.87)), em)],
               lens=(35, 35), fstop=2.8, focus=em)


# ---------------------------------------------------------------- build
def build(profile, fps, live=False, words=None, scene_name="CORNER"):
    if live:
        old = bpy.data.scenes.get(scene_name)
        if old:
            for o in list(old.objects):
                if len(o.users_scene) <= 1:
                    bpy.data.objects.remove(o, do_unlink=True)
            bpy.data.scenes.remove(old)
        for s in [s for s in bpy.data.scenes if s.name.startswith("CAP.")]:
            bpy.data.scenes.remove(s)
        sys.modules.pop("realcat", None)
        sc = bpy.data.scenes.new(scene_name)
        bpy.context.window.scene = sc
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene
    K._MC.clear()
    K.G["shots"].clear()
    K.G["font"] = K.font()
    OBJ.clear()
    proj = json.load(open(os.path.join(HERE, "project.json"), encoding="utf-8"))
    W = tl.load(HERE, words)
    D = float(proj["duration_s"])
    G_S.clear()
    G_S.update(tl.shot_times(proj, W))
    K.scene_setup(sc, fps, D)
    sc.view_settings.exposure = 0.7
    world(sc)
    room()
    furniture()
    lights()
    A = load_man("A")
    B = load_man("B")
    animate_man_a(A, D)
    place(B["piv"], [(1, V((STAND_CORNER[0], STAND_CORNER[1], B["hip"])), (0, 0, STAND_CORNER[2]))])
    K.pose_reset(B["arm"])
    p_stand_wall(B["arm"])
    K.pose_key(B["arm"], 1)
    K.show(B["piv"], [S("nv_twist"), S("nv_end")])
    K.show(OBJ["lump_full"], [S(n) for n in G_S if n not in ("setup", "morning", "relief", "fear", "nv_sit",
                                                                "nv_stand", "nv_forty", "nv_back")])
    K.show(OBJ["lump_legs"], [S("nv_sit")])
    attach_phone(A)
    shoes = K.mesh_of(A, "shoes")
    if shoes:   # nobody sleeps in shoes: hidden whenever he is in bed
        pass   # shoes stay on: the MPFB body has no modelled feet under them (user: legs/feet must be visible)
    for body, names in (("3:07", ("eye", "wide", "clock", "nothim", "door", "corner", "lastnight", "bed") + NV_SHOTS),
                        ("7:14", MORNING), ("11:52", ("setup",))):
        K.show(OBJ["clock_txt"][body], [S(n) for n in names])
    root, head, tail, eyes, parts = cat()
    OBJ["cat_root"], OBJ["cat_eyes"] = root, eyes
    animate_cat(root, tail, D)
    key_looks()
    cameras(A)
    cap = K.captions_ref(sc, W, D, proj.get("hook_text", ""), (), 3.0)
    hud(cap)
    compositor(sc, cap)
    sc.frame_set(1)
    print(f"BUILD_OK objects={len(bpy.data.objects)} frames={sc.frame_end} D={D} shots={len(K.G['shots'])}")
    return sc
