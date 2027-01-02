# The listener count

When someone else is on your station, the top right of the radio's ticket says so: a stroke for each listener, every fifth
across the four before it, and the number. It was the owner's idea, on the first roadmap, to wait until the site counted its
visits; the tally is his pick of 1 January 2027, over "You and three others are listening".

It keeps to three rules from that roadmap:

- **It shows only when there's company.** Alone on a station, you see nothing: never a bare "1".
- **It never rounds up or pads.** A radio that goes quiet is dropped, so at worst the count is a little low.
- **It looks like what it's printed on.** A tally on a ticket, not a "LIVE" badge.

## How it works

GitHub Pages serves files and can't count, so a small program of the site's own does, at Cloudflare: `listeners/worker.js`, a
Worker with one Durable Object.

- A radio that has stayed ten seconds on a station opens a connection to it and sends the station's key, with a word for the
  ratings book after it, `whodunit new`. It sends the next one's ten seconds after the dial has moved there, and nothing (`''`) as
  soon as it leaves one. Power off ends the connection (`src/page/10-company.js`).
- The program answers `whodunit 7` to each radio on that station, every time the number changes, once a second at most.
- Each radio sends a word a minute. One that hasn't in two and a half is dropped: a phone that loses its signal, or that
  stops the page in a pocket, says no goodbye.
- If the connection fails or is lost, the ticket says nothing and the radio plays on. It asks again after five seconds, then
  less and less often, up to every 15 minutes or so.

It counts radios, not people: one person with the radio on in two places is two.

**What it knows.** Which station each connection is on, for as long as that connection lasts. What it writes down is each station's
totals for each hour, in the owner's ratings book: [ratings.md](ratings.md). Its logs are off (`observability`, in
`listeners/wrangler.jsonc`), and it never looks at an address. So there's no history of who listened to what: that would be something
new, and the privacy policy would have to say so first.

The same program takes the radio's error reports, which it counts and keeps for a month: [faults.md](faults.md).

**Who can use it.** It answers only pages at the site's own address. That keeps other sites out, but not somebody who writes a
program to pass for one, who could make a number look bigger than it is.

## What it costs

Nothing, on Cloudflare's free plan, which allows 100,000 requests a day. Someone who listens for an hour uses about five, so
that's some 20,000 hours of listening a day, or 800 people around the clock. Past that, Cloudflare stops answering until
midnight UTC, and the count is gone from the ticket until then. `ROOM`, in `listeners/wrangler.jsonc`, turns radios away past
5,000 at once.

## Changing it

`cd listeners && npm ci && npm test` runs the program here as Cloudflare would and tries it. `node tools/test_listeners.js`
tries the radio's side of it in Chrome.

The workflow [The listener count's program](../.github/workflows/listeners.yml) puts it on Cloudflare once a change to
`listeners/` is merged, and then has two radios there count each other and tries the ratings book's lock. A pull request labelled `preview` gets a copy of its
own, `listeners-preview`, which every branch's preview uses, so trying a preview never touches the site's numbers.

The key it does that with is this repository's one secret, `CLOUDFLARE_API_TOKEN`: a token of the owner's Cloudflare account,
made from Cloudflare's template "Edit Cloudflare Workers". It belongs there and nowhere else, never in a file, a message or a
log. To replace it, roll it under
[Account API tokens](https://dash.cloudflare.com/?to=/:account/settings/api-tokens) and save the new one over the old under
Settings, Secrets and variables, Actions. The program itself is under
[Workers & Pages](https://dash.cloudflare.com/?to=/:account/workers-and-pages), with how much of the day's allowance it used.

**To stop it**, empty its address (`"listeners": ""`, in `src/site.json`), and in the same pull request take it out of the
privacy policy and the terms (`tools/site_pages.py`), with the day on both. `tools/test_site_pages.py` holds the pages to what
the site does. The program can then be deleted at Cloudflare.
