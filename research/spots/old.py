#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""The commercials of the 1930s to 60s that the survey found, heard and measured, to pick the old-time radio stations'
from (the owner's call of 10 Dec 2026: "old time radio commercials from the 1940-1960s can be added to the commercial
rotation on the old-time radio stations"; 27 Dec 2026).

The survey (research/library/spots.json.gz) has about a thousand recordings of them in some ninety uploads, and the same
few hundred commercials turn up in four or five of the uploads, cleaner in one than in another, and whole in one and cut
short in another. So this fetches each recording once and prints a line of JSON for it:

  w     what it says, a sentence at a time with the seconds each starts and ends at, by a speech recognizer
  hush  the quiet stretches in it, and head and tail how loud its first second and its last two are, a letter for each
        twentieth of a second: whether it opens or stops in the middle of something
  lev   how loud it is, by the hundredths of its time spent under each level: its noise against its voices
  spec  how loud each half kilohertz is over all of it: a copy with its highs gone is the worse one

    python3 research/spots/old.py 2 12           # the second of twelve shares (library-survey.yml's spotwold_ parts)
    python3 research/spots/old.py --same LOG...  # what those runs printed, the copies of one another together
    python3 research/spots/old.py --cuts 1 4     # the picked ones that are cut (picks_otr.json), a share of them, a word at
                                                 # a time around each cut (the spotwcut_ parts)

The words go to the run's log and nowhere else: they are the advertisers', and nothing here needs them once a commercial
is picked or left out. Runs on GitHub's servers, which can reach the Archive and the recognizer's model. Needs ffmpeg and
requirements/listen.txt.
"""
import collections
import gzip
import itertools
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import archive  # noqa: E402
from listen import blot  # noqa: E402  (a telephone number isn't written down, even in a log)

UA = 'radio-program-survey/1.0'
# Whisper large-v3, distilled (MIT licence), as faster-whisper reads it, at one commit of its repository: jingles and
# worn discs are hard to make out, and the smaller ones guess
MODEL, REVISION = 'Systran/faster-distil-whisper-large-v3', 'c3058b475261292e64a0412df1d2681c06260fab'
PAUSE = 0.5
SHORT, LONG = 5, 240  # seconds: a commercial, and some of the long ones a sponsor's announcer made of it
# Uploads of old-time radio's commercials, and which of their files: a pattern, or all of them
SETS = {
    'Old_Radio_Adverts_01': '',
    'RadioCommercialsShows': r'^Commercials\.',  # its other files are the same commercials, played too fast
    '46-track-46_202401': '',
    '19-track-19_202401': '',
    'VintageRadioCommercials': '',
    'old-radio-ads-collection-1': '',
    'Aunt-Hannah-Bread-Commercials-Baur-Bros-Baking': '',
    'Allied_Radio_Artists_radio_jingles': '',
    '01-21_202005': r'Humble|Lone Star|Pearl|Airlines|Airways|Blue Cross|State Fair|Butane|Village',
    'the-fat-man-chlorets-middle-commercial': '',
    'johnsons-wax-commercials': '',
    'ivory-soap-commercial': '',
    'old-ads-ting-pimple-cream': '',
    'treasury-star-parade-august-20-1943-guests-are-the-moylan-sisters-syndicated-program': r'Thrivo',
}
# Whole discs and tapes of them, heard from end to end
TAPES = {'1f6d8595-fd3b-4bda-a551-90b6d7964452', 'wrigleysspearmintgumradiospots', 'banquetcanningspotaculars', 'KWKAndKMOXASSTRADIOSPOTS19421955',
         'd2bb6459-6bff-491a-a19a-31f8bdb94cf6', 'commercials-1963', '60s-ads-with-bloopers', 'midway-national-bank-of-st.-paul-minnesota-radio-commercials-on-vinyl-1954'}
# And a radio index's uploads, one recording or a few copies of it each, by their titles
INDEX = re.compile(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}')
TITLES = re.compile(r'^(?:vintage radio commercials|vintage commercials|otr commercials|old radio commercials|the commercial collection|ww2 promos|big d jamboree|public service announcements and|eddy arnold social)', re.I)
LATER = re.compile(r'19(?:6[6-9]|7\d)-|psychedelic|byrds|steppenwolf|grass roots|jay and the americans|lulu', re.I)  # WEMP's, from uploads of their own
RATE, SR = 44100, 16000
LETTERS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_'
FULLSTOP = re.compile(r'[.?!]["\')\]\u2019\u201d]*$')


def plain(name):
    return re.sub(r'[^a-z0-9]+', '', re.sub(r'\.mp3$', '', name.lower()))


def candidates():
    """[(item, file, seconds), ...] of the recordings to hear, the longest first."""
    with gzip.open(os.path.join(os.path.dirname(HERE), 'library', 'spots.json.gz'), 'rt', encoding='utf-8') as f:
        read = {i: it for v in json.load(f)['kinds'].values() for i, it in v['read'].items()}
    jingles = {x for x in (plain(f['name']) for f in read['Allied_Radio_Artists_radio_jingles']['files']) if len(x) > 4}
    out = []
    for i, it in read.items():
        for x in it['files']:
            if x['private'] or not (SHORT <= x['secs'] <= LONG or i in TAPES):
                continue
            if i in SETS:
                take = re.search(SETS[i], x['name'])
            elif INDEX.fullmatch(i) and i not in TAPES:
                said = ' '.join((it['item']['title'], x['name'], x['title']))
                take = TITLES.search(it['item']['title']) and not LATER.search(said) and 'allied' not in said.lower() and not any(j in plain(said) for j in jingles)
            else:
                take = i in TAPES
            if take:
                out.append((i, x['name'], x['secs']))
    return sorted(out, key=lambda x: (-x[2], x[0], x[1]))


def decode(path, rate):
    import numpy as np
    r = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', path, '-ac', '1', '-ar', str(rate), '-f', 's16le', '-'], capture_output=True, check=True, timeout=300)
    return np.frombuffer(r.stdout, np.int16).astype(np.float32) / 32768


def form(path):
    """The file's own rate, bits a second and channels."""
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=sample_rate,bit_rate,channels', '-of', 'json', path], capture_output=True, check=True, timeout=60)
    s = json.loads(r.stdout)['streams'][0]
    return [int(s.get('sample_rate') or 0), round(int(s.get('bit_rate') or 0) / 1000), int(s.get('channels') or 0)]


def spell(db, step=1.5):
    """Levels as letters, A the loudest, step decibels to each."""
    return ''.join(LETTERS[min(len(LETTERS) - 1, max(0, int(-v / step)))] for v in db)


def measure(x):
    """What tells a good copy from a bad one, and two copies of one commercial from two commercials."""
    import numpy as np
    n = RATE // 20
    frames = x[:len(x) // n * n].reshape(-1, n)
    lev = 20 * np.log10(np.sqrt(np.mean(frames ** 2, axis=1)) + 1e-6)
    loud = float(np.percentile(lev, 95))
    floor, hush, at = loud - 35, [], None
    for k, v in enumerate([*lev, 0.0]):
        if v < floor:
            at = k if at is None else at
        elif at is not None:
            if k - at >= 5:
                hush.append([round(at / 20, 2), round(k / 20, 2)])
            at = None
    size = 4096
    spec, window, hz = np.zeros(size // 2 + 1), np.hanning(size), np.fft.rfftfreq(size, 1 / RATE)
    for k in range(0, len(x) - size + 1, RATE // 10):
        spec += np.abs(np.fft.rfft(x[k:k + size] * window)) ** 2
    half = [10 * np.log10(spec[(hz >= a) & (hz < a + 500)].mean() + 1e-9) for a in range(0, 22000, 500)]
    return {'loud': round(loud, 1), 'lev': [round(float(np.percentile(lev, p)) - loud, 1) for p in (1, 5, 10, 25, 50, 75, 100)],
            'clip': round(float(np.mean(np.abs(x) > 0.985)) * 1e6), 'hush': hush,
            'head': spell(lev[:20] - loud - 12), 'tail': spell(lev[-40:] - loud - 12),
            'spec': spell(np.array(half) - max(half))}


def sentences(segments):
    """[[start, end, words, how sure of them, 0 to 1], ...], a sentence each, or less where there's a pause of a second."""
    words, out, run = [w for s in segments for w in s.words or ()], [], []
    for k, w in enumerate(words):
        run.append(w)
        gap = words[k + 1].start - w.end if k + 1 < len(words) else 9
        if gap >= 1 or FULLSTOP.search(w.word.strip()):
            out.append([round(run[0].start, 1), round(w.end, 1), blot(''.join(x.word for x in run).strip()), round(sum(x.probability for x in run) / len(run), 2)])
            run = []
    return out


def main(k, of):
    hear(candidates()[k - 1::of])


def hear(todo):
    """Hears and measures each of [(item, file, seconds), ...], and prints its line."""
    from faster_whisper import WhisperModel
    model = WhisperModel(MODEL, revision=REVISION, device='cpu', compute_type='int8', cpu_threads=os.cpu_count() or 4)
    t0, missed = time.time(), 0
    for ident, name, secs in todo:
        line = {'i': ident, 'f': name, 's': secs}
        try:
            with tempfile.NamedTemporaryFile(suffix='.mp3') as f:
                f.write(archive.get(archive.download_url(ident, name), UA, raw=True))
                f.flush()
                line['form'], x, y = form(f.name), decode(f.name, RATE), decode(f.name, SR)
            line['d'] = round(len(x) / RATE, 2)
            line.update(measure(x))
            said, _ = model.transcribe(y, language='en', beam_size=5, condition_on_previous_text=False, word_timestamps=True)
            line['w'] = sentences(said)
        except Exception as e:  # noqa: BLE001  (a file gone, or one that won't decode: say so and go on)
            missed += 1
            line['error'] = f'{type(e).__name__}: {str(e)[:160]}'
        print('@@' + json.dumps(line, ensure_ascii=False), flush=True)
        time.sleep(PAUSE)
    print(f'{len(todo) - missed} of {len(todo)} heard in {time.time() - t0:.0f} s', flush=True)
    if missed > len(todo) / 2:
        sys.exit('most of them not heard')


AROUND = 6  # seconds either side of a cut


def lufs(path, start=0, end=math.inf):
    """How loud a stretch of a recording is, as the measuring says how loud a whole one is (tools/loudness_survey.js)."""
    trim = f'atrim=start={start}' + ('' if end == math.inf else f':end={end}')
    r = subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-nostats', '-i', path, '-af', f'{trim},ebur128=framelog=quiet', '-f', 'null', '-'], capture_output=True, text=True, check=True, timeout=300)
    return float(re.findall(r'I:\s+(-?[\d.]+) LUFS', r.stderr)[-1])


def cuts(k, of):
    """The picked commercials that start or stop inside a recording, each place they're cut at: the words around it, one by
    one, each with its own seconds, and how loud every twentieth of a second is, the cut at the bar. How loud the cut
    stretch is, and its whole recording, whose loudness sets the volume for both (tools/levels.js). And whether the
    recording's bitrate is steady: in one whose isn't a browser can't find a second (tools/mp3_marks.py)."""
    import numpy as np
    from faster_whisper import WhisperModel
    model = WhisperModel(MODEL, revision=REVISION, device='cpu', compute_type='int8', cpu_threads=os.cpu_count() or 4)
    with open(os.path.join(HERE, 'picks_otr.json'), encoding='utf-8') as f:
        picked = [(g['i'], e[0], e[1], float(e[3]), float(e[4]) if len(e) > 4 else math.inf) for g in json.load(f)['runs'] for e in g['e'] if len(e) > 3]
    files = sorted({(i, f) for i, f, *_ in picked})[k - 1::of]
    for ident, name in files:
        with tempfile.NamedTemporaryFile(suffix='.mp3') as f:
            f.write(archive.get(archive.download_url(ident, name), UA, raw=True))
            f.flush()
            sizes = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries', 'packet=size', '-of', 'csv=p=0', f.name], capture_output=True, text=True, check=True, timeout=60).stdout.split()
            x, y = decode(f.name, RATE), decode(f.name, SR)
            loud = {(a, b): lufs(f.name, a, b) for i, n, _, a, b in picked + [(ident, name, '', 0, math.inf)] if (i, n) == (ident, name)}
        n = np.array([int(v.strip(',')) for v in sizes[2:-2]])
        step = RATE // 20
        lev = 20 * np.log10(np.sqrt(np.mean(x[:len(x) // step * step].reshape(-1, step) ** 2, axis=1)) + 1e-6)
        lev -= np.percentile(lev, 95) + 12
        for i, f, title, a, b in picked:
            if (i, f) != (ident, name):
                continue
            line = {'i': i, 'f': f, 't': title, 'd': round(len(x) / RATE, 2), 'steady': bool(np.mean(np.abs(n - np.median(n)) <= 1) >= 0.98), 'lufs': [loud[a, b], loud[0, math.inf]]}
            for end, at in (('from', a), ('to', b)):
                if at <= 0.05 or at >= line['d'] - 0.05:
                    continue
                t0 = max(0, at - AROUND)
                said, _ = model.transcribe(y[int(t0 * SR):int((at + AROUND) * SR)], language='en', beam_size=5, condition_on_previous_text=False, word_timestamps=True)
                line[end] = [at, ' '.join(f'{t0 + w.start:.2f}-{t0 + w.end:.2f} {blot(w.word.strip())}' for s in said for w in s.words or ()),
                             spell(lev[round(t0 * 20):round(at * 20)]) + '|' + spell(lev[round(at * 20):round((at + AROUND) * 20)])]
            print('@@' + json.dumps(line, ensure_ascii=False), flush=True)
        time.sleep(PAUSE)


def heard(logs):
    """What the runs printed, a recording each, by item and file: the lines of their logs that open with @@, wherever a
    log puts the time in front of them."""
    out = {}
    for p in logs:
        with open(p, encoding='utf-8') as f:
            for x in f:
                if '@@{' in x:
                    line = json.loads(x[x.index('@@') + 2:])
                    out[f"{line['i']}/{line['f']}"] = line
    return out


RUN, SAME = 4, 0.4  # two recordings with at least this much of the shorter one's runs of four words in common are copies of one


def copies(lines):
    """The recordings of one commercial together, by what they say: a list of lists of names. A jingle the recognizer makes
    different words of each time stays apart from its copies, and two commercials with one closing song may come together."""
    runs = {}
    for n, x in lines.items():
        w = re.findall(r'[a-z0-9]+', re.sub("['\u2019]", '', ' '.join(s[2] for s in x.get('w', ())).lower()))
        runs[n] = {tuple(w[k:k + RUN]) for k in range(len(w) - RUN + 1)}
    said = collections.defaultdict(list)
    for n, rs in runs.items():
        for r in rs:
            said[r].append(n)
    shared = collections.Counter(pair for ns in said.values() for pair in itertools.combinations(ns, 2))
    group = {n: [n] for n in lines}
    for (a, b), k in shared.items():
        if k >= RUN and k >= SAME * min(len(runs[a]), len(runs[b])) and group[a] is not group[b]:
            group[a] += group[b]
            for n in group[b]:
                group[n] = group[a]
    return list({id(g): g for g in group.values()}.values())


if __name__ == '__main__':
    share = [int(a) for a in sys.argv[-2:] if a.isdigit()]
    if len(share) == 2 and 1 <= share[0] <= share[1] and sys.argv[1:-2] in ([], ['--cuts']):
        (cuts if sys.argv[1:-2] else main)(*share)
    elif len(sys.argv) > 2 and sys.argv[1] == '--same':
        lines = heard(sys.argv[2:])
        for names in copies(lines):
            print()
            for n in names:
                print(n, lines[n].get('d'), ' '.join(s[2] for s in lines[n].get('w', ()))[:160], sep='\t')
    else:
        sys.exit('which share, and of how many? old.py 2 12')
