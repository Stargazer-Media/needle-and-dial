// SPDX-License-Identifier: MPL-2.0
// Dates have the month first wherever a visitor reads them (the owner's call of 31 December 2026): "December 30, 2026", and
// in a station's titles too, "Monday, January 26, 2004". Looked for in
//   - the words of the built pages, and what the radio's page carries to show later (credits, alerts, pop-ups);
//   - every title and line the catalogs give, whenever it airs, so that a pull request that brings one the other way round
//     hears of it there and then;
//   - what the radio says of each station's programs in the week on the air and any drafted after it, by the page's own
//     functions: describe, for the ticket, and progLabel, for the dial and the Radio Log.
// It holds a pull request. On main it only warns (tools/ci.js), and the weekend job doesn't run it, so a date the wrong way
// round never holds back a week's programs or a publish.
//   node tools/test_dates.js          (after python3 tools/build.py)
const fs = require('fs');
const path = require('path');
const E = require('../src/engine.js');

const ROOT = path.join(__dirname, '..'), DIST = path.join(ROOT, 'dist');
const read = (...p) => fs.readFileSync(path.join(ROOT, ...p), 'utf8');
let fail = 0; const bad = (m) => { fail++; console.log('FAIL', m); };

// "26 January", "26th of January", "6 Jan". Not a time's minutes ("7:05 March"), nor a work's number ("No. 1 March"); and the
// 4th of July is a name ("Jolly Boys 4th of July Picnic").
const MONTH = '(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept?|Oct|Nov|Dec)';
const DAY_FIRST = new RegExp(`(?<![\\d.:]|\\b(?:No|Nos|Op)\\.\\s?)\\b\\d{1,2}(?:st|nd|rd|th)?\\s(?:of\\s)?${MONTH}\\b`);
const dayFirst = (s) => DAY_FIRST.test(s.replace(/\b4th of July\b/g, ''));
for (const s of ['Monday 26 January 2004, part 1 of 4', 'Studio tape · 1st show 18 June', '16\u00a0February 1889', 'the 25th of December, 1552', '5 Jun 2022']) if (!dayFirst(s)) bad(`"${s}" passes for a date with the month first`);
for (const s of ['Monday, January 26, 2004, part 1 of 4', 'Jolly Boys 4th of July Picnic', 'Pomp and Circumstance No. 1 March', 'May 1, 1984', 'Since 7:05 March goes on']) if (dayFirst(s)) bad(`"${s}" passes for a date with the day first`);

// Lines with the day first, by where they are: each once, and how many.
const look = (where, lines) => { const odd = [...new Set(lines)].filter(dayFirst); if (odd.length) bad(`${where}: ${odd.length === 1 ? 'a line' : odd.length + ' lines'} with the day before its month: ${odd.slice(0, 3).map((x) => JSON.stringify(x.trim().slice(0, 160))).join('; ')}`); return lines.length; };
// Every string in some data but a recording's item, file and address.
const NOT_SHOWN = new Set(['id', 'i', 'f', 'l', 'src', 'u', 'url']);
const strings = (o, out = [], seen = new Set()) => {
  if (typeof o === 'string') out.push(o);
  else if (o && typeof o === 'object' && !seen.has(o)) { seen.add(o); for (const [k, v] of Object.entries(o)) if (!NOT_SHOWN.has(k)) strings(v, out, seen); }
  return out;
};

// The page's own code for what its lines say.
const src = require('./page_source').source(), from = src.indexOf('const fmtTime = '), code = src.slice(from, src.indexOf('\n', src.indexOf('const progLabel = ')));
const page = new Function(...Object.keys(E), 'isMedia', 'rightsOf', 'fmtText', 'esc', code + '\nreturn { describe, progLabel, redate, titled };')(...Object.values(E), () => false, () => null, (S) => S.fmt, (s) => s);

let n = 0;
// The pages.
const pages = fs.existsSync(DIST) ? fs.readdirSync(DIST).filter((f) => f.endsWith('.html')) : [];
if (!pages.length) bad('no pages in dist/ (python3 tools/build.py)');
for (const f of pages) {
  const html = read('dist', f), plain = (s) => s.replace(/&(?:nbsp|#160);/g, '\u00a0').replace(/&[#\w]+;/g, ' ');
  const words = html.replace(/<!--[^]*?-->|<(script|style)\b[^]*?<\/\1>/g, '').replace(/<[^>]+>/g, '\n').split('\n'), told = [...html.matchAll(/\b(?:alt|title|aria-label|content)="([^"]*)"/g)].map((m) => m[1]);
  const carried = [...html.matchAll(/<script id="(?!catalog")[\w-]+" type="application\/json">([^]*?)<\/script>/g)].map((m) => strings(JSON.parse(m[1]))).flat(); // the weeks are below, as the radio says them
  n += look(f, [...words, ...told].map(plain).concat(carried));
}

// The catalogs: each station's lists as the engine reads them, 6925's own dates turned round as its page turns them; and the
// weeks laid out by hand or drafted ahead (840's and the AM and FM pirates'), whose entries are file|seconds|title|more.
const cat = Object.fromEntries(fs.readdirSync(path.join(ROOT, 'catalog')).filter((f) => f.endsWith('.json') && !/^(levels|measurements)\./.test(f)).map((f) => [f.slice(0, -5), JSON.parse(read('catalog', f))]));
for (const [list, rows] of Object.entries(E.parseCatalog(cat))) n += look(`catalog/ (${list})`, strings(rows).map(/^(pirates|nums|odds|hol_numbers)$/.test(list) ? page.redate : (s) => s));
for (const [name, c] of Object.entries(cat)) if (c.weeks) n += look(`catalog/${name}.json`, [c.sh, c.fl, c.weeks].map((o) => strings(o)).flat().map((s) => (s.includes('|') ? s.split('|').slice(2).join(' | ') : s)));

// The weeks: the one on the air, and any drafted after it.
const now = E.weekAt((process.env.ND_NOW ? Date.parse(process.env.ND_NOW) : Date.now()) / 1000);
const dated = fs.readdirSync(path.join(ROOT, 'snapshots')).filter((f) => /^\d{4}-\d{2}-\d{2}\.json$/.test(f)).sort(), held = dated.filter((f) => E.weekOf(f.slice(0, 10)) <= now).pop();
for (const f of dated.filter((f) => f >= (held || ''))) {
  const [{ week, P }] = E.loadSnapshots([JSON.parse(read('snapshots', f))]);
  for (const S of E.STATIONS) {
    if (!E.onAir(S, P)) continue;
    const lines = [];
    for (const g of E.buildStation(S, week, P)) {
      const d = page.describe(S, g), listed = ['prog', 'signon', 'signoff'].includes(g.k) || (S.type === 'music' && g.k === 'music');
      lines.push(...[d.kick, d.title, d.line, listed && page.progLabel(S, g)].filter(Boolean));
    }
    if (!lines.length) bad(`${S.call}: nothing said of the week of ${f.slice(0, 10)}`);
    n += look(`${S.call}, the week of ${f.slice(0, 10)}`, lines);
  }
}

// And as they're set, no line ends between a month and its day, or inside "part 1 of 4" (titled).
const set = page.titled('Tom Leykis: Monday, January 26, 2004, part 1 of 4');
if (set !== 'Tom Leykis: Monday, <span class="nb">January 26</span>, 2004, <span class="nb">part 1 of 4</span>') bad(`a title's date is set as ${set}`);

console.log(fail ? `${fail} failed` : `dates: ${n.toLocaleString('en-US')} lines read, the month first in every date`);
process.exitCode = fail ? 1 : 0;
