"""Build tie.py from hands.png.

Needs Pillow and numpy to build. tie.py itself needs only numpy.

    python make_tie.py

This prepares the source layers that tie.py animates and turns into ASCII
every frame:

* the light on the hands (with extra local contrast so tendons, knuckles and
  creases read), with a contact shadow around every bead,
* where the bracelet beads sit (tie.py draws them itself, bead by bead),
* a skinning map that ties every pixel to a finger (or the palm), using the
  knuckle-to-fingertip landmarks of each finger, so each finger can bend at
  its own knuckle.
"""

import base64
import math
import zlib

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

PHOTO = "hands.png"
VIEW = (0, 140, 1774, 810)  # the part of the photo shown on screen
SOURCE = (0, 80, 1774, 870)  # a little more, so the hands can move
SOURCE_WIDTH = 1280  # resolution the layers are stored at
FONT = "consola.ttf"
STROKES = "/\\|()_-'`,.^~<>[]\";!"  # glyphs that can follow an outline or crease

LOCAL_CONTRAST = (24, 90, 0)  # large-radius unsharp mask: tendons, knuckles
SHARPEN = (1.6, 160, 1)  # fine detail: creases, nails, hair

BEADS = [  # (x, y, radius) of every bead, in hands.png pixels
    (183, 259, 16), (198, 261, 16), (174, 278, 19), (163, 306, 19), (153, 342, 20),
    (141, 384, 20), (130, 426, 20), (123, 470, 19), (121, 506, 19), (128, 528, 16),
    (1610, 190, 17), (1620, 212, 18), (1630, 242, 20), (1636, 264, 8), (1641, 287, 21),
    (1647, 311, 8), (1652, 337, 20), (1657, 370, 20), (1660, 392, 18),
]
CONTACT_SHADOW = 0.22  # skin right around each bead is darkened to this

# the bracelets are redrawn as clean, evenly spaced beads along the line of the photo's beads
BRACELETS = {  # side: (path through the photo's bead centres, bead radius in photo pixels)
    "left": ([(192, 254), (174, 278), (163, 306), (153, 342), (141, 384), (130, 426), (123, 470), (121, 506), (130, 532)], 22),
    "right": ([(1604, 180), (1620, 212), (1630, 242), (1641, 287), (1652, 337), (1657, 370), (1662, 398)], 21),
}
GAP = 0.97  # bead spacing, in bead diameters
SWEEP = 64  # source pixels: how far a bent finger can move from where it is in the photo


def bead_layout():
    """(x, y, r, side, n) for every bead: evenly spaced along each bracelet."""
    out = []
    for side, (path, r) in BRACELETS.items():
        pts = np.array(path, np.float64)
        seg = np.hypot(*(pts[1:] - pts[:-1]).T)
        total = seg.sum()
        count = int(total // (2 * r * GAP)) + 1
        start = (total - (count - 1) * 2 * r * GAP) / 2
        cum = np.concatenate(([0], np.cumsum(seg)))
        for n in range(count):
            s = start + n * 2 * r * GAP
            i = min(np.searchsorted(cum, s) - 1, len(seg) - 1)
            i = max(i, 0)
            f = (s - cum[i]) / seg[i]
            x, y = pts[i] + (pts[i + 1] - pts[i]) * f
            out.append((round(float(x), 1), round(float(y), 1), r, side, n))
    return out

# each finger: knuckle -> joints -> pad, with the finger's radius (from tie.html)
RIGS = {
    "left": {
        "wrist": (240, 390), "elbow": (-420, 980), "clasp": (130, 525),
        "fingers": [
            [(505, 319, 60), (676, 347, 42), (781, 374, 34), (847, 390, 29)],
            [(462, 367, 65), (639, 458, 51), (680, 566, 35), (686, 638, 29)],
            [(389, 412, 61), (557, 546, 46), (564, 640, 34), (539, 699, 24)],
            [(326, 461, 60), (456, 599, 42), (460, 651, 32), (441, 683, 20)],
        ],
    },
    "right": {
        "wrist": (1590, 300), "elbow": (2250, 900), "clasp": (1658, 381),
        "fingers": [
            [(1287, 303, 43), (1099, 336, 35), (988, 367, 28), (930, 386, 22)],
            [(1313, 333, 53), (1119, 427, 36), (1071, 519, 29), (1052, 581, 24)],
            [(1360, 368, 57), (1183, 475, 36), (1157, 568, 28), (1163, 629, 20)],
            [(1411, 401, 48), (1285, 523, 32), (1252, 588, 24), (1234, 628, 18)],
        ],
    },
}
SPLIT_X = 890  # between the two hands
CLASP_A, CLASP_B, THREAD_LENGTH = (130, 525), (1658, 381), 1714  # as in tie.html


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def glyph_masks(charset):
    font = ImageFont.truetype(FONT, 64)
    adv = font.getlength("M")
    ascent, descent = font.getmetrics()
    cw, chh = int(round(adv)), ascent + descent
    masks = []
    for ch in charset:
        im = Image.new("L", (cw, chh), 0)
        ImageDraw.Draw(im).text((0, 0), ch, fill=255, font=font)
        small = im.resize((4, 8), Image.Resampling.BOX)
        masks.append([round(v / 255, 3) for v in np.asarray(small, dtype=np.float32).ravel()])
    return masks


def layers(photo):
    h, w = photo.height, photo.width
    rgb = np.asarray(photo, dtype=np.float32)
    lum = np.asarray(
        photo.convert("L").filter(ImageFilter.UnsharpMask(*LOCAL_CONTRAST)).filter(ImageFilter.UnsharpMask(*SHARPEN)),
        dtype=np.float32,
    ) / 255.0
    yy, xx = np.mgrid[0:h, 0:w]

    inside = np.zeros((h, w), bool)
    near = np.zeros((h, w), bool)
    band = np.zeros((h, w), bool)
    circles = BEADS + [(x, y, r) for x, y, r, _, _ in bead_layout()]
    for x, y, r in circles:
        d2 = (xx - x) ** 2 + (yy - y) ** 2
        inside |= d2 < (r * 1.05) ** 2
        near |= d2 < (r * 1.5) ** 2
        band |= d2 < (r * 1.35) ** 2
    mx, mn = rgb.max(2) / 255, rgb.min(2) / 255
    silver = band & ((mx - mn) / np.maximum(mx, 1e-3) < 0.25) & (mx > 0.35)
    under = inside | silver

    # skin: contact shadow around the beads, nothing under them (tie.py draws the beads itself)
    lum = np.where(near & ~under, lum * CONTACT_SHADOW, lum)
    return np.where(under, 0.0, lum)


def skin_maps(xs, ys):
    """For every source pixel: which finger, how far along it (0 knuckle .. 3 tip), and how clearly it is that finger's."""
    fid = np.zeros(xs.shape, np.uint8)
    along = np.zeros(xs.shape, np.float32)
    weight = np.zeros(xs.shape, np.float32)
    for side, rig in RIGS.items():
        mine = xs < SPLIT_X if side == "left" else xs >= SPLIT_X
        x, y = xs[mine], ys[mine]
        best = np.full(x.shape, np.inf)
        second = np.full(x.shape, np.inf)
        b_f = np.zeros(x.shape, np.uint8)
        b_along = np.zeros(x.shape, np.float32)
        for f, chain in enumerate(rig["fingers"]):
            near = np.full(x.shape, np.inf)
            prog = np.zeros(x.shape, np.float32)
            for j in range(3):
                (ax, ay, ar), (bx, by, br) = chain[j], chain[j + 1]
                dx, dy = bx - ax, by - ay
                t = np.clip(((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy), 0, 1)
                r = ar + (br - ar) * t
                d = ((x - ax - t * dx) ** 2 + (y - ay - t * dy) ** 2) / (r * r)
                closer = d < near
                near = np.where(closer, d, near)
                prog = np.where(closer, j + t, prog)
            better = near < best
            second = np.where(better, best, np.minimum(second, near))
            best = np.where(better, near, best)
            b_f = np.where(better, f, b_f)
            b_along = np.where(better, prog, b_along)
        sep = smooth(0, 1.25, second - best)
        fid[mine] = b_f
        along[mine] = b_along
        weight[mine] = sep
    return fid, along, weight


def rope_length():
    """Thread length so that it never sags off the bottom while the hands are closest."""
    (ax, ay), (bx, by) = CLASP_A, CLASP_B
    span = bx - ax - 20

    def bottom(length):
        rise = by - ay
        ratio = math.sqrt(length**2 - rise**2) / span
        lo, hi = 0.0, 3.0
        for _ in range(50):
            u = (lo + hi) / 2
            if math.sinh(u) / u < ratio:
                lo = u
            else:
                hi = u
        curv = span / (lo + hi)
        off = -math.atanh(rise / length) - (lo + hi) / 2
        start = math.cosh(off)
        return max(ay + curv * (start - math.cosh(off + span * i / 200 / curv)) for i in range(201))

    length = THREAD_LENGTH
    while bottom(length) > VIEW[3] - 30:
        length -= 5
    return length


def blob(arr):
    return (list(arr.shape), str(arr.dtype), base64.b85encode(zlib.compress(arr.tobytes(), 9)).decode("ascii"))


def main():
    photo = Image.open(PHOTO).convert("RGB")
    lum = layers(photo)
    k = SOURCE_WIDTH / (SOURCE[2] - SOURCE[0])
    sh = round((SOURCE[3] - SOURCE[1]) * k)
    box = SOURCE

    lum_s = np.asarray(Image.fromarray((np.clip(lum, 0, 1) * 255).astype(np.uint8)).resize((SOURCE_WIDTH, sh), Image.Resampling.BOX, box=box))
    ys, xs = np.mgrid[0:sh, 0:SOURCE_WIDTH].astype(np.float32)
    xs = SOURCE[0] + (xs + 0.5) / k
    ys = SOURCE[1] + (ys + 0.5) / k
    fid, along, weight = skin_maps(xs, ys)
    # where each finger can sweep to: its own skin, grown by the farthest a fingertip moves
    skin = lum_s > 20
    reach = np.zeros(fid.shape, np.uint8)
    for f in range(4):
        own = Image.fromarray(((fid == f) & skin & (along > 0.05)).astype(np.uint8) * 255)
        for _ in range(SWEEP // 4):
            own = own.filter(ImageFilter.MaxFilter(9))
        reach |= (np.asarray(own) > 0).astype(np.uint8) << f

    assets = {
        "lum": blob(lum_s.astype(np.uint8)),
        "finger": blob(fid),
        "along": blob(np.clip(along * 80, 0, 255).astype(np.uint8)),
        "sep": blob(np.clip(weight * 255, 0, 255).astype(np.uint8)),
        "reach": blob(reach),
    }
    geo = {
        "view": VIEW, "source": SOURCE, "scale": k, "split": SPLIT_X,
        "rigs": {s: {"wrist": r["wrist"], "elbow": r["elbow"], "clasp": r["clasp"],
                     "chains": [[j[:2] for j in f] for f in r["fingers"]], "tip": r["fingers"][0][3][:2],
                     "palm": tuple(round(float(v), 1) for v in np.mean([f[0][:2] for f in r["fingers"]], 0))}
                 for s, r in RIGS.items()},
        "rope": rope_length(),
        "beads": bead_layout(),
        "strokes": STROKES, "masks": glyph_masks(STROKES),
    }
    template = open("tie_template.py", encoding="utf-8").read()
    out = template.replace("@@GEO@@", repr(geo)).replace("@@ASSETS@@", repr(assets))
    with open("tie.py", "w", encoding="utf-8", newline="\n") as f:
        f.write(out)
    print(f"tie.py written: {len(out) // 1024} KB, thread length {geo['rope']}")


if __name__ == "__main__":
    main()
