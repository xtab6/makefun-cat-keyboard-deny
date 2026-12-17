"""Deny Everything: The Cat on the Keyboard.

One original picture, drawn programmatically with PIL at 2x and
downsampled to 1024x1024: an orange cat sitting on a keyboard,
caught mid-crime, halo crooked, one paw raised in denial and the
other still planted on the glowing ENTER key while the screen
behind it glows with the gibberish it just typed (and sent).
Deterministic, no network, writes only /output/entry.png.
"""

import math
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

S = 2                      # supersample factor
W = H = 1024
OUT = (255, 154, 60)       # cat orange
OUT_D = (232, 116, 32)     # darker orange for stripes/shadow
CREAM = (255, 240, 214)
INK = (38, 44, 58)         # outline
PINK = (255, 138, 158)
RED = (235, 64, 64)


def sc(v):
    return v * S


def box(x0, y0, x1, y1):
    return [sc(x0), sc(y0), sc(x1), sc(y1)]


def pts(points):
    return [(sc(x), sc(y)) for x, y in points]


def smooth(points, closed=True, samples=14):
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
    def __init__(self):
        self.img = Image.new("RGB", (W * S, H * S), (15, 43, 70))
        self.d = ImageDraw.Draw(self.img, "RGBA")

    def ellipse(self, x0, y0, x1, y1, fill, outline=None, width=7):
        self.d.ellipse(box(x0, y0, x1, y1), fill=fill,
                       outline=outline, width=int(sc(width)) if outline else 1)

    def rrect(self, x0, y0, x1, y1, r, fill, outline=None, width=6):
        self.d.rounded_rectangle(box(x0, y0, x1, y1), radius=sc(r), fill=fill,
                                 outline=outline,
                                 width=int(sc(width)) if outline else 1)

    def poly(self, points, fill, outline=None, width=7, smooth_it=False):
        p = smooth(points) if smooth_it else points
        self.d.polygon(pts(p), fill=fill)
        if outline:
            self.line(p + [p[0]], outline, width)

    def line(self, points, fill, width=7, smooth_it=False):
        p = smooth(points, closed=False) if smooth_it else points
        self.d.line(pts(p), fill=fill, width=int(sc(width)), joint="curve")
        r = width / 2
        for x, y in (p[0], p[-1]):
            self.ellipse(x - r, y - r, x + r, y + r, fill)

    def arc(self, x0, y0, x1, y1, start, end, fill, width=7):
        self.d.arc(box(x0, y0, x1, y1), start, end, fill=fill,
                   width=int(sc(width)))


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


def text(c, x, y, s, size, fill, width=None):
    """Draw uppercase stroke text; size = cap height in px. Returns width."""
    w = width or max(3.0, size * 0.16)
    cx = x
    for ch in s.upper():
        glyph = FONT.get(ch, [])
        for stroke in glyph:
            c.line([(cx + gx * size, y + gy * size) for gx, gy in stroke],
                   fill, w, smooth_it=len(stroke) > 2)
        cx += size * 0.92
    return cx - x


def text_w(s, size):
    return len(s) * size * 0.92


def background(c):
    # vertical gradient, deep indigo to teal, plus a warm spotlight
    top, bot = (23, 52, 92), (10, 34, 54)
    for i in range(H):
        t = i / H
        col = tuple(int(top[k] + (bot[k] - top[k]) * t) for k in range(3))
        c.d.line([(0, sc(i)), (sc(W), sc(i))], fill=col, width=S)
    glow = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse(box(90, -180, 934, 760), fill=(255, 214, 140, 70))
    glow = glow.filter(ImageFilter.GaussianBlur(sc(90)))
    c.img.paste(Image.alpha_composite(c.img.convert("RGBA"), glow).convert("RGB"),
                (0, 0))
    c.d = ImageDraw.Draw(c.img, "RGBA")


def monitor(c):
    # bezel + glowing screen behind the cat
    c.rrect(56, 44, 968, 596, 34, (26, 34, 48), INK, 8)
    c.rrect(84, 72, 940, 568, 22, (205, 252, 231))
    # screen glow spilling onto the room
    c.rrect(84, 72, 940, 150, 22, (255, 255, 255, 90))
    # window bar
    c.rrect(84, 72, 940, 128, 22, (148, 222, 196))
    c.d.rectangle(box(84, 106, 940, 128), fill=(148, 222, 196))
    for i, col in enumerate([(235, 64, 64), (250, 190, 60), (70, 200, 120)]):
        c.ellipse(112 + i * 44, 86, 140 + i * 44, 114, col)
    text(c, 700, 84, "MAIL", 30, (20, 90, 80))
    # gibberish the cat typed, big enough to read at thumbnail size
    rows = [
        ("ASDFJKL;ASDFJKL;ASDF", (18, 96, 92)),
        ("QWERTYUIOPZXCVBNMQWE", (18, 96, 92)),
        ("HJKL;HJKL;ASDFGHJKL;", (18, 96, 92)),
        ("ZXCVBNMQWERTYUIOPASD", (18, 96, 92)),
        ("PPPPPPPPPPPPPPPPPPPP", (18, 96, 92)),
    ]
    y = 152
    for i, (row, col) in enumerate(rows):
        if i == 2:
            c.rrect(104, y - 8, 920, y + 52, 10, (255, 236, 150))
        text(c, 116, y, row, 42, col)
        y += 76
    # blinking cursor block after the last row
    c.rrect(116 + text_w(rows[-1][0], 42) + 6, y - 76, 116 + text_w(rows[-1][0], 42) + 38,
            y - 76 + 44, 4, (18, 96, 92))
    # (the SENT stamp is drawn last, over the monitor's corner)


def tail(c):
    # striped tail curling up the right side, tip flicking
    path = [(720, 810), (900, 830), (968, 700), (962, 540), (918, 452), (946, 372)]
    c.line(path, INK, 72, smooth_it=True)
    c.line(path, OUT, 56, smooth_it=True)
    for t in (0.18, 0.42, 0.66, 0.88):
        # sample the spline for stripe placement
        sp = smooth(path, closed=False)
        x, y = sp[int(t * (len(sp) - 1))]
        c.line([(x - 26, y - 18), (x + 26, y + 18)], OUT_D, 17)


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
    # crooked halo: innocence, slightly slipped
    halo = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo)
    hd.ellipse(box(372, 118, 652, 196), outline=(255, 205, 60, 255),
               width=int(sc(17)))
    halo = halo.rotate(9, center=(sc(512), sc(157)), resample=Image.BICUBIC)
    glow = halo.filter(ImageFilter.GaussianBlur(sc(10)))
    base = c.img.convert("RGBA")
    base.alpha_composite(glow)
    base.alpha_composite(halo)
    c.img = base.convert("RGB")
    c.d = ImageDraw.Draw(c.img, "RGBA")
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
        c.arc(186 - r, 558 - r, 186 + r, 558 + r, 140, 225, (255, 255, 255), 8)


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
    for r, a in ((150, 60), (112, 90)):
        c.ellipse(806 - r, 884 - r * 0.62, 806 + r, 884 + r * 0.62,
                  (255, 90, 80, a))
    c.rrect(538, 836, 916, 934, 16, RED, INK, 7)
    text(c, 556, 874, "ENTER", 34, (255, 255, 255))
    # a couple of keys popped off by the crime
    for (x, y, ch, ang) in ((128, 668, "Q", -18), (896, 640, "P", 22)):
        key = Image.new("RGBA", (sc(120), sc(120)), (0, 0, 0, 0))
        kd = ImageDraw.Draw(key)
        kd.rounded_rectangle(box(14, 14, 106, 106), radius=sc(16),
                             fill=(226, 232, 240, 255), outline=INK,
                             width=int(sc(6)))
        c2 = Canvas.__new__(Canvas)
        c2.img, c2.d = key, kd
        text(c2, 42, 36, ch, 52, INK)
        key = key.rotate(ang, resample=Image.BICUBIC, expand=False)
        base = c.img.convert("RGBA")
        base.alpha_composite(key, (int(sc(x - 60)), int(sc(y - 60))))
        c.img = base.convert("RGB")
        c.d = ImageDraw.Draw(c.img, "RGBA")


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
    return c.img.resize((W, H), Image.LANCZOS)


def sent_stamp(c):
    """The twist, stamped crooked over the monitor's top-right corner:
    the gibberish mail has already been sent."""
    stamp = Image.new("RGBA", (sc(300), sc(130)), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stamp)
    sd.rounded_rectangle(box(10, 10, 290, 120), radius=sc(18),
                         fill=(255, 255, 255, 242), outline=RED,
                         width=int(sc(9)))
    sd.ellipse(box(30, 38, 84, 92), fill=(70, 200, 120), outline=INK,
               width=int(sc(5)))
    sd.line(pts([(42, 66), (54, 80), (74, 50)]), fill=(255, 255, 255),
            width=int(sc(9)), joint="curve")
    holder = Canvas.__new__(Canvas)
    holder.img, holder.d = stamp, sd
    text(holder, 98, 44, "SENT!", 42, RED)
    stamp = stamp.rotate(-8, resample=Image.BICUBIC, expand=False)
    base = c.img.convert("RGBA")
    base.alpha_composite(stamp, (int(sc(692)), int(sc(6))))
    c.img = base.convert("RGB")
    c.d = ImageDraw.Draw(c.img, "RGBA")


def main():
    out_dir = Path("/output") if Path("/output").is_dir() else Path("output")
    out_dir.mkdir(parents=True, exist_ok=True)
    for child in out_dir.iterdir():               # clean contents only
        if child.is_file():
            child.unlink()
    img = draw()
    img.save(out_dir / "entry.png", format="PNG", optimize=True)


if __name__ == "__main__":
    main()
