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
a week off. So before one takes the place of the one on the air, a speech recognizer hears the same minute of both, and they
have to be the same broadcast by what's said (alike.py). A copy that isn't clearly better stays out: MORE.

The words go to the run's log and nowhere else; what's saved, in research/library/clearer_N.json.gz (clearest_N for a
sample), is the numbers. Runs on GitHub's servers (library-survey.yml's clearer_ and clearest_ parts). Needs ffmpeg and
requirements/listen.txt.
"""
import difflib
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
PLACES = (0.3, 0.7)  # where in a show two copies are compared, the second if the first won't do: not at its start or its middle, whose
# standard opening and sponsor's message run for weeks
SAME = 0.15  # of what's said there, the least two copies of one broadcast share: noisy ones of 28 Dec 2026 had 0.23 and up, and two shows nothing
APART = 10  # days: a file under a show's title and another date, further off than that, is another performance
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
            if c['d'] and e['d'] and abs((copies.day(c['d']) - copies.day(e['d'])).days) > APART:
                continue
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


def better(cs, qs, slot):
    """The copies that would take the place of the one on the air, the first, by their numbers, the best first: those that
    sound clearly better (MORE), and a whole one, or one that fits the station's clock, that sounds about as good as one that
    isn't or doesn't (hear.choose's own rules, among all of them)."""
    if not qs[0]:
        return []  # the one on the air couldn't be measured this time: nothing to compare with
    now, left, out = hear.score(cs[0], qs[0]), list(range(len(cs))), []
    while True:
        n = hear.choose([cs[k] for k in left], [qs[k] for k in left], slot)
        if n is None or left[n] == 0:
            return out
        k = left.pop(n)
        full = hear.whole([cs[0], cs[k]], slot, [qs[0], qs[k]])
        fits = hear.step(hear.airs(cs[k], qs[k])) < hear.step(hear.airs(cs[0], qs[0]))
        if hear.score(cs[k], qs[k]) >= now + (MORE if 0 in full and not fits else -hear.GIVE / 2):
            out.append(k)


def one(a, b):
    """How much of what's said in one stretch another has too, from 0 to 1, by the sketches of their words."""
    return round(len(set(a) & set(b)) / min(len(a), len(b)), 2) if a and b else 0


def minute(c, other, at, rate):
    """A minute of a copy, some way through it (at), to compare with another's: of the shorter of the two just that, and of the
    longer as much more as could be cut from the shorter before it, and ten seconds either side."""
    more = c['s'] - other['s']
    start, secs = at * min(c['s'], other['s']), hear.MIDDLE
    if more > 0:
        start, secs = start - 10, secs + 20 + min(180, more)
    return hear.stretch(c['i'], c['f'], max(0, start), secs, rate)


def before():
    """What earlier runs found: how each copy sounds, {(item, file): hear.quality()}, and what was heard of each pair, {(the one
    on the air, the other): its row}."""
    sounds, pairs = {}, {}
    for p in sorted(glob.glob(os.path.join(LIBRARY, 'clear*_*.json.gz'))):
        for r in read(p)['shows']:
            at = [tuple(c[:2]) for c in r['c']]
            sounds.update({k: c[4] for k, c in zip(at, r['c'], strict=True) if c[4]})
            pairs.update({(at[0], at[h['n']]): h for h in r.get('heard', [])})
    return sounds, pairs


def sounding(cs, sounds, off, lens):
    """What's known of how each copy sounds, with what measuring it from end to end has found (hear.faults, hear.lengths)."""
    return [(q := sounds.get((c['i'], c['f']))) and {**q, **{k: x[c['i'], c['f']] for k, x in (('hurt', off), ('airs', lens)) if (c['i'], c['f']) in x}} for c in cs]


def same(h):
    return h['same'][-1] >= SAME and not h['later']


def settled(cs, qs, slot, pairs):
    """Whether a show has nothing left to hear: every copy measured, and those better than the one on the air heard, down to the
    first that's the same broadcast; and that one's number, or None."""
    if not all(qs):
        return False, None
    for n in better(cs, qs, slot)[:TRIES]:
        h = pairs.get(((cs[0]['i'], cs[0]['f']), (cs[n]['i'], cs[n]['f'])))
        if not h:
            return False, None
        if same(h):
            return True, n
    return True, None


def measured(rows, sample, sounds, pairs):
    """Each row's copies, measured, a few rows ahead of whoever takes them, with what's to be heard of each: whichever is first."""
    import listen
    t0, off, lens = time.time(), hear.faults(), hear.lengths()

    def fetched(r):
        cs, words = chosen(r, MOST if sample else None), {}
        known = {(c['i'], c['f']): sounds.get((c['i'], c['f'])) or hear.measured(c) for c in cs}
        qs = sounding(cs, known, off, lens)
        ns = [] if sample else better(cs, qs, r['slot'])
        try:
            if ns and ((cs[0]['i'], cs[0]['f']), (cs[ns[0]]['i'], cs[ns[0]]['f'])) not in pairs:
                a, b = cs[0], cs[ns[0]]
                words = {ns[0]: [minute(a, b, PLACES[0], listen.SR), minute(b, a, PLACES[0], listen.SR), hear.stretch(b['i'], b['f'], 0, hear.OPENING, listen.SR)]}
        except Exception as e:  # noqa: BLE001  (heard when its turn comes, or not at all)
            print(f'FAILED {type(e).__name__}: {str(e)[:160]}', flush=True)
        return r, cs, qs, ns, words
    with ThreadPoolExecutor(10) as pool:
        todo, waiting = iter(rows), set()
        while True:
            while len(waiting) < 14 and time.time() - t0 < hear.HOURS * 3600 and (r := next(todo, None)):
                waiting.add(pool.submit(fetched, r))
            if not waiting:
                return
            ready, waiting = wait(waiting, return_when=FIRST_COMPLETED)
            for x in ready:
                try:
                    yield x.result()
                except Exception as e:  # noqa: BLE001  (one show mustn't lose the hours before it: it's left for the next run)
                    print(f'FAILED {type(e).__name__}: {str(e)[:300]}', flush=True)


def heard(ears, cs, ns, words, pairs):
    """Hears the better copies beside the one on the air, till one is the same broadcast and nobody of our own day introduces
    it. ([{n: its number, same: how much of a minute the two share, at each place heard, said: that minute's sketches, the
    one's on the air and its own, later: what a later host says in its opening}], and which it is, or None)."""
    import listen
    out = []
    for n in ns[:TRIES]:
        a, b = cs[0], cs[n]
        if known := pairs.get(((a['i'], a['f']), (b['i'], b['f']))):
            out.append({**known, 'n': n})
            if same(known):
                return out, n
            continue
        try:
            x, y, opens = words.get(n) or [minute(a, b, PLACES[0], listen.SR), minute(b, a, PLACES[0], listen.SR), hear.stretch(b['i'], b['f'], 0, hear.OPENING, listen.SR)]
            row = {'n': n, 'same': [], 'said': [], 'later': []}
            for at in PLACES:
                if row['same']:
                    x, y = minute(a, b, at, listen.SR), minute(b, a, at, listen.SR)
                texts = [listen.blot(ears.hear(z)[0]) for z in (x, y)]
                row['said'].append([alike.sketch(t) for t in texts])
                row['same'].append(one(*row['said'][-1]))
                if row['same'][-1] >= SAME:
                    break
                print(f"  ON THE AIR, {at}: {' '.join(texts[0].split()[:60])}\n  THE COPY, {at}: {' '.join(texts[1].split()[:80])}", flush=True)
            if row['same'][-1] >= SAME:
                text = listen.blot(ears.hear(opens)[0])
                row['later'] = sorted({m.lower() for m in hear.MODERN.findall(text)})
                if row['later']:
                    print(f"  THE COPY opens {' '.join(text.split()[:120])}", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"FAILED {cs[n]['i']}/{cs[n]['f']}: {type(e).__name__}: {str(e)[:160]}", flush=True)
            continue
        out.append(row)
        print(f"HEARD {n}: shares {row['same']}{'' if not row['later'] else ', LATER ' + ', '.join(row['later'])}{'' if row['same'][-1] >= SAME else ', NOT THE SAME'}", flush=True)
        if same(row):
            return out, n
    return out, None


def main():
    if '--list' in sys.argv:
        rows = listed()
        write(LIST, {'shows': rows})
        print(len(rows), 'shows with another copy,', sum(len(r['c']) - 1 for r in rows), 'copies')
        return
    part, parts = map(int, [a for a in sys.argv[1:] if not a.startswith('--')][:2])
    sample, t0, done, ears = '--sample' in sys.argv, time.time(), [], None
    out = os.path.join(LIBRARY, f"{'clearest' if sample else 'clearer'}_{part}.json.gz")
    rows, (sounds, pairs) = read(LIST)['shows'], before()
    if sample:
        rows = sampled(rows, lambda i: 'index' if copies.INDEX.match(i) else i)
    else:
        off, lens = hear.faults(), hear.lengths()
        rows = [r for r in rows if not settled(cs := chosen(r), sounding(cs, sounds, off, lens), r['slot'], pairs)[0]]
        import listen
        ears = listen.Listener()
    mine = rows[(part - 1) % parts::parts]
    print(f'share {part} of {parts}: {len(mine)} of {len(rows)} shows', flush=True)
    for r, cs, qs, ns, words in measured(mine, sample, sounds, pairs):
        print(f"\n## {r['s']} | {r['n']} | {r['d']} | {r['t']}", flush=True)
        for n, (c, q) in enumerate(zip(cs, qs, strict=True)):
            print(f"{'*' if n == 0 else '+' if n in ns else ' '} {c['k']:3d} kb/s {c['s'] / 60:4.1f} min " + (f"score {hear.score(c, q):5.1f} clean {q['voice'] - q['floor']:4.1f} (voice {q['voice']}, floor {q['floor']}) top {q['top']} clip {q['clip']}{' hurt %.0f' % q['hurt'] if q.get('hurt') else ''}" if q else 'not measured')
                  + f" {c['i']}/{c['f']}", flush=True)
        row = {**{k: r[k] for k in 'sntd'}, 'slot': r['slot'], 'c': [[c['i'], c['f'], c['s'], c['k'], q and {k: q[k] for k in ('voice', 'floor', 'top', 'clip')}] for c, q in zip(cs, qs, strict=True)]}
        if ns:
            row['heard'], row['to'] = heard(ears, cs, ns, words, pairs)
        done.append(row)
    again = {tuple(r['c'][0][:2]) for r in done}
    was = [r for r in read(out)['shows'] if tuple(r['c'][0][:2]) not in again] if not sample and os.path.exists(out) else []
    write(out, {'shows': was + done})
    print(f'\n{len(done)} shows, {sum(len(r["c"]) for r in done)} copies, {sum(r.get("to") is not None for r in done)} with a clearer one, in {(time.time() - t0) / 60:.0f} minutes', flush=True)


if __name__ == '__main__':
    main()
