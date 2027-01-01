# SPDX-License-Identifier: MPL-2.0
"""What tools/build.py writes into the page's script elements (audit S5): python3 tools/test_page_data.py

Every string the build writes in, an Archive title say, comes out with no '<' in it and reads back as it went in;
the template is filled in one pass, so text written in is never taken for a placeholder; and the real template,
filled with a catalog whose titles hold the sequences that once could swallow the page ('<!--' then '<script'),
keeps its script elements as the template has them. tools/test_engine.js checks the built page the same way.
"""
import json
import math
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ndlib  # noqa: E402

fails = []


def check(cond, what):
    if not cond:
        fails.append(what)
        print('FAIL', what)


NASTY = ['<!--<script>', '</script><script>window.__ran = 1</script>', '</SCRIPT >', '<!-- -->', 'a\u2028b\u2029c',
         '"quoted" & back\\slash', 'reads __DEBUG__ __PREVIEW__ __BUILD__', "$& $1 $'"]
for x in NASTY:
    out = ndlib.script_json({'t': x, 'list': [x]})
    check('<' not in out and '\u2028' not in out and '\u2029' not in out, f'script_json leaves a < or a line separator in {x!r}: {out}')
    check(json.loads(out) == {'t': x, 'list': [x]}, f'script_json: {x!r} does not read back')

# A week's levels, split for the page (tools/build.py crates_out): the Jukebox's records take theirs to the crate's
# file, and one another station names too keeps its levels in the week as well (audit A9, 8 Dec 2026). In the week of
# 14 Dec the Jukebox's 1904-05 records hold "O come all ye faithful", which the Gramophone plays at Christmas.
lv = {'rec': {'f.mp3': [5.5, 0, 132.3]}, 'side': {'g.mp3': [1, 0, 10]}, 'otr': {'h.mp3': [2, 0, 20]}}
cat = {'jukebox': {'k': 'jukebox', 'y': 1905, 'e': ['rec|f.mp3|132|O come all ye faithful', 'side|g.mp3|10|A side']},
       'holiday': {'gramophone': {'e': ['rec|f.mp3|132|1905|O come all ye faithful']}}, 'whodunit': {'s': [{'i': 'otr', 'e': ['h.mp3|20|An episode']}]}}
crate, week = ndlib.crate_levels(lv, {'rec', 'side'}, cat)
check(crate == {'rec': lv['rec'], 'side': lv['side']}, f'the crate keeps its records\' levels: {crate}')
check(week == {'rec': lv['rec'], 'otr': lv['otr']}, f'the week keeps the levels of a record another station names, and the rest: {week}')

# The page's own script in parts (audit M9): each part names itself on its first line, which the join leaves out; the
# parts join in their names' order where the template says __PAGE__, the last line's newline the template's own, so
# the page closes its script on the line after the last part's; and the tools' joiner (tools/page_source.js) agrees.
import subprocess  # noqa: E402
parts = sorted(p for p in (ndlib.ROOT / 'src' / 'page').glob('*.js'))
texts = [p.read_text(encoding='utf-8') for p in parts]
check(len(parts) >= 10 and all(re.fullmatch(r'\d\d-[a-z-]+\.js', p.name) for p in parts), f'src/page/: parts named NN-name.js: {[p.name for p in parts]}')
check(all(t.startswith(f'// src/page/{p.name}, part of the page') and t.endswith('\n') for p, t in zip(parts, texts, strict=True)), 'each part names itself on its first line and ends its last')
joined = ndlib.page_source()
check(joined == ''.join(t.split('\n', 1)[1] for t in texts)[:-1], 'the parts join in their names\' order, each without its first line, the last newline left out')
full = ndlib.page_template()
check('__PAGE__' not in full and full.count(joined) == 1 and full.split(joined)[1].startswith('\n})();\n</script>'), 'the template takes the joined script once, and closes it on the next line')
js = subprocess.run(['node', '-e', "process.stdout.write(require('./tools/page_source.js').source())"], cwd=ndlib.ROOT, capture_output=True, text=True, check=True).stdout
check(js == joined, 'tools/page_source.js joins the parts as ndlib.page_source does')

# Served without the source's comments (ndlib.bare and lean; audit P10, 29 Dec 2026). That each script is still the same code,
# token for token, with no comment left, is lint's to say (tools/lint.js), as ESLint's own reader says it and only a job
# that has run npm ci has that: Saturday's, which runs this on the week it drafted, doesn't. Here: tools/page_source.js
# leaves out the same, the styles keep all but their comments, and the page keeps its first, which says whose the source is.
served, engine = ndlib.lean(full), ndlib.engine_source()
scripts = lambda h: [x for x in re.findall(r'<script>(.*?)</script>', h, re.S) if x.strip() != '__FAULTS__']  # noqa: E731, src/faults.js, which the build writes in whole
BARE = "const { bare } = require('./tools/page_source.js'); process.stdout.write(JSON.stringify(JSON.parse(require('fs').readFileSync(0, 'utf8')).map(bare)))"
theirs = json.loads(subprocess.run(['node', '-e', BARE], cwd=ndlib.ROOT, input=json.dumps([*scripts(full), engine]), capture_output=True, text=True, check=True).stdout)
check(theirs == [*scripts(served), ndlib.bare(engine)] and len(theirs) == 3, 'tools/page_source.js bare and ndlib.bare leave out the same comments')
check(not re.search(r'(?m)^\s*//', ''.join(theirs)) and all(len(x) < len(y) for x, y in zip(theirs, [*scripts(full), engine], strict=True)), 'the scripts are served without the comments on lines of their own')
style = lambda h: re.search(r'<style>(.*?)</style>', h, re.S).group(1)  # noqa: E731
rules = lambda h: re.sub(r'\s+', ' ', re.sub(r'/\*.*?\*/', '', style(h), flags=re.S)).strip()  # noqa: E731
check(rules(full) == rules(served) and style(served).count('/*') < style(full).count('/*') / 10, f"the styles lose their comments and nothing else: {style(served).count('/*')} left of {style(full).count('/*')}")
check(served.count('<!--') == 1 and served.index('<!-- SPDX-License-Identifier: MPL-2.0') < 200, 'the page keeps its first comment, and that one alone')
check(all(served.count(k) == 1 for k in ndlib.PLACEHOLDERS), 'each placeholder is still where the build fills it')

# What the page weighs (tools/page_weight.py): the page, and what the station that needs the most downloads before it
# plays: the page, its week's file and its own; over budget, a line that says so.
import page_weight  # noqa: E402
import random  # noqa: E402
import tempfile  # noqa: E402
with tempfile.TemporaryDirectory() as tmp:
    d, noise = pathlib.Path(tmp), random.Random(1)
    (d / 'w').mkdir()
    big = lambda n: ''.join(noise.choices('0123456789abcdef', k=2 * n))  # noqa: E731, n bytes once compressed, near enough
    for f, body in {'one.json': {'k': 'laugh', 'c': big(20000)}, 'two.json': {'k': 'wemp', 'c': big(50000)}, 'mon.json': {'from': '2027-01-04', 'x': big(5000)}, 'next.json': {'from': '2027-01-11', 'x': big(10000)}}.items():
        (d / 'w' / f).write_text(json.dumps(body))
    weeks = [{'from': '2027-01-04', 'src': 'w/mon.json', 'parts': ['w/one.json']}, {'from': '2027-01-11', 'src': 'w/next.json', 'parts': ['w/one.json', 'w/two.json']}]
    (d / 'index.html').write_text(f'<script id="catalog" type="application/json">{json.dumps(weeks)}</script>{big(100000)}')
    w = page_weight.weigh(d)
    check(95 < w['page'] < 125 and w['most'][1:] == ('wemp', '2027-01-11') and 155 < w['most'][0] < 200 and w['least'][1:] == ('laugh', '2027-01-04') and w['least'][0] < w['most'][0] - 30, f'the page and its stations weighed: {w}')
    said, over = page_weight.report(d, {'page': 90, 'station': 300})
    check(len(said) == 2 and [n for n, _ in over] == ['page'] and 'budget 90' in over[0][1], f'over budget: the page alone: {over}')
    check([n for n, _ in page_weight.report(d, {'page': 130, 'station': 150})[1]] == ['station'] and not page_weight.report(d, {'page': 130, 'station': 300})[1], 'over budget: a station alone, and neither')

# The real template, filled with a catalog, announcements and a preview note that hold each of the strings above.
tpl = served  # its own script's parts joined in (audit M9)
catalog = [{'from': '2026-11-30', 'catalog': {'gramophone': {'k': 'gramophone', 'e': [f'item{i}|f.mp3|180|1923|{x}|{x}' for i, x in enumerate(NASTY)]}}}]
note, pops = {'note': ' '.join(NASTY)}, [{'id': f'x{i}', 'title': x, 'text': x} for i, x in enumerate(NASTY)]
values = {'__HEAD__': ndlib.head_tags(False), '__POSTERS__': ndlib.poster_css(), '__ENGINE__': '/* the engine */', '__CATALOG__': ndlib.script_json(catalog), '__ANNOUNCE__': ndlib.script_json({'gramophone': {'id': [{'text': x} for x in NASTY]}}),
          '__RIGHTS__': ndlib.script_json({'licences': {}, 'items': {}}), '__ALERTS__': ndlib.script_json({'kotw': [{'t': x} for x in NASTY]}), '__POPUPS__': ndlib.script_json(pops), '__FOLLOW__': ndlib.follow(), '__BUILD__': 'abc1234 2026-12-03 20:00Z', '__DEBUG__': 'false', '__KEEP__': 'true', '__LISTENERS__': 'null', '__FAULTS__': ndlib.fault_script('abc1234 2026-12-03 20:00Z', True), '__PREVIEW__': ndlib.script_json(note)}
page = ndlib.fill_page(tpl, values)
opens = lambda h: len(re.findall(r'<script\b', h, re.I))  # noqa: E731
check(opens(page) == opens(tpl), f'the filled page has {opens(page)} script elements; the template, {opens(tpl)}')
for m in re.finditer(r'<script\b([^>]*)>(.*?)</script', page, re.S | re.I):
    check(not re.search(r'<!--|<script', m.group(2), re.I), f'a script element ({m.group(1).strip() or "the page script"}) holds <!-- or <script')
block = lambda name: page.split(f'<script id="{name}" type="application/json">')[1].split('</script>')[0]  # noqa: E731
check(json.loads(block('catalog')) == catalog, 'the catalog does not read back from the page as it went in')
check(json.loads(block('announcements'))['gramophone']['id'][1]['text'] == NASTY[1], 'the announcements do not read back')
check(json.loads(block('alerts')) == {'kotw': [{'t': x} for x in NASTY]}, 'the emergency alerts do not read back')
check(json.loads(block('popups')) == pops, 'the pop-ups do not read back')
check(json.loads(page.split('const PREVIEW = ')[1].split(';\n')[0]) == note, 'the preview note does not read back')
check("const BUILD = 'abc1234 2026-12-03 20:00Z';" in page and 'const DEBUG_PAGE = false;' in page and 'const KEEP = true;' in page, 'the build, debug and app values are not where the template has them')
check(not re.search(r'__[A-Z]+__', page.replace('reads __DEBUG__ __PREVIEW__ __BUILD__', '')), 'a placeholder left in the page')
# The head's address tags (audit C5): whole addresses from src/site.json, and noindex on a page that isn't listed.
listed, unlisted = ndlib.head_tags(True), ndlib.head_tags(False)
url = ndlib.SITE['url']
check(f'<link rel="canonical" href="{url}">' in listed and f'<meta property="og:image" content="{url}icons/share.jpg">' in listed and url.startswith('https://') and url.endswith('/'),
      'canonical and og:image are whole addresses from src/site.json')
check('noindex' not in listed and unlisted.startswith('<meta name="robots" content="noindex">') and unlisted.endswith(listed), 'noindex on an unlisted page, and only there')
check(page.count('<meta name="robots"') == 1 and page.index('<meta name="robots"') < page.index('</head>') and page.index('og:image" content') < page.index('og:image:width'),
      'the tags in the head, og:image before its width')

# The content policy (audit S4): the page's own script and style by hash, data blocks left out (they never run),
# right after the charset, nothing unsafe.
import base64, hashlib  # noqa: E401,E402
mini = '<!DOCTYPE html>\n<html><head>\n<meta charset="utf-8">\n<style>b{color:red}</style></head><body><script type="application/json">{"a":"<"}</script><script>var x = 1;</script></body></html>'
out = ndlib.with_policy(mini)
pol = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', out)
h = lambda t: "'sha256-%s'" % base64.b64encode(hashlib.sha256(t.encode()).digest()).decode()  # noqa: E731
check(pol and out.index(pol.group(0)) == out.index('<meta charset="utf-8">') + len('<meta charset="utf-8">\n'), 'the policy right after the charset')
check(pol and f"script-src {h('var x = 1;')};" in pol.group(1) and f"style-src {h('b{color:red}')};" in pol.group(1), f'the hashes of the script and the style: {pol and pol.group(1)}')
check(pol and "default-src 'none'" in pol.group(1) and 'unsafe' not in pol.group(1) and 'data:' not in pol.group(1), 'nothing by default, nothing unsafe')

# fill_page wants every placeholder, each once in the template
for wrong in (dict(values, __EXTRA__='x'), {k: v for k, v in values.items() if k != '__RIGHTS__'}):
    try:
        ndlib.fill_page(tpl, wrong)
        check(False, 'fill_page took the wrong set of values')
    except AssertionError:
        pass
try:
    ndlib.fill_page(tpl.replace('__RIGHTS__', ''), values)
    check(False, 'fill_page took a template with a placeholder missing')
except AssertionError:
    pass

# The stations as src/stations.json lists them are the order the page lists them in where it doesn't sort them itself
# (the Radio Log's station list, the credits): band by band, AM, FM then shortwave, as the dial and the guide have
# them, and each band by frequency. On 7 Dec 2026 the Radio Log had 6925 between two FM stations.
BANDS = ('AM', 'FM', 'SW')
listed = [(BANDS.index(s['band']), s['f']) for s in json.loads((ndlib.ROOT / 'src' / 'stations.json').read_text(encoding='utf-8'))['stations']]
check(listed == sorted(listed), 'src/stations.json lists its stations out of band order (AM, FM, shortwave, each by frequency)')

# The posters (DESIGN.md): every station has its four inks and its files, posters/ holds nothing else, and what's
# written in its inks is clear to read (4.5:1, WCAG AA) wherever the page puts them: by day its key ink on its ground
# and on the paper; by night its ground, lifted, on its key ink and on the sheets a shade lighter. Its call letters, in
# the colour that leads (lead: its first, or its second), stand out from its ground (3:1, as big letters must), and no
# two stations' grounds are so near that one could be taken for the other. The mixes are the style's own (--paper and
# --soft, in the template).
STATIONS, PRINT = ndlib.TABLE['stations'], ndlib.TABLE['print']
FILES, NEAREST = ('-plates.webp', '-call.svg', '.webp', '-night.webp', '-stamp.webp', '-stamp-night.webp'), 10  # in CIE Lab, where 2 or 3 is about the least a person sees
rgb = lambda c: [int(c[i:i + 2], 16) for i in (1, 3, 5)] if isinstance(c, str) else c  # noqa: E731
mix = lambda a, b, t: [x + (y - x) * t for x, y in zip(rgb(a), rgb(b), strict=True)]  # noqa: E731


linear = lambda c: [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in (x / 255 for x in rgb(c))]  # noqa: E731


def contrast(a, b):
    lum = [sum(w * v for w, v in zip((.2126, .7152, .0722), linear(c), strict=True)) for c in (a, b)]
    return (max(lum) + .05) / (min(lum) + .05)


def lab(c):
    f = lambda t: t ** (1 / 3) if t > .008856 else 7.787 * t + 16 / 116  # noqa: E731
    x, y, z = (f(sum(w * v for w, v in zip(row, linear(c), strict=True)) / white) for row, white in (((.4124, .3576, .1805), .9505), ((.2126, .7152, .0722), 1), ((.0193, .1192, .9505), 1.089)))
    return 116 * y - 16, 500 * (x - y), 200 * (y - z)


bad = [s['key'] for s in STATIONS if len(s.get('inks', [])) != 4 or not all(re.fullmatch(r'#[0-9a-f]{6}', c) for c in s['inks'])]
check(not bad, f'stations without four inks (src/stations.json): {bad}')
want = {s['key'] + end for s in STATIONS for end in FILES} | {'plain-plates.webp', 'grain.webp', 'mark.webp', 'mark-night.webp', 'README.md'} | {f'page-{p}{end}.webp' for p in PRINT['pages'] for end in ('', '-night')}
have = {p.name for p in (ndlib.ROOT / 'posters').iterdir()}
check(want == have, f'posters/: missing {sorted(want - have)}, not a station\'s {sorted(have - want)} (tools/posters.py)')
# The logo: its red is the needle's own, and its drawing for a browser's tab is in its inks and the stock, nothing else.
logo = PRINT['logo']
check(len(logo) == 4 and f'--stop:{logo[1]}' in tpl, f'the logo\'s four inks, its red the needle\'s (--stop, in the template): {logo}')
drawn = set(re.findall(r'"(#[^"]*)"', (ndlib.ROOT / 'icons' / 'icon.svg').read_text(encoding='utf-8')))
check(drawn == {*logo, PRINT['paper']}, f'icons/icon.svg is drawn in {sorted(drawn)}, not the logo\'s inks and the stock')
trouble = re.findall(r'\.trouble\{(?:[^}]*;)?color:(#[0-9a-f]{6})', tpl)
check(len(trouble) == 2, f'the style\'s two colours for a warning, by day and by night: {trouble}')
for s in [*STATIONS, *({'call': f'the page {p}', 'inks': i} for p, i in PRINT['pages'].items())] if not bad else []:
    ground, key, paper, letters = s['inks'][0], s['inks'][3], PRINT['paper'], ndlib.lifted(s['inks'][0])
    sheet = mix(key, letters, .1)
    for what, text, on in (('key ink on its ground', key, ground), ('key ink on the paper', key, paper), ('lighter text on the paper', mix(paper, key, .74), paper), ('warnings on the paper', trouble[0], paper),
                           ('text by night on its ground', letters, key), ('text by night on a sheet', letters, sheet), ('lighter text by night', mix(sheet, letters, .82), sheet), ('warnings by night', trouble[1], sheet)):
        check(contrast(text, on) >= 4.5, f'{s["call"]}: {what} is {contrast(text, on):.2f}:1')
for i, s in enumerate(STATIONS if not bad else []):
    lead = s.get('lead', 1)
    check(lead in (1, 2) and contrast(s['inks'][lead], s['inks'][0]) >= 3, f'{s["call"]}: its call letters on its ground are {contrast(s["inks"][lead], s["inks"][0]):.2f}:1 (lead, in src/stations.json, is 1 or 2)')
    for t in STATIONS[:i]:
        check(math.dist(lab(s['inks'][0]), lab(t['inks'][0])) >= NEAREST, f"{t['call']}'s and {s['call']}'s grounds are too alike, {math.dist(lab(s['inks'][0]), lab(t['inks'][0])):.1f} apart")
check(set(PRINT['silent']) <= set(PRINT['pages']), f'silent (src/stations.json, print) names a page with no poster: {PRINT["silent"]}')

# The built page names each week's draft by its snapshot file (snap), the hash tools/site_check.py compares with main's
# so that a week drafted again reads as unpublished until the page carries that draft (audit O11, 14 Dec 2026).
built = ndlib.ROOT / 'dist' / 'index.html'
if built.exists():
    weeks = json.loads(built.read_text(encoding='utf-8').split('<script id="catalog" type="application/json">', 1)[1].split('</script>', 1)[0])
    files = {p.stem: p for p in ndlib.SNAPSHOTS.glob('*.json')}
    for w in weeks:
        if w['from'] in files:
            check(w.get('snap') == ndlib.snapshot_hash(files[w['from']].read_bytes()), f'the page names the draft of the week from {w["from"]} as {w.get("snap")}, not its snapshot\'s')
    check(any(w['from'] in files for w in weeks) or not files, 'the page carries none of the snapshots')

print(f'{len(fails)} failures' if fails else 'page data: all checks passed')
sys.exit(1 if fails else 0)
