#!/usr/bin/env python3
"""Build the README's images in the markusweldon.com style.

Writes, under images/:
  header.svg                  the hero: name, typing terminal, tagline,
                              location, starfield, treeline and neon grid
  card-<repo>.svg             the Featured Work project cards
  btn-<name>.svg              the pill buttons (contact links, OWASP CTA)
  synthwave-divider*.svg      the section dividers (dark and light)

Colours and fonts are the site's design tokens (personal-site:
src/app/globals.css and components). All text is drawn as SVG paths,
because GitHub shows README SVGs as images and an image cannot load web
fonts; outlining keeps every image identical for every visitor.

Usage:
    pip install fonttools brotli
    npm pack @fontsource/orbitron@5.0.19 geist@1.3.1
    (extract both tarballs into one folder, then)
    python3 .github/scripts/build_images.py <folder-with-the-extracted-packages> [site-hero-folder]

With a second folder (markusweldon.com's public/hero), also writes the
site hero's horizon strips: the same skyline, Mt Hood and Silicon Forest.
"""

import base64
import math
import random
import re
import sys
from html import escape
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[2]
IMAGES = ROOT / "images"

# ── markusweldon.com design tokens ─────────────────────────────────────────
BG = "#0d0015"
SURFACE = "#130022"
PINK = "#f92aad"
CYAN = "#36f9f6"
PURPLE = "#b01fff"
VIOLET = "#7b2fff"
LAVENDER = "#c792ea"
TEXT = "#f0e6ff"
TEXT_2 = "#a78bca"
PROMPT_COL = "#7b5ea7"

# Lucide icons (ISC licence), 24x24, stroked. The site uses the same set.
ICONS = {
    "github": '<path d="M15 22v-4a4.8 4.8 0 0 0-1-3.5c3 0 6-2 6-5.5.08-1.25-.27-2.48-1-3.5.28-1.15.28-2.35 0-3.5 0 0-1 0-3 1.5-2.64-.5-5.36-.5-8 0C6 2 5 2 5 2c-.3 1.15-.3 2.35 0 3.5A5.403 5.403 0 0 0 4 9c0 3.5 3 5.5 6 5.5-.39.49-.68 1.05-.85 1.65-.17.6-.22 1.23-.15 1.85v4"/><path d="M9 18c-4.51 2-5-2-7-2"/>',
    "linkedin": '<path d="M16 8a6 6 0 0 1 6 6v7h-4v-7a2 2 0 0 0-2-2 2 2 0 0 0-2 2v7h-4v-7a6 6 0 0 1 6-6z"/><rect width="4" height="12" x="2" y="9"/><circle cx="4" cy="4" r="2"/>',
    "globe": '<circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"/><path d="M2 12h20"/>',
    "arrow-right": '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>',
    "arrow-up-right": '<path d="M7 7h10v10"/><path d="M7 17 17 7"/>',
    "map-pin": '<path d="M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0"/><circle cx="12" cy="10" r="3"/>',
    "play": '<polygon points="6 3 20 12 6 21 6 3"/>',
    "shield": '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/>',
    "code": '<polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/>',
    "building-2": '<path d="M6 22V4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v18Z"/><path d="M6 12H4a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2h2"/><path d="M18 9h2a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-2"/><path d="M10 6h4"/><path d="M10 10h4"/><path d="M10 14h4"/><path d="M10 18h4"/>',
}


def fmt(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".")


def icon(name: str, x: float, y: float, size: float, colour: str, width: float = 2) -> str:
    s = size / 24
    return (f'<g transform="translate({fmt(x)} {fmt(y)}) scale({s:.4f})" fill="none" stroke="{colour}" '
            f'stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</g>')


class Font:
    def __init__(self, path: Path):
        self.font = TTFont(path)
        self.glyphs = self.font.getGlyphSet()
        self.cmap = self.font.getBestCmap()
        self.upm = self.font["head"].unitsPerEm

    def advance(self, char: str, size: float) -> float:
        return self.glyphs[self.cmap[ord(char)]].width * size / self.upm

    def width(self, text: str, size: float, tracking: float = 0.0) -> float:
        return sum(self.advance(c, size) + tracking for c in text) - tracking

    def path(self, text: str, size: float, x: float, baseline: float,
             tracking: float = 0.0) -> tuple[str, float]:
        """Outline `text` starting at x; return (path data, advance width)."""
        scale = size / self.upm
        pen = SVGPathPen(self.glyphs, ntos=fmt)
        start = x
        for char in text:
            name = self.cmap[ord(char)]
            self.glyphs[name].draw(TransformPen(pen, (scale, 0, 0, -scale, x, baseline)))
            x += self.glyphs[name].width * scale + tracking
        return pen.getCommands(), x - tracking - start

    def wrap(self, text: str, size: float, max_width: float) -> list[str]:
        lines, line = [], ""
        for word in text.split():
            trial = f"{line} {word}".strip()
            if line and self.width(trial, size) > max_width:
                lines.append(line)
                line = word
            else:
                line = trial
        return lines + [line]


class Fonts:
    def __init__(self, font_dir: Path):
        def load(filename: str) -> Font:
            hits = sorted(font_dir.rglob(filename))
            if not hits:
                sys.exit(f"Font not found: {filename} under {font_dir}")
            return Font(hits[0])
        self.display = load("orbitron-latin-900-normal.woff2")
        self.display_bold = load("orbitron-latin-700-normal.woff2")
        self.sans = load("Geist-Regular.woff2")
        self.sans_medium = load("Geist-Medium.woff2")
        self.sans_semibold = load("Geist-SemiBold.woff2")
        self.mono = load("GeistMono-Regular.woff2")
        self.mono_semibold = load("GeistMono-SemiBold.woff2")


def svg(width: float, height: float, body: str, title: str = "", margin: float = 0) -> str:
    """An SVG of the given size. `margin` adds clear space on every side, so
    images that wrap in the README sit the same distance apart whichever way
    they wrap (side by side on desktop, stacked on a phone)."""
    t = f"<title>{escape(title)}</title>\n" if title else ""
    m = margin
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{fmt(width + 2 * m)}" height="{fmt(height + 2 * m)}" '
            f'viewBox="{fmt(-m)} {fmt(-m)} {fmt(width + 2 * m)} {fmt(height + 2 * m)}">\n{t}{body}\n</svg>\n')


CARD_GAP = 6  # clear space around each project and Stack card


# ══ Header ═════════════════════════════════════════════════════════════════

NAME = ("MARKUS", "WELDON")
TAGLINE = "Helping enterprises adopt AI-assisted development securely."
LOCATION = ("Brit builder", "Lake Oswego, Oregon")
PROMPT = "~/markusweldon "
LINES = [
    "Principal Solutions Engineer",
    "Securing agentic AI development",
    "AppSec · Cloud · Cybersecurity",
    "Enterprise GTM · Technical pre-sales",
    "Ship faster with AI, securely",
]

HW, HH = 1000, 549
HORIZON = 443
LEFT = 56

# Site typewriter timing (Hero.tsx): 55 ms per typed character, 1.8 s hold,
# 32 ms per deleted character, cursor toggles every 530 ms.
TYPE_MS, HOLD_MS, DELETE_MS, BLINK_MS = 55, 1800, 32, 530


def inside(x: float, y: float, rects) -> bool:
    return any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in rects)


def stars(avoid=()) -> str:
    """The site's deterministic starfield (Hero.tsx STARS_REG / STARS_BRIGHT),
    leaving out any star that would land on the name or the text under it."""
    out = []
    for i in range(48):
        x, y = (i * 137.508) % 100, (i * 97.314) % 50
        size = 3 if i % 5 == 0 else 2 if i % 3 == 0 else 1.5
        op = 0.45 + ((i * 71) % 37) / 100
        dur, delay = 4 + (i % 9) * 0.4, (i * 0.47) % 5.5
        if inside(x * HW / 100, y * HORIZON / 100, avoid):
            continue
        out.append(f'<g opacity="{op:.2f}"><circle class="star" cx="{fmt(x * HW / 100)}" '
                   f'cy="{fmt(y * HORIZON / 100)}" r="{size / 2}" '
                   f'style="animation-duration:{dur:.1f}s;animation-delay:{delay:.1f}s"/></g>')
    for i in range(6):
        x, y = (i * 173.12 + 17) % 100, (i * 61.7 + 8) % 45
        size = 3.5 + (i % 3)
        op = 0.75 + ((i * 31) % 20) / 100
        dur, delay = 5 + (i % 4) * 0.7, (i * 1.3) % 4
        if inside(x * HW / 100, y * HORIZON / 100, avoid):
            continue
        out.append(f'<g opacity="{op:.2f}"><circle class="star" cx="{fmt(x * HW / 100)}" '
                   f'cy="{fmt(y * HORIZON / 100)}" r="{size / 2}" filter="url(#starGlow)" '
                   f'style="animation-duration:{dur:.1f}s;animation-delay:{delay:.1f}s"/></g>')
    return "\n".join(out)


HEADER_SKYLINE = True  # Portland and Mt Hood in neon, behind the pines
CITY = ["#36f9f6", "#ff6ec7", "#ffd6f5", "#b98cff"]  # lit window colours


def skyline(avoid=(), tallest: float = 120, spread: float = 0.24) -> str:
    """A neon city on the horizon, behind the pines, like the Stats card's
    calendar city seen from the street: dark violet towers with pink rims and
    lit windows, tallest near the sun glow on the right, a few cyan towers with
    beacons. No tower rises into the text above it."""
    rng = random.Random(1984)
    back, front = [], []

    def ceiling(x0, x1):
        # Keep clear of the text, with extra room past the ends of its lines.
        tops = [y1 + 16 for rx0, ry0, rx1, y1 in avoid if x0 < rx1 + 50 and x1 > rx0 - 10]
        return max(tops) if tops else 0

    def envelope(x):
        return 0.3 + 0.7 * math.exp(-((x / HW - 0.74) / spread) ** 2)

    # Back layer: wide, dim blocks for depth.
    x = -10
    while x < HW:
        w = rng.uniform(26, 50)
        h = tallest * 0.75 * envelope(x) * rng.uniform(0.5, 1.0)
        top = max(HORIZON - h, ceiling(x, x + w))
        if HORIZON - top > 6:
            back.append(f'<rect x="{fmt(x)}" y="{fmt(top)}" width="{fmt(w)}" height="{fmt(HORIZON - top)}"/>')
        x += w + rng.uniform(-6, 2)

    # Front layer: towers with rims and windows. The two tallest become cyan
    # "peak" towers with beacons, like the peak days in the Stats calendar.
    towers, x = [], -4
    while x < HW:
        w = rng.uniform(14, 30)
        h = tallest * envelope(x + w / 2) * rng.uniform(0.35, 1.0)
        top = max(HORIZON - h, ceiling(x, x + w))
        if HORIZON - top >= 10:
            towers.append((x, w, top, rng.random()))
        x += w + rng.uniform(1, 6)
    heroes = set(sorted(range(len(towers)), key=lambda i: towers[i][2])[:2])
    for i, (x, w, top, seed) in enumerate(towers):
        wrng = random.Random(seed)
        hero = i in heroes
        rim = CYAN if hero else PINK
        front.append(f'<rect x="{fmt(x)}" y="{fmt(top)}" width="{fmt(w)}" height="{fmt(HORIZON - top)}" fill="url(#cityFill)"/>'
                     f'<rect x="{fmt(x)}" y="{fmt(top)}" width="{fmt(w)}" height="1.2" fill="{rim}" fill-opacity="{0.9 if hero else 0.55}"/>')
        if hero:
            front.append(f'<rect x="{fmt(x + w / 2 - 0.5)}" y="{fmt(top - 12)}" width="1" height="12" fill="{CYAN}" fill-opacity="0.7"/>'
                         f'<circle cx="{fmt(x + w / 2)}" cy="{fmt(top - 13)}" r="1.8" fill="{CYAN}" filter="url(#starGlow)"/>')
        wy = top + 6
        while wy < HORIZON - 8:
            wx = x + 3.5
            while wx < x + w - 4:
                if wrng.random() < (0.42 if hero else 0.3):
                    col = CYAN if hero and wrng.random() < 0.7 else wrng.choice(CITY)
                    blink = ' class="wb" style="animation-delay:-%.1fs"' % wrng.uniform(0, 7) if wrng.random() < 0.06 else ""
                    front.append(f'<rect x="{fmt(wx)}" y="{fmt(wy)}" width="2.2" height="3" fill="{col}" fill-opacity="0.8"{blink}/>')
                wx += 5.5
            wy += 7
    return (f'<g fill="#1c0a33" opacity="0.7">{"".join(back)}</g>\n'
            f'<g>{"".join(front)}</g>')


def skyline_neon(avoid=(), tallest: float = 150, centre: float = 0.82, spread: float = 0.2) -> str:
    """An outrun-style city: one dark silhouette backlit by a pink haze, its
    whole rooftop line traced in a glowing pink-to-cyan neon line, with
    spires, stepped tops and antennas, and only a few lit window strips."""
    rng = random.Random(77)
    width = int(HW) + 1
    prof = [0.0] * width  # skyline height above the horizon at each x

    def ceiling(x0, x1):
        tops = [HORIZON - (y1 + 16) for rx0, ry0, rx1, y1 in avoid if x0 < rx1 + 50 and x1 > rx0 - 10]
        return min(tops) if tops else tallest * 2

    def envelope(x):
        return 0.12 + 0.88 * math.exp(-((x / HW - centre) / spread) ** 2)

    strips, antennas = [], []
    x = 0.0
    while x < HW:
        w = rng.uniform(12, 34)
        h = min(tallest * envelope(x + w / 2) * rng.uniform(0.45, 1.0), ceiling(x, x + w))
        if h < 4:
            x += w
            continue
        if h < 22:  # no stubby buildings: the city fades out instead
            x += w + rng.uniform(2, 8)
            continue
        kind = rng.random()
        for px in range(max(0, int(x)), min(width, int(x + w))):
            t = (px - x) / w
            hh = h
            if kind < 0.3 and h > tallest * 0.45:       # crown: two setbacks
                hh = h if 0.38 < t < 0.62 else h * 0.9 if 0.2 < t < 0.8 else h * 0.78
            elif kind < 0.55:                            # one setback
                hh = h if 0.25 < t < 0.75 else h * 0.84
            prof[px] = max(prof[px], hh)
        if h > tallest * 0.55 and rng.random() < 0.45:
            antennas.append((x + w * rng.uniform(0.3, 0.7), h))
        if h > tallest * 0.4 and rng.random() < 0.5:   # a lit strip up the face
            sx = x + w * rng.uniform(0.25, 0.75)
            strips.append((sx, h * rng.uniform(0.35, 0.8), rng.choice([CYAN, PINK, "#b98cff"])))
        x += w + rng.uniform(-4, 3)

    # Trace the rooftop line across the city, keeping only the corners.
    lit = [px for px in range(width) if prof[px] > 0]
    if not lit:
        return ""
    x0, x1 = lit[0], lit[-1] + 1
    pts = [(x0, HORIZON)]
    for px in range(x0, x1):
        y = HORIZON - prof[px]
        if pts[-1][1] != y:
            pts.append((px, pts[-1][1]))
            pts.append((px, y))
    pts.append((x1, pts[-1][1]))
    pts.append((x1, HORIZON))
    outline = " ".join(f"{fmt(px)},{fmt(py)}" for px, py in pts[1:-1])
    shape = "M" + " L".join(f"{fmt(px)},{fmt(py)}" for px, py in pts) + " Z"
    peak = max(range(width), key=lambda i: prof[i])

    parts = [
        f'<linearGradient id="cityNeon" gradientUnits="userSpaceOnUse" x1="{x0}" y1="0" x2="{x1}" y2="0">'
        f'<stop offset="0" stop-color="{PINK}" stop-opacity="0"/><stop offset="0.2" stop-color="{PINK}"/>'
        f'<stop offset="0.7" stop-color="#ff6ec7"/><stop offset="1" stop-color="{CYAN}"/></linearGradient>',
        f'<ellipse cx="{fmt(peak)}" cy="{HORIZON}" rx="{fmt(HW * 0.3)}" ry="{fmt(tallest * 1.1)}" fill="url(#cityHaze)" filter="url(#blur28)"/>',
        f'<path d="{shape}" fill="url(#citySil)"/>',
    ]
    for sx, sh, col in strips:
        parts.append(f'<rect x="{fmt(sx)}" y="{fmt(HORIZON - sh)}" width="1.4" height="{fmt(sh - 4)}" fill="{col}" '
                     f'fill-opacity="0.55" filter="url(#starGlow)"/>')
    for ax, ah in antennas:
        parts.append(f'<rect x="{fmt(ax - 0.5)}" y="{fmt(HORIZON - ah - 14)}" width="1" height="14" fill="#ff9de2" fill-opacity="0.8"/>'
                     f'<circle class="beacon" cx="{fmt(ax)}" cy="{fmt(HORIZON - ah - 15)}" r="1.6" fill="{PINK}" filter="url(#starGlow)"/>')
    parts.append(f'<polyline points="{outline}" fill="none" stroke="url(#cityNeon)" stroke-width="3" stroke-opacity="0.7" filter="url(#lineGlow)"/>')
    parts.append(f'<polyline points="{outline}" fill="none" stroke="url(#cityNeon)" stroke-width="1.3" stroke-linejoin="round"/>')
    return "\n".join(parts)


# Downtown Portland, left to right, in design units (Wells Fargo Center = 120
# tall): (x, width, height, shape, name).
PORTLAND = [
    (0, 12, 22, "rect", ""), (13, 10, 30, "rect", ""), (24, 13, 40, "rect", ""),
    (38, 11, 52, "spire", "Union Station"), (50, 14, 46, "rect", ""), (65, 16, 60, "rect", ""),
    (82, 19, 118, "chamfer", "Big Pink"), (102, 13, 70, "rect", ""), (116, 17, 92, "pill", "PacWest Center"),
    (134, 12, 64, "rect", ""), (147, 15, 110, "rect", "Park Avenue West"), (163, 12, 76, "rect", ""),
    (176, 16, 82, "rect", "Fox Tower"), (193, 17, 97, "pill", "1000 Broadway"), (211, 12, 68, "rect", ""),
    (224, 21, 120, "crown", "Wells Fargo Center"), (246, 14, 81, "rect", "Standard Insurance"),
    (261, 17, 112, "pyramid", "KOIN Center"), (279, 13, 58, "rect", ""), (293, 15, 44, "rect", ""),
    (309, 12, 34, "rect", ""), (322, 14, 24, "rect", ""),
]
# Mt Hood, unit half-width: broad shoulders, slightly concave flanks and a
# softened summit.
HOOD = [(-1, 0), (-0.76, 0.12), (-0.52, 0.3), (-0.34, 0.54), (-0.21, 0.79), (-0.14, 0.94),
        (-0.09, 1.0), (-0.03, 0.96), (0.06, 0.84), (0.17, 0.71), (0.28, 0.62), (0.36, 0.57),
        (0.43, 0.5), (0.56, 0.34), (0.76, 0.16), (1, 0)]
RIDGE = 38          # the far foothill ridge Hood stands on, in design units


# Mt Hood's place in the scene, in the same design units as PORTLAND: centred
# behind the right of downtown, its peak just under the tallest tower.
HOOD_AT, HOOD_HALF, HOOD_HIGH = 300, 118, 66      # broad and distant, behind the low east end of downtown
SCENE_W = 336                  # the scene's full width: downtown, with Hood behind it


def portland(x0: float, scale: float, hood_opacity: float = 0.6, hood_to_ground: bool = False,
             layer: str = "all") -> str:
    """Portland's skyline with Mt Hood behind it, in the outrun neon style:
    dark silhouettes backlit by a pink haze, the rooftops traced in a glowing
    pink-to-cyan line, and Hood's snowcap and outline in lavender. One scene,
    placed at x0 and scaled as a whole, so it looks the same everywhere."""
    hood_x, hood_w, hood_h = x0 + HOOD_AT * scale, HOOD_HALF * scale, HOOD_HIGH * scale
    hood_base = HORIZON - RIDGE * scale * 0.92          # Hood rises from the far ridge, not the street
    span = max(bx + bw for bx, bw, *_ in PORTLAND) * scale
    width = int(HW) + 2
    prof = [0.0] * width
    beacons, strips = [], []
    for bx, bw, bh, shape, name in PORTLAND:
        X, W, H = x0 + bx * scale, bw * scale, bh * scale
        for px in range(max(0, int(X)), min(width, int(X + W) + 1)):
            t = min(1.0, max(0.0, (px - X) / W))
            d = min(t, 1 - t) * W
            hh = H
            if shape == "chamfer":
                hh = H - max(0.0, 0.28 * W - d)
            elif shape == "pill":
                r = W / 2
                hh = H - r + math.sqrt(max(0.0, r * r - (px - X - r) ** 2))
            elif shape == "pyramid":
                base = H * 0.74
                hh = base + (H - base) * max(0.0, 1 - abs(t - 0.5) / 0.42)
            elif shape == "crown":
                hh = H + (6 * scale if 0.4 < t < 0.6 else 0) - (5 * scale if d < 0.12 * W else 0)
            elif shape == "setback":
                hh = H if 0.3 < t < 0.7 else H * 0.8
            elif shape == "spire":
                hh = H * 0.68 + H * 0.32 * max(0.0, 1 - abs(t - 0.5) / 0.22) if abs(t - 0.5) < 0.22 else H * 0.68
            prof[px] = max(prof[px], hh)
        if shape == "pyramid":
            beacons.append((X + W / 2, H + 12 * scale, PINK))
        if shape == "crown":
            beacons.append((X + W / 2, H + 6 * scale + 10 * scale, CYAN))
        if name == "Big Pink":
            strips.append((X + W * 0.5, H * 0.85, PINK))
        if name in ("Wells Fargo Center", "PacWest Center"):
            strips.append((X + W * 0.3, H * 0.7, CYAN))

    lit = [px for px in range(width) if prof[px] > 0]
    c0, c1 = lit[0], lit[-1]
    raw = [(c0, HORIZON)] + [(px, HORIZON - prof[px]) for px in range(c0, c1 + 1)] + [(c1, HORIZON)]
    pts = [raw[0]]
    for px, py in raw[1:]:
        if abs(py - pts[-1][1]) > 2.5 and px != pts[-1][0]:  # a wall: go straight up or down
            pts.append((px, pts[-1][1]))
        pts.append((px, py))
    simple = [pts[0]]
    for i in range(1, len(pts) - 1):  # drop points on a straight run
        (ax, ay), (bx, by), (cx, cy) = simple[-1], pts[i], pts[i + 1]
        if abs((bx - ax) * (cy - ay) - (by - ay) * (cx - ax)) > 0.6:
            simple.append(pts[i])
    simple.append(pts[-1])
    roof = " ".join(f"{fmt(px)},{fmt(py)}" for px, py in simple[1:-1])
    city = "M" + " L".join(f"{fmt(px)},{fmt(py)}" for px, py in simple) + " Z"

    profile = HOOD
    if hood_to_ground:
        # On the site Hood is solid in front of the sun, so its flanks carry on
        # at their own slope down to the horizon, like foothills, instead of
        # stopping at the base line (where the sun would show through).
        drop = (HORIZON - hood_base) / hood_h            # the base line to the ground, in v
        (lu0, lv0), (lu1, lv1) = HOOD[0], HOOD[1]
        (ru0, rv0), (ru1, rv1) = HOOD[-1], HOOD[-2]
        left = lu0 - drop * (lu1 - lu0) / (lv1 - lv0)
        right = ru0 + drop * (ru0 - ru1) / (rv1 - rv0)
        profile = [(left, -drop)] + HOOD + [(right, -drop)]
    hood = [(hood_x + u * hood_w, hood_base - v * hood_h) for u, v in profile]
    hood_d = "M" + " L".join(f"{fmt(x)},{fmt(y)}" for x, y in hood) + " Z"
    hood_line = " ".join(f"{fmt(x)},{fmt(y)}" for x, y in hood)
    # Snowcap: the top of the cone down to a ragged snowline.
    snow_v = 0.46
    def edge(v, side):
        seq = HOOD if side < 0 else HOOD[::-1]
        for (u1, v1), (u2, v2) in zip(seq, seq[1:]):
            if min(v1, v2) <= v <= max(v1, v2) and v1 != v2:
                return u1 + (u2 - u1) * (v - v1) / (v2 - v1)
        return 0
    left_u, right_u = edge(snow_v, -1), edge(snow_v, 1)
    top = [(u, v) for u, v in HOOD if v > snow_v]
    jag, n = [], 22
    rng_s = random.Random(11)
    for i in range(n + 1):
        u = right_u - (right_u - left_u) * i / n
        finger = 0.11 * rng_s.random() if i % 2 else 0.0      # snow running down a gully
        jag.append((u, snow_v - finger + (0.05 if not i % 2 else 0)))
    snow = [(left_u, snow_v)] + top + [(right_u, snow_v)] + jag[1:-1]
    snow_d = "M" + " L".join(f"{fmt(hood_x + u * hood_w)},{fmt(hood_base - v * hood_h)}" for u, v in snow) + " Z"

    # A dimmer row of towers behind downtown, for depth.
    rng = random.Random(503)
    back, bx = [], 4.0
    while bx < 330:
        bw = rng.uniform(10, 20)
        mid = bx + bw / 2
        env = 0.35 + 0.65 * math.exp(-((mid - 190) / 110) ** 2)
        bh = rng.uniform(0.55, 1.0) * 92 * env
        back.append(f'<rect x="{fmt(x0 + bx * scale)}" y="{fmt(HORIZON - bh * scale)}" width="{fmt(bw * scale)}" '
                    f'height="{fmt(bh * scale)}"/>')
        bx += bw + rng.uniform(1, 4)

    # Lit windows and the edges between buildings, so each tower reads.
    wins, edges = [], []
    wcols = [CYAN, PINK, "#c9b4ff", "#ffd6f5"]
    for bx, bw, bh, shape, name in PORTLAND:
        X, W, H = x0 + bx * scale, bw * scale, bh * scale
        edges.append(f"M{fmt(X)},{fmt(HORIZON)} V{fmt(HORIZON - H * 0.9)} M{fmt(X + W)},{fmt(HORIZON)} V{fmt(HORIZON - H * 0.9)}")
        top = HORIZON - H * (0.78 if shape in ("pill", "pyramid", "chamfer", "spire") else 0.9)
        gx, gy = 3.4 * scale, 4.6 * scale
        y = top + gy * 0.5
        while y < HORIZON - 3 * scale:
            xx = X + 2.0 * scale
            while xx < X + W - 2.4 * scale:
                if rng.random() < 0.38:
                    wins.append(f'<rect x="{fmt(xx)}" y="{fmt(y)}" width="{fmt(1.3 * scale)}" height="{fmt(1.8 * scale)}" '
                                f'fill="{rng.choice(wcols)}" fill-opacity="{rng.uniform(0.35, 0.8):.2f}"/>')
                xx += gx
            y += gy

    def ridge(amp, base_h, seed, step=4):
        r = random.Random(seed)
        waves = [(r.uniform(0.004, 0.02), r.uniform(0, 6.3), r.uniform(0.4, 1.0)) for _ in range(4)]
        pts = []
        for px in range(-4, int(HW) + 8, step):
            y = sum(a * math.sin(px * f + ph) for f, ph, a in waves) / 2.4
            pts.append((px, HORIZON - (base_h + amp * y) * scale))
        return pts
    far = ridge(5, RIDGE * 0.85, 3)
    near = ridge(6, RIDGE * 0.32, 9, 3)
    def shape(pts):
        return "M" + " L".join(f"{fmt(x)},{fmt(y)}" for x, y in pts) + f" L{fmt(HW + 8)},{HORIZON} L-4,{HORIZON} Z"
    def line(pts):
        return " ".join(f"{fmt(x)},{fmt(y)}" for x, y in pts)

    parts = [
        # Solid on the site, where the hills stand in front of the sun.
        f'<path d="{shape(far)}" fill="#24104a" opacity="{1 if hood_to_ground else 0.75}"/>',
        f'<polyline points="{line(far)}" fill="none" stroke="#9b7bff" stroke-opacity="0.35" stroke-width="0.8"/>',
        f'<linearGradient id="pdxNeon" gradientUnits="userSpaceOnUse" x1="{c0}" y1="0" x2="{c1}" y2="0">'
        f'<stop offset="0" stop-color="{PINK}" stop-opacity="0"/><stop offset="0.18" stop-color="{PINK}"/>'
        f'<stop offset="0.7" stop-color="#ff6ec7"/><stop offset="0.9" stop-color="{CYAN}"/>'
        f'<stop offset="1" stop-color="{CYAN}" stop-opacity="0"/></linearGradient>',
        # Hood: far behind, so fainter and hazier than the city.
        f'<ellipse cx="{fmt(hood_x)}" cy="{HORIZON}" rx="{fmt(hood_w * 1.3)}" ry="{fmt(hood_h * 1.2)}" fill="url(#cityHaze)" '
        f'filter="url(#blur28)" opacity="0.6"/>',
        f'<g opacity="{hood_opacity}">'
        f'<path d="{hood_d}" fill="url(#hoodFill)"/>'
        f'<path d="{snow_d}" fill="url(#hoodSnow)" opacity="0.8"/>'
        f'<polyline points="{hood_line}" fill="none" stroke="#b98cff" stroke-width="2" stroke-opacity="0.35" filter="url(#lineGlow)"/>'
        f'<polyline points="{hood_line}" fill="none" stroke="#d9c6ff" stroke-width="0.8" stroke-opacity="0.6" stroke-linejoin="round"/>'
        f'</g>',
        f'<path d="{shape(near)}" fill="#160830"/>',
        f'<polyline points="{line(near)}" fill="none" stroke="{PINK}" stroke-opacity="0.18" stroke-width="0.7"/>',
        f'<g fill="#1d0a36" opacity="0.85">{"".join(back)}</g>',
        f'<path d="{city}" fill="url(#citySil)"/>',
        f'<path d="{" ".join(edges)}" stroke="{PINK}" stroke-opacity="0.22" stroke-width="{fmt(0.7 * scale)}" fill="none"/>',
        f'<g>{"".join(wins)}</g>',
    ]
    for sx, sh, col in strips:
        parts.append(f'<rect x="{fmt(sx)}" y="{fmt(HORIZON - sh)}" width="1.4" height="{fmt(sh - 4)}" fill="{col}" '
                     f'fill-opacity="0.55" filter="url(#starGlow)"/>')
    for bx, bh, col in beacons:
        parts.append(f'<rect x="{fmt(bx - 0.5)}" y="{fmt(HORIZON - bh)}" width="1" height="{fmt(bh - (bh - 12 * scale) if col == PINK else 10 * scale)}" '
                     f'fill="{col}" fill-opacity="0.8"/>'
                     f'<circle class="beacon" cx="{fmt(bx)}" cy="{fmt(HORIZON - bh - 1)}" r="1.7" fill="{col}" filter="url(#starGlow)"/>')
    parts.append(f'<polyline points="{roof}" fill="none" stroke="url(#pdxNeon)" stroke-width="3" stroke-opacity="0.7" filter="url(#lineGlow)"/>')
    parts.append(f'<polyline points="{roof}" fill="none" stroke="url(#pdxNeon)" stroke-width="1.3" stroke-linejoin="round"/>')
    # Depth layers for markusweldon.com, which moves each at its own rate:
    # "far" is the far hills and Mt Hood, "city" the near hills and downtown.
    if layer == "far":
        parts = parts[0:2] + parts[3:5]
    elif layer == "city":
        parts = parts[2:3] + parts[5:]
    return "\n".join(parts)


HEADER_BRIDGE = False  # the Fremont Bridge in front of downtown; preview only


def fremont(x0: float, scale: float) -> str:
    """The Fremont Bridge in neon: a long, shallow tied steel arch over a
    flat deck, with vertical hangers, on two piers, spanning the front of
    the west side of downtown."""
    a, b = x0 - 8 * scale, x0 + 196 * scale           # arch ends
    deck = HORIZON - 15 * scale
    rise = 30 * scale
    n = 36
    def arch(t, lift=0.0):
        x = a + (b - a) * t
        return x, deck - (rise + lift) * 4 * t * (1 - t)
    top = [arch(i / n, 3.2) for i in range(n + 1)]     # the arch's upper and lower chords
    low = [arch(i / n) for i in range(n + 1)]
    def pl(pts):
        return " ".join(f"{fmt(x)},{fmt(y)}" for x, y in pts)
    hangers = " ".join(f"M{fmt(x)},{fmt(y)} V{fmt(deck)}" for x, y in low[2:-2:2])
    braces = " ".join(f"M{fmt(top[i][0])},{fmt(top[i][1])} L{fmt(low[i + 1][0])},{fmt(low[i + 1][1])}" for i in range(0, n, 2))
    approach = 34 * scale
    return (f'<g>'
            f'<rect x="{fmt(a - approach)}" y="{fmt(deck)}" width="{fmt(b - a + 2 * approach)}" height="{fmt(2.4 * scale)}" fill="#0d0015"/>'
            f'<path d="M{fmt(a)},{fmt(deck)} V{HORIZON} M{fmt(b)},{fmt(deck)} V{HORIZON}" stroke="#2a0f4d" stroke-width="{fmt(4 * scale)}"/>'
            f'<path d="{hangers}" stroke="{PINK}" stroke-opacity="0.85" stroke-width="{fmt(0.9 * scale)}" fill="none"/>'
            f'<path d="{braces}" stroke="{CYAN}" stroke-opacity="0.6" stroke-width="{fmt(0.7 * scale)}" fill="none"/>'
            f'<polyline points="{pl(top)}" fill="none" stroke="{CYAN}" stroke-width="{fmt(3 * scale)}" stroke-opacity="0.45" filter="url(#lineGlow)"/>'
            f'<polyline points="{pl(top)}" fill="none" stroke="{CYAN}" stroke-width="{fmt(1.1 * scale)}"/>'
            f'<polyline points="{pl(low)}" fill="none" stroke="{CYAN}" stroke-width="{fmt(0.8 * scale)}" stroke-opacity="0.8"/>'
            f'<line x1="{fmt(a - approach)}" y1="{fmt(deck)}" x2="{fmt(b + approach)}" y2="{fmt(deck)}" stroke="{PINK}" '
            f'stroke-width="{fmt(1.8 * scale)}" filter="url(#starGlow)"/>'
            f'</g>')


def tree_layer(count: int, seed: int, max_h: float, min_h: float, thin: bool = True):
    """Hero.tsx treeLayer(): pines thin out toward the centre (unless thin is
    False, for a strip far wider than the screen, where the centre is the
    city and the edges are off-screen)."""
    for i in range(count):
        # The jitter is in strip units, so a wide strip's trees don't clump.
        x = (i + 0.5) * (1200 / count) + (((i * seed) % 17) - 8) * 1200 / max(HW, 1200)
        centre = abs(x - 600) / 600 if thin else 0.75
        h = (min_h + ((i * seed * 7) % (max_h - min_h))) * (0.45 + 0.55 * centre)
        yield x * HW / 1200, h, h * 0.55


def pine(x: float, h: float, w: float, base: float) -> str:
    """A Douglas fir: a narrow spire over 6-9 jagged branch tiers whose tips
    droop, widening towards the base, on a short trunk. Seeded by position,
    so each tree is different but the same every build."""
    rng = random.Random(round(x * 7.3 + h))
    trunk = h * 0.1
    crown = h - trunk
    tiers = 6 + int(h // 18) if h > 20 else 5
    left, right = [], []
    for i in range(tiers):
        t = (i + 1) / tiers
        y_tip = base - trunk - crown * (1 - t) + crown * 0.02
        y_in = y_tip - crown / tiers * 0.55
        half = w / 2 * (0.12 + 0.88 * t ** 0.9)
        for side, pts in ((-1, left), (1, right)):
            j = rng.uniform(0.85, 1.12)
            pts.append((x + side * half * 0.42, y_in))
            pts.append((x + side * half * j, y_tip + rng.uniform(0, 1.2)))
            pts.append((x + side * half * j * 0.7, y_tip - 0.6))
    top = (x, base - h)
    tw = max(1.2, w * 0.07)
    pts = [top] + right + [(x + tw, base - trunk + 1), (x + tw, base), (x - tw, base), (x - tw, base - trunk + 1)] + left[::-1]
    return " ".join(f"{fmt(px)},{fmt(py)}" for px, py in pts)


def silicon_fir(x: float, h: float, w: float, base: float) -> tuple[str, str, list]:
    """A "Silicon Forest" fir drawn as a circuit board: a trunk trace with
    stacked boughs that leave it and droop down and out at 45 degrees, like a
    fir's branches, then run flat for a short stub to a solder pad. The pads
    trace the fir's triangle; a pad caps the top. Returns (traces, pads,
    boughs), boughs being (y where it leaves the trunk, its path from there)."""
    rng = random.Random(round(x * 7.3 + h))
    trunk = h * 0.1
    crown = h - trunk
    top = base - h
    tiers = max(3, min(8, int(h // 7)))
    traces = [f"M{fmt(x)},{fmt(base)} V{fmt(top + 1.4)}"]
    pads = [(x, top + 0.9, 1.25)]
    boughs = []
    for i in range(tiers):
        t = (i + 1) / tiers
        tip_y = top + crown * t                     # bough tips sit on the fir's outline
        reach = w / 2 * (0.18 + 0.82 * t)
        drop = min(reach * 0.55, crown / tiers * 1.1)
        for side in (-1, 1):
            r = reach * rng.uniform(0.9, 1.0)
            stub = min(2.2, r * 0.25)
            x1 = x + side * (r - stub)
            # Leaves the trunk higher up, droops at 45 degrees, then a flat stub.
            bough = f"L{fmt(x1)},{fmt(tip_y)} H{fmt(x + side * r)}"
            traces.append(f"M{fmt(x)},{fmt(tip_y - (r - stub))} {bough}")
            boughs.append((tip_y - (r - stub), bough))
            pads.append((x + side * r, tip_y, 0.85))
    return (" ".join(traces), "".join(f'<circle cx="{fmt(px)}" cy="{fmt(py)}" r="{r}"/>' for px, py, r in pads),
            boughs)


def treeline(avoid=(), clear=None, density: float = 1, thin: bool = True, cpu_near: float | None = None) -> str:
    """The Silicon Forest: circuit-trace firs along the horizon. Trees under
    the text are kept below it, and none stand in front of the city
    (clear = its x range)."""
    def keep(layer):
        for x, h, w in layer:
            if clear and clear[0] - w / 2 < x < clear[1] + w / 2:
                continue
            under = [y1 for x0, y0, x1, y1 in avoid if x0 - 10 < x < x1 + 10]
            if under:
                room = HORIZON - max(under) - 6
                if room < h:  # shrink to fit, keeping some variety in height
                    h = max(8.0, room * (0.68 + 0.32 * ((x * 0.618) % 1)))
                    w = h * 0.55
            yield x, h, w

    def layer(trees, colour, width, opacity, glow):
        paths, pads, firs = [], [], []
        for x, h, w in trees:
            p, d, _ = silicon_fir(x, h, w, HORIZON)
            paths.append(p)
            pads.append(d)
            firs.append(f'<polygon points="{pine(x, h, w * 1.05, HORIZON)}"/>')
        d = " ".join(paths)
        return (f'<g opacity="{opacity}">'
                f'<g fill="url(#treeFront)" opacity="0.55">{"".join(firs)}</g>'  # the fir's shape, faintly
                f'<path d="{d}" fill="none" stroke="{colour}" stroke-width="{width * 2.6}" stroke-opacity="0.35" '
                f'stroke-linecap="round" stroke-linejoin="round" filter="url(#{glow})"/>'
                f'<path d="{d}" fill="none" stroke="{colour}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"/>'
                f'<g fill="{BG}" stroke="{PINK}" stroke-width="{width * 0.9}">{"".join(pads)}</g></g>')

    back = list(keep(tree_layer(round(30 * density), 13, 56, 24, thin)))
    front = list(keep(tree_layer(round(22 * density), 29, 74, 30, thin)))
    out = [layer(back, PURPLE, 0.8, 0.55, "treeGlow"), layer(front, CYAN, 1.0, 0.9, "treeGlow")]

    # A ground bus wiring the front row together, one run each side of the city.
    bus_y = HORIZON - 2.5
    groups = [[x for x, _, _ in front if not clear or x < clear[0]],
              [x for x, _, _ in front if clear and x > clear[1]]]
    bus = []
    for xs in groups:
        if len(xs) > 1:
            bus.append(f'<line x1="{fmt(min(xs) - 6)}" y1="{fmt(bus_y)}" x2="{fmt(max(xs) + 6)}" y2="{fmt(bus_y)}"/>')
            bus += [f'<circle cx="{fmt(x)}" cy="{fmt(bus_y)}" r="0.9" fill="{CYAN}"/>' for x in xs]
    out.append(f'<g stroke="{CYAN}" stroke-width="0.7" stroke-opacity="0.55">{"".join(bus)}</g>')

    # Signals: short bright dashes that run up a trunk and out along a bough.
    rng = random.Random(42)
    sig = []
    for i, (x, h, w) in enumerate(front):
        if h < 10:                                  # every visible front-row tree carries a signal
            continue
        _, _, boughs = silicon_fir(x, h, w, HORIZON)
        y0, bough = rng.choice(boughs[len(boughs) // 2:])
        dur = rng.uniform(3.5, 6.0)
        sig.append(f'<path class="sig" d="M{fmt(x)},{fmt(bus_y)} V{fmt(y0)} {bough}" pathLength="100" '
                   f'style="animation-duration:{dur:.1f}s;animation-delay:-{rng.uniform(0, dur):.1f}s"/>')
    out.append(f'<g fill="none" stroke="#e9fdff" stroke-width="3.2" stroke-linecap="round" '
               f'filter="url(#starGlow)">{"".join(sig)}</g>')

    # One CPU at the foot of a tree: a nod to the Silicon Forest's fabs. A
    # square package with pins on all four sides, a die in the middle and a
    # pink pin-1 dot, wired to the tree's trunk.
    left_side = [t for t in front if t[1] > 22 and (not clear or t[0] < clear[0] - 10) and t[0] > 40]
    pick = left_side or [t for t in front if t[1] > 22 and t[0] > 40]
    if pick:
        # By default the middle of the trees left of the city; cpu_near picks
        # the one nearest that x instead (the site's wide strip is mostly
        # off-screen, so it asks for one close to the city).
        x, _, _ = (min(pick, key=lambda t: abs(t[0] - cpu_near)) if cpu_near is not None
                   else pick[len(pick) // 2])
        size = 13
        cx, cy = x - 9 - size, HORIZON - size - 3
        pins = []
        for i in range(4):
            o = 2.4 + i * 2.75
            pins += [f"M{fmt(cx + o)},{fmt(cy - 1.8)} v1.8", f"M{fmt(cx + o)},{fmt(cy + size)} v1.8",
                     f"M{fmt(cx - 1.8)},{fmt(cy + o)} h1.8", f"M{fmt(cx + size)},{fmt(cy + o)} h1.8"]
        out.append(f'<path d="{" ".join(pins)}" stroke="{CYAN}" stroke-width="0.8" fill="none"/>'
                   f'<rect x="{fmt(cx)}" y="{fmt(cy)}" width="{size}" height="{size}" rx="1" fill="#0a0414" '
                   f'stroke="{CYAN}" stroke-width="0.9" filter="url(#treeGlow)" opacity="0.6"/>'
                   f'<rect x="{fmt(cx)}" y="{fmt(cy)}" width="{size}" height="{size}" rx="1" fill="#0a0414" '
                   f'stroke="{CYAN}" stroke-width="0.9"/>'
                   f'<rect x="{fmt(cx + 3.5)}" y="{fmt(cy + 3.5)}" width="{size - 7}" height="{size - 7}" rx="0.5" '
                   f'fill="{PURPLE}" fill-opacity="0.35" stroke="{PINK}" stroke-width="0.6"/>'
                   f'<circle cx="{fmt(cx + 1.9)}" cy="{fmt(cy + 1.9)}" r="0.75" fill="{PINK}"/>'
                   f'<path d="M{fmt(cx + size + 1.8)},{fmt(cy + size / 2)} H{fmt(x)}" stroke="{CYAN}" '
                   f'stroke-width="0.7" fill="none"/>')
    return "\n".join(out)


HEADER_CAR = True  # a modern electric roadster driving into the grid, seen from behind


# render_roadster.py renders the car from the grid's eye height: where the car
# meets the ground, the horizon is EYE car-widths above it. Placing it the
# same way, on any floor, keeps the two in one perspective.
EYE = 0.7


def car_placement() -> dict:
    """Where the car meets the ground and how wide its rear is, as shares of
    the image (written by render_roadster.py)."""
    import json
    return json.loads((ROOT / ".github" / "scripts" / "assets" / "roadster.json").read_text())["rear"]


def car(cx: float, body: float) -> str:
    """The roadster from behind, rendered by render_roadster.py (the same 3D model
    the Stats card's calendar uses), embedded as WebP so it shows inside
    GitHub's image proxy. It carries its own contact shadow; body is its rear
    width in pixels, and it sits on the road at the depth that width implies."""
    import base64
    png = IMAGES / "roadster-rear.webp"
    data = base64.b64encode(png.read_bytes()).decode()
    from PIL import Image as _Image
    place = car_placement()
    width = body / place["width"]
    with _Image.open(png) as im:
        h = width * im.height / im.width
    ground = HORIZON + EYE * body
    return f"""<g transform="translate({fmt(cx)} {fmt(ground)})">
<g class="car"><image href="data:image/webp;base64,{data}" x="{fmt(-width / 2)}" y="{fmt(-h * place["contact"])}" width="{fmt(width)}" height="{fmt(h)}"/></g>
</g>"""


# The car holds its lane, perfectly still; the grid rushing past gives the speed.
CAR_CSS = ""


def grid() -> tuple[str, str]:
    """Cyan perspective floor; horizontal lines roll toward the viewer.
    The receding lines fan out across the whole width at the horizon (none
    stop short of the sides), and the rolling lines start right at the
    horizon, so there's no empty band beneath it.
    Down the middle runs a neon road under three car-widths wide: a darker
    surface between two glowing pink edges, crossed by the rolling lines."""
    parts = []
    reach = math.ceil(HW / 2 / 14) + 2      # enough receding lines to cover the horizon edge to edge
    for i in range(-reach, reach + 1):
        if abs(i) < 2:
            continue                        # the road takes the middle
        parts.append(f'<line x1="{fmt(HW / 2 + i * 14)}" y1="{HORIZON}" '
                     f'x2="{fmt(HW / 2 + i * 150)}" y2="{HH}"/>')
    # A line every 0.22 s. They're born at 1/40 of the floor's depth below the
    # horizon; 12 at a time keeps the same spacing and speed up close.
    lines, period, far = 12, 0.22, 40.0
    depth = HH - HORIZON
    frames = []
    for step in range(21):
        t = step / 20
        y = HORIZON + depth / far ** (1 - t)
        frames.append(f"{t * 100:.0f}%{{transform:translateY({y:.1f}px)}}")
    for k in range(lines):
        parts.append(f'<line class="h" x1="0" y1="0" x2="{HW}" y2="0" '
                     f'style="animation-delay:-{k * period:.2f}s"/>')
        y = HORIZON + depth / far ** (1 - (k + 0.5) / lines)
        parts.append(f'<line class="hs" x1="0" y1="{y:.1f}" x2="{HW}" y2="{y:.1f}"/>')
    # The road's edges sit ROAD receding-line spacings either side of the
    # centre, so where the car sits it is about 2.7 car widths wide.
    ROAD = 1.35
    l0, l1, r0, r1 = HW / 2 - 14 * ROAD, HW / 2 - 150 * ROAD, HW / 2 + 14 * ROAD, HW / 2 + 150 * ROAD
    parts.append(f'<defs><linearGradient id="roadFill" x1="0" y1="0" x2="0" y2="1">'
                 f'<stop offset="0" stop-color="{BG}" stop-opacity="0.35"/>'
                 f'<stop offset="1" stop-color="{BG}" stop-opacity="0.75"/></linearGradient>'
                 f'<filter id="roadGlow" x="-50%" y="-5%" width="200%" height="110%"><feGaussianBlur stdDeviation="3"/></filter></defs>')
    parts.append(f'<path d="M{fmt(l0)},{HORIZON} L{fmt(r0)},{HORIZON} L{fmt(r1)},{HH} L{fmt(l1)},{HH} Z" '
                 f'fill="url(#roadFill)" stroke="none"/>'
                 f'<path d="M{fmt(l0)},{HORIZON} L{fmt(l1)},{HH} M{fmt(r0)},{HORIZON} L{fmt(r1)},{HH}" '
                 f'stroke="{PINK}" stroke-width="5" stroke-opacity="0.3" filter="url(#roadGlow)" fill="none"/>'
                 f'<path d="M{fmt(l0)},{HORIZON} L{fmt(l1)},{HH} M{fmt(r0)},{HORIZON} L{fmt(r1)},{HH}" '
                 f'stroke="{PINK}" stroke-width="1.4" stroke-opacity="0.85" fill="none"/>')
    css = (f"@keyframes run{{{''.join(frames)}}}"
           f".h{{animation:run {lines * period:.2f}s linear infinite}}")
    return "\n".join(parts), css


def typing_timeline() -> tuple[list[tuple[int, int, int]], int]:
    """Return [(time_ms, line_index, visible_chars)] and the cycle length."""
    events, t = [], 0
    for i, line in enumerate(LINES):
        for n in range(1, len(line) + 1):
            t += TYPE_MS
            events.append((t, i, n))
        t += HOLD_MS
        for n in range(len(line) - 1, -1, -1):
            t += DELETE_MS
            events.append((t, i, n))
    return events, t + TYPE_MS


def discrete(attr: str, values: list[str], times: list[int], total: int) -> str:
    keys = ";".join(f"{v / total:.5f}" for v in times)
    return (f'<animate attributeName="{attr}" calcMode="discrete" values="{";".join(values)}" '
            f'keyTimes="{keys}" dur="{total / 1000:.3f}s" repeatCount="indefinite"/>')


def terminal(f: Fonts, top: float, size: float = 20, prompt: bool = True) -> str:
    mono, box_h = f.mono, size * 1.9
    baseline = top + size * 1.3
    if prompt:
        prompt_d, prompt_w = mono.path(PROMPT, size, LEFT + 12, baseline)
        chevron_x = LEFT + 12 + prompt_w + 2
    else:  # phones: just the chevron, so the longest line still fits
        prompt_d, chevron_x = "", LEFT + 12
    text_x = chevron_x + mono.advance(" ", size) * 2
    adv = mono.advance("M", size)
    events, total = typing_timeline()

    times = [0] + [t for t, _, _ in events]
    counts = [0] + [n for _, _, n in events]
    widths = [fmt(text_x - LEFT + n * adv + 18) for n in counts]
    cursor_xs = [fmt(text_x + n * adv + 2) for n in counts]

    out = [
        f'<rect x="{LEFT}" y="{top}" height="{fmt(box_h)}" width="{widths[0]}" rx="4" '
        f'fill="{CYAN}" fill-opacity="0.04">{discrete("width", widths, times, total)}</rect>',
        f'<rect x="{LEFT}" y="{top}" width="2" height="{fmt(box_h)}" fill="{CYAN}" fill-opacity="0.4"/>',
        f'<path d="{prompt_d}" fill="{PROMPT_COL}"/>',
        f'<path d="M{fmt(chevron_x)} {fmt(baseline - size * 0.65)} l{fmt(size * 0.3)} {fmt(size * 0.3)} '
        f'l{fmt(-size * 0.3)} {fmt(size * 0.3)}" fill="none" stroke="{PROMPT_COL}" '
        f'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>',
    ]
    for i, line in enumerate(LINES):
        d, _ = mono.path(line, size, text_x, baseline)
        line_times, line_widths, last = [0], ["0"], "0"
        for t, li, n in events:
            w = fmt(n * adv) if li == i else "0"
            if w != last:
                line_times.append(t)
                line_widths.append(w)
                last = w
        out.append(f'<clipPath id="type{i}"><rect x="{fmt(text_x)}" y="{top}" height="{fmt(box_h)}" '
                   f'width="0">{discrete("width", line_widths, line_times, total)}</rect></clipPath>')
        out.append(f'<path d="{d}" fill="{CYAN}" clip-path="url(#type{i})"/>')
    out.append(f'<rect x="{cursor_xs[0]}" y="{fmt(baseline - size * 0.75)}" width="2" height="{fmt(size * 0.8)}" fill="{CYAN}">'
               f'{discrete("x", cursor_xs, times, total)}'
               f'<animate attributeName="opacity" calcMode="discrete" values="1;0" keyTimes="0;0.5" '
               f'dur="{2 * BLINK_MS / 1000:.2f}s" repeatCount="indefinite"/></rect>')
    return "\n".join(out)


def location(f: Fonts, baseline: float, size: float = 15) -> str:
    """'Brit builder · (pin) Lake Oswego, Oregon' in the site's dim mono."""
    colour, x, k = PROMPT_COL, LEFT, size / 15
    out = []
    d, w = f.mono.path(f"{LOCATION[0]} · ", size, x, baseline)
    out.append(f'<path d="{d}" fill="{colour}"/>')
    x += w + 2 * k
    out.append(icon("map-pin", x, baseline - 13 * k, size, colour, 2.2))
    x += 21 * k
    d, w = f.mono.path(LOCATION[1], size, x, baseline)
    out.append(f'<path d="{d}" fill="{colour}"/>')
    return "\n".join(out)


def header_phone(f: Fonts) -> str:
    """The hero laid out for phones: 480 wide, so once a phone scales it to its
    screen the text is a readable size. Served by a <picture> media query."""
    global HW, HH, HORIZON, LEFT
    saved = HW, HH, HORIZON, LEFT
    try:
        HW, LEFT = 480, 28
        return header(f, phone=True)
    finally:
        HW, HH, HORIZON, LEFT = saved


# Gradients and filters the scene (skyline, Hood, Silicon Forest, car) uses.
SCENE_DEFS = f"""  <filter id="blur28" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="28"/></filter>
  <linearGradient id="treeBack" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#3f1868"/><stop offset="1" stop-color="#220b40"/></linearGradient>
  <linearGradient id="treeFront" x1="0" y1="0" x2="1" y2="0.35">
    <stop offset="0" stop-color="#160628"/><stop offset="0.55" stop-color="#2d0f52"/><stop offset="1" stop-color="#55208a"/></linearGradient>
  <linearGradient id="carHaunchL" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#4a1d7a"/><stop offset="1" stop-color="#22093f"/></linearGradient>
  <linearGradient id="carHaunchR" x1="1" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#2c0d50"/><stop offset="1" stop-color="#140528"/></linearGradient>
  <linearGradient id="carBody" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#2b0b4a"/><stop offset="1" stop-color="#0d0015"/></linearGradient>
  <linearGradient id="carGlass" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="{CYAN}" stop-opacity="0.45"/><stop offset="0.5" stop-color="{VIOLET}" stop-opacity="0.25"/>
    <stop offset="1" stop-color="{PINK}" stop-opacity="0.35"/></linearGradient>
  <linearGradient id="tailLight" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#ff2e6e"/><stop offset="0.5" stop-color="#ff7ab0"/><stop offset="1" stop-color="#ff2e6e"/></linearGradient>
  <filter id="tailGlow" x="-20%" y="-300%" width="140%" height="700%"><feGaussianBlur stdDeviation="3.5"/></filter>
  <filter id="carGlow" x="-30%" y="-200%" width="160%" height="500%"><feGaussianBlur stdDeviation="7"/></filter>
  <linearGradient id="citySil" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#2b0b4a"/><stop offset="1" stop-color="#0a0012"/></linearGradient>
  <linearGradient id="hoodFill" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#2a1150"/><stop offset="1" stop-color="#140628"/></linearGradient>
  <linearGradient id="hoodSnow" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#f3e9ff" stop-opacity="0.85"/><stop offset="1" stop-color="#b98cff" stop-opacity="0.35"/></linearGradient>
  <radialGradient id="cityHaze" cx="0.5" cy="1" r="0.75">
    <stop offset="0" stop-color="{PINK}" stop-opacity="0.55"/><stop offset="0.45" stop-color="{PURPLE}" stop-opacity="0.25"/>
    <stop offset="1" stop-color="{VIOLET}" stop-opacity="0"/></radialGradient>
  <linearGradient id="cityFill" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#2a0f4d"/><stop offset="1" stop-color="#12041f"/></linearGradient>
  <filter id="treeGlow" x="-50%" y="-20%" width="200%" height="140%"><feGaussianBlur stdDeviation="1.6"/></filter>
  <filter id="lineGlow" x="-5%" y="-800%" width="110%" height="1700%"><feGaussianBlur stdDeviation="8"/></filter>
  <filter id="starGlow" x="-200%" y="-200%" width="500%" height="500%">
    <feGaussianBlur stdDeviation="2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
"""


def header(f: Fonts, text: bool = True, phone: bool = False) -> str:
    """The README hero. With text=False, just the scene (used as a backdrop)."""
    global HH, HORIZON
    name_size = 76 if phone else 94
    tracking = -0.025 * name_size  # Tailwind tracking-tight
    # Put the top of the capitals as far from the panel's top edge as the
    # first letter's ink is from its left edge.
    first = f.display.glyphs[f.display.cmap[ord(NAME[0][0])]]
    bounds = BoundsPen(f.display.glyphs)
    first.draw(bounds)
    scale = name_size / f.display.upm
    ink_left, cap_top = LEFT + bounds.bounds[0] * scale, bounds.bounds[3] * scale
    baseline = ink_left + cap_top
    top = baseline - 0.72 * name_size
    line1, _ = f.display.path(NAME[0], name_size, LEFT, baseline, tracking)
    line2, _ = f.display.path(NAME[1], name_size, LEFT, baseline + name_size, tracking)
    if phone:
        # Stack everything under the name, then put the horizon below it.
        term_top = baseline + name_size + 30
        term_size = 16
        tag_size, tag_lead = 18, 26
        tag_lines = f.sans.wrap(TAGLINE, tag_size, HW - 2 * LEFT)
        tag_y = term_top + term_size * 1.9 + 40
        loc_y = tag_y + (len(tag_lines) - 1) * tag_lead + 32
        HORIZON = round(loc_y + 120)  # room for the skyline under the text
        HH = HORIZON + 96
        tagline = " ".join(f.sans.path(line, tag_size, LEFT, tag_y + i * tag_lead)[0]
                           for i, line in enumerate(tag_lines))
        term = terminal(f, term_top, term_size, prompt=False)
        loc = location(f, loc_y, 13)
    else:
        tagline, _ = f.sans.path(TAGLINE, 20, LEFT, 347)
        term, loc = terminal(f, 255), location(f, 381)
    grid_svg, grid_css = grid()

    # Where the text sits, so stars stay off it and towers stay below it.
    pad = 14
    if text:
        name_w = max(f.display.width(n, name_size, tracking) for n in NAME)
        if phone:
            t_top, t_size, tags, t_lead, t_y, l_y, l_size = term_top, term_size, tag_lines, tag_lead, tag_y, loc_y, 13
            t_w = f.mono.width("  " + max(LINES, key=len), t_size) + 30
        else:
            t_top, t_size, tags, t_lead, t_y, l_y, l_size = 255, 20, [TAGLINE], 0, 347, 381, 15
            t_w = f.mono.width(PROMPT + "  " + max(LINES, key=len), t_size) + 30
        l_w = f.mono.width(f"{LOCATION[0]} · " + LOCATION[1], l_size) + 24
        rects = [(LEFT, top, LEFT + name_w, baseline + name_size),
                 (LEFT, t_top, LEFT + t_w, t_top + t_size * 1.9)]
        rects += [(LEFT, t_y + i * t_lead - 18, LEFT + f.sans.width(line, 18 if phone else 20), t_y + i * t_lead + 5)
                  for i, line in enumerate(tags)]
        rects.append((LEFT, l_y - l_size, LEFT + l_w, l_y + 4))
        avoid = [(x0 - pad, y0 - pad, x1 + pad, y1 + pad) for x0, y0, x1, y1 in rects]
    else:
        avoid = []

    # The site's .gradient-text is 135deg across the full-width heading box.
    box_w, box_h = HW - 2 * LEFT, 2 * name_size
    half = (box_w + box_h) * 0.7071 / 2
    cx, cy = LEFT + box_w / 2, top + box_h / 2
    g = (cx - half * .7071, cy - half * .7071, cx + half * .7071, cy + half * .7071)

    city = ((HW - SCENE_W * 0.72) / 2, 0.72) if phone else (598, 0.92)
    scene_x = (city[0] - 12, city[0] + SCENE_W * city[1] + 12) if HEADER_SKYLINE else None
    words = (f'<path d="{line1} {line2}" fill="url(#nameFill)"/>\n{term}\n'
             f'<path d="{tagline}" fill="{TEXT_2}"/>\n{loc}') if text else ""
    body = f"""<style>
@keyframes twinkle{{0%,100%{{opacity:1;transform:scale(1)}}50%{{opacity:.08;transform:scale(.4)}}}}
.star{{fill:#fff;transform-box:fill-box;transform-origin:center;animation:twinkle 4s ease-in-out infinite}}
@keyframes pulse{{0%,100%{{opacity:.55}}50%{{opacity:1}}}}
.horizon{{animation:pulse 5s ease-in-out infinite}}
{grid_css}
{CAR_CSS if HEADER_CAR else ""}
.hs{{display:none}}
@keyframes sig{{0%{{stroke-dashoffset:22}}30%{{stroke-dashoffset:-112}}100%{{stroke-dashoffset:-112}}}}
.sig{{stroke-dasharray:12 220;stroke-dashoffset:22;animation:sig 5s linear infinite}}
@keyframes winblink{{0%,100%{{opacity:.8}}50%{{opacity:.1}}}}
.wb{{animation:winblink 7s ease-in-out infinite}}
@keyframes beacon{{0%,100%{{opacity:1}}50%{{opacity:.25}}}}
.beacon{{animation:beacon 2.4s ease-in-out infinite}}
@media (prefers-reduced-motion: reduce){{.star,.horizon,.h,.wb,.beacon,.carwrap,.car,.sig{{animation:none}}.h{{display:none}}.hs{{display:inline}}}}
</style>
<defs>
  <clipPath id="panel"><rect width="{HW}" height="{HH}" rx="16"/></clipPath>
  <clipPath id="floor"><rect y="{HORIZON}" width="{HW}" height="{HH - HORIZON}"/></clipPath>
  <radialGradient id="skyGlow" cx="0.5" cy="0" r="0.5" gradientTransform="translate(0.5 0) scale(0.8 0.45) translate(-0.5 0)">
    <stop offset="0" stop-color="{VIOLET}" stop-opacity="0.16"/><stop offset="1" stop-color="{VIOLET}" stop-opacity="0"/>
  </radialGradient>
  <radialGradient id="aura" cx="0.5" cy="0.9" r="0.6">
    <stop offset="0" stop-color="{PINK}" stop-opacity="0.3"/><stop offset="0.35" stop-color="{PURPLE}" stop-opacity="0.18"/>
    <stop offset="0.6" stop-color="{CYAN}" stop-opacity="0.06"/><stop offset="0.75" stop-color="{CYAN}" stop-opacity="0"/>
  </radialGradient>
  <linearGradient id="horizonLine" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="{PINK}" stop-opacity="0"/><stop offset="0.2" stop-color="{PINK}" stop-opacity="0.9"/>
    <stop offset="0.5" stop-color="{CYAN}" stop-opacity="0.75"/><stop offset="0.8" stop-color="{PINK}" stop-opacity="0.9"/>
    <stop offset="1" stop-color="{PINK}" stop-opacity="0"/>
  </linearGradient>
  <linearGradient id="floorFade" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0.5" stop-color="{BG}" stop-opacity="0"/><stop offset="0.8" stop-color="{BG}" stop-opacity="0.8"/>
    <stop offset="1" stop-color="{BG}"/>
  </linearGradient>
  <linearGradient id="nameFill" gradientUnits="userSpaceOnUse" x1="{fmt(g[0])}" y1="{fmt(g[1])}" x2="{fmt(g[2])}" y2="{fmt(g[3])}">
    <stop offset="0" stop-color="#ffffff"/><stop offset="0.2" stop-color="#ff9de2"/><stop offset="0.45" stop-color="{PINK}"/>
    <stop offset="0.7" stop-color="{PURPLE}"/><stop offset="1" stop-color="{CYAN}"/>
  </linearGradient>
  <linearGradient id="border" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="{PINK}"/><stop offset="0.5" stop-color="{PURPLE}"/><stop offset="1" stop-color="{CYAN}"/>
  </linearGradient>
{SCENE_DEFS}</defs>
<g clip-path="url(#panel)">
<rect width="{HW}" height="{HH}" fill="{BG}"/>
<rect width="{HW}" height="{HH}" fill="url(#skyGlow)"/>
{stars(avoid)}
<ellipse cx="{fmt(HW * 0.68)}" cy="{HORIZON - 30}" rx="{fmt(HW * 0.33)}" ry="170" fill="url(#aura)" filter="url(#blur28)"/>
<g clip-path="url(#floor)" stroke="{CYAN}" stroke-opacity="0.35" stroke-width="1">
{grid_svg}
</g>
<rect y="{HORIZON}" width="{HW}" height="{HH - HORIZON}" fill="url(#floorFade)"/>
{(portland(*city) if HEADER_SKYLINE else "")}
{(fremont(*city) if HEADER_SKYLINE and HEADER_BRIDGE else "")}
{treeline(avoid, scene_x)}
<g class="horizon">
<rect y="{HORIZON - 1}" width="{HW}" height="3" fill="url(#horizonLine)" filter="url(#lineGlow)"/>
<rect y="{HORIZON - 1}" width="{HW}" height="3" fill="url(#horizonLine)"/>
</g>
{f'<g class="carwrap">{car(HW / 2, 100 if phone else 124)}</g>' if HEADER_CAR else ""}
{words}
</g>
<rect x="0.5" y="0.5" width="{HW - 1}" height="{HH - 1}" rx="15.5" fill="none" stroke="url(#border)" stroke-opacity="0.45"/>"""
    return svg(HW, HH, body, "Markus Weldon · Principal Solutions Engineer")


# ══ Project cards ══════════════════════════════════════════════════════════
# A picture of the project in its own colours, framed in this profile's: a
# pink-to-cyan edge, a violet panel, pink links to live sites and cyan links
# to GitHub, like the buttons at the top. The pictures are in covers/ (see covers/covers.mjs).

COVERS = Path(__file__).resolve().parent / "covers"

# (repo, title, cover, sentence, live site)
CARDS = [
    ("raidar", "Raidar", "raidar",
     "Replays real AI-driven attacks, step by step, and shows what would have stopped them.",
     "raidar.dev"),
    ("cverdict", "CVErdict", "cverdict",
     "Thousands of new software flaws come out every month. See the few worth your time, and why.",
     "cverdict.dev"),
    ("openfix", "OpenFix", "openfix",
     "Takes what your security scanner finds, has any AI model write the fix, then proves it works.",
     "openfix.dev"),
    ("pqcshift", "PQCShift", "pqcshift",
     "Finds the encryption a quantum computer could break, and plans your move to something safe.",
     "pqcshift.dev"),
]
SMALL_CARDS = [
    ("agentinel", "Agentinel", "agentinel",
     "Checks what your AI agents can reach, and warns when they could leak data.",
     None),
    ("claude-owasp-security-skills", "OWASP skills for Claude Code", "skills",
     "Gives Claude Code the OWASP security rules while it writes your code.",
     None),
    ("snyk-ai-secure-pipeline", "AI secure pipeline", "pipeline",
     "A hands-on workshop: scan an app built by four AI assistants, then fix what Snyk finds.",
     None),
]

CW, PAD = 400, 24


def pill(f: Fonts, x: float, y: float, text: str, dot: str | None = None,
         size: float = 12, h: float = 22) -> tuple[str, float]:
    """The site's tag pill: text-xs, purple tint, rounded-full."""
    tx = x + 9 + (12 if dot else 0)
    d, w = f.sans.path(text, size, tx, y + h / 2 + size * 0.36)
    width = (tx - x) + w + 9
    out = (f'<rect x="{fmt(x + .5)}" y="{fmt(y + .5)}" width="{fmt(width - 1)}" height="{h - 1}" rx="{h / 2 - .5}" '
           f'fill="{PURPLE}" fill-opacity="0.08" stroke="{PURPLE}" stroke-opacity="0.2"/>')
    if dot:
        out += f'<circle cx="{fmt(x + 13)}" cy="{fmt(y + h / 2)}" r="3.5" fill="{dot}"/>'
    out += f'<path d="{d}" fill="{LAVENDER}"/>'
    return out, width


def panel(w: float, h: float, wash: bool = False, top_line: bool = False) -> list[str]:
    """The card background: #130022 panel, the site's section grid (faint cyan
    rows, purple columns), a pink corner glow and a thin pink border. `wash`
    adds the Focus Areas cards' pink-violet-cyan tint; `top_line` their glowing
    top edge."""
    out = [f'<defs><pattern id="grid" width="30" height="30" patternUnits="userSpaceOnUse" x="{PAD}" y="0">'
           f'<rect y="29" width="30" height="1" fill="{CYAN}" fill-opacity="0.09"/>'
           f'<rect x="29" width="1" height="30" fill="{PURPLE}" fill-opacity="0.1"/></pattern>'
           f'<radialGradient id="glow" cx="1" cy="0" r="0.9"><stop offset="0" stop-color="{PINK}" stop-opacity="0.12"/>'
           f'<stop offset="1" stop-color="{PINK}" stop-opacity="0"/></radialGradient>'
           f'<linearGradient id="wash" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{PINK}" stop-opacity="0.07"/>'
           f'<stop offset="0.5" stop-color="{VIOLET}" stop-opacity="0.05"/><stop offset="1" stop-color="{CYAN}" stop-opacity="0.04"/></linearGradient>'
           f'<linearGradient id="edge" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{PINK}" stop-opacity="0"/>'
           f'<stop offset="0.4" stop-color="{PINK}" stop-opacity="0.8"/><stop offset="0.75" stop-color="{CYAN}" stop-opacity="0.4"/>'
           f'<stop offset="1" stop-color="{CYAN}" stop-opacity="0"/></linearGradient>'
           f'<clipPath id="c"><rect width="{w}" height="{h}" rx="16"/></clipPath></defs>',
           f'<rect width="{w}" height="{h}" rx="16" fill="{SURFACE}"/>',
           f'<g clip-path="url(#c)"><rect width="{w}" height="{h}" fill="url(#grid)"/>'
           + (f'<rect width="{w}" height="{h}" fill="url(#wash)"/>' if wash else "")
           + f'<rect width="{w}" height="{h}" fill="url(#glow)"/>'
           + (f'<rect x="16" width="{w - 32}" height="1" fill="url(#edge)"/>' if top_line else "")
           + '</g>',
           f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="15.5" fill="none" '
           f'stroke="{PINK}" stroke-opacity="0.3"/>']
    return out


BUTTON_W = 146  # the View on GitHub button, the same on every card


def card(f: Fonts, title: str, cover: str, line: str, site: str | None, w: float = CW) -> str:
    """`w` is 400 for the big cards and 258 for the small ones, which sit
    three to a row; a phone gets every card at 400. Every card has the View on
    GitHub button; `site` adds the live site's address on the left."""
    pad, size, step = (18, 14, 21) if w == CW else (16, 13, 19)
    cover_h = round(w * 420 / 800)
    lines = f.sans.wrap(line, size, w - 2 * pad)
    room = 2 if w == CW else 3  # every card in a row leaves the same room
    if len(lines) > room:
        sys.exit(f"Card sentence for {title} needs more than {room} lines")
    h = cover_h + 26 + room * step + 32
    picture = base64.b64encode((COVERS / f"{cover}.webp").read_bytes()).decode()
    out = [f'<defs><clipPath id="c"><rect width="{w}" height="{h}" rx="16"/></clipPath>'
           f'<linearGradient id="edge" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{w}" y2="0">'
           f'<stop offset="0.05" stop-color="{PINK}"/><stop offset="0.5" stop-color="{PURPLE}"/>'
           f'<stop offset="0.95" stop-color="{CYAN}"/></linearGradient>'
           f'<linearGradient id="panel" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1f0036"/>'
           f'<stop offset="1" stop-color="{SURFACE}"/></linearGradient></defs>',
           f'<g clip-path="url(#c)"><rect y="{cover_h}" width="{w}" height="{h - cover_h}" fill="url(#panel)"/>'
           f'<image width="{w}" height="{cover_h}" preserveAspectRatio="xMidYMid slice" '
           f'href="data:image/webp;base64,{picture}"/></g>',
           f'<rect y="{cover_h}" width="{w}" height="2" fill="url(#edge)"/>',
           f'<rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="15.25" fill="none" '
           f'stroke="url(#edge)" stroke-width="1.5" stroke-opacity="0.85"/>']
    y = cover_h + 28
    for i, text in enumerate(lines):
        d, _ = f.sans.path(text, size, pad, y + i * step)
        out.append(f'<path d="{d}" fill="#d3c2ea"/>')
    base = h - 17
    if site:
        d, tw = f.sans_semibold.path(site, size, pad, base)
        out.append(f'<path d="{d}" fill="{PINK}"/>')
        out.append(icon("arrow-up-right", pad + tw + 4, base - 12, 14, PINK, 2.4))
    out.append(repo_button(f, w - pad + 4 - BUTTON_W, base - 21, BUTTON_W))
    return svg(w, h, "\n".join(out), title, margin=CARD_GAP)


def repo_button(f: Fonts, x: float, y: float, w: float, h: float = 32) -> str:
    size, isz, gap = 13, 15, 7
    label = "View on GitHub"
    tx = x + (w - isz - gap - f.sans_medium.width(label, size)) / 2
    d, _ = f.sans_medium.path(label, size, tx + isz + gap, y + h / 2 + 4.6)
    return (f'<rect x="{fmt(x + .5)}" y="{fmt(y + .5)}" width="{fmt(w - 1)}" height="{h - 1}" rx="{h / 2 - .5}" '
            f'fill="{CYAN}" fill-opacity="0.07" stroke="{CYAN}" stroke-opacity="0.55"/>'
            + icon("github", tx, y + (h - isz) / 2, isz, CYAN) + f'<path d="{d}" fill="{CYAN}"/>')


def halves(card_svg: str) -> tuple[str, str]:
    """One card as two pictures that meet in the middle, because a README
    picture can only be one link: the left half opens the live site, the
    right half the repo. Each is 206 wide. On a phone the readme's srcset
    shrinks them (1.312x is 206 / 1.312 = 157) so the pair still fits one row:
    the profile page leaves 82px less than the screen, the file page only 66.
    Wider sizes in the list stop three halves sharing a row, which would split
    a card. Check the profile page itself after changing this."""
    width, height = (float(v) for v in re.search(r'width="([\d.]+)" height="([\d.]+)"', card_svg).groups())
    def half(x):
        return re.sub(r'width="[\d.]+" height="[\d.]+" viewBox="[^"]+"',
                      f'width="{fmt(width / 2)}" height="{fmt(height)}" '
                      f'viewBox="{fmt(x)} {-CARD_GAP} {fmt(width / 2)} {fmt(height)}"', card_svg, count=1)
    return half(-CARD_GAP), half(-CARD_GAP + width / 2)


# ══ Focus Areas cards ══════════════════════════════════════════════════════

# The site's FOCUS_AREAS (personal-site src/lib/content.ts), shortened to fit.
FOCUS = [
    ("agentic-ai-security", "shield", "Agentic AI Security",
     "Security for AI agents, MCP servers and AI-native apps, from runtime "
     "orchestration to evaluation loops."),
    ("secure-ai-development", "code", "Securing AI-Driven Development",
     "Secure-at-inception guardrails in AI coding assistants, IDEs and CI/CD, "
     "so AI-written code ships secure."),
    ("enterprise-ai-strategy", "building-2", "Enterprise AI Security Strategy",
     "Partnering with CISOs and platform leaders on AI security programs, from "
     "asset visibility to agentic defense."),
]
FW, FPAD = 270 - 2 * CARD_GAP, 22  # with its margin, each card still takes 270px


def focus_cards(f: Fonts, wide: bool = False) -> dict[str, str]:
    """Cards like the site's Focus Areas. The 270px set sits three across on
    desktop; the wide set (400px, icon beside the title) is what phones get,
    so the cards match the width of every other card on the page."""
    w = CW if wide else FW
    pad = PAD if wide else FPAD
    text_x = pad + 44 + 16 if wide else pad
    wrapped = [f.sans.wrap(desc, 13.5, w - 2 * pad) for *_, desc in FOCUS]
    titles = [f.sans_semibold.wrap(title, 16, w - text_x - pad) for _, _, title, _ in FOCUS]
    title_lines = max(len(t) for t in titles)  # every card leaves room for the longest title
    if wide:
        title_y = pad + 22 + 6 - (title_lines - 1) * 10.5  # centred on the icon tile
        desc_y = pad + 44 + 30
    else:
        title_y = pad + 44 + 30
        desc_y = title_y + (title_lines - 1) * 21 + 26
    h = desc_y + (max(len(w) for w in wrapped) - 1) * 21 + pad + 2
    cards = {}
    for (slug, icon_name, title, _), lines, tlines in zip(FOCUS, wrapped, titles):
        out = panel(w, h, wash=True, top_line=True)
        out.insert(0, f'<defs><linearGradient id="tile" x1="0" y1="0" x2="1" y2="1">'
                      f'<stop offset="0" stop-color="{PINK}" stop-opacity="0.15"/>'
                      f'<stop offset="1" stop-color="{VIOLET}" stop-opacity="0.15"/></linearGradient>'
                      f'<filter id="tileGlow" x="-50%" y="-50%" width="200%" height="200%">'
                      f'<feGaussianBlur stdDeviation="8"/></filter></defs>')
        out.append(f'<rect x="{pad}" y="{pad}" width="44" height="44" rx="12" fill="{PINK}" fill-opacity="0.12" '
                   f'filter="url(#tileGlow)"/>')
        out.append(f'<rect x="{pad + .5}" y="{pad + .5}" width="43" height="43" rx="11.5" fill="url(#tile)" '
                   f'stroke="{PINK}" stroke-opacity="0.35"/>')
        out.append(icon(icon_name, pad + 12, pad + 12, 20, PINK))
        for i, tline in enumerate(tlines):
            d, _ = f.sans_semibold.path(tline, 16, text_x, title_y + i * 21)
            out.append(f'<path d="{d}" fill="{TEXT}"/>')
        for i, line in enumerate(lines):
            d, _ = f.sans.path(line, 13.5, pad, desc_y + i * 21)
            out.append(f'<path d="{d}" fill="{TEXT_2}"/>')
        name = f"focus-{slug}-wide.svg" if wide else f"focus-{slug}.svg"
        cards[name] = svg(w, h, "\n".join(out), title, margin=CARD_GAP)
    return cards


# ══ Stack cards ════════════════════════════════════════════════════════════

STACK = [
    ("ai-security", "AI & security", ["Claude Code", "MCP", "Snyk", "OWASP"]),
    ("languages", "Languages", ["Python", "TypeScript", "JavaScript"]),
    ("web-runtime", "Web & runtime", ["React", "Next.js", "Svelte", "Astro", "Node.js", "GraphQL"]),
    ("cloud-infra", "Cloud & infra", ["AWS", "GCP", "Vercel", "Cloudflare", "Docker", "Kubernetes"]),
]


def stack_cards(f: Fonts) -> dict[str, str]:
    """A 2x2 grid of cards: the site's pink section label over its tag pills."""
    size, ph, gap = 13, 26, 8
    label_y = PAD + 10
    first_row = label_y + 18

    def layout(tags):
        rows, x, row = [[]], PAD, 0
        for tag in tags:
            w = f.sans.width(tag, size) + 18
            if x + w > CW - PAD and rows[-1]:
                rows.append([])
                x, row = PAD, row + 1
            rows[-1].append((x, tag))
            x += w + gap
        return rows

    layouts = [layout(tags) for *_, tags in STACK]
    cards = {}
    for i, ((slug, label, _), rows) in enumerate(zip(STACK, layouts)):
        # Cards sit two to a row in the README; each pair shares a height.
        pair = layouts[i - i % 2:i - i % 2 + 2]
        h = first_row + max(len(r) for r in pair) * (ph + gap) - gap + PAD
        out = panel(CW, h, top_line=True)
        d, _ = f.display_bold.path(label.upper(), 11, PAD, label_y, tracking=2.4)
        out.append(f'<path d="{d}" fill="{PINK}"/>')
        for r, row in enumerate(rows):
            for x, tag in row:
                p, _ = pill(f, x, first_row + r * (ph + gap), tag, size=size, h=ph)
                out.append(p)
        cards[f"stack-{slug}.svg"] = svg(CW, h, "\n".join(out), label, margin=CARD_GAP)
    return cards


# ══ Pill buttons ═══════════════════════════════════════════════════════════

# (file, label, icon, icon side, style, fixed width)
# The four contact buttons share one width so they line up in a row on
# desktop and wrap into an even 2x2 on a phone.
ROW_W = 150
BUTTONS = [
    ("btn-website", "Website", "globe", "left", "purple", ROW_W),
    ("btn-github", "GitHub", "github", "left", "cyan", ROW_W),
    ("btn-linkedin", "LinkedIn", "linkedin", "left", "pink", ROW_W),
    ("btn-contact", "Get in touch", "arrow-right", "right", "primary", ROW_W),
]

BTN_STYLES = {  # globals.css .btn-ghost-* / .btn-primary
    "cyan": dict(border=CYAN, text=CYAN),
    "pink": dict(border=PINK, text=PINK),
    "purple": dict(border=PURPLE, text=LAVENDER),
}


def button(f: Fonts, label: str, icon_name: str, side: str, style: str,
           fixed: float | None) -> str:
    m, h, size, gap, isz = 8, 40, 14, 8, 15  # m: margin for the glow
    primary = style == "primary"
    font = f.sans_semibold if primary else f.sans_medium
    text_w = font.width(label, size)
    content = isz + gap + text_w
    width = fixed or content + 48
    if content + 32 > width:
        sys.exit(f"Button label too long for {width}px: {label}")
    W, H = width + 2 * m, h + 2 * m
    colour = "#ffffff" if primary else BTN_STYLES[style]["text"]
    start = m + (width - content) / 2
    tx = start + (isz + gap if side == "left" else 0)
    ix = start if side == "left" else tx + text_w + gap
    d, _ = font.path(label, size, tx, m + h / 2 + 5)
    out = []
    if primary:
        out.append(f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
                   f'<stop offset="0" stop-color="{PINK}"/><stop offset="1" stop-color="{VIOLET}"/></linearGradient>'
                   f'<filter id="glow" x="-20%" y="-60%" width="140%" height="220%"><feGaussianBlur stdDeviation="5"/></filter></defs>')
        out.append(f'<rect x="{m}" y="{m}" width="{fmt(width)}" height="{h}" rx="{h / 2}" fill="url(#g)" '
                   f'opacity="0.55" filter="url(#glow)"/>')
        out.append(f'<rect x="{m}" y="{m}" width="{fmt(width)}" height="{h}" rx="{h / 2}" fill="url(#g)"/>')
    else:
        border = BTN_STYLES[style]["border"]
        out.append(f'<rect x="{m + .5}" y="{m + .5}" width="{fmt(width - 1)}" height="{h - 1}" rx="{h / 2 - .5}" '
                   f'fill="{SURFACE}" stroke="{border}" stroke-opacity="0.55"/>')
    out.append(icon(icon_name, ix, m + (h - isz) / 2, isz, colour))
    out.append(f'<path d="{d}" fill="{colour}"/>')
    return svg(W, H, "\n".join(out), label)


# ══ Section dividers ═══════════════════════════════════════════════════════

def divider(pink: str, cyan: str, glow: float) -> str:
    """globals.css .divider: a thin line fading in and out, pink to cyan."""
    body = f"""<defs>
  <linearGradient id="line" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="{pink}" stop-opacity="0"/><stop offset="0.3" stop-color="{pink}"/>
    <stop offset="0.7" stop-color="{cyan}"/><stop offset="1" stop-color="{cyan}" stop-opacity="0"/>
  </linearGradient>
  <filter id="glow" x="-5%" y="-400%" width="110%" height="900%"><feGaussianBlur stdDeviation="3"/></filter>
</defs>
<rect x="0" y="3" width="1200" height="4" fill="url(#line)" filter="url(#glow)" opacity="{glow}"/>
<rect x="0" y="4" width="1200" height="2" fill="url(#line)"/>"""
    return svg(1200, 10, body).replace("<svg ", '<svg preserveAspectRatio="none" ', 1)


# ══ markusweldon.com hero horizon ══════════════════════════════════════════

# The site's hero draws its own sky, sun, grid and horizon line; it takes just
# the skyline, Mt Hood and the Silicon Forest from here, so the README and the
# site show the same Portland. Hood sits under the site's sun, so the sun
# sets behind it.
#
# The desktop strip is wider than a 4K screen, with Hood at its centre:
# the site shows it at a fixed scale, so the city keeps its size beside the
# text and the sun however wide the window, and the forest runs off both
# edges. (width, height, Hood's x, scene scale, tree density) per file.
# Trees left of the city, under the site's text column, stay mid-height,
# clear of the buttons above the horizon.
SITE_HORIZON = {"horizon.svg": (5000, 170, 2500, 0.9, 5000 / 1200),
                "horizon-phone.svg": (400, 110, 200, 0.55, 1)}
SCENE_CSS = """
@keyframes sig{0%{stroke-dashoffset:22}30%{stroke-dashoffset:-112}100%{stroke-dashoffset:-112}}
.sig{stroke-dasharray:12 220;stroke-dashoffset:22;animation:sig 5s linear infinite}
@keyframes beacon{0%,100%{opacity:1}50%{opacity:.25}}
.beacon{animation:beacon 2.4s ease-in-out infinite}
@media (prefers-reduced-motion: reduce){.sig,.beacon{animation:none}.sig{display:none}}"""


def site_floor(width: float, height: float) -> str:
    """The header's animated grid floor on its own, top edge at the horizon:
    the same lines and the same speed. Scaled evenly to cover the site's
    floor (sliced at the sides, never stretched), so the perspective matches
    the README on every screen, with strokes kept 1px."""
    global HW, HH, HORIZON
    saved = HW, HH, HORIZON
    HW, HH, HORIZON = width, height, 0
    try:
        lines, css = grid()
    finally:
        HW, HH, HORIZON = saved
    body = f"""<style>
{css}
line{{vector-effect:non-scaling-stroke}}
.hs{{display:none}}
@media (prefers-reduced-motion: reduce){{.h{{animation:none;display:none}}.hs{{display:inline}}}}
</style>
<defs><linearGradient id="floorFade" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0.5" stop-color="{BG}" stop-opacity="0"/><stop offset="0.8" stop-color="{BG}" stop-opacity="0.8"/>
  <stop offset="1" stop-color="{BG}"/></linearGradient></defs>
<g stroke="{CYAN}" stroke-opacity="0.35" stroke-width="1">
{lines}
</g>
<rect width="{width}" height="{height}" fill="url(#floorFade)"/>"""
    return svg(width, height, body).replace("<svg ", '<svg preserveAspectRatio="xMidYMin slice" ', 1)


SITE_LAYERS = ("far", "city", "trees")  # back to front


def site_horizon(width: float, height: float, hood_x: float, scale: float, density: float = 1,
                 layer: str = "all") -> str:
    """A transparent strip whose bottom edge is the horizon. Hood is solid
    here: on the site it stands in front of the sun. layer picks one depth
    layer (see SITE_LAYERS); all layers share the same size, so they line up
    when stacked."""
    global HW, HORIZON
    saved = HW, HORIZON
    HW, HORIZON = width, height
    x0 = hood_x - HOOD_AT * scale
    clear = (x0 - 12, x0 + SCENE_W * scale + 12)
    low = [(0, 0, clear[0], height - 54)] if density > 1 else []   # under the text column
    scene = portland(x0, scale, hood_opacity=1, hood_to_ground=True, layer="all" if layer == "all" else layer) \
        if layer != "trees" else ""
    # On the wide desktop strip, the chip goes on a tree just left of the city,
    # inside what a 1024px-and-up screen shows.
    cpu = clear[0] - 130 if density > 1 else None
    trees = treeline(low, clear, density, thin=density == 1, cpu_near=cpu) if layer in ("all", "trees") else ""
    body = f"<style>{SCENE_CSS}</style>\n<defs>\n{SCENE_DEFS}</defs>\n{scene}\n{trees}"
    HW, HORIZON = saved
    return svg(width, height, body)


def main(font_dir: Path, site_dir: Path | None = None) -> None:
    f = Fonts(font_dir)
    outputs = {"header.svg": header(f), "header-phone.svg": header_phone(f)}
    for repo, *details in CARDS:
        outputs[f"card-{repo}-site.svg"], outputs[f"card-{repo}-repo.svg"] = halves(card(f, *details))
    for repo, *details in SMALL_CARDS:
        outputs[f"card-{repo}.svg"] = card(f, *details, w=FW)
        outputs[f"card-{repo}-wide.svg"] = card(f, *details)
    outputs.update(focus_cards(f))
    outputs.update(focus_cards(f, wide=True))
    outputs.update(stack_cards(f))
    for name, *details in BUTTONS:
        outputs[f"{name}.svg"] = button(f, *details)
    outputs["synthwave-divider.svg"] = divider(PINK, CYAN, 0.7)
    outputs["synthwave-divider-light.svg"] = divider(PINK, "#0aa6a3", 0.35)
    for name, content in outputs.items():
        (IMAGES / name).write_text(content)
        print(f"Wrote images/{name} ({len(content) / 1024:.0f} KB)")
    if site_dir:  # markusweldon.com's public/hero folder
        site_dir.mkdir(parents=True, exist_ok=True)
        for name, spec in SITE_HORIZON.items():
            for layer in SITE_LAYERS:  # horizon.svg -> horizon-far.svg; horizon-phone.svg -> horizon-far-phone.svg
                out = site_dir / name.replace("horizon", f"horizon-{layer}")
                out.write_text(site_horizon(*spec, layer=layer))
                print(f"Wrote {out}")
        # The floors: the README header's own proportions, desktop and phone.
        for name, spec in {"floor.svg": (HW, 106), "floor-phone.svg": (480, 96)}.items():
            (site_dir / name).write_text(site_floor(*spec))
            print(f"Wrote {site_dir / name}")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    main(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) == 3 else None)
