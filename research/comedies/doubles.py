#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Two broadcasts of one series that say the same, and that the picking takes for two:
python3 research/comedies/doubles.py LOG... [--series NAME] [--least 0.15] [--classics]

alike.py goes by a few numbers of each recording's opening and middle, and wants both alike. So it misses a network's
repeat, which has a new opening and other advertising (NBC ran about 25 Fibber McGee shows of 1953 to 1955 again in
1955-56), and a copy with its start cut off. This goes by the words, which are in the logs of the listening runs and
nowhere else (hear.py): for each two broadcasts of a series, how many of the rare runs of three words in one the other has
too, a run being rare if five of the series' dates have it or fewer.

It's for somebody to read, for not all it lists are doubles: an advertisement runs for some weeks, and a script done again
years later is a broadcast of its own, with another sponsor. Of a double, series.json gets the date that's wrong and the
right one ("wrong"), or the file and its date ("dates"), or the one to leave out ("out"), and the next listening hears every
copy of both.

The logs: gh api repos/OWNER/REPO/actions/runs/RUN/jobs has the jobs' ids, and .../actions/jobs/ID/logs each one's.
"""
import argparse
import difflib
import re
import sys
from collections import Counter, defaultdict
from itertools import combinations

import alike
import copies
import hear

FEW = 5  # a run of three words is rare if this many of its series' dates have it, or fewer
SOME = 25  # how many rare ones two broadcasts share before they're worth a look
COPY = re.compile(r'^COPY (.*)\nOPENS ?(.*)\nMIDDLE ?(.*)$', re.M)


def heard(logs):
    """What the logs say of each copy, {its item/its file: [its opening's words, its middle's]}."""
    out = {}
    for path in logs:
        with open(path, encoding='utf-8', errors='replace') as f:
            text = re.sub(r'^\ufeff?\d{4}-\d\d-\d\dT[\d:.]+Z ', '', f.read(), flags=re.M)
        for m in COPY.finditer(text):
            out[m[1]] = [re.findall(r'[a-z0-9]+', re.sub("['’]", '', t.lower())) for t in m.groups()[1:]]
    return out


def runs(words):
    """The runs of three words in a stretch."""
    return {tuple(words[k:k + 3]) for k in range(len(words) - 2)}


def together(name, cfg, bs, known):
    """The pairs of a series' dates that the picking takes for one recording, or that series.json says are or aren't."""
    said = {(a, b) for a, right in cfg.get('wrong', {}).items() for b in right}
    apart = {tuple(x) for x in cfg.get('again', [])}
    at = [(hear.when(b) or b['t'], h['sketch']) for b in bs for h in hear.found(b, known)[2]]
    of = defaultdict(set)
    for (when, _), group in zip(at, alike.groups(at, said, apart), strict=True):
        of[group].add(when)
    return {frozenset(p) for p in said | apart} | {frozenset(p) for whens in of.values() for p in combinations(whens, 2)}


def longest(a, b, rare):
    """The run of words two broadcasts share that has the most rare ones in it."""
    best = (0, '')
    for x, y in zip(a, b, strict=True):
        for m in difflib.SequenceMatcher(None, x, y, autojunk=False).get_matching_blocks():
            run = x[m.a:m.a + m.size]
            best = max(best, (len(runs(run) & rare), ' '.join(run)))
    return best[1]


def doubles(name, cfg, items, said, known, least):
    """A series' pairs, the likeliest first: (the share of the rare runs, of their openings' and of their middles', the two
    dates, their titles, how long each is, and the longest run they share)."""
    out = cfg.get('out', {})
    bs = [b for b in copies.kept(name, cfg, items) if hear.when(b) not in out and b['t'] not in out]
    words = {}  # {date: (title, length, the opening's words and the middle's of the first copy heard, the runs of every one's)}
    for b in bs:
        for c in b['c']:
            x = said.get(f"{c['i']}/{c['f']}")
            if x:
                mine = words.setdefault(hear.when(b) or b['t'], (b['t'], round(c['s']), x, (set(), set())))
                for has, part in zip(mine[3], x, strict=True):
                    has |= runs(part)
    dates = Counter(run for *_, (a, b) in words.values() for run in a | b)
    rare = {run for run, n in dates.items() if 2 <= n <= FEW}
    having = defaultdict(list)
    for when, (*_, (a, b)) in words.items():
        for run in (a | b) & rare:
            having[run].append(when)
    one, found = together(name, cfg, bs, known), []
    for (p, q), n in Counter(pair for whens in having.values() for pair in combinations(sorted(whens), 2)).items():
        (t, s, x, a), (u, r, y, b) = words[p], words[q]
        share = n / max(1, min(len(a[0] | a[1]), len(b[0] | b[1])))
        if n >= SOME and share >= least and frozenset((p, q)) not in one:
            parts = [len(k & m) / max(1, min(len(k), len(m))) for k, m in zip(a, b, strict=True)]
            found.append((share, *parts, p, q, t, u, s, r, longest(x, y, rare)))
    return sorted(found, reverse=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('logs', nargs='+')
    ap.add_argument('--series', action='append')
    ap.add_argument('--least', type=float, default=0.15)
    ap.add_argument('--classics', action='store_true', help="the other stations' series, not Laugh Line's (copies.py)")
    a = ap.parse_args()
    said, items, known = heard(a.logs), copies.found(), hear.before()[0]
    for name, cfg in copies.series().items():
        if a.series and name not in a.series:
            continue
        for share, opening, middle, p, q, t, u, s, r, run in doubles(name, cfg, items, said, known, a.least):
            print(f'{name} | {p} {t} ({s} s) | {q} {u} ({r} s) | {share:.2f} shared, {opening:.2f} of the openings, {middle:.2f} of the middles | {run[:160]}')


if __name__ == '__main__':
    sys.exit(main())
