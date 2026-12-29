#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Easter's programs, for the year they're built for: writes catalog/easter.json from picks.json.

Easter moves, so picks.json counts its days from Easter Sunday (0; -7 is Palm Sunday, -2 Good Friday), and this puts
the year's dates to them. A week's snapshot whose days meet Easter's carries the catalog as its holiday programs
(tools/ndlib.py season), and the engine takes from it the days, the programs at set times and the hours the records
play (src/engine/04-holidays-blocks.js, P.holWin). To air it another year: --year, then draft the weeks as usual.

  picks.json   station: its programs at set times (at: [day, "HH:MM"], Eastern), each with its Archive item (i), file
               (f) and length in seconds (d), and what its card shows; a work of several movements, or a concert, has
               its recordings under t. gramophone and jukebox: the hours their records play on each day (palm, friday,
               easter). The Gramophone's are here by day, in its catalog's lines; the Jukebox's are the sides its builder
               kept for Easter (research/jukebox/easter.json), The Palms and Hosanna on Palm Sunday, Crucifix on Good
               Friday and the rest on Easter Sunday, with those of its own that suit each day (also). poems: Story
               Hour's, for Easter Sunday's gaps.

    python3 research/easter/build.py [--year 2027]      # Easter Sunday 28 March 2027
    python3 research/easter/build.py --list             # the files to measure (tools/measure_list.py easter)

Nothing is fetched. A pick whose file or length neither the surveys (research/library) nor its station's own catalog
has as given stops it.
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
PALM, FRIDAY, EASTER = 'pa', 'gf', 'ea'  # the kinds of the record stations' days: Palm Sunday's records, Good Friday's and Easter's
OF_PALM, OF_FRIDAY = re.compile(r'^(the palms|les rameaux|hosanna)\b', re.I), re.compile(r'^crucifix', re.I)  # the Jukebox's sides for them, by title
DAYS = {'palm': (-7, PALM), 'friday': (-2, FRIDAY), 'easter': (0, EASTER)}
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
    only, sacred, records = {}, {}, {'gramophone': picks.get('gramophone'), 'jukebox': jukebox(picks['jukebox']) if 'jukebox' in picks else None}
    for key, by_day in records.items():
        if not by_day:
            continue
        mine = [(day, *DAYS[day]) for day in DAYS if day in by_day['hours'] and by_day.get(day)]
        out[key] = {'e': [record_line(key, e, kind) for day, _, kind in mine for e in by_day[day]]}
        only[key] = [[md(n), md(n), kind, 0, *hours(by_day['hours'][day])] for day, n, kind in mine]
        days |= {n for _, n, _ in mine}
        if key == 'gramophone':  # its records of the day play in the hour of its sacred ones, which has the rest of it
            sacred = {md(n): by_day['hours'][day] for day, n, _ in mine}
    if picks.get('poems'):
        out.setdefault('storytime', {'s': [], 'p': []})['p'] = group(picks['poems'], lambda r: {'i': r[0]}, lambda r: f'{r[1]}|{r[2]}|{r[3]}|{r[4]}')
    first, last = min(days), max(days)
    every = [md(first), md(last), EASTER, 0, 0, 24]  # a station's day: its programs at set times, and nothing drawn
    return {'from': (sunday + datetime.timedelta(days=first)).isoformat(), 'to': (sunday + datetime.timedelta(days=last)).isoformat(), 'k': EASTER, 'note': NOTE,
            'days': [every], 'only': only, 'set': sets, 'fill': [[md(0), 0, picks.get('open', 1)]], 'sacred': sacred, **out}


def record_line(key, e, kind):
    """A record's line for the season's catalog: its station's own fields as far as its place in a set, the kind of day it
    plays on, and, on the Gramophone, the mark its own catalog's line would end with: a sermon's, which makes it the
    week's one (src/engine/05-rotation.js buildWeek)."""
    width, p = 7 if key == 'gramophone' else 8, e.split('|')
    return '|'.join([*p[:width], *[''] * (width - len(p)), kind, *p[width:]])


def jukebox(p):
    """The Jukebox's sides for each day, as its picks' hours and the rest name them."""
    with open(os.path.join(ROOT, 'research', 'jukebox', 'easter.json'), encoding='utf-8') as f:
        kept = json.load(f)['e']
    with open(os.path.join(ROOT, 'catalog', 'jukebox.json'), encoding='utf-8') as f:
        by = {e.split('|')[0]: e for e in json.load(f)['e']}
    days = {day: [by[i] for i in p.get('also', {}).get(day, [])] for day in DAYS}
    for e in kept:
        title = e.split('|')[4]
        days['palm' if OF_PALM.search(title) else 'friday' if OF_FRIDAY.search(title) else 'easter'].append(e)
    return {'hours': p['hours'], **{day: sorted(v, key=lambda e: e.split('|')[3:5]) for day, v in days.items()}}


def hours(span):
    """["08:00", "10:00"] as the hours of a day's row: 8, 10."""
    return [int(x.split(':')[0]) + int(x.split(':')[1]) / 60 for x in span]


def cataloged(have, keys):
    """Adds to have the files the stations' own catalogs hold ({(item, file): seconds}): a season's set piece can be one a
    station plays the year round."""
    for key in keys:
        with open(os.path.join(ROOT, 'catalog', key + '.json'), encoding='utf-8') as f:
            c = json.load(f)
        for group in [*c.get('s', []), *c.get('p', []), *c.get('w', [])]:
            for e in group.get('e') or group.get('t') or []:
                name, secs = e.split('|')[:2]
                have.setdefault((group.get('i') or c.get('i'), name), float(secs))  # a work with no item of its own is in the catalog's
    return have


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
    for name in ('otr', 'otrsets', 'easter', 'storytime', 'poems', 'sacred', 'gramophone', 'nocturne', 'classical', 'comedies', 'classics', 'older'):
        p = os.path.join(LIBRARY, name + '.json.gz')
        if os.path.exists(p):
            with gzip.open(p, 'rt', encoding='utf-8') as f:
                walk(json.load(f), None)
    # The comedies and the classics were heard, and their lengths counted from the sound: those go before what the Archive's lists say.
    for name in ('comedypicks', 'classicpicks'):
        p = os.path.join(LIBRARY, name + '.json.gz')
        if os.path.exists(p):
            with gzip.open(p, 'rt', encoding='utf-8') as f:
                have.update({(r[0], r[1]): r[2] for rows in json.load(f)['series'].values() for r in rows})
    # So were the clearer copies of the older series (research/comedies/clearer.py).
    with gzip.open(os.path.join(LIBRARY, 'clearer_swaps.json.gz'), 'rt', encoding='utf-8') as f:
        have.update({(r[3], r[4]): r[5] for part in json.load(f).values() for by in part.values() for rows in by.values() for r in rows})
    # The Easter survey keeps a LibriVox reading's larger copies; Story Hour plays the 64 kb/s one every reading also has.
    for (item, name), secs in list(have.items()):
        if str(item).endswith('librivox') and not name.endswith('_64kb.mp3'):
            have.setdefault((item, re.sub(r'(_128kb)?\.mp3$', '_64kb.mp3', name)), secs)
    return have


# The surveys' own keys, so a dictionary under one is an item's detail and not an item
KEYS = {'files', 'episodes', 'poems', 'stories', 'item', 'items', 'sets', 'records', 'collections', 'otr', 'librivox', 'g78', 'classical', 'tapers', 'pirates', 'radio', 'seals', 'sections'}


def check(picks):
    """The picks no survey or catalog has as they're given: a file by that name in that item, within two seconds of that length."""
    have, out = cataloged(surveyed(), picks['set']), []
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


def measure_list(H):
    """Every file the catalog names, in the form tools/loudness_survey.js measures from: dist/easter-all.json."""
    files = []

    def add(pool, item, name, secs, title):
        files.append({'pool': pool, 'id': item, 'f': name, 'd': round(float(secs)), 't': title})
    for key, c in H.items():
        for kind, pool in (('s', key), ('p', 'poems' if key == 'storytime' else key)) if isinstance(c, dict) and key in (*OTR, 'storytime', 'numbers') else ():
            for s in c.get(kind, []):
                for e in s['e']:
                    add(pool, s['i'], *e.split('|')[:3])
        for w in (c.get('w') or c['s']) if key in ('nocturne', 'tapers') else ():
            for e in w['t']:
                add(key, w['i'], *e.split('|')[:3])
        if key in ('gramophone', 'jukebox'):
            for e in c['e']:
                item, name, secs, _, title = e.split('|')[:5]
                add('g78' if key == 'gramophone' else 'juke', item, name, secs, title)
    os.makedirs(os.path.join(ROOT, 'dist'), exist_ok=True)
    with open(os.path.join(ROOT, 'dist', 'easter-all.json'), 'w', encoding='utf-8') as f:
        json.dump({'made': 'easter', 'seed': 0, 'pools': {}, 'files': files}, f)
    print(len(files), 'files to measure')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--year', type=int, default=2027)
    ap.add_argument('--list', action='store_true', help='write the files of catalog/easter.json as it stands to dist/easter-all.json, to measure')
    ap.add_argument('--no-check', action='store_true', help="don't look the picks up in the surveys")
    a = ap.parse_args()
    if a.list:
        with open(os.path.join(ROOT, 'catalog', 'easter.json'), encoding='utf-8') as f:
            return measure_list(json.load(f))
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
