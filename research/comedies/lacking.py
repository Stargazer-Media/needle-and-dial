#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""What the older series of the five old-time radio stations lack: the broadcasts that the sets compared for clearer copies
hold (older.json, clearer.py) and the stations don't play (the owner's yes to adding them, 29 Dec 2026).

copies.py, hear.py and pick.py do the work, given --older, as they did for the comedies and the classics: research/older/series.json
has the settings, research/library/older.json.gz the files. What's different is that most of what those sets hold is on the
air already, some of it under another date or title: an uploader's slip, a cataloger's own words for a show that never had a
title, a transcription that was sent out again two years later. So a broadcast counts as lacking if

  - none of its copies is on the air, and nothing is under its date;
  - no show within two weeks of it has a title like its own, nor one without a date (on_air);
  - it's the series' own: another star's program under its name in the radio index is left out by the days that the series
    ran on (days), by its name (not), by its length or by hand (out);

and every show of its series that's on the air is heard beside it, for it may be one of them all the same: an uploader's date
can be years off, and a cataloger's title his own. pick.py then goes by what's said in them, and leaves out each that's on
the air.

    python3 research/comedies/lacking.py [SERIES]     lists what a series lacks, and how many shows would be heard beside it
"""
import datetime
import difflib
import functools
import os
import re
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
if __name__ == '__main__':
    sys.argv.append('--older')
import clearer  # noqa: E402
import copies  # noqa: E402

CLOSE, SAME = 0.6, 0.8  # how much two titles share, of 1, to be worth a look, and to be one show's
NEAR = 14  # days: how far off its date an uploader may have a show whose title says which it is
TEST = re.compile(r'\baud(?:ition)?\d?\b|\brehears|\btest\b|\bpilot\b|\brecording session\b', re.I)
FEW = {'case', 'matter', 'adventure', 'episode', 'show', 'part', 'with', 'guest', 'guests', 'in', 'for', 'on', 'at'}  # words that tell no title from another


@functools.cache
def aired():
    """What the stations play of the older series (clearer.aired()), each show with the recording it's played from now, too, its
    set's or a clearer copy: 'now': (item, file, seconds)."""
    now = {tuple(r[:2]): tuple(r[3:6]) for part in ('year', 'seasons') for by in clearer.read(clearer.SWAPS)[part].values() for rows in by.values() for r in rows}
    return {n: [{**e, 'now': now.get((e['i'], e['f']), (e['i'], e['f'], round(e['secs'])))} for e in es] for n, es in clearer.aired().items()}


def usual(name, shows):
    """The words that tell none of a series' titles from the rest: its name's, and those that one in eight of them has."""
    often = Counter(w for e in shows for w in set(copies.key(e['t']).split()))
    return FEW | set(copies.key(name).split()) | {w for w, n in often.items() if n > max(3, 0.12 * len(shows))}


def bare(title, words):
    ws = copies.key(re.sub(r'\([^)]*\)|\[[^]]*\]', ' ', title)).split()
    return ' '.join(w for w in ws if w not in words) or ' '.join(ws)


def like(a, b):
    """How much two bare titles share, from 0 to 1, by their letters or by the shorter one's words; 0 if it's under CLOSE."""
    if not a or not b:
        return 0
    x, y = set(a.split()), set(b.split())
    both = len(x & y)
    by_word = 0.95 * both / min(len(x), len(y)) if both > 1 or both and min(len(x), len(y)) == 1 and max(len(x), len(y)) < 4 else 0
    s = difflib.SequenceMatcher(None, a.replace(' ', ''), b.replace(' ', ''))
    by_letter = s.ratio() if s.real_quick_ratio() >= CLOSE and s.quick_ratio() >= CLOSE else 0
    most = max(by_word, by_letter)
    return most if most >= CLOSE else 0


def apart(a, b):
    """The days between two dates."""
    return abs((copies.day(a) - copies.day(b)).days)


def holiday(b):
    """Whether a broadcast is kept for a holiday, by the library build's rule."""
    return copies.library_build().for_season(b['t'], b['d'])


def off_days(cfg, d):
    """Whether a date isn't one of the days the series ran on, where series.json says which (days: [[since, until, the days of
    the week, 0 for Monday], ...])."""
    return any(since <= d <= until and datetime.date.fromisoformat(d).weekday() not in days for since, until, days in cfg.get('days', []) if d)


def lacks(name, cfg, items):
    """What a series lacks, and what looked so and isn't: [(why it isn't, or '', the broadcast, [(how alike, the place of a
    show on the air)], the likest first)]."""
    shows = aired()[name]
    files, dates, words = {at for e in shows for at in ((e['i'], e['f']), e['now'][:2])}, {e['d'] for e in shows if e['d']}, usual(name, shows)
    names, out = [bare(e['t'], words) for e in shows], []
    for b in copies.kept(name, cfg, items):
        if any((c['i'], c['f']) in files for c in b['c']) or b['d'] in dates:
            continue
        mine = bare(b['t'], words)
        near = sorted(((s, n) for n, its in enumerate(names) if (s := like(mine, its))), key=lambda x: -x[0])
        by_hand = cfg.get('out', {})
        why = ('by hand' if (b['d'] or b['t']) in by_hand else 'a test' if TEST.search(' '.join([b['t'], *(c['f'].rsplit('/', 1)[-1] for c in b['c'][:3])]).replace('_', ' '))
               else "another's, by its day" if off_days(cfg, b['d'])
               else 'on the air' if any(s >= SAME and not (shows[n]['d'] and b['d']) or shows[n]['d'] and b['d'] and apart(shows[n]['d'], b['d']) <= NEAR for s, n in near)
               else 'played again' if near and near[0][0] >= SAME and any(since <= b['d'] <= until for since, until in cfg.get('repeats', []) if b['d']) else '')
        out.append((why, b, near))
    return out


def kept(name, cfg, items):
    """The broadcasts to hear, as copies.kept() gives them: those that a series lacks, in the order to hear them ('first': 0,
    or 2 for a holiday's, that wait for their season; 'short' where its longest copy may break off), and with them, if any but a holiday's is lacking, all its shows on the
    air ('air': 'year', or 'season' for one that plays at Christmas or Easter alone, first: 1), each with the one copy that
    plays, and as its set has it ('own': [item, file, seconds, title, date]). One that series.json has a doubt of (hear, wrong)
    comes with its other copies, but for those it skips and under the dates it puts right: where another show's recording plays
    under its name, its own may be among them."""
    lacking = [b for why, b, _ in lacks(name, cfg, items) if not why]
    rates = {**{(i, f[0]): f[2] for i, x in items.items() for f in x['files']}, **{(m['id'], m['f']): m['kbps'] for m in clearer.hear.records() if m.get('kbps')}}
    air, shows, doubted = [], aired()[name] if not all(map(holiday, lacking)) else [], clearer.hear.doubted(cfg)
    fixed, skip = cfg.get('dates', {}), {tuple(x) for x in cfg.get('skip', []) if isinstance(x, list)}  # as copies.gathered() has them
    held = [{**c, 'd': fixed.get(f"{c['i']}/{c['f']}", fixed.get(c['i'], c['d']))} for c in clearer.held(name, clearer.config()[name], items) if (c['i'], c['f']) not in skip]
    others = clearer.matched(name, shows, held) if any((e['d'] or e['t']) in doubted for e in shows) else [()] * len(shows)
    lens = clearer.hear.lengths() if shows else {}  # half an hour that its page has down as an hour has nothing at its page's halfway
    for e, cs in zip(shows, others, strict=True):
        i, f, secs = e['now']
        secs = lens.get((i, f), secs)
        c = {'i': i, 'f': f, 's': secs, 'k': rates.get((i, f), 0), 't': e['t'], 'x': bool(copies.INDEX.match(i)), 'tag': ''}
        more = [{**o, 'tag': ''} for o in cs if (o['i'], o['f']) != (i, f)] if (e['d'] or e['t']) in doubted else []
        air.append({'d': e['d'], 'n': 0, 't': e['t'], 'c': [c, *more], 'slot': clearer.slot(secs), 'air': 'year' if e['year'] else 'season', 'own': [e['i'], e['f'], round(e['secs']), e['t'], e['d']], 'first': 1})
    return [{**b, 'first': 2 * holiday(b), 'short': max(c['s'] for c in b['c']) < clearer.hear.SHORT * b['slot']} for b in lacking] + air


if __name__ == '__main__':
    everything, sets = copies.found(), copies.series()
    for one in copies.asked() or sets:
        rows = lacks(one, sets[one], everything)
        its = kept(one, sets[one], everything)
        print(f"## {one}: {sum(b['first'] == 0 for b in its if 'air' not in b)} lacking, {sum(b['first'] == 2 for b in its)} of them a holiday's more, {sum('air' in b for b in its)} of {len(aired()[one])} on the air to hear beside them; left out: "
              + ', '.join(f'{k} {v}' for k, v in Counter(w for w, *_ in rows if w).most_common()))
        if copies.asked():
            for w, b, near in rows:
                print(f"{'- ' + w if w else 'HOLIDAY' if holiday(b) else '+'} | {b['d'] or '----------'} | {b['t'][:60]} | {' '.join(f'''{c['s'] // 60}m{c['k']}''' for c in b['c'][:3])} | "
                      + '; '.join(f"{s:.2f} {aired()[one][n]['d']} {aired()[one][n]['t'][:30]}" for s, n in near[:2]))
