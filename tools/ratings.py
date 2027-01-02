# SPDX-License-Identifier: MPL-2.0
"""The ratings book's page (docs/ratings.md): how many listened to each station, hour by hour, for the owner alone.

  ratings.html   needleanddial.com/ratings. It's in the site's own look, and no page links it, the app doesn't keep it, search
                 engines are always asked to leave it out and the visit counter isn't on it. By itself it says that it's private
                 and nothing more: the figures are at Cloudflare (listeners/book.js), which gives them only to whoever has the
                 key, and that's in the private link alone. The page's script (src/ratings.js) asks for them and shows them

tools/build.py writes it beside the page. tools/test_ratings.js tries it, with a book made up for that.
"""
import base64
import hashlib
import re

from ndlib import ROOT, SITE, TABLE, bare, icon_links, poster_css, script_json, typeset
from site_pages import BANDS, CSS, foot, heading, name_of, page_inks, top

NAME = 'ratings'
SHUT = "This page is private. It opens only with its owner's own link."
BODY = f"""<main>
<div class="head"><h1>Ratings book</h1>
<p class="lede" id="now" role="status">{SHUT}</p><i class="art"></i></div>
<div class="text" id="book" hidden>
<section aria-labelledby="when">
<div class="pick"><h2 id="when"></h2>
<div class="switch" role="group" aria-label="How much at a time"><button type="button" id="day">Day</button><button type="button" id="week">Week</button></div>
<div class="switch"><button type="button" id="back"><svg aria-hidden="true" viewBox="0 0 12 20"><path d="M10 2 2 10l8 8"/></svg></button><button type="button" id="on"><svg aria-hidden="true" viewBox="0 0 12 20"><path d="m2 2 8 8-8 8"/></svg></button></div></div>
<div id="days" role="group" aria-label="Pick a day"></div>
<dl id="sums"></dl>
</section>
<section>
<h2>Station by station</h2>
<p>How many were listening in each hour, on average. Press a station to see its week below.</p>
<div class="roll"><table id="each" aria-label="Station by station"></table></div>
<p id="quiet"></p>
</section>
<section>
<h2 id="weekOf"></h2>
<div class="roll"><table id="by" aria-labelledby="weekOf"></table></div>
</section>
<section class="how">
<h2>How it counts</h2>
<div><p>A radio counts from ten seconds after it's tuned to a station until it leaves. One that's on for a whole hour is one listener, and one that's on for half of it is 0.5. A dot is less than 0.05, which is three minutes.</p>
<p>It counts radios, not people, and it never knows whose they are. The hours are by this device's clock.</p>
<p><span id="own"></span> <button type="button" class="word" id="mine"></button></p>
<p><button type="button" class="get" id="save">Save every hour as a spreadsheet</button></p></div>
</section>
</div>
<p id="tip" role="tooltip" hidden></p>
</main>"""

# What it adds to the pages' style (site_pages.CSS): a lower poster, its figures in the column's whole width, and the bars,
# which are flat blocks of the key ink. By night they have the night print's.
STYLE = """
.head{--art:clamp(190px,20vw,270px)}
.text>section:not(.how){display:block;padding:30px 0 34px}.text h2{position:static}.text>section>p{margin-bottom:16px}
#book{transition:opacity .15s}#book.waits{opacity:.5}
.pick{display:flex;flex-wrap:wrap;align-items:center;gap:12px 14px}.pick h2{flex:1 1 auto;align-self:center;margin:0}
.switch{display:flex;box-shadow:inset 0 0 0 2px var(--key)}.switch button,.word,.get{min-height:48px;padding:4px 18px;border:0;background:none;color:inherit;font:700 15px/1.3 var(--sans);cursor:pointer;touch-action:manipulation}
.switch button{min-width:48px}.switch [aria-pressed=true]{background:var(--key);color:var(--paper)}.switch :disabled{color:var(--rule);cursor:default}
.switch svg{display:block;width:10px;height:18px;margin:auto;fill:none;stroke:currentColor;stroke-width:3}
.word{padding:4px 0;text-decoration:underline;text-underline-offset:3px}.get{background:var(--key);color:var(--paper)}
@media(hover:hover){.switch button:not(:disabled,[aria-pressed=true]):hover,#days button:not(:disabled,[aria-pressed=true]):hover,#each th button:not([aria-pressed=true]):hover{background:var(--tint)}}
/* the days, in weeks */
#days{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);gap:0 20px;margin:24px 0 26px}#days>div{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));border-top:1px solid var(--rule)}#days>div>span{grid-column:1/-1;padding:6px 0 0;font-weight:700;font-size:14px;line-height:20px}
#days button{display:flex;flex-direction:column;justify-content:flex-end;align-items:center;gap:4px;height:124px;padding:22px 0 4px;border:0;background:none;color:inherit;font:600 13px/18px var(--sans);cursor:pointer;touch-action:manipulation}
#days i{position:relative;width:62%;height:calc(var(--v)*100%);background:currentColor;font-style:normal}#days .bar{min-height:2px}#days i[data-most]::before{content:attr(data-most);position:absolute;left:50%;bottom:100%;translate:-50%;font-weight:700;line-height:18px;white-space:nowrap}
#days [aria-pressed=true]{background:var(--key);color:var(--paper)}#days [aria-pressed=true] i::before{padding:0 4px;background:var(--key)}#days :disabled{color:var(--rule);cursor:default}
/* the sums */
#sums{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:18px 24px;margin:0}#sums div{padding-top:10px;border-top:4px solid var(--key)}dt{font-weight:700;font-size:15px;line-height:1.3}dd{margin:0;font-weight:900;font-stretch:125%;font-size:36px;line-height:1.15;letter-spacing:-.035em}dd.more{font-weight:400;font-stretch:100%;font-size:15px;line-height:1.3;letter-spacing:0;color:var(--soft)}
/* the tables */
.roll{overflow-x:auto;margin:0 calc(-1*var(--gut));padding:0 var(--gut) 4px;scrollbar-color:var(--key) var(--tint)}
table{width:100%;border-spacing:0;font-size:15px;line-height:20px;font-variant-numeric:tabular-nums}thead th{padding:0 4px 6px;vertical-align:bottom;font-weight:600;font-size:13px;line-height:16px;text-align:center}thead th:first-child{padding-left:0;text-align:left}thead .now{font-weight:900;text-decoration:underline;text-decoration-thickness:3px;text-underline-offset:4px}
tbody th{min-width:172px;padding:0;border-top:1px solid var(--rule);text-align:left;font-weight:400}tbody td{min-width:58px;padding:0 4px;border-top:1px solid var(--rule);text-align:center}tbody tr:last-child>*{border-bottom:1px solid var(--rule)}
tbody th>span{display:block;padding:6px 8px 6px 0}tbody th b{display:block;font-weight:800;font-size:16px}tbody th span{font-size:14px;line-height:18px}
tbody th button{display:flex;align-items:center;gap:10px;width:100%;min-height:56px;padding:4px 8px 4px 0;border:0;background:none;color:inherit;font:400 14px/18px var(--sans);text-align:left;cursor:pointer;touch-action:manipulation}tbody th [aria-pressed=true]{background:var(--key);color:var(--paper)}
.stamp{flex:none;align-self:stretch;width:48px;margin:-4px 0;background:var(--logo) center/40px no-repeat}[data-key]>.stamp{background:var(--grain),var(--small) center/42px no-repeat var(--fl)}
td.hour,th.hour{min-width:32px;width:34px;padding:0 1px}.total td{font-weight:800}.total td.hour{vertical-align:middle;font-weight:800}td.hour{height:57px;vertical-align:bottom;font-weight:600;font-size:13px;line-height:16px;cursor:default}td.hour span,td.hour i{display:block}td.hour i{width:72%;height:calc(var(--v)*34px);min-height:2px;margin:0 auto;background:var(--key)}td.not{border-top-color:#0000}tbody tr:last-child td.not{border-bottom-color:#0000}
td.hour:hover i,td.hour:focus i{background:var(--soft)}td:focus-visible{outline-offset:-3px}
#quiet{max-width:68ch;margin:14px 0 0}#quiet:empty{display:none}
#tip{position:fixed;z-index:2;display:grid;margin:0;padding:8px 12px;background:var(--key);color:var(--paper);font-size:14px;line-height:18px;pointer-events:none}#tip[hidden]{display:none}#tip b{font-size:16px;line-height:20px}
@media(max-width:899px){tbody th{position:sticky;left:calc(-1*var(--gut));z-index:1;background:var(--grain) var(--paper)}}
@media(max-width:599px){.head{--art:36vw;padding:16px var(--side) calc(var(--art)*.12 + 16px)}.head>*{max-width:calc(100% - var(--art) - 6px)}.lede{max-width:calc(100% - var(--art) - 6px)}
  .pick h2{flex-basis:100%}#days{grid-auto-flow:row;gap:10px}#days button{height:96px}#sums{grid-template-columns:repeat(2,minmax(0,1fr))}tbody th{min-width:124px}tbody th button{gap:8px}tbody th button,tbody th span{font-size:13px}.stamp{width:36px;background-size:30px}[data-key]>.stamp{background-size:auto,34px}}
@media(forced-colors:active){#days i,td.hour i{background:CanvasText}.stamp{forced-color-adjust:none}[aria-pressed=true]{outline:2px solid Highlight;outline-offset:-2px}}"""


def book_at(live):
    """Where the book is, for the page to ask: at the program that counts the listeners (listeners, in src/site.json), or at the
    previews' own."""
    at = re.fullmatch(r'wss://([a-z0-9-]+)((?:\.[a-z0-9-]+)+)/', SITE['listeners'])
    return f"https://{at[1]}{'' if live else '-preview'}{at[2]}"


def page(live):
    """The page, with the one policy that lets in its own style and script, the site's pictures and typeface, and the book."""
    dial = sorted(TABLE['stations'], key=lambda s: (BANDS.index(s['band']), s['f'], s.get('sun') == 'night'))
    told = {'at': f'{book_at(live)}/book', 'stations': [[s['key'], s['call'], typeset(name_of(s)), typeset(heading(s))] for s in dial]}
    src = bare((ROOT / 'src' / 'ratings.js').read_text(encoding='utf-8'))
    assert src.count('__BOOK__') == 1, 'nowhere to write where the book is'
    script, style = f"\n{src.replace('__BOOK__', script_json(told)).strip()}\n", f"{page_inks('app')}{poster_css()}\n{CSS}{STYLE}"
    sha = lambda x: f"'sha256-{base64.b64encode(hashlib.sha256(x.encode('utf-8')).digest()).decode()}'"  # noqa: E731
    policy = '; '.join(["default-src 'none'", f'style-src {sha(style)}', f'script-src {sha(script)}', f'connect-src {book_at(live)}', "img-src 'self'", "font-src 'self'", "manifest-src 'self'", "base-uri 'none'", "form-action 'none'"])
    ground, _, _, ink = TABLE['print']['pages']['app']
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Ratings book · Needle &amp; Dial</title>
<meta name="robots" content="noindex">
<meta name="theme-color" content="{ground}" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="{ink}" media="(prefers-color-scheme: dark)">
{icon_links()}
<link rel="manifest" href="app.webmanifest">
<link rel="preload" href="fonts/archivo-latin.woff2" as="font" type="font/woff2" crossorigin>
<style>{style}</style>
</head>
<body>
{top(NAME)}
{typeset(BODY)}
{foot(NAME)}
<script>{script}</script>
</body>
</html>
""".replace('href="./#', 'target="radio" href="./#')  # back in the radio's own window, as from the other pages


def write_ratings(dist, live=True):
    """Writes it into dist; live is False for a branch's preview, whose book is its own. With no listener count there's no book."""
    (dist / f'{NAME}.html').unlink(missing_ok=True)
    if SITE['listeners']:
        (dist / f'{NAME}.html').write_text(page(live), encoding='utf-8')
