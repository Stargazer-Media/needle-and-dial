#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Where the stations' weather is kept once it's recorded: the weather-audio branch, not main, as the news's recordings
are on theirs (tools/news/store.py, whose rules these are). A report is some 150 KB, and there are twelve a day. The
branch holds, a station at a time, the recordings of the days still to air and of the last few, those a week drafted and
not yet over names, and what's known of each (KEY.json, tools/weather/record.py's). catalog/weather.json on main names
the ones that air (tools/weather/approve.py), and the build fetches those (tools/build.py), each checked against the hash
in its name, from the branch or, failing that, from the copy the site serves.

The workflow that records them (.github/workflows/weather.yml) gives each station a job of its own, and the branch is
replaced with what all of them leave, so:

  python3 tools/weather/shelf.py get DIR          # the branch as it is, into a directory
  python3 tools/weather/shelf.py todo DIR [KEY ...]   # "stations=[...]", those with a report the branch hasn't recorded as
                                                      # its copy stands (weather/KEY.md)
  python3 tools/weather/shelf.py rest DIR OUT KEY ...  # the other stations' recordings, as they are, into OUT
"""
import datetime, json, os, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'news'))
sys.path.insert(0, HERE)
import reports  # noqa: E402
import store  # noqa: E402

BRANCH = 'weather-audio'
CATALOG = os.path.join(ROOT, 'catalog', 'weather.json')


def first_day(today=None):
    """The earliest day whose recordings stay: a week whose snapshot is late still finds its weather."""
    return ((today or store.eastern_today()) - datetime.timedelta(days=store.KEEP_DAYS)).isoformat()


def aired(catalog=None):
    """The files catalog/weather.json names, by day."""
    p = catalog or CATALOG
    if not os.path.exists(p):
        return {}
    with open(p, encoding='utf-8') as f:
        return {dy: {e.split('|')[0] for e in x.values()} for dy, x in json.load(f).get('d', {}).items()}


def drafted(today, snapshots=None):
    """The files named by the weeks drafted (snapshots/) and not yet over: a report recorded and approved again after its
    week was drafted leaves the draft naming the recording before."""
    from ndlib import weather_files
    out, where = set(), snapshots or os.path.join(ROOT, 'snapshots')
    for name in sorted(os.listdir(where)):
        if name.endswith('.json') and datetime.date.fromisoformat(name[:10]) + datetime.timedelta(days=7) > today:
            with open(os.path.join(where, name), encoding='utf-8') as f:
                out |= weather_files(json.load(f)['catalog'])
    return out


def manifest(where, key):
    """What the branch's copy in a directory has of a station: {'days': {day: entry}}."""
    p = os.path.join(where, key + '.json')
    if not os.path.exists(p):
        return {'days': {}}
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def recorded(where, key, c):
    """The days of a station's reports recorded from the copy as it stands (reports.hash_of), with their entries."""
    return {day: e for day, e in manifest(where, key)['days'].items()
            if day in c['days'] and e.get('copy') == reports.hash_of(c, day) and os.path.exists(os.path.join(where, e['file']))}


def still_named(where, key, today=None, catalog=None, snapshots=None):
    """A station's files that what's on the air names, or a week drafted, whatever its copy has come to since."""
    today = today or store.eastern_today()
    first = first_day(today)
    named = {f for dy, fs in aired(catalog).items() if dy >= first for f in fs} | drafted(today, snapshots)
    return {f for f in named if f.startswith(f'wx-{key}-') and os.path.exists(os.path.join(where, f))}


def todo(where, keys=(), today=None):
    """The stations with a report, from the first day kept on, that the branch hasn't recorded as its copy stands."""
    out, first = [], first_day(today)
    for key in keys or reports.stations():
        c, bad = reports.read(key)
        if bad:
            sys.exit('\n'.join([f'weather/{key}.md:'] + bad))
        if {day for day in c['days'] if day >= first} - set(recorded(where, key, c)):
            out.append(key)
    return out


def rest(where, out, keys, today=None, catalog=None, snapshots=None):
    """The recordings of the stations not in keys, as they are: from the first day kept on, and the files still named."""
    os.makedirs(out, exist_ok=True)
    first, n = first_day(today), 0
    for name in sorted(os.listdir(where)) if os.path.isdir(where) else []:
        key = name[:-5]
        if not name.endswith('.json') or key in keys:
            continue
        m = manifest(where, key)
        m['days'] = {day: e for day, e in m['days'].items() if day >= first}
        for f in {e['file'] for e in m['days'].values()} | still_named(where, key, today, catalog, snapshots):
            shutil.copyfile(os.path.join(where, f), os.path.join(out, f))
            n += 1
        with open(os.path.join(out, name), 'w', encoding='utf-8') as f:
            json.dump(m, f, ensure_ascii=False, indent=1)
    return n


def main():
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == 'get':
        store.get_all(a[1], BRANCH)
    elif len(a) >= 2 and a[0] == 'todo':
        print('stations=' + json.dumps(todo(a[1], a[2:])))
    elif len(a) >= 3 and a[0] == 'rest':
        print(rest(a[1], a[2], a[3:]), 'recordings kept as they are')
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
