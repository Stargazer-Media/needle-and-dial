#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""558's weeks: which pirate ship's tape is on when.

The rule of the station: a tape airs at the hour it was made. A tape whose name gives its hours ("1977 03 22 Tue 1412-1514
R Caroline") is on at those hours by London's clock, so the time its DJs give is the time it is; one already under way when
the tape before it ends is joined in progress, as a listener turning the dial would. Where no such tape is left for an hour,
and in much of the night, a tape without hours plays from its start, near the hours its DJs kept where that's known.

Each week is laid out a day at a time: of all the ways to run tapes one after another from 5 AM to 5 AM, the one that scores
best (WORTH), which favors tapes made at this time of the year, at this hour, on this day of the week, from another ship than
the one before. Nothing said on a tape counts for or against it. What a week airs doesn't come back for REST weeks, or
where no other tape is left for an hour, for fewer. A tape of Christmas, Easter or Whit Monday, of a station's first or last
day, or of the night a ship went down waits for its own date (KEPT, DAYS, FEASTS), and there it comes before any other.

  python3 research/pirates/plan558.py FIRST LAST        lay out the weeks of these Mondays, and all between, afresh
  python3 research/pirates/plan558.py --mend WEEK ITEM/FILE...   lay out only the stretches of a week that these tapes have,
                                                                 and what a tape leaves that ends sooner than it did

It writes research/pirates/weeks/am558.json, the weeks before FIRST as they stand; build.py makes the catalog from it.
What starts the station, and any hour laid out by hand, is in opening.json.
"""
import datetime
import hashlib
import json
import os
import re
import sys
from zoneinfo import ZoneInfo

import ships

HERE = os.path.dirname(os.path.abspath(__file__))
WEEKS = os.path.join(HERE, 'weeks', 'am558.json')
OPENING = os.path.join(HERE, 'opening.json')
UTC, EASTERN, LONDON = datetime.timezone.utc, ZoneInfo('America/New_York'), ZoneInfo('Europe/London')
DAY, BREAK, LEAD = 86400, 12, 2  # the station's break before a tape (its introduction), and the time a phone takes to load it
WAIT = 240  # the most seconds a tape with its hours may be waited for: the ships' jingles fill them
LEFT = 2100  # the least of a tape left when it's joined in progress
PLACED = 200  # how many of the tapes without hours are looked at for a day
LONG = 4 * 3600  # the most of one tape
MOST = 6  # hours a day from one station in one place, past which its tapes count for less; a day the ship is remembered for is its own, as long as its tapes last
SAME = 4 * 3600  # the most of one station's same day, tape after tape
REST = 9  # weeks before a tape comes back
SHORT = 4  # and the fewest, where no other tape is left for an hour
KEPT = re.compile(r'Christmas|New Year|the last day|the first day|a last show|the closing|the opening|the ship in trouble|birthday|the raid|the hijack|back on the air|a storm|the Top 500|Easter|Good Friday|Whit Monday|April Fool', re.I)
# The days the ships are remembered for, whatever their tapes' names say: Caroline's first days (1964), the last of the
# sixties stations (14 August 1967), and Caroline's program about it ten years on, and of Caroline's first ships (3 March
# 1968); Northsea's first day, the attempt to take its ship, its close, its return and the bomb (1970 and 1971); the last
# day of the Dutch law's making (31 August 1974); the raid and the sinking of the Mi Amigo (1975, 1980); Caroline's return
# (1983); Laser's first and last days (1984, 1985); the raid on the Ross Revenge (1989) and Caroline's last hours at sea
# (5 November 1990). And Caroline's Easter Sundays.
DAYS = {'1964-03-28', '1964-03-29', '1967-08-14', '1967-08-15', '1977-08-14', '1968-03-02', '1968-03-03', '1970-02-28', '1970-08-29', '1970-09-24', '1971-02-21', '1971-05-15', '1974-08-30', '1974-08-31', '1975-11-14', '1980-03-19', '1980-03-20',
        '1983-08-20', '1984-05-24', '1985-11-05', '1985-11-06', '1989-08-19', '1990-11-05', '1974-04-14', '1977-04-10', '1978-03-26', '1979-04-15'}
FEASTS = {(12, 24), (12, 25), (12, 26), (12, 31), (1, 1)}  # days that a tape of theirs is about, whatever its name says
NUMBER = re.compile(r'\b((?:CAR|RNI|SRE|TA)(?: TAPE)?) {0,2}\d{1,3}(?: ?[A-D])?\b(?![. ]\d\d?[. ](?:19)?\d\d\b(?!\.\d))', re.I)  # a collector's own (CAR 247A, RNI 149), not a date
PART = re.compile(r'^(.*?)[ _-]*\b(?:part|pt)\.? ?\d|^(.*\S) [A-D]\.mp3$', re.I)
ROUGH = re.compile(r'\bscoped|tele-?scoped|\bedits\b|\bpoor\b|\bbad\b|\bweak\b|distort|interfer|\bgaps\b|\bQRM\b|\bnoisy\b', re.I)


def monday(day):
    """The moment a schedule week starts: midnight in New York."""
    return datetime.datetime.combine(day, datetime.time(), EASTERN).astimezone(UTC)


def clock(start, at, zone=LONDON):
    """The time on a place's clocks, `at` seconds into the week that starts at `start`."""
    return (start + datetime.timedelta(seconds=at)).astimezone(zone)


def apart(a, b):
    """How many days apart in the year two dates fall."""
    d = abs(a.replace(year=2000).timetuple().tm_yday - b.replace(year=2000).timetuple().tm_yday)
    return min(d, 366 - d)


class Tapes:
    """The ships' tapes, each with what laying out a week needs."""

    def __init__(self):
        self.all = [x for x in ships.tapes() if x['d'] <= 8 * 3600]
        hours = {}
        for x in self.all:
            x['key'] = f"{x['i']}/{x['f']}"
            name = x['f'].split('/')[-1]
            x['date'] = datetime.date.fromisoformat(x['day']) if x['day'] else None
            x['on'] = x['hours'][0] * 60 if x['hours'] else None  # seconds after midnight
            # the day of the schedule it was made on, which goes from 5 AM to 5 AM: the small hours are the night before's
            x['eve'] = x['date'] - datetime.timedelta(days=1) if x['date'] and x['on'] is not None and x['on'] < 5 * 3600 else x['date']
            x['who'] = ships.djs(x)
            x['kept'] = bool(KEPT.search(x['t'])) or x['day'] in DAYS or (x['date'] is not None and x['date'].month == 1 and x['date'].day == 1)
            x['event'] = x['kept'] and not (x['date'] and (x['date'].month, x['date'].day) in FEASTS)  # its ship's own day, not everybody's
            x['rough'] = bool(ROUGH.search(name))
            x['of'] = m[1].upper() if (m := NUMBER.search(name)) else re.sub(r'\W+', ' ', m[1] or m[2]).strip().lower() if (m := PART.match(name)) else ''  # whose tape, or what, it's one of
            x['part'] = [int(n) if n.isdigit() else n for n in re.split(r'(\d+)', name.upper())]
            x['place'] = (x['st'], ships.place(x['st'], x['when']))
            x['tie'] = int(hashlib.sha1(x['key'].encode()).hexdigest()[:8], 16) / 2 ** 32  # settles equals, the same every time
            if x['hours']:
                for dj in x['who']:
                    n = hours.setdefault(dj, [0] * 24)
                    for m in range(x['hours'][0], x['hours'][1], 60):
                        n[m // 60 % 24] += 1
        self.usual = {dj: [k / max(n) for k in n] for dj, n in hours.items()}
        self.remembered = {(x['st'], x['day']) for x in self.all if x['event'] and x['date']}
        by = {x['key']: x for x in self.all}
        for x in self.all:  # those that share a stretch with it; two of one day with their hours are told apart by those
            x['twins'] = {k for k in x.get('twins', ()) if k in by and not (x['hours'] and by[k]['hours'] and x['day'] == by[k]['day'] != '')}

    def suits(self, x, hour):
        """How well an hour suits a tape without its hours: 1 where its DJs were most often on, 0 where never."""
        known = [self.usual[dj][hour] for dj in x['who'] if dj in self.usual]
        return max(known) if known else (0.5 if hour < 6 else 0.25)


def until(x, day):
    """The days from a day to a tape's own date, the next time that comes round: 0 on the date itself."""
    return (x['eve'].replace(year=2000) - day.replace(year=2000)).days % 366


def on_its_date(x, at):
    """Whether a moment is on the date a tape was made, of any year."""
    return (at.month, at.day) == (x['date'].month, x['date'].day)


def season(x, day):
    """What its date adds to a tape's worth on a day: the most on its own date, less for four weeks after it; and it's held
    back in the weeks before it, so that it can come on the day itself."""
    if not x['date']:
        return 0
    ahead = until(x, day)
    if ahead == 0:
        return 1.6 if x['day'] in DAYS else 1.2 if x['kept'] else 0.9  # a remembered day's own first, and the day itself before its anniversaries
    since = 366 - ahead
    if ahead <= 7 * REST:
        return -0.5
    return 0.45 * max(0, 1 - since / 35) - 0.15 * max(0, min(since, ahead) - 90) / 93


def worth(x, tapes, at, day, before):
    """What a minute of a tape is worth at an hour of a day, for the choice between one and another."""
    v = 1.0 if x['on'] is not None else 0.35 + 0.3 * tapes.suits(x, at.hour) + (0.15 if at.hour < 6 else 0)
    v += season(x, day) + (0.12 if x['date'] and x['date'].weekday() == at.weekday() else 0)
    if x['rough']:
        v -= 0.4
    if before is not None and x['place'] == before['place']:
        v -= 0.15
    return v


def follows(x, before):
    """Whether a tape goes on where the one before it ended: the same station's, later the same day."""
    return before is not None and x['on'] is not None and before['on'] is not None and x['st'] == before['st'] and x['day'] == before['day'] and x['day'] != ''


def alike(x, y):
    """Whether two tapes of a station's same day, one of them at least without hours, may be two recordings of one show: they
    have a DJ in common, or one names none, and they aren't two tapes of one collector's or two parts of one."""
    if x['on'] is None and y['on'] is None and x['of'] and x['of'] == y['of']:
        return x['key'] == y['key']
    return not x['who'] or not y['who'] or bool(x['who'] & y['who'])


def free(x, used, rest, a=0, b=None):
    """Whether seconds a to b of a tape are clear of what has aired in the last `rest` weeks (used): the tape itself, one that
    has a stretch of the same recording (its twins), another recording of the same hours, or, where either has no hours, one
    that may be of the same show."""
    if any(used['keys'].get(k, REST + 1) <= rest for k in (x['key'], *x['twins'])):
        return False
    if not x['day']:
        return True
    same = [r[:3] for r in used['days'].get((x['st'], x['day']), []) if r[3] <= rest]
    if x['on'] is None:
        return not any(alike(x, y) for y, _, _ in same)
    a, b = x['on'] + a, x['on'] + (b if b is not None else x['d'])
    return not any(alike(x, y) if y['on'] is None else min(b, q) - max(a, p) > 300 for y, p, q in same)


def lay(tapes, used, start, t0, end, last):
    """The tapes from t0 to end (seconds into the week), a day's or less: the best way through it, laid out again while one
    station in one place has more than its share (MOST), or with a week less between one airing and the next where nothing
    else gets there. last: what comes after is set, so the last tape stops there."""
    less, loose, out_today, tries, rest = {}, set(), set(), 0, REST
    while True:
        out, at = way(tapes, used, start, t0, end, last, less, loose, out_today, rest)
        if out is None:
            rest -= 1
            if rest < SHORT:
                sys.exit(f'plan558: nothing reaches the end of {clock(start, t0 + 3600):%Y-%m-%d}')
            continue
        keys = [x['key'] for _, x, _, _ in out if x['on'] is None]  # a long one with hours may well be joined again
        if (twice := {k for k in keys if keys.count(k) > 1}):
            loose |= twice
            continue
        on = [x for _, x, _, _ in out]  # two that may be one show, both today: not the one without hours
        if (again := next(((y if y['on'] is None else x) for n, x in enumerate(on) for y in on[n + 1:] if y['key'] in x['twins'] or x['key'] != y['key'] and x['day']
                           and (x['st'], x['day']) == (y['st'], y['day']) and None in (x['on'], y['on']) and alike(x, y)), None)):
            out_today.add(again['key'])
            continue
        tries += 1
        if tries == 6:
            break
        hours = {}
        for _, x, _, run in out:
            if not x['event']:
                hours[x['place']] = hours.get(x['place'], 0) + run / 3600
        over = {k: h - MOST for k, h in hours.items() if h > MOST}
        if not over:
            break
        for k, h in over.items():
            less[k] = less.get(k, 0) + 0.06 * h + 0.04
    return in_order(out), at


def in_order(out):
    """A run of tapes with a collector's own put in their order where they follow each other: 247A before 247B, part 1
    before part 2."""
    k = 1
    while k < len(out):
        (t, x, a, r), (_, y, b, s) = out[k - 1:k + 1]
        if x['on'] is None and y['on'] is None and x['of'] and x['of'] == y['of'] and (x['st'], x['day']) == (y['st'], y['day']) and y['part'] < x['part'] and s > y['d'] - 60:
            out[k - 1:k + 1] = [(t, y, b, s), (int(t + BREAK + LEAD + s + 0.999), x, a, r - 1)]
            k = max(1, k - 1)
        else:
            k += 1
    return out


def way(tapes, used, start, t0, end, last, less, out_of_place, out_today, rest):
    """The best run of tapes from t0 to end, with some stations counting for less. Where no tape can follow another, any
    without hours may, out of its own place in the day: those in out_of_place only so, as they came twice when they had
    both. Those in out_today, not at all. None where no run gets there."""
    here = clock(start, t0 + 3600).date()
    timed, loose = [], []
    for x in tapes.all:
        if x['kept'] and (not x['date'] or apart(x['eve'], here) > (1 if x['date'].month == 12 and x['date'].day in (24, 25, 26) else 0)):
            continue
        if x['date'] and x['date'].month == 12 and x['date'].day > 10 and (here.month, here.day) < (12, 10):
            continue  # December's tapes are full of Christmas
        if x['date'] and (x['date'].month, x['date'].day) in FEASTS and apart(x['eve'], here) > (2 if x['date'].day in (24, 25, 26) else 0):
            continue  # Christmas lasts a few days, New Year's Eve one
        if not x['kept'] and (x['st'], x['day']) in tapes.remembered and 0 < until(x, here) < 7 * (REST + 1):
            continue  # it may be of the same show as those that wait for that day, which would then rest on it
        if x['key'] in out_today:
            continue
        if x['on'] is not None:
            timed.append(x)
        elif free(x, used, rest):
            loose.append(x)
    # the tapes without hours: the likeliest for the day, each given one place in it, so that none can come twice: an hour
    # that suits it, as long as the others get their share of them, and a time in it that no other of the hour's has
    loose.sort(key=lambda x: -(season(x, here) + 0.3 * x['tie'] - 0.4 * x['rough']))
    loose = loose[:PLACED]
    places, given, share = [], [0] * 24, max(1, len(loose) / 24)
    for x in loose:
        best = max(range(24), key=lambda h: (round(tapes.suits(x, h) - given[h] / share, 3), -h))
        if x['key'] not in out_of_place:
            places.append((x, best * 3600 + given[best] * 1500 % 3600))
        given[best] += 1
    node = {t0 // 60: (0.0, t0, None, None, 0)}  # by the minute: the score, the second, how it was reached, the tape before, and how long that station's day has run on
    for m in range(t0 // 60, (end + 59) // 60):
        if m not in node:
            continue
        score, t, _, before, run_on = node[m]
        if t >= end:
            continue
        now = clock(start, t + BREAK + LEAD)
        sec = now.hour * 3600 + now.minute * 60 + now.second
        moves = []
        for x in timed:
            into = (sec - x['on']) % DAY
            if into > DAY - WAIT:
                into, wait = 0, DAY - into
            else:
                wait = 0
                if into > x['d'] - LEFT:
                    continue
                into = 0 if into < 60 else into
            run = min(x['d'] - into, LONG)
            if x['event'] and not on_its_date(x, now + datetime.timedelta(seconds=wait - into)):
                continue  # the day's last hour may be the next one's first
            if free(x, used, rest, into, into + run):
                moves.append((x, into, run, wait))
        for x, at in places:
            if (sec - at) % DAY < min(x['d'], 3600):
                moves.append((x, 0, min(x['d'], LONG), 0))
        spare = not moves
        if spare:
            on, back = set(), m
            while node[back][2]:
                on.add(node[back][2][1]['key'])
                back = node[back][2][0]
            moves = [(x, 0, min(x['d'], LONG), 0) for x in loose if x['key'] not in on]
        for x, into, run, wait in moves:
            over = max(0, t + wait + BREAK + LEAD + run - end) if last else 0
            run -= over
            if run < (300 if over else 1200):
                continue
            v = run / 60 * (worth(x, tapes, now, here, before) - (0 if x['event'] else less.get(x['place'], 0))) - 14 - 0.12 * into / 60 - 0.5 * wait / 60 + 6 * x['tie']
            on = run_on + run if follows(x, before) else run
            if spare:
                v -= 0.5 * run / 60
            if on > run:
                v += 0.15 * run / 60 + 12 if on <= SAME or season(x, here) >= 0.9 else -0.4 * run / 60
            to = int(t + wait + BREAK + LEAD + run + 0.999)
            k = to // 60
            if k not in node or score + v > node[k][0]:
                node[k] = (score + v, to, (m, x, into, run, wait), x, on)
    ends = [k for k in node if node[k][1] >= end - (WAIT if last else 0)]
    if not ends:
        return ([], t0) if end - t0 <= 2400 else (None, t0)  # too short a gap for a tape: the ships' jingles fill it
    k = max(ends, key=lambda k: node[k][0] - 1.5 * abs(node[k][1] - end) / 60)
    at, out = node[k][1], []
    while node[k][2]:
        m, x, into, run, wait = node[k][2]
        out.append((node[m][1] + wait, x, into, run))
        k = m
    return out[::-1], at


def note(used, x, into, run, ago=0):
    """Mark seconds of a tape as aired, so many weeks ago."""
    used['keys'][x['key']] = min(ago, used['keys'].get(x['key'], ago))
    if x['day']:
        a = x['on'] + into if x['on'] is not None else 0
        used['days'].setdefault((x['st'], x['day']), []).append((x, a, a + run, ago))


def over(row):
    """When a row's tape is done, in seconds into the week."""
    return int(row[0] + BREAK + LEAD + row[4] - row[3] + 0.999)


def lately(weeks, day):
    """What the weeks near a Monday air, each row with how many weeks off it is."""
    off = {w: abs((day - datetime.date.fromisoformat(w)).days) // 7 for w in weeks}
    return [(n, r) for w, n in off.items() if 0 < n <= REST for r in weeks[w]]


def week(tapes, monday_, near, given):
    """A week's tapes, [seconds into the week, item, file, from, to], around those laid out by hand (given), with what the
    weeks near it air (near) in mind."""
    start, end = monday(monday_), int((monday(monday_ + datetime.timedelta(days=7)) - monday(monday_)).total_seconds())
    used, by, rows, t = {'keys': {}, 'days': {}}, {x['key']: x for x in tapes.all}, [], 0
    for ago, r in near + [(0, r) for r in given]:
        if (x := by.get(f'{r[1]}/{r[2]}')):
            note(used, x, r[3], r[4] - r[3], ago)
    for fixed in sorted(given) + [None]:
        until = fixed[0] if fixed else end
        while until - t > WAIT:
            stop = min(until, (t // DAY + 1) * DAY)
            laid, at = lay(tapes, used, start, t, stop, stop == until)
            for a, x, into, run in laid:
                note(used, x, into, run)
                rows.append([a, x['i'], x['f'], round(into), round(into + run, 1)])
            if not laid:
                break
            t = at
        if fixed:
            rows.append(list(fixed))
            t = over(fixed)
    return rows


def save(path, weeks):
    """The weeks as they're kept: a line a row, for their changes to be read."""
    with open(path, 'w', encoding='utf-8') as f:
        f.write('{\n' + ',\n'.join(json.dumps(w) + ': [\n  ' + ',\n  '.join(json.dumps(r, ensure_ascii=False) for r in rows) + '\n]' for w, rows in weeks.items()) + '\n}\n')


def mend(first, bad):
    """A week laid out again only where the tapes named are (one that isn't what it said, say), and after a tape that ends
    sooner than it did when the week was laid out (fixes.json's "to"). The rest is as it stands, with nothing from the weeks
    near it on either side."""
    with open(WEEKS, encoding='utf-8') as f:
        weeks = json.load(f)
    day, was, tapes = datetime.date.fromisoformat(first), weeks[first], Tapes()
    if (lost := set(bad) - {f'{r[1]}/{r[2]}' for r in was}):
        sys.exit(f'plan558: not in the week of {first}: {sorted(lost)}')
    ends, kept, opened = {x['key']: x['d'] for x in tapes.all}, [], []
    for n, r in enumerate(was):
        key = f'{r[1]}/{r[2]}'
        to = r[3] if key in bad else min(r[4], ends.get(key, r[4]))
        if to > r[3]:
            kept.append([*r[:4], to])
        if to < r[4]:
            opened.append((over(kept[-1]) if to > r[3] else r[0], was[n + 1][0] if n + 1 < len(was) else 8 * DAY))
    laid = week(tapes, day, lately(weeks, day), kept)
    weeks[first] = [r for r in laid if r in kept or any(a <= r[0] < b for a, b in opened)]
    save(WEEKS, weeks)


def main(first, last):
    with open(WEEKS, encoding='utf-8') as f:
        weeks = json.load(f)
    with open(OPENING, encoding='utf-8') as f:
        given = json.load(f)['am558']
    weeks = {k: v for k, v in weeks.items() if k < first}
    tapes, k = Tapes(), datetime.date.fromisoformat(first)
    while k.isoformat() <= last:
        ahead = {w: rows for w, rows in given.items() if w > k.isoformat()}  # a tape kept by hand for Easter rests before it too
        weeks[k.isoformat()] = week(tapes, k, lately(weeks | ahead, k), given.get(k.isoformat(), []))
        k += datetime.timedelta(days=7)
        save(WEEKS, weeks)
    return weeks


if __name__ == '__main__':
    if sys.argv[1:2] == ['--mend'] and len(sys.argv) > 2:
        mend(sys.argv[2], sys.argv[3:])
    elif len(sys.argv) == 3:
        main(*sys.argv[1:])
    else:
        sys.exit(__doc__)
