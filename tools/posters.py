# SPDX-License-Identifier: MPL-2.0
"""The stations' posters (posters/, DESIGN.md), each printed in its station's own four inks: its ground, its two
colours and its key ink (src/stations.json, "inks"). The page prints the big one live, from the first two of these
(src/page/12-press.js), and shows the others as they are:

  KEY-plates.webp        its picture parted into plates, 720 px, its foot on the bottom edge: how much of the first
                         colour (red), the second (green) and the key ink (blue) goes where in dots, and the key
                         plate's drawing (LEVELS, in alpha: a line; a thing too thin to be seen by its outline, a
                         wire or a lattice, which is ink by day and the picture's paper by night; and the rest of
                         it: in that order up from nothing, so that an edge drawn soft never passes for something
                         else)
  KEY-call.svg           its call letters, as outlines in a face of its own
  KEY.webp               its poster for the wall, 440 x 572 px, with room at the top for the call letters, which the
                         page sets there, and KEY-night.webp for a device in its dark setting
  KEY-stamp.webp         its picture alone, small, for its preset, 130 px, and KEY-stamp-night.webp

and the one of the pages beside the radio (tools/site_pages.py), the logo's building in each page's own inks ("print",
"pages"): page-NAME.webp, 600 px, cut out, and page-NAME-night.webp, from the logo's plates (tools/logo.py, which prints
it in inks of its own). And grain.webp, the grain of the stock, which every flat colour of the site has.

  python3 tools/posters.py [KEY ...]               the small ones again, from the plates: every station's and page's, or those
  python3 tools/posters.py --cut KEY picture.png [drawing.png]
                                                   a picture (cut out, on a clear ground) into its plates, and the rest;
                                                   the drawing, lined up with it, is white where the key plate has a
                                                   line, a light grey (75%) on thin things, and black elsewhere:
                                                   by night a line is the ground's own ink, so a mast in outline
                                                   would fall to pieces
  python3 tools/posters.py --letters KEY face.ttf  its call letters in that face
  python3 tools/posters.py --sheets folder         the prints under the lock-screen pictures, for tools/icons.js, which
                                                   letters them
  python3 tools/posters.py --prints folder         those under the pictures of the posts on Updates, likewise: the ones
                                                   that folder's prints.json asks for (print_asked)

A new station's picture can come later: until it does, --cut KEY posters/plain-plates.webp gives it a transmitter hut
and its mast in its own inks. Needs numpy and Pillow, with scipy for a drawing and fontTools for the letters; nothing in
CI runs it (what it made is committed), and tools/test_page_data.py checks that every station on the dial has its
files."""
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
PLATES, WALL = 720, (440, 572)
LEVELS = 96, 208, 255  # what a plate's alpha says is there: a line, a thin thing, the rest of the picture
# The three screens of dots, at a printer's angles: the plate, its angle, its dots against the picture's own, and how
# far it lies out of register with the drawing, in dots
SCREENS = ((1, 75, 1, (.12, -.08)), (0, 15, 1, (-.14, .1)), (2, 45, .86, (0, 0)))
# What a picture has beside its building, left out of its stamp: right of this share of it, down to that one. 94.5's
# washing line ends at a lamp post, and a preset's strip, which covers a building's foot, left the lamp's hook on its own
ASIDE = {'fm945': ((.682, .955), (.765, 1))}


def rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], np.float32) / 255


def cut(picture, inks, drawing=None):
    """A picture on a clear ground as three plates and its drawing: the two colours first, the key ink for what they
    can't reach, each pixel's ink amounts the nonnegative ones that come nearest its own density."""
    im = Image.open(picture).convert('RGBA')
    ys, xs = np.where(np.asarray(im)[..., 3] > 40)
    side = max(xs.max() - xs.min(), ys.max() - ys.min()) * 1.05
    x0, y1 = (xs.min() + xs.max() - side) / 2, ys.max() - side * .006

    def square(im, k=1):
        return im.crop([round(v * k) for v in (x0, y1 - side, x0 + side, y1)]).resize((PLATES, PLATES), Image.LANCZOS)
    on = im.getchannel('A')
    if drawing:
        d = Image.open(drawing).convert('L')
        on = on.resize(d.size, Image.LANCZOS)
        on.paste(LEVELS[1], mask=d.point(lambda v: 255 * (150 < v <= 222)))
        on.paste(LEVELS[0], mask=d.point(lambda v: 255 * (v > 222)))
        on = without_slivers(on)
    a = np.asarray(square(im)).astype(np.float32) / 255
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
    c = np.clip((c * np.clip(1 - over * .35, 0, 1)[..., None] - .03) * 1.3, 0, 1)
    plates = np.dstack([c, np.clip((left - .06) * 1.18, 0, 1)])
    plates = np.where(alpha[..., None] > .02, plates, 0)
    on = np.clip((np.asarray(square(on, on.width / im.width)).astype(int) + 4) // 8 * 8, 0, 255).astype(np.uint8)  # in 33 steps, for a file a third smaller
    return Image.fromarray(np.dstack([(plates * 255).astype(np.uint8), on]), 'RGBA')


def without_slivers(on):
    """Its slivers taken for lines: bits of the picture along its outside, shut in by the drawing and no wider than a
    hair or no bigger than a speck, which by night would lie round it as crumbs of paper."""
    from scipy import ndimage
    v = np.asarray(on).copy()
    bits, n = ndimage.label(v > 222)
    each = range(n + 1)
    wide = ndimage.maximum(ndimage.distance_transform_edt(v > 222), bits, each)
    inside = ndimage.minimum(ndimage.distance_transform_edt(v > 40), bits, each)
    gone = ((wide < 3) | (np.bincount(bits.ravel()) < 90)) & (inside < 14)
    gone[0] = False
    v[gone[bits]] = LEVELS[0]
    return Image.fromarray(v)


def ramp(a, b, v):
    """0 below a, 1 above b and a straight run between, as an edge of the drawing is read."""
    return np.clip((v - a) / (b - a), 0, 1)


def moved(a, across, down):
    """A plate laid a few pixels off, with nothing coming round from its far edge."""
    h, w = a.shape
    return np.pad(a, 8)[8 - down:8 - down + h, 8 - across:8 - across + w]


def dots(amount, cell, angle, x, y):
    """A halftone: the amount of ink at each point as dots of it, cell apart, on a screen turned by angle."""
    t = math.radians(angle)
    u, v = (x * math.cos(t) + y * math.sin(t)) * 2 * math.pi / cell, (y * math.cos(t) - x * math.sin(t)) * 2 * math.pi / cell
    return np.clip((amount * 1.06 - .03 - .5 + .25 * (np.cos(u) + np.cos(v))) * cell / 1.7 + .5, 0, 1) * (amount > .015)


def printed(plates, inks, size, at, cell, night=False, wave=0, cut_out=False, solid=1.1, ring=(.5, .42)):
    """A poster, size (across, down) in px: the ground, a transmitter's waves on it (wave px apart; 0 for none), the
    picture's paper, its three inks in dots and its drawing. at is where the picture's square stands: its left, its
    top, its side; ring is where on it the waves come from, in parts of its side. By night the key ink is the ground. Drawn at twice the size. cut_out leaves the ground clear, and an
    ink over solid has no pinholes left in it, which in a small print are only noise."""
    w, h = size[0] * 2, size[1] * 2
    y, x = np.mgrid[0:h, 0:w].astype(np.float32) / 2
    ground, first, second, key = map(rgb, inks)
    sheet = Image.new('RGBA', (w, h))
    sheet.paste(plates.resize((round(at[2] * 2),) * 2, Image.LANCZOS), (round(at[0] * 2), round(at[1] * 2)))
    p = np.asarray(sheet).astype(np.float32) / 255
    whole, clear = ramp(.12, .3, p[..., 3]), ramp(.42, .54, p[..., 3])  # all of the picture, and what's inside its outline
    on = clear if night else whole  # by night an outline is the ground's own ink, so its paper is cut to the inside of it
    line = (whole * (1 - (clear if night else ramp(.85, .95, p[..., 3]))))[..., None]
    out = np.ones((h, w, 3), np.float32) * (key if night else ground)
    if wave:
        r = np.hypot(x - at[0] - at[2] * ring[0], y - at[1] - at[2] * ring[1])
        ring = np.clip((.5 + .5 * np.cos(r * 2 * math.pi / wave)) * 1.5 - .62, 0, 1) * .55 * np.clip(1.25 - r / (max(size) * .95), 0, 1)
        d = dots(ring, cell * 1.25, 22, x, y)[..., None]
        out = out * (1 - d) + d * (key * .74 + first * .26 if night else ground * .82 + first * .18)
    paper = rgb(PAPER_NIGHT if night else PAPER)
    out = out * (1 - on[..., None]) + paper * on[..., None]
    for plate, angle, k, slip in SCREENS:
        ink = moved(p[..., plate] * on, *(round(v * cell * 2) for v in slip)) * (on if night else 1)
        d = dots(np.where(ink > solid, 1.15, ink), cell * k, angle, x, y)[..., None]
        out *= 1 - d * (1 - np.clip((first, second, key)[plate] / rgb(PAPER), 0, 1))
    out = out * (1 - line) + key * line
    if cut_out:
        out = np.dstack([out, on])
    return Image.fromarray((out.clip(0, 1) * 255).astype(np.uint8)).resize(size, Image.LANCZOS)


def wavelength(station):
    """How far apart a station's waves stand on its small poster: on AM as its own wavelength goes, closer up the dial."""
    return 30000 / station['f'] if station['band'] == 'AM' else 26 if station['band'] == 'SW' else 20


def print_small(station):
    key, inks = station['key'], station['inks']
    plates = Image.open(OUT / f'{key}-plates.webp').convert('RGBA')
    small = plates.copy()
    for x, y in ASIDE.get(key, ()):
        small.paste((0, 0, 0, 0), (round(x * PLATES), 0, PLATES, round(y * PLATES)))
    for night in (False, True):
        end = '-night.webp' if night else '.webp'
        printed(plates, inks, WALL, (22, 176, 396), 5.2, night, wavelength(station)).save(OUT / (key + end), quality=78, method=6)
        printed(small, inks, (130, 130), (5, 10, 120), 3.5, night).save(OUT / (key + '-stamp' + end), quality=76, method=6)
    print(key, *(f'{f.name} {f.stat().st_size}' for f in sorted(OUT.glob(f'{key}[-.]*'))))


def print_page(name):
    """A page's picture, the logo's building, cut out: the page lays the ground and the needle's waves under it."""
    plates = Image.open(ROOT / 'icons' / 'logo-plates.webp').convert('RGBA')
    for night in (False, True):
        f = OUT / f"page-{name}{'-night' if night else ''}.webp"
        printed(plates, TABLE['print']['pages'][name], (600, 600), (0, 0, 600), 6, night, cut_out=True, solid=.97).save(f, quality=76, method=6)
        print(f.name, f.stat().st_size)


def print_grain():
    """The grain of the stock, a tile 256 px square that repeats, laid over every flat colour of the site: fibres and
    flecks a little darker or lighter than what they lie on, black or white by how much."""
    rng, k = np.random.default_rng(1936), np.fft.fftfreq(256)
    fx, fy = np.meshgrid(k, k)

    def cloud(across, down):
        v = np.fft.ifft2(np.fft.fft2(rng.normal(size=(256, 256))) * np.exp(-((fx * across) ** 2 + (fy * down) ** 2) * 20)).real
        return v / v.std()
    v = cloud(.5, .5) * .6 + cloud(2.6, .8) * .4 + cloud(9, 7) * .22
    for n, size, much in ((46, 1, -3.4), (30, 1, 3.2), (9, 2, -3)):
        for x, y in rng.integers(0, 256, (n, 2)):
            v[np.ix_([y, (y + size - 1) % 256], [x, (x + size) % 256])] += much
    a = np.clip(np.round(np.abs(v) * 2) / 2 * .02, 0, .12)
    tile = np.dstack([np.repeat((v > 0)[..., None], 3, 2) * 255, a * 255]).astype(np.uint8)
    Image.fromarray(tile, 'RGBA').save(OUT / 'grain.webp', lossless=True, quality=100, method=6)
    print('grain.webp', (OUT / 'grain.webp').stat().st_size)


def print_sheets(folder):
    """Each station's picture again as tools/icons.js needs it, with room for the lettering, standing on the strip of dial
    along its foot: KEY.png, 512 px, for a phone's lock screen; and for a link to the station KEY-wide.png, 1200 x 630 px,
    or, for one of the two that share a frequency by the sun, KEY-half.png, half of that, the night's in its night inks."""
    for s in TABLE['stations']:
        plates, wave = Image.open(OUT / f"{s['key']}-plates.webp").convert('RGBA'), wavelength(s)
        printed(plates, s['inks'], (512, 512), (194, 130, 304), 5.6, wave=wave).save(folder / f"{s['key']}.png")
        if 'sun' in s:
            printed(plates, s['inks'], (600, 630), (118, 165, 364), 6.4, night=s['sun'] == 'night', wave=wave * 1.25).save(folder / f"{s['key']}-half.png")
        else:
            printed(plates, s['inks'], (1200, 630), (652, 30, 500), 8, wave=wave * 1.6).save(folder / f"{s['key']}-wide.png")


def feed_plates():
    """RSS's logo as a building's plates are, on the grid of its 24 (src/logos/rss.svg): its dot and its two quarter rings, in
    the first colour, the key ink shading each toward its lower edge, inside a drawn line."""
    n = PLATES * 2
    y, x = np.mgrid[0:n, 0:n].astype(np.float32) / n * 25.6 - .8  # with room round it for the line
    r, dot = np.hypot(x, 24 - y), np.hypot(x - 3.292, y - 20.708)
    inside = np.maximum(3.292 - dot, np.minimum(np.minimum(x, 24 - y), np.maximum(2.332 - abs(r - 13.577), 2.4 - abs(r - 21.6))))  # how far in from an edge, less than 0 outside
    low = np.where(dot < 3.4, .5 + (y - 20.708 - (x - 3.292)) / 9.3, np.where(r < 17, (15.909 - r) / 4.664, (24 - r) / 4.8)).clip(0, 1)
    on = np.where(inside > .3, LEVELS[2], np.where(inside > -.12, LEVELS[0], 0))
    plates = np.dstack([np.where(inside > 0, v, 0) * 255 for v in (.62 + .38 * low, low * 0, np.clip(low * 1.5 - .86, 0, .62))] + [on]).astype(np.uint8)
    return Image.fromarray(plates, 'RGBA').resize((PLATES, PLATES), Image.BOX)


def fog(size, foot, cell):
    """Fog lying over a print, as a mask for the paper that shows through there: banks of it in dots, thickest near the
    ground, foot px down."""
    w, h = size[0] * 2, size[1] * 2
    y, x = np.mgrid[0:h, 0:w].astype(np.float32) / 2
    much = sum(a * np.exp(-((y - foot + up + 7 * np.sin(x / 47 + up)) / thick) ** 2) * (.72 + .28 * np.sin(x / 71 + up * 2)) for up, thick, a in ((18, 22, 1), (78, 17, .85), (136, 13, .6)))
    return Image.fromarray((dots(np.clip(much, 0, .9), cell, 45, x, y) * 255).astype(np.uint8)).resize(size, Image.LANCZOS)


def print_asked(folder):
    """The prints that prints.json asks for, a list there: each a name, whose picture it is (a station's key, 'logo' or
    'rss'), its size, where the picture's square stands on it, how far apart its dots are, whether it's by night, and
    whether fog lies over it."""
    of, print_ = {s['key']: s for s in TABLE['stations']}, TABLE['print']
    for name, key, size, at, cell, night, foggy in json.loads((folder / 'prints.json').read_text(encoding='utf-8')):
        if key == 'rss':
            plates, inks, wave, ring = feed_plates(), print_['pages']['updates'], 58, (.16, .84)
        elif key == 'logo':
            plates, inks, wave, ring = Image.open(ROOT / 'icons' / 'logo-plates.webp').convert('RGBA'), print_['logo'], 62, (.5, .2864)
        else:
            plates, inks, wave, ring = Image.open(OUT / f'{key}-plates.webp').convert('RGBA'), of[key]['inks'], wavelength(of[key]) * at[2] / 320, (.5, .42)
        im = printed(plates, inks, size, at, cell, night, wave, ring=ring)
        if foggy:
            im.paste(PAPER_NIGHT if night else PAPER, mask=fog(size, at[1] + at[2], cell * 1.3))
        im.save(folder / f'{name}.png')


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
    ap.add_argument('--cut', nargs='+', metavar='KEY PICTURE [DRAWING]')
    ap.add_argument('--letters', nargs=2, metavar=('KEY', 'FACE'))
    ap.add_argument('--sheets', type=Path, metavar='FOLDER')
    ap.add_argument('--prints', type=Path, metavar='FOLDER')
    a = ap.parse_args()
    if a.sheets:
        return print_sheets(a.sheets)
    if a.prints:
        return print_asked(a.prints)
    stations, pages = {s['key']: s for s in TABLE['stations']}, TABLE['print']['pages']
    if a.letters:
        letters(stations[a.letters[0]], a.letters[1])
    if a.cut:
        key, picture, *drawing = a.cut
        plates = Image.open(picture) if picture.endswith('-plates.webp') else cut(picture, stations[key]['inks'], *drawing)
        plates.save(OUT / f'{key}-plates.webp', quality=82, alpha_quality=100, method=6)
        a.keys = [key]
    if a.cut or not a.letters:
        for key in a.keys or [*stations, *pages, 'grain']:
            print_small(stations[key]) if key in stations else print_page(key) if key in pages else print_grain()


if __name__ == '__main__':
    main()
