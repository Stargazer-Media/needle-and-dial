# Workflows and the token

## The token

- Every workflow's token can only read by default. In each, the jobs that touch outside input (the Archive, the
  Library of Congress, ffmpeg on their files, packages from PyPI) run with that read-only token and no stored
  credentials, and upload what they make.
- One small last job writes it to the repository, usually through `.github/workflows/save-results.yml`, which commits
  only the files the workflow names, after checking that its JSON parses.
- Actions are pinned to commit hashes (the release each one follows is noted beside it), and the Python packages CI and
  the voice, jingle-bed, Mission Control and listening jobs install come from lock files in `requirements/`, every file
  pinned by hash. To change those, edit the `.in` file and push it: the Lock the Python packages workflow compiles the
  `.txt` locks on a runner, checks that each installs, and commits them to that branch.
- A ruleset on `main` (Settings, Rules, Rulesets) blocks force pushes and deletion. Another keeps the `news-audio` branch,
  which holds the newscasts' recordings, from being deleted.

## Pull requests from forks

The code is open source, so a pull request can come from anyone, with changes to the workflows themselves in it.

- None of its runs starts until the owner approves it (Settings, Actions, General, "Require approval for all external
  contributors", since 24 Dec 2026). Look at what it changes in `.github/` and `tools/` before approving.
- A run that starts has a token that can only read, and finds no stored secrets. The repository has one, the key that puts
  the listener count's program at Cloudflare ([listeners.md](listeners.md)), and GitHub gives it to no fork's run.
- It gets no preview and records no news or weather, and its runs share no group with this repository's, so they can't
  cancel a preview or a recording that's waiting (`preview.yml`, `news.yml`, `weather.yml`).
- Keep it so in a new workflow: a job that writes, or a group that runs share, first checks that a pull request's branch is
  this repository's own (`github.event.pull_request.head.repo.full_name == github.repository`), and none starts on
  `pull_request_target`, which hands a stranger's pull request a token that writes.
- In the fork itself, CI checks a push to `main` but doesn't publish it, or the fork's site would call itself
  needleanddial.com (`ci.yml`, publish).

## CI

CI (`.github/workflows/ci.yml`) runs every check there is (`tools/ci.js`) on each push to `main` and each pull request.
Since 29 December 2026 it does so in two jobs side by side (audit O20): `checks` has all but the nine that need Chrome, and
`chrome` has those. On `main` a third, `publish`, follows once both have passed. In one job a change took 25 minutes to
reach the air.

- **Its time is watched.** Each check's usual time is in `tools/ci-seconds.json`. A check that takes much longer says so on
  the run's page, and so does one with no time there.
- **So is the page's weight** (audit P10): what the page is, compressed, and what a station needs before it plays, against
  a budget in `tools/page-budget.json` (`tools/page_weight.py`). Raise either number when what it's for is wanted.
- **The repository's size** is checked too (`tools/test_repo.py`). The jobs that save what they made to `main` start no CI,
  so they look for themselves: one whose results would take the files over a limit saves nothing and says so
  (`save-results.yml`; audit P9). On `main` being over a limit is only a warning, because a takedown can't wait for it.

## Dependabot's pull requests

Every Tuesday Dependabot looks for newer releases of what the checks and the workflows use, and opens one pull request for
each kind: the npm packages, the actions and the Python packages (`.github/dependabot.yml`). None merges itself: Monday's
code audit lists those that are open and asks the owner.

The Python one changes only a `requirements/*.in` file. Lock the Python packages then compiles the locks and commits them
to its branch, and starts CI there by hand, because a commit made with a workflow's token starts none (audit D6).

## Jobs started by hand

The one-off jobs start only by hand: Actions, the workflow, then Run workflow, choosing the branch it should commit
to. They are each station's survey and details, the measuring (one workflow for every library, Measure a library:
audit M4), the voices, the jingle beds, the news (Record the news, `news.yml`: `docs/news.md`), the stations' weather (Record the weather, `weather.yml`: `docs/weather.md`), the emergency alerts (Record the emergency alerts, `alerts.yml`: `docs/alerts.md`), the browser self-test, the call-sign check between its monthly runs, and
Compare readings (`compare-readings.yml`), which measures the Christmas programming's stories and poems read more
than once and names the cleanest reading of each to keep (`research/christmas/readings.py`); like the licences'
workflow and the alerts', it also runs on a branch that changes its script. A
push to a branch named after one no longer starts it, so a stale branch can't set off a whole measuring run (audit
O4).

The measuring also starts by itself every Tuesday at 08:53 UTC, on `main`, for the recordings 87.9, 558, 94.5 and 1562 play in
the next three weeks: some 600 hours of sound a week, which is more than Saturday's Archive check has time to measure. A
Tuesday that GitHub skips loses nothing, because each run takes whatever of the three weeks is still to measure.

## The machines that listening and measuring may hold

GitHub runs 60 jobs at a time for the organization Stargazer Media, for all its repositories and their branches
together, and at most five of those on Macs. (It ran 20 for the owner's own account, where this repository was until 29
December 2026.) Listening to a library, or measuring it, can use as many machines as it's given, for hours. On the night
of 27 December such runs held 16 or more of the 20 for ten hours, and merges, previews and publishes waited behind them,
one preview for an hour and a half. So they have a limit, whatever branches they're on: 32 machines at once, which
leaves 28 for everything else, the organization's other repositories among it.

- **Lanes.** Each part of a survey, share of a measuring run or station's weather takes a lane: a concurrency group, in
  which GitHub runs one job at a time. There are as many lanes as machines they may hold. Most are for any run
  (`listening-1` on, 24 of them). The rest are for short runs alone (`listening-short-1` on, eight of them), because one
  would wait hours in line behind a long run's job. A short run is one of four jobs or fewer, or one that says it is:
  the measuring, the weather and 840's week. A run's first job deals the rest out to the lanes with the fewest in line
  (`tools/lanes.py`), and each job's name says which lane it has.
- **Waiting is normal.** A job that waits for its lane says so on its page ("This job is waiting on ... to complete before
  running"), and a run whose jobs all wait says "Waiting". Nothing cancels them: up to 100 wait in a line, and go in
  order. A run in more parts than there are lanes isn't done sooner, because the rest of them only wait.
- **To change the limit**, change `LONG` and `SHORT` at the top of `tools/lanes.py`, and nothing else. Leave some of the
  60 free, and go up in steps, since each of these machines downloads from the Internet Archive all the while. A branch
  goes by its own copy of the file, and one from before 28 December 2026 has no limit at all, so bring `main` into it
  before its next run.
- **A new workflow** whose matrix is worked out by the run itself, and so can be any size, needs a lane for each job, as
  `measure.yml` has. CI fails without it (`tools/test_lanes.py`). A small matrix that's written out in its workflow needs
  none.

## A post's day in the RSS feed

The Updates page shows each post by itself from 12:01 AM Eastern on its day ([when](adding-a-station.md#say-its-new)),
however long ago the site was built. Its RSS feed can't: it's a file (`feed.xml`, from `tools/feed.py`), which has a post
once the site is published after that.

Post to the feed (`.github/workflows/feed.yml`) sees to it. Every three hours it compares `src/updates.json` with the live
feed (`python3 tools/feed.py due`), and if a post is due it starts CI on `main`, unless CI has begun there since the post
went live. Nearly always nothing is due and it's done in seconds, and on a day with a merge the merge has published the
post. GitHub starts timed runs hours late, so one that comes in the five and a half hours before a post goes live waits
for it, and the post is in the feed about 20 minutes after it's on the page. When none comes then, the next puts it there,
some hours later. To have it sooner: Actions, Post to the feed, Run workflow, in the hours before the post or any time
after.

## The count of who wrote what

Who wrote what (`.github/workflows/credits.yml`) counts every night, at 08:23 UTC, how much of the project each Claude
model has written and how much people have ([credits/README.md](../credits/README.md)), and commits `credits/share.csv`
and `credits/parts.csv` to `main` if they've changed. The site doesn't use them, and the commit starts no other run. A
night that GitHub skips loses nothing, because the next run counts every day that's missing. To have it sooner: Actions,
Who wrote what, Run workflow. It also runs on a pull request that changes the count, and saves nothing there. The third
table, `credits/threads.csv`, is kept by hand, and CI checks that the count can read it (`tools/test_credits.py`).

## Checks in other browsers

CI runs the playback checks in Chrome on every push. Two more workflows run them every night at 09:17 UTC, on a pull
request that changes the checks, and from the Actions tab (audit T4): Playback in Firefox (`playback-firefox.yml`), on
Linux, and Playback on a Mac (`playback-mac.yml`), in WebKit, Safari's engine. WebKit on Linux isn't run: it plays through
GStreamer, which Safari never does. A check that can't pass in an engine is listed in `tools/test_playback.js` (`KNOWN`),
with why; it runs and prints what it found, but doesn't fail the run. Both try the pop-ups that say what's new
(`tools/test_popups.js`) too, which are laid out by each browser's own rules. The Self-test in other browsers workflow,
started by hand, measures the audio chain in Firefox and WebKit on both.

GitHub's Macs are slow, and sometimes it has none to give (audit T18, 29 Dec 2026). So the checks wait 15 seconds for the
page to open there, where Chrome gets 8, and when a job ended because no Mac came, Another Mac for the playback checks
(`playback-mac-again.yml`) starts it again, up to three times. What's still red is the page, or a check. To see how a check
does on a slow machine without one, `ND_SLOW=<milliseconds>` holds each page back that long.

Playback through the week (`.github/workflows/playback-sweep.yml`, audit T12, 14 Dec 2026) runs the same checks in
Chrome at four moments of the week ahead, every night at 07:47 UTC, on a pull request that changes the checks, and from
the Actions tab: 25 minutes before the next week's turn (`ND_DAYS=turn`), and 1.3, 3.1 and 4.9 days on (`ND_DAYS`).
Some checks meet what the schedule plays when they run, such as the break that opens a week, a break the week gave a
promo or the Gramophone's Christmas records, and CI runs them only at the moment it runs: on 13 and 14 Dec 2026 seven
checks failed that way at certain hours, and a run on main that lands there doesn't publish. A failure here shows such a
fault a day or more before CI meets it. The job's log names the moment its checks ran at ("the checks' clock"); to run
them there again by hand, give `ND_DAYS` the days from now to that moment.

## The weeks ahead, rehearsed

Most checks go by the date: they build the week the clock is in, and draft the next. So a fault in a week still to come lies
unseen until the clock reaches it, and then main's checks fail and nothing publishes, a takedown neither. In nine days of
December 2026 five such faults were found, each by someone trying the coming Mondays by hand.

Rehearse the weeks ahead (`.github/workflows/rehearse.yml`, audit T17) does it every night at 08:27 UTC, for the ten weeks
to come, and on a pull request that changes it. In a scratch copy, `tools/rehearse.py` drafts each week with the clock at 2
PM Central on the Saturday before, as the weekend job will, and checks the draft as that job does. Then it checks it again
at noon Eastern on its Monday, as main's next run will. It holds nothing back.

When a week fails, an issue labelled `rehearsal` says which day it would bite, with what each check said. The issue is kept
up to date every night, with a comment, which emails you, only when that day changes, and it closes once all ten weeks pass
(`tools/watch_issue.sh`). To try a week by hand, give any tool the clock: `ND_NOW=2027-01-25T17:00Z python3 tools/build.py
--preview`, then a check with the same `ND_NOW`.

What the rehearsal can't see is a week that passes with too little in it, because nobody has laid it out or read it yet.
That's counted every Saturday ([weekly.md](weekly.md#whats-made-by-hand-and-how-many-weeks-are-left)).

## Branch previews

A branch can be heard on the site before it's merged, at `preview/<branch>/` beside the live page (audit O2):

- Give its pull request the label `preview`. The Preview a branch workflow (`.github/workflows/preview.yml`) builds the
  branch and publishes it, and comments the link on the pull request; each push to the branch updates it while the
  label stays. For a branch without a pull request: Actions, Preview a branch, Run workflow, on the branch.
- The preview is the branch's own page, with a line at its foot saying it's a preview (`tools/build.py --branch`), its
  debug copy, the levels preview and the next-station page. Search engines are asked to leave it out, and it never
  loads the live site's newer builds.
- CI's publish replaces the site whole each time, all but the previews of branches still on GitHub with something `main`
  hasn't got, which `tools/pages.py` carries over. So a preview lasts until its branch is merged or deleted: a merged
  branch that stayed on GitHub used to keep its preview, an old copy of the site that no takedown reached (audit C11). Each
  preview carries its own copy of the page's recordings, about 40 MB, so the publish says how big the site is, its
  previews apart, and warns past 500 MB, half GitHub's limit for a site (`tools/pages.py size`; audit P6): delete the
  branches whose previews are done with.
- A preview goes up in line with `main`'s publishes, one at a time. GitHub Pages drops a deployment that hasn't finished
  when a newer push comes, and a preview's push could stop the site's own that way (audit O19).
- A preview is on the live site's address, so in a browser it shares the live page's saved settings: one that saves
  them differently can reset them.
- It can be put on a phone as an app of its own, beside the site's ([docs/app.md](app.md#branch-previews)).
- Its build job reads; the one that writes touches only `preview/<branch>/` on `gh-pages` and the pull request's
  comment. Pull requests from forks get no preview.
