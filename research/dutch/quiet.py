#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Dead air on the Dutch station's tapes: stretches of three quarters of a minute or more with nothing on them.

Found as research/pirates/quiet.py finds 558's, from the two pictures the Archive draws of each recording, without the sound
being fetched. build.py leaves what it finds out of what airs.

  python3 research/dutch/quiet.py             every tape tapes.py lists, in a few minutes
  python3 research/dutch/quiet.py ITEM ...    those of these items

It writes quiet.json: [from, to] in seconds, by item and file. It reads archive.org alone, and needs numpy and Pillow.
"""
import concurrent.futures
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PIRATES = os.path.join(os.path.dirname(HERE), 'pirates')
sys.path[:0] = [HERE, PIRATES]
import tapes  # noqa: E402

spec = importlib.util.spec_from_file_location('pirates_quiet', os.path.join(PIRATES, 'quiet.py'))  # this file's namesake
pirates = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pirates)


def look(job):
    """A file's dead air, or None where the Archive can't show its pictures now."""
    try:
        return pirates.dead(*job)
    except OSError:
        return None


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

    def sizes(ident):
        try:
            return {f['name']: int(f.get('size') or 0) for f in json.loads(pirates.fetch(f'metadata/{ident}'))['files']}
        except OSError:
            return {}
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        small = dict(zip(want, pool.map(sizes, want), strict=True))
        todo = [(i, name, secs, small[i].get(re.sub(r'(?i)\.mp3$', '_spectrogram.png', name), pirates.SMALL) < pirates.SMALL) for i, files in want.items() for name, secs in files.items()]
        found = list(pool.map(look, todo))
    for (ident, name, *_), dead in zip(todo, found, strict=True):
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
