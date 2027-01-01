#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Dead air on the pirates' recordings: the stretches of LEAST seconds or more with nothing on them.

A computer recorded Pirate Cat Radio's stream at its shows' hours, whether or not anybody was on the air: about a hundred of
its recordings have next to nothing on them, and two hundred more start late, stop early or have a gap. The Archive draws two
pictures of each recording, which show it without the sound being fetched. The waveform is as high as the recording is loud,
its loudest at full height; the spectrogram's colors are loudness itself, in decibels under the loudest there is. Where the
wave lies FLAT, or low beside the rest of it, or the spectrogram is a small file for having little on it, the spectrogram is
read: a stretch with nothing over FLOOR from 300 Hz to 8 kHz is dead air, and so is one UNDER decibels below what's usual on
its recording, a receiver's hiss with nobody on the air. No closer than that: 26 of 94.5's tapes with a stretch 14 to 26 under
were listened to (1 January 2027), and one had hiss there. The rest had an interview, an advertisement or an MC turned down
low. A recording without a spectrogram goes by its wave.

  python3 research/pirates/quiet.py             the recordings in 87.9's and 558's weeks, and all of Pirate Cat's and 94.5's
  python3 research/pirates/quiet.py ITEM ...    those of these items

It writes quiet.json: shows.py lays 87.9's weeks out around the dead air, land.py 94.5's, and build.py leaves it out of
558's. It reads archive.org alone, and needs numpy and Pillow.
"""
import concurrent.futures
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import land  # noqa: E402
import ships  # noqa: E402

LEAST = 45  # seconds
FLAT, FLATTER = 10, 3  # the wave's height, of 200, that has the spectrogram read, and that is dead air where there's none
LOW = .3  # and the share of its usual height that has it read
SMALL = 215000  # bytes: a spectrogram with less has little on it
FLOOR, UNDER = -78, 30  # dBFS: the recorder's own noise is near -100, and a quiet voice -60; and decibels
USUAL = 60  # the percentile of a recording's columns that is its usual loudness: most have some quiet ones
PLOT, SIDE, PLOTS = 58, 86, ((32, 286), (290, 544))  # where the spectrogram's plots are: the columns left and right of them, and the rows of each channel's


def fetch(path):
    """A file on archive.org, or None where there is none."""
    for wait in (2, 8, None):
        try:
            request = urllib.request.Request('https://archive.org/' + urllib.parse.quote(path), headers={'User-Agent': 'radio-program-survey/1.0'})
            with urllib.request.urlopen(request, timeout=40) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if wait is None:
                raise
        except OSError:
            if wait is None:
                raise
        time.sleep(wait)


def runs(dead, secs):
    """The stretches of LEAST seconds or more in a row of columns that are each dead air or not."""
    out, edge = [], np.flatnonzero(np.diff(np.concatenate(([0], dead.astype(int), [0]))))
    for a, z in edge.reshape(-1, 2) * secs / len(dead):
        if z - a >= LEAST:
            out.append([round(float(a)), round(float(z))])
    return out


def waves(png):
    """How high the wave is in each column of a waveform, which is drawn as a hole in a black sheet."""
    return (255 - np.asarray(Image.open(io.BytesIO(png)).convert('LA'))[..., 1].astype(int)).sum(0) / 255


def loudness(png):
    """The mean loudness of each column of a spectrogram from 300 Hz to 8 kHz, the louder channel's, by its bar of colors."""
    a = np.asarray(Image.open(io.BytesIO(png)).convert('RGB')).astype(int)
    white = a[:PLOTS[1][1]].sum(2) > 740  # above the recording's address, which can run under the bar
    x = next(x for x in range(a.shape[1] - 60, a.shape[1] - 20) if 2 < white[:, x].sum() < 12) + 3
    top = int(np.argmax(white[:, x]))
    end = next(y for y in range(top, a.shape[0]) if not a[y:y + 6, x].any())
    colors, at = np.unique(a[top:end, x], axis=0, return_index=True)
    decibels, right, out = np.linspace(0, -120, end - top)[at], a.shape[1] - SIDE, []  # 800 columns between, or fewer
    for y0, y1 in PLOTS:
        def row(khz, y0=y0, y1=y1):
            return y0 + int((y1 - y0) * (1 - khz / 22.05))
        seen, which = np.unique(a[row(8):row(.3), PLOT:right].reshape(-1, 3), axis=0, return_inverse=True)
        near = decibels[((seen[:, None] - colors[None]) ** 2).sum(2).argmin(1)][which.ravel()].reshape(-1, right - PLOT)
        out.append(10 * np.log10((10 ** (near / 10)).mean(0)))
    return np.maximum(*out)


def dead(ident, name, secs, small):
    """A recording's dead air."""
    stem = re.sub(r'(?i)\.mp3$', '', name)
    png = fetch(f'cors/{ident}/{stem}.png')
    wave = waves(png) if png else None
    if small or wave is not None and runs(wave <= max(FLAT, np.percentile(wave, USUAL) * LOW), secs):
        png = fetch(f'cors/{ident}/{stem}_spectrogram.png')
        if png:
            loud = loudness(png)
            return runs(loud < max(FLOOR, np.percentile(loud, USUAL) - UNDER), secs)
        return runs(wave <= FLATTER, secs) if wave is not None else []
    return []


def main(items):
    whole, weeks = ships.whole(), {}
    for key in ('am558', 'fm879'):
        with open(os.path.join(HERE, 'weeks', key + '.json'), encoding='utf-8') as f:
            weeks[key] = json.load(f)
    aired = {(r[1], r[2]) for rows in weeks['am558'].values() for r in rows} | {(p[0], p[1]) for rows in weeks['fm879'].values() for r in rows for p in r[1]}
    with open(os.path.join(HERE, 'quiet.json'), encoding='utf-8') as f:
        kept = json.load(f)
    with open(os.path.join(HERE, '..', '..', 'catalog', 'measurements.json'), encoding='utf-8') as f:
        lasts = {(x['id'], x['f']): x['dur'] for x in json.load(f)['files'] if x.get('pool') == 'talk_fm945' and x.get('dur')}
    todo, want = [], {ident: [f[:2] for f in item['files'] if (ident in items if items else ident.startswith('pirate-cat-radio-') or (ident, f[0]) in aired)] for ident, item in whole.items()}
    for ident, name, secs, *_ in land.listed()['tapes']:
        if not items or ident in items:
            want.setdefault(ident, []).append((name, lasts.get((ident, name), secs)))  # its pictures are of all of it, past where land.json has its sound end
    for ident, files in want.items():
        if files:
            sizes = {f['name']: int(f.get('size') or 0) for f in json.loads(fetch(f'metadata/{ident}'))['files']}
            todo += [(ident, name, secs, sizes.get(re.sub(r'(?i)\.mp3$', '_spectrogram.png', name), SMALL) < SMALL) for name, secs in files]
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        for (ident, name, *_), found in zip(todo, pool.map(lambda x: dead(*x), todo), strict=True):
            kept['dead'].pop(f'{ident}/{name}', None)
            if found:
                kept['dead'][f'{ident}/{name}'] = found
    write(kept)
    print(len(todo), 'recordings looked at,', len(kept['dead']), 'with dead air')


def write(kept):
    rows = ',\n'.join(f'{json.dumps(k, ensure_ascii=False)}: {json.dumps(v)}' for k, v in sorted(kept['dead'].items()))
    with open(os.path.join(HERE, 'quiet.json'), 'w', encoding='utf-8') as f:
        f.write(f'{{\n"note": {json.dumps(kept["note"], ensure_ascii=False)},\n"dead": {{\n{rows}\n}}\n}}\n')


if __name__ == '__main__':
    main(set(sys.argv[1:]))
