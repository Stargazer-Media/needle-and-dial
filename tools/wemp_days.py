#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""WEMP's programs chosen for a day (research/wemp/days.json): Holy Thursday to Easter Monday of 2027, by 1999's calendar,
whose Easter is 4 April (the owner's OK of the lineup, 28 Dec 2026).

The drafters (tools/wemp_draft.py, wemp_weekdays.py, wemp_weekends.py) pick a show for each of the week's hours by its date
and the calendar. over() puts the chosen ones in their hours instead, once a week is drafted (tools/wemp_week.py), from
whatever year they are: a slot of the drafters' that shares an hour with one goes, all of it, so a day's chosen programs
have to fill the hours of each slot they take (empty() says where they don't). aired() counts their days among those that
have aired, so that no drafter gives another week one of them, before its day or after it.

A chosen slot is as the drafters' are: its recordings whole, in order, until their own breaks have been checked
(research/wemp/breaks.json), and from then on laid out on those (wemp_points.relaid()). One that runs on past the week's
end, Sunday's from 10 PM, has its last hour in the next week's first.
"""
import datetime as dt
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import ndlib  # noqa: E402  (the schedule's weeks, counted as the page counts them)
import wemp_points as WP  # noqa: E402  (what a catalog has aired)

DAYS = os.path.join(ROOT, 'research', 'wemp', 'days.json')
REPLAY = ' (replay)'  # what a title says where a show plays a second time (tools/wemp_weekends.py's replayed())


def read(path=DAYS):
    """The chosen programs, {day: [[from, to, show, its date, its recordings], ...]}, each with its recordings: one that
    plays again has the first one's, their titles saying so."""
    with open(path, encoding='utf-8') as f:
        days = {d: xs for d, xs in json.load(f).items() if d != '_'}
    out = {}
    for d, xs in days.items():
        had = {}
        for a, e, sh, date, recs in xs:
            again = [[*r[:3], r[3] + REPLAY, *r[4:]] for r in had[sh, date]] if not recs else recs
            had.setdefault((sh, date), again)
            out.setdefault(d, []).append([a, e, sh, date, again])
    return out


def slots(monday, days):
    """The chosen programs of the week of monday (a date), as slots in the catalog's form, in time order."""
    from wemp_weekends import span  # it imports what this module's callers do
    k, out = ndlib.date_week(monday.isoformat()), []
    end = int((ndlib.week_start(k + 1) - ndlib.week_start(k)).total_seconds())
    for d, xs in days.items():
        n = (dt.date.fromisoformat(d) - monday).days
        for a, e, sh, date, recs in xs if -1 <= n < 7 else ():
            a, e = span(monday, n, a, e)
            if a < end and e > 0:
                out.append({'a': max(0, a), 'e': min(e, end), 'sh': sh, 'dt': date,
                            'p': [{'i': i, 'e': f'{f}|{secs}|{title}', **({'dt': own[0]} if own else {})} for i, f, secs, title, *own in recs]})
    return sorted(out, key=lambda s: s['a'])


def over(drafted, monday, days):
    """A week's drafted slots with the chosen ones in their hours: (the week's slots, in time order; the chosen among them;
    the drafted ones that gave way)."""
    chosen = slots(monday, days)
    gone = [s for s in drafted if any(s['a'] < c['e'] and c['a'] < s['e'] for c in chosen)]
    return sorted([s for s in drafted if s not in gone] + chosen, key=lambda s: s['a']), chosen, gone


def empty(chosen, gone):
    """The hours a drafted slot gave up that no chosen one fills: [(from, to), ...] in seconds into the week."""
    out = []
    for s in gone:
        t = s['a']
        for c in chosen:
            if c['a'] > t and t < s['e']:
                out.append((t, min(c['a'], s['e'])))
            t = max(t, c['e'])
        if t < s['e']:
            out.append((t, s['e']))
    return out


def aired(path, monday, sunday_show, days=None):
    """wemp_points.aired(), with every chosen program's days among the used, each with the Monday of its week: what a week's
    drafters may not pick."""
    used, sunday = WP.aired(path, monday, sunday_show)
    for d, xs in (read() if days is None else days).items():
        day = dt.date.fromisoformat(d)
        week = (day - dt.timedelta(days=day.weekday())).isoformat()
        for _a, _e, sh, date, recs in xs:
            for dated in {date, *(r[4] for r in recs if len(r) > 4)}:
                used.setdefault(sh, {}).setdefault(dated, week)
    return used, sunday
