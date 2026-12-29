// src/page/02-app.js, part of the page's own script (audit M9): the site as an app: its install button, and the copy the installed app keeps.
// SPDX-License-Identifier: MPL-2.0
/* Needle & Dial put on a phone or a computer as an app (docs/app.md). Under How it works, the page says how, for each
   kind of device; the app itself shows something else there (the style's app-out and app-in). It comes ahead of the
   page's weeks (next) so as not to miss a browser's offer to install, which it makes when it likes. */
const APP = matchMedia('(display-mode: standalone)'); // whether this is the app: a window of its own, or one opened from a home screen
const KEEP = __KEEP__; // whether the app keeps a copy of the site (offline, in src/site.json)
// Only browsers built on Chromium make an offer (Chrome, Edge, Brave, Samsung's), and only where the app isn't there
// already. It's kept for the button, which shows once there's one to press for; each offer is good for one press.
let OFFER = null;
const offered = (e) => { OFFER = e; $('#appGet').hidden = !e; };
addEventListener('beforeinstallprompt', (e) => { e.preventDefault(); offered(e); });
$('#appGet').addEventListener('click', async () => {
  const e = OFFER;
  if (!e) return;
  OFFER = null;
  try { await e.prompt(); dlog('installing the app: ' + (await e.userChoice).outcome); } catch (err) { dlog('installing the app: ' + err.message); }
  if (!OFFER) offered(null); // turned down, the browser may have made another by now
});
addEventListener('appinstalled', () => {
  dlog('installed as an app'); offered(null); keepSoon();
  $('#appSay').textContent = 'Needle & Dial is installed, with your other apps. You can close this tab.'; $('#appSay').hidden = false; tell($('#appSay').textContent);
  $('#appHow').hidden = true; // how to install it, done
});
// The app keeps a copy of the site on the device, so that it opens with no connection: src/sw.js, which says why no one
// else does. The first is asked for ten seconds on, since the radio's first program may still be loading; from then on
// the browser itself looks for a new build's each time the app opens. One that didn't come whole is tried again the next
// time, and the copy before it stays. A browser that can't keep one (an iPhone's before iOS 27, Firefox) says so in the
// log, and its app needs a connection to open.
function keepSoon() {
  const box = navigator.serviceWorker;
  if (!KEEP || !box || keepSoon.t) return;
  let on = null, last = null;
  const follow = (r) => {
    if (on) return;
    on = r;
    const take = () => {
      const w = r.installing;
      if (!w || w === last) return; // the first is there already, and then announced too
      last = w;
      dlog('the app is taking a copy of the site');
      w.addEventListener('statechange', () => { if (w.state === 'activated') dlog('the app has its new copy of the site'); else if (w.state === 'redundant') dlog('the copy of the site didn’t come whole'); });
    };
    if (r.active) dlog('the app has its copy of the site');
    take(); r.addEventListener('updatefound', take);
  };
  box.getRegistration().then((r) => { if (r && r.scope === new URL('./', location.href).href) follow(r); }).catch(() => {}); // a preview's page can find the site's
  keepSoon.t = setTimeout(() => box.register('sw.js').then(follow).catch((e) => dlog(`the app keeps no copy of the site here: ${e.message}`)), 10000);
}
if (APP.matches) { dlog('running as an app'); keepSoon(); }

