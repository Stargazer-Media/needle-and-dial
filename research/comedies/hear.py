#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Which copy of each comedy's broadcast sounds best, and whether it is that broadcast; with --classics, of each of the
series the other old-time radio stations lacked (research/classics/series.json); with --older, of those that the stations'
first 110 series lack, with the shows on the air that may be the same recordings heard beside them (lacking.py).

copies.py puts every copy of a broadcast together; most have three or four. The owner's rule for one recording posted many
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
title), the next best copy is heard, and taken if it's better there. And of one that runs well past all the others its last
minute is heard too, for the log: what's on its end may be the next program, or a collector's word about it.

Two shows of 30 minutes and 5 seconds don't fit an hour, so where the best copy runs a little past the station's clock the
silence at its ends, which the station cuts, is measured, and if it still does, a copy that doesn't may be kept instead
(choose()).

    python3 research/comedies/hear.py 2 16     # the second of sixteen shares (library-survey.yml's comedyheard_ parts, and classicheard_ with --classics)

It's run twice. An upload is often under the wrong date, so once every broadcast has been heard, the second run hears every
copy there is of those whose recording turned up under another date too, and of those on the dates that collectors have
listed as mistaken for one another: most of the copies under a date have the right one, and pick.py goes by them. It hears
every copy, too, of those that somebody of our own day introduces on all the ones heard so far. After that a run finds
nothing left to hear, unless a broadcast's copies have changed, or the rule has and picks one that hasn't been heard.

The words go to the run's log and nowhere else, as KOTW's do (research/kotw/listen.py); what's saved, in
research/library/comedyheard_N.json.gz (classicheard_N), is the numbers. Runs on GitHub's servers, which can reach the Archive. Needs ffmpeg
and requirements/listen.txt.
"""
import bisect
import functools
import glob
import gzip
import json
import math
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
PIECE, AT_ONCE = 30, 16  # seconds the recognizer takes in at a time, and how many such pieces side by side
EVERY = 8  # the most copies heard of a broadcast whose recording is another date's too
HOURS = 4.6  # how long a share may run
# A later station's, collector's or podcast's introduction, by words that the programs themselves don't use: "it brings back
# memories", a bill collector, a sponsor's golden years and a contest's "not later than midnight, November 8th, 1948" were
# theirs. And a year said with its century, which one often gives, but so does the government's own announcement about canning
# in 1945: enough to look at, not to pass a copy over.
DATE = r"(?:january|february|march|april|may|june|july|august|september|october|november|december) \d{1,2}(?:st|nd|rd|th)?,? 19[345]\d"
MODERN = re.compile(r"\b(?:podcasts?|web ?site|dot com|\w+\.com|www|internet|old[- ]time radio|radio classics|classic radio|vintage radio|when radio was|golden (?:age|days)|days of radio|yesteryear|"
                    r"radio's (?:best|past|greatest|golden)|best of (?:old |the )?radio|cassettes?|re-?broadcasts?|radio nostalgia|nostalgia (?:radio|theat|hour)\w*|archives?|mp3|compact disc|public radio|"
                    r"brings? (?:you )?back (?:the )?(?:best|great|golden|good old|classic)|made possible|originally (?:aired|broadcast|heard)|first aired|"
                    r"(?:program|episode|show|broadcast) (?:was|is|comes) from (?:19|the)|radio (?:america|rides again)|archie bunker|van cr[iy]s\w*|metacom|mountain dew|drama hour|"
                    r"(?:the )?(?:19|nineteen[- ])(?:[3-8]0s|thirties|forties|fifties|sixties|seventies|eighties)|mid[- ]?(?:19)?(?:thirties|forties|fifties)|"
                    r"the (?:70s|seventies)|i'm (?:stan fr\w+|art fleming|chuck schaden|john dunning|carl amari|greg bell)|(?:from|dated?|aired|broadcast|heard)(?: on)?(?: [a-z]+day,?)? " + DATE + r")\b", re.I)
YEAR = re.compile(r"\b(?:(?:from|of|in|on|dated?) (?:[a-z]+ \d+(?:st|nd|rd|th)?,? |[a-z]+,? (?:of )?)?19[2-6]\d|nineteen (?:twenty|thirty|forty|fifty)[a-z -]*)\b", re.I)


CLOCK = (890, 1790, 3590)  # seconds: the longest recording that can start on a quarter hour, a half hour and an hour
CUT = 12  # by how much of score() a copy with a part of the broadcast cut out must sound better than the whole ones to be kept
SPARE = 75  # seconds a copy may be shorter than another, or than the show's slot, and still have the whole show: a tape's ends, or its speed
HARSH = 5  # samples in a thousand at full scale: louder than the recording can hold, so its loud words are distorted
GIVE = 4  # how much less clean (score()) a copy that fits the clock may be than a better one that doesn't
HUSH = 200  # seconds past one of CLOCK's, at most, that a copy may be brought back from by the silence at its ends
END = 60  # seconds heard of the end of a copy that runs well past its broadcast's others, or short of its slot (SHORT)
SHORT = 5 / 6  # of its slot: a half hour's show under 25 minutes is one that a rebroadcast had cut, with its ending, or one that breaks off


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


def airs(c, q):
    """How long a copy runs on the air: its own length, less the silence at its ends where that's been measured (hushed())."""
    return (q or {}).get('airs', c['s'])


def whole(cs, slot, qs=None):
    """Those of a broadcast's copies that have all of it, by number: nine tenths as long, or more, as the longest that its slot
    has room for (copies.slotted), and none longer than that, unless they all are. Some have the commercials cut out, as the
    armed forces' do, or the songs; and some have another program on their ends. One that its uploader filled out to a round
    length ("filled": Lum and Abner's set at 128 kb/s, at 12:30 or 14:45) doesn't say how long the rest should be; and one with
    silence on its ends is as long as it runs on the air, where that's known (qs)."""
    air = [airs(c, q) for c, q in zip(cs, qs or [None] * len(cs), strict=True)]
    fits = [secs for c, secs in zip(cs, air, strict=True) if secs <= copies.OVER * slot and not c.get('filled')]
    return [n for n, secs in enumerate(air) if not fits or 0.9 * min(max(fits), slot - 30) <= secs <= copies.OVER * slot]


def stands_in(secs, most, slot, clock=None):
    """Whether a copy may stand in for one that runs past a mark of the station's clock (most, the seconds of that one): it
    doesn't, and has the whole show still, being no more than SPARE shorter, or than the show's slot (one of 31 minutes is a
    tape that runs slow, or has something on its ends); or, by series.json's "clock", that much of its length ("quarter" for
    one of a quarter hour, "half" for a longer one): a serial's chapter whose commercials are cut is whole too, and four of
    them make an hour."""
    least = (clock or {}).get('quarter' if most < 1200 else 'half')
    return step(secs) < step(most) and secs >= (most * least if least else min(most, slot) - SPARE)


def worth(ones, slot, clock=None):
    """The files of a broadcast worth listening to: of the whole ones, the best three there are by bit rate, and the best of
    the next bit rates down; if those all run a little past what the clock lets start on a half hour (a quarter hour, an
    hour), the best of those that don't (stands_in()), for choose() to weigh; and the best of the shorter ones, if its bit
    rate keeps more of the sound."""
    full = whole(ones, slot)
    by, cut = [ones[n] for n in full], [c for n, c in enumerate(ones) if n not in full and c['s'] <= copies.OVER * slot]
    best = [c for c in by if tier(c['k']) == tier(by[0]['k'])]
    out = best[:3] + [c for c in by if tier(c['k']) < tier(by[0]['k'])][:1]
    most = max(c['s'] for c in out)
    fits = [c for c in (ones if clock else by) if stands_in(c['s'], most, slot, clock)]
    out = out if any(c in out for c in fits) else out + fits[:1]
    return out + [c for c in cut[:1] if tier(c['k']) > tier(by[0]['k']) and c not in out]


def stretch(ident, name, start, secs, rate, through=()):
    """A stretch of a recording as mono samples, asked of the Archive for that stretch alone (through: ffmpeg's filter)."""
    import listen
    import numpy as np
    for pause in (5, 20, 60, 0):
        r = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-user_agent', listen.UA, '-ss', f'{start:.1f}', '-t', str(secs), '-i', listen.archive.download_url(ident, name),
                            *through, '-ac', '1', '-ar', str(rate), '-f', 's16le', '-'], capture_output=True, timeout=300)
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
    off, a tenth or more before the length its uploader's item gives and a twentieth before the end of its slot. That length
    may be wrong itself, twice the show's or a guess: the file's size then makes it shorter."""
    if m.get('error') or m.get('prog') is None:
        return 0
    given, slot = min(m['d'], m['bytes'] / 125 / m['kbps']), min(copies.SLOTS, key=lambda s: abs(s - m['d']))
    short = m['dur'] < 0.9 * given and m['dur'] < 0.95 * slot
    return (min(20, 3 + m['TP'] / 2) if m['TP'] >= 6 else 0) + 10 * (m['I'] < m['prog'] - 5) + 10 * short


LOUD = 1.5  # of a copy's score(): the most that being recorded too loud, with nothing broken, takes off it


def spoiled(w):
    """What a copy loses of its score() for the noise that reading it from end to end found (damage.py), which goes before
    what hurt() makes of its highest peak. A file with broken spots, where the decoder found one part after another that made
    no sense: 10, and 1 for every ten of those, to 20 (a sound file has up to four, at its start or its end). A burst of noise
    10 decibels past full scale or more, however few, by how far, to 20. A recording that only runs past full scale where it's
    loudest, with nothing broken, was made at the top of the scale, and a low bit rate overshoots it: that's hardly heard, and
    costs 1 for every three seconds of it, to LOUD, which only settles a tie."""
    torn = 10 + min(10, w['broken'] / 10) if w['broken'] > 4 else 0
    burst = min(20, 3 + w['peak'] / 2) if w['bursts'] and w['peak'] >= 10 else 0
    return max(torn, burst, min(LOUD, w['noise'] / 3))


@functools.cache
def records():
    """The records of the files that have been measured from end to end, all but those that failed. They're the catalog's, and
    stay when another copy goes on the air."""
    with open(MEASURED, encoding='utf-8') as f:
        return [m for m in json.load(f)['files'] if not m.get('error')]


def faults():
    """What's taken off each copy that has been measured from end to end and found with something wrong, {(its item, its
    file): how much}: by hurt(), and for its noise by spoiled() where damage.py has read it."""
    whole = {(m['id'], m['f']): m for m in records()}
    off = {at: hurt(m) for at, m in whole.items()}
    for p in glob.glob(os.path.join(LIBRARY, 'damage_*.json.gz')):
        with gzip.open(p, 'rt', encoding='utf-8') as f:
            for i, name, _secs, _rate, w in (c for x in json.load(f)['shows'] for c in x['c']):
                if 'failed' not in w:
                    off[i, name] = spoiled(w) + (hurt({**whole[i, name], 'TP': 0}) if (i, name) in whole else 10 * w['format'])
    return {at: much for at, much in off.items() if much}


def lengths():
    """How long a copy runs on the air, {(its item, its file): seconds}, where measuring it from end to end found it over half
    a minute shorter than its page says. A page guesses the length of a file whose bit rate varies: a set of Challenge of the
    Yukon's at about 60 kb/s has half hours down as 31 to 36 minutes, too long for their slot. Not of a damaged copy, which
    may lack a piece."""
    return {(m['id'], m['f']): math.ceil(m['dur'] - max(0, (m.get('lead_silent') or 0) - 0.3) - max(0, (m.get('tail_silent') or 0) - 0.3))
            for m in records() if m.get('dur') and m['dur'] < m['d'] - 30 and not hurt(m)}


def silent(x, rate):
    """The seconds of silence a sound opens with, by the rule the station cuts it by (tools/loudness_survey.js): tenths of a
    second under -50 dBFS, up to the first of three in five that aren't."""
    import numpy as np
    tenth = rate // 10
    b = x[:len(x) // tenth * tenth].reshape(-1, tenth)
    on = 10 * np.log10(np.mean(b ** 2, axis=1) + 1e-12) > -50
    return next((n for n in range(len(on)) if on[n] and on[n:n + 5].sum() >= 3), len(on)) / 10


def spoken(ears, stretches, rate):
    """What's said in a few stretches of a recording, each as its words with the second they start at: heard all at once, in
    pieces as long as the recognizer takes in, which takes half as long as one after another."""
    import numpy as np
    begins, pieces, now = [], [], 0
    for x in stretches:
        begins.append(now)
        secs = len(x) / rate
        pieces += [{'start': now + t, 'end': now + min(t + PIECE, secs)} for t in range(0, math.ceil(secs), PIECE)]
        now += secs
    out = [[] for _ in stretches]
    for s in ears.transcribe(np.concatenate(stretches), language='en', beam_size=1, word_timestamps=True, clip_timestamps=pieces, batch_size=min(len(pieces), AT_ONCE))[0]:
        for w in s.words or ():
            n = bisect.bisect(begins, w.start + 0.01) - 1
            out[n].append((w.start - begins[n], w.word))
    return out


def tail(c, secs, rate):
    """The last seconds of a copy, to its very end, backwards: its silence comes first."""
    return stretch(c['i'], c['f'], max(0, c['s'] - secs), secs + 30, rate, ('-af', 'highpass=f=20:poles=2'))[::-1]


def overrun(c, b):
    """The seconds a copy runs past every other file of its broadcast, or 0 if it doesn't or there's no other."""
    return max(0, c['s'] - max((o['s'] for o in b['c'] if abs(o['s'] - c['s']) > 1), default=c['s']))


def looked(c, b, clock=None):
    """How many seconds of a copy's ends to look for silence in: as many as could bring it back under a mark of the clock,
    where another copy could stand in for it, or as many as it runs past all the others, and a few more; none, where silence
    makes no difference."""
    over = overrun(c, b)
    past = next((c['s'] - most for most in CLOCK if most < c['s'] <= most + HUSH), 0) if any(stands_in(o['s'], c['s'], b['slot'], clock) for o in b['c']) else 0
    secs = max(past, over if over > SPARE else 0)
    return secs + 10 if secs else 0


def hushed(c, q, secs):
    """What was measured of a copy, with how long it runs on the air (airs()), if silence is to be looked for in so many
    seconds of its ends and hasn't been."""
    if not q or 'airs' in q or not secs:
        return q
    try:
        import listen
        start = silent(stretch(c['i'], c['f'], 0, secs, listen.SR, ('-af', 'highpass=f=20:poles=2')), listen.SR)
        return {**q, 'airs': math.ceil(c['s'] - max(0, start - 0.3) - max(0, silent(tail(c, secs, listen.SR), listen.SR) - 0.3))}
    except Exception as e:  # noqa: BLE001  (its own length will do)
        print(f"FAILED at the ends of {c['i']}/{c['f']}: {type(e).__name__}: {str(e)[:160]}", flush=True)
        return q


def score(c, q):
    """How good a copy is: how far its voices stand above the quiet between them, in decibels, and a few more for each kHz
    of their sound that's left and for a bit rate that keeps it, less for distortion: 6 by three samples in a thousand, and
    up to 8 more by forty, where every loud word is harsh; and less for what the measuring of the whole of it found, if it's
    been done (hurt())."""
    return min(q['voice'] - q['floor'], 45) + 2 * min(q['top'], 8) + 2 * tier(c['k']) - min(6, 2 * q['clip']) - min(8, max(0, q['clip'] - 3) / 5) - q.get('hurt', 0)


def choose(cs, qs, slot, clock=None):
    """The number of the copy to keep, of a broadcast in a slot that long: the best by score(), of the whole ones (whole) and
    of any others that sound far better (CUT); a sound one before a damaged one that's hardly better, and a set's before an
    item of its own that is, so the Archive is asked for fewer. But where that one runs a little past what the clock lets start on a half hour (or a quarter hour, or an
    hour) and another that sounds nearly as good can stand in for it (stands_in()), that other: a show of 30 minutes and 5
    seconds can't go on at 9:30, and leaves half an hour to fill. How nearly is GIVE, or series.json's "clock", {"give"}.
    None if none could be measured."""
    known = [n for n, q in enumerate(qs) if q]
    ok, full = known, [n for n in whole(cs, slot, qs) if qs[n]]
    if full:
        most = max(score(cs[n], qs[n]) for n in full)
        ok = [n for n in known if n in full or airs(cs[n], qs[n]) <= copies.OVER * slot and score(cs[n], qs[n]) >= most + CUT]
    if not ok:
        return None
    # a burst of noise is over in a moment, and a low bit rate's warble never is: damage alone is no reason to go to one
    if any(qs[n].get('hurt') for n in ok) and tier(cs[max(ok, key=lambda n: score(cs[n], {**qs[n], 'hurt': 0}))]['k']) >= 0:
        ok, known = ([n for n in ns if tier(cs[n]['k']) >= 0] for ns in (ok, known))
    air, give = [airs(c, q) for c, q in zip(cs, qs, strict=True)], (clock or {}).get('give', GIVE)

    def best(ns):
        top = max(score(cs[n], qs[n]) for n in ns)
        return min((n for n in ns if score(cs[n], qs[n]) >= top - 1.5), key=lambda n: (qs[n].get('hurt', 0) > LOUD, cs[n]['x'], -score(cs[n], qs[n])))
    first = best(ok)
    fits = [n for n in known if stands_in(air[n], air[first], slot, clock) and score(cs[n], qs[n]) >= score(cs[first], qs[first]) - give]
    return best(fits) if fits else first


def order(cs, qs, slot, clock=None):
    """The copies to hear, by their numbers: the one to keep, then the rest, whole ones first and the best first."""
    first, full = choose(cs, qs, slot, clock), whole(cs, slot, qs)
    return [] if first is None else [first] + sorted((n for n, q in enumerate(qs) if q and n != first), key=lambda n: (n not in full, -score(cs[n], qs[n])))


def numbers(row):
    """A saved row's copies as choose() takes them: their bit rates and whose they are, and what was measured of each."""
    return ([{'i': c[0], 'f': c[1], 's': c[2], 'k': c[3], 'x': bool(copies.INDEX.match(c[0]))} for c in row['c']],
            [dict(zip(('voice', 'floor', 'top', 'clip', 'airs'), c[4:], strict=False)) if len(c) > 4 else None for c in row['c']])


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
    Those that have been measured from end to end carry what that takes off their score (hurt()), and their true length where
    the page's is far off (lengths())."""
    known, own = {}, {}
    for p in sorted(glob.glob(os.path.join(LIBRARY, copies.STEM + 'heard_*.json.gz'))):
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
    if copies.WHICH == 'older':  # the shows on the air were measured already, most of them, beside their other copies
        import clearer  # which reads this file's functions itself
        for at, q in clearer.before()[0].items():
            known.setdefault(at, {'q': q, 'h': None, 't': 0})
    for what, found_so in (('hurt', faults()), ('airs', lengths())):
        for at, n in found_so.items():
            if (x := known.get(at)) and x['q']:
                x['q'] = {**x['q'], what: n}
    return known, own


def found(b, known):
    """What earlier runs found of a broadcast's copies: those they tried, what was measured of each, and what was heard of
    those heard, each with its number in the first."""
    cs = [c for c in b['c'] if (c['i'], c['f']) in known]
    its = [known[c['i'], c['f']] for c in cs]
    return cs, [x['q'] for x in its], [{**x['h'], 'n': n} for n, x in enumerate(its) if x['h']]


def doubted(cfg):
    """The dates (or the titles of those with none) that series.json has a doubt of: those that collectors have found mistaken
    for one another (wrong), and those named there for some other (hear)."""
    return {*cfg.get('hear', []), *(d for was, right in cfg.get('wrong', {}).items() for d in (was, *right))}


def twice(name, cfg, bs, known):
    """The broadcasts of a series, of those heard, to hear every copy of: those whose recording another date has too
    (alike.py), those that series.json has a doubt of (doubted()), and those that somebody of our own day introduces on every
    copy heard so far."""
    heard, out = [], {(name, d) for d in doubted(cfg)}
    for b in bs:
        at, hs = place([name, when(b), b['t']]), found(b, known)[2]
        heard += [(at, h['sketch'], h.get('at')) for h in hs]
        if hs and not any(fit(h)[1] for h in hs):
            out.add(at)
    having, apart = defaultdict(set), {((name, a), (name, b)) for a, b in cfg.get('again', [])}
    for (at, *_), group in zip(heard, alike.groups(heard, apart=apart), strict=True):
        having[group].add(at)
    return out | {at for ats in having.values() if len(ats) > 1 for at in ats}


def measured_before(c, cs, known, off):
    """A copy, or another upload of the same file that an earlier run has measured, if this one hasn't been: not one that's
    damaged (off, from faults()), where this one is sound."""
    return next((o for o in [c, *cs] if known.get((o['i'], o['f']), {}).get('q') and abs(o['s'] - c['s']) <= 1 and abs(o['k'] - c['k']) <= 1
                 and off.get((o['i'], o['f']), 0) <= off.get((c['i'], c['f']), 0)), c)


def trailing(c, q, h, over, short=False):
    """Whether the end of a copy is still to be heard: it runs well past the broadcast's others, and not by its silence alone,
    or it's well short of its slot, and may break off (short: lacking.py says so)."""
    return 'ends' not in h and (short or over - (c['s'] - airs(c, q)) > SPARE)


def fit(h):
    """Whether a copy, as heard, names its series, and whether nobody of our own day introduces it."""
    return h['says'] > 0, not h['later']


def wanted(known, only=()):
    """Every broadcast of the series (series.json) with something left to hear, its copies to listen to, and what's known of
    each already (its numbers, and what was heard)."""
    kept, items, off, out = copies.kept, copies.found(), faults(), []
    if copies.WHICH == 'older':
        import lacking  # which reads this file's functions itself
        kept = lacking.kept
    for name, cfg in copies.series().items():
        bs = kept(name, cfg, items) if not only or name in only else []
        again = twice(name, cfg, bs, known)
        for b in bs:
            what = [name, when(b), b['t']]
            every, ones, slot, clock = place(what) in again, files(b['c'], off), b['slot'], cfg.get('clock')
            for some in (ones[:EVERY] if every else worth(ones, slot, clock), ones[:EVERY]):
                cs = list({(c['i'], c['f']): c for c in (measured_before(c, b['c'], known, off) for c in some)}.values())
                old = [known.get((c['i'], c['f'])) for c in cs]
                qs = [x and x['q'] for x in old]
                best = choose(cs, qs, slot, clock) if all(old) else None  # one that hasn't opened yet is tried again
                if best is None or (qs[best]['clip'] < HARSH and 'hurt' not in qs[best]):  # where even the best is that distorted, or damaged, look at every other one
                    break
            over, look, short = [overrun(c, b) for c in cs], [looked(c, b, clock) for c in cs], b.get('short', False)
            if best is not None:
                ns = [n for n, q in enumerate(qs) if q] if every else [best]
                if all(old[n]['h'] and not trailing(cs[n], qs[n], old[n]['h'], over[n], short) for n in ns) and not any(q and secs and 'airs' not in q for q, secs in zip(qs, look, strict=True)):
                    continue
            out.append({'b': what, 'first': b.get('first', 0), 'air': 'air' in b, 'slot': slot, 'c': cs, 'every': every, 'clock': clock, 'over': over, 'short': short, 'look': look, 'was': [(x['q'], x['h']) if x else (None, None) for x in old]})
    return sorted(out, key=lambda w: w['first'])  # what matters most, in case time runs out


def main():
    part, parts, *only = copies.asked()
    part, parts = int(part), int(parts)
    import listen
    from faster_whisper import BatchedInferencePipeline
    known, own = before()
    rows = wanted(known, only)
    mine = rows[(part - 1) % parts::parts]  # so a run may take the ninth to the twentieth, beside another's first eight
    sets, ears, t0, done = copies.series(), BatchedInferencePipeline(model=listen.Listener().model), time.time(), []
    print(f'share {part} of {parts}: {len(mine)} of {len(rows)} broadcasts, {sum(len(w["c"]) for w in mine)} copies', flush=True)

    def opening(c):
        """A copy's opening and middle, or None."""
        try:
            return [stretch(c['i'], c['f'], 0, OPENING, listen.SR), stretch(c['i'], c['f'], c['s'] * 0.5, MIDDLE, listen.SR)]
        except Exception as e:  # noqa: BLE001
            print(f"FAILED {c['i']}/{c['f']}: {type(e).__name__}: {str(e)[:160]}", flush=True)
            return None

    def closing(c, over):
        """The last minute of a copy that runs well past the others, less the silence after it, or None."""
        try:
            x = tail(c, over + END, listen.SR)
            return x[int(silent(x, listen.SR) * listen.SR):][:END * listen.SR][::-1].copy()
        except Exception as e:  # noqa: BLE001
            print(f"FAILED at the end of {c['i']}/{c['f']}: {type(e).__name__}: {str(e)[:160]}", flush=True)
            return None

    def fetched(w):
        """A broadcast's copies measured, the order to hear them in, and the first's opening and middle."""
        qs = [hushed(c, q or measured(c), secs) for c, (q, _), secs in zip(w['c'], w['was'], w['look'], strict=True)]
        ns = order(w['c'], qs, w['slot'], w['clock'])
        return w, qs, ns, opening(w['c'][ns[0]]) if ns and not w['was'][ns[0]][1] else None

    def words(w, qs, ns, x):
        """Hears a broadcast: its row, with what was heard of each of its copies up to the first that names its series and
        that nobody of our own day introduces, or of all of them; and which is the best."""
        row = {'b': w['b'], 't': int(time.time()), 'c': [[c['i'], c['f'], c['s'], c['k'], *([q[x] for x in ('voice', 'floor', 'top', 'clip', 'airs') if x in q] if q else [])] for c, q in zip(w['c'], qs, strict=True)], 'n': ns[0] if ns else None, 'heard': []}
        print(f"\n## {' | '.join(w['b'])}{' | on the air' if w['air'] else ' | every copy' if w['every'] else ''}", flush=True)
        for k, (c, q) in enumerate(zip(w['c'], qs, strict=True)):
            print(f"{'->' if k == row['n'] else '  '} {c['k']:3d} kb/s {c['s'] / 60:4.1f} min " + (f"clean {q['voice'] - q['floor']:4.1f} (voice {q['voice']}, floor {q['floor']}) top {q['top']} kHz clip {q['clip']} score {score(c, q):.1f}" + (f" airs {airs(c, q) / 60:.1f} min" if 'airs' in q else '') if q else 'not measured')
                  + f" {c['i']}/{c['f']}")
        says = re.compile(sets[w['b'][0]]['says'], re.I)
        for k in ns:
            h = w['was'][k][1]
            if not h:
                x = x if k == ns[0] else opening(w['c'][k])
                if not x:
                    continue
                said = spoken(ears, x, listen.SR)
                opens, middle = (listen.blot(' '.join(t.strip() for _, t in ws)) for ws in said)
                (first, at), (second, then) = map(alike.timed, said)
                later, year = ({m.lower() for m in rx.findall(opens)} for rx in (MODERN, YEAR))
                print(f"COPY {w['c'][k]['i']}/{w['c'][k]['f']}\nOPENS {' '.join(opens.split()[:150])}\nMIDDLE {' '.join(middle.split()[:100])}", flush=True)
                h = {'says': len(says.findall(opens + ' ' + middle)), 'words': [len(opens.split()), len(middle.split())], 'later': bool(later), 'modern': sorted(later | year), 'sketch': [first, second], 'at': [at, then]}
            if trailing(w['c'][k], qs[k], h, w['over'][k], w['short']) and (y := closing(w['c'][k], w['over'][k])) is not None:
                ends = listen.blot(' '.join(t.strip() for _, t in spoken(ears, [y], listen.SR)[0]))
                print(f"ENDS {w['c'][k]['i']}/{w['c'][k]['f']}, {w['c'][k]['s']} s, {w['over'][k]} past the others\n     {ends}", flush=True)
                h = {**h, 'ends': len(ends.split())}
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
    with gzip.open(os.path.join(LIBRARY, f'{copies.STEM}heard_{part}.json.gz'), 'wt', encoding='utf-8') as f:
        json.dump({'heard': [r for r in own.get(part, []) if not all((c[0], c[1]) in again for c in r['c'])] + done}, f, separators=(',', ':'), ensure_ascii=False)
    print(f'\n{len(done)} heard in {(time.time() - t0) / 60:.0f} minutes', flush=True)


if __name__ == '__main__':
    main()
