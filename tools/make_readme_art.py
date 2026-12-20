# Wukong Save Editor - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Draw the README's banner and footer (our own art: staff, sun disc, auspicious clouds, misty peaks; the icon's
colours) as SVG, and render them to PNG with the installed Edge (Playwright).
Usage: python tools/make_readme_art.py . docs/art"""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

repo, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
FONT = (repo / 'ui' / 'fonts' / 'archivo-display.woff2').as_uri()

GOLD, GOLD2, RED, INK = '#d9a441', '#f0c75e', '#a3311f', '#1c1a14'


def cloud(x, y, s, op, fill='none'):
    """A ruyi cloud: three linked spirals and a tail, stroked in gold."""
    return f'''<g transform="translate({x} {y}) scale({s})" opacity="{op}" fill="{fill}" stroke="{GOLD2}"
  stroke-width="{3.2 / s:.2f}" stroke-linecap="round" stroke-linejoin="round">
  <path d="M-62 14 C-78 14 -82 -4 -68 -10 C-70 -28 -46 -36 -36 -22 C-30 -42 -2 -46 6 -26
           C14 -40 40 -36 40 -16 C56 -20 66 -4 54 8 C70 10 72 26 58 28 L-40 28 C-58 28 -66 20 -62 14 Z"/>
  <path d="M-36 -22 c 8 2 10 14 2 18 c -6 3 -12 -2 -9 -7 c 2 -3 6 -2 6 1"/>
  <path d="M6 -26 c 9 3 11 16 2 21 c -7 3 -13 -3 -10 -8 c 2 -3 7 -3 7 1"/>
  <path d="M40 -16 c 7 3 8 13 1 16 c -5 2 -10 -2 -7 -6 c 2 -2 5 -1 5 1"/>
  <path d="M58 28 c 18 0 30 -6 40 -16"/>
</g>'''


def peaks(w, base, layers):
    """Ink-wash mountain layers: (points, colour, opacity) from far to near."""
    out = []
    for pts, col, op in layers:
        d = 'M0 %d ' % base + ' '.join('L%d %d' % p for p in pts) + ' L%d %d Z' % (w, base)
        out.append(f'<path d="{d}" fill="{col}" opacity="{op}"/>')
    return '\n'.join(out)


def staff(cx, cy, length, width, angle):
    x, y, cap = cx - width / 2, cy - length / 2, length * 0.13
    return f'''<g transform="rotate({angle} {cx} {cy})">
  <rect x="{x}" y="{y}" width="{width}" height="{length}" rx="{width / 2}" fill="{RED}"/>
  <rect x="{x}" y="{y}" width="{width}" height="{cap}" rx="{width / 3}" fill="{GOLD2}"/>
  <rect x="{x}" y="{y + length - cap}" width="{width}" height="{cap}" rx="{width / 3}" fill="{GOLD2}"/>
  <rect x="{x + width * 0.2}" y="{y + cap + 6}" width="{width * 0.6}" height="3" rx="1.5" fill="{GOLD2}" opacity=".55"/>
  <rect x="{x + width * 0.2}" y="{y + length - cap - 9}" width="{width * 0.6}" height="3" rx="1.5" fill="{GOLD2}" opacity=".55"/>
</g>'''


HEAD = '''<?xml version="1.0" encoding="UTF-8"?>
<!-- Wukong Save Editor README art (GPL-3.0, this project's own drawing; no game artwork): {what}. -->
'''


def banner():
    W, H = 1280, 380
    hills = peaks(W, H, [
        ([(0, 300), (90, 286), (170, 296), (260, 278), (340, 292), (430, 280), (520, 290), (610, 262), (720, 236),
          (820, 196), (900, 222), (1000, 184), (1080, 214), (1180, 192), (1280, 220)], '#5b4630', .55),
        ([(0, 322), (110, 304), (200, 316), (300, 298), (380, 312), (470, 300), (560, 306), (660, 270), (760, 284),
          (860, 252), (950, 280), (1050, 246), (1150, 272), (1280, 254)], '#3a2c1d', .85),
        ([(0, 334), (130, 308), (240, 326), (330, 300), (440, 322), (560, 310), (680, 332), (790, 304), (900, 326),
          (1010, 298), (1120, 320), (1280, 306)], '#211910', 1),
    ])
    return HEAD.format(what='the banner') + f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
<defs>
  <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#16120d"/><stop offset=".62" stop-color="#2b2014"/><stop offset="1" stop-color="#3b2a17"/>
  </linearGradient>
  <radialGradient id="glow" cx=".5" cy=".5" r=".5">
    <stop offset="0" stop-color="{GOLD2}" stop-opacity=".55"/><stop offset=".55" stop-color="{GOLD}" stop-opacity=".16"/>
    <stop offset="1" stop-color="{GOLD}" stop-opacity="0"/>
  </radialGradient>
  <linearGradient id="mist" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#e8d3a8" stop-opacity="0"/><stop offset="1" stop-color="#e8d3a8" stop-opacity=".10"/>
  </linearGradient>
  <clipPath id="frame"><rect width="{W}" height="{H}" rx="22"/></clipPath>
  <style>@font-face{{font-family:Archivo;src:url("{FONT}") format("woff2")}}
    .t{{font-family:Archivo,"Segoe UI",Arial,sans-serif;font-weight:800;letter-spacing:.5px}}
    .s{{font-family:Archivo,"Segoe UI",Arial,sans-serif;font-weight:500;letter-spacing:2.2px}}</style>
</defs>
<g clip-path="url(#frame)">
<rect width="{W}" height="{H}" fill="url(#sky)"/>
<circle cx="1020" cy="168" r="250" fill="url(#glow)"/>
<circle cx="1020" cy="168" r="118" fill="{GOLD}"/>
<circle cx="1020" cy="168" r="118" fill="none" stroke="{GOLD2}" stroke-width="3" opacity=".5"/>
{cloud(1185, 96, 1.0, .55)}
{cloud(860, 62, .62, .35)}
{hills}
<rect y="200" width="{W}" height="{H - 200}" fill="url(#mist)"/>
{staff(1020, 168, 330, 30, 45)}
{cloud(930, 300, 1.25, .8, '#211910')}
{cloud(1190, 318, .9, .6, '#211910')}
{cloud(150, 318, .8, .4, '#211910')}
<text x="72" y="148" class="t" font-size="74" fill="#f6ead2">Wukong Save Editor</text>
<rect x="74" y="172" width="86" height="5" rx="2.5" fill="{RED}"/>
<rect x="166" y="172" width="22" height="5" rx="2.5" fill="{GOLD2}"/>
<text x="74" y="222" class="s" font-size="25" fill="#e2c88f">SAVE EDITOR FOR BLACK MYTH: WUKONG ON PS5</text>
<text x="74" y="258" class="s" font-size="19" fill="#b69a6a">No jailbreak · Free and open source</text>
</g>
</svg>
'''


def footer():
    W, H = 1280, 150
    hills = peaks(W, H, [
        ([(0, 104), (120, 88), (230, 100), (340, 78), (450, 96), (560, 86), (680, 100), (800, 80), (910, 98),
          (1030, 70), (1140, 92), (1280, 82)], '#5b4630', .55),
        ([(0, 128), (140, 112), (260, 124), (380, 106), (500, 120), (640, 110), (780, 126), (900, 108), (1030, 122),
          (1160, 104), (1280, 116)], '#211910', 1),
    ])
    return HEAD.format(what='the footer') + f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
<defs><clipPath id="frame"><rect width="{W}" height="{H}" rx="18"/></clipPath>
<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#16120d"/><stop offset="1" stop-color="#3b2a17"/></linearGradient>
<radialGradient id="glow" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="{GOLD2}" stop-opacity=".45"/>
<stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></radialGradient>
<style>@font-face{{font-family:Archivo;src:url("{FONT}") format("woff2")}}
.s{{font-family:Archivo,"Segoe UI",Arial,sans-serif;font-weight:500;letter-spacing:2px}}</style></defs>
<g clip-path="url(#frame)">
<rect width="{W}" height="{H}" fill="url(#sky)"/>
<circle cx="1090" cy="62" r="90" fill="url(#glow)"/>
<circle cx="1090" cy="62" r="36" fill="{GOLD}"/>
{cloud(960, 52, .5, .45)}
{hills}
{staff(1090, 62, 120, 11, 45)}
{cloud(1190, 118, .55, .7, '#211910')}
<text x="64" y="66" class="s" font-size="22" fill="#e2c88f">MAY YOUR SAVES BE SAFE ON THE JOURNEY WEST</text>
<text x="64" y="96" class="s" font-size="16" fill="#b69a6a">Free software · GNU GPL v3 · Not affiliated with Game Science or Sony</text>
</g>
</svg>
'''


with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge', headless=True)
    for name, svg, (w, h) in (('banner', banner(), (1280, 380)), ('footer', footer(), (1280, 150))):
        # the committed SVG names the font plainly; the render loads it from ui/fonts
        (out / (name + '.svg')).write_text(svg.replace(FONT, '../../ui/fonts/archivo-display.woff2'), 'utf-8')
        page = b.new_page(viewport={'width': w, 'height': h}, device_scale_factor=2)
        page.set_content('<html><body style="margin:0;background:transparent">'
                         + svg.split('-->', 1)[1].replace('<?xml version="1.0" encoding="UTF-8"?>', '') + '</body></html>')
        page.wait_for_timeout(500)
        page.screenshot(path=str(out / (name + '.png')), omit_background=True,
                        clip={'x': 0, 'y': 0, 'width': w, 'height': h})
        page.close()
        print('saved', name)
    b.close()
