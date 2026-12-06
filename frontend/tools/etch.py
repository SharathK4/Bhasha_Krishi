"""Procedural pen-and-ink etching generator for the Bhasha-Krishi website (pure vector SVG, deterministic).

Draws in the manner of a hand-made engraving: scribbled foliage shaded by light direction, contour hatching
on hills, perspective crop rows, a grazing herd, a thatched hut, a scarecrow, birds and grass tufts.
Background strokes are clipped against the shapes in front of them, so the SVG needs no paper-coloured fills.
Each scene also writes a PIL preview PNG for quick inspection.

    python etch.py            -> src/assets/etch-*.svg (+ tools/preview-*.png)
"""
from __future__ import annotations

import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

INK = "#33291f"
OUT = Path(__file__).resolve().parents[1] / "src" / "assets"
PREV = Path(__file__).resolve().parent


# ----------------------------------------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h, seed=7):
        self.w, self.h = w, h
        self.layers: dict[str, list] = {}
        self.occ: list = []           # occluders (callables inside(x, y)) registered by front shapes
        self.rng = random.Random(seed)
        self.np = np.random.default_rng(seed)
        self.mask = None              # vignette callable -> keep probability
        self.cut = None               # callable(x, y) -> True where strokes must stop (irregular vignette edge)

    def keep(self, x, y):
        if self.mask is None:
            return True
        return self.rng.random() < self.mask(x, y)

    def hidden(self, x, y, upto):
        return any(f(x, y) for f in self.occ[:upto]) if upto else False

    def stroke(self, layer, pts, w=0.8, op=1.0, occ_level=None):
        """Add a polyline; points hidden behind front shapes break the stroke."""
        lvl = len(self.occ) if occ_level is None else occ_level
        cur = []
        for (x, y) in pts:
            if self.hidden(x, y, lvl) or not (-20 < x < self.w + 20 and -20 < y < self.h + 20) or (self.cut and self.cut(x, y)):
                if len(cur) > 1:
                    self.layers.setdefault(layer, []).append((cur, w, op))
                cur = []
            else:
                cur.append((x, y))
        if len(cur) > 1:
            self.layers.setdefault(layer, []).append((cur, w, op))

    def svg(self, path: Path, order: list[str], ids=True, cls=""):
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" class="{cls}" '
               f'fill="none" stroke="{INK}" stroke-linecap="round" stroke-linejoin="round">']
        for name in order:
            strokes = self.layers.get(name, [])
            if not strokes:
                continue
            out.append(f'<g id="{name}"{" class=" + chr(34) + name + chr(34) if ids else ""}>')
            # bucket by width/opacity to keep the file small
            buckets: dict = {}
            for pts, w, op in strokes:
                key = (round(w * 4) / 4, round(op * 10) / 10)
                buckets.setdefault(key, []).append(_enc(pts))
            for (w, op), ds in sorted(buckets.items()):
                out.append(f'<path stroke-width="{w}"{f" stroke-opacity={chr(34)}{op}{chr(34)}" if op < 1 else ""} d="{"".join(ds)}"/>')
            out.append("</g>")
        out.append("</svg>")
        path.write_text("".join(out), encoding="utf-8")
        return sum(len(v) for v in self.layers.values())

    def preview(self, path: Path, order, scale=1.0):
        im = Image.new("RGB", (int(self.w * scale), int(self.h * scale)), (247, 243, 232))
        dr = ImageDraw.Draw(im)
        for name in order:
            for pts, w, op in self.layers.get(name, []):
                c = tuple(int(247 - (247 - v) * op) for v in (51, 41, 31))
                dr.line([(x * scale, y * scale) for x, y in pts], fill=c, width=max(1, int(round(w * scale))))
        im.save(path)


# ----------------------------------------------------------------------------------------------- helpers
def _num(v: float) -> str:
    s = f"{v:.1f}".rstrip("0").rstrip(".")
    if s.startswith("0."):
        s = s[1:]
    elif s.startswith("-0."):
        s = "-" + s[2:]
    return "0" if s in ("", "-0", "-") else s


def _enc(pts) -> str:
    """Compact path data: absolute move, then relative line segments rounded to 0.1 px (no drift)."""
    px, py = round(pts[0][0], 1), round(pts[0][1], 1)
    toks = []
    for x, y in pts[1:]:
        rx, ry = round(x, 1), round(y, 1)
        toks += [_num(rx - px), _num(ry - py)]
        px, py = rx, ry
    out = f"M{_num(round(pts[0][0], 1))} {_num(round(pts[0][1], 1))}l"
    for i, t in enumerate(toks):
        out += ("" if i == 0 or t.startswith("-") else " ") + t
    return out


def noise1d(rng, n, smooth=8, amp=1.0):
    v = rng.normal(0, 1, n + smooth * 2)
    k = np.hanning(smooth * 2 + 1)
    k /= k.sum()
    return np.convolve(v, k, mode="same")[smooth: smooth + n] * amp


def jitter_line(c, x0, y0, x1, y1, step=6, j=0.8):
    n = max(2, int(math.hypot(x1 - x0, y1 - y0) / step))
    pts = []
    for i in range(n + 1):
        t = i / n
        pts.append((x0 + (x1 - x0) * t + c.rng.gauss(0, j), y0 + (y1 - y0) * t + c.rng.gauss(0, j)))
    return pts


def squiggle(c, x, y, size, ang=None, n=None):
    ang = c.rng.uniform(0, 2 * math.pi) if ang is None else ang
    n = n or c.rng.randint(3, 6)
    pts = [(x, y)]
    for _ in range(n):
        ang += c.rng.uniform(-1.6, 1.6)
        x += math.cos(ang) * size * c.rng.uniform(0.5, 1.0)
        y += math.sin(ang) * size * c.rng.uniform(0.5, 1.0)
        pts.append((x, y))
    return pts


def leaf_c(c, x, y, r):
    """Small open loop - the 'c'-shaped mark engravers use for leaf clusters."""
    a0 = c.rng.uniform(0, 2 * math.pi)
    span = c.rng.uniform(3.2, 5.2)
    k = 6
    return [(x + math.cos(a0 + span * i / k) * r * c.rng.uniform(0.8, 1.1),
             y + math.sin(a0 + span * i / k) * r * 0.8 * c.rng.uniform(0.8, 1.1)) for i in range(k + 1)]


# ----------------------------------------------------------------------------------------------- elements
def tree(c, layer, cx, base_y, width, height, dens=1.0, light=(-0.7, -0.7), trunk_h=None, seed_blobs=None):
    """Broad leafy tree: blob canopy of overlapping circles, scribble-shaded by light direction."""
    rng = c.rng
    trunk_h = trunk_h or height * 0.38
    top = base_y - height
    blobs = []
    nb = seed_blobs or int(10 + width / 18)
    for _ in range(nb):
        u = rng.uniform(-1, 1)
        v = rng.uniform(0, 1) ** 0.8
        bx = cx + u * width * 0.42 * (0.55 + 0.45 * v)
        by = top + height * 0.08 + v * (height - trunk_h) * 0.85
        r = rng.uniform(0.16, 0.28) * width * (1.0 - 0.25 * abs(u))
        blobs.append((bx, by, r))

    def inside(x, y):
        return any((x - bx) ** 2 + ((y - by) * 1.12) ** 2 < r * r for bx, by, r in blobs)

    lvl = len(c.occ)
    # trunk + visible branches (drawn first, then canopy occluder over it)
    tw = width * 0.035 + 3
    tx = cx + rng.uniform(-6, 6)
    for side in (-1, 1):
        pts = []
        for i in range(14):
            t = i / 13
            yy = base_y - t * trunk_h * 1.25
            xx = tx + side * tw * (1.0 - 0.45 * t) + math.sin(t * 3 + side) * 3 + rng.gauss(0, 0.6)
            if t < 0.15:
                xx += side * (0.15 - t) * 40
            pts.append((xx, yy))
        c.stroke(layer, pts, 1.3, occ_level=lvl)
    for i in range(int(tw * 2.2)):
        xx = tx + rng.uniform(-tw * 0.9, tw * 0.9)
        y0 = base_y - rng.uniform(0, trunk_h * 0.9)
        if rng.random() < 0.6 + 0.3 * (xx > tx):
            c.stroke(layer, jitter_line(c, xx, y0, xx + rng.uniform(-2, 2), y0 - rng.uniform(8, 26), 4, 0.5), 0.6, occ_level=lvl)
    for _ in range(3):
        a = rng.uniform(-2.4, -0.7)
        x0, y0 = tx, base_y - trunk_h * rng.uniform(0.85, 1.15)
        c.stroke(layer, jitter_line(c, x0, y0, x0 + math.cos(a) * width * 0.25, y0 + math.sin(a) * height * 0.25, 5, 0.8), 1.0, occ_level=lvl)
    # canopy fill: scribbles, darker on the shadow side and at each blob's lower-right
    lx, ly = light
    xs = [b[0] for b in blobs]
    x_min, x_max = min(xs) - width * 0.3, max(xs) + width * 0.3
    y_min, y_max = top - 10, base_y - trunk_h * 0.55
    n = int(width * height / 22 * dens)
    for _ in range(n):
        x, y = rng.uniform(x_min, x_max), rng.uniform(y_min, y_max)
        if not inside(x, y) or c.hidden(x, y, lvl) or not c.keep(x, y):
            continue
        # local blob shading
        dk = 0.0
        for bx, by, r in blobs:
            dd = (x - bx) ** 2 + (y - by) ** 2
            if dd < r * r:
                dk = max(dk, 0.5 + 0.5 * (((x - bx) * -lx + (y - by) * -ly) / (r + 1e-6)))
        gy = (y - top) / max(1, (y_max - top))
        gx = (x - cx) / max(1, width) * -lx
        d = np.clip(0.25 + 0.45 * dk + 0.35 * gy + 0.25 * gx + rng.gauss(0, 0.12), 0, 1)
        if rng.random() > d * 0.95:
            continue
        if rng.random() < 0.55:
            c.stroke(layer, leaf_c(c, x, y, 1.8 + 2.6 * d), 0.55 + 0.45 * d, occ_level=lvl)
        else:
            c.stroke(layer, squiggle(c, x, y, 2.2 + 3.4 * d), 0.5 + 0.5 * d, occ_level=lvl)
    # cross-hatched shadow masses in the darkest parts of the canopy
    for _ in range(int(n * 0.45)):
        x, y = rng.uniform(x_min, x_max), rng.uniform(y_min, y_max)
        if not inside(x, y) or c.hidden(x, y, lvl) or not c.keep(x, y):
            continue
        dk = 0.0
        for bx, by, r in blobs:
            dd = (x - bx) ** 2 + (y - by) ** 2
            if dd < r * r:
                dk = max(dk, 0.5 + 0.5 * (((x - bx) * -lx + (y - by) * -ly) / (r + 1e-6)))
        gy = (y - top) / max(1, (y_max - top))
        d = 0.15 + 0.5 * dk + 0.45 * gy + rng.gauss(0, 0.1)
        if d > 0.72:
            L = 3 + 5 * (d - 0.72) * 4
            a = 0.85 + rng.gauss(0, 0.12)
            c.stroke(layer, [(x, y), (x + math.cos(a) * L, y + math.sin(a) * L)], 0.55, occ_level=lvl)
            if d > 0.86:
                a2 = 2.3 + rng.gauss(0, 0.12)
                c.stroke(layer, [(x, y), (x + math.cos(a2) * L * 0.8, y + math.sin(a2) * L * 0.8)], 0.5, occ_level=lvl)
    # broken outline, heavier on the shadow side
    for bx, by, r in blobs:
        for k in range(int(r / 4.5)):
            a = rng.uniform(0, 2 * math.pi)
            x, y = bx + math.cos(a) * r, by + math.sin(a) * r / 1.12
            if inside(x + math.cos(a) * 3, y + math.sin(a) * 3) or c.hidden(x, y, lvl):
                continue
            shade = 0.5 + 0.5 * (math.cos(a) * -lx + math.sin(a) * -ly)
            if rng.random() < 0.35 + 0.5 * shade:
                c.stroke(layer, leaf_c(c, x, y, 2 + 2 * shade), 0.6 + 0.5 * shade, occ_level=lvl)
    c.occ.append(lambda x, y, f=inside: f(x, y))
    c.occ.append(lambda x, y, tx=tx, tw=tw, by=base_y, th=trunk_h: abs(x - tx) < tw * 0.9 and by - th < y < by)
    return inside


def bare_tree(c, layer, x, y, length, ang=-math.pi / 2, depth=7, w=2.0):
    rng = c.rng
    if depth == 0 or length < 3:
        for _ in range(2):
            c.stroke(layer, squiggle(c, x, y, 2.0, n=2), 0.4)
        return
    x1 = x + math.cos(ang) * length
    y1 = y + math.sin(ang) * length
    pts = []
    for i in range(6):
        t = i / 5
        pts.append((x + (x1 - x) * t + rng.gauss(0, 0.6), y + (y1 - y) * t + rng.gauss(0, 0.6)))
    c.stroke(layer, pts, max(0.35, w))
    if depth > 4:
        c.stroke(layer, [(p[0] + w * 0.8, p[1]) for p in pts], max(0.3, w * 0.5), 0.8)
    for k in range(rng.choice((2, 2, 3))):
        bend = rng.uniform(0.25, 0.65) * (1 if k % 2 else -1)
        bare_tree(c, layer, x1, y1, length * rng.uniform(0.62, 0.8), ang + bend + rng.gauss(0, 0.1), depth - 1, w * 0.68)


def bush(c, layer, cx, cy, r, dens=1.0):
    blobs = [(cx + c.rng.uniform(-r, r) * 0.8, cy + c.rng.uniform(-r * 0.4, 0.2 * r), r * c.rng.uniform(0.4, 0.7)) for _ in range(5)]

    def inside(x, y):
        return any((x - bx) ** 2 + ((y - by) * 1.4) ** 2 < rr * rr for bx, by, rr in blobs)

    lvl = len(c.occ)
    for _ in range(int(r * r / 4 * dens)):
        x, y = cx + c.rng.uniform(-r * 1.6, r * 1.6), cy + c.rng.uniform(-r, r * 0.5)
        if inside(x, y) and not c.hidden(x, y, lvl) and c.keep(x, y):
            d = 0.35 + 0.5 * (y - (cy - r)) / (1.5 * r)
            if c.rng.random() < d:
                c.stroke(layer, leaf_c(c, x, y, 1.4 + 1.8 * d), 0.5 + 0.4 * d, occ_level=lvl)
    c.occ.append(inside)


def sheep(c, layer, x, y, s=1.0, facing=1, grazing=True):
    """Engraved sheep: scalloped fleece outline, wool curls, side hatching, dark tapered head, short dark legs."""
    rng = c.rng
    lvl = len(c.occ)
    rx, ry = 15 * s, 8.5 * s

    def contour(a):
        k = 1 + 0.06 * math.cos(2 * a)
        sa = math.sin(a)
        return x + math.cos(a) * rx * k, y + sa * ry * (0.8 if sa > 0 else 1.0) * k

    n = int(11 + 3.5 * s)
    for i in range(n):
        a0, a1 = i / n * 2 * math.pi, (i + 1) / n * 2 * math.pi
        (x0, y0), (x1, y1) = contour(a0), contour(a1)
        belly = math.sin((a0 + a1) / 2) > 0.55
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        L = math.hypot(mx - x, my - y) or 1.0
        bl = (0.45 if belly else 1.0) * (1.2 + 0.9 * rng.random()) * s * 0.9
        qx, qy = mx + (mx - x) / L * bl, my + (my - y) / L * bl
        pts = [((1 - t) ** 2 * x0 + 2 * t * (1 - t) * qx + t * t * x1, (1 - t) ** 2 * y0 + 2 * t * (1 - t) * qy + t * t * y1)
               for t in np.linspace(0, 1, 6)]
        if rng.random() < 0.93:
            c.stroke(layer, pts, 0.7 + 0.12 * s, occ_level=lvl)
    for _ in range(int(14 * s * s)):
        a, rr = rng.uniform(0, 2 * math.pi), math.sqrt(rng.random()) * 0.88
        px, py = x + math.cos(a) * rx * rr, y + math.sin(a) * ry * rr
        shade = 0.5 + 0.5 * (py - y) / ry
        back = 0.5 + 0.5 * (-(px - x) * facing) / rx
        if rng.random() < 0.05 + 0.55 * shade ** 1.5 * (0.75 + 0.25 * back):
            c.stroke(layer, leaf_c(c, px, py, (0.6 + 0.5 * rng.random()) * s), 0.4 + 0.06 * s, occ_level=lvl)
    for _ in range(int(7 * s)):
        u = rng.uniform(-0.8, 0.8)
        px = x + u * rx
        py = y + ry * 0.8 * math.sqrt(max(0.0, 1 - u * u)) - rng.uniform(0.6, 2.2) * s
        L = rng.uniform(1.2, 2.2) * s
        c.stroke(layer, [(px, py), (px + 0.5 * L, py - 0.85 * L)], 0.4, 0.8, occ_level=lvl)
    if grazing:
        hx, hy, ang = x + facing * rx * 0.9, y + ry * 0.5, math.radians(64 if facing > 0 else 116)
    else:
        hx, hy, ang = x + facing * rx * 0.98, y - ry * 0.2, math.radians(16 if facing > 0 else 164)
    hl, hw = 6.4 * s, 3.2 * s
    cxh, cyh = hx + math.cos(ang) * hl * 0.5, hy + math.sin(ang) * hl * 0.5
    ca, sa = math.cos(ang), math.sin(ang)
    head = []
    for t in np.linspace(0, 2 * math.pi, 17):
        u = math.cos(t)
        wf = 1 - 0.4 * (u + 1) / 2
        lx_, ly_ = u * hl * 0.6, math.sin(t) * hw * 0.55 * wf
        head.append((cxh + lx_ * ca - ly_ * sa, cyh + lx_ * sa + ly_ * ca))
    c.stroke(layer, head, 0.8 + 0.1 * s, occ_level=lvl)
    nh = int(5 + 3 * s)
    for k in range(nh):
        v = -0.85 + 1.7 * k / max(1, nh - 1)
        ul = math.sqrt(max(0.0, 1 - v * v))
        pts = []
        for u in np.linspace(-ul * 0.95, ul * 0.9, 5):
            wf = 1 - 0.4 * (u + 1) / 2
            lx_, ly_ = u * hl * 0.6, v * hw * 0.55 * wf
            pts.append((cxh + lx_ * ca - ly_ * sa + rng.gauss(0, 0.15), cyh + lx_ * sa + ly_ * ca + rng.gauss(0, 0.15)))
        c.stroke(layer, pts, 0.7 + 0.1 * s, occ_level=lvl)
    ex, ey = cxh - ca * hl * 0.3, cyh - sa * hl * 0.3
    ea = math.radians(200 if facing > 0 else -20)
    c.stroke(layer, [(ex, ey), (ex + math.cos(ea) * 3.8 * s, ey + math.sin(ea) * 3.8 * s + 0.6 * s),
                     (ex + math.cos(ea) * 1.2 * s, ey + math.sin(ea) * 1.2 * s + 1.6 * s)], 0.8, occ_level=lvl)
    ly0 = y + ry * 0.68
    for lxo in (-0.62, -0.42, 0.4, 0.62):
        bx = x + lxo * rx * facing
        Ll = (3.0 + rng.uniform(0, 0.7)) * s
        c.stroke(layer, [(bx, ly0), (bx + rng.uniform(-0.4, 0.4), ly0 + Ll)], 1.0 + 0.18 * s, occ_level=lvl)
    gy = ly0 + 3.5 * s
    for k in range(int(2 + s)):
        w0 = rx * (1.1 - 0.25 * k)
        x0 = x - w0 + facing * 2 * s
        c.stroke(layer, jitter_line(c, x0, gy + k * 1.3, x0 + 2 * w0 * rng.uniform(0.5, 1.0), gy + k * 1.3, 4, 0.35), 0.45, 0.7, occ_level=lvl)
    for _ in range(int(3 * s)):
        grass(c, layer, x + rng.uniform(-1.2, 1.2) * rx, gy + rng.uniform(-1, 2), (2.5 + rng.random() * 3) * s ** 0.6, n=rng.randint(2, 4), w=0.5)
    c.occ.append(lambda px, py, x=x, y=y, rx=rx * 1.08, ry=ry * 1.1: ((px - x) / rx) ** 2 + ((py - y) / ry) ** 2 < 1)
    c.occ.append(lambda px, py, cx=cxh, cy=cyh, r=hl * 0.62: (px - cx) ** 2 + (py - cy) ** 2 < r * r)


def ground_shadow(c, layer, cx, y, w, h, dens=1.0):
    """Cast shadow at the foot of a tree: a lens of broken horizontal hatching."""
    rng = c.rng
    for k in range(int(h / 1.7)):
        yy = y - h * 0.3 + k * 1.7
        t = (yy - y) / h
        half = w * math.sqrt(max(0.0, 1 - ((t - 0.2) / 0.55) ** 2))
        if half < 4:
            continue
        x0 = cx - half + rng.gauss(0, 4)
        while x0 < cx + half:
            L = rng.uniform(8, 26)
            if rng.random() < 0.8 * dens and c.keep(x0, yy):
                c.stroke(layer, jitter_line(c, x0, yy, min(cx + half, x0 + L), yy + rng.gauss(0, 0.4), 5, 0.35), 0.55, 0.9)
            x0 += L + rng.uniform(2, 7)


def hut(c, layer, x, y, s=1.0):
    """Thatched village hut with a mud wall and a doorway."""
    rng = c.rng
    w, h = 70 * s, 34 * s
    lvl = len(c.occ)
    # walls
    for (x0, y0, x1, y1) in ((x - w / 2, y, x + w / 2, y), (x - w / 2, y, x - w / 2, y - h), (x + w / 2, y, x + w / 2, y - h)):
        c.stroke(layer, jitter_line(c, x0, y0, x1, y1, 4, 0.5), 1.0, occ_level=lvl)
    for i in range(int(18 * s)):
        xx = x + rng.uniform(-w / 2, w / 2)
        if abs(xx - (x + w * 0.12)) < 7 * s:
            continue
        yy = y - rng.uniform(2, h - 4)
        c.stroke(layer, jitter_line(c, xx, yy, xx + rng.uniform(4, 9), yy + rng.uniform(-0.5, 0.5), 3, 0.3), 0.5, occ_level=lvl)
    dx = x + w * 0.12
    c.stroke(layer, [(dx - 6 * s, y), (dx - 6 * s, y - 18 * s), (dx + 6 * s, y - 18 * s), (dx + 6 * s, y)], 1.0, occ_level=lvl)
    for k in range(7):
        c.stroke(layer, jitter_line(c, dx - 5 * s + k * 1.7 * s, y - 1, dx - 5 * s + k * 1.7 * s, y - 17 * s, 3, 0.2), 0.7, occ_level=lvl)
    # thatch roof: curved eave + many converging straw strokes
    apex = (x + rng.uniform(-3, 3), y - h - 36 * s)
    eave = [(x - w / 2 - 14 * s + t * (w + 28 * s), y - h + 4 * s * math.sin(t * math.pi) * 0 + rng.gauss(0, 0.5)) for t in np.linspace(0, 1, 18)]
    c.stroke(layer, eave, 1.2, occ_level=lvl)
    for k in range(int(46 * s)):
        t = rng.uniform(0, 1)
        ex, ey = x - w / 2 - 14 * s + t * (w + 28 * s), y - h + rng.uniform(-1, 2)
        f = rng.uniform(0.55, 0.98)
        c.stroke(layer, jitter_line(c, ex, ey, ex + (apex[0] - ex) * f, ey + (apex[1] - ey) * f, 4, 0.5), 0.55 + 0.4 * (t > 0.5), occ_level=lvl)
    c.stroke(layer, [(apex[0] - 3, apex[1] + 2), apex, (apex[0] + 3, apex[1] + 2)], 1.1, occ_level=lvl)

    def inside(px, py):
        if x - w / 2 <= px <= x + w / 2 and y - h <= py <= y:
            return True
        if y - h - 36 * s <= py <= y - h:
            t = (py - (y - h - 36 * s)) / (36 * s)
            half = (w / 2 + 14 * s) * t
            return abs(px - apex[0]) <= half
        return False

    c.occ.append(inside)


def scarecrow(c, layer, x, y, s=1.0):
    lvl = len(c.occ)
    c.stroke(layer, jitter_line(c, x, y, x + 1, y - 62 * s, 4, 0.4), 1.2, occ_level=lvl)
    c.stroke(layer, jitter_line(c, x - 22 * s, y - 44 * s, x + 22 * s, y - 46 * s, 4, 0.4), 1.1, occ_level=lvl)
    head = [(x + math.cos(a) * 6 * s, y - 56 * s + math.sin(a) * 6 * s) for a in np.linspace(0, 2 * math.pi, 12)]
    c.stroke(layer, head, 1.0, occ_level=lvl)
    c.stroke(layer, jitter_line(c, x - 13 * s, y - 60 * s, x + 13 * s, y - 61 * s, 3, 0.3), 1.3, occ_level=lvl)
    c.stroke(layer, [(x - 7 * s, y - 61 * s), (x - 4 * s, y - 70 * s), (x + 5 * s, y - 70 * s), (x + 7 * s, y - 61 * s)], 1.1, occ_level=lvl)
    for k in range(12):  # ragged kurta
        xx = x + c.rng.uniform(-10, 10) * s
        c.stroke(layer, jitter_line(c, xx, y - 44 * s, xx + c.rng.uniform(-3, 3), y - c.rng.uniform(22, 30) * s, 3, 0.4), 0.6, occ_level=lvl)
    for side in (-1, 1):
        for k in range(3):
            c.stroke(layer, jitter_line(c, x + side * 22 * s, y - 45 * s, x + side * (24 + k) * s, y - (40 - k * 3) * s, 2, 0.3), 0.5, occ_level=lvl)


def bird(c, layer, x, y, s=1.0):
    c.stroke(layer, [(x - 6 * s, y - 2 * s), (x - 3 * s, y - 3.2 * s), (x, y), (x + 3 * s, y - 3.5 * s), (x + 7 * s, y - 2.5 * s)], 0.8)


def grass(c, layer, x, y, h, n=None, w=0.7):
    n = n or c.rng.randint(3, 7)
    for _ in range(n):
        a = -math.pi / 2 + c.rng.gauss(0, 0.35)
        hh = h * c.rng.uniform(0.5, 1.1)
        bend = c.rng.gauss(0, 0.25)
        pts = [(x + c.rng.uniform(-2, 2), y)]
        for k in range(1, 4):
            t = k / 3
            pts.append((pts[0][0] + math.cos(a + bend * t) * hh * t, y + math.sin(a + bend * t) * hh * t))
        c.stroke(layer, pts, w)


def wheat_head(c, layer, x, y, ang, length, s=1.0, awns=True, w=0.8):
    """An ear of wheat: paired grains along a rachis, with awns."""
    ca, sa = math.cos(ang), math.sin(ang)
    nx, ny = -sa, ca
    n = max(5, int(length / (5 * s)))
    for i in range(n):
        t = i / n
        px, py = x + ca * length * t, y + sa * length * t
        g = 3.4 * s * (1 - 0.35 * t)
        for side in (-1, 1):
            gx, gy = px + nx * side * g * 0.9 + ca * g * 0.6, py + ny * side * g * 0.9 + sa * g * 0.6
            pts = [(gx + math.cos(a) * g * (1.0 if abs(math.sin(a)) < 0.7 else 0.6) * ca - math.sin(a) * g * 0.55 * nx,
                    gy + math.cos(a) * g * sa - math.sin(a) * g * 0.55 * ny) for a in np.linspace(0, 2 * math.pi, 9)]
            c.stroke(layer, pts, w)
            if awns and c.rng.random() < 0.8:
                l2 = length * c.rng.uniform(0.25, 0.45)
                aa = ang + side * c.rng.uniform(0.15, 0.35)
                c.stroke(layer, jitter_line(c, gx, gy, gx + math.cos(aa) * l2, gy + math.sin(aa) * l2, 5, 0.3), w * 0.55)
    c.stroke(layer, jitter_line(c, x - ca * 2, y - sa * 2, x + ca * length, y + sa * length, 4, 0.2), w * 0.8)


# ----------------------------------------------------------------------------------------------- scenes
def hero():
    W, H = 1600, 720
    c = Canvas(W, H, seed=11)

    def lens(x, y):
        dx, dy = (x - 800) / 830, (y - 380) / 330
        if dy < 0:
            dy *= 0.55  # the sky side stays open so the trees can rise
        r = math.sqrt(dx * dx + dy * dy) + 0.05 * math.sin(x / 23 + 2 * math.sin(y / 17)) * math.cos(y / 31)
        return float(np.clip((1.0 - r) / 0.22, 0, 1))

    def thr(x, y):
        return 0.3 + 0.35 * (0.5 + 0.5 * math.sin(x / 31 + 2 * math.sin(y / 47))) * (0.5 + 0.5 * math.sin(y / 19 + 1.7 * math.sin(x / 53)))

    c.mask = lens
    c.cut = lambda x, y: lens(x, y) < thr(x, y)
    rng = c.rng
    # ---------------- front-most shapes first (they occlude everything drawn after them)
    herd = [(430, 612, 3.6, 1, True), (640, 548, 2.5, 1, True), (722, 530, 2.3, 1, True), (806, 556, 2.6, -1, True),
            (884, 532, 2.2, 1, True), (955, 552, 2.4, 1, False), (1012, 522, 1.9, -1, True), (762, 506, 1.7, 1, True),
            (852, 500, 1.6, 1, True), (1078, 536, 2.0, 1, True), (598, 510, 1.6, -1, True), (930, 492, 1.4, 1, True),
            (1122, 500, 1.4, -1, True), (522, 474, 1.25, 1, True), (1182, 472, 1.1, 1, True)]
    for (x, y, sc, f, g) in sorted(herd, key=lambda t: -t[1]):
        sheep(c, "herd", x, y, sc, f, grazing=g)
    scarecrow(c, "mid", 1150, 392, 1.05)
    tree(c, "trees_r", 1290, 470, 430, 370, dens=1.35, light=(-0.8, -0.6))
    ground_shadow(c, "trees_r", 1300, 474, 210, 26, 1.1)
    bush(c, "trees_r", 1515, 440, 46, 1.2)
    bush(c, "trees_r", 1085, 418, 30)
    tree(c, "trees_l", 300, 430, 330, 310, dens=1.3, light=(-0.6, -0.8))
    ground_shadow(c, "trees_l", 318, 434, 160, 22, 1.0)
    bush(c, "trees_l", 470, 418, 34, 1.2)
    bush(c, "trees_l", 150, 420, 40, 1.2)
    hut(c, "mid", 760, 330, 0.8)
    bare_tree(c, "trees_l", 92, 452, 82, -math.pi / 2 + 0.06, 7, 2.8)
    # ---------------- distant hills with contour hatching + small bushes on the ridges
    xs = np.arange(0, W + 1, 6)
    ridges = []
    for k, (base, amp, dens) in enumerate(((262, 30, 0.55), (296, 22, 0.75), (330, 12, 0.9))):
        ridge = base + noise1d(c.np, len(xs), 30, amp * 3.2) + np.sin(xs / W * math.pi * (1.3 + k * 0.45) + k * 1.7) * amp
        ridges.append(ridge)
        segs, cur = [], []
        for x, y in zip(xs, ridge):
            if rng.random() < 0.03:
                if len(cur) > 1:
                    segs.append(cur)
                cur = []
            else:
                cur.append((float(x), float(y) + rng.gauss(0, 0.35)))
        segs.append(cur)
        for sgm in segs:
            if len(sgm) > 1 and c.keep(*sgm[len(sgm) // 2]):
                c.stroke("far", sgm, 0.8)
        for j in range(1, 7):
            off = j * (2.6 + j * 1.4)
            for x0 in range(0, W, 9):
                if rng.random() > dens * (1 - j / 7.5) or not c.keep(x0, base + off):
                    continue
                i0 = x0 // 6
                L = rng.randint(3, 9)
                slope = float(ridge[min(len(xs) - 1, i0 + L)] - ridge[i0])
                seg = [(float(xs[i]), float(ridge[i] + off + rng.gauss(0, 0.45) + slope * 0.15)) for i in range(i0, min(len(xs), i0 + L))]
                if len(seg) > 1:
                    c.stroke("far", seg, 0.45, 0.85)
        for _ in range(int(16 - k * 4)):
            bx = rng.uniform(60, W - 60)
            i = int(bx // 6)
            if c.keep(bx, ridge[i]):
                bush(c, "far", bx, float(ridge[i]) - 3, rng.uniform(6, 12) - k, 0.9)
    # ---------------- a distant furrowed field (cultivated band) below the last ridge
    last = ridges[-1]
    vp = (W * 0.5, 210)
    for k in range(-40, 41):
        x_top = 420 + (k + 40) / 80 * 760
        i = int(np.clip(x_top // 6, 0, len(xs) - 1))
        y0 = float(last[i]) + 8
        y1 = y0 + 34 + 10 * math.cos(k / 12)
        dx = (x_top - vp[0]) / (y0 - vp[1]) * (y1 - y0)
        if c.keep(x_top, y0):
            c.stroke("field", jitter_line(c, x_top, y0, x_top + dx, y1, 5, 0.3), 0.45, 0.9)
    # ---------------- meadow: strokes follow gentle undulations; long and pale far off, short and sparse in front
    for _ in range(4600):
        x, y = rng.uniform(0, W), 345 + (H - 345) * rng.random() ** 1.6
        depth = (y - 345) / (H - 345)
        patch = 0.5 + 0.5 * math.sin(x / 150 + math.sin(y / 55)) * math.cos(y / 48 + x / 420)
        if rng.random() > (0.25 + 0.6 * patch) * (1 - 0.55 * depth) or not c.keep(x, y):
            continue
        L = 15 - 7 * depth + rng.uniform(-3, 6)
        tilt = 0.1 * math.sin(x / 110 + y / 80) - 0.06 * (x - W / 2) / W * (1 - depth)
        mx, my = x + L * 0.5 * math.cos(tilt), y + L * 0.5 * math.sin(tilt) + rng.gauss(0, 0.5)
        c.stroke("field", [(x, y), (mx, my), (x + L * math.cos(tilt), y + L * math.sin(tilt))], 0.4 + 0.2 * depth, 0.8)
    # ---------------- foreground tufts: tall clumps that dissolve at the lower edge
    for _ in range(70):
        gx, gy = rng.uniform(80, W - 80), rng.uniform(585, H - 20)
        for _ in range(rng.randint(3, 7)):
            x, y = gx + rng.gauss(0, 13), gy + rng.gauss(0, 4)
            if c.keep(x, y):
                grass(c, "fore", x, y, 9 + (y - 580) / 6, n=rng.randint(4, 9), w=0.55 + (y - 580) / 450)
    for _ in range(190):
        x, y = rng.uniform(0, W), rng.uniform(440, H)
        if c.keep(x, y):
            grass(c, "fore", x, y, 3 + (y - 430) / 24, n=rng.randint(2, 4), w=0.45 + (y - 430) / 700)
    for (x, y, sc) in ((640, 118, 1.3), (670, 106, 1.0), (703, 126, 1.1), (1010, 84, 0.9), (1036, 96, 0.75), (540, 150, 0.8)):
        bird(c, "sky", x, y, sc)
    order = ["sky", "far", "field", "mid", "trees_l", "trees_r", "herd", "fore"]
    n = c.svg(OUT / "etch-hero.svg", order, cls="etch")
    c.preview(PREV / "preview-hero.png", order, 0.6)
    return n


def vignette_village():
    c = Canvas(520, 300, seed=21)
    c.mask = lambda x, y: float(np.clip(1.3 - (((x - 260) / 270) ** 2 + ((y - 165) / 150) ** 2) ** 1.5, 0, 1))
    hut(c, "a", 300, 205, 1.05)
    tree(c, "a", 140, 215, 170, 165, dens=1.3)
    bush(c, "a", 420, 200, 22)
    for _ in range(500):
        x, y = c.rng.uniform(0, 520), c.rng.uniform(200, 300)
        if c.keep(x, y):
            grass(c, "a", x, y, 3 + (y - 200) / 14, w=0.5)
    for k in range(5):
        y = 182 + k * 4
        c.stroke("a", jitter_line(c, 360, y, 520, y + 3, 8, 0.6), 0.45, 0.8)
    bird(c, "a", 380, 70, 1.0)
    bird(c, "a", 405, 62, 0.8)
    c.svg(OUT / "etch-village.svg", ["a"], ids=False, cls="etch")
    c.preview(PREV / "preview-village.png", ["a"], 1.0)


def vignette_field():
    c = Canvas(520, 300, seed=31)
    c.mask = lambda x, y: float(np.clip(1.3 - (((x - 260) / 270) ** 2 + ((y - 165) / 150) ** 2) ** 1.5, 0, 1))
    scarecrow(c, "a", 330, 200, 1.4)
    tree(c, "a", 95, 150, 120, 95, dens=1.2)
    vp = (300, 120)
    for k in range(-14, 15):
        ang = k * 0.09
        pts = [(vp[0] + math.tan(ang) * (y - vp[1]) * 2.2, y) for y in np.linspace(vp[1] + 8, 300, 30)]
        c.stroke("a", [p for p in pts if c.keep(*p)], 0.6)
        for p in pts[4::3]:
            if c.keep(*p):
                grass(c, "a", p[0], p[1], 2 + (p[1] - vp[1]) / 20, n=3, w=0.5)
    for k in range(4):
        c.stroke("a", jitter_line(c, 0, 118 + k * 3, 520, 116 + k * 4, 9, 0.8), 0.45, 0.8)
    c.svg(OUT / "etch-field.svg", ["a"], ids=False, cls="etch")
    c.preview(PREV / "preview-field.png", ["a"], 1.0)


def vignette_sheaf():
    c = Canvas(520, 300, seed=41)
    c.mask = lambda x, y: float(np.clip(1.35 - (((x - 260) / 270) ** 2 + ((y - 150) / 160) ** 2) ** 1.5, 0, 1))
    tie = (260, 205)
    for k in range(-9, 10):
        ang = -math.pi / 2 + k * 0.075 + c.rng.gauss(0, 0.02)
        top = (tie[0] + math.cos(ang) * 120, tie[1] + math.sin(ang) * 120)
        c.stroke("a", jitter_line(c, tie[0] - math.cos(ang) * 70, tie[1] - math.sin(ang) * 70, *top, 6, 0.4), 0.7)
        wheat_head(c, "a", *top, ang + c.rng.gauss(0, 0.05), 46, 1.05)
    for k in range(5):
        c.stroke("a", jitter_line(c, tie[0] - 16, tie[1] - 4 + k * 2.5, tie[0] + 16, tie[1] - 5 + k * 2.5, 3, 0.4), 1.2)
    for _ in range(260):
        x, y = c.rng.uniform(60, 460), c.rng.uniform(262, 300)
        if c.keep(x, y):
            grass(c, "a", x, y, 5, w=0.5)
    c.svg(OUT / "etch-sheaf.svg", ["a"], ids=False, cls="etch")
    c.preview(PREV / "preview-sheaf.png", ["a"], 1.0)


def wheat_ear():
    """Large engraved wheat ear for the statistics section: shaded grains overlapping upward, long awns, bladed stem."""
    W, H = 320, 960
    c = Canvas(W, H, seed=51)
    rng = c.rng
    LX, LY = -0.6, -0.8  # light from the upper left

    def axis(t):
        return 160 + math.sin(t * math.pi * 1.1) * 9 + t * 8, 600 - t * 440

    def tangent(t):
        x0, y0 = axis(max(0.0, t - 0.01)); x1, y1 = axis(min(1.0, t + 0.01))
        L = math.hypot(x1 - x0, y1 - y0)
        return (x1 - x0) / L, (y1 - y0) / L

    # rachis
    c.stroke("a", [axis(t) for t in np.linspace(0, 1, 40)], 1.2)
    N = 17
    for k in range(N):
        t = 0.02 + k / (N - 1) * 0.93
        side = 1 if k % 2 else -1
        bx, by = axis(t)
        tx, ty = tangent(t)
        for j, off in enumerate((0.32, 0.68, 1.0)):
            if t > 0.86 and j == 2:
                continue
            ang = math.atan2(ty, tx) + side * off
            dx, dy = math.cos(ang), math.sin(ang)
            g = 58 * (1 - 0.42 * t) * (1 - 0.1 * j)
            gw = 0.5 * g
            cx_, cy_ = bx + dx * g * 0.5 + tx * g * 0.12, by + dy * g * 0.5 + ty * g * 0.12
            nx, ny = -dy, dx
            lvl = len(c.occ)

            def P(u, v):
                return cx_ + dx * u * g * 0.5 + nx * v, cy_ + dy * u * g * 0.5 + ny * v

            def width(u):
                return gw / 2 * math.sqrt(max(0.0, 1 - u * u)) * (1.05 - 0.3 * u)

            outline = [P(math.cos(a), math.copysign(width(math.cos(a)), math.sin(a))) for a in np.linspace(0, 2 * math.pi, 22)]
            c.stroke("a", outline, 0.95, occ_level=lvl)
            c.stroke("a", [P(u, width(u) * 0.08) for u in np.linspace(-0.85, 0.8, 8)], 0.55, 0.9, occ_level=lvl)
            shade_side = 1 if (nx * LX + ny * LY) < 0 else -1
            for h in range(3 + (j == 0)):
                f = 0.88 - h * 0.17
                c.stroke("a", [P(u, shade_side * width(u) * f) for u in np.linspace(-0.75 + h * 0.08, 0.7 - h * 0.1, 7)], 0.5, 0.9, occ_level=lvl)
            for h in range(5):
                u = -0.55 + h * 0.25
                w0 = width(u)
                c.stroke("a", [P(u, shade_side * w0 * 0.95), P(u + 0.12, shade_side * w0 * 0.35)], 0.45, 0.8, occ_level=lvl)
            tipx, tipy = P(1.0, 0)
            if j < 2 or rng.random() < 0.6:
                L = (150 + 50 * rng.random()) * (1 - 0.4 * t)
                pts, x, y = [], tipx, tipy
                for s_ in np.linspace(0, 1, 9):
                    m = min(1.0, s_ * 1.25)
                    ax, ay = dx * (1 - m) + tx * m, dy * (1 - m) + ty * m
                    al = math.hypot(ax, ay)
                    x += ax / al * L / 8 + side * 0.4 * s_
                    y += ay / al * L / 8
                    pts.append((x + rng.gauss(0, 0.2), y))
                c.stroke("a", [(tipx, tipy)] + pts, 0.6, occ_level=lvl)
            c.occ.append(lambda px, py, cx_=cx_, cy_=cy_, dx=dx, dy=dy, g=g, gw=gw:
                         (((px - cx_) * dx + (py - cy_) * dy) / (g * 0.5)) ** 2 + (((px - cx_) * -dy + (py - cy_) * dx) / (gw * 0.5)) ** 2 < 1)
    # stem with a node and two twisting blades
    stem = [(160 + math.sin(u * 2.0) * 5 - u * 2, H - 10 - u * (H - 610)) for u in np.linspace(0, 1, 60)]
    c.stroke("a", stem, 1.5)
    c.stroke("a", [(x + 3.2, y) for x, y in stem], 0.8, 0.85)
    ny_ = 700
    c.stroke("a", [(154, ny_), (167, ny_ - 1)], 1.2)
    for side, y0, span, drop in ((-1, 760, 120, 160), (1, 700, 105, 120)):
        e1, e2 = [], []
        for t in np.linspace(0, 1, 30):
            x = 160 + side * t * span
            y = y0 - math.sin(t * math.pi * 0.8) * 90 + t * t * drop
            w = 9 * math.sin(math.pi * min(1.0, t * 1.15)) * (1 - 0.6 * t)
            e1.append((x, y - w)); e2.append((x + side * 2, y + w * 0.6))
        c.stroke("a", e1, 1.0)
        c.stroke("a", e2, 0.8)
        for k in range(1, 4):
            f = k / 4
            c.stroke("a", [(a[0] * (1 - f) + b[0] * f, a[1] * (1 - f) + b[1] * f) for a, b in zip(e1[1:-3], e2[1:-3])], 0.45, 0.85)
    for _ in range(26):
        x, y = rng.uniform(70, 250), rng.uniform(925, 950)
        grass(c, "a", x, y, rng.uniform(5, 13), n=rng.randint(3, 6), w=0.6)
    c.svg(OUT / "etch-ear.svg", ["a"], ids=False, cls="etch")
    c.preview(PREV / "preview-ear.png", ["a"], 0.7)


def emblem():
    """Tiny wheat-sheaf emblem for the logotype."""
    c = Canvas(120, 90, seed=61)
    tie = (60, 60)
    for k in range(-4, 5):
        ang = -math.pi / 2 + k * 0.17
        top = (tie[0] + math.cos(ang) * 30, tie[1] + math.sin(ang) * 30)
        c.stroke("a", [(tie[0] - math.cos(ang) * 22, tie[1] - math.sin(ang) * 22), top], 1.0)
        wheat_head(c, "a", *top, ang, 17, 0.62, awns=True, w=0.9)
    c.stroke("a", [(53, 58), (67, 58)], 1.6)
    c.stroke("a", [(53, 62), (67, 62)], 1.6)
    c.svg(OUT / "etch-emblem.svg", ["a"], ids=False, cls="etch")
    c.preview(PREV / "preview-emblem.png", ["a"], 3.0)


if __name__ == "__main__":
    print("hero strokes:", hero())
    vignette_village()
    vignette_field()
    vignette_sheaf()
    wheat_ear()
    emblem()
    for f in sorted(OUT.glob("etch-*.svg")):
        print(f.name, f.stat().st_size // 1024, "KB")
