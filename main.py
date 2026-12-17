"""Deny Everything: The Cat on the Keyboard.

One original picture, drawn programmatically at 2x and downsampled
to 1024x1024: an orange cat sitting on a keyboard, caught
mid-crime, halo crooked, one paw raised in denial and the other
still planted on the glowing ENTER key while the screen behind it
glows with the gibberish it just typed (and sent).

Standard library only: a small scanline rasterizer (spans, polygons,
ellipses, rounded rects, thick lines, alpha blending) plus a PNG
encoder built on zlib/struct, so it runs in a bare python image
with no third-party packages. Deterministic, no network, writes
only /output/entry.png.
"""

import binascii
import math
import struct
import zlib
from pathlib import Path

S = 2                      # supersample factor
W = H = 1024
SW = W * S
SH = H * S
OUT = (255, 154, 60)       # cat orange
OUT_D = (232, 116, 32)     # darker orange for stripes/shadow
CREAM = (255, 240, 214)
INK = (38, 44, 58)         # outline
PINK = (255, 138, 158)
RED = (235, 64, 64)


def smooth(points, closed=True, samples=8):
    """Catmull-Rom spline through points, for organic shapes."""
    p = list(points)
    if closed:
        ext = [p[-1]] + p + [p[0], p[1]]
    else:
        ext = [p[0]] + p + [p[-1]]
    out = []
    for i in range(len(ext) - 3):
        p0, p1, p2, p3 = ext[i:i + 4]
        for j in range(samples):
            t = j / samples
            t2, t3 = t * t, t * t * t
            out.append(tuple(
                0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t
                       + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                       + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3)
                for k in (0, 1)))
    if closed:
        out.append(out[0])
    else:
        out.append(p[-1])
    return out


class Canvas:
    """RGB pixel buffer at supersampled resolution.

    All public coordinates are in 1024-space; primitives scale by S
    and fill horizontal spans, using slice assignment for solid
    colours and per-channel translate tables for alpha blending, so
    pure Python stays fast enough.
    """

    def __init__(self, bg=(15, 43, 70)):
        self.buf = bytearray(bytes(bg) * (SW * SH))
        self._alpha_tables = {}

    # -- span plumbing -------------------------------------------------
    def _span(self, y, x0, x1, color):
        """Fill pixels [x0, x1) on supersampled row y."""
        if y < 0 or y >= SH:
            return
        if x0 < 0:
            x0 = 0
        if x1 > SW:
            x1 = SW
        if x1 <= x0:
            return
        start = (y * SW + x0) * 3
        end = (y * SW + x1) * 3
        if len(color) == 4 and color[3] < 255:
            a = color[3]
            if a == 0:
                return
            buf = self.buf
            for ch in range(3):
                key = (color[ch], a)
                table = self._alpha_tables.get(key)
                if table is None:
                    src, inv = color[ch], 255 - a
                    table = bytes((src * a + d * inv + 127) // 255
                                  for d in range(256))
                    self._alpha_tables[key] = table
                buf[start + ch:end:3] = bytes(
                    buf[start + ch:end:3]).translate(table)
        else:
            self.buf[start:end] = bytes(color[:3]) * (x1 - x0)

    def _rows(self, y0, y1):
        """Supersampled row range covering 1024-space [y0, y1]."""
        return max(0, int(math.floor(y0 * S))), min(SH, int(math.ceil(y1 * S)))

    # -- primitives ----------------------------------------------------
    def rect(self, x0, y0, x1, y1, fill):
        xa, xb = int(round(x0 * S)), int(round(x1 * S))
        ya, yb = self._rows(y0, y1)
        for y in range(ya, yb):
            self._span(y, xa, xb, fill)

    def ellipse(self, x0, y0, x1, y1, fill, outline=None, width=7):
        if outline:
            self._ellipse_fill(x0, y0, x1, y1, outline)
            if fill:
                self._ellipse_fill(x0 + width, y0 + width,
                                   x1 - width, y1 - width, fill)
        elif fill:
            self._ellipse_fill(x0, y0, x1, y1, fill)

    def _ellipse_fill(self, x0, y0, x1, y1, color):
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        rx, ry = (x1 - x0) / 2.0, (y1 - y0) / 2.0
        if rx <= 0 or ry <= 0:
            return
        ya, yb = self._rows(y0, y1)
        for y in range(ya, yb):
            dy = ((y + 0.5) / S - cy) / ry
            if dy <= -1.0 or dy >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - dy * dy)
            self._span(y, int(math.ceil((cx - dx) * S - 0.5)),
                       int(math.ceil((cx + dx) * S - 0.5)), color)

    def rrect(self, x0, y0, x1, y1, r, fill, outline=None, width=6):
        if outline:
            self._rrect_fill(x0, y0, x1, y1, r, outline)
            if fill:
                self._rrect_fill(x0 + width, y0 + width, x1 - width,
                                 y1 - width, max(0.0, r - width), fill)
        elif fill:
            self._rrect_fill(x0, y0, x1, y1, r, fill)

    def _rrect_fill(self, x0, y0, x1, y1, r, color):
        r = min(r, (x1 - x0) / 2.0, (y1 - y0) / 2.0)
        ya, yb = self._rows(y0, y1)
        for y in range(ya, yb):
            py = (y + 0.5) / S
            if py < y0 + r:
                dy = (y0 + r - py) / r if r > 0 else 0.0
                inset = r - r * math.sqrt(max(0.0, 1.0 - dy * dy))
            elif py > y1 - r:
                dy = (py - (y1 - r)) / r if r > 0 else 0.0
                inset = r - r * math.sqrt(max(0.0, 1.0 - dy * dy))
            else:
                inset = 0.0
            self._span(y, int(math.ceil((x0 + inset) * S - 0.5)),
                       int(math.ceil((x1 - inset) * S - 0.5)), color)

    def poly(self, points, fill, outline=None, width=7, smooth_it=False):
        p = smooth(points) if smooth_it else list(points)
        if fill:
            self._poly_fill(p, fill)
        if outline:
            self.line(p + [p[0]], outline, width)

    def _poly_fill(self, points, color):
        """Scanline even-odd fill with an active-edge sweep."""
        pts = [(x * S, y * S) for x, y in points]
        buckets = {}
        y_lo, y_hi = SH, -1
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if y1 == y2:
                continue
            if y1 > y2:
                x1, y1, x2, y2 = x2, y2, x1, y1
            row0 = int(math.ceil(y1 - 0.5))
            row1 = int(math.ceil(y2 - 0.5)) - 1
            if row1 < 0 or row0 >= SH:
                continue
            row0 = max(row0, 0)
            slope = (x2 - x1) / (y2 - y1)
            x_at = x1 + (row0 + 0.5 - y1) * slope
            buckets.setdefault(row0, []).append([x_at, slope, row1])
            y_lo = min(y_lo, row0)
            y_hi = max(y_hi, row1)
        active = []
        for y in range(y_lo, y_hi + 1):
            if y in buckets:
                active.extend(buckets[y])
            active = [e for e in active if e[2] >= y]
            if len(active) >= 2:
                xs = sorted(e[0] for e in active)
                for i in range(0, len(xs) - 1, 2):
                    self._span(y, int(math.ceil(xs[i] - 0.5)),
                               int(math.ceil(xs[i + 1] - 0.5)), color)
            for e in active:
                e[0] += e[1]

    def line(self, points, fill, width=7, smooth_it=False):
        p = smooth(points, closed=False, samples=7) if smooth_it \
            else list(points)
        half = width / 2.0
        for (x1, y1), (x2, y2) in zip(p, p[1:]):
            dx, dy = x2 - x1, y2 - y1
            length = math.hypot(dx, dy)
            if length == 0:
                continue
            nx, ny = -dy / length * half, dx / length * half
            self._poly_fill([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                             (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], fill)
        # round joints/caps; dense spline points need fewer of them
        step = 4 if (smooth_it and width < 20) else 1
        for i, (x, y) in enumerate(p):
            if i % step and i != len(p) - 1:
                continue
            self.ellipse(x - half, y - half, x + half, y + half, fill)

    def arc(self, x0, y0, x1, y1, start, end, fill, width=7):
        """Arc in degrees, 0 = 3 o'clock, increasing clockwise
        (screen coordinates), matching the original drawing."""
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        rx, ry = (x1 - x0) / 2.0, (y1 - y0) / 2.0
        steps = max(8, int(abs(end - start) / 4))
        pts = []
        for i in range(steps + 1):
            a = math.radians(start + (end - start) * i / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.line(pts, fill, width)


def rotator(cx, cy, degrees):
    """Return a point transform rotating about (cx, cy)."""
    a = math.radians(degrees)
    ca, sa = math.cos(a), math.sin(a)

    def tf(x, y):
        dx, dy = x - cx, y - cy
        return (cx + dx * ca - dy * sa, cy + dx * sa + dy * ca)

    return tf


def rrect_points(x0, y0, x1, y1, r, tf=None):
    """Perimeter points of a rounded rect, optionally transformed."""
    pts = []
    corners = [(x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0),
               (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)]
    for cx, cy, start in corners:
        for i in range(7):
            a = math.radians(start + i * 15)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    if tf:
        pts = [tf(x, y) for x, y in pts]
    return pts


def circle_points(cx, cy, rx, ry, tf=None, steps=48):
    pts = [(cx + rx * math.cos(2 * math.pi * i / steps),
            cy + ry * math.sin(2 * math.pi * i / steps))
           for i in range(steps)]
    if tf:
        pts = [tf(x, y) for x, y in pts]
    return pts


# --- tiny stroke font (chunky picture-book letters, no font files) ---
# Each glyph: list of polylines on a 0..0.7 x 0..1 grid.
FONT = {
    "A": [[(0, 1), (.35, 0), (.7, 1)], [(.16, .62), (.54, .62)]],
    "B": [[(0, 0), (0, 1)], [(0, 0), (.42, 0), (.55, .22), (.42, .48), (0, .48)],
          [(0, .48), (.48, .48), (.6, .72), (.45, 1), (0, 1)]],
    "C": [[(.66, .18), (.4, 0), (.14, .14), (0, .5), (.14, .86), (.4, 1), (.66, .82)]],
    "D": [[(0, 0), (0, 1)], [(0, 0), (.4, 0), (.66, .3), (.66, .7), (.4, 1), (0, 1)]],
    "E": [[(.62, 0), (0, 0), (0, 1), (.62, 1)], [(0, .5), (.5, .5)]],
    "F": [[(.62, 0), (0, 0), (0, 1)], [(0, .48), (.48, .48)]],
    "G": [[(.66, .2), (.38, 0), (.12, .16), (0, .52), (.14, .86), (.4, 1), (.66, .9),
           (.66, .58), (.42, .58)]],
    "H": [[(0, 0), (0, 1)], [(.7, 0), (.7, 1)], [(0, .5), (.7, .5)]],
    "I": [[(.35, 0), (.35, 1)], [(.1, 0), (.6, 0)], [(.1, 1), (.6, 1)]],
    "J": [[(.6, 0), (.6, .78), (.42, 1), (.12, .94), (0, .72)]],
    "K": [[(0, 0), (0, 1)], [(.66, 0), (0, .52)], [(.18, .38), (.68, 1)]],
    "L": [[(0, 0), (0, 1), (.62, 1)]],
    "M": [[(0, 1), (0, 0), (.35, .55), (.7, 0), (.7, 1)]],
    "N": [[(0, 1), (0, 0), (.7, 1), (.7, 0)]],
    "O": [[(.35, 0), (.62, .12), (.7, .5), (.58, .9), (.35, 1), (.12, .9),
           (0, .5), (.1, .12), (.35, 0)]],
    "P": [[(0, 1), (0, 0), (.45, 0), (.64, .24), (.45, .5), (0, .5)]],
    "Q": [[(.35, 0), (.62, .12), (.7, .5), (.58, .9), (.35, 1), (.12, .9),
           (0, .5), (.1, .12), (.35, 0)], [(.42, .72), (.72, 1.02)]],
    "R": [[(0, 1), (0, 0), (.45, 0), (.64, .24), (.45, .5), (0, .5)],
          [(.34, .5), (.68, 1)]],
    "S": [[(.64, .16), (.4, 0), (.12, .14), (.06, .36), (.3, .52), (.58, .62),
           (.64, .84), (.4, 1), (.08, .88)]],
    "T": [[(0, 0), (.7, 0)], [(.35, 0), (.35, 1)]],
    "U": [[(0, 0), (0, .72), (.16, .96), (.52, .96), (.7, .72), (.7, 0)]],
    "V": [[(0, 0), (.35, 1), (.7, 0)]],
    "W": [[(0, 0), (.16, 1), (.35, .3), (.54, 1), (.7, 0)]],
    "X": [[(0, 0), (.7, 1)], [(.7, 0), (0, 1)]],
    "Y": [[(0, 0), (.35, .45), (.7, 0)], [(.35, .45), (.35, 1)]],
    "Z": [[(0, 0), (.7, 0), (0, 1), (.7, 1)]],
    ";": [[(.3, .18), (.34, .3)], [(.42, .62), (.3, .92), (.14, 1)]],
    "!": [[(.35, 0), (.35, .68)], [(.33, .88), (.37, .96)]],
    "?": [[(.08, .2), (.3, 0), (.58, .1), (.6, .34), (.36, .52), (.35, .68)],
          [(.33, .88), (.37, .96)]],
    ".": [[(.3, .9), (.38, .98)]],
    ":": [[(.3, .2), (.36, .3)], [(.3, .78), (.36, .88)]],
    "-": [[(.08, .5), (.6, .5)]],
    " ": [],
}


def text(c, x, y, s, size, fill, width=None, tf=None):
    """Draw uppercase stroke text; size = cap height in px."""
    w = width or max(3.0, size * 0.16)
    cx = x
    for ch in s.upper():
        for stroke in FONT.get(ch, []):
            pts = [(cx + gx * size, y + gy * size) for gx, gy in stroke]
            if tf:
                pts = [tf(px, py) for px, py in pts]
            c.line(pts, fill, w, smooth_it=len(stroke) > 2)
        cx += size * 0.92
    return cx - x


def text_w(s, size):
    return len(s) * size * 0.92


def background(c):
    # vertical gradient, deep indigo to teal, plus a warm spotlight
    top, bot = (23, 52, 92), (10, 34, 54)
    for y in range(SH):
        t = y / SH
        col = tuple(int(top[k] + (bot[k] - top[k]) * t) for k in range(3))
        c._span(y, 0, SW, col)
    # soft spotlight: many faint concentric ellipses fake the blur
    # without visible banding
    outer = (40, -240, 984, 820)
    inner = (300, -40, 724, 560)
    for i in range(12):
        t = i / 12
        box = tuple(outer[k] + (inner[k] - outer[k]) * t for k in range(4))
        c.ellipse(*box, (255, 216, 145, 9))


def monitor(c):
    # bezel + glowing screen behind the cat
    c.rrect(56, 44, 968, 596, 34, (26, 34, 48), INK, 8)
    c.rrect(84, 72, 940, 568, 22, (205, 252, 231))
    # screen glow spilling onto the room
    c.rrect(84, 72, 940, 150, 22, (255, 255, 255, 90))
    # window bar
    c.rrect(84, 72, 940, 128, 22, (148, 222, 196))
    c.rect(84, 106, 940, 128, (148, 222, 196))
    for i, col in enumerate([(235, 64, 64), (250, 190, 60), (70, 200, 120)]):
        c.ellipse(112 + i * 44, 86, 140 + i * 44, 114, col)
    text(c, 700, 84, "MAIL", 30, (20, 90, 80))
    # gibberish the cat typed, big enough to read at thumbnail size
    rows = [
        "ASDFJKL;ASDFJKL;ASDF",
        "QWERTYUIOPZXCVBNMQWE",
        "HJKL;HJKL;ASDFGHJKL;",
        "ZXCVBNMQWERTYUIOPASD",
        "PPPPPPPPPPPPPPPPPPPP",
    ]
    y = 152
    for i, row in enumerate(rows):
        if i == 2:
            c.rrect(104, y - 8, 920, y + 52, 10, (255, 236, 150))
        text(c, 116, y, row, 42, (18, 96, 92))
        y += 76
    # blinking cursor block after the last row
    cx = 116 + text_w(rows[-1], 42) + 6
    c.rrect(cx, y - 76, cx + 32, y - 76 + 44, 4, (18, 96, 92))
    # (the SENT stamp is drawn last, over the monitor's corner)


def tail(c):
    # striped tail curling up the right side, tip flicking
    path = [(720, 810), (900, 830), (968, 700), (962, 540), (918, 452),
            (946, 372)]
    c.line(path, INK, 72, smooth_it=True)
    c.line(path, OUT, 56, smooth_it=True)
    sp = smooth(path, closed=False)
    for t in (0.18, 0.42, 0.66, 0.88):
        x, y = sp[int(t * (len(sp) - 1))]
        c.line([(x - 19, y - 13), (x + 19, y + 13)], OUT_D, 15)


def body(c):
    # sitting torso, mostly hidden by the head and keyboard
    c.ellipse(252, 520, 772, 950, OUT, INK, 8)
    c.ellipse(372, 640, 652, 940, CREAM)          # belly
    for x in (330, 694):                          # side stripes
        for dy in (0, 56, 112):
            c.line([(x, 660 + dy), (x + (44 if x < 512 else -44), 684 + dy)],
                   OUT_D, 15)


def ear(c, side):
    # side: -1 left, +1 right
    cx = 512 + side * 196
    tip = (cx + side * 66, 128)
    outer = [(cx - side * 108, 330), (cx - side * 40, 196), tip,
             (cx + side * 92, 250), (cx + side * 104, 372)]
    c.poly(outer, OUT, INK, 8, smooth_it=True)
    inner = [(cx - side * 52, 318), (cx - side * 18, 224),
             (cx + side * 48, 196), (cx + side * 58, 318)]
    c.poly(inner, PINK, smooth_it=True)


def head(c):
    ear(c, -1)
    ear(c, 1)
    # cheek fluff
    for side in (-1, 1):
        cx = 512 + side * 238
        c.poly([(cx, 430), (cx + side * 74, 486), (cx + side * 6, 520),
                (cx + side * 66, 566), (cx - side * 30, 600)],
               OUT, INK, 7, smooth_it=True)
    c.ellipse(246, 196, 778, 660, OUT, INK, 8)
    # muzzle
    c.ellipse(392, 478, 632, 640, CREAM)
    # forehead stripes
    for dx, tilt in ((-86, -16), (0, 0), (86, 16)):
        c.line([(512 + dx, 232), (512 + dx + tilt, 306)], OUT_D, 19)
    for side in (-1, 1):                          # cheek stripes
        for dy in (0, 44):
            x = 512 + side * 238
            c.line([(x, 452 + dy), (x - side * 62, 466 + dy)], OUT_D, 14)
    # blush
    for side in (-1, 1):
        x = 512 + side * 168
        c.ellipse(x - 44, 512, x + 44, 556, (255, 150, 140, 150))
    # eyes: huge, pupils slid up-and-away (side-eye denial)
    for side in (-1, 1):
        cx = 512 + side * 118
        c.ellipse(cx - 66, 344, cx + 66, 502, (255, 255, 255), INK, 7)
        ix, iy = cx - 26, 396                     # iris looks away from paw
        c.ellipse(ix - 38, iy - 44, ix + 38, iy + 44, (46, 160, 90), INK, 5)
        c.ellipse(ix - 17, iy - 34, ix + 17, iy + 34, (20, 24, 32))
        c.ellipse(ix - 24, iy - 40, ix - 2, iy - 16, (255, 255, 255))
        c.ellipse(ix + 8, iy + 12, ix + 22, iy + 26, (255, 255, 255))
        # raised innocent brows
        c.arc(cx - 62, 288, cx + 62, 372, 195, 345, INK, 11)
    # nose + small flat "who, me?" mouth
    c.poly([(486, 516), (538, 516), (512, 548)], (240, 96, 120), INK, 5,
           smooth_it=True)
    c.line([(512, 548), (512, 566)], INK, 7)
    c.arc(452, 540, 514, 596, 20, 150, INK, 8)
    c.arc(510, 540, 572, 596, 30, 160, INK, 8)
    # whiskers
    for side in (-1, 1):
        for dy, tilt in ((-16, -26), (12, 2), (40, 30)):
            x = 512 + side * 128
            c.line([(x, 536 + dy), (x + side * 150, 536 + dy + tilt)],
                   (255, 255, 255), 6)
    # crooked halo: innocence, slightly slipped. Drawn as a rotated
    # elliptical ring (thick polyline) with a translucent glow pass.
    tf = rotator(512, 157, -9)
    ring = circle_points(512, 157, 140, 39, tf=tf, steps=72)
    c.line(ring + [ring[0]], (255, 205, 60, 48), 30)
    c.line(ring + [ring[0]], (255, 205, 60), 17)
    # one guilty sweat drop flying off
    c.poly([(806, 300), (838, 368), (820, 402), (782, 402), (768, 366)],
           (120, 210, 250), INK, 6, smooth_it=True)
    c.ellipse(788, 362, 804, 388, (255, 255, 255))


def raised_paw(c):
    # left paw up, palm out: "wasn't me"
    c.line([(336, 712), (238, 640)], INK, 104)
    c.line([(336, 712), (238, 640)], OUT, 86)
    for dx in (-30, 0, 30):
        c.line([(300 + dx // 2, 668), (282 + dx // 2, 636)], OUT_D, 13)
    c.ellipse(104, 470, 268, 646, OUT, INK, 8)    # paw
    c.ellipse(146, 548, 226, 622, PINK)           # main pad
    for dx, dy in ((-52, -6), (-18, -30), (20, -30), (54, -4)):
        c.ellipse(186 + dx - 19, 526 + dy - 23, 186 + dx + 19, 526 + dy + 23,
                   PINK, INK, 4)
    # denial motion arcs
    for r in (104, 140):
        c.arc(186 - r, 558 - r, 186 + r, 558 + r, 140, 225,
              (255, 255, 255), 8)


def keyboard(c):
    # foreground keyboard in slight perspective
    c.poly([(52, 752), (972, 752), (1012, 1024), (12, 1024)],
           (44, 56, 76), INK, 8)
    rows = [(776, 828, 15), (840, 896, 14), (908, 1006, 12)]
    accents = {(0, 0): RED, (0, 14): (250, 190, 60), (1, 13): (70, 200, 120),
               (2, 0): (90, 160, 250), (2, 11): (250, 190, 60)}
    for ri, (y0, y1, n) in enumerate(rows):
        spread = 26 * ri
        x_lo, x_hi = 78 - spread, 946 + spread
        kw = (x_hi - x_lo) / n
        for ki in range(n):
            x0 = x_lo + ki * kw + 5
            x1 = x_lo + (ki + 1) * kw - 5
            col = accents.get((ri, ki), (226, 232, 240))
            if 380 < (x0 + x1) / 2 < 644 and ri == 0:
                col = (150, 160, 176)             # keys squashed under cat
            c.rrect(x0, y0, x1, y1, 10, col, INK, 4)
    # spacebar
    c.rrect(330, 962, 694, 1006, 12, (226, 232, 240), INK, 4)
    # the big red ENTER key, glowing under the planted paw
    for r, a in ((150, 32), (112, 48)):
        c.ellipse(806 - r, 884 - r * 0.62, 806 + r, 884 + r * 0.62,
                  (255, 90, 80, a))
    c.rrect(538, 836, 916, 934, 16, RED, INK, 7)
    text(c, 556, 874, "ENTER", 34, (255, 255, 255))
    # a couple of keys popped off by the crime, tumbling in the air
    for (x, y, ch, ang) in ((128, 668, "Q", 18), (896, 640, "P", -22)):
        tf = rotator(x, y, ang)
        pts = rrect_points(x - 46, y - 46, x + 46, y + 46, 16, tf=tf)
        c.poly(pts, (226, 232, 240), INK, 6)
        text(c, x - 18, y - 26, ch, 52, INK, tf=tf)


def planted_paw(c):
    # right leg down, paw still planted on ENTER
    c.line([(648, 690), (788, 836)], INK, 112)
    c.line([(648, 690), (788, 836)], OUT, 94)
    for dx in (-26, 8):
        c.line([(690 + dx, 736), (726 + dx, 772)], OUT_D, 14)
    c.ellipse(706, 800, 906, 940, OUT, INK, 8)    # paw over the key
    for dx in (-58, 0, 58):                       # toe separations
        c.arc(806 + dx - 34, 880, 806 + dx + 34, 946, 180, 360, INK, 7)
    for dx in (-58, 0, 58):                       # toe beans peeking
        c.ellipse(806 + dx - 17, 900, 806 + dx + 17, 932, PINK, INK, 4)
    # impact rings: the key is DOWN
    for r in (128, 168):
        c.arc(806 - r, 884 - r * 0.6, 806 + r, 884 + r * 0.6, 200, 340,
              (255, 255, 255), 8)


def hind_paw(c):
    # left hind paw splayed on the keys
    c.ellipse(196, 884, 420, 1004, OUT, INK, 8)
    for dx in (-62, 0, 62):
        c.arc(308 + dx - 36, 936, 308 + dx + 36, 1010, 180, 360, INK, 7)
        c.ellipse(308 + dx - 18, 958, 308 + dx + 18, 990, PINK, INK, 4)


def sent_stamp(c):
    """The twist, stamped crooked over the monitor's top-right corner:
    the gibberish mail has already been sent."""
    cx, cy = 842, 71
    tf = rotator(cx, cy, 8)
    pts = rrect_points(cx - 140, cy - 55, cx + 140, cy + 55, 18, tf=tf)
    c.poly(pts, (255, 255, 255, 242), RED, 9)
    badge = circle_points(cx - 93, cy, 27, 27, tf=tf)
    c.poly(badge, (70, 200, 120), INK, 5)
    check = [tf(cx - 105, cy + 1), tf(cx - 93, cy + 15), tf(cx - 73, cy - 15)]
    c.line(check, (255, 255, 255), 9)
    text(c, cx - 44, cy - 21, "SENT!", 42, RED, tf=tf)


def draw():
    c = Canvas()
    background(c)
    monitor(c)
    tail(c)
    body(c)
    head(c)
    raised_paw(c)
    c.ellipse(150, 636, 392, 820, OUT, INK, 8)    # haunches peeking over
    c.ellipse(632, 636, 874, 820, OUT, INK, 8)    # the keyboard's top edge
    keyboard(c)
    hind_paw(c)
    planted_paw(c)
    sent_stamp(c)
    return c


def downsample(c):
    """Box-average the 2x buffer down to 1024x1024 RGB bytes."""
    buf = c.buf
    out = bytearray(W * H * 3)
    row = SW * 3
    for y in range(H):
        r0 = (2 * y) * row
        r1 = r0 + row
        o = y * W * 3
        for x in range(W):
            i = r0 + x * 6
            j = r1 + x * 6
            out[o] = (buf[i] + buf[i + 3] + buf[j] + buf[j + 3] + 2) >> 2
            out[o + 1] = (buf[i + 1] + buf[i + 4] + buf[j + 1]
                          + buf[j + 4] + 2) >> 2
            out[o + 2] = (buf[i + 2] + buf[i + 5] + buf[j + 2]
                          + buf[j + 5] + 2) >> 2
            o += 3
    return bytes(out)


def encode_png(rgb):
    """Encode 1024x1024 RGB bytes as a PNG (filter 0 rows)."""
    stride = W * 3
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", binascii.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
            + chunk(b"IEND", b""))


def main():
    out_dir = Path("/output") if Path("/output").is_dir() else Path("output")
    out_dir.mkdir(parents=True, exist_ok=True)
    for child in out_dir.iterdir():               # clean contents only
        if child.is_file():
            child.unlink()
    png = encode_png(downsample(draw()))
    (out_dir / "entry.png").write_bytes(png)


if __name__ == "__main__":
    main()
