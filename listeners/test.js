// SPDX-License-Identifier: MPL-2.0
// The listener count, run here as Cloudflare runs it (wrangler's own runtime): npm ci && npm test, in listeners/
import { spawn } from 'node:child_process';

const SITE = 'https://needleanddial.com', sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const QUIET = 4; // seconds, here, and room for 12
const dev = spawn('node_modules/.bin/wrangler', ['dev', '--port', '0', '--var', `QUIET:${QUIET}`, '--var', 'ROOM:12', '--persist-to', '/tmp/nd-listeners', '--show-interactive-dev-session=false'], { cwd: import.meta.dirname, detached: true, env: { ...process.env, WRANGLER_SEND_METRICS: 'false' } });
let out = '';
const url = await new Promise((ok, no) => {
  for (const s of [dev.stdout, dev.stderr]) s.on('data', (d) => { out += d; const m = /Ready on (http:\/\/[\w.:]+)/.exec(out); if (m) ok(m[1].replace('http', 'ws') + '/'); });
  dev.on('exit', () => no(new Error(`wrangler dev stopped: ${out}`))); setTimeout(() => no(new Error(`wrangler dev didn't start: ${out}`)), 30000);
});
let failed = 0;
const check = (name, ok, detail) => { if (!ok) failed++; console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${ok ? '' : `: ${JSON.stringify(detail)}`}`); };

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

const a = await radio('whodunit'); await sleep(1400);
check('someone alone at a station is told one', last(a) === '1', a.told);
const b = await radio('whodunit'), c = await radio('rocket'); await sleep(1400);
check('two at a station are each told two, and someone at another is told one', last(a) === '2' && last(b) === '2' && last(c) === '1', [a.told, b.told, c.told]);
c.tune('whodunit'); await sleep(1400);
check('one who tunes in from another station makes three', [a, b, c].every((r) => last(r) === '3'), [a.told, b.told, c.told]);
b.off(); await sleep(1400);
check('one who turns the radio off is gone', last(a) === '2' && last(c) === '2', [a.told, c.told]);
c.tune(''); await sleep(1400);
check('so is one who tunes away', last(a) === '1', a.told);
c.tune('whodunit'); c.tune('rocket'); c.tune('whodunit'); await sleep(1400);
check("a dial that's turned to and fro is counted once, where it stops", last(a) === '2' && a.told.length === 6, a.told);
const n = a.told.length; c.tune('../etc'); c.tune('x'.repeat(40)); c.ws.send(new Uint8Array([1, 2])); await sleep(1400);
check('what names no station changes nothing', a.told.length === n && last(a) === '2', a.told);
const stranger = await radio('whodunit', { origin: 'https://somebody-else.test' }), nobody = await fetch(url.replace('ws', 'http'));
check('another site is turned away, and so is a browser that opens the address', !stranger.open && nobody.status === 426, [stranger.open, nobody.status]);
const gone = await radio('whodunit', { quiet: true }); await sleep(1400);
const three = last(a); await sleep(QUIET * 2000 + 1500);
check('one that goes quiet is let go of, and those that send a word each while are not', three === '3' && last(a) === '2' && gone.closed && !a.closed && !c.closed && a.pongs > 3, [three, a.told, gone.closed]);
const crowd = await Promise.all(Array.from({ length: 12 }, () => radio('gramophone'))); await sleep(1400);
check('with no room left, one more is turned away, and the rest are counted right', crowd.filter((r) => r.open).length === 10 && crowd.filter((r) => r.open).every((r) => last(r) === '10' && r.on === 'gramophone'), [crowd.filter((r) => r.open).length, crowd.map(last)]);
for (const r of [a, c, ...crowd]) if (r.open) r.off();
process.kill(-dev.pid);
console.log(failed ? `${failed} checks of the listener count failed` : 'all the checks of the listener count passed');
process.exit(failed ? 1 : 0);
