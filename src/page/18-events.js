// src/page/18-events.js, part of the page's own script (audit M9): the events: keys, presses, holds, the dial, a tap, a new build, the preview.
// SPDX-License-Identifier: MPL-2.0
/* ---------- Events ---------- */
$('#power').addEventListener('click', () => power());
for (const b of BANDS) $('#b' + b).addEventListener('click', () => switchBand(b));
$('#tHi').addEventListener('click', () => setTone('hifi'));
$('#tAm').addEventListener('click', () => setTone('am'));
$('#sleepSet').addEventListener('click', (e) => { const b = e.target.closest('button[data-sleep]'); if (b) setSleep(b.dataset.sleep); });
$('#seekUp').addEventListener('click', () => seek(1));
$('#seekDn').addEventListener('click', () => seek(-1));
$('#undo').addEventListener('click', undoPreset);
$('#linkUse').addEventListener('click', useLinkedBank);
$('#linkKeep').addEventListener('click', keepMyBank);
$('#presetReset').addEventListener('click', resetBank);
$('#presetShare').addEventListener('click', shareBank);
// A press tunes; a hold saves (and the click that ends it doesn't tune). The hold is 0.9 s on a touch screen, long
// enough that a thumb resting on a key doesn't save over it, and 0.65 s with a mouse; the key sinks as it runs, and
// a scroll that starts on a key cancels it.
const HOLD = { timer: 0, saved: false, at: 0, key: null };
function holdEnd() { clearTimeout(HOLD.timer); if (HOLD.key) HOLD.key.classList.remove('holding'); HOLD.key = null; }
$('#presets').addEventListener('pointerdown', (e) => {
  const b = e.target.closest('button[data-slot]'); if (!b) return;
  holdEnd(); HOLD.saved = false;
  const ms = e.pointerType === 'mouse' ? 650 : 900;
  b.style.setProperty('--hold', ms + 'ms'); b.classList.add('holding'); HOLD.key = b;
  HOLD.timer = setTimeout(() => { holdEnd(); HOLD.saved = true; HOLD.at = performance.now(); savePreset(+b.dataset.slot); }, ms);
});
for (const ev of ['pointerup', 'pointerleave', 'pointercancel']) $('#presets').addEventListener(ev, holdEnd);
$('#presets').addEventListener('contextmenu', (e) => { if (e.target.closest('button[data-slot]')) e.preventDefault(); });
// The click that ends a hold doesn't tune; any other does. A hold re-draws the keys, so that click may land on the bank
// rather than a key, or (after a long touch) never come: the flag lasts 1.5 s, so it can't swallow a later press.
$('#presets').addEventListener('click', (e) => { const b = e.target.closest('button[data-slot]'), held = HOLD.saved && performance.now() - HOLD.at < 1500; HOLD.saved = false; if (!b || held) return; pressPreset(+b.dataset.slot); });
// A station pressed by its name or its poster, in the Radio Log, on the dial's wall or in a pop-up: the radio on, the
// needle on its way there, and the radio in view.
function tuneIn(S) { if (!R.on) power(true); sweepTo(S.band, S.f, S.band === R.band ? 700 : 1); $('#radio').scrollIntoView({ behavior: CALM.matches ? 'auto' : 'smooth', block: 'start' }); }
$('#rlOpen').addEventListener('click', () => openLog(!RL.open));
document.addEventListener('click', (e) => { if (e.target.closest('a[href="#log"]')) openLog(true); }); // the link under the radio, or a pop-up's: open before the page goes there
addEventListener('hashchange', () => { if (location.hash === '#log') { openLog(true); $('#log').scrollIntoView(); } }); // from another tab, say; with the log shut, a tall window's page is too short for the browser to have got there by itself
$('#rlDays').addEventListener('click', (e) => { const b = e.target.closest('button[data-day]'); if (!b) return; RL.day = +b.dataset.day; RL.early = RL.later = false; renderRadioLog(); $(`#rlDays button[data-day="${RL.day}"]`).focus(); });
$('#rlStation').addEventListener('change', (e) => { RL.key = e.target.value; renderRadioLog(); });
$('#rlBody').addEventListener('click', (e) => { const f = e.target.closest('.rl-fold'); if (f) { const k = f.classList.contains('rl-later') ? 'later' : 'early'; RL[k] = !RL[k]; renderRadioLog(); $('#rlBody .rl-' + k).focus(); return; } const b = e.target.closest('.rl-call'); if (!b) return; tuneIn(STATIONS.find((x) => x.key === b.dataset.tune)); });
// The Report link reports what's playing when it's pressed, not when the card was drawn.
for (const ev of ['pointerdown', 'focusin', 'click']) $('#card').addEventListener(ev, (e) => { const a = e.target.closest && e.target.closest('a.report'); if (a) a.href = reportURL(); }, true);
$('#rows').addEventListener('click', e => { const b = e.target.closest('.row'); if (!b) return; tuneIn(STATIONS.find((x) => x.key === b.dataset.key)); });
// The dial: a mouse or a pen tunes from the press, a finger once it moves sideways or where it taps (slide). A press on
// what's written there goes to it: a station's call letters, which may stand to the side of its mark, or another band's
// name. The needle's ring, above the dial, is a handle on it, held where it's taken.
{
  const dial = $('#tuneDial'), at = (e) => { const r = dial.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top, r.width]; };
  let f = 0, b = '', off = null; // the frequency it's taken from; how far from the needle, by its ring
  const move = (e) => { if (b !== R.band) return; const [x, , w] = at(e); cancelAnimationFrame(SWEEP); R.f[b] = clampF(b, xf(b, x + (off || 0), w)); drawNeedle(); };
  slide(dial, {
    hold: (e) => { const [x, , w] = at(e); b = R.band; f = R.f[b]; off = e.target === $('#needle') ? fx(b, f, w) - x : null; },
    waits: (e) => { const [x, y] = at(e); return off !== null || !!writtenAt(x, y); },
    move,
    tap: (e) => {
      const [x, y] = at(e), on = off === null && writtenAt(x, y); if (off !== null) return;
      if (on && on.S) sweepTo(on.S.band, on.S.f, 400); else if (on) switchBand(on.band); else { move(e); settle(reachOf(e)); }
    },
    drop: (e) => settle(reachOf(e)), back: () => { if (b === R.band) { R.f[b] = f; drawNeedle(); } },
  });
}
turnKnob($('#tuneKnob'));
wheeled($('#tuneKnob'), (px) => { nudge(px / 10 * tuneStep()); clearTimeout(afc.t); afc.t = setTimeout(afc, 350); });
// By the keyboard the dial and the knob are one control: an arrow tunes, and with Shift it seeks, as it does anywhere on
// the page, and so do Page Up and Page Down; Home and End are the scale's.
for (const el of [$('#tuneDial'), $('#tuneKnob')]) el.addEventListener('keydown', (e) => {
  const dir = /^(Arrow(Right|Up)|PageUp)$/.test(e.key) ? 1 : /^(Arrow(Left|Down)|PageDown)$/.test(e.key) ? -1 : 0, end = ['Home', 'End'].indexOf(e.key);
  if (dir && (e.shiftKey || /^Page/.test(e.key))) seek(dir); else if (dir) nudge(dir * tuneStep()); else if (end >= 0) { nudge(RANGE[R.band][end] - R.f[R.band]); save(); } else return;
  e.preventDefault();
});
// The volume goes to the dot that's pressed, and along with the pointer from there.
{
  const vol = $('#volKnob'), level = (e) => setVol([...vol.querySelectorAll('circle')].filter((c) => c.getBoundingClientRect().left <= e.clientX).length / 10); let was = 0;
  slide(vol, { hold: () => { was = R.vol; }, waits: () => false, move: level, tap: level, drop: () => {}, back: () => setVol(was) });
  wheeled(vol, (px) => setVol(R.vol + px / 1000));
  vol.addEventListener('keydown', (e) => {
    const by = { ArrowUp: .05, ArrowRight: .05, ArrowDown: -.05, ArrowLeft: -.05, PageUp: .2, PageDown: -.2, Home: -1, End: 1 }[e.key];
    if (by) { setVol(R.vol + by); e.preventDefault(); }
  });
}
document.addEventListener('keydown', e => {
  if (OVER.open || POP.open) return; // a page lies over the radio, in the app, or a pop-up
  if ((e.metaKey || e.ctrlKey) && !e.altKey && !e.shiftKey && e.key.toLowerCase() === 'z' && UNDO.k >= 0 && !e.target.closest('input,textarea,select')) { undoPreset(); e.preventDefault(); return; }
  if (e.target.closest('input,textarea,select') || e.metaKey || e.ctrlKey || e.altKey) return;
  const onCtl = e.target.closest('.knob,#tuneDial');
  if (e.key === ' ' && !e.target.closest('button')) { power(); e.preventDefault(); }
  else if (!onCtl && (e.key === 'ArrowRight' || e.key === 'ArrowLeft')) { const dir = e.key === 'ArrowRight' ? 1 : -1; if (e.shiftKey) seek(dir); else nudge(dir * tuneStep()); e.preventDefault(); }
  else if (e.key === 'b' || e.key === 'B') switchBand(BANDS[(BANDS.indexOf(R.band) + 1) % BANDS.length]);
  else if (/^(Digit|Numpad)[1-6]$/.test(e.code)) { const k = +e.code.slice(-1) - 1; if (e.shiftKey) savePreset(k); else pressPreset(k); e.preventDefault(); }
});
// A tap anywhere restarts a radio the browser or phone paused.
const kick = () => { if (R.on && A.el && (A.held || A.blocked || A.el.paused)) resume('tap'); };
document.addEventListener('pointerdown', kick, true);
document.addEventListener('keydown', kick, true);
document.addEventListener('visibilitychange', () => {
  dlog(document.hidden ? 'page hidden' : 'page visible');
  if (document.hidden) return;
  paintDbg();
  if (!R.on || !A.ctx) return;
  wake();
  if (A.keep && A.keep.paused) A.keep.play().catch(() => {});
  if (A.el.paused && !A.held) playCarrier('page visible');
  tick('visible'); render();
});
syncClock();
document.addEventListener('visibilitychange', () => { if (!document.hidden && Date.now() - CLOCK.checked > 3600e3) syncClock(); });
document.addEventListener('freeze', () => dlog('page frozen by the browser'));
document.addEventListener('resume', () => dlog('page unfrozen'));
document.addEventListener('keyup', e => { if (!e.target.closest('.knob,#tuneDial') && (e.key === 'ArrowRight' || e.key === 'ArrowLeft') && !e.shiftKey) { clearTimeout(afc.t); afc.t = setTimeout(afc, 400); } });
new ResizeObserver(() => drawDial()).observe($('#tuneDial')); new ResizeObserver(fitCard).observe($('#card')); document.fonts.ready.then(fitCard);

if (FIXED_VOL) {
  const k = $('#volKnob'), lbl = k.nextElementSibling; let t = 0;
  k.classList.add('fixed'); k.setAttribute('aria-disabled', 'true'); k.setAttribute('aria-valuetext', 'Set with the phone’s volume buttons'); k.tabIndex = -1;
  k.addEventListener('pointerdown', () => { lbl.textContent = 'Phone buttons'; $('#sr').textContent = 'Use the phone’s volume buttons.'; clearTimeout(t); t = setTimeout(() => { lbl.textContent = 'Volume'; }, 2500); });
}
takeSharedBank();
// The app, open already and asked to open again (launch_handler, in tools/app.py), by a press on its icon or on a link to
// the site: it comes to the front as it is, the radio playing on. A link to a bank of presets is offered at its top,
// as on a page just opened, one to a station tunes it there, by its short address too, one to another of the site's pages
// opens over it, and any other is followed.
if (window.launchQueue) launchQueue.setConsumer(({ targetURL }) => {
  const to = targetURL && new URL(targetURL);
  if (!to || openPage(to.href)) return;
  const here = new URL('./', location.href), short = to.href.startsWith(here.href) ? '#' + to.pathname.slice(here.pathname.length).replace(/\/$/, '') : '';
  if (tuneLink(LINK.test(short) ? short : to.hash)) closePage();
  else if (to.pathname !== location.pathname && !LINK.test(short)) location.assign(to); else if (to.hash) { takeSharedBank(to.hash); if (LINKED.b) closePage(); }
});
setBand(R.band, true);
setTone(R.tone === 'am' ? 'am' : 'hifi'); setVol(R.vol); for (const b of document.querySelectorAll('#sleepSet button')) b.setAttribute('aria-pressed', b.dataset.sleep === R.sleep); renderPresets(); drawDial(); drawEye(0); showTime(); render(); renderLog();
if (location.hash === '#log' || (history.state && history.state.log)) openLog(true);
// A link to a place on this page lands once the wall and the log have filled in above it: the browser had aimed before that,
// and with the page's glide (the style's landed) it stopped thousands of pixels short. A page loaded again goes back to where
// it was. About has such links. #dial is the wall, On the dial, not the tuning dial, which is #tuneDial (the owner, 31 Dec
// 2026); and a link to #legal, where the privacy policy was until that day, goes to its page.
if (location.hash === '#legal') location.replace('privacy');
{
  const nav = performance.getEntriesByType('navigation')[0], at = location.hash.length > 1 && (!nav || nav.type === 'navigate') && document.getElementById(location.hash.slice(1));
  if (at) at.scrollIntoView();
  if (location.hash === '#radio') history.replaceState(null, '', location.pathname + location.search);
  requestAnimationFrame(() => document.documentElement.classList.add('landed'));
}
setInterval(render, 500); setInterval(updateRadioLog, 30000);
setInterval(() => { if (LATER.length && weekStart(weekOf(LATER[0].from)) - WEEK_LEAD <= nowS()) fetchLater(); renderLog(); if (LATE.size) stationsBack(); }, 15000);
if (SNAPS.some((s) => s.juke)) loadCrates();
if (DBG.on) {
  $('#dbg').hidden = false; document.body.classList.add('has-dbg');
  const report = () => 'Needle & Dial ' + BUILD + '\n' + navigator.userAgent + '\n' + DBG.lines.join('\n');
  const flash = (b, m) => { b.textContent = m; setTimeout(() => { b.textContent = 'Copy'; }, 1800); };
  // The Clipboard API needs a secure page; the older copy command also works on a page opened from a file.
  const legacyCopy = (txt) => { const ta = document.createElement('textarea'); ta.value = txt; ta.readOnly = true; ta.style.cssText = 'position:fixed;top:0;left:0;width:1px;height:1px;opacity:0;font-size:16px'; document.body.appendChild(ta); ta.focus(); ta.select(); ta.setSelectionRange(0, txt.length); let ok = false; try { ok = document.execCommand('copy'); } catch (e) {} ta.remove(); return ok; };
  $('#dbgCopy').addEventListener('click', async (ev) => {
    const b = ev.currentTarget, txt = report();
    let ok = false;
    if (window.isSecureContext && navigator.clipboard && navigator.clipboard.writeText) { try { await navigator.clipboard.writeText(txt); ok = true; } catch (e) {} }
    if (!ok) ok = legacyCopy(txt);
    if (ok) return flash(b, 'Copied');
    const r = document.createRange(); r.selectNodeContents($('#dbgLog')); const sel = getSelection(); sel.removeAllRanges(); sel.addRange(r);
    flash(b, 'Selected');
  });
  if (navigator.share) { const sb = $('#dbgShare'); sb.hidden = false; sb.addEventListener('click', () => { navigator.share({ title: 'Needle & Dial debug log', text: report() }).catch((e) => { if (e && e.name !== 'AbortError') dlog('share failed: ' + e.name); }); }); }
  $('#dbgClear').addEventListener('click', () => { DBG.lines = []; try { localStorage.removeItem('needle-dial.debug'); } catch (e) {} paintDbg(); });
  dlog('page loaded · build ' + BUILD + ' · ' + navigator.userAgent);
  if (CLOCK.shift) dlog(`clock: ${CLOCK.shift / 86400000} days on, for testing: the radio plays that day's schedule`);
  { const w = weekAt(nowS()), g = gapFor(w), b = SCH.catalog(w).brk || ID; dlog(`schedule: this week ${g ? `has a ${g} s load gap before each recording` : 'has no load gap'}, ${b} s station breaks`); } // for tools/check_log.js
  if (navigator.brave && navigator.brave.isBrave) navigator.brave.isBrave().then((b) => { if (b) dlog('browser is Brave'); }, () => {});
  paintDbg();
}
// A page left open learns of a new build (audit A2, 3 Dec). It carries this week's catalog and next week's, and past
// those it would keep scheduling from the last it has, missing every fix since it loaded. So every ten minutes, and when it
// comes back to the foreground, it asks for version.json, written beside it by tools/build.py. With a newer build
// out, a radio that's off loads it at once; one that's playing says so in a line at the top, and loads it when
// it's turned off; and one with a pop-up up, or in the app a page over it, waits till that's closed. The file has the
// newer build's pop-ups too, for a page that's playing to show (src/page/19-popup.js). A preview page, or one opened from
// a file, doesn't ask.
function freshen() { if (UPDATE.build && !R.on && !OVER.open && !POP.open) { dlog(`loading the newer build (${UPDATE.build})`); location.reload(); } }
async function checkBuild() {
  if (PREVIEW || !/^https?:$/.test(location.protocol)) return;
  let v;
  try { const r = await fetch('version.json?t=' + Date.now(), { cache: 'no-store' }); if (!r.ok) return; v = await r.json(); } catch (e) { return; }
  if (!v || typeof v.build !== 'string' || !v.build || v.build === BUILD) return;
  if (UPDATE.build !== v.build) { UPDATE.build = v.build; UPDATE.popups = Array.isArray(v.popups) ? v.popups.filter((p) => p && typeof p.id === 'string') : []; dlog(`a newer build is out (${v.build})` + (R.on ? ': it loads when the radio is turned off' : '')); $('#upd').hidden = !R.on; }
  freshen();
}
setInterval(checkBuild, 600e3);
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') checkBuild(); });
$('#updNow').addEventListener('click', () => location.reload());
// The preview build: a note on what it plays, the limiter switch, and what the limiter is doing now.
if (PREVIEW) {
  const pv = $('#pv'), btns = pv.querySelectorAll('[data-lim]'), f = (x) => (x > 0 ? '+' : x < 0 ? '−' : '') + Math.abs(x).toFixed(1) + ' dB';
  const show = () => btns.forEach((b) => b.setAttribute('aria-pressed', String((b.dataset.lim === '1') === LIM.on)));
  pv.hidden = false; setTitle(''); render();
  if (PREVIEW.limiter === false) { pv.querySelector('.pv-sw').hidden = true; $('#pvNote').textContent = PREVIEW.note; pv.classList.add('low'); $('footer').before(pv); } // a preview of a new station (tools/build.py --next), not of levels: its note at the foot of the page, so the radio sits where it does on the live site
  else $('#pvNote').textContent = PREVIEW.note + (ROUTE ? '' : ' This browser plays the audio directly, so it has no limiter to switch.');
  btns.forEach((b) => { b.disabled = !ROUTE; b.addEventListener('click', () => { setLimiter(b.dataset.lim === '1'); show(); }); });
  show();
  if (PREVIEW.limiter !== false) setInterval(() => {
    const it = A.it, other = it && it.gain0 != null && it.gain0 !== it.gain ? (LIM.on ? it.gain0 : it.gain) : null;
    $('#pvNow').textContent = !R.on ? 'Turn the radio on and tune in a station to listen.' : !TUNED || !A.src || A.kind !== 'media' ? 'Nothing from the Archive playing just now.'
      : (it && it.gain != null ? `This recording plays at ${f(dbOf(it))}` + (other != null ? ` (${f(other)} with the limiter ${LIM.on ? 'off' : 'on'})` : ', the same either way') : 'This recording has no levels yet, so plays as it is')
        + (A.lim && LIM.on ? ` · the limiter is taking ${Math.abs(A.lim.reduction).toFixed(1)} dB off now` : '') + '.';
  }, 250);
}
