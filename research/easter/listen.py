#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""The page to hear Easter's programs on before they air: every one of catalog/easter.json's, by day and station, with a
button that plays it, one that jumps to where it first turns to Easter (picks.json's j, in seconds) unless that's in its
first half minute, and one that marks it to leave out. The announcers' Easter lines come first, once they're recorded
(audio/announcements, approved or waiting to be). It's the commercials' page (research/spots/page.py), filled with these.

    python3 research/easter/listen.py [--out DIR]  # writes DIR/easter.html (tools/build.py --preview: in listen/)

Its times are Central, the owner's.
"""
import argparse
import datetime
import json
import os
import shutil
import sys
import zoneinfo

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.join(ROOT, 'research'), os.path.join(ROOT, 'research', 'spots')]
import archive  # noqa: E402
import build  # noqa: E402
import page as spots  # noqa: E402

CENTRAL, EASTERN = zoneinfo.ZoneInfo('America/Chicago'), zoneinfo.ZoneInfo('America/New_York')
SAID = ('What the stations would play for Easter: {n} programs, records and poems, {h:.1f} hours in all{lines}. Times are Central. '
        'A small button with a time jumps to where the program first turns to Easter.')
LINES = ('easter', 'easter-greeting')  # the promos in tools/voices/scripts.txt
ON = {-7: 'Palm Sunday', -2: 'Good Friday', -1: 'Holy Saturday', 0: 'Easter Sunday'}


def clock(t):
    """7 PM, 7:30 PM, midnight or noon."""
    if (t.hour, t.minute) in ((0, 0), (12, 0)):
        return 'midnight' if t.hour == 0 else 'noon'
    return t.strftime('%-I:%M %p' if t.minute else '%-I %p')


def rows(picks, year):
    """The page's rows, and its headings: {key: heading}, by day and then station."""
    with open(os.path.join(ROOT, 'src', 'stations.json'), encoding='utf-8') as f:
        names = {s['key']: s['name'] for s in json.load(f)['stations']}
    sunday, heads, out = build.easter(year), {}, []

    def when(day, at):
        h, m = map(int, at.split(':'))
        d = sunday + datetime.timedelta(days=day)
        return datetime.datetime(d.year, d.month, d.day, h, m, tzinfo=EASTERN).astimezone(CENTRAL)

    def add(day, order, key, head, title, said, item, file, secs, **more):
        k = f'{day + 100:03d}-{order}-{key}'
        d = sunday + datetime.timedelta(days=day)
        heads[k] = f"{ON.get(day, d.strftime('%A'))}, {d.strftime('%-d %B')}: {head}"
        url = archive.download_url(item, file)
        out.append({'k': k, 't': title, 'y': said, 'd': round(float(secs)), 'u': url, 'm': url, 's': 0, 'e': 0, **{a: b for a, b in more.items() if b}})
    for i, (key, sets) in enumerate(picks['set'].items()):
        for r in sets:
            t = when(*r['at'])
            at = clock(t) + ('' if t.date() == sunday + datetime.timedelta(days=r['at'][0]) else t.strftime(' %A'))
            more = {'n': r.get('say'), 'j': [r['j']] if r.get('j', 0) >= 30 else None}
            if isinstance(r['t'], list):
                whole = r['n'] if key == 'nocturne' else r['v']
                for e in r['t']:
                    f, secs, name = e.split('|')[:3]
                    add(r['at'][0], i, key, names[key], whole + (f': {name}' if name else ''), ' · '.join([at, r['c'] if key == 'nocturne' else r['a'], r['p'] if key == 'nocturne' else r['d']]), r['i'], f, secs, **more)
                    more = {}
            else:
                who = {'storytime': r.get('a'), 'numbers': r.get('x')}.get(key) or r.get('n')
                aired = datetime.date.fromisoformat(r['y']).strftime('first aired %-d %B %Y') if len(r.get('y') or '') == 10 else ''
                add(r['at'][0], i, key, names[key], r['t'], ' · '.join(x for x in (at, who, aired) if x), r['i'], r['f'], r['d'], **more)
    for i, (key, p) in enumerate({'gramophone': picks.get('gramophone'), 'jukebox': build.jukebox(picks['jukebox']) if 'jukebox' in picks else None}.items()):
        for name, (day, _) in ((n, d) for n, d in build.DAYS.items() if p and n in p['hours']):
            a, b = (clock(when(day, x)) for x in p['hours'][name])
            for e in p[name]:
                item, file, secs, year, title, *who = e.split('|')
                add(day, 20 + i, key, f'{names[key]}, records from {a} to {b}', title, ' · '.join(x for x in (year, who[0] if who else '') if x), item, file, secs)
    for item, file, secs, title, poet in picks.get('poems', []):
        add(0, 30, 'poems', f"{names['storytime']}, poems between its stories", title, poet, item, file, secs)
    order = sorted(heads)
    return sorted(out, key=lambda r: order.index(r['k'])), {k: heads[k] for k in order}


def lines(out):
    """The announcers' Easter lines, a row each, with their takes copied beside the page."""
    here, mine = os.path.join(ROOT, 'audio', 'announcements'), []
    with open(os.path.join(here, 'manifest.json'), encoding='utf-8') as f:
        stations = json.load(f)['stations']
    for s in stations:
        for c in (c for c in s['clips'] if c.get('promo') in LINES):
            to = f"easter/{c['file'].replace('/', '-')}"
            os.makedirs(os.path.join(out, 'easter'), exist_ok=True)
            shutil.copy2(os.path.join(here, c['file']), os.path.join(out, to))
            mine.append({'k': '000-lines', 't': c['text'], 'y': f"{s['name']} · {'greeting' if c['promo'] == LINES[1] else 'promo'}", 'd': round(c['seconds']), 'u': to, 'm': to, 's': 0, 'e': 0})
    return mine


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=os.path.join(ROOT, 'out', 'listen'))
    ap.add_argument('--year', type=int, default=2027)
    a = ap.parse_args()
    with open(os.path.join(HERE, 'picks.json'), encoding='utf-8') as f:
        mine, heads = rows(json.load(f), a.year)
    os.makedirs(a.out, exist_ok=True)
    said = lines(a.out)
    text = SAID.format(n=len(mine), h=sum(r['d'] for r in mine) / 3600, lines=f", after the announcers' {len(said)} lines" if said else '')
    if said:
        mine, heads = said + mine, {'000-lines': 'The announcers’ lines', **heads}
    path = os.path.join(a.out, 'easter.html')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(spots.fill('easter', f'Easter {a.year}, to hear', text, 'Easter', heads, 'Find a title, a name or a year', mine))
    print(path, text)


if __name__ == '__main__':
    main()
