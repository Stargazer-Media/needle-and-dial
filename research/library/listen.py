#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""The page to hear the Gramophone's sermons on before they air (research/library/sermons.json): those that take turns in
its Sunday-morning hour, each with the first Sunday it plays, those kept for a holiday, a preacher's songs, which aren't
counted, and those left out, with why. It's the commercials' page (research/spots/page.py), filled with these.

    python3 research/library/listen.py [--out DIR]  # writes DIR/sermons.html (tools/build.py --preview: in listen/)
"""
import argparse
import datetime
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, 'research'), os.path.join(ROOT, 'research', 'spots'), os.path.join(ROOT, 'tools')]
import archive  # noqa: E402
import blocks  # noqa: E402
import page as spots  # noqa: E402

KINDS = {'air': 'One a Sunday, in this order', 'season': 'Kept for a holiday', 'songs': 'Sung, so among the hour’s songs', 'out': 'Left out, and why'}
SAID = ('The sermons for the Gramophone’s Sunday hour of sacred records, 7 to 8 AM Central: one a week, about halfway through. '
        '{n} take turns, each shown with the first Sunday it plays, and {m} are kept for a holiday.')


def sundays():
    """The Sundays from the hour's first on, but Easter Sunday, which has a sermon of its own."""
    with open(os.path.join(ROOT, 'catalog', 'easter.json'), encoding='utf-8') as f:
        easter = json.load(f)['to']
    d = datetime.date.fromisoformat(blocks.START) + datetime.timedelta(days=6)
    while True:
        if d.isoformat() != easter:
            yield d
        d += datetime.timedelta(days=7)


def rows(lists):
    """The page's rows, as spots.fill() takes them."""
    out, days = [], sundays()
    for kind in KINDS:
        for r in lists[kind]:
            when = next(days).strftime('%-d %B') if kind == 'air' else r.get('for')
            if kind == 'songs' and r['y'] + 101 > int(blocks.START[:4]):  # out of copyright only then
                when = f"from January {r['y'] + 101}"
            url = archive.download_url(r['i'], r['f'])
            out.append({'k': kind, 't': r['t'], 'y': ' · '.join(x for x in (when, r['a'], str(r['y'] or '')) if x), 'd': r['d'],
                        'u': url, 'm': url, 's': 0, 'e': 0, 'n': r.get('why') or r.get('says', '')})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=os.path.join(ROOT, 'out', 'listen'))
    a = ap.parse_args()
    with open(os.path.join(HERE, 'sermons.json'), encoding='utf-8') as f:
        lists = json.load(f)
    os.makedirs(a.out, exist_ok=True)
    path, said = os.path.join(a.out, 'sermons.html'), SAID.format(n=len(lists['air']), m=len(lists['season']))
    with open(path, 'w', encoding='utf-8') as f:
        f.write(spots.fill('sermons', 'The Gramophone’s sermons, to hear', said, 'the Gramophone\\u2019s sermons', KINDS, 'Find a title, a name or a year', rows(lists)))
    print(path, said)


if __name__ == '__main__':
    main()
