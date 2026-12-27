#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Hears the weather's recordings against their copy (docs/weather.md): a speech recognizer writes down each report, and
the words it heard that aren't the report's are kept with it ("off" in KEY.json: [[as written, as heard], ...]), for a
person to go through. There are far more reports than anyone will listen to, and a voice can swallow a word or say a
name wrong. The recognizer mishears too, a composer's name most of all, so a difference is a place to listen, not a
mistake by itself. And a word that's written one way and said two ("winds") it hears as written, however it was said:
tools/weather/sounds.py is for those.

Runs in the job that records them (.github/workflows/weather.yml), with requirements/listen.txt in an environment of its
own; a recording heard already isn't heard again. Needs ffmpeg.

  python3 tools/weather/listen.py DIR           # hears each recording in DIR (record.py's), and writes "off" in its KEY.json
  python3 tools/weather/listen.py --off DIR     # what was heard otherwise in each, a line a difference, the commonest first,
                                                # but for what's one way of saying it written two ways (alike)
"""
import collections, difflib, json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from reports import ONES, ORDINALS, TENS, said_year  # noqa: E402

# Whisper large-v3, distilled (MIT licence), as faster-whisper reads it, at one commit of its repository: the one that
# heard the old commercials (research/spots/old.py)
MODEL, REVISION = 'Systran/faster-distil-whisper-large-v3', 'c3058b475261292e64a0412df1d2681c06260fab'
SR = 16000  # what it hears at


def number(n):
    """A figure in words: 0 to 999."""
    if n > 99:
        return f'{ONES[n // 100]} hundred' + (f' {number(n % 100)}' if n % 100 else '')
    return ONES[n] if n < 20 else TENS[n // 10] + (f' {ONES[n % 10]}' if n % 10 else '')


def words(text):
    """A text's words, to compare: figures in words, a year as it's said, no marks and no hyphens."""
    t = text.lower().replace('\u2019', "'").replace('%', ' percent').replace('\u00b0', ' degrees').replace('1/2', 'half').replace('1/4', 'quarter').replace('&', ' and ')
    t = re.sub(r'\b(\d{1,2})(?:st|nd|rd|th)\b', lambda m: ORDINALS[int(m[1]) - 1] if 0 < int(m[1]) <= len(ORDINALS) else m[0], t)
    t = re.sub(r"\b(\d)0'?s\b", lambda m: TENS[int(m[1])][:-1] + 'ies' if int(m[1]) > 1 else 'teens', t)
    t = re.sub(r'\b(?:19|20)\d\d\b', lambda m: said_year(int(m[0])), t)
    t = re.sub(r'\b(\d{1,2})[.:](\d\d?)\b', lambda m: number(int(m[1])) + ' ' + number(int(m[2])), t)
    t = re.sub(r'\b\d{1,3}\b', lambda m: number(int(m[0])), t)
    return re.findall(r"[a-z0-9]+", t.replace("'", ''))


# What the recognizer writes in its own way, whatever the voice said: a date's "January 12" for "January twelfth", "St"
# for Saint, and "in" for the "and" that's said in passing
PLAIN = {**{o: ONES[n + 1] if n < 19 else TENS[(n + 1) // 10] for n, o in enumerate(ORDINALS) if '-' not in o}, 'saint': 'st', 'and': 'in', 'an': 'in', 'the': '', 'a': ''}


def alike(a, b):
    """Whether two lots of words are one way of saying a thing, written two ways."""
    a, b = (' '.join(filter(None, (PLAIN.get(w, w) for w in x.split()))) for x in (a, b))
    return a == b


def off(written, heard):
    """Where what was heard differs: [[as written, as heard], ...], a word run together or apart being no difference."""
    a, b, out = words(written), words(heard), []
    for op, i, j, k, n in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op != 'equal' and ''.join(a[i:j]) != ''.join(b[k:n]):
            out.append([' '.join(a[i:j]), ' '.join(b[k:n])])
    return out


def decode(path):
    """A recording as the recognizer takes it. ffmpeg reads the file, as in the repository's other listening: the
    recognizer's own reader (PyAV) and the version of it that requirements/listen.txt pins don't get on."""
    import numpy as np
    r = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', path, '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'], capture_output=True, check=True, timeout=120)
    return np.frombuffer(r.stdout, '<i2').astype(np.float32) / 32768


def hear(where):
    from faster_whisper import WhisperModel
    model, t0, n = None, time.time(), 0
    for name in sorted(x for x in os.listdir(where) if x.endswith('.json')):
        p = os.path.join(where, name)
        with open(p, encoding='utf-8') as f:
            m = json.load(f)
        for day, e in m['days'].items():
            if 'off' in e:
                continue
            model = model or WhisperModel(MODEL, revision=REVISION, device='cpu', compute_type='int8', cpu_threads=os.cpu_count() or 4)
            said, _ = model.transcribe(decode(os.path.join(where, e['file'])), language='en', beam_size=5, condition_on_previous_text=False)
            e['off'] = off(e['text'], ' '.join(s.text for s in said))
            n += 1
            said = [f'"{a}" heard as "{b}"' for a, b in e['off'] if not alike(a, b)]
            if said:
                print(f'  {name[:-5]} {day}: ' + '; '.join(said), flush=True)
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(m, f, ensure_ascii=False, indent=1)
    print(f'{n} heard in {time.time() - t0:.0f} s', flush=True)


def tally(where):
    """Each difference and the reports it's in, the commonest first."""
    by = collections.defaultdict(list)
    for name in sorted(x for x in os.listdir(where) if x.endswith('.json')):
        with open(os.path.join(where, name), encoding='utf-8') as f:
            for day, e in json.load(f)['days'].items():
                for a, b in e.get('off', ()):
                    if not alike(a, b):
                        by[a, b].append(f'{name[:-5]} {day[5:]}')
    for (a, b), at in sorted(by.items(), key=lambda x: (-len(x[1]), x[1])):
        print(f'{len(at):4d}  "{a}" heard as "{b}": ' + ', '.join(at[:6]) + (f' and {len(at) - 6} more' if len(at) > 6 else ''))


def main():
    if len(sys.argv) == 3 and sys.argv[1] == '--off':
        tally(sys.argv[2])
    elif len(sys.argv) == 2:
        hear(sys.argv[1])
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
