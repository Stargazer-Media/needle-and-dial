// SPDX-License-Identifier: MPL-2.0
// The listener count, and the radio's error reports, run here as Cloudflare runs them (wrangler's own runtime): npm ci &&
// npm test, in listeners/
import { spawn } from 'node:child_process';

const SITE = 'https://needleanddial.com', sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const QUIET = 4; // seconds, here, and room for 12
const DAY = 6, KEPT = 2, REPORTS = 20; // a day of six seconds, whose error reports are kept for two
const dev = spawn('node_modules/.bin/wrangler', ['dev', '--port', '0', '--var', `QUIET:${QUIET}`, '--var', 'ROOM:12', '--var', `DAY:${DAY}`, '--var', `KEPT:${KEPT}`, '--var', `REPORTS:${REPORTS}`, '--persist-to', '/tmp/nd-listeners', '--show-interactive-dev-session=false'], { cwd: import.meta.dirname, detached: true, env: { ...process.env, WRANGLER_SEND_METRICS: 'false' } });
let out = '';
const url = await new Promise((ok, no) => {
  for (const s of [dev.stdout, dev.stderr]) s.on('data', (d) => { out += d; const m = /Ready on (http:\/\/[\w.:]+)/.exec(out); if (m) ok(m[1].replace('http', 'ws') + '/'); });
  dev.on('exit', () => no(new Error(`wrangler dev stopped: ${out}`))); setTimeout(() => no(new Error(`wrangler dev didn't start: ${out}`)), 30000);
});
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

await reports;

process.kill(-dev.pid);
console.log(failed ? `${failed} checks of the program failed` : 'all the checks of the listener count and the error reports passed');
process.exit(failed ? 1 : 0);
