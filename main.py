"""THE WORLD TODAY - Friday 27 November 2026 in one image.

A deterministic, standard-library-only Python program. It draws a
newspaper front page (1024x1024) summing up the world's news of
Friday 27 November 2026 and writes it to /output/entry.png
(or $MAKEFUN_OUTPUT_DIR/entry.png).

Every story on the page was first reported on 27 November 2026.
Stories first reported earlier sit only in the explicit
"DATE CHECK - LEFT OUT AS OLDER NEWS" box, never in the main grid.
Each story carries a source tag: CONFIRMED (officials or several
outlets), REPORTED (named outlets, not independently confirmed),
FORECAST (a projection or future event).

Pure stdlib: zlib + struct for the PNG, a hand-built 5x7 bitmap
font, and small vector scenes drawn from code. No network, no
files read, no randomness without a fixed seed: two runs write
byte-identical PNGs.
"""

import os
import random
import struct
import zlib

W = 1024
H = 1024

PAPER = (246, 241, 227)
INK = (18, 18, 18)
RED = (176, 30, 36)
BLUE = (31, 78, 121)
DARKBLUE = (16, 42, 67)
GOLD = (184, 134, 11)
GREY = (110, 110, 104)
LIGHTGREY = (208, 203, 188)
GREEN = (46, 110, 62)
ORANGE = (214, 106, 24)
SKY = (135, 178, 214)
SEA = (52, 110, 150)
SAND = (222, 196, 138)
WHITE = (255, 255, 255)


# ---------------------------------------------------------------- PNG output

def _chunk(kind, data):
    out = struct.pack(">I", len(data)) + kind + data
    out += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return out


def write_png(path, pixels):
    """pixels: list of H rows, each a bytes of W*3 RGB values."""
    raw = bytearray()
    for row in pixels:
        raw.append(0)
        raw += row
    comp = zlib.compress(bytes(raw), 6)
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += _chunk(b"IHDR", ihdr)
    png += _chunk(b"IDAT", comp)
    png += _chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def _hash2(x, y, seed):
    v = (x * 374761393 + y * 668265263 + seed * 974634211) & 0xFFFFFFFF
    v ^= v >> 13
    v = (v * 1274126177) & 0xFFFFFFFF
    v ^= v >> 16
    return v


# ---------------------------------------------------------------- canvas

class Page:
    def __init__(self):
        self.pix = bytearray(PAPER[0:1] * 0)  # placeholder, replaced below
        self.buf = bytearray(W * H * 3)
        for i in range(W * H):
            self.buf[i * 3] = PAPER[0]
            self.buf[i * 3 + 1] = PAPER[1]
            self.buf[i * 3 + 2] = PAPER[2]

    def px(self, x, y, c):
        if 0 <= x < W and 0 <= y < H:
            i = (y * W + x) * 3
            self.buf[i] = c[0]
            self.buf[i + 1] = c[1]
            self.buf[i + 2] = c[2]

    def rect(self, x, y, w, h, c):
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(W, x + w)
        y1 = min(H, y + h)
        for yy in range(y0, y1):
            base = (yy * W + x0) * 3
            for xx in range(x0, x1):
                i = base + (xx - x0) * 3
                self.buf[i] = c[0]
                self.buf[i + 1] = c[1]
                self.buf[i + 2] = c[2]

    def noisy_rect(self, x, y, w, h, c, seed, amp=7):
        """Flat fill with deterministic per-pixel tone jitter, so large
        colour fields carry texture and the PNG stays dense."""
        for yy in range(max(0, y), min(H, y + h)):
            base = (yy * W + max(0, x)) * 3
            for xx in range(max(0, x), min(W, x + w)):
                d = (_hash2(xx, yy, seed) % (2 * amp + 1)) - amp
                i = base + (xx - max(0, x)) * 3
                self.buf[i] = max(0, min(255, c[0] + d))
                self.buf[i + 1] = max(0, min(255, c[1] + d))
                self.buf[i + 2] = max(0, min(255, c[2] + d))

    def frame(self, x, y, w, h, c, t=1):
        self.rect(x, y, w, t, c)
        self.rect(x, y + h - t, w, t, c)
        self.rect(x, y, t, h, c)
        self.rect(x + w - t, y, t, h, c)

    def hline(self, x, y, w, c, t=1):
        self.rect(x, y, w, t, c)

    def vline(self, x, y, h, c, t=1):
        self.rect(x, y, t, h, c)

    def line(self, x0, y0, x1, y1, c):
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.px(x0, y0, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def circle(self, cx, cy, r, c, fill=True):
        for yy in range(cy - r, cy + r + 1):
            for xx in range(cx - r, cx + r + 1):
                d = (xx - cx) * (xx - cx) + (yy - cy) * (yy - cy)
                if fill:
                    if d <= r * r:
                        self.px(xx, yy, c)
                else:
                    if r * r - 2 * r <= d <= r * r:
                        self.px(xx, yy, c)

    def ellipse(self, cx, cy, rx, ry, c, fill=True):
        for yy in range(cy - ry, cy + ry + 1):
            for xx in range(cx - rx, cx + rx + 1):
                v = ((xx - cx) * (xx - cx)) / float(rx * rx)
                v += ((yy - cy) * (yy - cy)) / float(ry * ry)
                if fill:
                    if v <= 1.0:
                        self.px(xx, yy, c)
                else:
                    if 0.75 <= v <= 1.0:
                        self.px(xx, yy, c)

    def poly(self, pts, c):
        """Scanline fill of a simple polygon given as [(x, y), ...]."""
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        for y in range(min(ys), max(ys) + 1):
            nodes = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xi = x0 + (y - y0) * (x1 - x0) / float(y1 - y0)
                    nodes.append(xi)
            nodes.sort()
            for k in range(0, len(nodes) - 1, 2):
                for x in range(int(nodes[k]), int(nodes[k + 1]) + 1):
                    self.px(x, y, c)

    def grain(self, seed, count, c, lo=0, hi=None):
        """Deterministic paper speckle so flat areas still carry tone."""
        rng = random.Random(seed)
        hi = hi if hi is not None else H
        for _ in range(count):
            self.px(rng.randrange(W), rng.randrange(lo, hi), c)

    def rows(self):
        out = []
        for y in range(H):
            out.append(bytes(self.buf[y * W * 3:(y + 1) * W * 3]))
        return out


# ---------------------------------------------------------------- 5x7 font

# Each glyph: 7 rows, 5 bits, bit 4 = leftmost pixel. Hand-built.
FONT = {
    "A": (0x0E, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
    "B": (0x1E, 0x11, 0x11, 0x1E, 0x11, 0x11, 0x1E),
    "C": (0x0E, 0x11, 0x10, 0x10, 0x10, 0x11, 0x0E),
    "D": (0x1E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x1E),
    "E": (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x1F),
    "F": (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x10),
    "G": (0x0E, 0x11, 0x10, 0x17, 0x11, 0x11, 0x0F),
    "H": (0x11, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
    "I": (0x0E, 0x04, 0x04, 0x04, 0x04, 0x04, 0x0E),
    "J": (0x07, 0x02, 0x02, 0x02, 0x02, 0x12, 0x0C),
    "K": (0x11, 0x12, 0x14, 0x18, 0x14, 0x12, 0x11),
    "L": (0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x1F),
    "M": (0x11, 0x1B, 0x15, 0x15, 0x11, 0x11, 0x11),
    "N": (0x11, 0x19, 0x15, 0x13, 0x11, 0x11, 0x11),
    "O": (0x0E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
    "P": (0x1E, 0x11, 0x11, 0x1E, 0x10, 0x10, 0x10),
    "Q": (0x0E, 0x11, 0x11, 0x11, 0x15, 0x12, 0x0D),
    "R": (0x1E, 0x11, 0x11, 0x1E, 0x14, 0x12, 0x11),
    "S": (0x0F, 0x10, 0x10, 0x0E, 0x01, 0x01, 0x1E),
    "T": (0x1F, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04),
    "U": (0x11, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
    "V": (0x11, 0x11, 0x11, 0x11, 0x11, 0x0A, 0x04),
    "W": (0x11, 0x11, 0x11, 0x15, 0x15, 0x15, 0x0A),
    "X": (0x11, 0x11, 0x0A, 0x04, 0x0A, 0x11, 0x11),
    "Y": (0x11, 0x11, 0x0A, 0x04, 0x04, 0x04, 0x04),
    "Z": (0x1F, 0x01, 0x02, 0x04, 0x08, 0x10, 0x1F),
    "0": (0x0E, 0x11, 0x13, 0x15, 0x19, 0x11, 0x0E),
    "1": (0x04, 0x0C, 0x04, 0x04, 0x04, 0x04, 0x0E),
    "2": (0x0E, 0x11, 0x01, 0x06, 0x08, 0x10, 0x1F),
    "3": (0x1F, 0x02, 0x04, 0x02, 0x01, 0x11, 0x0E),
    "4": (0x02, 0x06, 0x0A, 0x12, 0x1F, 0x02, 0x02),
    "5": (0x1F, 0x10, 0x1E, 0x01, 0x01, 0x11, 0x0E),
    "6": (0x06, 0x08, 0x10, 0x1E, 0x11, 0x11, 0x0E),
    "7": (0x1F, 0x01, 0x02, 0x04, 0x08, 0x08, 0x08),
    "8": (0x0E, 0x11, 0x11, 0x0E, 0x11, 0x11, 0x0E),
    "9": (0x0E, 0x11, 0x11, 0x0F, 0x01, 0x02, 0x0C),
    " ": (0, 0, 0, 0, 0, 0, 0),
    ".": (0, 0, 0, 0, 0, 0x0C, 0x0C),
    ",": (0, 0, 0, 0, 0x0C, 0x04, 0x08),
    ":": (0, 0x0C, 0x0C, 0, 0x0C, 0x0C, 0),
    ";": (0, 0x0C, 0x0C, 0, 0x0C, 0x04, 0x08),
    "!": (0x04, 0x04, 0x04, 0x04, 0x04, 0, 0x04),
    "?": (0x0E, 0x11, 0x01, 0x06, 0x04, 0, 0x04),
    "'": (0x04, 0x04, 0x08, 0, 0, 0, 0),
    '"': (0x0A, 0x0A, 0, 0, 0, 0, 0),
    "-": (0, 0, 0, 0x0E, 0, 0, 0),
    "(": (0x02, 0x04, 0x08, 0x08, 0x08, 0x04, 0x02),
    ")": (0x08, 0x04, 0x02, 0x02, 0x02, 0x04, 0x08),
    "%": (0x19, 0x1A, 0x02, 0x04, 0x08, 0x0B, 0x13),
    "$": (0x04, 0x0F, 0x14, 0x0E, 0x05, 0x1E, 0x04),
    "&": (0x0C, 0x12, 0x14, 0x08, 0x15, 0x12, 0x0D),
    "+": (0, 0x04, 0x04, 0x0E, 0x04, 0x04, 0),
    "=": (0, 0, 0x0E, 0, 0x0E, 0, 0),
    "*": (0, 0x04, 0x15, 0x0E, 0x15, 0x04, 0),
    "/": (0x01, 0x02, 0x02, 0x04, 0x08, 0x08, 0x10),
    "<": (0x02, 0x04, 0x08, 0x10, 0x08, 0x04, 0x02),
    ">": (0x08, 0x04, 0x02, 0x01, 0x02, 0x04, 0x08),
    "#": (0x0A, 0x0A, 0x1F, 0x0A, 0x1F, 0x0A, 0x0A),
    "@": (0x0E, 0x11, 0x17, 0x15, 0x16, 0x10, 0x0E),
    "_": (0, 0, 0, 0, 0, 0, 0x1F),
}

_NORMALISE = {
    "\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"',
    "\u2013": "-", "\u2014": "-", "\u00d7": "X", "\u20ac": "EUR ",
    "\u00a3": "GBP ", "\u00b7": ".", "\u2026": "...",
}


def _clean(s):
    out = []
    for ch in s:
        if ch in _NORMALISE:
            out.append(_NORMALISE[ch])
        elif ch.islower():
            out.append(ch.upper())
        else:
            out.append(ch)
    return "".join(out)


def text_w(s, scale=1):
    return len(_clean(s)) * 6 * scale


def draw_text(p, x, y, s, c=INK, scale=1):
    s = _clean(s)
    cx = x
    for ch in s:
        g = FONT.get(ch)
        if g is None:
            cx += 6 * scale
            continue
        for r in range(7):
            bits = g[r]
            if not bits:
                continue
            for col in range(5):
                if bits & (1 << (4 - col)):
                    p.rect(cx + col * scale, y + r * scale, scale, scale, c)
        cx += 6 * scale
    return cx


def text_centred(p, cx, y, s, c=INK, scale=1):
    draw_text(p, cx - text_w(s, scale) // 2, y, s, c, scale)


def wrap(s, width_chars):
    words = s.split(" ")
    lines = []
    cur = ""
    for w in words:
        trial = (cur + " " + w).strip()
        if len(trial) <= width_chars:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def draw_lines(p, x, y, lines, c=INK, scale=1, lh=None):
    lh = lh if lh is not None else 7 * scale + 2
    for ln in lines:
        draw_text(p, x, y, ln, c, scale)
        y += lh
    return y


# ---------------------------------------------------------------- scene helpers

def sky_band(p, x, y, w, h, top, bottom):
    """Vertical gradient sky with deterministic grain, so flat sky
    still carries tone."""
    for i in range(h):
        t = i / float(max(1, h - 1))
        c = tuple(int(top[k] + (bottom[k] - top[k]) * t) for k in range(3))
        p.noisy_rect(x, y + i, w, 1, c, 1000 + i, 5)


def sun_moon(p, cx, cy, r, c):
    p.circle(cx, cy, r, c)


def skyline(p, x, base, w, h, c, seed):
    """Jagged city skyline with a few lit windows."""
    rng = random.Random(seed)
    cx = x
    while cx < x + w:
        bw = rng.randrange(10, 26)
        bh = rng.randrange(int(h * 0.35), h)
        p.rect(cx, base - bh, bw, bh, c)
        for _ in range(rng.randrange(0, 4)):
            wx = cx + rng.randrange(2, max(3, bw - 3))
            wy = base - bh + rng.randrange(3, max(4, bh - 4))
            p.px(wx, wy, GOLD)
            p.px(wx + 1, wy, GOLD)
        cx += bw + rng.randrange(1, 4)


def sea(p, x, y, w, h, c):
    p.noisy_rect(x, y, w, h, c, 28)
    for i in range(0, w, 14):
        p.line(x + i, y + 6 + (i % 3) * 4, x + i + 8, y + 6 + (i % 3) * 4,
               (255, 255, 255))


def crowd(p, x, y, w, h, seed, n=26):
    rng = random.Random(seed)
    for _ in range(n):
        cx = x + rng.randrange(4, w - 4)
        cy = y + rng.randrange(8, h - 4)
        c = rng.choice([(30, 30, 30), (120, 40, 40), (40, 60, 120),
                        (60, 90, 50), (90, 60, 120)])
        p.circle(cx, cy - 4, 3, (222, 184, 150))
        p.rect(cx - 3, cy - 1, 7, 8, c)


def burst(p, cx, cy, r, c, n=10, seed=7):
    rng = random.Random(seed)
    for k in range(n):
        ang = 2 * 3.14159 * k / n
        x1 = cx + int(r * 0.35 * _cos(ang))
        y1 = cy + int(r * 0.35 * _sin(ang))
        x2 = cx + int(r * _cos(ang))
        y2 = cy + int(r * _sin(ang))
        p.line(x1, y1, x2, y2, c)


def _cos(a):
    return __import__("math").cos(a)


def _sin(a):
    return __import__("math").sin(a)


def pin(p, x, y, num, c=RED):
    p.circle(x, y, 6, c)
    p.circle(x, y, 6, WHITE, fill=False)
    p.circle(x, y, 2, WHITE)
    if num:
        draw_text(p, x + 8, y - 3, str(num), INK, 1)


# ---------------------------------------------------------------- layout

def masthead(p, title, dateline, left_note, right_note):
    p.rect(0, 0, W, 4, INK)
    draw_text(p, 8, 12, left_note, INK, 1)
    tw = text_w(right_note, 1)
    draw_text(p, W - 8 - tw, 12, right_note, INK, 1)
    text_centred(p, W // 2, 22, title, INK, 5)
    p.hline(8, 62, W - 16, INK, 2)
    text_centred(p, W // 2, 68, dateline, RED, 1)


def section_head(p, x, y, w, label):
    p.rect(x, y, w, 14, INK)
    draw_text(p, x + 4, y + 3, label, WHITE, 1)
    return y + 18


def card(p, x, y, w, h, kicker, head, deck, tag, num, art_fn):
    p.frame(x, y, w, h, INK, 1)
    art_h = 48
    art_fn(p, x + 1, y + 1, w - 2, art_h)
    p.hline(x, y + art_h + 1, w, INK, 1)
    ty = y + art_h + 5
    draw_text(p, x + 5, ty, kicker, RED, 1)
    tw = text_w(tag, 1)
    draw_text(p, x + w - 5 - tw, ty, tag, BLUE, 1)
    hy = ty + 10
    hl = wrap(head, (w - 10) // 12)
    hy = draw_lines(p, x + 5, hy, hl[:2], INK, 2, 15)
    dl = wrap(deck, (w - 10) // 6)
    draw_lines(p, x + 5, hy + 1, dl[:2], INK, 1, 9)


def lead_story(p, x, y, w, h, kicker, head, deck, tag, art_fn):
    p.frame(x, y, w, h, INK, 2)
    ax = x + w - 408
    art_fn(p, ax, y + 1, 407, h - 2)
    p.vline(ax - 1, y, h, INK, 2)
    tx = x + 8
    tw = w - 424
    draw_text(p, tx, y + 8, kicker, RED, 2)
    tw2 = text_w(tag, 1)
    draw_text(p, x + w - 424 - tw2, y + 8, tag, BLUE, 1)
    hl = wrap(head, tw // 18)
    hy = draw_lines(p, tx, y + 30, hl[:3], INK, 3, 23)
    dl = wrap(deck, tw // 6)
    draw_lines(p, tx, hy + 4, dl, INK, 1, 10)


def briefs_block(p, x, y, w, h, items):
    """items: list of (label, text). Two columns, one line each."""
    y = section_head(p, x, y, w, "MORE TODAY - IN BRIEF")
    col_w = (w - 12) // 2
    rows = (len(items) + 1) // 2
    for i, (label, txt) in enumerate(items):
        col = i // rows
        row = i % rows
        bx = x + col * (col_w + 12)
        by = y + row * 13
        draw_text(p, bx, by, ">", RED, 1)
        draw_text(p, bx + 8, by, label + ":", INK, 1)
        lw = text_w(label + ": ", 1) + 8
        draw_text(p, bx + lw, by, txt, INK, 1)
    return y + rows * 13 + 4


def world_map(p, x, y, w, h, pins):
    """Schematic world map: rough continent blobs + numbered pins."""
    p.frame(x, y, w, h, INK, 1)
    p.rect(x + 1, y + 1, w - 2, h - 2, (198, 220, 235))
    # North America
    p.poly([(x + 18, y + 22), (x + 90, y + 12), (x + 118, y + 26),
            (x + 96, y + 44), (x + 52, y + 48), (x + 22, y + 38)], SAND)
    # South America
    p.poly([(x + 82, y + 58), (x + 108, y + 56), (x + 112, y + 82),
            (x + 98, y + 100), (x + 86, y + 76)], SAND)
    # Europe
    p.poly([(x + 190, y + 18), (x + 214, y + 12), (x + 222, y + 28),
            (x + 204, y + 36), (x + 190, y + 30)], SAND)
    # Africa
    p.poly([(x + 192, y + 44), (x + 226, y + 42), (x + 234, y + 66),
            (x + 216, y + 88), (x + 200, y + 68)], SAND)
    # Asia
    p.poly([(x + 228, y + 14), (x + 330, y + 10), (x + 352, y + 30),
            (x + 330, y + 52), (x + 268, y + 50), (x + 236, y + 34)], SAND)
    # Oceania
    p.poly([(x + 336, y + 78), (x + 362, y + 76), (x + 360, y + 92),
            (x + 340, y + 92)], SAND)
    for (px, py, num) in pins:
        pin(p, x + px, y + py, num)


def timeline_block(p, x, y, w, h, items):
    y = section_head(p, x, y, w, "FRIDAY, HOUR BY HOUR - UTC")
    for i, (t, txt) in enumerate(items):
        yy = y + i * 10
        draw_text(p, x, yy, t, RED, 1)
        draw_text(p, x + 34, yy, txt, INK, 1)
    return y + len(items) * 10 + 4


def numbers_block(p, x, y, w, h, items):
    """items: list of (big, label). Two columns x three rows."""
    y = section_head(p, x, y, w, "THE DAY IN NUMBERS")
    col_w = (w - 8) // 2
    for i, (big, label) in enumerate(items):
        col = i % 2
        row = i // 2
        bx = x + col * (col_w + 8)
        by = y + row * 30
        draw_text(p, bx, by, big, RED, 2)
        lab = wrap(label, col_w // 6)
        draw_lines(p, bx, by + 15, lab[:2], INK, 1, 9)
    return y + 3 * 30 + 4


def leftout_box(p, x, y, w, lines, title):
    p.frame(x, y, w, 48, RED, 2)
    draw_text(p, x + 6, y + 4, title, RED, 1)
    ly = y + 15
    for ln in lines:
        draw_text(p, x + 6, ly, ln, INK, 1)
        ly += 9
    return y + 48


def footer(p, y, legend, sources):
    draw_text(p, 8, y, legend, INK, 1)
    sy = y + 10
    for ln in sources:
        draw_text(p, 8, sy, ln, GREY, 1)
        sy += 9
    return sy


# ---------------------------------------------------------------- scenes

def art_lead(p, x, y, w, h):
    """Black Friday market rally: rising bars, arrow, skyline."""
    sky_band(p, x, y, w, h, (16, 42, 67), (31, 78, 121))
    # rising candlesticks
    vals = [22, 34, 30, 48, 44, 62, 58, 78, 74, 92]
    bw = w // len(vals)
    for i, v in enumerate(vals):
        bx = x + i * bw + 6
        bh = int(v / 100.0 * (h - 40))
        p.rect(bx, y + h - 18 - bh, bw - 10, bh, (46, 160, 90))
        p.rect(bx, y + h - 18 - bh, bw - 10, 4, (120, 220, 160))
    # big green arrow
    p.line(x + 20, y + h - 30, x + w - 60, y + 26, (120, 220, 160))
    p.line(x + w - 60, y + 26, x + w - 110, y + 26, (120, 220, 160))
    p.line(x + w - 60, y + 26, x + w - 62, y + 66, (120, 220, 160))
    p.line(x + 22, y + h - 32, x + w - 58, y + 24, (120, 220, 160))
    p.line(x + 24, y + h - 30, x + w - 56, y + 28, (120, 220, 160))
    draw_text(p, x + 14, y + 10, "+2.3%", (255, 255, 255), 3)
    draw_text(p, x + 14, y + 38, "NASDAQ", (220, 230, 240), 1)
    skyline(p, x, y + h - 2, w, 16, (10, 26, 44), 11)


def art_chips(p, x, y, w, h):
    """AI chips rally: a microchip with pins, green bars behind."""
    p.noisy_rect(x, y, w, h, (24, 52, 36), 21)
    for i in range(5):
        bh = 8 + i * 6
        p.rect(x + 8 + i * 14, y + h - 6 - bh, 9, bh, (46, 160, 90))
    cx, cy = x + w - 62, y + h // 2
    p.rect(cx - 22, cy - 16, 44, 32, (18, 18, 18))
    p.frame(cx - 22, cy - 16, 44, 32, (120, 220, 160), 2)
    for k in range(5):
        p.rect(cx - 28, cy - 12 + k * 6, 6, 2, (120, 220, 160))
        p.rect(cx + 22, cy - 12 + k * 6, 6, 2, (120, 220, 160))
    draw_text(p, cx - 8, cy - 5, "AI", (120, 220, 160), 2)
    draw_text(p, x + 8, y + 6, "+7%", (120, 220, 160), 2)


def art_china(p, x, y, w, h):
    """China market surge: red-gold bars and a pagoda roof."""
    p.noisy_rect(x, y, w, h, (122, 28, 28), 22)
    for i, bh in enumerate([14, 22, 18, 30, 26, 40]):
        p.rect(x + 10 + i * 16, y + h - 4 - bh, 11, bh, (232, 190, 90))
    # pagoda
    px = x + w - 78
    p.rect(px, y + 8, 56, 4, (232, 190, 90))
    p.rect(px + 6, y + 14, 44, 4, (232, 190, 90))
    p.rect(px + 12, y + 20, 32, 4, (232, 190, 90))
    p.rect(px + 18, y + 26, 20, 16, (246, 220, 160))
    draw_text(p, x + 8, y + 4, "+7.2%", (255, 255, 255), 2)


def art_kyiv(p, x, y, w, h):
    """Night strikes: dark sky, drone dots, orange bursts, plant."""
    p.noisy_rect(x, y, w, h, (12, 16, 34), 23)
    rng = random.Random(27)
    for _ in range(14):
        p.px(x + rng.randrange(w), y + rng.randrange(14), (240, 240, 220))
    for dx in (36, 120, 190):
        burst(p, x + dx, y + 16, 12, (255, 140, 40), 8, dx)
        p.circle(x + dx, y + 16, 4, (255, 210, 90))
    # factory silhouette
    p.rect(x + 8, y + h - 18, 60, 18, (30, 30, 40))
    p.rect(x + 20, y + h - 30, 6, 12, (30, 30, 40))
    p.rect(x + 40, y + h - 26, 6, 8, (30, 30, 40))
    p.line(x + 23, y + h - 30, x + 30, y + h - 38, (200, 90, 40))
    p.line(x + 43, y + h - 26, x + 50, y + h - 34, (200, 90, 40))
    draw_text(p, x + w - 62, y + h - 14, "155", (255, 210, 90), 2)


def art_gaza(p, x, y, w, h):
    """Gaza strikes: grey sky, smoke columns over rooftops."""
    sky_band(p, x, y, w, h, (140, 140, 132), (196, 188, 172))
    for sx in (40, 110, 180):
        for k in range(4):
            p.circle(x + sx + (k % 2) * 6 - 3, y + 8 + k * 8,
                     7 - k, (90, 88, 84))
    p.rect(x, y + h - 16, w, 16, (70, 66, 60))
    for bx in range(0, w, 26):
        p.rect(x + bx + 3, y + h - 26, 20, 10, (96, 92, 84))
    draw_text(p, x + 8, y + h - 13, "GAZA CITY", (240, 240, 230), 1)


def art_trump(p, x, y, w, h):
    """Podium, US flag stripes, speech lines."""
    p.noisy_rect(x, y, w, h, (28, 44, 78), 24)
    # flag stripes top-right
    for i in range(5):
        p.rect(x + w - 84, y + 4 + i * 5, 76, 2, WHITE if i % 2 == 0
               else RED)
    p.rect(x + w - 84, y + 4, 30, 12, BLUE)
    # podium + speaker
    p.rect(x + 18, y + h - 22, 70, 22, (90, 60, 30))
    p.circle(x + 52, y + h - 30, 8, (222, 184, 150))
    p.rect(x + 42, y + h - 24, 20, 8, (20, 20, 30))
    # speech lines
    for i in range(3):
        p.rect(x + 108, y + 30 + i * 7, 96 - i * 18, 3, (220, 220, 210))
    draw_text(p, x + 108, y + 12, "461 WORDS", (255, 220, 90), 1)


def art_hormuz(p, x, y, w, h):
    """Strait of Hormuz: tanker, mine, warning triangle."""
    sky_band(p, x, y, w, h, (150, 190, 210), (210, 225, 235))
    sea(p, x, y + 26, w, h - 26, SEA)
    # tanker
    p.rect(x + 12, y + 26, 110, 12, (40, 40, 48))
    p.rect(x + 100, y + 12, 22, 14, (200, 60, 40))
    p.rect(x + 18, y + 18, 10, 8, (240, 240, 240))
    # spiky mine
    mx, my = x + w - 46, y + 14
    burst(p, mx, my, 12, (30, 30, 30), 8, 5)
    p.circle(mx, my, 6, (30, 30, 30))
    # warning triangle
    p.poly([(x + w - 34, y + h - 8), (x + w - 14, y + h - 8),
            (x + w - 24, y + h - 26)], (255, 210, 60))
    draw_text(p, x + w - 27, y + h - 15, "!", INK, 1)


def art_storm(p, x, y, w, h):
    """Thanksgiving storm: dark clouds, rain, lightning, balloon."""
    sky_band(p, x, y, w, h, (52, 58, 66), (110, 118, 128))
    for cx in (30, 90, 160):
        p.ellipse(x + cx, y + 12, 26, 9, (40, 44, 52))
        p.ellipse(x + cx + 14, y + 8, 20, 8, (60, 64, 72))
    # lightning
    p.poly([(x + 120, y + 4), (x + 112, y + 24), (x + 118, y + 24),
            (x + 108, y + 44), (x + 118, y + 24), (x + 124, y + 24)],
           (255, 230, 90))
    # rain
    for i in range(8):
        rx = x + 8 + i * 28
        p.line(rx, y + 26, rx - 4, y + 36, (200, 215, 230))
    # parade balloon, round and cheerful
    p.circle(x + w - 34, y + 22, 14, (214, 106, 24))
    p.circle(x + w - 38, y + 18, 4, WHITE)
    p.circle(x + w - 30, y + 18, 4, WHITE)
    p.line(x + w - 34, y + 36, x + w - 34, y + h - 4, (90, 60, 30))


def art_nz(p, x, y, w, h):
    """NZ deadlock: ballot box and a tied 65-65 scale."""
    p.noisy_rect(x, y, w, h, (22, 68, 92), 25)
    # ballot box
    p.rect(x + 12, y + 18, 56, 26, (240, 240, 235))
    p.rect(x + 30, y + 10, 20, 8, (240, 240, 235))
    p.rect(x + 34, y + 6, 12, 4, (220, 60, 50))
    draw_text(p, x + 16, y + 28, "VOTE", INK, 1)
    # scale pans
    p.line(x + 150, y + 8, x + 150, y + 30, (220, 220, 210))
    p.line(x + 116, y + 14, x + 184, y + 14, (220, 220, 210))
    p.line(x + 116, y + 14, x + 112, y + 26, (220, 220, 210))
    p.line(x + 116, y + 14, x + 120, y + 26, (220, 220, 210))
    p.line(x + 184, y + 14, x + 180, y + 26, (220, 220, 210))
    p.line(x + 184, y + 14, x + 188, y + 26, (220, 220, 210))
    p.ellipse(x + 116, y + 28, 12, 3, (220, 220, 210))
    p.ellipse(x + 184, y + 28, 12, 3, (220, 220, 210))
    draw_text(p, x + 104, y + 36, "65 - 65", (255, 220, 90), 2)


def art_bangladesh(p, x, y, w, h):
    """Garment factories: chimneys, shirts on a line, order tag."""
    sky_band(p, x, y, w, h, (235, 220, 180), (250, 240, 210))
    p.rect(x + 10, y + h - 24, 70, 24, (150, 70, 60))
    p.rect(x + 16, y + h - 38, 8, 14, (120, 55, 45))
    p.rect(x + 34, y + h - 34, 8, 10, (120, 55, 45))
    p.line(x + 20, y + h - 38, x + 26, y + h - 46, (120, 120, 115))
    # shirts on a line
    p.line(x + 100, y + 8, x + w - 10, y + 8, (90, 80, 70))
    for sx in (110, 150, 190):
        p.rect(x + sx, y + 8, 26, 18, (40, 90, 140) if sx != 150
               else (200, 60, 50))
        p.rect(x + sx + 8, y + 8, 10, 5, PAPER)
    draw_text(p, x + w - 62, y + h - 14, "$254M", RED, 2)


def art_kenya(p, x, y, w, h):
    """Shakahola forest + gavel: trees and a judge's gavel."""
    sky_band(p, x, y, w, h, (190, 210, 170), (240, 235, 200))
    for tx in (16, 52, 88, 200):
        p.rect(x + tx, y + 18, 5, 22, (90, 60, 30))
        p.poly([(x + tx - 10, y + 20), (x + tx + 15, y + 20),
                (x + tx + 2, y - 2)], (46, 110, 62))
    # gavel
    p.line(x + 130, y + 34, x + 178, y + 10, (90, 60, 30))
    p.rect(x + 168, y + 4, 26, 10, (60, 40, 20))
    p.rect(x + 120, y + 38, 40, 5, (60, 40, 20))
    draw_text(p, x + 116, y + h - 13, "GUILTY", RED, 1)


def art_canada(p, x, y, w, h):
    """Courthouse: columns, pediment, scales of justice."""
    p.noisy_rect(x, y, w, h, (200, 205, 212), 26)
    p.poly([(x + 60, y + 2), (x + 180, y + 2), (x + 120, y + 16)],
           (90, 90, 96))
    p.rect(x + 60, y + 16, 120, 4, (90, 90, 96))
    for cx in (70, 105, 140, 168):
        p.rect(x + cx, y + 20, 8, 24, (240, 240, 236))
    p.rect(x + 56, y + 44, 128, 4, (90, 90, 96))
    # small scales
    p.line(x + 216, y + 10, x + 216, y + 26, (60, 60, 66))
    p.line(x + 200, y + 14, x + 232, y + 14, (60, 60, 66))
    p.ellipse(x + 202, y + 28, 8, 2, (60, 60, 66))
    p.ellipse(x + 230, y + 28, 8, 2, (60, 60, 66))
    draw_text(p, x + 8, y + 6, "4-3", RED, 2)


def art_eu(p, x, y, w, h):
    """EU loan: circle of stars on blue, coin stack."""
    p.noisy_rect(x, y, w, h, BLUE, 27)
    cx, cy = x + 70, y + h // 2
    for k in range(12):
        ang = 2 * 3.14159 * k / 12
        sx = cx + int(26 * _cos(ang))
        sy = cy + int(16 * _sin(ang))
        p.px(sx, sy, GOLD)
        p.px(sx + 1, sy, GOLD)
        p.px(sx, sy + 1, GOLD)
    # coins
    for i in range(4):
        p.ellipse(x + w - 66, y + h - 12 - i * 7, 26, 5, GOLD)
        p.ellipse(x + w - 66, y + h - 12 - i * 7, 26, 5, (150, 110, 20),
                  fill=False)
    draw_text(p, x + w - 92, y + 4, "45BN", (255, 255, 255), 2)


# ---------------------------------------------------------------- content
# All stories below were first reported on Friday 27 November 2026.
# Anything first reported earlier sits only in LEFTOUT_LINES.

LEAD_KICKER = "BLACK FRIDAY RALLY - MARKETS"
LEAD_HEAD = ("WALL STREET SOARS AS NASDAQ JUMPS 2.3% AND THE DOW "
             "POSTS ITS BEST WEEK SINCE 2022")
LEAD_DECK = ("AI shares lead the charge as Micron and Marvell jump more "
             "than 7%, China stocks surge from a 17-month low and gold "
             "rebounds to $3,635 an ounce. A short session ends a wild "
             "week: Nasdaq +6.7%, Dow +5.5%, S&P 500 +5.6%.")
LEAD_TAG = "CONFIRMED"

# (kicker, headline, deck, tag, art function)
CARDS = [
    ("WALL ST - AI RALLY", "CHIPS LEAD THE CHARGE",
     "Micron, Marvell +7%; Intel, AMD +5%. Gold +2.8% to $3,635. "
     "Bitcoin $59,700.", "CONFIRMED", art_chips),
    ("CHINA - MARKETS", "CHINA SHARES SOAR MOST IN 2 YEARS",
     "Shanghai +3.7%, Shenzhen +7.2% as the state team steps in. "
     "Chips +19%.", "CONFIRMED", art_china),
    ("UKRAINE - WAR", "KYIV HITS RUSSIAN ROCKET-FUEL PLANT",
     "Russia fires 155 drones; 110 downed. Efremov plant and "
     "Novoshakhtinsk hit.", "CONFIRMED", art_kyiv),
    ("GAZA - CEASEFIRE", "ISRAEL STRIKES GAZA AGAIN, 5 KILLED",
     "Strikes in Gaza City, Muwasi, Jabaliya. 1,705 dead since the "
     "11 Oct truce.", "CONFIRMED", art_gaza),
    ("USA - TRUMP", "TRUMP RAGES AT FOES IN 461-WORD POST",
     "Zelensky: weird Trump calls Putin a friend. GDP row: 3.4% "
     "revised to 4.3%.", "CONFIRMED", art_trump),
    ("GULF - HORMUZ", "IRAN CLAIMS TANKER HIT A MINE",
     "No ship named, no proof shown. US says it disabled MV Pacific "
     "Archer off Oman.", "REPORTED", art_hormuz),
    ("USA - STORM", "STORM LEAVES 900,000 IN THE DARK",
     "Macy's 100th parade, first ever delayed, moves to Saturday "
     "08:30 ET.", "CONFIRMED", art_storm),
    ("NEW ZEALAND - VOTE", "ELECTION ENDS IN 65-65 DEADLOCK",
     "Right bloc one seat short. Opportunity Party, 7 seats, now "
     "decides.", "CONFIRMED", art_nz),
    ("BANGLADESH - GARMENTS", "BRANDS SHIFT $254M OF ORDERS AWAY",
     "Zara, H&M, M&S move work to India as wage protests shut 400 "
     "factories.", "CONFIRMED", art_bangladesh),
    ("KENYA - CULT TRIAL", "CULT LEADER GUILTY OVER 123 DEATHS",
     "Mackenzie told followers to fast to death. Toll in Shakahola "
     "may reach 500.", "CONFIRMED", art_kenya),
    ("CANADA - COURT", "TOP COURT UPHOLDS QUEBEC LAW",
     "Bill 21 stands in a 520-page ruling. 4-3 on equality; one "
     "clause struck.", "CONFIRMED", art_canada),
    ("EU - UKRAINE", "24 OF 27 BACK NEW 45BN EU LOAN",
     "Extra 45bn euros for Ukraine in 2027. Final call in December. "
     "Budget fails.", "CONFIRMED", art_eu),
]

# (label, one-line brief) - first reported 27 November 2026
BRIEFS = [
    ("NIGER", "13 SOLDIERS KILLED IN MILITANT ATTACK ON SANAM POST"),
    ("NIGERIA", "17 VILLAGERS KILLED IN PLATEAU RAID, POLICE SAY"),
    ("INDIA", "164 FREED FROM CYBER-SLAVERY RING IN NOIDA RAIDS"),
    ("CANARIES", "8-10 DEAD AS MIGRANT BOAT IS RESCUED OFF SPAIN"),
    ("USAF", "HACKERS BREACH AIR FORCE CLOUD ONE PLATFORM"),
    ("LIBYA", "RUSSIAN WARSHIP CONVOY TURNS BACK IN THE MED"),
    ("PUIG", "TO BUY 75% OF ARTESSENCE FOR 1.2BN EUR"),
    ("CHINA", "EX-GUANGXI CHIEF GIVEN SUSPENDED DEATH SENTENCE"),
    ("UAE", "DUBAI STOCKS +1.4% AS BRENT HITS $97.30"),
    ("INDIA", "SENSEX -989 TO 83,339; RUPEE AT 92.98 PER DOLLAR"),
    ("NFL", "STEELERS CRUSH BRONCOS 27-5 WITHOUT RODGERS"),
    ("KARACHI", "TOLL 8 AS MAN PULLED ALIVE AFTER 54 HOURS"),
    ("LEBANON", "UNIFIL MAY KEEP WORKING PAST 31 DEC, PM SAYS"),
    ("MECCA PACT", "PAKISTAN, TURKEY, SAUDI HOLD DEFENCE TALKS"),
    ("SERBIA", "STUDENTS NAME CHEMISTRY PROF FOR PRESIDENT"),
    ("HUNGER", "UN: FAMINE WORSENS IN 16 COUNTRIES; SUDAN WORST"),
    ("ESTONIA", "NATO JETS SCRAMBLED AMID DRONE SCARE"),
    ("STARSHIELD", "US SATELLITE LIMITS HURT UKRAINE DRONES (REPORTED)"),
    ("N KOREA", "PYONGYANG HALTS ARMS AID TO RUSSIA (REPORTED)"),
    ("F-16S", "US CLEARS $600M F-16 KIT SALE TO UKRAINE (REPORTED)"),
    ("IRAQ", "TRUMP BACKS PM IN OIL-SMUGGLING CRACKDOWN"),
    ("OPEC", "IRAQ PUSHES FOR HIGHER OUTPUT QUOTA"),
    ("CHILDREN", "9 UKRAINIAN CHILDREN RETURNED FROM RUSSIA"),
    ("AZOV", "AZOV SAYS IT HIT HIDDEN FUEL DEPOT IN DONETSK"),
    ("AMAZON", "+3.96% ON BLACK FRIDAY; SANDISK +15.96%"),
    ("WEATHER", "GREECE ON RED ALERT; QUAKES OFF SOLOMONS, INDONESIA"),
]

TIMELINE = [
    ("00:07", "M5.1 QUAKE OFF SOLOMON ISLANDS"),
    ("04:17", "M4.6 QUAKE OFF TOBELO, INDONESIA"),
    ("05:04", "NZ ELECTION ENDS IN 65-65 TIE"),
    ("09:33", "INDIA FREES 164 FROM SCAM RING"),
    ("11:49", "13 NIGER SOLDIERS KILLED IN SANAM"),
    ("12:15", "17 KILLED IN NIGERIA VILLAGE RAID"),
    ("13:13", "ASIA CLOSES: SHENZHEN +7.24%"),
    ("17:57", "US DISABLES SHIP PACIFIC ARCHER"),
    ("18:00", "WALL ST CLOSES: NASDAQ +2.3%"),
    ("19:22", "PUIG BUYS 75% OF ARTESSENCE"),
]

NUMBERS = [
    ("+2.3%", "NASDAQ FRIDAY - S&P +1.6%, DOW +1.1%"),
    ("+7.24%", "SHENZHEN COMPONENT - SHANGHAI +3.7%"),
    ("$3,635", "GOLD PER OZ - UP 2.8% IN A DAY"),
    ("900,000+", "US CUSTOMERS WITHOUT POWER"),
    ("155", "RUSSIAN DRONES FIRED - 110 DOWNED"),
    ("$12.9BN", "FORECAST BLACK FRIDAY ONLINE SALES"),
]

# (map x, map y, pin number or "")
PINS = [
    (58, 30, "1"), (322, 34, "2"), (214, 20, "3"), (206, 42, "4"),
    (64, 34, "5"), (256, 46, "6"), (76, 26, "7"), (352, 92, "8"),
    (214, 68, "10"), (198, 26, "11"), (238, 40, "12"), (282, 44, ""),
    (196, 54, ""), (70, 22, ""),
]

LEFTOUT_TITLE = ("DATE CHECK - LEFT OUT AS OLDER NEWS "
                 "(FIRST REPORTED BEFORE 27 NOVEMBER 2026)")
LEFTOUT_LINES = [
    "KUWAIT DRONE STRIKE, 2 ITALIANS DEAD - 26 NOV - BEARS BEAT LIONS 39-35 - 26 NOV - ECB PICKS DE COS - 26 NOV",
    "KYIV ZIRCON STRIKES - 26 NOV - CAIRO TANKER FIRE, 31 DEAD - 26 NOV - EBOLA 12,021 CASES - 26 NOV - SHENZHOU-24 - 26 NOV",
    "US TARIFFS ON 14 PARTNERS, GDP 4.3% - 25 NOV - COP31 ENDS WITH NO PACT - 22 NOV - SPARTA II - 21 NOV - EL CHAPO ISIDRO - 20 NOV",
    "NOT YET: MACY'S 100TH PARADE SAT 28 NOV 08:30 ET - SPAIN VOTES SUN 29 NOV - OPEC+ MEETS SUN 29 NOV - CHINA PMI MON 30 NOV",
]

LEGEND = ("CONFIRMED = CONFIRMED BY OFFICIALS OR SEVERAL OUTLETS - "
          "REPORTED = NAMED OUTLETS, NOT INDEPENDENTLY CONFIRMED - "
          "FORECAST = PROJECTION")
SOURCES = [
    "SOURCES: REUTERS - AP - INVESTOPEDIA - KYIV INDEPENDENT - KYIV POST - BBC - THE TIMES - WSJ - CHINA DAILY - THE HINDU",
    "BUSINESSLINE - THE EDGE - XINHUA - AFP - ANADOLU - EUROPEAN COUNCIL - USGS - NBC SPORTS - MOTLEY FOOL - USA TODAY",
]


# ---------------------------------------------------------------- build

def build_page():
    p = Page()
    p.grain(20261127, 9000, (232, 226, 210))
    p.grain(20261128, 9000, (250, 246, 236))
    p.grain(20261129, 6000, (222, 214, 196))
    masthead(p, "THE WORLD TODAY",
             "FRIDAY 27 NOVEMBER 2026 - 39 DATED STORIES FROM 7 REGIONS - "
             "EVERY EVENT FIRST REPORTED 27 NOVEMBER 2026",
             "NO. 331", "PRICE $1")
    lead_story(p, 8, 86, 1008, 176, LEAD_KICKER, LEAD_HEAD, LEAD_DECK,
               LEAD_TAG, art_lead)
    for i, (kicker, head, deck, tag, art_fn) in enumerate(CARDS):
        row, col = divmod(i, 4)
        card(p, 8 + col * 254, 268 + row * 118, 246, 112,
             kicker, head, deck, tag, i + 1, art_fn)
    briefs_block(p, 8, 622, 1008, 0, BRIEFS)
    world_map(p, 8, 814, 392, 122, PINS)
    timeline_block(p, 408, 814, 292, 122, TIMELINE)
    numbers_block(p, 708, 814, 308, 122, NUMBERS)
    leftout_box(p, 8, 940, 1008, LEFTOUT_LINES, LEFTOUT_TITLE)
    footer(p, 991, LEGEND, SOURCES)
    return p


def main():
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    page = build_page()
    write_png(os.path.join(outdir, "entry.png"), page.rows())


if __name__ == "__main__":
    main()
