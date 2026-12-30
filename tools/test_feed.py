#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""The site's RSS feed (tools/feed.py): python3 tools/test_feed.py, after python3 tools/build.py

The built feed has the posts of src/updates.json whose day had come when it was built, whole, and none of the others; a post
goes in at 12:01 AM Eastern, summer and winter, and keeps its name whatever goes in around it or is done to its words, so no
reader shows it twice; its links are whole addresses, and lead to it on Updates; what a browser shows of the feed has
everything it names; and what .github/workflows/feed.yml asks, which posts the live feed lacks, is answered right, once the
next has gone live if that's soon.
"""
import contextlib
import datetime
import http.server
import io
import json
import os
import pathlib
import re
import sys
import threading
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import feed as rss  # noqa: E402
from ndlib import FEED, ROOT, SITE, typeset  # noqa: E402
from site_pages import posts, prose, read_updates  # noqa: E402

DIST, HOME = ROOT / 'dist', SITE['url']
NS = {'atom': rss.ATOM, 'x': rss.XHTML}
fails = []


def check(cond, what):
    if not cond:
        fails.append(what)
        print('FAIL', what)


def items(text):
    """A feed's posts, as a reader has them: name, link, title, day (a date and time, in UTC) and words."""
    return [{k: i.findtext(k) for k in ('guid', 'link', 'title', 'pubDate', 'description')} for i in ET.fromstring(text).iterfind('channel/item')]


# 1. The built feed, against src/updates.json on the day it was built (in version.json).
text, entries = (DIST / FEED).read_text(encoding='utf-8'), read_updates()
built = datetime.datetime.strptime(re.search(r'\d{4}-\d\d-\d\d \d\d:\d\dZ', json.loads((DIST / 'version.json').read_text(encoding='utf-8'))['build'])[0], '%Y-%m-%d %H:%MZ')
today = (built.replace(tzinfo=datetime.timezone.utc).astimezone(ZoneInfo('America/New_York')) - datetime.timedelta(minutes=1)).date().isoformat()
due, got = [p for p in posts(entries) if p['date'] <= today], items(text)
check(due and [i['title'] for i in got] == [typeset(p['title']) for p in due], f'the feed has {[i["title"] for i in got]}, and by {today} these had come: {[p["title"] for p in due]}')
for i, p in zip(got, due, strict=False):
    check(re.sub(r'<[^>]+>', '', i['description']) == re.sub(r'<[^>]+>', '', '\n'.join(prose(p['text']))), f"{p['title']}: its words aren't the page's")
ch = ET.fromstring(text).find('channel')
check(ch.findtext('title') == 'Needle & Dial' and ch.findtext('link') == HOME and ch.findtext('description'), "the feed doesn't say whose it is")
me = ch.find('atom:link', NS)
check(me is not None and me.attrib == {'href': HOME + FEED, 'rel': 'self', 'type': 'application/rss+xml'}, f"the feed's own address: {me is not None and me.attrib}")
check((ch.find("x:meta[@name='robots'][@content='noindex']", NS) is None) == SITE['listed'], 'whether search engines may list it: not as src/site.json has it')
# Each is where it says it is on Updates, which has those still to come too, out of sight.
places = re.findall(r'<article data-date="[^"]+" id="([^"]+)"', (DIST / 'updates.html').read_text(encoding='utf-8'))
check(places == [p['at'] for p in posts(entries)] and len(set(places)) == len(places), f"updates.html: the posts' places are {places}")
check([i['link'] for i in got] == [f'{HOME}updates.html#{p["at"]}' for p in due] and all(i['guid'] == i['link'] for i in got), f"the posts' addresses: {[i['link'] for i in got]}")

# 2. Every page's head names the feed, for a reader that's given the site's address.
for name in ('index.html', 'about.html', 'updates.html', 'credits.html', 'left-off.html', '404.html'):
    check((DIST / name).read_text(encoding='utf-8').split('</head>')[0].count(f'<link rel="alternate" type="application/rss+xml" title="Needle &amp; Dial" href="{FEED}">') == 1, f"{name}: its head doesn't name the feed")

# 3. What a browser shows of it: its links go somewhere, and its style has the pictures and type that it names.
shown = ch.findall('x:div', NS)
hrefs = [a.get('href') for d in shown for a in d.iter(f'{{{rss.XHTML}}}a')]
check(len(shown) == 1 and ch[-1] is shown[0], "what a browser shows isn't last in the feed, after everything a reader looks for")
check(FEED in hrefs and all((DIST / (h.split('#')[0].removeprefix('./') or 'index.html')).is_file() for h in hrefs), f'what a browser shows links to {hrefs}')
css = (DIST / 'feed.css').read_text(encoding='utf-8')
check('<?xml-stylesheet type="text/css" href="feed.css"?>' in text and all((DIST / u).is_file() for u in re.findall(r'url\(([^)]+)\)', css)), 'feed.css names something that isn\'t there')
check((DIST / 'favicon.ico').is_file(), "the tab that shows the feed has no icon at the site's root")
check(css.count('{') == css.count('}') and not re.search(r'(?m)^(html|body)\b', css), "feed.css: a rule of the pages' html or body was left as it was")

# 4. Made-up posts: the day each goes in, its time, its links, and its name when the file changes around it.
made = [{'date': '2027-07-02', 'title': 'Late', 'text': 'l'}, {'date': '2027-07-01', 'title': 'Two & "three" <b>', 'text': ['a & b', 'see [About](about.html), [640](./#640) or [us](mailto:info@needleanddial.com)']},
        {'date': '2027-07-01', 'popup': {'id': 'x', 'title': 'P', 'text': 'p'}}, {'date': '2027-01-04', 'title': 'Early', 'text': 'e', 'soon': True}]
make = lambda day, them=made, listed=False: items(rss.feed(day, them, listed))  # noqa: E731
check([[i['title'] for i in make(d)] for d in ('2027-01-03', '2027-01-04', '2027-07-01', '2027-07-02')] == [[], ['Early'], ['Two & “three” <b>', 'Early'], ['Late', 'Two & “three” <b>', 'Early']], 'a post goes in too soon, too late or out of order')
two, early = make('2027-07-01')
check([two['pubDate'], early['pubDate']] == ['Thu, 01 Jul 2027 04:01:00 GMT', 'Mon, 04 Jan 2027 05:01:00 GMT'], f"12:01 AM Eastern: {two['pubDate']} and {early['pubDate']}")
check(two['description'] == f'<p>a &amp; b</p>\n<p>see <a href="{HOME}about.html">About</a>, <a href="{HOME}#640">640</a> or <a href="mailto:info@needleanddial.com">us</a></p>', f'its text is {two["description"]}')
check('noindex' in rss.feed('2027-07-01', made, False) and 'noindex' not in rss.feed('2027-07-01', made, True), "search engines are asked to leave it out after the launch, or aren't before it")
names = {i['title']: i['guid'] for i in make('2027-07-01')}
more = [{'date': '2027-07-01', 'title': 'Another', 'text': 'n'}] + [dict(e, title='Two, in other words') if e.get('title', '').startswith('Two') else e for e in made]
after, times = ({i['title']: i[k] for i in make('2027-07-01', more)} for k in ('guid', 'pubDate'))
check(after['Two, in other words'] == names['Two & “three” <b>'] == f'{HOME}updates.html#2027-07-01' and after['Early'] == names['Early'] and after['Another'] == f'{HOME}updates.html#2027-07-01-2', f'a post changes its name when another goes in above it, or its words change: {names}, then {after}')
check([times['Another'], times['Two, in other words'], times['Early']] == ['Thu, 01 Jul 2027 04:02:00 GMT', two['pubDate'], early['pubDate']], f"a day's second post isn't a minute after its first, or moves its time: {times}")

# 5. What the live feed lacks (feed.py due), from a site of our own: nothing on most days; what has come since it was
# published; all of it where there's no feed; and no answer from a site that's away.
live = {'/feed.xml': (200, rss.feed('2027-01-04', made, False))}


class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        code, body = live.get(self.path.split('?')[0], (404, ''))
        self.send_response(code)
        self.end_headers()
        self.wfile.write(body.encode('utf-8'))

    def log_message(self, *a):
        pass


server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Site)
threading.Thread(target=server.serve_forever, daemon=True).start()
real = rss.live_feed


def asked(day, them=made):
    """What feed.py due says on a day, its exit code, and what it puts on the log."""
    out, err = io.StringIO(), io.StringIO()
    rss.day_there, rss.read_updates = lambda: day, lambda: them
    rss.live_feed = lambda: real(tries=2, wait=0, home=f'http://127.0.0.1:{server.server_port}/')
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = rss.main(['due'])
    return code, out.getvalue().splitlines(), err.getvalue()


check(asked('2027-06-30')[:2] == (0, []), f"nothing is due, and it says {asked('2027-06-30')}")
check(asked('2027-07-02')[:2] == (0, ['2027-07-02T04:01:00Z Late', '2027-07-01T04:01:00Z Two & "three" <b>']), f"two have come, and it says {asked('2027-07-02')}")
live['/feed.xml'] = (404, '')
check(asked('2027-01-05')[:2] == (0, ['2027-01-04T05:01:00Z Early']), f"a site with no feed: {asked('2027-01-05')}")
live['/feed.xml'] = (503, 'busy')
code, said, why = asked('2027-07-02')
check((code, said) == (0, []) and "can't be read" in why, f"a site that's away: {code}, {said}, {why}")
server.shutdown()

# 6. Its wait (feed.py due 330): until a second past the next post's 12:01 AM, if that's no further off than it was told.
for at, want in (('2027-07-01T22:30Z', None), ('2027-07-01T22:31Z', 330 * 60 + 1), ('2027-07-02T04:00Z', 61), ('2027-07-02T04:01Z', None), ('2027-01-04T05:00Z', 61)):
    slept, was = [], os.environ.get('ND_NOW')
    os.environ['ND_NOW'] = at
    with contextlib.redirect_stderr(io.StringIO()):
        rss.wait_for_next(made, 330, slept.append)
    os.environ.pop('ND_NOW') if was is None else os.environ.update(ND_NOW=was)
    check(slept == ([] if want is None else [want]), f'at {at} it waits {slept} seconds, not {want}')

if fails:
    sys.exit(f'feed: {len(fails)} failed')
print(f"feed: {len(got)} post{'s' * (len(got) != 1)} of {len(places)} on Updates by {today}; days, names, links, look and what's due check out")
