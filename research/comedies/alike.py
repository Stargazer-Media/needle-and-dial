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
from collections import Counter, defaultdict

NUMBERS = 40  # to a sketch
RARE = 6  # a number is rare if this many of its series' dates have it, or fewer
EACH, BOTH = 0.15, 0.5  # of the rare numbers: how many the opening must share and the middle too, and the two together
SPEED, OFF, KEPT = 0.13, 0.3, 0.75  # how much slower or faster one copy of a recording may run than another; how many seconds a word may be off what that
# makes it, the recognizer's own slips; and how many of the words the two share, of 1, keep to it: fewer, and it's another performance of the script
CLOSE, NEAR = 0.12, 0.65  # and in each stretch by itself, how close most of them come where it's one recording: a sponsor's message read again a week later keeps
# to within OFF for the most part, but not to that
ALONE = 0.3  # or how many one of the two, of a pair there's another reason to think is one (groups' known)


def number(words):
    return int(hashlib.blake2b(' '.join(words).encode(), digest_size=3).hexdigest(), 16)


def plain_words(text):
    """What's said as the words that count: without capitals or marks."""
    return re.findall(r"[a-z0-9']+", text.lower())


def fours(text):
    """What's said in a stretch, as a number for each four words in a row."""
    ws = plain_words(text)
    return {number(ws[k:k + 4]) for k in range(len(ws) - 3)}


def sketch(text):
    """The least few of those numbers. Only of two stretches about as long can they be laid side by side: a longer one's
    least few lie closer together."""
    return sorted(fours(text))[:NUMBERS]


def timed(words):
    """The same of words that each have the second they start at, [(second, word), ...]: (the sketch, the seconds its numbers'
    four words start at, the first time they're said)."""
    ws, at = [(t, w) for t, said in words for w in plain_words(said)], {}
    for k in range(len(ws) - 3):
        at.setdefault(number(w for _, w in ws[k:k + 4]), ws[k][0])
    least = sorted(at)[:NUMBERS]
    return least, [round(at[n], 1) for n in least]


def places(said):
    """Where a recording has each four words in a row, all through it: {their number: [(the second, the first word's place),
    ...]}. said is its words as plain_words() has them, each with the second it starts at."""
    out = defaultdict(list)
    for k in range(len(said) - 3):
        out[number(w for _, w in said[k:k + 4])].append((said[k][0], k))
    return out


RATES = sorted((1 + n / 250 for n in range(round(-250 * SPEED), round(250 * SPEED) + 1)), key=lambda r: abs(r - 1))


def in_step(pairs, rate, off_by=OFF):
    """The most of the words that two recordings share that are said as far apart in one as in the other, once its tape runs
    at that rate (1.02: slow by 2 in a hundred), from when each is said in the two."""
    by, first, most = sorted(y - rate * x for x, y in pairs), 0, 0
    for n, off in enumerate(by):
        while off - by[first] > 2 * off_by:
            first += 1
        most = max(most, n - first + 1)
    return most


def inside(part, at, where):
    """How much of a stretch of one recording another has, heard right through: (the second of the other that the stretch
    would start at, the most of its numbers that are said there as far apart as in the stretch, at any one rate). part has
    the stretch's numbers and at when each is said in it; where is the other's places()."""
    pairs, best = [(x, y, n) for n, x in zip(part, at, strict=True) for y, _ in where.get(n, ())], (None, frozenset())
    for rate in RATES:
        by, first, having = sorted((y - rate * x, n) for x, y, n in pairs), 0, Counter()
        for off, n in by:
            having[n] += 1
            while off - by[first][0] > 2 * OFF:
                having[by[first][1]] -= 1
                first += 1
            if having[n] == 1 and sum(c > 0 for c in having.values()) > len(best[1]):
                best = by[first][0], frozenset(k for k, c in having.items() if c)
    return best


def pace(parts):
    """How two recordings' words keep time, from when each of those they share is said in one and in the other, a list for
    each stretch: (how much longer the second takes, 1.02 for a tape that runs slow by 2 in a hundred, and how many of the
    words, of 1, keep to that), or None if there are too few to say. Two copies of one recording run at one rate all
    through, but for a cut between the stretches; two performances of a script, however alike the actors say it, don't."""
    many = sum(map(len, parts))
    if many < 8:
        return None
    kept = {r: sum(in_step(p, r) for p in parts) for r in RATES}
    best = max(RATES, key=kept.get)  # of two as good, the nearer to 1
    return round(best, 3), round(kept[best] / many, 2)


def closely(parts):
    """How many of the words, of 1, keep to within CLOSE of the rate that suits their stretch best."""
    return round(sum(max(in_step(p, r, CLOSE) for r in RATES) for p in parts) / sum(map(len, parts)), 2)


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


def performed(a, b, unsure=False):
    """Whether two recordings that share their words are two performances of a script, and not one: whether fewer of the
    words than KEPT keep time with each other at any one rate (pace()), or fewer than NEAR keep it closely. Only where when
    they're said is known, and enough of them: else unsure."""
    if any(len(x) < 3 or not x[2] for x in (a, b)):
        return unsure
    parts = []
    for x, y in zip(*([dict(zip(ns, at, strict=True)) for ns, at in zip(r[1], r[2], strict=True)] for r in (a, b)), strict=True):
        parts.append([(x[n], y[n]) for n in x if n in y])
    found = pace(parts)
    return found[1] < KEPT or closely(parts) < NEAR if found else unsure


def groups(heard, known=(), apart=(), one=(), same=()):
    """A number for each recording of a series, the same for those of one broadcast (shares()). Of two under one date, or
    under two that are one broadcast's by somebody else's word (known, pairs of dates), the opening alone is sign enough, or
    the middle: a copy with its start cut off has the same words at another place, and a noisy one half of them misheard.
    apart has pairs of dates that aren't one, however alike: a script the show did again. A date paired with itself there has
    recordings of two such broadcasts under it, and only those that keep time with each other are one. one has dates whose
    recordings are all of one broadcast, by hand: a copy with the opening commercial and one without can have no words in
    common there, nor in their middles, which come two minutes apart. same has pairs of dates whose recordings are one for
    that reason, by hand too: the two of them that are most alike, or the first heard of each."""
    of = list(range(len(heard)))

    def first(k):
        while of[k] != k:
            k = of[k]
        return k
    alikes = shares(heard)
    for (a, b), (opening, middle) in alikes.items():
        dates = heard[a][0], heard[b][0]
        its_own, twice = dates[0] == dates[1], dates in apart or dates[::-1] in apart
        if twice and not its_own:
            continue
        said = its_own or dates in known or dates[::-1] in known
        if ((min(opening, middle) >= EACH and opening + middle >= BOTH) or (said and max(opening, middle) >= ALONE)) and (its_own and not twice or not performed(heard[a], heard[b], twice)):
            a, b = sorted((first(a), first(b)))
            of[b] = a
    for pair in same:
        its = [[k for k, (d, *_) in enumerate(heard) if d == date] for date in pair]
        if all(its):
            most = max(((x, y) for x in its[0] for y in its[1]), key=lambda two: (max(alikes.get(tuple(sorted(two)), (0,))), -sum(two)))
            a, b = sorted(map(first, most))
            of[b] = a
    for date in one:
        its = sorted({first(k) for k, (d, *_) in enumerate(heard) if d == date})
        for k in its[1:]:
            of[k] = its[0]
    return [first(k) for k in range(len(heard))]
