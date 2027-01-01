# SPDX-License-Identifier: MPL-2.0
"""Dutch, for the station whose announcer speaks it: the sounds of a line, for the model that reads it (model.py, Kitten),
and its years.

The sounds are espeak-ng's, by the same package Kokoro takes its English from (misaki's EspeakG2P), and what the model was
trained on. Its guesses at names are often wrong: it has Veronica's stress on the wrong syllable, and a soft g in Mi Amigo. A "pron:" line in
scripts.txt puts one right, and package.py marks the word in the line as it does for Kokoro, "[Amigo](/aːmˈiɡoː/)". Kokoro's
pipeline reads such a mark itself. Here the line is turned into sounds without its marks, and each marked word's guess is found in
them and replaced, so that the words around it sound as they would have.

  python3 tools/voices/dutch.py          # how each Dutch line in scripts.txt will be said
  python3 tools/voices/dutch.py TEXT     # or this one

That needs the sounds and not the voice: the packages named in tools/weather/sounds.py, which says how to run it with them.
"""
import functools, re, sys

MARK = re.compile(r'\[([^\]]+)\]\(/([^/]+)/\)')
STRESS = '[ˈˌ]*'
WRITTEN = {'ɵ': 'ø'}  # a sound the model was taught by another letter (kittenml's phonemize_v1.py folds more, none of them Dutch)
EITHER = {c: f'[{pair}]' for pair in ('td', 'pb', 'sz', 'fv', 'kɡ', 'xɣ') for c in pair}  # what a word ends in, voiced or not by the word after it
# The numbers to a hundred, each word with its sounds. The guess at a long one is poor (1974 as "negentienvierEN-zeventig"), so a
# year's sounds are put together as its word is (years), and package.py marks every year in a Dutch line with them.
ONES = dict(enumerate([('', ''), ('een', 'ˈeːn'), ('twee', 'tʋˈeː'), ('drie', 'drˈi'), ('vier', 'vˈir'), ('vijf', 'vˈɛɪf'), ('zes', 'zˈɛs'), ('zeven', 'zˈeːvən'), ('acht', 'ˈɑxt'), ('negen', 'nˈeːɣən'),
                       ('tien', 'tˈin'), ('elf', 'ˈɛlf'), ('twaalf', 'tʋˈaːlf'), ('dertien', 'dˈɛrtin'), ('veertien', 'vˈɪːrtin'), ('vijftien', 'vˈɛɪftin'), ('zestien', 'zˈɛstin'), ('zeventien', 'zˈeːvəntin'), ('achttien', 'ˈɑxtin'), ('negentien', 'nˈeːɣəntin')]))
TENS = dict(enumerate([('twintig', 'tʋˈɪntəx'), ('dertig', 'dˈɛrtəx'), ('veertig', 'fˈɪːrtəx'), ('vijftig', 'fˈɛɪftəx'), ('zestig', 'sˈɛstəx'), ('zeventig', 'sˈeːvəntəx'), ('tachtig', 'tˈɑxtəx'), ('negentig', 'nˈeːɣəntəx')], 2))


def run_on(a, b):
    """Two sounds of a word said as one: the first's stress a lesser one, and one n where two meet."""
    return a.replace('ˈ', 'ˌ')[:-1 if a[-1:] == b[:1] == 'n' else None] + b


def number(n):
    """A number under a hundred, in words and in sounds: 72 is "tweeënzeventig", its stress on the seventy."""
    if n < 20:
        return ONES[n]
    (one, heard), (ten, rest) = ONES[n % 10], TENS[n // 10]
    return (one + ('ën' if one.endswith('e') else 'en') + ten, run_on(heard + 'ən', rest)) if one else (ten, rest)


def said(y):
    """A year, in words and in sounds: "negentientweeënzeventig", "tweeduizend", "tweeduizend veertien"."""
    c, (word, heard) = int(y) // 100, number(int(y) % 100)
    if c == 20:
        return f'tweeduizend {word}'.strip(), f'tʋˈeːdœyzənt {heard}'.strip()
    first, sound = number(c)
    return first + word, run_on(sound, heard)


def year(y):
    return said(y)[0]


YEARS = {word: {'d': heard} for word, heard in sorted(map(said, range(1950, 2050)), key=lambda x: -len(x[0]))}  # the longest first: "tweeduizend" is in many


@functools.cache
def ear():
    from misaki.espeak import EspeakG2P
    guess = EspeakG2P(language='nl')
    return lambda text: ''.join(WRITTEN.get(c, c) for c in (guess(text)[0] or '').strip())


def sounds(text):
    """A line's sounds, with each word marked with its own put right. A marked word whose guess isn't in the line's sounds,
    for its neighbors changing it, is an error: nothing is left wrong without a word."""
    said, at = ear()(MARK.sub(r'\1', text)), 0
    for word, right in MARK.findall(text):
        guess = re.sub('[ˈˌ]', '', ear()(word)).strip(' .,')
        m = re.compile(r'(?<!\w)' + STRESS + STRESS.join([*map(re.escape, guess[:-1]), EITHER.get(guess[-1], re.escape(guess[-1]))]) + r'(?!\w)').search(said, at)
        if not m:
            raise ValueError(f'"{word}" ({guess}) is not in the sounds of the line: {said}')
        said, at = said[:m.start()] + right + said[m.end():], m.start() + len(right)
    return said


def main():
    import package
    if len(sys.argv) > 1:
        return print(sounds(' '.join(sys.argv[1:])))
    _, blocks, problems = package.read_scripts()
    for b in blocks:
        for L in b['lines'] if b['voice'][0] == 'd' else ():
            print(f"{L['id']}: {L['text']}\n    {sounds(package.say(L['text'], b['station']['call'], package.prons(b), 'd'))}")
    return sys.exit('\n'.join(problems)) if problems else None


if __name__ == '__main__':
    main()
