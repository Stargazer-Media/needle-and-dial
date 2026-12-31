#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""The stations' period weather: its copy, a station a file, weather/KEY.md, and the check of every figure in it
(docs/weather.md).

Each station gives the weather of its own city on the same date in the year one of its shows comes from (the owner's pick of
27 Dec 2026), written ahead from what NOAA recorded there and read by the station's announcer. A file names its city's
records and its year, then has a report for each day, the day it airs and the date it's about:

    # KRCT Los Angeles: the weather of 1954, when Space Patrol aired from there
    record: USW00093134
    hours: 999999-23174 -8
    year: 1954
    pron: Mahler /mˈɑləɹ/ /mˈɑːlə/

    ## 2027-01-11 = 1954-01-11
    Los Angeles, planet Earth. Monday, January eleventh, nineteen fifty-four. ...

"record" is NOAA's daily record for the city and "hours" its hourly one, with the hours the city is from UTC
(tools/weather/facts.py); a station whose year has no hourly record leaves "hours" out, and its reports say nothing of
the sky or the wind, which nobody wrote down. The Jukebox plays a year a week, so its year is "the Jukebox's", and at
the end of a week its "tomorrow" is the next week's year's. A "most: 17.5" line is the longest a station's reports may
run, in seconds, where a little shorter gets them into far more of the gaps between its shows (docs/weather.md); a
reading that comes out longer is read again a little quicker (tools/voices/package.py read_to_fit).

A report says its city, its date and its year, so nobody takes it for today's; and its weekday only where that year's
weekdays are this year's, as 1954's are 2027's. A report airs all day, so it says "today" and "tonight", not "now".

check() holds each report to weather/facts.json, NOAA's figures for the dates it's about: each temperature, amount of
rain or snow and wind is one of the figures for the day it's said of, "dry" is a day with no rain at all, and a day with
rain says so. What it can't judge, a record or a comparison ("the warmest since November"), is for whoever writes it.

  python3 tools/weather/reports.py [KEY ...]     # check the copy: each report's problems, and how long each will run
"""
import datetime, functools, hashlib, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
COPY = os.path.join(ROOT, 'weather')
sys.path.insert(0, os.path.join(ROOT, 'tools'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'voices'))
JUKEBOX = "the Jukebox's"
CITY = {'jukebox': 'Camden'}  # the others' is the city in their file's first line
# About how long a report runs, before it's recorded, as the voices read the first of them (27 Dec 2026): a start, its
# letters at its announcer's pace, letters a second, and a rest at each stop and comma. Two in three come within 0.4 s.
PACE = {'am_adam': 18.6, 'af_nicole': 9.4, 'af_heart': 16.5, 'bf_isabella': 19.3, 'bf_emma': 19.0, 'bm_george': 16.5, 'bm_daniel': 21.8, 'am_michael': 14.9,
        'af_bella': 15.9, 'bf_lily': 19.6, 'am_eric': 22.7, 'af_aoede': 17.3}
START, STOP, COMMA = 2.48, 0.13, 0.08
MOST = 25  # the longest a report may run, in seconds, where its station's file has no "most:" of its own
DAYS = 'Monday Tuesday Wednesday Thursday Friday Saturday Sunday'.split()
MONTHS = 'January February March April May June July August September October November December'.split()
ONES = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
TENS = 'zero ten twenty thirty forty fifty sixty seventy eighty ninety'.split()
ORDINALS = ('first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth '
            'seventeenth eighteenth nineteenth twentieth').split() + [f'twenty-{x}' for x in 'first second third fourth fifth sixth seventh eighth ninth'.split()] + ['thirtieth', 'thirty-first']
WORDS = {**{w: n for n, w in enumerate(ONES)}, **{f'{t}-{ONES[o]}' if o else t: 10 * n + o for n, t in enumerate(TENS) if n > 1 for o in range(10)}}
NUMBER = '(?:' + '|'.join(sorted(WORDS, key=len, reverse=True)) + ')'


def said_year(y):
    """A year as the reports say it: "nineteen fifty-four", "nineteen oh nine", "two thousand seven", "twenty ten"."""
    c, two = divmod(y, 100)
    if c == 20 and two < 10:
        return 'two thousand' + (f' {ONES[two]}' if two else '')
    return f"{ONES[c] if c < 20 else 'twenty'} " + (f'oh {ONES[two]}' if two < 10 else ONES[two] if two < 20 else TENS[two // 10] + (f'-{ONES[two % 10]}' if two % 10 else ''))


def plus(day, n):
    return (datetime.date.fromisoformat(day) + datetime.timedelta(n)).isoformat()


def days_of(text):
    """The days asked for: 2027-01-11..2027-01-17, or days separated by commas or spaces."""
    out = []
    for x in filter(None, re.split(r'[,\s]+', text)):
        a, _, b = x.partition('..')
        while a <= (b or a):
            out.append(a)
            a = plus(a, 1)
            if not b:
                break
    return out


@functools.lru_cache
def table():
    return json.load(open(os.path.join(ROOT, 'src', 'stations.json'), encoding='utf-8'))['stations']


def stations():
    """The stations with weather, in the dial's order."""
    return [s['key'] for s in table() if os.path.exists(os.path.join(COPY, s['key'] + '.md'))]


@functools.lru_cache(maxsize=None)
def jukebox_year(day):
    """The year the Jukebox plays in the week a day falls in (the first, where a week has two or more)."""
    import ndlib
    with open(os.path.join(ROOT, 'catalog', 'jukebox.json'), encoding='utf-8') as f:
        lib = json.load(f)
    monday = plus(day, -datetime.date.fromisoformat(day).weekday())
    return int(ndlib.jukebox_crate(dict(lib, e=[]), ndlib.date_week(monday))['y'][:4])


def as_of(c, day):
    """The date a station's report airing on a day is about: the same date in its year (28 February for a 29th its year
    hasn't)."""
    y = jukebox_year(day) if c['year'] == JUKEBOX else int(c['year'])
    d = datetime.date.fromisoformat(day)
    return datetime.date(y, 2, 28) if (d.month, d.day) == (2, 29) and y % 4 else d.replace(year=y)


def read(key, text=None):
    """A station's copy, {'title', 'city', 'record', 'hours', 'year', 'most', 'pron', 'days': {day: {'as', 'text'}}}, and
    what's wrong with how it's set out."""
    if text is None:
        with open(os.path.join(COPY, key + '.md'), encoding='utf-8') as f:
            text = f.read()
    c, bad, day = {'key': key, 'title': '', 'city': '', 'record': '', 'hours': None, 'year': '', 'most': None, 'pron': {}, 'days': {}}, [], None
    for n, raw in enumerate(text.split('\n'), 1):
        s = raw.strip()
        if not s:
            continue
        head = re.fullmatch(r'## (\d{4}-\d\d-\d\d) = (\d{4}-\d\d-\d\d)', s)
        field = re.fullmatch(r'(record|hours|year|most|pron): (.+)', s) if not day else None
        if s.startswith('# ') and not c['title']:
            c['title'] = s[2:]
            m = re.match(r'[KW][A-Z]{3} ([^:]+):', c['title'])
            c['city'] = CITY.get(key) or (m[1] if m else '')
        elif head:
            day = head[1]
            if day in c['days']:
                bad.append(f'line {n}: a second report for {day}')
            c['days'][day] = {'as': head[2], 'text': ''}
        elif field and field[1] == 'hours':
            m = re.fullmatch(r'(\d{6}-\d{5}) (-\d+)', field[2])
            c['hours'] = (m[1], int(m[2])) if m else None
            if not m:
                bad.append(f'line {n}: "{s}" should be "hours: 999999-23174 -8", a station of the hourly record and its hours from UTC')
        elif field and field[1] == 'most':
            c['most'] = float(field[2]) if re.fullmatch(r'\d+(?:\.\d+)?', field[2]) else None
            if not c['most']:
                bad.append(f'line {n}: "{s}" should be "most: 17.5", the longest its reports may run, in seconds')
        elif field and field[1] == 'pron':
            m = re.fullmatch(r"([\w'\u2019 -]+?)\s+/([^/]+)/(?:\s+/([^/]+)/)?", field[2])
            if m:
                c['pron'][m[1]] = {'a': m[2], 'b': m[3] or m[2]}
            else:
                bad.append(f'line {n}: "{s}" should be "pron: Words /phonemes/" or "pron: Words /American/ /British/"')
        elif field:
            c[field[1]] = field[2]
        elif day and not c['days'][day]['text']:
            c['days'][day]['text'] = s
        else:
            bad.append(f'line {n}: a report is one paragraph under its days' if day else f'line {n}: "{s}" isn\'t a line of the heading')
    bad += [f'no "{k}:" line' for k in ('record', 'year') if not c[k]] + ([] if c['city'] else ['no first line "# CALL City: what its weather is"'])
    if c['year'] and c['year'] != JUKEBOX and not re.fullmatch(r'(?:19|20)\d\d', c['year']):
        bad.append(f'the year is one year, or "{JUKEBOX}"')
    if not bad:
        for day, d in c['days'].items():
            if not d['text']:
                bad.append(f'{day}: no report')
            if d['as'] != as_of(c, day).isoformat():
                bad.append(f"{day}: about {d['as']}, but that day's is about {as_of(c, day)}")
        if list(c['days']) != sorted(c['days']):
            bad.append('the days are out of order')
    return c, bad


@functools.lru_cache
def voices():
    """The announcers, by station: their voice, call letters and how they say names (tools/voices/scripts.txt)."""
    from package import read_scripts
    _, blocks, problems = read_scripts()
    if problems:
        sys.exit('\n'.join(['tools/voices/scripts.txt:'] + problems))
    return {b['station']['key']: {'voice': b['voice'], 'call': b['station']['call'], 'pron': {**read_scripts.pron, **b.get('pron', {})}} for b in blocks if not b.get('news')}


def pron_in(c, text):
    """How the names in a report are said: the scripts' and then the file's own, those it has."""
    v = voices()[c['key']]
    return {w: ph[v['voice'][0]] for w, ph in {**v['pron'], **c['pron']}.items() if re.search(rf"(?<!\w){re.escape(w)}(?!\w)", text)}


def hash_of(c, day):
    """A report's hash: its voice, its words, how the names in them are said and, where its file says, the longest it may
    run, so a recording is known to be of the copy as it stands."""
    text = c['days'][day]['text']
    how = [voices()[c['key']]['voice'], text, sorted(pron_in(c, text).items())] + ([c['most']] if c['most'] else [])
    return hashlib.sha256(json.dumps(how, ensure_ascii=False).encode()).hexdigest()[:12]


def seconds(c, day):
    """About how long a report will run, read at its announcer's own pace."""
    text = c['days'][day]['text']
    letters, stops, commas = (len(re.findall(x, text)) for x in ('[A-Za-z]', '[.!?:]', '[,;]'))
    return START + letters / PACE[voices()[c['key']]['voice']] + STOP * stops + COMMA * commas


# The check of the figures. A sentence is about a day ("Tomorrow", "Thursday", "The day after") or a night ("Tonight"),
# the last one named before the figure; one that names none, and follows no other, is about today, and past the first
# that does can be about any.
CUES = [(r'tomorrow night|after midnight tomorrow', ('night', 1)), (r'the day after(?: tomorrow)?\b', ('day', 2)), (r"tomorrow(?:'s)?\b", ('day', 1)),
        (r'(?:tonight|before morning|toward morning|by morning|overnight|after midnight)\b', ('night', 0)), (r'(?:this evening|after dark)\b', ('evening', 0)),
        (r'(?:today|this morning|this afternoon)\b', ('day', 0))]
FRACTIONS = {'half an inch': 1 / 2, 'a quarter of an inch': 1 / 4, 'a third of an inch': 1 / 3, 'three quarters of an inch': 3 / 4, 'a fifth of an inch': 1 / 5, 'a sixth of an inch': 1 / 6,
             'an eighth of an inch': 1 / 8, 'a tenth of an inch': 1 / 10, 'an inch and a quarter': 5 / 4, 'an inch and a third': 4 / 3, 'an inch and a half': 3 / 2, 'an inch': 1}
AMOUNT = re.compile(r'\b(?:(nearly|almost|close to|near|just under|not quite|rather less than|less than|under|better than|more than|well over|a little over|just over|over|upwards of|about|around|roughly|barely|hardly|just)\s+)?'
                    r'(' + '|'.join(FRACTIONS) + rf'|{NUMBER} (?:and a half )?(?:more )?inches|{NUMBER} (?:tenths|hundredths)(?: of an inch)?)\b(?: and change)?', re.I)
UNDER, OVER = {'nearly', 'almost', 'close to', 'near', 'just under', 'not quite', 'rather less than', 'less than', 'under'}, {'better than', 'more than', 'well over', 'a little over', 'just over', 'over', 'upwards of'}
WET = r"rain\w*|snow\w*|shower\w*|storm\w*|thunder\w*|drizzl\w*|sprinkl\w*|wet\w*|damp|drops?|flakes?|flurr\w*|dusting|hail|inch\w*|sleet|pour\w*|umbrella\w*|downpour|soak\w*|slush\w*|ic[ey]|wintry"
UNITS = (r"days?|weeks?|months?|years?|hours?|minutes?|seconds?|o'clock|feet|foot|cents?|dollars?|bucks?|times?|men|people|fellows|blocks?|nights?|mornings?|afternoons?|pounds?|light-years|miles?|million|"
         r"hundred|thousand|quips?|verses?|songs?|sides?|sets?|record(?:s|ings)?|of them|in a row|more|good|dry|chapters?|pages?|copies|laps|innings|rounds?|acts?|scenes?|bars?|movements?|hands?|tenths|hundredths")
FALLING = re.compile(r'\b(?:rain|snow|shower|storm|thunder|drizzl|sprinkl|sleet|flurr|wet|downpour|pour)', re.I)
NOT_FALLING = re.compile(r"\b(?:no|not|without|never|after|since|less|yesterday's|last|first|isn't|didn't|hasn't|gone|old)\b", re.I)  # rain spoken of, but not as falling
SKY = {'sun': r'sunny|sunshine', 'cloud': r'clouds?\b|cloudy|overcast', 'clear': r'(?<!pavements are )clear(?:ing|s)?\b(?! of| through)', 'fog': r'fog\w*(?! away)', 'haze': r'haz[ey]\w*|smok[ey]\w*',
       'wind': r'winds?\b(?! (?:up|the|it)\b)|windy|breez\w*|gust\w*', 'thunder': r'thunder\w*', 'hail': r'hail'}


class Figures:
    """NOAA's figures for the days around a report, by how many days from it."""

    def __init__(self, facts, record, at):
        self.day = {n: facts.get(record, {}).get(d.isoformat()) for n, d in at.items()}

    def on(self, n):
        return self.day.get(n) or {}

    def temps(self, cue):
        """The temperatures that can be said of a day or a night."""
        kind, n = cue
        d, after = self.on(n), self.on(n + 1)
        if kind == 'night':  # and by tomorrow night, tomorrow's own low
            return {x for x in (d.get('night'), d.get('lo') if n else None) if x not in (None, '?')}
        return {x for x in (d.get('hi'), d.get('lo'), d.get('night')) if x not in (None, '?')} | ({after['lo']} if d.get('night') == '?' and after.get('lo') is not None else set())

    def any(self):
        return set().union(*(self.temps(('day', n)) for n in self.day if n > -2))

    def amounts(self, cue, snow):
        """The rain (or snow, or either) of a day, or of an evening or a night: that day's and the next's."""
        out = []
        for n in ((cue[1],) if cue[0] == 'day' else (cue[1], cue[1] + 1)):
            d = self.on(n)
            out += [d.get(k) for k in (('snow',) if snow is True else ('rain',) if snow is False else ('rain', 'snow')) if d.get(k) is not None]
        return out


def cues_in(sentence, start):
    """The days and nights a sentence names, and where: [(from, to, cue)]."""
    out = []
    for pat, cue in CUES:
        out += [(m.start(), m.end(), cue) for m in re.finditer(pat, sentence, re.I) if not any(a < m.end() and m.start() < b for a, b, _ in out)]
    if start is not None:
        for m in re.finditer(r'\b(' + '|'.join(DAYS) + r")\b(?!'s)", sentence):
            if not re.search(r'(?:since|from|after|off) $', sentence[:m.start()]):
                out.append((m.start(), m.end(), ('day', (DAYS.index(m[1]) - start) % 7)))
    return sorted(out)


def cue_at(sentence, at, start):
    """The day or night a place in a sentence is about: the last one named before it, or else the one its own clause
    ends with ("Clearing tonight")."""
    found = cues_in(sentence, start)
    before = [c for a, _, c in found if a <= at]
    if before:
        return before[-1]
    return next((c for a, _, c in found if ',' not in sentence[at:a]), None)


def check_figures(c, day, text, fig):
    """Each figure in a report that isn't NOAA's for the day it's said of."""
    as_date = datetime.date.fromisoformat(c['days'][day]['as'])
    start = as_date.weekday() if as_date.weekday() == datetime.date.fromisoformat(day).weekday() else None
    out, wet, last, said = [], set(), ('day', 0), ''
    # what isn't a figure: the Jukebox's years, a mission's number, a page's, a man's age
    text = re.sub(r"nineteen (?:oh )?[a-z]+(?:-[a-z]+)?(?=[,.]| on | is)|Apollo [A-Z][a-z]+|(?:page|chapter|side|act|part) [a-z]+(?:-[a-z]+)?\b|[Hh]e's [a-z]+-[a-z]+", 'then', text)
    text = re.sub(r'\banother (third|quarter|half)', r'a \1', text)
    snowy = 'snow' in text.lower()
    for s in re.split(r'(?<=[.!?])\s+', text):
        named = cue_at(s, len(s), start)
        here = lambda p, s=s, last=last: cue_at(s, p, start) or (last if last == ('day', 0) else None)  # noqa: E731
        taken, old = [], 'yesterday' in s.lower()
        # rain and snow, by how much
        for m in AMOUNT.finditer(s):
            taken.append(m.span())
            words, how = m[2].lower(), (m[1] or '').lower()
            n = FRACTIONS.get(words)
            if n is None:
                k = re.match(NUMBER, words)[0]
                n = WORDS[k] * (0.1 if 'tenths' in words else 0.01 if 'hundredths' in words else 1) + (0.5 if 'and a half' in words else 0)
            lo, hi = (n * (0.5 if 'less' in how else 0.8), n) if how in UNDER else (n + 0.004, n * 1.45) if how in OVER or s[m.end():m.end() + 9] == ' and more' else (n * 0.85 - 0.01, n * 1.15 + 0.01)
            if re.search(r"(?:open|window|raise|lift)[^,.]*$", s[:m.start()], re.I):
                continue  # the window, open an inch
            cue, days = here(m.start()), re.match(rf',? in ({NUMBER}) days', s[m.end():])
            have = [x for q in ([cue] if cue else [('day', k) for k in fig.day]) for x in fig.amounts(q, True if 'snow' in s.lower() and not re.search(r'rain|shower|storm', s, re.I) else None if snowy else False)]
            have += [d['ground'] for d in ([fig.day.get(cue[1])] if cue else fig.day.values()) if d and d.get('ground') and snowy]
            if days:  # the last so many days' together
                have = [round(sum(x for x in (fig.on(1 - k).get('rain') for k in range(1, WORDS[days[1]] + 1)) if isinstance(x, (int, float))), 2)]
            if not any(isinstance(x, (int, float)) and lo - 0.005 <= x <= hi + 0.005 for x in have):
                out.append(f'"{m[0]}" ({cue}): NOAA has {have}')
        # rain and snow, by the drop and the flake
        for pat, lo, hi, snow in ((r'(?<!more than a )\bdrops?\b(?! (?:of|by|in|to) (?!rain))', 0, .045, False), (r'\bsprinkle', 0, .095, False), (r'\bflakes?\b', 0, .25, True), (r'\bdusting\b', .05, .95, True)):
            for m in re.finditer(pat, s, re.I):
                cue = here(m.start())
                if re.search(r'temperature|degrees|[Dd]rops? (?:out|off|into|in a|a |the|it|us|by|everything)', s[max(0, m.start() - 20):m.end() + 12]) or cue is None:
                    continue
                have = fig.amounts(cue, snow) + (fig.amounts(cue, False) if snow else [])
                if not any(x == 'T' or lo < x <= hi for x in have):
                    out.append(f'"{m[0]}" ({cue}): NOAA has {have}')
        for m in re.finditer(r'\bdry\b(?! out| off| up| spell|ing| but for)', s, re.I):
            cue = here(m.start())
            if cue and cue[0] == 'day' and fig.day.get(cue[1]) and fig.day[cue[1]]['rain'] not in (0, None):
                out.append(f"\"dry\" ({cue}): NOAA has {fig.day[cue[1]]['rain']} of rain")
        for m in re.finditer(rf'\b(?:{WET})\b', s, re.I):
            cue = here(m.start())
            wet.add(cue)
            if FALLING.match(m[0]) and cue and cue[0] == 'day' and not NOT_FALLING.search(s) and fig.on(cue[1]).get('rain') == 0:
                n = cue[1]
                lying = 'snow' in m[0].lower() and any(fig.on(q).get('ground') or fig.on(q).get('snow') for q in (n, n - 1))
                if not (lying or FALLING.search(' '.join(p[2] for p in fig.on(n).get('hours', [])))):
                    out.append(f'"{m[0]}" ({cue}): NOAA has no rain or snow')
        # the wind
        for m in re.finditer(rf'\b(?:({NUMBER}) miles an hour|(?:winds?(?: from the| out of the)? (?:north|south|east|west)\w*|(?:north|south|east|west)\w* winds?) at ({NUMBER})|gust\w* (?:to|over|past) ({NUMBER})(?: miles an hour)?)', s, re.I):
            taken.append(m.span())
            n, cue = WORDS[next(x for x in m.groups() if x).lower()], here(m.start())
            blows = [int(x) for q in ((cue[1],) if cue else (0, 1, 2)) for p in fig.on(q).get('hours', []) if p[1] and not m[3] for x in p[1].split()[1:]]
            blows += [fig.on(q).get('gust') or 0 for q in ((cue[1],) if cue else (0, 1, 2))]
            if not any(abs(n - x) <= 3 for x in blows):
                out.append(f'"{m[0]}" ({cue}): NOAA has {blows}')
        # temperatures
        for m in re.finditer(r'\b(?:(upper|high|mid|middle|low|lower) )?(teens|twenties|thirties|forties|fifties|sixties|seventies|eighties|nineties)\b', s, re.I):
            base = 10 if m[2].lower() == 'teens' else 10 * TENS.index(m[2].lower().replace('ies', 'y'))
            a, b = {'upper': (5, 9), 'high': (6, 9), 'mid': (3, 7), 'middle': (3, 7), 'low': (0, 4), 'lower': (0, 4)}.get((m[1] or '').lower(), (0, 9))
            cue = here(m.start())
            have = fig.temps(cue) if cue else fig.any()
            if re.search(r'(?:into|through|up to|down to) (?:the )?(?:\w+ )?$', s[:m.start()]) and cue:  # on its way there
                have = have | fig.temps(('day', cue[1])) | fig.temps(('day', cue[1] + 1))
            if cue and re.match(r',? (?:most of|all) (?:the )?day', s[m.end():]) or re.search(r'and the $', s[:m.start()]):  # through its hours
                have = have | {int(x) for p in (fig.on((cue or (0, 0))[1]).get('hours') or [])[1:3] for x in p[3].split('-') if x}
            if have and not any(base + a - 1 <= x <= base + b for x in have):
                out.append(f'"{m[0]}" ({cue}): NOAA has {sorted(have)}')
        for m in re.finditer(rf'(?<![\w-]){NUMBER}(?![\w-])', s, re.I):
            n, after, before = WORDS[m[0].lower()], s[m.end():m.end() + 30], s[max(0, m.start() - 30):m.start()].lower()
            if any(a <= m.start() < b for a, b in taken) or re.match(rf'\s+(?:{UNITS})\b', after):
                continue
            degrees = re.match(r'\s+degrees\b', after)
            cue = here(m.start())
            have = (fig.temps(cue) if cue else fig.any()) | (fig.temps(('day', -1)) if old else set())
            if re.match(r'\s+degrees? (?:off|colder|warmer|cooler|less|more|(?:up|down)(?! to)|between|difference|since|lower|higher|below|above|at a time)', after) or re.search(r'(?:drop|fall|climb|rise|swing|jump|gain) of (?:\w+ )?$', before) or re.match(r'\s+(?:back )?(?:down|up)\b', after) and degrees is None and 'that\'s' in s.lower():
                every = [x for k in fig.day if k > -4 for x in fig.temps(('day', k))]
                if not any(abs(x - y) == n for x in every for y in every):
                    out.append(f'"{m[0]}{after[:18]}": no two of the days\' temperatures are that far apart')
                continue
            if n < 13 and not degrees and n not in have:
                continue  # a count, or a time
            near = re.search(r'(near|around|about|roughly|nearly|almost|close to|just under|just over|better than|barely|right around|upwards of)\s+$', before)
            slack = (3, 3) if near and near[1] in ('near', 'around', 'about', 'roughly', 'close to', 'right around') else (4, 0) if near and near[1] in ('nearly', 'almost', 'just under') else (0, 4) if near and near[1] in ('just over', 'better than', 'upwards of') else (0, 0)
            high = re.search(r'high of (?:only |just |no more than |no better than |a mere |about |barely )*$', before)
            if high:
                have = {fig.on(cue[1] if cue else 0).get('hi')} if cue or not said else {d.get('hi') for d in fig.day.values() if d}
            if cue and cue[0] == 'night' and not have:
                if not near:
                    out.append(f'"{m[0]}" ({cue}): the next date\'s low probably came later; nothing says the night\'s own')
                continue
            if not any(x is not None and -slack[0] <= x - n <= slack[1] for x in have):
                out.append(f'"{m[0]}"{" (high)" if high else ""} ({cue}): NOAA has {sorted(x for x in have if x is not None)}: ...{s[max(0, m.start() - 40):m.end() + 20]}')
        # the sky and the wind
        for what, pat in SKY.items():
            for m in re.finditer(rf'\b(?:{pat})', s, re.I):
                if not c['hours']:
                    out.append(f'"{m[0]}": there\'s no hourly record of {as_date.year}, so nothing says so')
                    continue
                cue = here(m.start())
                if not cue or re.search(r'(?:hardly any|barely a|not a|no|not much|only the) $', s[:m.start()], re.I):
                    continue
                also = [w for q in ({cue[1]} if cue[0] == 'day' else {cue[1], cue[1] + 1}) for w in fig.on(q).get('seen', [])]
                parts = [p for q, a, b in (((cue[1], 0, 4),) if cue[0] != 'night' else ((cue[1], 3, 4), (cue[1] + 1, 0, 2))) for p in (fig.on(q).get('hours') or [])[a:b]]
                if not parts:
                    continue
                sky = [int(p[0][:-2]) for p in parts if p[0]]
                was = [w for p in parts for w in p[2].split(', ')] + also
                ok = {'sun': min(sky[1:3] or sky) <= 6 or 'than sun' in s, 'cloud': max(sky) >= 3, 'clear': min(sky) <= (5 if 'ing' in m[0] or m[0] == 'clears' else 3), 'fog': 'fog' in was,
                      'haze': bool({'haze', 'smoke', 'fog'} & set(was)), 'thunder': 'thunder' in was, 'hail': 'hail' in was,
                      'wind': any(p[1] and int(p[1].split()[2]) >= 5 for p in parts)}[what] if sky else True
                if not ok:
                    out.append(f'"{m[0]}" ({cue}): NOAA\'s hours have {parts}')
        last, said = named or last, s
    for n in (0, 1):
        rain = fig.on(n).get('rain')
        if isinstance(rain, (int, float)) and rain >= 0.05 and not wet & {('day', n), ('evening', n), ('night', n), ('night', n - 1), None}:
            out.append(f"{'today' if n == 0 else 'tomorrow'} had {rain} in. of rain, and the report doesn't say so")
    return out


def date_said(d):
    """The ways a report says its date: "January eleventh, nineteen fifty-four", "the eleventh of January, ..."."""
    m, o = MONTHS[d.month - 1], ORDINALS[d.day - 1]
    return re.compile(rf'(?:{m} (?:the )?{o}|the {o} of {m}), {said_year(d.year)}\b')


def check(key, facts, c=None):
    """What's wrong with a station's reports, by day."""
    from package import SPEED_MOST
    out = {}
    if c is None:
        c, bad = read(key)
        if bad:
            return {'': bad}
    seen = {}
    for day, d in c['days'].items():
        bad, text, at = [], d['text'], datetime.date.fromisoformat(d['as'])
        m = date_said(at).search(text)
        if not m or m.start() > 80:
            bad.append(f"doesn't open with its date, \"{MONTHS[at.month - 1]} {ORDINALS[at.day - 1]}, {said_year(at.year)}\"")
        if c['city'] not in text:
            bad.append(f"doesn't name {c['city']}")
        same = at.weekday() == datetime.date.fromisoformat(day).weekday()
        opening = re.search(r'\b(' + '|'.join(DAYS) + r')\b', text[:m.end()] if m else '')
        if opening and opening[1] != DAYS[at.weekday()]:
            bad.append(f'{at} was a {DAYS[at.weekday()]}, not a {opening[1]}')
        if not same and re.search(r'\b(?:' + '|'.join(DAYS) + r')\b', text.replace('Super Bowl Sunday', '')):
            bad.append(f"names a weekday, but {at.year}'s aren't this year's")
        if re.search(r'\d', text) or re.search(r"[^A-Za-z ,.'?!;:\u2019-]", text):
            bad.append('has a figure or a mark a voice might misread: write numbers in words')
        if text in seen:
            bad.append(f'the same as {seen[text]}')
        seen[text] = day
        run, most = seconds(c, day), c['most'] or MOST
        if run > most * SPEED_MOST:
            bad.append(f'would run {run:.1f} s, too long for {most:g} even read a little quicker')
        fig = Figures(facts, c['record'], {**{n: at + datetime.timedelta(n) for n in range(-6, 5)}, **({1: as_of(c, plus(day, 1))} if as_of(c, plus(day, 1)).year != at.year else {})})
        if not all(fig.day.get(n) for n in (0, 1)):
            bad.append("weather/facts.json hasn't its days: python3 tools/weather/facts.py --save")
        else:
            rest = text[:m.start()] + text[m.end():] if m else text
            if opening:
                rest = rest.replace(opening[1], '', 1)
            bad += check_figures(c, day, rest, fig)
        if bad:
            out[day] = bad
    return out


def main():
    with open(os.path.join(COPY, 'facts.json'), encoding='utf-8') as f:
        facts = json.load(f)['d']
    n = 0
    for key in sys.argv[1:] or stations():
        c, bad = read(key)
        got = {'': bad} if bad else check(key, facts, c)
        runs = [seconds(c, d) for d in c['days']] if not bad else []
        print(f"{key}: {len(c['days'])} reports" + (f", about {min(runs):.0f} to {max(runs):.0f} s" if runs else '') + (f", read to fit {c['most']:g}" if c['most'] else ''))
        for day, xs in got.items():
            for x in xs:
                n += 1
                print(f'  {day} {x}')
    sys.exit(f'{n} problems' if n else 0)


if __name__ == '__main__':
    main()
