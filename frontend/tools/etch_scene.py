"""Second-generation etching: clump-shaded trees, woolly grazing sheep, contour-hatched rolling hills.

The tone of every mark comes from a tiny 3-D model of each shape (spheres for foliage clumps, a superellipsoid for a
sheep's fleece) lit from the upper left, with cast shadows between clumps. Marks follow the surface (loops wind around
each clump, hatching follows a hill's contours), which is what makes a pen drawing read as volume.

    python etch_scene.py      -> src/assets/etch-hero.svg (+ tools/preview-hero.png)
"""
from __future__ import annotations

import math

import numpy as np

from etch import OUT, PREV, Canvas, bare_tree, bird, grass, hut, jitter_line, leaf_c, noise1d

L2 = np.array([-0.72, -0.69])                 # towards the light, screen space (upper left)
L3 = np.array([-0.52, -0.6, 0.6])
L3 /= np.linalg.norm(L3)


# ----------------------------------------------------------------------------------------------- marks
def loops(c, x, y, size, ang, n=2):
    """Cursive chain of loops ('eee'): the classic pen mark for massed foliage."""
    d = size / 2
    r = d / 1.9
    ca, sa = math.cos(ang), math.sin(ang)
    pts = []
    steps = 5 * n
    for i in range(steps + 1):
        t = i / steps * n * 2 * math.pi
        u = r * t - d * math.sin(t) - r * n * math.pi
        v = -d * math.cos(t) * 0.7
        u += c.rng.gauss(0, 0.12 * d)
        v += c.rng.gauss(0, 0.12 * d)
        pts.append((x + u * ca - v * sa, y + u * sa + v * ca))
    return pts


def scallop(c, x, y, size, ang):
    """Open arc, cupped away from the light: how an engraver hints at a sunlit bunch of leaves."""
    a0 = math.atan2(L2[1], L2[0]) + math.pi - 1.2 + c.rng.gauss(0, 0.35)
    span = c.rng.uniform(1.8, 2.6)
    r = size / 2
    return [(x + math.cos(a0 + span * i / 4) * r, y + math.sin(a0 + span * i / 4) * r * 0.75) for i in range(5)]


def hatch(c, x, y, L, ang):
    return [(x - math.cos(ang) * L / 2, y - math.sin(ang) * L / 2),
            (x + math.cos(ang) * L / 2 + c.rng.gauss(0, 0.3), y + math.sin(ang) * L / 2 + c.rng.gauss(0, 0.3))]


# ----------------------------------------------------------------------------------------------- tree
def tree2(c, layer, cx, base_y, width, height, *, trunk=0.33, lean=0.0, clumps=None, holes=3, grid=5.0, dens=1.0,
          limbs=4, trunk_w=None, shadow=True, sprigs=1.0):
    rng = c.rng
    lvl = len(c.occ)
    ms = min(1.0, max(0.42, width / 380))      # mark scale: small (distant) trees get finer marks
    grid = grid * (0.62 + 0.38 * ms)
    top = base_y - height
    can_bot = base_y - height * trunk
    ry_c = (can_bot - top) / 2
    can_cy = top + ry_c
    rx_c = width / 2
    # ---- main clumps (poisson-ish inside the canopy ellipse), each a bunch of spheres
    K = clumps or max(3, int(width / 75) + 2)
    R0 = width * 0.2
    centers = []
    tries = 0
    while len(centers) < K and tries < 4000:
        tries += 1
        u, v = rng.uniform(-1, 1), rng.uniform(-1, 1)
        if u * u + v * v > 1:
            continue
        x0, y0 = cx + u * rx_c * 0.62 + lean * (can_bot - (can_cy + v * ry_c * 0.6)) * 0.25, can_cy + v * ry_c * 0.58
        if all(math.hypot(x0 - a, y0 - b) > R0 * 1.05 for a, b, _ in centers):
            centers.append((x0, y0, rng.uniform(0.85, 1.2) * R0))
    blobs = []
    for (x0, y0, R) in centers:
        z0 = (y0 - can_cy) / ry_c * 0.35 * R + rng.uniform(0, 0.5) * R
        blobs.append((x0, y0, R * 0.78, z0))
        for _ in range(rng.randint(4, 6)):
            a, dd = rng.uniform(0, 2 * math.pi), rng.uniform(0.35, 0.62) * R
            blobs.append((x0 + math.cos(a) * dd, y0 + math.sin(a) * dd * 0.85, R * rng.uniform(0.38, 0.6), z0 + rng.uniform(-0.1, 0.25) * R))
    # silhouette-breaking small clumps around the rim
    for _ in range(int(K * 2.2)):
        a = rng.uniform(math.pi * 0.95, math.pi * 2.05)
        blobs.append((cx + math.cos(a) * rx_c * rng.uniform(0.7, 0.92), can_cy + math.sin(a) * ry_c * rng.uniform(0.72, 0.95),
                      R0 * rng.uniform(0.25, 0.42), rng.uniform(-0.2, 0.2) * R0))
    if trunk > 0.15:
        # foliage hangs lower at the sides; the middle of the underside lifts so the fork of the trunk shows
        for side in (-1, 1):
            for _ in range(rng.randint(1, 2)):
                blobs.append((cx + side * rx_c * rng.uniform(0.55, 0.8), can_cy + ry_c * rng.uniform(0.55, 0.85),
                              R0 * rng.uniform(0.32, 0.48), rng.uniform(0.0, 0.3) * R0))
        arch_y = can_cy + ry_c * 0.42
        blobs = [b for b in blobs if not (abs(b[0] - cx) < rx_c * 0.24 and b[1] + b[2] * 0.6 > arch_y + ry_c * 0.5)]
    B = np.array(blobs)
    bx, by, br, bz = B[:, 0], B[:, 1], B[:, 2], B[:, 3]
    hole_list = []
    for _ in range(holes):
        for _t in range(40):
            hx, hy = cx + rng.uniform(-0.55, 0.55) * rx_c, can_cy + rng.uniform(0.0, 0.55) * ry_c
            d2 = (hx - bx) ** 2 + (hy - by) ** 2
            if (d2 < (br * 0.7) ** 2).sum() >= 2:
                hole_list.append((hx, hy, width * rng.uniform(0.012, 0.028)))
                break

    def in_hole(x, y):
        return any((x - a) ** 2 + (y - b) ** 2 < r * r for a, b, r in hole_list)

    def inside(x, y):
        return bool(((x - bx) ** 2 + (y - by) ** 2 < br * br).any()) and not in_hole(x, y)

    c.occ.append(inside)
    # ---- trunk and limbs (hidden inside the canopy except through the holes)
    tw = trunk_w or (width * 0.028 + 2.2)
    tx = cx + rng.uniform(-4, 4)
    t_top = can_bot - ry_c * 0.25
    lean_dx = lean * (base_y - t_top) * 0.35

    def axis(t):
        return tx + lean_dx * t + math.sin(t * 2.6 + cx) * tw * 0.35, base_y - (base_y - t_top) * t

    edges = []
    for side in (-1, 1):
        pts = []
        for i in range(22):
            t = i / 21
            ax, ay = axis(t)
            half = tw * (1.0 - 0.35 * t) + (max(0.0, 0.12 - t) / 0.12) ** 1.6 * tw * 1.1
            pts.append((ax + side * half + rng.gauss(0, 0.35), ay))
        edges.append(pts)
        c.stroke(layer, pts, 1.25 if side > 0 else 0.9, occ_level=lvl + 1)
    # bark: dense on the shadow side, a few marks in the light
    for _ in range(int((base_y - t_top) * tw / 5)):
        t = rng.uniform(0.02, 0.95)
        ax, ay = axis(t)
        half = tw * (1.0 - 0.35 * t)
        sidev = rng.uniform(-1, 1)
        if rng.random() > 0.1 + 0.9 * max(0.0, sidev + 0.15) ** 0.6:
            continue
        L = rng.uniform(5, 16)
        x0 = ax + sidev * half * 0.9
        c.stroke(layer, jitter_line(c, x0, ay, x0 + rng.gauss(0, 0.8) + lean_dx * L / (base_y - t_top), ay - L, 3, 0.35), 0.55, occ_level=lvl + 1)
    for _ in range(int(tw * 1.5)):  # knots and rings
        t = rng.uniform(0.1, 0.8)
        ax, ay = axis(t)
        c.stroke(layer, leaf_c(c, ax + rng.uniform(-0.5, 0.6) * tw, ay, rng.uniform(1.2, 2.4)), 0.55, occ_level=lvl + 1)
    # limbs to the clump centres
    order = sorted(centers, key=lambda p: p[1])[: limbs + 1]
    for (x1, y1, R) in order[:limbs]:
        t0 = rng.uniform(0.75, 0.98)
        x0, y0 = axis(t0)
        w0 = tw * rng.uniform(0.35, 0.6)
        mx, my = (x0 + x1) / 2 + rng.gauss(0, 10), (y0 + y1) / 2 + rng.uniform(0, 15)
        ln = []
        for side in (-1, 1):
            pts = []
            for s_ in np.linspace(0, 1, 14):
                px = (1 - s_) ** 2 * x0 + 2 * s_ * (1 - s_) * mx + s_ * s_ * x1
                py = (1 - s_) ** 2 * y0 + 2 * s_ * (1 - s_) * my + s_ * s_ * y1
                pts.append((px + side * w0 * (1 - 0.8 * s_), py + rng.gauss(0, 0.3)))
            ln.append(pts)
            c.stroke(layer, pts, 0.9 if side > 0 else 0.7, occ_level=lvl + 1)
        for k in range(10):
            s_ = rng.uniform(0.05, 0.6)
            i = int(s_ * 13)
            (ax, ay), (bx_, by_) = ln[0][i], ln[1][i]
            c.stroke(layer, [(bx_, by_), (ax * 0.4 + bx_ * 0.6, ay * 0.4 + by_ * 0.6)], 0.5, occ_level=lvl + 1)
    for hx, hy, hr in hole_list:  # twigs seen through the gaps
        a = rng.uniform(-2.6, -0.5)
        c.stroke(layer, jitter_line(c, hx - math.cos(a) * hr * 1.2, hy - math.sin(a) * hr * 1.2, hx + math.cos(a) * hr * 1.2, hy + math.sin(a) * hr * 1.2, 3, 0.3), 1.0, occ_level=lvl + 1)
    # ---- foliage tone on a jittered grid
    xs = np.arange(cx - rx_c * 1.05, cx + rx_c * 1.05, grid)
    ys = np.arange(top - 10, can_bot + ry_c * 0.25, grid)
    X, Y = np.meshgrid(xs, ys)
    X = X.ravel() + c.np.uniform(-grid / 2, grid / 2, X.size)
    Y = Y.ravel() + c.np.uniform(-grid / 2, grid / 2, Y.size)

    def surface(X, Y):
        dx, dy = X[:, None] - bx, Y[:, None] - by
        d2 = dx * dx + dy * dy
        ins = d2 < br * br
        h = np.sqrt(np.clip(br * br - d2, 0, None))
        z = np.where(ins, bz + h, -np.inf)
        o = np.argsort(-z, axis=1)
        b1, b2 = o[:, 0], o[:, 1]
        idx = np.arange(len(X))
        return z[idx, b1], z[idx, b2], b1, dx[idx, b1], dy[idx, b1], h[idx, b1]

    z1, z2, b1, dX, dY, hh = surface(X, Y)
    ok = np.isfinite(z1)
    X, Y, z1, z2, b1, dX, dY, hh = X[ok], Y[ok], z1[ok], z2[ok], b1[ok], dX[ok], dY[ok], hh[ok]
    r1 = br[b1]
    nrm = np.stack([dX / r1, dY / r1, hh / r1], 1)
    lam = np.clip(nrm @ L3, 0, 1)
    # cast shadow from clumps nearer the light
    qz, _, _, _, _, _ = surface(X + L2[0] * r1 * 0.32, Y + L2[1] * r1 * 0.32)
    shad = (qz > z1 + 0.04 * r1).astype(float)
    crease = np.where(np.isfinite(z2), np.clip(1 - (z1 - z2) / (0.3 * r1), 0, 1), 0.0)
    under = np.clip((Y - can_cy) / ry_c, 0, 1) ** 1.6
    side = np.clip((X - cx) / rx_c * 0.5 + 0.5, 0, 1)
    wob = 0.06 * np.sin(X / 17 + np.sin(Y / 23) * 2) * np.cos(Y / 13 + X / 41)
    tone = 0.08 + 0.6 * (1 - lam) + 0.3 * shad + 0.16 * crease + 0.22 * under + 0.1 * side + wob + c.np.normal(0, 0.06, len(X))
    tone = np.clip(tone * dens, 0, 1)
    tang = np.arctan2(dY, dX) + math.pi / 2
    for i in range(len(X)):
        x, y, t = float(X[i]), float(Y[i]), float(tone[i])
        if in_hole(x, y) or c.hidden(x, y, lvl) or not c.keep(x, y):
            continue
        p = 0.04 if t < 0.26 else min(1.0, (t - 0.2) * 1.45)
        if rng.random() > p:
            continue
        ta = float(tang[i])
        ang = math.atan2(math.sin(ta) * 0.55, math.cos(ta) * 0.55 + 0.45 * (1 if math.cos(ta) >= 0 else -1)) + rng.gauss(0, 0.25)
        if t < 0.42:
            c.stroke(layer, scallop(c, x, y, (2.0 + 3.0 * t) * ms, ang), 0.45 + 0.4 * t, occ_level=lvl)
        elif t < 0.7:
            c.stroke(layer, loops(c, x, y, (3.0 + 3.4 * t) * ms, ang, n=2), 0.45 + 0.35 * t, occ_level=lvl)
        else:
            c.stroke(layer, loops(c, x, y, (3.8 + 3.0 * t) * ms, ang, n=3 if rng.random() < 0.5 else 2), 0.55 + 0.4 * t, occ_level=lvl)
            if t > 0.8:
                for k in range(2):
                    c.stroke(layer, hatch(c, x + rng.uniform(-2, 2), y + rng.uniform(-2, 2), (5 + 4 * t) * ms, 0.75 + rng.gauss(0, 0.1)), 0.5, occ_level=lvl)
            if t > 0.9:
                c.stroke(layer, hatch(c, x, y, 5, 2.4 + rng.gauss(0, 0.1)), 0.5, occ_level=lvl)
    # ---- leafy rim: small leaf marks just outside the silhouette, heavier away from the light
    for (x0, y0, r, _z) in blobs:
        for _ in range(int(r / 2.4 * sprigs)):
            a = rng.uniform(0, 2 * math.pi)
            ex, ey = x0 + math.cos(a) * r, y0 + math.sin(a) * r
            if inside(ex + math.cos(a) * 2.5, ey + math.sin(a) * 2.5) or c.hidden(ex, ey, lvl) or not c.keep(ex, ey):
                continue
            sh = 0.5 + 0.5 * (math.cos(a) * -L2[0] + math.sin(a) * -L2[1])
            if rng.random() > 0.3 + 0.6 * sh:
                continue
            for _k in range(rng.randint(1, 3)):
                o = rng.uniform(-1, 4)
                c.stroke(layer, leaf_c(c, ex + math.cos(a) * o * ms + rng.gauss(0, 2 * ms), ey + math.sin(a) * o * ms + rng.gauss(0, 2 * ms), (1.5 + 1.5 * sh) * ms), 0.5 + 0.4 * sh, occ_level=lvl)
    # trunk occluder (the canopy occluder is already registered)
    c.occ.append(lambda x, y, e0=edges[0], e1=edges[1], by_=base_y, tt=t_top: tt < y < by_ and _between(x, y, e0, e1))
    if shadow:
        cast_shadow(c, layer, tx + width * 0.16, base_y + 3, width * 0.5, max(10, height * 0.06))
    return inside


def _between(x, y, e0, e1):
    # edges are sampled bottom->top with equal steps; find the row by y
    n = len(e0)
    t = (e0[0][1] - y) / max(1e-6, (e0[0][1] - e0[-1][1]))
    i = int(np.clip(t * (n - 1), 0, n - 1))
    return e0[i][0] <= x <= e1[i][0]


def cast_shadow(c, layer, cx, y, half_w, h):
    """Shadow on the ground: tight horizontal hatching, darkest near its centre, frayed at the ends."""
    rng = c.rng
    n = int(h / 1.6)
    for k in range(n):
        yy = y - h * 0.25 + k * 1.6
        t = (yy - y) / h
        hw = half_w * math.sqrt(max(0.0, 1 - ((t - 0.25) / 0.6) ** 2))
        if hw < 5:
            continue
        x0 = cx - hw + rng.gauss(0, 5)
        while x0 < cx + hw:
            L = rng.uniform(10, 34)
            dens = 1 - (abs(x0 - cx) / hw) ** 2
            if rng.random() < 0.25 + 0.7 * dens and c.keep(x0, yy):
                c.stroke(layer, jitter_line(c, x0, yy, min(cx + hw, x0 + L), yy + rng.gauss(0, 0.5), 6, 0.35), 0.5 + 0.25 * dens, 0.95)
            x0 += L + rng.uniform(1, 6)


# ----------------------------------------------------------------------------------------------- sheep
def sheep2(c, layer, x, y, s=1.0, facing=1, grazing=True):
    """A grazing sheep: superellipse fleece shaded by tiny curls, dark lowered head, thin legs, a shadow."""
    rng = c.rng
    lvl = len(c.occ)
    rx, ry = 15.0 * s, 10.2 * s
    E = 2.05

    def bpt(a):
        ca, sa = math.cos(a), math.sin(a)
        px = math.copysign(abs(ca) ** (2 / E), ca) * rx
        py = math.copysign(abs(sa) ** (2 / E), sa) * ry
        if py < 0:
            py *= 1.0 + 0.1 * (-px * facing / rx)      # rump a little higher than the shoulders
        else:
            py *= 0.88
        return x + px, y + py

    def in_body(px, py):
        u, v = (px - x) / rx, (py - y) / (ry * (0.88 if py > y else 1.08))
        return abs(u) ** E + abs(v) ** E < 1

    # head and neck first so the fleece can overlap them
    if grazing:
        hx, hy = x + facing * rx * 0.94, y + ry * 0.74
        ang = math.radians(64 if facing > 0 else 116)
    else:
        hx, hy = x + facing * rx * 1.08, y - ry * 0.3
        ang = math.radians(28 if facing > 0 else 152)
    hl, hw = 6.6 * s, 3.5 * s
    ca, sa = math.cos(ang), math.sin(ang)

    def hpt(u, v):  # u along the head (-1 poll .. 1 muzzle), v across
        wf = 1 - 0.38 * (u + 1) / 2
        return hx + (u * hl * 0.5) * ca - (v * hw * 0.5 * wf) * sa, hy + (u * hl * 0.5) * sa + (v * hw * 0.5 * wf) * ca

    lv_head = len(c.occ)
    head_out = [hpt(math.cos(t), math.sin(t)) for t in np.linspace(0, 2 * math.pi, 20)]
    c.stroke(layer, head_out, 0.75 + 0.12 * s, occ_level=lvl)
    nfh = int(4 + 2.6 * s)
    for k in range(nfh):     # dark face: hatching along the head
        v = -0.85 + 1.7 * k / max(1, nfh - 1)
        ul = math.sqrt(max(0.0, 1 - v * v))
        c.stroke(layer, [hpt(u, v + rng.gauss(0, 0.04)) for u in np.linspace(-ul * 0.92, ul * 0.85, 5)], 0.55 + 0.1 * s, occ_level=lvl)
    nch = int(2 + 1.2 * s)
    for k in range(nch):     # cross-hatch for depth
        u = -0.7 + 1.2 * k / max(1, nch - 1)
        c.stroke(layer, [hpt(u, -0.8), hpt(u + 0.1, 0.8)], 0.45, occ_level=lvl)
    ex, ey = hpt(-0.72, -facing * 0.9)
    ea = ang + math.pi + (-0.9 if facing > 0 else 0.9)
    c.stroke(layer, [(ex, ey), (ex + math.cos(ea) * 4.4 * s, ey + math.sin(ea) * 4.4 * s), (ex + math.cos(ea + 0.5) * 2.0 * s, ey + math.sin(ea + 0.5) * 2.0 * s), (ex, ey)], 0.7, occ_level=lvl)
    # legs
    yb = y + ry * 0.7
    for k, lxo in enumerate((0.58, 0.36, -0.42, -0.62)):
        lx = x + lxo * rx * facing
        Ll = (4.1 + rng.uniform(-0.3, 0.4)) * s
        dx = rng.uniform(-0.5, 0.5) * s
        wl = 1.0 + 0.3 * s
        c.stroke(layer, [(lx, yb), (lx + dx * 0.6, yb + Ll * 0.55), (lx + dx, yb + Ll)], wl, occ_level=lvl)
        if s > 3.0:
            c.stroke(layer, [(lx + 1.1 * s * 0.5, yb), (lx + 1.1 * s * 0.5 + dx * 0.6, yb + Ll * 0.5), (lx + dx + 0.5 * s * 0.5, yb + Ll * 0.95)], wl * 0.7, occ_level=lvl)
    # fleece outline: many small bumps; airy on the lit upper left
    N = int(34 + 9 * s)
    for i in range(N):
        a0, a1 = i / N * 2 * math.pi, (i + 1) / N * 2 * math.pi
        (x0, y0), (x1, y1) = bpt(a0), bpt(a1)
        am = (a0 + a1) / 2
        lit = 0.5 + 0.5 * (math.cos(am) * L2[0] + math.sin(am) * L2[1])
        if rng.random() < 0.55 * lit ** 2:
            continue
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        L = math.hypot(mx - x, my - y) or 1
        bump = rng.uniform(0.3, 0.8) * s ** 0.6
        qx, qy = mx + (mx - x) / L * bump, my + (my - y) / L * bump
        c.stroke(layer, [((1 - t) ** 2 * x0 + 2 * t * (1 - t) * qx + t * t * x1, (1 - t) ** 2 * y0 + 2 * t * (1 - t) * qy + t * t * y1)
                         for t in (0, 0.33, 0.66, 1)], 0.55 + 0.25 * (1 - lit) + 0.08 * s, occ_level=lvl)
    # fleece texture: curls placed by a shaded superellipsoid
    n_c = int(44 * s * s + 14)
    for _ in range(n_c):
        px, py = x + rng.uniform(-1, 1) * rx, y + rng.uniform(-1, 1) * ry
        if not in_body(px, py):
            continue
        u, v = (px - x) / rx, (py - y) / ry
        nz = math.sqrt(max(0.0, 1 - min(1.0, u * u + v * v)))
        lam = max(0.0, (u * L3[0] + v * L3[1] + nz * L3[2]) / math.sqrt(u * u + v * v + nz * nz + 1e-6))
        t = 0.12 + 0.75 * (1 - lam) + 0.2 * max(0.0, v) ** 1.5 + rng.gauss(0, 0.07)
        if rng.random() > max(0.0, t) ** 2.3:
            continue
        sz = (0.5 + 0.4 * rng.random()) * s ** 0.72
        if rng.random() < 0.5:
            c.stroke(layer, scallop(c, px, py, sz * 2.2, 0), 0.4 + 0.3 * t, occ_level=lvl)
        else:
            c.stroke(layer, loops(c, px, py, sz * 1.6, rng.uniform(-0.5, 0.5), n=1), 0.4 + 0.3 * t, occ_level=lvl)
    # shadowed underside: tight curls packed in the lower band, plus a couple of contour strokes along the belly
    for _ in range(int(26 * s * s * 0.5 + 10)):
        u = rng.uniform(-0.9, 0.9)
        edge = (1 - abs(u) ** E) ** (1 / E) * 0.88
        v = edge - rng.random() ** 1.6 * 0.42
        px, py = x + u * rx, y + v * ry
        if not in_body(px, py):
            continue
        c.stroke(layer, loops(c, px, py, (0.9 + 0.6 * rng.random()) * s ** 0.75, rng.uniform(-0.4, 0.4), n=1), 0.5, occ_level=lvl)
    for k in range(2):
        f = 0.62 + 0.12 * k
        pts = [(x + u * rx, y + (1 - abs(u) ** E) ** (1 / E) * 0.88 * ry * f + rng.gauss(0, 0.3)) for u in np.linspace(-0.75, 0.8, 9)]
        c.stroke(layer, pts, 0.45, 0.8, occ_level=lvl)
    # ground shadow under the body
    gy = yb + 3.9 * s
    for k in range(int(2 + s * 0.9)):
        w0 = rx * (1.05 - 0.22 * k)
        x0 = x - w0 + facing * 3 * s
        c.stroke(layer, jitter_line(c, x0, gy + k * 1.4, x0 + 2 * w0 * rng.uniform(0.6, 1.0), gy + k * 1.4 + rng.gauss(0, 0.3), 5, 0.35), 0.5, 0.85, occ_level=lvl)
    for _ in range(int(2 + 2 * s)):
        grass(c, layer, x + rng.uniform(-1.1, 1.2) * rx, gy + rng.uniform(-1.5, 1.5), (3 + rng.random() * 4) * s ** 0.55, n=rng.randint(2, 5), w=0.5)
    c.occ.append(lambda px, py, f=in_body: f(px * 1.0, py) or in_body((px - x) * 0.95 + x, (py - y) * 0.94 + y))
    c.occ.append(lambda px, py, hx=hx, hy=hy, r=hl * 0.55: (px - hx) ** 2 + (py - hy) ** 2 < r * r)


# ----------------------------------------------------------------------------------------------- land
def hill_hatch(c, layer, top, x0, x1, base, *, lines=30, step=5, tone=None, w=0.45, op=0.9, curve=0.85):
    """Contour hatching between a hill's crest `top(x)` and its foot `base`: broken strokes that follow the land."""
    rng = c.rng
    for k in range(1, lines):
        f = (k / lines) ** curve
        x = x0 + rng.uniform(0, 20)
        while x < x1:
            L = rng.uniform(16, 70)
            xs = np.arange(x, min(x1, x + L), step)
            if len(xs) < 2:
                x += L
                continue
            tt = np.array([top(v) for v in xs])
            ys = tt + (base - tt) * f + rng.gauss(0, 0.5)
            xm, ym = float(xs[len(xs) // 2]), float(ys[len(ys) // 2])
            slope = float((ys[-1] - ys[0]) / max(1.0, xs[-1] - xs[0]))
            p = tone(xm, ym, slope, f) if tone else 0.6
            if rng.random() < p and c.keep(xm, ym):
                c.stroke(layer, [(float(a), float(b) + rng.gauss(0, 0.25)) for a, b in zip(xs, ys)], w + 0.25 * max(0.0, p - 0.6), op)
            x += L + rng.uniform(3, 14)


def meadow(c, layer, y0, H, W, n=6500, dark=None):
    rng = c.rng
    for _ in range(n):
        x, y = rng.uniform(0, W), y0 + (H - y0) * rng.random() ** 1.35
        depth = (y - y0) / (H - y0)
        patch = 0.5 + 0.5 * math.sin(x / 130 + math.sin(y / 47) * 1.6) * math.cos(y / 39 + x / 380)
        d = dark(x, y) if dark else 0.0
        p = (0.18 + 0.55 * patch + 0.6 * d) * (1 - 0.45 * depth)
        if rng.random() > p or not c.keep(x, y):
            continue
        L = 20 - 11 * depth + rng.uniform(-4, 8)
        tilt = 0.12 * math.sin(x / 120 + y / 70) - 0.05 * (x - W / 2) / W + (rng.gauss(-0.5, 0.25) if depth > 0.55 and rng.random() < 0.35 else 0)
        mx, my = x + L * 0.5 * math.cos(tilt), y + L * 0.5 * math.sin(tilt) + rng.gauss(0, 0.6)
        c.stroke(layer, [(x, y), (mx, my), (x + L * math.cos(tilt), y + L * math.sin(tilt))], 0.38 + 0.22 * depth + 0.15 * d, 0.85)


def tuft(c, layer, x, y, h, n=7, w=0.6):
    """A clump of long grass blades fanning out from one root, plus a few seed heads."""
    rng = c.rng
    for _ in range(n):
        a = -math.pi / 2 + rng.gauss(0, 0.42)
        hh = h * rng.uniform(0.45, 1.1)
        bend = rng.gauss(0, 0.35)
        pts = [(x + rng.uniform(-2.5, 2.5), y)]
        for k in range(1, 5):
            t = k / 4
            pts.append((pts[0][0] + math.cos(a + bend * t) * hh * t, y + math.sin(a + bend * t) * hh * t))
        c.stroke(layer, pts, w)
    if rng.random() < 0.35:
        sx, sy = x + rng.gauss(0, 3), y - h * rng.uniform(0.9, 1.3)
        c.stroke(layer, jitter_line(c, x, y, sx, sy, 4, 0.4), w * 0.8)
        for k in range(4):
            c.stroke(layer, leaf_c(c, sx + rng.gauss(0, 1), sy + k * 1.8, 1.1), 0.5)


# ----------------------------------------------------------------------------------------------- hero
def hero():
    W, H = 1600, 760
    c = Canvas(W, H, seed=23)
    rng = c.rng

    def lens(x, y):
        dx, dy = (x - 800) / 845, (y - 420) / 345
        if dy < 0:
            dy *= 0.52
        r = math.sqrt(dx * dx + dy * dy) + 0.05 * math.sin(x / 23 + 2 * math.sin(y / 17)) * math.cos(y / 31)
        return float(np.clip((1.0 - r) / 0.2, 0, 1))

    def thr(x, y):
        return 0.28 + 0.36 * (0.5 + 0.5 * math.sin(x / 31 + 2 * math.sin(y / 47))) * (0.5 + 0.5 * math.sin(y / 19 + 1.7 * math.sin(x / 53)))

    c.mask = lens
    c.cut = lambda x, y: lens(x, y) < thr(x, y)

    def hill(x):
        return 490 - 142 * math.exp(-((x - 1010) / 300) ** 2) - 32 * math.exp(-((x - 650) / 200) ** 2)

    # ---- herd, front to back
    herd = [(548, 664, 4.3, 1, True), (690, 606, 3.0, 1, True), (775, 592, 2.9, 1, True), (870, 610, 3.3, 1, True),
            (958, 618, 3.0, 1, False), (1030, 596, 2.7, -1, True), (905, 574, 2.4, 1, True), (818, 560, 2.2, -1, True),
            (1100, 578, 2.3, 1, True), (615, 562, 2.1, 1, True), (1162, 556, 1.9, -1, True), (560, 522, 1.5, 1, True),
            (990, 530, 1.4, 1, True), (760, 516, 1.25, -1, True), (868, 452, 0.85, 1, True)]
    for (x, y, sc, f, g) in sorted(herd, key=lambda t: -t[1]):
        sheep2(c, "herd", x, y, sc, f, grazing=g)
    # ---- foreground grass (drawn over everything behind it, so it goes first)
    for _ in range(80):
        gx, gy = rng.uniform(90, W - 90), rng.uniform(640, H - 30)
        for _ in range(rng.randint(2, 5)):
            x, y = gx + rng.gauss(0, 16), gy + rng.gauss(0, 4)
            if c.keep(x, y):
                tuft(c, "fore", x, y, 12 + (y - 620) / 4.5, n=rng.randint(5, 10), w=0.5 + (y - 620) / 420)
    for _ in range(260):
        x, y = rng.uniform(0, W), rng.uniform(500, H)
        if c.keep(x, y):
            grass(c, "fore", x, y, 3 + (y - 480) / 22, n=rng.randint(2, 4), w=0.42 + (y - 480) / 700)
    # ---- trees: right group, then left group
    tree2(c, "trees_r", 1262, 578, 470, 486, trunk=0.3, lean=-0.05, holes=4, grid=5.6)
    tree2(c, "trees_r", 1478, 476, 230, 214, trunk=0.26, lean=0.06, holes=1, grid=3.8, shadow=False)
    tree2(c, "trees_r", 1555, 470, 110, 64, trunk=0.06, holes=0, grid=3.4, limbs=0, trunk_w=2, shadow=False)
    tree2(c, "trees_r", 1050, 492, 120, 62, trunk=0.08, holes=0, grid=3.4, limbs=0, trunk_w=2, shadow=False)
    tree2(c, "trees_l", 322, 522, 400, 432, trunk=0.32, lean=0.05, holes=3, grid=5.6)
    tree2(c, "trees_l", 548, 482, 210, 222, trunk=0.28, lean=-0.04, holes=1, grid=3.8, shadow=False)
    tree2(c, "trees_l", 130, 490, 150, 92, trunk=0.07, holes=0, grid=3.4, limbs=0, trunk_w=2, shadow=False)
    bare_tree(c, "trees_l", 66, 500, 92, -math.pi / 2 + 0.05, 7, 2.8)
    # ---- hedge: separate clusters of bushes along the foot of the hill, with gaps between them
    for (a, b, hmin, hmax) in ((618, 700, 0.55, 0.85), (742, 790, 0.5, 0.7), (842, 990, 0.45, 0.8)):
        hx = a
        while hx < b:
            wv = rng.uniform(40, 84)
            tree2(c, "mid", hx, 492 + rng.uniform(-3, 4), wv, wv * rng.uniform(hmin, hmax), trunk=0.06, holes=0, grid=3.4, limbs=0,
                  trunk_w=1.5, shadow=False, sprigs=0.8)
            hx += wv * rng.uniform(0.5, 0.75)
    # ---- the village on the crest
    hut(c, "mid", 900, hill(900) + 8, 0.5)
    hut(c, "mid", 958, hill(958) + 9, 0.38)
    tree2(c, "mid", 1048, hill(1048) + 14, 64, 74, trunk=0.32, holes=0, grid=3.0, limbs=2, shadow=False, sprigs=0.7)
    tree2(c, "mid", 828, hill(828) + 12, 40, 44, trunk=0.3, holes=0, grid=3.0, limbs=1, shadow=False, sprigs=0.6)
    # ---- the meadow (in front of the hill)
    def dark(x, y):
        d = 0.0
        for (tx, ty, wv) in ((1262, 578, 470), (322, 522, 400)):
            d = max(d, math.exp(-(((x - tx - wv * 0.15) / (wv * 0.5)) ** 2) - ((y - ty - 6) / 24) ** 2))
        return d + 0.25 * math.exp(-((y - 500) / 14) ** 2)
    meadow(c, "field", 488, H, W, n=6200, dark=dark)

    # ---- rolling hill: contour hatching, darker on slopes turned from the light and at its foot
    def hill_tone(x, y, slope, f):
        lit = -slope * 3.0                       # rising to the right faces the light
        return float(np.clip(0.4 - 0.75 * lit + 0.5 * f ** 3 + 0.12 * math.sin(x / 47 + y / 23), 0.06, 0.97))
    hill_hatch(c, "hill", hill, 420, 1560, 492, lines=42, tone=hill_tone, w=0.42)
    c.occ.append(lambda x, y: 380 < x < 1580 and y > hill(x) and y < 500)
    crest = [(float(v), hill(v) + rng.gauss(0, 0.4)) for v in np.arange(430, 1560, 5)]
    for i in range(0, len(crest) - 1, 9):
        seg = crest[i: i + rng.randint(5, 12)]
        if len(seg) > 1 and c.keep(*seg[0]):
            c.stroke("hill", seg, 0.75)
    # ---- far ridges behind
    xs = np.arange(0, W + 1, 5)
    far = 338 + noise1d(c.np, len(xs), 34, 55) + np.sin(xs / 240 + 0.8) * 18

    def far_top(x):
        return float(far[int(np.clip(x // 5, 0, len(far) - 1))])

    def far_tone(x, y, slope, f):
        return float(np.clip(0.22 + 2.4 * slope + 0.35 * f ** 2, 0.04, 0.8))
    hill_hatch(c, "far", far_top, 0, W, 470, lines=16, tone=far_tone, w=0.4, op=0.75, curve=1.25)
    segs = []
    for i in range(0, len(xs) - 1, 6):
        segs.append([(float(xs[j]), float(far[j]) + rng.gauss(0, 0.3)) for j in range(i, min(len(xs), i + rng.randint(4, 9)))])
    for sg in segs:
        if len(sg) > 1 and c.keep(*sg[0]):
            c.stroke("far", sg, 0.65, 0.9)
    for _ in range(9):
        bx = rng.uniform(80, W - 80)
        if c.keep(bx, far_top(bx)):
            wv = rng.uniform(16, 34)
            tree2(c, "far", bx, far_top(bx) + 4, wv, wv * 0.8, trunk=0.25, holes=0, grid=2.6, limbs=1, shadow=False, sprigs=0.5)
    for (x, y, sc) in ((612, 132, 1.3), (642, 120, 1.0), (676, 140, 1.1), (1012, 96, 0.9), (1040, 108, 0.75), (520, 168, 0.8)):
        bird(c, "sky", x, y, sc)
    order = ["sky", "far", "hill", "mid", "field", "trees_l", "trees_r", "herd", "fore"]
    from etch import _enc
    for name in order:
        print(f"  {name:8s} {sum(len(_enc(p)) for p, _w, _o in c.layers.get(name, [])) // 1024:5d} KB")
    n = c.svg(OUT / "etch-hero.svg", order, cls="etch")
    c.preview(PREV / "preview-hero.png", order, 0.6)
    c.preview(PREV / "preview-hero-big.png", order, 1.0)
    return n


if __name__ == "__main__" and "card" not in __import__("sys").argv:
    import time

    t = time.time()
    print("hero strokes:", hero(), f"{time.time() - t:.1f}s")
    print((OUT / "etch-hero.svg").stat().st_size // 1024, "KB")


def card_vignette():
    """Business-card vignette: a thatched hut between two trees, a fence, two sheep grazing in front."""
    W, H = 560, 300
    c = Canvas(W, H, seed=71)
    rng = c.rng
    c.mask = lambda x, y: float(np.clip(1.35 - (((x - 280) / 285) ** 2 + ((y - 170) / 150) ** 2) ** 1.6, 0, 1))
    sheep2(c, "a", 318, 248, 1.55, -1, True)
    sheep2(c, "a", 372, 256, 1.75, 1, True)
    for _ in range(140):
        x, y = rng.uniform(120, 460), rng.uniform(250, 292)
        if c.keep(x, y):
            grass(c, "a", x, y, 3 + (y - 245) / 9, n=rng.randint(2, 4), w=0.5)
    # fence: posts and two rails
    for k in range(7):
        px = 150 + k * 26 + rng.uniform(-2, 2)
        c.stroke("a", jitter_line(c, px, 236 + k * 0.5, px + 0.5, 214 + k * 0.5, 3, 0.25), 1.0)
    for ry in (220, 229):
        c.stroke("a", jitter_line(c, 146, ry, 312, ry + 3, 6, 0.3), 0.8)
    hut(c, "a", 268, 212, 1.1)
    tree2(c, "a", 160, 214, 150, 150, trunk=0.3, holes=1, grid=3.4, limbs=2, shadow=False, sprigs=0.8)
    tree2(c, "a", 392, 206, 110, 120, trunk=0.3, holes=0, grid=3.2, limbs=2, shadow=False, sprigs=0.8)
    hill_hatch(c, "a", lambda x: 196 - 22 * math.exp(-((x - 330) / 120) ** 2), 90, 480, 214, lines=8, tone=lambda x, y, s_, f: 0.35 + 0.3 * f, w=0.4)
    meadow(c, "a", 214, H, W, n=700)
    for (x, y, sc) in ((300, 78, 1.0), (322, 70, 0.8), (344, 84, 0.7)):
        bird(c, "a", x, y, sc)
    c.svg(OUT / "etch-card.svg", ["a"], ids=False, cls="etch")
    c.preview(PREV / "preview-card.png", ["a"], 1.5)


if __name__ == "__main__" and "card" in __import__("sys").argv:
    card_vignette()
    print((OUT / "etch-card.svg").stat().st_size // 1024, "KB")
