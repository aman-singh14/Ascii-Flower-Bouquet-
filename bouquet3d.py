import math
import os
import random
import shutil
import sys
import time

FPS = 24
SPIN_SPEED = 0.6
TILT = 0.30
CAM_DIST = 4.0
MESSAGE = "for you ♥"
NUM_HEARTS = 18

GREENS = [22, 28, 28, 34, 35, 71, 77, 114]
PAPER = [101, 144, 187, 223, 230, 231]
RIBBON = [88, 125, 161, 197, 204, 211]
HEART_COLORS = [161, 197, 204, 205, 211, 218]
MSG_COLORS = [161, 168, 205, 211, 218, 225, 218, 211, 205, 168]
SHADE = ".:-=+*%@"
FLOWER_RAMP = "**%%%%%%"
FOLIAGE_RAMP = "  .,:;=+"
RESET = "\033[0m"
PIVOT_Y = 0.2
TAU = 2 * math.pi
PI = math.pi
PW = 0.5  # angular width of one ring of peony petals

_L = (-0.45, 0.6, 0.66)
_n = math.sqrt(sum(v * v for v in _L))
LX, LY, LZ = (v / _n for v in _L)

# 24-bit colour ramps, darkest (deep shadow) -> brightest (sunlit petal edge)
PEONY_PINK = [
    (60, 6, 32), (135, 24, 82), (198, 62, 132), (230, 108, 166),
    (244, 150, 192), (252, 186, 214), (255, 214, 232),
]
PEONY_WHITE = [
    (62, 54, 44), (138, 124, 108), (200, 186, 166), (232, 220, 198),
    (246, 238, 222), (253, 248, 236), (255, 253, 246),
]
PEONY_RED = [
    (35, 0, 6), (90, 0, 18), (145, 6, 32), (190, 18, 45),
    (222, 42, 62), (244, 88, 100), (255, 140, 145),
]
TULIP_RED = [
    (48, 2, 0), (120, 10, 4), (190, 24, 10), (232, 48, 20),
    (252, 84, 44), (255, 132, 90), (255, 186, 150),
]
TULIP_PINK = [
    (60, 0, 32), (138, 6, 76), (205, 24, 118), (236, 62, 150),
    (250, 110, 182), (255, 160, 212), (255, 205, 232),
]
TULIP_WHITE = [
    (52, 60, 64), (126, 138, 146), (196, 206, 212), (228, 234, 238),
    (243, 247, 250), (251, 253, 255), (255, 255, 255),
]
LEAF_GREEN = [
    (6, 18, 8), (14, 38, 16), (26, 64, 28), (44, 96, 40),
    (72, 130, 56), (110, 165, 82),
]
PEONY_LEAF = [
    (8, 28, 10), (16, 52, 20), (28, 80, 30), (44, 110, 42),
    (70, 140, 60), (105, 170, 85),
]
TULIP_LEAF = [
    (14, 34, 30), (28, 62, 52), (46, 92, 76), (70, 122, 100),
    (100, 150, 125), (140, 180, 155),
]
BABY = [(96, 98, 92), (170, 172, 164), (226, 228, 220), (250, 250, 244), (255, 255, 252)]
CREAM = (255, 236, 186)
TULIP_BASE_GREEN = (176, 206, 140)
TULIP_BLOTCH = (30, 6, 18)
TULIP_RAMP = "+**####@"
BABY_RAMP = ".+**"

# colour families (pink, white, red) for each flower type
PEONY_PALS = [PEONY_PINK, PEONY_WHITE, PEONY_RED]
TULIP_PALS = [TULIP_PINK, TULIP_WHITE, TULIP_RED]
BUD_PALS = [PEONY_PINK, PEONY_PINK, PEONY_RED]


def norm(v):
    m = math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2) or 1.0
    return (v[0] / m, v[1] / m, v[2] / m)


def cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def basis(axis):
    helper = (0.0, 1.0, 0.0) if abs(axis[1]) < 0.9 else (1.0, 0.0, 0.0)
    u = norm(cross(helper, axis))
    return u, cross(axis, u)


def add(p, d, k):
    return (p[0] + d[0] * k, p[1] + d[1] * k, p[2] + d[2] * k)


def lerp_rgb(stops, b):
    if b <= 0.0:
        return stops[0]
    x = b * (len(stops) - 1)
    i = int(x)
    if i >= len(stops) - 1:
        return stops[-1]
    t = x - i
    a, c = stops[i], stops[i + 1]
    return (
        int(a[0] + (c[0] - a[0]) * t),
        int(a[1] + (c[1] - a[1]) * t),
        int(a[2] + (c[2] - a[2]) * t),
    )


def mix(a, c, t):
    return (
        int(a[0] + (c[0] - a[0]) * t),
        int(a[1] + (c[1] - a[1]) * t),
        int(a[2] + (c[2] - a[2]) * t),
    )


def add_leaf(pts, base, d, facing, L, W, pal, lobed):
    side = norm(cross(facing, d))
    n = norm(cross(d, side))
    if n[0] * facing[0] + n[1] * facing[1] + n[2] * facing[2] < 0:
        n = (-n[0], -n[1], -n[2])
    for ti in range(40):
        t = ti / 39
        width = W * math.sin(math.pi * t**0.8)
        if lobed:
            width *= 0.75 + 0.25 * abs(math.sin(3 * math.pi * t))
        for wi in range(-6, 7):
            w = wi / 6
            curl = 0.02 * w * w
            p = add(add(add(base, d, L * t), side, width * w), n, curl)
            p = (p[0], p[1] - 0.06 * t * t, p[2])
            rib = -0.25 if wi == 0 else 0.0
            pts.append((p[0], p[1], p[2], n[0], n[1], n[2], pal, rib, True, None))


def build_scene():
    rnd = random.Random(21)
    pts = []
    neck = (0.0, -0.12, 0.0)

    C, D = (0.0, 0.1, 0.0), 0.6
    N = 18
    golden = math.pi * (3 - math.sqrt(5))
    kinds, dirs = [], []
    for i in range(N):
        el = math.radians(86 - 62 * math.sqrt(i / (N - 1)))
        az = i * golden + 0.3
        dirs.append([math.cos(el) * math.cos(az), math.sin(el), math.cos(el) * math.sin(az)])
        # alternate along the spiral so peonies and tulips are evenly mixed
        kinds.append("bud" if i == 7 else ("peony" if i % 2 == 0 else "tulip"))

    # push heads apart on the dome, by how much room each bloom needs
    room = {"peony": 0.17, "tulip": 0.09, "bud": 0.06}
    min_el = math.sin(math.radians(24))
    for _ in range(120):
        for a in range(N):
            for b in range(a + 1, N):
                da, db = dirs[a], dirs[b]
                dot = da[0] * db[0] + da[1] * db[1] + da[2] * db[2]
                want = (room[kinds[a]] + room[kinds[b]]) / D
                gap = math.acos(max(-1.0, min(1.0, dot)))
                if gap < want:
                    push = (want - gap) * 0.25
                    for k in range(3):
                        diff = da[k] - db[k]
                        da[k] += diff * push
                        db[k] -= diff * push
        for d in dirs:
            if d[1] < min_el:
                d[1] = min_el
            m = math.sqrt(d[0] ** 2 + d[1] ** 2 + d[2] ** 2)
            d[0], d[1], d[2] = d[0] / m, d[1] / m, d[2] / m

    def angle(a, b):
        return math.acos(max(-1.0, min(1.0, a[0] * b[0] + a[1] * b[1] + a[2] * b[2])))

    # colour each head so neighbours never share a colour family
    fam = [0] * N
    used = {k: [0, 0, 0] for k in room}
    for i in range(N):
        best, best_score = 0, 1e9
        for f_ in (0, 1, 2):
            if kinds[i] == "bud" and f_ == 1:
                continue
            clash = sum(
                max(0.0, 1.0 - angle(dirs[i], dirs[j]) / 0.95)
                for j in range(i)
                if fam[j] == f_
            )
            score = clash * 3 + used[kinds[i]][f_] * 0.6 + rnd.random() * 0.05
            if score < best_score:
                best, best_score = f_, score
        fam[i] = best
        used[kinds[i]][best] += 1

    flowers = []
    for i in range(N):
        d = tuple(dirs[i])
        kind = kinds[i]

        if kind == "peony":
            pos = add(C, d, D * rnd.uniform(0.95, 1.03))
            axis = norm(add(d, (rnd.uniform(-1, 1), 0, rnd.uniform(-1, 1)), 0.15))
            R = rnd.uniform(0.144, 0.16)
            pal = PEONY_PALS[fam[i]]
            stem_top = add(pos, axis, -0.8 * R)
        elif kind == "tulip":
            # nestled in among the peonies rather than standing proud of them
            pos = add(C, d, D * rnd.uniform(0.96, 1.0))
            axis = norm(add(d, (0.0, 0.4, 0.0), 1.0))
            R = rnd.uniform(0.077, 0.086)
            pal = TULIP_PALS[fam[i]]
            stem_top = pos
            pos = add(pos, axis, R * 1.2)
        else:
            pos = add(C, d, D * rnd.uniform(1.06, 1.12))
            axis = norm(add(d, (0.0, 0.5, 0.0), 1.0))
            R = rnd.uniform(0.045, 0.052)
            pal = BUD_PALS[fam[i]]
            stem_top = add(pos, axis, -0.7 * R)

        u, v = basis(axis)
        flowers.append((kind, pos, axis, u, v, pal, R, rnd.uniform(0, TAU)))

        for j in range(70):
            t = j / 69
            p = (
                stem_top[0] + (neck[0] - stem_top[0]) * t,
                stem_top[1] + (neck[1] - stem_top[1]) * t,
                stem_top[2] + (neck[2] - stem_top[2]) * t,
            )
            pts.append(
                (p[0], p[1], p[2], axis[0], 0.0, axis[2], GREENS, -0.15, True, None)
            )

    # fill the gaps between blooms with leaves and sprays of baby's breath
    occupied = [(tuple(dirs[i]), room[kinds[i]] / D) for i in range(N)]
    cands = []
    for k in range(500):
        y = min_el + (0.98 - min_el) * (k + 0.5) / 500
        r = math.sqrt(1 - y * y)
        az = k * golden
        cands.append((r * math.cos(az), y, r * math.sin(az)))

    def take(rad, y_min):
        pool = [c for c in cands if c[1] >= y_min]
        best = max(pool, key=lambda c: min(angle(c, o) - orad for o, orad in occupied))
        occupied.append((best, rad))
        return best

    babies = []
    for n_item in range(24):
        if n_item % 5 in (0, 3):
            d = take(0.1 / D, math.sin(math.radians(34)))
            tulip_leaf = n_item % 2 == 0
            rv_ = (rnd.uniform(-1, 1), rnd.uniform(-1, 0.2), rnd.uniform(-1, 1))
            dot = rv_[0] * d[0] + rv_[1] * d[1] + rv_[2] * d[2]
            tdir = norm((rv_[0] - d[0] * dot, rv_[1] - d[1] * dot, rv_[2] - d[2] * dot))
            add_leaf(
                pts,
                add(C, d, D * 0.8),
                norm(add(tdir, d, 0.5)),
                d,
                0.3 if tulip_leaf else 0.22,
                0.05 if tulip_leaf else 0.07,
                TULIP_LEAF if tulip_leaf else PEONY_LEAF,
                not tulip_leaf,
            )
        else:
            d = take(0.055 / D, min_el)
            centre = add(C, d, D * rnd.uniform(1.0, 1.08))
            for _ in range(14):
                o = norm((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1)))
                rr = 0.045 * rnd.random() ** 0.5
                p = add(centre, o, rr)
                babies.append((p[0], p[1], p[2], d[0], d[1], d[2], rnd.random()))

    for i in range(8):
        a = (i + 0.4) / 8 * 2 * math.pi
        c, s = math.cos(a), math.sin(a)
        base = (0.26 * c, 0.30, 0.26 * s)
        d = norm((c, 0.15, s))
        side = (-s, 0.0, c)
        n = norm(cross(side, d))
        L, W = 0.30, 0.07
        for ti in range(32):
            t = ti / 31
            for wi in range(-5, 6):
                w = wi / 5
                curl = 0.025 * w * w
                p = (
                    base[0]
                    + d[0] * L * t
                    + side[0] * W * math.sin(math.pi * t) * w
                    + n[0] * curl,
                    base[1] + d[1] * L * t - 0.10 * t * t + n[1] * curl,
                    base[2]
                    + d[2] * L * t
                    + side[2] * W * math.sin(math.pi * t) * w
                    + n[2] * curl,
                )
                rib = -0.25 if wi == 0 else 0.0
                pts.append(
                    (p[0], p[1], p[2], n[0], n[1], n[2], GREENS, rib, True, None)
                )

    y0, y1, r0, r1 = -0.20, 0.30, 0.06, 0.36
    k = (r1 - r0) / (y1 - y0)
    rings = 50
    for i in range(rings):
        t = i / (rings - 1)
        r = r0 + (r1 - r0) * t
        count = max(8, int(170 * r))
        for j in range(count):
            ph = (j + rnd.random()) / count * 2 * math.pi
            c, s = math.cos(ph), math.sin(ph)
            y = y0 + (y1 - y0) * t
            if t > 0.9:
                y += 0.03 * math.sin(9 * ph)
            fold = 0.3 * (abs(math.sin(5 * ph)) - 0.6)
            nn = norm((c, -k, s))
            pts.append((r * c, y, r * s, nn[0], nn[1], nn[2], PAPER, fold, False, None))

    for i in range(7):
        a = i / 7 * 2 * math.pi
        sx, sz = 0.025 * math.cos(a), 0.025 * math.sin(a)
        for j in range(40):
            t = j / 39
            pts.append(
                (
                    sx * (1 + 1.2 * t),
                    -0.20 - 0.30 * t,
                    sz * (1 + 1.2 * t),
                    math.cos(a),
                    0.0,
                    math.sin(a),
                    GREENS,
                    -0.1,
                    True,
                    None,
                )
            )

    by = -0.12
    br = r0 + k * (by - y0) + 0.01
    for j in range(90):
        ph = j / 90 * 2 * math.pi
        for dy in (-0.012, 0.0, 0.012):
            pts.append(
                (
                    br * math.cos(ph),
                    by + dy,
                    br * math.sin(ph),
                    math.cos(ph),
                    0.0,
                    math.sin(ph),
                    RIBBON,
                    0.0,
                    False,
                    None,
                )
            )
    knot = (0.0, by, br + 0.01)
    for side in (-1, 1):
        for j in range(70):
            a = j / 70 * 2 * math.pi
            lx = side * (0.07 + 0.07 * math.cos(a))
            ly = 0.04 * math.sin(a) + 0.02 * (0.07 + 0.07 * math.cos(a)) / 0.14
            for fill in (1.0, 0.7):
                pts.append(
                    (
                        knot[0] + lx * fill,
                        knot[1] + ly * fill,
                        knot[2] + 0.01,
                        side * 0.3,
                        0.2,
                        0.93,
                        RIBBON,
                        0.1,
                        True,
                        None,
                    )
                )
        for j in range(30):
            t = j / 29
            pts.append(
                (
                    knot[0] + side * 0.06 * t,
                    knot[1] - 0.15 * t,
                    knot[2] + 0.015,
                    side * 0.2,
                    0.0,
                    0.98,
                    RIBBON,
                    -0.05 + 0.05 * math.sin(t * 9),
                    True,
                    None,
                )
            )
    for dx in (-0.01, 0.0, 0.01):
        pts.append((dx, by, knot[2] + 0.02, 0, 0, 1, RIBBON, 0.2, True, "@"))

    sparkles = []
    for _ in range(30):
        a = rnd.random() * 2 * math.pi
        rr = rnd.uniform(0.75, 0.95)
        sparkles.append(
            (
                rr * math.cos(a),
                rnd.uniform(-0.3, 1.0),
                rr * math.sin(a),
                rnd.uniform(0, 6.28),
                rnd.uniform(1.5, 4.0),
            )
        )

    return pts, flowers, sparkles, (C, D * 0.82), babies


def update_hearts(hearts, dt):
    while len(hearts) < NUM_HEARTS:
        hearts.append(
            [
                random.random(),
                1.0 + random.random(),
                random.uniform(0.03, 0.08),
                random.uniform(0, 6.28),
                random.choice(HEART_COLORS),
            ]
        )
    for h in hearts:
        h[1] -= h[2] * dt
        if h[1] < 0:
            h[0], h[1], h[4] = random.random(), 1.0, random.choice(HEART_COLORS)


def render(scene, t, cols, rows, hearts):
    pts, flowers, sparkles, foliage, babies = scene
    chars = [[" "] * cols for _ in range(rows)]
    colors = [[0] * cols for _ in range(rows)]
    zbuf = [[-1e9] * cols for _ in range(rows)]

    sqrt, acos, atan2, sin, floor = math.sqrt, math.acos, math.atan2, math.sin, math.floor
    lx, ly, lz = LX, LY, LZ
    hlx, hly, hlz = norm((LX, LY, LZ + 1.0))  # half-vector for specular highlights

    view_rows = rows - 2
    scale = max(1.0, min((view_rows - 2) / 1.6, (cols - 2) / 2.9))
    sx_scale = scale * 2.0
    cx = cols / 2
    cy = 1 + 0.9 * scale

    ang = t * SPIN_SPEED
    ca, sa = math.cos(ang), math.sin(ang)
    ct, st = math.cos(TILT), math.sin(TILT)

    def project(x, y, z):
        xr = x * ca - z * sa
        zr = x * sa + z * ca
        yp = y - PIVOT_Y
        yt = yp * ct - zr * st
        zt = yp * st + zr * ct
        f = CAM_DIST / (CAM_DIST - zt)
        return int(cx + xr * f * sx_scale), int(cy - yt * f * scale), zt

    def place(p):
        x, y, z = p
        xr = x * ca - z * sa
        zr = x * sa + z * ca
        yp = y - PIVOT_Y
        yt = yp * ct - zr * st
        zt = yp * st + zr * ct
        f = CAM_DIST / (CAM_DIST - zt)
        return cx + xr * f * sx_scale, cy - yt * f * scale, zt, f

    def rv(d):
        x, y, z = d
        xr = x * ca - z * sa
        zr = x * sa + z * ca
        return (xr, y * ct - zr * st, y * st + zr * ct)

    def bbox(fx, fy, f, ext):
        rx, ry = ext * f * sx_scale, ext * f * scale
        return (
            max(0, int(fy - ry) - 1),
            min(view_rows - 1, int(fy + ry) + 1),
            max(0, int(fx - rx) - 1),
            min(cols - 1, int(fx + rx) + 1),
        )

    def plot(col, row, z, ch, color):
        if 0 <= row < view_rows and 0 <= col < cols and z > zbuf[row][col]:
            zbuf[row][col] = z
            chars[row][col] = ch
            colors[row][col] = color

    def put(row, col, z, b, pal, ramp=FLOWER_RAMP):
        b = 0.0 if b < 0.0 else (0.999 if b > 0.999 else b)
        zbuf[row][col] = z
        chars[row][col] = ramp[int(b * len(ramp))]
        colors[row][col] = pal if type(pal) is tuple else lerp_rgb(pal, b)

    def lip_glyph(tx, ty, ox, oy):
        # a curled petal edge: "~" when running across, "(" / ")" when upright
        a = atan2(ty, tx)
        if a < 0:
            a += PI
        if a < 0.45 or a > 2.69:
            return "~"
        if 1.25 < a < 1.89:
            return ")" if ox > 0 else "("
        return "/" if a < 1.57 else "\\"

    def line(row, col, z, b, pal):
        # a dark crevice or outline between petals
        b = 0.0 if b < 0.0 else (0.999 if b > 0.999 else b)
        zbuf[row][col] = z
        chars[row][col] = "."
        colors[row][col] = pal if type(pal) is tuple else lerp_rgb(pal, b)

    # ---------------------------------------------------------------- peony
    def draw_peony(fx, fy, zc, f, w, u, v, pal, R, seed, dimf):
        wx, wy, wz = w
        ux, uy, uz = u
        vx, vy, vz = v
        sxs, sys_ = f * sx_scale, f * scale
        r0, r1, c0, c1 = bbox(fx, fy, f, R * 1.3)
        R2, inv = R * R, 1.0 / R
        white = pal is PEONY_WHITE
        gw = -0.22 * R
        gcx, gcy, gcz = wx * gw, wy * gw, wz * gw
        saucer = abs(wz) > 0.06

        def lipk(k, ph):
            # lip of petal ring k at angle ph: (polar angle of lip, pos across petal, petal hash, petals in ring)
            npet = 3 + 2 * k if k > 0 else 3
            pu = ph / TAU * npet + k * 0.618 + 0.2 * sin(2 * ph + k * 2.3)
            pid = floor(pu)
            fu = pu - pid
            hx = sin(k * 12.9898 + pid * 78.233 + seed) * 43758.5453
            h = hx - floor(hx)
            if k <= 0:
                return -9.0, fu, h, npet
            return PW * (k + 0.5 * (1 - sin(PI * fu)) + 0.3 * (h - 0.5)), fu, h, npet

        for row in range(r0, r1 + 1):
            Y = (fy - row - 0.5) / sys_
            zrow = zbuf[row]
            for col in range(c0, c1 + 1):
                X = (col + 0.5 - fx) / sxs
                d2 = X * X + Y * Y
                if d2 < R2:
                    Z = sqrt(R2 - d2)
                    z = zc + Z
                    if z <= zrow[col]:
                        continue
                    nx, ny, nz = X * inv, Y * inv, Z * inv
                    lw = nx * wx + ny * wy + nz * wz
                    lu = nx * ux + ny * uy + nz * uz
                    lv = nx * vx + ny * vy + nz * vz
                    lw = 1.0 if lw > 1.0 else (-1.0 if lw < -1.0 else lw)
                    th = acos(lw)
                    ph = atan2(lv, lu) + seed
                    diff0 = nx * lx + ny * ly + nz * lz
                    edge = sqrt(d2) * inv
                    if th > 1.95:
                        # underside: green sepals cupping the bloom
                        b = (0.15 + 0.55 * (diff0 if diff0 > 0 else 0.0)) * dimf
                        if edge > 0.93 or sin(5 * ph) > 0.85:
                            line(row, col, z, b * 0.5, LEAF_GREEN)
                        else:
                            put(row, col, z, b, LEAF_GREEN)
                        continue
                    # which petal ring are we on? each ring has one scalloped lip curve
                    k0 = int(th / PW)
                    Lb, fub, hb, nb = lipk(k0 + 1, ph)
                    if th >= Lb:
                        ring, L0, fu, h1, npet = k0 + 1, Lb, fub, hb, nb
                        Ln = lipk(k0 + 2, ph)[0]
                    else:
                        La, fua, ha, na = lipk(k0, ph)
                        if th >= La:
                            ring, L0, fu, h1, npet, Ln = k0, La, fua, ha, na, Lb
                        else:
                            Lz, fuz, hz, nzz = lipk(k0 - 1, ph)
                            ring, L0, fu, h1, npet, Ln = k0 - 1, Lz, fuz, hz, nzz, La
                    d_in = (th - L0) / PW  # 0 at this petal's own lip
                    d_out = (Ln - th) / PW  # 0 where the next petal out curls over it
                    h2 = h1 * 13.37 - floor(h1 * 13.37)
                    lobe = sin(PI * fu)
                    if edge <= 0.91 + 0.06 * h1 + 0.03 * lobe:
                        # cupped petal: tilt the normal across and along it
                        sth = sqrt(1.0 - lw * lw) or 1e-6
                        rhx = (nx - lw * wx) / sth
                        rhy = (ny - lw * wy) / sth
                        rhz = (nz - lw * wz) / sth
                        tpx, tpy, tpz = wy * rhz - wz * rhy, wz * rhx - wx * rhz, wx * rhy - wy * rhx
                        ttx, tty, ttz = lw * rhx - sth * wx, lw * rhy - sth * wy, lw * rhz - sth * wz
                        kp = (0.5 - fu) * 0.35
                        kt = (0.25 - (d_in if d_in < 1.0 else 1.0)) * 0.3
                        mx = nx + tpx * kp + ttx * kt
                        my = ny + tpy * kp + tty * kt
                        mz = nz + tpz * kp + ttz * kt
                        diff = (mx * lx + my * ly + mz * lz) / (sqrt(mx * mx + my * my + mz * mz) or 1.0)
                        if diff < 0:
                            diff *= -0.25  # light glowing through thin petals
                        occ = 1.0
                        if d_out < 0.4:
                            occ = 0.28 + 0.72 * (d_out / 0.4) ** 1.5  # crescent shadow
                        occ *= 1.0 - 0.15 * (d_in if d_in < 1.0 else 1.0)
                        if ring > 0 and d_in > 0.15 and (fu < 0.06 or fu > 0.95):
                            occ *= 0.7  # where neighbouring petals overlap
                        # edge falloff: the ball darkens where it curves away / meets neighbours
                        b = (0.3 + 0.7 * diff) * occ * (0.86 + 0.28 * h2) * (0.45 + 0.55 * nz)
                        lipzone = ring > 0 and d_in < 0.13
                        if lipzone and diff0 > 0.1:
                            b += 0.12 * diff0  # sunlit curled lip
                        b *= dimf
                        bb = 0.0 if b < 0.0 else (0.999 if b > 0.999 else b)
                        clr = lerp_rgb(pal, bb)
                        if white and th < 0.7:
                            clr = mix(clr, CREAM, 0.5 * (1 - th / 0.7))
                        if edge > 0.95:
                            line(row, col, z, bb * 0.35, pal)
                        elif lipzone:
                            # bright curled lip, drawn along its own curve
                            slope = -0.25 * PW * npet * math.cos(PI * fu)
                            zbuf[row][col] = z
                            chars[row][col] = lip_glyph(
                                tpx * sth + ttx * slope, tpy * sth + tty * slope, rhx, rhy
                            )
                            colors[row][col] = clr
                        elif d_out < 0.1:
                            line(row, col, z, bb * 0.3, pal)
                        elif ring == 0 and sin(4 * ph + th * 14) > 0.8:
                            line(row, col, z, bb * 0.35, pal)
                        else:
                            put(row, col, z, b, clr)
                        continue
                if not saucer:
                    continue
                # broad outer guard petals: a ruffled saucer behind the ball
                zp = (gw - X * wx - Y * wy) / wz
                z = zc + zp
                if z <= zrow[col]:
                    continue
                qx, qy, qz = X - gcx, Y - gcy, zp - gcz
                pu_ = qx * ux + qy * uy + qz * uz
                pv_ = qx * vx + qy * vy + qz * vz
                rho = sqrt(pu_ * pu_ + pv_ * pv_) * inv
                if rho < 0.6 or rho > 1.5:
                    continue
                pg = atan2(pv_, pu_) + seed * 1.3
                g = pg / TAU * 5
                gu = g - floor(g)
                lobe = sin(PI * gu)
                rmax = 0.92 + 0.33 * sqrt(lobe) + 0.04 * sin(pg * 23)
                if rho > rmax:
                    continue
                kk = 0.35 * (rho - 0.6) / (rho * R)
                mx, my, mz = wx - qx * kk, wy - qy * kk, wz - qz * kk
                back = mz < 0
                diff = (mx * lx + my * ly + mz * lz) / (sqrt(mx * mx + my * my + mz * mz) or 1.0)
                if back:
                    diff = -diff
                if diff < 0:
                    diff *= -0.25
                occ = 1.0
                if rho < 0.9:
                    occ = 0.45 + 0.55 * (rho - 0.6) / 0.3
                b = (0.2 + 0.5 * diff) * occ
                b += 0.06 * (rho / rmax) ** 4
                if back:
                    b *= 0.72
                b *= dimf
                if rmax - rho < 0.07:
                    line(row, col, z, b * 0.45, pal)
                elif gu < 0.05 or gu > 0.95:
                    line(row, col, z, b * 0.4, pal)
                else:
                    put(row, col, z, b, pal)

    # ---------------------------------------------------------------- tulip
    def draw_tulip(fx, fy, zc, f, w, u, v, pal, R, seed, dimf):
        wx, wy, wz = w
        ux, uy, uz = u
        vx, vy, vz = v
        sxs, sys_ = f * sx_scale, f * scale
        H = R * 1.4
        iR, iH = 1.0 / R, 1.0 / H
        iR2, iH2 = iR * iR, iH * iH
        qa = (uz * uz + vz * vz) * iR2 + wz * wz * iH2
        if qa < 1e-9:
            return
        inv2a = 0.5 / qa
        white = pal is TULIP_WHITE
        r0, r1, c0, c1 = bbox(fx, fy, f, H * 1.05)
        for row in range(r0, r1 + 1):
            Y = (fy - row - 0.5) / sys_
            zrow = zbuf[row]
            for col in range(c0, c1 + 1):
                X = (col + 0.5 - fx) / sxs
                Au = X * ux + Y * uy
                Av = X * vx + Y * vy
                Aw = X * wx + Y * wy
                qb = 2 * ((Au * uz + Av * vz) * iR2 + Aw * wz * iH2)
                qc = (Au * Au + Av * Av) * iR2 + Aw * Aw * iH2 - 1
                disc = qb * qb - 4 * qa * qc
                if disc <= 0:
                    continue
                sq = sqrt(disc)
                for zz, inside in (((-qb + sq) * inv2a, False), ((-qb - sq) * inv2a, True)):
                    z = zc + zz
                    if z <= zrow[col]:
                        break
                    lu = (Au + zz * uz) * iR
                    lv = (Av + zz * vz) * iR
                    lw = (Aw + zz * wz) * iH
                    p0 = atan2(lv, lu)
                    g = (p0 + seed) / TAU * 3
                    fu = g - floor(g)
                    k = 1 - abs(2 * fu - 1)
                    tip = 0.4 + 0.6 * k ** 1.6
                    layer = 0
                    if lw > tip:
                        fu = fu + 0.5 - floor(fu + 0.5)
                        k = 1 - abs(2 * fu - 1)
                        tip = 0.3 + 0.55 * k ** 1.6
                        if lw > tip:
                            continue
                        layer = 1
                    gx = (ux * lu + vx * lv) * iR + wx * lw * iH
                    gy = (uy * lu + vy * lv) * iR + wy * lw * iH
                    gz = (uz * lu + vz * lv) * iR + wz * lw * iH
                    gl = sqrt(gx * gx + gy * gy + gz * gz) or 1.0
                    gx, gy, gz = gx / gl, gy / gl, gz / gl
                    silhouette = abs(gz) < 0.18
                    # each petal bulges as its own panel: tilt normal across it
                    rr = sqrt(lu * lu + lv * lv) or 1e-6
                    cu, cv = lu / rr, lv / rr
                    bulge = (fu - 0.5) * 0.9
                    gx += (-cv * ux + cu * vx) * bulge
                    gy += (-cv * uy + cu * vy) * bulge
                    gz += (-cv * uz + cu * vz) * bulge
                    gl = sqrt(gx * gx + gy * gy + gz * gz) or 1.0
                    gx, gy, gz = gx / gl, gy / gl, gz / gl
                    if inside:
                        gx, gy, gz = -gx, -gy, -gz
                    diff = gx * lx + gy * ly + gz * lz
                    if diff < 0:
                        diff *= -0.3
                    pid = floor(g) + 3 * layer
                    hh = sin(pid * 12.9898 + seed * 7.1) * 43758.5453
                    h = hh - floor(hh)
                    occ = 1.0
                    if layer:
                        occ *= 0.7
                    if inside:
                        occ *= 0.42
                    if fu > 0.88:
                        occ *= 0.62  # tucked under the neighbouring petal
                    if lw < -0.4:
                        occ *= 0.72 + 0.28 * (lw + 1) / 0.6
                    b = (0.28 + 0.72 * diff) * occ * (0.9 + 0.2 * h)
                    b += 0.07 * (lw if lw > 0 else 0.0)  # paler towards the tips
                    b *= 0.96 + 0.04 * sin(p0 * 41 + lw * 3)  # fine veins
                    if abs(fu - 0.5) < 0.035 and not inside:
                        b *= 0.9  # faint midrib
                    b *= dimf
                    bb = 0.0 if b < 0.0 else (0.999 if b > 0.999 else b)
                    clr = lerp_rgb(pal, bb)
                    if white and lw < -0.2:
                        clr = mix(clr, TULIP_BASE_GREEN, min(0.6, (-0.2 - lw) * 0.8))
                    if inside and lw < -0.3 and not white:
                        clr = mix(clr, TULIP_BLOTCH, min(0.7, (-0.3 - lw) * 1.5))
                    # glossy satin sheen (peonies stay matte)
                    if not inside:
                        sp = gx * hlx + gy * hly + gz * hlz
                        if sp > 0.8:
                            sp = sp**30 * 0.9 * dimf
                            if sp > 0.04:
                                clr = mix(clr, (255, 255, 255), sp if sp < 0.85 else 0.85)
                                b += sp * 0.6
                    if silhouette and not inside:
                        line(row, col, z, bb * 0.35, pal)
                    elif not inside and fu > 0.965 and lw > -0.55:
                        line(row, col, z, bb * 0.4, pal)
                    elif tip - lw < 0.1 and not inside:
                        put(row, col, z, b + 0.12, clr, TULIP_RAMP)
                    else:
                        put(row, col, z, b, clr, TULIP_RAMP)
                    break

    # ------------------------------------------------------------ peony bud
    def draw_bud(fx, fy, zc, f, w, u, v, pal, R, seed, dimf):
        wx, wy, wz = w
        ux, uy, uz = u
        vx, vy, vz = v
        sxs, sys_ = f * sx_scale, f * scale
        R2, inv = R * R, 1.0 / R
        r0, r1, c0, c1 = bbox(fx, fy, f, R)
        for row in range(r0, r1 + 1):
            Y = (fy - row - 0.5) / sys_
            zrow = zbuf[row]
            for col in range(c0, c1 + 1):
                X = (col + 0.5 - fx) / sxs
                d2 = X * X + Y * Y
                if d2 >= R2:
                    continue
                Z = sqrt(R2 - d2)
                z = zc + Z
                if z <= zrow[col]:
                    continue
                nx, ny, nz = X * inv, Y * inv, Z * inv
                lw = nx * wx + ny * wy + nz * wz
                ph = atan2(nx * vx + ny * vy + nz * vz, nx * ux + ny * uy + nz * uz) + seed
                diff = nx * lx + ny * ly + nz * lz
                diff = diff if diff > 0 else 0.0
                if lw > 0.15 + 0.45 * abs(sin(2.5 * ph)):
                    b = (0.12 + 0.88 * (0.3 + 0.7 * diff)) * (0.85 + 0.15 * sin(6 * ph))
                    put(row, col, z, b * dimf, pal)
                else:
                    b = (0.12 + 0.75 * (0.3 + 0.7 * diff)) * (0.8 + 0.2 * sin(10 * ph))
                    put(row, col, z, b * dimf, LEAF_GREEN)

    # ------------------------------------------------ foliage behind blooms
    def draw_foliage():
        (fcx, fcy, fcz), RF = foliage
        fx, fy, zc, f = place((fcx, fcy, fcz))
        sxs, sys_ = f * sx_scale, f * scale
        R2, inv = RF * RF, 1.0 / RF
        r0, r1, c0, c1 = bbox(fx, fy, f, RF)
        n_f = len(FOLIAGE_RAMP)
        for row in range(r0, r1 + 1):
            Y = (fy - row - 0.5) / sys_
            zrow = zbuf[row]
            for col in range(c0, c1 + 1):
                X = (col + 0.5 - fx) / sxs
                d2 = X * X + Y * Y
                if d2 >= R2:
                    continue
                Z = sqrt(R2 - d2)
                z = zc + Z
                if z <= zrow[col]:
                    continue
                # back to world space for a texture that spins with the bouquet
                wyv = Y * ct + Z * st
                if fcy + wyv < 0.27:
                    continue
                zr = -Y * st + Z * ct
                wxv = X * ca + zr * sa
                wzv = -X * sa + zr * ca
                nx, ny, nz = wxv * inv, wyv * inv, wzv * inv
                tex = sin(nx * 19 + 3 * sin(ny * 13)) * sin(nz * 17 + 3 * sin(nx * 11))
                vein = abs(sin(nx * 41 + nz * 37 + ny * 23))
                diff = (X * lx + Y * ly + Z * lz) * inv
                diff = diff if diff > 0 else 0.0
                b = 0.06 + 0.3 * diff + 0.1 * tex - (0.08 if vein < 0.12 else 0.0)
                b = 0.0 if b < 0.0 else (0.999 if b > 0.999 else b)
                zrow[col] = z
                chars[row][col] = FOLIAGE_RAMP[int(b * n_f)] if b > 0.08 else " "
                colors[row][col] = lerp_rgb(LEAF_GREEN, b * 1.4)

    for x, y, _, phase, color in hearts:
        col = int((x + 0.015 * math.sin(t * 1.2 + phase)) * cols) % cols
        plot(col, int(y * view_rows), -50, "♥", color)

    # blooms first, nearest first, so hidden pixels are skipped cheaply
    drawers = {"peony": draw_peony, "tulip": draw_tulip, "bud": draw_bud}
    placed = []
    for kind, pos, axis, u, v, pal, R, seed in flowers:
        fx, fy, zc, f = place(pos)
        dimf = 0.62 + 0.38 * min(1.0, max(0.0, (zc + 0.6) / 1.2))
        placed.append((zc, kind, fx, fy, f, rv(axis), rv(u), rv(v), pal, R, seed, dimf))
    placed.sort(key=lambda p: -p[0])
    for zc, kind, fx, fy, f, w, u, v, pal, R, seed, dimf in placed:
        drawers[kind](fx, fy, zc, f, w, u, v, pal, R, seed, dimf)

    for x, y, z, nx, ny, nz, pal, tone, two_sided, override in pts:
        col, row, zt = project(x, y, z)
        nxr = nx * ca - nz * sa
        nzr = nx * sa + nz * ca
        nyt = ny * ct - nzr * st
        nzt = ny * st + nzr * ct
        dot = nxr * LX + nyt * LY + nzt * LZ
        if two_sided and dot < 0:
            dot = -dot * 0.55
        b = 0.25 + 0.75 * max(0.0, dot) + tone
        b = min(0.999, max(0.0, b))
        ch = override or SHADE[int(b * len(SHADE))]
        plot(col, row, zt, ch, pal[int(b * len(pal))])

    for x, y, z, nx, ny, nz, tone in babies:
        col, row, zt = project(x, y, z)
        nxr = nx * ca - nz * sa
        nzr = nx * sa + nz * ca
        dot = nxr * lx + (ny * ct - nzr * st) * ly + (ny * st + nzr * ct) * lz
        b = (0.3 + 0.6 * (dot if dot > 0 else 0.0) + 0.25 * tone) * (
            0.62 + 0.38 * min(1.0, max(0.0, (zt + 0.6) / 1.2))
        )
        b = 0.0 if b < 0.0 else (0.999 if b > 0.999 else b)
        plot(col, row, zt + 0.01, BABY_RAMP[int(b * len(BABY_RAMP))], lerp_rgb(BABY, b))

    draw_foliage()

    for x, y, z, phase, speed in sparkles:
        col, row, zt = project(x, y, z)
        tw = math.sin(t * speed + phase)
        if tw > 0.85:
            plot(col, row, zt, "*", 231)
        elif tw > 0.4:
            plot(col, row, zt, "+", 225)
        elif tw > 0.0:
            plot(col, row, zt, "·", 218)

    mrow = rows - 2
    start = max(0, (cols - len(MESSAGE)) // 2)
    shift = int(t * 6)
    for i, ch in enumerate(MESSAGE):
        if start + i < cols:
            chars[mrow][start + i] = ch
            colors[mrow][start + i] = MSG_COLORS[(i + shift) % len(MSG_COLORS)]

    lines = []
    for r in range(rows):
        rc, rcol = chars[r], colors[r]
        last = -1
        parts = []
        for c in range(cols):
            ch = rc[c]
            if ch != " " and rcol[c] != last:
                last = rcol[c]
                if type(last) is tuple:
                    parts.append(f"\033[38;2;{last[0]};{last[1]};{last[2]}m")
                else:
                    parts.append(f"\033[38;5;{last}m")
            parts.append(ch)
        lines.append("".join(parts))
    return "\033[H" + "\n".join(lines) + RESET


def main():
    if os.name == "nt":
        os.system("")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    scene = build_scene()
    hearts = []
    sys.stdout.write("\033[?25l\033[2J")
    start = last = time.perf_counter()
    last_size = None
    try:
        while True:
            now = time.perf_counter()
            dt, last = now - last, now
            size = shutil.get_terminal_size((80, 30))
            cols, rows = max(20, size.columns - 1), max(12, size.lines - 1)
            if (cols, rows) != last_size:
                sys.stdout.write("\033[2J")
                last_size = (cols, rows)
            update_hearts(hearts, dt)
            sys.stdout.write(render(scene, now - start, cols, rows, hearts))
            sys.stdout.flush()
            wait = 1 / FPS - (time.perf_counter() - now)
            if wait > 0:
                time.sleep(wait)
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout.write(RESET + "\033[?25h\033[2J\033[H")
        print("\033[38;5;205m♥\033[0m")


if __name__ == "__main__":
    main()
