#!/usr/bin/env python3
"""The Wisp Open golf scorecard for IDo (@qsc985).

Pure Python stdlib: own PNG encoder (zlib + struct) and a stroke font
drawn in code. No Pillow, no system fonts, no external assets.
Writes a 1024x1024 PNG to /output/entry.png (override with argv[1]
or the ENTRY_PNG environment variable, for local tests).
"""
import math
import os
import struct
import sys
import zlib

W = H = 1024

HOLES = [
    ("sum", 96),
    ("fizz", 151),
    ("letters", 138),
    ("say", 164),
    ("roman", 210),
    ("spiral", 188),
    ("life", 274),
    ("factors", 197),
    ("maze", 262),
    ("calc", 231),
]
GOLFER = "IDo"
HANDLE = "@qsc985"

# Palette: deep fairway green, cream card, gold accents.
GREEN_DARK = (16, 62, 40)
GREEN = (23, 84, 52)
GREEN_LIGHT = (32, 104, 64)
GREEN_PALE = (216, 232, 205)
CREAM = (250, 244, 224)
CREAM_ROW = (243, 236, 210)
INK = (24, 48, 36)
GOLD = (196, 152, 52)
GOLD_LIGHT = (226, 188, 96)
RED = (178, 52, 44)
WHITE = (255, 255, 255)


class Canvas:
    def __init__(self, w, h, color):
        self.w, self.h = w, h
        self.px = bytearray(bytes(color) * (w * h))

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(color)

    def blend(self, x, y, color, alpha):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            for k in range(3):
                self.px[i + k] = int(self.px[i + k] * (1 - alpha) + color[k] * alpha)

    def rect(self, x, y, w, h, color):
        x0, y0 = max(0, int(x)), max(0, int(y))
        x1, y1 = min(self.w, int(x + w)), min(self.h, int(y + h))
        row = bytes(color) * max(0, x1 - x0)
        for yy in range(y0, y1):
            i = (yy * self.w + x0) * 3
            self.px[i:i + len(row)] = row

    def rounded_rect(self, x, y, w, h, r, color):
        self.rect(x + r, y, w - 2 * r, h, color)
        self.rect(x, y + r, w, h - 2 * r, color)
        for cx, cy in ((x + r, y + r), (x + w - r - 1, y + r),
                       (x + r, y + h - r - 1), (x + w - r - 1, y + h - r - 1)):
            self.circle(cx, cy, r, color)

    def rounded_outline(self, x, y, w, h, r, color, t=3):
        for i in range(t):
            # outline via four edge rects + corner arcs (stamped circles)
            self.rect(x + r, y + i, w - 2 * r, 1, color)
            self.rect(x + r, y + h - 1 - i, w - 2 * r, 1, color)
            self.rect(x + i, y + r, 1, h - 2 * r, color)
            self.rect(x + w - 1 - i, y + r, 1, h - 2 * r, color)
            for cx, cy, a0 in ((x + r, y + r, 180), (x + w - r - 1, y + r, 270),
                               (x + w - r - 1, y + h - r - 1, 0),
                               (x + r, y + h - r - 1, 90)):
                rr = r - i
                for deg in range(a0, a0 + 91, 2):
                    a = math.radians(deg)
                    self.circle(cx + rr * math.cos(a), cy + rr * math.sin(a), 1.6, color)

    def circle(self, cx, cy, r, color):
        r = float(r)
        y0, y1 = int(cy - r - 1), int(cy + r + 2)
        for yy in range(y0, y1):
            dy = yy - cy
            if abs(dy) > r:
                continue
            dx = math.sqrt(r * r - dy * dy)
            self.rect(cx - dx, yy, 2 * dx + 1, 1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        for yy in range(int(cy - ry - 1), int(cy + ry + 2)):
            dy = (yy - cy) / ry
            if abs(dy) > 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            self.rect(cx - dx, yy, 2 * dx + 1, 1, color)

    def line(self, x0, y0, x1, y1, color, t=3):
        dist = max(abs(x1 - x0), abs(y1 - y0), 1)
        steps = int(dist * 2) + 1
        r = t / 2.0
        for i in range(steps + 1):
            f = i / steps
            self.circle(x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, r, color)

    def polygon(self, pts, color):
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= yy < y1) or (y1 <= yy < y0):
                    nodes.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.rect(nodes[i], yy, nodes[i + 1] - nodes[i] + 1, 1, color)


def _arc(cx, cy, rx, ry, a0, a1, n=14):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
            for i in range(n + 1)]


# Stroke font: each glyph is a list of polylines in a 0.70 x 1.00 box
# (y grows downward, baseline at y=1). Lowercase x-height top is y=0.38.
GLYPHS = {
    "A": [[(0, 1), (0.35, 0), (0.7, 1)], [(0.15, 0.66), (0.55, 0.66)]],
    "B": [[(0, 0), (0, 1)], [(0, 0), (0.4, 0), (0.56, 0.12), (0.56, 0.36), (0.4, 0.48), (0, 0.48)],
          [(0, 0.48), (0.44, 0.48), (0.6, 0.62), (0.6, 0.86), (0.44, 1), (0, 1)]],
    "C": [_arc(0.37, 0.5, 0.34, 0.5, -55, -305)],
    "D": [[(0, 0), (0, 1)], [(0, 0), (0.36, 0), (0.62, 0.24), (0.62, 0.76), (0.36, 1), (0, 1)]],
    "E": [[(0.62, 0), (0, 0), (0, 1), (0.62, 1)], [(0, 0.5), (0.5, 0.5)]],
    "F": [[(0.62, 0), (0, 0), (0, 1)], [(0, 0.48), (0.48, 0.48)]],
    "G": [_arc(0.37, 0.5, 0.34, 0.5, -50, -320) + [(0.7, 0.62), (0.46, 0.62)]],
    "H": [[(0, 0), (0, 1)], [(0.7, 0), (0.7, 1)], [(0, 0.5), (0.7, 0.5)]],
    "I": [[(0.35, 0), (0.35, 1)], [(0.12, 0), (0.58, 0)], [(0.12, 1), (0.58, 1)]],
    "J": [[(0.62, 0), (0.62, 0.78), (0.44, 1), (0.16, 1), (0.02, 0.82)]],
    "K": [[(0, 0), (0, 1)], [(0.64, 0), (0.05, 0.52)], [(0.18, 0.4), (0.66, 1)]],
    "L": [[(0, 0), (0, 1), (0.62, 1)]],
    "M": [[(0, 1), (0, 0), (0.35, 0.55), (0.7, 0), (0.7, 1)]],
    "N": [[(0, 1), (0, 0), (0.7, 1), (0.7, 0)]],
    "O": [_arc(0.35, 0.5, 0.34, 0.5, 0, 360, 24)],
    "P": [[(0, 1), (0, 0), (0.42, 0), (0.6, 0.14), (0.6, 0.38), (0.42, 0.52), (0, 0.52)]],
    "Q": [_arc(0.35, 0.5, 0.34, 0.5, 0, 360, 24), [(0.44, 0.78), (0.7, 1.02)]],
    "R": [[(0, 1), (0, 0), (0.42, 0), (0.6, 0.14), (0.6, 0.38), (0.42, 0.52), (0, 0.52)],
          [(0.36, 0.52), (0.66, 1)]],
    "S": [[(0.62, 0.14), (0.44, 0.02), (0.2, 0.02), (0.06, 0.16), (0.08, 0.34),
           (0.24, 0.46), (0.48, 0.54), (0.62, 0.66), (0.6, 0.86), (0.44, 0.98),
           (0.18, 0.98), (0.04, 0.86)]],
    "T": [[(0, 0), (0.7, 0)], [(0.35, 0), (0.35, 1)]],
    "U": [[(0, 0), (0, 0.72), (0.16, 0.96), (0.35, 1), (0.54, 0.96), (0.7, 0.72), (0.7, 0)]],
    "V": [[(0, 0), (0.35, 1), (0.7, 0)]],
    "W": [[(0, 0), (0.16, 1), (0.35, 0.3), (0.54, 1), (0.7, 0)]],
    "X": [[(0, 0), (0.7, 1)], [(0.7, 0), (0, 1)]],
    "Y": [[(0, 0), (0.35, 0.45), (0.7, 0)], [(0.35, 0.45), (0.35, 1)]],
    "Z": [[(0.04, 0), (0.66, 0), (0.04, 1), (0.66, 1)]],
    "a": [_arc(0.32, 0.69, 0.3, 0.31, 0, 360, 20), [(0.62, 0.38), (0.62, 1)]],
    "c": [_arc(0.36, 0.69, 0.32, 0.31, -55, -305)],
    "e": [[(0.05, 0.66), (0.63, 0.66)], _arc(0.34, 0.66, 0.30, 0.28, 180, 360, 16),
          _arc(0.34, 0.70, 0.30, 0.30, 25, 205, 16)],
    "f": [[(0.58, 0.06), (0.4, 0), (0.26, 0.1), (0.26, 1)], [(0.08, 0.4), (0.5, 0.4)]],
    "i": [[(0.3, 0.38), (0.3, 1)], [(0.3, 0.12), (0.3, 0.16)]],
    "l": [[(0.3, 0), (0.3, 1)]],
    "m": [[(0.02, 1), (0.02, 0.38)], [(0.02, 0.55), (0.2, 0.38), (0.34, 0.5), (0.34, 1)],
          [(0.34, 0.55), (0.5, 0.38), (0.66, 0.5), (0.66, 1)]],
    "n": [[(0.04, 1), (0.04, 0.38)], [(0.04, 0.58), (0.24, 0.38), (0.48, 0.42), (0.62, 0.6), (0.62, 1)]],
    "o": [_arc(0.35, 0.69, 0.32, 0.31, 0, 360, 22)],
    "p": [[(0.04, 1.28), (0.04, 0.38)], _arc(0.36, 0.69, 0.32, 0.31, 0, 360, 20)],
    "q": [_arc(0.34, 0.69, 0.32, 0.31, 0, 360, 20), [(0.66, 0.38), (0.66, 1.28)]],
    "r": [[(0.06, 1), (0.06, 0.38)], [(0.06, 0.58), (0.28, 0.4), (0.52, 0.38)]],
    "s": [[(0.58, 0.48), (0.42, 0.38), (0.2, 0.4), (0.1, 0.52), (0.16, 0.66),
           (0.42, 0.74), (0.58, 0.82), (0.54, 0.96), (0.34, 1.0), (0.12, 0.94)]],
    "t": [[(0.32, 0.08), (0.32, 0.88), (0.46, 1)], [(0.1, 0.4), (0.54, 0.4)]],
    "u": [[(0.04, 0.38), (0.04, 0.82), (0.2, 1), (0.44, 0.96), (0.62, 0.78), (0.62, 0.38)],
          [(0.62, 0.38), (0.62, 1)]],
    "y": [[(0.02, 0.38), (0.34, 0.82), (0.66, 0.38)], [(0.34, 0.82), (0.22, 1.24), (0.06, 1.3)]],
    "z": [[(0.06, 0.38), (0.6, 0.38), (0.06, 1), (0.62, 1)]],
    "0": [_arc(0.35, 0.5, 0.32, 0.5, 0, 360, 24)],
    "1": [[(0.14, 0.22), (0.4, 0), (0.4, 1)], [(0.14, 1), (0.62, 1)]],
    "2": [[(0.08, 0.18), (0.24, 0.02), (0.48, 0.02), (0.62, 0.18), (0.58, 0.38),
           (0.06, 1), (0.64, 1)]],
    "3": [[(0.08, 0.14), (0.3, 0.0), (0.5, 0.04), (0.6, 0.22), (0.48, 0.44), (0.28, 0.48)],
          [(0.28, 0.48), (0.5, 0.52), (0.62, 0.7), (0.52, 0.94), (0.28, 1), (0.06, 0.88)]],
    "4": [[(0.44, 1), (0.44, 0), (0.02, 0.68), (0.68, 0.68)]],
    "5": [[(0.6, 0), (0.12, 0), (0.1, 0.42), (0.34, 0.36), (0.56, 0.48),
           (0.62, 0.72), (0.48, 0.96), (0.2, 1), (0.04, 0.88)]],
    "6": [[(0.58, 0.12), (0.34, 0.02), (0.14, 0.2), (0.06, 0.55)],
          _arc(0.35, 0.72, 0.3, 0.28, 0, 360, 20)],
    "7": [[(0.04, 0), (0.66, 0), (0.3, 1)]],
    "8": [_arc(0.35, 0.26, 0.26, 0.26, 0, 360, 20),
          _arc(0.35, 0.72, 0.31, 0.28, 0, 360, 20)],
    "9": [_arc(0.35, 0.28, 0.3, 0.28, 0, 360, 20),
          [(0.64, 0.45), (0.56, 0.82), (0.36, 0.98), (0.12, 0.9)]],
    "@": [_arc(0.35, 0.52, 0.34, 0.48, 30, 390, 26),
          _arc(0.35, 0.56, 0.17, 0.26, 0, 360, 18), [(0.52, 0.3), (0.52, 0.72)]],
    "-": [[(0.08, 0.55), (0.58, 0.55)]],
    ".": [[(0.3, 0.97), (0.32, 0.97)]],
    "/": [[(0.56, 0), (0.12, 1)]],
    ":": [[(0.3, 0.3), (0.32, 0.3)], [(0.3, 0.82), (0.32, 0.82)]],
    "'": [[(0.32, 0), (0.28, 0.24)]],
    " ": [],
}


def text_width(s, size, tracking=0.0):
    if not s:
        return 0
    return len(s) * (0.78 * size + tracking) - 0.08 * size - tracking


def draw_text(cv, s, x, y, size, color, weight=None, tracking=0.0, align="left"):
    """y is the top of the cap height; size is cap height in px."""
    if weight is None:
        weight = max(2.0, size * 0.13)
    w = text_width(s, size, tracking)
    if align == "center":
        x -= w / 2
    elif align == "right":
        x -= w
    cx = x
    for ch in s:
        for stroke in GLYPHS.get(ch, GLYPHS.get(ch.upper(), [])):
            for (x0, y0), (x1, y1) in zip(stroke, stroke[1:]):
                cv.line(cx + x0 * size, y + y0 * size,
                        cx + x1 * size, y + y1 * size, color, weight)
            if len(stroke) == 1:
                cv.circle(cx + stroke[0][0] * size, y + stroke[0][1] * size,
                          weight / 2, color)
        cx += 0.78 * size + tracking
    return w


def draw_flag(cv, x, y, scale=1.0):
    """Flagstick, red pennant, cup and ball. (x, y) is the cup centre."""
    pole_h = 118 * scale
    cv.ellipse(x, y, 46 * scale, 13 * scale, GREEN_LIGHT)
    cv.ellipse(x, y, 17 * scale, 6 * scale, GREEN_DARK)
    cv.line(x, y - 2, x, y - pole_h, WHITE, 5 * scale)
    cv.polygon([(x, y - pole_h), (x + 62 * scale, y - pole_h + 17 * scale),
                (x, y - pole_h + 34 * scale)], RED)
    cv.circle(x - 52 * scale, y + 4 * scale, 11 * scale, WHITE)
    cv.circle(x - 56 * scale, y, 2.2 * scale, GREEN_PALE)
    cv.circle(x - 48 * scale, y + 7 * scale, 2.2 * scale, GREEN_PALE)


def render():
    cv = Canvas(W, H, GREEN_DARK)
    # Mown fairway stripes, diagonal.
    for i in range(-4, 14):
        x = i * 128
        col = GREEN if i % 2 == 0 else GREEN_LIGHT
        cv.polygon([(x, H), (x + 128, H), (x + 128 + 360, 0), (x + 360, 0)], col)
    # Cream scorecard with shadow and gold double border.
    card_x, card_y, card_w, card_h = 52, 40, 920, 944
    cv.rounded_rect(card_x + 10, card_y + 14, card_w, card_h, 38, (10, 42, 28))
    cv.rounded_rect(card_x, card_y, card_w, card_h, 38, CREAM)
    cv.rounded_outline(card_x + 14, card_y + 14, card_w - 28, card_h - 28, 28, GOLD, 3)
    cv.rounded_outline(card_x + 24, card_y + 24, card_w - 48, card_h - 48, 22, GOLD_LIGHT, 1)

    inner_l, inner_r = card_x + 58, card_x + card_w - 58

    # Header.
    draw_text(cv, "THE WISP OPEN", inner_l, 70, 60, INK, weight=8)
    draw_text(cv, "OFFICIAL SCORECARD - CODE GOLF", inner_l + 2, 142, 23,
              GOLD, weight=3.4, tracking=2)
    draw_flag(cv, 866, 164, 0.92)
    cv.rect(inner_l, 182, inner_r - inner_l, 3, GOLD)

    # Golfer line.
    draw_text(cv, "GOLFER", inner_l, 202, 24, GOLD, weight=3.6, tracking=3)
    draw_text(cv, GOLFER, inner_l + 168, 188, 52, GREEN_DARK, weight=7.5)
    draw_text(cv, HANDLE, inner_r, 200, 34, INK, weight=4.6, align="right")

    # Table header.
    hy = 256
    draw_text(cv, "HOLE", inner_l + 6, hy, 23, GOLD, weight=3.6, tracking=2)
    draw_text(cv, "PROBLEM", inner_l + 128, hy, 23, GOLD, weight=3.6, tracking=2)
    draw_text(cv, "BYTES", inner_r, hy, 23, GOLD, weight=3.6, tracking=2, align="right")
    cv.rect(inner_l, hy + 36, inner_r - inner_l, 2, GOLD_LIGHT)

    # Hole rows: number medallion, name, byte bar, big byte count.
    row_h, top = 51, hy + 44
    max_bytes = max(b for _, b in HOLES)
    for idx, (name, nbytes) in enumerate(HOLES):
        ry = top + idx * row_h
        if idx % 2 == 0:
            cv.rounded_rect(inner_l - 12, ry + 2, inner_r - inner_l + 24, row_h - 4, 12, CREAM_ROW)
        cy = ry + row_h / 2
        label = str(idx + 1)
        cv.ellipse(inner_l + 34, cy, 25 if len(label) > 1 else 21, 21, GREEN)
        draw_text(cv, label, inner_l + 34, cy - (13 if len(label) > 1 else 15),
                  26 if len(label) > 1 else 30, CREAM,
                  weight=4.0 if len(label) > 1 else 4.4, align="center")
        draw_text(cv, name, inner_l + 128, cy - 19, 38, INK, weight=5.2)
        # Byte bar: bytes treated as strokes, longer = more strokes.
        bar_x, bar_w = inner_l + 420, 210
        cv.rounded_rect(bar_x, cy - 7, bar_w, 14, 7, GREEN_PALE)
        fill = max(18, int(bar_w * nbytes / max_bytes))
        cv.rounded_rect(bar_x, cy - 7, fill, 14, 7, GOLD if nbytes >= 200 else GREEN_LIGHT)
        draw_text(cv, str(nbytes), inner_r, cy - 22, 44, GREEN_DARK,
                  weight=6.4, align="right")

    # Total band.
    total = sum(b for _, b in HOLES)
    ty = top + len(HOLES) * row_h + 18
    cv.rounded_rect(inner_l - 12, ty, inner_r - inner_l + 24, 96, 18, GREEN_DARK)
    cv.rounded_outline(inner_l - 12, ty, inner_r - inner_l + 24, 96, 18, GOLD, 3)
    draw_text(cv, "TOTAL", inner_l + 22, ty + 18, 30, GOLD_LIGHT, weight=4.4, tracking=3)
    draw_text(cv, "10 HOLES SOLVED", inner_l + 22, ty + 56, 21, CREAM, weight=3.2, tracking=2)
    draw_text(cv, str(total), inner_r - 150, ty + 14, 68, WHITE, weight=9.5, align="right")
    draw_text(cv, "BYTES", inner_r + 6, ty + 34, 30, GOLD_LIGHT, weight=4.4, align="right")

    draw_text(cv, "BYTES ARE STROKES - FEWER IS BETTER", W / 2, ty + 108, 20,
              GOLD, weight=3.4, tracking=2, align="center")
    return cv


def write_png(cv, path):
    raw = bytearray()
    stride = cv.w * 3
    for yy in range(cv.h):
        raw.append(0)
        raw += cv.px[yy * stride:(yy + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main(argv):
    out = argv[1] if len(argv) > 1 else os.environ.get("ENTRY_PNG", "/output/entry.png")
    size = write_png(render(), out)
    print(f"wrote {out} ({size} bytes, {W}x{H})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
