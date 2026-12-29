// SPDX-License-Identifier: MPL-2.0
// The stations' period weather in their weeks (src/engine/05-weather.js, docs/weather.md): node tools/test_weather.js
//
// The newest week drafted, with made-up reports of 15 to 25 seconds for every day, beside the same week without them:
//   - a station of programs and Mission Control play every program, break and legal ID at the same second either way: a
//     report takes the place of fill alone, right after what was on before it, or after the legal ID in a long stretch;
//   - a station of records gives one every hour, before the sweeper nearest the half hour, never between a record's two
//     parts, and its hours still end on the hour;
//   - never two in an hour of the clock, nor within 40 minutes; each is the day's in the station's own city, by the
//     time-zone database, on the nights the clocks change too; and a station gives one in every hour whose first long
//     enough stretch comes late enough;
//   - a report's slot holds its voice, on Mission Control with the Quindar tones around it, and the week still adds up;
//   - a station with no reports, or a week with none, is as it was, and one report missing leaves only its own day out.
const fs = require('fs');
const path = require('path');
const { STATIONS, loadSnapshots, buildStation, weekStart, weekLen, cityDay, HOUR, Q_PRE, Q_POST } = require('../src/engine.js');

const ROOT = path.join(__dirname, '..'), APART = 40 * 60, ZONE = { et: 'America/New_York', ct: 'America/Chicago', mt: 'America/Denver', pt: 'America/Los_Angeles' };
let fail = 0;
const check = (ok, msg) => { if (!ok) { fail++; console.log('FAIL ' + msg); } };
const keys = fs.readdirSync(path.join(ROOT, 'weather')).filter((f) => f.endsWith('.md')).map((f) => f.slice(0, -3));
const newest = fs.readdirSync(path.join(ROOT, 'snapshots')).filter((f) => /^\d{4}-\d\d-\d\d\.json$/.test(f)).sort().pop();
const snap = JSON.parse(fs.readFileSync(path.join(ROOT, 'snapshots', newest), 'utf8'));
const secs = (k, i) => 15 + ((k * 7919 + i * 104729) % 1000) / 100; // a made-up report's length
const days = Array.from({ length: 8 }, (_, i) => new Date(Date.parse(snap.from) + (i - 1) * 86400000).toISOString().slice(0, 10));
const made = (skip) => ({ d: Object.fromEntries(days.map((dy, i) => [dy, Object.fromEntries(keys.filter((k) => !(skip && skip(k, dy))).map((k, j) => [k, `wx-${k}-${dy}.mp3|${secs(j, i).toFixed(2)}|1954${dy.slice(4)}`]))])) });
const load = (weather) => { const c = Object.assign({}, snap.catalog); delete c.weather; return loadSnapshots([Object.assign({}, snap, { catalog: weather ? Object.assign(c, { weather }) : c })])[0]; };
const plain = load(null), full = load(made()), gone = days[3], holed = load(made((k, dy) => dy === gone)), week = plain.week, L = weekLen(week), base = weekStart(week);
const line = (g) => [g.k, g.s, g.d, g.id || '', g.f || '', g.n == null ? '' : g.n].join('|'), kept = (segs) => segs.filter((g) => ['prog', 'id', 'imaging'].includes(g.k)).map(line).join('\n');
// The day in each zone, by the time-zone database, a quarter of an hour at a time over the two nights the clocks change.
for (const [z, tz] of Object.entries(ZONE)) {
  const zone = new Intl.DateTimeFormat('en-CA', { timeZone: tz }), wrong = [];
  for (const night of ['2027-03-14', '2027-11-07']) for (let t = Date.parse(night) / 1000 - 12 * HOUR; t < Date.parse(night) / 1000 + 48 * HOUR; t += 900) if (cityDay({ zone: z }, t) !== zone.format(new Date(t * 1000))) wrong.push(new Date(t * 1000).toISOString());
  check(!wrong.length, `the day in ${tz} is wrong at ${wrong.slice(0, 3).join(', ')}${wrong.length > 3 ? ` and ${wrong.length - 3} more` : ''}`);
}
let n = 0;
for (const S of STATIONS) {
  const a = buildStation(S, week, plain.P), b = buildStation(S, week, full.P), wx = b.filter((g) => g.k === 'news' && g.nw === S.key + '-wx');
  if (!keys.includes(S.key)) { check(a.map(line).join() === b.map(line).join(), `${S.key} has no weather, and its week should be as it was`); continue; }
  n += wx.length;
  let t = 0;
  for (const g of b) { if (g.s !== t || !(g.d > 0)) { check(false, `${S.key}: a gap or an overlap at ${t}: ${line(g)}`); break; } t += g.d; }
  check(t === L, `${S.key}: the week runs ${t} s of ${L}`);
  if (S.type !== 'music') check(kept(a) === kept(b), `${S.key}: a program, a break or a legal ID isn't where it is without the weather`);
  const zone = new Intl.DateTimeFormat('en-CA', { timeZone: ZONE[S.zone || 'et'] });
  wx.forEach((g, i) => {
    const at = `${S.key} at ${new Date((base + g.s) * 1000).toISOString()}`, h = Math.floor(g.s / HOUR), was = wx[i - 1];
    check(!was || (Math.floor(was.s / HOUR) !== h && g.s - was.s >= APART), `${at}: another within the hour, or ${was && ((g.s - was.s) / 60).toFixed(0)} minutes before`);
    check(g.dy === zone.format(new Date((base + g.s) * 1000)) && g.nf === `wx-${S.key}-${g.dy}.mp3` && g.ns === '1954' + g.dy.slice(4), `${at}: the report for ${g.dy}, ${g.nf}, about ${g.ns}`);
    const need = g.ne + (S.quindar ? Q_PRE + Q_POST : 0.3);
    check(g.d >= need && g.d <= Math.ceil(g.ne + (S.quindar ? Q_PRE + Q_POST : 0.5)) + 5, `${at}: a slot of ${g.d} s for a voice of ${g.ne} s`);
  });
  if (S.type === 'music') {
    check(wx.length === L / HOUR, `${S.key}: ${wx.length} reports in ${L / HOUR} hours`);
    for (let h = 0; h < L / HOUR; h++) check(b.some((g) => g.k === 'id' && g.s === h * HOUR), `${S.key}: no legal ID at hour ${h}`);
    for (const g of wx) {
      const i = b.indexOf(g), next = b[i + 1], into = g.s % HOUR;
      check(next.k === 'imaging' ? into >= 1350 : next.k === 'id' || next.k === 'interval', `${S.key}: the report ${(into / 60).toFixed(0)} minutes into hour ${Math.floor(g.s / HOUR)} is followed by ${next.k}`);
      check(!(b[i + 2] && b[i + 2].part && b[i + 2].part[0] > 1), `${S.key}: a report between a record's parts`);
    }
  } else {
    // Its stretches of fill without the weather: each hour's first with room for the day's report, 40 minutes after the last.
    const fill = (g) => !['prog', 'id', 'imaging'].includes(g.k), runs = [];
    a.forEach((g, i) => { if (fill(g)) { if (i && fill(a[i - 1])) runs[runs.length - 1].d += g.d; else runs.push({ s: g.s, d: g.d, edge: i === 0 }); } });
    runs[runs.length - 1].edge = runs[runs.length - 1].edge || fill(a[a.length - 1]) && runs[runs.length - 1].s + runs[runs.length - 1].d === L;
    let last = -Infinity, want = 0;
    for (const r of runs) {
      const dy = zone.format(new Date((base + r.s) * 1000)), j = keys.indexOf(S.key), i = days.indexOf(dy), d = Math.ceil(+secs(j, i).toFixed(2) + (S.quindar ? Q_PRE + Q_POST : 0.5));
      if ((S.type === 'feed' && r.edge) || Math.floor(r.s / HOUR) === Math.floor(last / HOUR) || r.s - last < APART || r.d < d) continue;
      last = r.s; want++;
    }
    check(wx.length === want, `${S.key}: ${wx.length} reports, not one in each hour with room, ${want}`);
  }
  const c = buildStation(S, week, holed.P).filter((g) => g.k === 'news');
  check(c.length > 0 && !c.some((g) => g.dy === gone) && days.slice(1).every((dy) => dy === gone || c.some((g) => g.dy === dy)), `${S.key}: with no report for ${gone}, the other days should have theirs`);
}
console.log(fail ? `${fail} failures` : `the weather: ${n} reports in the week of ${snap.from} on ${keys.length} stations, none moving a program`);
process.exit(fail ? 1 : 0);
