#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""The site's RSS feed (tools/feed.py): python3 tools/test_feed.py, after python3 tools/build.py

The built feed has the posts of src/updates.json that were out when it was built, whole, and none of the others; a post goes in
at 12:01 AM Eastern, summer and winter, with the others of its day; it keeps its name whatever goes in above it or is done to
its words, so no reader shows it twice; its links and its picture have whole addresses; what a browser shows of the feed has
the same posts and everything it names; and what .github/workflows/feed.yml asks, which posts the live feed lacks, is answered right, once the
next has gone live if that's soon.
"""
import contextlib
import datetime
import http.server
import io
import json
import pathlib
import re
import sys
import threading
import xml.etree.ElementTree as ET

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import feed as rss  # noqa: E402
from ndlib import FEED, ROOT, SITE, typeset  # noqa: E402
from site_pages import posts, prose, read_updates, tickets, unmarked  # noqa: E402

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


# 1. The built feed, against src/updates.json at the minute it was built (in version.json).
text, entries = (DIST / FEED).read_text(encoding='utf-8'), read_updates()
built = datetime.datetime.strptime(re.search(r'\d{4}-\d\d-\d\d \d\d:\d\dZ', json.loads((DIST / 'version.json').read_text(encoding='utf-8'))['build'])[0], '%Y-%m-%d %H:%MZ').replace(tzinfo=datetime.timezone.utc)
due, got = [p for p in posts(entries) if p['live'] <= built], items(text)
check(due and [i['title'] for i in got] == [typeset(unmarked(p['title'])) for p in due], f'the feed has {[i["title"] for i in got]}, and by {built} these were out: {[p["title"] for p in due]}')
ch = ET.fromstring(text).find('channel')
check(ch.findtext('title') == 'Needle & Dial' and ch.findtext('link') == HOME and ch.findtext('description'), "the feed doesn't say whose it is")
me = ch.find('atom:link', NS)
check(me is not None and me.attrib == {'href': HOME + FEED, 'rel': 'self', 'type': 'application/rss+xml'}, f"the feed's own address: {me is not None and me.attrib}")
check((ch.find("x:meta[@name='robots'][@content='noindex']", NS) is None) == SITE['listed'], 'whether search engines may list it: not as src/site.json has it')
# Every post, those that wait too, as a reader will have it: the page's words, and nothing in them that needs the site around
# it. Its links are whole and its picture is there.
words = lambda html: re.sub(r'<[^>]+>', '', html).strip()  # noqa: E731
for i, p in zip(items(rss.feed(datetime.datetime.max.replace(tzinfo=datetime.timezone.utc), entries, False)), posts(entries), strict=True):
    html, says = i['description'], f"{p['title']}, in the feed"
    check(words(html) == words('\n'.join([*prose(p['text']), *(typeset(say) for _, say, _ in tickets(p))])), f"{says}: its words aren't the page's")
    check(all(re.match(r'(https://|mailto:)[^ ]+$', x) for x in re.findall(r'(?:href|src)="([^"]*)"', html)), f"{says}: an address that isn't whole, in {html}")
    pic = re.match(r'<p><img src="([^"]+)" width="1200" height="600" alt="[^"]+"></p>\n', html)
    check(bool(pic) == ('picture' in p) and (not pic or (DIST / pic[1].removeprefix(HOME)).is_file()), f"{says}: its picture isn't first, or isn't there: {html[:200]}")
    check(not re.search(r'[*]|\]\(|<(?!/?(p|a|i|b|img)\b)', html + i['title']), f'{says}: a mark left in it, or a tag that a reader may not know')
# Each is where it says it is on Updates, which has those still to come too, out of sight.
places = re.findall(r'<article data-live="\d+" id="([^"]+)"', (DIST / 'updates.html').read_text(encoding='utf-8'))
check(places == [p['at'] for p in posts(entries)] and len(set(places)) == len(places), f"updates.html: the posts' places are {places}")
check([i['link'] for i in got] == [f'{HOME}updates#{p["at"]}' for p in due], f"the posts' addresses: {[i['link'] for i in got]}")
check([i['guid'] for i in got] == [f'{HOME}updates.html#{p["at"]}' for p in due], f"the posts' names, by which a reader knows them, have changed: {[i['guid'] for i in got]}")

# 2. Every page's head names the feed, for a reader that's given the site's address.
for name in ('index.html', 'about.html', 'updates.html', 'credits.html', '404.html'):
    check((DIST / name).read_text(encoding='utf-8').split('</head>')[0].count(f'<link rel="alternate" type="application/rss+xml" title="Needle &amp; Dial" href="{FEED}">') == 1, f"{name}: its head doesn't name the feed")

# 3. What a browser shows of it: a page like the site's others, with the posts that are out. Its links to the site's own pages go
# somewhere, those to the radio in the radio's own window, and its style has the pictures and type that it names.
shown = ch.findall('x:div', NS)
links = [a for d in shown for a in d.iter(f'{{{rss.XHTML}}}a')]
own = [a.get('href') for a in links if not re.match('https://|mailto:', a.get('href'))]
goes = lambda h: any(pathlib.Path(f'{DIST}/{h.split("#")[0].removeprefix("./")}{x}').is_file() for x in ('', '.html', '/index.html'))  # noqa: E731
check(len(shown) == 1 and ch[-1] is shown[0], "what a browser shows isn't last in the feed, after everything a reader looks for")
check({FEED, 'updates', './#radio'} <= set(own) and all(map(goes, own)), f'what a browser shows links to {own}')
check(all((a.get('target') == 'radio') == a.get('href').startswith('./#') for a in links), "what a browser shows: a link to the radio that isn't to its own window, or another that is")
check([''.join(x.itertext()) for d in shown for x in d.iterfind('.//x:article/x:h3', NS)] == [i['title'] for i in got], "what a browser shows hasn't the feed's posts, in their order")
css = (DIST / 'feed.css').read_text(encoding='utf-8')
check('<?xml-stylesheet type="text/css" href="feed.css"?>' in text and all((DIST / u).is_file() for u in re.findall(r'url\(([^)]+)\)', css)), 'feed.css names something that isn\'t there')
check((DIST / 'favicon.ico').is_file(), "the tab that shows the feed has no icon at the site's root")
check(css.count('{') == css.count('}') and not re.search(r'(?m)^(html|body)\b', css), "feed.css: a rule of the pages' html or body was left as it was")

# 4. Made-up posts: when each goes in, its time, its links, its picture and its way to a new station, and its name when the
# file changes around it.
made = [{'date': '2027-07-02', 'title': 'Late', 'text': 'l'}, {'date': '2027-07-01', 'title': 'Two & "three" <b> in *Gunsmoke*', 'picture': {'name': 'it', 'alt': 'a "b"'}, 'stations': ['kotw', 'wemp'],
                                                               'text': ['a & *b*', 'see [About](about), [640](640), [How it works](./#helph) or [us](mailto:info@needleanddial.com)']},
        {'date': '2027-07-01', 'popup': {'id': 'x', 'title': 'P', 'text': 'p'}}, {'date': '2027-01-04', 'title': 'Early', 'text': 'e', 'soon': True}]
when = lambda at: datetime.datetime.fromisoformat(at + '+00:00')  # noqa: E731
make = lambda at, them=made, listed=False: items(rss.feed(when(at), them, listed))  # noqa: E731
TWO, NOON = 'Two & “three” <b> in Gunsmoke', '2027-07-01T16:00'
check([[i['title'] for i in make(d)] for d in ('2027-01-04T05:00', '2027-01-04T05:01', '2027-07-01T04:00', '2027-07-01T04:01', '2027-07-02T04:01')] == [[], ['Early'], ['Early'], [TWO, 'Early'], ['Late', TWO, 'Early']], 'a post goes in too soon, too late or out of order')
two, early = make(NOON)
check([two['pubDate'], early['pubDate']] == ['Thu, 01 Jul 2027 04:01:00 GMT', 'Mon, 04 Jan 2027 05:01:00 GMT'], f"12:01 AM Eastern: {two['pubDate']} and {early['pubDate']}")
check(two['description'] == (f'<p><img src="{HOME}icons/posts/it.webp" width="1200" height="600" alt="a “b”"></p>\n<p>a &amp; <i>b</i></p>\n<p>see <a href="{HOME}about">About</a>, <a href="{HOME}640">640</a>, '
                             f'<a href="{HOME}#helph">How it works</a> or <a href="mailto:info@needleanddial.com">us</a></p>\n<p><a href="{HOME}840"><b>Tune in to 840 AM: KOTW, Hometown Radio and WEMP, News/Talk</b></a></p>'), f'its text is {two["description"]}')
check('noindex' in rss.feed(when(NOON), made, False) and 'noindex' not in rss.feed(when(NOON), made, True), "search engines are asked to leave it out after the launch, or aren't before it")
names = {i['title']: i['guid'] for i in make(NOON)}
more = [{'date': '2027-07-01', 'title': 'Another', 'text': 'n'}] + [dict(e, title='Two, in other words') if e.get('title', '').startswith('Two') else e for e in made]
check([i['title'] for i in make('2027-07-01T04:01:01', more)] == ['Another', 'Two, in other words', 'Early'], "a day's posts aren't all there at 12:01 AM, in the file's order")
after, times = ({i['title']: i[k] for i in make(NOON, more)} for k in ('guid', 'pubDate'))
check(after['Two, in other words'] == names[TWO] == f'{HOME}updates.html#2027-07-01' and after['Early'] == names['Early'] and after['Another'] == f'{HOME}updates.html#2027-07-01-2', f'a post changes its name when another goes in above it, or its words change: {names}, then {after}')
check([times['Another'], times['Two, in other words'], times['Early']] == ['Thu, 01 Jul 2027 04:01:01 GMT', two['pubDate'], early['pubDate']], f"a day's upper post isn't a second after the one under it, or moves its time: {times}")

# 5. What the live feed lacks (feed.py due), from a site of our own: nothing on most days; what has come since it was
# published; all of it where there's no feed; and no answer from a site that's away.
live = {'/feed.xml': (200, rss.feed(when('2027-01-04T05:01'), made, False))}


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


def asked(at, them=made):
    """What feed.py due says at a time, its exit code, and what it puts on the log."""
    out, err = io.StringIO(), io.StringIO()
    rss.now, rss.read_updates = lambda: when(at), lambda: them
    rss.live_feed = lambda: real(tries=2, wait=0, home=f'http://127.0.0.1:{server.server_port}/')
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = rss.main(['due'])
    return code, out.getvalue().splitlines(), err.getvalue()


check(asked('2027-07-01T04:00')[:2] == (0, []), f"nothing is due, and it says {asked('2027-07-01T04:00')}")
check(asked('2027-07-02T04:01')[:2] == (0, ['2027-07-02T04:01:00Z Late', '2027-07-01T04:01:00Z Two & "three" <b> in Gunsmoke']), f"two have come, and it says {asked('2027-07-02T04:01')}")
live['/feed.xml'] = (404, '')
check(asked('2027-01-05T00:00')[:2] == (0, ['2027-01-04T05:01:00Z Early']), f"a site with no feed: {asked('2027-01-05T00:00')}")
live['/feed.xml'] = (503, 'busy')
code, said, why = asked('2027-07-02T04:01')
check((code, said) == (0, []) and "can't be read" in why, f"a site that's away: {code}, {said}, {why}")
server.shutdown()

# 6. Its wait (feed.py due 330): until a second past the next post's time, if that's no further off than it was told.
for at, want in (('2027-07-01T22:30', None), ('2027-07-01T22:31', 330 * 60 + 1), ('2027-07-02T04:00', 61), ('2027-07-02T04:01', None), ('2027-01-04T05:00', 61), ('2027-07-01T04:00', 61), ('2027-07-01T16:00', None)):
    slept, rss.now = [], lambda at=at: when(at)
    with contextlib.redirect_stderr(io.StringIO()):
        rss.wait_for_next(more, 330, slept.append)
    check(slept == ([] if want is None else [want]), f'at {at} it waits {slept} seconds, not {want}')

if fails:
    sys.exit(f'feed: {len(fails)} failed')
print(f"feed: {len(got)} post{'s' * (len(got) != 1)} of {len(places)} on Updates by {built:%d %B %Y, %H:%M} UTC; times, names, links, pictures, look and what's due check out")
