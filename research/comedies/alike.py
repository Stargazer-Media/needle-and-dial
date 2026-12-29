#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Which recordings are of one broadcast, by what's said in them.

Uploaders guess at dates, so one broadcast turns up under two of them, or four: about one date in twenty of the first 727
heard (28 Dec 2026). hear.py keeps a sketch() of the opening and of the middle of every recording it hears, numbers that
tell one program from another without its words, and groups() puts together the recordings whose openings and middles both
share what's rare in their series. What isn't rare is no sign: an announcer's opening is the same every week. Nor is one of
the two alone: a sponsor's message halfway through runs for weeks, and a script played again two years later opens with the
same words. Where the recognizer says when each word was spoken, those are told apart by their timing too (performed()):
two copies of a recording keep time with each other, whatever their tapes' speed, and two performances don't.
"""
import hashlib
import re
import statistics
from collections import Counter, defaultdict

NUMBERS = 40  # to a sketch
RARE = 6  # a number is rare if this many of its series' dates have it, or fewer
EACH, BOTH = 0.15, 0.5  # of the rare numbers: how many the opening must share and the middle too, and the two together
SPEED, DRIFT = 0.1, 0.5  # how much slower or faster one copy of a recording may run than another, and by how many seconds, in the middle, the
# times of its words may be off what that makes them: more, and it's another performance of the script
ALONE = 0.3  # or how many one of the two, of a pair there's another reason to think is one (groups' known)


def number(words):
    return int(hashlib.blake2b(' '.join(words).encode(), digest_size=3).hexdigest(), 16)


def fours(text):
    """What's said in a stretch, as a number for each four words in a row."""
    ws = re.findall(r"[a-z0-9']+", text.lower())
    return {number(ws[k:k + 4]) for k in range(len(ws) - 3)}


def sketch(text):
    """The least few of those numbers. Only of two stretches about as long can they be laid side by side: a longer one's
    least few lie closer together."""
    return sorted(fours(text))[:NUMBERS]


def timed(words):
    """The same of words that each have the second they start at, [(second, word), ...]: (the sketch, the seconds its numbers'
    four words start at, the first time they're said)."""
    ws, at = [(t, w) for t, said in words for w in re.findall(r"[a-z0-9']+", said.lower())], {}
    for k in range(len(ws) - 3):
        at.setdefault(number(w for _, w in ws[k:k + 4]), ws[k][0])
    least = sorted(at)[:NUMBERS]
    return least, [round(at[n], 1) for n in least]


def pace(pairs):
    """How two recordings' words keep time, from when each of those they share is said in one and in the other: (how much longer
    the second takes, 1.02 for a tape that runs slow by 2 in a hundred, and how many seconds off that the middle one of them is),
    or None if they're too few or too close together to say. Two copies of one recording keep within a fifth of a second or
    so; two performances of a script, however alike the actors say it, drift apart."""
    slopes = [(y - v) / (x - u) for k, (u, v) in enumerate(pairs) for x, y in pairs[k + 1:] if abs(x - u) >= 5]
    if len(slopes) < 6:
        return None
    rate = statistics.median(slopes)
    start = statistics.median(y - rate * x for x, y in pairs)
    return round(rate, 3), round(statistics.median(abs(y - rate * x - start) for x, y in pairs), 2)


def shares(heard):
    """How much two recordings share, for each two of a series' that share anything rare: {(one's place in heard, the
    other's): (of their openings, of their middles)}, out of the rare numbers of whichever has fewer. heard is a list of
    (its date, [its opening's sketch, its middle's]), or with when their words are said after that (timed())."""
    dates = defaultdict(set)
    for date, parts, *_ in heard:
        for n in {n for part in parts for n in part}:
            dates[n].add(date)
    rare = [[{n for n in part if len(dates[n]) <= RARE} for part in parts] for _, parts, *_ in heard]
    having = defaultdict(list)
    for k, parts in enumerate(rare):
        for which, part in enumerate(parts):
            for n in part:
                having[which, n].append(k)
    both = defaultdict(Counter)
    for (which, _), ks in having.items():
        for at, a in enumerate(ks):
            for b in ks[at + 1:]:
                both[a, b][which] += 1
    return {(a, b): tuple(got[which] / min(len(rare[a][which]), len(rare[b][which])) if got[which] else 0 for which in (0, 1)) for (a, b), got in both.items()}


def performed(a, b):
    """Whether two recordings that share their words are two performances of a script, and not one: whether the words keep
    no time with each other (pace()) in either stretch. Only where when they're said is known, and enough of them."""
    if any(len(x) < 3 or not x[2] for x in (a, b)):
        return False
    found = []
    for part in range(len(a[1])):
        x, y = (dict(zip(r[1][part], r[2][part], strict=True)) for r in (a, b))
        found.append(pace([(x[n], y[n]) for n in x if n in y]))
    found = [f for f in found if f]
    return bool(found) and not any(abs(rate - 1) <= SPEED and off <= DRIFT for rate, off in found)


def groups(heard, known=(), apart=(), one=()):
    """A number for each recording of a series, the same for those of one broadcast (shares()). Of two under one date, or
    under two that are one broadcast's by somebody else's word (known, pairs of dates), the opening alone is sign enough, or
    the middle: a copy with its start cut off has the same words at another place, and a noisy one half of them misheard.
    apart has pairs of dates that aren't one, however alike: a script the show did again. one has dates whose recordings are
    all of one broadcast, by hand: a copy with the opening commercial and one without can have no words in common there, nor
    in their middles, which come two minutes apart."""
    of = list(range(len(heard)))

    def first(k):
        while of[k] != k:
            k = of[k]
        return k
    for (a, b), (opening, middle) in shares(heard).items():
        dates = heard[a][0], heard[b][0]
        if dates in apart or dates[::-1] in apart:
            continue
        if dates[0] != dates[1] and performed(heard[a], heard[b]):
            continue
        said = dates[0] == dates[1] or dates in known or dates[::-1] in known
        if (min(opening, middle) >= EACH and opening + middle >= BOTH) or (said and max(opening, middle) >= ALONE):
            a, b = sorted((first(a), first(b)))
            of[b] = a
    for date in one:
        its = sorted({first(k) for k, (d, *_) in enumerate(heard) if d == date})
        for k in its[1:]:
            of[k] = its[0]
    return [first(k) for k in range(len(heard))]
