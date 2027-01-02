#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""94.5's weeks: which land pirate's tape is on when.

Few of its tapes say what hour they were does: each night has a sound, and so has each stretch of the day, near where the pirates had it. Sunday morning is the free radio
stations', which were on then because the Post Office's men weren't; Sunday evening is soul's and reggae's; the nights are
jungle's, garage's, grime's and rave's in turn. So that no night runs out of its own, each kind keeps as many tapes for its
nights as they take (NIGHTS), and every other hour goes without those. Where a stretch's own kind has nothing rested, the kind
beside it fills in.

Of all the ways to run tapes one after another, each stretch gets the one that scores best (worth): tapes of its kind, made
at this time of the year or on this day of the week, not heard for long or never, and from another station than the one before.
The few tapes with their hour are on at it (anchors), on the day of the week they were made, and Ireland's last ones, of 30
and 31 December 1988, all come back on those days. Christmas's wait for Christmas, New Year's Eve's for its own night. Nothing
said on a tape counts for or against it. What a week airs doesn't come back for REST weeks.

  python3 research/pirates/plan945.py FIRST LAST        lay out the weeks of these Mondays, and all between, afresh

It writes research/pirates/weeks/fm945.json, the weeks before FIRST as they stand, as plan879.py writes 87.9's: [seconds into
the week, [[item, file, from, to], ...]]. build.py makes the catalog from it. What starts the station, and any hour laid out
by hand, is in opening.json.
"""
import datetime
import hashlib
import json
import os
import sys

import land
from plan558 import BREAK, LEAD, LONDON, apart, clock, monday, save

HERE = os.path.dirname(os.path.abspath(__file__))
WEEKS = os.path.join(HERE, 'weeks', 'fm945.json')
OPENING = os.path.join(HERE, 'opening.json')
WAIT = 240  # the most seconds that may be left before a tape with its hour: short pieces fill them
TAIL = 900  # and the most of a tape that may be lost there
SOFT = 6 * 3600  # how much of a day is laid out at a time
REST = 7  # the fewest weeks before a tape comes back, where there is enough of its kind
AGAIN = 16  # weeks by which it counts as well rested
SAME = 3.5 * 3600  # the most of one station, tape after tape
MOST = {'kool': 7 * 3600, 'rinse': 6 * 3600}  # and the most of one between 5 AM and 9 PM, or in a night: five hours but for the two with the most tapes, Kool, whose frequency this is, and Rinse
NEAR, BEAM = 60, 40  # how many tapes are looked at after each, a third of them one station's at most, and how many ways are kept
HOLD = 42  # days before a dated tape's own day that it waits for it
# The week, by London's clock: what kind is on from 5 AM, 9 AM, 1 PM, 5 PM, 9 PM and 1 AM. The small hours are the night before's:
# in America, where it's evening then, they're most listeners' evenings, so the nights have a kind each and the days mostly the
# drum and bass and the grime of the 2000s, which there's most of. A kind has as many hours as its tapes fill with REST weeks
# between: 1,717 hours of them make ten weeks, and only 50 are soul (1 Jan 2027).
WEEK = (
    ('dnb', 'grime', 'dnb', 'rave', 'jungle', 'jungle'),  # Monday
    ('grime', 'jungle', 'dnb', 'dnb', 'grime', 'grime'),
    ('dnb', 'grime', 'ireland', 'jungle', 'garage', 'garage'),
    ('jungle', 'dnb', 'grime', 'dnb', 'free', 'free'),
    ('grime', 'dnb', 'jungle', 'grime', 'rave', 'jungle'),
    ('dnb', 'grime', 'now', 'jungle', 'rave', 'rave'),
    ('rave', 'free', 'grime', 'dnb', 'reggae', 'soul'),  # Sunday
)
NIGHTS = 9.5  # weeks of its own nights that each kind's tapes are kept for
BESIDE = {'dnb': 'jungle', 'jungle': 'rave', 'rave': 'jungle', 'ireland': 'free', 'free': 'ireland', 'soul': 'reggae', 'reggae': 'soul', 'grime': 'garage', 'garage': 'grime', 'now': 'dnb'}  # what fills in for each
FEASTS = {(12, 24), (12, 25), (12, 26)}  # tapes of these days are about them, and are on within two days of their date alone
FESTIVE = (1, 15), (12, 10)  # those for Christmas and New Year's (land.py) are on until the one and from the other
LASTS, A_WEEK = {'1988-12-30', '1988-12-31'}, 2  # the last days of Ireland's pirates, whose tapes come back together; and how many of them any other week has


def sources():
    """The tapes, with what laying out a week needs, and which are kept for the nights: of each kind as many hours as its
    nights take in NIGHTS weeks, the ones that say who's on before the others, and none that's on at one time of the year alone."""
    out = land.tapes()
    for x in out:
        x['date'] = datetime.date.fromisoformat(x['day']) if len(x['day']) == 10 else None
        x['long'] = BREAK + LEAD * len(x['parts']) + x['d']
        x['quarter'] = datetime.timedelta(seconds=x['long'] // 4)
        x['tie'] = int(hashlib.sha1(x['key'].encode()).hexdigest()[:8], 16) / 2 ** 32  # settles equals, the same every time
        x['night'] = False
    for kind in BESIDE:
        left = sum(day[4:].count(kind) for day in WEEK) * 4 * 3600 * NIGHTS
        for x in sorted((x for x in out if x['kind'] == kind and not x['festive'] and tied(x) is None), key=lambda x: (x['t'].startswith('On the air'), x['tie'])):
            if left <= 0:
                break
            x['night'] = True
            left -= x['long']
    return out


def stretch(when):
    """The kinds of a moment in London: its own and the one that fills in."""
    day = when - datetime.timedelta(hours=5)
    own = WEEK[day.weekday()][day.hour // 4]
    return own, BESIDE[own]


def at_night(when):
    """Whether it's between 9 PM and 5 AM in London."""
    return (when - datetime.timedelta(hours=5)).hour >= 16


def suits(x, when):
    """What a tape's kind is worth at a moment in London: the most in its own stretch, something in the one it stands beside,
    and little elsewhere. One that's kept for the nights is worth the most on a night of its own, and less than any other tape
    the rest of the week."""
    own, second = stretch(when)
    if x['night']:
        return 1.1 if x['kind'] == own and at_night(when) else -1
    if at_night(when):
        return 1 if x['kind'] == own else 0.3 if x['kind'] == second else 0
    return 1 if x['kind'] == own else 0.62 if x['kind'] == second else 0.1


def to_come(x, day):
    """How many days it is from a day of the schedule to a tape's own date: 0 on it, and 365 on the day after."""
    return (x['date'].replace(year=2000) - day.replace(year=2000)).days % 366


def tied(x):
    """How many days from its date a tape may be on, where it's about that day: two for Christmas's, and one for New Year's
    Day's and New Year's Eve's last hour. None for the others."""
    made = x['date'] and (x['date'].month, x['date'].day)
    if made in FEASTS:
        return 2
    return 1 if made == (1, 1) or made == (12, 31) and (x['on'] is None or x['on'] + x['d'] > 23 * 3600) else None


def may(x, day):
    """Whether a tape can be on that day at all: one of Christmas around it, one of New Year's Eve's last hour on it, and one
    with Christmas's or New Year's wishes on it at that time of the year. One with an hour of its own isn't on in the weeks
    before its date, when it's on at that hour (anchors)."""
    if x['festive'] and FESTIVE[0] < (day.month, day.day) < FESTIVE[1]:
        return False
    if not x['date']:
        return True
    if x['on'] is not None and 0 < to_come(x, day) <= HOLD:
        return False
    return tied(x) is None or apart(x['date'], day) <= tied(x)


def season(x, day):
    """What its date adds on a day of the schedule: the most on its own, and less for three weeks after; before it, it waits."""
    if not x['date']:
        return 0
    ahead = to_come(x, day)
    if ahead == 0:
        return 0.8
    return -0.3 if ahead <= HOLD else 0.3 * max(0, 1 - (366 - ahead) / 21)


def worth(x, day, rested):
    """What a minute of a tape is worth on a day of the schedule, but for its kind (fill adds that, by the hour): by its date,
    the day of the week it was made on, and the weeks since it was on, None where it never was."""
    v = season(x, day) + 0.1 * x['tie'] + (0.25 if rested is None else 0.8 * (min(rested, AGAIN) / AGAIN - 1))
    return v + 0.12 if x['date'] and x['date'].weekday() == day.weekday() else v


def lately(run, before):
    """The station that's on at the end of a run of tapes, and how long it has been; before: what was on ahead of the run."""
    station, secs = run[-1][1]['st'] if run else before['st'], 0
    for _, x, _ in reversed(run):
        if x['st'] != station:
            return station, secs
        secs += x['d']
    return station, secs + (before['row'] if before['st'] == station else 0)


def fill(pool, start, t0, end, hard, before, spent, rests):
    """Tapes from t0 to end, by a search that keeps the best ways so far. hard: a tape has its own hour at the end (or the week
    is over), so the last one is done, or cut, by then; otherwise it runs over it."""
    ways, best, looked, worths, part = [(0.0, t0, ())], None, {}, {}, {}
    for _ in range(40):
        ahead = []
        for score, t, run in ways:
            left = end - t
            if left <= (WAIT if hard else 0):
                v = score - 0.05 * max(0, left)
                if best is None or v > best[0]:
                    best = (v, run, t)
                continue
            slot = t // 1200
            if slot not in looked:
                when = clock(start, slot * 1200 + 600, LONDON)
                day = (when - datetime.timedelta(hours=5)).date()
                part[slot] = day, at_night(when)
                if day not in worths:
                    worths[day] = [(worth(x, day, rests(x)), x) for x in pool if may(x, day)]
                looked[slot], count = [], {}
                for v, x in sorted(((v + (suits(x, when + x['quarter']) + suits(x, when + 3 * x['quarter'])) / 2, x) for v, x in worths[day]), key=lambda p: -p[0]):
                    count[x['st']] = count.get(x['st'], 0) + 1
                    if count[x['st']] <= NEAR * (3 if hard else 1) // 3:
                        looked[slot].append((v, x))
                    if len(looked[slot]) == NEAR * (3 if hard else 1):
                        break
            playing, row = lately(run, before)
            for v, x in looked[slot]:
                if any(x is y for _, y, _ in run):
                    continue
                need, same = x['long'], playing == x['st']
                if same and row + x['d'] > SAME:
                    continue
                if spent.get((*part[slot], x['st']), 0) + sum(y['d'] for a, y, _ in run if y['st'] == x['st'] and part[a // 1200] == part[slot]) + x['d'] > MOST.get(x['st'], 5 * 3600):
                    continue
                cut = max(0, need - left) if hard else 0
                if cut > TAIL or cut and need - cut < 1200:
                    continue
                gain = (need - cut) / 60 * (v - (0.25 if same else 0)) - 8 - cut / 30
                ahead.append((score + gain, t + need - cut, (*run, (t, x, cut))))
        if not ahead:
            break
        ahead.sort(key=lambda w: -(w[0] - 1.1 * (w[1] - t0) / 60))
        ways, seen = [], {}
        for w in ahead:
            k = w[1] // 300
            if seen.get(k, 0) < 3 and len(ways) < BEAM:
                seen[k] = seen.get(k, 0) + 1
                ways.append(w)
    return best


def anchors(tapes, start, end, given, rests):
    """The tapes that are on at their own hour this week, [(second, tape), ...]: on their own date where that's in it, and
    of the rest the longest rested, on the day of the week they were made, no two at once and three in a day at most."""
    busy, out = [(r[0], over(r)) for r in given], []
    wanted = []
    for x in tapes:
        if x['on'] is None or not x['date']:
            continue
        for n in range(-1, 8):
            day = clock(start, 0, LONDON).date() + datetime.timedelta(days=n)
            at = int((datetime.datetime.combine(day, datetime.time(), LONDON) + datetime.timedelta(seconds=x['on']) - start).total_seconds()) - BREAK - LEAD
            if at < 0 or at + x['long'] > end or not may(x, day):
                continue
            own = (day.month, day.day) == (x['date'].month, x['date'].day)
            rested = rests(x)
            if not own and (x['day'] in LASTS or day.weekday() != x['date'].weekday() or rested is not None and rested < REST + 3 or season(x, day) < 0):
                continue
            wanted.append((own and x['day'] in LASTS, own, rested is None, rested or 0, x['d'], x['tie'], at, x))
    wanted.sort(key=lambda w: w[:6], reverse=True)
    count = {}
    for last_day, *_, at, x in wanted:
        day = clock(start, at, LONDON).date()
        if any(x is y for _, y in out) or any(at < z and a < at + x['long'] for a, z in busy):
            continue
        if not last_day and (count.get(day, 0) >= 2 or sum(count.values()) >= 4):
            continue
        count[day] = count.get(day, 0) + 1
        busy.append((at, at + x['long']))
        out.append((at, x))
    return sorted(out, key=lambda r: r[0])


def over(row):
    """When a row's recordings are done, in seconds into the week."""
    return int(row[0] + BREAK + sum(LEAD + p[3] - p[2] for p in row[1]) + 0.999)


def row_of(t, x, cut):
    parts = [list(p) for p in x['parts']]
    while cut and parts:  # the end that runs over goes
        if parts[-1][3] - parts[-1][2] > cut + 30:
            parts[-1][3] -= cut
            cut = 0
        else:
            p = parts.pop()
            cut = max(0, cut - (p[3] - p[2]) - LEAD)
    return [t, parts]


def week(tapes, monday_, on, given):
    """A week's rows, around those laid out by hand (given) and the tapes with an hour of their own. on: the Mondays of the weeks
    each tape was on in, by its key."""
    start = monday(monday_)
    end = int((monday(monday_ + datetime.timedelta(days=7)) - start).total_seconds())
    by = {f'{p[0]}/{p[1]}': x for x in tapes for p in x['parts']}
    aired = {id(x) for r in given for p in r[1] if (x := by.get(f'{p[0]}/{p[1]}'))}

    def rests(x):
        weeks = [abs((monday_ - w).days) // 7 for k in (x['key'], *x['twins']) for w in on.get(k, ())]
        return min(weeks) if weeks else None

    fixed = [(r[0], r, None) for r in given] + [(at, row_of(at, x, 0), x) for at, x in anchors([x for x in tapes if id(x) not in aired], start, end, given, rests)]
    aired |= {id(x) for _, _, x in fixed if x}
    lasts = {id(x) for x in tapes if x['day'] in LASTS}
    able = {id(x) for x in tapes if id(x) in lasts and any(may(x, monday_ + datetime.timedelta(days=n)) for n in range(7))}
    fixed.sort(key=lambda f: f[0])
    rows, t, before, spent = [], 0, {'st': None, 'row': 0}, {}

    def put(x, secs, at):
        nonlocal before
        when = clock(start, at, LONDON)
        k = (when - datetime.timedelta(hours=5)).date(), at_night(when), x['st']
        spent[k] = spent.get(k, 0) + secs
        before = {'st': x['st'], 'row': secs + (before['row'] if before['st'] == x['st'] else 0)}
    for at, row, x in [*fixed, (end, None, None)]:
        while at - t > WAIT:
            hard = at - t <= SOFT * 1.5
            found = None
            for rest in range(REST, 1, -1):
                pool = [y for y in tapes if id(y) not in aired and (rests(y) is None or rests(y) >= rest)]
                last = sorted((y for y in pool if id(y) in able), key=lambda y: (rests(y) or 99, y['tie']), reverse=True)
                kept = {id(y) for y in last[:max(0, min(1, A_WEEK - len(lasts & aired)))]}  # one at a time, the longest rested
                pool = [y for y in pool if id(y) not in lasts or id(y) in kept]
                if (found := fill(pool, start, t, at if hard else t + SOFT, hard, before, spent, rests)) and found[1]:
                    break
            if not found or not found[1]:
                print(f'plan945: nothing fits {clock(start, t, LONDON):%a %d %b %H:%M}, {(at - t) / 60:.0f} min', file=sys.stderr)
                break
            for a, y, cut in found[1]:
                aired.add(id(y))
                rows.append(row_of(a, y, cut))
                put(y, y['d'] - cut, a)
            t = found[2]
        if row:
            rows.append(row)
            if (y := x or by.get(f'{row[1][0][0]}/{row[1][0][1]}')):
                put(y, sum(p[3] - p[2] for p in row[1]), at)
            t = over(row)
    for r in rows:
        for p in r[1]:
            if (x := by.get(f'{p[0]}/{p[1]}')):
                on.setdefault(x['key'], set()).add(monday_)
    return rows


def main(first, last):
    weeks = {}
    if os.path.exists(WEEKS):
        with open(WEEKS, encoding='utf-8') as f:
            weeks = json.load(f)
    with open(OPENING, encoding='utf-8') as f:
        given = json.load(f).get('fm945', {})
    weeks, tapes, on = {k: v for k, v in weeks.items() if k < first}, sources(), {}
    by = {f'{p[0]}/{p[1]}': x['key'] for x in tapes for p in x['parts']}
    for w, rows in (weeks | {w: r for w, r in given.items() if w > first}).items():  # a tape kept by hand for a day to come rests before it too
        for p in (p for r in rows for p in r[1]):
            on.setdefault(by.get(f'{p[0]}/{p[1]}', ''), set()).add(datetime.date.fromisoformat(w))
    k = datetime.date.fromisoformat(first)
    while k.isoformat() <= last:
        weeks[k.isoformat()] = week(tapes, k, on, given.get(k.isoformat(), []))
        k += datetime.timedelta(days=7)
        save(WEEKS, weeks)
    return weeks


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
