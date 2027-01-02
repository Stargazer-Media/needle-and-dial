// src/page/19-popup.js, part of the page's own script (audit M9): the pop-up that says what's new, once: every new station and every major feature, from the moment it goes live.
// SPDX-License-Identifier: MPL-2.0
/* What's new, in a box over the radio (the owner, 27 Dec 2026). An update in src/updates.json that has one (popup; which have
   to is in docs/adding-a-station.md) shows it to whoever opens the page on its day, or has it open already as it goes
   live, if they knew the site before (the owner, 28 Dec): not on a first visit (POP_FIRST), nor to anyone who first came once
   its day had begun, to whom it was never new. A day is the most it shows for (the owner, 28 Dec; POP_DAYS, in
   tools/site_pages.py): one left up after that goes by itself. Once closed, it never comes back in that browser. The
   radio plays on under it.
   A station's waits until the station is on this page's dial, which it comes on by itself at its first minute: one whose
   launch slips says nothing until then, and nothing at all once its day is over. A feature comes with a new build of the
   page, and to a page left open since before its first week was drafted so does a station. A page that's playing hears of
   those from version.json (checkBuild, in src/page/18-events.js), and its pop-up offers to load the new build; one that's
   off has loaded it by itself. */
const POP = $('#pop'), POPUPS = JSON.parse($('#popups').textContent);
const POP_QUIET = 5000, POP_MEANT = 600, POP_READ = 60000, POP_FIRST = 12 * 3600; // ms: how long nobody has touched the page before one comes up on it; how soon after it's drawn a press was still meant for what it covers; and how long nobody has touched it before one whose day is over goes, as somebody may be reading it. And in seconds, how long after somebody first came it's still their first visit: a radio is left on for hours, and a phone keeps a page open for weeks
const POP_TRY = (QS.get('popup') || '').split(',').filter(Boolean); // ?popup=840 shows that one now, and ?popup=840,pirates both, whatever the date, to anyone and as often as a new tab asks, to look it over before its day
const POPPED = { up: [], at: 0, touched: -Infinity, beside: false }; // the ones in the box, when it was first drawn, when the page was last touched, and whether that was beside the box
// The names of those closed, kept in the browser. On a preview, whose storage is the live site's own, in a rehearsal by a
// clock moved on, and for one asked for by name, only while the tab is open: trying one out doesn't use it up.
const POP_KEY = 'needle-dial.popups', CLOSED = new Set(), popStore = () => (PREVIEW || TEST_SHIFT || POP_TRY.length ? sessionStorage : localStorage);
function closedPops() { try { const v = JSON.parse(popStore().getItem(POP_KEY) || '[]'); if (Array.isArray(v)) for (const id of v) CLOSED.add(id); } catch (e) {} return CLOSED; }
// Those to show now, the newest first: this page's own, and any only a newer build has.
function popsDue() {
  const t = nowS(), live = (p) => CAME < p.at && CAME < t - POP_FIRST && p.at <= t && t < p.until, shut = closedPops();
  const own = POPUPS.filter((p) => (POP_TRY.length ? POP_TRY.includes(p.id) : live(p) && p.stations.every((k) => STATIONS.some((S) => S.key === k))));
  const newer = POP_TRY.length ? [] : UPDATE.popups.filter((p) => live(p) && !own.some((x) => x.id === p.id)).map((p) => ({ ...p, newer: true }));
  return [...own, ...newer].filter((p) => !shut.has(p.id)).sort((a, b) => b.at - a.at);
}
const popStamp = (S) => `<button type="button" data-tune="${S.key}" data-key="${S.key}"><span class="sr">Tune in to </span><b>${S.call}</b> <span class="kf1">${esc(S.fRest)}</span> <span class="kl">${esc(nameOf(S))}</span></button>`;
const marked = (t) => esc(t).replace(/\*([^*]+)\*/g, '<i>$1</i>'); // a show's title is written *so* there
// One's words, and under or beside them its stations' posters, a press on which tunes in (840's two share a frequency, and
// so a press), or its link to the feature on this page. More than two are a sheet of stamps, as the presets are, and so are
// any at all in a box of three: posters would push the third's title out of sight, and closing the box closes all three.
function popHTML(p, i, all) {
  const at = new Map(), full = all.length > 2;
  for (const S of p.newer ? [] : p.stations.map((k) => STATIONS_ALL.find((x) => x.key === k))) at.set(full ? S.key : S.fLabel, [...(at.get(full ? S.key : S.fLabel) || []), S]);
  const many = full || at.size > 2, posters = [...at.values()].map((on) => (many ? popStamp((!full && stationAt(on[0].band, on[0].f)) || on[0]) : `<button type="button" class="pop-tune near" data-tune="${on[0].key}"><span class="pop-on">${on.map((S) => `<span class="rp" data-key="${S.key}"><b>${S.call}</b> <i>${esc(S.fLabel)}</i></span>`).join(' ')}</span> <span class="pop-go">Tune in</span></button>`));
  const more = p.newer ? '<p>This comes with a new version of the site, which loads when you next turn the radio off. Loading it now turns the radio off.</p><button type="button" class="pop-go" data-load>Load it now</button>'
    : p.link ? `<a class="pop-go" href="${esc(p.link[1])}">${esc(p.link[0])}</a>` : '';
  return `<section><div class="pop-say"><h2 id="pop-h${i}" tabindex="-1">${marked(p.title)}</h2><p id="pop-p${i}">${marked(p.text)}</p>${more}</div>${posters.length ? `<div class="pop-st${many ? ' presets' : ''}">${posters.join('')}${many ? `<p class="pop-how">Press ${posters.length > 1 ? 'one' : 'it'} to tune in.</p>` : ''}</div>` : ''}</section>`;
}
function popLong() { // whether there's more than the window has room for, asked without the room at the end that being long gives it
  POP.classList.remove('long');
  POP.classList.toggle('long', POP.open && [...POP.querySelectorAll('#popIn,.pop-say')].some((e) => e.scrollHeight > e.clientHeight + 1));
}
function popUp() {
  if (POP.open && !POP_TRY.length && POPPED.up.every((p) => p.until <= nowS()) && performance.now() - Math.max(POPPED.at, POPPED.touched) > POP_READ) { dlog('the pop-up: its day is over'); POP.close(); return; }
  if ($('dialog[open]') || document.hidden || !POP.showModal || performance.now() - POPPED.touched < POP_QUIET || document.documentElement.matches(':active')) return;
  if (LATE.size) stationsBack(); // a station whose first minute it is comes on the dial first, so its pop-up and the day's others are one box, not two in turn (audit A19, 29 Dec 2026)
  const due = popsDue();
  if (!due.length) return;
  POPPED.up = due; POPPED.at = Infinity; // not drawn yet, which a slow phone can take longer over than POP_MEANT
  $('#popIn').innerHTML = due.map(popHTML).join('');
  POP.setAttribute('aria-labelledby', due.map((p, i) => 'pop-h' + i).join(' ')); POP.setAttribute('aria-describedby', due.map((p, i) => 'pop-p' + i).join(' '));
  POP.classList.toggle('many', due.length > 1); POP.classList.toggle('full', due.length > 2);
  POP.showModal(); holdPage(); popLong(); $('#pop-h0').focus(); $('#popIn').scrollTop = 0; // on its title, not a button: a key meant for the radio presses nothing
  requestAnimationFrame(() => setTimeout(() => { POPPED.at = performance.now(); }));
  dlog(`the pop-up: ${due.map((p) => p.title + (p.newer ? ' (in a newer build)' : '')).join('; ')}`);
}
// Keeps the ones in the box as closed. It's done on the press itself too, as the browser says the box has closed only with
// its next frame, and a link's page may have opened by then.
function keepClosed() {
  closedPops(); for (const p of POPPED.up) CLOSED.add(p.id);
  try { popStore().setItem(POP_KEY, JSON.stringify([...CLOSED])); } catch (e) {} // a browser that keeps nothing: closed until the page is next loaded
}
const besidePop = (e, box = POP) => { const r = box.getBoundingClientRect(); return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom; };
POP.addEventListener('pointerdown', (e) => { POPPED.beside = besidePop(e); });
POP.addEventListener('click', (e) => {
  if (performance.now() - POPPED.at < POP_MEANT) { e.preventDefault(); return; }
  const b = e.target.closest('button,a');
  if (!b) { if (POPPED.beside && besidePop(e)) POP.close(); return; } // a press beside the box closes it, but not the end of a drag that began in it
  if ('load' in b.dataset) { location.reload(); return; } // it's up again on the new page, with its stations to tune in
  keepClosed(); POP.close();
  if (b.dataset.tune) tuneIn(STATIONS_ALL.find((S) => S.key === b.dataset.tune));
});
POP.addEventListener('close', () => { // however it came to: Escape and a phone's Back close it by themselves
  holdPage(); keepClosed();
  dlog('the pop-up: closed'); freshen();
});
addEventListener('storage', (e) => { if (POP.open && e.key === POP_KEY && closedPops() && POPPED.up.every((p) => CLOSED.has(p.id))) POP.close(); }); // closed in another tab
for (const ev of ['pointerdown', 'pointerup', 'keydown', 'wheel', 'touchmove']) addEventListener(ev, () => { POPPED.touched = performance.now(); }, { capture: true, passive: true });
addEventListener('resize', popLong); document.fonts.ready.then(popLong);
document.addEventListener('visibilitychange', popUp);
setInterval(popUp, 5000);
