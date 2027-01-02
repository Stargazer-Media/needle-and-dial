// SPDX-License-Identifier: MPL-2.0
// Puts the listener count, which takes the radio's error reports too, on the site's Cloudflare account and tries it there:
// node deploy.js [--preview], in listeners/, after npm ci, with the account's key in CLOUDFLARE_API_TOKEN
// (.github/workflows/listeners.yml; docs/listeners.md).
// --preview puts it there under a name of its own, which a branch's preview uses.
//
// Anyone can read this repository's logs, so nothing of the account's is printed: not its name, its number, nor the address
// it gives its programs if that isn't the site's.
import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';

const { url, listeners } = JSON.parse(readFileSync(new URL('../src/site.json', import.meta.url), 'utf8'));
const [, NAME, HOME] = /^wss:\/\/([a-z0-9-]+)\.([a-z0-9-]+)\.workers\.dev\/$/.exec(listeners) || [];
const name = process.argv.includes('--preview') ? `${NAME}-preview` : NAME, at = `wss://${name}.${HOME}.workers.dev/`;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms)), hide = [];
const clean = (s) => hide.reduce((t, x) => t.replaceAll(x, '…'), String(s)).replace(/[\w.+-]+@[\w-]+\.[\w.]+/g, '…');
function stop(why) { console.log(`::error::${clean(why)}`); process.exit(1); }
async function cloudflare(path, body) {
  const r = await fetch(`https://api.cloudflare.com/client/v4${path}`, { method: body ? 'PUT' : 'GET', body: body && JSON.stringify(body), headers: { authorization: `Bearer ${process.env.CLOUDFLARE_API_TOKEN}`, 'content-type': 'application/json' } });
  const { success, result, errors } = await r.json().catch(() => ({}));
  return { ok: !!success, result, code: errors && errors[0] ? errors[0].code : 0, why: errors && errors[0] ? `${errors[0].code}, ${errors[0].message}` : `HTTP ${r.status}` };
}

if (!HOME) stop('listeners, in src/site.json, is not an address at workers.dev');
if (!process.env.CLOUDFLARE_API_TOKEN) stop('no key: the repository has no secret named CLOUDFLARE_API_TOKEN, or this run is not given it');
const accounts = await cloudflare('/accounts');
if (!accounts.ok) stop(`Cloudflare doesn't take the key: ${accounts.why}`);
if (accounts.result.length !== 1) stop(`the key opens ${accounts.result.length} accounts, and this needs one that opens only the site's`);
const [{ id, name: owner }] = accounts.result; hide.push(id, owner);

// The account's own part of the address, which all its programs share: the site's name, asked for if it has none yet.
const home = await cloudflare(`/accounts/${id}/workers/subdomain`);
if (home.code === 10007) {
  const made = await cloudflare(`/accounts/${id}/workers/subdomain`, { subdomain: HOME });
  if (!made.ok) stop(`the account can't have ${HOME}.workers.dev: ${made.why}`);
  console.log(`The account has its address now: ${HOME}.workers.dev`);
} else if (!home.ok) stop(`Cloudflare doesn't say the account's address: ${home.why}`);
else if (home.result.subdomain !== HOME) { hide.push(home.result.subdomain); stop(`the account has an address already, and it isn't ${HOME}.workers.dev, which src/site.json has`); }

const put = spawnSync('node_modules/.bin/wrangler', ['deploy', '--name', name], { cwd: import.meta.dirname, encoding: 'utf8', env: { ...process.env, CLOUDFLARE_ACCOUNT_ID: id, WRANGLER_SEND_METRICS: 'false', NO_COLOR: '1' } });
console.log(clean(put.stdout + put.stderr).trim());
if (put.status !== 0) stop("Cloudflare didn't take the program: the lines above say why");

// Two radios on a station that isn't one, and each is told of two; the error reports' counts, for whoever asks; and the ratings
// book, which stays shut to whoever hasn't its key. A new address takes a few minutes to answer.
const radio = () => new Promise((ok, no) => {
  const ws = new WebSocket(at, { headers: { origin: new URL(url).origin } }), t = setTimeout(() => { ws.close(); no(new Error('no answer')); }, 15000);
  ws.onopen = () => ws.send('test'); ws.onerror = () => { clearTimeout(t); no(new Error('no connection')); };
  ws.onmessage = ({ data }) => { if (data === 'test 2') { clearTimeout(t); ws.close(); ok(); } };
});
const counts = async () => {
  const r = await fetch(`${at.replace('wss', 'https')}faults`, { signal: AbortSignal.timeout(15000) });
  if (!r.ok || !Array.isArray((await r.json()).faults)) throw new Error(`no counts of the error reports: HTTP ${r.status}`);
};
const shut = async () => {
  const r = await fetch(`${at.replace('wss', 'https')}book`, { method: 'POST', headers: { origin: new URL(url).origin }, body: '{"key":"none","from":0,"to":1}', signal: AbortSignal.timeout(15000) });
  if (r.status !== 403) throw new Error(`the ratings book isn't shut to whoever hasn't its key: HTTP ${r.status}`);
};
for (let n = 1; ; n++) {
  const wrong = (await Promise.allSettled([radio(), radio(), counts(), shut()])).find((x) => x.status !== 'fulfilled');
  if (!wrong) break;
  if (n === 20) stop(`it's there, but ${at} doesn't do as it should: ${wrong.reason.message}`);
  await sleep(15000);
}
console.log(`It counts: two radios at ${at} were each told of two, it gives the counts of the error reports, and the ratings book is shut to whoever hasn't its key.`);
