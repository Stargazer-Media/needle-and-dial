#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""The figures behind the stations' period weather (docs/weather.md): what NOAA has for each station's city on the dates its
reports are about, kept in weather/facts.json, which the reports are checked against (tools/weather/reports.py).

Two of NOAA's records, both in its open data on Amazon's S3, and both free of copyright:

  - The daily one (GHCN-Daily), by a weather station's own number: each date's high and low, its rain and snow, and the
    snow on the ground. It has every date the reports are about.
  - The hourly one (the Integrated Surface Database), from 1954 on for these cities: the sky in eighths, the wind and
    what was falling, by local hours. A station whose year has none says nothing of the sky or the wind.

Each station's file, weather/KEY.md, names its records and its year at the top.

A night's low is the next date's, as a daily record gives it, since the coldest hour is usually just before dawn. But a front
can bring the next date's low the evening after, and then the night in between never got near it. So where the hours say
so the night has the hours' own low, and where there are no hours and the days around say it's likely, none ("?").

  python3 tools/weather/facts.py 2027-03-01..2027-03-28 [--only rocket,saddle]   # print the figures to write from
  python3 tools/weather/facts.py --save                                          # weather/facts.json, for every report written

NOAA's files (2 to 5 MB a city) are kept in the cache directory (--cache) between runs.
"""
import argparse, collections, csv, datetime, gzip, json, math, os, re, sys, tempfile, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import reports  # noqa: E402

FACTS = os.path.join(reports.COPY, 'facts.json')
DAILY = 'https://noaa-ghcn-pds.s3.amazonaws.com/csv/by_station/{}.csv'
HOURLY = 'https://noaa-isd-pds.s3.amazonaws.com/data/{1}/{0}-{1}.gz'
NOTE = ("What NOAA recorded in each station's city on the dates its weather reports are about (tools/weather/facts.py): high and "
        "low in Fahrenheit, rain and snow in inches ('T', a trace: too little to measure), snow on the ground, and the night's low, "
        "from that evening to the next morning ('?': the next date's low probably came later); with what else was seen and the "
        "strongest gust, where the year's record has them. Where there's an hourly record, "
        "the sky (eighths covered), the wind (miles an hour, mean and most), what was seen and the temperatures, overnight, morning, "
        "afternoon and evening, some at the city's airport, a few degrees from the daily record's own.")
ALSO = {'WT01': 'fog', 'WT02': 'fog', 'WT03': 'thunder', 'WT04': 'sleet', 'WT05': 'hail', 'WT06': 'ice', 'WT08': 'haze', 'WT14': 'drizzle', 'WT16': 'rain', 'WT18': 'snow', 'WT22': 'fog'}
GUSTS = ('WSFG', 'WSF5', 'WSFM', 'WSF2', 'WSF1')  # the strongest gust, the fastest mile, or the fastest minutes, as each year's record has it
PARTS = [('overnight', 0, 6), ('morning', 6, 12), ('afternoon', 12, 18), ('evening', 18, 24)]
COMPASS = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW']
DAY = datetime.timedelta(1)


def fetch(url, cache):
    """A file of NOAA's, from the cache or else downloaded into it."""
    p = os.path.join(cache, os.path.basename(url))
    if not os.path.exists(p):
        os.makedirs(cache, exist_ok=True)
        with urllib.request.urlopen(url, timeout=120) as r, open(p + '.part', 'wb') as f:
            f.write(r.read())
        os.replace(p + '.part', p)
    return p


def fahrenheit(tenths):
    return round(tenths / 10 * 9 / 5 + 32)


def daily(station, cache):
    """The daily record: {date: {element: (value, mark)}}, without the values NOAA's own checks failed."""
    out = collections.defaultdict(dict)
    with open(fetch(DAILY.format(station), cache), newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            if (r['ELEMENT'] in ('TMAX', 'TMIN', 'PRCP', 'SNOW', 'SNWD', *GUSTS) or r['ELEMENT'] in ALSO) and not r['Q_FLAG']:
                out[r['DATE']][r['ELEMENT']] = (int(r['DATA_VALUE']), r['M_FLAG'])
    return out


def day_of(rec, x):
    """One date of the daily record: [high, low, rain, snow, snow on the ground], None where it has nothing."""
    r = rec.get(x.strftime('%Y%m%d'), {})

    def amount(k, per, places):
        if k not in r:
            return None
        v, mark = r[k]
        return 'T' if mark == 'T' else round(v / per, places)
    return [fahrenheit(r[k][0]) if k in r else None for k in ('TMAX', 'TMIN')] + [amount('PRCP', 254, 2), amount('SNOW', 25.4, 1), amount('SNWD', 25.4, 0)]


def seen(code):
    """What an hour's weather code says was seen, in a word, or None."""
    c = int(code)
    for word, codes in (('smoke', (4,)), ('haze', (5,)), ('fog', (10, 11, 12, *range(40, 50))), ('thunder', (13, 17, 29, *range(91, 100))),
                        ('dust', (6, 7, 8, 9, *range(30, 36))), ('blowing snow', range(36, 40)), ('drizzle', range(50, 60)), ('freezing rain', (66, 67)),
                        ('rain and snow', (68, 69, 83, 84)), ('rain', (*range(60, 66), 80, 81, 82)), ('sleet', (79,)), ('snow', (*range(70, 79), 85, 86)),
                        ('hail', range(87, 91))):
        if c in codes:
            return word


def hourly(station, year, off, cache):
    """The hourly record by local date and part of the day: (hour, temperature, wind from, wind speed, sky, what was seen)."""
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    with gzip.open(fetch(HOURLY.format(station, year), cache), 'rt', encoding='latin-1') as f:
        for ln in f:
            t = datetime.datetime.strptime(ln[15:27], '%Y%m%d%H%M') + datetime.timedelta(hours=off)
            more = ln[105:]
            total = re.search(r'GF1(\d\d)', more)  # the sky's total cover, or else its thickest layer's
            sky = int(total[1]) if total and total[1] != '99' else None
            if sky is None:
                layers = [int(x) for x in re.findall(r'GA\d(\d\d)\d', more) if x != '99'] or [{0: 0, 1: 2, 2: 4, 3: 6}.get(int(x), 8) for x in re.findall(r'GD\d(\d)\d\d\d', more) if x != '9']
                sky = max(layers) if layers else None
            what = {seen(x) for x in re.findall(r'(?:MW\d|AW\d)(\d\d)\d', more)} - {None}
            obs = (t.hour, None if ln[87:92] == '+9999' else int(ln[87:92]) / 10 * 9 / 5 + 32, None if ln[60:63] == '999' else int(ln[60:63]),
                   None if ln[65:69] == '9999' else int(ln[65:69]) / 10 * 2.23694, sky, what)
            for part, a, b in PARTS:
                if a <= t.hour < b:
                    out[t.date()][part].append(obs)
    return out


def part_of(obs):
    """A part of a day in the hourly record: ['sky', 'wind mean most', 'what was seen', 'temperatures'], as "2/8", "SW 9 14",
    "rain, fog", "44-51"."""
    skies = [o[4] for o in obs if o[4] is not None]
    winds = [o for o in obs if o[3] is not None]
    blowing = [o for o in winds if o[2] is not None]
    e, n = (sum(o[3] * f(math.radians(o[2])) for o in blowing) for f in (math.sin, math.cos))
    way = COMPASS[round(math.degrees(math.atan2(e, n)) % 360 / 45) % 8] if abs(e) + abs(n) > 0.1 else 'calm'
    what, temps = collections.Counter(w for o in obs for w in o[5]), [o[1] for o in obs if o[1] is not None]
    return [f'{sum(skies) / len(skies):.0f}/8' if skies else '', f'{way} {sum(o[3] for o in winds) / len(winds):.0f} {max(o[3] for o in winds):.0f}' if winds else '',
            ', '.join(w for w, _ in what.most_common()), f'{min(temps):.0f}-{max(temps):.0f}' if temps else '']


def night_of(rec, hrs, x, same):
    """The low from the evening of x to the next morning: the next date's, unless the hours, or without them the days
    around, say that one came later (None: later, and nothing says what the night's own was)."""
    low, was, after = (day_of(rec, x + DAY * n)[1] for n in (1, 0, 2))
    if low is None:
        return None
    if hrs is None:  # well below the morning before's, with the date after as cold: probably the front came by day
        return None if None not in (was, after) and low < was - 6 and after <= low + 7 else low
    temps = lambda d, parts, ok=lambda h: True: [o[1] for p in parts for o in hrs[d][p] if o[1] is not None and ok(o[0])]  # noqa: E731
    evening, dawn, later = temps(x, ('evening',)), temps(x + DAY, ('overnight', 'morning'), lambda h: h < 10), temps(x + DAY, ('afternoon', 'evening'))
    if not dawn or not evening:
        return low
    own = round(min(evening + dawn))
    return own if (later and min(later) < min(dawn) - 1.5) or (same and abs(own - low) > 4) else low


def figures(c, dates, cache):
    """NOAA's figures for a station's dates, as weather/facts.json has them."""
    rec, out = daily(c['record'], cache), {}
    hours = {y: hourly(c['hours'][0], y, c['hours'][1], cache) for y in sorted({x.year for x in dates})} if c['hours'] else {}
    same = bool(c['hours']) and c['record'].endswith(c['hours'][0].split('-')[1])
    for x in sorted(dates):
        hrs = hours.get(x.year)
        hi, lo, rain, snow, ground = day_of(rec, x)
        r = rec.get(x.strftime('%Y%m%d'), {})
        also, gust = sorted({ALSO[k] for k in r if k in ALSO}), max((round(r[k][0] / 10 * 2.23694) for k in GUSTS if k in r), default=None)
        out[x.isoformat()] = {'hi': hi, 'lo': lo, 'rain': rain, 'snow': snow, 'ground': ground, 'night': '?' if (n := night_of(rec, hrs, x, same)) is None else n,
                              **({'seen': also} if also else {}), **({'gust': gust} if gust else {}),
                              **({'hours': [part_of(hrs[x][p]) for p, _, _ in PARTS]} if hrs is not None else {})}
    return out


def line(x, f):
    """A date's figures for reading: python3 tools/weather/facts.py DAYS."""
    out = f"{x} {datetime.date.fromisoformat(x):%a} high {f['hi']} low {f['lo']} night {f['night']} rain {f['rain']} snow {f['snow']} ground {f['ground']}" + (f", gust {f['gust']}" if f.get('gust') else '') + (f", {', '.join(f['seen'])}" if f.get('seen') else '')
    for (part, _, _), (sky, wind, what, temps) in zip(PARTS, f.get('hours', []), strict=False):
        out += f'\n    {part}: {temps}, sky {sky}, wind {wind}' + (f', {what}' if what else '')
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('days', nargs='?', help='the days the reports air: 2027-03-01..2027-03-28, or days separated by commas')
    ap.add_argument('--only', default='', help='stations, by key, separated by commas')
    ap.add_argument('--save', action='store_true')
    ap.add_argument('--cache', default=os.path.join(tempfile.gettempdir(), 'nd-noaa'))
    a = ap.parse_args()
    if bool(a.days) == a.save:
        sys.exit(__doc__)
    only = set(filter(None, a.only.split(',')))
    keep = {}
    for key in reports.stations():
        c, bad = reports.read(key)
        if bad:
            sys.exit('\n'.join([f'weather/{key}.md:'] + bad))
        if a.save:  # every date a report is about or can look ahead to, a station's first to its last
            at = {datetime.date.fromisoformat(d['as']) + DAY * n for d in c['days'].values() for n in range(-1, 3)}
            at |= {reports.as_of(c, reports.plus(day, 1)) for day in c['days']}  # and tomorrow's own, where a new year starts with the week
            keep.setdefault(c['record'], {}).update(figures(c, at, a.cache))
        elif not only or key in only:
            print(f"== {key}: {c['title']}")
            for x, f in figures(c, {reports.as_of(c, d) for d in reports.days_of(a.days)}, a.cache).items():
                print(line(x, f))
    if a.save:
        with open(FACTS, 'w', encoding='utf-8') as f:
            f.write(json.dumps({'note': NOTE}, ensure_ascii=False)[:-1] + ',\n "d": {\n' + ',\n'.join(
                f' {json.dumps(r)}: {{\n' + ',\n'.join(f'  {json.dumps(x)}: {json.dumps(v)}' for x, v in sorted(ds.items())) + '\n }' for r, ds in sorted(keep.items())) + '\n}}\n')
        print(f"weather/facts.json: {', '.join(f'{r} {len(ds)} dates' for r, ds in sorted(keep.items()))}")


if __name__ == '__main__':
    main()
