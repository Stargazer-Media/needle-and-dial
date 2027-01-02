// SPDX-License-Identifier: MPL-2.0
// Tests the rules that turn loudness measurements into catalog/levels.json (tools/levels.js).
//   node tools/test_levels.js
const { derive, gainFor, programs, review } = require('./levels.js');
let fail = 0;
const eq = (got, want, what) => { if (JSON.stringify(got) !== JSON.stringify(want)) { fail++; console.log(`FAIL ${what}: got ${JSON.stringify(got)}, expected ${JSON.stringify(want)}`); } };

// Gain toward -20 LUFS: down without limit; up while the true peak stays under -1 dBTP, plus 6 dB the
// limiter takes (none with limit 0).
eq(gainFor(-30, -15), 10, 'a quiet file with headroom comes up all the way');
eq(gainFor(-30, -5, 0), 4, 'without the limiter, a quiet file comes up only as far as its peak allows');
eq(gainFor(-30, -5), 10, 'with it, 6 dB further');
eq(gainFor(-40, -5), 10, 'but no further than 6 dB past the headroom');
eq(gainFor(-30, 0, 0), 0, 'without the limiter, a quiet file already peaking at full scale stays put');
eq(gainFor(-12, 2), -8, 'a loud file goes down all the way');
eq(gainFor(null, -3), 0, 'no loudness, no gain');
eq(gainFor(-75, -40), 0, 'silence, no gain');

// Trims: silence below -50 dBFS, keeping 0.3 s at each end.
const m = { id: 'i', f: 'a.mp3', d: 100, dur: 100, lead_silent: 2, tail_silent: 3, I: -25, TP: -10, gap_silent: 0 };
eq(derive(m), [5, 1.7, 97.3], 'a single file: its own gain, both ends trimmed');
eq(derive(Object.assign({}, m, { I: -30, TP: -5 })), [10, 1.7, 97.3, 4], 'a gain that needs the limiter carries the gain without it');
eq(derive(Object.assign({}, m, { lead_silent: 0.2, tail_silent: 0 })), [5, 0, 100], 'less than 0.3 s of silence: nothing cut');
eq(derive(Object.assign({}, m, { I: -46.1, TP: -15.3, prog: -21.3 })), [-2.5, 1.7, 97.3], 'a file whose format changes partway, metered over its last stretch alone: its gain by the level of all of it, not 20 dB up');
eq(derive(Object.assign({}, m, { I: -30, TP: -20, prog: -26 })), [10, 1.7, 97.3], 'a loudness a little under the middle level: its own');
// Hiss before or after a show, louder than silence but far under the show: cut from an old radio show if it goes on for 50 seconds.
const long = Object.assign({}, m, { dur: 1860, tail_silent: 83.2, tail_quiet: 431.6 });
eq(derive(Object.assign({ pool: 'midnight' }, long)), [5, 1.7, 1428.7], 'six minutes of hiss after an old radio show: it ends where its sound does');
eq(derive(Object.assign({ pool: 'midnight' }, long, { tail_quiet: 83.2, lead_quiet: 60.2 })), [5, 59.9, 1777.1], 'a minute of it before one: it starts where its sound does');
eq(derive(Object.assign({ pool: 'midnight' }, long, { tail_quiet: 130 })), [5, 1.7, 1777.1], 'a quieter 47 seconds at its end stays');
eq(derive(Object.assign({ pool: 'nocturne' }, long)), [5, 1.7, 1777.1], 'and so does a long soft ending in music');
// A program in parts: its gain for every part, trimmed only at its very start and end.
eq(derive(m, { gain: -2, gain0: -2, first: true, last: false }), [-2, 1.7, 100], 'first part: start trimmed, end as recorded');
eq(derive(m, { gain: 7, gain0: 3, first: true, last: false }), [7, 1.7, 100, 3], 'a program whose gain needs the limiter: both gains on every part');
eq(derive(m, { gain: -2, gain0: -2, first: false, last: false }), [-2, 0, 100], 'middle part: both ends as recorded');
eq(derive(m, { gain: -2, gain0: -2, first: false, last: true }), [-2, 0, 97.3], 'last part: end trimmed');
eq(derive(Object.assign({}, m, { dur: 10, lead_silent: 6, tail_silent: 3 })), null, 'almost all silence: no entry');
eq(derive(Object.assign({}, m, { dur: 3, lead_silent: 0.3, tail_silent: 0, I: -12.6, TP: -2.9 })), [-7.4, 0, 3], 'a sound bite of three seconds is no silence: it gets its gain');
eq(derive(Object.assign({}, m, { dur: 4, lead_silent: 3.5, tail_silent: 0 })), null, 'but four seconds with half a second of sound is');
// Christmas's and Easter's works and concerts are programs in parts too, in lists of their own while the regular ones do
// without them (audit A18, 29 Dec 2026): from their catalogs, every part of each has its program's gain, and only its first
// and its last are trimmed.
{
  const fs = require('fs'), path = require('path'), { parseCatalog } = require('../src/engine.js');
  const read = (k) => JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'catalog', k + '.json'), 'utf8'));
  const C = Object.fromEntries(['ads', 'gramophone', 'whodunit', 'midnight', 'rocket', 'saddle', 'laugh', 'storytime', 'tapers', 'freeform', 'nocturne', 'mission', 'jukebox', 'numbers'].map((k) => [k, read(k)]));
  for (const season of ['holiday', 'easter']) {
    const P = parseCatalog(Object.assign({}, C, { holiday: read(season) })), whole = [...P.hol_nocturne, ...P.hol_shows].filter((w) => w.items.length > 1);
    const loud = new Map(whole.flatMap((w) => w.items).map((it, i) => [it.id + '/' + it.f, Object.assign({}, m, { id: it.id, f: it.f, I: -30 + (i % 13), TP: -12 })])); // no two neighbours as loud
    const parts = programs([...loud.values()], Object.assign({}, P, { works: [], shows: [] }));
    const wrong = whole.filter((w) => {
      const es = w.items.map((it) => { const k = it.id + '/' + it.f; return derive(loud.get(k), parts.get(k)); });
      return new Set(es.map((e) => e[0])).size > 1 || es.some((e, i) => e[1] !== (i ? 0 : 1.7) || e[2] !== (i < es.length - 1 ? 100 : 97.3));
    });
    eq([whole.length > 4, wrong.length], [true, 0], `${season}: a gain for each of the season's works and concerts, its pauses kept`);
  }
}
// A tape (Mission Control's): its pauses, then its dead air, both inside what plays.
const tape = Object.assign({}, m, { pz: [1, 40.2, 99], gaps: [[0, 2], [30, 48.5], [60, 63], [90, 100], [96, 100]] });
eq(derive(tape), [5, 1.7, 97.3, 5, [40.2], [[30, 48.5], [90, 97.3]]], 'a tape: pauses and dead air between skip and out, 5 s or more of it there');
eq(derive(Object.assign({}, m, { pz: [40.2] })), [5, 1.7, 97.3, 5, [40.2]], 'a program with pauses: no sixth number');
eq(derive(Object.assign({}, m, { error: 'HTTP 404' })), null, 'not measured: no entry');

// Files worth a listen.
eq(review(Object.assign({}, m, { TP: 8 }), [0, 0, 1]), ['true peak +8 dBTP'], 'peaks far over full scale');
eq(review(Object.assign({}, m, { dur: 80 }), [0, 0, 1]), ['plays 80 s, catalog says 100 s'], 'a length far from the catalog');
eq(review(m, [0, 0, 1]), [], 'a clean file');

// The weekly job measures again what failed last time, and files whose Archive copy changed length.
const { prune } = require('./loudness_survey.js');
const store = () => ({ files: [{ id: 'a', f: '1.mp3', I: -20 }, { id: 'a', f: '2.mp3', error: 'HTTP 503' }, { id: 'b', f: '3.mp3', I: -18 }] });
let st = store(); eq([prune(st, {}), st.files.length], [0, 3], 'nothing asked: nothing measured again');
st = store(); eq([prune(st, { retryErrors: true }), st.files.map((x) => x.f)], [1, ['1.mp3', '3.mp3']], 'retry-errors drops the failed one');
st = store(); st.files.push({ id: 'c', f: '6.mp3', error: 'no audio' });
eq([prune(st, { retryErrors: true, list: new Set(['a/1.mp3', 'a/2.mp3', 'b/3.mp3']) }), st.files.map((x) => x.f)], [1, ['1.mp3', '3.mp3', '6.mp3']], "retry-errors keeps the record of a failed file that isn't on the run's list: a builder left it out for failing");
st = store(); eq([prune(st, { redo: new Set(['b/3.mp3']) }), st.files.map((x) => x.f)], [1, ['1.mp3', '2.mp3']], 'redo drops the changed one');
st = store(); st.files.push({ id: 'b', f: '4.mp3', I: -21, gaps: [], tv: 2 }, { id: 'b', f: '5.mp3', I: -21, gaps: [] });
eq([prune(st, { tapes: new Set(['a/1.mp3', 'a/2.mp3', 'b/4.mp3', 'b/5.mp3']) }), st.files.map((x) => x.f)], [2, ['2.mp3', '3.mp3', '4.mp3']], 'redo-tapes drops a tape measured by an earlier rule, not one by this rule, a failed one or a file that isn\'t a tape');
st = { files: [{ id: 's', f: 'whole.mp3', I: -20 }, { id: 's', f: 'cut.mp3', I: -20, pz: [80] }, { id: 's', f: 'gone.mp3', error: 'HTTP 404' }] };
eq([prune(st, { stops: new Set(['s/whole.mp3', 's/cut.mp3', 's/gone.mp3']) }), st.files.map((x) => x.f)], [1, ['cut.mp3', 'gone.mp3']], 'one a slot now stops, measured without its pauses, is measured again');

// A tape's pauses for the hourly ID are laid on the tape as it plays, its long dead air closed up: 40 minutes of
// talk with five minutes of dead air at 5 minutes in (closed to a second at each end) and two pauses, one a
// half hour into the file (1550 s) and one a half hour into the tape as it plays (2300 s, 2002 s as it plays).
{
  const { pauses, gaps: gapsOf, CLOSE_KEEP } = require('./loudness_survey.js');
  const db = new Array(24000).fill(-20);
  for (let i = 3000; i < 6000; i++) db[i] = -90;
  for (let i = 15500; i < 15505; i++) db[i] = -60;
  for (let i = 23000; i < 23005; i++) db[i] = -60;
  const gp = gapsOf(db, -20), pz = pauses(db, 'grid', gp), near = (t) => pz.some((x) => Math.abs(x - t) < 0.3);
  eq(gp, [[300, 600]], 'the dead air, found');
  eq([near(2300.2), near(1550.2)], [true, false], 'a tape\'s pause a half hour in as it plays, not one a half hour into the file: ' + JSON.stringify(pz));
  eq(pauses(db, 'grid', []).some((x) => Math.abs(x - 1550.2) < 0.3), true, 'without its dead air closed, the file\'s half hour (as before)');
  eq(CLOSE_KEEP, 1, 'a second of dead air kept at each end');
}

// Shards join: a record measured again replaces the one they started from, unless it failed.
const { merge } = require('./loudness_survey.js'), fs = require('fs'), os = require('os'), path = require('path');
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'nd-merge-')), put = (name, files) => { const p = path.join(tmp, name); fs.writeFileSync(p, JSON.stringify({ files })); return p; };
const old = [{ id: 'a', f: '1.mp3', I: -20 }, { id: 'a', f: '2.mp3', I: -19 }, { id: 'a', f: '3.mp3', error: 'HTTP 503' }];
const out = put('out.json', old);
const log = console.log; console.log = () => {};
merge(out, [put('p0.json', [old[0], { id: 'a', f: '2.mp3', I: -19, gaps: [[5, 9]] }]), put('p1.json', [{ id: 'a', f: '1.mp3', error: 'timeout' }, { id: 'a', f: '3.mp3', I: -22 }, { id: 'b', f: '9.mp3', I: -18 }])]);
console.log = log;
eq(JSON.parse(fs.readFileSync(out, 'utf8')).files, [old[0], { id: 'a', f: '2.mp3', I: -19, gaps: [[5, 9]] }, { id: 'a', f: '3.mp3', I: -22 }, { id: 'b', f: '9.mp3', I: -18 }], 'merge: measured again replaces, a new failure doesn\'t, a mended one does, a new one joins');
// plan (audit M4): what a measuring run would measure, worked out as measure works it out, and over how many
// machines, one for every ten hours of sound and as many at most as it's told.
{
  const { plan } = require('./loudness_survey.js');
  const list = put('list.json', [{ id: 'a', f: '1.mp3', d: 600 }, { id: 'a', f: '3.mp3', d: 1200 }, { id: 'b', f: '9.mp3', d: 60 }, { id: 't', f: 'tape.mp3', d: 30 * 3600, cm: 'grid' }]);
  fs.writeFileSync(out, JSON.stringify({ files: [{ id: 'a', f: '1.mp3', I: -20 }, { id: 'a', f: '3.mp3', error: 'HTTP 503' }, { id: 't', f: 'tape.mp3', I: -30, tv: 1 }] }));
  eq(plan(list, out), { files: 4, todo: 1, hours: 60 / 3600, machines: 1 }, 'plan: only the file never measured');
  eq(plan(list, out, { retryErrors: true, redoTapes: true }), { files: 4, todo: 3, hours: (1200 + 60 + 30 * 3600) / 3600, machines: 4 }, 'plan: and the failed one, and a tape measured by an earlier rule, over four machines for 30 hours');
  eq(plan(list, out, { retryErrors: true, redoTapes: true, most: 3 }).machines, 3, 'plan: no more machines than it may have');
  eq(plan(list, put('none.json', [{ id: 'a', f: '1.mp3', I: -20 }, { id: 'a', f: '3.mp3', I: -21 }, { id: 'b', f: '9.mp3', I: -22 }, { id: 't', f: 'tape.mp3', I: -30, tv: 2 }])).machines, 0, 'plan: nothing left, no machines');
}
fs.rmSync(tmp, { recursive: true, force: true });

// How long a download may take: whole milliseconds, whatever the recording's length, or it isn't tried at all.
{
  const { within } = require('./loudness_survey.js');
  eq([0, 1200, 5142, 43200].map(within), [300000, 300000, 1028400, 3600000], 'a download has five minutes, or a fifth of the recording, and an hour at most');
  const refused = Array.from({ length: 200001 }, (_, n) => n / 10).filter((secs) => !Number.isInteger(within(secs)));
  eq(refused, [], 'a download\'s time is in whole milliseconds');
}

console.log(fail ? `${fail} LEVELS TEST FAILURES` : 'ALL LEVELS TESTS PASSED');
process.exitCode = fail ? 1 : 0;
