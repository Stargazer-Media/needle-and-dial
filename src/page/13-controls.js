// src/page/13-controls.js, part of the page's own script (audit M9): the controls: power, the band switch, tuning, seek.
// SPDX-License-Identifier: MPL-2.0
/* ---------- Controls ---------- */
function setBand(b, force) { if (R.band === b && !force) return; if (R.band !== b) R.f[b] = fAt(b, posOf(R.band, R.f[R.band])); R.band = b; for (const x of BANDS) $('#b' + x).setAttribute('aria-pressed', b === x); applyBandNoise(); drawDial(); save(); renderPresets(); }
function setTone(t) { R.tone = t; $('#tHi').setAttribute('aria-pressed', t === 'hifi'); $('#tAm').setAttribute('aria-pressed', t === 'am'); applyTone(); save(); }
let SWEEP = 0;
const CALM = matchMedia('(prefers-reduced-motion: reduce)'); // asked for less motion
// A station reached from a button (a preset, seek, a list, the band switch, power) is announced with what's on, for
// screen readers; on the dial or the knob their value already says where they are.
let TUNE_SAY = 0;
function sayTuned(S, now) { if (performance.now() - TUNE_SAY > 4000 || justTold()) return; TUNE_SAY = 0; const d = describe(S, SCH.at(S, now).seg); $('#sr').textContent = `${S.call} ${S.fRest}, ${nameOf(S)}. ${d.kick ? d.kick + ': ' : ''}${d.title}`; }
// What a listener has just done to the presets is said at once, and stands a few seconds: the station they tuned a moment
// before, naming itself or its program then, would take its place.
let TOLD = -Infinity;
function tell(text) { TOLD = performance.now(); $('#sr').textContent = text; }
const justTold = () => performance.now() - TOLD < 3000;
// The needle's way to a station. A frame's own time can be a little before the call that asked for it, hence k from 0: a
// sweep of 1 ms would otherwise start far off the scale, on another station's poster.
function sweepTo(band, f, ms) { TUNE_SAY = performance.now(); setBand(band); cancelAnimationFrame(SWEEP); const f0 = R.f[band], t0 = performance.now(); ms = CALM.matches ? 1 : ms || 650; const step = (t) => { const k = Math.min(1, Math.max(0, (t - t0) / ms)), e = k < .5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2; R.f[band] = f0 + (f - f0) * e; drawNeedle(); if (k < 1) SWEEP = requestAnimationFrame(step); else { save(); markPresets(); } }; SWEEP = requestAnimationFrame(step); }
function seek(dir) { const list = bandStations(R.band).sort((a, b) => a.f - b.f), f = R.f[R.band]; const tgt = dir > 0 ? (list.find(S => S.f > f + 0.05) || list[0]) : ([...list].reverse().find(S => S.f < f - 0.05) || list[list.length - 1]); sweepTo(R.band, tgt.f, 500 + Math.min(1100, Math.abs(tgt.f - f) / (RANGE[R.band][1] - RANGE[R.band][0]) * 2400)); }
// The band switch, and the B key, change the scale under the pointer, and say where it stands there.
function switchBand(b) { if (b === R.band) return; cancelAnimationFrame(SWEEP); TUNE_SAY = performance.now(); setBand(b); $('#sr').textContent = dialText(b, R.f[b]); }
function nudge(df) { cancelAnimationFrame(SWEEP); R.f[R.band] = clampF(R.band, R.f[R.band] + df); drawNeedle(); markPresets(); }
function afc() { const { S, s } = strongest(); if (S && s > 0.3) sweepTo(R.band, S.f, 220); else save(); }
// The dial or the poster let go of: the nearest station within px of the needle, as near as a fingertip (14) or a mouse
// (8) can tell on a dial this wide, where a phone's has a pixel for every 3.5 kHz; or, past that, one within the pull above.
const reachOf = (e) => (e && e.pointerType !== 'mouse' ? 14 : 8);
function settle(px) {
  const b = R.band, W = $('#dialSvg').clientWidth, off = (S) => Math.abs(fx(b, S.f, W) - fx(b, R.f[b], W)), S = bandStations(b).reduce((x, y) => (!x || off(y) < off(x) ? y : x), null);
  if (S && off(S) <= px) sweepTo(b, S.f, 220); else { afc(); markPresets(); }
}
// Drawn along sideways (the dial, the poster, the volume): a mouse or a pen takes hold at the press, unless the thing
// waits to see whether it's a drag; a finger once it goes sideways. So a swipe up or down that starts on one scrolls the
// page, and two fingers zoom it (touch-action, in the style); whatever the browser takes over is put back as it was.
function slide(el, { hold, waits, move, tap, drop, back }) {
  let on = 0, x0 = 0, y0 = 0; // 1: pressed, 2: drawn along
  const end = (how, e) => { const was = on; on = 0; if (was === 2) how(e); };
  el.addEventListener('pointerdown', (e) => {
    if (!e.isPrimary || e.button) return end(back); // a second finger
    on = 1; x0 = e.clientX; y0 = e.clientY; hold(e);
    if (e.pointerType === 'touch') return;
    el.setPointerCapture(e.pointerId); if (!waits(e)) { on = 2; move(e); }
  });
  el.addEventListener('pointermove', (e) => {
    if (!on || !e.isPrimary) return;
    const dx = Math.abs(e.clientX - x0);
    if (on === 1 && dx > (e.pointerType === 'touch' ? 6 : 3) && dx > Math.abs(e.clientY - y0)) { on = 2; try { el.setPointerCapture(e.pointerId); } catch (err) {} }
    if (on === 2) move(e);
  });
  el.addEventListener('pointerup', (e) => { if (!e.isPrimary) return; if (on === 1) { on = 0; tap(e); } else end(drop, e); });
  el.addEventListener('pointercancel', (e) => { if (e.isPrimary) end(back); });
  el.addEventListener('lostpointercapture', (e) => { if (e.target === el) end(drop, e); }); // not when it's only passed on, from a part of it a finger came down on
  window.addEventListener('blur', () => end(drop));
}
// The site's other pages, opened while the set is on, take a tab of their own, as links off the site do, so the radio plays
// on; and their way back finds this one by its name (tools/site_pages.py). In the app they lie over it (src/page/02-pages.js).
window.name = 'radio';
function pagesApart(on) {
  on = on && !APP.matches;
  for (const a of pageLinks()) for (const [k, v] of [['target', '_blank'], ['rel', 'opener'], ['title', 'Opens in a tab of its own, so the radio plays on']]) if (on) a.setAttribute(k, v); else a.removeAttribute(k);
}
APP.addEventListener('change', () => pagesApart(R.on)); // a tab can move into the app's window, still playing
let warmT = 0;
function power(on) {
  on = on === undefined ? !R.on : on;
  if (on && !A.ctx) { try { initAudio(); } catch (e) { $('#card').innerHTML = '<div class="trouble">This browser could not start audio.</div>'; dlog('audio failed to start: ' + e); fault('sound', `start ${e && e.name}`); return; } }
  R.on = on; $('#radio').dataset.on = on; $('#power').setAttribute('aria-pressed', on);
  if (on) {
    ASKED = null; SLEEP.touched = nowS(); SLEEP.from = SLEEP.offAt = 0;
    wake(); applyBandNoise(); warmT = nowS(); TUNE_SAY = performance.now() + 1200; TUNED = null; PEND = null; PLAY = { key: '' }; A.held = A.blocked = false;
    // Both players start inside the tap. Browsers that are strict about background audio
    // remember which players a tap started, and later let only those carry on.
    const k = clip('silence'); carry(k.url, 'silence', nowS(), k.len, true, 'silence (power on)');
    if (A.keep) { if (!A.keep.src) A.keep.src = k.url; A.keep.play().catch((e) => dlog('keep-alive refused: ' + e.name)); }
    if (A.voice) { A.voice.src = k.url; A.voiceFile = ''; const v = A.voice.play(); if (v && v.then) v.then(() => { if (!SOFT.on) A.voice.pause(); }, (e) => { if (e.name !== 'AbortError') dlog('soft ID player refused: ' + e.name); }); } // the soft ID's own (softTick); AbortError: an ID took it over at once
    clearInterval(power.iv); power.iv = setInterval(() => tick('timer'), 200);
    dlog('power on');
  } else {
    clearInterval(power.iv); softStop('the power off'); SLEEP.from = 0;
    if (A.ctx) { A.el.pause(); if (A.keep) A.keep.pause(); ramp(A.master.gain, 0, 0.05); setTimeout(() => { if (!R.on) A.ctx.suspend(); }, 300); }
    TUNED = null; PLAY = { key: '' }; FILL = null; A.retryAt = 0; dropBytes(); company(); dlog('power off');
    if (UPDATE.build) setTimeout(freshen, 400);
  }
  pagesApart(on); setPlaybackState(); drawDial(); drawEye(0); render();
}
// The tuning knob goes round with the hand: its star turns three times across a band, so a turn of the hand is a third of
// one. Held by the eye, too near the middle to go round, it goes by how far it's drawn up or to the right.
function turnKnob(el) {
  let g = null;
  const at = (e) => Math.atan2(e.clientY - g.y, e.clientX - g.x) / 2 / Math.PI;
  el.addEventListener('pointerdown', (e) => {
    const r = el.getBoundingClientRect(); g = { x: r.left + r.width / 2, y: r.top + r.height / 2, px: e.clientX, py: e.clientY };
    g.eye = Math.hypot(e.clientX - g.x, e.clientY - g.y) < r.width * .19; g.a = at(e); el.setPointerCapture(e.pointerId); el.classList.add('held');
  });
  el.addEventListener('pointermove', (e) => {
    if (!g) return;
    if (g.eye) nudge((g.py - e.clientY + e.clientX - g.px) * tuneStep()); else { const a = at(e), d = a - g.a; g.a = a; nudge((d - Math.round(d)) * (RANGE[R.band][1] - RANGE[R.band][0]) / 3); }
    g.px = e.clientX; g.py = e.clientY;
  });
  const end = () => { if (g) { g = null; el.classList.remove('held'); afc(); } };
  for (const ev of ['pointerup', 'pointercancel', 'lostpointercapture']) el.addEventListener(ev, end);
  window.addEventListener('blur', end);
}
// A wheel, or two fingers on a trackpad, turns the knob or the volume once either has been pressed. Until then, and while
// the page is moving under a pointer that's still, it goes on scrolling past them: it used to stop there, and take the
// station or the sound with it. It goes by the wheel's distance: a notch is some 100 px.
let MOVED = -Infinity;
addEventListener('scroll', () => { MOVED = performance.now(); }, { passive: true });
function wheeled(el, turn) {
  el.addEventListener('wheel', (e) => {
    if (document.activeElement !== el || performance.now() - MOVED < 500) return;
    e.preventDefault(); turn(-(e.deltaY || e.deltaX) * (e.deltaMode === 1 ? 33 : e.deltaMode === 2 ? 400 : 1));
  }, { passive: false });
}
// On iPhone and iPad the carrier plays directly (Web Audio stops there when the screen locks), and a page
// can't set the volume of audio played that way: the phone's buttons do. The dial stays, at its default
// (which also sets the static between stations), dimmed; a tap says to use the phone's buttons.
// The volume is a printer's scale of tints: ten dots, fine to coarse, inked as far as it's turned up.
const FIXED_VOL = IOS && !ROUTE;
function setVol(v) { if (FIXED_VOL) v = 0.75; R.vol = Math.min(1, Math.max(0, v)); document.querySelectorAll('#volKnob circle').forEach((c, i) => c.classList.toggle('on', i < Math.round(R.vol * 10))); $('#volKnob').setAttribute('aria-valuenow', Math.round(R.vol * 100)); if (!FIXED_VOL) $('#volKnob').setAttribute('aria-valuetext', `${Math.round(R.vol * 100)} percent`); save(); } // a phone's own buttons: its words stay (below)
const tuneStep = () => R.band === 'AM' ? 1 : R.band === 'SW' ? 5 : 0.025;

