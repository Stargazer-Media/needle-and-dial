#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""The recording of each comedy broadcast that Laugh Line plays: hear.py's pick of its copies, less what hearing it ruled out.

    python3 research/comedies/pick.py            writes research/library/comedypicks.json.gz, and says what it left out
    python3 research/comedies/pick.py --flagged  lists the ones to look up in the runs' logs, and why, and writes nothing

Left out, by what was heard: a broadcast none of whose copies would open; one too noisy or muffled to follow (faint()); one that
is another date's recording again (its sketch(), hear.py's, shares SAME of its numbers or more: of the two, the one whose date
more copies bear out, then the better-sounding); and those series.json's "out" names, each with why, by hand, after the log
was read. A series' holiday episodes are picked like the rest: the library's build (research/library/build.py, otr) keeps
them off the rotation, for their season.

The picks are {series: [[item, file, seconds, title, date], ...]} in the order they aired, or by their numbers where those
are all there is. A title comes from a cataloger or a file's name (copies.py), or series.json's "titles" where neither will do.
"""
import datetime
import gzip
import json
import os
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import copies  # noqa: E402
import hear  # noqa: E402

OUT = os.path.join(hear.LIBRARY, 'comedypicks.json.gz')
FAINT, DULL = (8, 1.5), (12, 2.5)  # decibels of voice over the quiet, and kHz of voice left: see faint()
SMALL = 'A|An|The|Of|In|At|For|To|Or|On|And|By|With|From|As'  # words a title has in small letters
SAME = 5  # numbers two sketches share when they're of one recording: two programs share none, or one or two of a slogan's


def cased(t):
    """A title in capitals as the rest are: its small words in small letters, but for the first, the last and one after a
    colon, a semicolon or a dash; and, where most of its words have capitals, is and are with theirs."""
    t = re.sub(rf"(?<=[\w'’,?!)] )(?:{SMALL})(?= \S)", lambda m: m[0].lower(), t)
    words = re.findall(r"[A-Za-z][\w'’]*", t)
    if sum(w[0].isupper() for w in words) * 2 >= len(words):
        t = re.sub(r'(?<=[\w\'’] )(?:is|are|was|be|his|her|it|its)(?= \S)', lambda m: m[0].capitalize(), t)
    return t


def titled(b, cfg):
    """A broadcast's title: put right by hand (titles, by its date, its number or the title it had), or its own, by the
    series' own rules (rename: a pattern and what it becomes), or the day it aired."""
    by_hand = cfg.get('titles', {})
    t = next((by_hand[k] for k in (b['d'] or f"#{b['n']}", b['t']) if k in by_hand), None)
    if t is None:
        t = re.sub(r'\s*\((?:OTR|JD[ #]?\d+|x+)\)|\s*\[(?:OTR|x+)\]', '', b['t']).strip(' -_')
        t = re.sub(r"^Guests?(?: ?[-:/] ?| (?=[A-Z][\w'’]+ [A-Z][\w'’]+$))", 'With ', re.sub(r'^First Song - ', 'First Song: ', t))
        t = re.sub(r'(?:,| -|:)? \(?P(?:ar)?t\.? ?(\d)\)?(?= of \d|$)', r', Part \1', t.replace(' & ', ' and '))
        for rx, to in cfg.get('rename', []):
            t = re.sub(rx, to, t)
        t = cased(t[:1].upper() + t[1:])
    if (not t or re.fullmatch(r'(?:unknown|untitled)(?: title| episode| show)?', t, re.I)) and b['d']:
        d = datetime.date.fromisoformat(b['d'])
        t = f'Broadcast of {d:%B} {d.day}, {d.year}'
    return t.replace('|', '/')


def faint(q, words):
    """Whether a recording is too noisy or muffled to follow: under either of FAINT's numbers; or under either of DULL's,
    where the recognizer made out less than a word a second in the middle of it too."""
    clean, top = q['voice'] - q['floor'], q['top']
    return clean < FAINT[0] or top < FAINT[1] or ((clean < DULL[0] or top < DULL[1]) and words[1] < 60)


def twins(rows):
    """The rows whose recording is another row's: {row's place: the place of the one to keep}."""
    by, near = defaultdict(list), Counter()
    for n, r in enumerate(rows):
        for h in r['row'].get('sketch') or []:
            by[h].append(n)
    for ns in by.values():
        for a in range(len(ns)):
            for b in range(a + 1, len(ns)):
                near[ns[a], ns[b]] += 1
    out = {}
    for (a, b), shared in sorted(near.items()):
        if shared < SAME or a in out or b in out:
            continue
        # the better date (more recordings of it), then the better sound
        rank = lambda r: (bool(r['b']['d']), len({round(c['s'] / 3) for c in r['b']['c']}), r['score'])  # noqa: E731
        worse, better = (a, b) if rank(rows[b]) > rank(rows[a]) else (b, a)
        out[worse] = better
    return out


def picks(say=None):
    """{series: [[item, file, seconds, title, date]]}, and what's left out, as lines, in say."""
    items, known = copies.found(), hear.before()[0]
    out, flagged = {}, []
    say = say if say is not None else []
    for name, cfg in copies.series().items():
        rows, why = [], Counter()
        for b in copies.kept(name, cfg, items):
            when = b['d'] or (f"#{b['n']}" if b['n'] else '')
            row = known.get(hear.place([name, when, b['t']]))
            what = f"{name} | {when} | {b['t']}"
            if not row or row['n'] is None:
                why['not heard' if not row else 'none of its copies opens'] += 1
                say.append(f'{"not heard" if not row else "none opens"}: {what}')
                continue
            if when in cfg.get('out', {}) or b['t'] in cfg.get('out', {}):
                why['by hand'] += 1
                continue
            cs, qs = hear.numbers(row)
            c, q = cs[row['n']], qs[row['n']]
            if faint(q, row.get('words', [0, 0])):
                why['too faint'] += 1
                say.append(f"too faint ({q['voice'] - q['floor']:.0f} dB, {q['top']} kHz, {c['k']} kb/s): {what}")
                continue
            rows.append({'b': b, 'row': row, 'c': c, 'score': hear.score(c, q)})
            if when not in cfg.get('fine', []) and (row.get('modern') or not row.get('says') or sum(row.get('words', [0])) < 60):
                flagged.append(f"{what} | says {row.get('says')} words {row.get('words')} {' '.join(row.get('modern') or [])}")
        for worse, better in twins(rows).items():
            why['a recording again'] += 1
            say.append(f"again: {name} | {rows[worse]['b']['d']} {rows[worse]['b']['t']} = {rows[better]['b']['d']} {rows[better]['b']['t']}")
            rows[worse]['again'] = 1
        out[name] = [[r['c']['i'], r['c']['f'], r['c']['s'], titled(r['b'], cfg), r['b']['d'] or cfg.get('year', '')] for r in rows if not r.get('again')]
        say.append(f"## {name}: {len(out[name])} picked" + (f" (left out: {', '.join(f'{k} {v}' for k, v in why.most_common())})" if why else ''))
    return {n: v for n, v in out.items() if v}, flagged


def main():
    said = []
    got, flagged = picks(said)
    if '--flagged' in sys.argv:
        print('\n'.join(flagged))
        return
    with gzip.GzipFile(OUT, 'wb', mtime=0) as f:
        f.write(json.dumps({'series': got}, ensure_ascii=False, separators=(',', ':')).encode())
    print('\n'.join(said))
    print(f"{len(got)} series, {sum(map(len, got.values()))} broadcasts, {sum(r[2] for v in got.values() for r in v) / 3600:.0f} hours; {len(flagged)} to look up (--flagged)")


if __name__ == '__main__':
    main()
