#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Laugh Line's missing comedies: every broadcast of a series on the Archive, with every copy of it.

Laugh Line's first series came from the Old Time Radio Researchers' sets alone, so it lacked the comedies those sets
don't have, some of radio's biggest among them (Matt's yes to adding them, 27 Dec 2026). Other people posted them, each
in their own way: a set of a whole run (Fibber McGee and Molly's 1,255 files), a set of tape transfers (the Ron
Bowser-John Dunning Project's), and a radio index's uploads, an item a broadcast under a cataloger's title. find.py
reads what they hold; this puts the copies of each broadcast together, by the day it aired:

  the date   from a file's name, or its tags: 37-03-15, 1937-03-15, 370315, 3-15-37, March 15, 1937
  the title  the radio index's, or a set's, cleaned as the library build cleans the others (research/library/build.py)

A date off a series' own day of the week is most often a slip of the uploader's, so a broadcast dated so that shares its
title with one a few days off is that one. What isn't the series' own program is left out: a guest night on somebody
else's (Lux Radio Theatre's "Fibber McGee and Molly"), a podcast's copy with its host's introduction, a record.

    python3 research/comedies/copies.py [SERIES]     lists a series' broadcasts with their copies, to look over
"""
import datetime
import functools
import gzip
import importlib.util
import json
import os
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
FOUND = os.path.join(ROOT, 'research', 'library', 'comedies.json.gz')

INDEX = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$')  # the radio index's items are named by a UUID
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
                       r"same time,? same station|recollections at|whatever became|hollywood star (?:time|playhouse|theat))\b", re.I)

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


def date_of(f):
    """A file's date: by its name, or its tags (title, performer, album, comment)."""
    return next((d for d in (date_in(t) for t in [f[0].rsplit('/', 1)[-1], *f[3:]]) if d), '')


def found():
    with gzip.open(FOUND, 'rt', encoding='utf-8') as f:
        return json.load(f)['items']


def series():
    with open(os.path.join(HERE, 'series.json'), encoding='utf-8') as f:
        return json.load(f)['series']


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
    base = re.sub(r'\.mp3$', '', f[0].rsplit('/', 1)[-1], flags=re.I)
    own = r'(?:the[\W_]+)?' + r'[\W_]*(?:and|n|&)?[\W_]*'.join(w for w in re.findall(r'[a-z0-9]+', name.lower()) if w not in ('the', 'and', 'show', 'program')) + r'(?:[\W_]+(?:show|program))?'

    def tidy(raw):
        t = episode_title(raw, base, name)
        return re.sub(r'\s+', ' ', re.sub(rf'^{own}\s*[-:_.]+\s*', '', t, flags=re.I)).strip(' -_.,')
    t = tidy(base)
    if (not t or DATES[1][0].search(t)) and len(f) > 3 and f[3]:
        t = tidy(f[3])
    return t


def gathered(name, cfg, items):
    """A series' copies as the uploads give them: ({date: [copy]}, [copies with no date], {why: [left out]}). A copy is
    {i: item, f: file, s: seconds, k: kb/s, t: title, x: whether the radio index has it}."""
    index = [(re.compile(rf'(?:{rx})(?!\w)[\s:,-]*', re.I), since, until) for rx, since, until in cfg['index']]
    dated, undated, out = defaultdict(list), [], defaultdict(list)
    skip = {tuple(x) if isinstance(x, list) else x for x in cfg.get('skip', [])}
    fixed = cfg.get('dates', {})  # a date put right by hand: {"item/file" or an item: "YYYY-MM-DD" or ""}
    years = cfg['years']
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
            if PART.search(title):
                out['a part of one, or a rehearsal'].append(x['title'])
                continue
        only = re.compile(cfg['sets'][ident] or '', re.I) if not by_index else None
        dates = Counter(d for d in map(date_of, x['files']) if d) if by_index else {}
        its = fixed.get(ident) or (dates.most_common(1)[0][0] if dates else '')
        if by_index and (since or until) and not (its and (since or '0') <= its <= (until or '9')):
            out["another star's, by its date"].append(f'{its} {x["title"]}')
            continue
        for f in x['files']:
            path, secs, kb = f[:3]
            d = fixed.get(f'{ident}/{path}', None)
            d = date_of(f) if d is None else d
            if (ident, path) in skip:
                continue
            said = ' '.join([path.rsplit('/', 1)[-1], *f[3:4]])
            if PART.search(path.rsplit('/', 1)[-1]) or any(PART.search(t) for t in f[3:4]):
                out['a part of one, or a rehearsal'].append(f'{d} {path[:70]}')
                continue
            if ELSEWHERE.search(said.replace('_', ' ')) or re.search(cfg.get('not', r'(?!)'), said.replace('_', ' '), re.I):
                out['not an episode'].append(said[:110])
                continue
            if by_index:
                tag = f[3] if len(f) > 3 else ''
                if (d and its and d != its and ident not in fixed) or (not d and its and tag and title and not alike(tag, title, name) and not date_in(path)):
                    out["another broadcast's, in an index item"].append(f'{x["title"]}: {path[:60]} {tag[:40]}')
                    continue
                d = its or d
                t = title
            else:
                base = path.rsplit('/', 1)[-1]
                if not only.search(base):
                    continue
                t = file_title(f, name)
            if d and not years[0] <= int(d[:4]) <= years[1]:
                out['another year'].append(f'{d} {path[:70]}')
                continue
            if not length(cfg, d, secs):
                out['length'].append(f'{d} {secs / 60:.0f} min {path[:70]}')
                continue
            c = {'i': ident, 'f': path, 's': secs, 'k': kb, 't': t, 'x': by_index}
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


def broadcasts(name, cfg, items, say=None):
    """A series' broadcasts, in order: [{'d': date or '', 't': title, 'c': [copy, ...]}], every copy of each under one."""
    dated, undated, out = gathered(name, cfg, items)
    title = lambda cs: next((c['t'] for c in sorted(cs, key=lambda c: (not c['x'], -len(c['t']))) if c['t']), '')  # noqa: E731
    days, moved = usual(dated), []
    same = lambda d, e: max(alike(c['t'], b['t'], name) for c in dated[d] for b in dated[e])  # noqa: E731
    for d in sorted(dated):  # one dated off a weekly series' day, and the same as another a few days off: that one
        if d not in dated or day(d).weekday() in days.get(d, ()) or d >= cfg.get('daily', '9999'):
            continue
        near = [e for e in dated if e != d and abs((day(e) - day(d)).days) <= 4 and day(e).weekday() in days.get(e, ())]
        best = max(near, key=lambda e: (same(d, e), -abs((day(e) - day(d)).days)), default=None)
        if best and same(d, best) >= 0.5:
            moved.append((d, best, title(dated[d]), title(dated[best])))
            dated[best] += dated.pop(d)
    names = defaultdict(set)
    for d, cs in dated.items():
        for c in cs:
            if c['t']:
                names[key(c['t'])].add(d)
    loose = defaultdict(list)
    for c in undated:  # one with no date: the broadcast of its title, if one has it, or a broadcast of its own
        ds = names.get(key(c['t']), set()) if c['t'] else set()
        if len(ds) == 1:
            dated[next(iter(ds))].append(c)
        elif c['t']:
            loose[key(c['t'])].append(c)
    if say is not None:
        say.update(moved=moved, out=out, days=days)
    return [{'d': d, 't': best_title(cs), 'c': cs} for d, cs in sorted(dated.items())] + [{'d': '', 't': best_title(cs), 'c': cs} for _, cs in sorted(loose.items())]


def best_title(cs):
    """A broadcast's title: the radio index's; of two it has, the one that shares more of its words with the sets' files."""
    index, sets = {c['t'] for c in cs if c['x'] and c['t']}, [c['t'] for c in cs if not c['x'] and c['t']]
    if index:
        return max(sorted(index), key=lambda t: (sum(alike(t, s) for s in sets), len(t)))
    spelled = Counter(sets)
    return max(sorted(spelled), key=lambda t: (' ' in t, not t.isupper(), spelled[t], len(t))) if spelled else ''


if __name__ == '__main__':
    everything, sets = found(), series()
    for n in sys.argv[1:] or sets:
        said = {}
        bs = broadcasts(n, sets[n], everything, said)
        print(f'## {n}: {len(bs)} broadcasts, {sum(1 for b in bs if not b["d"])} undated')
        for b in bs:
            print(b['d'] or '----------', day(b['d']).strftime('%a') if b['d'] else '   ', '|', b['t'], '|', ' '.join(f"{c['k']}{'x' if c['x'] else ''}" for c in sorted(b['c'], key=lambda c: -c['k'])))
