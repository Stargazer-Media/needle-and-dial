# The stations' weather

Twelve stations give the weather of their own city, on the same date in the year one of their shows comes from, as
WEMP's news and weather go by Art Bell's 1999 (the owner's calls of 27 Dec 2026, in place of the old idea of a live and local
station with the listener's own city). It starts on Monday 11 January 2027, with WEMP's and KOTW's news. This is how a
report gets from NOAA's records to the air. WEMP's and KOTW's own weather goes with their news ([news.md](news.md)), and
6925 has no city to give it for.

| Station | City | The weather of | Because of | Read by |
|---|---|---|---|---|
| Whodunit, WHOX | New York | 1954 | 21st Precinct, on the air that year | `am_adam` |
| Midnight, WGHO | New York | 1965 | Theater Five's year | `af_nicole` |
| Laugh Line, WHAH | New York | 1937 | one of Jack Benny's years | `af_heart` |
| The Gramophone, WGPN | New York | 1926 | its last records, new that year | `bf_isabella` |
| Story Hour, WPGE | New York | 1915 | P. G. Wodehouse, writing there | `bf_emma` |
| Nocturne, WNOT | New York | 1909 | Mahler, conducting there | `bm_george` |
| Rocket, KRCT | Los Angeles | 1954 | Space Patrol, on the air from there | `bm_daniel` |
| Prairie, KRIE | Los Angeles | 1954 | Gunsmoke, on the air from there | `am_michael` |
| Free Form, KFRF | Los Angeles | 2010 | Late Night Headphones, which came out then | `af_bella` |
| The Taper's Section, KTPA | Los Angeles | 2007 | the Derek Trucks Band at the Ford | `bf_lily` |
| Mission Control, KAPO | Houston | 1971 | Apollo 14 and 15 | `am_eric` |
| The Jukebox, WJBX | Camden | the year it plays that week | its records | `af_aoede` |

Ten of the twelve have a year that shares 2027's calendar (1909, 1915, 1926, 1937, 1954, 1965, 1971 and 2010), so a
report's weekday is the listener's too. 2007 and the Jukebox's years don't, and their reports name no weekday. The reasons
in full, and the picks that came close, are in the doc the owner approved, [A show and a year for each station's
weather](https://claude.ai/artifact/RuzYpzjk2nknYXhgWbbM5H).

## A station's copy

One file a station, `weather/KEY.md`: its city's records and its year at the top, then a report for each day, the day it
airs and the date it's about. `tools/weather/reports.py` gives the form in full:

```
# KRCT Los Angeles: the weather of 1954, when Space Patrol aired from there
record: USW00093134
hours: 999999-23174 -8
year: 1954

## 2027-01-11 = 1954-01-11
Los Angeles, planet Earth. Monday, January eleventh, nineteen fifty-four. ...
```

A report is one paragraph, 14 to 22 seconds as its announcer reads it and 25 at most, since the gaps between shows are
short. Two stations' have to be shorter still. Laugh Line's shows most often leave 18 seconds and Midnight's 21, so a
report a second too long misses 10 to 25 airings a week. Their files have a `most:` line, the longest a report of theirs
may run (17.5 and 20.5, each half a second inside its gap), and a reading that comes out longer is made again, up to 1.06
times as quick, as the news's are. A report has to:

- say its city, its date and its year, so nobody takes it for today's;
- give today, tonight and tomorrow, and the day after where there's room, as a forecast made that morning would. It airs
  all day, so it never says "now", or what it's like outside this minute;
- sound like its station: Whodunit's is a detective's, Rocket's a space patrol's, Mission Control's a flight
  controller's readout, and Nocturne's has a line about the music. That line goes last;
- write numbers as they're said, with words between any two of them ("nineteen twenty-six. This morning, nineteen
  degrees", since "nineteen twenty-six. Nineteen degrees" runs together on the ear), and nothing the voice might spell
  out.

It never says what nobody recorded: the stations whose year is before 1954 have no hourly record, so their reports say
nothing of the sky or the wind.

## The figures

    python3 tools/weather/facts.py 2027-03-01..2027-03-28 --only rocket

prints what NOAA has for a station's city on those dates: the day's high and low, its rain and snow, the night's low, and,
from 1954 on, the sky, the wind and what was falling through the day. Two of NOAA's records, both free of copyright and
both read from its open data: the daily one (GHCN-Daily) and the hourly one (the Integrated Surface Database). Once the
reports are written, `--save` keeps the figures for every one of them in `weather/facts.json`.

    python3 tools/weather/reports.py

then holds each report to them: every temperature, amount of rain or snow and wind it gives has to be one of the figures
for the day it says it of; a dry day has to be dry, and a wet one can't be called dry; the sky has to be what the hourly
record saw; and the city, the date, the year and the weekday have to be right. It also estimates how long each will run. CI
runs it too (`tools/test_weather.py`). What it can't judge is a comparison ("the warmest since November") or anything a
line says of the year itself, so whoever writes one checks it against the daily record or a source, and says so in the
pull request.

## Recording

The Record the weather workflow (`weather.yml`) runs on each push to a pull request that has reports in it. It checks the
copy, then records every report from three weeks back whose copy the `weather-audio` branch hasn't recorded as it stands,
a job a station, in the voice that reads the station's IDs (`tools/weather/record.py`, which reads as the news's
recordings are read, with their loudness and rate). A report whose copy hasn't changed keeps its recording, file and all.
By hand (Actions, Record the weather, Run workflow), it records every report of the stations asked for again.

There are far more reports than anyone will listen to, so two lists stand in for ears, and somebody reads both:

- **The words with two sounds** (`tools/weather/sounds.py`; the top of the file says how to run it). A word like "winds",
  "close", "read" or "used" is written one way and said two, and the voice picks by the part of speech it takes the word
  for, which a clipped sentence can get wrong: the first batch had "winds south at thirteen" rhyme with "finds", on five
  days of Mission Control's. This prints every such word, how it will be said and the words around it, and the names no
  dictionary has. It's quick, so it's worth reading before the push; the job prints it too.
- **What a speech recognizer heard**, in the same job as the recording (`tools/weather/listen.py`). It can't catch the
  first kind, since it writes both sounds the same, but it does catch a word swallowed or a name said wrong. The words it
  heard that aren't the report's are kept with it, and this lists them, the commonest first:

      python3 tools/weather/shelf.py get /tmp/weather
      python3 tools/weather/listen.py --off /tmp/weather

  It mishears too, so a difference is a place to listen, not a mistake by itself.

A word that comes out wrong is best written another way. A name, or a word a station needs every day, takes a `pron:` line
at the top of its station's file, in the phonemes [news.md](news.md#how-names-are-said) explains.

The recordings are on a branch of their own, `weather-audio` (`tools/weather/shelf.py`), as the news's are on theirs: the
days still to air and the last three weeks, with a file a station (`KEY.json`) that gives each report's text, its copy's
hash, its recording and where its voice ends. Each run replaces the branch with what it keeps, so it has no history.

## The owner's read, then the air

The owner hears the first day of a batch whole, and as many of the rest as he likes, on a review page: a ticket a report, in its
station's inks, with what NOAA recorded that day under its words. A mark stays with the recording it was made on. A day's
recordings go in one file, since an artifact holds 512 files at most, so a batch of any length is one page.

    python3 tools/weather/shelf.py get /tmp/weather
    python3 tools/review/build.py weather /tmp/weather /tmp/weather-review --preset batch --days 2027-01-11..2027-01-17

Once he's OK'd them:

    python3 tools/weather/approve.py --days 2027-01-11..2027-02-28

lists each day's reports in `catalog/weather.json` (a pull request, merged by the owner), each as `file|seconds|date`: the
recording, where its voice ends, and the date it's about. One goes in only as recorded from its copy as it stands. The
weekend job's snapshot of a week takes in the week's days, and the Sunday before them, whose evening it still is in
Los Angeles and Houston when the week opens in New York (`tools/ndlib.py weather_week`). The build fetches the files they name
from the `weather-audio` branch into `audio/news/`, checking each one's content against the digits in its name, or takes one
the branch has lost from the copy the site already serves (`tools/build.py news_audio`).

So a week's reports are in `catalog/weather.json` before the Saturday check that drafts the week. Where they air in a
station's hours: [schedule.md](schedule.md#every-station), **The weather**. To take one off:
[runbook.md](runbook.md#take-a-newscast-off-the-air).

## The next batch

The first covers 11 January to 28 February 2027, as WEMP's and KOTW's news does. For the next:

1. `facts.py` for the new days, and a report for each station and day at the end of each `weather/KEY.md`. The Jukebox's
   year goes on by one each Monday, and in a leap year the day after 28 February is the 29th, which the report for
   1 March leaves out.
2. `facts.py --save`, then `reports.py` until it finds nothing, and `sounds.py` for the words that would come out wrong.
3. A pull request with the copy, which records it. Then `listen.py --off`, and another push for any that need it.
4. The owner hears some of them and OKs them, `approve.py` puts them in the same pull request, and he merges it.
