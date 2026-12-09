#!/usr/bin/env python3
"""ASTRAL AGE v1: The First Sigil — procedural video generator.

Renders a 60-second vertical (1080x1920, 24 fps) pilot for an 80s New Age
space magic fantasy series, entirely from code: numpy gradients + PIL
drawing for picture, numpy synthesis for sound, ffmpeg for the mux.
No borrowed assets, no AI video, no stock, no real people.

Deterministic: seeded RNG only (random.Random(424242)), single-thread x264,
fixed creation_time metadata — the same run writes the same bytes.

Usage:
  python3 generate_video.py [--out video.mp4] [--seconds 60]
  python3 generate_video.py --probe            # 2-second render (determinism test)
  python3 generate_video.py --stills-dir DIR  # 8 midpoint stills + contact sheet
  python3 generate_video.py --frame N --frame-out f.png
"""
import argparse
import math
import os
import random
import subprocess
import sys
import tempfile
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
FPS = 24
DUR = 60.0
NFRAMES = int(FPS * DUR)
SHOT_LEN = 7.5
NSHOTS = 8
SEED = 424242
BG_W, BG_H = 1166, 2074  # 1.08x frame, for Ken Burns crop room
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
CREATION_TIME = "2026-12-08T00:00:00Z"
SR = 44100

CYAN = (125, 249, 255)
VIOLET = (42, 27, 78)
GOLD = (255, 196, 107)
MAGENTA = (255, 77, 141)


# ---------------------------------------------------------------- schedule
# One schedule, shared by picture and sound (enowdev motion-video pattern).
SHOTS = [
    {"name": "THE CALL", "motif": "sigil",
     "bg": [(11, 6, 32), (42, 27, 78), (14, 58, 74)],
     "neb": [MAGENTA, CYAN, GOLD], "accent": CYAN, "grade": (60, 30, 110),
     "pan": (14, -18)},
    {"name": "NEBULA SEA", "motif": "floaters",
     "bg": [(8, 8, 40), (30, 20, 90), (10, 40, 70)],
     "neb": [(90, 60, 200), CYAN, (200, 120, 255)], "accent": CYAN,
     "grade": (30, 30, 110), "pan": (-16, 10)},
    {"name": "THE SIGIL WAKES", "motif": "sigil-close",
     "bg": [(6, 4, 24), (28, 16, 64), (10, 44, 60)],
     "neb": [CYAN, (160, 120, 255), MAGENTA], "accent": CYAN,
     "grade": (40, 20, 100), "pan": (10, 16)},
    {"name": "CRYSTAL SPIRES", "motif": "crystals",
     "bg": [(8, 10, 34), (16, 50, 66), (8, 30, 44)],
     "neb": [(80, 220, 220), (120, 160, 255), GOLD], "accent": (80, 220, 220),
     "grade": (20, 70, 80), "pan": (-12, -14)},
    {"name": "THE CHROME GATE", "motif": "gate",
     "bg": [(8, 6, 30), (38, 22, 72), (14, 44, 54)],
     "neb": [GOLD, (255, 240, 200), CYAN], "accent": GOLD,
     "grade": (70, 50, 60), "pan": (0, -20)},
    {"name": "SYNTH SUN", "motif": "sun",
     "bg": [(24, 6, 48), (90, 20, 80), (20, 8, 40)],
     "neb": [MAGENTA, (255, 122, 61), (255, 200, 90)], "accent": MAGENTA,
     "grade": (90, 20, 70), "pan": (16, 12)},
    {"name": "STAR MAP", "motif": "constellation",
     "bg": [(6, 6, 30), (26, 22, 80), (10, 40, 66)],
     "neb": [CYAN, (150, 120, 255), (255, 255, 255)], "accent": CYAN,
     "grade": (30, 30, 110), "pan": (-14, -10)},
    {"name": "THE RETURN", "motif": "return",
     "bg": [(14, 8, 36), (52, 32, 84), (16, 56, 66)],
     "neb": [GOLD, MAGENTA, CYAN], "accent": GOLD, "grade": (60, 40, 90),
     "pan": (14, -18)},
]

# Audio schedule: 4 chords x 15 s, one per shot pair.
CHORDS = [
    [45, 48, 52, 55, 59],   # Am9
    [41, 45, 48, 52],       # Fmaj7
    [48, 52, 55, 59],       # Cmaj7
    [43, 47, 50, 52],       # G6
]
ARP_NOTES = [69, 72, 74, 76, 79, 81]  # A minor pentatonic, A4..A5


# ---------------------------------------------------------------- helpers
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def ease_out(p):
    p = clamp(p)
    return 1.0 - (1.0 - p) ** 3


def ease_in_out(p):
    p = clamp(p)
    return p * p * (3 - 2 * p)


def lerp(a, b, t):
    return a + (b - a) * t


def midi_freq(m):
    return 440.0 * (2.0 ** ((m - 69) / 12.0))


def font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


# ---------------------------------------------------------------- picture
def vgrad(w, h, stops):
    """Vertical gradient, stops = [(pos, (r, g, b)), ...]."""
    ys = np.linspace(0, 1, h)
    arr = np.zeros((h, w, 3), dtype=np.float32)
    for i in range(len(stops) - 1):
        p0, c0 = stops[i]
        p1, c1 = stops[i + 1]
        m = (ys >= p0) & (ys <= p1)
        t = ((ys[m] - p0) / max(p1 - p0, 1e-6))[:, None, None]
        c0a = np.array(c0, dtype=np.float32)
        c1a = np.array(c1, dtype=np.float32)
        arr[m] = c0a + (c1a - c0a) * t
    arr[ys > stops[-1][0]] = stops[-1][1]
    return arr


def nebula(w, h, rng, colors, n=6):
    """Soft gaussian nebula blobs, computed small then upscaled (smooth)."""
    lw, lh = w // 4, h // 4
    yy, xx = np.mgrid[0:lh, 0:lw].astype(np.float32)
    xx = xx / lw
    yy = yy / lh
    acc = np.zeros((lh, lw, 3), dtype=np.float32)
    for _ in range(n):
        cx, cy = rng.random(), rng.random()
        sig = rng.uniform(0.10, 0.30)
        col = np.array(rng.choice(colors), dtype=np.float32)
        g = np.exp(-(((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * sig * sig)))
        acc += g[:, :, None] * col[None, None, :] * rng.uniform(0.25, 0.6)
    img = Image.fromarray(np.clip(acc, 0, 255).astype(np.uint8), "RGB")
    return img.resize((w, h), Image.BICUBIC)


def add_stars(img, rng, n=240, bright=10):
    d = ImageDraw.Draw(img)
    w, h = img.size
    for _ in range(n):
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        r = rng.choice([1, 1, 1, 2, 2, 3])
        b = rng.randint(120, 255)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(b, b, min(255, b + 20)))
    for _ in range(bright):
        x, y = rng.uniform(0, w), rng.uniform(0, h * 0.8)
        L = rng.uniform(8, 16)
        d.line([x - L, y, x + L, y], fill=(255, 255, 255), width=1)
        d.line([x, y - L, x, y + L], fill=(255, 255, 255), width=1)
        d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(255, 255, 255))


def grad_poly(img, pts, top_col, bot_col):
    """Polygon filled with a vertical gradient (fake chrome / crystal)."""
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0, x1, y0, y1 = int(min(xs)), int(max(xs)), int(min(ys)), int(max(ys))
    if x1 <= x0 or y1 <= y0:
        return
    t = np.linspace(0, 1, y1 - y0)[:, None, None]
    c0 = np.array(top_col, dtype=np.float32)
    c1 = np.array(bot_col, dtype=np.float32)
    arr = (c0 + (c1 - c0) * t).astype(np.uint8)
    arr = np.repeat(arr, x1 - x0, axis=1)
    grad = Image.fromarray(arr, "RGB")
    mask = Image.new("L", (x1 - x0, y1 - y0), 0)
    md = ImageDraw.Draw(mask)
    md.polygon([(x - x0, y - y0) for x, y in pts], fill=255)
    img.paste(grad, (x0, y0), mask)


def ring_layer(size, color, width):
    lay = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.ellipse([width, width, size - width, size - width],
              outline=color + (255,), width=width)
    return lay


def build_background(idx, rng):
    pal = SHOTS[idx]
    stops = [(0.0, pal["bg"][0]), (0.5, pal["bg"][1]), (1.0, pal["bg"][2])]
    base = vgrad(BG_W, BG_H, stops)
    neb = np.asarray(nebula(BG_W, BG_H, rng, pal["neb"], n=6), dtype=np.float32)
    img = Image.fromarray(np.clip(base + neb, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(img)
    add_stars(img, rng, n=240)
    motif = pal["motif"]

    if motif == "floaters":
        # Chrome tetrahedron + two rings, floating in the nebula sea.
        cx, cy = 583, 820
        grad_poly(img, [(cx, cy - 260), (cx - 200, cy + 150), (cx, cy + 60)],
                  (240, 244, 255), (120, 130, 170))
        grad_poly(img, [(cx, cy - 260), (cx, cy + 60), (cx + 200, cy + 150)],
                  (200, 210, 235), (70, 80, 120))
        grad_poly(img, [(cx - 200, cy + 150), (cx + 200, cy + 150), (cx, cy + 60)],
                  (160, 170, 200), (50, 58, 90))
        d.line([(cx, cy - 260), (cx - 200, cy + 150), (cx + 200, cy + 150),
                (cx, cy - 260)], fill=(255, 255, 255), width=4)
        for (rx, ry, rw, rh, ang) in [(583, 620, 420, 130, 18), (583, 1080, 520, 150, -14)]:
            rl = Image.new("RGBA", (rw + 40, rh + 40), (0, 0, 0, 0))
            rd = ImageDraw.Draw(rl)
            rd.ellipse([20, 20, rw + 20, rh + 20], outline=(220, 235, 255, 220), width=5)
            rl = rl.rotate(ang, resample=Image.BICUBIC, expand=False)
            img.paste(rl, (rx - rw // 2 - 20, ry - rh // 2 - 20), rl)
        # Ridge silhouette at the bottom.
        ridge = [(0, 2074), (0, 1880), (180, 1820), (360, 1900), (560, 1840),
                 (760, 1920), (940, 1860), (1166, 1930), (1166, 2074)]
        d.polygon(ridge, fill=(8, 6, 22))

    elif motif == "crystals":
        # Chrome crystal spires rising from the bottom.
        for _ in range(7):
            bx = rng.uniform(60, 1100)
            bw = rng.uniform(90, 200)
            bh = rng.uniform(500, 1100)
            top = (bx, 2074 - bh)
            grad_poly(img, [top, (bx - bw / 2, 2074), (bx + bw / 2, 2074)],
                      (200, 240, 255), (30, 60, 90))
            d.line([top, (bx - bw / 2, 2074)], fill=(220, 245, 255), width=3)
            d.line([top, (bx + bw / 2, 2074)], fill=(140, 180, 220), width=3)
            d.ellipse([bx - 8, 2074 - bh - 8, bx + 8, 2074 - bh + 8],
                      fill=(190, 245, 255))

    elif motif == "gate":
        # Huge chrome ring portal + warm light pouring through it.
        glow = Image.new("RGBA", (BG_W, BG_H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.ellipse([583 - 380, 1000 - 380, 583 + 380, 1000 + 380],
                   fill=(255, 210, 130, 70))
        glow = glow.filter(ImageFilter.GaussianBlur(90))
        img = Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB")
        d = ImageDraw.Draw(img)
        ring = ring_layer(860, (232, 240, 255), 32)
        img.paste(ring, (583 - 430, 1000 - 430), ring)
        d = ImageDraw.Draw(img)
        d.ellipse([583 - 330, 1000 - 330, 583 + 330, 1000 + 330],
                  outline=(255, 220, 150), width=4)

    elif motif == "sun":
        # Retro 80s synthwave sun over a neon grid horizon.
        cx, cy, R = 583, 1180, 330
        t = np.linspace(0, 1, 2 * R)[:, None, None]
        c0 = np.array((255, 220, 110), dtype=np.float32)
        c1 = np.array((255, 60, 140), dtype=np.float32)
        arr = (c0 + (c1 - c0) * t).astype(np.uint8)
        arr = np.repeat(arr, 2 * R, axis=1)
        sun = Image.fromarray(arr, "RGB")
        mask = Image.new("L", (2 * R, 2 * R), 0)
        md = ImageDraw.Draw(mask)
        md.ellipse([0, 0, 2 * R, 2 * R], fill=255)
        # Stripe gaps across the lower half (background colour).
        sd = ImageDraw.Draw(sun)
        y = cy - R + int(R * 0.9)
        gap = 6
        while y < cy + R:
            sd.rectangle([0, y - (cy - R), 2 * R, y - (cy - R) + gap],
                         fill=(24, 6, 48))
            y += gap + 34
            gap = int(gap * 1.6) + 4
        img.paste(sun, (cx - R, cy - R), mask)
        d = ImageDraw.Draw(img)
        horizon = 1420
        for k in range(-6, 7):
            xbot = 583 + k * 190
            d.line([(583, horizon), (xbot, 2074)], fill=(255, 77, 141), width=3)
        y = horizon
        step = 26
        while y < 2074:
            d.line([(0, y), (1166, y)], fill=(125, 249, 255), width=2)
            y += step
            step = int(step * 1.35) + 6
        ridge = [(0, 2074), (0, 1900), (220, 1840), (420, 1910), (700, 1860),
                 (900, 1930), (1166, 1880), (1166, 2074)]
        d.polygon(ridge, fill=(10, 4, 26))

    elif motif == "constellation":
        # Star map: seeded points + nearest-neighbour lines (drawn per frame
        # progressively in render_frame; here only the faint sky sigil).
        pass

    return img


def traveller_layer():
    """ONE canonical traveller (character-consistency lock). Drawn at 2x,
    downscaled. Same layer is pasted in every shot; never re-drawn."""
    S = 2
    lw, lh = 340 * S, 620 * S
    lay = Image.new("RGBA", (lw, lh), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    violet = (42, 27, 78, 255)
    dark = (16, 10, 38, 255)
    cyan = (125, 249, 255, 255)
    # Staff (behind the body) + glowing orb. Staff ends at the hem (560),
    # so no tip pokes out below the cloak.
    d.line([(268 * S, 30 * S), (268 * S, 560 * S)],
           fill=(185, 196, 216, 255), width=9 * S)
    d.ellipse([(268 * S - 30 * S, 30 * S - 30 * S),
               (268 * S + 30 * S, 30 * S + 30 * S)], fill=(125, 249, 255, 90))
    d.ellipse([(268 * S - 16 * S, 30 * S - 16 * S),
               (268 * S + 16 * S, 30 * S + 16 * S)], fill=(200, 253, 255, 255))
    d.ellipse([(268 * S - 9 * S, 30 * S - 9 * S),
               (268 * S + 9 * S, 30 * S + 9 * S)], fill=(255, 255, 255, 255))
    # Cloak: shoulders narrow, hem flared.
    d.polygon([(95 * S, 150 * S), (245 * S, 150 * S),
               (285 * S, 585 * S), (55 * S, 585 * S)], fill=violet)
    d.line([(150 * S, 160 * S), (130 * S, 580 * S)], fill=dark, width=4 * S)
    d.line([(190 * S, 160 * S), (210 * S, 580 * S)], fill=dark, width=4 * S)
    d.line([(55 * S, 585 * S), (285 * S, 585 * S)],
           fill=(90, 70, 150, 255), width=4 * S)
    # Pointed hood + face hidden in shadow.
    d.polygon([(170 * S, 12 * S), (105 * S, 80 * S), (96 * S, 145 * S),
               (244 * S, 145 * S), (235 * S, 80 * S)], fill=violet)
    d.ellipse([(132 * S, 72 * S), (208 * S, 142 * S)], fill=(5, 3, 10, 255))
    # Cyan rim light: right edge of hood + right edge of cloak.
    d.arc([(96 * S, 30 * S), (244 * S, 150 * S)], start=-55, end=55,
          fill=cyan, width=5 * S)
    d.line([(245 * S, 150 * S), (283 * S, 580 * S)], fill=cyan, width=3 * S)
    # Small cyan glint at the chest.
    d.ellipse([(164 * S, 200 * S), (176 * S, 212 * S)], fill=cyan)
    return lay.resize((340, 620), Image.LANCZOS)


def sigil_layer(size, color=CYAN):
    """Glowing sigil: two rings + 12 rune ticks + glyphs + 8-point star."""
    lay = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    c = size // 2
    R = size // 2 - 8
    glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for rr, wdt, alpha in [(R, 14, 70), (int(R * 0.72), 8, 60)]:
        gd.ellipse([c - rr, c - rr, c + rr, c + rr],
                   outline=color + (alpha,), width=wdt)
    glow = glow.filter(ImageFilter.GaussianBlur(16))
    d.ellipse([c - R, c - R, c + R, c + R], outline=color + (255,), width=7)
    d.ellipse([c - int(R * 0.72), c - int(R * 0.72),
               c + int(R * 0.72), c + int(R * 0.72)],
              outline=color + (220,), width=4)
    for k in range(12):
        ang = 2 * math.pi * k / 12 - math.pi / 2
        r1, r2 = int(R * 0.78), int(R * 0.94)
        x1, y1 = c + r1 * math.cos(ang), c + r1 * math.sin(ang)
        x2, y2 = c + r2 * math.cos(ang), c + r2 * math.sin(ang)
        d.line([(x1, y1), (x2, y2)], fill=color + (255,), width=5)
        rm = int(R * 0.58)
        gx, gy = c + rm * math.cos(ang), c + rm * math.sin(ang)
        s = 14
        d.line([(gx - s, gy), (gx, gy - s), (gx + s, gy), (gx, gy + s)],
               fill=color + (200,), width=3)
    pts = []
    for k in range(16):
        ang = 2 * math.pi * k / 16 - math.pi / 2
        rr = int(R * 0.5) if k % 2 == 0 else int(R * 0.2)
        pts.append((c + rr * math.cos(ang), c + rr * math.sin(ang)))
    d.polygon(pts, outline=color + (255,), width=4)
    d.ellipse([c - 10, c - 10, c + 10, c + 10], fill=color + (255,))
    return Image.alpha_composite(glow, lay)


def star_sprite(size, color=CYAN):
    """4-point glowing star (held in the traveller's hand in shot 8)."""
    lay = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    c = size // 2
    glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([c - size // 3, c - size // 3, c + size // 3, c + size // 3],
               fill=color + (90,))
    glow = glow.filter(ImageFilter.GaussianBlur(14))
    pts = [(c, 6), (c + 16, c - 16), (size - 6, c), (c + 16, c + 16),
           (c, size - 6), (c - 16, c + 16), (6, c), (c - 16, c - 16)]
    d.polygon(pts, fill=(255, 255, 255, 255))
    d.polygon(pts, outline=color + (255,), width=3)
    return Image.alpha_composite(glow, lay)


def glow_sprite(size, color, alpha=90, blur=24):
    lay = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.ellipse([size // 4, size // 4, 3 * size // 4, 3 * size // 4],
              fill=color + (alpha,))
    return lay.filter(ImageFilter.GaussianBlur(blur))


def draw_tracked(d, cx, y, text, fnt, fill, tracking=8):
    """Centre text with letter tracking."""
    widths = [d.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + tracking * (len(text) - 1)
    x = cx - total / 2
    for ch, wd in zip(text, widths):
        d.text((x, y), ch, font=fnt, fill=fill)
        x += wd + tracking


def title_layer(text, sub, accent=CYAN):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fb = font(FONT_BOLD, 132)
    fr = font(FONT_REG, 46)
    gl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gl)
    tw = gd.textlength(text, font=fb)
    gd.text(((W - tw) / 2, 200), text, font=fb, fill=accent + (170,))
    gl = gl.filter(ImageFilter.GaussianBlur(22))
    d = ImageDraw.Draw(lay)
    d.text(((W - tw) / 2, 200), text, font=fb, fill=(255, 255, 255, 255))
    # Small diamond divider.
    d.polygon([(540, 356), (552, 368), (540, 380), (528, 368)],
              fill=accent + (255,))
    d.line([(380, 368), (516, 368)], fill=accent + (160,), width=2)
    d.line([(564, 368), (700, 368)], fill=accent + (160,), width=2)
    draw_tracked(d, 540, 402, sub, fr, (235, 240, 255, 255), tracking=8)
    return Image.alpha_composite(gl, lay)


def grade_overlay(tint, strength=0.10):
    """Vignette + top/bottom tint wash, one layer (the top layer of the
    5-layer stack). Grain is skipped: invisible at 248px still size."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2)
    vig = np.clip((r - 0.55) / 0.45, 0, 1) ** 1.5
    alpha = (vig * 110).astype(np.uint8)
    ov = np.zeros((H, W, 4), dtype=np.uint8)
    ov[..., 3] = alpha
    # Tint wash: stronger at top and bottom edges.
    edge = np.clip((np.abs(yy - H / 2) / (H / 2) - 0.55) / 0.45, 0, 1)
    ta = (edge * 255 * strength).astype(np.uint8)
    tint_arr = np.zeros((H, W, 4), dtype=np.uint8)
    tint_arr[..., 0] = tint[0]
    tint_arr[..., 1] = tint[1]
    tint_arr[..., 2] = tint[2]
    tint_arr[..., 3] = ta
    base = Image.fromarray(ov, "RGBA")
    wash = Image.fromarray(tint_arr, "RGBA")
    return Image.alpha_composite(base, wash)


def scale_alpha(img, f):
    """Return a copy of an RGBA image with alpha scaled by f (0..1)."""
    out = img.copy()
    a = out.split()[3].point(lambda v: int(v * f))
    out.putalpha(a)
    return out


# ---------------------------------------------------------------- context
class Ctx:
    def __init__(self):
        rng = random.Random(SEED)
        self.bgs = [build_background(i, rng) for i in range(NSHOTS)]
        self.traveller = traveller_layer()
        self.sigil = sigil_layer(1000)
        self.sigil_sm = sigil_layer(700)
        self.star = star_sprite(170)
        self.glow_cyan = glow_sprite(420, CYAN, 90, 26)
        self.glow_gold = glow_sprite(520, GOLD, 100, 30)
        self.titles = {
            0: title_layer("ASTRAL AGE", "EPISODE 1 · THE FIRST SIGIL", CYAN),
            7: title_layer("ASTRAL AGE", "A NEW SERIES · EVERY FRIDAY", GOLD),
        }
        self.grades = [grade_overlay(SHOTS[i]["grade"]) for i in range(NSHOTS)]
        # Twinkle stars per shot: (x, y, radius, phase).
        self.twinkles = []
        for i in range(NSHOTS):
            r2 = random.Random(SEED + 100 + i)
            self.twinkles.append([
                (r2.uniform(40, 1040), r2.uniform(60, 1500),
                 r2.choice([2, 2, 3]), r2.uniform(0, 6.28))
                for _ in range(24)])
        # Constellation segments for shot 7 (frame coords).
        r3 = random.Random(SEED + 700)
        pts = [(r3.uniform(120, 960), r3.uniform(220, 900)) for _ in range(9)]
        segs = []
        for j, p in enumerate(pts):
            q = min(pts, key=lambda o: (o[0] - p[0]) ** 2 + (o[1] - p[1]) ** 2
                    if o is not p else 1e18)
            segs.append((p, q))
        self.constellation = (pts, segs[:8])
        # Dust motes for shot 4.
        r4 = random.Random(SEED + 400)
        self.motes = [(r4.uniform(80, 1000), r4.uniform(900, 1850),
                       r4.uniform(0.5, 1.5)) for _ in range(20)]


def paste_traveller(frame, ctx, height, x, feet_y, bob=0.0):
    """Paste the canonical traveller at (x, feet_y) with given height."""
    scale = height / 620.0
    w = int(340 * scale)
    spr = ctx.traveller.resize((w, int(height)), Image.LANCZOS)
    frame.paste(spr, (int(x), int(feet_y - height + bob)), spr)


def render_frame(i, ctx):
    t = i / FPS
    s = min(int(t // SHOT_LEN), NSHOTS - 1)
    u = t - s * SHOT_LEN
    p = u / SHOT_LEN
    bg = ctx.bgs[s]
    pan = SHOTS[s]["pan"]
    # Ken Burns: slow push-in + pan (ease-in-out, never linear).
    zoom = 1.0 + 0.06 * ease_in_out(p)
    cw, ch = W / zoom, H / zoom
    left = (BG_W - cw) / 2 + pan[0] * ease_in_out(p)
    top = (BG_H - ch) / 2 + pan[1] * ease_in_out(p)
    frame = bg.crop((left, top, left + cw, top + ch)).resize((W, H), Image.LANCZOS)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)

    # Twinkling stars (every shot).
    for (x, y, r, ph) in ctx.twinkles[s]:
        a = int(90 + 165 * abs(math.sin(u * 1.4 + ph)))
        od.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, a))

    if s == 0:
        # THE CALL: sigil pulses behind the traveller; title lands at 1 s.
        pulse = 0.85 + 0.15 * math.sin(u * 2.1)
        sig = scale_alpha(ctx.sigil, pulse)
        sig = sig.resize((780, 780), Image.LANCZOS)
        frame.paste(sig, (540 - 390, 830 - 390), sig)
        paste_traveller(frame, ctx, 800, 321, 1700,
                        bob=math.sin(u * 1.8) * 3)
        title = ctx.titles[0]
        a = ease_out((u - 0.6) / 0.6)
        if a > 0:
            frame.paste(title, (0, 0), scale_alpha(title, a) if a < 1 else title)
    elif s == 1:
        # NEBULA SEA: rings breathe; traveller small on the ridge.
        for (ry, rw, rh, base_a) in [(620, 420, 130, 200), (1080, 520, 150, 170)]:
            wob = 1.0 + 0.04 * math.sin(u * 1.1)
            rl = Image.new("RGBA", (rw + 40, rh + 40), (0, 0, 0, 0))
            rd = ImageDraw.Draw(rl)
            rd.ellipse([20, 20, rw + 20, int(rh * wob) + 20],
                       outline=(220, 235, 255, base_a), width=5)
            frame.paste(rl, (583 - rw // 2 - 20, ry - rh // 2 - 20), rl)
        paste_traveller(frame, ctx, 240, 200, 1790, bob=math.sin(u * 1.5) * 2)
    elif s == 2:
        # THE SIGIL WAKES (close-up): sigil rotates slowly; beam from the
        # staff orb to the sigil centre; traveller at the left.
        rot = ctx.sigil.rotate(-p * 12, resample=Image.BICUBIC)
        frame.paste(rot, (540 - 500, 800 - 500), rot)
        paste_traveller(frame, ctx, 560, 120, 1750, bob=math.sin(u * 1.6) * 3)
        # Orb position (traveller scaled 560/620, offset (120, 1190)).
        ox, oy = 120 + int(268 * 560 / 620), 1190 + int(30 * 560 / 620)
        beam_a = int(110 + 90 * math.sin(u * 2.4))
        od.line([(ox, oy), (540, 800)], fill=(125, 249, 255, beam_a), width=12)
        od.line([(ox, oy), (540, 800)], fill=(255, 255, 255, 200), width=3)
        gl = scale_alpha(ctx.glow_cyan, 0.6 + 0.4 * abs(math.sin(u * 2.4)))
        frame.paste(gl, (ox - 210, oy - 210), gl)
    elif s == 3:
        # CRYSTAL SPIRES: traveller walks left -> right; dust motes drift up.
        x = 180 + p * 500
        paste_traveller(frame, ctx, 480, x, 1800,
                        bob=abs(math.sin(u * 4.2)) * -6)
        for (mx, my, sp) in ctx.motes:
            yy = my - u * 22 * sp
            if yy < 700:
                yy += 1100
            od.ellipse([mx - 2, yy - 2, mx + 2, yy + 2],
                       fill=(190, 245, 255, 130))
    elif s == 4:
        # THE CHROME GATE: light bursts as the traveller steps through.
        burst = math.exp(-((p - 0.55) / 0.12) ** 2)
        gl = scale_alpha(ctx.glow_gold, burst)
        frame.paste(gl, (540 - 260, 1000 - 260), gl)
        x = lerp(380, 470, ease_in_out(p))
        hgt = lerp(560, 640, ease_in_out(p))
        paste_traveller(frame, ctx, hgt, x, 1750, bob=math.sin(u * 1.7) * 2)
        if burst > 0.05:
            flash = Image.new("RGBA", (W, H), (255, 240, 200, int(70 * burst)))
            ov = Image.alpha_composite(ov, flash)
    elif s == 5:
        # SYNTH SUN: glow pulses around the sun; traveller on the ridge.
        pulse = 0.7 + 0.3 * math.sin(u * 1.3)
        gl = scale_alpha(ctx.glow_gold, pulse)
        frame.paste(gl, (540 - 260, 1180 - 260), gl)
        paste_traveller(frame, ctx, 380, 700, 1760, bob=math.sin(u * 1.5) * 2)
    elif s == 6:
        # STAR MAP: constellation lines connect one by one; sky sigil fades in.
        pts, segs = ctx.constellation
        for k, (a, b) in enumerate(segs):
            if p > k / 9.0:
                od.line([a, b], fill=(125, 249, 255, 235), width=5)
                od.ellipse([b[0] - 6, b[1] - 6, b[0] + 6, b[1] + 6],
                           fill=(255, 255, 255, 240))
        for (x, y) in pts:
            od.ellipse([x - 5, y - 5, x + 5, y + 5], fill=(255, 255, 255, 235))
        if p > 0.4:
            sig = scale_alpha(ctx.sigil_sm, ease_out((p - 0.4) / 0.4))
            sig = sig.resize((400, 400), Image.LANCZOS)
            frame.paste(sig, (540 - 200, 520 - 200), sig)
        paste_traveller(frame, ctx, 460, 384, 1780, bob=math.sin(u * 1.6) * 3)
        gl = scale_alpha(ctx.glow_cyan, 0.5 + 0.5 * abs(math.sin(u * 2.0)))
        frame.paste(gl, (583 - 210, 1342 - 210), gl)
    elif s == 7:
        # THE RETURN: same framing as shot 1; the star rises from the hand.
        sig = scale_alpha(ctx.sigil_sm, 0.6)
        sig = sig.resize((560, 560), Image.LANCZOS)
        frame.paste(sig, (540 - 280, 830 - 280), sig)
        paste_traveller(frame, ctx, 800, 321, 1700,
                        bob=math.sin(u * 1.8) * 3)
        # Star in the traveller's left hand (local (95, 300) scaled 800/620).
        hx, hy = 321 + int(95 * 800 / 620), 900 + int(300 * 800 / 620)
        rise = -70 * ease_out(clamp((p - 0.2) / 0.4))
        star = scale_alpha(ctx.star, 0.75 + 0.25 * math.sin(u * 2.2))
        frame.paste(star, (hx - 85, int(hy + rise) - 85), star)
        title = ctx.titles[7]
        a = ease_out((u - 2.6) / 0.6)
        if a > 0:
            frame.paste(title, (0, 0), scale_alpha(title, a) if a < 1 else title)

    frame = Image.alpha_composite(frame.convert("RGBA"), ov).convert("RGB")
    frame = Image.alpha_composite(frame.convert("RGBA"),
                                  ctx.grades[s]).convert("RGB")
    return frame


# ---------------------------------------------------------------- audio
def synth_audio(seconds):
    """Synth pads (4 chords) + pentatonic plucks + whooshes + chimes + boom.
    All from formulas; stereo 16-bit WAV. Returns (sr, int16 array)."""
    n = int(SR * seconds)
    t = np.arange(n, dtype=np.float32) / SR
    mix = np.zeros((n, 2), dtype=np.float32)

    # Pads: one chord per 15 s, 2 s crossfade.
    for ci, chord in enumerate(CHORDS):
        start, end = ci * 15.0, min((ci + 1) * 15.0, seconds)
        if start >= seconds:
            break
        m = (t >= start) & (t < end)
        tt = t[m]
        env = np.ones_like(tt)
        env = np.minimum(env, (tt - start) / 1.5)
        env = np.minimum(env, (end - tt) / 2.0)
        env = np.clip(env, 0, 1)
        pad = np.zeros_like(tt)
        for midi in chord:
            f = midi_freq(midi)
            pad += 0.10 * np.sin(2 * np.pi * f * tt)
            pad += 0.04 * np.sin(2 * np.pi * f * 2.004 * tt)
            pad += 0.02 * np.sin(2 * np.pi * f * 3.0 * tt)
        pad += 0.08 * np.sin(2 * np.pi * midi_freq(chord[0]) / 2 * tt)
        mix[m, 0] += pad * env
        mix[m, 1] += pad * env * 0.97

    # Pentatonic pluck arpeggio, one note per 0.5 s from t=1.
    rng = random.Random(SEED + 9)
    note_t = 1.0
    while note_t < seconds - 0.5:
        midi = rng.choice(ARP_NOTES)
        f = midi_freq(midi)
        i0 = int(note_t * SR)
        i1 = min(n, i0 + int(1.2 * SR))
        tt = np.arange(i1 - i0, dtype=np.float32) / SR
        env = np.exp(-tt / 0.35)
        pluck = 0.10 * (np.sin(2 * np.pi * f * tt)
                        + 0.5 * np.sin(2 * np.pi * f * 2 * tt)) * env
        pan = 0.35 if rng.random() < 0.5 else 0.65
        mix[i0:i1, 0] += pluck * pan
        mix[i0:i1, 1] += pluck * (1 - pan)
        note_t += 0.5

    # Whoosh at each shot cut.
    rng2 = random.Random(SEED + 21)
    for cut in [7.5 * k for k in range(1, 8)]:
        if cut >= seconds:
            break
        i0 = int(cut * SR)
        i1 = min(n, i0 + int(0.9 * SR))
        tt = np.arange(i1 - i0, dtype=np.float32) / SR
        noise = rng2.uniform(-1, 1)
        # Deterministic pseudo-noise from a seeded sine hash (no np.random).
        ph = np.cumsum(np.full(i1 - i0, 0.11, dtype=np.float32))
        nz = np.sin(2 * np.pi * (127.3 * ph + 0.7 * np.sin(2 * np.pi * 3 * tt)))
        env = np.sin(np.pi * tt / 0.9) ** 2
        w = 0.12 * nz * env
        mix[i0:i1, 0] += w
        mix[i0:i1, 1] += w

    # Chimes at the sigil ignite (0.5 s) and the star rise (55 s).
    for ct in (0.5, 55.0):
        if ct >= seconds:
            continue
        i0 = int(ct * SR)
        i1 = min(n, i0 + int(2.5 * SR))
        tt = np.arange(i1 - i0, dtype=np.float32) / SR
        env = np.exp(-tt / 0.9)
        ch = np.zeros_like(tt)
        for f in (1046.5, 1568.0, 2093.0):
            ch += 0.06 * np.sin(2 * np.pi * f * tt)
        mix[i0:i1, 0] += ch * env
        mix[i0:i1, 1] += ch * env

    # Low boom under the chrome gate (33 s).
    if seconds > 33:
        i0 = int(33.0 * SR)
        i1 = min(n, i0 + int(1.5 * SR))
        tt = np.arange(i1 - i0, dtype=np.float32) / SR
        f0 = 55.0 - 15.0 * tt / 1.5
        ph = np.cumsum(f0) / SR * 2 * np.pi
        boom = 0.25 * np.sin(ph) * np.exp(-tt / 0.5)
        mix[i0:i1, 0] += boom
        mix[i0:i1, 1] += boom

    # Fade in / out + soft clip + normalise to -16 LUFS territory: peak 0.50
    # (-6 dBFS). Measured v1 at peak 0.89: -11.04 LUFS, too hot for a
    # post-ready file; 0.50 puts it near -16 LUFS (verified after render).
    fi = min(n, SR)
    mix[:fi] *= np.linspace(0, 1, fi)[:, None]
    fo = min(n, 2 * SR)
    mix[-fo:] *= np.linspace(1, 0, fo)[:, None]
    mix = np.tanh(mix * 1.2) * 0.8
    peak = float(np.abs(mix).max()) or 1.0
    mix = mix / peak * 0.50
    return (mix * 32767).astype("<i2")


def write_wav(path, pcm):
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


# ---------------------------------------------------------------- render
def mux(frames, audio_path, out_path, seconds):
    nframes = int(seconds * FPS)
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-",
           "-i", audio_path,
           "-c:v", "libx264", "-preset", "medium", "-crf", "18",
           "-pix_fmt", "yuv420p", "-threads", "1",
           "-metadata", f"creation_time={CREATION_TIME}",
           "-c:a", "aac", "-b:a", "192k",
           "-movflags", "+faststart", "-shortest", out_path]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for img in frames:
        proc.stdin.write(img.tobytes())
    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg exited {rc}")
    return out_path


def main():
    ap = argparse.ArgumentParser(description="Render ASTRAL AGE v1 video.")
    ap.add_argument("--out", default=None, help="output mp4 path")
    ap.add_argument("--seconds", type=float, default=DUR)
    ap.add_argument("--probe", action="store_true",
                    help="render only the first 2 seconds")
    ap.add_argument("--stills-dir", default=None,
                    help="render the 8 midpoint stills + contact sheet here")
    ap.add_argument("--frame", type=int, default=None,
                    help="render a single frame number to --frame-out")
    ap.add_argument("--frame-out", default=None)
    args = ap.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    ctx = Ctx()

    if args.frame is not None:
        img = render_frame(args.frame, ctx)
        out = args.frame_out or os.path.join(here, f"frame-{args.frame}.png")
        img.save(out)
        print(out)
        return

    if args.stills_dir:
        os.makedirs(args.stills_dir, exist_ok=True)
        stills = []
        for k in range(NSHOTS):
            tmid = (k + 0.5) * DUR / NSHOTS
            img = render_frame(int(tmid * FPS), ctx)
            p = os.path.join(args.stills_dir, f"still-{k}.png")
            img.resize((248, 441), Image.LANCZOS).save(p)
            stills.append(p)
        sheet = Image.new("RGB", (1004, 886), (0, 0, 0))
        for k, p in enumerate(stills):
            im = Image.open(p)
            sheet.paste(im, ((k % 4) * 252, (k // 4) * 445))
        sp = os.path.join(args.stills_dir, "contact.jpg")
        sheet.save(sp, quality=90)
        print(sp)
        return

    seconds = 2.0 if args.probe else args.seconds
    out = args.out or os.path.join(here, "video.mp4")
    with tempfile.TemporaryDirectory(prefix="astral-audio-") as td:
        audio_path = os.path.join(td, "audio.wav")
        write_wav(audio_path, synth_audio(seconds))
        nframes = int(seconds * FPS)
        mux((render_frame(i, ctx) for i in range(nframes)),
            audio_path, out, seconds)
    print(out)


if __name__ == "__main__":
    main()
