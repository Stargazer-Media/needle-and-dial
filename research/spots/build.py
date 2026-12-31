#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""The commercials and public service announcements for the breaks of 840's two stations (audit A16, 22 Dec 2026) and the
commercials for the old-time radio stations' (27 Dec 2026), into their catalogs as their fill (fl). The owner's calls of 10
Dec: WEMP can use the ones the survey found, WKLC's of 1999 are KOTW's, and the old-time commercials of the 1940s to 60s
can join the old-time radio stations' rotation.

    python3 research/spots/build.py

picks.json names WEMP's, picks_kotw.json KOTW's commercials, and picks_otr.json the old-time stations': a run of files
of one of the Archive's items (i), commercials (ad) or announcements (psa) as its kind (k), the year they're from (y: a
year, a decade, or nothing where nobody says), and the files (e: [file, title], or [file, title, year] where a file's year
is its own, or [file, title, year, from] where it opens with a slate, "Episode 134, Dreadnought", and the spot starts at
from, in seconds, or [file, title, year, from, to] where something else follows it too). A run for one time of the year
says so (w: its first and last day, "MM-DD"), and airs on those days alone. A title opens with whose spot it is, then,
after a colon, which of theirs: no stretch of spots plays two of one sponsor's (src/engine/03-catalog.js). Each file has
to be in the survey's own data (research/library/spots.json.gz, 10 Dec 2026), which gives the seconds it lasts, and each
is named once. What each says, and where a slate ends, comes from listen.py (old.py for the old-time ones). KOTW has the
announcements of WEMP's that suit its years too (shared()).

The old-time stations have had 62 commercials since the first prototype, which WEMP's breaks play as well
(catalog/ads.json, e). picks_otr.json has their titles (first), and what it adds to them (runs) is the old-time stations'
alone. There a file can be a reel of commercials, with several stretches of it picked, from any second: only a file of a
steady bit rate, where a browser finds the second it's asked for (old.py --cuts). It also says what there is to ask the owner
about a few of them (ask, by title), and which are kept back (later: file, whose, and why: most are for Christmas).

A week not drafted yet carries none of them (tools/ndlib.py talk_week), and a week with a snapshot keeps the ones it was
drafted with. Picks added here air once they're measured (measure.yml, its library spots) and a week is drafted after it.
"""
import gzip
import json
import math
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from wemp_week import dumps  # noqa: E402  (the catalog's own layout)

PICKS = {'wemp': os.path.join(ROOT, 'research', 'spots', 'picks.json'), 'kotw': os.path.join(ROOT, 'research', 'spots', 'picks_kotw.json')}
OLD_TIME = os.path.join(ROOT, 'research', 'spots', 'picks_otr.json')
SURVEY = os.path.join(ROOT, 'research', 'library', 'spots.json.gz')
SHORT, LONG = 8, 125  # seconds: a spot runs ten, thirty, sixty or ninety; a longer file is a program, or a whole tape of them
SINCE, UNDATED = '1977', {'psa-tapes'}  # KOTW's announcements, by their year; and a reel with no year on it that sounds of the 1990s


def surveyed():
    """{(item, file): seconds} of every file the survey read that anyone may play."""
    with gzip.open(SURVEY, 'rt', encoding='utf-8') as f:
        kinds = json.load(f)['kinds']
    return {(i, x['name']): x['secs'] for v in kinds.values() for i, it in v['read'].items() for x in it['files'] if not x['private']}


def shared(picks):
    """WEMP's announcements that KOTW, a station of the 1990s and 2000s, airs too: the ones from SINCE on, and UNDATED's."""
    out = []
    for g in picks:
        mine = [e for e in g['e'] if (e[2:] or [g['y']])[0] >= SINCE or g['i'] in UNDATED] if g['k'] == 'psa' else []
        if mine:
            out.append({**g, 'e': mine})
    return out


def fill(picks, secs, reels=False):
    """The picks as the catalog holds them: [{i, k, e: ["file|seconds|title|year", ...]}, ...], a spot cut off its slate
    "file|seconds|title|year|from|to", and a run's days with it (w). Each file is named once, and a cut starts by its tenth
    second; with reels, a file can have several, anywhere in it, that don't overlap."""
    out, seen = [], {}
    for g in picks:
        lines = []
        for f, title, *own in g['e']:
            at, year, start = (g['i'], f), (own or [g['y']])[0], own[1] if len(own) > 1 else 0
            assert at in secs, f'{at}: not in the survey'
            end = own[2] if len(own) > 2 else math.ceil(secs[at])
            assert not any(not reels or (start < b and a < end) for a, b in seen.get(at, [])), f'{at}: picked twice'
            assert SHORT <= end - start <= LONG and (reels or start < 10) and end <= math.ceil(secs[at]), f'{at}: {secs[at]} s, from {start} to {end}'
            assert title and not any('|' in x for x in (f, title, year)), f'{at}: no title, or a bar in it'
            seen.setdefault(at, []).append((start, end))
            lines.append(f'{f}|{math.ceil(secs[at])}|{title}|{year}' + (f'|{start}|{end}' if len(own) > 1 else ''))
        assert g['k'] in ('ad', 'psa') and lines, f"{g['i']}: {g['k']}, {len(lines)} files"
        days = g.get('w', [])
        assert not days or (len(days) == 2 and all(re.fullmatch(r'\d\d-\d\d', x) for x in days) and days[0] <= days[1]), f"{g['i']}: its days {days}"
        out.append({'i': g['i'], 'k': g['k'], **({'w': days} if days else {}), 'e': lines})
    return out


def old_time(picks, cat, secs):
    """The old-time commercials' catalog (catalog/ads.json): the first ones' lines with their titles, and the picks."""
    first = {e.split('|')[0]: e.split('|')[1] for e in cat['e']}
    assert set(first) == set(picks['first']) and all(t and '|' not in t for t in picks['first'].values()), f"the first ones' titles: {sorted(set(first) ^ set(picks['first']))}"
    again = [f for g in picks['runs'] if g['i'] == cat['i'] for f, *_ in g['e'] if f in first]
    assert not again, f'in the first ones already: {again}'
    titles = [*picks['first'].values(), *(title for g in picks['runs'] for _, title, *_ in g['e'])]
    twice = sorted({t for t in titles if titles.count(t) > 1})
    assert not twice and set(picks['ask']) <= set(titles), f"titles used twice: {twice}; asked about, not picked: {sorted(set(picks['ask']) - set(titles))}"
    return {**cat, 'e': [f"{f}|{d}|{picks['first'][f]}" for f, d in first.items()], 'fl': fill(picks['runs'], secs, reels=True)}


def layout(cat):
    """catalog/ads.json, a commercial a line."""
    c = lambda v: json.dumps(v, ensure_ascii=False, separators=(',', ':'))  # noqa: E731
    lines = lambda es: '[\n' + ',\n'.join(map(c, es)) + ']'  # noqa: E731
    runs = ['{"i":' + c(g['i']) + ',"k":' + c(g['k']) + ',"e":' + lines(g['e']) + '}' for g in cat['fl']]
    return '{"k":' + c(cat['k']) + ',"i":' + c(cat['i']) + ',"e":' + lines(cat['e']) + ',\n"fl":[\n' + ',\n'.join(runs) + ']}\n'


def main():
    picks, secs = {}, surveyed()
    for key, path in PICKS.items():
        with open(path, encoding='utf-8') as f:
            picks[key] = json.load(f)
    picks['kotw'] += shared(picks['wemp'])
    for key, mine in picks.items():
        path = os.path.join(ROOT, 'catalog', f'{key}.json')
        with open(path, encoding='utf-8') as f:
            cat = json.load(f)
        cat['fl'] = fill(mine, secs)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(dumps(cat))
        said = []
        for k, what in (('ad', 'commercials'), ('psa', 'announcements')):
            long = [secs[(g['i'], e[0])] for g in mine if g['k'] == k for e in g['e']]
            said.append(f'{len(long)} {what}, {sum(long) / 60:.0f} minutes, from {sum(1 for g in mine if g["k"] == k)} runs')
        print(f'{key.upper()}: {"; ".join(said)}')
    path = os.path.join(ROOT, 'catalog', 'ads.json')
    with open(OLD_TIME, encoding='utf-8') as f:
        mine = json.load(f)
    with open(path, encoding='utf-8') as f:
        cat = old_time(mine, json.load(f), secs)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(layout(cat))
    print(f"The old-time stations: the first {len(cat['e'])} commercials, and {sum(len(g['e']) for g in cat['fl'])} more from {len(cat['fl'])} runs")


if __name__ == '__main__':
    main()
