#!/usr/bin/env python3
"""Wukong Save Editor's Windows installer art, made from the app's own icon, name and colours.

  installer/make_installer_art.py --app <app folder> --icon <icon PNG> --out <folder> [--preview]

--app is the app folder the installer ships (build/<version>/Wukong Save Editor/app): its ui/tokens.css gives the
installer's text and line colours (warmed to the icon's below), and ui/fonts/archivo-display.woff2 the titles'
typeface, which also draws the app's name. --icon is the desktop app's icon (src/WukongSaveEditor.Desktop/Assets/
icon-256.png, which build.sh copies from assets/). Save Garage's version drew its wordmark and a GTA VI sunset picture;
both are removed from this modified version (Phase 1b), so nothing here reads them.

Writes into --out:
  sidebar-<pct>.bmp   the full-height sidebar of the welcome and finish pages (and the uninstaller's)
  header-<pct>.bmp    the right end of the header strip on the progress page
  horizon.bmp         the sunset line under that header; the installer stretches it to the window's width
  ArchivoSG.ttf       Archivo at the UI's heading weight and width, renamed so it can't clash with an installed Archivo
  art.nsh             the colours and the bitmap sizes, for WukongSaveEditor.nsi
--preview also writes preview-*.png (the 100% and 200% art, and a mock of the welcome page) for a quick look.

Why one bitmap per display scale (<pct> = 100, 125, 150, 175, 200, 250 and 300): Windows can't scale a BMP well
(LoadImage drops rows and columns when it shrinks one and repeats them when it enlarges one), and an installer that is
DPI-aware draws its pages bigger on a 150% screen. So every size is drawn here from the vector logo and the full-size
texture, and the installer picks the smallest one that covers the control and centres it (SS_CENTERIMAGE): a few
pixels of the edge may be cut, never stretched. That is why the layout keeps the logo away from the edges.

The BMPs are 24-bit with the 40-byte BITMAPINFOHEADER (what Pillow writes for RGB), the only kind LoadImage reads
reliably. Nothing here needs the network; only Pillow and fontTools (with brotli, for the woff2 font).
"""
import argparse, math, re, sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

SCALES = (100, 125, 150, 175, 200, 250, 300)
SS = 4                                    # supersampling for the vector parts

# Sizes at 100% (96 dpi), in pixels. The pages use Segoe UI 9 pt, whose dialog units are 7 x 16 px at 96 dpi, so a
# 112 x 193 DLU sidebar is 196 x 386 px and the 100 x 35 DLU header image is 175 x 70 px. Each is drawn bigger: a
# little in height, so it still covers its control when Windows rounds the other way, and a lot in width, because
# another UI font (Wine's stand-in for Segoe UI, say) makes dialog units wider for their height. Then the height
# picks the size, and the centred crop takes the rest off the sides, where there is only sky.
SIDEBAR = (236, 392)
HEADER = (200, 72)
HORIZON = (320, 2)                        # always enlarged at run time (only ever repeats columns, never drops them)

TOKENS = ['night-950', 'night-900', 'night-850', 'night-800', 'night-750', 'night-700', 'shell', 'haze', 'smoke',
          'vice-magenta', 'coral', 'tangerine', 'sun-gold', 'flamingo', 'sign-yellow-text', 'sign-red-text']


def tokens(css):
    """The colour primitives from ui/tokens.css (--sg-<name>: #rrggbb), as RGB tuples."""
    found = dict(re.findall(r'--sg-([a-z0-9-]+):\s*#([0-9a-fA-F]{6})\b', css))
    missing = [t for t in TOKENS if t not in found]
    if missing:
        raise SystemExit('ui/tokens.css has no --sg-%s: the art needs it' % ', --sg-'.join(missing))
    return {t: tuple(int(found[t][i:i + 2], 16) for i in (0, 2, 4)) for t in TOKENS}


def css_number(css, name):
    m = re.search(r'--sg-%s:\s*([0-9.]+)' % re.escape(name), css)
    if not m:
        raise SystemExit('ui/tokens.css has no --sg-%s' % name)
    return float(m.group(1))


def lerp(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def ramp(stops, t):
    t = min(1.0, max(0.0, t))
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        if t <= t1:
            return lerp(c0, c1, (t - t0) / ((t1 - t0) or 1))
    return stops[-1][1]


def vertical(size, stops):
    """An RGB image with a top-to-bottom gradient through (position, colour) stops."""
    w, h = size
    col = Image.new('RGB', (1, h))
    for y in range(h):
        col.putpixel((0, y), ramp(stops, y / max(1, h - 1)))
    return col.resize((w, h), Image.NEAREST)


def horizontal(size, stops):
    w, h = size
    row = Image.new('RGB', (w, 1))
    for x in range(w):
        row.putpixel((x, 0), ramp(stops, x / max(1, w - 1)))
    return row.resize((w, h), Image.NEAREST)


def alpha_ramp(size, stops, axis='y'):
    """An L (alpha) image ramped along one axis through (position, 0..1) stops."""
    w, h = size
    n = h if axis == 'y' else w
    line = Image.new('L', (1, n) if axis == 'y' else (n, 1))
    for i in range(n):
        t = i / max(1, n - 1)
        v = 0.0
        for (t0, a0), (t1, a1) in zip(stops, stops[1:]):
            if t <= t1:
                v = a0 + (a1 - a0) * (t - t0) / ((t1 - t0) or 1)
                break
        else:
            v = stops[-1][1]
        line.putpixel((0, i) if axis == 'y' else (i, 0), round(255 * min(1, max(0, v))))
    return line.resize((w, h), Image.BILINEAR)


def glow(size, centre, radius, colour, strength):
    """A soft round light (RGBA): colour at the centre fading to nothing at radius."""
    w, h = size
    layer = Image.new('L', (w, h), 0)
    small = max(1, int(radius / 8))
    d = ImageDraw.Draw(layer)
    cx, cy = centre
    for i in range(24, 0, -1):
        r = radius * i / 24
        a = strength * (1 - i / 24) ** 1.6
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=round(255 * a))
    layer = layer.filter(ImageFilter.GaussianBlur(small))
    out = Image.new('RGBA', (w, h), colour + (0,))
    out.putalpha(layer)
    return out


# ---------------------------------------------------------------- the pieces
def dither(img, amount=1.6, seed=7):
    """A little fixed noise, so long dark gradients don't band on 8-bit screens (same output on every build)."""
    import random
    rnd = random.Random(seed)
    w, h = img.size
    tile = Image.new('L', (64, 64))
    tile.putdata([max(0, min(255, round(128 + rnd.gauss(0, amount)))) for _ in range(64 * 64)])
    noise = Image.new('L', (w, h))
    for y in range(0, h, 64):
        for x in range(0, w, 64):
            noise.paste(tile, (x, y))
    rgb = img.convert('RGB')
    up = ImageChops.add(rgb, Image.merge('RGB', [noise] * 3), offset=-128)
    return up


def step(lo, hi):
    """A point() table: 255 at or below lo, 0 at or above hi, a straight ramp between."""
    return [255 if v <= lo else 0 if v >= hi else round(255 * (hi - v) / (hi - lo)) for v in range(256)]


# The icon's own colours (assets/icon.svg): its dark tile, the sun disc, the staff and its gold ends.
OURS = {'tile': (0x1c, 0x1a, 0x14), 'disc': (0xd9, 0xa4, 0x41), 'staff': (0xa3, 0x31, 0x1f), 'gold': (0xf0, 0xc7, 0x5e)}


def warm(c):
    """The UI tokens with the night colours and the sunset accents swapped for the icon's, so the installer's pages
    (art.nsh's SG_ colours) match the icon instead of Save Garage's purple and magenta."""
    c = dict(c)
    for name, rgb in (('night-950', (0x12, 0x10, 0x0b)), ('night-900', OURS['tile']), ('night-850', (0x24, 0x21, 0x19)),
                      ('night-800', (0x2c, 0x28, 0x1e)), ('night-750', (0x35, 0x30, 0x24)), ('night-700', (0x40, 0x3a, 0x2c)),
                      ('vice-magenta', OURS['staff']), ('coral', (0xc8, 0x6a, 0x2e)), ('tangerine', OURS['disc']),
                      ('sun-gold', OURS['gold'])):
        c[name] = rgb
    return c


def name_text(font_path, size_px, colour):
    """The app's name in two lines, centred, RGBA, in the installer's display font."""
    from PIL import ImageFont
    font = ImageFont.truetype(str(font_path), round(size_px * SS))
    lines = ['Wukong', 'Save Editor']
    pen = ImageDraw.Draw(Image.new('L', (1, 1)))
    boxes = [pen.textbbox((0, 0), t, font=font) for t in lines]
    gap = round(size_px * SS * 0.18)
    w = max(b[2] - b[0] for b in boxes)
    h = sum(b[3] - b[1] for b in boxes) + gap
    out = Image.new('RGBA', (w + 4 * SS, h + 4 * SS), colour + (0,))
    mask = Image.new('L', out.size, 0)
    d = ImageDraw.Draw(mask)
    y = 2 * SS
    for t, b in zip(lines, boxes):
        d.text(((out.width - (b[2] - b[0])) / 2 - b[0], y - b[1]), t, font=font, fill=255)
        y += b[3] - b[1] + gap
    out.putalpha(mask)
    return out.resize((round(out.width / SS), round(out.height / SS)), Image.LANCZOS)


def sidebar(c, size, s, icon, font_path):
    """The welcome and finish pages' sidebar: the icon's dark tile, a low gold sun, the icon and the app's name."""
    w, h = size
    out = vertical((w, h), [(0, c['night-950']), (0.45, OURS['tile']), (0.80, (0x3a, 0x2a, 0x16)),
                            (1, (0x6b, 0x45, 0x1c))]).convert('RGBA')
    sun_c = (w * 0.5, h * 0.98)
    out.alpha_composite(glow((w, h), sun_c, 150 * s, OURS['disc'], 0.55))
    out.alpha_composite(glow((w, h), sun_c, 70 * s, OURS['gold'], 0.45))
    out = dither(out).convert('RGBA')
    cx = w / 2
    isz = round(84 * s)
    iy = 0.27 * h
    out.alpha_composite(glow((w, h), (cx, iy), 90 * s, OURS['disc'], 0.22))
    ic = icon.resize((isz, isz), Image.LANCZOS)
    out.alpha_composite(ic, (round(cx - isz / 2), round(iy - isz / 2)))
    txt = name_text(font_path, 24 * s, OURS['gold'])
    out.alpha_composite(txt, (round(cx - txt.width / 2), round(iy + isz / 2 + 14 * s)))
    return out.convert('RGB')


def header(c, size, s, icon):
    """The right end of the progress page's header: the icon in a low gold glow, fading into the canvas."""
    w, h = size
    canvas = c['night-900']
    out = Image.new('RGBA', (w, h), canvas + (255,))
    out.alpha_composite(glow((w, h), (w * 0.62, h * 1.05), 70 * s, OURS['staff'], 0.40))
    out.alpha_composite(glow((w, h), (w * 0.62, h * 1.15), 44 * s, OURS['disc'], 0.32))
    isz = round(44 * s)
    ic = icon.resize((isz, isz), Image.LANCZOS)
    out.alpha_composite(ic, (round(w * 0.62 - isz / 2), round(h / 2 - isz / 2)))
    # fade the left end into the header's own colour, so the strip and the image are one surface
    fade = alpha_ramp((w, h), [(0, 1), (0.25, 0.0), (1, 0)], axis='x')
    flat = Image.new('RGBA', (w, h), canvas + (255,))
    out = Image.composite(flat, out, fade)
    return out.convert('RGB')


def horizon(c, size):
    """The line under the header: the staff's red into the sun's gold and out again (on the canvas colour)."""
    canvas = c['night-900']
    stops = [(0, canvas), (0.12, c['vice-magenta']), (0.50, c['coral']), (0.88, c['tangerine']), (1, canvas)]
    return horizontal(size, stops)


def display_font(app, out, weight, width):
    """Archivo at the UI's heading weight and width (--sg-display-weight, --sg-display-stretch) as a static TTF,
    renamed "Archivo SG" (the name the UI's CSS uses too). Licence: SIL OFL 1.1, no reserved names; the copyright and
    licence stay in the font's name table, and ui/fonts/Archivo-OFL.txt ships with the app."""
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer
    f = TTFont(app / 'ui' / 'fonts' / 'archivo-display.woff2')
    f.flavor = None
    axes = {a.axisTag: (a.minValue, a.maxValue) for a in f['fvar'].axes}
    loc = {'wght': min(max(weight, axes['wght'][0]), axes['wght'][1]), 'wdth': min(max(width, axes['wdth'][0]), axes['wdth'][1])}
    f = instancer.instantiateVariableFont(f, loc)
    name = f['name']
    keep = {0, 13, 14}
    name.names = [n for n in name.names if n.nameID in keep]
    for nid, text in ((1, 'Archivo SG'), (2, 'Regular'), (3, 'Archivo SG Regular (Wukong Save Editor installer)'),
                      (4, 'Archivo SG'), (6, 'ArchivoSG-Regular')):
        name.setName(text, nid, 3, 1, 0x409)
        name.setName(text, nid, 1, 0, 0)
    os2 = f['OS/2']
    os2.usWeightClass = 400                # one face, picked as "regular": GDI must not embolden it
    os2.fsSelection = (os2.fsSelection & ~0b1100001) | 0b1000000
    f['head'].macStyle = 0
    if 'STAT' in f:
        del f['STAT']
    path = out / 'ArchivoSG.ttf'
    f.save(path)
    return path, loc


def save_bmp(img, path):
    img.convert('RGB').save(path, format='BMP')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--app', required=True, type=Path, help='the app folder (build/<version>/Wukong Save Editor/app)')
    ap.add_argument('--icon', required=True, type=Path, help='the app icon as a PNG, 256 px')
    ap.add_argument('--out', required=True, type=Path)
    ap.add_argument('--preview', action='store_true')
    a = ap.parse_args()
    ui = a.app / 'ui'
    css = (ui / 'tokens.css').read_text('utf-8')
    c = warm(tokens(css))
    icon = Image.open(a.icon).convert('RGBA')
    a.out.mkdir(parents=True, exist_ok=True)
    font, loc = display_font(a.app, a.out, css_number(css, 'display-weight'), css_number(css, 'display-stretch'))

    sizes = {}
    for pct in SCALES:
        s = pct / 100
        sw, sh = round(SIDEBAR[0] * s), round(SIDEBAR[1] * s)
        hw, hh = round(HEADER[0] * s), round(HEADER[1] * s)
        side = sidebar(c, (sw, sh), s, icon, font)
        head = header(c, (hw, hh), s, icon)
        save_bmp(side, a.out / ('sidebar-%d.bmp' % pct))
        save_bmp(head, a.out / ('header-%d.bmp' % pct))
        sizes[pct] = (sw, sh, hw, hh)
        if a.preview and pct in (100, 200):
            side.save(a.out / ('preview-sidebar-%d.png' % pct))
            head.save(a.out / ('preview-header-%d.png' % pct))
    save_bmp(horizon(c, HORIZON), a.out / 'horizon.bmp')

    colours = dict(c)
    # line-1 and line-2 (white at 8% and 14%) over the canvas, flattened: GDI has no alpha for a static's colour
    colours['line-1'] = lerp(c['night-900'], (255, 255, 255), 0.08)
    colours['line-2'] = lerp(c['night-900'], (255, 255, 255), 0.14)
    lines = ['; Generated by installer/make_installer_art.py from the app\'s ui/tokens.css and icon: do not edit.',
             '; SG_<token> is RRGGBB (for SetCtlColors), SG_REF_<token> the same colour as a COLORREF (0x00BBGGRR).']
    for k, (r, g, b) in colours.items():
        name = k.upper().replace('-', '_')
        lines.append('!define SG_%s "%02X%02X%02X"' % (name, r, g, b))
        lines.append('!define SG_REF_%s 0x00%02X%02X%02X' % (name, b, g, r))
    lines.append('!define SG_DISPLAY_FONT "Archivo SG"  ; ArchivoSG.ttf: wght %g, wdth %g' % (loc['wght'], loc['wdth']))
    lines.append('!define SG_ART_FILES "%s"' % ' '.join(sorted(p.name for p in a.out.glob('*.bmp'))))
    # SG_PICK_<KIND> W H OUT: the smallest bitmap that covers a W x H control (the largest when none does), as its
    # file name without .bmp. Largest first, so the last one that still covers wins.
    for kind, idx in (('sidebar', (0, 1)), ('header', (2, 3))):
        order = sorted(sizes.items(), key=lambda kv: -kv[0])
        lines.append('!macro SG_PICK_%s _W _H _OUT' % kind.upper())
        lines.append('  StrCpy ${_OUT} "%s-%d"' % (kind, order[0][0]))
        for pct, v in order[1:]:
            lines.append('  ${If} ${_W} <= %d' % v[idx[0]])
            lines.append('  ${AndIf} ${_H} <= %d' % v[idx[1]])
            lines.append('    StrCpy ${_OUT} "%s-%d"' % (kind, pct))
            lines.append('  ${EndIf}')
        lines.append('!macroend')
    (a.out / 'art.nsh').write_text('\r\n'.join(lines) + '\r\n', 'utf-8')

    total = sum(p.stat().st_size for p in a.out.glob('*.bmp'))
    print('installer art in %s: %d bitmaps (%.1f MB), %s (%d KB), art.nsh' % (
        a.out, len(list(a.out.glob('*.bmp'))), total / 1e6, font.name, font.stat().st_size // 1024))


if __name__ == '__main__':
    main()
