#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""The recording of each comedy broadcast that Laugh Line plays: hear.py's pick of its copies, less what hearing it ruled out.

    python3 research/comedies/pick.py            writes research/library/comedypicks.json.gz, and says what it left out
    python3 research/comedies/pick.py --flagged  lists the ones to look up in the runs' logs, and why, and writes nothing

With --classics, the series the other old-time radio stations lacked (research/classics/series.json): classicpicks.json.gz.
With --older, what their first 110 series lacked (research/older/series.json, lacking.py): olderpicks.json.gz. A broadcast
whose recording is on the air already, under another date or title, is left out; and beside the picks go the shows on the air
that another copy takes the place of, one of those left out that's clearer, or a show's own recording where another's was
playing under its name ("now": [[item, file, seconds, the other one's three, its date], ...]); those for the build to take
off ("twice": [[item, file, seconds, title, date], ...], as their sets have them), which are another's recording and have
none of their own, or a holiday's though neither title nor date says so (series.json's holiday); and what an earlier run
found of the first two and this one doesn't ("back", "undone"), for it to undo.

Left out, by what was heard: a broadcast none of whose copies would open; one too noisy or muffled to follow (faint()); one
with no recording but another date's (settled()); and those series.json's "out" names, each with why, by hand, after the log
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
import alike  # noqa: E402
import copies  # noqa: E402
import hear  # noqa: E402

OUT = os.path.join(hear.LIBRARY, copies.STEM + 'picks.json.gz')
FAINT, DULL = (8, 1.5), (12, 2.5)  # decibels of voice over the quiet, and kHz of voice left: see faint()
SMALL = 'A|An|The|Of|In|At|For|To|Or|On|And|By|With|From|As|Via'  # words a title has in small letters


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


def settled(rows, wrong=None, again=(), one=(), clock=None, named=(), same=()):
    """Which copy each of a series' broadcasts is played from, {its place in rows: (the place of the broadcast the copy was
    under, the copy's number)}; those with only another's recording, {its place: that other's}; and the copies under each
    that turned out to be another's, {its place: {the copy's number}}.

    A recording heard under two dates (alike.groups) goes to the one that the collectors who listed such mistakes say it's
    of (wrong: {a date: the dates that what's often under it is really of}); then to the one on a day of the week that the
    series aired on then; then to one where it names its series and nobody of our own day introduces it; then to a number,
    where a serial's give the story's order, before a date, and to either before neither; then to the one that more of its
    copies are of, less those that aren't, then to the date with more copies, then to one where it's whole, then to the
    better-sounding. A show that's on the air has its recording before any that isn't, and of two that are, the earlier: a
    recording can be played again, and not before it's made; one with a date before one with none. The other date takes another recording heard under it, if there is one. It's played from the best copy of
    it, whichever date that was under: a wrong date, or a title with no date, may be on the best there is, and so may one where
    the recognizer missed the name that it made out in another. again has the pairs of dates (or of the titles of those with
    none) that are two broadcasts of one script and not one recording (a date paired with itself: two are filed under it), and
    one the dates (or numbers) whose recordings are all of one broadcast, though they don't sound it. named has the pairs of places in rows whose titles are alike (namesakes()):
    their openings alone, or their middles, are sign enough that they're one (alike.groups' known). same has the pairs of dates
    (or titles) that are one recording by what's said in them, read by eye, though too little of it is heard in both."""
    heard = [(n, h) for n, r in enumerate(rows) for h in r['heard'] if h['n'] in r['clear']]
    of, copies_of = defaultdict(list), defaultdict(list)  # {(a broadcast, a recording): what was heard of it there}, {a recording: [(a broadcast, what was heard of it there)]}
    on = {hear.when(r['b']) or r['b']['t']: n for n, r in enumerate(rows)}
    known = {(on[a], on[b]) for a, right in (wrong or {}).items() for b in right if a in on and b in on} | set(named)
    apart = {(on[a], on[b]) for a, b in again if a in on and b in on}
    whole = [n for n, r in enumerate(rows) if hear.when(r['b']) in one]
    alone = [(on[a], on[b]) for a, b in same if a in on and b in on]
    for (n, h), group in zip(heard, alike.groups([(n, h['sketch'], h.get('at')) for n, h in heard], known, apart, whole, alone), strict=True):
        of[n, group].append(h)
        copies_of[group].append((n, h))
    dates = {group: {rows[n]['b']['d'] for n, _ in its} for group, its in copies_of.items()}
    days = [datetime.date.fromisoformat(r['b']['d']) if r['b']['d'] else None for r in rows]

    def aired(n):
        """2 for a date on a weekday the series aired on then, by its others within ten weeks (one that they're on a quarter
        as often as on their usual one, or more); 0 for one on another day, 1 where fewer than four can't say."""
        near = Counter(d.weekday() for d in days if d and days[n] and 0 < abs((d - days[n]).days) <= 70)
        return 2 if near and near[days[n].weekday()] * 4 >= max(near.values()) else int(near.total() < 4)

    def claim(at):
        r, hs = rows[at[0]], of[at]
        air = 'air' in r['b']
        return (air, dates[at[1]].isdisjoint((wrong or {}).get(r['b']['d'], ())), air and bool(r['b']['d']), aired(at[0]), max(map(hear.fit, hs)), bool(r['b']['n']), bool(r['b']['d']),
                -days[at[0]].toordinal() if air and r['b']['d'] else 0, 2 * len(hs) - len(r['heard']), len({round(c['s'] / 3) for c in r['b']['c']}),
                any(h['n'] in r['whole'] for h in hs), max(hear.score(r['cs'][h['n']], r['qs'][h['n']]) for h in hs))

    def best(group, slot):  # of those nobody of our own day introduces
        its = [(n, h['n']) for n, h in copies_of[group] if not h['later']] or [(n, h['n']) for n, h in copies_of[group]]
        return its[hear.choose([rows[n]['cs'][k] for n, k in its], [rows[n]['qs'][k] for n, k in its], slot, clock)]
    out, taken = {}, {}
    for n, group in sorted(of, key=claim, reverse=True):
        if n not in out and group not in taken:
            taken[group], out[n] = n, best(group, rows[n]['b']['slot'])
    strays = defaultdict(set)
    for (n, group), hs in of.items():
        if taken.get(group) != n:
            strays[n] |= {h['n'] for h in hs}
    return out, {n: taken[group] for n, group in of if n not in out}, strays


def namesakes(name, rows):
    """The pairs of a series' broadcasts, by their places in rows, that go by one title, one of them or both not on the air:
    the same show, by its title, under a date that somebody got wrong, or a script the series did again."""
    import lacking
    words = lacking.usual(name, lacking.aired()[name])
    bare = [lacking.bare(r['b']['t'], words) for r in rows]
    return {(n, m) for n, r in enumerate(rows) if 'air' not in r['b'] for m, other in enumerate(rows) if n != m and ('air' in other['b'] or m > n) and lacking.like(bare[n], bare[m]) >= lacking.SAME}


def own(r, strays, right=None):
    """A broadcast without the copies of another's recording (strays), or any as long as one of those to the second and not
    as long as one of its own: its title is then its own copies', and not the other broadcast's."""
    def near(c, ks):
        return any(abs(c['s'] - r['cs'][k]['s']) <= 1 for k in ks)
    theirs = {(r['cs'][k]['i'], r['cs'][k]['f']) for k in strays}
    mine = {h['n'] for h in r['heard']} - strays
    cs = [c for c in r['b']['c'] if (c['i'], c['f']) not in theirs and (near(c, mine) or not near(c, strays))]
    return {**r['b'], 't': copies.best_title(cs, right) or r['b']['t']}


def picks(say=None):
    """{series: [[item, file, seconds, title, date]]}, those to look up, the shows on the air that another copy takes the place
    of, and those that are another's recording; and what's left out, as lines, in say."""
    kept, items, known = copies.kept, copies.found(), hear.before()[0]
    if copies.WHICH == 'older':
        import lacking
        kept = lacking.kept
    out, flagged, now, off = {}, [], defaultdict(list), defaultdict(list)
    say = say if say is not None else []
    for name, cfg in copies.series().items():
        rows, why = [], Counter()
        for b in kept(name, cfg, items):
            when, on_air = hear.when(b), 'air' in b
            what = f"{name} | {when} | {b['t']}{' | on the air' if on_air else ''}"
            if on_air and b['air'] == 'year' and cfg.get('holiday', {}).get(when or b['t']):
                off[name].append(b['own'])  # it stays among the rest, for its recording to be known under another date too
                say.append(f"a holiday's by what's in it: {what}")
            if not on_air and (when in cfg.get('out', {}) or b['t'] in cfg.get('out', {})):
                why['by hand'] += 1
                continue
            cs, qs, heard = hear.found(b, known)
            heard = [{**h, 'later': False, 'modern': []} if f"{cs[h['n']]['i']}/{cs[h['n']]['f']}" in cfg.get('then', ()) else h for h in heard]
            if not heard:
                none = cs and not any(qs)
                why[('none of its copies opens' if none else 'not heard') + (', of those on the air' if on_air else '')] += 1
                say.append(f"{'none opens' if none else 'not heard'}: {what}")
                continue
            clear = {h['n'] for h in heard if cs[h['n']] is b['c'][0] and on_air or not faint(qs[h['n']], h['words'])}  # what's on the air stays, however faint
            if not clear:
                n = max((h['n'] for h in heard), key=lambda n: hear.score(cs[n], qs[n]))
                why['too faint'] += 1
                say.append(f"too faint ({qs[n]['voice'] - qs[n]['floor']:.0f} dB, {qs[n]['top']} kHz, {cs[n]['k']} kb/s): {what}")
                continue
            rows.append({'b': b, 'cs': cs, 'qs': qs, 'heard': heard, 'clear': clear, 'whole': hear.whole(cs, b['slot'], qs), 'what': what})
        chosen, twins, strays = settled(rows, cfg.get('wrong'), cfg.get('again', ()), cfg.get('one', ()), cfg.get('clock'),
                                       namesakes(name, rows) if copies.WHICH == 'older' else (), cfg.get('twins', ()))
        for n, other in sorted(twins.items()):
            both = 'air' in rows[n]['b']  # which only another on the air goes before
            why['on the air twice' if both else 'on the air already' if 'air' in rows[other]['b'] else 'a recording again'] += 1
            say.append(f"{'on the air twice' if both else 'again'}: {rows[n]['what']} = {rows[other]['what'].split(' | ', 1)[1]}")
            if both and rows[n]['b']['air'] == rows[other]['b']['air'] == 'year' and rows[n]['b']['own'] not in off[name]:
                off[name].append(rows[n]['b']['own'])
        out[name] = []
        for n, (m, k) in sorted(chosen.items()):
            r, c = rows[n], rows[m]['cs'][k]
            if 'air' in r['b']:
                was = r['b']['c'][0]
                if r['b']['air'] != 'year' or r['cs'][0] is not was or rows[m]['b'].get('air') == 'season':
                    continue  # it plays at Christmas alone, or hasn't been measured, or that's the copy that plays at Christmas
                if 0 in strays[n]:
                    say.append(f"its own recording, another's till now: {r['what']}: {was['s']} s, {was['f'][-60:]} to {c['s']} s, {c['i']}/{c['f'][-60:]}")
                elif m != n and clearer_one(r, rows[m], k):
                    say.append(f"clearer: {r['what']} by {hear.score(c, rows[m]['qs'][k]) - hear.score(was, r['qs'][0]):.0f}, {was['k']} to {c['k']} kb/s: {rows[m]['what'].split(' | ', 1)[1]}")
                else:
                    continue
                now[name].append([was['i'], was['f'], was['s'], c['i'], c['f'], hear.airs(c, rows[m]['qs'][k]), r['b']['d']])
                continue
            h = next(h for h in rows[m]['heard'] if h['n'] == k)
            date = '' if r['b']['d'] in cfg.get('remade', ()) else r['b']['d']  # another country's production of the script first heard that day has no date we know
            out[name].append([c['i'], c['f'], c['s'], titled(own(r, strays[n], cfg.get('right')) if strays[n] else r['b'], cfg), date or cfg.get('year', '')])
            if r['what'].split(' | ')[1] not in cfg.get('fine', []) and (h['modern'] or not h['says'] or sum(h['words']) < 60):
                flagged.append(f"{r['what']} | says {h['says']} words {h['words']} {' '.join(h['modern'])}")
        say.append(f"## {name}: {len(out[name])} picked" + (f" (left out: {', '.join(f'{k} {v}' for k, v in why.most_common())})" if why else ''))
    return {n: v for n, v in out.items() if v}, flagged, *({n: sorted(v) for n, v in x.items()} for x in (now, off))


def clearer_one(r, other, k):
    """Whether a broadcast's copy that another's recording turned out to be is clearly better than the one that's on the air
    (clearer.py's better(), astray()): one that runs at its speed."""
    import clearer
    cs, qs = [r['cs'][0], other['cs'][k]], [r['qs'][0], other['qs'][k]]
    return bool(clearer.better(cs, qs, r['b']['slot'])) and not clearer.unlike(cs, qs, 1)


def main():
    said = []
    got, flagged, now, off = picks(said)
    if '--flagged' in sys.argv:
        print('\n'.join(flagged))
        return
    more = {}
    if copies.WHICH == 'older':
        more, had = {'now': now, 'twice': off, 'back': {}, 'undone': {}}, copies.library_build().older_picks()
        for new, was, gone, at in ((got, 'series', 'back', (0, 1)), (now, 'now', 'undone', (3, 4, 6))):
            for name in {**had[was], **had[gone]}:
                its = {tuple(r[k] for k in at) for r in new.get(name, [])}
                if old := [r for r in had[was].get(name, []) + had[gone].get(name, []) if tuple(r[k] for k in at) not in its]:
                    more[gone][name] = old
    with gzip.GzipFile(OUT, 'wb', mtime=0) as f:
        f.write(json.dumps({'series': got, **more}, ensure_ascii=False, separators=(',', ':')).encode())
    print('\n'.join(said))
    print(f"{len(got)} series, {sum(map(len, got.values()))} broadcasts, {sum(r[2] for v in got.values() for r in v) / 3600:.0f} hours; {len(flagged)} to look up (--flagged)")


if __name__ == '__main__':
    main()
