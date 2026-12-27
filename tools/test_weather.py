#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""The stations' period weather: its reports, its recordings and what goes on the air (tools/weather/, docs/weather.md):
python3 tools/test_weather.py. Where the reports go in a station's week is tools/test_weather.js's.

1. The copy: every report in weather/ reads whole and agrees with NOAA's figures (weather/facts.json); one with a wrong
   temperature, amount of rain, sky, wind, weekday or date is caught, and so is a dry day called wet or a wet one dry,
   and one too long for its station's gaps.
2. The dates: a report is about its day's date in its station's year, the Jukebox's in the year it plays that week, and
   29 February is the 28th in a year without one. Years as they're said.
3. The shelf (the weather-audio branch): a report recorded from other copy, said another way or for another length is to
   be recorded again, and only that station's are; the others' stay as they are, but for days long past; a file on the
   air or in a drafted week stays though its copy has changed.
4. Approval: a day goes in as 'file|seconds|date', the engine's format, only as its copy stands; the other stations'
   and days' entries stay. What's in catalog/weather.json is about its date, from a file named for it.
5. A week's snapshot takes its own days and the Sunday before, and none where it has no day of its own.
6. What a recognizer writes is held to the copy word for word, a figure as it's said, and "January 12" is no mistake
   for "January twelfth".
7. The words to look at before a batch is recorded: those a dictionary says two ways, and those none has.
8. A reading past the longest it may run, the news's or the weather's, is made again a little quicker, 1.06 times at most.
"""
import contextlib, datetime, io, json, os, pathlib, sys, tempfile
from types import SimpleNamespace
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tools' / 'voices'))
sys.path.insert(0, str(ROOT / 'tools' / 'weather'))
import approve  # noqa: E402
import listen  # noqa: E402
import ndlib  # noqa: E402
import package  # noqa: E402
import reports  # noqa: E402
import shelf  # noqa: E402
import sounds  # noqa: E402

fail = 0


def check(ok, msg):
    global fail
    if not ok:
        fail += 1
        print('FAIL', msg)


# 1. The copy
facts = json.loads((ROOT / 'weather' / 'facts.json').read_text(encoding='utf-8'))['d']
copies, n = {}, 0
for key in reports.stations():
    c, bad = reports.read(key)
    check(not bad, f'weather/{key}.md: {bad[:3]}')
    if bad:
        continue
    copies[key] = c
    n += len(c['days'])
    for day, xs in reports.check(key, facts, c).items():
        check(False, f'{key} {day}: {"; ".join(xs)}')
days = {key: list(c['days']) for key, c in copies.items()}
check(len({tuple(d) for d in days.values()}) == 1, f"every station has the same days: { {k: (d[0], d[-1], len(d)) for k, d in days.items()} }")
WRONG = [('rocket', '2027-01-12', 'High of fifty-one', 'High of fifty-three', 'fifty-three'), ('rocket', '2027-01-12', 'half an inch', 'an inch', 'an inch'),
         ('rocket', '2027-01-13', 'Clear skies', 'Overcast skies', 'Overcast'), ('nocturne', '2027-01-15', 'Dry', 'Sunny', 'no hourly record of 1909'),
         ('mission', '2027-01-11', 'southwest at nine', 'southwest at nineteen', 'nineteen'), ('saddle', '2027-01-14', 'Thursday', 'Friday', 'was a Thursday, not a Friday'),
         ('tapers', '2027-01-12', 'Tomorrow, sunny', 'Thursday, sunny', "aren't this year's"), ('whodunit', '2027-01-12', 'January twelfth', 'January thirteenth', "doesn't open with its date"),
         ('gramophone', '2027-01-18', 'Rain', 'Dry', 'of rain'), ('laugh', '2027-02-11', 'Dry', 'Rain', 'no rain or snow'), ('jukebox', '2027-01-11', 'Camden', 'Trenton', "doesn't name Camden")]
for key, day, a, b, want in WRONG:
    c = dict(copies[key], days={day: dict(copies[key]['days'][day])})
    text = c['days'][day]['text']
    if a not in text:  # the report has been written again since: its example goes with it
        check(False, f'{key} {day} no longer says "{a}": take another report to get wrong here')
        continue
    c['days'][day]['text'] = text.replace(a, b, 1)
    got = reports.check(key, facts, c).get(day, [])
    check(any(want in x for x in got), f'{key} {day} with "{b}" for "{a}" should say "{want}", not {got}')
got = reports.check('laugh', facts, dict(copies['laugh'], most=12.0)).get('2027-01-11', [])
check(any('too long for 12' in x for x in got), f"a report longer than its station's file allows: {got}")
for text, want in [('# KRCT Los Angeles: x\nyear: 1954\n\n## 2027-01-11 = 1954-01-11\nDry.', 'no "record:" line'), ('# KRCT Los Angeles: x\nrecord: R\nyear: 1954\n\n## 2027-01-11 = 1954-01-12\nDry.', "but that day's is about 1954-01-11"),
                   ('# KRCT Los Angeles: x\nrecord: R\nyear: 1954\n\n## 2027-01-11 = 1954-01-11\nDry.\n\nWet.', 'one paragraph'), ('# KRCT Los Angeles: x\nrecord: R\nyear: 1954\n\n## 2027-01-11 = 1954-01-11\n', 'no report'),
                   ('# KRCT Los Angeles: x\nrecord: R\nyear: 1954\nhours: 1\n\n## 2027-01-11 = 1954-01-11\nDry.', 'hours: 999999-23174 -8'),
                   ('# KRCT Los Angeles: x\nrecord: R\nyear: 1954\nmost: short\n\n## 2027-01-11 = 1954-01-11\nDry.', 'should be "most: 17.5"')]:
    got = reports.read('rocket', text)[1]
    check(any(want in x for x in got), f'copy that should say {want!r} says {got}')

# 2. The dates
check([reports.said_year(y) for y in (1909, 1915, 1954, 2007, 2010, 1920)] == ['nineteen oh nine', 'nineteen fifteen', 'nineteen fifty-four', 'two thousand seven', 'twenty ten', 'nineteen twenty'], 'years as they are said')
check(str(reports.as_of({'year': '1954'}, '2027-02-28')) == '1954-02-28' and str(reports.as_of({'year': '1954'}, '2028-02-29')) == '1954-02-28', 'the same date in the year, 29 February the 28th')
check([reports.as_of({'year': reports.JUKEBOX}, d).year for d in ('2027-01-11', '2027-01-17', '2027-01-18')] == [1911, 1911, 1912], "the Jukebox's year turns with its week")

# 3 and 4. The shelf and what goes on the air, with a station's copy of its own
COPY = '# KRCT Los Angeles: the weather of 1954\nrecord: R\nyear: 1954\n{pron}\n' + ''.join(f'## 2027-01-{d} = 1954-01-{d}\nLos Angeles, January {d}, {{t{d}}}.\n\n' for d in (11, 12))
with tempfile.TemporaryDirectory() as t:
    t = pathlib.Path(t)
    (t / 'copy').mkdir()
    (t / 'shelf').mkdir()
    (t / 'snapshots').mkdir()
    real, reports.COPY = reports.COPY, str(t / 'copy')
    try:
        def write(key='rocket', pron='', t11='dry', t12='wet'):
            (t / 'copy' / f'{key}.md').write_text(COPY.format(pron=pron, t11=t11, t12=t12), encoding='utf-8')

        def shelve(key='rocket', extra=()):
            c, bad = reports.read(key)
            assert not bad, bad
            m = {'days': {}}
            for day, d in list(c['days'].items()) + list(extra):
                f = f'wx-{key}-{day}-0123456789.mp3'
                (t / 'shelf' / f).write_bytes(b'x')
                m['days'][day] = {'file': f, 'voice': [0.05, 17.5], 'as': d['as'], 'copy': reports.hash_of(c, day) if day in c['days'] else 'x'}
            (t / 'shelf' / f'{key}.json').write_text(json.dumps(m))
        write()
        write('saddle')
        today = datetime.date(2027, 1, 5)
        check(shelf.todo(str(t / 'shelf'), today=today) == ['rocket', 'saddle'], 'nothing recorded: both to do')
        shelve(extra=[('2026-11-01', {'as': '1953-11-01'})])
        shelve('saddle')
        check(shelf.todo(str(t / 'shelf'), today=today) == [], 'recorded as the copy stands: nothing to do')
        write(t12='wetter')
        check(shelf.todo(str(t / 'shelf'), today=today) == ['rocket'] and list(shelf.recorded(str(t / 'shelf'), 'rocket', reports.read('rocket')[0])) == ['2027-01-11'], 'a report rewritten: its station to do, the other day kept')
        write(pron='pron: Angeles /x/')
        check(list(shelf.recorded(str(t / 'shelf'), 'rocket', reports.read('rocket')[0])) == [], 'a name said another way: its reports again')
        write(pron='most: 17.5')
        check(list(shelf.recorded(str(t / 'shelf'), 'rocket', reports.read('rocket')[0])) == [], 'the longest they may run set: its reports again')
        write()
        cat = t / 'weather.json'
        cat.write_text(json.dumps({'d': {'2027-01-11': {'saddle': 'wx-saddle-2027-01-11-0123456789.mp3|9|1954-01-11'}, '2027-01-13': {'rocket': 'kept|1|1954-01-13'}}}))
        out = t / 'rest'
        n_rest = shelf.rest(str(t / 'shelf'), str(out), ['saddle'], today=today, catalog=str(cat), snapshots=str(t / 'snapshots'))
        check(n_rest == 2 and sorted(p.name for p in out.iterdir()) == ['rocket.json', 'wx-rocket-2027-01-11-0123456789.mp3', 'wx-rocket-2027-01-12-0123456789.mp3'], f"the other stations' as they are, but the day long past: {sorted(p.name for p in out.iterdir())}")
        (t / 'shelf' / 'wx-saddle-2027-01-11-aaaaaaaaaa.mp3').write_bytes(b'y')
        (t / 'snapshots' / '2027-01-04.json').write_text(json.dumps({'catalog': {'weather': {'d': {'2027-01-10': {'saddle': 'wx-saddle-2027-01-11-aaaaaaaaaa.mp3|9|1954-01-10'}}}}}))
        named = shelf.still_named(str(t / 'shelf'), 'saddle', today=today, catalog=str(cat), snapshots=str(t / 'snapshots'))
        check(named == {'wx-saddle-2027-01-11-0123456789.mp3', 'wx-saddle-2027-01-11-aaaaaaaaaa.mp3'}, f'what the air or a drafted week names stays: {named}')
        bad = approve.approve(['2027-01-11', '2027-01-14'], ['rocket'], str(t / 'shelf'), str(cat))
        check(bad == ['rocket 2027-01-14: no report in weather/rocket.md'] and 'rocket' not in json.loads(cat.read_text())['d']['2027-01-11'], f'a day with no report: nothing goes in: {bad}')
        bad = approve.approve(['2027-01-11', '2027-01-12'], ['rocket'], str(t / 'shelf'), str(cat))
        d = json.loads(cat.read_text())['d']
        check(not bad and d == {'2027-01-11': {'rocket': 'wx-rocket-2027-01-11-0123456789.mp3|17.5|1954-01-11', 'saddle': 'wx-saddle-2027-01-11-0123456789.mp3|9|1954-01-11'},
                                '2027-01-12': {'rocket': 'wx-rocket-2027-01-12-0123456789.mp3|17.5|1954-01-12'}, '2027-01-13': {'rocket': 'kept|1|1954-01-13'}}, f'approved: {bad} {d}')
        write(t11='windy')
        bad = approve.approve(['2027-01-11'], ['rocket'], str(t / 'shelf'), str(cat))
        check(bad == ['rocket 2027-01-11: not recorded from the copy as it stands'], f'a report rewritten since it was recorded: {bad}')
    finally:
        reports.COPY = real
if os.path.exists(shelf.CATALOG):
    lib = json.loads(pathlib.Path(shelf.CATALOG).read_text(encoding='utf-8'))['d']
    for day, x in lib.items():
        for key, e in x.items():
            f, secs, at = e.split('|')
            check(key in copies and f.startswith(f'wx-{key}-{day}-') and 5 < float(secs) <= reports.MOST + 5 and at == copies[key]['days'].get(day, {}).get('as'), f'catalog/weather.json {day} {key}: {e}')

# 5. A week's snapshot
lib = {'note': 'x', 'd': {d: {'rocket': f'{d}.mp3|9|1954{d[4:]}'} for d in ('2027-01-09', '2027-01-10', '2027-01-11', '2027-01-17', '2027-01-18')}}
got = {m: list(ndlib.weather_week(lib, ndlib.date_week(m))['d']) for m in ('2027-01-04', '2027-01-11', '2027-01-18', '2027-01-25')}
check(got == {'2027-01-04': ['2027-01-09', '2027-01-10'], '2027-01-11': ['2027-01-10', '2027-01-11', '2027-01-17'], '2027-01-18': ['2027-01-17', '2027-01-18'], '2027-01-25': []}, f"a week's days, and the Sunday before: {got}")
check(ndlib.weather_files({'weather': ndlib.weather_week(lib, ndlib.date_week('2027-01-18'))}) == {'2027-01-17.mp3', '2027-01-18.mp3'} and ndlib.weather_files({}) == set(), 'the files a week names')

# 6. What a recognizer writes
for wrote, heard, want in [('Monday, January eleventh, nineteen fifty-four. High of fifty-one.', 'Monday, January 11th, 1954. High of 51.', []), ('in the forties, nineteen oh nine', "in the 40s, 1909", []),
                           ('two thousand seven, half an inch of rain', '2007, 1/2 an inch of rain', []), ('a high of thirty-eight', 'a high of 30', [['eight', '']]), ('three hundredths of an inch', '300ths of an inch', [['three hundredths', '300ths']]),
                           ('a sundown rain', 'a sun down rain', [])]:
    got = listen.off(wrote, heard)
    check(got == want, f'"{wrote}" heard as "{heard}": {got}')

for wrote, heard, want in [('twelfth', 'twelve', True), ('the first', 'one', True), ('thirtieth', 'thirty', True), ('and', 'in', True), ('saint', 'st', True), ('the', '', True),
                           ('high of', 'higher', False), ('sixth', 'seven', False), ('', 'four forty', False)]:
    check(listen.alike(wrote, heard) == want, f'"{wrote}" and "{heard}" as one thing said: {not want}')

# 7. The words said two ways, and those no dictionary has
golds = {'winds': {'DEFAULT': 'w\u02c8\u026andz', 'VERB': 'w\u02c8Indz'}, 'rerun': {'DEFAULT': '\u0279i\u0279\u02c8\u028cn', 'NOUN': '\u0279\u02c8i\u0279\u02cc\u028cn'}, 'south': 's\u02c8W\u03b8'}
report = [SimpleNamespace(text=w, phonemes=ph, whitespace=sp, _=SimpleNamespace(rating=r)) for w, ph, sp, r in
          (('Sunny', 's', '', 4), (',', ',', ' ', 4), ('winds', 'w\u02c8Indz', ' ', 4), ('south', 's', '', 4), ('.', '.', ' ', 4), ('A', 'a', ' ', 4), ('rerun', 'r', ' ', 4),
           ('of', 'o', ' ', 4), ('winds', 'w\u02c8\u026andz', ' ', 5), ('and', 'n', ' ', 4), ('Mahler', 'm', '', 2), ('.', '.', '', None))]
got = sounds.listed(report, golds)
check(got == [('winds', 'w\u02c8Indz', 'Sunny, winds south. A', False), ('mahler', 'm', 'of winds and Mahler.', True)], f'the words to look at, but not one with a "pron:" line, or a stress apart: {got}')

# 8. A reading that runs over
def read_to_fit(long, most):
    """What the recorder makes of a report the voice takes "long" seconds to read at its own pace: the speeds it's read at,
    and what's kept."""
    asked = []
    with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()), mock.patch.multiple(
            package, read_out=lambda *a: asked.append(a[-1]) or [0.0] * package.SR, level=lambda *a: -21.04, voiced=lambda mp3: [0.05, long / asked[-1]]), mock.patch.dict(
            sys.modules, soundfile=SimpleNamespace(write=lambda f, audio, sr: open(f, 'w').close())):
        return asked, package.read_to_fit(None, 'Dry.', 'am_adam', 'WHOX', {}, os.path.join(t, 'x.mp3'), '64k', most)


for long, most, want in [(17.4, 17.5, [1.0]), (17.9, 17.5, [1.0, 1.053]), (21.0, 17.5, [1.0, 1.06])]:
    asked, got = read_to_fit(long, most)
    check(asked == want and got == (1.0, [0.05, long / want[-1]], want[-1], -21.0), f'{long} s read to fit {most}: at {asked}, {got}')

print(f'{fail} failures' if fail else f"weather: {n} reports of {len(copies)} stations agree with NOAA's figures; the dates, the shelf, approval and a week's snapshot check out")
sys.exit(1 if fail else 0)
