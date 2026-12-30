# SPDX-License-Identifier: MPL-2.0
"""The site's pages beside the radio (6 Dec 2026, for the beta): About, Updates, Credits and What doesn't air. Each
opens on a poster of its own, the logo's building in the page's inks (DESIGN.md; "print", in
src/stations.json), over its text on plain paper, and each is static: its content policy lets nothing run but the line
that puts it over the radio in the app (IN_APP) and, on Updates, a few that show each post from its day on (SHOW).
tools/build.py writes them into dist/ beside the radio's page.

  about.html      what Needle & Dial is, its stations, how the schedule works, where the sound comes from, what is
                  synthetic, what plays, and where the code is
  updates.html    src/updates.json's posts, newest first, each from its day on, and the way to its RSS feed (tools/feed.py)
  credits.html    each station's sources: every Archive upload it plays, linked, with the credit and licence its
                  card shows (catalog/rights.json); the Jukebox's sides, too many to list, by their collection
  left-off.html   what doesn't air, and why, station by station, from the records the builds keep: counts and
                  reasons, never a title the private word list holds (Matt's call to come on how such a title shows)
  404.html        what GitHub Pages shows for an address the site doesn't have

And each station's own address, for a link to it (28 Dec 2026, Matt: "A link should be able to open one station"):

  640/index.html  needleanddial.com/640, by its number on the dial: it sends whoever opens it on to the radio, which starts
                  with the needle there (src/page/03-dial-memory.js), and tells a network that draws a picture of the link
                  what the station is, with a picture of its own (icons/links/, tools/icons.js)
"""
import base64
import collections
import datetime
import hashlib
import html
import json
import re
import shutil
from zoneinfo import ZoneInfo

import alerts
from ndlib import FEED, ROOT, SITE, TABLE, date_week, feed_link, follow, head_catalog, icon_links, jukebox_christmas, lifted, logo, now, on_dial, poster_css, typeset, versioned, weather_week, week_date, week_index, week_start

esc = html.escape
BANDS = [('AM', 'AM band'), ('FM', 'FM band'), ('SW', 'Shortwave')]
PAGES = [('about.html', 'About'), ('updates.html', 'Updates'), ('credits.html', 'Credits'), ('left-off.html', "What doesn't air")]
ARCHIVE = 'https://archive.org/details/'
NUMBER = dict(enumerate(['No', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten', 'Eleven', 'Twelve', 'Thirteen']))

PRINT = TABLE['print']

# A page's style: its inks first (page_inks), then the same type, paper and blocks of ink as the radio's page.
CSS = """@font-face{font-family:Archivo;font-weight:400 900;font-stretch:75% 125%;font-display:swap;src:url(fonts/archivo-latin.woff2) format('woff2')}
@font-face{font-family:Archivo;font-weight:400 900;font-display:swap;src:url(fonts/archivo-latin-ext.woff2) format('woff2');unicode-range:U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0300-0303,U+0305-0307,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF}
@font-face{font-family:Archivo;font-style:italic;font-weight:400 800;font-display:swap;src:url(fonts/archivo-italic-latin.woff2) format('woff2')}
@font-face{font-family:'Archivo Fallback';src:local('Arial'),local('Helvetica');size-adjust:98%;ascent-override:89.5%;descent-override:21.4%;line-gap-override:0%}
:root{--grain:url(posters/grain.webp);--soft:color-mix(in srgb,var(--key) 74%,var(--paper));--rule:color-mix(in srgb,var(--key) 35%,var(--paper));--tint:color-mix(in srgb,var(--key) 12%,var(--paper));--gut:max(2.4vw,14px);--side:max(var(--gut),(100% - 1240px)/2);--sans:Archivo,'Archivo Fallback',Arial,sans-serif}
*{box-sizing:border-box;min-width:0}
html{background:var(--flood);scrollbar-color:var(--key) var(--paper);overflow-x:clip} /* and body's: without this one a browser takes body's for the window's, which a finger drags sideways over the waves */
body{margin:0;background:var(--grain) var(--flood);color:var(--key);font:17px/1.55 var(--sans);overflow:clip;display:flex;flex-direction:column;min-height:100svh} /* clip: on a short page the waves go on below its end, and it scrolled there */
body>footer{flex:1 0 auto;align-content:start}
a{color:inherit;text-underline-offset:3px;text-decoration-thickness:1px}@media(hover:hover){a:hover{text-decoration-thickness:2px}}
:focus-visible{outline:3px solid var(--key);outline-offset:3px}
::selection{background:var(--key);color:var(--paper)}
/* The poster: the logo, the site's name and the pages across its top, the page's title and what it's about, and the logo's
   building on its floor, its waves going out over all of it: a screen of dots, turned as the press turns it, that shows
   through rings */
.top{position:relative;z-index:1;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:0 28px;padding:12px var(--side) 0}
.home{--m:60px;position:relative;display:flex;align-items:center;min-height:var(--m);padding-left:calc(var(--m) + 8px);font-weight:900;font-stretch:125%;font-size:30px;line-height:1;letter-spacing:-.03em;text-decoration:none}
.home::before{content:"";position:absolute;left:calc(var(--m)*-.075);top:0;width:var(--m);height:var(--m);background:var(--logo) center/contain no-repeat}
nav ul{display:flex;flex-wrap:wrap;gap:0 24px;margin:0;padding:0;list-style:none}
nav a{display:block;padding:11px 0;font-weight:700;font-size:16px;line-height:22px;text-decoration:none}
@media(hover:hover){nav a:hover{text-decoration:underline;text-decoration-thickness:2px;text-underline-offset:5px}}nav a[aria-current="page"]{text-decoration:underline;text-decoration-thickness:4px;text-underline-offset:6px}
.head{--art:clamp(300px,34vw,460px);position:relative;isolation:isolate;display:grid;align-content:end;min-height:var(--art);padding:clamp(28px,5vw,56px) var(--side) calc(var(--art)*.12 + 30px)}.head>*{max-width:calc(100% - var(--art) - 12px)}
.head::before,.head::after,.head .art{content:"";position:absolute;z-index:-1;pointer-events:none}
.head::after{inset:auto 0 0;height:calc(var(--art)*.12);background:var(--grain) var(--floor)}
.head .art{right:var(--side);bottom:0;z-index:0;width:var(--art);max-width:none;height:var(--art);background:var(--pic) center/contain no-repeat}
.head::before{--r:1250px;right:calc(var(--side) + var(--art)*.5 - var(--r));bottom:calc(var(--art)*.714 - var(--r));width:calc(2*var(--r));height:calc(2*var(--r));rotate:22deg;background:radial-gradient(circle,var(--wave) 2px,#0000 2.5px) 0 0/7px 7px;--rings:repeating-radial-gradient(circle,#0000 0 16px,#000 21px 25px,#0000 30px 46px),radial-gradient(closest-side,#000 10%,#0000);-webkit-mask:var(--rings);-webkit-mask-composite:source-in;mask:var(--rings);mask-composite:intersect}
h1{margin:0 0 18px;font-weight:900;font-stretch:125%;font-size:clamp(40px,7vw,92px);line-height:.95;letter-spacing:-.04em;text-wrap:balance}
.lede{margin:0;font-size:clamp(18px,1.7vw,21px);font-weight:500;line-height:1.4;text-wrap:pretty}
/* Its text, on plain paper: each part's heading beside what it heads */
.text{position:relative;background:var(--grain) var(--paper)}
.text>section{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,2fr);gap:0 48px;width:min(1240px,100% - 2*var(--gut));margin-inline:auto;padding:38px 0 34px}.text>section+section{border-top:1px solid var(--rule)}.text>section[hidden]{display:none}.text>section>div{grid-column:2}#past{scroll-margin-top:56px}
h2,.text header{align-self:start;position:sticky;top:18px}h2{margin:0 0 12px;font-weight:900;font-stretch:118%;font-size:24px;line-height:1.08;letter-spacing:-.03em;text-wrap:balance}@media(min-width:1200px){h2{font-size:30px}}
h3{margin:0 0 4px;font-weight:800;font-stretch:108%;font-size:21px;line-height:1.25;letter-spacing:-.015em;text-wrap:balance}
p{margin:0 0 14px;max-width:54ch}p,li{text-wrap:pretty}@media(display-mode:standalone){.app-out{display:none}}
ul.plain{list-style:none;margin:0 0 16px;padding:0}ul.plain>li{padding:9px 0;border-top:1px solid var(--rule);font-size:16px;line-height:1.42}
ul.plain>.n{padding-right:max(0px,100% - 60ch);display:grid;grid-template-columns:4.1em minmax(0,1fr);gap:0 16px;align-items:baseline}.count{font-weight:900;font-stretch:112%;font-size:21px;line-height:1.2;letter-spacing:-.03em;font-variant-numeric:tabular-nums;text-align:right}
.call{font-weight:800}a[href*="creativecommons.org/"]{white-space:nowrap}
.rss{margin:-6px 0 0}.rss a{display:inline-flex;align-items:center;gap:9px;min-height:48px;font-weight:700}.rss svg{flex:none;width:20px;height:20px;fill:currentColor}section:not([hidden])~section .rss{display:none} /* under the first heading in sight */
article{scroll-margin-top:20px;padding:26px 0 14px;border-top:1px solid var(--rule)}article:first-child,[hidden]+article{padding-top:0;border-top:0}article h3{max-width:526px}article h3+p{margin-top:8px}.when{margin:0 0 2px;font-weight:700;font-size:15px;color:var(--soft)}
picture{display:block;max-width:54ch;margin:12px 0 16px}.pic{display:block;max-width:54ch;margin:12px 0 16px}.pic picture{margin:0}@media(hover:hover){.pic:hover{translate:0 -2px}}picture img{display:block;width:100%;height:auto;outline:2px solid var(--rim);outline-offset:-2px}
/* The way to a new station, at the end of its post: a ticket to it, notched and perforated as the radio's own is. Its stub is
   the station's stamp, as the presets are, and past the perforation is what a press does. A frequency that two share has a
   stub for each, on a phone one over the other */
.tunes{display:flex;flex-wrap:wrap;gap:14px 16px;max-width:54ch;margin:20px 0 18px}.tune{--go:94px;flex:1 1 250px;max-width:362px;text-decoration:none}.tune:has(.stub+.stub){max-width:440px}
.tk{position:relative;display:flex;height:92px;--at:calc(100% - var(--go) + 1.5px);--cut:#0000 7.5px,#000 8px;-webkit-mask:radial-gradient(circle at var(--at) 0,var(--cut)),radial-gradient(circle at var(--at) 100%,var(--cut));-webkit-mask-composite:source-in;mask:radial-gradient(circle at var(--at) 0,var(--cut)),radial-gradient(circle at var(--at) 100%,var(--cut));mask-composite:intersect}
.tk::after{content:"";position:absolute;inset:0;z-index:3;--ring:#0000 7.5px,var(--rim) 8px 9.5px,#0000 10px;background:radial-gradient(circle at var(--at) 0,var(--ring)),radial-gradient(circle at var(--at) 100%,var(--ring));box-shadow:inset 0 0 0 2px var(--rim)} /* by night its cut edge, round the notches too */
.stub{position:relative;flex:1 1 0;background:var(--fl);color:var(--tx)}.stub::before{content:"";position:absolute;inset:0;z-index:2;background:var(--grain)}.stub b{position:absolute;left:12px;top:11px;width:calc(100% - 82px);max-width:104px;height:28px;overflow:hidden;color:transparent;background:var(--cl);-webkit-mask:var(--cal) 0 0/contain no-repeat;mask:var(--cal) 0 0/contain no-repeat}
.stub::after{content:"";position:absolute;right:6px;bottom:24px;width:64px;height:64px;background:var(--small) center bottom/contain no-repeat}
.stub span{position:absolute;z-index:1;left:12px;top:44px;font-weight:800;font-size:14px;line-height:18px}.stub span+span{inset:auto 0 0;padding:0 12px;background:var(--tx);color:var(--fl);font-weight:700;font-stretch:88%;line-height:24px;white-space:nowrap}
.go{flex:none;display:grid;place-items:center;width:var(--go);background:radial-gradient(circle,var(--fl) 1.2px,#0000 1.6px) 0 50%/3px 7px repeat-y,var(--grain) var(--tx);color:var(--fl);font-weight:800;font-size:18px}
@media(hover:hover){.tune:hover .tk{translate:0 -2px}}.tune:active .tk{translate:0 1px}@media(max-width:543px){.tune,.tune:has(.stub+.stub){max-width:none}}
@media(max-width:459px){.tune:has(.stub+.stub) .tk{display:grid;grid-template-columns:minmax(0,1fr) var(--go);height:auto}.tune:has(.stub+.stub) .stub{height:92px}.tune:has(.stub+.stub) .go{grid-area:1/2/3}}
summary{width:fit-content;min-height:48px;margin-bottom:8px;padding:11px 16px;background:var(--grain) var(--tint);box-shadow:inset 0 0 0 2px var(--rim);font-weight:700;cursor:pointer}
/* A station's row on About, with its preset's picture, and its part of Credits, with its poster */
[data-key]{--fl:var(--g);--tx:var(--k);--cl:var(--l);--small:var(--sday);--big:var(--day)}
table{width:100%;border-collapse:collapse;font-size:16px;line-height:1.4}th,td{padding:7px 18px 7px 0;border-top:1px solid var(--rule);text-align:left}thead th,tr:first-child>.band{border-top:0}
thead th{font-weight:700;font-size:14px;color:var(--soft)}th.band{padding-top:24px;font-weight:800;font-stretch:112%;font-size:18px;letter-spacing:-.02em}
.dial .call{position:relative;height:66px;padding-left:68px;white-space:nowrap}.dial .call::before{content:"";position:absolute;left:0;top:6px;width:54px;height:54px;background:var(--fl) var(--small) center/cover}.dial .nm{font-weight:700}.dial .nm,.dial .fmt{text-wrap:balance}
h2[data-key]{display:grid}h2 .nm{display:block}h2[data-key]::before{content:"";grid-area:1/1;width:min(100%,200px);aspect-ratio:10/13;margin-bottom:14px;background:var(--grain),var(--fl) var(--big) center/cover}
h2[data-key]::after{content:"";grid-area:1/1;width:176px;aspect-ratio:2.9;margin:13px 0 0 12px;background:var(--cl);-webkit-mask:var(--cal) center/contain no-repeat;mask:var(--cal) center/contain no-repeat}
footer{position:relative;display:flex;flex-wrap:wrap;align-items:baseline;gap:24px 72px;padding:34px var(--side) 52px;background:var(--grain) var(--key);color:var(--paper);font-size:15px;text-wrap:pretty}footer :focus-visible{outline-color:var(--paper)}footer>div{flex:1 1 560px}
.follow p{margin:0 0 12px;font-weight:800;font-size:18px}.follow div{display:flex;flex-wrap:wrap;justify-content:space-between;margin:0 -8px}
.follow a{display:grid;place-items:center;width:48px;height:48px;padding:0}.follow svg{width:32px;height:32px;fill:#fff}@media(hover:hover){.follow a:hover{background:color-mix(in srgb,#fff 18%,#0000)}}
@media(prefers-color-scheme:dark){:root{--soft:color-mix(in srgb,var(--key) 82%,var(--paper))}[data-key]{--fl:var(--k);--tx:var(--n);--cl:var(--n);--small:var(--snight);--big:var(--night)}footer{background:var(--grain) var(--flood);color:var(--key)}footer :focus-visible{outline-color:var(--key)}}
@media(max-width:899px){.text>section{grid-template-columns:minmax(0,1fr);padding:30px 0 24px}.text>section>div{grid-column:1}#past{scroll-margin-top:108px}h2,.text header{position:static}.rss{margin-bottom:10px}h2[data-key]{grid-template-columns:92px minmax(0,1fr);gap:0 16px;align-items:center}h2[data-key]::before{width:auto;margin:0}h2[data-key]::after{align-self:start;width:80px;margin:6px 0 0 6px}}
@media(max-width:599px){.top{padding-top:8px}.home{--m:46px;font-size:21px}nav ul{gap:0 min(18px,3.9vw)}nav a{font-size:15px}nav li:first-child{position:absolute;top:9px;right:var(--side)}
  .head{--art:66vw;min-height:0;padding:26px var(--side) calc(var(--art) + 4px)}.head>*{max-width:none}.head::before{--r:700px}
  .dial,.dial tbody,.dial tr,.dial td,.dial th{display:block}.dial thead{display:none}.dial tr{position:relative;min-height:70px;padding:7px 0 7px 68px;border-top:1px solid var(--rule)}.dial tr:has(.band){min-height:0;padding:20px 0 6px;border:0}
  .dial td,.dial th,.dial .band{height:auto;padding:0;border:0}.dial .call{position:static;height:auto;padding:0}.dial .call::before{top:8px}.dial .fmt{font-size:15px;color:var(--soft)}ul.plain>.n{grid-template-columns:3.2em minmax(0,1fr);gap:0 12px}}
@media(forced-colors:active){.follow svg{fill:CanvasText}.head::before,.head::after{display:none}.head .art,.dial .call::before,h2[data-key]::before,h2[data-key]::after,.tk{forced-color-adjust:none}}"""


def page_inks(name):
    """A page's own colours: its ground, its key ink, the paper, its waves (none on a silent page) and its floor by day; by
    night the ground's its key ink, as a station's is, its ground, lifted, letters it, and what lies on it has the cut
    edge of the stock (src/index.template.html)."""
    ground, first, second, key = PRINT['pages'][name]
    pic = lambda end: f'url(posters/page-{name}{end}.webp)'  # noqa: E731
    wave = lambda a, much: '#0000' if name in PRINT['silent'] else f'color-mix(in srgb,{a} {much}%,{first})'  # noqa: E731
    return (f':root{{color-scheme:light;--flood:{ground};--key:{key};--paper:{PRINT["paper"]};--rim:#0000;--wave:{wave(ground, 76)};--floor:{second};--logo:url(posters/mark.webp);--pic:{pic("")}}}'
            f'@media(prefers-color-scheme:dark){{:root{{color-scheme:dark;--flood:{key};--key:{lifted(ground)};--paper:color-mix(in srgb,var(--flood) 90%,var(--key));--rim:{PRINT["night"]};--wave:{wave(key, 70)};--floor:color-mix(in srgb,{key} 40%,{second});--logo:url(posters/mark-night.webp);--pic:{pic("-night")}}}}}\n')


def flabel(s):
    return f"{s['f']} AM" if s['band'] == 'AM' else f"{s['f'] / 1000:.3f} MHz" if s['band'] == 'SW' else f"{s['f']:.1f} FM"


def name_of(s):
    return s.get('tag') or s['name'] if s['name'] == s['call'] else s['name']


def stations(k):
    """The stations the pages list in schedule week k, in dial order: AM, FM and shortwave, each by frequency. Those on
    the dial by the start it goes by (ndlib.on_dial), and any whose first week is the next, with its date (since): a
    page built one week is read the next. Before (audit C9, 21 Dec 2026) the pages listed every station in the table,
    840's two weeks before their first."""
    return sorted((s for s in TABLE['stations'] if on_dial(s, k + 1)), key=lambda s: ([b for b, _ in BANDS].index(s['band']), s['f']))


def since(s, k):
    """The day a station listed before its first week comes on the air ('11 January 2027'), or None once it's on."""
    return None if on_dial(s, k) else taped(s['start'])


def weather_by(k):
    """Whether the stations' weather (catalog/weather.json) airs in schedule week k or the next: the pages tell of it from
    the week before its first, as they list a station."""
    p = ROOT / 'catalog' / 'weather.json'
    lib = json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
    return any(weather_week(lib, w)['d'] for w in (k, k + 1))


def alerts_on(k):
    """Whether a station listed in schedule week k gives emergency alerts by then or in the week after (tools/alerts.py,
    docs/alerts.md): the pages tell of them from the week before the first, as they list a station."""
    listed = {s['key'] for s in stations(k)}
    firsts = [alerts.first(key, a) for key, a, _ in alerts.every()[0] if key in listed]
    return any(t and week_index(t) <= k + 1 for t in firsts)


def years(k):
    """{pd}: the latest year whose recordings are in the US public domain in week k (src/page/02-weeks.js pdYear);
    {last}: the Gramophone's latest record in its crate that week."""
    pd = int(week_date(k)[:4]) - 101
    g = head_catalog(week=k).get('gramophone') or {'e': []}
    last = max((int(e.split('|')[3]) for e in g['e']), default=pd)
    return pd, last


def policy(page):
    """The page's content policy: its style block and any script by hash, fonts, pictures and the app's details
    (tools/app.py) from the site, nothing else."""
    sha = lambda tag: ["'sha256-%s'" % base64.b64encode(hashlib.sha256(x.encode('utf-8')).digest()).decode()  # noqa: E731
                       for x in re.findall(rf'<{tag}>(.*?)</{tag}>', page, re.S)]
    scripts = sha('script')
    return "; ".join(["default-src 'none'", 'style-src ' + ' '.join(sha('style')), 'script-src ' + (' '.join(scripts) if scripts else "'none'"),
                      "img-src 'self'", "font-src 'self'", "manifest-src 'self'", "base-uri " + ("'self'" if '<base ' in page else "'none'"), "form-action 'none'"])


def sections(body):
    """A page's text in its parts: each heading, if it has one, and what it heads. One with something of its own under it is
    in a header with that (Updates)."""
    parts = (re.fullmatch(r'(<header>.*?</header>|<h2\b.*?</h2>)?\s*(.*?)\s*', x, re.S).groups('') for x in re.split(r'(?=<header>)|(?<!<header>)(?=<h2\b)', body))
    return '\n'.join(f'<section>{head}\n<div>{text}</div></section>' for head, text in parts if head or text)


# In the app a page lies over the radio (src/page/02-pages.js), so one the app is opened on, by a link from elsewhere, gives
# way to the radio, which puts it there. Without that the app would have no radio in it: its links back open another window.
IN_APP = "if(top===self&&matchMedia('(display-mode: standalone)').matches)location.replace('./#%s')"


def page(name, title, desc, body, listed, inks=None):
    """One page: its poster, with its title and the first paragraph (.lede) on it, then its text. One that isn't among PAGES
    (404.html) takes another's inks, and is shown for an address at any depth, so its links start at the site's root."""
    key, lost = inks or name.split('.')[0], name not in dict(PAGES)
    posters = poster_css() + '\n' if ' data-key="' in body else ''  # the stations', where it shows them
    lede, _, text = body.partition('</p>')
    # The radio's own window is named radio (src/page/13-controls.js): with one open, playing, the links back go to it, by a
    # place on its page, so that it isn't loaded again and plays on; with none, they open it.
    nav = '<ul><li><a href="./#radio">Radio</a></li>' + ''.join(f'<li><a href="{f}"' + (' aria-current="page"' if f == name else '') + f'>{esc(typeset(t))}</a></li>' for f, t in PAGES) + '</ul>'
    robots = '' if listed else '<meta name="robots" content="noindex">\n'
    canonical = f'<link rel="canonical" href="{esc(SITE["url"] + name)}">\n'
    ground, _, _, ink = PRINT['pages'][key]
    out = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{'<base href="/">' if lost else f'<script>{IN_APP % name}</script>{chr(10)}'}<title>{esc(typeset(dict(PAGES).get(name, title)))} · Needle &amp; Dial</title>
<meta name="description" content="{esc(typeset(desc))}">
<meta name="theme-color" content="{ground}" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="{ink}" media="(prefers-color-scheme: dark)">
{icon_links()}
{feed_link()}
<link rel="manifest" href="app.webmanifest">
{robots}{'' if lost else canonical}<link rel="preload" href="fonts/archivo-latin.woff2" as="font" type="font/woff2" crossorigin>
<style>{page_inks(key)}{posters}{CSS}</style>
</head>
<body>
<header class="top"><a class="home" href="./#radio">Needle &amp; Dial</a><nav aria-label="Pages">{nav}</nav></header>
<main>
<div class="head"><h1>{esc(typeset(title))}</h1>
{typeset(lede)}</p><i class="art"></i></div>
<div class="text">
{sections(typeset(text))}
</div>
</main>
<footer><div>Needle &amp; Dial is a prototype, not affiliated with the Internet Archive. Station call letters are fictional. <a href="./#radio">Back to the radio</a> · <a href="https://archive.org/donate">Donate to the Internet Archive</a> · <a href="./#legal">Privacy, terms and takedowns</a>.</div>
{follow()}</footer>
</body>
</html>
"""
    if not lost:  # which no radio opened, so its links stay in its own window
        out = out.replace('href="./#', 'target="radio" href="./#')
    charset = '<meta charset="utf-8">\n'
    return out.replace(charset, charset + f'<meta http-equiv="Content-Security-Policy" content="{policy(out)}">\n', 1)


# ---- About -----------------------------------------------------------------------------------------------------------
def about(k, pd, last):
    listed, rows = stations(k), []
    news = ' and '.join(f"{esc(s['call'])}'s" for s in listed if s.get('news'))  # the stations whose newscasts are written for the site
    for band, label in BANDS:
        ss = [s for s in listed if s['band'] == band]
        rows.append(f'<tr><th class="band" colspan="3" scope="colgroup">{esc(label)}</th></tr>')
        rows += [f'<tr data-key="{s["key"]}"><td class="call">{esc(s["call"])} · {esc(flabel(s))}</td><td class="nm">{esc(name_of(s))}</td>'
                 f'<td class="fmt">{esc(s["fmt"].replace("{last}", str(last)))}{f" (from {since(s, k)})" if since(s, k) else ""}</td></tr>' for s in ss]
    written = (f" So are {news} newscasts: each day's are written as the news stood on the same date in 1999, from the reporting of the time, "
               "and the radio marks them as written for the site.") if news else ''
    wx = weather_by(k)
    if wx:
        written += (" So is the weather most stations give between shows: their own city's, as NOAA's records have it for the same date in the year "
                    "one of their shows comes from, and the radio marks that too.")
    warned = ("<p>Some stations break into their programs for emergency alerts, as American stations did in the year each one keeps. They're made for the site too: tests, a "
              "notice of where to tune in an attack and, on a few days, a warning the National Weather Service gave on that date, which a computer's voice reads. "
              'None is for today, and the real alert tones are never played.</p>\n') if alerts_on(k) else ''
    return f"""<p class="lede">Needle &amp; Dial is a radio for the sound the Internet Archive keeps. Each of its stations keeps a format, as a real station does, and you tune them on a dial by hand.<span class="app-out"> It can be an app, too: <a href="./#apph">put it on your phone or computer</a>.</span></p>
<h2>The stations</h2>
<table class="dial"><thead><tr><th scope="col">Station</th><th scope="col">Name</th><th scope="col">Format</th></tr></thead><tbody>
{chr(10).join(rows)}
</tbody></table>
<h2>One schedule for everyone</h2>
<p>Every station runs on a fixed weekly schedule that each listener's browser works out from the same starting moment, so everyone tuned to a station hears the same program at the same second. Dramas start on the hour or the half hour, and station IDs, vintage commercials and short pieces fill the gaps between programs, with each station's legal ID near the top of every hour. A week's schedule is drawn up the Saturday before it starts, from what the Archive holds that day, and the Radio Log under the radio prints it.</p>
<h2>Where the sound comes from</h2>
<p>Every program and every record streams from its page on the Internet Archive, and the radio links each one to its page: the site itself serves only the stations' announcements, jingles{', newscasts, weather and alerts' if wx and warned else ', newscasts and weather' if wx else ' and newscasts'}. The Archive's contributors uploaded the recordings: the Old Time Radio Researchers, the Ron Bowser–John Dunning Project, the Suspense Project, the Whistler Project, the Joe Hehn Memorial Collection, LibriVox's volunteer readers, the Great 78 Project, the Library of Congress's National Jukebox, the Live Music Archive's tapers, musicians and labels who share their own recordings, NASA, and the listeners who taped pirate radio off the air. <a href="credits.html">Credits</a> names each station's sources. If you enjoy what you hear, <a href="https://archive.org/donate">give to the Archive</a>.</p>
<h2>What plays</h2>
<p>Recordings their uploaders shared, under the license each gives where there is one: the radio names it, with the credit it asks for. On the Jukebox and the Gramophone, records published in {pd} or earlier, which are out of copyright in the US. On Nocturne, works published in {pd + 5} or earlier, in recordings their performers put in the public domain or under Creative Commons.</p>
<p>The recordings are of their time, and some carry its attitudes. Some are kept off the air, by rules a person set and by a person who has listened to them: <a href="left-off.html">What doesn't air</a> counts them, station by station, and says why. 558, 87.9 and 6925 play pirate radio as it went out, and <a href="./#warnh">the radio's page warns</a> that some of it is crude or offensive.</p>
<h2>What's synthetic</h2>
<p>The stations' announcements, their legal IDs and the lines between programs, are read by synthetic voices made with Kokoro, an open text-to-speech model, from scripts written for the site.{written}</p>
{warned}<p>Most stations read their legal ID over a few seconds of a public-domain record, the station's jingle, which <a href="credits.html#jingles">Credits</a> names. The chimes, the interval signals, Mission Control's Quindar tones and 6925's Morse code are tones the radio plays itself. Nothing else is made for the site: every {'other ' if news else ''}program and every piece of music is a recording from the Archive.</p>
<h2>When something's wrong</h2>
<p>Press Report by email, under the program's title, while the recording plays: it writes an email to <a href="mailto:reports@needleanddial.com">reports@needleanddial.com</a> in your mail app with what was playing filled in. Without a mail app, write to that address with the station, the title and when it aired. To have a recording you hold the rights to taken off the air, write to <a href="mailto:takedown@needleanddial.com">takedown@needleanddial.com</a>, or see <a href="./#takedownh">If a recording shouldn't be here</a>. Questions and suggestions go to <a href="mailto:info@needleanddial.com">info@needleanddial.com</a>.</p>
<h2>The code</h2>
<p>Needle &amp; Dial's code is open source, under the <a href="https://mozilla.org/MPL/2.0/">Mozilla Public License 2.0</a>: anyone can read it, reuse it or suggest a change <a href="https://github.com/Stargazer-Media/needle-and-dial">on GitHub</a>. The license doesn't cover the announcements, jingles, newscasts, weather reports and alerts, the site's name and logo, or the recordings, which belong to their owners.</p>"""


# ---- Updates ---------------------------------------------------------------------------------------------------------
# A post waits for 12:01 AM on its day, by New York's clock (Matt, 29 Dec 2026), and its pop-up with it: a new station has been
# on the air for a minute by then. A day's posts are spread over the day (live_at). The page has each from the build before,
# out of sight, and SHOW shows it in its time, however long ago the site was last built. One that's under Coming up until then
# goes from there.
LIVE = 60  # seconds into its day
SHOW = """(() => { const now = Date.now() / 1000, soon = document.getElementById('soon');
  for (const post of document.querySelectorAll('article')) { const due = post.dataset.live <= now; if (post.closest('#past')) post.hidden = !due; else if (due) post.remove(); }
  if (soon && !soon.querySelector('article')) soon.closest('section').hidden = true; })();"""


POP_DAYS = 1  # how long an update's pop-up goes on showing, from its day: a day at most (Matt, 28 Dec 2026)


def read_updates():
    return json.loads((ROOT / 'src' / 'updates.json').read_text(encoding='utf-8'))['entries']


def popups():
    """The updates that show themselves in a box over the radio, once each (popup, in src/updates.json; the page's
    part of it is src/page/19-popup.js), newest first, those past showing left out. Two of a day share the box, and the
    one whose post goes live first (posts) is at its top: a new station's, whose post is there from the day's first
    minute. Each has its name (id), which a browser keeps once its box has been closed; when it shows from and until, in
    seconds since 1970, from 12:01 AM Eastern on its day (LIVE); its title, the update's unless it has its own, and its
    words; its stations; and its link, words and a place on the page, if it has one."""
    out = []
    for e in reversed(read_updates()):
        if isinstance(e.get('popup'), dict):  # one of its own; a name there is another update's, which speaks for this one too
            p, day = e['popup'], datetime.date.fromisoformat(e['date'])
            into = datetime.timedelta(days=day.weekday())  # its week's Monday to it: the clocks change after a Sunday's midnight
            at = int((week_start(date_week((day - into).isoformat())) + into).timestamp()) + LIVE
            out.append({'id': p['id'], 'at': at, 'until': at + POP_DAYS * 86400, 'title': typeset(p.get('title') or e['title']), 'text': typeset(p['text']),
                        'stations': p.get('stations', []), **({'link': p['link']} if 'link' in p else {})})
    return sorted((p for p in out if p['until'] > now().timestamp()), key=lambda p: -p['at'])


def address(to):
    """A link's address as an update has it: a number is a station's on the dial, and opens the radio there (LINK, in
    src/page/03-dial-memory.js), and a network's name is the site's account on it (social, in src/site.json)."""
    return f'./#{to}' if re.fullmatch(r'\d{2,5}(\.\d)?', to) else next((a['url'] for a in SITE['social'] if a['name'] == to), to)


def marked(text):
    """A line of an update as src/updates.json has it, in HTML: *a show's title* is in italics, and [words](address) is a
    link."""
    html = re.sub(r'\*([^*]+)\*', r'<i>\1</i>', esc(typeset(text)))
    return re.sub(r'\[([^\]]+)\]\(([^)\s]+)\)', lambda m: f'<a href="{address(m[2])}">{m[1]}</a>', html)


def unmarked(text):
    """The same line as plain text, for where there's no HTML."""
    return re.sub(r'\*([^*]+)\*', r'\1', text)


def prose(text):
    """A post's paragraphs (its text, or a list of them)."""
    return [marked(x) for x in ([text] if isinstance(text, str) else text)]


def picture(post):
    """A post's picture, if it has one: icons/posts/, by day and by night (tools/icons.js prints them), and what's in it, for
    who can't see it (alt). One that looks as if it can be pressed, as RSS's logo does, goes somewhere (to)."""
    if 'picture' not in post:
        return ''
    name, alt, to = post['picture']['name'], esc(typeset(post['picture']['alt'])), post['picture'].get('to')
    html = (f'<picture><source media="(prefers-color-scheme:dark)" srcset="icons/posts/{name}-night.webp">'
            f'<img src="icons/posts/{name}.webp" width="{PICTURE[0]}" height="{PICTURE[1]}" loading="lazy" alt="{alt}"></picture>')
    return f'<a class="pic" href="{address(to)}">{html}</a>' if to else html


PICTURE = 1200, 600  # px


def tickets(post):
    """The way to each new station that a post announces (stations), at its end (Matt, 29 Dec 2026): for each number on the dial
    that, the link's words where there's no ticket (the feed's), and the stations there, 840's two at one."""
    on = {}
    for s in (next(s for s in TABLE['stations'] if s['key'] == key) for key in post.get('stations', [])):
        on.setdefault(f"{s['f']:g}", []).append(s)
    who = lambda s: name_of(s) if s.get('free') else f"{s['call']}, {name_of(s)}"  # noqa: E731
    return [(f, f'Tune in to {flabel(there[0])}: {" and ".join(map(who, there))}', there) for f, there in on.items()]


def ticket_office(post):
    """Those tickets on the page. Its call letters are a picture of them over their text, as on a poster, and a pirate's that's
    named for its frequency has only AM or FM under that."""
    stub = lambda s: f'<span class="stub" data-key="{s["key"]}"><b>{esc(s["call"])}</b> <span>{esc(flabel(s).removeprefix(s["call"] + " "))}</span> <span>{esc(typeset(name_of(s)))}</span></span> '  # noqa: E731
    out = ''.join(f'<a class="tune" href="./#{f}"><span class="tk">{"".join(map(stub, there))}<span class="go" data-key="{there[-1]["key"]}">Tune in</span></span></a>' for f, _, there in tickets(post))
    return f'<div class="tunes">{out}</div>' if out else ''


def live_at(day, nth=0, of=1):
    """When a day's posts go live, in UTC: the first at 12:01 AM in New York (LIVE), and the others spread evenly over the day,
    so that nobody's reader has them all at once (Matt, 29 Dec 2026). Of two the second is at 12:01 PM, and of three the
    others are at 8:01 AM and 4:01 PM."""
    clock = datetime.datetime.combine(datetime.date.fromisoformat(day), datetime.time()) + datetime.timedelta(seconds=LIVE + 86400 * nth // of)
    return clock.replace(tzinfo=ZoneInfo('America/New_York')).astimezone(datetime.timezone.utc)


def posts(entries):
    """src/updates.json's posts, the entries with a text, newest first, as the file has them: of a day's, the last there goes
    live first. Each has when it does (live), and its place on Updates (at), the address that the feed gives it too
    (tools/feed.py): its day, and from a day's second post on a number. So a post keeps its place when another goes in above
    it, or its words change, and a reader that has shown it doesn't take it for a new one."""
    out, days, had = [], collections.Counter(e['date'] for e in entries if 'text' in e), collections.Counter()
    for e in reversed([e for e in entries if 'text' in e]):
        day, nth = e['date'], had[e['date']]
        out.append(dict(e, live=live_at(day, nth, days[day]), at=day + (f'-{nth + 1}' if nth else '')))
        had[day] += 1
    return sorted(reversed(out), key=lambda e: e['live'], reverse=True)


def updates(t, entries):
    """The posts. One that goes live after t is out of sight until then, but for one that says "soon": true, which is under
    Coming up in the meantime, the soonest first, without a ticket, as its station can't be had yet. SHOW keeps it so
    after the build. A pop-up's More in Updates goes to past, so on its day it opens on that day's news. Under the first
    heading in sight is the way to the feed (Matt, 29 Dec 2026), which each has, as the first goes once nothing is coming
    up."""
    news = posts(entries)
    ahead = sorted((e for e in news if e['live'] > t and e.get('soon')), key=lambda e: e['live'])
    fmt = lambda d: datetime.date.fromisoformat(d).strftime('%-d %B %Y')  # noqa: E731
    head = lambda title: f'<header><h2>{title}</h2><p class="rss"><a href="{FEED}">{logo("RSS")}Follow by RSS</a></p></header>'  # noqa: E731
    item = lambda e, more='', way=ticket_office: (f'<article data-live="{e["live"].timestamp():.0f}"{more}><p class="when"><time datetime="{e["date"]}">{fmt(e["date"])}</time></p>'  # noqa: E731
                               f'<h3>{marked(e["title"])}</h3>{picture(e)}{"".join(f"<p>{x}</p>" for x in prose(e["text"]))}{way(e)}</article>')
    return ('<p class="lede">What\'s new on the dial, newest first.</p>'
            + (head('Coming up') + '<div id="soon">' + ''.join(item(e, way=lambda e: '') for e in ahead) + '</div>' if ahead else '')
            + head('So far') + '<div id="past">' + ''.join(item(e, f' id="{e["at"]}"' + (' hidden' if e['live'] > t else '')) for e in news) + f'</div><script>{SHOW}</script>')


# ---- Credits ---------------------------------------------------------------------------------------------------------
def catalog(key):
    p = ROOT / 'catalog' / f'{key}.json'
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else None


def few(xs, others, n=2):
    """'A', 'A and B', 'A, B and C', or 'A, B and 3 others'."""
    if len(xs) <= n + 1:
        return xs[0] if len(xs) == 1 else ', '.join(xs[:-1]) + ' and ' + xs[-1]
    return f"{', '.join(xs[:n])} and {len(xs) - n} {others}"


def short(xs, n=2):
    xs = list(dict.fromkeys(x for x in xs if x))
    return ', '.join(xs[:n]) + (f' and {len(xs) - n} more' if len(xs) > n else '')


SURNAME = {'Ralph Vaughan Williams': 'Vaughan Williams', 'Antônio Carlos Gomes': 'Carlos Gomes'}


def surname(c):
    return SURNAME.get(c, c.split()[-1])


def works_label(ws):
    """An upload of Nocturne's: its work, or how many works by whom, and who plays them."""
    if len(ws) == 1:
        w = ws[0]
        return f"{surname(w['c'])}: {w['n']} ({w['p']})"
    cs = list(dict.fromkeys(surname(w['c']) for w in ws))
    ps = list(dict.fromkeys(w['p'] for w in ws))
    return f"{len(ws)} works by {few(cs, 'other composers')}, played by {few(ps, 'others')}"


def taped(d):
    """A recording's date in words, or its month where the day isn't known ("1998-04-00")."""
    try:
        if d and re.fullmatch(r'\d{4}-(?!00)\d\d-00', d):
            return datetime.date.fromisoformat(d[:8] + '01').strftime('%B %Y')
        return datetime.date.fromisoformat(d).strftime('%-d %B %Y')
    except (TypeError, ValueError):
        return d


def uploads(key, c):
    """{item: [what of it the station plays]} for a station's library, in the order it lists them. One entry may
    instead be the line's whole label, as (link text, what follows it)."""
    out = {}
    add = lambda i, what: out.setdefault(i, []).append(what)  # noqa: E731
    if key in ('whodunit', 'midnight', 'rocket', 'saddle', 'laugh'):
        for s in c['s']:  # a set by its series; an upload of one broadcast, as a radio index's are, by that broadcast too
            n = s.get('n') or s['i']
            add(s['i'], f"{n}: {s['e'][0].split('|')[2]}" if len(s['e']) == 1 else n)
    elif key == 'storytime':
        for s in c['s'] + c.get('p', []):
            if s.get('n'):  # a book or a collection by its name (the holiday programs')
                add(s['i'], f"{s['n']} ({s['a']})" if s.get('a') else s['n'])
                continue
            for e in s['e']:
                p = e.split('|')
                add(s['i'], f"{p[2]} ({p[3]})" if len(p) > 3 and p[3] else p[2])
    elif key == 'tapers':
        for s in c['s']:
            add(s['i'], ', '.join(x for x in (s['a'], taped(s['d']), s.get('v')) if x))
    elif key == 'freeform':
        for s in c['s']:
            add(s['i'], (s['al'], s['a']) if s.get('al') else (s['a'], ''))
    elif key == 'nocturne':
        by = {}
        for w in c['w']:
            by.setdefault(w.get('i', c['i']), []).append(w)
        for i, ws in by.items():
            add(i, (works_label(ws), ''))
        if c.get('fi'):
            add(c['fi'], (f"Chopin's complete works: {len(c['f'])} pieces, played between the others", ''))
    elif key == 'mission':
        for m in c['m']:
            add(m['i'], f"{m['n']}, the mission's tapes")
        for x in c.get('p', []) + c.get('s', []):
            add(x['i'], x.get('x') or x['i'])
    elif key == 'gramophone':
        for e in c['e']:
            p = e.split('|')
            add(p[0], f"{p[4]}, {p[5]} ({p[3]})" if p[5] else f"{p[4]} ({p[3]})")
    elif key == 'numbers':
        for x in c['p'] + c['f'] + c.get('h', []):
            for e in x['e']:
                add(x['i'], e.split('|')[2])
    elif 'weeks' in c:  # a talk station's (ndlib.talk_week): each show, by its name and its host or where it's from, and the days of it that air
        days, free = {}, any(s.get('free') for s in TABLE['stations'] if s['key'] == key)  # a pirate's shows (87.9, 558) are other pirates', each with where it was
        for slot in (x for _, w in sorted(c['weeks'].items()) for x in w):
            show = c['sh'][slot['sh']]
            by = ', ' + show['a'] if free else ', ' + show['of'] if 'a' not in show else '' if show['a'].split()[-1] in show['n'] else ' with ' + show['a']
            for p in slot['p']:
                days.setdefault((p['i'], show['n'] + by), set()).add(p.get('dt') or slot.get('dt') or '')  # a recording may have a date of its own
        for (i, show), ds in days.items():
            on = short([taped(d) for d in sorted(ds)])
            add(i, show + (': ' + on if on else ''))
        for x in c.get('so', []) + c.get('sf', []):  # a daytimer's sign-on and sign-off
            for e in x['e']:
                add(x['i'], e.split('|')[2])
        for i, whose in spots(c.get('fl', []), 'short piece' if free else 'commercial'):  # and what its breaks play
            add(i, whose)
    elif key == 'ads':  # the old-time radio stations' commercials
        for i, whose in spots([{'i': c['i'], 'k': 'ad', 'e': c['e']}] + c.get('fl', [])):
            add(i, whose)
    return out


def spots(runs, ad='commercial'):
    """A line for each upload of the commercials and announcements for a station's breaks: whose they are, and of which
    years where that's known."""
    by = {}
    for g in runs:
        by.setdefault((g['i'], g['k']), []).extend(e.split('|') for e in g['e'])
    out = []
    for (i, k), es in by.items():
        what = {'ad': ad, 'psa': 'public service announcement'}[k]
        ys = sorted({p[3] for p in es if len(p) > 3 and p[3]})
        when = f", {' to '.join(dict.fromkeys((ys[0], ys[-1])))}" if ys else ''
        whose = [p[2].split(': ')[0] for p in es if len(p) > 2]
        out.append((i, (f'{what.capitalize()}s' if len(es) > 1 else f'A {what}') + when + (f': {short(whose, 3)}' if whose else '')))
    return out


def same(a, b):
    k = lambda x: re.sub(r'\W+', '', x).casefold()  # noqa: E731
    return k(a) == k(b)


def credit_line(i, whats, rights):
    """An upload's line: what of it plays, linked to its page; then, if it carries a Creative Commons license, the
    credit its card shows (unless the line already names it) and the license, linked to its deed."""
    if isinstance(whats[0], tuple):
        label, by = whats[0]
    else:
        label, by = short(whats, 2) if len(whats) > 1 else whats[0], ''
    out = f'<li><a href="{ARCHIVE}{esc(i)}">{esc(label)}</a>' + (f', by {esc(by)}' if by else '')
    r = rights['items'].get(i)
    if r:
        name, deed = rights['licences'][r[0]]
        who = r[1] if len(r) > 1 else ''
        if who and not same(who, by) and not same(who, label):
            out += f' · {esc(who)}'
        out += f' · <a href="{esc(deed)}">{esc(name)}</a>'
    return out + '</li>'


def credits(k, pd):
    listed = stations(k)
    rights = json.loads((ROOT / 'catalog' / 'rights.json').read_text(encoding='utf-8'))
    out = ['<p class="lede">Every recording on the dial comes from the <a href="https://archive.org/">Internet Archive</a>, uploaded by the people and collections below. '
           'Each upload is linked to its page; where it carries a Creative Commons license, the credit and the license follow it, as they do on the radio.</p>']
    for s in listed:
        c = catalog(s['key'])
        if not c:
            continue
        out.append(f'<h2 id="{esc(s["key"])}" data-key="{esc(s["key"])}"><span>{esc(s["call"])} <span class="nm">{esc(name_of(s))}</span></span></h2><p>{esc(s["rights"].replace("{pd}", str(pd)))}{f" On the air from {since(s, k)}." if since(s, k) else ""}</p>')
        if s['key'] == 'jukebox':
            out.append(f'<p>{len(c["e"]):,} sides, each its own upload: the copies of the Library of Congress\'s <a href="https://www.loc.gov/collections/national-jukebox/">National Jukebox</a> '
                       'that the <a href="https://archive.org/details/hessel-digital-library">Hessel Digital Library</a> put in the Archive\'s 78 rpm collection, with the Library\'s details of each record. '
                       'The radio links each side to its page.</p>')
            continue
        ups = uploads(s['key'], c)
        if not ups:
            continue
        lines = [credit_line(i, w, rights) for i, w in ups.items()]
        out.append(f'<details><summary>{len(ups):,} upload{"s" if len(ups) != 1 else ""}</summary><ul class="plain">' + ''.join(lines) + '</ul></details>')
    ads = catalog('ads')
    if ads:
        ups = uploads('ads', ads)
        out.append('<h2 id="ads">Commercials</h2><p>Vintage commercials between the programs on the old-time radio stations, most of them from the 1940s to the 60s.</p>'
                   f'<details><summary>{len(ups):,} uploads</summary><ul class="plain">' + ''.join(credit_line(i, w, rights) for i, w in ups.items()) + '</ul></details>')
    jm = ROOT / 'audio' / 'jingles' / 'manifest.json'
    beds = {st['key']: st['bed'] for st in (json.loads(jm.read_text(encoding='utf-8'))['stations'] if jm.exists() else [])
            if st.get('bed') and any(c.get('approved') for c in st['clips']) and any(s['key'] == st['key'] for s in listed)}
    if beds:
        # A bed from the Archive links to its item; 840's, from Wikimedia Commons, to their file's page there.
        lines = [f'<li><span class="call">{esc(st["call"])}</span> <a href="{esc(beds[st["key"]].get("page") or ARCHIVE + beds[st["key"]]["identifier"])}">{esc(beds[st["key"]]["title"])}</a>, '
                 + esc(', '.join(str(x) for x in (beds[st['key']]['creator'], beds[st['key']].get('year')) if x)) + '</li>' for st in listed if st['key'] in beds]
        out.append(f'<h2 id="jingles">Jingles</h2><p>{NUMBER.get(len(beds), str(len(beds)))} stations read their legal IDs over a few seconds of a public-domain recording, '
                   'which the site mixes with the voice and serves itself:</p><ul class="plain">' + ''.join(lines) + '</ul>')
    # The newscasts' sounders (audio/sounders, tools/jingles/beds.py sounders): each newscast's bed, once one of its
    # opens over it is approved, and a station with newscasts is listed.
    sm = ROOT / 'audio' / 'sounders' / 'manifest.json'
    sb = [st for st in (json.loads(sm.read_text(encoding='utf-8'))['stations'] if sm.exists() else []) if any(c.get('approved') for c in st['clips'])]
    if sb and any(s.get('news') for s in listed):
        lines = [f'<li><span class="call">{esc(st["name"])}</span> <a href="{esc(st["bed"].get("page") or ARCHIVE + st["bed"]["identifier"])}">{esc(st["bed"]["title"])}</a>, '
                 + esc(', '.join(str(x) for x in (st['bed']['creator'], st['bed'].get('year')) if x)) + '</li>' for st in sb]
        out.append('<h2 id="sounders">Sounders</h2><p>840\'s newscasts open over a few seconds of a public-domain recording, '
                   'which the site mixes with the anchor\'s voice and serves itself:</p><ul class="plain">' + ''.join(lines) + '</ul>')
    if weather_by(k):
        out.append('<h2 id="weather">The weather</h2><p>The weather reports are written for the site from the public-domain records of the '
                   '<a href="https://www.ncei.noaa.gov/">National Centers for Environmental Information</a>, part of NOAA: its Global Historical Climatology Network Daily and Integrated Surface Database.</p>')
    if alerts_on(k):
        out.append('<h2 id="alerts">The emergency alerts</h2><p>The warnings are the National Weather Service\'s own, in the public domain and shortened for the air, '
                   'from the bulletins kept by the <a href="https://mesonet.agron.iastate.edu/">Iowa Environmental Mesonet</a> at Iowa State University. '
                   'The tests use the words the FCC and Los Angeles County gave stations for theirs. '
                   'The computer\'s voice of 1999 is made with <a href="https://github.com/espeak-ng/espeak-ng">eSpeak NG</a>, and that of 2007 and 2010 with Kokoro.</p>')
    seen = set()
    for s in listed:
        c = catalog(s['key'])
        if c and s['key'] != 'jukebox':
            seen.update(uploads(s['key'], c))
    keys = {s['key'] for s in TABLE['stations']}
    for name, head, lede in (('holiday', "Christmas and New Year's", "The holiday programs the stations add from 14 December to New Year's Day, beyond the uploads above."),
                             ('easter', 'Easter', 'The programs, records and poems the stations add for Palm Sunday, Holy Week and Easter, beyond the uploads above.')):
        extra = {}
        for key, v in (catalog(name) or {}).items():
            if key not in keys or key == 'jukebox':  # a season's own tables (its days, its set times); the Library of Congress's sides, credited as one
                continue
            if key == 'nocturne':
                ups = uploads('nocturne', {'w': v['w'], 'i': '', 'fi': '', 'f': []})
                ups.pop('', None)
            elif key == 'numbers':
                ups = uploads('numbers', {'p': v['p'], 'f': []})
            elif key in ('gramophone', 'tapers', 'storytime'):
                ups = uploads(key, v)
            else:
                ups = uploads('whodunit', {'s': v.get('s', []) + v.get('c', [])})
            for i, w in ups.items():
                if i not in seen:
                    extra.setdefault(i, []).extend(w)
        if extra:
            out.append(f'<h2 id="{name}">{esc(typeset(head))}</h2><p>{esc(typeset(lede))}</p>'
                       f'<details><summary>{len(extra):,} uploads</summary><ul class="plain">' + ''.join(credit_line(i, w, rights) for i, w in extra.items()) + '</ul></details>')
    faces = [f'{esc(s["call"])}\'s are {esc(s["face"])}' for s in listed]
    out.append('<h2>Voices and type</h2><p>The announcers are synthetic voices made with <a href="https://huggingface.co/hexgrad/Kokoro-82M">Kokoro</a> (Apache 2.0).</p>'
               '<p>The site is set in Archivo. The call letters on each station\'s poster are drawn from a typeface of their own: ' + ', '.join(faces[:-1]) + f' and {faces[-1]}. '
               'All are under the SIL Open Font License but Special Elite, which is under the Apache License 2.0.</p>')
    return '\n'.join(out)


# ---- What doesn't air ------------------------------------------------------------------------------------------------
def read(*p):
    q = ROOT.joinpath(*p)
    return json.loads(q.read_text(encoding='utf-8')) if q.exists() else {}


JEWISH = ('a Jewish holiday', 'Jewish holidays')


def li(n, many, one):
    """A count, and what it counts: `one` for one, `many` for more."""
    return f'<li class="n"><span class="count">{n:,}</span> <span>{esc(typeset(many if n != 1 else one))}</span></li>' if n else ''


def also(*lines):
    """What a station plays that a rule would have kept off, or plays only in its season."""
    lines = [x for x in lines if x]
    return '<p>Among the ones that play:</p><ul class="plain">' + ''.join(lines) + '</ul>' if lines else ''


def jukebox_xmas():
    """The line under the Jukebox's list: its Christmas sides, which play, but only on Christmas Eve and Day."""
    lib = read('catalog', 'jukebox.json')
    n = sum(1 for e in lib.get('e', []) if jukebox_christmas(e.split('|')[4]))
    if not n:
        return ''
    return (f"<p>Its {n:,} Christmas sides play only on Christmas Eve and Christmas Day.</p>" if n > 1 else
            "<p>Its one Christmas side plays only on Christmas Eve and Christmas Day.</p>")


def easter_records(key):
    """The Archive items of a record station's that Easter's programs play, and no other week does."""
    kept = {e.split('|')[0] for e in read('research', 'jukebox', 'easter.json').get('e', [])} if key == 'jukebox' else set(read('research', 'gramophone', 'held.json').get('reserved') or {})
    return kept & {e.split('|')[0] for e in ((catalog('easter') or {}).get(key) or {}).get('e', [])}


def easter_days(key):
    """The days a record station plays its Easter records on, as a sentence says them."""
    rows = ((catalog('easter') or {}).get('only') or {}).get(key, [])
    days = [name for kind, name in (('pa', 'Palm Sunday'), ('gf', 'Good Friday'), ('ea', 'Easter Sunday')) if any(r[2] == kind for r in rows)]
    return ' and '.join([', '.join(days[:-1]), days[-1]]) if len(days) > 1 else ''.join(days)


def left_off():
    jl, jh = read('research', 'jukebox', 'left-out.json'), read('research', 'jukebox', 'held.json')
    jb, je, ge = dict(jl.get('left out', {})), easter_records('jukebox'), easter_records('gramophone')
    if je:  # its Easter sides, on the air on Easter's days: those its builder didn't keep for them are parts without the rest
        n = len(read('research', 'jukebox', 'easter.json')['e'])
        jl, jb = {**jl, 'plays': jl['plays'] + len(je)}, {**jb, 'part alone': jb.get('part alone', 0) + jb.get('Easter', 0) - n, 'Easter': n - len(je)}
    gh, nh, lh = read('research', 'gramophone', 'held.json'), read('research', 'numbers', 'held.json'), read('research', 'library', 'held.json')
    hand = read('catalog', 'review', 'held.json').get('files', {})
    why = list((gh.get('why') or {}).values())
    kind = lambda w: ('copyright' if re.match(r'(?i)copyright|matt\'s call, 3 dec: left out for copyright', w) else  # noqa: E731
                      'parts' if w.startswith('One part of a record') else 'listen' if w.startswith('For Matt to hear') else
                      'copy' if w.startswith('A second copy') else 'broken' if w.startswith('Broken') else 'content')
    k = {x: sum(1 for w in why if kind(w) == x) for x in ('copyright', 'parts', 'listen', 'copy', 'broken', 'content')}
    # Records kept for their season, by the season the reason names, and whether the holiday programs play them yet.
    hol = {e.split('|')[0] for e in ((catalog('holiday') or {}).get('gramophone') or {}).get('e', [])}
    season = collections.Counter((w.split(':')[0], i.split('/')[0] in hol) for i, w in (gh.get('reserved') or {}).items() if i.split('/')[0] not in ge)
    if ge:  # Easter's records, on the air on its days: the rest of them are other copies of those
        k['copy'] += season.pop(('Easter only', False), 0)
    sacred = sum(n for (w, h), n in season.items() if w == 'Sacred' and not h)
    xmas = sum(n for (w, h), n in season.items() if h)
    other = sorted(((n, w.replace(' only', '')) for (w, h), n in season.items() if w != 'Sacred' and not h), key=lambda x: (-x[0], x[1]))
    others = [f"{n} for {JEWISH[n > 1] if w.startswith('A Jewish') else w}" for n, w in other]
    out = ["<p class=\"lede\">Some recordings don't air on Needle &amp; Dial: some by rules a person set, some after a person has listened to them. "
           "This page counts them, station by station, and says why, so anyone can check the choices.</p>",
           "<p>Titles are first checked against a private list of slurs and minstrel-show words. A title it flags is held for a listen, and a person who has "
           "heard the recording either clears it, and it plays as it is, or holds it. The list stays private, and the titles held for what they say "
           "aren't printed here.</p>",
           '<h2>The Jukebox</h2>',
           f"<p>The Archive holds {jl.get('sides', 0):,} sides from the National Jukebox, and {jl.get('plays', 0):,} of them play. The rest are left off:</p>" if jl else '',
           '<ul class="plain">',
           li(jb.get('caricature', 0), 'sides the Library of Congress files under “ethnic characterizations”: dialect and blackface caricature.',
              'side the Library of Congress files under “ethnic characterizations”: dialect and blackface caricature.'),
           li(jb.get('title', 0), 'sides whose titles carry a slur or a minstrel-show word.', 'side whose title carries a slur or a minstrel-show word.'),
           li(jb.get('troupe', 0), 'sides by minstrel troupes and blackface acts, whatever their titles say.', 'side by a minstrel troupe or a blackface act, whatever its title says.'),
           li(jb.get('heard', 0), 'sides held after a listen, for offensive lyrics.', 'side held after a listen, for offensive lyrics.'),
           li(jb.get('cut off', 0), 'files the Archive has only the start of, cut off partway.', 'file the Archive has only the start of, cut off partway.'),
           li(jb.get('another take', 0), 'second takes of a side that plays: the most played take airs.', 'second take of a side that plays: the most played take airs.'),
           li(jb.get('Easter', 0), 'Easter records, kept for Easter programs, as the Gramophone keeps its own.', 'Easter record, kept for Easter programs, as the Gramophone keeps its own.'),
           li(jb.get('part alone', 0), "parts of records in parts whose other parts the Library's collection doesn't have: none of a record plays without the rest.",
              "part of a record in parts whose other parts the Library's collection doesn't have: none of it plays without the rest."),
           li(jb.get('no sound', 0) + jb.get('length', 0) + jb.get('no file', 0) + jb.get('gone', 0), 'files that are silent, missing, or too short or long to be a whole side.',
              'file that is silent, missing, or too short or long to be a whole side.'),
           '</ul>',
           jukebox_xmas(),
           f"<p>Its {len(je):,} Easter sides play only on {easter_days('jukebox')}.</p>" if je else '',
           also(li(len(jh.get('cleared') or {}), 'sides the word list or the genre would have held, cleared after a listen.',
                   'side the word list or the genre would have held, cleared after a listen.')),
           '<h2>The Gramophone</h2>',
           f"<p>The Gramophone's library holds {len((catalog('gramophone') or {}).get('e', [])):,} records. These are kept off the air:</p>",
           '<ul class="plain">',
           li(k['content'], 'records held for an offensive title, offensive lyrics, or a title in dialect.', 'record held for an offensive title, offensive lyrics, or a title in dialect.'),
           li(k['listen'], 'records waiting for a listen, most of them songs that may be sung in dialect.', 'record waiting for a listen: a song that may be sung in dialect.'),
           li(k['copyright'], "records that are, or may still be, under US copyright: recorded or issued later than the Archive's date says, or with a label too worn to read.",
              "record that is, or may still be, under US copyright: recorded or issued later than the Archive's date says, or with a label too worn to read."),
           li(k['parts'], "parts of records in parts whose other parts aren't in the same upload: none of a record plays without the rest.",
              "part of a record in parts whose other parts aren't in the same upload: none of it plays without the rest."),
           li(k['copy'], 'second copies of records that play.', 'second copy of a record that plays.'),
           li(k['broken'], "records whose file at the Archive is broken: mostly silence.", "record whose file at the Archive is broken: mostly silence."),
           li(sacred, 'hymns and other sacred records, kept off the everyday schedule for a program of sacred music.',
              'hymn or other sacred record, kept off the everyday schedule for a program of sacred music.'),
           li(sum(n for n, _ in other), f"records kept for programs in their own seasons: {few(others, '', len(others))}." if other else '',
              f"record kept for a program in its season: {others[0][2:]}." if other else ''),
           '</ul>',
           also(li(len(gh.get('cleared') or {}), 'records cleared after a listen, which the word list, or a likely dialect lyric, had held.',
                   'record cleared after a listen, which the word list, or a likely dialect lyric, had held.'),
                li(xmas, "Christmas records that play only in the Christmas and New Year's programs, from 14 December to New Year's Day.",
                   "Christmas record that plays only in the Christmas and New Year's programs, from 14 December to New Year's Day."),
                li(len(ge), f"Easter records that play only on {easter_days('gramophone')}.", 'Easter record that plays only at Easter.')),
           '<h2>The pirate stations</h2>',
           '<p>Nothing is held for what it says. 558, 87.9 and 6925 play pirate radio as it went out, offensive content included, under <a href="./#warnh">a warning on the radio\'s page</a>. '
           '558 leaves out the ships\' programs in Dutch and the pirates who broadcast from land, which may get stations of their own. '
           + (f"Recordings of 6925's that the word list flags get a listen first; {len(nh.get('cleared') or {}):,} have been heard and cleared." if nh.get('cleared') else '') + '</p>',
           '<h2>Free Form and the Taper\'s Section</h2>',
           '<p>Every title is checked against the same word list. ' + ('None is held.' if not lh.get('ids') else f"{len(lh.get('ids')):,} are held.") + '</p>',
           '<h2>The old-time radio stations and Story Hour</h2>',
           '<p>Whodunit, Midnight, Rocket, Prairie, Laugh Line and Story Hour play the series and collections a person picked, with no word list. '
           'Their Christmas, New Year\'s and Easter episodes wait for the holiday programs. Story Hour keeps to stories of 5 to 55 minutes; a story by a writer known '
           'for dialect stories waits for a listen before it airs; and where volunteers read the same story more than once, the cleanest reading plays.</p>',
           '<p>Forty of Laugh Line\'s series, Fibber McGee and Molly and Bob Hope among them, have been posted by many people. Each of their broadcasts plays from its '
           'clearest copy, by measurement. One with no copy clear enough to follow stays off, and so does a recording that turned out, when a speech recognizer heard it, '
           'to be another show, or another day\'s under the wrong date.</p>',
           '<h2>Nocturne</h2>',
           '<p>A work plays only if it was published early enough to be in the US public domain, and the same goes for an arrangement or an orchestration, '
           'unless a US military band made it: a federal work, in the public domain from the start. '
           'Shostakovich\'s orchestration of Mussorgsky\'s Songs and Dances of Death, made in 1962, stays off, and so does a Khovanshchina prelude from the same concert, '
           'most likely in his orchestration of 1959.</p>']
    if hand:
        names = {x['i']: x['n'] for key in ('whodunit', 'midnight', 'rocket', 'saddle', 'laugh') for x in (catalog(key) or {}).get('s', []) if x.get('n')}
        out.append('<h2>Taken off by hand</h2><p>Files taken off the air one by one, and why:</p><ul class="plain">'
                   + ''.join(f'<li><a href="{ARCHIVE}{esc(f.split("/")[0])}">{esc(names.get(f.split("/")[0], f.split("/")[0]))}</a>: {esc(typeset(r))}</li>' for f, r in hand.items()) + '</ul>')
    out.append('<h2>Recordings the Archive only streams</h2><p>A recording the Archive lets people stream but not download stays off the air until a person has reviewed it.</p>'
               '<h2>Something missing from this page?</h2><p>If you think a recording that plays should be on this page, press Report by email, under its title, while it plays.</p>')
    return '\n'.join(x for x in out if x)


# ---- A station's address ---------------------------------------------------------------------------------------------
def addresses(k):
    """Each address, by its number on the dial, with the stations there: those the pages list in week k (stations), 840's
    two at one, the day's first."""
    on = {}
    for s in stations(k):
        on.setdefault(f"{s['f']:g}", []).append(s)
    return {f: sorted(there, key=lambda s: s.get('sun') == 'night') for f, there in on.items()}


# In a folder, so that the address answers with a slash after it and without, and one with a point in it is no file's.
ADDRESS = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<script>location.replace('../#%(f)s')</script><title>%(title)s · Needle &amp; Dial</title>
<meta name="description" content="%(desc)s">
<meta name="robots" content="noindex">
<link rel="canonical" href="%(url)s%(f)s/">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Needle &amp; Dial">
<meta property="og:url" content="%(url)s%(f)s/">
<meta property="og:title" content="%(title)s · Needle &amp; Dial">
<meta property="og:description" content="%(desc)s">
<meta property="og:image" content="%(url)s%(pic)s">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="%(alt)s">
<meta name="twitter:card" content="summary_large_image">
<style>:root{color-scheme:light dark}html{background:%(ground)s;color:%(key)s;font:600 20px/1.4 Archivo,Arial,sans-serif}body{max-width:34em;margin:12vh auto;padding:0 24px}h1{font-size:44px;line-height:1.1}a{color:inherit}@media(prefers-color-scheme:dark){html{background:%(key)s;color:%(lit)s}}</style>
</head>
<body>
<h1>%(title)s</h1>
<p>%(desc)s</p>
<p><a href="../#%(f)s">Open the radio there</a></p>
</body>
</html>
"""


def address_page(f, there, last):
    """The page at a station's address: nobody sees it for longer than it takes to open the radio, unless their browser runs
    no scripts, and then it has a link there. In the station's inks, as the radio will be."""
    s, more = there[0], len(there) > 1
    ground, _, _, key = s['inks']
    calls, at = ' and '.join(x['call'] for x in there), f'{f} shortwave' if s['band'] == 'SW' else flabel(s)
    title = f'{calls if more else name_of(s)}, {at}'
    says = [x['fmt'].replace('{last}', str(last)) for x in there]
    words = {'f': f, 'url': SITE['url'], 'pic': versioned(f'icons/links/{f}.jpg'), 'title': title, 'desc': '. '.join([*says, 'Tune in on Needle & Dial, radio from the Internet Archive.']),
             'alt': f"The station{'s’ posters' if more else '’s poster'}: {at if s.get('free') else f'{calls}, {at}'}, with the needle there on the dial."}
    return ADDRESS % {**{k: esc(typeset(v)) for k, v in words.items()}, 'ground': ground, 'key': key, 'lit': lifted(ground)}


def write_pages(dist):
    k = week_index(now())
    pd, last = years(k)
    listed = SITE['listed']
    pages = {
        'about.html': page('about.html', 'About Needle & Dial', 'What Needle & Dial is: radio stations of the Internet Archive\'s sound, on one schedule every listener shares.', about(k, pd, last), listed),
        'updates.html': page('updates.html', 'Updates', "What's new on Needle & Dial.", updates(now(), read_updates()), listed),
        'credits.html': page('credits.html', 'Credits', 'Where every recording on Needle & Dial comes from, station by station.', credits(k, pd), listed),
        'left-off.html': page('left-off.html', "What doesn't air", 'What Needle & Dial keeps off the air, and why, station by station.', left_off(), listed),
        '404.html': page('404.html', 'Nothing on this frequency', 'A page that isn\'t here.',
                         '<p class="lede">There\'s no page at this address. <a href="./#radio">Turn back to the radio</a>, or try one of the pages above.</p>', False, 'left-off'),
    }
    for old in [d for d in dist.iterdir() if d.is_dir() and re.fullmatch(r'[\d.]+', d.name)]:
        shutil.rmtree(old)
    for f, there in addresses(k).items():
        out = address_page(f, there, last)
        (dist / f).mkdir()
        (dist / f / 'index.html').write_text(out.replace('<meta charset="utf-8">\n', f'<meta charset="utf-8">\n<meta http-equiv="Content-Security-Policy" content="{policy(out)}">\n', 1), encoding='utf-8')
    for name, body in pages.items():
        (dist / name).write_text(body, encoding='utf-8')
    return {n: len(b.encode()) for n, b in pages.items()}
