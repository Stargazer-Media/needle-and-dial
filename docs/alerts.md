# Emergency alerts on 840

KOTW and WEMP give emergency alerts as American stations did in 1999, the year both of them keep (Matt's idea of 29 Dec
2026, and his call that day to start with these two): a test once a month, and five warnings the National Weather Service
gave for their towns that year, each on its own day. The first is KOTW's test on Wednesday 13 January 2027.

An alert breaks into whatever is on. The program goes silent and runs on under it, unheard, and when the alert is over it
comes back where it has got to, as on a live station. So no week's schedule, break or pin knows of the alerts, and a
listener who misses one has missed nothing of the program but what the alert covered.

The pirates (558, 87.9 and 6925) have none, since no pirate carries the government's alerts, and neither will a station
from outside the United States. A new American station gets them where they suit it ([below](#a-new-stations-alerts)), and
the others already on the dial may follow. How the system works, and what each of those would get, is in the assessment
Matt went by, [Emergency alerts on the American stations](https://claude.ai/artifact/L9iyAqVM7oKYq82eXuqPF8).

## What airs

| Station | Alert | Airs, Central time |
|---|---|---|
| KOTW | Monthly test | the second Wednesday of January, March, May, July, September and November, 10:18 AM |
| WEMP | Monthly test | the second Wednesday of February, April, June, August, October and December, 9:18 PM |
| WEMP | Flood warning, Bergen County, New Jersey | Mon 18 January 2027, 6:38 PM |
| KOTW | Tornado warning, Wapello County, Iowa | Thu 8 April 2027, 6:17 PM |
| KOTW | Severe thunderstorm warning, Wapello County, Iowa | Fri 4 June 2027, 2:01 PM |
| WEMP | Severe thunderstorm warning, Brooklyn and Queens | Fri 27 August 2027, 12:16 AM |
| WEMP | Flood warning, New York City and its suburbs (Floyd) | Thu 16 September 2027, 7:20 PM |

2027 has 1999's calendar, so each warning is on its own weekday too. Four of the five air a minute after the Weather
Service issued them. Floyd's came while 840 was KOTW's, so WEMP repeats it that evening, while it still stood. The tests
take turns by the rule of the time (47 CFR 11.61): by day in odd months, which are KOTW's hours on 840, and by night in even
ones, which are WEMP's. Their days and minutes are the radio's own.

There are no alerts for the whole country. None was ever given for a real emergency in those years, and a made-up one
could frighten somebody.

## A new station's alerts

Every new American station but a pirate gets alerts like these, if they're appropriate to it. That's a standing order (Matt,
29 December 2026), so they're planned with the station, and nobody has to ask for them. Which ones goes by the year the
station keeps, the one its weather goes by ([weather.md](weather.md)):

| Its year | The system then | What it gets |
|---|---|---|
| 1997 on | Emergency Alert System | a test once a month, and the real warnings its own town had that year, each on its date |
| 1963 to 1996 | Emergency Broadcast System | the weekly "This is only a test", and real warnings if the Weather Service's own text can be had: the Mesonet's go back to 1986 |
| 1951 to 1963 | CONELRAD | at most a short announcement of where to tune in an attack, since it wasn't meant for storms |
| before 1951 | none | nothing |

Whatever the year, no real tones, nothing for the whole country, and Matt hears each one before it airs. If it isn't plain
that they suit a station, he decides.

KOTW and WEMP both keep 1999, and the code takes that for granted. A station of another year needs its own year and system in
`tools/alerts.py` (`KEYS`, and the rules for a title and a day) and its test, in what the card says (`alertWords` in
`src/page/07-alerts.js`, and the bulletin's link in `16-rendering.js`), in About and Credits (`tools/site_pages.py`), and in
the terms, which name the two stations as well.

## The real tones are never played

A real alert opens with bursts of data and a buzz of 853 and 960 Hz, and the FCC allows neither on the air outside a real
emergency or a real test, nor a recording of them, nor an imitation (47 CFR 11.45). Whether that reaches a station on the
internet isn't settled, and the radio keeps to it either way: the sounds are there to make people act, and receivers listen
for them. In their place are a teletype's bulletin bells, which the FCC says are fine, as sirens and klaxons are (DA 19-758,
and FCC 19-88, paragraph 32). The words of a test may be said.

The recorder measures every alert it makes for both of the real tones and stops if one has more of them than speech and
bells do (`tones` in `tools/alerts.py`).

## A station's copy

One file a station, `alerts/kotw.md` and `alerts/wemp.md`:

```
## 1999-04-08
airs: 2027-04-08 18:17
title: Tornado warning of 1999, Wapello County, Iowa
link: https://mesonet.agron.iastate.edu/wx/afos/...

bells
announcer: We interrupt this program. This is KOTW, Ottumwa. It's Thursday, April eighth, nineteen ninety-nine, and ...
computer: The National Weather Service in Des Moines has issued a tornado warning for southeastern Wapello County, ...
bells 2
announcer: That was the National Weather Service's tornado warning of April eighth, nineteen ninety-nine. ...
```

- `airs` is Central time, several with commas between, or `none`.
- The announcer is the station's own, and gives the station, the day and the year before a warning, and whose it was and the
  day again after it. The title has the year too. Nobody should take one for today's.
- The computer's voice reads the Weather Service's own words, shortened to under a minute, as machines read them on the
  Service's own radio from 1997. It's espeak-ng's, and `say:` lines at the top of the file give it the names it gets wrong.
- `link` is the bulletin itself, at the Iowa Environmental Mesonet, and the radio's card links to it.
- `Sources:` says what the copy was checked against. Nothing reads it but people.

`python3 tools/alerts.py` checks both files.

## Recording them

Pushing a change to the copy, on any branch but `main`, records whatever isn't recorded as its copy now stands (Record the
emergency alerts, `alerts.yml`): the announcers in their Kokoro voices, then the whole mixed, levelled, measured for the real
tones, and heard against its copy by a speech recognizer. The recordings and their `manifest.json` are committed to
`audio/alerts/` on the same branch a few minutes later. The commit starts no checks of its own, so push once more, or run CI
by hand, before merging. To record one again with its copy unchanged, run the workflow by hand with its name.

Matt hears each new one before its pull request is merged. In the manifest, `off` is what the recognizer heard otherwise than
it's written, for a person to go through: most are spellings.

## On the page

The build puts the alerts near its own date on the page, from 8 days before to 120 after, and only those whose recording is
of their copy as it stands, and is the file that was measured (`on_air`). The build's log names any it leaves out.

The page plays an alert as it plays the [soft legal ID](playback.md#the-soft-legal-id), by the same code, with the program at
nothing in place of 10 dB down (`src/page/07-alerts.js`, `07-soft-id.js`). It's fetched in the minute before. One that isn't
there in time joins when it comes, and if it never does, the program is never silenced. Tuned in partway, an alert is joined
where it has got to. While it's on, the card, the browser's tab, the phone's lock screen, a screen reader and a problem report
say what it is and its year, and that it's not a warning for today. The Radio Log doesn't list alerts, as no station's
listings did.

In a debug log it's a line, `alert: KOTW “Monthly test”, in 7.9 s, the program silent under it`, and `tools/check_log.js`
reports on them.

## Keeping one off the air

If something like it is really happening, in Iowa, New York or anywhere else in the news, an old warning is the last thing to
play. Change its `airs` line to `none` in `alerts/kotw.md` or `alerts/wemp.md` and merge that: the page has no more of it once
the site is published. For a single test, take its date out of the line. Neither needs a new recording.

## What the checks hold

`tools/test_alerts.py`: the copy's rules; that each alert falls while its own station has 840, clear of the top of the hour
and its legal ID; that each has its recording, without the real tones; and what the build puts on the page.
`tools/test_playback.js`: an alert over a record, through Web Audio and as an iPhone plays it, from its first word to its
last, tuned in to partway, and with a recording that won't load.
