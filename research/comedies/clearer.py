#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Clearer copies of the older series the five old-time radio stations play.

Their first 110 series came from the Old Time Radio Researchers' sets, many at 32 kb/s, copies of copies. Since then others
have posted new transfers of the tapes and the discs: the Ron Bowser-John Dunning Project, the Suspense, Whistler and Casey
Projects, a set of Gunsmoke at 256 kb/s. Matt's rule for one recording posted many times is to keep the best of them, and
his yes to comparing these show by show and swapping in the better ones is of 28 Dec 2026.

    python3 research/comedies/clearer.py --list         every show on the air of those series, with its other copies
    python3 research/comedies/clearer.py 1 4 --sample   a few shows of each, all their copies measured, a share of four
    python3 research/comedies/clearer.py 1 12           every show, measured, and the better copy heard beside the one on the air
    python3 research/comedies/clearer.py --swaps        the better ones into research/library/swaps.json

older.json names each series' sets, and how the radio index opens its titles; older.json.gz (research/library) has what they
hold, as find.py reads it. A show's copies are the files under its date there, and those under its title: a set may have it
a week off. So before one takes the place of the one on the air, a speech recognizer hears the opening and the middle of
both, and they have to be the same broadcast by what's said (alike.py). A copy that isn't clearly better stays out: MORE.

The words go to the run's log and nowhere else; what's saved, in research/library/clearer_N.json.gz (clearest_N for a
sample), is the numbers. Runs on GitHub's servers (library-survey.yml's clearer_ and clearest_ parts). Needs ffmpeg and
requirements/listen.txt.
"""
import difflib
import functools
import glob
import gzip
import json
import os
import re
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'kotw'))
import alike  # noqa: E402
import copies  # noqa: E402
import hear  # noqa: E402

LIBRARY, CATALOG = hear.LIBRARY, os.path.join(copies.ROOT, 'catalog')
SERIES, FOUND, LIST = os.path.join(HERE, 'older.json'), os.path.join(LIBRARY, 'older.json.gz'), os.path.join(LIBRARY, 'clearer.json.gz')
STATIONS = ('whodunit', 'midnight', 'rocket', 'saddle', 'laugh')
MORE = 4  # of hear.score(), how much better a copy must be to take the place of the one on the air
SAMPLE, MOST = 4, 6  # shows of a series in a sample, and the most copies of a show measured there
TRIES = 3  # the copies heard of a show, the best first, till one is its broadcast
SAME = 0.3  # of what's said in the opening or in the middle, the least two copies of one broadcast share
# Sound that somebody has worked over by machine, or cut: not the broadcast's own
WORKED = re.compile(r'restored|enhanced|remaster|denoise|cleaned ?up|noise.?reduc|commercial.?free|no.?commercials|minus.?(?:shows|openings)|normali[sz]ed|sound.?improved|re-?creation|recreated', re.I)


def read(path):
    with gzip.open(path, 'rt', encoding='utf-8') as f:
        return json.load(f)


def write(path, x):
    with gzip.open(path, 'wt', encoding='utf-8') as f:
        json.dump(x, f, separators=(',', ':'), ensure_ascii=False)


def aired():
    """What the stations play of their older series, {series: [{s: station, i, f, secs, t, d}]}: all but the comedies' and the
    classics' picks, whose best copies have been found."""
    new = {(r[0], r[1]) for p in ('comedypicks', 'classicpicks') for rows in read(os.path.join(LIBRARY, p + '.json.gz'))['series'].values() for r in rows}
    out = defaultdict(list)
    for s in STATIONS:
        with open(os.path.join(CATALOG, s + '.json'), encoding='utf-8') as f:
            for x in json.load(f)['s']:
                for e in x['e']:
                    name, secs, title, date = (e.split('|') + [''] * 4)[:4]
                    if (x['i'], name) not in new:
                        out[x['n']].append({'s': s, 'i': x['i'], 'f': name, 'secs': float(secs), 't': title, 'd': date if len(date) == 10 else ''})
    return out


def plain(t):
    """A title however it's written, for telling two apart: its words, without the articles, run together."""
    return copies.key(re.sub(r'\([^)]*\)|\[[^]]*\]', ' ', t)).replace(' ', '')


def held(name, cfg, items):
    """Every recording in a series' items: [{i, f, s, k, t, d, x}], as copies.gathered() has them, its date or '' in d."""
    opens, out = re.compile(rf"(?:{cfg['index']})(?!\w)[\s:,-]*", re.I), []
    keep_out = re.compile(cfg.get('not', r'(?!)'), re.I)
    for ident, x in items.items():
        index = bool(copies.INDEX.match(ident))
        if ident not in cfg['sets'] and not (index and opens.match(x['title'])):
            continue
        title = opens.sub('', x['title'], count=1).strip(' -_.,') if index else ''
        item_date = copies.date_in(x['title'])
        dates = Counter(d for d in map(copies.date_of, x['files']) if d)
        for f in x['files']:
            said = ' '.join([f[0].rsplit('/', 1)[-1], *f[3:4]]).replace('_', ' ')
            if any(rx.search(t) for rx in (copies.PART, copies.ELSEWHERE, WORKED, keep_out) for t in (said, title)):
                continue
            d = copies.date_of(f) or (dates.most_common(1)[0][0] if index and dates else '') or ('' if index else item_date)
            out.append({'i': ident, 'f': f[0], 's': f[1], 'k': f[2], 't': title or copies.file_title(f, name), 'd': d, 'x': index})
    return out


def words(title, usual):
    """What tells a title from the series' others: its words, without those that many of them have (usual)."""
    return [w for w in copies.key(title).split() if w not in usual and not re.fullmatch(r'\d+|[a-z]?\d+[a-z]?', w)]


def nearest(title, shows, usual):
    """The one show, of those with no date, whose title has the most of a file's words, spelled much the same, or None: "The
    Idyll Of Miss Jarah Brown with Garold Mohr" is The Idyll of Miss Sarah Brown."""
    mine, by = words(title, usual), []
    for n, e in enumerate(shows):
        its = words(e['t'], usual)
        both = sum(any(a == b or min(len(a), len(b)) > 3 and difflib.SequenceMatcher(None, a, b).ratio() >= 0.75 for b in mine) for a in its)
        if both:
            by.append((both / len(its), both, n))
    by.sort(reverse=True)
    return by[0][2] if by and by[0][0] >= 0.7 and (len(by) < 2 or by[1][:2] < by[0][:2]) else None


def matched(name, shows, found):
    """Each show's other copies, in the shows' order: the files of its date, less those that another of the series' shows of
    that day has the title of, and the files of its title, if no other show on the air has that."""
    by_date, by_title, days, called = defaultdict(list), defaultdict(list), Counter(e['d'] for e in shows if e['d']), Counter(plain(e['t']) for e in shows)
    often = Counter(w for e in shows for w in set(copies.key(e['t']).split()))
    usual = set(copies.key(name).split()) | {w for w, n in often.items() if n > max(3, 0.12 * len(shows))} | {'with', 'episode', 'show', 'part'}
    bare = [n for n, e in enumerate(shows) if not e['d']]
    loose = defaultdict(list)  # the files of each show with no date, by its title's words
    for c in found:
        if c['d']:
            by_date[c['d']].append(c)
        by_title[plain(c['t'])].append(c)
        if bare and (k := nearest(c['t'], [shows[n] for n in bare], usual)) is not None:
            loose[bare[k]].append(c)
    out = []
    for n, e in enumerate(shows):
        its, cs = plain(e['t']), {}
        others = [o for o in shows if o['d'] == e['d'] and o is not e] if e['d'] and days[e['d']] > 1 else []
        for c in by_date.get(e['d'], ()) if e['d'] else ():
            if others and max(difflib.SequenceMatcher(None, plain(c['t']), plain(o['t'])).ratio() for o in others) >= difflib.SequenceMatcher(None, plain(c['t']), its).ratio():
                continue
            cs[c['i'], c['f']] = {**c, 'by': 'date'}
        for c in [*(by_title.get(its, ()) if len(its) > 3 and called[its] == 1 else ()), *loose[n]]:
            cs[c['i'], c['f']] = {**c, 'by': 'both' if (c['i'], c['f']) in cs else 'title'}
        cs.pop((e['i'], e['f']), None)
        out.append(list(cs.values()))
    return out


def slot(secs):
    return min(copies.SLOTS, key=lambda s: abs(s - secs))


def config():
    with open(SERIES, encoding='utf-8') as f:
        return json.load(f)['series']


def listed():
    """Every show on the air of the older series that has another copy: [{s, n, t, d, slot, c: [copy, the one on the air first]}]."""
    items, cfgs, out = read(FOUND)['items'], config(), []
    with open(hear.MEASURED, encoding='utf-8') as f:
        rate = {(m['id'], m['f']): m['kbps'] for m in json.load(f)['files'] if m.get('kbps')}
    for name, shows in aired().items():
        found = held(name, cfgs[name], items)
        known = {(c['i'], c['f']): c for c in found}
        for e, cs in zip(shows, matched(name, shows, found), strict=True):
            its = {**known.get((e['i'], e['f']), {'i': e['i'], 'f': e['f'], 'x': bool(copies.INDEX.match(e['i']))}), 's': round(e['secs'])}
            its['k'] = rate.get((e['i'], e['f'])) or its.get('k') or 0
            room, seen, others = slot(e['secs']), [its], []
            for c in sorted(cs, key=lambda c: (c['x'], -c['k'], c['i'], c['f'])):  # a set's before the radio index's of the same file
                if not any(abs(o['s'] - c['s']) <= 1 and abs(o['k'] - c['k']) <= 1 for o in seen):
                    seen.append(c)
                    if c['s'] <= copies.OVER * room or c['s'] <= its['s'] + hear.SPARE:
                        others.append(c)
            if others:
                out.append({'s': e['s'], 'n': name, 't': e['t'], 'd': e['d'], 'slot': room, 'c': [[c['i'], c['f'], c['s'], c['k'], c.get('by', '')] for c in [its, *others]]})
    return out


def as_copies(row):
    return [{'i': c[0], 'f': c[1], 's': c[2], 'k': c[3], 'x': bool(copies.INDEX.match(c[0]))} for c in row['c']]


def sampled(rows, sources):
    """A few shows of each series, spread over its run: those with a copy from the most of its sources."""
    by = defaultdict(list)
    for r in rows:
        by[r['n']].append(r)
    out = []
    for its in by.values():
        parts = [its[k * len(its) // SAMPLE:(k + 1) * len(its) // SAMPLE] for k in range(SAMPLE)]
        out += [max(p, key=lambda r: len({sources(c[0]) for c in r['c']})) for p in parts if p]
    return out


def chosen(row, few=None):
    """The copies of a show to measure: the one on the air, and the best worth measuring by bit rate and length (hear.worth)."""
    cs = as_copies(row)
    if few:  # a sample: one of each source, the best bit rates first
        out, seen = [cs[0]], {cs[0]['i']}
        for c in sorted(cs[1:], key=lambda c: (-hear.tier(c['k']), c['x'], -c['k'])):
            if c['i'] not in seen and not (c['x'] and sum(o['x'] for o in out) > 1):
                seen.add(c['i'])
                out.append(c)
        return out[:few]
    best = hear.worth(cs[1:], row['slot'])
    return [cs[0], *best]


def main():
    if '--list' in sys.argv:
        rows = listed()
        write(LIST, {'shows': rows})
        print(len(rows), 'shows with another copy,', sum(len(r['c']) - 1 for r in rows), 'copies')
        return
    part, parts = map(int, [a for a in sys.argv[1:] if not a.startswith('--')][:2])
    sample = '--sample' in sys.argv
    rows = read(LIST)['shows']
    if sample:
        rows = sampled(rows, lambda i: 'index' if copies.INDEX.match(i) else i)
    mine, t0, done = rows[part - 1::parts], time.time(), []
    print(f'share {part} of {parts}: {len(mine)} of {len(rows)} shows', flush=True)

    def fetched(r):
        cs = chosen(r, MOST if sample else None)
        return r, cs, [hear.measured(c) for c in cs]
    with ThreadPoolExecutor(10) as pool:
        todo, waiting = iter(mine), set()
        while True:
            while len(waiting) < 14 and time.time() - t0 < hear.HOURS * 3600 and (r := next(todo, None)):
                waiting.add(pool.submit(fetched, r))
            if not waiting:
                break
            ready, waiting = wait(waiting, return_when=FIRST_COMPLETED)
            for x in ready:
                r, cs, qs = x.result()
                print(f"\n## {r['s']} | {r['n']} | {r['d']} | {r['t']}", flush=True)
                for n, (c, q) in enumerate(zip(cs, qs, strict=True)):
                    print(f"{'*' if n == 0 else ' '} {c['k']:3d} kb/s {c['s'] / 60:4.1f} min " + (f"score {hear.score(c, q):5.1f} clean {q['voice'] - q['floor']:4.1f} (voice {q['voice']}, floor {q['floor']}) top {q['top']} clip {q['clip']}" if q else 'not measured') + f" {c['i']}/{c['f']}", flush=True)
                done.append({**{k: r[k] for k in 'sntd'}, 'slot': r['slot'], 'c': [[c['i'], c['f'], c['s'], c['k'], q] for c, q in zip(cs, qs, strict=True)]})
    write(os.path.join(LIBRARY, f"{'clearest' if sample else 'clearer'}_{part}.json.gz"), {'shows': done})
    print(f'\n{len(done)} shows, {sum(len(r["c"]) for r in done)} copies in {(time.time() - t0) / 60:.0f} minutes', flush=True)


if __name__ == '__main__':
    main()
