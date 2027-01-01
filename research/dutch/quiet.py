#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Dead air on the Dutch station's tapes: stretches of three quarters of a minute or more with nothing on them.

Found as research/pirates/quiet.py finds 558's, from the pictures the Archive draws of each recording, without the sound being
fetched, and by one rule more. A ship's transmitter stayed on when its studio fell silent, and a receiver goes on humming when a
pirate has gone: so a stretch that lies UNDER decibels below what's usual on its tape is dead air too, however far it is from
silence. build.py leaves them out of what airs. Where one is long, what comes after it is best made a tape of its own, with its own
hour (parts, in fixes.json). That list also has what this can't tell, a channel's loud hiss or a far station's whistle (dead).

  python3 research/dutch/quiet.py             every tape tapes.py lists, in some minutes
  python3 research/dutch/quiet.py ITEM ...    those of these items

It writes quiet.json: [from, to] in seconds, by item and file. It reads archive.org alone, and needs numpy and Pillow.
"""
import concurrent.futures
import importlib.util
import json
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PIRATES = os.path.join(os.path.dirname(HERE), 'pirates')
sys.path[:0] = [HERE, PIRATES]
import tapes  # noqa: E402

spec = importlib.util.spec_from_file_location('pirates_quiet', os.path.join(PIRATES, 'quiet.py'))  # this file's namesake
pirates = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pirates)

UNDER = 14  # decibels: a voice by itself is some six or eight under a tape's music
LONGEST = 86400  # seconds: a longer recording's picture is of its first day
CRACKLE = 20  # seconds: what comes between two silences and is no more than a click or a word


def look(job):
    """A file's dead air, or None where the Archive can't show its pictures now."""
    ident, name, secs = job
    try:
        png = pirates.fetch(f'cors/{ident}/' + re.sub(r'(?i)\.mp3$', '', name) + '_spectrogram.png')
        if not png:
            return pirates.dead(ident, name, secs, False)  # by its wave
    except OSError:
        return None
    loud, out = pirates.loudness(png), []
    for a, z in pirates.runs(loud < max(pirates.FLOOR, float(np.percentile(loud, 60)) - UNDER), min(secs, LONGEST)):
        if out and a - out[-1][1] <= CRACKLE:
            out[-1][1] = z
        else:
            out.append([a, z])
    return out


def main(items):
    path = os.path.join(HERE, 'quiet.json')
    kept = {}
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            kept = json.load(f)
    whole, want = tapes.whole(), {}
    for x in tapes.every():
        if not items or x['i'] in items:
            want.setdefault(x['i'], {})[x['f']] = next(f[1] for f in whole[x['i']]['files'] if f[0] == x['f'])
    todo = [(i, name, secs) for i, files in want.items() for name, secs in files.items()]
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        found = list(pool.map(look, todo))
    for (ident, name, _), dead in zip(todo, found, strict=True):
        if dead is None:
            print('no pictures now:', ident, name)
            continue
        kept.pop(f'{ident}/{name}', None)
        if dead:
            kept[f'{ident}/{name}'] = dead
    with open(path, 'w', encoding='utf-8') as f:
        f.write('{\n' + ',\n'.join(f'{json.dumps(k, ensure_ascii=False)}: {json.dumps(v)}' for k, v in sorted(kept.items())) + '\n}\n')
    print(len(todo), 'files looked at,', len(kept), 'with dead air')


if __name__ == '__main__':
    main(set(sys.argv[1:]))
