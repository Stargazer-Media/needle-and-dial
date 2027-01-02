# SPDX-License-Identifier: MPL-2.0
"""The logo (DESIGN.md): the needle as a red tower with its ring on top, standing through the dial, a long low house
whose windows are a ruler's marks. It's printed as the stations' posters are (tools/posters.py), from plates of its own,
icons/logo-plates.webp, 1080 px: how much of the needle's red, of slate and of the key ink goes where, and the drawing.

  python3 tools/logo.py
    icons/apple-touch-icon.png   180 px, square: a phone rounds its corners
    icons/app-192.png, app-512.png     the icon of the site put on a device as an app (docs/app.md), its corners rounded
    icons/app-mask.png           the same for Android, 512 px, which cuts an icon to a shape of its own: drawn smaller, so
                                 that none of the building is lost
    posters/mark.webp, mark-night.webp     the building alone, cut out, small, beside the site's name on every page
  python3 tools/logo.py --share FILE.png   the picture under the lettering of a shared link's, for tools/icons.js
  python3 tools/logo.py --press FOLDER     what the press page's files of it are made of, likewise: that picture twice as big
                                 (street.png), the logo whole on its ground (square.png), and its building alone by day and
                                 by night, cut out (logo.png, logo-night.png)

Where it's drawn from the same plates in other inks, big, on the pages beside the radio: tools/posters.py. In a browser's
tab it's icons/icon.svg, drawn again for 16 px, where these dots would be mud. Needs numpy, Pillow and scipy; nothing in
CI runs it (what it made is committed)."""
import argparse
import math
from pathlib import Path

import numpy as np
import posters as P
from PIL import Image, ImageDraw
from scipy import ndimage

INKS = GROUND, RED, SLATE, KEY = P.TABLE['print']['logo']      # WHOX's petrol, the needle's own red, slate and the key ink
# In parts of its plates' side: how far down the ring's middle is, the ground's far edge behind the house, and the house's
# foot on it
RING, FAR, FOOT = .2864, .8796, .9282
FIVE = 'whodunit', 'midnight', 'rocket', 'jukebox', 'laugh'     # the stations whose buildings the shared picture has


def plates(name='icons/logo'):
    return Image.open(P.ROOT / f'{name}-plates.webp').convert('RGBA')


def bolder(im, lines):
    """Plates for a small print: their drawing lines px heavier all round, and their inks nearer to all or nothing."""
    p = np.asarray(im).astype(np.float32) / 255
    near = ndimage.distance_transform_edt((p[..., 3] < .12) | (p[..., 3] > .9)) <= lines
    p[..., :3] = np.clip((p[..., :3] - .5) * 1.7 + .5, 0, 1) * (p[..., :3] > .02)
    p[..., 3] = np.where(near, P.LEVELS[0] / 255, p[..., 3])
    return Image.fromarray((p * 255).round().astype(np.uint8), 'RGBA')


class Sheet:
    """A sheet being made up, w x h px, worked at twice that: the ground first, then the buildings laid on it, each over
    what's behind it, and all of those printed at once."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.y, self.x = np.mgrid[0:h * 2, 0:w * 2].astype(np.float32) / 2
        self.ink, self.on, self.line, self.cell = np.zeros((h * 2, w * 2, 3), np.float32), *(np.zeros((h * 2, w * 2), np.float32) for _ in range(3))
        self.out = np.ones((h * 2, w * 2, 3), np.float32) * P.rgb(GROUND)

    def print_dots(self, amount, cell, angle, ink):
        self.out += P.dots(amount, cell, angle, self.x, self.y)[..., None] * (ink - self.out)

    def print_ground(self, far, ring, wave, cell, reach, thin):
        """The ground in slate from far px down, thinning toward the front, and over it the needle's waves, in light dots
        from the middle of its ring, wave px apart."""
        self.print_dots(np.where(self.y > far, .95 - thin * np.clip((self.y - far) / (self.h - far), 0, 1), 0), cell * 1.15, 45, P.rgb(SLATE))
        r = np.hypot(self.x - ring[0], self.y - ring[1])
        waves = np.clip((.5 + .5 * np.cos(r * 2 * math.pi / wave)) * 1.5 - .62, 0, 1) * .75 * np.clip(1.25 - r / reach, 0, 1)
        self.print_dots(np.where(self.y < far, waves, 0), cell * 1.2, 22, P.rgb(GROUND) * .46 + P.rgb(P.PAPER) * .54)

    def lay(self, im, left, top, side, cell):
        """A building's plates, side px across, to be printed in dots cell apart."""
        n = round(side * 2)
        p = np.asarray(im.resize((n, n), Image.LANCZOS)).astype(np.float32) / 255
        a, b = round(left * 2), round(top * 2)
        here = slice(max(b, 0), min(b + n, self.h * 2)), slice(max(a, 0), min(a + n, self.w * 2))
        p = p[here[0].start - b:here[0].stop - b, here[1].start - a:here[1].stop - a]
        paper = P.ramp(.12, .3, p[..., 3])
        self.ink[here] += (p[..., :3] - self.ink[here]) * paper[..., None]
        self.line[here] = self.line[here] * (1 - paper) + paper * (1 - P.ramp(.85, .95, p[..., 3]))
        self.on[here], self.cell[here] = np.maximum(self.on[here], paper), np.where(paper > .5, cell, self.cell[here])

    def print_buildings(self, solid=1):
        """What was laid: its paper, its three inks and its drawing. An ink over solid is printed solid: in small dots its
        last pinholes are only noise."""
        paper = P.rgb(P.PAPER)
        self.out += self.on[..., None] * (paper - self.out)
        for cell in np.unique(self.cell[self.cell > 0]):
            for plate, angle, k, slip in P.SCREENS:
                ink = P.moved(self.ink[..., plate] * self.on, *(round(v * cell * 2) for v in slip)) * self.on
                d = P.dots(np.where(ink > solid, 1.15, ink), cell * k, angle, self.x, self.y) * (self.cell == cell)
                self.out *= 1 - d[..., None] * (1 - np.clip(P.rgb(INKS[plate + 1]) / paper, 0, 1))
        self.out += self.line[..., None] * (P.rgb(KEY) - self.out)

    def finished(self):
        return Image.fromarray((self.out.clip(0, 1) * 255).round().astype(np.uint8)).resize((self.w, self.h), Image.LANCZOS)


def logo(k=1):
    """The logo whole, on its ground, 1080 px square: its building k times as big as it stands in the accounts' picture."""
    S, side = Sheet(1080, 1080), 886.5 * k
    left, top = 540 - side / 2, 540 - 486 * k
    S.print_ground(top + FAR * side, (540, top + RING * side), 128 * k, 19 * k, 1000, .55)
    S.lay(plates(), left, top, side, 19 * k)
    S.print_buildings()
    return S.finished()


def share(k=1):
    """The street of five stations' buildings, in the order they have on the dial, with the logo's standing over it, 1200 x
    630 px, or k times that: the name goes above the street."""
    S, far, tall = Sheet(1200 * k, 630 * k), 500 * k, 512 * k
    left, top = 940 * k - tall / 2, far + 22 * k - FOOT * tall
    S.print_ground(far, (940 * k, top + RING * tall), 74 * k, 10 * k, 1250 * k, .5)
    for i, key in enumerate(FIVE):
        S.lay(bolder(plates(f'posters/{key}'), 1.6), (40 + i * 128) * k, far + (6 - 128 * .994) * k, 128 * k, 5.2 * k)
    S.lay(plates(), left, top, tall, 10 * k)
    S.print_buildings(.93)
    return S.finished()


def press(folder):
    """The logo as the press page's files have it (tools/icons.js letters them): the street again, big; the logo whole, as the
    site's accounts have it; and its building alone, 1200 px, on nothing at all. By day that goes on a light ground or a dark
    one, which its outline is lost in; by night it has a night print's paper, to go with the name lettered for a dark ground."""
    share(2).save(folder / 'street.png')
    logo().save(folder / 'square.png')
    for end, night in (('', False), ('-night', True)):
        P.printed(plates(), INKS, (1200, 1200), (0, 0, 1200), 12, night, cut_out=True, solid=.97).save(folder / f'logo{end}.png')


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--share', type=Path, metavar='FILE.png')
    ap.add_argument('--press', type=Path, metavar='FOLDER')
    a = ap.parse_args()
    if a.share:
        return share().save(a.share)
    if a.press:
        return press(a.press)
    made, icons = [], P.ROOT / 'icons'

    def save(im, f, **how):
        im.save(f, **how)
        made.append(f'{f.relative_to(P.ROOT)} {f.stat().st_size}')
    whole = logo()
    save(whole.resize((180, 180), Image.LANCZOS).quantize(128, dither=Image.Dither.NONE), icons / 'apple-touch-icon.png', optimize=True)
    corners = Image.new('L', whole.size)
    ImageDraw.Draw(corners).rounded_rectangle((0, 0, 1079, 1079), 236, 255)      # as icon.svg's are
    rounded = whole.copy()
    rounded.putalpha(corners)
    for px in (192, 512):
        save(rounded.resize((px, px), Image.LANCZOS).quantize(255, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE), icons / f'app-{px}.png', optimize=True)
    # Whatever shape a phone cuts keeps the middle circle of 80% across
    ys, xs = np.where(np.asarray(plates())[..., 3] > 60)
    k = 432 / np.hypot(xs - 540, ys - 592).max() * 1080 / 886.5
    save(logo(k).resize((512, 512), Image.LANCZOS).quantize(128, dither=Image.Dither.NONE), icons / 'app-mask.png', optimize=True)
    for end, night in (('', False), ('-night', True)):
        small = P.printed(bolder(plates(), 1.5), INKS, (240, 240), (0, 0, 240), 5, night, cut_out=True, solid=.9)
        save(small, P.OUT / f'mark{end}.webp', quality=82, method=6)
    print('\n'.join(made))


if __name__ == '__main__':
    main()
