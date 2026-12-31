#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Clearer copies of the older series the five old-time radio stations play.

Their first 110 series came from the Old Time Radio Researchers' sets, many at 32 kb/s, copies of copies. Since then others
have posted new transfers of the tapes and the discs: the Ron Bowser-John Dunning Project, the Suspense, Whistler and Casey
Projects, a set of Gunsmoke at 256 kb/s. The owner's rule for one recording posted many times is to keep the best of them, and
his yes to comparing these show by show and swapping in the better ones is of 28 Dec 2026.

    python3 research/comedies/clearer.py --find         what the sets that older.json has named since the last time hold
    python3 research/comedies/clearer.py --list         every show on the air of those series, with its other copies
    python3 research/comedies/clearer.py 1 4 --sample   a few shows of each, all their copies measured, a share of four
    python3 research/comedies/clearer.py 1 12           every show, measured, and the better copy heard beside the one on the air
    python3 research/comedies/clearer.py 1 12 --pace    those that are longer or shorter than the one on the air, heard beside
                                                        it word by word, for how fast each runs
    python3 research/comedies/clearer.py --swaps        the better ones into research/library/clearer_swaps.json.gz, which
                                                        python3 research/library/build.py otr --no-screen puts on the air

older.json names each series' sets, and how the radio index opens its titles; older.json.gz (research/library) has what they
hold, as find.py reads it. A set posted since is added by its name there, an item of the index's too. A show's copies are the
files under its date there, and those under its title: a set may have it a week off. So before one takes the place of the one
on the air, a speech recognizer hears the same minute of both, and they have to be the same broadcast by what's said
(alike.py). A copy that isn't clearly better stays out (MORE), as does one that runs slow or fast (OFF), or too long for the
station's clock (LATE).

The words go to the run's log and nowhere else; what's saved, in research/library/clearer_N.json.gz (clearest_N for a
sample, clearpace_N for how fast they run), is the numbers. Runs on GitHub's servers (library-survey.yml's clearer_,
clearest_ and clearpace_ parts). Needs ffmpeg and requirements/listen.txt.
"""
import difflib
import functools
import glob
import gzip
import json
import os
import re
import statistics
import sys
import time
import zlib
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
SWAPS = os.path.join(LIBRARY, 'clearer_swaps.json.gz')
STATIONS = ('whodunit', 'midnight', 'rocket', 'saddle', 'laugh')
MORE = 4  # of hear.score(), how much better a copy must be to take the place of the one on the air
THIN = 3  # and how much more than that at a bit rate under 48 kb/s where it's over: a cleaner copy measures so there too (29 Dec
# 2026: a voice with hiss came within half a decibel at 32 kb/s of itself at 128), but its hiss swims
CUT, SPARE, EACH = 4, 30, 15  # what a copy's score() loses for what it lacks beside the longest that fits the show's room: nothing for the
# first half minute, a tape's ends, and then a point for each quarter minute, up to four, for its commercials may be cut out, as the
# armed forces' are. So a copy with all of a show goes before one that sounds a little better, and may take the place of a shorter one
SHORT = 75  # seconds: a copy so much longer than the one on the air is measured however many others there are
SAMPLE, MOST = 4, 6  # shows of a series in a sample, and the most copies of a show measured, the one on the air among them
WORSE = -6  # of hear.score(), on average: a sampled set this much worse than what's on the air isn't measured further
TRIES = 3  # the copies heard of a show, the best first, till one is its broadcast
PLACES = ((0.3, 10), (0.7, 90))  # where in a show two copies are compared, and how many seconds more are heard of one on either side:
# the second if the first leaves it open. Not at its start or its middle, whose opening and sponsor's message run for weeks
SURE, SAME = 0.25, 0.08  # of what's said there, four words in a row, how much two copies of one broadcast share: so much at one place, or
# so much at both, for a noisy one is half misheard. Two shows share a turn of phrase, or a sponsor's message at one of the two
APART = 10  # days: a file under a show's title and another date, further off than that, is another performance
LATE = 110  # seconds past its slot, at most, that a station's next show can wait for one (two minutes: docs/schedule.md). A longer copy
# would leave half an hour to fill, so it never takes the place of one that isn't
OFF, FAR, NEVER = 0.03, 12, 0.08  # a copy that runs slow or fast by so much (0.03 is half a semitone) must sound so much better, and by
# so much isn't taken at all, where the one on the air is nearer to a length the networks gave a show (SPANS, in seconds)
SPANS = (870, 1470, 1770, 3570)
# What collectors write in a file's name, and what it takes off hear.score(): low quality, a disc that skips, a show without its
# opening or its close, one that a station played in the 1970s or 80s, with its own commercials (K101 in San Francisco), or that
# another program's host brings on (the armed forces' Mystery Playhouse); and one that's clipped there, that has its commercials
# cut, as the armed forces' (AFRS, AFRTS) and Audio Arts' of the 1970s have, or a noisy disc, or the news on its end
NOTES = ((re.compile(r'\bV?LQ\b|\bskips\b(?<!repair skips)(?<!fixed skips)(?<!fixed, skips)|\bno (?:op\b|open|clos)|(?:open|clos)\w*(?: tease)? missing|missing (?:open|clos)|\([^)]*\b(?:sc[ra]+tch|squeal|crackl|distort|damaged?\b|severe)'
                     r'|\bK101\b|19[78]0s\b|mystery ?playhouse|skips\.mp3$', re.I), 20),
         (re.compile(r'\bclipped\b|\([^)]*\b(?:cut|clip)\b|\bedited\b|\bAF(?:RT?|TR)S|\baudio arts\b|\bskip ?(?:at|@|in)|\bdisc noise|\([^)]*\b(?:static|noisy)\b|static\.mp3$|\bno credits\b|\+ ?(?:local )?news|\bwith news\b', re.I), 4))
# Sound that somebody has worked over by machine, or cut: not the broadcast's own
WORKED = re.compile(r'restored|enhanced|remaster|denoise|cleaned ?up|noise.?reduc|commercial.?free|no.?commercials|minus.?(?:shows|openings)|normali[sz]ed|sound.?improved|re-?creation|recreated', re.I)


def read(path):
    with gzip.open(path, 'rt', encoding='utf-8') as f:
        return json.load(f)


def write(path, x):
    with gzip.open(path, 'wt', encoding='utf-8') as f:
        json.dump(x, f, separators=(',', ':'), ensure_ascii=False)


def find():
    """Reads from the Archive the sets that older.json names and older.json.gz hasn't yet."""
    import find as reader
    items = read(FOUND)['items']
    got = reader.library.fetch([i for cfg in config().values() for i in cfg['sets'] if i not in items], 'sets', reader.recordings)
    write(FOUND, {'items': {**items, **{i: x for i, x in got.items() if x.get('files')}}})
    print(len(got), 'sets read; with nothing to compare:', ', '.join(i for i, x in got.items() if not x.get('files')) or 'none')


def every():
    """What the five stations play, {series: [{s: station, i, f, secs, t, d, year: whether it plays the year round, not at
    Christmas or Easter alone}]}, a show whose better copy is on the air by now (clearer_swaps.json.gz) as its set has it; and
    those that were taken off since for being another's recording (pick.py --older's twice), so the next run finds them so again."""
    out, seen = defaultdict(list), set()
    was = {tuple(r[3:5]): r[:3] for part in read(SWAPS).values() for by in part.values() for rows in by.values() for r in rows} if os.path.exists(SWAPS) else {}
    picks = copies.library_build().older_picks()
    older = {(*r[3:5], r[6]): r[:3] for rows in picks['now'].values() for r in rows}  # and one whose clearer copy turned up later, by pick.py --older
    off = {(n, *r[3:5]) for n, rows in picks['twice'].items() for r in rows}  # those to come off, where no build has yet: such a copy may be theirs
    strangers = copies.library_build().NOT_THE_SERIES  # and other programs' files, the same
    for name in (*STATIONS, 'holiday', 'easter'):
        with open(os.path.join(CATALOG, name + '.json'), encoding='utf-8') as f:
            its = json.load(f)
        for s, sets in ([(name, its['s'])] if name in STATIONS else [(k, its[k]['s']) for k in STATIONS if k in its]):
            for x in sets:
                for e in x['e']:
                    rec, secs, title, date = (e.split('|') + [''] * 4)[:4]
                    ident, rec, secs = (x['i'], rec, secs) if (x['n'], title, date) in off else older.get((x['i'], rec, date if len(date) == 10 else ''), (x['i'], rec, secs))
                    ident, rec, secs = was.get((ident, rec), (ident, rec, secs))
                    if (ident, rec) not in seen and (ident, rec) not in strangers:
                        seen.add((ident, rec))
                        out[x['n']].append({'s': s, 'i': ident, 'f': rec, 'secs': float(secs), 't': title, 'd': date if len(date) == 10 else '', 'year': name in STATIONS})
    for name, rows in picks['twice'].items():
        out[name] += [{'s': out[name][0]['s'], 'i': i, 'f': f, 'secs': float(secs), 't': t, 'd': d, 'year': True} for i, f, secs, t, d in rows if (i, f) not in seen]
    return out


def aired():
    """What they play of their older series: all but the comedies' and the classics' picks, whose best copies have been found,
    and what the older series lacked and pick.py --older found."""
    new = {(r[0], r[1]) for p in ('comedypicks', 'classicpicks') for rows in read(os.path.join(LIBRARY, p + '.json.gz'))['series'].values() for r in rows}
    older = copies.library_build().older_picks()
    new |= {(r[0], r[1]) for part in ('series', 'back') for rows in older[part].values() for r in rows}
    old = {n: [e for e in es if (e['i'], e['f']) not in new] for n, es in every().items()}
    return {n: es for n, es in old.items() if any(e['year'] for e in es)}


def plain(t):
    """A title however it's written, for telling two apart: its words, without the articles, run together."""
    return copies.key(re.sub(r'\([^)]*\)|\[[^]]*\]', ' ', t)).replace(' ', '')


@functools.cache
def damaged():
    with open(os.path.join(LIBRARY, 'swaps.json'), encoding='utf-8') as f:
        return {tuple(x['was'][:2]) for v in json.load(f).values() if isinstance(v, list) for x in v}


def held(name, cfg, items):
    """Every recording in a series' items: [{i, f, s, k, t, d, x}], as copies.gathered() has them, its date or '' in d; but for
    those older.json says never to use, with why ("never"), and the damaged ones another took the place of (swaps.json)."""
    opens, out = re.compile(rf"(?:{cfg['index']})(?!\w)[\s:,-]*", re.I), []
    keep_out, never = re.compile(cfg.get('not', r'(?!)'), re.I), {tuple(x[:2]) for x in cfg.get('never', [])} | damaged()
    for ident, x in items.items():
        index = bool(copies.INDEX.match(ident))
        if ident not in cfg['sets'] and not (index and opens.match(x['title'])):
            continue
        title = opens.sub('', x['title'], count=1).strip(' -_.,') if index else ''
        item_date = copies.date_in(x['title'])
        dates = Counter(d for d in map(copies.date_of, x['files']) if d)
        for f in x['files']:
            said = ' '.join([f[0].rsplit('/', 1)[-1], *f[3:4]]).replace('_', ' ')
            if (ident, f[0]) in never or any(rx.search(t) for rx in (copies.PART, copies.ELSEWHERE, WORKED, keep_out) for t in (said, title)):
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
    """The room a show has on the air, by how long the recording there runs: a quarter hour if it fits in one, give or take a
    tape's speed and ends, or else a half hour or an hour, whichever is nearer. A show of 20 minutes was a half hour's, without
    its commercials or a part of it, so a longer copy may have them."""
    quarter, half, hour = copies.SLOTS
    return quarter if secs <= copies.OVER * quarter else half if secs < (half + hour) / 2 else hour


def config():
    with open(SERIES, encoding='utf-8') as f:
        return json.load(f)['series']


@functools.cache
def gained():
    """What the sample found of each set, {(series, item): how much better its copies are than the ones on the air, one by one}."""
    out = defaultdict(list)
    for p in sorted(glob.glob(os.path.join(LIBRARY, 'clearest_[0-9]*.json.gz'))):
        for r in read(p)['shows']:
            cs, qs = as_copies(r), [c[4] for c in r['c']]
            for c, q in zip(cs[1:], qs[1:], strict=True) if qs[0] else ():
                if q:
                    out[r['n'], c['i']].append(hear.score(c, q) - hear.score(cs[0], qs[0]))
    return out


def promise(name, ident):
    """How much better a set's copies of a series are on average, by the sample; nothing for a set it had none of."""
    g = gained().get((name, ident))
    return sum(g) / len(g) if g else 0


def listed():
    """Every show on the air of the older series that has another copy, [{s, n, t, d, slot, c: [copy, the one on the air
    first]}]: but for those of the sets that the sample found clearly worse than what's on the air (WORSE), and the radio
    index's at a bit rate that keeps less of the sound than it, unless it's damaged."""
    items, cfgs, out, hurt = read(FOUND)['items'], config(), [], hear.faults()
    worse = {at for at, g in gained().items() if promise(*at) < WORSE and max(g) < MORE}
    with open(hear.MEASURED, encoding='utf-8') as f:
        full = {(m['id'], m['f']): m for m in json.load(f)['files'] if m.get('dur')}
    for name, shows in aired().items():
        found = held(name, cfgs[name], items)
        known = {(c['i'], c['f']): c for c in found}
        for e, cs in zip(shows, matched(name, shows, found), strict=True):
            m = full.get((e['i'], e['f']), {})  # what it really runs: a page guesses at the length of a file whose bit rate varies
            its = {**known.get((e['i'], e['f']), {'i': e['i'], 'f': e['f'], 'x': bool(copies.INDEX.match(e['i']))}), 's': round(m.get('dur') or e['secs'])}
            its['k'] = m.get('kbps') or its.get('k') or 0
            room, seen, others = slot(its['s']), [its], []
            for c in sorted(cs, key=lambda c: (c['x'], -c['k'], c['i'], c['f'])):  # a set's before the radio index's of the same file
                poor = (name, c['i']) in worse or c['x'] and hear.tier(c['k']) < hear.tier(its['k']) and (its['i'], its['f']) not in hurt
                if not poor and not any(abs(o['s'] - c['s']) <= 1 and abs(o['k'] - c['k']) <= 1 for o in seen):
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


def chosen(row, sample=False, secs=None, sounds=None):
    """The copies of a show to measure: the one on the air, and the few that promise most, by what the sample found of their
    sets and by bit rate; and those measured already (sounds). secs: how long an earlier run found they are (before())."""
    cs = [{**c, 's': min(c['s'], (secs or {}).get((c['i'], c['f']), c['s']))} for c in as_copies(row)]
    if sample:  # one of each source, the best bit rates first
        out, seen = [cs[0]], {cs[0]['i']}
        for c in sorted(cs[1:], key=lambda c: (-hear.tier(c['k']), c['x'], -c['k'])):
            if c['i'] not in seen and not (c['x'] and sum(o['x'] for o in out) > 1):
                seen.add(c['i'])
                out.append(c)
        return out[:MOST]
    rest = sorted(cs[1:], key=lambda c: (-promise(row['n'], c['i']), -hear.tier(c['k']), c['x'], -c['k']))
    return [cs[0], *rest[:MOST - 1], *(c for c in rest[MOST - 1:] if sounds and sounds.get((c['i'], c['f'])) or c['s'] > cs[0]['s'] + SHORT)]


def better(cs, qs, slot):
    """The copies that would take the place of the one on the air, the first, by their numbers, the best first: those that
    sound clearly better (MORE), counting what each lacks of the show (CUT); and one that has all of it, or fits the station's
    clock, and sounds about as good, where the one on the air hasn't or doesn't (hear.whole, hear.stands_in). The order is
    hear.choose's, among all of them."""
    if not qs[0]:
        return []  # the one on the air couldn't be measured this time: nothing to compare with
    now, left, out = hear.score(cs[0], qs[0]), list(range(len(cs))), []
    air = [hear.airs(c, q) for c, q in zip(cs, qs, strict=True)]
    most = min(max((secs for secs, q in zip(air, qs, strict=True) if q and secs <= copies.OVER * slot), default=slot), slot - 30)
    lacks = [min(CUT, max(0, most - secs - SPARE) / EACH) for secs in air]
    qs = [q and {**q, 'hurt': q.get('hurt', 0) + less} for q, less in zip(qs, lacks, strict=True)]
    while True:
        n = hear.choose([cs[k] for k in left], [qs[k] for k in left], slot)
        if n is None or left[n] == 0:
            return out
        k = left.pop(n)
        if air[k] > slot + LATE >= air[0]:
            continue
        full = hear.whole([cs[0], cs[k]], slot, [qs[0], qs[k]])
        need = -hear.GIVE / 2 if 0 not in full or hear.stands_in(air[k], air[0], slot) else MORE - lacks[0]
        if hear.score(cs[k], qs[k]) >= now + need + (THIN if hear.tier(cs[k]['k']) < 1 <= hear.tier(cs[0]['k']) else 0):
            out.append(k)


def minutes(a, b, at, more, rate):
    """A minute of each of two copies, some way through them (at): of the shorter just that, and of the longer some seconds more
    on either side, and as much as could be cut from the shorter before it."""
    short, long = sorted((a, b), key=lambda c: c['s'])
    start, cut = at * short['s'], min(180, long['s'] - short['s'])
    return [hear.stretch(c['i'], c['f'], start, hear.MIDDLE, rate) if c is short else hear.stretch(c['i'], c['f'], max(0, start - more), hear.MIDDLE + 2 * more + cut, rate) for c in (a, b)]


def before():
    """What earlier runs found: how each copy sounds, {(item, file): hear.quality(), or None for one that gave no sound}; what
    was heard of each pair, {(the one on the air, the other): its row}; and how long each copy runs, {(item, file): seconds},
    where its page has it longer."""
    sounds, pairs, secs = {}, {}, {}
    for p in sorted(glob.glob(os.path.join(LIBRARY, 'clear*_[0-9]*.json.gz'))):
        for r in read(p)['shows']:
            at = [tuple(c[:2]) for c in r['c']]
            sounds.update({k: c[4] or sounds.get(k) for k, c in zip(at, r['c'], strict=True)})
            pairs.update({(at[0], at[h['n']]): h for h in r.get('heard', [])})
            for k, c in zip(at, r['c'], strict=True):
                secs[k] = min(c[2], secs.get(k, c[2]))
    return sounds, pairs, secs


def noted(name):
    """What a collector's own note in a file's name takes off its score, for the ear hears what three places don't tell."""
    return next((off for pattern, off in NOTES if pattern.search(name)), 0)


def sounding(cs, sounds, off, lens):
    """What's known of how each copy sounds, with what measuring it from end to end has found (hear.faults, hear.lengths) and
    what its collector says of it (noted)."""
    out = []
    for c in cs:
        at = c['i'], c['f']
        q, hurt = sounds.get(at), off.get(at, 0) + noted(c['f'])
        out.append(q and {**q, **({'hurt': hurt} if hurt else {}), **({'airs': lens[at]} if at in lens else {})})
    return out


def same(h):
    """Whether two copies are one broadcast, by what they share, and nobody of our own day introduces the other."""
    return (max(h['same']) >= SURE or len(h['same']) > 1 and min(h['same']) >= SAME) and not h['later']


def pace(a, b):
    """How much longer what's said takes in one copy (b) than in another (a), 1.05 for a tape that runs slow by 5 in a hundred:
    the middle one of what each two words, 10 seconds apart or more, say of it, with nothing cut from either between them. Each
    is a list of (when a word starts, the word). None if they have too few in common."""
    blocks = difflib.SequenceMatcher(None, [w for _, w in a], [w for _, w in b], autojunk=False).get_matching_blocks()
    at = [(a[m.a + k][0], b[m.b + k][0]) for m in blocks if m.size > 1 for k in range(m.size)]
    runs = [at[:1]]
    for (u, v), (x, y) in zip(at, at[1:], strict=False):
        if abs((y - v) - (x - u)) > 1 + 0.15 * (x - u):  # a second more than any tape's speed would make: a cut
            runs.append([])
        runs[-1].append((x, y))
    each = [(y - v) / (x - u) for run in runs for n, (u, v) in enumerate(run) for x, y in run[n + 1:] if x - u >= 10]
    return round(statistics.median(each), 3) if len(each) >= 12 else None


def unlike(cs, qs, n):
    """Whether a copy's length is another than the one's on the air by OFF or more, so it may run slow or fast beside it."""
    return abs(hear.airs(cs[n], qs[n]) / hear.airs(cs[0], qs[0]) - 1) >= OFF


def astray(h, cs, qs, n):
    """Whether a copy runs off its speed, by what was heard of the two (h, with their pace) or, where that isn't known, by their
    lengths alone, and doesn't sound so much better that it's worth it. The right speed is the one at which either copy comes
    nearer to a show's length (SPANS): one may have its commercials cut out."""
    was, now = (hear.airs(cs[k], qs[k]) for k in (0, n))
    rate = h.get('pace') or (now / was if unlike(cs, qs, n) else 1)
    far = [min(abs(x / span - 1) for x in at for span in SPANS) for at in ((was, now / rate), (was * rate, now))]
    if abs(rate - 1) < OFF or far[1] <= far[0]:
        return False
    return round(abs(rate - 1), 3) >= NEVER or hear.score(cs[n], qs[n]) < hear.score(cs[0], qs[0]) + FAR


def settled(cs, qs, slot, pairs):
    """Whether a show has nothing left to hear: every copy measured, and those better than the one on the air heard, down to the
    first that's the same broadcast and runs at its speed; and that one's number, or None."""
    if not all(qs):
        return False, None
    for n in better(cs, qs, slot)[:TRIES]:
        h = pairs.get(((cs[0]['i'], cs[0]['f']), (cs[n]['i'], cs[n]['f'])))
        if not h:
            return False, None
        if same(h) and not astray(h, cs, qs, n):
            return True, n
    return True, None


def timed(ears, pair):
    """How fast the second of two copies runs beside the first (pace()), by a minute or more of each, word by word with its time."""
    def words(x):
        said, _ = ears.model.transcribe(x, language='en', beam_size=1, condition_on_previous_text=False, word_timestamps=True)
        return [(w.start, re.sub(r"[^a-z0-9']", '', w.word.lower())) for s in said for w in s.words or ()]
    return pace(*map(words, pair))


def share(ones, part, parts, name):
    """One machine's part of a run's shows, by the names of their recordings: their places in the list move when what another
    machine or run has found is saved before this one starts."""
    return [x for x in ones if zlib.crc32(name(x).encode()) % parts == part - 1]


def paced(part, parts):
    """The copies that would be taken and are longer or shorter than the ones on the air, heard again beside them, word by word
    with its time, for how fast each runs (pace()): clearpace_N.json.gz, where before() finds it."""
    import listen
    (sounds, pairs, secs), off, lens, t0, done, ears = before(), hear.faults(), hear.lengths(), time.time(), [], listen.Listener()
    todo = []
    for r in read(LIST)['shows']:
        cs = [c for n, c in enumerate(chosen(r, secs=secs, sounds=sounds)) if n == 0 or sounds.get((c['i'], c['f']), True)]
        qs = sounding(cs, sounds, off, lens)
        if not all(qs):
            continue
        for n in better(cs, qs, r['slot'])[:TRIES]:
            h = pairs.get(((cs[0]['i'], cs[0]['f']), (cs[n]['i'], cs[n]['f'])))
            if not h or same(h) and not unlike(cs, qs, n):
                break
            if same(h) and 'pace' not in h:
                todo.append((r, cs[0], cs[n], h))

    def got(job, place=0):
        return job, minutes(job[1], job[2], *PLACES[place], listen.SR)
    mine = share(todo, part, parts, lambda x: x[1]['f'])
    print(f'share {part} of {parts}: {len(mine)} of {len(todo)} pairs', flush=True)
    with ThreadPoolExecutor(6) as pool:
        for ahead in range(0, len(mine), 12):  # a dozen fetched while the last dozen's heard
            for x in [pool.submit(got, job) for job in mine[ahead:ahead + 12]]:
                try:
                    job, pair = x.result()
                    rate = timed(ears, pair) or timed(ears, got(job, 1)[1])  # the second place, if the first has too few words
                except Exception as e:  # noqa: BLE001  (one pair mustn't lose the rest)
                    print(f'FAILED {type(e).__name__}: {str(e)[:200]}', flush=True)
                    continue
                r, a, b, h = job
                print(f"{r['n']} | {r['d']} | {r['t'][:40]} | {a['s'] / 60:.1f} to {b['s'] / 60:.1f} min | pace {rate} | {b['f'][-80:]}", flush=True)
                done.append({**{k: r[k] for k in 'sntd'}, 'slot': r['slot'], 'c': [[c['i'], c['f'], c['s'], c['k'], sounds[c['i'], c['f']]] for c in (a, b)], 'heard': [{'n': 1, 'same': h['same'], 'later': h['later'], 'pace': rate}]})
            if time.time() - t0 > hear.HOURS * 3600:
                break
    out = os.path.join(LIBRARY, f'clearpace_{part}.json.gz')
    was = read(out)['shows'] if os.path.exists(out) else []
    again = {tuple(map(tuple, (c[:2] for c in r['c']))) for r in done}
    write(out, {'shows': [r for r in was if tuple(map(tuple, (c[:2] for c in r['c']))) not in again] + done})
    print(f'{len(done)} pairs in {(time.time() - t0) / 60:.0f} minutes', flush=True)


def measured(rows, sample, sounds, pairs, secs):
    """Each row's copies, measured, a few rows ahead of whoever takes them, with what's to be heard of each: whichever is first."""
    import listen
    t0, off, lens = time.time(), hear.faults(), hear.lengths()

    def fetched(r):
        cs, words, known = chosen(r, sample, secs, sounds), {}, {}
        for c in cs:
            q = sounds.get((c['i'], c['f'])) or hear.measured(c)
            if not q:  # a file that ends well before its page says, perhaps: a third sooner
                short = {**c, 's': c['s'] * 2 // 3}
                if q := hear.measured(short):
                    c['s'] = short['s']
            known[c['i'], c['f']] = q
        qs = sounding(cs, known, off, lens)
        ns = [] if sample else better(cs, qs, r['slot'])
        try:
            if ns and ((cs[0]['i'], cs[0]['f']), (cs[ns[0]]['i'], cs[ns[0]]['f'])) not in pairs:
                a, b = cs[0], cs[ns[0]]
                words = {ns[0]: [*minutes(a, b, *PLACES[0], listen.SR), hear.stretch(b['i'], b['f'], 0, hear.OPENING, listen.SR)]}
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


def heard(ears, cs, qs, ns, words, pairs):
    """Hears the better copies beside the one on the air, till one is the same broadcast, nobody of our own day introduces it,
    and it runs at its speed. ([{n: its number, same: how much of a minute the two share, at each place heard, said: that
    minute's sketches, the one's on the air and its own, later: what a later host says in its opening, pace: how fast it runs
    beside the one on the air, if it's longer or shorter}], and which it is, or None)."""
    import listen
    out = []
    for n in ns[:TRIES]:
        a, b = cs[0], cs[n]
        if known := pairs.get(((a['i'], a['f']), (b['i'], b['f']))):
            out.append({**known, 'n': n})
            if same(known) and not astray(known, cs, qs, n):
                return out, n
            continue
        try:
            x, y, opens = words.get(n) or [*minutes(a, b, *PLACES[0], listen.SR), hear.stretch(b['i'], b['f'], 0, hear.OPENING, listen.SR)]
            row = {'n': n, 'same': [], 'said': [], 'later': []}
            for at, more in PLACES:
                if row['same']:
                    x, y = minutes(a, b, at, more, listen.SR)
                texts = [listen.blot(ears.hear(z)[0]) for z in (x, y)]
                fours = [alike.fours(t) for t in texts]
                row['said'].append([alike.sketch(t) for t in texts])
                row['same'].append(round(len(fours[0] & fours[1]) / min(map(len, fours)), 2) if all(fours) else 0)
                if row['same'][-1] >= SURE:
                    break
                print(f"  ON THE AIR, {at}: {' '.join(texts[0].split()[:60])}\n  THE COPY, {at}: {' '.join(texts[1].split()[:80])}", flush=True)
            if same(row):
                if unlike(cs, qs, n):
                    row['pace'] = timed(ears, (x, y)) or timed(ears, minutes(a, b, *PLACES[len(row['same']) % 2], listen.SR))  # there, or at the other place
                text = listen.blot(ears.hear(opens)[0])
                row['later'] = sorted({m.lower() for m in hear.MODERN.findall(text)})
                if row['later']:
                    print(f"  THE COPY opens {' '.join(text.split()[:120])}", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"FAILED {cs[n]['i']}/{cs[n]['f']}: {type(e).__name__}: {str(e)[:160]}", flush=True)
            continue
        out.append(row)
        wrong = same(row) and astray(row, cs, qs, n)
        print(f"HEARD {n}: shares {row['same']}{'' if not row['later'] else ', LATER ' + ', '.join(row['later'])}{f', pace {row["pace"]}' if 'pace' in row else ''}"
              f"{', OFF ITS SPEED' if wrong else '' if same(row) or row['later'] else ', NOT THE SAME'}", flush=True)
        if same(row) and not wrong:
            return out, n
    return out, None


def swaps():
    """The better copies, for build.py: {year: {station: {series: [[the item, file and seconds of the recording the set has,
    and the better one's], ...]}}, seasons: the same of what plays at Christmas or Easter alone, back: the same of what an
    earlier list had and this one hasn't, for the build to take off the air}. A copy plays for one show alone, so one that two
    shows would take goes to neither, and is named: they may be one broadcast that's on the air twice."""
    (sounds, pairs, secs), off, lens = before(), hear.faults(), hear.lengths()
    taken, gains, left = defaultdict(list), defaultdict(list), 0
    for r in read(LIST)['shows']:
        cs = [c for n, c in enumerate(chosen(r, secs=secs, sounds=sounds)) if n == 0 or sounds.get((c['i'], c['f']), True)]  # but those that gave no sound
        qs = sounding(cs, sounds, off, lens)
        done, n = settled(cs, qs, r['slot'], pairs)
        left += not done
        if n is not None:
            taken[cs[n]['i'], cs[n]['f']].append((r, cs[0], qs[0], cs[n], qs[n]))
    shows = {(e['i'], e['f']): (f"{name}, {e['t']}", e['year']) for name, es in every().items() for e in es}
    out = {part: {s: defaultdict(list) for s in STATIONS} for part in ('back', 'year', 'seasons')}
    for at, ones in sorted(taken.items()):
        if len(ones) > 1 or at in shows:
            print(f"TWICE {at[0]}/{at[1]}: {'; '.join(r['n'] + ', ' + r['t'] + ' ' + r['d'] for r, *_ in ones)}{', and on the air as ' + shows[at][0] if at in shows else ''}")
            continue
        (r, a, x, c, q), = ones
        out['year' if shows[a['i'], a['f']][1] else 'seasons'][r['s']][r['n']].append([a['i'], a['f'], a['s'], *at, round(hear.airs(c, q))])
        gains[r['n']].append((hear.score(c, q) - hear.score(a, x), a['k'], c['k']))
    now = {tuple(r[3:5]) for part in out.values() for by in part.values() for rows in by.values() for r in rows}
    for part in read(SWAPS).values() if os.path.exists(SWAPS) else ():
        for s, by in part.items():
            for n, rows in by.items():
                out['back'][s][n] += [r for r in rows if tuple(r[3:5]) not in now and r not in out['back'][s][n]]
    write(SWAPS, out)
    for n, g in sorted(gains.items(), key=lambda x: -len(x[1])):
        print(f"{n}: {len(g)} better, by {sum(x[0] for x in g) / len(g):.1f}, from {sum(x[1] for x in g) / len(g):.0f} to {sum(x[2] for x in g) / len(g):.0f} kb/s")
    print(f"{sum(map(len, gains.values()))} shows in a better copy; {left} not settled yet")


def main():
    if '--find' in sys.argv:
        find()
        return
    if '--swaps' in sys.argv:
        swaps()
        return
    if '--list' in sys.argv:
        rows = listed()
        write(LIST, {'shows': rows})
        print(len(rows), 'shows with another copy,', sum(len(r['c']) - 1 for r in rows), 'copies')
        return
    part, parts = map(int, [a for a in sys.argv[1:] if not a.startswith('--')][:2])
    if '--pace' in sys.argv:
        paced(part, parts)
        return
    sample, t0, done, ears = '--sample' in sys.argv, time.time(), [], None
    out = os.path.join(LIBRARY, f"{'clearest' if sample else 'clearer'}_{part}.json.gz")
    rows, (sounds, pairs, secs) = read(LIST)['shows'], before()
    if sample:
        rows = sampled(rows, lambda i: 'index' if copies.INDEX.match(i) else i)
    else:
        off, lens = hear.faults(), hear.lengths()
        rows = [r for r in rows if not settled(cs := chosen(r, secs=secs, sounds=sounds), sounding(cs, sounds, off, lens), r['slot'], pairs)[0]]
        rows.sort(key=lambda r: -max(promise(r['n'], c[0]) for c in r['c'][1:]))  # those with the most to gain first, in case time runs out
        import listen
        ears = listen.Listener()
    mine = share(rows, part, parts, lambda r: r['c'][0][1])
    print(f'share {part} of {parts}: {len(mine)} of {len(rows)} shows', flush=True)
    for r, cs, qs, ns, words in measured(mine, sample, sounds, pairs, secs):
        print(f"\n## {r['s']} | {r['n']} | {r['d']} | {r['t']}", flush=True)
        for n, (c, q) in enumerate(zip(cs, qs, strict=True)):
            print(f"{'*' if n == 0 else '+' if n in ns else ' '} {c['k']:3d} kb/s {c['s'] / 60:4.1f} min " + (f"score {hear.score(c, q):5.1f} clean {q['voice'] - q['floor']:4.1f} (voice {q['voice']}, floor {q['floor']}) top {q['top']} clip {q['clip']}{' hurt %.0f' % q['hurt'] if q.get('hurt') else ''}" if q else 'not measured')
                  + f" {c['i']}/{c['f']}", flush=True)
        row = {**{k: r[k] for k in 'sntd'}, 'slot': r['slot'], 'c': [[c['i'], c['f'], c['s'], c['k'], q and {k: q[k] for k in ('voice', 'floor', 'top', 'clip')}] for c, q in zip(cs, qs, strict=True)]}
        if ns:
            row['heard'], row['to'] = heard(ears, cs, qs, ns, words, pairs)
        done.append(row)
    again = {tuple(r['c'][0][:2]) for r in done}
    was = [r for r in read(out)['shows'] if tuple(r['c'][0][:2]) not in again] if not sample and os.path.exists(out) else []
    write(out, {'shows': was + done})
    print(f'\n{len(done)} shows, {sum(len(r["c"]) for r in done)} copies, {sum(r.get("to") is not None for r in done)} with a clearer one, in {(time.time() - t0) / 60:.0f} minutes', flush=True)


if __name__ == '__main__':
    main()
