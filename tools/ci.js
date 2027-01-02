// SPDX-License-Identifier: MPL-2.0
// Everything CI runs, in CI's order (audit T7), so a pass here is a pass there. npm run ci runs the whole list. CI runs
// it in two jobs side by side (audit O20): npm test is the list without the ten checks that need Chrome (the report
// form, the visit counter, the listener count, the ratings book's page, the error reports, the app, the controls, the pop-ups,
// the playback checks and Gate C), and npm run test:chrome the build and those ten. Before any of them: npm ci, and Ruff
// (tools/lint.js says how).
//
//   npm run ci                         (node tools/ci.js)
//   npm test                           (node tools/ci.js --quick)
//   npm run test:chrome                (node tools/ci.js --chrome)
//   node tools/ci.js --from Playback   starts at the first check whose name holds those words
//
// It stops at the first check that fails, as CI's steps did; a check marked bg runs beside the others and is joined
// before the first that needs Chrome. In GitHub Actions each check is a group in the log and
// a failure is an annotation. On the weekly Archive check's run (workflow_dispatch) the catalog builders' check
// only warns, as before: a file measured for the first time, or again, can change what the 6925 and Jukebox
// builders make, and the publish shouldn't wait for that. Rebuild and commit. On those runs and on a push to main five
// others only warn too, each with why beside it. A run started by hand on another branch holds to everything, as a pull
// request's does: Dependabot's gets one so (.github/workflows/pip-lock.yml).
const { spawn, spawnSync } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');

const CHECKS = [
  ['Build', 'python3 tools/build.py --preview'],
  ['Schedule checks', 'node tools/test_engine.js'],
  ["The stations' weather in their weeks: once an hour where there's room, moving nothing", 'node tools/test_weather.js'],
  ["The night station's program clocks", 'node tools/test_talk.js'],
  ["A stretch of a recording, loaded by its bytes", 'node tools/test_bytes.js'],
  ["Ottumwa's sunrise and sunset: who has 840", 'node tools/test_sun.js'],
  ["WEMP's weeknights: Art Bell's show of the same date", 'python3 tools/test_wemp_draft.py'],
  ["WEMP's weekdays: each matched to a day of its show", 'python3 tools/test_wemp_weekdays.py'],
  ["WEMP's weekends: Heather Wade, the replays, RM World Travel and Sunday's Limbaugh", 'python3 tools/test_wemp_weekends.py'],
  ["A show on its own points: Limbaugh's segments between his stings", 'python3 tools/test_wemp_points.py'],
  ["WEMP's week, drafted from what aired before it", 'python3 tools/test_wemp_week.py'],
  ["KOTW's week: its hours laid out, and whole weeks drafted and played", 'python3 tools/test_kotw_week.py'],
  ['A pinned week keeps its schedules: the week on the air, and next week once drafted', 'node tools/test_pins.js'],
  ["Christmas and New Year's schedule", 'node tools/test_holiday.js'],
  ["Easter's schedule", 'node tools/test_easter.js'],
  ['Program blocks: prime time, weekend marathons and Story Hour\'s evenings', 'python3 tools/test_blocks.py', { bg: true }],
  ['Promos: when each line may air, and its recordings', 'python3 tools/test_promos.py'],
  ["The announcers' and newscasts' scripts keep their rules", 'python3 tools/voices/package.py --check'],
  ['Archive check logic', 'node tools/test_archive_check.js'],
  ['Snapshot tool', 'python3 tools/test_snapshot.py'],
  // On main a failure here only warns: a publish, a takedown's say, never waits for next week's fault, nor does the
  // publish the weekend job starts by hand for a week it has just checked and saved (audits O17 and O15, 21 Dec 2026).
  // A pull request fails on it, and the weekend job won't commit a draft that fails it.
  ['Next week, drafted as the weekend job will draft it: its schedule checks', 'python3 tools/test_next_week.py',
    { warnOnly: ['push', 'workflow_dispatch'], why: "next week's draft fails its checks: fix it before the weekend job drafts it, which won't commit a draft that fails" }],
  ["The catalog builders' slur screens fail closed", 'python3 tools/test_screens.py'],
  ['No e-mail address in the repository', 'python3 tools/test_privacy.py'],
  ['The repository stays small', 'python3 tools/test_repo.py',
    { warnOnly: ['push', 'workflow_dispatch'], why: 'the files are over one of the limits in tools/test_repo.py; the site is whole, so the publish goes on, but every pull request fails until something moves out or the limit does' }],
  ['Licenses and credits for the cards', 'python3 tools/test_rights.py'],
  ['The pages beside the radio, their links and their policies', 'python3 tools/test_site_pages.py'],
  ["The RSS feed: the Updates page's posts, each from its day", 'python3 tools/test_feed.py'],
  ['Every new station and major feature has its post and its pop-up', 'python3 tools/test_updates.py',
    { warnOnly: ['push', 'workflow_dispatch'], why: 'a new station or a major feature has no post on Updates, or no pop-up (docs/adding-a-station.md, "Say it\'s new"); the site is whole without one, so the publish goes on' }],
  ["Dates have the month first: the pages, every station's titles, and what the radio says of them", 'node tools/test_dates.js',
    { warnOnly: ['push', 'workflow_dispatch'], why: 'a date somewhere has the day before its month, or breaks across two lines; the site is whole, so the publish goes on' }],
  ['The Archive requests the station scripts make', 'python3 tools/test_archive_lib.py'],
  ["What the build writes into the page's scripts", 'python3 tools/test_page_data.py'],
  ["The page's weight: what a listener downloads before anything plays", 'python3 tools/page_weight.py'],
  ['The review pages build', 'python3 tools/test_review.py'],
  ['The voice model is pinned', 'python3 tools/test_voice_model.py'],
  ['The news: its copy, its time in the break, where its recordings are kept and what goes on the air', 'python3 tools/test_news.py'],
  ["The stations' weather: its copy against NOAA's figures, its recordings and what goes on the air", 'python3 tools/test_weather.py'],
  ['The emergency alerts: their copy, their recordings with no real alert tone in them, and when they air', 'python3 tools/test_alerts.py'],
  ["The catalog builders make what is committed, and 6925's rules hold", 'python3 tools/test_builders.py', { warnOnly: 'workflow_dispatch' }],
  ['The live-site check', 'python3 tools/test_site_check.py'],
  ["The weeks ahead: the nightly rehearsal, and how many are left of what's made by hand", 'python3 tools/test_ahead.py'],
  ["The radio's error reports, read and written up", 'python3 tools/test_faults.py'],
  ['Branch previews', 'python3 tools/test_pages.py'],
  ['The machines that listening and measuring may hold', 'python3 tools/test_lanes.py'],
  ["Who wrote what: the count's rules, and the threads' table", 'python3 tools/test_credits.py',
    { warnOnly: ['push', 'workflow_dispatch'], why: "the count of who wrote what needs a look (credits/README.md); the site doesn't use it, so the publish goes on" }],
  ['Log checker', 'node tools/test_check_log.js'],
  ['Levels rules', 'node tools/test_levels.js'],
  ['Lint: ESLint and Ruff', 'node tools/lint.js'],
  ['Report form', 'node tools/test_report_form.js', { chrome: true }],
  ['The visit counter: once a visit, on the live site alone, and never in the radio\'s way', 'node tools/test_count.js', { chrome: true }],
  ['The listener count: what a radio tells it, what the ticket says, and the radio without it', 'node tools/test_listeners.js', { chrome: true }],
  ["The ratings book's page: shut without its key, and its figures by day, by week and by station", 'node tools/test_ratings.js', { chrome: true }],
  ["The radio's error reports: what it tells of a failure, when, and nothing of whose it is", 'node tools/test_faults.js', { chrome: true }],
  ['The site as an app: put on a device, opened offline, kept up to date', 'node tools/test_app.js', { chrome: true }],
  ['The radio in the hand: its controls, the ways around the site and the first screen\'s fit', 'node tools/test_controls.js', { chrome: true }],
  ["The pop-ups that say what's new: once each, on a page that's open too, and never again once closed", 'node tools/test_popups.js', { chrome: true }],
  ['Playback checks', 'node tools/test_playback.js', { chrome: true }],
  ['Keyboard and screen-reader checks (Gate C)', 'node tools/gate_c.js', { chrome: true }],
];

const argv = process.argv.slice(2), quick = argv.includes('--quick'), chrome = argv.includes('--chrome');
const from = argv.includes('--from') ? (argv[argv.indexOf('--from') + 1] || '').toLowerCase() : '';
const GHA = process.env.GITHUB_ACTIONS === 'true';
if (process.env.GITHUB_EVENT_NAME === 'workflow_dispatch' && process.env.GITHUB_REF !== 'refs/heads/main') process.env.GITHUB_EVENT_NAME = 'pull_request'; // for the checks too
const event = process.env.GITHUB_EVENT_NAME || '';
let list = CHECKS.filter(([name, , o = {}]) => (quick ? !o.chrome : !chrome || o.chrome || name === 'Build'));
if (from) {
  const i = list.findIndex(([name]) => name.toLowerCase().includes(from));
  if (i < 0) { console.error(`no check's name holds "${from}"`); process.exit(2); }
  list = list.slice(i);
}

// A check marked bg (the program blocks', four to five minutes) starts at once, in the background, beside the checks
// that come before the first that needs Chrome, each on a core of its own; it is joined there, so the playback checks,
// which keep real time, have the runner to themselves (audit O9, 8 Dec 2026: about four minutes of CI's run back).
const ROOT = path.join(__dirname, '..'), nap = (ms) => Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms);
const done = [];
const bg = list.filter(([, , o = {}]) => o.bg).map(([name, cmd, o]) => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'ci-bg-')), out = path.join(dir, 'out.txt'), code = path.join(dir, 'code.txt');
  const fd = fs.openSync(out, 'w'), sh = `${cmd}; echo $? > ${JSON.stringify(code)}`;
  const p = spawn(sh, { cwd: ROOT, shell: true, stdio: ['ignore', fd, fd], detached: true });
  p.unref();
  return { name, cmd, o, out, code, pid: p.pid, t0: Date.now() };
});
const join = (job) => {
  while (!fs.existsSync(job.code) || !fs.readFileSync(job.code, 'utf8').trim()) nap(500);
  const secs = Math.round((Date.now() - job.t0) / 1000), ok = fs.readFileSync(job.code, 'utf8').trim() === '0';
  console.log(GHA ? `::group::${job.name} (in the background)` : `\n=== ${job.name}, in the background: ${job.cmd}`);
  process.stdout.write(fs.readFileSync(job.out, 'utf8'));
  if (GHA) console.log('::endgroup::');
  if (!ok && GHA) console.log(`::error title=${job.name}::${job.name} failed (${job.cmd})`);
  return [ok ? 'pass' : 'FAIL', job.name, secs];
};
const joinAll = () => { for (const job of bg.splice(0)) { done.push(join(job)); if (done[done.length - 1][0] === 'FAIL') return false; } return true; };
for (const [name, cmd, o = {}] of list) {
  if (o.bg) continue;
  if (o.chrome && !joinAll()) break;
  console.log(GHA ? `::group::${name}` : `\n=== ${name}: ${cmd}`);
  const t0 = Date.now(), r = spawnSync(cmd, { cwd: path.join(__dirname, '..'), shell: true, stdio: 'inherit' });
  const secs = Math.round((Date.now() - t0) / 1000), ok = r.status === 0 && !r.error;
  if (GHA) console.log('::endgroup::');
  if (ok) { done.push(['pass', name, secs]); continue; }
  if ([].concat(o.warnOnly || []).includes(event)) {
    console.log(GHA ? `::warning title=${name}::${o.why || `failed on this ${event} run, which doesn't hold back the publish: rebuild and commit`}` : `${name}: failed, a warning only on a ${event} run`);
    done.push(['warn', name, secs]);
    continue;
  }
  if (GHA) console.log(`::error title=${name}::${name} failed (${cmd})`);
  done.push(['FAIL', name, secs]);
  break;
}

if (!done.some(([s]) => s === 'FAIL')) joinAll();
for (const job of bg) try { process.kill(-job.pid); } catch (e) { /* done already */ } // stopped at a failure: no orphans
// Each check's seconds beside what it usually takes (tools/ci-seconds.json), so a pull request that makes one much
// slower says so in its run (audit O9), as does one that brings a check with no time in the file (audit M10: seven came
// without). Update the file when the growth is wanted.
const USUAL = JSON.parse(fs.readFileSync(path.join(__dirname, 'ci-seconds.json'), 'utf8')).checks;
const slow = done.filter(([s, name, secs]) => s === 'pass' && secs > Math.max(1.5 * USUAL[name], USUAL[name] + 30));
for (const [, name, secs] of slow) console.log(GHA ? `::warning title=${name}::took ${secs} s, where it usually takes ${USUAL[name]} s (tools/ci-seconds.json)` : `${name}: ${secs} s, usually ${USUAL[name]} s`);
for (const [, name, secs] of done.filter(([, n]) => !(n in USUAL))) console.log(GHA ? `::warning title=${name}::took ${secs} s and has no usual time: add it to tools/ci-seconds.json` : `${name}: ${secs} s, with no usual time in tools/ci-seconds.json`);
const failed = done.some(([s]) => s === 'FAIL'), warned = done.filter(([s]) => s === 'warn').length;
console.log('\n' + done.map(([s, name, secs]) => `${s.padEnd(4)}  ${name}  (${secs} s${USUAL[name] ? `, usually ${USUAL[name]}` : ''})`).join('\n'));
const left = list.length - done.length;
console.log(failed ? `stopped at a failure${left ? `; ${left} not run` : ''}` : `all ${done.length} passed${warned ? `, ${warned} with a warning only` : ''}${quick ? ' (without the ten that need Chrome: npm run test:chrome)' : chrome ? ' (the build and the ten that need Chrome; npm test has the rest)' : ''}`);
process.exitCode = failed ? 1 : 0;
