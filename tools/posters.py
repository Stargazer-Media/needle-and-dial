# SPDX-License-Identifier: MPL-2.0
"""The stations' posters (posters/, DESIGN.md), each printed in its station's own four inks: its ground, its two
colours and its key ink (src/stations.json, "inks"). The page prints the big one live, from the first two of these
(src/page/12-press.js), and shows the others as they are:

  KEY-plates.webp        its picture parted into plates, 720 px: how much of the first colour (red), the second
                         (green) and the key ink (blue) goes where, and the picture's outline (alpha)
  KEY-call.svg           its call letters, as outlines in a face of its own
  KEY.webp               its small poster, 440 px, for the list, and KEY-night.webp for a device in its dark setting
  KEY-stamp.webp         a smaller one, 130 px, for its preset, and KEY-stamp-night.webp

and the one of the pages beside the radio (tools/site_pages.py), a transmitter hut and its mast, in each page's own
inks ("print", "pages"): page-NAME.webp, 600 px, and page-NAME-night.webp, from plain-plates.webp.

  python3 tools/posters.py [KEY ...]               the small ones again, from the plates: every station's and page's, or those
  python3 tools/posters.py --cut KEY picture.png   a picture (cut out, on a clear ground) into its plates, and the rest
  python3 tools/posters.py --letters KEY face.ttf  its call letters in that face
  python3 tools/posters.py --sheets folder         the prints under the lock-screen pictures and the share picture, for
                                                   tools/icons.js, which letters them

A new station's picture can come later: until it does, --cut KEY posters/plain-plates.webp gives it a transmitter hut
and its mast in its own inks. Needs numpy and Pillow, and fontTools for the letters; nothing in CI runs it (what it
made is committed), and tools/test_page_data.py checks that every station on the dial has its files."""
import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'posters'
TABLE = json.loads((ROOT / 'src' / 'stations.json').read_text(encoding='utf-8'))
PAPER, PAPER_NIGHT = TABLE['print']['paper'], TABLE['print']['night']  # by day, and what shows through a night print
PLATES = 720
# The three screens of dots, at a printer's angles: the plate, its angle, its dots against the picture's own
SCREENS = ((1, 75, 1), (0, 15, 1), (2, 45, .86))


def rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], np.float32) / 255


def cut(picture, inks):
    """A picture on a clear ground as three plates and its outline: the two colours first, the key ink for what they
    can't reach, each pixel's ink amounts the nonnegative ones that come nearest its own density."""
    im = Image.open(picture).convert('RGBA')
    ys, xs = np.where(np.asarray(im)[..., 3] > 40)
    side = max(xs.max() - xs.min(), ys.max() - ys.min()) * 1.09
    x0, y1 = (xs.min() + xs.max() - side) / 2, ys.max() + side * .045
    im = im.crop((round(x0), round(y1 - side), round(x0 + side), round(y1))).resize((PLATES, PLATES), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32) / 255
    paper, alpha = rgb(PAPER), a[..., 3]
    want = -np.log(np.clip(np.clip(a[..., :3] * 1.16 + .015, .02, 1) / paper, .02, 1))
    inked = np.stack([-np.log(np.clip(rgb(c) / paper, .02, .995)) for c in inks[1:]], 1)
    two, key = inked[:, :2], inked[:, 2]
    gram = two.T @ two + np.eye(2, dtype=np.float32) * .01
    step, pull = np.linalg.eigvalsh(gram).max() * 1.05, np.minimum(want, 1.35) @ two
    c = np.zeros(alpha.shape + (2,), np.float32)
    for _ in range(80):
        c = np.clip(c - (c @ gram - pull + .015) / step, 0, 1)
    left = np.clip(want - c @ two.T, 0, None) @ key / (key @ key)
    left = np.where(c.sum(-1) > .05, np.clip((left - .05) * 1.35, 0, 1), left)
    over = np.clip((c @ two.T - want).max(-1), 0, 1)
    c = np.clip((c * np.clip(1 - over * .35, 0, 1)[..., None] - .03) * 1.12, 0, 1)
    plates = np.dstack([c, np.clip((left - .06) * 1.18, 0, 1)])
    plates = np.where(alpha[..., None] > .02, plates, 0)
    return Image.fromarray((np.dstack([plates, alpha]) * 255).astype(np.uint8), 'RGBA')


def dots(amount, cell, angle, x, y):
    """A halftone: the amount of ink at each point as dots of it, cell apart, on a screen turned by angle."""
    t = math.radians(angle)
    u, v = (x * math.cos(t) + y * math.sin(t)) * 2 * math.pi / cell, (y * math.cos(t) - x * math.sin(t)) * 2 * math.pi / cell
    return np.clip((amount * 1.06 - .03 - .5 + .25 * (np.cos(u) + np.cos(v))) * cell / 1.7 + .5, 0, 1) * (amount > .015)


def printed(plates, inks, side, box, cell, night=False, wave=0):
    """A square poster, side px: the ground, a transmitter's waves on it (wave px apart; 0 for none), the picture's
    paper, and its three inks in dots. By night the key ink is the ground. Drawn at twice the size."""
    n = side * 2
    y, x = np.mgrid[0:n, 0:n].astype(np.float32) / 2
    ground, first, second, key = map(rgb, inks)
    sheet = Image.new('RGBA', (n, n))
    sheet.paste(plates.resize((round(box[2] * 2),) * 2, Image.LANCZOS), (round(box[0] * 2), round(box[1] * 2)))
    p = np.asarray(sheet).astype(np.float32) / 255
    base = key if night else ground
    out = np.ones((n, n, 3), np.float32) * base
    if wave:
        r = np.hypot(x - box[0] - box[2] * .5, y - box[1] - box[2] * .42)
        ring = np.clip((.5 + .5 * np.cos(r * 2 * math.pi / wave)) * 1.5 - .62, 0, 1) * .55 * np.clip(1.25 - r / (side * .95), 0, 1)
        d = dots(ring, cell * 1.25, 22, x, y)[..., None]
        out = out * (1 - d) + d * (key * .74 + first * .26 if night else ground * .82 + first * .18)
    alpha = p[..., 3:]
    out = out * (1 - alpha) + rgb(PAPER_NIGHT if night else PAPER) * alpha
    for plate, angle, k in SCREENS:
        d = dots(p[..., plate] * p[..., 3], cell * k, angle, x, y)[..., None]
        out *= 1 - d * (1 - np.clip((first, second, key)[plate] / rgb(PAPER), 0, 1))
    return Image.fromarray((out.clip(0, 1) * 255).astype(np.uint8)).resize((side, side), Image.LANCZOS)


def wavelength(station):
    """How far apart a station's waves stand on its small poster: on AM as its own wavelength goes, closer up the dial."""
    return 30000 / station['f'] if station['band'] == 'AM' else 26 if station['band'] == 'SW' else 20


def print_small(station):
    key, inks = station['key'], station['inks']
    plates = Image.open(OUT / f'{key}-plates.webp').convert('RGBA')
    for night in (False, True):
        end = '-night.webp' if night else '.webp'
        printed(plates, inks, 440, (26, 22, 388), 5.2, night, wavelength(station)).save(OUT / (key + end), quality=78, method=6)
        printed(plates, inks, 130, (8, 6.5, 117), 3.5, night).save(OUT / (key + '-stamp' + end), quality=76, method=6)
    print(key, *(f'{f.name} {f.stat().st_size}' for f in sorted(OUT.glob(f'{key}[-.]*'))))


def print_page(name):
    plates = Image.open(OUT / 'plain-plates.webp').convert('RGBA')
    for night in (False, True):
        f = OUT / f"page-{name}{'-night' if night else ''}.webp"
        printed(plates, TABLE['print']['pages'][name], 600, (26, 22, 548), 6, night, 40).save(f, quality=76, method=6)
        print(f.name, f.stat().st_size)


def print_sheets(folder):
    """Each station's picture again at the sizes tools/icons.js needs: 512 px with room for the lettering (KEY.png), and
    a small poster for the share picture, 240 px (KEY-240.png)."""
    for s in TABLE['stations']:
        plates = Image.open(OUT / f"{s['key']}-plates.webp").convert('RGBA')
        printed(plates, s['inks'], 512, (190, 134, 304), 5.6, wave=wavelength(s)).save(folder / f"{s['key']}.png")
        printed(plates, s['inks'], 240, (14, 12, 212), 4.4, wave=wavelength(s) * .6).save(folder / f"{s['key']}-240.png")


def letters(station, face):
    """The call letters as one outline, 1,000 units wide, for the page to ink."""
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.ttLib import TTFont
    font = TTFont(face)
    glyphs, names, widths, x, at = font.getGlyphSet(), font.getBestCmap(), font['hmtx'], 0, []
    for ch in station['call']:
        at.append((names[ord(ch)], x))
        x += widths[names[ord(ch)]][0]
    bounds = BoundsPen(glyphs)
    for g, dx in at:
        glyphs[g].draw(TransformPen(bounds, (1, 0, 0, 1, dx, 0)))
    x0, y0, x1, y1 = bounds.bounds
    k, pen = 1000 / (x1 - x0), SVGPathPen(glyphs, ntos=lambda v: str(round(v)))
    for g, dx in at:
        glyphs[g].draw(TransformPen(pen, (k, 0, 0, -k, (dx - x0) * k, y1 * k)))
    h = round((y1 - y0) * k)
    (OUT / f"{station['key']}-call.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 {h}" width="1000" height="{h}"><path d="{pen.getCommands()}"/></svg>', encoding='utf-8')


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('keys', nargs='*')
    ap.add_argument('--cut', nargs=2, metavar=('KEY', 'PICTURE'))
    ap.add_argument('--letters', nargs=2, metavar=('KEY', 'FACE'))
    ap.add_argument('--sheets', type=Path, metavar='FOLDER')
    a = ap.parse_args()
    if a.sheets:
        return print_sheets(a.sheets)
    stations = {s['key']: s for s in TABLE['stations']}
    if a.letters:
        letters(stations[a.letters[0]], a.letters[1])
    if a.cut:
        key, picture = a.cut
        plates = Image.open(picture) if picture.endswith('-plates.webp') else cut(picture, stations[key]['inks'])
        plates.save(OUT / f'{key}-plates.webp', quality=82, alpha_quality=90, method=5)
        print_small(stations[key])
    elif not a.letters:
        for key in a.keys or [*stations, *TABLE['print']['pages']]:
            print_small(stations[key]) if key in stations else print_page(key)


if __name__ == '__main__':
    main()
