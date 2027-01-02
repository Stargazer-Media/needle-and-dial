// src/page/16-rendering.js, part of the page's own script (audit M9): the tab's title, the card and the dial's rows.
// SPDX-License-Identifier: MPL-2.0
/* ---------- Rendering ---------- */
// The tab's title: what's playing and where, or the site's name with the radio off. The app's window has the name on it already.
// And the same on the bar over one of the site's other pages, in the app, or in their place what's wrong.
const BASE_TITLE = document.title;
function setTitle(where, what, wrong) {
  const t = [where, what].filter(Boolean).join(' · '), full = (PREVIEW ? 'Preview · ' : '') + (t ? t + (APP.matches ? '' : ' — Needle & Dial') : BASE_TITLE);
  if (document.title !== full) document.title = full;
  for (const [id, say] of [['#overCall', wrong ? '' : where || 'Off'], ['#overSay', wrong || what || '']]) if ($(id).textContent !== say) $(id).textContent = say;
}
// The time at the top, to the second (the owner, 1 January 2027), by the schedule's clock: it changes as each second begins.
function showTime() {
  const ms = nowS() * 1000; $('#clock').textContent = new Date(ms).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit', second: '2-digit' });
  setTimeout(showTime, 1000 - ms % 1000);
}
function render() {
  const now = nowS();
  if (markRow.k !== TUNED) { markRow(); markPresets(); } const card = $('#card');
  if (!R.on) { setTitle('', '', SLEEP.offAt ? `The sleep timer turned the radio off at ${fmtTime(SLEEP.offAt)}.` : ''); card.dataset.key = ''; card.dataset.state = 'off'; card.innerHTML = `<div class="st-line"><span class="call">Off</span><span class="st-fmt">${((n) => COUNT[n] || n)(STATIONS.filter((S) => holds(S, nowS())).length)} stations are on the air right now.</span></div>${SLEEP.offAt ? `<div class="ptitle">The sleep timer turned the radio off at ${fmtTime(SLEEP.offAt)}.</div><div class="pline">Press power to listen again. <a href="#sleeph">The sleep timer</a> is under How it works.</div>` : navigator.onLine === false ? '<div class="ptitle">This device is offline.</div><div class="pline">The programs come over the internet, so they’ll be back when it is.</div>' : ASKED && ASKED.band === R.band && Math.abs(ASKED.f - R.f[R.band]) < 0.01 ? `<div class="ptitle">Press power to hear ${esc(ASKED.fLabel)}.</div><div class="pline">The needle is there already. Static between stations is part of the experience.</div>` : '<div class="ptitle">Press power to warm up the tubes.</div><div class="pline">Then drag the dial or press a preset. Static between stations is part of the experience.</div>'}`; return; }
  const dialAt = fqOf(R.band, R.f[R.band]) + ' ' + (R.band === 'SW' ? 'MHz' : R.band); // as the poster has it
  if (nowS() - warmT < 1.2) { setTitle(dialAt); card.dataset.key = ''; card.dataset.state = 'warm'; card.innerHTML = `<div class="st-line"><span class="call">${dialAt}</span></div><div class="ptitle">Warming up…</div>`; return; }
  const { S, s } = strongest();
  let warn = (archiveDown() ? (OUTAGE.why === 'this device is offline' ? 'This device is offline, so nothing can play; the radio picks up when it’s back.' : 'The Internet Archive isn’t answering, so nothing can play; the radio keeps trying.') : TROUBLE) || (A.blocked ? 'Your browser stopped the radio. Tap anywhere on the page to start it again.' : A.held ? 'Paused by your phone or browser. Tap anywhere on the page to resume.' : '');
  const late = !S || s <= 0 ? [...LATE.values()].find((x) => x.band === R.band && holds(x, now) && signalOf(x, R.f[R.band]) > 0.5) : null; // a station still waiting for its records: of 840's two, the one that has the frequency now
  if (!TUNED || !S || S !== TUNED) { const near = S && s > 0 ? `Getting closer to ${S.call} ${S.fRest}.` : late ? `${late.call} ${late.fRest}: tuning in. Its schedule is on its way.` : 'Nothing on this frequency. Keep turning, or press a double arrow to seek.'; setTitle(dialAt, 'Static', warn); card.dataset.key = ''; card.dataset.state = 'static'; card.innerHTML = `<div class="st-line"><span class="call">${dialAt}</span><span class="st-fmt">Static</span></div><div class="ptitle">${near}</div>${warn ? `<div class="trouble">${esc(warn)}</div>` : ''}`; drawEye(s); return; }
  const c = SCH.at(TUNED, now), F = filling() && PLAY.S === TUNED ? FILL.cur : null, seg = F ? F.it : c.seg, off = F ? now - F.at : c.off;
  const al = alerting(), d = onNow(TUNED, seg), el = A.kind === 'media' && isMedia(seg) ? A.el : null;
  const nxt = SCH.upcoming(TUNED, now, 1, now + DAY)[0]; // "Next at" gives a time, so only within the day ahead
  const waiting = A.kind === 'loading' && now > c.start + (c.seg.lead || 0); // a stretch whose bytes aren't here yet (src/page/08-bytes.js)
  if (al) warn = ''; // whatever is wrong with the program, the alert is heard
  const buffering = !!((waiting || (el && (el.readyState < 3 || el.seeking))) && !warn && !al);
  if (buffering && A.stalls[PLAY.key] > 2) warn = 'The Internet Archive is slow to send this recording. It plays as soon as it comes.'; // asked for again twice, to no answer (stallCheck)
  setTitle(TUNED.call, d.title, warn);
  if (BACK && (BACK.S !== TUNED || !card.dataset.key || al || (BACK.wrong !== null && warn && warn !== BACK.wrong))) BACK = null; // the ticket's back (src/page/15-played.js) gives way to news
  if (BACK && BACK.wrong === null) BACK.wrong = warn;
  const key = (BACK ? ['back', TUNED.key, c.week, c.i] : [TUNED.key, c.week, c.i, F ? 'filler ' + FILL.i : '', warn, buffering, nxt ? nxt.at : 0, al ? al.at : '']).join('|');
  if (card.dataset.key !== key) {
    card.dataset.key = key; card.dataset.state = 'tuned';
    const at = card.contains(document.activeElement) ? document.activeElement : null, held = at && (at.id || at.textContent); // the keyboard keeps its place
    const link = al ? (al.u ? `<a href="${esc(al.u)}" target="_blank" rel="noopener">The ${esc(al.d.slice(-4))} bulletin</a>` : '') : isMedia(seg) ? `<a href="${details(seg.id)}" target="_blank" rel="noopener">Archive item</a>` : '';
    const report = `<a class="report" href="${esc(reportURL())}" title="Flag this for review: writes an email to ${REPORT_TO} in your mail app, with what’s playing filled in">Report<span class="by"> by email</span></a>`;
    card.innerHTML = `<div class="st-line"><span class="call">${TUNED.call}</span><span class="st-name"><span>${esc(TUNED.fRest)}</span> <span>${esc(nameOf(TUNED))}</span></span><span class="st-fmt">${esc(fmtOf(TUNED, c.week))}</span></div>` + (BACK ? ticketBack(now) : `<div class="kicker"><span>${esc(d.kick || '')}${buffering ? ' · tuning in…' : ''}</span><span class="with" id="pWith"></span></div><div class="ptitle" title="${esc(d.title)}">${titled(d.title)}</div><div class="pline" title="${esc(d.line)}">${titled(d.line)}</div>${d.lic ? `<div class="prights">${d.credit ? `<span class="pcredit" title="${esc(d.credit)}"><span class="sr">Credit: </span>${esc(d.credit)}</span><span class="psep" aria-hidden="true">·</span>` : ''}${d.lic.url ? `<a class="plic" href="${esc(d.lic.url)}" target="_blank" rel="noopener license" title="The license this recording is shared under">${esc(d.lic.name)}</a>` : `<span class="plic">${esc(d.lic.name)}</span>`}</div>` : ''}
    ${warn ? `<div class="trouble">${esc(warn)}</div>` : ''}
    <div class="prog"><span id="pEl"></span><span class="bar"><i id="pBar"></i></span><span>${fmtDur(al ? al.end : seg.e0 != null ? seg.e0 - seg.s0 : seg.d - (seg.lead || 0))}</span></div>
    <div class="links">${link}${report}${ticketKeys('Just played')}${nxt ? `<span class="nextup" title="${esc(progLabel(TUNED, nxt.seg))}">Next at ${fmtTime(nxt.at)}: ${esc(progLabel(TUNED, nxt.seg))}</span>` : ''}</div>`);
    if (at) ([...card.querySelectorAll('a,button')].find((e) => (e.id || e.textContent) === held) || $('#turn')).focus({ preventScroll: true });
    fitCard();
  }
  if (BACK) { drawEye(s); return; }
  // a piece of a recording the station stopped for a break (Mission Control's): where it is in the whole recording
  const pl = seg.lead || 0, po = Math.max(0, off - pl), into = al ? now - al.at : seg.e0 != null ? seg.skip - seg.s0 + po : po, len = al ? al.end : seg.e0 != null ? seg.e0 - seg.s0 : seg.d - pl;
  showCompany();
  $('#pEl').textContent = fmtDur(into); $('#pBar').style.setProperty('--at', Math.min(100, into / len * 100).toFixed(1) + '%');
  drawEye(s);
}
// The card is one height whatever it says, so nothing under it moves: the line under the title gets a second only where
// everything else still fits, and with no line left for what's on next, that goes.
function fitCard() {
  const card = $('#card'), line = card.querySelector('.pline'), n = card.querySelector('.nextup'), links = card.querySelector('.links'); if (!links) return;
  const over = () => (n && n.getClientRects().length ? n : links).getBoundingClientRect().bottom > card.getBoundingClientRect().bottom - parseFloat(getComputedStyle(card).paddingBottom) + 3;
  if (n) n.hidden = false;
  if (line) { line.classList.add('two'); if (over()) line.classList.remove('two'); }
  if (n) n.hidden = over();
}
// On the dial: each station's row is a button that stays put while its text updates, so keyboard focus survives the refresh.
// Its poster is asked for as the row comes near the screen.
const WALL = new IntersectionObserver((seen) => { for (const { isIntersecting, target } of seen) if (isIntersecting) { target.classList.add('near'); WALL.unobserve(target); } }, { rootMargin: '300px' });
function renderLog() {
  const now = nowS(), box = $('#rows');
  if (!box.querySelector('.row')) {
    box.innerHTML = BANDS.map((b) => `<div class="band" data-band="${b}"><h3>${b === 'SW' ? 'Shortwave' : b + ' band'}</h3>${bandStations(b).map((S) => `<button class="row" data-key="${S.key}" aria-describedby="fm-${S.key} on-${S.key}-0 on-${S.key}-1"></button>`).join('')}</div>`).join('');
    for (const el of box.querySelectorAll('.row')) WALL.observe(el);
  }
  for (const el of box.querySelectorAll('.row')) {
    const S = STATIONS.find((x) => x.key === el.dataset.key), cur = SCH.current(S, now), up = SCH.upcoming(S, now, 2, now + DAY); // times only: the day ahead
    const nowTxt = S.type === 'music' ? progLabel(S, cur.seg.k === 'music' ? cur.seg : null) || 'Station break' : cur.seg.k === 'signon' || cur.seg.k === 'signoff' ? progLabel(S, cur.seg) : (cur.inProg ? progLabel(S, cur.head) : 'Between programs');
    const sinceTxt = S.type === 'music' ? 'Now playing' : (cur.inProg ? 'On now · since ' + fmtTime(cur.at) : 'On now');
    // A row is named by its label as shown, call letters, frequency and name, from its own text (audit C1: a name must
    // hold the visible label, so a voice user can say what they see). The format and what's on are its description:
    // hidden from the name, which stays short, and read from aria-describedby.
    const html = `<span class="rc"><span class="rp"><b>${S.call}</b> <i>${esc(S.fLabel)}</i></span><span class="sr">, </span><span class="rn">${esc(nameOf(S))}<span aria-hidden="true"> · </span><span id="fm-${S.key}" aria-hidden="true">${esc(fmtOf(S, weekAt(now)))}<span class="sr">.</span></span></span></span>
      <span class="slot" id="on-${S.key}-0" aria-hidden="true"><small>${sinceTxt}</small><span class="sr">: </span><span class="t">${titled(nowTxt)}</span></span>
      ${up.map((u, i) => `<span class="slot${i ? ' later' : ''}" id="on-${S.key}-${i + 1}" aria-hidden="true"><small>${i ? '' : 'Next at '}${fmtTime(u.at)}</small><span class="sr">: </span><span class="t">${titled(progLabel(S, u.seg))}</span></span>`).join('')}`;
    if (el._html !== html) { el._html = html; el.innerHTML = html; }
  }
  markRow();
}
function markRow() { for (const el of document.querySelectorAll('#rows .row')) el.setAttribute('aria-current', String(!!TUNED && el.dataset.key === TUNED.key)); markRow.k = TUNED; }
