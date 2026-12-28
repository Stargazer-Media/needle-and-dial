#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Which copy of each comedy's broadcast sounds best, and whether it is that broadcast.

copies.py puts every copy of a broadcast together; most have three or four. Matt's rule for one recording posted many
times is to keep the best of them, so this listens to the copies worth it (worth(): the best bit rates there are, and the
best of those below), a stretch of each at the same places, and measures

  voice, floor   the level of its voices and of the quiet between them (tools/loudness_survey.js's 95th and 10th
                 percentiles), whose difference is how clean it is
  top            how high in pitch the voices still stand clear of the noise, in kHz: a tape of a transcription disc
                 reaches 7 or 8, a copy of a copy at a low bit rate 3 or 4
  clip           how many of a thousand samples are at the very top, distorted

and picks one (choose()). Of the one picked a speech recognizer then hears the opening and a stretch of the middle, to say
whether its series is named there (series.json's "says"), whether somebody of our own day introduces it, and what's said,
as a handful of numbers that tell one program from another without its words (sketch()), so two dates of one recording show.
Where somebody of our own day does introduce it, or its series isn't named (an upload with another program's file under its
title), the next best copy is heard, and taken if it's better there.

    python3 research/comedies/hear.py 2 16     # the second of sixteen shares (library-survey.yml's comedyheard_ parts)

The words go to the run's log and nowhere else, as KOTW's do (research/kotw/listen.py); what's saved, in
research/library/comedyheard_N.json.gz, is the numbers. A broadcast heard before isn't heard again, unless its copies have
changed, or the rule has and picks another of them. Runs on GitHub's servers, which can reach the Archive. Needs ffmpeg and
requirements/listen.txt.
"""
import glob
import gzip
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

HERE = os.path.dirname(os.path.abspath(__file__))
LIBRARY = os.path.join(os.path.dirname(HERE), 'library')
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'kotw'))
import copies  # noqa: E402

RATE = 32000  # samples a second to measure at: nothing here has a voice above 16 kHz
PLACES, STRETCH = (0.22, 0.5, 0.78), 20  # where in a copy it's measured, and the seconds of each
OPENING, MIDDLE = 90, 60  # seconds heard of the one picked, from its start and from its middle
HOURS = 4.6  # how long a share may run
# A later station's, collector's or podcast's introduction; and a year said with its century, which one often gives, but so
# does the government's own announcement about canning in 1945: enough to look at, not to pass a copy over.
MODERN = re.compile(r"\b(?:podcasts?|web ?site|dot com|www|internet|old[- ]time radio|radio classics|classic radio|vintage radio|when radio was|golden (?:age|days|years)|days of radio|yesteryear|"
                    r"radio's (?:best|past|greatest|golden)|best of (?:old |the )?radio|cassettes?|re-?broadcasts?|nostalgi\w+|collectors?|archives?|mp3|compact disc|public radio|brings? back|made possible|"
                    r"originally (?:aired|broadcast|heard)|first (?:aired|heard|broadcast)|(?:program|episode|show|broadcast) (?:was|is|comes) from (?:19|the)|radio america|archie bunker|"
                    r"the (?:19|nineteen )?(?:[5-8]0s|fifties|sixties|seventies|eighties)|i'm (?:stan fr\w+|art fleming|chuck schaden|john dunning|carl amari|greg bell)|"
                    r"(?:january|february|march|april|may|june|july|august|september|october|november|december) \d{1,2}(?:st|nd|rd|th)?,? 19[345]\d)\b", re.I)
YEAR = re.compile(r"\b(?:(?:from|of|in|on|dated?) (?:[a-z]+ \d+(?:st|nd|rd|th)?,? |[a-z]+,? (?:of )?)?19[2-6]\d|nineteen (?:twenty|thirty|forty|fifty)[a-z -]*)\b", re.I)


def tier(k):
    """How much of the sound a copy's bit rate keeps: 2 from 96 kb/s, 1 from 48, 0 below."""
    return 2 if k >= 96 else 1 if k >= 48 else 0


def worth(cs):
    """The copies of a broadcast worth listening to: one of each file, however many uploads have it (the same length and
    bit rate), the sets' before the radio index's; none much shorter than the rest; the best three there are by bit rate,
    and the best of the next bit rates down."""
    ones = {}
    for c in sorted(cs, key=lambda c: (c['x'], -c['k'], c['i'], c['f'])):
        if not any(abs(o['s'] - c['s']) <= 1 and abs(o['k'] - c['k']) <= 1 for o in ones.values()):
            ones[(c['i'], c['f'])] = c
    longest = sorted((c['s'] for c in ones.values()), reverse=True)
    usual = longest[min(1, len(longest) - 1)]  # the second longest: one alone may have something else on its end
    whole = [c for c in ones.values() if c['s'] >= 0.9 * usual] or list(ones.values())
    by = sorted(whole, key=lambda c: (-tier(c['k']), c['x'], -c['k'], c['i'], c['f']))
    best = [c for c in by if tier(c['k']) == tier(by[0]['k'])]
    return best[:3] + [c for c in by if tier(c['k']) < tier(by[0]['k'])][:1]


def stretch(ident, name, start, secs, rate):
    """A stretch of a recording as mono samples, asked of the Archive for that stretch alone."""
    import listen
    import numpy as np
    for pause in (5, 20, 60, 0):
        r = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-user_agent', listen.UA, '-ss', f'{start:.1f}', '-t', str(secs), '-i', listen.archive.download_url(ident, name),
                            '-ac', '1', '-ar', str(rate), '-f', 's16le', '-'], capture_output=True, timeout=300)
        if r.stdout or not pause:
            break
        time.sleep(pause)
    if not r.stdout:
        raise OSError(r.stderr.decode('utf-8', 'replace').strip()[-160:] or 'no sound')
    return np.frombuffer(r.stdout, np.int16).astype(np.float32) / 32768


def quality(x):
    """How a copy sounds, from its stretches put together: {voice, floor, top, clip}."""
    import numpy as np
    block = RATE // 10
    b = x[:len(x) // block * block].reshape(-1, block)
    level = 10 * np.log10(np.mean(b ** 2, axis=1) + 1e-12)
    level = level[level > -90]
    if len(level) < 50:
        return None
    size = 1024
    frames = np.lib.stride_tricks.sliding_window_view(x, size)[::size // 2] * np.hanning(size)
    power = np.abs(np.fft.rfft(frames)) ** 2
    loud = power.sum(axis=1)
    order = np.argsort(loud)
    order = order[loud[order] > 1e-9]
    said, hush = power[order[-len(order) // 3:]].mean(axis=0), power[order[:max(8, len(order) // 7)]].mean(axis=0)
    per = 8  # bins of 31 Hz to a band of 250
    bands = min(len(said), len(hush)) // per
    s = 10 * np.log10(said[:bands * per].reshape(bands, per).mean(axis=1) + 1e-12)
    h = 10 * np.log10(hush[:bands * per].reshape(bands, per).mean(axis=1) + 1e-12)
    clear = np.nonzero((s - h >= 8) & (s >= s.max() - 60))[0]
    return {'voice': round(float(np.percentile(level, 95)), 1), 'floor': round(float(np.percentile(level, 10)), 1),
            'top': round((int(clear[-1]) + 1) * per * RATE / size / 1000, 2) if len(clear) else 0, 'clip': round(1000 * float(np.mean(np.abs(x) >= 0.985)), 2)}


def measured(c):
    try:
        import numpy as np
        return quality(np.concatenate([stretch(c['i'], c['f'], c['s'] * at, STRETCH, RATE) for at in PLACES]))
    except Exception as e:  # noqa: BLE001  (a file gone or garbled: say so and go on)
        print(f"FAILED {c['i']}/{c['f']}: {type(e).__name__}: {str(e)[:160]}", flush=True)
        return None


def score(c, q):
    """How good a copy is: how far its voices stand above the quiet between them, in decibels, and a few more for each kHz
    of their sound that's left and for a bit rate that keeps it, less for distortion."""
    return min(q['voice'] - q['floor'], 45) + 2 * min(q['top'], 8) + 2 * tier(c['k']) - min(6, 2 * q['clip'])


def choose(cs, qs):
    """The number of the copy to keep: the best by score(); a set's before an item of its own that's hardly better, so the
    Archive is asked for fewer. None if none could be measured."""
    ok = [n for n, q in enumerate(qs) if q]
    if not ok:
        return None
    top = max(score(cs[n], qs[n]) for n in ok)
    return min((n for n in ok if score(cs[n], qs[n]) >= top - 1.5), key=lambda n: (cs[n]['x'], -score(cs[n], qs[n])))


def order(cs, qs):
    """The copies to hear, by their numbers: the one to keep, then the rest, best first."""
    first = choose(cs, qs)
    return [] if first is None else [first] + sorted((n for n, q in enumerate(qs) if q and n != first), key=lambda n: -score(cs[n], qs[n]))


def sketch(text, n=24):
    """What's said, as the least n of a number for each four words in a row: two hearings of one recording share most of
    them, two programs none."""
    ws = re.findall(r"[a-z0-9']+", text.lower())
    return sorted({int(hashlib.blake2b(' '.join(ws[k:k + 4]).encode(), digest_size=5).hexdigest(), 16) for k in range(len(ws) - 3)})[:n]


def numbers(row):
    """A saved row's copies as choose() takes them: their bit rates and whose they are, and what was measured of each."""
    return ([{'i': c[0], 'f': c[1], 's': c[2], 'k': c[3], 'x': bool(copies.INDEX.match(c[0]))} for c in row['c']],
            [dict(zip(('voice', 'floor', 'top', 'clip'), c[4:], strict=True)) if len(c) > 4 else None for c in row['c']])


def place(b):
    """Which broadcast a row is of, however its title is put: its series, and its date or number, or its title if it has neither."""
    return b[0], b[1] or b[2]


def before():
    """What earlier runs heard: {a broadcast (place): its row}, and each share's own rows."""
    known, own = {}, {}
    for p in glob.glob(os.path.join(LIBRARY, 'comedyheard_*.json.gz')):
        with gzip.open(p, 'rt', encoding='utf-8') as f:
            rows = json.load(f)['heard']
        own[int(re.search(r'_(\d+)\.', os.path.basename(p))[1])] = rows
        known.update({place(r['b']): r for r in rows})
    return known, own


def wanted(only=()):
    """Every broadcast of the series (series.json), with the copies worth listening to."""
    items, sets = copies.found(), copies.series()
    return [{'b': [name, b['d'] or (f"#{b['n']}" if b['n'] else ''), b['t']], 'c': worth(b['c'])} for name, cfg in sets.items() if not only or name in only for b in copies.kept(name, cfg, items)]


def main():
    part, parts = int(sys.argv[1]), int(sys.argv[2])
    import listen
    known, own = before()

    def over(w):
        """What a broadcast's copies measured in an earlier run, if they were these."""
        row = known.get(place(w['b']))
        return numbers(row)[1] if row and [(c[0], c[1]) for c in row['c']] == [(c['i'], c['f']) for c in w['c']] and any(len(c) > 4 for c in row['c']) else None

    def heard(w):
        """Whether an earlier run heard a broadcast, and today's rule still takes the copy it did, or one it passed over."""
        row = known.get(place(w['b']), {})
        return 'says' in row and over(w) and choose(w['c'], over(w)) in [row['n'], *row.get('past', [])]
    rows = [w for w in wanted(sys.argv[3:]) if not heard(w)]
    mine = rows[(part - 1) % parts::parts]  # so a run may take the ninth to the twentieth, beside another's first eight
    sets, ears, t0, done = copies.series(), listen.Listener(), time.time(), []
    print(f'share {part} of {parts}: {len(mine)} of {len(rows)} broadcasts, {sum(len(w["c"]) for w in mine)} copies', flush=True)

    def opening(c):
        """A copy's opening and middle, or None."""
        try:
            return [stretch(c['i'], c['f'], 0, OPENING, listen.SR), stretch(c['i'], c['f'], c['s'] * 0.5, MIDDLE, listen.SR)]
        except Exception as e:  # noqa: BLE001
            print(f"FAILED {c['i']}/{c['f']}: {type(e).__name__}: {str(e)[:160]}", flush=True)
            return None

    def fetched(w):
        """A broadcast's copies measured, the order to hear them in, and the first's opening and middle."""
        qs = over(w) or [measured(c) for c in w['c']]
        ns = order(w['c'], qs)
        return w, qs, ns, opening(w['c'][ns[0]]) if ns else None

    def words(w, qs, ns, x):
        """Hears a broadcast: its row, from the first of its copies that names its series and that nobody of our own day
        introduces; failing that, from the first that names it, or the best."""
        row = {'b': w['b'], 'c': [[c['i'], c['f'], c['s'], c['k'], *([q['voice'], q['floor'], q['top'], q['clip']] if q else [])] for c, q in zip(w['c'], qs, strict=True)], 'n': ns[0] if ns else None}
        print(f"\n## {' | '.join(w['b'])}", flush=True)
        for k, (c, q) in enumerate(zip(w['c'], qs, strict=True)):
            print(f"{'->' if k == row['n'] else '  '} {c['k']:3d} kb/s {c['s'] / 60:4.1f} min " + (f"clean {q['voice'] - q['floor']:4.1f} (voice {q['voice']}, floor {q['floor']}) top {q['top']} kHz clip {q['clip']} score {score(c, q):.1f}" if q else 'not measured')
                  + f" {c['i']}/{c['f']}")
        says, best = re.compile(sets[w['b'][0]]['says'], re.I), None
        for k in ns:
            x = x if k == ns[0] else opening(w['c'][k])
            if not x:
                continue
            opens, middle = (listen.blot(ears.hear(y)[0]) for y in x)
            later, year = ({m.lower() for m in rx.findall(opens)} for rx in (MODERN, YEAR))
            print(('' if k == ns[0] else f"COPY {w['c'][k]['i']}/{w['c'][k]['f']}\n") + 'OPENS ' + ' '.join(opens.split()[:150]) + '\nMIDDLE ' + ' '.join(middle.split()[:60]), flush=True)
            this = {'n': k, 'says': len(says.findall(opens + ' ' + middle)), 'words': [len(opens.split()), len(middle.split())], 'modern': sorted(later | year), 'sketch': sketch(middle)}
            fit = this['says'] > 0, not later
            if best is None or fit > best[0]:
                best = fit, this
            if all(fit):
                break
        row.update(best[1] if best else {})
        if best and row['n'] != ns[0]:
            row['past'] = ns[:ns.index(row['n'])]
            print(f"TAKEN {w['c'][row['n']]['i']}/{w['c'][row['n']]['f']}", flush=True)
        return row

    with ThreadPoolExecutor(6) as pool:
        todo, waiting = iter(mine), set()
        while True:  # a few broadcasts ahead of the recognizer, whichever comes first
            while len(waiting) < 9 and time.time() - t0 < HOURS * 3600 and (w := next(todo, None)):
                waiting.add(pool.submit(fetched, w))
            if not waiting:
                break
            ready, waiting = wait(waiting, return_when=FIRST_COMPLETED)
            done += [words(*r.result()) for r in ready]
    again = {place(r['b']) for r in done}
    with gzip.open(os.path.join(LIBRARY, f'comedyheard_{part}.json.gz'), 'wt', encoding='utf-8') as f:
        json.dump({'heard': [r for r in own.get(part, []) if place(r['b']) not in again] + done}, f, separators=(',', ':'), ensure_ascii=False)
    print(f'\n{len(done)} heard in {(time.time() - t0) / 60:.0f} minutes', flush=True)


if __name__ == '__main__':
    main()
