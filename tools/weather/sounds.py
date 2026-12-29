#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""How the voices will say the words in the stations' weather that are written one way and said two: "wind", "close",
"read" (docs/weather.md). Kokoro's library of sounds (misaki) goes by the part of speech it takes a word for, and a
report's clipped sentences mislead it: it had Mission Control's "winds south at thirteen" rhyme with "finds". The
recognizer that hears the recordings can't tell, as it writes both the same (tools/weather/listen.py), so this lists
each such word with the words around it, for a person to read through, and after them the words that aren't in its
dictionaries, names mostly, which it says by rule. One that comes out wrong gets a "pron:" line in its station's file,
or other words.

The job that records prints it first (.github/workflows/weather.yml). By hand, before that, it needs the library but not
the voices, and takes a quarter of a minute:

  grep -oE '^(misaki|spacy|num2words|phonemizer-fork|espeakng-loader)==[^ ]+|^en-core-web-sm @ [^ ]+' requirements/voices.txt > /tmp/sounds.txt
  uv run --no-project --python 3.12 --with-requirements /tmp/sounds.txt tools/weather/sounds.py [KEY ...]
"""
import collections, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'voices'))
sys.path.insert(0, HERE)
import reports  # noqa: E402
import shelf  # noqa: E402
from package import say  # noqa: E402

BY_RULE = 2  # what the library marks a sound with that's from none of its dictionaries (theirs are 3 and 4, a "pron:" line's 5)


def two(golds, word):
    """Whether a dictionary has a word down for more than one sound, by its part of speech (a stress apart is one)."""
    e = golds.get(word) or golds.get(word.lower())
    return isinstance(e, dict) and len({re.sub('[ˈˌ]', '', x) for x in e.values() if x}) > 1


def listed(tokens, golds):
    """The words of a report to look at: [(the word, its sound, the words around it, whether it's said by rule)]."""
    out = []
    for i, t in enumerate(tokens):
        rule = t._.rating is not None and t._.rating <= BY_RULE and any(c.isalpha() for c in t.text)
        if rule or t._.rating != 5 and two(golds, t.text):
            around = ''.join(x.text + x.whitespace for x in tokens[max(0, i - 3):i + 4])
            out.append((t.text.lower(), t.phonemes, around.strip(), rule))
    return out


def main():
    from misaki import en, espeak
    ears = {}
    for key in sys.argv[1:] or reports.stations():
        c, bad = reports.read(key)
        if bad:
            sys.exit('\n'.join([f'weather/{key}.md:'] + bad))
        v = reports.voices()[key]
        lang = v['voice'][0]
        if lang not in ears:  # as kokoro.KPipeline has it
            ears[lang] = en.G2P(trf=False, british=lang == 'b', fallback=espeak.EspeakFallback(british=lang == 'b'), unk='')
        found = {False: collections.defaultdict(list), True: collections.defaultdict(list)}
        for day, d in c['days'].items():
            if day >= shelf.first_day():
                for word, sound, around, rule in listed(ears[lang](say(d['text'], v['call'], {**v['pron'], **c['pron']}, lang))[1], ears[lang].lexicon.golds):
                    found[rule][word, sound].append(f'{day[5:]} "{around}"')
        print(f"{key} ({v['voice']})")
        for rule, words in found.items():
            for (word, sound), at in sorted(words.items()):
                print(f"  {word} /{sound}/{', by rule' if rule else ''}: " + '; '.join(at))


if __name__ == '__main__':
    main()
