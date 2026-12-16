import math
import random
import shutil
import sys
import time

FPS = 60
LOOP = 8.0
ASPECT = 2.05
SLANT = 0.18
CONDENSE = 0.74
PEN = 0.088
NIB = 0.65
RAMP = " .:-=+*#%@"
TEXT_PINK = [225, 225, 219, 218, 218, 217, 217, 211]
TEXT_DIM = [182, 182, 182, 175, 175, 174, 174, 168]
HEART_PINK = [218, 218, 212, 211, 211]
GLOW = 231
WINDOWS = [(0.05, 1.9), (2.05, 3.9), (4.05, 4.92)]
HEART_HEIGHT = 1.6
BALL = ("ball",)

GLYPHS = [
    (
        0,
        0.0,
        [
            [
                ("curl", 0.17, 1.2, 1),
                (0.17, 0.9),
                (0.15, 0.55),
                (0.17, 0.2),
                (0.32, 0.0),
                (0.52, 0.05),
                (0.7, 0.3),
                (0.8, 0.7),
                (0.85, 0.98),
            ],
            [
                (0.85, 0.98),
                (0.81, 0.5),
                (0.83, 0.12),
                (0.93, 0.0),
                (1.06, 0.07),
                (1.13, 0.22),
                BALL,
            ],
        ],
    ),
    (
        0,
        1.6,
        [
            [BALL, (0.0, 0.47), (0.3, 0.53), (0.64, 0.49), BALL],
            [BALL, (0.34, 0.88), (0.32, 0.5), (0.3, 0.12)],
        ],
    ),
    (
        1,
        2.85,
        [
            [("curl", 0.16, 1.15, 1), (0.13, 0.88), (0.13, 0.5), (0.13, 0.0)],
            [
                (0.13, 0.0),
                (0.17, 0.55),
                (0.34, 0.93),
                (0.52, 0.86),
                (0.57, 0.5),
                (0.57, 0.0),
            ],
            [
                (0.57, 0.0),
                (0.61, 0.58),
                (0.79, 0.94),
                (0.97, 0.85),
                (1.01, 0.45),
                (1.01, 0.12),
                (1.09, 0.0),
                (1.2, 0.1),
                (1.45, 0.33),
                (1.75, 0.55),
                (1.84, 0.78),
                (1.7, 0.97),
                (1.47, 0.92),
                (1.33, 0.6),
                (1.36, 0.2),
                (1.56, 0.0),
                (1.84, 0.06),
                (2.04, 0.22),
                ("curl", 0.15, 1.2, 1),
            ],
        ],
    ),
    (
        1,
        5.45,
        [
            [(0.0, 0.37), (0.2, 0.43), (0.45, 0.34), (0.72, 0.4), BALL],
            [BALL, (0.02, 0.66), (0.27, 0.72), (0.52, 0.63), (0.74, 0.69)],
        ],
    ),
    (
        2,
        6.7,
        [
            [("curl", 0.16, 1.25, 1), (0.74, 1.1), (0.38, 0.86), (0.03, 0.6)],
            [(0.03, 0.6), (0.38, 0.34), (0.76, 0.08), BALL],
        ],
    ),
    (
        2,
        7.85,
        [
            [
                BALL,
                (0.04, 1.12),
                (0.28, 1.34),
                (0.58, 1.3),
                (0.7, 1.06),
                (0.5, 0.8),
                (0.28, 0.72),
            ],
            [
                (0.28, 0.72),
                (0.56, 0.66),
                (0.76, 0.4),
                (0.66, 0.08),
                (0.36, -0.02),
                (0.12, 0.05),
                ("curl", 0.13, 1.1, -1),
            ],
        ],
    ),
]


def clamp(v):
    return 0.0 if v < 0.0 else 1.0 if v > 1.0 else v


def curl(p, d, r, turns, side):
    n = math.hypot(*d)
    dx, dy = d[0] / n, d[1] / n
    cx, cy = p[0] - side * dy * r, p[1] + side * dx * r
    a0 = math.atan2(p[1] - cy, p[0] - cx)
    sweep = 2 * math.pi * turns
    out = []
    for i in range(1, int(turns * 18) + 1):
        f = i / (turns * 18)
        rr = r * (1 - 0.62 * f)
        out.append(
            (
                cx + rr * math.cos(a0 + side * sweep * f),
                cy + rr * math.sin(a0 + side * sweep * f),
                1 - 0.6 * f,
            )
        )
    return out


def expand(items):
    pts = [(p[0], p[1], 1.0) for p in items if not isinstance(p[0], str)]
    head, tail = items[0], items[-1]
    balls = (head[0] == "ball", tail[0] == "ball")
    if head[0] == "curl":
        pts = (
            curl(pts[0], (pts[0][0] - pts[1][0], pts[0][1] - pts[1][1]), *head[1:])[
                ::-1
            ]
            + pts
        )
    if tail[0] == "curl":
        pts = pts + curl(
            pts[-1], (pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]), *tail[1:]
        )
    return pts, balls


def bezier(points):
    pts = [points[0]] + points + [points[-1]]
    out = []
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
        c1 = [p1[k] + (p2[k] - p0[k]) / 6 for k in range(3)]
        c2 = [p2[k] - (p3[k] - p1[k]) / 6 for k in range(3)]
        for s in range(24):
            u = s / 24
            v = 1 - u
            out.append(
                tuple(
                    v * v * v * p1[k]
                    + 3 * v * v * u * c1[k]
                    + 3 * v * u * u * c2[k]
                    + u * u * u * p2[k]
                    for k in range(3)
                )
            )
    out.append(points[-1])
    even = [out[0]]
    acc = 0.0
    for a, b in zip(out, out[1:]):
        seg = math.dist(a[:2], b[:2])
        acc += seg
        while acc >= 0.006:
            acc -= 0.006
            f = 1 - acc / max(seg, 1e-9)
            even.append(tuple(a[k] + (b[k] - a[k]) * f for k in range(3)))
    even.append(out[-1])
    return even


def heart_field(cx, cy, sx, sy, k, w, h):
    cells = {}
    rx, ry = 0.65 * k * sx, 0.6 * k * sy
    for row in range(max(0, int(cy - ry) - 1), min(h, int(cy + ry) + 2)):
        for col in range(max(0, int(cx - rx) - 1), min(w, int(cx + rx) + 2)):
            x = abs(col + 0.5 - cx) / (sx * k)
            y = (cy - row - 0.5) / (sy * k) + 0.55
            if x + y > 1.0:
                sd = math.hypot(x - 0.25, y - 0.75) - 0.35355
            else:
                m = 0.5 * max(x + y, 0.0)
                sd = math.sqrt(
                    min(x * x + (y - 1.0) ** 2, (x - m) ** 2 + (y - m) ** 2)
                ) * (1 if x > y else -1)
            cov = clamp(-sd * k / (1.2 / sx) + 0.5)
            if cov > 0.05:
                depth = clamp(-sd / 0.3)
                cells[row * w + col] = (cov * (0.4 + 0.6 * depth**0.55), depth)
    return cells


def build(w, h):
    glyphs = []
    for group, ox, strokes in GLYPHS:
        paths = []
        for s in strokes:
            pts, balls = expand(s)
            paths.append(
                (
                    bezier(
                        [((ox + x + SLANT * y) * CONDENSE, y, f) for x, y, f in pts]
                    ),
                    balls,
                )
            )
        glyphs.append((group, paths))
    xs = [p[0] for _, ss in glyphs for s, _ in ss for p in s]
    ys = [p[1] for _, ss in glyphs for s, _ in ss for p in s]
    heart_ux = (
        min(p[0] for g, ss in glyphs if g == 2 for s, _ in ss for p in s)
        + max(p[0] for g, ss in glyphs if g == 2 for s, _ in ss for p in s)
    ) / 2
    heart_uy = 0.6
    k = HEART_HEIGHT / 1.1036
    left, right = min(xs) - PEN, max(max(xs) + PEN, heart_ux + 0.61 * k)
    bottom = min(min(ys) - PEN, heart_uy - HEART_HEIGHT * 0.5)
    top = max(max(ys) + PEN, heart_uy + HEART_HEIGHT * 0.5)
    sx = min(0.9 * w / (right - left), 0.8 * h * ASPECT / (top - bottom))
    sy = sx / ASPECT
    ox = (w - (right - left) * sx) / 2 - left * sx
    oy = (h + (top - bottom) * sy) / 2 + bottom * sy

    cover = {}
    for gi, (group, strokes) in enumerate(glyphs):
        t0, t1 = WINDOWS[group]
        members = [ss for g, ss in glyphs if g == group]
        lift = 0.03 * (sum(len(ss) for ss in members) - 1)
        total = sum(len(s) for ss in members for s, _ in ss)
        rate = (t1 - t0 - lift) / total
        before = [ss for g, ss in glyphs[:gi] if g == group]
        t = (
            t0
            + rate * sum(len(s) for ss in before for s, _ in ss)
            + 0.03 * sum(len(ss) for ss in before)
        )
        for s, balls in strokes:
            n = len(s)
            for i, (px, py, wf) in enumerate(s):
                a, b = s[max(i - 1, 0)], s[min(i + 1, n - 1)]
                theta = math.atan2(b[1] - a[1], b[0] - a[0])
                r = PEN * (0.18 + 0.82 * abs(math.sin(theta - NIB)) ** 1.5) * wf
                if (i == 0 and balls[0]) or (i == n - 1 and balls[1]):
                    r = max(r, PEN * 1.05)
                r = max(r, PEN * 0.24)
                cx, cy = ox + px * sx, oy - py * sy
                for row in range(
                    max(0, int(cy - r * sy) - 1), min(h, int(cy + r * sy) + 2)
                ):
                    for col in range(
                        max(0, int(cx - r * sx) - 1), min(w, int(cx + r * sx) + 2)
                    ):
                        dx, dy = (col + 0.5 - cx) / sx, (row + 0.5 - cy) / sy
                        d = math.hypot(dx, dy)
                        e = (abs(dx) / sx + abs(dy) / sy) / d if d > 1e-9 else 1 / sx
                        cov = clamp((r - d) / e + 0.5)
                        if cov > 0.05:
                            idx = row * w + col
                            old = cover.get(idx)
                            if old is None:
                                cover[idx] = [cov, t if cov > 0.2 else LOOP, group]
                            else:
                                old[0] = max(old[0], cov)
                                if cov > 0.2 and t < old[1]:
                                    old[1] = t
                t += rate
            t += 0.03

    text = [(idx, c[0], c[1], c[2]) for idx, c in cover.items() if c[1] < LOOP]
    span = (left * sx + ox, right * sx + ox)
    hx, hy = ox + heart_ux * sx, oy - heart_uy * sy
    heart_base = heart_field(hx, hy, sx, sy, k, w, h)

    rng = random.Random(3)
    src = sorted(((idx % w, idx // w, i) for idx, i, _, g in text if g == 2))
    dst = sorted(((idx % w, idx // w, v[0], v[1]) for idx, v in heart_base.items()))
    n = max(len(src), len(dst))
    particles = [
        src[i * len(src) // n] + dst[i * len(dst) // n] + (rng.random() * 0.35,)
        for i in range(n)
    ]
    return dict(
        w=w,
        h=h,
        text=text,
        span=span,
        hx=hx,
        hy=hy,
        sx=sx,
        sy=sy,
        k=k,
        particles=particles,
    )


def text_color(col, inten, span):
    g = clamp((col - span[0]) / (span[1] - span[0]))
    i = min(len(TEXT_PINK) - 1, int(g * len(TEXT_PINK)))
    return TEXT_PINK[i] if inten > 0.38 else TEXT_DIM[i]


def heart_color(depth, inten):
    return (
        HEART_PINK[min(len(HEART_PINK) - 1, int(depth * len(HEART_PINK)))]
        if inten > 0.3
        else 175
    )


def frame(scene, t):
    w, h = scene["w"], scene["h"]
    fade = clamp((LOOP - t) / 0.35)
    grid = {}
    for idx, inten, reveal, group in scene["text"]:
        if t < reveal or (group == 2 and t >= 5.0):
            continue
        v = inten * clamp((t - reveal) / 0.1) * fade
        color = GLOW if t - reveal < 0.06 else text_color(idx % w, v, scene["span"])
        grid[idx] = (v, color)
    if 5.0 <= t < 6.0:
        u = t - 5.0
        for sc, sr, si, tc, tr, ti, td, delay in scene["particles"]:
            e = clamp((u - delay) / 0.62)
            e = e * e * (3 - 2 * e)
            col = int(sc + (tc - sc) * e + 0.5)
            row = int(sr + (tr - sr) * e - math.sin(math.pi * e) * 1.5 + 0.5)
            if 0 <= col < w and 0 <= row < h:
                v = si + (ti - si) * e
                idx = row * w + col
                if v > grid.get(idx, (0,))[0]:
                    grid[idx] = (
                        v,
                        text_color(col, v, scene["span"])
                        if e < 0.5
                        else heart_color(td, v),
                    )
    elif t >= 6.0:
        pulse = math.sin(math.pi * (t - 6.0)) ** 2
        cells = heart_field(
            scene["hx"],
            scene["hy"],
            scene["sx"],
            scene["sy"],
            scene["k"] * (1 + 0.06 * pulse),
            w,
            h,
        )
        for idx, (v, depth) in cells.items():
            v = min(1.0, v * (1 + 0.08 * pulse)) * fade
            grid[idx] = (v, heart_color(depth, v))

    out = ["\x1b[?2026h\x1b[48;5;16m"]
    last = None
    for row in range(h):
        out.append(f"\x1b[{row + 1};1H")
        base = row * w
        for col in range(w):
            cell = grid.get(base + col)
            if cell is None or cell[0] < 0.06:
                out.append(" ")
                continue
            if cell[1] != last:
                last = cell[1]
                out.append(f"\x1b[38;5;{last}m")
            out.append(RAMP[min(9, int(cell[0] * 9.99))])
    out.append("\x1b[?2026l")
    return "".join(out)


def main():
    out = sys.stdout
    out.write("\x1b[?1049h\x1b[?25l\x1b[48;5;16m\x1b[2J")
    size = None
    scene = None
    start = time.perf_counter()
    n = 0
    try:
        while True:
            now = shutil.get_terminal_size()
            if now != size:
                size = now
                scene = build(size.columns, size.lines)
                out.write("\x1b[48;5;16m\x1b[2J")
            out.write(frame(scene, (time.perf_counter() - start) % LOOP))
            out.flush()
            n += 1
            delay = start + n / FPS - time.perf_counter()
            if delay > 0:
                time.sleep(delay)
            else:
                n = int((time.perf_counter() - start) * FPS)
    except KeyboardInterrupt:
        pass
    finally:
        out.write("\x1b[0m\x1b[2J\x1b[?25h\x1b[?1049l")
        out.flush()


if __name__ == "__main__":
    main()
