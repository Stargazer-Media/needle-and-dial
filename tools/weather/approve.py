#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Puts the stations' weather on the air once the owner has OK'd it (docs/weather.md): lists each day's recordings in
catalog/weather.json, which the weekend job's snapshot of a week takes in (tools/ndlib.py weather_week), and the build
fetches the files it names from the weather-audio branch (tools/build.py).

A report goes in only as its copy stands: recorded from the text now in weather/KEY.md. A day already listed is
replaced, for the stations asked for.

  python3 tools/weather/approve.py --days 2027-01-11..2027-02-28 [--only rocket,saddle] [--shelf DIR]
"""
import argparse, json, os, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import reports  # noqa: E402
import shelf  # noqa: E402

NOTE = ("The stations' weather, by the day it airs in each station's own city: a report a station, 'file|seconds|date', its "
        "recording on the weather-audio branch, where its voice ends, and the date it's about. Put here by "
        "tools/weather/approve.py once the owner has OK'd it (docs/weather.md).")


def approve(days, keys, where, catalog=shelf.CATALOG):
    """The days' reports into catalog/weather.json, or the reasons none went in."""
    bad, new = [], {}
    for key in keys:
        c, cb = reports.read(key)
        bad += [f'weather/{key}.md: {x}' for x in cb]
        have = shelf.recorded(where, key, c) if not cb else {}
        for day in days:
            if day in have:
                new.setdefault(day, {})[key] = f"{have[day]['file']}|{have[day]['voice'][1]}|{have[day]['as']}"
            elif not cb:
                bad.append(f'{key} {day}: ' + ('not recorded from the copy as it stands' if day in c['days'] else f'no report in weather/{key}.md'))
    if bad:
        return bad
    d = {}
    if os.path.exists(catalog):
        with open(catalog, encoding='utf-8') as f:
            d = json.load(f)['d']
    order = reports.stations()
    for day, x in new.items():
        all_ = {**d.get(day, {}), **x}
        d[day] = {key: all_[key] for key in order if key in all_}
    with open(catalog, 'w', encoding='utf-8') as f:
        json.dump({'note': NOTE, 'd': dict(sorted(d.items()))}, f, ensure_ascii=False, indent=1)
        f.write('\n')
    return []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--days', required=True)
    ap.add_argument('--only', default='', help='the stations, by key, separated by commas (default: every one with weather)')
    ap.add_argument('--shelf', help='the weather-audio branch, fetched (shelf.py get; default: fetched now)')
    a = ap.parse_args()
    days, keys = reports.days_of(a.days), list(filter(None, a.only.split(','))) or reports.stations()
    with tempfile.TemporaryDirectory() as t:
        if not a.shelf:
            shelf.store.get_all(t, shelf.BRANCH)
        bad = approve(days, keys, a.shelf or t)
    if bad:
        sys.exit('\n'.join(['Nothing put on the air:'] + bad[:40] + ([f'... and {len(bad) - 40} more'] if len(bad) > 40 else [])))
    print(f'catalog/weather.json: {len(days)} days of {len(keys)} stations on the air')


if __name__ == '__main__':
    main()
