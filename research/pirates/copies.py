#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Ship tapes that are one recording, posted under names that don't agree.

The collectors copied each other's tapes, and one show can be here five times: with its day and hours, with its month alone,
with another collector's number, or under a wrong day. ships.py drops the copies whose names say the same. This finds the rest
by their sound: the Archive draws a picture of each recording's wave, 800 columns wide, and no two shows are loud and quiet at
the same moments. Each tape's wave is slid along every other's, as it is and at the SPEEDS a tape machine may be out by.

  python3 research/pirates/copies.py      every tape ships.py lists; about half an hour, most of it at the speeds

It writes copies.json: each pair, how many seconds into the first the second starts, how many minutes they have in common, and
how alike they are (1 for the same file). How alike is enough (one) was settled on 28 Dec 2026, when 395 of 2,730 tapes were
copies of others: by chance half of all pairs would be two tapes of one ship, and of those kept here nearly all are. ships.py
keeps the best of each. It reads archive.org alone, and needs numpy and Pillow.
"""
import concurrent.futures
import json
import multiprocessing
import os
import re
import sys
from collections import Counter

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import quiet  # noqa: E402
import ships  # noqa: E402

BIN = 6  # seconds: a column of an 80-minute tape's picture
LEAST = 200  # bins two tapes must have in common: 20 minutes
SPEEDS = [1 + 0.004 * k for k in range(-8, 9)]  # up to 3 percent slow or fast
SURE, LIKELY = 0.7, 0.54  # how alike two tapes of one ship are when they're one recording, and when their names say so too
CLOSE, CROWD = 0.6, 8  # a tape as like as CLOSE to more others than CROWD has a wave with nothing to know it by: nonstop music, a test
SHIPS = {'seagull': 'caroline', 'hits': 'laser'}  # two stations of one ship


def wave(x):
    """A tape's wave: 800 heights, or None where the Archive drew none."""
    png = quiet.fetch(f"cors/{x['i']}/" + re.sub(r'(?i)\.mp3$', '', x['f']) + '.png')
    heights = quiet.waves(png) if png else None
    return heights if heights is not None and len(heights) == 800 else None


def ups(heights, secs):
    """A wave in bins of BIN seconds: how far each is over or under the four minutes round it."""
    n = max(41, int(secs / BIN))
    e = np.log1p(np.interp((np.arange(n) + 0.5) * BIN / secs * 800 - 0.5, np.arange(800), heights))
    e -= np.median(np.lib.stride_tricks.sliding_window_view(np.pad(e, 20, mode='reflect'), 41), axis=1)
    return np.clip(e / (np.std(e) or 1), -4, 4).astype(np.float32)


def against(tapes, size):
    """The tapes that others are slid along, made ready: their waves, those squared, and where they are."""
    global those, there
    there = np.zeros((3, len(tapes), size), np.float32)
    for r, e in enumerate(tapes):
        there[:, r, :len(e)] = e, e * e, np.ones(len(e))
    those, there = np.fft.rfft(there).astype(np.complex64), size


def slide(job):
    """One tape along all of `those` from the first'th on: which are like it, where, and over how many bins."""
    e, first = job
    here = np.zeros((3, there), np.float32)
    here[:, :len(e)] = e, e * e, np.ones(len(e))
    e, squared, on = np.conj(np.fft.rfft(here)).astype(np.complex64)
    out = []
    for a in range(first, those.shape[1], 400):
        waves, squares, ons = those[:, a:a + 400]
        both = np.fft.irfft(on * ons, there)
        like = np.fft.irfft(e * waves, there) / np.sqrt(np.maximum(np.fft.irfft(squared * ons, there) * np.fft.irfft(on * squares, there), 1e-3))
        like = np.where(both > LEAST, like, 0) * (np.clip(both, 1, 600) / 600) ** 0.25  # less, over less than an hour
        at = like.argmax(1)
        for r in np.flatnonzero(like.max(1) >= LIKELY):
            lag = int(at[r])
            out.append((a + int(r), float(like[r, lag]), lag - there if lag > there // 2 else lag, round(float(both[r, lag]))))
    return out


def pairs(tapes, heights):
    """Every two tapes that are alike at some speed: {(k, n): (how alike, seconds into k that n starts, minutes)}."""
    order = sorted(range(len(tapes)), key=lambda k: tapes[k]['d'])
    own = [ups(heights[k], tapes[k]['d']) for k in order]
    short = sum(len(e) <= 1000 for e in own)  # those of up to 100 minutes go in small sums, the few longer ones in large
    best = {}
    for speed in SPEEDS:
        sped = [ups(heights[k], tapes[k]['d'] * speed) for k in order]
        for size, along, moved, own_kind in ((2048, range(short), range(short), True), (8192, range(short), range(short, len(own)), False), (8192, range(short, len(own)), range(short, len(own)), True)):
            against([own[k] for k in along], size)
            with multiprocessing.get_context('fork').Pool() as pool:
                found = pool.imap(slide, [(sped[k][:size // 2], n + 1 if own_kind else 0) for n, k in enumerate(moved)], chunksize=8)
                for k, rows in zip(moved, found, strict=True):
                    for r, like, lag, both in rows:
                        pair, start = (order[k], order[along[r]]), -lag * BIN
                        if pair[0] > pair[1]:
                            pair, start = pair[::-1], -start
                        if like > best.get(pair, (0,))[0]:
                            best[pair] = (like, start, both * BIN / 60)
        print(f'{speed:.3f}: {len(best)} pairs', flush=True)
    return best


def one(x, y, start, minutes, alike, others):
    """Whether two tapes are one recording, from how alike they are over how many minutes, and from what their names say of
    the ship, the day, the hours and the DJs. others: how many tapes one of them is CLOSE to."""
    day = x['day'] != '' and x['day'] == y['day']
    agree = abs(y['hours'][0] * 60 - x['hours'][0] * 60 - start) <= 600 if day and x['hours'] and y['hours'] else None
    if others > CROWD:
        return alike >= 0.9 or agree is True and alike >= CLOSE
    if SHIPS.get(x['st'], x['st']) != SHIPS.get(y['st'], y['st']):
        return alike >= 0.72
    named = agree is not False and (day or bool(ships.djs(x) & ships.djs(y)))
    if minutes < 30:
        return alike >= (SURE if named else 0.76) or named and day and alike >= LIKELY
    return alike >= SURE or named and alike >= (LIKELY if day else CLOSE)


def main():
    tapes = ships.tapes(copies=True)
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        heights = list(pool.map(wave, tapes))
    tapes, heights = zip(*[(x, h) for x, h in zip(tapes, heights, strict=True) if h is not None], strict=True)
    print(len(tapes), 'tapes with a picture of their wave', flush=True)
    write(tapes, pairs(tapes, heights))


def write(tapes, found):
    """copies.json, from every pair that is at all alike (pairs)."""
    others = Counter(k for pair, (alike, _, _) in found.items() if alike >= CLOSE for k in pair)
    rows = [[f"{x['i']}/{x['f']}", f"{y['i']}/{y['f']}", start, round(minutes), round(alike, 2)] for (a, b), (alike, start, minutes) in sorted(found.items())
            for x, y in [(tapes[a], tapes[b])] if one(x, y, start, minutes, alike, max(others[a], others[b]))]
    with open(os.path.join(HERE, 'copies.json'), 'w', encoding='utf-8') as f:
        f.write('[\n' + ',\n'.join(' ' + json.dumps(r, ensure_ascii=False) for r in rows) + '\n]\n')
    print(len(rows), 'pairs written')


if __name__ == '__main__':
    main()
