#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""The site's RSS feed (the owner, 29 Dec 2026: "an easy way to allow people to follow the site without signing up for
anything"): the Updates page's posts (src/updates.json), for an RSS reader. tools/build.py writes it beside the page.

  feed.xml   the posts that are out, newest first, each whole, with its picture and its place on Updates. Every page's head
             names it (ndlib.feed_link), and every page's footer and Updates itself link it
  feed.css   how a browser shows it to someone who pressed the RSS logo: as a page like the others beside the radio, with what
             the address is for on the Updates page's poster, and the posts under it. It's CSS because browsers are giving up
             XSLT, which used to dress a feed (https://developer.chrome.com/docs/web-platform/deprecating-xslt)
  favicon.ico  the icon of the tab that shows it: a feed can't name one, so the browser looks at the site's root

The page shows a post by itself from its time on (site_pages.live_at), however long ago the site was built. The feed is a
file, so it has the post once the site is next published. .github/workflows/feed.yml sees to that, by asking

  python3 tools/feed.py due      the posts that are out and that the live site's feed hasn't got, a line each: when it went
                                 live, in UTC, and its title
  python3 tools/feed.py due 330  the same, but first, if a post goes live in the next 330 minutes, it waits for that

tools/test_feed.py tests it.
"""
import email.utils
import re
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from ndlib import FEED, ROOT, SITE, now, poster_css, typeset
from site_pages import CSS, PICTURE, article, esc, foot, page_inks, posts, prose, read_updates, sections, tickets, top, unmarked

ATOM, XHTML = 'http://www.w3.org/2005/Atom', 'http://www.w3.org/1999/xhtml'
AGENT = 'needle-and-dial feed check (github.com/Stargazer-Media/needle-and-dial)'

# What a browser shows of it (feed.css, below, hides the rest): a page like the others beside the radio (site_pages.page), with
# the posts as Updates has them (the owner, 31 Dec 2026, on a window as high as a big monitor, which was mostly empty). It's XHTML,
# which a reader passes over, as RSS lets a feed carry what's in a namespace of its own.
SHOWN = """<div xml:lang="en">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Follow by RSS · Needle &amp; Dial</title>
{top}
<main>
<div class="head"><h1>Follow by RSS</h1>
<p class="lede">An RSS reader is an app that collects new posts from the sites you follow. Add this address to yours, and each update to Needle &amp; Dial comes to you there, with nothing to sign up for.</p>
<p class="at"><a href="{feed}">{url}<wbr>{feed}</a></p><i class="art"></i></div>
<div class="text">
{posts}
</div>
</main>
{foot}
</div>"""


def shown(news):
    """That page, with these posts. Its tags have XHTML's prefix, so that nothing takes its title or a link of its for the feed's
    own, and each is closed, as XML has it. A logo says itself that it's SVG."""
    page = SHOWN.format(top=top(FEED), foot=foot(), url=SITE['url'], feed=FEED, posts=sections('<h2>Updates so far</h2>' + ''.join(map(article, news))))
    page = page.replace('href="./#', 'target="radio" href="./#')  # back in the radio's own window, as from a page
    return re.sub(r'<(/?)(?!svg\b|path\b)([a-z][a-z0-9]*)([^<>]*)>', lambda m: f'<{m[1]}xhtml:{m[2]}{m[3]}{"/" if m[2] in ("img", "meta", "source", "wbr") else ""}>', page)


def plain(text):
    """A title or a line of the feed's own, as the RSS Advisory Board has them written for the most readers: its & and < by
    number (https://www.rssboard.org/rss-profile)."""
    return typeset(unmarked(text)).replace('&', '&#x26;').replace('<', '&#x3C;').replace('>', '&#x3E;')


def whole(post):
    """A post for a reader, which shows it far from the site: its picture, its text and the way to a new station, in plain words,
    as a reader leaves a page's style out. Each address in it is whole, a station's its own (needleanddial.com/640), and each
    paragraph has a line to itself, as a reader's list shows the start of a post without its tags."""
    parts = prose(post['text']) + [f'<a href="./#{f}"><b>{esc(typeset(say))}</b></a>' for f, say, _ in tickets(post)]
    if 'picture' in post:
        parts.insert(0, f'<img src="icons/posts/{post["picture"]["name"]}.webp" width="{PICTURE[0]}" height="{PICTURE[1]}" alt="{esc(typeset(post["picture"]["alt"]))}">')
    return re.sub(r'(<a href="|<img src=")(?:\./#(?=\d))?([^"]*)', lambda m: m[1] + urllib.parse.urljoin(SITE['url'], m[2]), '\n'.join(f'<p>{x}</p>' for x in parts))


def out_by(t, entries):
    """The posts that are out at t, newest first."""
    return [p for p in posts(entries) if p['live'] <= t]


def name_of(post):
    """A post's name in the feed (guid), by which a reader knows whether it has shown it: its address as it was until 31 Dec
    2026, with .html, so that no reader shows the first posts again."""
    return f"{SITE['url']}updates.html#{post['at']}"


def feed(t, entries, listed):
    """feed.xml."""
    news = out_by(t, entries)
    items = ''.join(f"""<item>
<title>{plain(p['title'])}</title>
<link>{SITE['url']}updates#{p['at']}</link>
<guid isPermaLink="false">{name_of(p)}</guid>
<pubDate>{email.utils.format_datetime(p['live'], usegmt=True)}</pubDate>
<description>{esc(whole(p), quote=False)}</description>
</item>
""" for p in news)
    robots = '' if listed else '<xhtml:meta name="robots" content="noindex"/>\n'  # as on the pages, until the launch (src/site.json)
    return f"""<?xml version="1.0" encoding="utf-8"?>
<?xml-stylesheet type="text/css" href="feed.css"?>
<rss version="2.0" xmlns:atom="{ATOM}" xmlns:xhtml="{XHTML}">
<channel>
<title>{plain('Needle & Dial')}</title>
<link>{SITE['url']}</link>
<description>{plain("What's new on Needle & Dial.")}</description>
<language>en</language>
<atom:link href="{SITE['url']}{FEED}" rel="self" type="application/rss+xml"/>
{robots}{items}{shown(news)}
</channel>
</rss>
"""


def style():
    """feed.css: the pages' own style (site_pages.CSS) and the stations' posters, for the tickets in the posts, with the feed's
    root in the place of html and what it shows in the place of body."""
    css = page_inks('updates') + poster_css() + '\n' + CSS
    for theirs, here in (('html', 'rss'), ('body', 'channel>div')):
        css, n = re.subn(rf'(?m)^{theirs}(?=[{{>])', here, css)
        assert n, f'the pages\' style has no {theirs} of its own'
    return css + """
channel{display:block}channel>*{display:none}
.at{margin:18px 0 0;font-weight:800;font-size:clamp(18px,1.7vw,21px);overflow-wrap:anywhere}
"""


def write_feed(dist):
    """Writes them into dist; returns how many posts the feed has."""
    t, entries = now(), read_updates()
    (dist / FEED).write_text(feed(t, entries, SITE['listed']), encoding='utf-8')
    (dist / 'feed.css').write_text(style(), encoding='utf-8')
    shutil.copy(ROOT / 'icons' / 'favicon.ico', dist)
    return len(out_by(t, entries))


def missing(live, t, entries):
    """The posts that are out at t and aren't in live, a feed's text."""
    there = {g.text for g in ET.fromstring(live).iter('guid')}
    return [p for p in out_by(t, entries) if name_of(p) not in there]


def live_feed(tries=3, wait=20, home=SITE['url']):
    """The live site's feed, asked past the cache; '' if it has none. An OSError if the site doesn't answer."""
    for n in range(tries):
        try:
            req = urllib.request.Request(f'{home}{FEED}?at={int(time.time())}', headers={'User-Agent': AGENT, 'Cache-Control': 'no-cache'})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode('utf-8')
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return ''
            err = e
        except OSError as e:
            err = e
        if n + 1 < tries:
            time.sleep(wait)
    raise err


def wait_for_next(entries, minutes, sleep=time.sleep):
    """Waits for the next post to go live, if that's in the next so many minutes."""
    ahead = min(((p['live'], p['title']) for p in posts(entries) if p['live'] > now()), default=None)
    if ahead and (left := (ahead[0] - now()).total_seconds()) <= minutes * 60:
        print(f'waiting {left / 60:.0f} minutes for "{ahead[1]}"', file=sys.stderr, flush=True)
        sleep(left + 1)


def main(argv):
    if argv[:1] != ['due'] or len(argv) > 2 or not all(x.isdigit() for x in argv[1:]):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    if argv[1:]:
        wait_for_next(read_updates(), int(argv[1]))
    try:
        live = live_feed()
    except OSError as e:  # the site itself is away: not for this to say (tools/site_check.py)
        print(f'the live feed can\'t be read: {e}', file=sys.stderr)
        return 0
    for p in missing(live or '<rss/>', now(), read_updates()):
        print(f'{p["live"]:%Y-%m-%dT%H:%M:%SZ}', unmarked(p['title']))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
