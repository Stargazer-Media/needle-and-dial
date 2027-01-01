// src/page/02-pages.js, part of the page's own script (audit M9): the site's other pages, which in the app lie over the radio.
// SPDX-License-Identifier: MPL-2.0
/* About, Updates, Stations, the app's and the fine print. The app is one window, where a page that took the radio's place turned it
   off (the owner, 27 Dec 2026). There, each lies over the radio instead: in a frame, under a bar that says what's on and has the
   way back, with the radio playing on. Which page it is goes in the browser's history (over), as one entry however many are
   read, so that a phone's Back, or a swipe from its edge, closes it as Close and Escape do. A page the app is opened on, by
   a link from elsewhere, sends it here to do the same (tools/site_pages.py). */
const OVER = $('#over'), UNDER = { y: 0, at: null }; // the sheet they're on; and the radio's page: how far down it was, and the place on it to go to
const PAGE_SAY = 700, PAGE_WAIT = 20000; // ms before it says it's getting one, and that it couldn't
const pageLinks = () => [...document.querySelectorAll('a[href]')].filter((a) => /^[\w-]+(#|$)/.test(a.getAttribute('href'))); // a page's address is its name alone
const addressOf = (href) => href.split(/[?#]/)[0].replace(/\.html$/, ''); // the site answers to that too, as in older links
const pageLink = (href) => [...pageLinks(), ...document.querySelectorAll('.follow a[href="feed.xml"]')].find((a) => addressOf(a.href) === addressOf(href)); // the radio's own link to it: only a page that has one opens here, and the RSS feed, which has a page's look (tools/feed.py)
const plain = (e) => !(e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey); // a press that asks for no window or tab of its own
// Under a sheet that lies over it, the page can't scroll, and what its scrollbar took stays empty, so nothing on it moves.
function holdPage() {
  const { style, classList, clientWidth } = document.documentElement, on = !!$('dialog[open]');
  if (on !== classList.contains('under')) { style.paddingRight = on ? innerWidth - clientWidth + 'px' : ''; classList.toggle('under', on); }
}
// Opens it, or goes to it from another that's open; true if it's one of the site's pages, and the browser can. again: it's
// in the history already.
function openPage(href, again) {
  const link = pageLink(href); let frame = OVER.querySelector('iframe');
  if (!link || !OVER.showModal) return false;
  const name = link.textContent || link.getAttribute('aria-label'), key = addressOf(link.getAttribute('href')), was = frame && frame.contentDocument, t0 = performance.now(); let doc = was;
  if (frame && OVER.dataset.key === key) { const there = frame.contentWindow; if (/#./.test(href)) there.location.replace(href); else there.scrollTo(0, 0); return true; }
  const note = (say) => { if ($('#overNote').textContent !== say) $('#overNote').textContent = say; };
  dlog(`${name}, over the radio`); note('');
  if (!OVER.open) {
    UNDER.y = scrollY; UNDER.at = null;
    if (!again) history.pushState({ over: link.href }, '');
    OVER.showModal(); holdPage();
  } else if (!again) history.replaceState({ over: link.href }, '');
  if (frame) frame.contentWindow.location.replace(href); else { frame = document.createElement('iframe'); frame.src = href; OVER.append(frame); }
  frame.title = name; OVER.setAttribute('aria-label', name); OVER.dataset.key = key; // whose inks it's in while the page comes (page_css in tools/ndlib.py)
  const look = () => { // is it there? It's shown as soon as it begins to be, not once its last picture is in
    const d = frame.contentDocument, ms = performance.now() - t0;
    if (d && d !== doc && d.URL !== 'about:blank' && (d.body || d.querySelector('channel'))) { doc = d; clearInterval(openPage.t); overPage(d); frame.className = 'in'; frame.contentWindow.focus(); return; }
    if (d && (doc !== was || ms < PAGE_WAIT)) { if (ms > PAGE_SAY) note('Getting the page…'); return; }
    clearInterval(openPage.t); frame.remove(); dlog(`${name} didn’t come`); // too late; or no document of ours: it's the browser's, that says it can't be had
    note(navigator.onLine === false ? 'This device is offline, so the page can’t be shown.' : 'The page didn’t come. Close this, and try again in a while.');
  };
  clearInterval(openPage.t); openPage.t = setInterval(look, 30); frame.onload = look;
  return true;
}
// What's pressed in the page: a link to another opens it in the same frame; one to the radio, or to a place on its page, goes
// back there, and one to a station, as a post on Updates has, tunes in to it as well; any other takes a window of its own. And
// a press, a key or a scroll in it counts as one on the radio's page: for the sleep timer, and for a radio the phone or
// browser paused.
function overPage(d) {
  for (const [ev, as] of [['pointerdown', 'pointerdown'], ['keydown', 'pointerdown'], ['wheel', 'wheel']]) d.addEventListener(ev, () => document.dispatchEvent(new Event(as)), { capture: true, passive: true });
  d.addEventListener('keydown', (e) => { if (e.key === 'Escape') closePage(); });
  d.addEventListener('click', (e) => {
    const a = e.target.closest('a[href]');
    if (!a || !plain(e)) return;
    if (a.href.split('#')[0] === new URL('./', location.href).href) { const S = linkedStation(a.hash); e.preventDefault(); closePage(S ? '#radio' : a.hash); if (S) tuneIn(S); } else if (openPage(a.href)) e.preventDefault(); else a.target = /^http/.test(a.protocol) ? '_blank' : '_top';
  });
}
function closePage(hash = '') {
  if (hash === '#log') openLog(true);
  UNDER.at = document.getElementById(hash.slice(1));
  if (UNDER.at) { UNDER.at.scrollIntoView({ behavior: 'instant' }); UNDER.y = scrollY; }
  OVER.close();
}
const putBack = () => scrollTo({ top: UNDER.y, behavior: 'instant' });
OVER.addEventListener('close', () => { // however it came to: Back and Escape close it by themselves
  const { at } = UNDER;
  clearInterval(openPage.t); for (const f of OVER.querySelectorAll('iframe')) f.remove();
  holdPage(); putBack();
  if (at) { at.tabIndex = -1; at.focus({ preventScroll: true }); at.addEventListener('blur', () => at.removeAttribute('tabindex'), { once: true }); }
  if (history.state && history.state.over) history.back(); else UNDER.at = null;
});
$('#overShut').addEventListener('click', () => closePage());
addEventListener('popstate', (e) => {
  if (e.state && e.state.over) { openPage(e.state.over, true); return; }
  if (OVER.open) OVER.close();
  if (UNDER.at) { UNDER.at = null; requestAnimationFrame(putBack); } // the browser has just put the page back where it was before
  freshen();
});
if (APP.matches) {
  const at = history.state && history.state.over, named = /^#([\w-]+)\.html$/.exec(location.hash);
  if (at) openPage(at, true); // loaded again with a page over it
  else if (named) { history.replaceState(null, '', location.pathname + location.search); openPage(new URL(named[1], location.href).href); }
}
document.addEventListener('click', (e) => { const a = APP.matches && e.target.closest('a[href]'); if (a && plain(e) && openPage(a.href)) e.preventDefault(); });
