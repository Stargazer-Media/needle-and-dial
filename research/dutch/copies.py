#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""The Dutch station's recordings that are of one broadcast, posted twice or under names that don't agree.

As research/pirates/copies.py finds 558's: by the picture the Archive draws of each recording's wave, slid along every
other's, at the speeds a tape machine may be out by. Two of one station, day and hours are one broadcast whatever their waves
say (tapes.py sees to those); this is for the rest, and for how far into the one the other starts.

  python3 research/dutch/copies.py      every file tapes.py lists; about ten minutes

It writes copies.json: each pair, how many seconds into the first the second starts, how many minutes they have in common, and
how alike they are (1 for the same file). tapes.py keeps the best of each. It reads archive.org alone, and needs numpy and
Pillow.
"""
import concurrent.futures
import importlib.util
import json
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
PIRATES = os.path.join(os.path.dirname(HERE), 'pirates')
sys.path[:0] = [HERE, PIRATES]
import tapes  # noqa: E402

spec = importlib.util.spec_from_file_location('pirates_copies', os.path.join(PIRATES, 'copies.py'))  # this file's namesake
waves = sys.modules[spec.name] = importlib.util.module_from_spec(spec)  # by its name, for the processes that share the work
spec.loader.exec_module(waves)

SURE, LIKELY = 0.7, 0.56  # how alike two recordings of one station are when they're one broadcast, and when their names give one day
OTHER = 0.85  # and two whose names give two stations, or two days; by chance, two hours of records are as like as 0.63
LONGEST = 6.5 * 3600  # seconds: a longer file's picture, of 800 columns too, is too coarse to tell by


def files():
    """Every file that has a tape on it: its length, and what its first tape's name says."""
    out, whole = {}, {(i, f[0]): f[1] for i, item in tapes.whole().items() for f in item.get('files', ())}
    for x in tapes.every():
        out.setdefault((x['i'], x['f']), {'i': x['i'], 'f': x['f'], 'd': whole[x['i'], x['f']], 'st': x['st'], 'day': x['day'], 'on': (x['hours'][0] * 60 - x['a']) if x['hours'] else None, 'who': set(tapes.djs(x['f'].split('/')[-1]))})
    return list(out.values())


def wave(x):
    """A recording's wave, or None where the Archive drew none or can't show it now."""
    try:
        return waves.wave(x)
    except OSError:
        return None


def one(x, y, start, alike, others):
    """Whether two files are of one broadcast, from how alike their waves are and what their names say."""
    same = x['day'] == y['day'] if x['day'] and y['day'] else None
    agree = abs(y['on'] - x['on'] - start) <= 900 if same and None not in (x['on'], y['on']) else None
    if x['st'] != y['st'] or same is False or others > waves.CROWD and not agree:
        return alike >= OTHER
    return alike >= SURE or bool(same) and agree is not False and alike >= LIKELY


def write(found, pairs):
    """copies.json, from every pair that is at all alike, and the pairs left out of it."""
    others = Counter(k for pair, (alike, _, _) in pairs.items() if alike >= waves.CLOSE for k in pair)
    rows, near = [], []
    for (a, b), (alike, start, minutes) in sorted(pairs.items()):
        x, y = found[a], found[b]
        (rows if one(x, y, start, alike, max(others[a], others[b])) else near).append([f"{x['i']}/{x['f']}", f"{y['i']}/{y['f']}", start, round(minutes), round(alike, 2)])
    with open(os.path.join(HERE, 'copies.json'), 'w', encoding='utf-8') as f:
        f.write('[\n' + ',\n'.join(' ' + json.dumps(r, ensure_ascii=False) for r in rows) + '\n]\n')
    print(len(rows), 'pairs written')
    return near


def main():
    found = files()
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        heights = list(pool.map(wave, found))
    print(len(found), 'files,', sum(h is not None for h in heights), 'with a picture of their wave', flush=True)
    found, heights = zip(*[(x, h) for x, h in zip(found, heights, strict=True) if h is not None and x['d'] <= LONGEST], strict=True)
    return write(found, waves.pairs(found, heights))


if __name__ == '__main__':
    for r in sorted(main(), key=lambda r: -r[4])[:40]:
        print('not:', r)
