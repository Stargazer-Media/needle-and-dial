#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""The Dutch station's catalog, catalog/am1562.json, from its weeks.

plan.py says which tape is on when (weeks.json); this adds what the page and the announcer say of each: the station it's from
and where that was, the show or the DJs, the day it aired. A slot runs to the next one's start, its recording as far into it as
it goes (src/engine/06-talk.js freeSlot), without its dead air (tapes.dead). The short pieces for what's left over are in
pieces.json.

  python3 research/dutch/build.py                     write the catalog (tools/test_builders.py checks that it's what is committed)
  python3 research/dutch/build.py --list 2027-01-11   print a week of it, by Amsterdam's clock
"""
import importlib.util
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PIRATES = os.path.join(os.path.dirname(HERE), 'pirates')
sys.path[:0] = [HERE, PIRATES]
import plan  # noqa: E402
import shows  # noqa: E402
import tapes  # noqa: E402

spec = importlib.util.spec_from_file_location('pirates_build', os.path.join(PIRATES, 'build.py'))  # this file's namesake
pirates = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pirates)


def load(name):
    with open(os.path.join(HERE, name), encoding='utf-8') as f:
        return json.load(f)


def tenth(t):
    """A second of a tape as the catalog has it: a whole one, or to a tenth where a program is cut at a pause (tapes.met)."""
    return int(t) if t == int(t) else round(t, 1)


def am1562():
    """The catalog: a tape a slot. A show is a station in one place, as Radio Mi Amigo on each of its ships."""
    known, sh, dead, weeks = {x['key']: x for x in tapes.every()}, {}, tapes.dead(), {}
    lasts = {(i, f[0]): f[1] for i, item in tapes.whole().items() for f in item.get('files', ())}
    for week, rows in load('weeks.json').items():
        out = []
        for n, (at, key, into, _) in enumerate(rows):
            x, until = known[key], rows[n + 1][0] if n + 1 < len(rows) else pirates.length(week)
            where = tapes.place(x['st'], x['when'])
            show = x['st'] if len(tapes.STATIONS[x['st']][1]) == 1 else x['st'] + '-' + re.sub(r'\W', '', where.split(' ')[-1].lower())
            sh[show] = {'n': tapes.STATIONS[x['st']][0], 'a': where, 'fr': show}
            p, t = [], at + plan.BREAK
            for _, _, a, z in shows.sounding(x['i'], x['f'], x['a'] + x['d'], dead, x['a'] + into):
                t += plan.LEAD + math.ceil(z - a)
                p.append(pirates.entry(x['i'], x['f'], lasts[x['i'], x['f']], x['t'], tenth(a), tenth(z), t > until))
            out.append({'a': at, 'e': until, 'sh': show, 'dt': x['when'], 'p': p})
        weeks[week] = out
    return {'k': 'am1562', 'sh': dict(sorted(sh.items())), 'fl': load('pieces.json')['pieces'], 'weeks': weeks}


if __name__ == '__main__':
    catalog = am1562()
    if sys.argv[1:2] == ['--list']:
        pirates.listed(catalog, sys.argv[2], plan.AMSTERDAM)
    else:
        with open(os.path.join(pirates.CATALOG, 'am1562.json'), 'w', encoding='utf-8') as f:
            f.write(pirates.written(catalog))
        print(catalog['k'], sum(len(w) for w in catalog['weeks'].values()), 'slots in', len(catalog['weeks']), 'weeks')
