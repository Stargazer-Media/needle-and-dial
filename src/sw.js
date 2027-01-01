// SPDX-License-Identifier: MPL-2.0
// The app's copy of the site (docs/app.md): the service worker that lets Needle & Dial, put on a phone or a computer as
// an app, open with no connection, or with one too slow to wait for. Only the installed app asks for it
// (src/page/02-app.js), so someone listening in a browser has no worker and no copy. tools/app.py writes the build's
// list of files in where it says COPY, and the whole beside the page, as sw.js.
//
// It must never come between the radio and its sound. A phone puts a worker to sleep once its app is in the background,
// and what the page asks for through a sleeping worker doesn't come until the app is opened again. So, as it's installed,
// it hands the browser rules for what to fetch without it (static routes): everything the radio plays, and everything it
// asks for while it plays. A browser that takes no such rules gets no worker, and its app needs a connection to open.
if (!self.InstallEvent || !InstallEvent.prototype.addRoutes) throw new Error('this browser has no static routes'); // Safari before 27 has neither

const COPY = __COPY__; // its name, and its files, each with the first 16 digits of its SHA-256; no files where the copy is switched off (offline, in src/site.json)
const HOME = new URL('./', location.href), OURS = COPY.name.slice(0, COPY.name.lastIndexOf(':') + 1); // this folder's copies, a preview's apart from the site's
const WAIT = 4000, RELOAD_WAIT = 15000; // ms

const at = (path) => new URLPattern({ protocol: HOME.protocol.slice(0, -1), hostname: HOME.hostname, port: HOME.port, pathname: HOME.pathname + path });
const site = (urlPattern) => ({ condition: { urlPattern }, source: 'network' });
const copy = (path) => ({ condition: { urlPattern: at(path) }, source: { cacheName: COPY.name } }); // and from the site what the copy hasn't got
const ROUTES = [ // the first that fits counts
  site(new URLPattern({ hostname: '{*.}?archive.org' })), // the recordings
  site(new URLPattern({ hostname: '{*.}?cloudflareinsights.com' })), // the visit counter (src/count.js), whose last word comes as the app goes to the background
  { condition: { requestMethod: 'HEAD' }, source: 'network' }, // the clock's look at the site's time
  ...['weeks/*', 'parts/*', 'jukebox/*'].map(copy), // the schedule: each file is named by what's in it, so the copy's is the site's
  copy('audio/announcements/*/trouble.mp3'), // each station's "please stand by", for when nothing else will play
  ...['audio/*', 'version.json', 'icons/*', 'preview/*'].map((path) => site(at(path))),
  { condition: { requestMode: 'navigate' }, source: 'fetch-event' }, // a page: the worker's to answer, below
];

const sha = async (body) => [...new Uint8Array(await crypto.subtle.digest('SHA-256', body))].map((b) => b.toString(16).padStart(2, '0')).join('').slice(0, 16);

// One file into the copy: from the build's before if it hasn't changed, or else from the site. Only the very file the
// build listed counts: while a new build goes up, the site can still be giving out one of the old one's.
async function keep(cache, olds, path, want) {
  if (await cache.match(path)) return; // there since a try that was cut short
  for (const from of [...olds.map((old) => () => old.match(path)), () => fetch(path, { cache: 'no-cache' })]) {
    const r = await from(), body = r && r.ok ? await r.arrayBuffer() : null;
    if (body && await sha(body) === want) return cache.put(path, new Response(body, { headers: { 'Content-Type': r.headers.get('Content-Type') || '' } }));
  }
  throw new Error(`${path} didn't come, or isn't this build's`);
}

self.addEventListener('install', (e) => {
  const rules = COPY.files.length ? e.addRoutes(ROUTES) : null;
  e.waitUntil((async () => {
    await rules; // no rules, no worker
    if (COPY.files.length) {
      const olds = await Promise.all((await caches.keys()).filter((name) => name.startsWith(OURS) && name !== COPY.name).map((name) => caches.open(name)));
      const cache = await caches.open(COPY.name);
      for (const [path, want] of COPY.files) await keep(cache, olds, path, want); // one at a time: the radio may be playing
    }
    await self.skipWaiting(); // the build before's worker goes at once; the page on the screen needs nothing of it
  })());
});

self.addEventListener('activate', (e) => e.waitUntil((async () => {
  for (const name of await caches.keys()) if (name.startsWith(OURS) && (name !== COPY.name || !COPY.files.length)) await caches.delete(name);
  if (!COPY.files.length) await self.registration.unregister();
  else if (self.registration.navigationPreload) await self.registration.navigationPreload.enable(); // so a page is asked for while the worker is still waking
})()));

// What's left for the worker: the site's pages, their typeface and their posters, by their addresses without any query, nor
// the .html that an older link to a page has.
// Each comes from the site, and from the copy if the site can't be reached, has none to give or takes too long; a page
// from the copy takes the rest of what it needs from there too, without waiting. A reload waits longer: the listener, or
// the page (checkBuild), has asked for the newest.
const PATHS = new Set(COPY.files.map(([path]) => new URL(path, HOME).pathname));
let away = false; // the page on the screen came from the copy
self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url), path = url.pathname.replace(/\.html$/, '');
  if (e.request.method === 'GET' && url.origin === HOME.origin && PATHS.has(path)) e.respondWith(answer(e, path));
});
async function answer(e, path) {
  const page = e.request.mode === 'navigate', kept = async () => (await caches.open(COPY.name)).match(path);
  if (away && !page) { const r = await kept(); if (r) return r; }
  const asked = (async () => (await e.preloadResponse) || fetch(e.request))();
  e.waitUntil(asked.catch(() => {}));
  const late = new Promise((ok) => setTimeout(ok, page && e.request.cache !== 'default' ? RELOAD_WAIT : WAIT));
  const r = await Promise.race([asked.catch(() => null), late]);
  if (r && (r.ok || r.type === 'opaqueredirect')) { if (page) away = false; return r; }
  const k = await kept();
  if (k && page) away = true;
  return k || asked;
}
