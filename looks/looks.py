# SPDX-License-Identifier: MPL-2.0
"""The redesign's looks, to choose from (this branch only, not for main): dist/look-<name>.html, each the site's own
page, its engine, its schedule and its controls as they are, in other clothes. A look is a folder here:

style.css, pos.css  its styles, in place of the template's (pos.css, where there is one, is made with its pictures)
radio.html          its radio, in place of the template's
dial.js             its dial, in place of the page's
extra.js            what it adds, run just before the page's last part (20-start.js)
img/                its pictures, copied to dist/looks/<name>/
look.json           its name, its theme colour, what it preloads

base/ is the page as it was when they were drawn (its template, and src/page), which they are all made from, so that
building the one recommended into the site itself leaves the three as they were shown.

tools/build.py calls write_looks with its own page_html, so a look carries the same weeks, stations and policy."""
import json
import re
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE / 'base'


def page_script(look):
    """The page's script as ndlib.page_source joins it, with the look's own dial, and its additions before the start."""
    out = ''
    for p in sorted((BASE / 'page').glob('[0-9][0-9]-*.js')):
        use = look / 'dial.js' if p.name == '12-dial.js' and (look / 'dial.js').exists() else p
        if p.name == '20-start.js' and (look / 'extra.js').exists():
            out += (look / 'extra.js').read_text(encoding='utf-8').partition('\n')[2]
        out += use.read_text(encoding='utf-8').partition('\n')[2]
    return out.rstrip('\n')


def once(text, pattern, new):
    out, n = re.subn(pattern, lambda m: new, text, count=1, flags=re.S)
    assert n == 1, pattern
    return out


def template(look, info, others):
    t = (BASE / 'index.template.html').read_text(encoding='utf-8')
    css = ''.join((look / f).read_text(encoding='utf-8') for f in ('style.css', 'pos.css') if (look / f).exists())
    t = once(t, r'<style>.*?</style>', f'<style>__POSTERS__\n{css}</style>')
    t = re.sub(r'<link rel="preload"[^>]*>\n', '', t)
    t = once(t, r'<script id="catalog"', ''.join(f'<link rel="preload" {p}>\n' for p in info['preload']) + '<script id="catalog"')
    t = once(t, r'<meta name="theme-color" content="[^"]*">', f'<meta name="theme-color" content="{info["theme"]}">')
    t = once(t, r'<section class="radio" id="radio".*?</section>', (look / 'radio.html').read_text(encoding='utf-8').rstrip('\n'))
    t = once(t, r'<footer>', '<footer><p class="looks">Look ' + info['letter'] + ', ' + info['name'] + '. ' + ' '.join(f'<a href="{o["file"]}">See look {o["letter"]}, {o["name"].lower()}</a>' for o in others) + '</p>')
    return t.replace('__PAGE__', page_script(look))


def write_looks(dist, page_html):
    """Writes each look's page and pictures into dist; page_html(template) fills a template as the live page is filled."""
    looks = [(p.parent, dict(json.loads(p.read_text(encoding='utf-8')), file=f'look-{p.parent.name}.html')) for p in sorted(HERE.glob('*/look.json'))]
    shutil.rmtree(dist / 'looks', ignore_errors=True)
    if not looks:
        return
    shutil.copytree(HERE / 'fonts', dist / 'looks' / 'fonts')
    for look, info in looks:
        if (look / 'img').exists():
            shutil.copytree(look / 'img', dist / 'looks' / look.name)
        html = page_html(template(look, info, [i for q, i in looks if q != look]))
        (dist / info['file']).write_text(html, encoding='utf-8')
        size = sum(f.stat().st_size for f in (dist / 'looks' / look.name).glob('*')) if (look / 'img').exists() else 0
        print(f"look {info['letter']}: {info['file']}, {len(html.encode())} bytes, pictures {size}")
