#!/usr/bin/env node
// SPDX-License-Identifier: MPL-2.0
// Checks of the Easter schedule (catalog/easter.json, which research/easter/build.py writes for a year), by the page's
// engine, on the weeks its days meet, as tools/snapshot.py would draft them, and the week after:
//   - each program at a set time on its day, at its minute, whole, a program of its own, and once in those weeks
//   - Easter's programs, records and poems on its own days and at its own hours only
//   - the Gramophone's records for Palm Sunday and Easter in the hours of its sacred records those mornings, each once;
//     the Jukebox's, from every year, on Easter Sunday, each once
//   - one sermon a week on the Gramophone (the owner's call of 27 Dec 2026): on Easter Sunday Easter's own, the other weeks one
//     of the year's; were several of a season's records sermons, still one; and on no other station, as a fill or otherwise
//   - a poem or a record of Easter's opening the gaps on Easter Sunday, and no other day
//   - the regular evenings and marathons as they'd be: an evening goes round Easter's programs, whole but for what they
//     leave no room for, and a marathon one runs into gives way
//   - Story Hour's children's hour round Easter's stories in it: children's stories, and only children's poems between
//   - every station's weeks whole: segments end to end from Monday 00:00 Eastern to the next, no fill through an hour
//     node tools/test_easter.js
const fs = require('fs'), path = require('path'), { execFileSync } = require('child_process');
const ROOT = path.join(__dirname, '..'), FILE = path.join(ROOT, 'catalog', 'easter.json');
if (!fs.existsSync(FILE)) { console.log('no catalog/easter.json: nothing to check'); process.exit(0); }

const api = require(path.join(ROOT, 'src', 'engine.js')); // the page's schedule engine (audit M2)
const H = JSON.parse(fs.readFileSync(FILE, 'utf8')), YEAR = H.from.slice(0, 4);
const drafted = JSON.parse(execFileSync('python3', ['-c', `
import datetime, json, sys
sys.path.insert(0, 'tools')
import blocks, ndlib
day = lambda s: datetime.date.fromisoformat(s)
monday = lambda d: d - datetime.timedelta(days=d.weekday())
first, last = ndlib.date_week(monday(day('${H.from}')).isoformat()), ndlib.date_week(monday(day('${H.to}')).isoformat())
out, plain = [], {}
for k in range(first, last + 2):
    cat = ndlib.head_catalog(k)
    out.append({'from': ndlib.week_date(k), 'exclude': ndlib.held(), 'gap': ndlib.GAP, 'brk': ndlib.break_for(k), 'catalog': cat, 'levels': ndlib.catalog_levels(cat)})
    pb = ndlib.break_for(k) or blocks.ID
    libs = {key: json.loads((ndlib.ROOT / 'catalog' / (key + '.json')).read_text(encoding='utf-8')) for key in ndlib.OTR}
    row = lambda nt, m: {'a': nt['a'], 'x': nt['x'], 'm': m, 'p': [p['i'] + '/' + p['e'].split('|')[0] for p in nt['p']]}
    due = {key: [[i + '/' + e.split('|')[0] for _n, i, e in eps] for _d, eps in sorted(blocks.tonight(key, lib, k).items())] for key, lib in libs.items()}
    plain[ndlib.week_date(k)] = {key: [dict(row(nt, 0), due=due[key][int(nt['a'] // 86400)]) for nt in blocks.nights(key, lib, k, pb)] + [row(nt, 1) for nt in blocks.marathons(key, lib, k, pb)] for key, lib in libs.items()}
json.dump({'raw': out, 'plain': plain}, sys.stdout)`], { cwd: ROOT, maxBuffer: 1 << 28 }).toString());
const snaps = api.loadSnapshots(drafted.raw), SCH = api.schedulerFor(snaps), W = drafted.raw.map((s) => api.weekOf(s.from));
let fail = 0;
const bad = (m) => { fail++; console.log('FAIL ' + m); };
const ok = (m) => console.log('ok   ' + m);
const EASTERN = new Intl.DateTimeFormat('sv-SE', { timeZone: 'America/New_York', dateStyle: 'short', timeStyle: 'medium' });
const day = (t) => EASTERN.format(new Date(t * 1000)).slice(0, 10), clock = (t) => EASTERN.format(new Date(t * 1000)).slice(11, 19);
const S = (key) => api.STATIONS.find((x) => x.key === key), keyOf = (g) => g.id + '/' + g.f;
const all = Object.fromEntries(api.STATIONS.map((st) => [st.key, W.flatMap((w) => SCH.forWeek(st, w).map((g) => Object.assign({}, g, { at: api.weekStart(w) + g.s })))]));

for (const st of api.STATIONS) for (const w of W) {
  let t = 0, broken = null;
  for (const g of SCH.forWeek(st, w)) { if (Math.abs(g.s - t) > 0.01 || !(g.d > 0)) { broken = `${clock(api.weekStart(w) + g.s)} (${g.k}, ${g.d} s)`; break; } t = g.s + g.d; }
  if (broken || Math.abs(t - api.weekLen(w)) > 0.01) bad(`${st.call} week of ${day(api.weekStart(w))}: segments not end to end at ${broken || 'the end'}`);
}
ok('every station\'s weeks run end to end');

// What fills a gap stops at the top of the hour for the station's break, up to a program at a set time too (28 Dec 2026:
// a pirate's at 10:01 PM had a numbers station run through 10). tools/test_engine.js holds the drafted weeks to it.
for (const st of api.STATIONS) if (!['feed', 'talk'].includes(st.type)) for (const g of all[st.key]) {
  if (g.f && g.k !== 'prog' && clock(g.at).slice(0, 2) !== clock(g.at + g.d - 0.01).slice(0, 2)) bad(`${st.call} ${day(g.at)} ${clock(g.at)}: ${g.k} ${g.t || g.f} runs through the top of the hour`);
}
ok('no fill runs through the top of an hour');

// The programs at set times: heard from their minute (on the hour, right after the legal ID), whole, once.
const lengths = Object.fromEntries(Object.entries(H).filter(([, v]) => v && typeof v === 'object').map(([key, v]) => [key, new Map((v.w || []).concat(key === 'tapers' ? v.s || [] : []).map((x) => [x.i + '/' + x.t[0].split('|')[0], x.t.length]))]));
let n = 0;
for (const [key, rows] of Object.entries(H.set)) for (const [md, hm, name] of rows) {
  n++;
  const st = S(key), segs = all[key], plays = segs.filter((g) => keyOf(g) === name && g.pi === 0), here = `${st.call} ${md} ${hm}`;
  if (plays.length !== 1) { bad(`${here}: ${name} plays ${plays.length} times in those weeks, not once`); continue; }
  const g = plays[0], i = segs.indexOf(g), before = segs[i - 1], heard = g.at + (g.lead || 0), want = `${YEAR}-${md} ${hm}:00`, top = hm.endsWith(':00');
  // Straight after another of Easter's that runs past its minute, once the station break is over (NBC's hour of 1948 on Laugh Line).
  const last = segs.slice(0, i).findLast((x) => x.k === 'prog'), late = Date.parse(`${day(heard)}T${clock(heard)}Z`) / 1000 - Date.parse(want.replace(' ', 'T') + 'Z') / 1000, room = last && last.hk && g.at - (last.at + last.d) <= 20 ? 59 : 1; // still in its minute
  if (top ? !(before && before.k === 'id' && `${day(before.at)} ${clock(before.at)}` === want && Math.abs(before.at + before.d - g.at) < 0.01) : late < -1 || late > room) bad(`${here}: ${g.t} heard from ${day(heard)} ${clock(heard)}`);
  if (!g.hk) bad(`${here}: ${g.t} isn't one of Easter's programs`);
  const parts = lengths[key].get(name);
  if (parts) { const run = segs.slice(i).filter((x) => x.p === g.p && x.pi != null && x.k === 'prog').length; if (run < parts) bad(`${here}: ${run} of the ${parts} parts of ${g.w || g.a}`); }
}
ok(`${n} programs at set times, each at its minute, once`);

// Easter's own days: nothing of its kind outside them, its records in their hours, its fills on Easter Sunday alone.
const rowFor = (key, d) => ((H.only || {})[key] || H.days).find(([a, b]) => d.slice(5) >= a && d.slice(5) <= b);
const set = new Set(Object.values(H.set).flatMap((rows) => rows.map((r) => r[2])));
for (const [key, segs] of Object.entries(all)) for (const g of segs) {
  if (!g.hk) continue;
  const d = day(g.at), h = Number(clock(g.at).slice(0, 2)) + Number(clock(g.at).slice(3, 5)) / 60, row = rowFor(key, d);
  if (d < H.from || d > H.to || !row) { bad(`${key} ${d} ${clock(g.at)}: ${g.t} outside Easter's days`); break; }
  const fill = S(key).type !== 'music' && (g.k === 'poem' || g.k === 'music');
  if (fill && !H.fill.some(([md, from]) => md === d.slice(5) && h >= from)) { bad(`${key} ${d} ${clock(g.at)}: ${g.t} fills a gap outside Easter Sunday`); break; }
  if (!fill && S(key).type === 'music' && !(h >= row[4] && h < row[5] + 0.1 && g.hk === row[2])) { bad(`${key} ${d} ${clock(g.at)}: ${g.t} (${g.hk}) outside ${row[4]} to ${row[5]}`); break; }
}
ok('Easter\'s programs, records and poems on its own days, at its own hours');
for (const key of ['gramophone', 'jukebox']) {
  if (!H[key]) continue;
  const heard = all[key].filter((g) => g.hk), times = new Map();
  for (const g of heard) times.set(day(g.at) + ' ' + keyOf(g), (times.get(day(g.at) + ' ' + keyOf(g)) || 0) + 1);
  const twice = [...times].filter(([, c]) => c > 1);
  if (twice.length) bad(`${key}: twice in a day: ${twice.slice(0, 3).map(([k]) => k).join('; ')}`);
  const names = new Set(heard.map(keyOf)), missing = H[key].e.filter((e) => { const p = e.split('|'); return !names.has(p[0] + '/' + p[1]); });
  if (missing.length) bad(`${key}: ${missing.length} of its ${H[key].e.length} Easter records don't play: ${missing.slice(0, 3).map((e) => e.split('|')[4]).join('; ')}`);
  ok(`${S(key).call}: ${names.size} Easter records, each once a day`);
}
// One sermon a week, by the weeks' catalogs and by the same with every record of Easter Sunday's a sermon.
const sermonsOf = (raw) => {
  const from = api.loadSnapshots(raw), sch = api.schedulerFor(from);
  return raw.map((s) => {
    const lines = s.catalog.gramophone.s.concat((s.catalog.holiday && s.catalog.holiday.gramophone.e) || []).map((e) => e.split('|')), talks = new Set(lines.filter((p) => p[p.length - 1] === 'sermon').map((p) => p[0] + '/' + p[1]));
    const on = (key) => sch.forWeek(S(key), api.weekOf(s.from)).filter((g) => (g.hk || key === 'gramophone') && talks.has(keyOf(g)));
    return { own: on('gramophone'), others: api.STATIONS.filter((st) => st.key !== 'gramophone').flatMap((st) => on(st.key)) };
  });
};
if (H.gramophone) {
  const many = drafted.raw.map((s) => (s.catalog.holiday ? Object.assign({}, s, { catalog: Object.assign({}, s.catalog, { holiday: Object.assign({}, s.catalog.holiday, { gramophone: { e: H.gramophone.e.map((e) => (e.split('|')[7] === H.k ? e.split('|').slice(0, 8).join('|') + '|sermon' : e)) } }) }) }) : s));
  for (const [what, got] of [['', sermonsOf(drafted.raw)], [', with a season of them', sermonsOf(many)]]) got.forEach(({ own, others }, i) => {
    const here = `week of ${drafted.raw[i].from}${what}`, easter = day(api.weekStart(W[i] + 1) - 1) === H.to;
    if (own.length !== 1 || !!own[0].hk !== easter) bad(`${here}: ${own.length || 'no'} sermons on the Gramophone, not one of ${easter ? "Easter's" : "the year's"}: ${own.map((g) => g.t).join('; ')}`);
    if (others.length) bad(`${here}: ${others.length} sermons on other stations: ${others[0].t}`);
  });
  const own = new Set(H.gramophone.e.map((e) => e.split('|').slice(0, 2).join('/')));
  for (const s of drafted.raw) for (const e of s.catalog.gramophone.s) if (own.has(e.split('|').slice(0, 2).join('/'))) bad(`week of ${s.from}: ${e.split('|')[4]}, one of Easter's, is among the year's sacred records too`);
  ok('one sermon a week on the Gramophone, Easter\'s own on Easter Sunday, and none on another station');
}
for (const [key, kind] of [['storytime', 'poem'], ['laugh', 'music']]) {
  const fills = all[key].filter((g) => g.k === kind && H.fill.some(([md]) => md === day(g.at).slice(5))), own = fills.filter((g) => g.hk);
  if (kind === 'poem' ? H.storytime && H.storytime.p.length && !own.length : H.gramophone && fills.length && !own.length) bad(`${S(key).call}: no Easter ${kind === 'poem' ? 'poems' : 'records'} between programs on Easter Sunday`);
  else ok(`${S(key).call}: ${own.length} Easter ${kind === 'poem' ? 'poems' : 'records'} between its programs on Easter Sunday`);
}

// The evenings and marathons: those of the week, but round Easter's programs at set times. An evening that gives one of its
// marks to Easter's may have room for another of the night's that it hadn't.
let round = 0, shed = 0;
for (const s of drafted.raw) for (const [key, windows] of Object.entries(drafted.plain[s.from])) {
  const w = api.weekOf(s.from), start = api.weekStart(w), segs = all[key].filter((g) => g.at >= start && g.at < api.weekStart(w + 1));
  const mine = new Map((s.catalog[key].n || []).map((nt) => [nt.a, nt.p.map((q) => q.i + '/' + q.e.split('|')[0])]));
  const spans = segs.filter((g) => set.has(keyOf(g))).map((g) => [g.at - start, g.at + g.d - start]);
  for (const { a, x, m, p, due } of windows) {
    const hit = spans.some(([from, to]) => a < to && x > from), got = mine.get(a) || [], here = `${key}, week of ${s.from}: the ${m ? 'marathon' : 'evening'} at ${clock(start + a)} on ${day(start + a)}`;
    if (!hit ? got.join() !== p.join() : m ? got.length : got.some((q) => !due.includes(q))) bad(`${here} ${hit ? 'plays into an Easter program' : 'isn\'t as it would be without Easter'}`);
    for (const q of got) if (segs.filter((g) => g.gr && keyOf(g) === q && g.at - start >= a - 60 && g.at - start < x).length !== 1) bad(`${here}: ${q} isn't heard in it`);
    if (hit && !m) { round++; shed += p.filter((q) => !got.includes(q)).length; }
  }
}
ok(`the regular evenings and marathons, ${round} evenings going round Easter's programs, which leave no room for ${shed} of theirs`);

// Story Hour's children's hour (the owner's rule of 7 Dec 2026: children's stories, and between them only children's poems)
// round Easter's stories in it: nothing starts there but those, the hour's own children's stories, and children's poems.
let hours = 0, stories = 0;
for (const s of drafted.raw) {
  const w = api.weekOf(s.from), start = api.weekStart(w), kids = (s.catalog.storytime.n || []).filter((nt) => nt.g === 'kids'), poems = new Set(s.catalog.storytime.pk);
  if (!kids.length) bad(`week of ${s.from}: Story Hour has no children's hour`);
  for (const nt of kids) {
    const own = new Set(nt.p.map((q) => q.i + '/' + q.e.split('|')[0])), segs = all.storytime.filter((g) => g.at - start >= nt.a && g.at - start < nt.x);
    for (const g of segs) if (g.k === 'prog' ? !g.hk && !own.has(keyOf(g)) : g.k === 'poem' && !poems.has(keyOf(g))) bad(`${day(g.at)} ${clock(g.at)}: ${g.t} in the children's hour`);
    hours++;
    stories += segs.filter((g) => g.k === 'prog' && g.pi === 0).length;
  }
}
ok(`${hours} children's hours on Story Hour, with ${stories} stories, Easter's or children's, and children's poems between them`);

console.log(fail ? `${fail} EASTER CHECK${fail > 1 ? 'S' : ''} FAILED` : 'ALL EASTER CHECKS PASSED');
process.exit(fail ? 1 : 0);
