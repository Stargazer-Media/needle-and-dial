// SPDX-License-Identifier: MPL-2.0
// Gate C's keyboard and screen-reader check, on the built page in headless Chrome.
//
// Keyboard: tabs through every stop from the top, checking that each shows a focus ring and that the ring stands
// out from what is behind it (3:1, WCAG 1.4.11, measured on the pixels: the stop shot with and without focus);
// then works the radio from the keyboard alone: power, presets, saving and undoing, the band, the dial, the knobs,
// a station row, the Radio Log's day tabs, folds and tune buttons, and the time that puts a program in a calendar; and, in
// a time zone where it is morning, the fold that keeps Today's Radio Log to about forty listings.
// Screen reader: from Chrome's accessibility tree, every control's name, role, value and state; that a preset key's
// or station row's name holds the label it shows; the landmarks and headings; nothing focusable hidden from assistive
// technology; and what the page announces as it is used.
// The posters: every station's printed live, as its dial position is reached, and the page's own ink with it.
// axe-core: its whole WCAG 2.2 A and AA rule set and best practices, on a desktop and a phone, light and dark, with
// the radio off and playing. Any violation fails.
//
//   node tools/gate_c.js [path/to/index.html]     (default dist/index.html; build first with tools/build.py)
//
// Archive audio is answered with silence, so it runs offline. Needs Chrome (CHROME_PATH, or /usr/bin/google-chrome)
// and playwright-core. It prints each check and exits 1 if any fails.
const fs = require('fs');
const path = require('path');
const http = require('http');
let pw;
try { pw = require('playwright-core'); } catch (e) { pw = require('playwright'); }
const noPopups = require('./no_popups.js');
const { pages } = require('./serve.js');
let PNG;
try { ({ PNG } = require('pngjs')); } catch (e) { PNG = null; }
const AXE = fs.readFileSync(path.join(path.dirname(require.resolve('axe-core/package.json')), 'axe.min.js'), 'utf8');

const htmlPath = process.argv[2] || path.join(__dirname, '..', 'dist', 'index.html');
const root = path.dirname(htmlPath);
const lum = (r, g, b) => { const f = (c) => { c /= 255; return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
const ratio = (a, b) => (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
// axe-core can't tell what colour is behind text where there's a picture there, and says nothing: so before it looks, the
// paper's grain goes, with the ticket's edges and the pages' masts and waves, and the text is measured on the flat inks.
const flat = () => { document.documentElement.style.setProperty('--grain', 'none'); const s = document.styleSheets[0]; s.insertRule('.card::before,.card::after,.head::before,.head::after{content:none!important}', s.cssRules.length); };
// Words in a name, not counting a lone comma or dot; and a name reduced to its letters and figures, the way axe-core
// compares a name with the text shown.
const words = (s) => s.split(/\s+/).filter((w) => /[\p{L}\p{N}]/u.test(w)).length;
const letters = (s) => s.replace(/[^\p{L}\p{N}]/gu, '').toLowerCase();
// Chrome's name and description, for assistive technology, of each element a selector finds, in page order.
async function axOf(cdp, selector) {
  await cdp.send('DOM.enable'); await cdp.send('Accessibility.enable');
  const { root } = await cdp.send('DOM.getDocument', { depth: 0 });
  const { nodeIds } = await cdp.send('DOM.querySelectorAll', { nodeId: root.nodeId, selector });
  const out = [];
  for (const nodeId of nodeIds) {
    const n = (await cdp.send('Accessibility.getPartialAXTree', { nodeId, fetchRelatives: false })).nodes[0];
    out.push({ name: n.name ? n.name.value : '', desc: n.description ? n.description.value : '' });
  }
  return out;
}
// The text each element shows: its rendered text, less what is only for screen readers (.sr) and, if asked, less
// what is hidden from them.
const shown = (page, selector, lessHidden) => page.evaluate(([sel, less]) => [...document.querySelectorAll(sel)].map((el) => {
  const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT); let s = '', t;
  while ((t = w.nextNode())) {
    const e = t.parentElement;
    if (e.closest('.sr') || !e.getClientRects().length || (less && e.closest('[aria-hidden="true"]'))) continue;
    s += ' ' + t.data;
  }
  return s.replace(/\s+/g, ' ').trim();
}), [selector, lessHidden]);
// WCAG 2.5.3, label in name: a voice user says what a control shows. axe-core checks the controls named by
// aria-label. The preset keys and station rows are named from their own text, part of it hidden from the name (a
// station key's preset number, added; a row's format and what's on, which are its description), so this checks that
// the label is never what's hidden: a key's name starts with all it shows, a row's is its call letters, frequency
// and name as shown. Returns what fails.
async function labelInName(page, cdp) {
  const bad = [];
  const keys = await axOf(cdp, '#presets button'), keyText = await shown(page, '#presets button', false);
  keys.forEach((k, i) => { if (!keyText[i] || !letters(k.name).startsWith(letters(keyText[i]))) bad.push(`key “${keyText[i]}” is named “${k.name}”`); });
  const rows = await axOf(cdp, '#rows .row'), rowText = await shown(page, '#rows .row .rc', true);
  rows.forEach((r, i) => { if (!rowText[i] || letters(r.name) !== letters(rowText[i])) bad.push(`row “${rowText[i]}” is named “${r.name}”`); });
  return bad;
}
// A second of silence, for every recording the page asks the Archive for.
const SILENCE = (() => { const sr = 8000, n = sr, b = Buffer.alloc(44 + n * 2); b.write('RIFF', 0); b.writeUInt32LE(36 + n * 2, 4); b.write('WAVEfmt ', 8); b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22); b.writeUInt32LE(sr, 24); b.writeUInt32LE(sr * 2, 28); b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34); b.write('data', 36); b.writeUInt32LE(n * 2, 40); return b; })();

(async () => {
  const server = http.createServer(pages(root, path.basename(htmlPath))).listen(0);
  const base = `http://localhost:${server.address().port}/`;
  const browser = noPopups(await pw.chromium.launch({ executablePath: process.env.CHROME_PATH || '/usr/bin/google-chrome', args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio'] }));
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  await ctx.route(/archive\.org\/metadata/, (r) => r.fulfill({ status: 200, body: '{}' }));
  await ctx.route(/archive\.org\/download/, (r) => r.fulfill({ status: 200, contentType: 'audio/wav', body: SILENCE }));
  // What the page's content policy refuses along the way (audit S4): the walk below goes where the playback checks don't.
  await ctx.addInitScript(() => { window.__csp = []; addEventListener('securitypolicyviolation', (e) => window.__csp.push(`${e.effectiveDirective} ${e.blockedURI || ''}`.trim()), true); });
  const page = await ctx.newPage(), errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  await page.goto(base); await page.waitForFunction(() => window.SKY); await page.evaluate(() => document.fonts.ready); await sleep(600);
  const results = [];
  const check = (name, ok, detail) => results.push({ name, ok: !!ok, detail: ok ? '' : detail });

  // ---- Keyboard: every stop, its ring, and the ring's contrast with what is behind it.
  // The count depends on the hour (the Radio Log lists what is still to come today), so the walk goes until focus
  // leaves the page or comes back to the first stop; the cap only stops a runaway.
  const stops = [], CAP = 600;
  let walked = false;
  await page.evaluate(() => { document.activeElement && document.activeElement.blur(); window.scrollTo(0, 0); });
  for (let i = 0; i < CAP; i++) {
    await page.keyboard.press('Tab');
    const st = await page.evaluate(() => {
      const e = document.activeElement; if (!e || e === document.body) return null;
      const cs = getComputedStyle(e), r = e.getBoundingClientRect();
      const name = e.getAttribute('aria-label') || (e.labels && e.labels[0] ? e.labels[0].textContent : '') || e.textContent.trim().replace(/\s+/g, ' ').slice(0, 40);
      return { id: e.id || '', tag: e.tagName.toLowerCase(), role: e.getAttribute('role') || '', name, outline: cs.outlineStyle, width: parseFloat(cs.outlineWidth), offset: parseFloat(cs.outlineOffset) || 0, rect: [r.left, r.top, r.width, r.height], key: e.tagName + (e.id || '') + name };
    });
    if (!st || (stops.length && st.key === stops[0].key)) { walked = true; break; }
    if (PNG && st.outline !== 'none' && st.width > 0) {
      const pad = Math.ceil(st.width + Math.max(0, st.offset) + 2), [x, y, w, h] = st.rect;
      const clip = { x: Math.max(0, x - pad), y: Math.max(0, y - pad), width: Math.min(1440, w + 2 * pad), height: h + 2 * pad };
      if (clip.y >= 0 && clip.y + clip.height <= 900 && clip.width > 0) {
        const on = PNG.sync.read(await page.screenshot({ clip }));
        // The outline hidden on the element itself: a style sheet added to the page would be refused by its content
        // policy (audit S4), which only lets in the page's own.
        await page.evaluate(() => { const e = document.activeElement; e.dataset.gc = '1'; e.style.setProperty('outline-color', 'transparent', 'important'); });
        const off = PNG.sync.read(await page.screenshot({ clip }));
        await page.evaluate(() => { const e = document.querySelector('[data-gc]'); if (e) { delete e.dataset.gc; e.style.removeProperty('outline-color'); } });
        const rs = [];
        for (let k = 0; k < on.data.length; k += 4) { const a = [on.data[k], on.data[k + 1], on.data[k + 2]], b = [off.data[k], off.data[k + 1], off.data[k + 2]]; if (Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]) + Math.abs(a[2] - b[2]) > 60) rs.push(ratio(lum(...a), lum(...b))); }
        rs.sort((p, q) => p - q);
        st.ring = rs.length ? rs[Math.floor(rs.length / 2)] : null;
      }
    }
    stops.push(st);
  }
  const noRing = stops.filter((s) => s.outline === 'none' || !(s.width > 0));
  check(`every one of ${stops.length} tab stops shows a focus ring`, walked && stops.length > 30 && !noRing.length, walked ? noRing.map((s) => s.tag + ' ' + s.name).join('; ') : `still going after ${CAP} stops`);
  const faint = stops.filter((s) => s.ring != null && s.ring < 3);
  check(`focus rings stand out 3:1 from what is behind them (${stops.filter((s) => s.ring != null).length} measured in view)`, !faint.length, faint.map((s) => `${s.tag} “${s.name}” ${s.ring.toFixed(1)}:1`).join('; '));
  const order = stops.map((s) => s.id).filter(Boolean);
  check('the radio comes first in the tab order: dial, power, volume, band, seek, tone, then the presets and the tuning knob', order.slice(0, 11).join(',') === 'tuneDial,power,volKnob,bAM,bFM,bSW,seekDn,seekUp,tHi,tAm,tuneKnob' && stops.slice(10, 16).every((s) => / preset /.test(' ' + s.name + ' ')), stops.slice(0, 17).map((s) => s.id || s.name).join(', '));
  // Back from the twelfth stop to the first with Shift+Tab, through the same stops in reverse. It starts on the first
  // stop itself: after a blur, Chrome carries on tabbing from wherever the walk above left off.
  if (stops[0] && stops[0].id) await page.focus('#' + stops[0].id);
  for (let i = 0; i < 11; i++) await page.keyboard.press('Tab');
  const back = [];
  for (let i = 0; i < 11; i++) { await page.keyboard.press('Shift+Tab'); back.push(await page.evaluate(() => { const e = document.activeElement; return e.tagName + (e.id || '') + (e.getAttribute('aria-label') || e.textContent.trim().replace(/\s+/g, ' ').slice(0, 40)); })); }
  const fwd = stops.slice(0, 11).map((s) => s.key).reverse();
  check('Shift+Tab goes back through the same stops', back.join('|') === fwd.join('|'), back.slice(0, 4).join(' / '));

  // ---- Keyboard: working the radio.
  const val = (sel, a = 'aria-valuenow') => page.evaluate(([s, x]) => document.querySelector(s).getAttribute(x), [sel, a]);
  const sr = () => page.evaluate(() => document.querySelector('#sr').textContent);
  const tuned = () => page.evaluate(() => window.SKY.TUNED && window.SKY.TUNED.call);
  const until = async (fn, ms = 4000) => { const t = Date.now(); for (;;) { const v = await fn(); if (v || Date.now() - t > ms) return v; await sleep(150); } };
  await page.evaluate(() => { document.activeElement.blur(); });
  await page.keyboard.press('Space');
  check('Space turns the radio on', await until(() => page.evaluate(() => document.querySelector('#radio').dataset.on === 'true')), 'still off');
  await page.keyboard.press('3');
  const call3 = await page.evaluate(() => window.SKY.STATIONS.find((S) => S.key === 'rocket').call);
  check('3 tunes the third preset', (await until(tuned, 5000)) === call3 || (await until(async () => (await tuned()) === call3, 4000)), 'tuned to ' + (await tuned()));
  check('tuning from a key is announced with what is on', await until(async () => (await sr()).includes(call3), 3000), 'announced: ' + (await sr()));
  const bank = () => page.evaluate(() => [...document.querySelectorAll('#presets button')].map((b) => b.querySelector('b').textContent));
  const before = await bank();
  await page.keyboard.press('Shift+Digit4'); await sleep(300);
  check('Shift+4 saves the station to key 4, saying what it held', (await bank())[3] === call3 && (await sr()).includes(before[3]), `${(await bank())[3]} · ${await sr()}`);
  const undoReach = await page.evaluate(() => !document.querySelector('.undo-box').hidden);
  await page.keyboard.press('Control+z'); await sleep(300);
  check('Ctrl+Z undoes it, and says so', undoReach && (await bank())[3] === before[3] && /again/.test(await sr()), `${(await bank())[3]} · ${await sr()}`);
  await page.focus('#tuneDial'); const d0 = +(await val('#tuneDial'));
  for (let i = 0; i < 5; i++) await page.keyboard.press('ArrowRight');
  check('arrow keys move the dial, and its value names the station', +(await val('#tuneDial')) === d0 + 5 && /kilohertz AM/.test(await val('#tuneDial', 'aria-valuetext')), `${d0} → ${await val('#tuneDial')} · ${await val('#tuneDial', 'aria-valuetext')}`);
  await page.focus('#tuneKnob'); const k0 = +(await val('#tuneKnob'));
  await page.keyboard.press('ArrowUp');
  check('the tuning knob turns from the keyboard and gives the same value as the dial', +(await val('#tuneKnob')) === k0 + 1 && (await val('#tuneKnob', 'aria-valuetext')) === (await val('#tuneDial', 'aria-valuetext')), `${k0} → ${await val('#tuneKnob')}`);
  await page.focus('#volKnob'); const v0 = +(await val('#volKnob'));
  await page.keyboard.press('ArrowDown');
  check('the volume knob turns from the keyboard, and says its value in words', +(await val('#volKnob')) === v0 - 5 && (await val('#volKnob', 'aria-valuetext')) === `${v0 - 5} percent`, `${v0} → ${await val('#volKnob')} · ${await val('#volKnob', 'aria-valuetext')}`);
  await page.evaluate(() => document.activeElement.blur()); await page.keyboard.press('b'); await sleep(300);
  check('B switches bands', await page.evaluate(() => document.querySelector('#bFM').getAttribute('aria-pressed') === 'true'), 'FM not pressed');
  await page.keyboard.press('b'); await sleep(300);
  const rowKey = 'midnight', rowCall = await page.evaluate((k) => window.SKY.STATIONS.find((S) => S.key === k).call, rowKey);
  await page.focus(`#rows .row[data-key="${rowKey}"]`); await page.keyboard.press('Enter');
  check('Enter on a station row tunes it', (await until(async () => (await tuned()) === rowCall, 6000)), 'tuned to ' + (await tuned()));
  await page.focus('#rlDays button[data-day="2"]'); await page.keyboard.press('Enter'); await sleep(300);
  check('Enter on a Radio Log day shows that day and keeps focus on it', await page.evaluate(() => document.activeElement.matches('#rlDays button[data-day="2"]') && document.activeElement.getAttribute('aria-pressed') === 'true'), await page.evaluate(() => document.activeElement.outerHTML.slice(0, 80)));
  // Another day opens at 7 PM with about forty listings, the hours before and after folded; one talk station's day,
  // short enough to read whole, isn't folded. On a Saturday the day after tomorrow is Monday, whose week isn't listed
  // until it's drafted later that day (logUntil, src/page/17-radio-log.js): till then, tomorrow's is the log looked at.
  if (await page.evaluate(() => !!document.querySelector('#rlBody .rl-empty'))) { await page.focus('#rlDays button[data-day="1"]'); await page.keyboard.press('Enter'); await sleep(300); }
  const dayLog = () => page.evaluate(() => { const vis = (e) => e.getClientRects().length > 0, q = (s) => document.querySelector(s), first = [...document.querySelectorAll('#rlBody .rl-hour')].find(vis);
    return { early: q('#rlBody .rl-early') ? q('#rlBody .rl-early').textContent : '', later: q('#rlBody .rl-later') ? q('#rlBody .rl-later').textContent : '', first: first ? first.querySelector('h3').textContent : '',
      shown: [...document.querySelectorAll('#rlBody li')].filter(vis).length, all: document.querySelectorAll('#rlBody li').length, folds: document.querySelectorAll('#rlBody .rl-fold').length }; });
  const d2 = await dayLog();
  check('another day opens at 7 PM with about forty listings, the hours before and after folded', /^Show earlier (on \w+|tomorrow) midnight to 7 PM$/.test(d2.early) && d2.first === '7 PM' && d2.shown >= 30 && d2.shown <= 80 && /^Show later (on \w+|tomorrow) \d+ PM to midnight$/.test(d2.later), JSON.stringify(d2));
  await page.selectOption('#rlStation', 'whodunit'); await sleep(200);
  const d2s = await dayLog();
  check('one talk station\'s day prints whole', !d2s.folds && d2s.all > 20 && d2s.shown === d2s.all, JSON.stringify(d2s));
  // 6925's recordings come with the day they were heard as the loggers wrote it, "1 Jan 2009"; the radio puts the month
  // first, as its other dates have it (redate, src/page/03-dial-memory.js)
  await page.selectOption('#rlStation', 'numbers'); await sleep(200);
  const heard = await page.evaluate(() => [...document.querySelectorAll('#rlBody li, [id^="on-numbers"]')].map((e) => e.textContent.trim())), dayFirst = heard.filter((x) => /\b\d{1,2} [A-Z][a-z]{2} (19|20)\d\d\b/.test(x));
  check('6925\'s dates have the month first, on its poster and in the Radio Log', heard.some((x) => /\b[A-Z][a-z]{2} \d{1,2}, (19|20)\d\d\b/.test(x)) && !dayFirst.length, `${heard.length} listings: ${dayFirst.concat(heard).slice(0, 3).join('; ')}`);
  await page.selectOption('#rlStation', ''); await sleep(200);
  // A program's time asks which calendar to put it in, on a sheet whose title has the keyboard first, then each way in turn
  const on = () => page.evaluate(() => { const e = document.activeElement; return e.id || e.dataset.time || e.textContent; }), been = [];
  await page.evaluate(() => { const b = [...document.querySelectorAll('#rlBody .rl-at')].find((e) => e.getClientRects().length); b.dataset.time = 'the time'; b.focus(); });
  for (const key of ['Enter', 'Tab', 'Tab', 'Tab', 'Escape']) { await page.keyboard.press(key); await sleep(150); been.push(await on()); }
  check('Enter on a program\'s time asks which calendar to put it in, Tab goes through the ways, and Escape goes back to the time', been.join() === 'calh,calGoogle,calFile,Close,the time' && await page.evaluate(() => !document.querySelector('#cal').open), been.join(', '));
  const tune = await page.evaluate(() => { const b = [...document.querySelectorAll('#rlBody .rl-call')].find((e) => e.getClientRects().length); if (!b) return null; b.focus(); return { key: b.dataset.tune }; });
  if (tune) await page.keyboard.press('Enter');
  // 840 is two stations' place on the dial, each on the air in its own hours: KOTW's call letters, pressed after its
  // sunset, tune to WEMP. So the station to expect is the one on the air there now.
  const tcall = tune && await page.evaluate((k) => { const { STATIONS, holds } = window.SKY, at = STATIONS.find((S) => S.key === k); return STATIONS.find((S) => S.band === at.band && S.f === at.f && holds(S, Date.now() / 1000)).call; }, tune.key);
  check('Enter on a Radio Log call letters tunes that station', tune && (await until(async () => (await tuned()) === tcall, 6000)), 'tuned to ' + (await tuned()));

  // ---- Screen reader: the accessibility tree.
  const cdp = await ctx.newCDPSession(page); await cdp.send('Accessibility.enable');
  const { nodes } = await cdp.send('Accessibility.getFullAXTree');
  const live = nodes.filter((n) => !n.ignored);
  const controls = live.filter((n) => ['button', 'slider', 'link', 'combobox', 'checkbox', 'textbox'].includes(n.role && n.role.value));
  const unnamed = controls.filter((n) => !(n.name && n.name.value && n.name.value.trim()));
  check(`every one of ${controls.length} controls has a name`, !unnamed.length, unnamed.map((n) => n.role.value).join(', '));
  const sliders = controls.filter((n) => n.role.value === 'slider');
  check('every slider gives a value in words', sliders.length >= 3 && sliders.every((n) => n.value && n.value.value) && sliders.every((n) => /AM|FM|\d/.test(String(n.value.value))), sliders.map((n) => `${n.name.value}=${n.value ? n.value.value : '—'}`).join('; '));
  const toggles = await page.evaluate(() => ['#power', '#bAM', '#bFM', '#tHi', '#tAm'].map((s) => document.querySelector(s).getAttribute('aria-pressed')));
  check('power, band and tone say whether they are pressed', toggles.every((t) => t === 'true' || t === 'false'), toggles.join(','));
  const rows = await axOf(cdp, '#rows .row');
  check('station rows have short names (8 words or fewer) and say what is on in their description', rows.length === await page.evaluate(() => window.SKY.STATIONS.filter((S) => !S.sun || window.SKY.holds(S, Date.now() / 1000)).length) && rows.every((n) => words(n.name) <= 8 && /On now|Now playing/.test(n.desc)), rows.map((n) => `${n.name} (${n.desc.slice(0, 40)})`).join('; '));
  const misnamed = await labelInName(page, cdp);
  check('each preset key\'s name starts with what it shows, and each station row\'s is its label as shown', !misnamed.length, misnamed.join('; '));
  const grp = live.find((n) => n.role && n.role.value === 'group' && n.name && /presets/i.test(n.name.value));
  check('the presets are a named group that says how they work', grp && /hold/i.test(grp.description ? grp.description.value : ''), grp ? grp.description && grp.description.value : 'no group');
  const marks = await page.evaluate(() => ({ banner: !!document.querySelector('body > .wrap > header, body > header'), main: document.querySelectorAll('main').length, footer: !!document.querySelector('footer'), radio: !!document.querySelector('section[aria-label="Radio"]'), h1: [...document.querySelectorAll('h1')].map((h) => h.textContent), h2: [...document.querySelectorAll('h2')].map((h) => h.textContent) }));
  check('landmarks: a header, one main with the radio region in it, a footer', marks.banner && marks.main === 1 && marks.footer && marks.radio, JSON.stringify(marks));
  check('headings: the site, then On the dial, Radio Log and How it works', marks.h1.join() === 'Needle & Dial' && ['On the dial', 'Radio Log', 'How it works'].every((h) => marks.h2.includes(h)), JSON.stringify([marks.h1, marks.h2]));
  const hiddenFocusable = await page.evaluate(() => [...document.querySelectorAll('[aria-hidden="true"]')].flatMap((h) => [h, ...h.querySelectorAll('*')]).filter((e) => e.matches('a[href],button,input,select,textarea,[tabindex]:not([tabindex="-1"])')).length);
  check('nothing focusable is hidden from assistive technology', !hiddenFocusable, hiddenFocusable + ' elements');
  check('no script errors along the way', !errors.length, errors.join(' | '));
  const refused = await page.evaluate(() => window.__csp || []);
  check('the content policy refused nothing along the way', !refused.length, refused.join(' | '));

  // ---- Morning: Today's Radio Log shows about forty listings, then folds the rest of the day behind one button,
  // so a keyboard doesn't face a thousand stops. It opens at the present hour, on what's on now. Run in a time zone where
  // it is 7 AM now, whatever the hour here.
  {
    const off = ((7 - new Date().getUTCHours()) % 24 + 24) % 24, z = off > 12 ? off - 24 : off;
    const mctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, timezoneId: z ? `Etc/GMT${z > 0 ? '-' : '+'}${Math.abs(z)}` : 'UTC' });
    await mctx.route(/archive\.org/, (r) => r.fulfill({ status: 200, body: '{}' }));
    const mp = await mctx.newPage(), merr = [];
    mp.on('pageerror', (e) => merr.push(String(e)));
    await mp.goto(base); await mp.waitForFunction(() => window.SKY); await sleep(600);
    const log = () => mp.evaluate(() => { const b = document.querySelector('#rlBody .rl-later'), first = [...document.querySelectorAll('#rlBody .rl-hour')].find((e) => e.getClientRects().length);
      return { hour: new Date().getHours(), first: first ? first.querySelector('h3').textContent : '', btn: b ? b.textContent : '', open: b && b.getAttribute('aria-expanded'), focused: !!b && document.activeElement === b,
        shown: [...document.querySelectorAll('#rlBody li')].filter((li) => li.getClientRects().length).length, all: document.querySelectorAll('#rlBody li').length }; });
    const a = await log();
    check('in the morning, Today\'s Radio Log opens at the present hour', a.first === `${a.hour} AM`, JSON.stringify(a));
    check('it shows about forty listings and folds the rest of the day', (a.hour === 7 || a.hour === 8) && /^Show later today \d+ [AP]M to midnight$/.test(a.btn) && a.open === 'false' && a.shown >= 30 && a.shown <= 80 && a.all > 200, JSON.stringify(a));
    await mp.focus('#rlBody .rl-later'); await mp.keyboard.press('Enter'); await sleep(200);
    const b = await log();
    check('Enter on "Show later today" shows the whole day and keeps focus on the button', b.open === 'true' && b.focused && /^Hide later today/.test(b.btn) && b.shown > 200, JSON.stringify(b));
    check('no script errors in the morning', !merr.length, merr.join(' | '));
    await mctx.close();
  }

  // ---- Phones: at 360 by 740 the whole radio is on the first screen, its presets two rows of three that name their
  // stations; nothing scrolls sideways down to 320 px. An iPhone 15 or 16 is 393 by 852, of which Safari leaves the
  // page 692 px, or 632 with all its bars out (what the page's own svh unit measures, which its poster is sized by).
  for (const [w, h] of [[360, 740], [393, 692], [393, 632], [320, 568]]) {
    const pctx = await browser.newContext({ viewport: { width: w, height: h }, isMobile: true, hasTouch: true, deviceScaleFactor: 2 });
    await pctx.route(/archive\.org/, (r) => r.fulfill({ status: 200, body: '{}' }));
    const pp = await pctx.newPage(), perr = [];
    pp.on('pageerror', (e) => perr.push(String(e)));
    await pp.goto(base); await pp.waitForFunction(() => window.SKY); await pp.evaluate(() => document.fonts.ready); await sleep(400);
    const L = await pp.evaluate(() => {
      const keys = [...document.querySelectorAll('#presets button')].map((k) => { const n = k.querySelector('.kl'); return { x: k.offsetLeft, y: k.offsetTop, w: Math.round(k.getBoundingClientRect().width), bottom: Math.round(k.getBoundingClientRect().bottom), name: n && n.offsetWidth && n.scrollWidth <= n.clientWidth ? n.textContent : '' }; });
      return { rows: new Set(keys.map((k) => k.y)).size, cols: new Set(keys.map((k) => k.x)).size, widths: keys.map((k) => k.w), names: keys.map((k) => k.name), bottom: Math.max(...keys.map((k) => k.bottom)), scrollW: document.documentElement.scrollWidth };
    });
    if (w === 360) {
      check('on a phone the presets are two rows of three keys, each about 100 px wide and naming its station in full, on the first screen', L.rows === 2 && L.cols === 3 && L.widths.every((x) => x >= 90) && L.names.every(Boolean) && L.bottom <= h, JSON.stringify(L));
      const misnamedPhone = await labelInName(pp, await pctx.newCDPSession(pp));
      check('on a phone too, each preset key\'s name starts with what it shows', !misnamedPhone.length, misnamedPhone.join('; '));
      const E = await pp.evaluate(() => { const r = (s) => document.querySelector(s).getBoundingClientRect(), of = (...rs) => [Math.round(Math.min(...rs.map((x) => x.left))), Math.round(Math.max(...rs.map((x) => x.right)))]; return { card: of(r('#card')), controls: of(r('#power'), r('#tuneKnob')), presets: of(r('#presets')) }; });
      check('on a phone the card, the controls and the presets share their left and right edges', [E.controls, E.presets].every((e) => Math.abs(e[0] - E.card[0]) <= 1 && Math.abs(e[1] - E.card[1]) <= 1), JSON.stringify(E));
      // Touch holds: a key sinks as it's held; 0.7 s doesn't save, 0.9 s does.
      const cdp = await pctx.newCDPSession(pp);
      const bank = () => pp.evaluate(() => [...document.querySelectorAll('#presets button')].map((b) => b.querySelector('b').textContent));
      const touchHold = async (slot, ms, mid) => {
        const p = await pp.evaluate((s) => { const r = document.querySelector(`#presets button[data-slot="${s}"]`).getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; }, slot);
        await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [p] }); await sleep(mid);
        const m = await pp.evaluate(() => { const b = document.querySelector('#presets button.holding'); return b ? { slot: +b.dataset.slot, dy: Math.round(new DOMMatrix(getComputedStyle(b).transform).m42 * 10) / 10 } : null; });
        await sleep(ms - mid); await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] }); await sleep(400);
        return m;
      };
      const b0 = await bank(), m1 = await touchHold(3, 700, 450), b1 = await bank();
      check('on a phone, a key sinks as it\'s held, and a 0.7 s touch doesn\'t save over it', m1 && m1.slot === 3 && m1.dy > 0.5 && b1.join() === b0.join(), JSON.stringify({ m1, b0, b1 }));
      await touchHold(5, 1200, 600); const b2 = await bank();
      check('on a phone, holding a key 0.9 s saves the station to it', b2[5] !== b0[5] && !(await pp.evaluate(() => document.querySelector('.undo-box').hidden)), JSON.stringify({ b0, b2 }));
    }
    if (w === 393) check(`on an iPhone (393 by 852, ${h} of it Safari's to show the page in) the presets end on the first screen`, L.bottom <= h, `presets end at ${L.bottom} px`);
    // No control on the panel covers another: with SW added, the tone switch slid over it under about 400 px. The volume's
    // name is in the same box as its dots here, so it's measured against the biggest of them.
    const over = await pp.evaluate(() => {
      const els = [...document.querySelectorAll('.deck .card, .deck button, #tuneKnob, #volKnob circle:last-child, .deck .lbl')].filter((e) => e.getClientRects().length), hits = [];
      for (let i = 0; i < els.length; i++) for (let j = i + 1; j < els.length; j++) {
        const a = els[i].getBoundingClientRect(), c = els[j].getBoundingClientRect();
        const ox = Math.min(a.right, c.right) - Math.max(a.left, c.left), oy = Math.min(a.bottom, c.bottom) - Math.max(a.top, c.top);
        if (ox > 0.5 && oy > 0.5) hits.push(`${els[i].id || els[i].textContent || els[i].tagName} under ${els[j].id || els[j].textContent || els[j].tagName} by ${ox.toFixed(1)} px`);
      }
      return hits;
    });
    check(`nothing on the control panel covers anything else at ${w} by ${h}`, !over.length, over.join('; '));
    check(`nothing scrolls sideways at ${w} by ${h}`, L.scrollW <= w && !perr.length, `page ${L.scrollW} px wide ${perr.join(' | ')}`);
    await pctx.close();
  }

  // ---- axe-core: its WCAG 2.2 A and AA rules and best practices, on a desktop and a phone, light and dark, with the
  // radio off and then playing. Any violation fails; what axe can't decide by itself ("needs review") isn't counted.
  for (const [w, h] of [[1440, 900], [360, 740]]) {
    for (const scheme of ['light', 'dark']) {
      const actx = await browser.newContext({ viewport: { width: w, height: h }, colorScheme: scheme, ...(w < 500 ? { isMobile: true, hasTouch: true } : {}) });
      await actx.route(/archive\.org\/metadata/, (r) => r.fulfill({ status: 200, body: '{}' }));
      await actx.route(/archive\.org\/download/, (r) => r.fulfill({ status: 200, contentType: 'audio/wav', body: SILENCE }));
      const ap = await actx.newPage(), aerr = [];
      ap.on('pageerror', (e) => aerr.push(String(e)));
      await ap.goto(base); await ap.waitForFunction(() => window.SKY); await ap.evaluate(() => document.fonts.ready); await sleep(600);
      await ap.evaluate(flat); await ap.evaluate(AXE); // run as the test's own code: a script added to the page would be refused by its content policy
      for (const state of ['off', 'playing']) {
        if (state === 'playing') { await ap.click('#power'); await sleep(500); await ap.click('#presets button[data-slot="1"]'); await sleep(2500); }
        const v = await ap.evaluate(async () => (await window.axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] }, resultTypes: ['violations'] }))
          .violations.map((x) => `${x.id} (${x.impact}, ${x.nodes.length}: ${x.nodes.slice(0, 2).map((n) => n.target.join(' ')).join(', ')})`));
        check(`axe-core finds nothing wrong at ${w} px, ${scheme}, radio ${state}`, !v.length && !aerr.length, v.concat(aerr).join('; '));
      }
      // The sheet that asks which calendar a program goes in, from the log's next that hasn't begun: late in the day, tomorrow's
      await ap.evaluate(() => { const next = () => [...document.querySelectorAll('.rl-at')].find((e) => e.getClientRects().length); if (!next()) document.querySelector('#rlDays button[data-day="1"]').click(); next().click(); });
      const asks = await ap.evaluate(async () => [document.querySelector('#cal').open, ...(await window.axe.run('#cal', { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] }, resultTypes: ['violations'] })).violations.map((x) => `${x.id} (${x.impact}): ${x.nodes.slice(0, 2).map((n) => n.target.join(' ')).join(', ')}`)]);
      check(`axe-core finds nothing wrong with the calendar's sheet at ${w} px, ${scheme}`, asks.length === 1 && asks[0] && !aerr.length, asks.concat(aerr).join('; '));
      await actx.close();
    }
  }

  // ---- The pages beside the radio (audit T11, 8 Dec 2026): About, Updates, Stations with its lists open, the app's, the
  // fine print's two, Press, the one for an address the site doesn't have, and the ratings book's, shut (tools/test_ratings.js
  // opens it), through the same axe-core rules on a desktop and a phone, light and dark, with no sideways scroll, no script
  // error and nothing below the footer. tools/test_site_pages.py checks their links, policy and counts; this, that they stay usable.
  const BESIDE = ['about', 'updates', 'stations', 'app', 'privacy', 'terms-of-use', 'press', '404', 'ratings'];
  for (const name of BESIDE) {
    for (const [w, h] of [[1440, 900], [360, 740]]) {
      for (const scheme of ['light', 'dark']) {
        const sctx = await browser.newContext({ viewport: { width: w, height: h }, colorScheme: scheme, ...(w < 500 ? { isMobile: true, hasTouch: true } : {}) });
        const sp = await sctx.newPage(), serr = [];
        sp.on('pageerror', (e) => serr.push(String(e)));
        await sp.goto(base + name); await sp.evaluate(() => document.fonts.ready); await sleep(300);
        await sp.evaluate(() => { document.querySelectorAll('details').forEach((d) => { d.open = true; }); document.querySelectorAll('#past article').forEach((a) => { a.hidden = false; }); }); // Updates' posts still to come too
        // Measured before flat takes the waves off: they're wider than any screen, and a phone drags sideways over what sticks
        // out; and on a short page they go on below its end, where it scrolled a screen of nothing else (29 Dec 2026)
        const [wide, past] = await sp.evaluate(() => { const e = document.documentElement; return [e.scrollWidth - e.clientWidth, Math.round(e.scrollHeight - Math.max(e.clientHeight, document.querySelector('body > footer').getBoundingClientRect().bottom + scrollY))]; });
        await sp.evaluate(flat); await sp.evaluate(AXE);
        const v = await sp.evaluate(async () => (await window.axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] }, resultTypes: ['violations'] }))
          .violations.map((x) => `${x.id} (${x.impact}, ${x.nodes.length}: ${x.nodes.slice(0, 2).map((n) => n.target.join(' ')).join(', ')})`));
        check(`${name}: axe-core finds nothing wrong at ${w} px, ${scheme}, nothing scrolls sideways, and it ends at its footer`, !v.length && !serr.length && wide <= 1 && past <= 1, v.concat(serr, wide > 1 ? [`${wide} px of sideways scroll`] : [], past > 1 ? [`${past} px below the footer`] : []).join('; '));
        await sctx.close();
      }
    }
  }
  // The words on a page's poster, and those of them that run under its picture. From 600 px up the two stand side by side.
  const poster = () => {
    const pic = document.querySelector('.art').getBoundingClientRect(), words = [...document.querySelectorAll('.home, .head > :not(.art)')].filter((x) => x.checkVisibility());
    const boxes = (x) => { const r = document.createRange(); r.selectNodeContents(x); return [...r.getClientRects()]; };
    return { words: words.length, under: words.filter((x) => boxes(x).some((b) => b.right > pic.left && b.left < pic.right && b.bottom > pic.top && b.top < pic.bottom)).map((x) => `“${x.textContent.slice(0, 40)}”`) };
  };
  {
    const sctx = await browser.newContext(), sp = await sctx.newPage(), hid = [];
    for (const name of BESIDE) {
      await sp.goto(base + name); await sp.evaluate(() => document.fonts.ready);
      for (const w of [600, 640, 768, 900, 1024]) { await sp.setViewportSize({ width: w, height: 800 }); const { words, under } = await sp.evaluate(poster); if (words < 3 || under.length) hid.push(`${name} at ${w} px: ${under.join(', ') || `${words} lines of words`}`); }
    }
    check("the words on each page's poster stay clear of its picture, from 600 px to 1024", !hid.length, hid.join('; '));
    // The smallest phone's screen: a long word beside a picture can run off it, and nothing scrolls to show the rest.
    const off = []; await sp.setViewportSize({ width: 320, height: 640 });
    for (const name of BESIDE) {
      await sp.goto(base + name); await sp.evaluate(() => document.fonts.ready);
      const gone = await sp.evaluate(() => {
        const words = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), r = document.createRange(), out = [];
        for (let n; (n = words.nextNode());) { r.selectNodeContents(n); if (n.data.trim() && !n.parentElement.closest('.sr') && [...r.getClientRects()].some((b) => b.left < 0 || b.right > innerWidth)) out.push(`“${n.data.trim().slice(0, 40)}”`); }
        return out;
      });
      if (gone.length) off.push(`${name}: ${gone.join(', ')}`);
    }
    check('no word on a page beside the radio runs off a screen of 320 px', !off.length, off.join('; '));
    await sctx.close();
  }
  // What a browser shows of the RSS feed (tools/feed.py) is a page like those, but axe-core can't read it, as its root isn't html.
  // So this asks what its own layout could get wrong, from a window as high as a big monitor to a phone's by way of 200% zoom.
  for (const [w, h] of [[1850, 1980], [1440, 900], [640, 400], [360, 740], [320, 568]]) {
    const sctx = await browser.newContext({ viewport: { width: w, height: h } }), sp = await sctx.newPage();
    await sp.goto(base + 'feed.xml'); await sleep(300);
    const { words, under } = await sp.evaluate(poster), { wide, past, posts } = await sp.evaluate(() => {
      const e = document.documentElement;
      return { wide: e.scrollWidth - e.clientWidth, past: Math.round(e.scrollHeight - Math.max(e.clientHeight, document.querySelector('footer').getBoundingClientRect().bottom + scrollY)),
        posts: [document.querySelectorAll('item').length, [...document.querySelectorAll('article')].filter((x) => x.checkVisibility()).length] };
    });
    check(`feed.xml: a browser shows what it's for and its posts at ${w} px, with nothing under its picture, nothing scrolls sideways, and it ends at its footer`, words === 4 && posts[0] > 0 && posts[0] === posts[1] && !under.length && wide <= 1 && past <= 1,
      `${words} lines of words, ${posts[1]} of ${posts[0]} posts, ${under.join(', ') || 'none'} under its picture, ${wide} px of sideways scroll, ${past} px below the footer`);
    await sctx.close();
  }

  await browser.close(); server.close();
  let fail = 0;
  for (const r of results) { if (!r.ok) fail++; console.log(`${r.ok ? 'PASS' : 'FAIL'}  ${r.name}${r.ok ? '' : '\n      ' + r.detail}`); }
  console.log(fail ? `${fail} of ${results.length} Gate C checks failed` : `all ${results.length} Gate C checks passed`);
  process.exitCode = fail ? 1 : 0;
})().catch((e) => { console.error(e); process.exit(1); }); // an error leaves the browser and server open: don't hang
