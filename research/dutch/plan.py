#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""1562's weeks: which Dutch pirate's tape is on when.

The rule of the station, as 558's: a tape airs at the hour it was made, by Amsterdam's clock, so the time its DJs give is the
time it is. Most of the ships' tapes say their hours ("1972-09-22 - 1400-1500"), and some days are on tape nearly whole, which
are heard whole; one already under way when the tape before it ends is joined in progress. Most of the land's tapes say no
hours. They fill what the others leave, which is chiefly the night, when the dance stations and the folk music pirates of the
east have the air, and when it's evening in America.

Each day is laid out in two steps. First the tapes with their hours: of all the ways to run them one after another, the one
that scores best (worth), which favors tapes of this day of the week, so that Saturday has its Top 40 and Sunday its Sunday
shows; of this date, where a station is remembered for it or not; of a day that's on already; and those not heard for longest.
A show that's on several tapes is on from its first.
Then the gaps, from the tapes without hours, each near the hours its kind of station kept (suits), and from brief ones where a
few minutes are left. Nothing said on a tape counts for or against it. What airs doesn't come back for REST weeks, or for fewer where nothing else is left for an hour.

A tape of a station's first or last day, or of a raid, waits for its own date (DAYS), and so does one of Christmas or New
Year's Eve. GIVEN has the days laid out by hand, each from a day of a station's.

  python3 research/dutch/plan.py FIRST LAST              lay out the weeks of these Mondays, and all between, afresh
  python3 research/dutch/plan.py --mend WEEK TAPE...     lay out only the stretches of a week that these tapes have

It writes research/dutch/weeks.json, the weeks before FIRST as they stand: [seconds into the week, tape, seconds into the tape
that it starts at, how many it runs]. build.py makes the catalog from it.
"""
import datetime
import hashlib
import itertools
import json
import math
import os
import re
import sys
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'pirates')]
import tapes  # noqa: E402
from plan558 import BREAK, DAY, LEAD, apart, clock, monday  # noqa: E402

WEEKS = os.path.join(HERE, 'weeks.json')
AMSTERDAM = ZoneInfo('Europe/Amsterdam')
DAWN = 6  # the hour a day of the schedule starts at: the small hours are the night before's
WAIT, SAME_DAY = 240, 380  # the most seconds left before a tape with its hour: jingles fill them; and between two tapes of one day, which another pirate's would break into
TRIM, AGAIN = 180, 900  # how much of a tape's end may go for the next to start on its hour; and where the next has it too, being of the same day
LEFT = 2100  # the least of a tape left when it's joined in progress
REST, SHORT = 5, 2  # the fewest weeks before a tape comes back, and where no other is left
SAME = 8 * 3600  # how long a station's same day runs on before it counts against it
MOST = {'veronica': 10, 'amigo': 9, 'monique': 7}  # hours a day of one station, past which its tapes count for less: five for any other
ONCE = 3 * 3600  # and the most of one station in a gap's run of tapes
APART = 1.3  # what a minute of a show's later tapes loses where its first isn't on just before them
MOST_LEFT = 360  # seconds the jingles between two tapes can fill: with more left, a gap is looked at again with tapes that have rested less
GAP = 0.5  # what a minute of a gap is worth, to the choice between leaving one and a tape with its hour
MORNING = 5 * 3600  # how far into a day its first tape with its hour may be for the night before to end on it
LOOK, BEAM = 50, 40  # how many tapes are tried after each in a gap, and how many ways through it are kept
# Days that are their stations' own: Veronica's move from 192 meters to 538 (30 September 1972) and its last day (31 August
# 1974), with Mi Amigo's of that day, the last before the law; the raid on Mi Amigo's tender (14 November 1975), its farewell to
# 192 meters (23 July 1977), the last day on its ship (20 October 1978) and its return on another (1 July 1979); Monique's tests
# and its opening (15 and 16 December 1984); Radio 558 becoming Radio 819 (5 November 1988), and the raid on the Ross Revenge; and
# the last weekend of Roulette as a pirate (16 and 17 December 1989).
DAYS = {'1972-09-30', '1974-08-30', '1974-08-31', '1975-11-14', '1977-07-23', '1978-10-20', '1979-07-01', '1984-12-15', '1984-12-16', '1988-11-05', '1989-08-19', '1989-12-16', '1989-12-17'}
GIVEN = {
    '2027-01-11': ('veronica', '1974-05-28'),  # the station's first day: a day of Radio Veronica, from six in the morning
    '2027-01-16': ('veronica', '1974-07-20'),  # its first Saturday: one of Veronica's last, with the Top 40
    '2027-01-22': ('veronica', '1973-10-12'),  # its second Friday: Veronica's day of the Rolling Stones, from noon until three in the morning, and what came after it
    '2027-03-27': ('819', '1989-03-25'),  # the Saturday before Easter, and the night's in PUT
    '2027-03-28': ('amigo', '1974-04-14'),  # and Easter Sunday, an evening's
    # Veronica's Top 1000, from Tuesday noon to Saturday, when its number one makes way for the 500th Top 40
    **{f'2027-07-{27 + n}': ('veronica', f'1974-07-{23 + n}') for n in range(5)},
    '2027-08-28': ('amigo', '1974-08-31'),  # the last Saturday of August: Radio Mi Amigo on the last day before the law
    '2027-08-31': ('veronica', '1974-08-31'),  # and on its date Radio Veronica, until it went off the air at six
    '2027-10-12': ('veronica', '1973-10-12'),  # the Rolling Stones on theirs
    '2027-12-15': ('monique', '1984-12-15'),  # Radio Monique's tests, the day before it opened
    '2027-12-18': ('roulette', '1989-12-16'),  # and Roulette's last weekend, on a weekend
    '2027-12-19': ('roulette', '1989-12-17'),
}
PUT = {  # and tapes put at an hour that isn't their own, each kept for that day
    '2027-01-11': {'227-18-06-1967-1902-1924-lex-harding-and-tom-collins-eerste-beatles-show/227-18-06-1967 - 1902 - 1924 - Lex Harding and Tom Collins - Eerste Beatles Show.mp3': '21:37'},  # two of Veronica's voices, before they were
    # Easter weekend, from tapes that don't say their hours: Good Friday and Easter Monday of 1984, and the Saturdays of 1977 and 1998
    '2027-03-26': {'cityradio/Cityradio 93.8 FM Hilversum - onbekende presentator - 20-04-1984.mp3': '20:03'},
    '2027-03-27': {'radio-capitol-94.2-fm-hilversum/Radio Capitol 94.2 FM Hilversum  09-04-1977.mp3': '10:03',
                   'hifreak/HiFreakFM Amsterdam 11-04-1998 Johan Starreveld.mp3': '21:03',
                   'hifreak/HiFreakFM Amsterdam 11-04-1998 Johan Starreveld.mp3#7190': '23:05'},
    '2027-03-29': {'cityradio/Cityradio 93.8 FM Hilversum Rob vd Berg - Hans de Ruiter + klein stukje René van Dijk (Hans Schiffers) 23-04-1984.mp3': '20:03'},
}
CHRISTMAS = {(12, d) for d in range(18, 27)}  # tapes of these days are full of it, and wait for the same days
YEARS_END = {(12, 27), (12, 28), (12, 29), (12, 30), (12, 31), (1, 1)}
# Those of the weeks around them wish a merry Christmas or a happy New Year, where a listener can't be sure to have heard it, as
# 94.5's do: they're on from 10 December to 15 January alone, and so is another that was heard to (festive, in fixes.json)
FESTIVE, ALONE = ((12, 15), (1, 6)), ((12, 10), (1, 15))
# The kinds of station that say no hours: the dance stations of Amsterdam and the Gooi, which are the night's; the folk music
# pirates, the etherpiraten, which are the evening's and the weekend's; and any other, which was on at all hours
DANCE = {'hifreak', 'laser', 'counterpoint', 'starpoint', 'nova', 'decibel', 'exclusief', 'jam', 'stad', 'city'}
FOLK = {'bandkraker', 'muziekfabriek', 'bluffer', 'montecarlo', 'hengst'}
NIGHT = re.compile(r'Nacht|Slapen')  # a show of the night's, by its name
PLAIN = re.compile(r'nonstop|test transmission|jingles|commercials', re.I)  # with nobody on it, or hardly


def sources():
    """The tapes, with what laying out a week needs."""
    out = list(tapes.every())
    for x in out:
        x['d'] -= x['lost']  # build.py leaves its dead air out
        x['date'] = datetime.date.fromisoformat(x['day']) if x['day'] else None
        x['on'] = x['hours'][0] * 60 if x['hours'] else None  # seconds after midnight
        x['eve'] = x['date'] - datetime.timedelta(days=1) if x['date'] and x['on'] is not None and x['on'] < DAWN * 3600 else x['date']
        x['from'] = (x['st'], x['eve'].isoformat()) if x['eve'] else None  # the station's day it's of, which goes on past midnight
        x['long'] = BREAK + LEAD + math.ceil(x['d'])
        x['tie'] = int(hashlib.sha1(x['key'].encode()).hexdigest()[:8], 16) / 2 ** 32  # settles equals, the same every time
        x['plain'] = 0.2 if PLAIN.search(x['t']) else 0
        made = (int(x['hold'][:2]), int(x['hold'][3:])) if x['hold'] else (x['date'].month, x['date'].day) if x['date'] else None
        x['own'] = datetime.date(2000, *made) if made and (x['hold'] or x['day'] in DAYS or made in CHRISTMAS | YEARS_END) else None  # the date it waits for
        x['festive'] = not x['own'] and (x['festive'] or bool(made) and (made >= FESTIVE[0] or made <= FESTIVE[1]))
        x['brief'] = x['d'] < tapes.SHORTEST and not x['own']  # for a gap of some minutes, whatever its hour
        x['eve_dow'] = x['dow'] if x['dow'] is None or x['eve'] == x['date'] else (x['dow'] - 1) % 7
        x['near'] = 0 if made is None or made not in CHRISTMAS | YEARS_END else 1 if made in {(12, 31), (1, 1)} else 3  # and by how many days it may miss it
        x['after'] = None  # the tape that a show's next one runs on from
    hours = sorted((x for x in out if x['from'] and x['on'] is not None and not x['brief']), key=lambda x: (*x['from'], x['date'], x['on']))
    for a, b in itertools.pairwise(hours):
        if a['from'] == b['from'] and a['t'] == b['t'] and -AGAIN <= (b['date'] - a['date']).days * DAY + b['on'] - a['on'] - a['d'] <= SAME_DAY:
            b['after'] = a['key']
    return out


def may(x, day):
    """Whether a tape can be on that day at all."""
    given = GIVEN.get(day.isoformat())
    if x['from'] and given == x['from'] or x['key'] in PUT.get(day.isoformat(), ()):
        return True
    if given and given[0] == x['st']:
        return False  # a station's day isn't mixed with others of its days
    if any((x['from'] and x['from'] == GIVEN.get(d) or x['key'] in PUT.get(d, ())) and 0 < (datetime.date.fromisoformat(d) - day).days < 7 * REST for d in {*GIVEN, *PUT}):
        return False  # it's kept for that day
    if x['festive'] and ALONE[1] < (day.month, day.day) < ALONE[0]:
        return False
    return not x['own'] or apart(x['eve'] or x['own'], day) <= x['near']


def season(x, day):
    """What its date adds on a day: the most on the date itself, a little for three weeks after; before it, it waits."""
    if not x['eve']:
        return 2 if x['own'] else 0
    if GIVEN.get(day.isoformat()) == x['from'] or x['day'] in DAYS:
        return 3
    if x['own']:
        return 2
    ahead = (x['eve'].replace(year=2000) - day.replace(year=2000)).days % 366
    if ahead == 0:
        return 0.9
    v = -0.35 if ahead <= 7 * REST and x['on'] is not None else 0.15 * max(0, 1 - (366 - ahead) / 21)
    return v - (0.25 if x['eve'].month == 12 and not datetime.date(2000, 11, 20) <= day.replace(year=2000) <= datetime.date(2000, 12, 27) else 0)  # Christmas is on its way in those


def weekday(x, day):
    """What the day of the week adds: a Saturday's tape on a Saturday, a Sunday's on a Sunday; a working day's on any of them."""
    if x['eve_dow'] is None:
        return 0
    a, b = x['eve_dow'], day.weekday()
    return 0.3 if a == b else 0.05 if max(a, b) < 5 else -0.25 if min(a, b) < 5 else -0.12


def rested(weeks):
    """What the weeks since a tape was last on add: the most where it never was."""
    return 0.35 if weeks is None else 0.3 * (min(weeks, 16) / 16) - 0.1


def suits(x, hour):
    """How well an hour suits a tape that doesn't give its own, by what its voices wish (good evening), its show's name or its
    kind of station: about 1 at most."""
    if x['part']:
        return 1.2 if hour // 6 == ('night', 'morning', 'afternoon', 'evening').index(x['part']) else 0.3
    if NIGHT.search(x['t']):
        return 1.1 if hour >= 23 or hour < 5 else 0.4
    if x['st'] in DANCE:
        return 1 if hour >= 21 or hour < 6 else 0.55
    if x['st'] in FOLK:
        return 1 if hour >= 18 or hour < 3 else 0.7
    return 0.85


class Plan:
    """What has been laid out, and when each tape was on."""

    def __init__(self, kept):
        self.tapes = sources()
        self.by = {x['key']: x for x in self.tapes}
        self.aired = {}
        for week, rows in kept.items():
            self.note(datetime.date.fromisoformat(week), rows)

    def note(self, first, rows):
        start = monday(first)
        for at, key, _, _ in rows:
            self.aired.setdefault(key, []).append(clock(start, at + DAWN * 60, AMSTERDAM).date())

    def rests(self, x, day):
        """The weeks between a day and the nearest one a tape is on, before it or after; None where there's none."""
        return min((abs((day - d).days) / 7 for d in self.aired.get(x['key'], ())), default=None)

    def timed(self, start, t0, end, hard, rest, before):
        """The tapes with their hours from t0 to end, and the gaps between: the way through them that scores best, as rows of
        (second, tape, into it, seconds)."""
        day = clock(start, t0 + 7200, AMSTERDAM).date()
        nodes = []
        put = PUT.get(day.isoformat(), {})
        for x in self.tapes:
            if x['key'] in put:
                hour = sum(int(v) * 3600 // 60 ** k for k, v in enumerate(put[x['key']].split(':')))
            elif x['on'] is None or x['brief'] or not may(x, day) and not may(x, day + datetime.timedelta(days=1)):
                continue
            else:
                hour = x['on']
            for n in (-1, 0, 1):
                on = datetime.datetime.combine(day + datetime.timedelta(days=n), datetime.time(), AMSTERDAM) + datetime.timedelta(seconds=hour)
                at = round((on.astimezone(datetime.timezone.utc) - start).total_seconds()) - BREAK - LEAD
                eve = day if n == 0 and hour >= DAWN * 3600 or n == 1 and hour < DAWN * 3600 else day + datetime.timedelta(days=-1 if at < t0 else 1)
                if t0 - x['long'] + LEFT < at < end - 1200 and may(x, eve):
                    weeks = self.rests(x, eve)
                    if weeks is None or weeks >= (40 if x['own'] else rest):
                        nodes.append((at, x, 9 if x['key'] in put else 1 + season(x, eve) + weekday(x, eve) + rested(weeks) - x['plain'] + 0.04 * x['tie']))
        nodes.sort(key=lambda n: (n[0], n[1]['key']))
        less = {}
        for _ in range(8):
            out, seen = self.way(nodes, t0, end, hard, less, before), {}
            for since, x, into, run in out:
                seen.setdefault(x['key'], []).append((run, since - into))
            twice = [(key, min(on)[1]) for key, on in seen.items() if len(on) > 1]  # the night's before and the night's to come
            if twice:
                nodes = [n for n in nodes if not any(n[1]['key'] == key and abs(n[0] - at) <= TRIM for key, at in twice)]
                continue
            hours = {}
            for _, x, _, run in out:
                if not x['own'] and GIVEN.get(day.isoformat()) != x['from']:
                    hours[x['st']] = hours.get(x['st'], 0) + run / 3600
            over = {st: h - MOST.get(st, 5) for st, h in hours.items() if h > MOST.get(st, 5)}
            if not over:
                break
            for st, h in over.items():
                less[st] = less.get(st, 0) + 0.05 * h + 0.05
        return out

    @staticmethod
    def way(nodes, t0, end, hard, less, before):
        """The best run through the nodes (when a tape's slot starts, the tape, what a minute of it is worth)."""
        def gap(secs):
            m = secs / 60
            return -0.2 * m if secs <= WAIT else GAP * m - max(0, 25 - m) * 1.2 - 4
        best = []  # the best way to have each of the nodes on: score, node before, seconds into the tape, seconds of its station's day by then, the tape, when it's on and over, its worth, whether its show is on without its first tape
        for at, x, w in nodes:
            w -= less.get(x['st'], 0)
            options = []  # the same, without the worth of the tape itself
            late = x['after'] not in (None, before and before['key'])
            if at >= t0 - TRIM:
                same = before is not None and before['from'] == x['from'] is not None
                options.append((gap(max(0, at - t0)) + x['d'] / 60 * ((0.12 if same else 0) - APART * late), None, 0, x['d'], max(at, t0), late))
            elif x['d'] - (t0 - at) >= LEFT:
                options.append((-APART * late * (x['d'] - t0 + at) / 60, None, t0 - at, x['d'] - t0 + at, t0, late))
            for j, b in enumerate(best):
                if b is None:
                    continue
                score, _, _, ran, y, yat, yends, yw, late = b
                over = yends - at
                follows = x['from'] == y['from'] is not None
                if yat >= at or yends >= at + x['long']:
                    continue
                if over <= 0:
                    v, into = score + gap(-over), 0
                elif over <= (AGAIN if follows else TRIM) and at - yat >= 1200:
                    v, into = score - over / 60 * yw, 0
                elif x['d'] - over >= LEFT and (follows or x['day'] not in DAYS):  # those are heard from their start
                    v, into = score, over
                else:
                    continue
                on = ran + x['d'] - into if follows and -over <= 1800 else x['d'] - into
                if on > x['d'] - into:
                    v += (x['d'] - into) / 60 * (0.15 if on <= SAME or w > 2 else -0.3) + 8
                elif x['st'] == y['st']:
                    v -= 0.1 * (x['d'] - into) / 60
                late = x['after'] is not None and (x['after'] != y['key'] or late)
                options.append((v - APART * late * (x['d'] - into) / 60, j, into, on, at + into, late))
            if options:
                v, j, into, on, since, late = max(((v + (x['d'] - into) / 60 * w - 8 - 0.12 * into / 60, j, into, *more) for v, j, into, *more in options), key=lambda o: o[0])
                best.append((v, j, into, on, x, since, since + x['long'] - into, w, late))
            else:
                best.append(None)
        last, out = (gap(end - t0), None), []
        for j, b in enumerate(best):
            if b is None:
                continue
            over = b[6] - end
            if hard and over > 0 and end - b[5] < 1200:
                continue
            v = b[0] + (gap(-over) if over <= 0 else -over / 60 * b[7] if hard else 0)
            if v > last[0]:
                last = (v, j)
        j, stop = last[1], end if hard else math.inf
        while j is not None:
            _, k, into, _, x, since, ends, *_ = best[j]
            out.append((since, x, into, x['d'] - into - max(0, ends - stop)))
            j, stop = k, since if into == 0 else math.inf
        return out[::-1]

    def fill(self, start, t, end, hard, rest, room, out_now, spent, before, after):
        """Tapes without hours from t to end, and brief ones for what's too short for another (room, in seconds), by a search that
        keeps the best ways so far: rows, and when the last is over."""
        pool, brief = [], []
        day = (clock(start, t + 3600, AMSTERDAM) - datetime.timedelta(hours=DAWN)).date()
        for x in self.tapes:
            if x['on'] is not None and not x['brief'] or x['key'] in out_now or not may(x, day):
                continue
            weeks = self.rests(x, day)
            if weeks is not None and weeks < (40 if x['own'] else max(1, rest - 3) if x['brief'] else rest):
                continue
            worth = 0.5 * season(x, day) + rested(weeks) - x['plain'] + 0.06 * x['tie'] + 0.5 * weekday(x, day)
            if x['brief']:
                brief.append((worth - 0.1 * max(0, rest - (weeks or 99)) - 0.1 * x['en'], x))
            else:
                fair = self.share[x['st']] / REST
                pool.append((worth - 0.3 * min(1, max(0, spent.get(x['st'], 0) - 0.8 * fair) / (0.6 * fair + 1)), x))
        ways, best, looked = [(0.0, t, ())], None, {}
        for _ in range(16 + (end - t) // 3600):
            ahead = []
            for score, at, run in ways:
                left = end - at
                hour = clock(start, at + 1800, AMSTERDAM).hour
                if hour not in looked:
                    looked[hour] = sorted(((w + suits(x, hour), x) for w, x in pool), key=lambda p: -p[0])
                last, tried = run[-1][1]['st'] if run else before, 0
                for v, x in [*looked[hour], *(((w + 0.85, x) for w, x in brief) if left < room else ())]:
                    if tried == LOOK and not x['brief'] or any(x is r[1] for r in run):
                        continue
                    need, cut = x['long'], 0
                    if hard and need > left:
                        cut = need - left
                        if cut > (60 if x['brief'] and not x['plain'] else 0.3 * x['d'] if left < 3000 else 900) or left < 600 and not x['brief']:
                            continue
                    same = sum(r[3] for r in run if r[1]['st'] == x['st']) + x['d']
                    if same > ONCE and same > x['d']:
                        continue
                    tried += 1
                    beside = x['st'] in (last, after if need >= left - WAIT else None)
                    v += 0.5 if x['brief'] and last == after == x['st'] else -0.2 if beside else 0
                    way = (score + (need - cut) / 60 * v - 6 - cut / 60 * 0.3, at + need - cut, (*run, (at, x, 0, x['d'] - cut)))
                    over = end - way[1]
                    if over <= WAIT or hard and over < 1500:  # this one's there: it takes no room from those on their way
                        mark = way[0] - 0.03 * max(0, over) - 0.2 * max(0, over - 300)  # the jingles between two tapes last six minutes at most
                        if best is None or mark > best[0]:
                            best = (mark, way[2], way[1])
                    if over > WAIT:
                        ahead.append(way)
            if not ahead:
                break
            ahead.sort(key=lambda w: -(w[0] - 1.1 * (w[1] - t) / 60))
            ways, seen = [], {}
            for w in ahead:
                k = (w[1] // 600, w[2][-1][1]['st'])
                if seen.get(k, 0) < 2 and len(ways) < BEAM:
                    seen[k] = seen.get(k, 0) + 1
                    ways.append(w)
        return (list(best[1]), best[2]) if best else None

    def stretch(self, start, t0, end, limit, spent, before):
        """The rows from t0 to end: tapes with their hours, and others in the gaps. The night's last gap runs on to where the
        next day's tapes with their hours begin, when that's in its first hours, unless the week ends first (limit)."""
        hard = end == limit
        laid = self.timed(start, t0, end, hard, REST, before)
        out, now = [], {x['key'] for _, x, _, _ in laid}
        over = laid[-1][0] + BREAK + LEAD + laid[-1][3] if laid else t0
        if not hard and over < end - WAIT:
            morning = self.timed(start, end, min(end + DAY, limit), end + DAY >= limit, REST, laid[-1][1] if laid else before)
            if morning and morning[0][0] < end + MORNING:
                end, hard = morning[0][0], True
                now |= {x['key'] for _, x, _, _ in morning}
        for row in [*laid, None]:
            until = row[0] if row else end
            last, previous = not row, out[-1][1] if out else before
            if until - t0 > (SAME_DAY if row and previous and row[1]['from'] == previous['from'] is not None else WAIT):
                found = None
                for rest, room in ((r, m) for r in range(REST, SHORT - 1, -1) for m in (1500, 2700)):
                    way = self.fill(start, t0, until, hard or not last, rest, room, now, spent, out[-1][1]['st'] if out else before and before['st'], row and row[1]['st'])
                    found = way if way and (not found or way[1] > found[1]) else found
                    if found and until - found[1] <= MOST_LEFT:
                        break
                if found:
                    for r in found[0]:
                        out.append(r)
                        now.add(r[1]['key'])
                        spent[r[1]['st']] = spent.get(r[1]['st'], 0) + r[3] / 3600
                    t0 = found[1]
                elif until - t0 > 1500:
                    print(f'plan: nothing fits {clock(start, t0, AMSTERDAM):%a %d %b %H:%M}, {(until - t0) / 60:.0f} minutes', file=sys.stderr)
            if row:
                out.append(row)
                t0 = int(row[0] + BREAK + LEAD + row[3] + 0.999)
        return out, max(t0, end if hard else 0)

    def week(self, first, fixed=()):
        """A week's rows, around those that stand (fixed)."""
        start = monday(first)
        end = round((monday(first + datetime.timedelta(days=7)) - start).total_seconds())
        self.share = {}
        for x in self.tapes:
            if x['on'] is None and not x['brief']:
                self.share[x['st']] = self.share.get(x['st'], 0) + x['d'] / 3600
        rows, t, spent, before = [], 0, {}, None
        for stand in [*sorted(fixed), None]:
            until = stand[0] if stand else end
            while until - t > WAIT:
                stop = min(until, ((t + WAIT) // DAY + 1) * DAY)
                if stand and until - stop < MORNING:
                    stop = until  # a tape of the night mustn't run over the one that stands in the morning
                laid, at = self.stretch(start, t, stop, until, spent, before)
                for a, x, into, run in laid:
                    rows.append([round(a), x['key'], round(into), round(run, 1)])
                self.note(first, rows[-len(laid):] if laid else [])
                before = laid[-1][1] if laid else before
                if at <= t:
                    break
                t = at
            if stand:
                rows.append(list(stand))
                before = self.by.get(stand[1])
                t = int(stand[0] + BREAK + LEAD + stand[3] + 0.999)
        return rows


def load():
    if not os.path.exists(WEEKS):
        return {}
    with open(WEEKS, encoding='utf-8') as f:
        return json.load(f)


def save(weeks):
    """The weeks as they're kept: a line a row, for their changes to be read."""
    with open(WEEKS, 'w', encoding='utf-8') as f:
        f.write('{\n' + ',\n'.join(json.dumps(w) + ': [\n  ' + ',\n  '.join(json.dumps(r, ensure_ascii=False) for r in rows) + '\n]' for w, rows in weeks.items()) + '\n}\n')


def mend(first, bad):
    """A week laid out again only where the tapes named are, the rest as it stands."""
    weeks = load()
    if (lost := set(bad) - {r[1] for r in weeks[first]}):
        sys.exit(f'plan: not in the week of {first}: {sorted(lost)}')
    stand = [r for r in weeks[first] if r[1] not in bad]
    plan = Plan(weeks | {first: stand})
    plan.tapes = [x for x in plan.tapes if x['key'] not in bad]
    weeks[first] = plan.week(datetime.date.fromisoformat(first), stand)
    save(weeks)


def main(first, last):
    weeks = {k: v for k, v in load().items() if k < first}
    plan, k = Plan(weeks), datetime.date.fromisoformat(first)
    while k.isoformat() <= last:
        weeks[k.isoformat()] = plan.week(k)
        k += datetime.timedelta(days=7)
    save(weeks)
    return weeks


if __name__ == '__main__':
    if sys.argv[1:2] == ['--mend'] and len(sys.argv) > 3:
        mend(sys.argv[2], sys.argv[3:])
    elif len(sys.argv) == 3 and all(re.fullmatch(r'\d{4}-\d\d-\d\d', a) for a in sys.argv[1:]):
        main(*sys.argv[1:])
    else:
        sys.exit(__doc__)
