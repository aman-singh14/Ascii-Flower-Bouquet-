"""Two hands reaching for each other, tied by a shimmering green thread.

Generated from hands.png by make_tie.py (edit tie_template.py, not tie.py).

    python tie.py          (needs numpy:  pip install numpy)

Every frame the photo of the two hands is bent into a new pose and turned into
ASCII from scratch, so the motion is continuous: each arm glides in, the wrist
follows, and every finger bends at each of its three joints, the curled
fingers unfurling one after another while the index finger lifts and
stretches toward the other hand. They never quite touch. The thread
is a real hanging string pinned to the two clasps; it sways and settles as the
hands move, while a shimmer swings along it and each bracelet glows as the
shimmer arrives. Ctrl+C stops it. Redirected to a file, it writes one still.
"""

import base64
import math
import os
import shutil
import sys
import time
import zlib

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None

FPS = 30

# ---- the reach (one breath in and out, like the screen recording) -----------
CYCLE = 6.0  # seconds for one reach and return
SHAPE = 1.6  # >1 lingers apart and sweeps through the middle
ANSWER_DELAY = 0.45  # the right hand answers this much later ...
ANSWER_AMOUNT = 0.92  # ... and reaches a little less far
WRIST_LAG = 0.16  # the wrist follows the arm
FINGER_LAG = 0.11  # each finger follows the one before it (index first)
ARM_DRAWBACK = 62  # photo pixels each arm pulls back when apart
ARM_LIFT = 17  # the left arm rises / the right arm lowers as they reach (pixels)
ARM_TILT = 1.4  # degrees the arm swings about the elbow
WRIST_DROP = 4.5  # degrees the hand droops at the wrist when drawn back

# ---- the fingers: every joint bends on its own and follows like soft tissue ----
FINGER_CURL = (7.0, 17.0, 20.0, 23.0)  # degrees each finger (index..pinky) curls in when drawn back
JOINT_SHARE = (0.38, 0.38, 0.24)  # how that curl splits over knuckle, middle and tip joint
JOINT_LAG = 0.07  # the middle and tip joints follow the knuckle a moment later (a ripple to the tip)
JOINT_SPRING = (9.0, 7.5, 6.0)  # how stiff each joint is (knuckle .. tip); softer joints trail and settle
JOINT_DAMPING = 0.55  # < 1 lets each joint overshoot a touch and settle
FIDGET = (1.2, 2.0, 2.4, 2.8)  # degrees: each finger keeps moving a little on its own
YEARN_ARCH = 3.0  # degrees the index finger lifts toward the other hand at the closest point ...
YEARN_STRETCH = 9.0  # ... photo pixels it stretches out ...
YEARN_TREMBLE = 1.1  # ... and degrees its tip trembles while it waits
BREATH = 3.7  # seconds per breath: a faint sway that keeps the hands alive
BREATH_LIFT = 2.5  # pixels
BREATH_TILT = 0.5  # degrees

# ---- the thread ----------------------------------------------------------------
THREAD_GREEN = (96, 172, 124)  # between the light green and the dark green beads
THREAD_MINT = (170, 236, 200)  # the light running through it
GLINT = (244, 255, 248)
TWIST = 9.0  # turns of the two twisted strands along the thread
TWIST_SPEED = 0.35  # turns per second the twist flows along it
THREAD_THICKNESS = 0.8  # rows each strand swings out from the middle: the cord is about two rows thick
HALO = 3.2  # character widths of soft glow around it
MOTES = 9.0  # specks of light that drift up off the thread each second
GRAVITY = 2400.0  # photo pixels / s^2
DAMPING = 0.985
SHIMMER_SECONDS = 5.2  # there and back, like a pendulum
SHIMMER_WIDTH = 0.07
GLOW = 0.75  # how brightly a bracelet glows when the shimmer reaches it

# ---- the bracelets: each bead drawn on its own (base, shadow, rim light, gloss) ------
LEFT_STONES = [((240, 230, 204), (128, 112, 90), (255, 248, 230), 0.4),  # cream
               ((150, 206, 170), (56, 104, 78), (214, 246, 222), 0.6)]  # light green
RIGHT_STONES = [((98, 100, 114), (16, 16, 20), (160, 166, 184), 1.0),  # black, glossy
                ((44, 132, 86), (8, 44, 28), (120, 200, 150), 0.85)]  # dark green

# ---- look ----------------------------------------------------------------------
HAND_RAMP = " .:-=+*#%@"
BEAD_RAMP = ":-=+*#%%"
GOLD = [(14, 13, 12), (52, 49, 45), (102, 97, 88), (156, 149, 136), (204, 197, 182), (236, 231, 219), (255, 252, 244)]
SKIN_MIN, BLACK, WHITE, TONE_GAMMA = 0.06, 0.035, 0.64, 0.7
CREASE_TONE, EDGE_MIN, MATCH_MIN, BEAD_FLOOR = 0.4, 0.5, 0.5, 0.24

GEO = @@GEO@@

ASSETS = @@ASSETS@@


def asset(name):
    shape, dtype, data = ASSETS[name]
    return np.frombuffer(zlib.decompress(base64.b85decode(data)), dtype=dtype).reshape(shape)


def reach(seconds):
    """0 = drawn apart, 1 = fingertips almost touching (the photo's pose)."""
    return ((1 - math.cos(2 * math.pi * seconds / CYCLE)) / 2) ** SHAPE


def rotate(x, y, cx, cy, a):
    c, s = math.cos(a), math.sin(a)
    dx, dy = x - cx, y - cy
    return cx + dx * c - dy * s, cy + dx * s + dy * c


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


JOINT_SPANS = ((0.0, 0.67), (0.82, 1.22), (1.82, 2.22))  # where along the finger each joint's bend takes over


class Fingers:
    """The twelve finger joints of one hand. Each chases its target like a soft spring."""

    def __init__(self, side):
        self.side = side
        self.angle = None

    def target(self, seconds):
        left = self.side == "left"
        sign = 1 if left else -1
        t = seconds - (0 if left else ANSWER_DELAY)
        amp = 1.0 if left else ANSWER_AMOUNT
        tau = 2 * math.pi
        out = np.zeros((4, 3))
        for i in range(4):
            ph = 1.7 * i + (0 if left else 4.1)
            for k in range(3):
                r = amp * reach(t - WRIST_LAG - FINGER_LAG * i - JOINT_LAG * k)
                fidget = FIDGET[i] * (0.6 * math.sin(tau * t / 2.9 + ph) + 0.4 * math.sin(tau * t / 1.9 + 2.3 * ph + 0.7 * k))
                out[i, k] = (FINGER_CURL[i] * (1 - r) + fidget * (1 - 0.5 * r)) * JOINT_SHARE[k]
        # the index finger: at the closest point it lifts, stretches and trembles toward the other
        yearn = amp * reach(t - WRIST_LAG) ** 3
        out[0] -= YEARN_ARCH * yearn * np.array([0.5, 0.3, 0.2])
        out[0, 2] += YEARN_TREMBLE * yearn * (math.sin(tau * t / 1.15) + 0.4 * math.sin(tau * t / 0.43 + 1.0))
        stretch = YEARN_STRETCH * yearn * (1 + 0.25 * math.sin(tau * t / 1.6))
        return sign * out * math.pi / 180, stretch

    def update(self, seconds, dt):
        goal, stretch = self.target(seconds)
        if self.angle is None or dt <= 0:
            self.angle, self.speed = goal, np.zeros_like(goal)
            return self.angle, stretch
        w = np.array(JOINT_SPRING)[None, :]
        n = max(1, int(dt * 240))
        h = dt / n
        for _ in range(n):
            self.speed += (w * w * (goal - self.angle) - 2 * JOINT_DAMPING * w * self.speed) * h
            self.angle = self.angle + self.speed * h
        return self.angle, stretch


class Pose:
    """Where one hand is at a moment: arm, wrist and every finger joint."""

    def __init__(self, side, seconds, angles, stretch):
        left = side == "left"
        sign = 1 if left else -1
        t = seconds - (0 if left else ANSWER_DELAY)
        amp = 1.0 if left else ANSWER_AMOUNT
        r = amp * reach(t)
        rw = amp * reach(t - WRIST_LAG)
        breath = math.sin(2 * math.pi * t / BREATH + (0 if left else 1.9))
        rad = math.pi / 180
        self.dx = -sign * ARM_DRAWBACK * (1 - r)
        self.dy = (ARM_LIFT if left else -ARM_LIFT) * (1 - r) + BREATH_LIFT * breath
        self.arm = sign * ARM_TILT * (1 - r) * rad
        self.wrist = sign * (WRIST_DROP * (1 - rw) + BREATH_TILT * breath) * rad
        self.angles = np.asarray(angles, np.float32)
        self.stretch = float(stretch)
        rig = GEO["rigs"][side]
        self.elbow, self.wrist_at, self.palm = rig["elbow"], rig["wrist"], rig["palm"]
        self.joints = np.array(rig["chains"], np.float32)  # finger, joint, xy
        kx, ky = self.joints[0, 0]
        tx, ty = self.joints[0, 3]
        n = math.hypot(tx - kx, ty - ky)
        self.reach_dir = ((tx - kx) / n, (ty - ky) / n)
        wx, wy = self.wrist_at
        px, py = self.palm
        self.axis = (px - wx, py - wy, (px - wx) ** 2 + (py - wy) ** 2)

    def move(self, x, y, f, along, sep):
        """Photo points (arrays) into this pose: the fingers joint by joint, then wrist and arm."""
        if self.stretch:
            w = smoothstep(0.4, 2.6, along) * sep * (f == 0) * self.stretch
            x = x + self.reach_dir[0] * w
            y = y + self.reach_dir[1] * w
        for k in (2, 1, 0):  # tip joint first, each about its place in the photo
            a = self.angles[f, k] * (smoothstep(*JOINT_SPANS[k], along) * sep)
            j = self.joints[f, k]
            jx, jy = j[..., 0], j[..., 1]
            c, s = np.cos(a), np.sin(a)
            dx, dy = x - jx, y - jy
            x, y = jx + dx * c - dy * s, jy + dx * s + dy * c
        return self.carry(x, y)

    def move_one(self, x, y, f, along, w):
        """Like move, for points that only finger f bends (w: how much it owns each point)."""
        if f == 0 and self.stretch:
            s = smoothstep(0.4, 2.6, along) * w * self.stretch
            x = x + self.reach_dir[0] * s
            y = y + self.reach_dir[1] * s
        for k in (2, 1, 0):
            a = self.angles[f, k] * (smoothstep(*JOINT_SPANS[k], along) * w)
            jx, jy = self.joints[f, k]
            c, s = np.cos(a), np.sin(a)
            dx, dy = x - jx, y - jy
            x, y = jx + dx * c - dy * s, jy + dx * s + dy * c
        return self.carry(x, y)

    def carry(self, x, y):
        """Wrist flex and arm swing (works for single points and arrays)."""
        wx, wy = self.wrist_at
        ax, ay, aa = self.axis
        u = np.clip(((x - wx) * ax + (y - wy) * ay) / aa, 0, 1)
        a = self.wrist * u * u * (3 - 2 * u)
        c, s = np.cos(a), np.sin(a)
        x, y = wx + (x - wx) * c - (y - wy) * s, wy + (x - wx) * s + (y - wy) * c
        ex, ey = self.elbow
        c, s = math.cos(self.arm), math.sin(self.arm)
        x, y = ex + (x - ex) * c - (y - ey) * s, ey + (x - ex) * s + (y - ey) * c
        return x + self.dx, y + self.dy

    def forward(self, x, y, finger=None):
        """One photo point into this pose (clasps; with a finger, its fingertip)."""
        if finger is None:
            x, y = self.carry(x, y)
        else:
            f = np.array([finger])
            x, y = self.move(np.array([x], np.float32), np.array([y], np.float32), f, np.array([3.0]), np.array([1.0]))
        return float(np.asarray(x).ravel()[0]), float(np.asarray(y).ravel()[0])


class Renderer:
    def __init__(self, cols):
        v0x, v0y, v1x, v1y = GEO["view"]
        self.cols = cols
        self.cw = (v1x - v0x) / cols
        self.ch = self.cw * 2
        self.rows = int((v1y - v0y) / self.ch)
        self.view = (v0x, v0y)
        rows = self.rows
        fw = cols * 4
        # the bend is smooth, so it is worked out at two points per character cell ...
        gw, gh = cols, rows * 2
        self.gx = (v0x + (np.arange(gw, dtype=np.float32) + 0.5) * self.cw)[None, :].repeat(gh, 0)
        self.gy = (v0y + (np.arange(gh, dtype=np.float32) + 0.5) * self.ch / 2)[:, None].repeat(gw, 1)
        # ... and the light is read on 4 x 8 points per cell, each following its nearest bend point
        r_, c_, j_, i_ = np.meshgrid(np.arange(rows), np.arange(cols), np.arange(8), np.arange(4), indexing="ij")
        self.sub_x = (v0x + (c_ * 4 + i_ + 0.5) * self.cw / 4).reshape(rows * cols, 32).astype(np.float32)
        self.sub_y = (v0y + (r_ * 8 + j_ + 0.5) * self.ch / 8).reshape(rows * cols, 32).astype(np.float32)
        self.sub_g = ((r_ * 2 + j_ // 4) * gw + c_).reshape(rows * cols, 32)

        s0x, s0y = GEO["source"][:2]
        self.k = GEO["scale"]
        self.s0 = (s0x, s0y)
        lum = asset("lum").astype(np.float32) / 255
        step = max(1, int(lum.shape[1] / fw))  # match the source to the screen's resolution
        if step > 1:
            h, w = lum.shape[0] // step * step, lum.shape[1] // step * step
            lum = lum[:h, :w].reshape(h // step, step, w // step, step).mean((1, 3))
        self.ks = self.k / step
        self.lum = lum
        self.finger = asset("finger").astype(np.int64)
        self.along = asset("along").astype(np.float32) / 80
        self.sep = asset("sep").astype(np.float32) / 255
        self.reach = asset("reach")
        self.hands = {"left": Fingers("left"), "right": Fingers("right")}
        self.motes = []
        self.rng = np.random.default_rng(3)

        masks = np.array(GEO["masks"], np.float32)
        q = masks - masks.mean(1, keepdims=True)
        self.q = (q / (np.linalg.norm(q, axis=1, keepdims=True) + 1e-6)).T
        self.strokes = np.frombuffer(GEO["strokes"].encode(), np.uint8)
        self.hand_ramp = np.frombuffer(HAND_RAMP.encode(), np.uint8)
        self.bead_ramp = np.frombuffer(BEAD_RAMP.encode(), np.uint8)
        self.gold = np.array(GOLD, np.float32)
        self.rope = None

    # -- bending the photo ---------------------------------------------------------
    def lookup(self, x, y):
        h, w = self.finger.shape
        ix = np.clip(((x - self.s0[0]) * self.k).astype(np.int64), 0, w - 1)
        iy = np.clip(((y - self.s0[1]) * self.k).astype(np.int64), 0, h - 1)
        return self.finger[iy, ix], self.along[iy, ix], self.sep[iy, ix]

    def unbend(self, pose, qx, qy):
        """Screen point -> photo point: undo arm and wrist, then refine until the pose lands on it."""
        x = qx - pose.dx
        y = qy - pose.dy
        ex, ey = pose.elbow
        c, s = math.cos(-pose.arm), math.sin(-pose.arm)
        x, y = ex + (x - ex) * c - (y - ey) * s, ey + (x - ex) * s + (y - ey) * c
        wx, wy = pose.wrist_at
        ax, ay, aa = pose.axis
        u = np.clip(((x - wx) * ax + (y - wy) * ay) / aa, 0, 1)
        a = -pose.wrist * u * u * (3 - 2 * u)
        c, s = np.cos(a), np.sin(a)
        x, y = wx + (x - wx) * c - (y - wy) * s, wy + (x - wx) * s + (y - wy) * c
        # the fingers: solve once per finger (a curled finger can pass over its neighbour),
        # keep the answer that really belongs to that finger, the skin over the gap behind it
        h, w = self.reach.shape
        ix = np.clip(((x - self.s0[0]) * self.k).astype(np.int64), 0, w - 1)
        iy = np.clip(((y - self.s0[1]) * self.k).astype(np.int64), 0, h - 1)
        bits = self.reach[iy, ix]
        bent = bits > 0
        ok = np.ones(x.shape, bool)
        if bent.any():
            bits = bits[bent]
            tx, ty = qx[bent], qy[bent]
            bx, by = x[bent], y[bent]
            best_x, best_y = bx.copy(), by.copy()
            best = np.full(bx.shape, -1.0, np.float32)
            for finger in range(4):
                sel = np.flatnonzero(bits & (1 << finger))
                if not len(sel):
                    continue
                gx_, gy_ = tx[sel], ty[sel]
                px, py = bx[sel], by[sel]
                for _ in range(5):
                    g, al, sp = self.lookup(px, py)
                    mx, my = pose.move_one(px, py, finger, al, sp * (g == finger))
                    px = px + (gx_ - mx)
                    py = py + (gy_ - my)
                g, al, sp = self.lookup(px, py)
                mx, my = pose.move_one(px, py, finger, al, sp * (g == finger))
                still = sp * smoothstep(*JOINT_SPANS[0], al) < 0.03  # a point no finger moves
                good = ((mx - gx_) ** 2 + (my - gy_) ** 2 < 9) & ((g == finger) | still)
                score = np.where(good, self.nearest(self.lum, px, py) + 0.01, -1.0)
                better = score > best[sel]
                idx = sel[better]
                best[idx] = score[better]
                best_x[idx] = px[better]
                best_y[idx] = py[better]
            ok[bent] = best >= 0
            x = x.copy()
            y = y.copy()
            x[bent], y[bent] = best_x, best_y
        return x, y, ok

    def nearest(self, img, x, y):
        h, w = img.shape[:2]
        ix = np.clip(((x - self.s0[0]) * self.ks).astype(np.int32), 0, w - 1)
        iy = np.clip(((y - self.s0[1]) * self.ks).astype(np.int32), 0, h - 1)
        return img.ravel().take(iy * w + ix)

    def glide(self, img, x, y):
        """Sample the light: smooth (sub-pixel) across, nearest down. The hands move mostly sideways."""
        h, w = img.shape
        fx = (x - self.s0[0]) * self.ks - 0.5
        np.clip(fx, 0, w - 1.001, out=fx)
        x0 = fx.astype(np.int32)
        iy = np.clip(((y - self.s0[1]) * self.ks).astype(np.int32), 0, h - 1)
        i = iy * w + x0
        flat = img.ravel()
        a = flat.take(i)
        return a + (flat.take(i + 1) - a) * (fx - x0)

    def sample(self, img, x, y):
        """Bilinear sample of a source layer at photo coordinates (continuous, no snapping)."""
        h, w = img.shape[:2]
        fx = (x - self.s0[0]) * self.ks - 0.5
        fy = (y - self.s0[1]) * self.ks - 0.5
        np.clip(fx, 0, w - 1.001, out=fx)
        np.clip(fy, 0, h - 1.001, out=fy)
        x0, y0 = fx.astype(np.int32), fy.astype(np.int32)
        tx, ty = fx - x0, fy - y0
        i = y0 * w + x0
        if img.ndim == 3:
            flat = img.reshape(h * w, img.shape[2])
            tx, ty = tx[..., None], ty[..., None]
            a, b = flat.take(i, 0), flat.take(i + 1, 0)
            c, d = flat.take(i + w, 0), flat.take(i + w + 1, 0)
        else:
            flat = img.ravel()
            a, b, c, d = flat.take(i), flat.take(i + 1), flat.take(i + w), flat.take(i + w + 1)
        top = a + (b - a) * tx
        return top + (c + (d - c) * tx - top) * ty

    # -- one frame -------------------------------------------------------------------
    def frame(self, seconds, dt):
        left = Pose("left", seconds, *self.hands["left"].update(seconds, dt))
        right = Pose("right", seconds, *self.hands["right"].update(seconds, dt))
        rig_l, rig_r = GEO["rigs"]["left"], GEO["rigs"]["right"]
        tip_l = left.forward(*rig_l["tip"], finger=0)
        tip_r = right.forward(*rig_r["tip"], finger=0)
        split = (tip_l[0] + tip_r[0]) / 2
        sc = int(np.clip((split - self.view[0]) / self.cw, 1, self.gx.shape[1] - 1))

        sx = np.empty_like(self.gx)
        sy = np.empty_like(self.gy)
        sx[:, :sc], sy[:, :sc], ok_l = self.unbend(left, self.gx[:, :sc], self.gy[:, :sc])
        sx[:, sc:], sy[:, sc:], ok_r = self.unbend(right, self.gx[:, sc:], self.gy[:, sc:])
        # each hand only ever shows its own half of the photo
        own = np.empty(sx.shape, np.float32)
        own[:, :sc] = (sx[:, :sc] < GEO["split"]) & ok_l
        own[:, sc:] = (sx[:, sc:] >= GEO["split"]) & ok_r

        # which cells have any hand in them (a quick look)
        rows, cols = self.rows, self.cols
        coarse = (self.nearest(self.lum, sx, sy) * own).reshape(rows, 2, cols).max(1) > SKIN_MIN * 0.6
        live = coarse.copy()
        live[1:] |= coarse[:-1]
        live[:-1] |= coarse[1:]
        live[:, 1:] |= live[:, :-1].copy()
        live[:, :-1] |= live[:, 1:].copy()
        live = np.flatnonzero(live)

        # the full read of the light, only where it matters
        dx = (sx - self.gx).ravel()
        dy = (sy - self.gy).ravel()
        g = self.sub_g[live]
        x = self.sub_x[live] + dx.take(g)
        y = self.sub_y[live] + dy.take(g)
        keep = own.ravel().take(g)
        P = self.glide(self.lum, x, y) * keep

        head = 0.5 - 0.5 * math.cos(2 * math.pi * seconds / SHIMMER_SECONDS)
        glow = (math.exp(-((head / 0.12) ** 2)), math.exp(-(((1 - head) / 0.12) ** 2)))
        chars, colours = self.cells(P, live)
        self.beads(chars, colours, {"left": left, "right": right}, glow)
        self.thread(chars, colours, left.forward(*rig_l["clasp"]), right.forward(*rig_r["clasp"]), dt, head, seconds)
        return chars, colours

    def cells(self, P, live):
        rows, cols = self.rows, self.cols
        n = rows * cols
        out_chars = np.full(n, 32, np.uint8)
        out_cols = np.zeros((n, 3), np.uint8)
        mean = P.mean(1)
        skin = (P > SKIN_MIN).astype(np.float32)
        cover = skin.mean(1)
        tone = np.clip((mean - BLACK) / (WHITE - BLACK), 0, 1) ** TONE_GAMMA
        skin_mean = (P * skin).sum(1) / np.maximum(skin.sum(1), 1)
        rim = np.clip((skin_mean - BLACK) / (WHITE - BLACK), 0, 1) ** TONE_GAMMA

        idx = np.clip((tone * len(HAND_RAMP)).astype(np.int64), 1, len(HAND_RAMP) - 1)
        chars = self.hand_ramp[idx]
        chars[cover < 0.2] = 32
        shade = tone.copy()

        sz = skin - cover[:, None]
        corr = (sz / (np.linalg.norm(sz, axis=1)[:, None] + 1e-6)) @ self.q
        edge = (cover >= 0.2) & (cover <= 0.85) & (corr.max(1) > MATCH_MIN)
        chars[edge] = self.strokes[corr.argmax(1)[edge]]
        shade[edge] = rim[edge]

        pz = P - mean[:, None]
        pn = np.linalg.norm(pz, axis=1)
        corr = (-pz / (pn[:, None] + 1e-6)) @ self.q
        crease = (cover > 0.85) & ~edge & (pn / (mean + 0.05) > EDGE_MIN) & (corr.max(1) > MATCH_MIN)
        chars[crease] = self.strokes[corr.argmax(1)[crease]]
        shade[crease] = tone[crease] * CREASE_TONE

        t = np.clip(shade, 0, 1) * (len(GOLD) - 1)
        i = np.minimum(t.astype(np.int64), len(GOLD) - 2)
        f = (t - i)[:, None]
        colours = self.gold[i] * (1 - f) + self.gold[i + 1] * f

        out_chars[live] = chars
        out_cols[live] = np.clip(colours, 0, 255).astype(np.uint8) & 0xFC
        return out_chars.reshape(rows, cols), out_cols.reshape(rows, cols, 3)

    # -- the bracelets: every bead its own lit stone, outlined -----------------------
    def beads(self, chars, colours, poses, glow):
        v0x, v0y = self.view
        lx, ly, lz = -0.48, -0.6, 0.64  # light from the upper left, like the photo
        hx, hy, hz = lx, ly, lz + 1
        hn = math.sqrt(hx * hx + hy * hy + hz * hz)
        hx, hy, hz = hx / hn, hy / hn, hz / hn
        ramp = BEAD_RAMP
        for x, y, r, side, n in GEO["beads"]:
            base, shadow, rim, gloss = (LEFT_STONES if side == "left" else RIGHT_STONES)[n % 2]
            g = glow[0 if side == "left" else 1] * GLOW
            X, Y = poses[side].carry(x, y)
            cx, cy = (float(X) - v0x) / self.cw, (float(Y) - v0y) / self.ch
            rc, rr = r / self.cw, r / self.ch
            # the highlight: the one cell nearest the light's reflection
            hc, hr = int(cx + hx * 0.55 * rc), int(cy + hy * 0.55 * rr)
            for row in range(int(cy - rr - 1), int(cy + rr + 2)):
                if not 0 <= row < self.rows:
                    continue
                for col in range(int(cx - rc - 1), int(cx + rc + 2)):
                    if not 0 <= col < self.cols:
                        continue
                    nx, ny = (col + 0.5 - cx) / rc, (row + 0.5 - cy) / rr
                    d = math.hypot(nx, ny)
                    if d > 1.12:
                        continue
                    if d > 0.8:  # the outline: a clean round edge
                        if abs(nx) > 0.82 * d:
                            ch = "(" if nx < 0 else ")"
                        elif ny < 0:
                            ch = "-" if abs(nx) < 0.45 else "."
                        else:
                            ch = "-" if abs(nx) < 0.45 else ("`" if nx < 0 else "'")
                        lit = max(0.0, -(nx * lx + ny * ly) / max(d, 1e-6))
                        c = [s + (q - s) * (0.35 + 0.5 * lit) for s, q in zip(shadow, rim)]
                    else:
                        nx, ny = nx / 0.8 * 0.92, ny / 0.8 * 0.92
                        nz = math.sqrt(max(0.0, 1 - nx * nx - ny * ny))
                        diff = max(0.0, nx * lx + ny * ly + nz * lz)
                        light = 0.15 + 0.85 * diff * (0.6 + 0.4 * nz)
                        ch = ramp[min(len(ramp) - 1, int(light * len(ramp)))]
                        c = [s + (b - s) * light for s, b in zip(shadow, base)]
                        if row == hr and col == hc:
                            ch = "@" if gloss > 0.7 else "o"
                            c = [b + (255 - b) * (0.55 + 0.4 * gloss) for b in base]
                    c = [min(255.0, v + (255 - v) * g * 0.45 + v * g * 0.5) for v in c]
                    chars[row, col] = ord(ch)
                    colours[row, col] = [int(v) & 0xFC for v in c]

    # -- the thread: a hanging string pinned to the two clasps --------------------
    def thread(self, chars, colours, a, b, dt, head, seconds):
        n = 44
        length = GEO["rope"]
        seg = length / (n - 1)
        if self.rope is None:
            self.rope = [[a[0] + (b[0] - a[0]) * i / (n - 1), a[1] + (b[1] - a[1]) * i / (n - 1)] for i in range(n)]
            self.prev = [p[:] for p in self.rope]
            # let it come to rest before the first frame (heavily damped), so it starts calm
            # (the same small steps as the animation, so it rests exactly where the animation keeps it)
            for _ in range(1200):
                self.step(a, b, 1 / 120, seg, damping=0.8)
            self.prev = [p[:] for p in self.rope]
            self.carry_over = 0.0
            self.clasps = (a, b)
        # fixed small steps whatever the frame rate, the clasps gliding smoothly between frames
        self.carry_over = min(self.carry_over + dt, 0.1)
        steps = int(self.carry_over * 120)
        self.carry_over -= steps / 120
        (a0, b0) = self.clasps
        for i in range(1, steps + 1):
            f = i / steps
            self.step((a0[0] + (a[0] - a0[0]) * f, a0[1] + (a[1] - a0[1]) * f),
                      (b0[0] + (b[0] - b0[0]) * f, b0[1] + (b[1] - b0[1]) * f), 1 / 120, seg)
        if steps:
            self.clasps = (a, b)

        rows, cols = self.rows, self.cols
        v0x, v0y = self.view
        pts = np.array(self.rope, np.float32)
        m = 14
        u = np.arange(m, dtype=np.float32) / m
        d = pts[1:] - pts[:-1]
        S = (pts[:-1, None, :] + d[:, None, :] * u[None, :, None]).reshape(-1, 2)
        T = ((np.arange(n - 1)[:, None] + u[None, :]) / (n - 1)).ravel()
        D = np.repeat(d, m, 0)
        L = np.hypot(D[:, 0], D[:, 1])[:, None] + 1e-6
        N = np.stack([-D[:, 1], D[:, 0]], 1) / L  # across the thread
        free = chars == 32  # the thread passes behind the hands
        flat_c, flat_k = chars.reshape(-1), colours.reshape(-1, 3)
        base = np.array(THREAD_GREEN, np.float32)
        mint = np.array(THREAD_MINT, np.float32)
        glint = np.array(GLINT, np.float32)
        pulse_all = np.exp(-(((T - head) / SHIMMER_WIDTH) ** 2))  # the pendulum shimmer
        ripple_all = 0.5 + 0.5 * np.sin(2 * np.pi * (7 * T - 0.8 * seconds))  # light flowing along it

        # two strands twisted round each other: a cord about two rows thick, its twist slowly flowing
        phase = 2 * np.pi * (TWIST * T - TWIST_SPEED * seconds)
        amp = THREAD_THICKNESS * self.ch * np.sin(phase)
        cells_k, cells_g, cells_c, cells_z = [], [], [], []
        for sgn in (1, -1, 0):  # two strands, and the glowing middle of the cord between them
            P = S + N * (sgn * amp)[:, None]
            depth = sgn * np.cos(phase) if sgn else np.full(len(S), -0.4, np.float32)
            cx = (P[:, 0] - v0x) / self.cw
            cy = (P[:, 1] - v0y) / self.ch
            ddx = np.gradient(cx)
            ddy = np.gradient(cy) * 2
            r, c = np.floor(cy).astype(np.int64), np.floor(cx).astype(np.int64)
            ok = (r >= 0) & (r < rows) & (c >= 0) & (c < cols)
            steep = np.degrees(np.arctan2(np.abs(ddy), np.abs(ddx) + 1e-9))
            fy = cy - r
            glyph = np.where(fy < 0.36, ord("~"), np.where(fy > 0.68, ord("_"), ord("-")))
            glyph = np.where(steep >= 26, np.where(ddx * ddy < 0, ord("/"), ord("\\")), glyph)
            glyph = np.where(steep >= 70, ord("|"), glyph)
            bright = 0.78 + 0.22 * depth if sgn else np.full(len(S), 0.62, np.float32)
            col = base + (mint - base) * ((0.15 + 0.45 * ripple_all) if sgn else 0.55 * ripple_all)[:, None]
            col = col * bright[:, None]
            twinkle = 0.5 + 0.5 * np.sin(seconds * 3.1 + T * 211.0 + sgn)
            sparkle = (twinkle > 0.993) & (depth > 0)
            glyph = np.where(sparkle | (pulse_all > 0.7) & (depth > 0.5) & (twinkle > 0.75), ord("*"), glyph)
            col = col + (glint - col) * np.maximum(pulse_all * (0.55 + 0.45 * depth), sparkle * 0.9)[:, None]
            cells_k.append((r * cols + c)[ok])
            cells_g.append(glyph[ok])
            cells_c.append(col[ok])
            cells_z.append(depth[ok])
        key = np.concatenate(cells_k)
        glyph = np.concatenate(cells_g)
        col = np.concatenate(cells_c)
        z = np.concatenate(cells_z)
        order = np.lexsort((-z, key))  # where both strands fall in one cell, the front one shows
        key, glyph, col = key[order], glyph[order], col[order]
        first = np.concatenate(([True], key[1:] != key[:-1]))
        key, glyph, col = key[first], glyph[first], col[first]
        show = free.ravel()[key]
        flat_c[key[show]] = glyph[show]
        flat_k[key[show]] = col[show]

        # a soft, twinkling glow around the cord, brightest where the shimmer is
        cx = (S[:, 0] - v0x) / self.cw
        cy = (S[:, 1] - v0y) / self.ch
        oc, orow = np.meshgrid(np.arange(-3, 4), np.arange(-2, 3))
        C = np.floor(cx).astype(np.int64)[:, None] + oc.ravel()[None, :]
        R = np.floor(cy).astype(np.int64)[:, None] + orow.ravel()[None, :]
        dist = np.hypot(C + 0.5 - cx[:, None], (R + 0.5 - cy[:, None]) * 2)
        which = np.repeat(np.arange(len(S))[:, None], C.shape[1], 1)
        ok = (R >= 0) & (R < rows) & (C >= 0) & (C < cols) & (dist < HALO)
        C, R, dist, which = C[ok], R[ok], dist[ok], which[ok]
        key = R * cols + C
        order = np.lexsort((dist, key))
        key, dist, which = key[order], dist[order], which[order]
        first = np.concatenate(([True], key[1:] != key[:-1]))
        key, dist, which = key[first], dist[first], which[first]
        empty = flat_c[key] == 32
        key, dist, which = key[empty], dist[empty], which[empty]
        if len(key):
            twinkle = 0.5 + 0.5 * np.sin(seconds * (2.5 + (key * 7919 % 97) / 25) + key * 1.618)
            near = np.exp(-(((dist - 1.2) / 1.6) ** 2))
            pulse, ripple = pulse_all[which], ripple_all[which]
            glow = near * (0.25 + 0.75 * twinkle) * (0.55 + 1.2 * pulse) * (0.8 + 0.3 * ripple)
            show = glow > 0.3
            k, gl, tw = key[show], glow[show], twinkle[show]
            glyph = np.where(gl > 0.95, ord("+"), np.where(gl > 0.7, ord(":"), np.where(tw > 0.5, ord("."), ord("`"))))
            col = (base + (mint - base) * np.clip(gl, 0, 1)[:, None]) * np.clip(0.4 + 0.6 * gl, 0, 1)[:, None]
            flat_c[k] = glyph
            flat_k[k] = col

        # specks of light drifting up off the thread, more where the shimmer is
        if dt > 0:
            spawn = self.rng.poisson(MOTES * dt)
            for _ in range(spawn):
                s = head + self.rng.normal(0, 0.08) if self.rng.random() < 0.45 else self.rng.random()
                s = min(0.999, max(0.0, s))
                i = int(s * (n - 1))
                f = s * (n - 1) - i
                px = pts[i, 0] + (pts[i + 1, 0] - pts[i, 0]) * f + self.rng.normal(0, 6)
                py = pts[i, 1] + (pts[i + 1, 1] - pts[i, 1]) * f
                life = self.rng.uniform(1.6, 3.6)
                self.motes.append([px, py, self.rng.uniform(-35, -14), 0.0, life, self.rng.uniform(0, 6.3)])
        keep = []
        for mote in self.motes:
            mote[3] += dt
            if mote[3] >= mote[4]:
                continue
            keep.append(mote)
            mote[1] += mote[2] * dt
            x = mote[0] + 7 * math.sin(1.7 * mote[3] + mote[5])
            r, c = int((mote[1] - v0y) / self.ch), int((x - v0x) / self.cw)
            if not (0 <= r < rows and 0 <= c < cols) or chars[r, c] != 32:
                continue
            life = math.sin(math.pi * mote[3] / mote[4])
            chars[r, c] = ord("*") if life > 0.85 else (ord("+") if life > 0.55 else ord("."))
            colours[r, c] = (mint + (glint - mint) * life) * (0.35 + 0.65 * life)
        self.motes = keep[-200:]
        colours &= 0xFC

    def step(self, a, b, dt, seg, damping=DAMPING):
        pts, prev = self.rope, self.prev
        g = GRAVITY * dt * dt
        for i in range(1, len(pts) - 1):
            p, q = pts[i], prev[i]
            vx, vy = (p[0] - q[0]) * damping, (p[1] - q[1]) * damping
            q[0], q[1] = p[0], p[1]
            p[0] += vx
            p[1] += vy + g
        for _ in range(24):
            pts[0][0], pts[0][1] = a
            pts[-1][0], pts[-1][1] = b
            for i in range(len(pts) - 1):
                p, q = pts[i], pts[i + 1]
                dx, dy = q[0] - p[0], q[1] - p[1]
                d = math.hypot(dx, dy) or 1e-6
                if d > seg:  # a string can go slack but not stretch
                    k = (d - seg) / d * 0.5
                    if i > 0:
                        p[0] += dx * k
                        p[1] += dy * k
                    if i + 1 < len(pts) - 1:
                        q[0] -= dx * k
                        q[1] -= dy * k
        pts[0][0], pts[0][1] = a
        pts[-1][0], pts[-1][1] = b


def fit(columns, lines):
    v0x, v0y, v1x, v1y = GEO["view"]
    aspect = (v1y - v0y) / (v1x - v0x) / 2
    cols = min(columns - 1, 400)
    while cols > 40 and int(cols * aspect) >= lines - 1:
        cols -= 1
    return cols


def encode(chars, colours, changed, cache):
    """Terminal output for the cells that changed: cursor jumps, colours, glyphs."""
    key = (colours[..., 0].astype(np.int32) << 16) | (colours[..., 1].astype(np.int32) << 8) | colours[..., 2]
    parts = []
    for r in np.flatnonzero(changed.any(1)):
        idx = np.flatnonzero(changed[r])
        # one run per stretch of changes; short unchanged gaps are simply rewritten
        breaks = np.flatnonzero(np.diff(idx) > 4)
        starts = np.concatenate(([idx[0]], idx[breaks + 1]))
        ends = np.concatenate((idx[breaks], [idx[-1]])) + 1
        text = chars[r].tobytes().decode("ascii")
        keys = key[r].tolist()
        for s, e in zip(starts.tolist(), ends.tolist()):
            parts.append("\033[%d;%dH" % (r + 1, s + 1))
            last = -1
            for c in range(s, e):
                ch = text[c]
                if ch != " ":
                    k = keys[c]
                    if k != last:
                        code = cache.get(k)
                        if code is None:
                            code = cache[k] = "\033[38;2;%d;%d;%dm" % (k >> 16, (k >> 8) & 255, k & 255)
                        parts.append(code)
                        last = k
                parts.append(ch)
    return "".join(parts)


def run():
    import queue
    import threading

    size = shutil.get_terminal_size((160, 50))
    renderer = Renderer(fit(size.columns, size.lines))
    rows, cols = renderer.rows, renderer.cols
    out = sys.stdout
    pending = queue.Queue(maxsize=1)

    def writer():  # the terminal is written to while the next frame is being worked out
        while True:
            text = pending.get()
            if text is None:
                return
            out.write(text)
            out.flush()

    thread = threading.Thread(target=writer, daemon=True)
    thread.start()
    pending.put("\033[?25l\033[40m\033[2J")
    prev_chars = prev_cols = None
    cache = {}
    start = last = time.perf_counter()
    try:
        while True:
            now = time.perf_counter()
            dt = min(0.1, now - last)
            last = now
            chars, colours = renderer.frame(now - start, dt)
            if prev_chars is None:
                changed = np.ones((rows, cols), bool)
            else:
                changed = (chars != prev_chars) | (colours != prev_cols).any(2)
            if changed.any():
                pending.put("\033[40m" + encode(chars, colours, changed, cache) + "\033[0m")
            prev_chars, prev_cols = chars, colours
            time.sleep(max(0.0, 1 / FPS - (time.perf_counter() - now)))
    except KeyboardInterrupt:
        pass
    finally:
        pending.put("\033[0m\033[%d;1H\033[?25h\n" % (rows + 1))
        pending.put(None)
        thread.join(timeout=2)


def still(cols):
    renderer = Renderer(cols)
    chars, _ = renderer.frame(CYCLE / 2, 1 / 30)
    return "\n".join(bytes(row).decode("ascii").rstrip() for row in chars)


def main():
    if np is None:
        print("tie.py needs numpy to animate the hands:  pip install numpy")
        return
    if not sys.stdout.isatty():
        print(still(int(os.environ.get("TIE_WIDTH", 260))))
        return
    if os.name == "nt":
        os.system("")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    run()


if __name__ == "__main__":
    main()
