# Error reports

When the radio fails on somebody's device, its page tells the site what failed. So a browser that can't start it, or a recording
that has gone, comes to light without anyone having to write in, which hardly anyone does. It was on the first roadmap: "so
failures show up in data instead of from friends".

## What's reported

| Kind | What failed | To mend from |
| --- | --- | --- |
| `start` | The page's script, before the radio was up: most likely there was no radio at all. An older browser that can't read the script is one of these | 1 report |
| `code` | The page's script, with the radio up | 1 |
| `file` | A file of the site's own, a week's schedule or a station's records, isn't there, and the page is the newest build | 1 |
| `late` | There was no radio a minute after the page opened | 3 |
| `sound` | The browser wouldn't make or play a sound of the site's own: a station ID, say | 3; 1 if it can't start sound at all |
| `recording` | A recording wouldn't load, in three tries, with the Archive up | 3 of the same |
| `slow` | A recording kept its listener waiting for 18 seconds or more | only counted |
| `locked` | The radio stopped with the phone's screen locked, and couldn't start again by itself | only counted |
| `archive` | The Archive was out of reach | only counted |

A page tells each failure once, and ten at most. An error in a script that isn't the page's, a browser extension's or one that
Facebook's own browser adds, isn't told.

## What a report holds

```json
{"build": "6fab0a1", "kind": "code", "what": "TypeError at 1834:52 in onAir", "browser": "Safari 26", "system": "iPhone"}
```

That's all of it. For a recording, `what` is its station and its name at the Archive. Left out on purpose:

- **The error's own words**, which can quote what the page was reading. The line says as much to whoever mends it.
- **The page's address**, the time, and the exact version of the browser.
- **Anything that ties two reports together.** Somebody who meets the same failure on three visits counts three times.

`src/faults.js` sends it. The build writes that into the head of the radio's page, ahead of the page's own script, and in older
JavaScript, so that it works in a browser that can't read the rest. The site's copies elsewhere, tests, search engines, and a
page that plays another day (`?debug=1&days=3`) send nothing. The event log (`?debug=1`) says what was sent: "error report: …".

## Where they go

To the program that counts the listeners ([listeners.md](listeners.md)), at the address `faults` has in `src/site.json`. It takes
only what fits the forms above (`listeners/faults.js`), adds one to that day's count for the same failure in the same browser, and
forgets the rest. It never looks at the address a report came from. A day is counted from midnight in Greenwich, and its counts are
deleted after 30 days, as the privacy policy says (`KEPT`, in `listeners/wrangler.jsonc`; `tools/test_site_pages.py` holds the two
together).

It costs nothing. Cloudflare's free plan lets the site write 100,000 rows a day, and a report takes two. The program takes 10,000
reports a day at most (`REPORTS`), since using up the allowance would stop the listener count too, until midnight in Greenwich.

The counts are public, at <https://listeners.needleanddial.workers.dev/faults>.

## Reading them

Every three hours or so a workflow, [Error reports from listeners' radios](../.github/workflows/faults.yml), reads the last three
days and writes them up (`tools/faults.py`). The write-up is in each run's summary, under Actions. To have it now: Actions, Error
reports from listeners' radios, Run workflow.

While there's something to mend, it keeps an issue labelled `faults` open. GitHub sends an email as the issue opens, and as its title
changes, which it does only when something new fails or something stops. Once nothing to mend has been reported for three days, it
closes.

Anybody can write a program that sends reports that aren't the radio's. So the issue names only what the site has in its own files: a
function of the page's, a recording in its catalogs. What names anything else is counted in one line at the end. Numbers that make
no sense beside the day's visits ([runbook.md](runbook.md#counting-visits)) were most likely made up.

## Finding a line

"Line 1834:52 of build `6fab0a1`" is line 1834, column 52, of the page as that commit builds it:

```sh
git worktree add /tmp/then 6fab0a1 && cd /tmp/then
python3 tools/build.py && sed -n 1834p dist/index.html | cut -c1-200
```

The function's name finds it in `src/engine/` or `src/page/`. A single browser that fails where others don't is most likely too old
for something the page uses, or lacks it.

## Changing it

- **The page's part:** `node tools/test_faults.js` makes the radio fail on purpose, in Chrome, and reads what it sends.
- **The program:** `npm ci && npm test`, in `listeners/`. Merged, its workflow puts it at Cloudflare; labelled `preview`, a pull
  request gets a copy of its own, whose counts are apart from the site's
  (<https://listeners-preview.needleanddial.workers.dev/faults>).
- **A new kind of report:** tell it with `fault('kind', 'what')` in the page, let it in by its form in `listeners/faults.js`, and say
  what it's called in `tools/faults.py`. `python3 tools/test_faults.py` fails until all three agree. If it says anything new about a
  listener, the privacy policy changes first.
- **To stop the reports:** empty `faults` in `src/site.json`, and in the same pull request take them out of the privacy policy and the
  terms (`tools/site_pages.py`), with the day on both.
