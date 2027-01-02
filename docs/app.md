# The site as an app

Needle & Dial can be put on a phone or a computer as an app, straight from its page: a progressive web app, with no
store in between. It's the same page, in a window of its own and opened from an icon of its own, so there's one radio
to keep up, and a new build reaches the app as it reaches a browser. What only a store's app can do (CarPlay and
Android Auto, widgets, a reminder that tunes in) is in the [README's roadmap](../README.md#roadmap).

## What makes it one

- **Its details**, `app.webmanifest`, which `tools/app.py` writes and every page of the site names: the name, the
  icons, the colour, how it opens, and the pictures an install window shows. The description and the colour are the
  page's own.
- **Its icons**, `icons/app-*.png`, the logo, printed by `tools/logo.py`. `app-mask.png` has the building in the
  middle with room to spare, because Android cuts each icon to the phone's own shape. An iPhone uses
  `apple-touch-icon.png`. Each icon's address ends in what's in it, because since version 144 Chrome takes the same
  address for the same picture: an app that's installed gets a new icon only under a new one, once the listener has
  reviewed it ([how](https://developer.chrome.com/blog/improvements-to-web-app-updates)).
- **The install window's pictures**, `icons/app-*.webp`: two from a phone and one from a computer, of the page as
  built. When the look changes, take them again: `python3 tools/build.py && node tools/app_pictures.js`, and look at
  them. That takes the press page's too, in `icons/press/`; `app` or `press` after it takes the one set.
- **A page that says how**, `/app` (`the_app`, in `tools/site_pages.py`), for each kind of device. The line under the
  radio links it; How it works had the steps itself until 31 December 2026. Browsers built on Chrome's engine also offer to
  install a site they find to be an app; the page keeps that offer for its Install button, which shows only while there's
  one, and the radio's page turns it down (`src/page/02-app.js`), so that nothing comes over the radio. Once the app is
  installed, the page says so in place of how to; and a tab with it that the browser moves into the app's window, as Chrome
  does on a computer, gives way to the radio there.

In the app, that link goes, and How it works has a part called The app instead (the style's `app-in` and `app-out`), the pages
beside the radio leave the app's own page out of their top, a pull down at the top of the page doesn't load it again, which would turn the radio off, and the window's title leaves out
the site's name, which the window has already. Pressing its icon while it's open brings it forward as it is, still
playing (`launch_handler`); a link to a bank of presets, opened from elsewhere, is offered at its top as in a
browser.

**The site's other pages lie over the radio**, any that the radio's own page links (the owner, 27 December 2026;
`src/page/02-pages.js`).
The app has one window, and a page that took the radio's place in it turned the radio off. Each opens in a frame over
it instead, under a bar with the station, what's on and Close, and the radio plays on. In a browser they still take a
tab of their own while it plays. The site's RSS feed, which a browser shows as a page (`tools/feed.py`), lies over the radio
too.

- **The way back** is Close, Escape, a phone's Back or a swipe from its edge, and it goes to where the radio's page was.
  The page is one step in the browser's history however many of them are read, so one Back is always the radio.
- **A page the app is opened on**, by a link from elsewhere, puts itself over the radio (`IN_APP` in
  `tools/site_pages.py`). With the app open already, the link's page opens over the radio that's playing.
- **What's done on the page counts as done to the radio**: a press, a key or a scroll holds the sleep timer off, and a
  press starts a radio the phone has paused.
- A new version of the site, which a radio that's off loads at once, waits until the page is closed.

## Its copy of the site

The installed app keeps a copy of the site on the device, about 160 files and 9 MB (6 MB to download), so that it opens
with no connection, or with one too slow to wait for. The programs always come over the internet: with none, each
station plays its interval signal and, after a minute, asks listeners to stand by, as it does when the Archive is out of
reach ([docs/playback.md](playback.md#when-a-recording-fails)). A service worker keeps the copy: `sw.js`, which is
`src/sw.js` with the build's list of files written in by `tools/app.py`.

**It never comes between the radio and its sound.** A phone puts a worker to sleep once its app is in the background,
and whatever a page asks for through a sleeping worker doesn't come until the app is opened again
([one site's report](https://github.com/Admidio/admidio/pull/2291)). A radio is in the background most of the time. So as
the worker is installed it gives the browser a list of what to fetch without it
([static routes](https://developer.chrome.com/blog/service-worker-static-routing)):

| What | Where it comes from |
|---|---|
| The recordings, the announcements, jingles and newscasts, `version.json`, the clock's look at the site's time, the lock screen's pictures, and what the visit counter asks and sends ([runbook.md](runbook.md#counting-visits)) | The network, as if there were no worker |
| The weeks, the stations' and the Jukebox's records, each station's "please stand by" | The copy, handed over by the browser without waking the worker, or else the site. Each file is named by what's in it, so the copy's is always the right one |
| The pages, the typeface, the posters | The worker asks the site, and takes the copy's when the site can't be reached, has none to give or takes more than 4 seconds: 15 on a reload, when the newest is what was asked for |

- **Only the app asks for a worker** (and, for the first copy, a tab with the radio in it when the app is installed). Someone who only listens
  in a browser has none, and nothing of the site is kept for them. On Android, and in Chrome and Edge on a computer, the
  app and the browser share what they keep, so once the app is there the browser's own tabs of the site have the worker
  too.
- **A browser that has no static routes gets no worker.** Chrome and Edge have them since version 123, Samsung's browser
  since 27, and Safari, on an iPhone or a Mac, since 27; Firefox hasn't. The app works there all the same, and needs a
  connection to open.
- **Each build has a copy of its own**, named by what's in it. The first is asked for 10 seconds after the app opens, so
  as not to slow its first program; after that the browser looks for a new build's each time the app opens, and only the
  files that changed are fetched, one at a time. Each is checked against the build's own hash: while a build is still
  going up, the site can give out one of the old one's files, and then the copy is left as it was until the app next
  opens.
- **The copy is never ahead of the site.** The page comes from the site whenever the site answers in time, so a new
  build shows the first time the app opens after it, not the second.
- **It has each page under its short address** (`/about`), the one the site's links use since 31 December 2026, and answers
  an older link to `/about.html` with it too, as GitHub Pages does.

A file the page needs with no connection goes in `kept()` in `tools/app.py`; one the page asks for while it plays must
have a route in `src/sw.js` that leaves the worker out. `tools/test_app.js` fails when either is missing.

## Taking the copy back

If the copy ever does harm, set `offline` to `false` in `src/site.json` and merge that: the next time each app opens it
deletes its copy and its worker, and from then on it needs a connection to open. Set it back to `true` to keep copies
again. Don't take `sw.js` off the site, and don't revert the change that brought it: a worker whose file is gone stays
on the devices that have it, with the last copy it made.

## Branch previews

A [branch's preview](workflows.md#branch-previews) is an app of its own, named Needle & Dial (preview), with a copy of
its own, so it can be tried on a phone beside the site's. Once the branch is deleted the app goes on opening from its
copy: take it off the phone.

## iPhone and iPad

- Only the person can add it, from the Share menu: no page there can offer to. It's an app of its own to the phone, with
  settings of its own, so it starts with the presets the radio came with, not the ones saved in Safari.
- It keeps a copy from iOS 27 on, and needs a connection to open before that.
- Apple has fixed two faults that would have mattered: sound stopping as a home screen app went to the background
  ([198277](https://bugs.webkit.org/show_bug.cgi?id=198277), in iOS 15.4), and no sound when one was opened again
  ([295518](https://bugs.webkit.org/show_bug.cgi?id=295518), in 26.2). Two are open: the next recording not starting
  when one ends in the background ([261858](https://bugs.webkit.org/show_bug.cgi?id=261858)), which the radio is built to
  get around, as in Safari: it changes recordings before one ends, with its silent player still going
  ([docs/playback.md](playback.md#the-carrier)); and play on the lock screen not working some time after a pause
  ([243258](https://bugs.webkit.org/show_bug.cgi?id=243258)), where opening the app gets it going.

## Checking it

`node tools/test_app.js` checks the built site in Chrome, in under a minute: that it can be installed, the page that says
how and its button, what's said in the app and out of it, the pages over the radio and every way back from them, that the copy is
whole and only the app's, that nothing the radio plays or asks for while it plays goes through the worker or waits for
one that's asleep, that the app opens with the site down, slow or failing, that a new build comes whole or not at all, a
preview's app beside the site's, and the switch in `src/site.json`. CI runs it, and `ND_ONLY=pages` runs one part of it.

A real phone has the last word on the sound. Put a branch's preview on it, turn on the event log (How it works, The
app), and:

1. Play a station, lock the phone, and listen through a change of program and a station break.
2. Tune from the lock screen's buttons, pause there, and play again.
3. With a station playing, open About from the line under the presets, go on to Stations, and scroll. The sound should
   never stop. Then press Back, or swipe from the left edge on an iPhone: the radio should be there as it was.
4. Switch the phone to airplane mode and open the app: it should open, and say that the device is offline.

The log says how the copy is doing. `tools/check_log.js` reads the rest of the log, as for the page in a browser.

| The log says | What it means |
|---|---|
| `running as an app` | It was opened from its icon |
| `About, over the radio` | That page was opened, with the radio playing on under it |
| `the app has its copy of the site` | It had one already as it opened |
| `the app is taking a copy of the site`, then `the app has its new copy of the site` | The first copy, or a new build's, came whole |
| `the copy of the site didn’t come whole` | A file didn't come, or wasn't this build's. It tries again when the app next opens |
| `the app keeps no copy of the site here: …` | This browser has no static routes, or won't let the site keep anything |
