#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Laugh Line's missing comedies: every broadcast of a series on the Archive, with every copy of it.

Laugh Line's first series came from the Old Time Radio Researchers' sets alone, so it lacked the comedies those sets
don't have, some of radio's biggest among them (the owner's yes to adding them, 27 Dec 2026). Other people posted them, each
in their own way: a set of a whole run (Fibber McGee and Molly's 1,255 files), a set of tape transfers (the Ron
Bowser-John Dunning Project's), and a radio index's uploads, an item a broadcast under a cataloger's title. find.py
reads what they hold; this puts the copies of each broadcast together, by the day it aired:

  the date   from a file's name, or its tags: 37-03-15, 1937-03-15, 370315, 3-15-37, March 15, 1937
  the title  the radio index's, or a set's, cleaned as the library build cleans the others (research/library/build.py)

A date off a series' own day of the week is most often a slip of the uploader's, so a broadcast dated so that shares its
title with one a few days off is that one. What isn't the series' own program is left out: a guest night on somebody
else's (Lux Radio Theatre's "Fibber McGee and Molly"), a podcast's copy with its host's introduction, a record.

    python3 research/comedies/copies.py [SERIES]     lists a series' broadcasts with their copies, to look over

The other old-time radio stations lacked as many (The Shadow, Sherlock Holmes, Superman, The Cisco Kid): each of these
scripts, given --classics, works on those instead (research/classics/series.json; the owner's yes, 27 Dec 2026). And given
--older, on what the stations' first 110 series lack (research/older/series.json, lacking.py; his yes, 29 Dec 2026).
"""
import datetime
import difflib
import functools
import gzip
import importlib.util
import json
import os
import re
import statistics
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
WHICH, STEM = ('classics', 'classic') if '--classics' in sys.argv else ('older', 'older') if '--older' in sys.argv else ('comedies', 'comedy')  # and the files' names: comedies.json.gz, comedyheard_1.json.gz, comedypicks.json.gz
SERIES = os.path.join(ROOT, 'research', WHICH, 'series.json')
FOUND = os.path.join(ROOT, 'research', 'library', WHICH + '.json.gz')

INDEX = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$')  # the radio index's items are named by a UUID
SLOTS = (900, 1800, 3600)  # seconds: a quarter hour, a half hour and an hour
OVER = 1.08  # how much longer than its slot a recording may be and have nothing else on it, for a tape's speed and its ends
MONTHS = {m: n + 1 for n, m in enumerate('jan feb mar apr may jun jul aug sep oct nov dec'.split())}
MONTH = r'(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?'
DATES = [  # (pattern, the groups that are year, month and day)
    (re.compile(r'(?<!\d)(19[2-6]\d)-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])'), (1, 2, 3)),  # and an episode's number may run on
    (re.compile(r'(?<!\d)(?:19)?([2-6]\d)([-._ /]?)(0[1-9]|1[0-2])\2(0[1-9]|[12]\d|3[01])(?!\d)'), (1, 3, 4)),
    (re.compile(r'(?<!\d)(0?[1-9]|1[0-2])([-._ /])(0?[1-9]|[12]\d|3[01])\2(?:19)?([2-6]\d)(?!\d)'), (4, 1, 3)),
    (re.compile(rf'\b{MONTH}\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(19[2-6]\d)\b', re.I), (3, 1, 2)),
    (re.compile(rf'(?<!\d)(\d{{1,2}})(?:st|nd|rd|th)?\s+{MONTH},?\s+(19[2-6]\d)\b', re.I), (3, 2, 1)),
]
# Another program's, by its name in the file's: the series' stars as its guests, or the series done there. The names are
# whole ones, since a title may have a word of theirs ("Gracie Wants Bing Crosby to Retire").
ELSEWHERE = re.compile(r"\b(?:lux radio|lux presents|screen ?guild|screen ?directors|magic key|command performance|mail call|gi journal|g\.i\. journal|family theat(?:er|re)|treasury star parade|"
                       r"stage door canteen|kraft music hall|birds ?eye open house|radio hall of fame|philco radio (?:time|hall)|biography in sound|golden days of radio|return with us now|"
                       r"same time,? same station|recollections at|whatever became|hollywood star (?:time|playhouse|theat)|here'?s to veterans)\b", re.I)

# Not a whole broadcast: a part of one, or a rehearsal, or the program made to sell the series ("Audition", not "Cedric Auditions
# to Be Radio Announcer")
PART = re.compile(r"(?:^|[\W_])(?:incomplete|partial|fragments?|excerpts?|rehearsals?|reh|(?:part|pt)[\W_]\d[\W_]only|bloopers|(?:first|second|last|1st|2nd)[\W_]half(?:[\W_]only)?)(?![a-z])|"
                  r"[\W_]clips?(?:\.mp3|[\W_]*$)|various[\W_]clips|[(\[][\W_]*aud(?:ition)?[\W_]|(?:^|[\W_])audition(?=[\W_]*(?:$|\d|[)\]]|\.mp3|-[\W_][0-9a-f]{8}|show|program|recording|disc|episode))", re.I)


def date_in(text):
    """The first full date in a text, as YYYY-MM-DD, or ''."""
    text, found = str(text or '').replace('_', ' '), []
    for rx, (y, m, d) in DATES:
        for x in rx.finditer(text):
            month = x[m].lower()[:3]
            try:
                found.append((x.start(), datetime.date(1900 + int(x[y]) % 100, MONTHS.get(month) or int(month), int(x[d])).isoformat()))
            except ValueError:
                continue
        if found and rx is DATES[0][0]:
            break
    return min(found)[1] if found else ''


HASH = re.compile(r'(?:^|\s-\s)(?:[0-9a-f]{16}|[0-9a-f]{64})(?=\.\w+$)')  # what the radio index puts at the end of a name, or in its place


def date_of(f):
    """A file's date: by its name, or its tags (title, performer, album, comment). Six digits of a hash can look like one."""
    return next((d for d in (date_in(t) for t in [HASH.sub('', f[0].rsplit('/', 1)[-1]), *f[3:]]) if d), '')


def found():
    with gzip.open(FOUND, 'rt', encoding='utf-8') as f:
        return json.load(f)['items']


def series():
    """The collection's series and their settings: {name: its row}, each with what every one of them has (every) where its own
    row doesn't say, and each mistaken date in "wrong" with a list of the right ones."""
    with open(SERIES, encoding='utf-8') as f:
        x = json.load(f)
    sets = {n: {**x.get('every', {}), **cfg} for n, cfg in x['series'].items()}
    if WHICH == 'older':  # their sets, and how the index opens their titles, are the ones compared for clearer copies (clearer.py)
        with open(os.path.join(HERE, 'older.json'), encoding='utf-8') as f:
            was = json.load(f)['series']
        with open(os.path.join(ROOT, 'research', 'library', 'swaps.json'), encoding='utf-8') as f:
            damaged = [s['was'][:2] for v in json.load(f).values() if isinstance(v, list) for s in v]
        strangers = [list(at) for at in library_build().NOT_THE_SERIES]  # other programs' files among them, which the build leaves out
        sets = {n: {**cfg, 'index': [[was[n]['index'], '', '']], 'sets': dict.fromkeys(was[n]['sets'], ''), 'skip': [*cfg.get('skip', []), *(i[:2] for i in was[n].get('never', [])), *damaged, *strangers],
                    'not': '|'.join(x['not'] for x in (cfg, was[n]) if x.get('not')) or '(?!)'} for n, cfg in sets.items()}
    for cfg in sets.values():
        if 'wrong' in cfg:
            cfg['wrong'] = {d: [right] if isinstance(right, str) else right for d, right in cfg['wrong'].items()}
    return sets


def asked():
    """The command line's words, less its options."""
    return [a for a in sys.argv[1:] if not a.startswith('--')]


def key(t):
    """A title however it's written: lower case, without articles or punctuation."""
    return ' '.join(w for w in re.findall(r'[a-z0-9]+', t.lower().replace("'", '')) if w not in ('the', 'a', 'an', 'and', 'of', 'to'))


def alike(a, b, name=''):
    """How much two titles share, from 0 to 1: their words in common, by the shorter, less the series' own (every other
    title of Fibber McGee and Molly's has a McGee in it). One word in common among several says nothing."""
    bare = set(key(name).split()) | {'guest', 'show', 'with', 'for', 'in', 'on', 'at', 'his', 'her', 'is', 'gets', 'part', 'aka'}
    x, y = set(key(a).split()) - bare, set(key(b).split()) - bare
    both = len(x & y)
    return both / min(len(x), len(y)) if x and y and (both > 1 or min(len(x), len(y)) == 1) else 0


def length(cfg, date, secs):
    """Whether a file is as long as the series' programs were then (minutes: [[from this date on, least, most], ...])."""
    lo, hi = next(((a, b) for since, a, b in reversed(cfg['minutes']) if not date or since <= date), cfg['minutes'][0][1:])
    return lo * 60 <= secs <= hi * 60


def day(d):
    return datetime.date.fromisoformat(d)


def weekday(since, n):
    """The date n weekdays after another (before it, if n is less than 0), as YYYY-MM-DD."""
    d, step = since, 1 if n > 0 else -1
    while n:
        d += datetime.timedelta(step)
        n -= step * (d.weekday() < 5)
    return d.isoformat()


@functools.cache
def library_build():
    """research/library/build.py, by its path: the site's own build.py has the same name."""
    spec = importlib.util.spec_from_file_location('library_build', os.path.join(ROOT, 'research', 'library', 'build.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def file_title(f, name):
    """A set's title of an episode, by the library build's rules (build.py episode_title), from its file's name, or its tag."""
    episode_title = library_build().episode_title
    base = re.sub(r'\.mp3$', '', HASH.sub('', f[0].rsplit('/', 1)[-1]), flags=re.I)
    own = r'(?:the[\W_]+)?' + r'[\W_]*(?:and|n|&)?[\W_]*'.join(w for w in re.findall(r'[a-z0-9]+', name.lower()) if w not in ('the', 'and', 'show', 'program')) + r'(?:[\W_]+(?:show|program))?'

    def tidy(raw):
        t = episode_title(raw, base, name)
        t = re.sub(rf'^{own}\s*[-:_.]+\s*', '', t, flags=re.I)
        # its number, a year with one, or a date the American way before it: "221) Guest Albert E. Wiggam", "010Income Tax", "Ea014Everett", "43 1108 x"
        t = re.sub(r'^(?:#?\d{1,4}\)|(?:Ea)?\d{2,4}(?=[A-Z]|\d(?:st|nd|rd|th)\b)|\d{3} (?=[A-Z][a-z]+[A-Z])|\d\d \d{4} x\b|\d\d-(?=[A-Z])|x{2,4}\b)\s*', '', t)
        t = re.sub(r'(?<=[a-z])aka\s.*$|\s*starts ?At ?\d+.*$', '', t)  # "Egyptaka Edna Stillwell Joins Cast"
        t = re.sub(r'(?<=[a-z])(?=1[6-9]\d\d\b)', ' ', re.sub(r'\b(A|I)(?=[A-Z][a-z])', r'\1 ', t))  # "Plans To Build AHouse", "What Happened In1776"
        m = re.fullmatch(r'The Pepsodent Show\s*(?:\(Guests? - ([^)]*)\))?\s*(?:\((?:USO -|Broadcast from)\s*([^)]*)\)|\([^)]*\))?', t)
        if m:  # "The Pepsodent Show (Guest - Cass Daley) (USO - Army Ground Forces, Ontario, California)"
            t = ', from '.join(x for x in (m[1] and 'With ' + re.sub(r'[,;] ([^,;]+)$', r' and \1', m[1]), m[2]) if x)
            t = 'From ' + t if m[2] and not m[1] else t
        t = re.sub(r'\s*\(JD(?: REEL)? #?\d+\)|\s*\(OTR\)', '', t)
        t = re.sub(rf'(?<=\w)\s*\({own}\)?$', '', t, flags=re.I)  # "The Crawling Thing (The Hall of Fantasy)"
        return re.sub(r'\s+', ' ', t).strip(' -_.,')
    t = tidy(base)
    if (not t or DATES[1][0].search(t)) and len(f) > 3 and f[3]:
        t = tidy(f[3])
    return t


def apart(name, title, its, files):
    """{file: its title}, for the recordings in one of the radio index's items that aren't its broadcast (apart): beside "The
    80 Grand Exit" of The FBI in Peace and War it has six more of the series, each in its file's name ("..._1952-xx-xx_dumb_luck").
    One with no date of its own, another title, and a length of its own, where the item has one that is its broadcast."""
    def bare(f):
        return re.sub(r'(?:^|\s-\s)[0-9a-f]{8,}$', '', re.sub(r'\.mp3$', '', f[0].rsplit('/', 1)[-1], flags=re.I))

    def own(f):  # by its name, or by its tag where the index has put a number for the name
        t = bare(f) or (f[3] if len(f) > 3 else '')
        cut = re.sub(r'^.*?(?<![0-9a-z])(?:19\d[\dx]|19xx|xxxx)-(?:\d\d|xx)-xx[_ -]+', '', t, flags=re.I)  # "lights_out_19xx-xx-xx_mirage"
        t = cut.replace('_', ' ').strip() if cut != t else file_title([t], name) if t else ''
        return '' if re.fullmatch(r'(?:session ?\d+ ?)?(?:track|title unknown|unknown title)[\W\d]*|[\W\d]*|qp\d+', t, re.I) else t

    def same(a, b):
        a, b = (key(t).replace(' ', '') for t in (a, b))
        return a in b or b in a or difflib.SequenceMatcher(None, a, b).ratio() >= 0.6

    titles, dates = {f[0]: own(f) for f in files}, {f[0]: date_in(bare(f)) if bare(f) else date_of(f) for f in files}
    ours = [f for f in files if (its and dates[f[0]] == its) or same(title, titles[f[0]]) or alike(title, titles[f[0]], name) >= 0.5]
    return {f[0]: titles[f[0]] for f in files if f not in ours and not dates[f[0]] and all(abs(f[1] - o[1]) > 2 for o in ours)} if ours else {}


def gathered(name, cfg, items):
    """A series' copies as the uploads give them: ({date: [copy]}, [copies with no date], {why: [left out]}). A copy is
    {i: item, f: file, s: seconds, k: kb/s, t: title, x: whether the radio index has it, tag: its title tag}, with its number
    if that's given by hand (n), and a mark on those of a set filled out to round lengths (filled: that set's kb/s) and on
    those titled by hand, or a show of their own in another's item (own)."""
    index = [(re.compile(rf'(?:{rx})(?!\w)[\s:,-]*', re.I), since, until) for rx, since, until in cfg['index']]
    dated, undated, out = defaultdict(list), [], defaultdict(list)
    skip = {tuple(x) if isinstance(x, list) else x for x in cfg.get('skip', [])}
    fixed = cfg.get('dates', {})  # a date put right by hand: {"item/file" or an item: "YYYY-MM-DD", "#number", or "" for none}; a file's own beats its item's, and its name's title too
    named = cfg.get('named', {})  # a file's title by hand, where its name has none, or another's: {"item/file": title}; undated, it's a show of its own
    known_as = {key(a): b for a, b in cfg.get('same', {}).items()}  # a title misspelled, run together or cut off: the one its broadcast goes by
    aired = {key(a): b for a, b in cfg.get('aired', {}).items()}  # and the one date it goes by, where a series went out on disc and each station played it on its own day
    longer = cfg.get('longer', {})  # an upload whose page has its files under a bit rate as shorter than they are: {item: [that kb/s, how many times as long they are]}
    years, whole = cfg['years'], re.compile(cfg.get('whole', r'(?!)'), re.I)
    tally = [(re.compile(rx, re.I), n, day(d)) for rx, n, d in cfg.get('tally', [])]  # a serial's dates by its chapters' numbers, for names with a pattern: [pattern, a number, its day]
    for ident, x in items.items():
        by_index = bool(INDEX.match(ident))
        if ident in skip or (not by_index and ident not in cfg['sets']):
            continue
        title = ''
        if by_index:
            m, since, until = next(((m, a, b) for rx, a, b in index if (m := rx.match(x['title']))), (None, '', ''))
            if not m:
                continue
            title = x['title'][m.end():].strip(' -_.,')
            if ELSEWHERE.search(title) or re.search(cfg.get('not', r'(?!)'), title, re.I):
                out['not an episode'].append(x['title'])
                continue
            if PART.search(title) and not whole.search(title):
                out['a part of one, or a rehearsal'].append(x['title'])
                continue
        only = re.compile(cfg['sets'][ident] or '', re.I) if not by_index else None
        dates = Counter(d for d in map(date_of, x['files']) if d) if by_index else {}
        its = fixed.get(ident, dates.most_common(1)[0][0] if dates else '')
        if by_index and (since or until) and not (its and (since or '0') <= its <= (until or '9')):
            out["another star's, by its date"].append(f'{its} {x["title"]}')
            continue
        others = apart(name, title, its, x['files']) if by_index and cfg.get('apart') and len(x['files']) > 1 else {}
        for f in x['files']:
            path, secs, kb = f[:3]
            if ident in longer and kb < longer[ident][0]:
                secs, kb = round(secs * longer[ident][1]), round(kb / longer[ident][1])
            by_hand = fixed.get(f'{ident}/{path}')
            d = (date_of(f) or next((weekday(since, int(m[1]) - n) for rx, n, since in tally if (m := rx.search(path.rsplit('/', 1)[-1]))), '')) if by_hand is None else by_hand
            if (ident, path) in skip:
                continue
            said = ' '.join([path.rsplit('/', 1)[-1], *f[3:4]])
            if any(PART.search(t) and not whole.search(t.replace('_', ' ')) for t in [path.rsplit('/', 1)[-1], *f[3:4]]):
                out['a part of one, or a rehearsal'].append(f'{d} {path[:70]}')
                continue
            if ELSEWHERE.search(said.replace('_', ' ')) or re.search(cfg.get('not', r'(?!)'), said.replace('_', ' '), re.I):
                out['not an episode'].append(said[:110])
                continue
            if path in others:
                d, t = '' if by_hand is None and date_of(f) else d, others[path]  # a date in its tags is the item's
            elif by_index and (by_hand is None or cfg.get('apart')):  # apart() has told which are its broadcast's
                if by_hand is None:
                    tag = f[3] if len(f) > 3 else ''
                    if (d and its and d != its and ident not in fixed) or (not d and its and tag and title and not alike(tag, title, name) and not date_in(path)):
                        out["another broadcast's, in an index item"].append(f'{x["title"]}: {path[:60]} {tag[:40]}')
                        continue
                    d = its if ident in fixed else its or d
                t = title
            else:
                if only and not only.search(path.rsplit('/', 1)[-1]):
                    continue
                t = named.get(f'{ident}/{path}') or file_title(f, name)
                t = re.sub(cfg['strip'], '', t, flags=re.I).strip(' -') if cfg.get('strip') else t
            t = known_as.get(key(t), t)
            if key(t) in aired and ident not in fixed and by_hand is None:
                d = aired[key(t)]
            number = int(d[1:]) if d.startswith('#') else 0
            d = '' if number else d
            if d and not years[0] <= int(d[:4]) <= years[1]:
                out['another year'].append(f'{d} {path[:70]}')
                continue
            if not length(cfg, d, secs):
                out['length'].append(f'{d} {secs / 60:.0f} min {path[:70]}')
                continue
            c = {'i': ident, 'f': path, 's': secs, 'k': kb, 't': t, 'x': by_index and path not in others, 'tag': f[3] if len(f) > 3 else '', **({'n': number} if number else {}), **({'filled': 1} if kb == cfg.get('filled') else {}),
                 **({'own': 1} if f'{ident}/{path}' in named or (path in others and WHICH == 'older') else {})}
            (dated[d] if d else undated).append(c)
    return dated, undated, out


def alone(cs):
    """Whether a broadcast's copies all come of one: under one file name, or as long as each other to the second or so."""
    names = {re.sub(r'[^a-z0-9]+', '', re.sub(r'\s-\s[0-9a-f]{8,}$', '', c['f'].rsplit('/', 1)[-1].rsplit('.', 1)[0].lower())) for c in cs}
    return len(names) < 2 or max(c['s'] for c in cs) - min(c['s'] for c in cs) <= 1


def usual(dates):
    """{date: the days of the week the series ran on around it, the ones a fifth or more of the dates within ten weeks fall on}."""
    ds = sorted(map(day, dates))
    out = {}
    for d in ds:
        near = Counter(e.weekday() for e in ds if abs((e - d).days) <= 70)
        out[d.isoformat()] = {w for w, n in near.items() if n >= max(2, 0.2 * sum(near.values()))}
    return out


def numbered(cfg, c):
    """The episode's number, as given by hand or in a copy's file name or tag, for a series whose broadcasts go by one and not
    by a date (numbers, a pattern with a group for it), or 0."""
    if c.get('n'):
        return c['n']
    m = next((m for t in (c['f'].rsplit('/', 1)[-1], c['tag']) if (m := re.search(cfg['numbers'], t))), None) if cfg.get('numbers') else None
    return int(next(g for g in m.groups() if g)) if m else 0


def counted(cfg, n):
    """The day a weekday serial's episode aired, by its number: one each weekday since the first (counted: [its day, a set])."""
    weeks, days = divmod(n - 1, 5)
    return (day(cfg['counted'][0]) + datetime.timedelta(days=7 * weeks + days)).isoformat()


def by_count(name, cfg, dated, undated):
    """A weekday serial's copies, each under the day its number says it aired (counted), whatever day its uploader gave it:
    ({date: [copy]}, [copies with neither]).

    Two sets of The Goldbergs date one episode a week apart, and both up to three weeks late, but give it one number; and the
    numbers, a weekday each from its first on 13 September 1937, put the Thanksgivings of 1941 and 1942 and New Year's Day of
    1943 where they were, and the last a few days before it left the air on 30 March 1945 (28 Dec 2026). The other set's
    files are one number off their names over most of December 1941 to March 1942, where it has six recordings twice, each
    time at the start of such a stretch: so a copy goes by its length, where the named set (counted) has none as long under
    its number but has one, to the second, under the number before or after. A copy with no number is the episode of a
    numbered one as long to the second, of its day or one within three; with none, it keeps its own (eight of 1935 to 1950
    that no set numbers). A day given by hand (dates) is the day; and an item given one has its title too.

    The index put what the two sets date the same under one title: that's the title of the number it's most like, or of
    the one in the files' names."""
    first, fixed = day(cfg['counted'][0]), cfg.get('dates', {})
    every, long = [], defaultdict(list)
    for d, c in [(d, c) for d, cs in [*dated.items(), ('', undated)] for c in cs]:
        named, by_hand = numbered(cfg, c), bool(d) and (f"{c['i']}/{c['f']}" in fixed or c['i'] in fixed)
        weeks, days = divmod((day(d) - first).days, 7) if by_hand else (0, 0)
        n = 5 * weeks + min(days, 4) + 1 if by_hand else named
        every.append((d, c, n if c['i'] in fixed else named, n, by_hand))
        if n and c['i'] == cfg['counted'][1]:
            long[n].append(c['s'])

    def right(c, n):
        if any(abs(c['s'] - s) <= 2.5 for s in long[n]):  # a set made at another bit rate is a second or two shorter
            return n
        return next((m for m in (n - 1, n + 1, n - 2) if any(abs(c['s'] - s) <= 2 for s in long[m])), n)

    every = [(d, c, named, n if by_hand or not n else right(c, n)) for d, c, named, n, by_hand in every]
    placed, rest = [], []
    for d, c, named, n in every:
        if not n:
            near = [(abs(o['s'] - c['s']), o['k'] != c['k'], abs((day(e) - day(d)).days) if d and e else 9, m) for e, o, _, m in every
                    if m and abs(o['s'] - c['s']) <= 1 and (not d or not e or abs((day(e) - day(d)).days) <= 3) and (d or alike(o['t'], c['t'], name) >= 0.5)]
            n = min(near)[-1] if near else 0
        if n:
            placed.append((c, named or n, n))
        else:
            rest.append((d, c))
    called, of = defaultdict(list), defaultdict(set)  # what the sets call each number; the numbers in each index item
    for c, named, n in placed:
        if c['x']:
            of[c['i']] |= {named, n}
        else:
            called[named].append(c['t'])
    days = defaultdict(list)
    for c, named, n in placed:
        whose = named
        if c['x']:
            like, whose = max((max((alike(c['t'], t, name) for t in called[m]), default=0), m == named, m) for m in of[c['i']])[::2]
            whose = whose if like >= 0.5 else named
        days[counted(cfg, n)].append(c if whose == n else {**c, 't': ''})
    for d, c in rest:
        if d:
            days[d].append(c)
    return days, [c for d, c in rest if not d]


def by_length(name, cfg, byno):
    """A serial's copies by number, those put right whose set or index has them under another's: one that isn't as long as
    the copies there of the sets whose numbers are right (right), but is as long, to the second, as theirs of one that they
    call much the same; or, in another set, of the number before or after, with what the index has as long as that there.

    Of Easy Aces' four sets, three have each recording under one number, by its length; the fourth's titles, and some of its
    files, go one off them from the hundreds on, then two, and the index has both (28 Dec 2026)."""
    long, called = defaultdict(list), defaultdict(list)
    for n, cs in byno.items():
        for c in cs:
            if c['i'] in cfg['right']:
                long[n].append(c['s'])
                called[n].append(c['t'])
    often = Counter(w for ts in called.values() for w in {w for t in ts for w in key(t).split()})
    usual = ' '.join([name, 'from about', *(w for w, n in often.items() if n > 0.08 * len(called))])  # Jane, Ace, Marge: in too many titles to tell two apart
    out, went = defaultdict(list), defaultdict(list)
    for n, c in sorted(((n, c) for n, cs in byno.items() for c in cs), key=lambda x: x[1]['x']):
        m = n
        if c['i'] not in cfg['right'] and not c.get('n') and not any(abs(c['s'] - s) <= 2.5 for s in long.get(n, ())):
            along = [(1, 0, m) for m, s in went[n] if c['x'] and abs(c['s'] - s) <= 1.5]
            ones = [(max(alike(c['t'], t, usual) for t in called[m]), not c['x'] and abs(m - n) == 1, m) for m, ss in long.items() if m != n and any(abs(c['s'] - s) <= 1.5 for s in ss)]
            m = max(along or [x for x in ones if x[0] >= 0.6 or x[1]], default=(0, 0, n))[-1]
            if m != n:
                went[n].append((m, c['s']))
        out[m].append(c)
    return out


def halved(cs):
    """A broadcast's copies, less the mistake in one the Archive gives as twice as long as it is, at half its bit rate: twice
    as long as another copy, and under 20 kb/s. (find.py goes by the Ogg copy the Archive made; later uploads have none.)"""
    return [{**c, 's': round(c['s'] / 2), 'k': 2 * c['k']} if c['k'] < 20 and any(1.97 <= c['s'] / o['s'] <= 2.03 for o in cs) else c for c in cs]


def broadcasts(name, cfg, items, say=None):
    """A series' broadcasts, in order: [{'d': date or '', 'n': its number or 0, 't': title, 'c': [copy, ...]}], every copy
    of each under one; the dated ones, then the numbered, then those with neither. 'off' marks one dated off the days its
    series aired then, by a single recording ("alone"): a slip of its uploader's, as a rule, that nothing else bears out,
    unless it's a date the collectors have for a recording that's often under another (wrong)."""
    dated, undated, out = gathered(name, cfg, items)
    if cfg.get('counted'):
        dated, undated = by_count(name, cfg, dated, undated)
    wrong = cfg.get('wrong', {})
    known, bare = {r for right in wrong.values() for r in right}, {d for d, right in wrong.items() if d in dated and not any(r in dated for r in right)}
    for d in sorted(bare):  # a known mistake, where nothing is under the right date: what's there is of that one
        dated[wrong[d][0]] += dated.pop(d)
    for d, e in [(d, first) for first, *others in cfg.get('several', []) for d in others if d in dated]:  # a recording that goes about under several dates, all its copies under the one it's kept by
        dated[e] += dated.pop(d)
    title = lambda cs: next((c['t'] for c in sorted(cs, key=lambda c: (not c['x'], -len(c['t']))) if c['t']), '')  # noqa: E731
    days, moved = usual(dated), []
    same = lambda d, e: max(alike(c['t'], b['t'], name) for c in dated[d] for b in dated[e])  # noqa: E731
    for d in sorted(dated):  # one dated off a weekly series' day, and the same as another a few days off: that one
        if d not in dated or d in known or day(d).weekday() in days.get(d, ()) or d >= cfg.get('daily', '9999'):
            continue
        near = [e for e in dated if e != d and abs((day(e) - day(d)).days) <= 4 and day(e).weekday() in days.get(e, ())]
        best = max(near, key=lambda e: (same(d, e), -abs((day(e) - day(d)).days)), default=None)
        if best and same(d, best) >= 0.5:
            moved.append((d, best, title(dated[d]), title(dated[best])))
            dated[best] += dated.pop(d)
    byno, rest = defaultdict(list), []
    for c in undated:
        n = numbered(cfg, c)
        (byno[n] if n else rest).append(c)
    byno = by_length(name, cfg, byno) if cfg.get('right') else byno
    names = defaultdict(set)
    for w, cs in [*dated.items(), *byno.items()]:
        for c in cs:
            if c['t']:
                names[key(c['t'])].add(w)
    loose = defaultdict(list)
    for c in rest:  # one with no date or number: the broadcast of its title, if one has it, or a broadcast of its own
        ws = names.get(key(c['t']), set()) if c['t'] and not c.get('own') else set()
        if len(ws) == 1 or (ws and cfg.get('undated') == 'every'):  # of a script done twice, the one nearest its length
            w = min(sorted(ws, key=str), key=lambda w: (min(abs(o['s'] - c['s']) for o in (dated if isinstance(w, str) else byno)[w]) // 5, -len((dated if isinstance(w, str) else byno)[w])))
            (dated if isinstance(w, str) else byno)[w].append(c)
        elif c['t']:
            loose[key(c['t'])].append(c)
    for them in (dated, byno, loose):
        for w in them:
            them[w] = halved(them[w])
    if say is not None:
        say.update(moved=moved, out=out, days=days)
    off = {d for d, cs in dated.items() if d not in known and d < cfg.get('daily', '9999') and day(d).weekday() not in days.get(d, ()) and alone(cs)}
    return ([{'d': d, 'n': 0, 't': best_title(cs, cfg.get('right')), 'c': cs, **({'off': 1} if d in off else {})} for d, cs in sorted(dated.items())]
            + [{'d': '', 'n': n, 't': best_title(cs, cfg.get('right')), 'c': cs} for n, cs in sorted(byno.items())]
            + [{'d': '', 'n': 0, 't': best_title(cs), 'c': cs} for _, cs in sorted(loose.items())])


def slotted(bs, minutes=None):
    """The broadcasts, in order, each with how long its slot was ('slot', in seconds): the least that its copies fit, give or
    take a tape's speed and ends; or what most of the dozen around it had, when hardly any of those were in one like that:
    the half of an hour's show was in an hour. A series that says how long its slot was (slot, in minutes) had that one:
    most of The Bickersons' recordings are ten minutes out of a half hour's show."""
    def least(b):
        return next((s for s in SLOTS if statistics.median(c['s'] for c in b['c']) <= OVER * s), SLOTS[-1])
    own = [least(b) for b in bs]
    for n, b in enumerate(bs):
        near = Counter(own[max(0, n - 6):n] + own[n + 1:n + 7])
        b['slot'] = 60 * minutes if minutes else own[n] if near[own[n]] * 4 >= near.total() else near.most_common(1)[0][0]
    return bs


def kept(name, cfg, items):
    """The broadcasts of a series worth hearing: those with a date that holds, or a number, or a title by hand, and those dated
    off its days too where few are left of it (off); and, for a series with few of those (undated: "index", the ones a
    cataloger titled; "all"), the ones with none of them, when no dated one has their title or is as long to the second as
    half of their copies or more. Or all of them ("every"): hearing them tells which are a dated one's, under a title put
    another way (pick.py)."""
    bs = broadcasts(name, cfg, items)
    sure = [b for b in bs if (b['d'] or b['n']) and (cfg.get('off') or not b.get('off'))]
    if cfg.get('undated') == 'every':
        return slotted(sure + [b for b in bs if not b['d'] and not b['n']], cfg.get('slot'))
    more = [b for b in bs if not b['d'] and not b['n'] and (cfg.get('undated') == 'all' or any(c.get('own') or (c['x'] and cfg.get('undated') == 'index') for c in b['c']))]
    long = {(c['s'], c['k']) for b in sure for c in b['c']}
    fresh = lambda b: 2 * sum((c['s'], c['k']) in long for c in b['c']) < len(b['c']) and max((alike(b['t'], o['t'], name) for o in sure), default=0) < 0.5  # noqa: E731
    return slotted(sure + [b for b in more if any(c.get('own') for c in b['c']) or fresh(b)], cfg.get('slot'))


def best_title(cs, right=None):
    """A broadcast's title: the radio index's; of two it has, the one that shares more of its words with the sets' files.
    Where only some sets have the right ones (right), it's one like theirs, or theirs."""
    index, sets = {c['t'] for c in cs if c['x'] and c['t']}, [c['t'] for c in cs if not c['x'] and c['t']]
    sure = [c['t'] for c in cs if c['i'] in (right or ()) and c['t']]
    if sure:
        index, sets = {t for t in index if max(alike(t, s) for s in sure) >= 0.34}, sure
    if index:
        return max(sorted(index), key=lambda t: (sum(alike(t, s) for s in sets), len(t)))
    spelled = Counter(sets)
    return max(sorted(spelled), key=lambda t: (' ' in t, not t.isupper(), spelled[t], len(t))) if spelled else ''


if __name__ == '__main__':
    everything, sets = found(), series()
    for n in asked() or sets:
        said = {}
        bs = broadcasts(n, sets[n], everything, said)
        print(f'## {n}: {len(bs)} broadcasts, {sum(1 for b in bs if not b["d"])} undated')
        for b in bs:
            print(b['d'] or '----------', day(b['d']).strftime('%a') if b['d'] else '   ', '|', b['t'], '|', ' '.join(f"{c['k']}{'x' if c['x'] else ''}" for c in sorted(b['c'], key=lambda c: -c['k'])))
