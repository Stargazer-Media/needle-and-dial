#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""The emergency alerts on 840, KOTW's and WEMP's (docs/alerts.md): a test each month, and warnings the National Weather
Service gave for their towns in 1999, at the minute they were given or, where 840 was the other station's then, while
they still stood. An alert breaks into whatever is on; the program runs on under it, unheard, and comes back where it
has got to (src/page/07-alerts.js), so no week's schedule knows of it.

The copy is alerts/KEY.md: what each alert is called, when it airs (Central time, or "none", which keeps it off the air) and
what's said, a line a part:

  announcer: ...   the station's own announcer, in the voice that reads its IDs (tools/voices/scripts.txt)
  computer: ...    a computer's voice of the time, for the Weather Service's words (espeak-ng; "say:" lines, above the
                   first alert, give it names it gets wrong)
  bells [n]        a teletype's bulletin bells, eight of them or n, where a real alert has its tones

NEVER the real tones, or anything like them: not the bursts of data, nor the buzz of 853 and 960 Hz, nor a recording of
either (47 CFR 11.45). Each recording is measured for both as it's made (tones), and none goes in with them.

  python3 tools/alerts.py                        # checks the copy
  python3 tools/alerts.py record OUT [--only kotw-test,...] [--again]
                                                 # the alerts not recorded as their copy stands, into OUT/audio/alerts/, with
                                                 # its manifest.json (.github/workflows/alerts.yml, which can reach Kokoro)
  python3 tools/alerts.py listen OUT             # hears each new one against its copy, with requirements/listen.txt
"""
import datetime, hashlib, json, os, re, subprocess, sys, wave
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
COPY, AUDIO = os.path.join(ROOT, 'alerts'), os.path.join(ROOT, 'audio', 'alerts')
CENTRAL = ZoneInfo('America/Chicago')
KEYS = {'kotw': 'KOTW, Ottumwa', 'wemp': 'WEMP, New York'}  # the stations that carry them, as their announcers give them
MOST = 100  # seconds: the longest an alert may run
BACK, AHEAD = 8, 120  # days: how far either side of a build its page carries them (?at= goes no further ahead)
RATE = '64k'
ONLY = 'This is only a test.'
DONE = 'This concludes this test of the Emergency Alert System.'


def said_day(d):
    """A date as the announcer says it ("April eighth, nineteen ninety-nine") and as the page shows it."""
    ones = 'first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth'.split()
    n = d.day
    word = ones[n - 1] if n <= 20 else {30: 'thirtieth'}.get(n) or ('thirty-' if n > 30 else 'twenty-') + ones[n % 10 - 1]
    return f'{d:%B} {word}, nineteen ninety-nine', f'{d:%A}, {d:%B} {d.day}, {d.year}'


def read(key, path=None):
    """A station's copy: {'say': {name: phonemes}, 'alerts': [{id, airs, title, link, parts, of}]}, and what's wrong with it."""
    out, bad, cur = {'say': {}, 'alerts': []}, [], None
    with open(path or os.path.join(COPY, key + '.md'), encoding='utf-8') as f:
        lines = f.read().split('\n')
    for n, line in enumerate(lines, 1):
        m = re.fullmatch(r'(say|airs|title|link|announcer|computer): (\S.*)', line)
        if line.startswith('## '):
            cur = {'id': f'{key}-{line[3:]}', 'slug': line[3:], 'airs': None, 'title': '', 'link': '', 'parts': []}
            out['alerts'].append(cur)
        elif not line or line.startswith(('# ', 'Sources: ')):
            continue
        elif m and m[1] == 'say' and not cur and re.fullmatch(r'[\w ]+ \[\[[^\]]+\]\]', m[2]):
            name, ph = m[2].rsplit(' ', 1)
            out['say'][name] = ph
        elif m and cur and m[1] == 'airs':
            try:
                cur['airs'] = [] if m[2] == 'none' else [datetime.datetime.strptime(x, '%Y-%m-%d %H:%M').replace(tzinfo=CENTRAL) for x in m[2].split(', ')]
            except ValueError:
                bad.append(f'line {n}: airs: "2027-04-08 18:17", Central time, or several with a comma between, or "none"')
        elif m and cur and m[1] in ('title', 'link'):
            cur[m[1]] = m[2]
        elif m and cur and m[1] in ('announcer', 'computer'):
            cur['parts'].append([m[1], m[2]])
        elif cur and (b := re.fullmatch(r'bells(?: ([1-9]))?', line)):
            cur['parts'].append(['bells', int(b[1] or 8)])
        else:
            bad.append(f'line {n}: not a line this knows: "{line[:60]}"')
    for a in out['alerts']:
        bad += [f"{a['id']}: {x}" for x in problems(key, a)]
    ids = [a['id'] for a in out['alerts']]
    return out, bad + [f'{i}: twice' for i in sorted({i for i in ids if ids.count(i) > 1})]


def problems(key, a):
    """What's wrong with an alert. A warning says, before and after, whose it was and the day of 1999 it's from, so that
    nobody takes it for today's, and airs on that day of the year; a test says it is one, first and last."""
    told = [t for k, t in a['parts'] if k == 'announcer']
    if not (a['airs'] is not None and a['title'] and len(told) > 1 and any(k == 'bells' for k, _ in a['parts'])):
        return ['it needs its times (airs), a title, bells, and the announcer before and after']
    out = [] if KEYS[key] in told[0] else [f'its first words name the station, "{KEYS[key]}"']
    if any(t.minute == 0 for t in a['airs']):
        out.append("not on the hour, where the station's legal ID is")
    if a['slug'] == 'test':
        out += [] if told[0].endswith(ONLY) and told[-1].endswith(DONE) else [f'it begins with "{ONLY}" and ends with "{DONE}"']
        return out + (['a test has no computer\'s voice'] if any(k == 'computer' for k, _ in a['parts']) else [])
    try:
        day = datetime.date.fromisoformat(a['slug'])
    except ValueError:
        return [*out, 'its name is "test", or the day of its warning (1999-04-08)']
    words, shown = said_day(day)
    said = ' '.join(t for k, t in a['parts'] if k == 'computer')
    if day.year != 1999 or len(a['airs']) > 1 or any((t.month, t.day, t.weekday()) != (day.month, day.day, day.weekday()) for t in a['airs']):
        out.append(f'it airs once, on {day:%B} {day.day}, in a year with the days of 1999')
    if words not in told[0] or words not in told[-1]:
        out.append(f'the announcer gives its day before and after ("{words}")')
    if f'{day.year}' not in said.split('. ')[0]:
        out.append(f"the computer's first sentence gives its day, with the year ({shown})")
    if 'of 1999' not in a['title'] or not a['link'].startswith('https://mesonet.agron.iastate.edu/'):
        out.append('its title says it\'s "of 1999", and its link goes to the bulletin at the Iowa Environmental Mesonet')
    return out


def every():
    """Every alert, by station: [(key, alert, the copy's "say")], or the reasons there's none."""
    out, bad = [], []
    for key in KEYS:
        if not os.path.exists(os.path.join(COPY, key + '.md')):  # a copy of the site without them (LICENSING.md)
            continue
        c, b = read(key)
        bad += [f'alerts/{key}.md: {x}' for x in b]
        out += [(key, a, c['say']) for a in c['alerts']]
    tests = sorted((t, key) for key, a, _ in out if a['slug'] == 'test' for t in a['airs'])
    for t, key in tests:  # the rule of the time: by day in odd months, by night in even ones
        if key != ('kotw' if t.month % 2 else 'wemp'):
            bad.append(f'{key}-test, {t:%Y-%m-%d}: KOTW has the odd months\' tests and WEMP the even ones\'')
    months = [(t.year, t.month) for t, _ in tests]
    if len(set(months)) != len(months):
        bad.append('two tests in a month')
    return out, bad


def spoken(text, say):
    """The computer's words as espeak-ng should read them: its times and years as they're said ("1 oh 9", "2 A M",
    "19 99"), and the names it's given."""
    text = re.sub(r'\b(\d{1,2}):00\b', r'\1', text)
    text = re.sub(r'\b(\d{1,2}):0(\d)\b', r'\1 oh \2', text)
    text = re.sub(r'\b(\d{1,2}):(\d\d)\b', r'\1 \2', text)
    text = re.sub(r'\b([AP])M\b', r'\1 M', text)
    text = re.sub(r'\b19(\d\d)\b', r'19 \1', text)
    for name, ph in say.items():
        text = re.sub(rf'\b{re.escape(name)}\b', lambda _, ph=ph: ph, text)
    return text


def copy_hash(a, say, voice):
    """What an alert's recording is made from, in ten characters: its words as they're read, and its voices."""
    return hashlib.sha256(json.dumps([[k, spoken(x, say) if k == 'computer' else x] for k, x in a['parts']] + [voice, PAUL], ensure_ascii=False).encode()).hexdigest()[:10]


def file_hash(path):
    if not os.path.exists(path):
        return ''
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def voices():
    """Each station's announcer: its voice, call letters and set pronunciations (tools/voices/scripts.txt)."""
    sys.path.insert(0, os.path.join(HERE, 'voices'))
    from package import read_scripts
    blocks = {b['station']['key']: b for b in read_scripts()[1]}
    return {key: {'voice': blocks[key]['voice'], 'call': blocks[key]['station']['call'], 'pron': {**read_scripts.pron, **blocks[key].get('pron', {})}} for key in KEYS}


def manifest(where=AUDIO):
    p = os.path.join(where, 'manifest.json')
    if not os.path.exists(p):
        return {}
    with open(p, encoding='utf-8') as f:
        return json.load(f)['alerts']


def recorded(a, say, voice, have):
    """An alert's recording, if it's of its copy as it stands."""
    e = have.get(a['id'])
    return e if e and e['copy'] == copy_hash(a, say, voice) else None


def on_air(now, where=AUDIO):
    """For the page a build makes: each station's alerts from BACK days before now to AHEAD after it, in order, and the
    recordings they name. An alert whose recording isn't of its copy as it stands, or isn't the file that was measured
    and heard, stays off the air (the third part says which)."""
    alerts, bad = every()
    if bad:
        sys.exit('\n'.join(bad))
    have, who, out, files, waiting = manifest(where), voices(), {}, set(), []
    for key, a, say in alerts:
        e = recorded(a, say, who[key]['voice'], have)
        if not e or file_hash(os.path.join(where, e['file'])) != e['sha256']:
            waiting.append(a['id'])
            continue
        for t in a['airs']:
            if -BACK <= (t - now).total_seconds() / 86400 <= AHEAD:
                files.add(e['file'])
                out.setdefault(key, []).append({'at': int(t.timestamp()), 'end': e['end'], 'f': f"audio/alerts/{e['file']}?v={e['sha256'][:10]}", 't': a['title'],
                                                'd': said_day(t.replace(year=1999))[1], **({'u': a['link']} if a['link'] else {})})
    return {k: sorted(x, key=lambda x: x['at']) for k, x in out.items()}, sorted(files), waiting


# ---------- the recordings ----------
PAUL = ['en-us', 156, 32, 3, 'highpass=f=220,lowpass=f=3600']  # the computer's voice: espeak-ng's language, words a minute, pitch and pause, and what a receiver leaves of it
GAPS = {'bells': 0.35, 'announcer': 0.5, 'computer': 0.45}  # seconds after each part


def bells(n, rate, np, rng):
    """A teletype's bell, n times, with its keys clattering under it when it's a bulletin's (more than two)."""
    t = np.arange(int(rate * 0.5)) / rate
    one = sum(g * np.sin(2 * np.pi * f * t) * np.exp(-t / k) for f, g, k in ((1240, 1, .16), (2890, .55, .10), (5150, .3, .05))) * np.minimum(1, t / 0.001)
    x = np.zeros(int(rate * (n * 0.21 + 0.6)))
    for i in range(n):
        a = int(i * 0.21 * rate)
        x[a:a + len(one)] += 0.28 * one
    at = 0.0
    while n > 2 and at < n * 0.21 + 0.4:
        k = np.arange(int(rate * 0.018))
        a = int(at * rate)
        x[a:a + len(k)] += 0.055 * rng.uniform(0.6, 1) * rng.normal(0, 1, len(k)) * np.exp(-k / (0.004 * rate))
        at += rng.uniform(0.085, 0.125)
    return x


def pcm(args, np, rate, given=None):
    r = subprocess.run(['ffmpeg', '-v', 'error', *args, '-ac', '1', '-ar', str(rate), '-f', 'f32le', '-'], input=given, capture_output=True, check=True)
    return np.frombuffer(r.stdout, dtype=np.float32).astype(float)


def computer(text, say, rate, np, rng):
    """The Weather Service's words in a computer's voice of the time, as a receiver gave them."""
    lang, words, pitch, gap, band = PAUL
    wav = subprocess.run(['espeak-ng', '-v', lang, '-s', str(words), '-p', str(pitch), '-g', str(gap), '--stdout', spoken(text, say)], capture_output=True, check=True).stdout
    x = pcm(['-i', '-', '-af', band], np, rate, wav)
    on = np.nonzero(np.abs(x) > 0.003)[0]
    x = x[on[0]:on[-1] + 1]
    return x + rng.normal(0, 0.0011, len(x))


def loud(x, rate, np):
    """A part's loudness, in LUFS."""
    r = subprocess.run(['ffmpeg', '-hide_banner', '-f', 'f32le', '-ar', str(rate), '-ac', '1', '-i', '-', '-af', 'ebur128', '-f', 'null', '-'], input=x.astype(np.float32).tobytes(), capture_output=True, check=True)
    return float(re.findall(r'I:\s+(-?[\d.]+) LUFS', r.stderr.decode())[-1])


def tones(x, rate, np):
    """How much of a sound, at the most in any quarter second that isn't silence, is an alert's real tones: the share that
    853 and 960 Hz each have at least of, the buzz, and the share that 1,562.5 and 2,083.3 Hz do, which the bursts of data
    switch between. The real ones measure about 0.5 and 0.2 (tools/test_alerts.py), speech and bells under 0.12 and 0.04."""
    n = rate // 4
    f, w, most = np.fft.rfftfreq(n, 1 / rate), np.hanning(n), [0.0, 0.0]
    for i in range(0, len(x) - n, n // 2):
        p = np.abs(np.fft.rfft(x[i:i + n] * w)) ** 2
        if p.sum() > 1e-3 * n:
            has = [float(p[np.abs(f - hz) <= 12].sum() / p.sum()) for hz in (853, 960, 1562.5, 2083.3)]
            most = [max(most[0], min(has[:2])), max(most[1], min(has[2:]))]
    return [round(m, 3) for m in most]


TONES = [0.25, 0.08]  # the most of either (tones) that a recording may have


def record(out, only=(), again=False):
    alerts, bad = every()
    if bad:
        sys.exit('\n'.join(bad))
    who, have = voices(), manifest()
    import numpy as np
    from package import SR, level, read_out, voiced
    where, kokoro, made = os.path.join(out, 'audio', 'alerts'), None, {}
    os.makedirs(where, exist_ok=True)
    for key, a, say in alerts:
        v = who[key]
        e = recorded(a, say, v['voice'], have)
        if (only and a['id'] not in only) or (e and not again):
            if a['id'] in have:
                made[a['id']] = have[a['id']]
            continue
        if kokoro is None:
            from model import Kokoro
            kokoro = Kokoro()
        rng, at, parts, marks = np.random.default_rng(7), 0.15, [], []
        for kind, what in a['parts']:
            if kind == 'bells':
                x = bells(what, SR, np, rng)
            elif kind == 'computer':
                x = computer(what, say, SR, np, rng)
            else:
                x = read_out(kokoro, what, v['voice'], v['call'], v['pron']).astype(float)
            if kind != 'bells':
                x = x * 10 ** ((-20 - loud(x, SR, np)) / 20)
            parts.append((at, x))
            marks.append([kind, round(at, 2), round(at + len(x) / SR, 2)])
            at += len(x) / SR + GAPS[kind]
        mix = np.zeros(int((at + 0.3) * SR))
        for t, x in parts:
            i = int(t * SR)
            mix[i:i + len(x)] += x
        wav, mp3 = os.path.join(where, a['id'] + '.wav'), os.path.join(where, a['id'] + '.mp3')
        with wave.open(wav, 'wb') as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes((np.clip(mix, -1, 1) * 32767).astype('<i2').tobytes())
        level(wav, mp3, RATE)
        os.remove(wav)
        end, has = round(voiced(mp3)[1] + 0.2, 2), tones(pcm(['-i', mp3], np, 16000), 16000, np)
        if end > MOST or any(x > y for x, y in zip(has, TONES, strict=True)):
            sys.exit(f"{a['id']}: {end} s, of {MOST} at the most; an alert's real tones in it, {has}, of {TONES} at the most")
        made[a['id']] = {'file': a['id'] + '.mp3', 'sha256': file_hash(mp3), 'copy': copy_hash(a, say, v['voice']), 'end': end, 'parts': marks, 'tones': has, 'voice': v['voice'],
                         'made': {**kokoro.made, 'espeak-ng': subprocess.run(['espeak-ng', '--version'], capture_output=True, text=True, check=True).stdout.split('Data')[0].split(':')[-1].strip()}}
        print(f"{a['id']}: {end} s, {marks}, tones {has}", flush=True)
    save(where, {a['id']: made[a['id']] for _, a, _ in alerts if a['id'] in made})


NOTE = "The emergency alerts' recordings, made by tools/alerts.py from alerts/*.md (docs/alerts.md): what each was made from, where it ends, its parts, and the most of an alert's real tones in it, which stays near none."


def save(where, made):
    with open(os.path.join(where, 'manifest.json'), 'w', encoding='utf-8') as f:
        json.dump({'note': NOTE, 'alerts': made}, f, ensure_ascii=False, indent=1)
        f.write('\n')


def listen(out):
    """Hears each recording that's new against its copy, as the stations' weather is heard (tools/weather/listen.py): the
    words heard that aren't the copy's are kept with it (off), for a person to go through."""
    sys.path.insert(0, os.path.join(HERE, 'weather'))
    from listen import MODEL, REVISION, alike, decode, off
    from faster_whisper import WhisperModel
    where = os.path.join(out, 'audio', 'alerts')
    made, model = manifest(where), WhisperModel(MODEL, revision=REVISION, device='cpu', compute_type='int8', cpu_threads=os.cpu_count() or 4)
    for _, a, _ in every()[0]:
        e = made.get(a['id'])
        if e and 'off' not in e:
            heard = ' '.join(s.text for s in model.transcribe(decode(os.path.join(where, e['file'])), language='en', beam_size=5, condition_on_previous_text=False)[0])
            e['off'] = [x for x in off(' '.join(t for k, t in a['parts'] if k != 'bells'), heard) if not alike(*x)]
            print(f"{a['id']}: heard {heard}\n  otherwise: {e['off']}", flush=True)
    save(where, made)


def main():
    a = sys.argv[1:]
    if not a:
        alerts, bad = every()
        if bad:
            sys.exit('\n'.join(bad))
        print(len(alerts), 'alerts, their copy as it should be:', ', '.join(f"{x['id']} ({len(x['airs'])})" for _, x, _ in alerts))
    elif a[0] == 'record' and len(a) > 1:
        only = a[a.index('--only') + 1].split(',') if '--only' in a else ()
        record(a[1], only, '--again' in a)
    elif a[0] == 'listen' and len(a) == 2:
        listen(a[1])
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
