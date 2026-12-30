#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Each show picked for the older series, heard right through, to see that it isn't on the air already under another name.

hear.py hears the opening of a recording and a minute of its middle, and alike.py finds its doubles by what's rare in those.
But a copy cut in another place has neither where the other has it, and a noisy opening comes out as other words each time:
of the first 702 shows picked for the older series, on 29 Dec 2026, some 90 were on the air already, most of them under
another title. So this hears the whole of each one that would air the year round (a holiday's are left until its programs are
picked), and looks in it for the opening and the middle of every other recording
heard, its own series' first and then all the old-time radio stations'. Where it has a good part of either, four words in a row
and as far apart as they're said there, the two are one recording, or have a sponsor's message in common: the log has the
words, to tell which. pick.py takes those that are one from series.json's "twins".

And a show on the air may have nothing in its opening or its middle to know it by: the Lone Ranger's opens with the same words
every week, and at its middle the curtain falls on the first act. Those of the same series are heard at two other places first.
So is any that a show turns out to be like, for the two may share a commercial at both and nothing else.

    python3 research/comedies/through.py 2 24 --older     # the second of 24 shares (library-survey.yml's olderthrough_ parts)

The log says, too, what a show's opening and middle don't: whether its series is named anywhere, a later station's or
collector's words (hear.py's MODERN) with the minute they come at, stretches with no words in them, and how it ends. And it
has the show's own numbers (alike.py's), all of them, to look for more in without hearing it again.

The words go to the run's log and nowhere else; what's saved, in research/library/olderthrough_N.json.gz, is which others each
is like, and the numbers of those other places. Runs on GitHub's servers, which can reach the Archive. Needs ffmpeg and requirements/listen.txt.
"""
import base64
import glob
import gzip
import json
import os
import re
import struct
import sys
import time
from collections import defaultdict
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import alike  # noqa: E402
import copies  # noqa: E402
import hear  # noqa: E402

STATIONS = ('whodunit', 'midnight', 'rocket', 'saddle', 'laugh')
LEAST, SHARE = 5, 0.15  # how many of a stretch's rare numbers a show must have in step to be worth saying, and how many of all of them, of 1
OTHERS, MORE = 9, 0.3  # and where the stretch is another series', whose usual words aren't known to be usual here
STILL = 45  # seconds with no words, worth saying
WORDY = 15  # the rare numbers that a recording's opening or its middle needs, for its doubles to be told by; and with fewer,
PLACES = ((0.3, 'a third'), (0.7, 'two thirds'))  # where else it's heard, for as long as its middle was
LOOK = 3  # how many of those that a show is like are heard there too
LINE = 4000  # letters of a line in the log


def on_air(lens=None):
    """What the five stations play the year round, {(item, file): (its series, date, title)}; and how long each is, in lens."""
    out = {}
    for name in STATIONS:
        with open(os.path.join(copies.ROOT, 'catalog', name + '.json'), encoding='utf-8') as f:
            for x in json.load(f)['s']:
                for e in x['e']:
                    rec, secs, title, date = (e.split('|') + [''] * 4)[:4]
                    out[x['i'], rec] = x['n'], date, title
                    if lens is not None:
                        lens[x['i'], rec] = float(secs)
    return out


def seasonal():
    """Whether a show picked is kept for a holiday, (its series, date, title): by the library build's rule, or by hand
    (series.json's holiday)."""
    build, by_hand = copies.library_build(), {n: cfg.get('holiday', {}) for n, cfg in copies.series().items()}
    return lambda name, date, title: by_hand[name][date or title] if (date or title) in by_hand[name] else build.for_season(title, date)


def picked(air, lens):
    """What's to be heard through, {(item, file): (its series, date, title, its length)}: the shows picked (pick.py); the
    recordings that take the place of ones on the air (air, their lengths in lens), as the shows those were; and those on
    the air that series.json asks for ("through"), so that two of one script can be laid beside each other from end to end."""
    with gzip.open(os.path.join(hear.LIBRARY, copies.STEM + 'picks.json.gz'), 'rt', encoding='utf-8') as f:
        found = json.load(f)
    out = {(i, name_): (n, date, title, secs) for n, rows in found['series'].items() for i, name_, secs, title, date in rows}
    for r in (r for rows in found['now'].values() for r in rows):
        if its := next((v for at in (r[:2], r[3:5]) if (v := air.get(tuple(at))) and (v[1] if len(v[1]) == 10 else '') == r[6]), None):  # by either, for the catalogs may have the new one already
            out[tuple(r[3:5])] = (*its, r[5])
    asked = {n: set(cfg.get('through', ())) for n, cfg in copies.series().items()}
    out.update({at: (*v, lens[at]) for at, v in air.items() if at not in out and asked.get(v[0], set()) & {v[1], v[2]}})
    return out


def saved(stem, part):
    """The rows of one kind that a listening saved."""
    for p in sorted(glob.glob(os.path.join(hear.LIBRARY, stem + '_*.json.gz'))):
        with gzip.open(p, 'rt', encoding='utf-8') as f:
            yield from json.load(f).get(part, [])


def stretches(wanted):
    """What's rare in its series of each stretch heard of those recordings (wanted: {(item, file): (series, date, title)}), in
    any of the listenings: [(its item and file, which stretch, the numbers, when each is said or None, its series)]; and
    what isn't, {(series, number)}."""
    heard, dates, out = defaultdict(dict), defaultdict(set), []
    for r in (r for s in ('older', 'comedy', 'classic') for r in saved(s + 'heard', 'heard')):
        for h in r.get('heard', []):
            if (at := tuple(r['c'][h['n']][:2])) in wanted and 'sketch' in h:
                heard[at].update({w: (ns, secs) for w, ns, secs in zip(('opening', 'middle'), h['sketch'], h.get('at') or (None, None), strict=True)})
    for r in saved('olderthrough', 'more'):
        if (at := tuple(r['c'])) in wanted:
            heard[at].update({w: (ns, secs) for (_, w), ns, secs in zip(PLACES, r['sketch'], r['at'], strict=True)})
    for at, parts in heard.items():
        name, date, title = wanted[at]
        for n in {n for ns, _ in parts.values() for n in ns}:
            dates[name, n].add(date or title)
    usual = {k for k, its in dates.items() if len(its) > alike.RARE}
    for at, parts in heard.items():
        for which, (ns, secs) in parts.items():
            out.append(rarely(at, which, ns, secs, wanted[at][0], usual))
    return out, usual


def rarely(at, which, ns, secs, name, usual):
    """One of stretches()' rows, of all the numbers heard in that stretch."""
    rare = [k for k, n in enumerate(ns) if (name, n) not in usual]
    return at, which, [ns[k] for k in rare], [secs[k] for k in rare] if secs else None, name


def alikes(places, others, name, own):
    """The stretches of other recordings (stretches()) that a show has a good part of, the most alike first: [(how many of
    its rare numbers, of 1, how many, the second of the show it would start at, which numbers, the stretch)]. places is
    where the show has each number (alike.places), name its series, and own the show itself."""
    out = []
    for other in others:
        at, _, part, secs, series = other
        least, share = (LEAST, SHARE) if series == name else (OTHERS, MORE)
        if at == own:
            continue
        both = [k for k, n in enumerate(part) if n in places]
        if len(both) < least or len(both) < share * len(part):
            continue
        start, step = alike.inside([part[k] for k in both], [secs[k] for k in both], places) if secs else (None, {part[k] for k in both})
        if len(step) >= least and len(step) >= share * len(part):
            out.append((round(len(step) / len(part), 2), len(step), start, step, other))
    return sorted(out, key=lambda x: (-x[0], x[4][:2]))


def quoted(said, places, step):
    """The words of those numbers, as they're said in a show (said: its words), a run of them after another."""
    at = sorted({k + j for n in step for _, k in places[n][:1] for j in range(4)})
    return ' … '.join(' '.join(said[k][1] for k in run) for run in runs(at))


def runs(ns):
    """Numbers in order, as the runs of those that follow one another."""
    out = []
    for n in ns:
        if out and n == out[-1][-1] + 1:
            out[-1].append(n)
        else:
            out.append([n])
    return out


def main():
    part, parts, *only = copies.asked()
    part, parts = int(part), int(parts)
    import listen
    from faster_whisper import BatchedInferencePipeline
    lens = {}
    air = on_air(lens)
    picks = picked(air, lens)
    wanted = {**air, **{at: v[:3] for at, v in picks.items()}}
    others, usual = stretches(wanted)
    out, own = os.path.join(hear.LIBRARY, f'olderthrough_{part}.json.gz'), {'heard': [], 'more': []}
    if os.path.exists(out):
        with gzip.open(out, 'rt', encoding='utf-8') as f:
            own = json.load(f)
    done = {tuple(r['c'][:2]) for r in saved('olderthrough', 'heard')}
    waits = seasonal()
    todo = [at for at, v in sorted(picks.items(), key=lambda x: (x[1][:3], x[0])) if at not in done and (not only or v[0] in only) and not waits(*v[:3])]
    of, most = {picks[at][0] for at in todo}, defaultdict(int)
    for at, _, ns, _, name in others:
        if name in of and at in air:
            most[at] = max(most[at], len(ns))
    had = {tuple(r['c']) for r in saved('olderthrough', 'more')}
    more = sorted(at for at, n in most.items() if n < WORDY and at not in had)
    mine = [[('more', at) for at in more[(part - 1) % parts::parts]], [('heard', at) for at in todo[(part - 1) % parts::parts]]]
    sets, ears, t0, rows = copies.series(), BatchedInferencePipeline(model=listen.Listener().model), time.time(), {'heard': [], 'more': []}
    print(f'share {part} of {parts}: {len(mine[1])} of {len(todo)} shows, beside {len(others)} stretches of {len({s[0] for s in others})} recordings, '
          f'and {len(mine[0])} of {len(more)} on the air with too little to know them by', flush=True)

    def two(at):
        return [hear.stretch(*at, lens[at] * place, hear.MIDDLE, listen.SR) for place, _ in PLACES]

    def fetched(what, at):
        try:
            return what, at, hear.stretch(*at, 0, picks[at][3] + 60, listen.SR) if what == 'heard' else two(at)
        except Exception as e:
            raise OSError(f'{at[0]}/{at[1]}: {type(e).__name__}: {str(e)[:160]}') from e

    def elsewhere(at, xs):
        """Hears a show on the air at two more places (PLACES)."""
        said = hear.spoken(ears, xs, listen.SR)
        print(f"\n#> {' | '.join(air[at])} | {at[0]}/{at[1]}")
        for (_, where), ws in zip(PLACES, said, strict=True):
            print(f"AT {where.upper()} {listen.blot(' '.join(' '.join(w.strip() for _, w in ws).split()[:110]))}", flush=True)
        sketch, then = zip(*map(alike.timed, said), strict=True)
        return {'c': [*at], 't': int(time.time()), 'sketch': sketch, 'at': then}

    def words(at, x):
        """Hears a show through: its row, and in the log what it's like and what's odd in it."""
        name, date, title, secs = picks[at]
        said = [(t, w) for t, word in hear.spoken(ears, [x], listen.SR)[0] for w in alike.plain_words(word)]
        text, places = ' '.join(w for _, w in said), alike.places(said)
        found = alikes(places, others, name, at)
        for other in list(dict.fromkeys(o[0] for *_, o in found if o[0] in air and o[0] not in had))[:LOOK]:
            try:
                rows['more'].append(row := elsewhere(other, two(other)))
            except Exception as e:  # noqa: BLE001  (what's found stands without it)
                print(f'FAILED {other[0]}/{other[1]}: {type(e).__name__}: {str(e)[:160]}', flush=True)
                continue
            had.add(other)
            its = [rarely(other, w, ns, then, air[other][0], usual) for (_, w), ns, then in zip(PLACES, row['sketch'], row['at'], strict=True)]
            others.extend(its)
            found = sorted(found + alikes(places, its, name, at), key=lambda x: (-x[0], x[4][:2]))
        says = [m.start() for m in re.finditer(sets[name]['says'], text, re.I)]
        ends = len(x) / listen.SR
        minute = [t for t, w in said for _ in range(len(w) + 1)]  # when each letter of the text is said
        print(f"\n## {name} | {date} | {title} | {ends / 60:.1f} min | {at[0]}/{at[1]}\nSAYS {len(says)}{f', first at {minute[says[0]] / 60:.1f} min' if says else ''}, {len(said)} words", flush=True)
        later = [(minute[m.start()], listen.blot(text[max(0, m.start() - 60):m.end() + 60])) for m in hear.MODERN.finditer(text)]
        for t, around in later:
            print(f'LATER {t / 60:.1f} min: {around}')
        times = [0, *(t for t, _ in said), ends]
        for a, b in zip(times, times[1:], strict=False):
            if b - a >= STILL:
                print(f'NO WORDS {a / 60:.1f} to {b / 60:.1f} min')
        for place, where in PLACES:
            k = next((k for k, (t, _) in enumerate(said) if t >= place * ends), 0)
            print(f"AT {where.upper()} {listen.blot(' '.join(w for _, w in said[k:k + 60]))}")
        print(f"ENDS {listen.blot(' '.join(w for _, w in said[-45:]))}")
        for share, many, start, step, (other, which, part_, _, _) in found[:12]:
            n, d, t = wanted[other]
            print(f"LIKE {n + ' | ' if n != name else ''}{d} | {t} | {'on the air' if other in air else 'new too'} | its {which} {share} ({many} of {len(part_)})"
                  f"{f' from {start / 60:.1f} min' if start is not None else ', not timed'} | {listen.blot(quoted(said, places, step))[:600]} | {other[0]}/{other[1]}")
        packed = base64.b64encode(b''.join(struct.pack('>IH', n, min(65535, round(10 * t))) for n, its in places.items() for t, _ in its)).decode()
        for k in range(0, len(packed), LINE):
            print(f'NUMBERS {packed[k:k + LINE]}')
        sys.stdout.flush()
        return {'b': [name, date, title], 'c': [*at, secs], 't': int(time.time()), 'secs': round(ends), 'words': len(said), 'says': len(says), 'later': sorted({m[0].lower() for m in hear.MODERN.finditer(text)}),
                'like': [[*other, which, share, many, start and round(start)] for share, many, start, _, (other, which, *_) in found]}

    with ThreadPoolExecutor(4) as pool:
        left, waiting = iter([*mine[0], *mine[1]]), set()
        while True:  # a few shows ahead of the recognizer, whichever comes first
            while len(waiting) < 6 and time.time() - t0 < hear.HOURS * 3600 and (one := next(left, None)):
                waiting.add(pool.submit(fetched, *one))
            if not waiting:
                break
            ready, waiting = wait(waiting, return_when=FIRST_COMPLETED)
            for r in ready:
                try:
                    what, at, x = r.result()
                    rows[what].append(words(at, x) if what == 'heard' else elsewhere(at, x))
                except Exception as e:  # noqa: BLE001  (one show mustn't lose the rest: it's left for the next run)
                    print(f'FAILED {type(e).__name__}: {str(e)[:300]}', flush=True)
    with gzip.open(out, 'wt', encoding='utf-8') as f:
        json.dump({k: own.get(k, []) + v for k, v in rows.items()}, f, separators=(',', ':'), ensure_ascii=False)
    print(f"\n{len(rows['heard'])} heard through and {len(rows['more'])} elsewhere, in {(time.time() - t0) / 60:.0f} minutes", flush=True)


if __name__ == '__main__':
    main()
