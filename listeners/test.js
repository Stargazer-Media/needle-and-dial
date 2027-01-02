// SPDX-License-Identifier: MPL-2.0
// The listener count, the ratings book and the radio's error reports, run here as Cloudflare runs them (wrangler's own
// runtime): npm ci && npm test, in listeners/
import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { rmSync } from 'node:fs';

const SITE = 'https://needleanddial.com', sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const QUIET = 4; // seconds, here, and room for 13
const DAY = 6, KEPT = 2, REPORTS = 20; // a day of six seconds, whose error reports are kept for two
const HOUR = 5, KEY = 'a key for this test', STORE = '/tmp/nd-listeners'; // an hour of five, for the ratings book
const VARS = { QUIET, ROOM: 13, HOUR, DAY, KEPT, REPORTS, KEY_SHA256: createHash('sha256').update(KEY).digest('hex') };
let dev, url;
async function start() {
  dev = spawn('node_modules/.bin/wrangler', ['dev', '--port', '0', ...Object.entries(VARS).flatMap(([k, v]) => ['--var', `${k}:${v}`]), '--persist-to', STORE, '--show-interactive-dev-session=false'], { cwd: import.meta.dirname, detached: true, env: { ...process.env, WRANGLER_SEND_METRICS: 'false' } });
  let out = '';
  url = await new Promise((ok, no) => {
    for (const s of [dev.stdout, dev.stderr]) s.on('data', (d) => { out += d; const m = /Ready on (http:\/\/[\w.:]+)/.exec(out); if (m) ok(m[1].replace('http', 'ws') + '/'); });
    dev.on('exit', () => no(new Error(`wrangler dev stopped: ${out}`))); setTimeout(() => no(new Error(`wrangler dev didn't start: ${out}`)), 30000);
  });
}
const stop = () => new Promise((ok) => { dev.removeAllListeners('exit').on('exit', ok); process.kill(-dev.pid); });
rmSync(STORE, { recursive: true, force: true }); // what the last run left there
await start();
let failed = 0;
const check = (name, ok, detail) => { if (!ok) failed++; console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${ok ? '' : `: ${JSON.stringify(detail)}`}`); };
// Waits for what should come, for ten seconds at most. It takes about one, but a busy machine can hold the program up: on
// 1 January 2027 something did for two seconds on GitHub's, most likely its disk, and a check that waited 1.4 failed.
const until = async (so, most = 10) => { const end = Date.now() + most * 1000; for (;;) { if (await so()) return true; if (Date.now() > end) return false; await sleep(50); } };

// A radio: what it's been told, newest last. quiet: it sends no word each while, as one whose phone has lost its signal.
async function radio(on, { origin = SITE, quiet = false } = {}) {
  const ws = new WebSocket(url, { headers: { origin } }), r = { ws, told: [], pongs: 0, open: false, closed: false };
  ws.onmessage = (e) => { if (e.data === 'yes') r.pongs++; else { const [s, n] = e.data.split(' '); r.told.push(n); r.on = s; } };
  await new Promise((ok) => { ws.onopen = () => { r.open = true; ok(); }; ws.onerror = ok; ws.onclose = () => { r.closed = true; ok(); }; });
  r.tune = (s) => ws.send(s);
  r.off = () => { clearInterval(r.beat); ws.close(); };
  if (r.open && !quiet) r.beat = setInterval(() => { if (ws.readyState === 1) ws.send('here'); }, 1000);
  if (r.open && on) r.tune(on);
  return r;
}
const last = (r) => r.told.at(-1);

// The error reports (faults.js), from the start of a day, while the radios below are counted.
const reports = (async () => {
  const ONE = { build: '6fab0a1', kind: 'code', what: 'TypeError at 1834:52 in onAir', browser: 'Safari 26', system: 'iPhone' };
  const tell = async (said, origin = SITE) => (await fetch(`${url.replace('ws', 'http')}faults`, { method: 'POST', headers: { origin }, body: typeof said === 'string' ? said : JSON.stringify(said) })).status;
  const told = async () => (await (await fetch(`${url.replace('ws', 'http')}faults`)).json());
  const lines = async () => (await told()).faults.map(({ day, ...f }) => JSON.stringify(f)).sort();
  const dawn = () => sleep(DAY * 1000 - Date.now() % (DAY * 1000) + 100);
  await dawn();
  const taken = [await tell(ONE), await tell({ ...ONE, from: 'somebody', message: 'a word too many' }), await tell({ ...ONE, browser: 'another browser', system: 'Android app' })], two = await lines();
  check('an error report is counted, by what failed and the browser it failed in, and nothing else it says is kept', taken.every((x) => x === 204) && two.join() === [JSON.stringify({ ...ONE, n: 2 }), JSON.stringify({ ...ONE, browser: 'another browser', system: 'Android app', n: 1 })].sort().join(), [taken, two]);
  const bad = [[ONE, 'https://somebody-else.test'], ['not a report'], ['null'], ['[]'], [{ ...ONE, build: 'the newest' }], [{ ...ONE, browser: 'Mozilla/5.0 (iPhone)' }], [{ ...ONE, system: 'iPhone 17 in Ohio' }], [{ ...ONE, system: undefined }], [{ ...ONE, kind: 'toString' }], [{ ...ONE, kind: 'visit', what: '' }],
    [{ ...ONE, what: "TypeError: Cannot read properties of undefined (reading 'd') at 1834:52" }], [{ ...ONE, what: ['TypeError at 1834:52'] }], [{ ...ONE, kind: 'archive', what: 'is down' }], [{ ...ONE, kind: 'recording', what: 'whodunit 4 an item/with\na line of its own.mp3' }], [{ ...ONE, kind: 'recording', what: `whodunit 4 item/${'x'.repeat(1000)}.mp3` }]];
  const refused = await Promise.all(bad.map((x) => tell(...x))), still = await lines();
  check("another site's isn't, nor what the radio wouldn't say", refused.every((x) => x === 403 || x === 400) && still.join() === two.join(), [refused, still]);
  await dawn();
  const NAME = 'whodunit 4 OTRR_Whistler_Singles/Whistler 42-05-16 (002) Retribution [“Letter” & more].mp3';
  const each = await Promise.all([{ kind: 'start' }, { kind: 'late', what: 'its schedule' }, { kind: 'late', what: '' }, { kind: 'file', what: 'station' }, { kind: 'sound', what: 'silence 4' }, { kind: 'sound', what: 'start NotSupportedError' }, { kind: 'recording', what: NAME }, { kind: 'archive', what: '' }, { kind: 'slow', what: '' }, { kind: 'locked', what: '' }].map((x) => tell({ ...ONE, ...x })));
  check('each kind of failure has its own, a recording by its name in the Archive', each.every((x) => x === 204) && (await told()).faults.filter((f) => f.n === 1).length >= 10 && (await told()).faults.some((f) => f.what === NAME), [each, await told()]);
  await dawn(); const born = Date.now();
  const many = await Promise.all(Array.from({ length: REPORTS + 10 }, () => tell({ ...ONE, kind: 'slow', what: '' }))), full = (await told()).days[0];
  check('a day takes so many and no more', many.every((x) => x === 204) && full.n === REPORTS, full);
  await sleep(born + (KEPT * DAY - 3) * 1000 - Date.now());
  const kept = await told(), gone = await until(async () => { const { days, faults } = await told(); return !days.length && !faults.length; });
  check('and once its time is up, and no sooner, a day is forgotten', kept.days.some((d) => d.n === REPORTS) && gone, [kept.days, await told()]);
})();

const g = await radio('mission new'); // for the ratings book, below, all the while
const a = await radio('whodunit');
check('someone alone at a station is told one', await until(() => last(a) === '1'), a.told);
const b = await radio('whodunit'), c = await radio('rocket');
check('two at a station are each told two, and someone at another is told one', await until(() => last(a) === '2' && last(b) === '2' && last(c) === '1'), [a.told, b.told, c.told]);
c.tune('whodunit');
check('one who tunes in from another station makes three', await until(() => [a, b, c].every((r) => last(r) === '3')), [a.told, b.told, c.told]);
b.off();
check('one who turns the radio off is gone', await until(() => last(a) === '2' && last(c) === '2'), [a.told, c.told]);
c.tune('');
check('so is one who tunes away', await until(() => last(a) === '1'), a.told);
c.tune('whodunit'); c.tune('rocket'); c.tune('whodunit'); await until(() => last(a) === '2'); await sleep(1400);
check("a dial that's turned to and fro is counted once, where it stops", last(a) === '2' && a.told.length === 6, a.told);
const n = a.told.length; c.tune('../etc'); c.tune('x'.repeat(40)); c.ws.send(new Uint8Array([1, 2])); await sleep(1400);
check('what names no station changes nothing', a.told.length === n && last(a) === '2', a.told);
const stranger = await radio('whodunit', { origin: 'https://somebody-else.test' }), nobody = await fetch(url.replace('ws', 'http'));
check('another site is turned away, and so is a browser that opens the address', !stranger.open && nobody.status === 426, [stranger.open, nobody.status]);
const gone = await radio('whodunit', { quiet: true }), three = await until(() => last(a) === '3');
check('one that goes quiet is let go of, and those that send a word each while are not', three && await until(() => last(a) === '2' && gone.closed, QUIET * 2 + 10) && !a.closed && !c.closed && a.pongs > 3, [three, a.told, gone.closed]);
const crowd = await Promise.all(Array.from({ length: 12 }, () => radio('gramophone'))), within = crowd.filter((r) => r.open);
check('with no room left, one more is turned away, and the rest are counted right', await until(() => within.length === 10 && within.every((r) => last(r) === '10' && r.on === 'gramophone')), [within.length, crowd.map(last)]);
for (const r of [a, c, ...crowd]) if (r.open) r.off();

// The ratings book (book.js). It's the owner's: nobody reads it without the key, from the site's own page.
const ask = (said, { origin = SITE, method = 'POST' } = {}) => fetch(`${url.replace('ws', 'http')}book`, { method, headers: { origin }, ...(method === 'POST' && { body: typeof said === 'string' ? said : JSON.stringify(said) }) });
const read = async (from = 0, to = 1e9) => (await ask({ key: KEY, from, to })).json();
const total = ({ hours }, station) => Object.values(hours).reduce(([ms, came, most], h) => { const [x, y, z] = h[station] || [0, 0, 0]; return [ms + x, came + y, Math.max(most, z)]; }, [0, 0, 0]);
const near = (ms, s, much = .7) => Math.abs(ms / 1000 - s) < much;
const shut = await Promise.all([ask({ key: 'another', from: 0, to: 1 }), ask({ from: 0, to: 1 }), ask('what'), ask('null'), ask({ key: KEY, from: 0, to: 1 }, { origin: 'https://somebody-else.test' }), ask('', { method: 'GET' }), ask({ key: KEY, from: 0, to: 1, more: 'x'.repeat(400) })]), said = await Promise.all(shut.map((r) => r.text()));
check('the ratings book opens to nobody without its key', shut.every((r) => r.status === 403) && said.every((x) => x === ''), [shut.map((r) => r.status), said]);
const odd = await Promise.all([{}, { from: 1 }, { from: '0', to: '9' }, { from: -1, to: 1 }, { from: .5, to: 1 }].map((x) => ask({ key: KEY, ...x }))), right = await ask({ key: KEY, from: 0, to: 1 });
check('and to its key, on the hours it is asked for', odd.every((r) => r.status === 400) && right.status === 200 && right.headers.get('access-control-allow-origin') === SITE, [odd.map((r) => r.status), right.status]);
const before = await read(), named = new Set(Object.values(before.hours).flatMap(Object.keys));
check("a radio that doesn't ask to be in it isn't, though the ticket counts it", [...named].sort().join() === ',mission' && before.first > 0 && before.now.mission === 1 && before.now[''] === 1, before);
const own = await radio('midnight'), d = await radio('midnight new'), e = await radio('midnight new'), f = await radio('laugh new', { quiet: true });
await sleep(1000); f.ws.send('here'); await sleep(1000); f.ws.send('here'); const now = await read();
check('one that does is there while it listens: on which station, and how many', ['midnight', 'laugh', 'mission', ''].map((s) => now.now[s]).join() === '2,1,1,4' && Object.keys(now.now).length === 4 && last(own) === '3', [now, own.told]);
d.tune(''); await sleep(1000); e.off(); await sleep(300); let all = await read();
check("how long each listened is added to its station's, with how many times it was tuned in and the most at once", near(total(all, 'midnight')[0], 5) && total(all, 'midnight').slice(1).join() === '2,2' && total(all, '')[2] === 4, [total(all, 'midnight'), total(all, '')]);
d.tune('rocket new'); await sleep(1500); d.off(); const d2 = await radio('rocket again'); await sleep(1500); d2.tune('laugh new'); await sleep(200); all = await read();
check("a connection made anew goes on with the same listener, and the next station is a tuning in of its own", near(total(all, 'rocket')[0], 3) && total(all, 'rocket').slice(1).join() === '1,1' && total(all, 'laugh')[1] === 2, [total(all, 'rocket'), total(all, 'laugh')]);
d2.off(); own.off(); const lost = await until(() => f.closed, QUIET * 2 + 10); await sleep(1000); all = await read();
check('a phone that loses its signal has listened up to its last word and no longer', lost && near(total(all, 'laugh')[0], 2.2), [lost, total(all, 'laugh')]);
const whole = Object.entries(all.hours).filter(([h]) => +h > all.first + 1 && +h < Math.floor(Date.now() / (HOUR * 1000)) - 1).map(([, h]) => h.mission);
check('one that listens through an hour, and the next, is in each of them, for all of it', whole.length > 1 && whole.every((h) => h && h[0] === HOUR * 1000 && h[1] === 0 && h[2] === 1) && total(all, 'mission')[1] === 1, [whole, all]);
const [h0] = Object.keys(all.hours), some = await read(+h0, +h0 + 1), none = await read(+h0, +h0);
check('only the hours asked for are told, if any, and the first there is', Object.keys(some.hours).join() === h0 && some.first === +h0 && !Object.keys(none.hours).length && none.first === +h0, [some, none]);
// What's new in it is written down ten seconds later, and is there for good: the program is stopped here, and started again.
g.off(); await Promise.all([reports, sleep(11500)]);
await stop(); await start(); const again = await read();
check('the book is kept, whatever becomes of the program', JSON.stringify(Object.keys(again.hours)) === JSON.stringify([...new Set([...Object.keys(all.hours), ...Object.keys(again.hours)])]) && total(again, 'midnight').join() === total(all, 'midnight').join() && total(again, 'mission')[0] > total(all, 'mission')[0] && !Object.keys(again.now).length, [total(again, 'mission'), total(all, 'mission'), again.now]);

await stop();
console.log(failed ? `${failed} checks of the program failed` : 'all the checks of the listener count, the ratings book and the error reports passed');
process.exit(failed ? 1 : 0);
