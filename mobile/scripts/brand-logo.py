"""
Geetzy "G Wave" logo: every SVG from ONE geometry (same numbers as src/components/brand/geometry.ts and the
Desigma page "Logo v2 – G Wave (refined)").

    python scripts/brand-logo.py [out_dir]          # default: assets/brand

Writes the brand SVGs (tiles, marks, construction) and the app-icon sources. The PNGs in assets/images were
rendered from these with Desigma (import SVG → export PNG at 2x); any SVG renderer gives the same result:
    icon.png               ← app-icon-square.svg      1024 (full bleed: stores and launchers round the corners)
    adaptive-icon.png      ← adaptive-foreground.svg  1024 (mark inside the 66 dp safe zone)
    adaptive-background.png← adaptive-background.svg  1024
    adaptive-monochrome.png← adaptive-monochrome.svg  1024 (Android 13 themed icons)
    notification-icon.png  ← notification.svg          96 (white silhouette)
    logo.png               ← mark-color-on-dark.svg    512
    splash-icon.png        = fully transparent 512 (native splash is plain #0A0A0F; the app draws the logo)
"""
import math
import os
import sys

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..', 'assets', 'brand')
os.makedirs(OUT, exist_ok=True)

C, R, W, OPEN, END_X = 256, 118, 60, 42, 330
BARS = [(262, 92), (224, 60), (186, 36)]  # (x, height), width 24 = 0.4 W
BW = 24
PINK, MAG, VIO, GOLD, GOLD_D, INK = '#FF4D8D', '#C04CF0', '#7C5CFF', '#FFC857', '#F5A524', '#1A1030'

sx = C + R * math.cos(math.radians(OPEN))
sy = C - R * math.sin(math.radians(OPEN))
RING = f'M{sx:.2f} {sy:.2f} A{R} {R} 0 1 0 {C + R} {C} L {END_X} {C}'


def spark(cx, cy, r, k=0.12):
    a = r * k
    return (f'M{cx} {cy - r} C{cx + a:g} {cy - a * 3:g} {cx + a * 3:g} {cy - a:g} {cx + r} {cy} '
            f'C{cx + a * 3:g} {cy + a:g} {cx + a:g} {cy + a * 3:g} {cx} {cy + r} '
            f'C{cx - a:g} {cy + a * 3:g} {cx - a * 3:g} {cy + a:g} {cx - r} {cy} '
            f'C{cx - a * 3:g} {cy - a:g} {cx - a:g} {cy - a * 3:g} {cx} {cy - r} Z')


SPARK = spark(392, 204, 14)
GRAD = (f'<linearGradient id="gMark" x1="150" y1="128" x2="372" y2="392" gradientUnits="userSpaceOnUse">'
        f'<stop offset="0" stop-color="{PINK}"/><stop offset="0.5" stop-color="{MAG}"/><stop offset="1" stop-color="{VIO}"/></linearGradient>')
BG_DARK = ('<linearGradient id="gBg" x1="256" y1="0" x2="256" y2="512" gradientUnits="userSpaceOnUse">'
           '<stop offset="0" stop-color="#1C1233"/><stop offset="1" stop-color="#0A0712"/></linearGradient>'
           '<radialGradient id="gHalo" cx="256" cy="262" r="230" gradientUnits="userSpaceOnUse">'
           '<stop offset="0" stop-color="#B44CF0" stop-opacity="0.34"/><stop offset="0.6" stop-color="#7C5CFF" stop-opacity="0.10"/>'
           '<stop offset="1" stop-color="#7C5CFF" stop-opacity="0"/></radialGradient>')
BG_BRAND = ('<linearGradient id="gBg" x1="0" y1="0" x2="512" y2="512" gradientUnits="userSpaceOnUse">'
            f'<stop offset="0" stop-color="{PINK}"/><stop offset="0.5" stop-color="{MAG}"/><stop offset="1" stop-color="{VIO}"/></linearGradient>'
            '<radialGradient id="gHalo" cx="150" cy="96" r="320" gradientUnits="userSpaceOnUse">'
            '<stop offset="0" stop-color="#FFFFFF" stop-opacity="0.22"/><stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/></radialGradient>')
BG_LIGHT = ('<linearGradient id="gBg" x1="256" y1="0" x2="256" y2="512" gradientUnits="userSpaceOnUse">'
            '<stop offset="0" stop-color="#FFFFFF"/><stop offset="1" stop-color="#F6F1FF"/></linearGradient>'
            '<radialGradient id="gHalo" cx="256" cy="262" r="230" gradientUnits="userSpaceOnUse">'
            '<stop offset="0" stop-color="#C04CF0" stop-opacity="0.10"/><stop offset="1" stop-color="#C04CF0" stop-opacity="0"/></radialGradient>')


def mark(ring, bars, spk, show_spark=True):
    s = (f'<path id="g-ring" d="{RING}" fill="none" stroke="{ring}" stroke-width="{W}" '
         f'stroke-linecap="round" stroke-linejoin="round"/>\n')
    for i, (x, h) in enumerate(BARS, 1):
        s += f'<rect id="bar-{i}" x="{x}" y="{C - h / 2:g}" width="{BW}" height="{h}" rx="{BW / 2:g}" fill="{bars}"/>\n'
    if show_spark:
        s += f'<path id="spark" d="{SPARK}" fill="{spk}"/>\n'
    return s


def svg(body, defs='', size=512, vb='0 0 512 512'):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="{vb}">\n'
            f'<defs>{defs}</defs>\n{body}</svg>\n')


def tile(bg_defs, body, rx=116):
    return svg(f'<rect id="bg" width="512" height="512" rx="{rx}" fill="url(#gBg)"/>\n'
               f'<rect id="halo" width="512" height="512" rx="{rx}" fill="url(#gHalo)"/>\n' + body, bg_defs + GRAD)


MARK_VB = '100 100 312 312'   # tight box around the mark
ADAPTIVE_VB = '-128 -128 768 768'  # 108 dp canvas: the mark is ~0.385 of it, well inside the 66 dp safe zone
COLOR = mark('url(#gMark)', '#FFFFFF', GOLD)

files = {
    # brand board
    'G-primary': tile(BG_DARK, COLOR),
    'G-brand': tile(BG_BRAND, mark('#FFFFFF', '#FFFFFF', GOLD)),
    'G-light': tile(BG_LIGHT, mark('url(#gMark)', INK, GOLD_D)),
    'mark-color-on-dark': svg(COLOR, GRAD, 512, MARK_VB),
    'mark-color-on-light': svg(mark('url(#gMark)', INK, GOLD_D), GRAD, 512, MARK_VB),
    'mark-mono-white': svg(mark('#FFFFFF', '#FFFFFF', '#FFFFFF'), '', 512, MARK_VB),
    'mark-mono-ink': svg(mark(INK, INK, INK), '', 512, MARK_VB),
    # app icons
    'app-icon-square': tile(BG_DARK, COLOR, rx=0),
    'adaptive-foreground': svg(COLOR, GRAD, 1024, ADAPTIVE_VB),
    'adaptive-background': svg('<rect id="bg" x="-128" y="-128" width="768" height="768" fill="url(#gBg)"/>\n'
                               '<rect id="halo" x="-128" y="-128" width="768" height="768" fill="url(#gHalo)"/>\n',
                               BG_DARK, 1024, ADAPTIVE_VB),
    'adaptive-monochrome': svg(mark('#FFFFFF', '#FFFFFF', '#FFFFFF', show_spark=False), '', 1024, ADAPTIVE_VB),
    # status-bar icon: a white silhouette, no spark (too small), a little padding round the mark
    'notification': svg(mark('#FFFFFF', '#FFFFFF', '#FFFFFF', show_spark=False), '', 96, '92 92 328 328'),
}

for name, s in files.items():
    with open(os.path.join(OUT, f'{name}.svg'), 'w', encoding='utf-8') as fh:
        fh.write(s)
print(f'wrote {len(files)} SVGs to {os.path.abspath(OUT)}')
