#!/usr/bin/env python3
"""
KDP tip 03 — "نیش یعنی چه؟" — 4-slide carousel in Dari (RTL).

Everything (logo, characters, book, target, arrows, light, paper plane) is drawn
here in code with Pillow + NumPy. Layout is designed on a 1080x1920 base grid and
rendered at any scale:  scale 2  ->  2160x3840 (4K, 9:16).

usage:
  python carousel.py final  [outdir]      # 4 PNGs at 2160x3840
  python carousel.py post   [outdir]      # 4 PNGs at 2160x2700 (Instagram post 4:5)
  python carousel.py board  [outdir]      # storyboard sheet (preview scale)
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(HERE, "fonts")
BW, BH = 1080, 1920          # design grid
M = 90                       # outer margin
XR = BW - M                  # right text edge (RTL start)

# palette (from the brand sheet)
NAVY = (11, 31, 68)
BLUE = (0, 102, 255)
GOLD = (244, 180, 0)
WHITE = (255, 255, 255)
CHAR = (26, 26, 26)
SLATE = (107, 114, 128)
TEAL = (14, 116, 144)
GREEN = (34, 197, 94)

BRAND_FA = "افغان بیزنس اکادمی"
BRAND_EN = "AFGHAN BUSINESS ACADEMY"
FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


class Ctx:
    S = 1.0
    W = BW
    H = BH
    BH = BH


C = Ctx()


def set_scale(s, bh=BH):
    C.S = s
    C.BH = bh
    C.W = int(round(BW * s))
    C.H = int(round(bh * s))
    _grid_cache.clear()
    _font_cache.clear()


def P(v):
    return v * C.S


# ----------------------------------------------------------------------------
# basic helpers
# ----------------------------------------------------------------------------
_font_cache = {}


def F(weight, size):
    key = (weight, max(1, int(round(P(size)))))
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(
            os.path.join(FONT_DIR, f"Vazirmatn-{weight}.ttf"), key[1])
    return _font_cache[key]


_grid_cache = {}


def grid():
    if "g" not in _grid_cache:
        ys, xs = np.mgrid[0:C.H, 0:C.W].astype(np.float32)
        _grid_cache["g"] = ((xs + 0.5) / C.S, (ys + 0.5) / C.S)
    return _grid_cache["g"]


def col(c):
    return np.array(c, np.float32)


def mix(c1, c2, t):
    t = np.asarray(t, np.float32)[..., None]
    return col(c1) * (1 - t) + col(c2) * t


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def to_img(rgb, alpha=None):
    rgb = np.clip(rgb, 0, 255).astype(np.uint8)
    if alpha is None:
        a = np.full(rgb.shape[:2], 255, np.uint8)
    else:
        a = np.clip(np.asarray(alpha) * 255, 0, 255).astype(np.uint8)
    return Image.fromarray(np.dstack([rgb, a]), "RGBA")


def rot(pts, cx, cy, deg):
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    return [(cx + (x - cx) * ca - (y - cy) * sa, cy + (x - cx) * sa + (y - cy) * ca) for x, y in pts]


def bezier(p0, p1, p2, p3, n=80):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))
    return out


class Box:
    """A pixel region of the canvas, given in base units, for local drawing."""

    def __init__(self, x0, y0, x1, y1, pad=6):
        self.x0 = max(0, int(math.floor(P(x0))) - pad)
        self.y0 = max(0, int(math.floor(P(y0))) - pad)
        self.x1 = min(C.W, int(math.ceil(P(x1))) + pad)
        self.y1 = min(C.H, int(math.ceil(P(y1))) + pad)
        self.w = max(1, self.x1 - self.x0)
        self.h = max(1, self.y1 - self.y0)

    @staticmethod
    def around(pts, pad_base=0, pad=6):
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        return Box(min(xs) - pad_base, min(ys) - pad_base, max(xs) + pad_base, max(ys) + pad_base, pad)

    def grid(self):
        ys, xs = np.mgrid[self.y0:self.y0 + self.h, self.x0:self.x0 + self.w].astype(np.float32)
        return (xs + 0.5) / C.S, (ys + 0.5) / C.S

    def mask(self, fn, ss=4):
        m = Image.new("L", (self.w * ss, self.h * ss), 0)
        d = ImageDraw.Draw(m)

        def T(x, y):
            return ((x * C.S - self.x0) * ss, (y * C.S - self.y0) * ss)

        fn(d, T, C.S * ss)
        return np.asarray(m.reduce(ss), np.float32) / 255.0

    def put(self, canvas, rgb, alpha):
        if self.x1 <= self.x0 or self.y1 <= self.y0:
            return
        canvas.alpha_composite(to_img(rgb, alpha), (self.x0, self.y0))


def poly_fn(pts):
    return lambda d, T, k: d.polygon([T(*p) for p in pts], fill=255)


def ellipse_fn(cx, cy, rx, ry):
    def f(d, T, k):
        a = T(cx - rx, cy - ry)
        b = T(cx + rx, cy + ry)
        d.ellipse([a, b], fill=255)
    return f


def rrect_fn(x0, y0, x1, y1, r):
    def f(d, T, k):
        d.rounded_rectangle([T(x0, y0), T(x1, y1)], radius=r * k, fill=255)
    return f


def blur_arr(a, radius_base):
    r = P(radius_base)
    if r < 0.3:
        return a
    im = Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8), "L")
    return np.asarray(im.filter(ImageFilter.GaussianBlur(r)), np.float32) / 255.0


def flat(canvas, box, mask, color, opacity=1.0):
    rgb = np.broadcast_to(col(color), (box.h, box.w, 3))
    box.put(canvas, rgb, mask * opacity)


def soft_shape(canvas, box, fn, color, opacity, blur, ss=2):
    m = blur_arr(box.mask(fn, ss), blur)
    flat(canvas, box, m, color, opacity)


def glow(canvas, cx, cy, r, color, strength, ry=None, power=2.0):
    ry = ry or r
    b = Box(cx - r, cy - ry, cx + r, cy + ry, pad=0)
    X, Y = b.grid()
    d = np.sqrt(((X - cx) / r) ** 2 + ((Y - cy) / ry) ** 2)
    a = np.clip(1 - d, 0, 1) ** power * strength
    flat(canvas, b, a, color, 1.0)


# ----------------------------------------------------------------------------
# lighting
# ----------------------------------------------------------------------------
LIGHT = np.array([-0.55, -0.6, 0.58], np.float32)
LIGHT /= np.linalg.norm(LIGHT)


def shade(nx, ny, nz, base, amb=0.34, spec=0.5, shin=28, rim=None, rim_s=0.55, light=LIGHT):
    n = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    nx, ny, nz = nx / n, ny / n, nz / n
    diff = np.clip(nx * light[0] + ny * light[1] + nz * light[2], 0, 1)
    h = light + np.array([0, 0, 1], np.float32)
    h /= np.linalg.norm(h)
    sp = np.clip(nx * h[0] + ny * h[1] + nz * h[2], 0, 1) ** shin
    c = col(base) * (amb + (1 - amb) * diff)[..., None] + 255 * spec * sp[..., None]
    if rim is not None:
        r = (np.clip(1 - nz, 0, 1) ** 2.2 * rim_s)[..., None]
        c = c + col(rim) * r
    return c


def lathe_normals(mask, box, dome=None):
    """Normals for a shape symmetric about a vertical axis, from row extents.
    dome = (y_top, y_end, rmax): rows above y_end bend upwards like a dome."""
    on = mask > 0.5
    rows = on.any(1)
    w = mask.shape[1]
    left = np.where(rows, np.argmax(on, 1), 0).astype(np.float32)
    right = np.where(rows, w - 1 - np.argmax(on[:, ::-1], 1), 1).astype(np.float32)
    mid = (left + right) / 2
    half = np.maximum((right - left) / 2, 1)
    idx = np.arange(w, dtype=np.float32)
    u = np.clip((idx[None, :] - mid[:, None]) / half[:, None], -1, 1)
    nx = u
    nz = np.sqrt(np.clip(1 - u * u, 0, 1))
    ny = np.zeros_like(u)
    if dome is not None:
        X, Y = box.grid()
        y_top, y_end, rmax = dome
        rr = np.clip(half / P(rmax), 0, 1)
        up = np.sqrt(np.clip(1 - rr * rr, 0, 1))[:, None] * (Y < y_end)
        ny = -up
        k = np.sqrt(np.clip(1 - up * up, 0, 1))
        nx, nz = nx * k, nz * k
    return nx, ny, nz


# ----------------------------------------------------------------------------
# elements
# ----------------------------------------------------------------------------
def contact_shadow(canvas, cx, cy, rx, ry, opacity=0.45, color=(0, 0, 0), stretch=1.0):
    b = Box(cx - rx * 2.2, cy - ry * 3, cx + rx * 2.2 * stretch, cy + ry * 3)
    soft_shape(canvas, b, ellipse_fn(cx + rx * 0.25 * stretch, cy, rx * 1.15 * stretch, ry), color, opacity * 0.6, ry * 1.4)
    soft_shape(canvas, b, ellipse_fn(cx, cy, rx * 0.95, ry * 0.55), color, opacity, ry * 0.35)


def sphere(canvas, cx, cy, r, base, **kw):
    b = Box(cx - r, cy - r, cx + r, cy + r)
    m = b.mask(ellipse_fn(cx, cy, r, r))
    X, Y = b.grid()
    nx = (X - cx) / r
    ny = (Y - cy) / r
    nz = np.sqrt(np.clip(1 - nx * nx - ny * ny, 0, 1))
    b.put(canvas, shade(nx, ny, nz, base, **kw), m)


def pawn(canvas, cx, by, h, base, rim=None, rim_s=0.55, shadow=0.5, shadow_col=(0, 0, 0), amb=0.32, spec=0.45):
    """A clean 3D peg-person: sphere head + rounded-shoulder body."""
    hr = 0.19 * h
    hcy = by - h + hr
    yb0 = hcy + hr + 0.025 * h
    br = 0.29 * h
    ds = 0.17 * h
    ery = 0.06 * h
    if shadow:
        contact_shadow(canvas, cx, by, br * 1.05, ery * 1.1, shadow, shadow_col, 1.35)
    # body profile
    side = []
    n = 40
    for i in range(n + 1):
        y = yb0 + (by - yb0) * i / n
        if y < yb0 + ds:
            t = (yb0 + ds - y) / ds
            r = br * math.sqrt(max(0.0, 1 - t * t))
        else:
            r = br + (y - yb0 - ds) * 0.07
        side.append((r, y))
    rbot = side[-1][0]
    right = [(cx + r, y) for r, y in side]
    arc = [(cx + rbot * math.cos(a), by + ery * math.sin(a)) for a in np.linspace(0, math.pi, 30)]
    left = [(cx - r, y) for r, y in reversed(side)]
    pts = right + arc[1:-1] + left
    b = Box.around(pts, 2)
    m = b.mask(poly_fn(pts))
    nx, ny, nz = lathe_normals(m, b, dome=(yb0, yb0 + ds, br))
    c = shade(nx, ny, nz, base, amb=amb, spec=spec, rim=rim, rim_s=rim_s)
    X, Y = b.grid()
    c *= (1 - 0.18 * smooth((Y - (by - 0.25 * h)) / (0.25 * h)))[..., None]   # occlusion near floor
    b.put(canvas, c, m)
    # neck shadow on shoulders
    b2 = Box(cx - hr, yb0 - hr * 0.3, cx + hr, yb0 + hr * 0.6)
    soft_shape(canvas, b2, ellipse_fn(cx + hr * 0.1, yb0 + hr * 0.12, hr * 0.62, hr * 0.2), (0, 0, 0), 0.35, hr * 0.18)
    sphere(canvas, cx, hcy, hr, base, amb=amb, spec=spec + 0.1, rim=rim, rim_s=rim_s)


def coeffs(dst, src):
    A, B = [], []
    for (x, y), (u, v) in zip(dst, src):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        B.append(u)
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        B.append(v)
    return np.linalg.solve(np.array(A, float), np.array(B, float))


def warp(canvas, img, quad, ss=3):
    """Map a flat RGBA image onto a quad (TL, TR, BR, BL) in base units."""
    b = Box.around(quad, 1, pad=2)
    dst = [((x * C.S - b.x0) * ss, (y * C.S - b.y0) * ss) for x, y in quad]
    fw, fh = img.size
    src = [(0, 0), (fw, 0), (fw, fh), (0, fh)]
    out = img.transform((b.w * ss, b.h * ss), Image.PERSPECTIVE, tuple(coeffs(dst, src)),
                        Image.BICUBIC, fillcolor=(0, 0, 0, 0))
    canvas.alpha_composite(out.reduce(ss), (b.x0, b.y0))


def flat_grad(w, h, c1, c2, angle=35, sheen=0.0):
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    a = math.radians(angle)
    t = (xs / w * math.cos(a) + ys / h * math.sin(a)) / (abs(math.cos(a)) + abs(math.sin(a)))
    rgb = mix(c1, c2, smooth(t))
    if sheen:
        band = np.exp(-((t - 0.32) / 0.07) ** 2) * sheen
        rgb = rgb + 255 * band[..., None]
    return rgb


def logo_mark_draw(d, T, k, x, y, s, fill):
    """Mark: an 'A' whose crossbar is a rising arrow, with growth bars inside."""
    lw = 0.11 * s * k
    d.line([T(x + 0.12 * s, y + 0.92 * s), T(x + 0.5 * s, y + 0.10 * s), T(x + 0.88 * s, y + 0.92 * s)],
           fill=fill, width=int(lw), joint="curve")
    for i, (bx, bh) in enumerate([(0.36, 0.16), (0.47, 0.25), (0.58, 0.34)]):
        d.rectangle([T(x + bx * s, y + (0.92 - bh) * s), T(x + (bx + 0.075) * s, y + 0.92 * s)], fill=fill)
    d.line([T(x + 0.05 * s, y + 0.74 * s), T(x + 0.42 * s, y + 0.52 * s), T(x + 0.55 * s, y + 0.60 * s),
            T(x + 0.86 * s, y + 0.36 * s)], fill=fill, width=int(0.07 * s * k), joint="curve")
    ax, ay = x + 0.95 * s, y + 0.29 * s
    d.polygon([T(ax, ay), T(ax - 0.21 * s, ay + 0.03 * s), T(ax - 0.06 * s, ay + 0.18 * s)], fill=fill)


def logo(canvas, dark_text=False):
    s = 66
    x1 = XR
    x0 = x1 - s
    y0 = 92
    b = Box(x0, y0, x1, y0 + s)
    m = b.mask(rrect_fn(x0, y0, x1, y0 + s, 16))
    X, Y = b.grid()
    b.put(canvas, mix((18, 44, 96), NAVY, smooth((Y - y0) / s)), m)
    ring = m - b.mask(rrect_fn(x0 + 2.2, y0 + 2.2, x1 - 2.2, y0 + s - 2.2, 14))
    flat(canvas, b, np.clip(ring, 0, 1), GOLD, 0.85)
    mk = b.mask(lambda d, T, k: logo_mark_draw(d, T, k, x0 + 13, y0 + 12, s - 26, 255))
    b.put(canvas, mix((255, 214, 102), (214, 150, 0), smooth((Y - y0) / s)), mk)
    tc = NAVY if dark_text else WHITE
    text(canvas, BRAND_FA, x0 - 18, y0 + 36, "Bold", 30, tc)
    text(canvas, BRAND_EN, x0 - 18, y0 + 60, "Medium", 13.5, GOLD if not dark_text else (190, 135, 0), opacity=0.95)


def tag(canvas, label, dark=False):
    f = F("Medium", 24)
    w = text_width(label, f) / C.S
    x0, y0, h = M, 100, 48
    x1 = x0 + w + 44
    b = Box(x0, y0, x1, y0 + h)
    outer = b.mask(rrect_fn(x0, y0, x1, y0 + h, h / 2))
    inner = b.mask(rrect_fn(x0 + 2, y0 + 2, x1 - 2, y0 + h - 2, h / 2 - 2))
    gc = (200, 140, 0) if dark else GOLD
    flat(canvas, b, inner, gc, 0.10)
    flat(canvas, b, np.clip(outer - inner, 0, 1), gc, 0.9)
    text(canvas, label, x1 - 22, y0 + 33, "Medium", 24, gc)


# ----------------------------------------------------------------------------
# text
# ----------------------------------------------------------------------------
def _dir(s):
    return "ltr" if all(ord(ch) < 128 for ch in s) else "rtl"


def text_width(s, f):
    d = ImageDraw.Draw(Image.new("L", (1, 1)))
    b = d.textbbox((0, 0), s, font=f, anchor="ls", direction=_dir(s), language="fa")
    return b[2] - b[0]


def text(canvas, s, x, y, weight, size, color, anchor="rs", opacity=1.0, shadow=0.0, shadow_blur=14,
         max_w=None):
    """Draw a single-colour line. (x, y) in base units; default anchor = right/baseline."""
    while max_w and text_width(s, F(weight, size)) > P(max_w) and size > 8:
        size *= 0.97
    f = F(weight, size)
    d0 = ImageDraw.Draw(Image.new("L", (1, 1)))
    kw = dict(font=f, anchor=anchor, direction=_dir(s), language="fa")
    bb = d0.textbbox((P(x), P(y)), s, **kw)
    pad = int(P(shadow_blur) * 3) + 4
    bx0, by0 = int(bb[0]) - pad, int(bb[1]) - pad
    w, h = int(bb[2] - bb[0]) + 2 * pad, int(bb[3] - bb[1]) + 2 * pad
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).text((P(x) - bx0, P(y) - by0), s, fill=255, **kw)
    if shadow:
        sh = m.filter(ImageFilter.GaussianBlur(P(shadow_blur)))
        lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        lay.putalpha(sh.point(lambda v: int(v * shadow)))
        canvas.alpha_composite(lay, (bx0, by0 + int(P(6)))) if bx0 >= 0 and by0 >= 0 else _paste_clip(canvas, lay, bx0, by0 + int(P(6)))
    lay = Image.new("RGBA", (w, h), tuple(color) + (0,))
    lay.putalpha(m.point(lambda v: int(v * opacity)))
    _paste_clip(canvas, lay, bx0, by0)
    return size


def _paste_clip(canvas, lay, x, y):
    cx0, cy0 = max(0, -x), max(0, -y)
    if cx0 or cy0:
        lay = lay.crop((cx0, cy0, lay.width, lay.height))
    canvas.alpha_composite(lay, (max(0, x), max(0, y)))


def runs(canvas, parts, x, y, weight, size, opacity=1.0, shadow=0.0, max_w=None):
    """Right-to-left word runs with their own colours, e.g. [("برای", WHITE), ("هیچ‌کس", GOLD)]."""
    full = " ".join(p[0] for p in parts)
    while max_w and text_width(full, F(weight, size)) > P(max_w) and size > 8:
        size *= 0.97
    f = F(weight, size)
    sp = text_width("ا ا", f) - text_width("اا", f)
    cx = x
    for s, c in parts:
        text(canvas, s, cx, y, weight, size, c, opacity=opacity, shadow=shadow)
        cx -= (text_width(s, f) + sp) / C.S
    return size


def footer(canvas, idx, dark=False, hint=True):
    y = C.BH - 90
    on = NAVY if dark else GOLD
    off = NAVY if dark else WHITE
    x = XR
    for i in range(4):
        w = 54 if i == idx else 14
        b = Box(x - w, y - 7, x, y + 7)
        flat(canvas, b, b.mask(rrect_fn(x - w, y - 7, x, y + 7, 7)), on if i == idx else off,
             1.0 if i == idx else 0.28)
        x -= w + 12
    if hint:
        c = NAVY if dark else WHITE
        text(canvas, "ورق بزنید", M + 58, y + 10, "Medium", 28, c, anchor="ls", opacity=0.75)
        for j, a in enumerate([0.9, 0.5]):
            bx = M + 40 - j * 22   # chevrons pointing right (next slide)
            pts = [(bx - 22 + 44, y), (bx - 22 + 30, y - 13), (bx - 22 + 24, y - 8), (bx - 22 + 34, y), (bx - 22 + 24, y + 8), (bx - 22 + 30, y + 13)]
            pts = [(px - 30, py) for px, py in pts]
            b = Box.around(pts)
            flat(canvas, b, b.mask(poly_fn(pts)), GOLD if not dark else BLUE, a)


def finish(canvas, vignette=0.35, grain=3.0, seed=0):
    X, Y = grid()
    d = np.sqrt(((X - BW / 2) / (BW * 0.75)) ** 2 + ((Y - C.BH / 2) / (C.BH * 0.62)) ** 2)
    v = 1 - vignette * smooth((d - 0.55) / 0.6)
    arr = np.asarray(canvas.convert("RGB"), np.float32) * v[..., None]
    rng = np.random.default_rng(seed)
    arr += rng.normal(0, grain, (C.H, C.W, 1)).astype(np.float32)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def bg_vertical(c1, c2, c3=None):
    X, Y = grid()
    t = Y / C.BH
    if c3 is None:
        rgb = mix(c1, c2, smooth(t))
    else:
        rgb = np.where((t < 0.5)[..., None], mix(c1, c2, smooth(t * 2)), mix(c2, c3, smooth(t * 2 - 1)))
    return to_img(rgb)


def ghost(canvas, s, x, y, size, color=WHITE, opacity=0.045):
    text(canvas, s, x, y, "Black", size, color, anchor="ms", opacity=opacity)


# ----------------------------------------------------------------------------
# props
# ----------------------------------------------------------------------------
def cover_art(kind, w, h):
    """Flat cover image (pixels). Persian book: spine on the right."""
    if kind == "gold":
        rgb = flat_grad(w, h, (255, 216, 92), (196, 132, 0), 40, sheen=0.16)
        ink = (120, 78, 0)
        line = (255, 236, 170)
    else:
        rgb = flat_grad(w, h, (26, 64, 140), (8, 22, 52), 40, sheen=0.10)
        ink = GOLD
        line = GOLD
    img = to_img(rgb)
    d = ImageDraw.Draw(img, "RGBA")
    sw = int(w * 0.09)
    d.rectangle([w - sw, 0, w, h], fill=(0, 0, 0, 46))
    for fy in (0.12, 0.88):
        d.rectangle([w - sw, int(h * fy) - 3, w, int(h * fy) + 3], fill=line + (140,))
    pad = int(w * 0.08)
    d.rectangle([pad, pad, w - sw - pad, h - pad], outline=line + (150,), width=max(2, w // 160))
    # emblem
    s = w * 0.36
    ex, ey = (w - sw) / 2 - s / 2, h * 0.22
    logo_mark_draw(d, lambda x, y: (x, y), 1, ex, ey, s, ink + (235,))
    ft = ImageFont.truetype(os.path.join(FONT_DIR, "Vazirmatn-Black.ttf"), int(w * 0.2))
    d.text(((w - sw) / 2, h * 0.70), "KDP", font=ft, fill=ink + (235,), anchor="ms")
    for i, lw in enumerate([0.46, 0.32]):
        yy = h * (0.77 + i * 0.045)
        d.rounded_rectangle([(w - sw) / 2 - w * lw / 2, yy, (w - sw) / 2 + w * lw / 2, yy + h * 0.014],
                            radius=4, fill=ink + (150,))
    return img


def pages_art(w, h, vertical, tint=1.0):
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    base = col((246, 238, 220)) * tint
    t = xs / w if vertical else ys / h
    lines = 0.93 + 0.07 * np.sin(t * (w if vertical else h) * 0.9) ** 2
    rgb = base * lines[..., None] * (1 - 0.12 * t)[..., None]
    return to_img(rgb)


def book(canvas, cx, cy, w, h, d, kind="gold", tilt=-8, shadow=True):
    k = h * 0.035
    TL, TR, BR, BL = (cx - w / 2, cy - h / 2 + k), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2 - k * 0.6)
    off = (-d * 0.62, -d * 0.42)
    TLb, BLb, TRb = (TL[0] + off[0], TL[1] + off[1]), (BL[0] + off[0], BL[1] + off[1]), (TR[0] + off[0], TR[1] + off[1])
    pts = rot([TL, TR, BR, BL, TLb, BLb, TRb], cx, cy, tilt)
    TL, TR, BR, BL, TLb, BLb, TRb = pts
    if shadow:
        b = Box(cx - w * 1.2, cy, cx + w * 1.4, cy + h * 1.0)
        soft_shape(canvas, b, ellipse_fn(cx + w * 0.2, cy + h * 0.56, w * 0.75, h * 0.07), (0, 0, 0), 0.55, h * 0.06)
    edge = (150, 100, 0) if kind == "gold" else (6, 16, 38)
    # cover boards (thickness) behind pages
    for quad in ([TL, TLb, BLb, BL], [TLb, TRb, TR, TL]):
        b = Box.around(quad)
        flat(canvas, b, b.mask(poly_fn(quad)), edge, 1.0)

    def inset(q, a):
        cxq = sum(p[0] for p in q) / 4
        cyq = sum(p[1] for p in q) / 4
        return [(cxq + (p[0] - cxq) * a, cyq + (p[1] - cyq) * (a + (1 - a) * 0.3)) for p in q]

    side = [TL, TLb, BLb, BL]
    pw = max(8, int(P(d) * 2))
    ph = max(8, int(P(h) * 1.5))
    warp(canvas, pages_art(pw, ph, True, 1.0), inset(side, 0.94))
    top = [TLb, TRb, TR, TL]
    warp(canvas, pages_art(int(P(w) * 1.5), pw, False, 1.03), inset(top, 0.92))
    cw, ch = int(P(w) * 1.6), int(P(h) * 1.6)
    warp(canvas, cover_art(kind, cw, ch), [TL, TR, BR, BL])
    # edge highlight on the cover's front-left edge
    b = Box.around([TL, BL], 6)
    flat(canvas, b, b.mask(lambda dd, T, kk: dd.line([T(*TL), T(*BL)], fill=255, width=max(1, int(1.6 * kk)))),
         WHITE, 0.55)


def arrow(canvas, x, y, ang, L, scale=1.0, blur=0.0, opacity=1.0, color=WHITE, fletch=GOLD, trail=True):
    a = math.radians(ang)
    ux, uy = math.cos(a), math.sin(a)
    vx, vy = -uy, ux
    s = scale

    def p(t, n):
        return (x + ux * t + vx * n, y + uy * t + vy * n)

    hl = 34 * s
    shaft = [p(0, -3.2 * s), p(L - hl, -3.2 * s), p(L - hl, 3.2 * s), p(0, 3.2 * s)]
    head = [p(L, 0), p(L - hl, -13 * s), p(L - hl * 0.78, 0), p(L - hl, 13 * s)]
    fl = [p(4 * s, 0), p(-24 * s, -15 * s), p(-6 * s, -15 * s), p(26 * s, 0), p(-6 * s, 15 * s), p(-24 * s, 15 * s)]
    tr = [p(-26 * s, -2.5 * s), p(-26 * s - L * 1.1, 0), p(-26 * s, 2.5 * s)]
    allp = shaft + head + fl + (tr if trail else [])
    pad = blur * 3 + 4
    b = Box.around(allp, pad)
    X, Y = b.grid()
    tpos = (X - x) * ux + (Y - y) * uy
    if trail:
        mt = b.mask(poly_fn(tr), 3)
        fade = np.clip(1 + (tpos + 26 * s) / (L * 1.1), 0, 1)
        flat(canvas, b, blur_arr(mt * fade, 2 + blur), (170, 205, 255), 0.55 * opacity)
    mf = blur_arr(b.mask(poly_fn(fl), 3), blur)
    flat(canvas, b, mf, fletch, opacity)
    ms = blur_arr(b.mask(lambda d, T, k: (d.polygon([T(*q) for q in shaft], fill=255), d.polygon([T(*q) for q in head], fill=255)), 3), blur)
    n = (X - x) * vx + (Y - y) * vy
    shadeband = 1 - 0.28 * np.clip(n / (8 * s), -1, 1)
    rgb = col(color) * shadeband[..., None]
    rgb = np.where((tpos > L - hl)[..., None], rgb * 0.92 + col((210, 225, 245)) * 0.08, rgb)
    b.put(canvas, rgb, ms * opacity)


def target(canvas, cx, cy, r, tilt=18):
    n = int(P(r) * 4)
    ys, xs = np.mgrid[0:n, 0:n].astype(np.float32)
    rr = np.sqrt((xs - n / 2) ** 2 + (ys - n / 2) ** 2) / (n / 2)
    band = np.floor(rr * 5).astype(int)
    pal = np.array([GOLD, BLUE, WHITE, BLUE, WHITE, WHITE], np.float32)
    rgb = pal[np.clip(band, 0, 5)]
    rgb = rgb * (1 - 0.18 * ((xs + ys) / (2 * n)))[..., None]
    alpha = np.clip((1 - rr) * n / 3, 0, 1)
    img = to_img(rgb, alpha)
    q = [(cx - r * 0.82, cy - r), (cx + r * 0.82, cy - r * 0.86), (cx + r * 0.82, cy + r * 0.86), (cx - r * 0.82, cy + r)]
    q = rot(q, cx, cy, tilt)
    # thickness
    th = [(px + 12, py + 8) for px, py in q]
    b = Box.around(q + th, 30)
    soft_shape(canvas, b, poly_fn([(px + 26, py + 26) for px, py in q]), (0, 0, 0), 0.35, 16)
    dark = to_img(np.full((n, n, 3), (150, 160, 180), np.float32), alpha)
    warp(canvas, dark, th)
    warp(canvas, img, q)


def pedestal(canvas, cx, top, bot, r, base=(232, 238, 248), rim=None):
    ry = r * 0.26
    contact_shadow(canvas, cx, bot, r * 1.1, ry * 1.1, 0.6, (0, 0, 0), 1.3)
    pts = [(cx + r, top)] + [(cx + r * math.cos(a), bot + ry * math.sin(a)) for a in np.linspace(0, math.pi, 40)] + [(cx - r, top)]
    b = Box.around(pts, 2)
    m = b.mask(poly_fn(pts))
    nx, ny, nz = lathe_normals(m, b)
    b.put(canvas, shade(nx, ny, nz, base, amb=0.22, spec=0.35, rim=rim, rim_s=0.45), m)
    b2 = Box(cx - r, top - ry, cx + r, top + ry)
    mt = b2.mask(ellipse_fn(cx, top, r, ry))
    X, Y = b2.grid()
    b2.put(canvas, mix((255, 255, 255), (214, 224, 240), smooth((X - cx + r) / (2 * r))), mt)


def beam(canvas, apex, tgt, w_top, w_bot, color, a_top, a_bot, soft=0.35):
    X, Y = grid()
    ax, ay = apex
    tx, ty = tgt
    L = math.hypot(tx - ax, ty - ay)
    ux, uy = (tx - ax) / L, (ty - ay) / L
    t = ((X - ax) * ux + (Y - ay) * uy) / L
    s = np.abs((X - ax) * -uy + (Y - ay) * ux)
    hw = w_top + (w_bot - w_top) * np.clip(t, 0, 1)
    edge = np.clip((1 - s / hw) / soft, 0, 1)
    a = smooth(edge) * (a_top + (a_bot - a_top) * np.clip(t, 0, 1)) * (t > 0) * np.clip((1.08 - t) / 0.08, 0, 1)
    canvas.alpha_composite(to_img(np.broadcast_to(col(color), (C.H, C.W, 3)).copy(), a))


def plane(canvas, x, y, size, ang):
    """Origami paper plane, gold. (x, y) = tail centre, nose points along ang."""
    a = math.radians(ang)
    ux, uy = math.cos(a), math.sin(a)
    vx, vy = -uy, ux

    def p(t, n):
        return (x + (ux * t + vx * n) * size, y + (uy * t + vy * n) * size)

    N = p(1.0, 0)
    LW = p(0.0, -0.46)
    Cn = p(0.12, 0.02)
    RW = p(0.16, 0.30)
    K = p(0.18, 0.17)
    Kb = p(0.04, 0.24)
    # shadow
    sh = [(px + 30, py + 70) for px, py in (N, LW, Cn, RW)]
    b = Box.around(sh, 60)
    soft_shape(canvas, b, poly_fn(sh), (0, 0, 20), 0.35, 26)
    facets = [
        ([N, Cn, RW], ((224, 160, 0), (190, 128, 0))),       # far wing
        ([N, K, Kb, Cn], ((150, 98, 0), (110, 70, 0))),      # keel
        ([N, LW, Cn], ((255, 230, 140), (240, 178, 0))),     # near wing (lit)
    ]
    for pts, (c1, c2) in facets:
        b = Box.around(pts)
        m = b.mask(poly_fn(pts))
        X, Y = b.grid()
        t = ((X - N[0]) * -ux + (Y - N[1]) * -uy) / size
        b.put(canvas, mix(c1, c2, smooth(t)), m)
    for e in ([N, Cn], [N, LW]):
        b = Box.around(e, 4)
        flat(canvas, b, b.mask(lambda d, T, k: d.line([T(*e[0]), T(*e[1])], fill=255, width=max(1, int(2 * k)))),
             (255, 246, 210), 0.8)


def check_icon(d, T, k, cx, cy, s):
    d.line([T(cx - 0.45 * s, cy), T(cx - 0.12 * s, cy + 0.32 * s), T(cx + 0.48 * s, cy - 0.34 * s)],
           fill=255, width=int(0.16 * s * k), joint="curve")


def cross_icon(d, T, k, cx, cy, s):
    w = int(0.16 * s * k)
    d.line([T(cx - 0.36 * s, cy - 0.36 * s), T(cx + 0.36 * s, cy + 0.36 * s)], fill=255, width=w)
    d.line([T(cx + 0.36 * s, cy - 0.36 * s), T(cx - 0.36 * s, cy + 0.36 * s)], fill=255, width=w)


def cursor(canvas, x, y, s):
    pts = [(x, y), (x, y + 1.0 * s), (x + 0.26 * s, y + 0.76 * s), (x + 0.42 * s, y + 1.1 * s),
           (x + 0.56 * s, y + 1.04 * s), (x + 0.40 * s, y + 0.70 * s), (x + 0.74 * s, y + 0.70 * s)]
    b = Box.around(pts, 40)
    soft_shape(canvas, b, poly_fn([(px + 8, py + 14) for px, py in pts]), (0, 0, 0), 0.4, 8)
    big = [(x + (px - x) * 1.12 - 0.04 * s, y + (py - y) * 1.1 - 0.06 * s) for px, py in pts]
    flat(canvas, b, b.mask(poly_fn(big)), NAVY, 1)
    flat(canvas, b, b.mask(poly_fn(pts)), WHITE, 1)


# ----------------------------------------------------------------------------
# slides
# ----------------------------------------------------------------------------
TAG = "نکته KDP · ۰۳"


def slide1():
    cv = bg_vertical((9, 26, 60), NAVY, (6, 17, 40))
    glow(cv, 560, 1120, 760, BLUE, 0.55)
    glow(cv, 560, 1120, 380, (90, 160, 255), 0.35)
    glow(cv, 80, 120, 700, (30, 80, 190), 0.25)
    ghost(cv, "KDP", 540, 1330, 470)
    logo(cv)
    tag(cv, TAG)
    text(cv, "تازه‌کارهای KDP، توجه کنید!", XR, 300, "Medium", 46, WHITE, opacity=0.85)
    text(cv, "بزرگ‌ترین", XR, 480, "Black", 176, WHITE, shadow=0.35, max_w=900)
    text(cv, "اشتباه!", XR, 660, "Black", 176, GOLD, shadow=0.35, max_w=900)

    bx, by = 560, 1110
    rng = np.random.default_rng(7)
    arrows = []
    for i in range(22):
        ang = -180 + i * (360 / 22) + rng.uniform(-7, 7)
        # keep the upper-left lane clear: the target sits there and nothing hits it
        if -160 < ang < -105:
            continue
        dist = rng.uniform(250, 360)
        depth = rng.uniform(0, 1)
        arrows.append((depth, ang, dist))
    arrows.sort()
    far = [a for a in arrows if a[0] < 0.45]
    near = [a for a in arrows if a[0] >= 0.45]
    target(cv, 255, 820, 92)

    def fire(lst):
        for depth, ang, dist in lst:
            sc = 0.7 + depth * 0.55
            a = math.radians(ang)
            L = 120 + depth * 80
            # keep every arrow (tail trail to head) clear of the headline and the body text
            while dist > 200:
                x, y = bx + math.cos(a) * dist, by + math.sin(a) * dist * 1.05
                ys = [y - math.sin(a) * L * 0.6, y + math.sin(a) * L]
                if min(ys) > 730 and max(ys) < 1540:
                    break
                dist -= 15
                L *= 0.93
            else:
                continue
            arrow(cv, x, y, ang, L, sc, blur=(1 - depth) * 4.5, opacity=0.55 + depth * 0.45)

    fire(far)
    glow(cv, bx, by, 330, (255, 200, 60), 0.28)
    book(cv, bx, by, 300, 400, 74, "gold", tilt=-9)
    fire(near)

    text(cv, "بیشتر تازه‌کارها برای همه کتاب می‌نویسند…", XR, 1650, "Regular", 42, WHITE, opacity=0.82, max_w=900)
    text(cv, "و همین، کتاب‌شان را دفن می‌کند.", XR, 1722, "Bold", 46, WHITE, max_w=900)
    footer(cv, 0)
    return finish(cv, 0.4, seed=1)


def slide2():
    cv = bg_vertical((7, 20, 46), NAVY, (4, 12, 30))
    X, Y = grid()
    # floor plane
    floor = smooth((Y - 1080) / 240) * 0.55
    cv.alpha_composite(to_img(np.broadcast_to(col((14, 38, 84)), (C.H, C.W, 3)).copy(), floor))
    beam(cv, (540, -260), (540, 1240), 40, 330, (150, 190, 255), 0.05, 0.20, soft=0.6)
    glow(cv, 540, 1240, 360, (120, 170, 255), 0.35, ry=90)
    ghost(cv, "NOBODY", 540, 1060, 250, opacity=0.035)
    logo(cv)
    tag(cv, TAG)
    text(cv, "یادت باشد:", XR, 300, "Medium", 46, WHITE, opacity=0.85)
    text(cv, "برای همه =", XR, 480, "Black", 168, WHITE, shadow=0.35, max_w=900)
    runs(cv, [("برای", WHITE), ("هیچ‌کس", GOLD)], XR, 660, "Black", 168, shadow=0.35, max_w=900)

    crowd = [(120, 1170, 140), (250, 1195, 150), (840, 1180, 145), (965, 1160, 135),
             (55, 1320, 200), (330, 1335, 195), (745, 1330, 200), (1020, 1340, 205),
             (180, 1495, 260), (905, 1500, 265)]
    pedestal_done = False
    for cx, by, h in sorted(crowd, key=lambda c: c[1]):
        if by > 1260 and not pedestal_done:
            pedestal(cv, 540, 1095, 1255, 118, rim=(90, 140, 255))
            book(cv, 540, 975, 170, 230, 44, "navy", tilt=-6, shadow=False)
            glow(cv, 540, 1000, 220, (150, 190, 255), 0.12)
            pedestal_done = True
        lit = 0.55 + 0.45 * smooth(1 - abs(cx - 540) / 600)
        pawn(cv, cx, by, h, tuple(int(c * lit) for c in (110, 120, 140)), rim=(60, 110, 230), rim_s=0.5,
             shadow=0.55, amb=0.25, spec=0.25)

    text(cv, "وقتی کتابت برای همه است،", XR, 1660, "Regular", 42, WHITE, opacity=0.82, max_w=900)
    text(cv, "هیچ خریداری احساس نمی‌کند این کتاب برای اوست.", XR, 1730, "Bold", 42, WHITE, max_w=900)
    footer(cv, 1)
    return finish(cv, 0.45, seed=2)


def slide3():
    cv = bg_vertical((252, 253, 255), (238, 242, 248), (226, 231, 239))
    glow(cv, 700, 500, 900, WHITE, 0.6)
    # light beam (solid ribbon of brand blue, like a theatre light)
    q = [(-60, -20), (150, -20), (800, 1262), (330, 1262)]
    b = Box.around(q, 80)
    soft_shape(cv, b, poly_fn(q), (80, 150, 255), 0.25, 40)
    m = b.mask(poly_fn(q))
    X, Y = b.grid()
    a = 0.55 + 0.4 * smooth(Y / 1260)
    b.put(cv, mix((70, 145, 255), BLUE, smooth(Y / 1260)), m * a)
    # pool of light on the floor
    b2 = Box(300, 1180, 820, 1340)
    soft_shape(cv, b2, ellipse_fn(565, 1262, 250, 64), BLUE, 0.35, 18)
    flat(cv, b2, b2.mask(ellipse_fn(565, 1262, 238, 58)), BLUE, 0.95)
    glow(cv, 565, 1262, 300, (120, 180, 255), 0.25, ry=110)

    logo(cv, dark_text=True)
    tag(cv, TAG, dark=True)
    text(cv, "نیش", XR, 430, "Black", 200, BLUE)
    text(cv, "یعنی چه؟", XR, 610, "Black", 170, NAVY, max_w=900)

    # definition label
    lab = "نیش = یک گروه مشخص از خریداران"
    f = F("Bold", 38)
    lw = text_width(lab, f) / C.S + 64
    lb = Box(XR - lw, 690, XR, 766)
    flat(cv, lb, lb.mask(rrect_fn(XR - lw, 690, XR, 766, 18)), NAVY, 1)
    text(cv, lab, XR - 32, 741, "Bold", 38, WHITE)

    greys = [(170, 1150, 120), (420, 1090, 92), (700, 1100, 96), (880, 1160, 125),
             (290, 1335, 175), (960, 1345, 180), (95, 1360, 190)]
    items = [(x, y, h, False) for x, y, h in greys] + [(565, 1268, 270, True)]
    for x, y, h, hero in sorted(items, key=lambda c: c[1]):
        if hero:
            pawn(cv, x, y, h, GOLD, rim=(255, 240, 190), rim_s=0.35, shadow=0.55, shadow_col=(0, 30, 110),
                 amb=0.42, spec=0.6)
        else:
            pawn(cv, x, y, h, (196, 202, 212), shadow=0.28, shadow_col=(40, 50, 70), amb=0.5, spec=0.25)

    # comparison cards
    def card(y0, y1, good):
        bb = Box(M - 30, y0 - 30, XR + 30, y1 + 50)
        soft_shape(cv, bb, rrect_fn(M, y0 + 14, XR, y1 + 14, 30), (20, 40, 90), 0.16, 22)
        flat(cv, bb, bb.mask(rrect_fn(M, y0, XR, y1, 30)), WHITE, 1)
        if good:
            ring = bb.mask(rrect_fn(M, y0, XR, y1, 30)) - bb.mask(rrect_fn(M + 3, y0 + 3, XR - 3, y1 - 3, 27))
            flat(cv, bb, np.clip(ring, 0, 1), BLUE, 1)
        icx, icy, r = XR - 62, (y0 + y1) / 2, 34
        ib = Box(icx - r, icy - r, icx + r, icy + r)
        flat(cv, ib, ib.mask(ellipse_fn(icx, icy, r, r)), GREEN if good else SLATE, 1)
        fn = (lambda d, T, k: check_icon(d, T, k, icx, icy, 34)) if good else (lambda d, T, k: cross_icon(d, T, k, icx, icy, 30))
        flat(cv, ib, ib.mask(fn), WHITE, 1)
        return icx - r - 26

    xr = card(1430, 1570, False)
    text(cv, "نیش نیست", xr, 1478, "Medium", 28, SLATE)
    sz = text(cv, "«کتاب آشپزی»", xr, 1543, "Bold", 44, (120, 128, 142))
    w = text_width("«کتاب آشپزی»", F("Bold", sz)) / C.S
    sb = Box(xr - w, 1520, xr, 1530)
    flat(cv, sb, sb.mask(rrect_fn(xr - w, 1523, xr, 1527.5, 2)), SLATE, 0.9)
    xr = card(1600, 1770, True)
    text(cv, "نیش است", xr, 1652, "Bold", 30, (22, 163, 74))
    text(cv, "«کتاب آشپزی افغانی برای مادران کارمند»", xr, 1726, "Black", 40, NAVY, max_w=xr - M - 40)
    footer(cv, 2, dark=True)
    return finish(cv, 0.18, grain=2.2, seed=3)


def slide4():
    cv = bg_vertical(BLUE, (6, 62, 170), NAVY)
    glow(cv, 900, 300, 700, (90, 170, 255), 0.35)
    ghost(cv, "NICHE", 560, 1380, 300, opacity=0.05)
    logo(cv)
    tag(cv, TAG)
    text(cv, "مشتری", XR, 420, "Black", 176, WHITE, shadow=0.3)
    text(cv, "مشخص‌تر —", XR, 600, "Black", 176, WHITE, shadow=0.3, max_w=900)
    runs(cv, [("رقابت کمتر،", WHITE), ("فروش آسان‌تر.", GOLD)], XR, 700, "Bold", 58)

    # white sweeping curve
    outer = bezier((-160, 1990), (100, 1500), (380, 1060), (705, 930))
    inner = bezier((290, 1990), (330, 1560), (470, 1140), (722, 948))
    mid = [((o[0] * 0.45 + i[0] * 0.55), (o[1] * 0.45 + i[1] * 0.55)) for o, i in zip(outer, inner)]
    shape = outer + inner[::-1]
    b = Box.around(shape + [(0, 1920)], 80)
    soft_shape(cv, b, poly_fn([(x + 40, y + 40) for x, y in shape]), (0, 8, 30), 0.45, 40)
    m = b.mask(poly_fn(shape))
    X, Y = b.grid()
    rgb = np.broadcast_to(col((250, 252, 255)), (b.h, b.w, 3)).copy()
    band = blur_arr(b.mask(poly_fn(mid + inner[::-1]), 2), 35)
    rgb = rgb * (1 - band[..., None] * 0.22) + col((40, 110, 230)) * band[..., None] * 0.10
    b.put(cv, rgb, m)
    edge = bezier((-160, 1990), (100, 1500), (380, 1060), (705, 930))
    flat(cv, b, b.mask(lambda d, T, k: d.line([T(*p) for p in edge], fill=255, width=max(1, int(5 * k)))), GOLD, 0.95)
    plane(cv, 712, 935, 240, -27)

    text(cv, "در کورس ما، روش پیدا کردن", XR, 1150, "Medium", 42, WHITE, opacity=0.92, max_w=400)
    text(cv, "نیش را با مثال واقعی", XR, 1212, "Medium", 42, WHITE, opacity=0.92, max_w=400)
    text(cv, "نشان می‌دهم.", XR, 1274, "Bold", 42, WHITE, max_w=400)

    # CTA button
    x0, x1, y0, y1 = 560, XR, 1430, 1550
    glow(cv, (x0 + x1) / 2, y1, 330, GOLD, 0.25, ry=110)
    bb = Box(x0 - 40, y0 - 40, x1 + 40, y1 + 60)
    soft_shape(cv, bb, rrect_fn(x0, y0 + 16, x1, y1 + 16, 60), (0, 0, 0), 0.4, 20)
    mm = bb.mask(rrect_fn(x0, y0, x1, y1, 60))
    X, Y = bb.grid()
    bb.put(cv, mix((255, 214, 90), (226, 156, 0), smooth((Y - y0) / (y1 - y0))), mm)
    hi = bb.mask(rrect_fn(x0 + 10, y0 + 6, x1 - 10, y0 + 40, 30))
    flat(cv, bb, blur_arr(hi, 6), WHITE, 0.25)
    text(cv, "لینک در بایو", (x0 + x1) / 2, y0 + 80, "Black", 54, NAVY, anchor="ms")
    cursor(cv, x1 - 70, y1 - 42, 66)
    footer(cv, 3, hint=False)
    return finish(cv, 0.38, seed=4)


SLIDES = [slide1, slide2, slide3, slide4]


# ----------------------------------------------------------------------------
# Instagram post 4:5 (1080x1350 grid -> 2160x2700)
# ----------------------------------------------------------------------------
def card_p(cv, y0, y1, good):
    bb = Box(M - 30, y0 - 30, XR + 30, y1 + 50)
    soft_shape(cv, bb, rrect_fn(M, y0 + 12, XR, y1 + 12, 26), (20, 40, 90), 0.16, 20)
    flat(cv, bb, bb.mask(rrect_fn(M, y0, XR, y1, 26)), WHITE, 1)
    if good:
        ring = bb.mask(rrect_fn(M, y0, XR, y1, 26)) - bb.mask(rrect_fn(M + 3, y0 + 3, XR - 3, y1 - 3, 23))
        flat(cv, bb, np.clip(ring, 0, 1), BLUE, 1)
    icx, icy, r = XR - 56, (y0 + y1) / 2, 30
    ib = Box(icx - r, icy - r, icx + r, icy + r)
    flat(cv, ib, ib.mask(ellipse_fn(icx, icy, r, r)), GREEN if good else SLATE, 1)
    fn = (lambda d, T, k: check_icon(d, T, k, icx, icy, 30)) if good else (lambda d, T, k: cross_icon(d, T, k, icx, icy, 26))
    flat(cv, ib, ib.mask(fn), WHITE, 1)
    return icx - r - 24


def fire_arrows(cv, bx, by, ylo, yhi, d0, d1, scale, n=22, seed=7):
    rng = np.random.default_rng(seed)
    arrows = []
    for i in range(n):
        ang = -180 + i * (360 / n) + rng.uniform(-7, 7)
        if -160 < ang < -105:
            continue
        arrows.append((rng.uniform(0, 1), ang, rng.uniform(d0, d1)))
    arrows.sort()

    def fire(lst):
        for depth, ang, dist in lst:
            sc = (0.7 + depth * 0.55) * scale
            a = math.radians(ang)
            L = (120 + depth * 80) * scale
            while dist > d0 * 0.8:
                x, y = bx + math.cos(a) * dist, by + math.sin(a) * dist * 1.05
                ys = [y - math.sin(a) * L * 0.6, y + math.sin(a) * L]
                if min(ys) > ylo and max(ys) < yhi:
                    break
                dist -= 12
                L *= 0.93
            else:
                continue
            arrow(cv, x, y, ang, L, sc, blur=(1 - depth) * 4, opacity=0.55 + depth * 0.45)

    return fire([a for a in arrows if a[0] < 0.45]), (lambda: fire([a for a in arrows if a[0] >= 0.45]))


def slide1_post():
    cv = bg_vertical((9, 26, 60), NAVY, (6, 17, 40))
    glow(cv, 560, 840, 620, BLUE, 0.55)
    glow(cv, 560, 840, 300, (90, 160, 255), 0.35)
    glow(cv, 80, 120, 600, (30, 80, 190), 0.25)
    ghost(cv, "KDP", 540, 1010, 360)
    logo(cv)
    tag(cv, TAG)
    text(cv, "تازه‌کارهای KDP، توجه کنید!", XR, 255, "Medium", 40, WHITE, opacity=0.85)
    text(cv, "بزرگ‌ترین", XR, 400, "Black", 136, WHITE, shadow=0.35, max_w=900)
    text(cv, "اشتباه!", XR, 540, "Black", 136, GOLD, shadow=0.35, max_w=900)
    bx, by = 560, 845
    target(cv, 245, 670, 66)
    _, near = fire_arrows(cv, bx, by, 590, 1110, 190, 270, 0.78)
    glow(cv, bx, by, 260, (255, 200, 60), 0.28)
    book(cv, bx, by, 225, 300, 56, "gold", tilt=-9)
    near()
    text(cv, "بیشتر تازه‌کارها برای همه کتاب می‌نویسند…", XR, 1168, "Regular", 37, WHITE, opacity=0.82, max_w=900)
    text(cv, "و همین، کتاب‌شان را دفن می‌کند.", XR, 1226, "Bold", 41, WHITE, max_w=900)
    footer(cv, 0)
    return finish(cv, 0.4, seed=1)


def slide2_post():
    cv = bg_vertical((7, 20, 46), NAVY, (4, 12, 30))
    X, Y = grid()
    floor = smooth((Y - 800) / 180) * 0.55
    cv.alpha_composite(to_img(np.broadcast_to(col((14, 38, 84)), (C.H, C.W, 3)).copy(), floor))
    beam(cv, (540, -200), (540, 955), 34, 250, (150, 190, 255), 0.05, 0.20, soft=0.6)
    glow(cv, 540, 955, 280, (120, 170, 255), 0.35, ry=70)
    ghost(cv, "NOBODY", 540, 800, 190, opacity=0.035)
    logo(cv)
    tag(cv, TAG)
    text(cv, "یادت باشد:", XR, 255, "Medium", 40, WHITE, opacity=0.85)
    text(cv, "برای همه =", XR, 400, "Black", 136, WHITE, shadow=0.35, max_w=900)
    runs(cv, [("برای", WHITE), ("هیچ‌کس", GOLD)], XR, 540, "Black", 136, shadow=0.35, max_w=900)
    crowd = [(130, 885, 108), (250, 900, 115), (840, 890, 112), (960, 875, 105),
             (60, 995, 150), (325, 1005, 148), (750, 1000, 150), (1020, 1010, 155),
             (185, 1110, 190), (900, 1112, 192)]
    done = False
    for cx, by, h in sorted(crowd, key=lambda c: c[1]):
        if by > 960 and not done:
            pedestal(cv, 540, 840, 962, 90, rim=(90, 140, 255))
            book(cv, 540, 748, 130, 176, 34, "navy", tilt=-6, shadow=False)
            glow(cv, 540, 770, 170, (150, 190, 255), 0.12)
            done = True
        lit = 0.55 + 0.45 * smooth(1 - abs(cx - 540) / 600)
        pawn(cv, cx, by, h, tuple(int(c * lit) for c in (110, 120, 140)), rim=(60, 110, 230), rim_s=0.5,
             shadow=0.55, amb=0.25, spec=0.25)
    text(cv, "وقتی کتابت برای همه است،", XR, 1180, "Regular", 37, WHITE, opacity=0.82, max_w=900)
    text(cv, "هیچ خریداری احساس نمی‌کند این کتاب برای اوست.", XR, 1238, "Bold", 37, WHITE, max_w=900)
    footer(cv, 1)
    return finish(cv, 0.45, seed=2)


def slide3_post():
    cv = bg_vertical((252, 253, 255), (238, 242, 248), (226, 231, 239))
    glow(cv, 700, 380, 760, WHITE, 0.6)
    q = [(-60, -20), (130, -20), (770, 905), (360, 905)]
    b = Box.around(q, 80)
    soft_shape(cv, b, poly_fn(q), (80, 150, 255), 0.25, 34)
    m = b.mask(poly_fn(q))
    X, Y = b.grid()
    b.put(cv, mix((70, 145, 255), BLUE, smooth(Y / 905)), m * (0.55 + 0.4 * smooth(Y / 905)))
    b2 = Box(340, 840, 800, 970)
    soft_shape(cv, b2, ellipse_fn(565, 905, 200, 52), BLUE, 0.35, 16)
    flat(cv, b2, b2.mask(ellipse_fn(565, 905, 190, 47)), BLUE, 0.95)
    glow(cv, 565, 905, 240, (120, 180, 255), 0.25, ry=90)
    logo(cv, dark_text=True)
    tag(cv, TAG, dark=True)
    text(cv, "نیش", XR, 365, "Black", 160, BLUE)
    text(cv, "یعنی چه؟", XR, 510, "Black", 136, NAVY, max_w=900)
    lab = "نیش = یک گروه مشخص از خریداران"
    lw = text_width(lab, F("Bold", 32)) / C.S + 56
    lb = Box(XR - lw, 548, XR, 612)
    flat(cv, lb, lb.mask(rrect_fn(XR - lw, 548, XR, 612, 16)), NAVY, 1)
    text(cv, lab, XR - 28, 591, "Bold", 32, WHITE)
    greys = [(175, 830, 90), (420, 790, 70), (700, 795, 72), (880, 835, 94),
             (295, 960, 128), (960, 965, 132), (95, 975, 138)]
    items = [(x, y, h, False) for x, y, h in greys] + [(565, 910, 205, True)]
    for x, y, h, hero in sorted(items, key=lambda c: c[1]):
        if hero:
            pawn(cv, x, y, h, GOLD, rim=(255, 240, 190), rim_s=0.35, shadow=0.55, shadow_col=(0, 30, 110), amb=0.42, spec=0.6)
        else:
            pawn(cv, x, y, h, (196, 202, 212), shadow=0.28, shadow_col=(40, 50, 70), amb=0.5, spec=0.25)
    xr = card_p(cv, 1012, 1108, False)
    text(cv, "نیش نیست", xr, 1047, "Medium", 25, SLATE)
    sz = text(cv, "«کتاب آشپزی»", xr, 1092, "Bold", 38, (120, 128, 142))
    w = text_width("«کتاب آشپزی»", F("Bold", sz)) / C.S
    sb = Box(xr - w, 1072, xr, 1082)
    flat(cv, sb, sb.mask(rrect_fn(xr - w, 1075, xr, 1079, 2)), SLATE, 0.9)
    xr = card_p(cv, 1122, 1238, True)
    text(cv, "نیش است", xr, 1162, "Bold", 27, (22, 163, 74))
    text(cv, "«کتاب آشپزی افغانی برای مادران کارمند»", xr, 1214, "Black", 36, NAVY, max_w=xr - M - 36)
    footer(cv, 2, dark=True)
    return finish(cv, 0.18, grain=2.2, seed=3)


def slide4_post():
    cv = bg_vertical(BLUE, (6, 62, 170), NAVY)
    glow(cv, 900, 250, 600, (90, 170, 255), 0.35)
    ghost(cv, "NICHE", 560, 1000, 230, opacity=0.05)
    logo(cv)
    tag(cv, TAG)
    text(cv, "مشتری", XR, 345, "Black", 136, WHITE, shadow=0.3)
    text(cv, "مشخص‌تر —", XR, 485, "Black", 136, WHITE, shadow=0.3, max_w=900)
    runs(cv, [("رقابت کمتر،", WHITE), ("فروش آسان‌تر.", GOLD)], XR, 570, "Bold", 48)
    outer = bezier((-160, 1410), (90, 1080), (360, 800), (705, 705))
    inner = bezier((250, 1410), (290, 1110), (440, 870), (720, 722))
    mid = [((o[0] * 0.45 + i[0] * 0.55), (o[1] * 0.45 + i[1] * 0.55)) for o, i in zip(outer, inner)]
    shape = outer + inner[::-1]
    b = Box.around(shape + [(0, 1350)], 80)
    soft_shape(cv, b, poly_fn([(x + 34, y + 34) for x, y in shape]), (0, 8, 30), 0.45, 34)
    m = b.mask(poly_fn(shape))
    rgb = np.broadcast_to(col((250, 252, 255)), (b.h, b.w, 3)).copy()
    band = blur_arr(b.mask(poly_fn(mid + inner[::-1]), 2), 30)
    rgb = rgb * (1 - band[..., None] * 0.22) + col((40, 110, 230)) * band[..., None] * 0.10
    b.put(cv, rgb, m)
    flat(cv, b, b.mask(lambda d, T, k: d.line([T(*p) for p in outer], fill=255, width=max(1, int(4.5 * k)))), GOLD, 0.95)
    plane(cv, 712, 712, 195, -27)
    text(cv, "در کورس ما، روش پیدا کردن", XR, 860, "Medium", 37, WHITE, opacity=0.92, max_w=400)
    text(cv, "نیش را با مثال واقعی", XR, 915, "Medium", 37, WHITE, opacity=0.92, max_w=400)
    text(cv, "نشان می‌دهم.", XR, 970, "Bold", 37, WHITE, max_w=400)
    x0, x1, y0, y1 = 600, XR, 1040, 1144
    glow(cv, (x0 + x1) / 2, y1, 290, GOLD, 0.25, ry=95)
    bb = Box(x0 - 40, y0 - 40, x1 + 40, y1 + 60)
    soft_shape(cv, bb, rrect_fn(x0, y0 + 14, x1, y1 + 14, 52), (0, 0, 0), 0.4, 18)
    mm = bb.mask(rrect_fn(x0, y0, x1, y1, 52))
    X, Y = bb.grid()
    bb.put(cv, mix((255, 214, 90), (226, 156, 0), smooth((Y - y0) / (y1 - y0))), mm)
    flat(cv, bb, blur_arr(bb.mask(rrect_fn(x0 + 10, y0 + 6, x1 - 10, y0 + 36, 26)), 6), WHITE, 0.25)
    text(cv, "لینک در بایو", (x0 + x1) / 2, y0 + 70, "Black", 48, NAVY, anchor="ms")
    cursor(cv, x1 - 62, y1 - 36, 58)
    footer(cv, 3, hint=False)
    return finish(cv, 0.38, seed=4)


POST_SLIDES = [slide1_post, slide2_post, slide3_post, slide4_post]


# ----------------------------------------------------------------------------
# storyboard sheet
# ----------------------------------------------------------------------------
BOARD = [
    ("۰۱", "قلاب", ["کتاب طلایی که به هر طرف تیر می‌زند", "و هیچ تیری به هدف نمی‌خورد", "= نشانه گرفتن همه"]),
    ("۰۲", "مشکل", ["کتاب تنها روی پایه، زیر نور", "جمعیت دور ایستاده؛ کسی نزدیک نمی‌شود", "= برای همه یعنی برای هیچ‌کس"]),
    ("۰۳", "تعریف نیش", ["زمینهٔ سفید برای تغییر ریتم", "نور آبی فقط روی یک آدمک طلایی", "+ مقایسهٔ «نیش نیست / نیش است»"]),
    ("۰۴", "نتیجه + دعوت", ["منحنی سفید رو به بالا + طیارهٔ طلایی", "رقابت کمتر، فروش آسان‌تر", "+ دکمهٔ «لینک در بایو»"]),
]


def storyboard(outdir, scale=0.5):
    set_scale(scale)
    slides = [fn() for fn in SLIDES]
    pw, ph = slides[0].size
    gap, top, cap = 70, 330, 300
    W = 4 * pw + 5 * gap
    H = top + ph + cap
    sheet = Image.new("RGB", (W, H), (7, 19, 44))
    set_scale(W / BW)  # draw the sheet text in sheet pixels via the same helpers
    canvas = sheet.convert("RGBA")
    k = 1 / C.S

    def T(px):  # sheet px -> base units
        return px * k

    text(canvas, "استوری‌بورد · سناریو ۰۳ · نیش یعنی چه؟", T(W - gap), T(150), "Black", T(78), WHITE)
    text(canvas, "کاروسل ۴ صفحه‌ای · دری · قطع ۹:۱۶ · نسخهٔ نهایی با کیفیت 4K", T(W - gap), T(230), "Medium", T(38), GOLD)
    for i, sl in enumerate(slides):
        x = W - gap - (i + 1) * pw - i * gap      # RTL: slide 1 on the right
        shadow = Image.new("RGBA", (pw + 80, ph + 80), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).rounded_rectangle([40, 50, pw + 40, ph + 40], 24, fill=(0, 0, 0, 150))
        canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(18)), (x - 40, top - 40))
        mask = Image.new("L", (pw, ph), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, pw - 1, ph - 1], 22, fill=255)
        canvas.paste(sl, (x, top), mask)
        num, title, notes = BOARD[i]
        xr = x + pw
        text(canvas, f"صفحه {num} — {title}", T(xr), T(top + ph + 80), "Black", T(46), GOLD)
        for j, n in enumerate(notes):
            text(canvas, n, T(xr), T(top + ph + 145 + j * 52), "Regular", T(33), WHITE, opacity=0.85)
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, "storyboard_scenario03.png")
    canvas.convert("RGB").save(path, optimize=True)
    return path


def final(outdir, scale=2.0, post=False):
    set_scale(scale, 1350 if post else BH)
    os.makedirs(outdir, exist_ok=True)
    paths = []
    for i, fn in enumerate(POST_SLIDES if post else SLIDES, 1):
        p = os.path.join(outdir, f"slide_{i:02d}.png")
        fn().save(p)
        paths.append(p)
    return paths


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "board"
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "out")
    if mode == "final":
        for p in final(out):
            print(p)
    elif mode == "post":
        for p in final(out, post=True):
            print(p)
    else:
        print(storyboard(out))
