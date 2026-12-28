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
as a handful of numbers that tell one program from another without its words (alike.py), so two dates of one recording show.
Where somebody of our own day does introduce it, or its series isn't named (an upload with another program's file under its
title), the next best copy is heard, and taken if it's better there.

    python3 research/comedies/hear.py 2 16     # the second of sixteen shares (library-survey.yml's comedyheard_ parts)

It's run twice. An upload is often under the wrong date, so once every broadcast has been heard, the second run hears every
copy there is of those whose recording turned up under another date too, and of those on the dates that collectors have
listed as mistaken for one another: most of the copies under a date have the right one, and pick.py goes by them. It hears
every copy, too, of those that somebody of our own day introduces on all the ones heard so far. After that a run finds
nothing left to hear, unless a broadcast's copies have changed, or the rule has and picks one that hasn't been heard.

The words go to the run's log and nowhere else, as KOTW's do (research/kotw/listen.py); what's saved, in
research/library/comedyheard_N.json.gz, is the numbers. Runs on GitHub's servers, which can reach the Archive. Needs ffmpeg
and requirements/listen.txt.
"""
import glob
import gzip
import json
import os
import re
import subprocess
import sys
import time
from collections import defaultdict
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

HERE = os.path.dirname(os.path.abspath(__file__))
LIBRARY = os.path.join(os.path.dirname(HERE), 'library')
MEASURED = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'catalog', 'measurements.json')
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'kotw'))
import alike  # noqa: E402
import copies  # noqa: E402

RATE = 32000  # samples a second to measure at: nothing here has a voice above 16 kHz
PLACES, STRETCH = (0.22, 0.5, 0.78), 20  # where in a copy it's measured, and the seconds of each
OPENING, MIDDLE = 90, 60  # seconds heard of the one picked, from its start and from its middle
EVERY = 8  # the most copies heard of a broadcast whose recording is another date's too
HOURS = 4.6  # how long a share may run
# A later station's, collector's or podcast's introduction, by words that the programs themselves don't use: "it brings back
# memories", a bill collector, a sponsor's golden years and a contest's "not later than midnight, November 8th, 1948" were
# theirs. And a year said with its century, which one often gives, but so does the government's own announcement about canning
# in 1945: enough to look at, not to pass a copy over.
DATE = r"(?:january|february|march|april|may|june|july|august|september|october|november|december) \d{1,2}(?:st|nd|rd|th)?,? 19[345]\d"
MODERN = re.compile(r"\b(?:podcasts?|web ?site|dot com|www|internet|old[- ]time radio|radio classics|classic radio|vintage radio|when radio was|golden (?:age|days)|days of radio|yesteryear|"
                    r"radio's (?:best|past|greatest|golden)|best of (?:old |the )?radio|cassettes?|re-?broadcasts?|radio nostalgia|nostalgia (?:radio|theat|hour)\w*|archives?|mp3|compact disc|public radio|"
                    r"brings? (?:you )?back (?:the )?(?:best|great|golden|good old|classic)|made possible|originally (?:aired|broadcast|heard)|first aired|"
                    r"(?:program|episode|show|broadcast) (?:was|is|comes) from (?:19|the)|radio america|archie bunker|(?:the )?(?:19|nineteen[- ])(?:[3-8]0s|thirties|forties|fifties|sixties|seventies|eighties)|"
                    r"the (?:70s|seventies)|i'm (?:stan fr\w+|art fleming|chuck schaden|john dunning|carl amari|greg bell)|(?:from|dated?|aired|broadcast|heard)(?: on)?(?: [a-z]+day,?)? " + DATE + r")\b", re.I)
YEAR = re.compile(r"\b(?:(?:from|of|in|on|dated?) (?:[a-z]+ \d+(?:st|nd|rd|th)?,? |[a-z]+,? (?:of )?)?19[2-6]\d|nineteen (?:twenty|thirty|forty|fifty)[a-z -]*)\b", re.I)


CLOCK = (890, 1790, 3590)  # seconds: the longest recording that can start on a quarter hour, a half hour and an hour
CUT = 12  # by how much of score() a copy with a part of the broadcast cut out must sound better than the whole ones to be kept
SPARE = 75  # seconds a copy may be shorter than another, or than the show's slot, and still have the whole show: a tape's ends, or its speed
HARSH = 5  # samples in a thousand at full scale: louder than the recording can hold, so its loud words are distorted


def tier(k):
    """How much of the sound a copy's bit rate keeps: 2 from 96 kb/s, 1 from 48, 0 from 24, and far less below, where a voice
    turns to a warble, which score()'s other numbers don't show: a voice made into MP3s here was off by 2 decibels in every
    pitch at 32 kb/s, by 11 to 15 at 16 to 18, and by 30 at 8, and measured as clean as the original in all of them."""
    return 2 if k >= 96 else 1 if k >= 48 else 0 if k >= 24 else -3 if k >= 16 else -8


def files(cs, off=None):
    """A broadcast's copies, one of each file however many uploads have it (the same length and bit rate, a set's before the
    radio index's, and before either a sound one, where off, from faults(), has one of them damaged), the best bit rates first."""
    ones = []
    for c in sorted(cs, key=lambda c: ((off or {}).get((c['i'], c['f']), 0), c['x'], -c['k'], c['i'], c['f'])):
        if not any(abs(o['s'] - c['s']) <= 1 and abs(o['k'] - c['k']) <= 1 for o in ones):
            ones.append(c)
    return sorted(ones, key=lambda c: (-tier(c['k']), c['x'], -c['k'], c['i'], c['f']))


def step(secs):
    """Which marks of the station's clock a recording can start on (tools/blocks.py step_for): 0 the quarter hours, 1 the
    half hours, 2 the hours, 3 for one of over an hour."""
    return sum(secs > most for most in CLOCK)


def whole(cs, slot):
    """Those of a broadcast's copies that have all of it, by number: nine tenths as long, or more, as the longest that its slot
    has room for (copies.slotted), and none longer than that, unless they all are. Some have the commercials cut out, as the
    armed forces' do, or the songs; and some have another program on their ends. One that its uploader filled out to a round
    length ("filled": Lum and Abner's set at 128 kb/s, at 12:30 or 14:45) doesn't say how long the rest should be."""
    fits = [c['s'] for c in cs if c['s'] <= copies.OVER * slot and not c.get('filled')]
    return [n for n, c in enumerate(cs) if not fits or 0.9 * min(max(fits), slot - 30) <= c['s'] <= copies.OVER * slot]


def worth(ones, slot):
    """The files of a broadcast worth listening to: of the whole ones, the best three there are by bit rate, and the best of
    the next bit rates down; if those all run a little past what the clock lets start on a half hour (a quarter hour, an
    hour), the best of those that don't; and the best of the shorter ones, if its bit rate keeps more of the sound."""
    full = whole(ones, slot)
    by, cut = [ones[n] for n in full], [c for n, c in enumerate(ones) if n not in full and c['s'] <= copies.OVER * slot]
    best = [c for c in by if tier(c['k']) == tier(by[0]['k'])]
    out = best[:3] + [c for c in by if tier(c['k']) < tier(by[0]['k'])][:1]
    most = max(c['s'] for c in out)
    fits = [c for c in by if step(c['s']) < step(most) and c['s'] >= min(most, slot) - SPARE]
    out = out if any(c in out for c in fits) else out + fits[:1]
    return out + [c for c in cut[:1] if tier(c['k']) > tier(by[0]['k'])]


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


def hurt(m):
    """What a copy loses of its score() for the faults that measuring it from end to end finds (tools/loudness_survey.js) and
    a stretch here and there misses. Damaged spots, which play as bursts of noise: they show as a peak further over full
    scale than a recording's own sound goes, and cost 6 at 6 decibels over and 20 at 34. A file whose format changes partway,
    which players and the meter lose hold of: its loudness comes out below the middle level of its talk. And one that breaks
    off a tenth or more before the length its uploader's item gives."""
    if m.get('error') or m.get('prog') is None:
        return 0
    return (min(20, 3 + m['TP'] / 2) if m['TP'] >= 6 else 0) + 10 * (m['I'] < m['prog'] - 5) + 10 * (m['dur'] < 0.9 * m['d'])


def faults():
    """What hurt() takes off each copy that has been measured from end to end and found with something wrong, {(its item, its
    file): how much}. The measuring's records are the catalog's, and stay when another copy goes on the air."""
    with open(MEASURED, encoding='utf-8') as f:
        return {(m['id'], m['f']): off for m in json.load(f)['files'] if (off := hurt(m))}


def score(c, q):
    """How good a copy is: how far its voices stand above the quiet between them, in decibels, and a few more for each kHz
    of their sound that's left and for a bit rate that keeps it, less for distortion: 6 by three samples in a thousand, and
    up to 8 more by forty, where every loud word is harsh; and less for what the measuring of the whole of it found, if it's
    been done (hurt())."""
    return min(q['voice'] - q['floor'], 45) + 2 * min(q['top'], 8) + 2 * tier(c['k']) - min(6, 2 * q['clip']) - min(8, max(0, q['clip'] - 3) / 5) - q.get('hurt', 0)


def choose(cs, qs, slot):
    """The number of the copy to keep, of a broadcast in a slot that long: the best by score(), of the whole ones (whole) and
    of any others that sound far better (CUT); a set's before an item of its own that's hardly better, so the Archive is
    asked for fewer. But where that one runs a little past what the clock lets start on a half hour (or a quarter hour, or an
    hour) and another that sounds nearly as good doesn't, that other: a show of 30 minutes and 5 seconds can't go on at
    9:30, and leaves half an hour to fill. One of 31 minutes is a tape that runs slow, or has something on its ends, so the
    other needn't be as long, only nearly as long as the slot. None if none could be measured."""
    ok = [n for n, q in enumerate(qs) if q]
    if full := [n for n in whole(cs, slot) if qs[n]]:
        most = max(score(cs[n], qs[n]) for n in full)
        ok = [n for n in ok if n in full or cs[n]['s'] <= copies.OVER * slot and score(cs[n], qs[n]) >= most + CUT]
    if not ok:
        return None
    # a burst of noise is over in a moment, and a low bit rate's warble never is: damage alone is no reason to go to one
    if any(qs[n].get('hurt') for n in ok) and tier(cs[max(ok, key=lambda n: score(cs[n], {**qs[n], 'hurt': 0}))]['k']) >= 0:
        ok = [n for n in ok if tier(cs[n]['k']) >= 0]

    def best(ns):
        top = max(score(cs[n], qs[n]) for n in ns)
        return min((n for n in ns if score(cs[n], qs[n]) >= top - 1.5), key=lambda n: (cs[n]['x'], -score(cs[n], qs[n])))
    first = best(ok)
    fits = [n for n in ok if step(cs[n]['s']) < step(cs[first]['s']) and cs[n]['s'] >= min(cs[first]['s'], slot) - SPARE and score(cs[n], qs[n]) >= score(cs[first], qs[first]) - 4]
    return best(fits) if fits else first


def order(cs, qs, slot):
    """The copies to hear, by their numbers: the one to keep, then the rest, whole ones first and the best first."""
    first, full = choose(cs, qs, slot), whole(cs, slot)
    return [] if first is None else [first] + sorted((n for n, q in enumerate(qs) if q and n != first), key=lambda n: (n not in full, -score(cs[n], qs[n])))


def numbers(row):
    """A saved row's copies as choose() takes them: their bit rates and whose they are, and what was measured of each."""
    return ([{'i': c[0], 'f': c[1], 's': c[2], 'k': c[3], 'x': bool(copies.INDEX.match(c[0]))} for c in row['c']],
            [dict(zip(('voice', 'floor', 'top', 'clip'), c[4:], strict=True)) if len(c) > 4 else None for c in row['c']])


def when(b):
    """How a broadcast goes in a row, after its series: its date, or its number, or neither."""
    return b['d'] or (f"#{b['n']}" if b['n'] else '')


def place(b):
    """Which broadcast a row is of, however its title is put: its series, and its date or number, or its title if it has neither."""
    return b[0], b[1] or b[2]


def before():
    """What earlier runs found of each copy, {(its item, its file): {'q': what was measured, or None if it wouldn't open, 'h':
    what was heard of it, if it was, 't': when}}, and each share's own rows. It goes by the copy and not by the broadcast it
    was under, for copies are put under other dates as their mistakes come to light, and needn't be heard again for that.
    Those that have been measured from end to end carry what that takes off their score (hurt())."""
    known, own = {}, {}
    for p in sorted(glob.glob(os.path.join(LIBRARY, 'comedyheard_*.json.gz'))):
        with gzip.open(p, 'rt', encoding='utf-8') as f:
            rows = json.load(f)['heard']
        own[int(re.search(r'_(\d+)\.', os.path.basename(p))[1])] = rows
        for r in rows:
            said = {h['n']: {**h, 'later': any(map(MODERN.search, h['modern']))} for h in r.get('heard', [])}  # by the words that count now
            for n, (c, q) in enumerate(zip(*numbers(r), strict=True)):
                was, new = known.get((c['i'], c['f'])), {'q': q, 'h': said.get(n), 't': r.get('t', 0)}
                if was:  # the later of two, less what it has nothing of and the other does
                    late, early = (new, was) if new['t'] >= was['t'] else (was, new)
                    new = {k: late[k] or early[k] for k in late}
                known[c['i'], c['f']] = new
    for at, off in faults().items():
        if (x := known.get(at)) and x['q']:
            x['q'] = {**x['q'], 'hurt': off}
    return known, own


def found(b, known):
    """What earlier runs found of a broadcast's copies: those they tried, what was measured of each, and what was heard of
    those heard, each with its number in the first."""
    cs = [c for c in b['c'] if (c['i'], c['f']) in known]
    its = [known[c['i'], c['f']] for c in cs]
    return cs, [x['q'] for x in its], [{**x['h'], 'n': n} for n, x in enumerate(its) if x['h']]


def twice(name, cfg, bs, known):
    """The broadcasts of a series, of those heard, to hear every copy of: those whose recording another date has too
    (alike.py), those on the dates that collectors have found mistaken for one another (series.json's "wrong"), those named
    there for some other doubt ("hear"), and those that somebody of our own day introduces on every copy heard so far."""
    heard, out = [], {(name, d) for d in [*cfg.get('hear', []), *(d for was, right in cfg.get('wrong', {}).items() for d in (was, *right))]}
    for b in bs:
        at, hs = place([name, when(b), b['t']]), found(b, known)[2]
        heard += [(at, h['sketch']) for h in hs]
        if hs and not any(fit(h)[1] for h in hs):
            out.add(at)
    having, apart = defaultdict(set), {((name, a), (name, b)) for a, b in cfg.get('again', [])}
    for (at, _), group in zip(heard, alike.groups(heard, apart=apart), strict=True):
        having[group].add(at)
    return out | {at for ats in having.values() if len(ats) > 1 for at in ats}


def measured_before(c, cs, known, off):
    """A copy, or another upload of the same file that an earlier run has measured, if this one hasn't been: not one that's
    damaged (off, from faults()), where this one is sound."""
    return next((o for o in [c, *cs] if known.get((o['i'], o['f']), {}).get('q') and abs(o['s'] - c['s']) <= 1 and abs(o['k'] - c['k']) <= 1
                 and off.get((o['i'], o['f']), 0) <= off.get((c['i'], c['f']), 0)), c)


def fit(h):
    """Whether a copy, as heard, names its series, and whether nobody of our own day introduces it."""
    return h['says'] > 0, not h['later']


def wanted(known, only=()):
    """Every broadcast of the series (series.json) with something left to hear, its copies to listen to, and what's known of
    each already (its numbers, and what was heard)."""
    items, off, out = copies.found(), faults(), []
    for name, cfg in copies.series().items():
        bs = copies.kept(name, cfg, items) if not only or name in only else []
        again = twice(name, cfg, bs, known)
        for b in bs:
            what = [name, when(b), b['t']]
            every, ones = place(what) in again, files(b['c'], off)
            for some in (ones[:EVERY] if every else worth(ones, b['slot']), ones[:EVERY]):
                cs = list({(c['i'], c['f']): c for c in (measured_before(c, b['c'], known, off) for c in some)}.values())
                old = [known.get((c['i'], c['f'])) for c in cs]
                best = old[choose(cs, [x['q'] for x in old], b['slot'])] if all(old) and any(x['q'] for x in old) else None
                if not best or best['q']['clip'] < HARSH and 'hurt' not in best['q']:  # where even the best is that distorted, or damaged, look at every other one
                    break
            if best and (all(x['h'] for x in old if x['q']) if every else best['h']):  # one that hasn't opened yet is tried again
                continue
            out.append({'b': what, 'slot': b['slot'], 'c': cs, 'every': every, 'was': [(x['q'], x['h']) if x else (None, None) for x in old]})
    return out


def main():
    part, parts = int(sys.argv[1]), int(sys.argv[2])
    whole = []
    if part == 20:  # for one run (28 Dec 2026): the copies named in whole.json, measured from end to end, four at a time
        import subprocess
        runs = [subprocess.Popen(['node', 'tools/loudness_survey.js', 'measure', os.path.join(HERE, 'whole.json'), f'/tmp/whole-{n}.json', '--shard', f'{n}/4'], cwd=os.path.dirname(os.path.dirname(HERE))) for n in range(4)]
        print('ended with', [r.wait() for r in runs], flush=True)
        whole = [x for n in range(4) if os.path.exists(f'/tmp/whole-{n}.json') for x in json.load(open(f'/tmp/whole-{n}.json', encoding='utf-8'))['files']]
    import listen
    known, own = before()
    rows = wanted(known, sys.argv[3:])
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
        qs = [q or measured(c) for c, (q, _) in zip(w['c'], w['was'], strict=True)]
        ns = order(w['c'], qs, w['slot'])
        return w, qs, ns, opening(w['c'][ns[0]]) if ns and not w['was'][ns[0]][1] else None

    def words(w, qs, ns, x):
        """Hears a broadcast: its row, with what was heard of each of its copies up to the first that names its series and
        that nobody of our own day introduces, or of all of them; and which is the best."""
        row = {'b': w['b'], 't': int(time.time()), 'c': [[c['i'], c['f'], c['s'], c['k'], *([q['voice'], q['floor'], q['top'], q['clip']] if q else [])] for c, q in zip(w['c'], qs, strict=True)], 'n': ns[0] if ns else None, 'heard': []}
        print(f"\n## {' | '.join(w['b'])}{' | every copy' if w['every'] else ''}", flush=True)
        for k, (c, q) in enumerate(zip(w['c'], qs, strict=True)):
            print(f"{'->' if k == row['n'] else '  '} {c['k']:3d} kb/s {c['s'] / 60:4.1f} min " + (f"clean {q['voice'] - q['floor']:4.1f} (voice {q['voice']}, floor {q['floor']}) top {q['top']} kHz clip {q['clip']} score {score(c, q):.1f}" if q else 'not measured')
                  + f" {c['i']}/{c['f']}")
        says = re.compile(sets[w['b'][0]]['says'], re.I)
        for k in ns:
            h = w['was'][k][1]
            if not h:
                x = x if k == ns[0] else opening(w['c'][k])
                if not x:
                    continue
                opens, middle = (listen.blot(ears.hear(y)[0]) for y in x)
                later, year = ({m.lower() for m in rx.findall(opens)} for rx in (MODERN, YEAR))
                print(f"COPY {w['c'][k]['i']}/{w['c'][k]['f']}\nOPENS {' '.join(opens.split()[:150])}\nMIDDLE {' '.join(middle.split()[:100])}", flush=True)
                h = {'says': len(says.findall(opens + ' ' + middle)), 'words': [len(opens.split()), len(middle.split())], 'later': bool(later), 'modern': sorted(later | year), 'sketch': [alike.sketch(opens), alike.sketch(middle)]}
            row['heard'].append({**h, 'n': k})
            if all(fit(h)) and not w['every']:
                break
        if row['heard']:
            row['n'] = max(row['heard'], key=fit)['n']  # the first of the best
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
            for r in ready:
                try:
                    done.append(words(*r.result()))
                except Exception as e:  # noqa: BLE001  (one broadcast mustn't lose the hours before it: it's left for the next run)
                    print(f'FAILED {type(e).__name__}: {str(e)[:300]}', flush=True)
    again = {(c[0], c[1]) for r in done for c in r['c']}
    with gzip.open(os.path.join(LIBRARY, f'comedyheard_{part}.json.gz'), 'wt', encoding='utf-8') as f:
        json.dump({'heard': [r for r in own.get(part, []) if not all((c[0], c[1]) in again for c in r['c'])] + done, 'whole': whole}, f, separators=(',', ':'), ensure_ascii=False)
    print(f'\n{len(done)} heard in {(time.time() - t0) / 60:.0f} minutes', flush=True)


if __name__ == '__main__':
    main()
