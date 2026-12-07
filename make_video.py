#!/usr/bin/env python3
"""Astral Age Sprint: One Minute of Star Magic.

Procedural generator for a 60-second vertical (540x960, 15 fps) pilot video
for an 80s New Age space magic fantasy series. Everything is drawn from
scratch with numpy + Pillow: nebulae, stars, crystals, a hooded traveller,
a sigil portal, a chrome sky-city, an aurora bridge and a luminous
starbeing. Audio is a synthesized ambient pad + arpeggio (numpy -> WAV).

The video is eight 7.5-second shots; the sheet sampler takes the middle
frame of each shot, so every shot is composed to look complete on its own.

Run:  python3 make_video.py
Out:  video.mp4 (H.264 + AAC), frames/ (intermediate PNGs), audio.wav
"""
import math
import os
import random
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops

W, H = 540, 960          # final frame size (vertical)
BW, BH = 580, 1030       # oversized background canvas (slow camera drift)
FPS = 15
DUR = 60
NFRAMES = DUR * FPS
SHOTS = 8
SHOT_LEN = NFRAMES // SHOTS

HERE = os.path.dirname(os.path.abspath(__file__))
FRAMES_DIR = os.path.join(HERE, "frames")

# ---- 80s New Age palette -------------------------------------------------
INK = (8, 5, 22)          # deep space indigo
VIOLET = (58, 16, 96)
MAGENTA = (255, 46, 136)
PINK = (255, 110, 199)
CYAN = (41, 230, 255)
TEAL = (64, 224, 208)
GOLD = (255, 209, 102)
AMBER = (255, 170, 60)
SILVER = (214, 222, 235)
WHITE = (255, 255, 255)
LILAC = (196, 141, 255)
GREEN = (110, 255, 170)

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def clamp(v, lo=0, hi=255):
    return max(lo, min(hi, int(v)))


def lerp(a, b, t):
    return tuple(clamp(a[i] + (b[i] - a[i]) * t) for i in range(3))


def nebula(seed, blobs, base=INK, size=(BW, BH)):
    """Airbrushed nebula: layered gaussian colour blobs over deep space."""
    rng = np.random.default_rng(seed)
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    img = np.zeros((h, w, 3), np.float32)
    img[:, :] = base
    for (cx, cy, rad, col, amp) in blobs:
        d2 = ((xx - cx) ** 2 + (yy - cy) ** 2) / (rad * rad)
        g = np.exp(-d2) * amp
        for ch in range(3):
            img[:, :, ch] += g * col[ch]
    # fine grain
    img += rng.normal(0, 4, (h, w, 1)).astype(np.float32)
    # vignette
    vx = (xx / w - 0.5) ** 2 + (yy / h - 0.5) ** 2
    img *= (1.0 - np.clip(vx * 1.1, 0, 0.55))[:, :, None]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB")


def make_stars(seed, n, size=(BW, BH)):
    rng = random.Random(seed)
    stars = []
    for _ in range(n):
        x = rng.uniform(0, size[0])
        y = rng.uniform(0, size[1])
        r = rng.choice([0.6, 0.8, 1.0, 1.3, 1.8, 2.4])
        b = rng.uniform(0.45, 1.0)
        ph = rng.uniform(0, 6.28)
        sp = rng.uniform(0.6, 2.2)
        col = rng.choice([WHITE, WHITE, SILVER, (255, 240, 200), (190, 230, 255)])
        stars.append((x, y, r, b, ph, sp, col))
    return stars


def draw_stars(base, stars, t, overlay=None):
    """Twinkling stars onto an RGB image (in place via overlay)."""
    ov = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for (x, y, r, b, ph, sp, col) in stars:
        a = b * (0.55 + 0.45 * math.sin(t * sp + ph))
        a = max(0.05, min(1.0, a))
        d.ellipse([x - r, y - r, x + r, y + r],
                  fill=col + (int(255 * a),))
        if r >= 1.8:
            d.line([x - r * 3, y, x + r * 3, y], fill=col + (int(90 * a),), width=1)
            d.line([x, y - r * 3, x, y + r * 3], fill=col + (int(90 * a),), width=1)
    out = Image.alpha_composite(base.convert("RGBA"), ov)
    return out


def glow_sprite(size, color, power=1.0):
    """Soft radial glow sprite (RGBA) of the given colour."""
    s = max(8, size)
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    cx = cy = s / 2.0
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / (s / 2.0)
    fall = np.clip(1.0 - d, 0, 1) ** 2.2 * power
    arr = np.zeros((s, s, 4), np.uint8)
    for ch in range(3):
        arr[:, :, ch] = color[ch]
    arr[:, :, 3] = (fall * 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def paste_glow(base, cx, cy, size, color, power=1.0):
    spr = glow_sprite(size, color, power)
    base.alpha_composite(spr, (int(cx - size / 2), int(cy - size / 2)))
    return base


def soft_overlay(base, draw_fn, blur=6):
    """Draw translucent shapes on a layer, blur, composite over base."""
    ov = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(ov))
    if blur:
        ov = ov.filter(ImageFilter.GaussianBlur(blur))
    base.alpha_composite(ov)
    return base


def draw_text_spaced(base, cx, y, text, font, fill, spacing=6, glow=None):
    """Centre-spaced caps text; optional soft glow behind it."""
    widths = []
    total = 0
    for ch in text:
        w = font.getlength(ch)
        widths.append(w)
        total += w
    total += spacing * (len(text) - 1)
    x = cx - total / 2
    if glow is not None:
        tmp = Image.new("RGBA", base.size, (0, 0, 0, 0))
        td = ImageDraw.Draw(tmp)
        xx = x
        for ch, w in zip(text, widths):
            td.text((xx, y), ch, font=font, fill=glow + (255,))
            xx += w + spacing
        tmp = tmp.filter(ImageFilter.GaussianBlur(5))
        base.alpha_composite(tmp)
    d = ImageDraw.Draw(base)
    xx = x
    for ch, w in zip(text, widths):
        d.text((xx, y), ch, font=font, fill=fill + (255,))
        xx += w + spacing
    return base


# ---- drawing primitives --------------------------------------------------

def draw_traveller(base, x, y, s, pose="back", walk=0.0, arm="down",
                   rim=CYAN, flip=False):
    """Hooded traveller silhouette. (x, y) = feet position, s = height px.
    Poses: back / front / side / raise. Cloak is near-black indigo with a
    neon rim-light edge so the figure reads on dark skies."""
    d = ImageDraw.Draw(base)
    sgn = -1 if flip else 1
    cloak = (13, 8, 30)
    rim_l = rim
    # cloak body: shoulders -> wavy hem
    hem = 0.30 * s
    top_y = y - s
    sh_y = y - s * 0.86
    sh_w = 0.16 * s
    pts = [(x - sh_w, sh_y), (x + sh_w, sh_y),
           (x + hem * 0.62, y - 0.06 * s),
           (x + hem * 0.30, y - 0.02 * s + math.sin(walk * 6.28) * 2),
           (x, y),
           (x - hem * 0.30, y - 0.02 * s - math.sin(walk * 6.28) * 2),
           (x - hem * 0.62, y - 0.06 * s)]
    d.polygon(pts, fill=cloak + (255,))
    # walking legs (side pose)
    if pose == "side":
        lo = 0.10 * s * math.sin(walk * 6.28)
        d.polygon([(x - 0.05 * s, y - 0.28 * s), (x + 0.02 * s + lo, y),
                   (x - 0.02 * s + lo, y)], fill=cloak + (255,))
        d.polygon([(x + 0.05 * s, y - 0.28 * s), (x + 0.02 * s - lo, y),
                   (x - 0.02 * s - lo, y)], fill=cloak + (255,))
    # rim light along the cloak edge facing the light
    edge_x = x + sgn * sh_w
    d.line([(edge_x, sh_y), (x + sgn * hem * 0.62, y - 0.06 * s)],
           fill=rim_l + (220,), width=max(2, int(s * 0.012)))
    # hood
    hx, hy = x, y - s * 0.92
    hr = 0.115 * s
    d.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=cloak + (255,))
    d.polygon([(hx - hr * 0.9, hy - hr * 0.1), (hx + hr * 0.9, hy - hr * 0.1),
               (hx + sgn * hr * 0.25, hy - hr * 1.75)], fill=cloak + (255,))
    # face void + eyes (front pose), or dark hood opening (back/side)
    if pose in ("front", "raise"):
        d.ellipse([hx - hr * 0.55, hy - hr * 0.45, hx + hr * 0.55, hy + hr * 0.5],
                  fill=(2, 1, 8, 255))
        for ex in (-0.22, 0.22):
            paste_glow(base, hx + ex * hr, hy + hr * 0.05, int(hr * 0.9),
                       CYAN, 0.9)
            d.ellipse([hx + ex * hr - 2, hy - 2, hx + ex * hr + 2, hy + 2],
                      fill=(190, 250, 255, 255))
        # forehead sigil
        d.ellipse([hx - 3, hy - hr * 0.62, hx + 3, hy - hr * 0.62 + 6],
                  fill=GOLD + (255,))
    else:
        d.ellipse([hx - hr * 0.5, hy - hr * 0.35, hx + hr * 0.5, hy + hr * 0.45],
                  fill=(3, 2, 10, 255))
        d.arc([hx - hr * 0.7, hy - hr * 0.6, hx + hr * 0.7, hy + hr * 0.7],
              200, 340, fill=rim_l + (160,), width=2)
    # staff: held at the side, or raised
    sx = x + sgn * 0.20 * s
    if arm == "raise":
        top = (x + sgn * 0.30 * s, y - s * 1.28)
        bot = (sx, y - s * 0.55)
        d.line([bot, top], fill=(30, 20, 55, 255), width=max(3, int(s * 0.02)))
        paste_glow(base, top[0], top[1], int(s * 0.55), GOLD, 1.0)
        paste_glow(base, top[0], top[1], int(s * 0.28), WHITE, 1.0)
        d.ellipse([top[0] - s * 0.035, top[1] - s * 0.035,
                   top[0] + s * 0.035, top[1] + s * 0.035],
                  fill=(255, 240, 200, 255))
    else:
        top = (sx, y - s * 1.02)
        bot = (sx, y - s * 0.05)
        d.line([bot, top], fill=(30, 20, 55, 255), width=max(3, int(s * 0.02)))
        paste_glow(base, top[0], top[1], int(s * 0.42), CYAN, 0.9)
        d.ellipse([top[0] - s * 0.03, top[1] - s * 0.03,
                   top[0] + s * 0.03, top[1] + s * 0.03],
                  fill=(150, 240, 255, 255))
    return base


def draw_planet(base, cx, cy, r, seed=1, ring=True, hue=None):
    """Banded planet with a tilted ring."""
    rng = random.Random(seed)
    hue = hue or [(255, 120, 90), (255, 190, 120), (150, 80, 160), (90, 60, 140)]
    ov = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    # disc: horizontal bands clipped to circle
    for i in range(-10, 11):
        yy = cy + i * r / 10.0
        half = math.sqrt(max(0.0, r * r - (i * r / 10.0) ** 2))
        col = hue[(i + 10) % len(hue)]
        d.line([(cx - half, yy), (cx + half, yy)], fill=col + (255,),
               width=max(2, int(r / 9)))
    ov = ov.filter(ImageFilter.GaussianBlur(2))
    mask = Image.new("L", base.size, 0)
    md = ImageDraw.Draw(mask)
    md.ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    base.paste(Image.composite(ov.convert("RGB"), base.convert("RGB"), mask)
               .convert("RGBA"), (0, 0), mask)
    # terminator shadow
    sh = Image.new("RGBA", base.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(6, 4, 18, 110))
    sh = sh.filter(ImageFilter.GaussianBlur(8))
    base.alpha_composite(sh, (0, 0))
    if ring:
        d2 = ImageDraw.Draw(base)
        for k, (rr, alpha, wd) in enumerate([(r * 1.75, 200, 7), (r * 1.55, 140, 4),
                                             (r * 1.9, 90, 3)]):
            d2.ellipse([cx - rr, cy - rr * 0.30, cx + rr, cy + rr * 0.30],
                       outline=(255, 210, 160, alpha), width=wd)
    return base


def draw_crystal(base, x, y, w, h, color, glow_color=None, tilt=0.0):
    """Faceted neon crystal rising from (x, y) base point."""
    glow_color = glow_color or color
    paste_glow(base, x, y - h * 0.45, int(h * 1.1), glow_color, 0.55)
    d = ImageDraw.Draw(base)
    tx = x + tilt * h * 0.25
    pts = [(x - w / 2, y), (x - w * 0.18, y - h * 0.55), (tx, y - h),
           (x + w * 0.22, y - h * 0.5), (x + w / 2, y)]
    d.polygon(pts, fill=lerp(color, (10, 10, 30), 0.25) + (255,))
    d.polygon([(x - w * 0.18, y - h * 0.55), (tx, y - h),
               (x + w * 0.22, y - h * 0.5), (x, y - h * 0.28)],
              fill=color + (255,))
    d.line([(tx, y - h), (x, y)], fill=(255, 255, 255, 170), width=2)
    d.line([(x - w / 2, y), (tx, y - h)], fill=(255, 255, 255, 110), width=1)
    return base


def draw_sigil(base, cx, cy, r, rot, color=GOLD):
    """Rotating runic circle: rings, ticks, inner star."""
    d = ImageDraw.Draw(base)
    paste_glow(base, cx, cy, int(r * 2.6), color, 0.7)
    for rr, wd, al in [(r, 5, 255), (r * 0.82, 3, 200), (r * 0.55, 3, 200)]:
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr],
                  outline=color + (al,), width=wd)
    for k in range(24):
        a = rot + k * math.pi / 12
        x0 = cx + math.cos(a) * r * 0.86
        y0 = cy + math.sin(a) * r * 0.86
        x1 = cx + math.cos(a) * r * 0.98
        y1 = cy + math.sin(a) * r * 0.98
        ln = 12 if k % 3 == 0 else 6
        d.line([(x0, y0), (x1, y1)], fill=color + (230,), width=3)
        if k % 3 == 0:
            rx, ry = cx + math.cos(a) * r * 0.68, cy + math.sin(a) * r * 0.68
            d.rectangle([rx - 4, ry - 4, rx + 4, ry + 4],
                        outline=color + (220,), width=2)
    # inner star
    pts = []
    for k in range(10):
        rr = r * 0.45 if k % 2 == 0 else r * 0.18
        a = rot * 1.6 + k * math.pi / 5 - math.pi / 2
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    d.polygon(pts, outline=(255, 240, 200, 255), width=3)
    d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=WHITE + (255,))
    return base


def draw_aurora(base, t, seed=3, colors=(GREEN, TEAL, LILAC, MAGENTA)):
    """Slow ribbons of aurora across the upper sky."""
    rng = random.Random(seed)
    bands = []
    for b in range(4):
        amp = rng.uniform(26, 60)
        wl = rng.uniform(0.004, 0.009)
        ph = rng.uniform(0, 6.28)
        yb = rng.uniform(120, 420)
        bands.append((amp, wl, ph, yb, colors[b % len(colors)]))
    def fn(d):
        for (amp, wl, ph, yb, col) in bands:
            pts_top, pts_bot = [], []
            for x in range(0, BW + 20, 20):
                yy = yb + amp * math.sin(x * wl * 6.28 + ph + t * 0.35)
                pts_top.append((x, yy))
                pts_bot.append((x, yy + 46))
            d.polygon(pts_top + pts_bot[::-1], fill=col + (110,))
    soft_overlay(base, fn, blur=14)
    return base


def draw_chrome_city(base, cx, cy, scale, t):
    """Floating chrome spires on a rock island, neon windows."""
    rng = random.Random(11)
    d = ImageDraw.Draw(base)
    # island rock
    paste_glow(base, cx, cy + 60 * scale, int(320 * scale), MAGENTA, 0.5)
    d.polygon([(cx - 190 * scale, cy), (cx + 190 * scale, cy),
               (cx + 110 * scale, cy + 150 * scale),
               (cx - 60 * scale, cy + 170 * scale)],
              fill=(24, 14, 44, 255))
    d.polygon([(cx - 190 * scale, cy), (cx + 190 * scale, cy),
               (cx + 110 * scale, cy + 150 * scale),
               (cx - 60 * scale, cy + 170 * scale)],
              outline=(120, 90, 160, 160))
    # spires
    for k in range(9):
        sx = cx + (k - 4) * 42 * scale + rng.uniform(-8, 8)
        sw = rng.uniform(16, 30) * scale
        sh = rng.uniform(90, 260) * scale
        top = cy - sh
        pts = [(sx - sw / 2, cy), (sx - sw * 0.28, top + sh * 0.3),
               (sx, top), (sx + sw * 0.28, top + sh * 0.3), (sx + sw / 2, cy)]
        d.polygon(pts, fill=(168, 178, 198, 255))
        d.polygon([(sx, top), (sx + sw * 0.28, top + sh * 0.3),
                   (sx + sw / 2, cy), (sx, cy)],
                  fill=(110, 118, 140, 255))
        d.line([(sx - sw * 0.28, top + sh * 0.3), (sx, top)],
               fill=(255, 255, 255, 200), width=2)
        # neon windows
        for wy in range(int(top + sh * 0.35), int(cy - 8), int(14 * scale)):
            if rng.random() < 0.55:
                wc = rng.choice([CYAN, MAGENTA, GOLD])
                d.rectangle([sx - 2, wy, sx + 2, wy + 5], fill=wc + (230,))
    # slow blinking beacon on tallest spire
    bx, by = cx, cy - 250 * scale
    a = 0.5 + 0.5 * math.sin(t * 3.0)
    paste_glow(base, bx, by, int(60 * scale * (0.7 + a)), PINK, 0.8)
    return base


def draw_starbeing(base, cx, cy, s, t):
    """Luminous moth-like starbeing: glowing wings, small body, sparkles."""
    flap = 0.75 + 0.25 * math.sin(t * 2.2)
    d = ImageDraw.Draw(base)
    paste_glow(base, cx, cy, int(s * 1.6), LILAC, 0.8)
    paste_glow(base, cx, cy, int(s * 0.9), WHITE, 0.7)
    for side in (-1, 1):
        w = s * 0.62
        h = s * 0.5 * flap
        # upper wing
        d.ellipse([cx + side * 6 - (w if side < 0 else 0), cy - h,
                   cx + side * 6 + (0 if side < 0 else w), cy + h * 0.25],
                  fill=(216, 170, 255, 200))
        d.ellipse([cx + side * 6 - (w * 0.8 if side < 0 else 0),
                   cy - h * 0.8,
                   cx + side * 6 + (0 if side < 0 else w * 0.8),
                   cy + h * 0.2],
                  outline=(255, 255, 255, 220), width=2)
        # lower wing
        w2, h2 = s * 0.42, s * 0.3 * flap
        d.ellipse([cx + side * 4 - (w2 if side < 0 else 0), cy + h * 0.1,
                   cx + side * 4 + (0 if side < 0 else w2), cy + h * 0.1 + h2],
                  fill=(150, 220, 255, 190))
    # body
    d.ellipse([cx - s * 0.06, cy - s * 0.22, cx + s * 0.06, cy + s * 0.22],
              fill=(255, 245, 220, 255))
    # antennae
    for side in (-1, 1):
        d.arc([cx + side * s * 0.3 - s * 0.2, cy - s * 0.55,
               cx + side * s * 0.3 + s * 0.2, cy - s * 0.1],
              200 if side < 0 else 340, 340 if side < 0 else 160,
              fill=(255, 255, 255, 200), width=2)
    # sparkles
    rng = random.Random(7)
    for _ in range(14):
        sx = cx + rng.uniform(-s, s)
        sy = cy + rng.uniform(-s * 0.8, s * 0.8)
        r = rng.uniform(1.5, 3.5)
        a = 0.4 + 0.6 * abs(math.sin(t * 2 + sx))
        d.ellipse([sx - r, sy - r, sx + r, sy + r],
                  fill=(255, 255, 255, int(255 * a)))
    return base


# ---- shots ----------------------------------------------------------------
# Each shot is 7.5 s; the sheet samples its middle frame, so every shot is
# composed to be complete at p = 0.5. The traveller returns in every shot.

def shot_backgrounds():
    bgs = []
    # 1 — opening: giant ringed planet over a neon horizon, traveller below
    bgs.append(nebula(101, [(290, 180, 260, (90, 30, 120), 0.9),
                             (120, 420, 200, (200, 40, 110), 0.55),
                             (480, 700, 240, (40, 90, 180), 0.6),
                             (290, 880, 300, (160, 40, 90), 0.7)]))
    # 2 — crystal desert under twin moons
    bgs.append(nebula(202, [(120, 200, 220, (30, 60, 140), 0.8),
                             (470, 320, 200, (180, 50, 130), 0.6),
                             (290, 820, 320, (60, 20, 110), 0.7)]))
    # 3 — close-up: dark violet void with bokeh stars
    bgs.append(nebula(303, [(290, 500, 330, (70, 25, 130), 0.9),
                             (90, 180, 180, (200, 60, 120), 0.5),
                             (500, 850, 200, (40, 120, 160), 0.5)]))
    # 4 — sigil portal: gold dawn sky
    bgs.append(nebula(404, [(290, 420, 300, (150, 90, 30), 0.8),
                             (100, 150, 200, (120, 40, 140), 0.6),
                             (490, 800, 240, (40, 90, 170), 0.6)]))
    # 5 — chrome sky-city in a magenta nebula
    bgs.append(nebula(505, [(290, 260, 280, (140, 40, 120), 0.9),
                             (80, 700, 220, (40, 80, 170), 0.6),
                             (500, 120, 180, (220, 90, 60), 0.5)]))
    # 6 — aurora bridge: deep teal night
    bgs.append(nebula(606, [(290, 300, 300, (20, 70, 110), 0.8),
                             (120, 800, 240, (90, 30, 130), 0.6),
                             (480, 180, 200, (30, 120, 90), 0.5)]))
    # 7 — starbeing meeting: lilac starfield
    bgs.append(nebula(707, [(290, 420, 320, (110, 60, 160), 0.9),
                             (90, 160, 190, (220, 80, 140), 0.5),
                             (500, 850, 210, (50, 110, 180), 0.5)]))
    # 8 — finale bookend: eclipsed planet, dawn gold
    bgs.append(nebula(808, [(290, 260, 280, (60, 25, 110), 0.9),
                             (120, 700, 240, (200, 110, 40), 0.55),
                             (480, 500, 220, (200, 50, 110), 0.6),
                             (290, 920, 300, (170, 90, 30), 0.7)]))
    return bgs


def ground(base, y, color=(16, 10, 34), glow=None):
    d = ImageDraw.Draw(base)
    d.rectangle([0, y, BW, BH], fill=color + (255,))
    if glow:
        paste_glow(base, BW / 2, y, 420, glow, 0.35)
    return base


def horizon_glow(base, y, color, width=520):
    paste_glow(base, BW / 2, y, width, color, 0.6)
    return base


def shoot(i, p, t, bg, stars):
    """Render one frame of shot i at progress p (0..1), time t seconds."""
    img = bg.copy().convert("RGBA")
    img = draw_stars(img, stars, t)
    d = ImageDraw.Draw(img)
    if i == 0:
        # opening: ringed planet rising, traveller from behind, staff glowing
        draw_planet(img, 300, 330, 150, seed=5)
        horizon_glow(img, 700, MAGENTA)
        ground(img, 700, glow=MAGENTA)
        bob = math.sin(t * 1.4) * 3
        draw_traveller(img, 290, 870 + bob, 330, pose="back", rim=MAGENTA)
        f = ImageFont.truetype(FONT_BOLD, 44)
        draw_text_spaced(img, BW / 2, 880, "ASTRAL AGE", f, (255, 226, 160),
                         spacing=10, glow=(255, 120, 80))
    elif i == 1:
        # crystal desert: traveller walks past glowing crystals, twin moons
        paste_glow(img, 120, 180, 130, SILVER, 0.8)
        d.ellipse([105, 165, 135, 195], fill=(235, 240, 250, 255))
        paste_glow(img, 440, 230, 90, GOLD, 0.7)
        d.ellipse([428, 218, 452, 242], fill=(255, 225, 160, 255))
        ground(img, 640, glow=CYAN)
        for (cx, w, h, col, tilt) in [(80, 70, 220, CYAN, -0.15),
                                      (180, 46, 140, TEAL, 0.1),
                                      (470, 84, 260, MAGENTA, 0.2),
                                      (540, 52, 150, PINK, -0.1)]:
            draw_crystal(img, cx, 660, w, h, col, tilt=tilt)
        wx = 90 + p * 360
        draw_traveller(img, wx, 700, 150, pose="side", walk=p * 4,
                       rim=CYAN, flip=False)
        # shooting star
        sx = 60 + p * 420
        sy = 120 + p * 130
        d.line([(sx, sy), (sx - 70, sy - 26)], fill=(255, 255, 255, 220), width=3)
        paste_glow(img, sx, sy, 40, WHITE, 0.9)
    elif i == 2:
        # close-up: hooded face, glowing eyes, forehead sigil, bokeh
        for k in range(10):
            rng = random.Random(50 + k)
            bx, by = rng.uniform(30, 550), rng.uniform(80, 950)
            br = rng.uniform(14, 42)
            paste_glow(img, bx, by, int(br * 2), rng.choice([PINK, CYAN, GOLD]),
                       0.35)
        draw_traveller(img, 290, 980, 560, pose="front", rim=LILAC)
        paste_glow(img, 290, 560, 260, CYAN, 0.25)
    elif i == 3:
        # sigil portal: traveller raises staff, runic circle opens
        ground(img, 720, glow=GOLD)
        draw_sigil(img, 290, 430, 165 + math.sin(t * 1.2) * 6, t * 0.55)
        draw_traveller(img, 290, 880, 260, pose="raise", arm="raise", rim=GOLD)
        # light rays from the portal
        def rays(dd):
            for k in range(12):
                a = -math.pi / 2 + (k - 5.5) * 0.16
                x1 = 290 + math.cos(a) * 900
                y1 = 430 + math.sin(a) * 900
                dd.line([(290, 430), (x1, y1)], fill=(255, 210, 120, 26), width=14)
        soft_overlay(img, rays, blur=10)
    elif i == 4:
        # chrome sky-city: floating spires, traveller on the edge
        draw_planet(img, 465, 140, 52, seed=8, ring=True)
        draw_chrome_city(img, 290, 640, 1.25, t)
        draw_traveller(img, 140, 655, 170, pose="back", rim=CYAN, flip=True)
        # drifting shuttle of light crossing lower sky
        sx = 80 + p * 420
        sy = 330 + math.sin(p * 6.28) * 18
        paste_glow(img, sx, sy, 70, CYAN, 0.8)
        d.ellipse([sx - 26, sy - 6, sx + 26, sy + 6], fill=(220, 245, 255, 255))
    elif i == 5:
        # aurora bridge: traveller crosses a crystal bridge under ribbons
        draw_aurora(img, t)
        # bridge: two converging crystal edges
        d.polygon([(90, 1020), (250, 700), (330, 700), (490, 1020)],
                  fill=(20, 14, 44, 255))
        d.line([(250, 700), (90, 1020)], fill=CYAN + (200,), width=3)
        d.line([(330, 700), (490, 1020)], fill=TEAL + (200,), width=3)
        for k in range(6):
            by = 730 + k * 48
            bx0 = 250 - (by - 700) * 0.53
            bx1 = 330 + (by - 700) * 0.53
            d.line([(bx0, by), (bx1, by)], fill=(120, 220, 255, 130), width=2)
        wx = 250 + p * 90
        draw_traveller(img, wx, 800 - p * 60, 140, pose="back",
                       walk=p * 4, rim=GREEN)
        # comet
        cx = 480 - p * 380
        cy = 140 + p * 160
        d.line([(cx, cy), (cx + 80, cy - 30)], fill=(255, 255, 255, 220), width=3)
        paste_glow(img, cx, cy, 46, WHITE, 0.9)
    elif i == 6:
        # starbeing: traveller reaches toward the luminous moth
        paste_glow(img, 300, 400, 420, LILAC, 0.4)
        draw_starbeing(img, 300, 400 + math.sin(t * 1.1) * 14, 150, t)
        draw_traveller(img, 290, 900, 240, pose="raise", arm="raise", rim=LILAC)
        # trail of sparkles between hand and being
        for k in range(8):
            fx = 290 + (300 - 290) * k / 8 + math.sin(t * 2 + k) * 8
            fy = 900 - 240 * 1.28 - (900 - 240 * 1.28 - 430) * k / 8
            r = 3 + (k % 3)
            d.ellipse([fx - r, fy - r, fx + r, fy + r],
                      fill=(255, 230, 170, 200))
    else:
        # finale bookend: same framing as the opening, star in hand
        draw_planet(img, 300, 330, 150, seed=5)
        # eclipse corona
        d.ellipse([300 - 168, 330 - 168, 300 + 168, 330 + 168],
                  outline=(255, 210, 130, 200), width=4)
        horizon_glow(img, 700, GOLD)
        ground(img, 700, glow=GOLD)
        bob = math.sin(t * 1.4) * 3
        draw_traveller(img, 290, 860 + bob, 300, pose="raise", arm="raise",
                       rim=GOLD)
        f = ImageFont.truetype(FONT_BOLD, 44)
        draw_text_spaced(img, BW / 2, 880, "ASTRAL AGE", f, (255, 226, 160),
                         spacing=10, glow=(255, 180, 80))
    # slow camera drift: crop the oversized canvas
    dx = int(20 * math.sin(t * 0.05 + i))
    dy = int(18 * math.cos(t * 0.04 + i * 1.7))
    return img.crop((20 + dx, 35 + dy, 20 + dx + W, 35 + dy + H)).convert("RGB")


# ---- audio ----------------------------------------------------------------

def synth_audio(path, dur=DUR, sr=44100):
    """80s New Age pad: slow chord pads + pentatonic plucks + soft wind."""
    n = int(dur * sr)
    t = np.arange(n) / sr
    out = np.zeros(n)
    chords = [  # (root midi, intervals) each 15 s: Am9, Fmaj7, Cmaj7, Gadd9
        ([57, 60, 64, 67, 71], 0, 15),
        ([53, 57, 60, 64], 15, 30),
        ([48, 52, 55, 59, 62], 30, 45),
        ([55, 59, 62, 66, 69], 45, 60),
    ]
    def midi(m):
        return 440.0 * 2 ** ((m - 69) / 12.0)
    for (notes, a, b) in chords:
        seg = slice(int(a * sr), int(b * sr))
        tt = t[seg]
        env = np.minimum(1, (tt - a) / 3.0) * np.minimum(1, (b - tt) / 4.0)
        env = np.clip(env, 0, 1) ** 1.5
        pad = np.zeros_like(tt)
        for m in notes:
            f = midi(m)
            for det in (-0.996, 1.0, 1.004):
                pad += np.sin(2 * np.pi * f * det * tt) * 0.30
                pad += np.sin(2 * np.pi * f * 2.0 * det * tt) * 0.05
        pad *= 0.30 * env * (0.85 + 0.15 * np.sin(2 * np.pi * 0.07 * tt))
        out[seg] += pad
    # pentatonic plucks every 0.5 s
    penta = [69, 72, 74, 76, 79, 81, 84, 86, 88]
    rng = random.Random(9)
    melody = [76, 79, 81, 84, 81, 79, 76, 74, 72, 76, 79, 84, 88, 84, 79, 76]
    for k in range(int(dur * 2)):
        st = k * 0.5
        m = melody[(k * 5 + 3) % len(melody)] if k % 4 == 0 else rng.choice(penta)
        f = midi(m)
        seg = slice(int(st * sr), min(n, int((st + 1.8) * sr)))
        tt = t[seg] - st
        env = np.exp(-tt * 2.2)
        pluck = (np.sin(2 * np.pi * f * tt)
                 + 0.4 * np.sin(2 * np.pi * f * 2 * tt)) * env * 0.16
        out[seg] += pluck
    # soft wind: smoothed noise
    rngn = np.random.default_rng(4)
    noise = rngn.normal(0, 1, n)
    k = np.ones(2048) / 2048
    wind = np.convolve(noise, k, mode="same") * 90
    wind *= 0.5 + 0.5 * np.sin(2 * np.pi * 0.03 * t)
    out += wind * 0.05
    # fade in/out, normalize, stereo with a gentle shimmer delay
    out *= np.clip(np.minimum(t / 2.0, (dur - t) / 3.0), 0, 1)
    peak = np.max(np.abs(out))
    out = out / peak * 0.85
    delay = int(0.012 * sr)
    right = np.concatenate([np.zeros(delay), out[:-delay]]) * 0.9 + out * 0.4
    stereo = np.stack([out, right], axis=1)
    pcm = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return path


# ---- main -----------------------------------------------------------------

def main():
    os.makedirs(FRAMES_DIR, exist_ok=True)
    bgs = shot_backgrounds()
    star_sets = [make_stars(1000 + i, 170) for i in range(SHOTS)]
    print(f"rendering {NFRAMES} frames ...", flush=True)
    for f in range(NFRAMES):
        shot = min(SHOTS - 1, f // SHOT_LEN)
        p = (f % SHOT_LEN) / SHOT_LEN
        t = f / FPS
        img = shoot(shot, p, t, bgs[shot], star_sets[shot])
        img.save(os.path.join(FRAMES_DIR, f"f{f:04d}.png"))
        if f % 150 == 0:
            print(f"  frame {f}/{NFRAMES}", flush=True)
    print("synthesizing audio ...", flush=True)
    audio = os.path.join(HERE, "audio.wav")
    synth_audio(audio)
    video = os.path.join(HERE, "video.mp4")
    cmd = ["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS),
           "-i", os.path.join(FRAMES_DIR, "f%04d.png"),
           "-i", audio,
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
           "-preset", "medium",
           "-c:a", "aac", "-b:a", "128k", "-t", str(DUR),
           "-movflags", "+faststart", video]
    subprocess.run(cmd, check=True)
    print("wrote", video, flush=True)


if __name__ == "__main__":
    main()
