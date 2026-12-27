#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Easter's programs, for the year they're built for: writes catalog/easter.json from picks.json.

Easter moves, so picks.json counts its days from Easter Sunday (0; -7 is Palm Sunday, -2 Good Friday), and this puts
the year's dates to them. A week's snapshot whose days meet Easter's carries the catalog as its holiday programs
(tools/ndlib.py season), and the engine takes from it the days, the programs at set times and the hours the records
play (src/engine/04-holidays-blocks.js, P.holWin). To air it another year: --year, then draft the weeks as usual.

  picks.json   station: its programs at set times (at: [day, "HH:MM"], Eastern), each with its Archive item (i), file
               (f) and length in seconds (d), and what its card shows; a work of several movements, or a concert, has
               its recordings under t. gramophone and jukebox: their records, in their catalogs' lines, the
               Gramophone's by the day they're for (palm, easter). poems: Story Hour's, for Easter Sunday's gaps.

    python3 research/easter/build.py [--year 2027]      # Easter Sunday 28 March 2027

Nothing is fetched. A pick whose file or length the surveys (research/library) don't have as given stops it.
"""
import argparse
import datetime
import gzip
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
LIBRARY = os.path.join(ROOT, 'research', 'library')
OTR = ('whodunit', 'midnight', 'rocket', 'saddle', 'laugh')
PALM, EASTER = 'pa', 'ea'  # the kinds of the Gramophone's days: Palm Sunday's records and Easter's
NOTE = ("What the stations play for Easter (research/easter/build.py, from picks.json): from and to are its first and last day; "
        "k its kind; days, only, set, fill and sacred its tables (src/engine/04-holidays-blocks.js, tools/blocks.py).")


def easter(y):
    """The Gregorian Easter Sunday of a year (find.py's)."""
    sys.path.insert(0, HERE)
    import find  # noqa: PLC0415
    return find.easter(y)


def group(rows, head, line):
    """Rows as a catalog's sets: [{**head(row), 'e': [line(row), ...]}], one for each head, in the order they come."""
    out = {}
    for r in rows:
        h = head(r)
        out.setdefault(json.dumps(h, ensure_ascii=False), {**h, 'e': []})['e'].append(line(r))
    return list(out.values())


def catalog(picks, year):
    """The season's catalog for a year."""
    sunday = easter(year)
    md = lambda n: (sunday + datetime.timedelta(days=n)).isoformat()[5:]  # noqa: E731
    out, sets, days = {}, {}, {0}
    for key, rows in picks['set'].items():
        sets[key] = [[md(r['at'][0]), r['at'][1], r['i'] + '/' + (r['t'][0].split('|')[0] if isinstance(r['t'], list) else r['f'])] for r in rows]
        days |= {r['at'][0] for r in rows}
        plain = [r for r in rows if not isinstance(r['t'], list)]
        if key in OTR:
            out[key] = {'s': group(plain, lambda r: {'i': r['i'], 'n': r['n']}, lambda r: f"{r['f']}|{r['d']}|{r['t']}|{r['y']}")}
        elif key == 'storytime':
            out[key] = {'s': group(plain, lambda r: {'i': r['i']}, lambda r: f"{r['f']}|{r['d']}|{r['t']}|{r['a']}"), 'p': []}
        elif key == 'numbers':
            out[key] = {'p': group(plain, lambda r: {'i': r['i'], 'g': r['g']}, lambda r: f"{r['f']}|{r['d']}|{r['a']}|{r['x']}")}
        elif key == 'nocturne':
            out[key] = {'w': [{k: r[k] for k in ('i', 'c', 'n', 'p', 't')} for r in rows]}
        elif key == 'tapers':
            out[key] = {'s': [{k: r[k] for k in ('i', 'a', 'd', 'v', 'c', 't')} for r in rows]}
        else:
            sys.exit(f'no such station: {key}')
    rows = []
    g = picks.get('gramophone')
    if g:
        out['gramophone'] = {'e': [e + '|' + kind for part, kind in (('palm', PALM), ('easter', EASTER)) for e in g.get(part, [])]}
        rows = [[md(-7), md(-7), PALM, 0, *hours(g['hours']['palm'])]] if g.get('palm') else []
        days |= {-7} if g.get('palm') else set()
    sacred = {md(n): g['hours'][part] for n, part in ((-7, 'palm'), (0, 'easter')) if g and g.get(part)}
    only = {'gramophone': [*rows, [md(0), md(0), EASTER, 0, *hours(g['hours']['easter'])]]} if g else {}
    if picks.get('jukebox'):
        out['jukebox'] = {'e': picks['jukebox']}
        only['jukebox'] = [[md(0), md(0), EASTER, 0, 0, 24]]
    if picks.get('poems'):
        out.setdefault('storytime', {'s': [], 'p': []})['p'] = group(picks['poems'], lambda r: {'i': r[0]}, lambda r: f'{r[1]}|{r[2]}|{r[3]}|{r[4]}')
    first, last = min(days), max(days)
    every = [md(first), md(last), EASTER, 0, 0, 24]  # a station's day: its programs at set times, and nothing drawn
    return {'from': (sunday + datetime.timedelta(days=first)).isoformat(), 'to': (sunday + datetime.timedelta(days=last)).isoformat(), 'k': EASTER, 'note': NOTE,
            'days': [every], 'only': only, 'set': sets, 'fill': [[md(0), 0, picks.get('open', 1)]], 'sacred': sacred, **out}


def hours(span):
    """["08:00", "10:00"] as the hours of a day's row: 8, 10."""
    return [int(x.split(':')[0]) + int(x.split(':')[1]) / 60 for x in span]


def surveyed():
    """Every file the surveys have, {(item, file): seconds}, from any of their shapes: a file is a list that starts with its name and its length."""
    have = {}

    def walk(o, item):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, k if isinstance(v, (dict, list)) and k not in KEYS else item)
        elif isinstance(o, list):
            if len(o) > 1 and isinstance(o[0], str) and isinstance(o[1], (int, float)) and re.search(r'\.(mp3|ogg|flac|m4a|wav)$', o[0], re.I):
                have[(item, o[0])] = o[1]
            else:
                for v in o:
                    walk(v, item)
    for name in ('otr', 'otrsets', 'easter', 'storytime', 'poems', 'sacred', 'gramophone', 'nocturne', 'classical'):
        p = os.path.join(LIBRARY, name + '.json.gz')
        if os.path.exists(p):
            with gzip.open(p, 'rt', encoding='utf-8') as f:
                walk(json.load(f), None)
    return have


# The surveys' own keys, so a dictionary under one is an item's detail and not an item
KEYS = {'files', 'episodes', 'poems', 'stories', 'item', 'items', 'sets', 'records', 'collections', 'otr', 'librivox', 'g78', 'classical', 'tapers', 'pirates', 'radio', 'seals', 'sections'}


def check(picks):
    """The picks no survey has as they're given: a file by that name in that item, within two seconds of that length."""
    have, out = surveyed(), []
    for key, rows in picks['set'].items():
        for r in rows:
            for f, d in ([(r['f'], r['d'])] if not isinstance(r['t'], list) else [(e.split('|')[0], float(e.split('|')[1])) for e in r['t']]):
                got = have.get((r['i'], f))
                if got is None or abs(got - d) > 2:
                    out.append(f'{key}: {r["i"]}/{f}: {d} s, the surveys {got}')
    for r in picks.get('poems', []):
        got = have.get((r[0], r[1]))
        if got is None or abs(got - r[2]) > 2:
            out.append(f'poems: {r[0]}/{r[1]}: {r[2]} s, the surveys {got}')
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--year', type=int, default=2027)
    ap.add_argument('--no-check', action='store_true', help="don't look the picks up in the surveys")
    a = ap.parse_args()
    with open(os.path.join(HERE, 'picks.json'), encoding='utf-8') as f:
        picks = json.load(f)
    wrong = [] if a.no_check else check(picks)
    if wrong:
        sys.exit('not as the surveys have them:\n  ' + '\n  '.join(wrong))
    out = catalog(picks, a.year)
    with open(os.path.join(ROOT, 'catalog', 'easter.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
        f.write('\n')
    print(f"catalog/easter.json: {out['from']} to {out['to']}, " + ', '.join(f'{k} {len(v)}' for k, v in out['set'].items()))


if __name__ == '__main__':
    main()
