#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""What the Dutch station's tapes say, some stretches of each, written down by a speech recognizer that knows Dutch.

A tape's name says whose it is, the day and the hours (tapes.py), and some are wrong. So this hears each file's opening and
end, the sound around every whole hour of its clock, when a pirate gives the time and its name, and the places where one
program inside it ends and the next begins. Of each stretch it takes down:

  - how much of it is speech, and how many of its words are Dutch and how many English (songs are mostly English);
  - the stations it names (NAMES);
  - the times of day it gives ("het is kwart over drie"), to set beside the tape's own clock;
  - where two programs meet, the pauses near there, for plan.py to cut at one of them.

The words themselves go to the run's log, for reading, and nowhere else: they're the broadcasters', and nothing here needs them
once a tape is known. Telephone numbers are blotted even there. Numbers are written out as they're said, since "819" wouldn't
say how its announcers read it.

    python3 research/dutch/hear.py names       # how the pirates named for a number, and some others, say their names
    python3 research/dutch/hear.py 2 24        # the second of 24 shares of the files (library-survey.yml's dutch_heard_ parts)
    python3 research/dutch/hear.py             # what the shares found goes into heard.json; what doesn't fit is listed

Runs on GitHub's servers, which can reach the Archive and the recognizer's model. Needs ffmpeg and requirements/listen.txt.
"""
import collections
import concurrent.futures
import glob
import gzip
import hashlib
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'kotw'))
import listen as ears  # noqa: E402  (a stretch of a recording)
import tapes  # noqa: E402

SR, library = ears.SR, ears.library
# Whisper large-v3-turbo (MIT licence), which knows 99 languages, as faster-whisper reads it
MODEL, REVISION = 'mobiuslabsgmbh/faster-whisper-large-v3-turbo', None
HEARD = os.path.join(HERE, 'heard.json')
OPENING, ENDING, BEFORE, AFTER = 45, 35, 20, 40  # seconds of a file's opening and its end, and either side of a whole hour
AROUND, MEET = 150, 30  # seconds either side of where two programs meet that are searched for a pause, and that are heard
HOURS = 8  # the most whole hours of a file that are heard
AT_ONCE = 3  # stretches asked of the Archive at a time
LONGEST = 4.5 * 3600  # seconds a share goes on for: a job has five hours, and what it found is saved at its end
FRAME, HUSH, PAUSE = 0.05, 0.4, 8  # seconds of sound measured at a time, the shortest pause worth cutting at, and how many dB quieter than usual it is

# What a station calls itself, for each key of tapes.STATIONS whose name a recognizer can be expected to write; and two that
# aren't here, whose tapes are 558's.
NAMES = {
    'veronica': r'veronica', 'amigo': r'mi ?amigo|my amigo|me amigo', 'monique': r'moni(?:que|ek|k)\b', 'delmare': r'del ?mare?', 'dolfijn': r'dolfijn',
    '227': r'twee.?twee.?zeven|twee.?(?:honderd.?)?zeven ?en ?twintig', '558': r'vijf.?vijf.?acht|vijf.?(?:honderd.?)?acht ?en ?vijftig', '819': r'acht.?(?:een|één).?negen|acht.?(?:honderd.?)?negentien', '538': r'vijf.?drie.?acht|vijf.?(?:honderd.?)?acht ?en ?dertig',
    'noordzee': r'noordzee', 'antwerpen': r'radio antwerpen', 'capitol': r'[ck]apitol', 'reno': r'radio (?:reno|rino)', 'benelux': r'benelux', 'freemusic': r'free ?music', 'international': r'radio international',
    'caribe': r'caribe?', 'vrb': r'\bv\.?r\.?b\b', 'randstad': r'randstad', 'blacknoise': r'black ?noise', 'city': r'city ?radio|radio city|sittie', 'escona': r'es[ck]ona', 'centauri': r'[cs]entauri', 'raff': r'\braff?\b', 'jam': r'jam ?radio',
    'starpoint': r'star ?point', 'roulette': r'roulet', 'caroline': r'caroline?\b', 'atlantis': r'atlantis', 'hifreak': r'hi.?fr[ei]{1,2}[aek]?k|high ?freak', 'decibel': r'decibel', 'keistad': r'keistad',
}
ENGLISH = set('the you and your my me that with for love this what when baby never don know can want all just there where time night we they been be are was not but out now'.split())
DUTCH = set('de het een en van is dat ik je niet op te zijn met voor maar die er aan ook nog naar zo we wat uur door bij om dan uw wij jullie hier muziek plaat deze heeft was ben'.split())
ONES = 'een twee drie vier vijf zes zeven acht negen tien elf twaalf dertien veertien vijftien zestien zeventien achttien negentien twintig eenentwintig tweeëntwintig drieëntwintig vierentwintig vijfentwintig'.split()
NUMBER = {w: n for n, w in enumerate(ONES, 1)} | {'één': 1, 'kwart': 15, 'tweeentwintig': 22, 'drieentwintig': 23}
WORD = '(' + '|'.join(sorted(NUMBER, key=len, reverse=True)) + ')'
TIME = re.compile(rf"\b(?:{WORD}(?: minuten| minuut)? (over|voor) (half )?{WORD}|half {WORD}|{WORD} uur)\b", re.I)
NOW = re.compile(r"(?:het is|is het|'t is|is 't|tijd is|is de tijd|tijd|precies|exact)(?:\W+\w+){0,4}\W*$", re.I)  # what comes just before a time of day that is now, not a program's
DIGIT = r'(?:nul|een|één|twee|drie|vier|vijf|zes|zeven|acht|negen|\d)'
PHONE = re.compile(rf'\b{DIGIT}(?:[-., ]+{DIGIT}){{5,}}\b|\d[\d .-]{{6,}}\d', re.I)


def times(text):
    """The times of day a text gives as now: each as minutes past twelve, which half of the day being anyone's guess."""
    out = []
    for m in TIME.finditer(text):
        if not NOW.search(text[max(0, m.start() - 40):m.start()]):
            continue
        some, side, half, hour, alone, whole = (x and x.lower() for x in m.groups())
        h = NUMBER[hour or alone or whole]
        at = h * 60 - (30 if half or alone else 0)
        if some:
            at += NUMBER[some] * (1 if side == 'over' else -1)
        out.append(at % 720)
    return out


def counts(text):
    """How many of a text's words are ones only Dutch has, and only English."""
    words = re.findall(r"[a-zëéèïöü']+", text.lower())
    return sum(w in DUTCH for w in words), sum(w in ENGLISH for w in words)


def named(text):
    return sorted(k for k, x in NAMES.items() if re.search(x, text, re.I))


def files():
    """Each file's programs, in order: {(item, file): [row, ...]}."""
    out = collections.defaultdict(list)
    for t in tapes.every():
        if not t.get('out'):
            out[t['i'], t['f']].append(t)
    return {k: sorted(v, key=lambda t: t['a']) for k, v in out.items()}


def share(k, of):
    """Share k of the files: each is in the same share however the list changes, as fixes.json may while the shares wait."""
    try:
        with open(HEARD, encoding='utf-8') as f:
            heard = json.load(f)
    except FileNotFoundError:
        heard = {}
    return {key: rows for key, rows in files().items() if '/'.join(key) not in heard and int(hashlib.sha1('/'.join(key).encode()).hexdigest(), 16) % of == k - 1}


def clock(rows, at):
    """The time a file's own clock gives at a second of it, in seconds from midnight, or None."""
    t = next((t for t in reversed(rows) if t['a'] <= at), rows[0])
    return None if not t['hours'] else t['hours'][0] * 60 + at - t['a']


def stretches(rows):
    """Where to listen in a file: [(what for, from, seconds)]. 'meet' is where two programs in it meet."""
    first, end = rows[0]['a'], max(t['a'] + t['d'] for t in rows)
    out = [('opening', first, min(OPENING, end - first))]
    met = [t['a'] for t in rows[1:]]
    out += [('meet', max(first, a - AROUND), 2 * AROUND) for a in met]
    if rows[0]['hours']:
        whole = [a for a in range(int(first), int(end)) if clock(rows, a) % 3600 == 0]
        whole = [a for a in whole if first + 600 < a < end - 300 and all(abs(a - b) > 600 for b in met)]
        out += [('hour', a - BEFORE, BEFORE + AFTER) for a in whole[::max(1, -(-len(whole) // HOURS))]]
    elif end - first > 2400:
        out += [('within', round(first + (end - first) * x), OPENING) for x in (1 / 3, 2 / 3)]
    if end - first > OPENING + ENDING + 300:
        out.append(('end', round(end - ENDING), ENDING))
    return sorted(out, key=lambda s: s[1])


def pauses(x, start, middle):
    """The pauses in a stretch of sound, [(the second of the file in its middle, how long, how many dB under the stretch's usual
    level)], the best place to cut first: a quiet one, a long one, and near where the programs are said to meet."""
    import numpy as np
    n = int(FRAME * SR)
    level = 10 * np.log10((x[:len(x) // n * n].reshape(-1, n) ** 2).mean(axis=1) + 1e-9)
    usual, k = float(np.median(level)), int(HUSH / FRAME)
    smooth = np.convolve(level, np.ones(k) / k, 'valid')
    found, taken = [], np.zeros(len(smooth), bool)
    for at in np.argsort(smooth)[:400]:
        if taken[max(0, at - 40):at + 40].any():  # one in any two seconds
            continue
        taken[at] = True
        under, a, b = usual - float(smooth[at]), int(at), int(at) + k
        if under < PAUSE:
            break
        while a > 0 and level[a - 1] < usual - under / 2:
            a -= 1
        while b < len(level) and level[b] < usual - under / 2:
            b += 1
        found.append((round(start + (a + b) / 2 * FRAME, 2), round((b - a) * FRAME, 2), round(under, 1)))
        if len(found) == 12:
            break
    return sorted(found, key=lambda p: -(p[2] + 4 * min(p[1], 3) - abs(p[0] - middle) / 15))[:6]


class Listener:
    def __init__(self, model=MODEL, revision=REVISION):
        from faster_whisper import WhisperModel
        self.model = WhisperModel(model, revision=revision, device='cpu', compute_type='int8', cpu_threads=os.cpu_count() or 4)
        spell = self.model.hf_tokenizer
        digits = [i for i in range(spell.get_vocab_size()) if re.search(r'[0-9%$€£]', spell.decode([i]))]  # so numbers come out in words
        self.quiet = [-1, *digits]

    def hear(self, x):
        """What a stretch says, each of its sentences with the second it starts at, and the share of it that is speech."""
        from faster_whisper.vad import get_speech_timestamps
        speech = sum(s['end'] - s['start'] for s in get_speech_timestamps(x)) / max(1, len(x))
        said, _ = self.model.transcribe(x, language=None, multilingual=True, beam_size=2, condition_on_previous_text=False, vad_filter=True, suppress_tokens=self.quiet)
        return [(s.start, s.text.strip()) for s in said], speech


def stamp(t):
    return f'{int(t // 3600)}:{int(t // 60) % 60:02d}:{int(t % 60):02d}'


def hear(listener, rows, x, what, start):
    """One stretch of a file: what's saved of it, and its lines for the log."""
    got, lines = {'for': what, 'at': start}, []
    if what == 'meet':
        met = start + AROUND if start > rows[0]['a'] else next(t['a'] for t in rows[1:] if t['a'] > start)
        got['pauses'] = pauses(x, start, met)
        near = got['pauses'][0][0] if got['pauses'] else met
        a = max(0, int((near - MEET - start) * SR))
        x, start = x[a:a + 2 * MEET * SR], start + a / SR
        lines.append(f'  pauses near {stamp(met)}: ' + ', '.join(f'{stamp(p)} ({n} s, {db} dB)' for p, n, db in got['pauses']))
    said, speech = listener.hear(x)
    text = ' '.join(s for _, s in said)
    nl, en = counts(text)
    at = clock(rows, start)
    got |= {'speech': round(speech, 2), 'nl': nl, 'en': en, 'names': named(text), 'times': times(text), **({} if at is None else {'clock': round(at)})}
    lines.append(f"  {what} {stamp(start)}{'' if at is None else f', {stamp(at % 86400)} by its clock'} ({speech:.0%} speech): " + ' / '.join(ears.blot(PHONE.sub('[number]', s)) for _, s in said))
    return got, lines


def main(k, of):
    todo = share(k, of)
    listener, got, t0 = Listener(), {}, time.time()
    with concurrent.futures.ThreadPoolExecutor(AT_ONCE) as pool:
        for n, ((item, name), rows) in enumerate(sorted(todo.items()), 1):
            if time.time() - t0 > LONGEST:
                print(f'{len(todo) - n + 1} left for the next run', flush=True)
                break
            print(f"{n}/{len(todo)} {time.time() - t0:.0f} s | {rows[0]['st']} {rows[0]['when']} | {item}/{name} | " + '; '.join(f"{stamp(t['a'])} {t['t']}" for t in rows), flush=True)
            found = []
            for what, start, took in [(w, a, pool.submit(ears.audio, item, name, a, s)) for w, a, s in stretches(rows)]:
                try:
                    one, lines = hear(listener, rows, took.result(), what, start)
                except Exception as e:  # noqa: BLE001  (a stretch that won't come: the others will do)
                    print(f'  [{what} {stamp(start)}: {type(e).__name__} {str(e)[:200]}]', flush=True)
                    found.append({'for': what, 'at': start, 'failed': type(e).__name__})
                    continue
                print('\n'.join(lines), flush=True)
                found.append(one)
            got[f'{item}/{name}'] = found
    library.write(f'dutch_heard_{k}', {'files': got}, [f'# The Dutch station’s tapes, heard, share {k} of {of}', '', f'{len(got):,} files.'])


def say_names():
    """How the pirates whose names are numbers, and some whose sound a name alone doesn't give, say them: the opening of two
    files of each and the minute and a half around their first hours, by two recognizers, with how long each took."""
    from huggingface_hub import HfApi
    wanted = '227 558 819 538 raff roulette city hifreak maeva delmare commodore counterpoint gemini escona goes'.split()
    of = collections.defaultdict(list)
    for key, rows in files().items():
        of[rows[0]['st']].append((key, rows))
    for name in (MODEL, 'Systran/faster-whisper-medium'):
        print(name, HfApi().model_info(name).sha, flush=True)
        listener, t0, heard = Listener(name, None), time.time(), 0
        for st in wanted if name == MODEL else wanted[:6]:
            for (item, file), rows in sorted(of[st], key=lambda x: -sum(t['d'] for t in x[1]))[:2]:
                print(f"{st} | {rows[0]['when']} | {item}/{file}", flush=True)
                for what, start, secs in [s for s in stretches(rows) if s[0] != 'meet'][:4]:
                    try:
                        x = ears.audio(item, file, max(0, start - 10), secs + 30)
                        t1 = time.time()
                        said, speech = listener.hear(x)
                        heard += len(x) / SR
                        print(f'  {what} {stamp(start)} ({speech:.0%} speech, {time.time() - t1:.0f} s): ' + ' / '.join(s for _, s in said), flush=True)
                    except Exception as e:  # noqa: BLE001
                        print(f'  [{what} {stamp(start)}: {type(e).__name__} {str(e)[:200]}]', flush=True)
        print(f'{name}: {heard:.0f} s heard, {time.time() - t0:.0f} s with the fetching', flush=True)


def gather():
    """heard.json, with what the shares found, and a list of what doesn't fit: a tape that names another station and not its
    own, one with little Dutch, and one whose hours aren't those its voices give."""
    try:
        with open(HEARD, encoding='utf-8') as f:
            heard = json.load(f)
    except FileNotFoundError:
        heard = {}
    for path in glob.glob(os.path.join(os.path.dirname(HERE), 'library', 'dutch_heard_*.json.gz')):
        with gzip.open(path, 'rt', encoding='utf-8') as f:
            heard |= json.load(f)['files']
    with open(HEARD, 'w', encoding='utf-8') as f:
        f.write('{\n' + ',\n'.join(f' {json.dumps(key, ensure_ascii=False)}: {json.dumps(heard[key])}' for key in sorted(heard)) + '\n}\n')
    print(len(heard), 'files heard')
    for (item, name), rows in sorted(files().items(), key=lambda x: (x[1][0]['st'], x[1][0]['when'])):
        found = [s for s in heard.get(f'{item}/{name}', ()) if 'failed' not in s]
        if not found:
            continue
        st, names = rows[0]['st'], collections.Counter(x for s in found for x in s['names'])
        nl, en = sum(s['nl'] for s in found), sum(s['en'] for s in found)
        off = [round(((t * 60 - s['clock'] % 43200) + 21600) % 43200 - 21600) // 60 for s in found if 'clock' in s for t in s['times']]
        said = [f"names {', '.join(k for k in names if k != st)}, not itself"] if names and st in NAMES and st not in names else []
        said += [f'{nl} Dutch words, {en} English'] if nl < 2 * en or nl < 8 else []
        said += [f"gives the time as {', '.join(f'{x:+d}' for x in off)} min from its clock"] if off and sorted(off, key=abs)[0] not in range(-6, 7) else []
        if said:
            print(f"{st} {rows[0]['when']} | {item}/{name} | " + '; '.join(said))


if __name__ == '__main__':
    if len(sys.argv) == 1:
        sys.exit(gather())
    if sys.argv[1:] == ['names']:
        sys.exit(say_names())
    if len(sys.argv) != 3 or not all(a.isdigit() for a in sys.argv[1:]) or not 1 <= int(sys.argv[1]) <= int(sys.argv[2]):
        sys.exit('which share, and of how many? hear.py 2 24')
    main(int(sys.argv[1]), int(sys.argv[2]))
