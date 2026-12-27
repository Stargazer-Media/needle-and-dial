// src/page/17-radio-log.js, part of the page's own script (audit M9): the Radio Log: the week ahead, by day and hour.
// SPDX-License-Identifier: MPL-2.0
/* ---------- Radio Log: the week ahead, by day and hour, like a newspaper's radio column ---------- */
const RL = { day: 0, key: '', today: 0, early: false, later: false, turn: Infinity };
// About this many listings show at once: Today's from the present hour, another day's from the evening. A day with no
// more than LOG_WHOLE (one talk station's) prints whole.
const LOG_SOON = 40, LOG_WHOLE = 60, LOG_EVENING = 19;
function dayStart(k) { const d = new Date(nowS() * 1000); d.setHours(0, 0, 0, 0); d.setDate(d.getDate() + k); return d.getTime() / 1000; }
// How much of a day the log can list: up to the first week to come that isn't drafted (DRAFTED) or, if the day starts
// in one, none of it (null). A day can hold the week's turn: west of Eastern time, Sunday's last hours are Monday's.
function logUntil(from, to) {
  const on = weekAt(nowS());
  for (let k = weekAt(from); k <= weekAt(to - 1); k++) if (k > on && !DRAFTED.has(k)) return weekStart(k) > from ? weekStart(k) : null;
  return to;
}
function renderRadioLog() {
  RL.today = dayStart(0);
  const from = dayStart(RL.day), to = dayStart(RL.day + 1), sel = RL.key ? STATIONS.find((S) => S.key === RL.key) : null;
  // A redraw from elsewhere (a station's records arriving, 840 changing hands) keeps the keyboard where it was: on its
  // day tab, or on the station picker.
  const fa = document.activeElement, onDay = fa && fa.closest && fa.closest('#rlDays button[data-day]') ? fa.dataset.day : null, onPick = fa === $('#rlStation');
  // Seven days in one row on a phone, by their short names (.sm); the styles pick which of the two to show.
  const two = (long, short) => `<span class="lg">${long}</span><span class="sm">${short}</span>`;
  $('#rlDays').innerHTML = [0, 1, 2, 3, 4, 5, 6].map((k) => {
    const d = new Date(dayStart(k) * 1000), part = (o) => d.toLocaleDateString([], o);
    return `<button type="button" data-day="${k}" aria-pressed="${RL.day === k}">${k ? two(k === 1 ? 'Tomorrow' : part({ weekday: 'long' }), part({ weekday: 'short' })) : 'Today'} <small>${two(part({ month: 'short', day: 'numeric' }), part({ day: 'numeric' }))}</small></button>`;
  }).join('');
  $('#rlStation').innerHTML = `<option value="">All stations</option>` + STATIONS.map((S) => `<option value="${S.key}"${S.key === RL.key ? ' selected' : ''}>${S.call} · ${esc(nameOf(S))}</option>`).join('');
  if (onDay != null) { const b = $(`#rlDays button[data-day="${onDay}"]`); if (b) b.focus(); } else if (onPick) $('#rlStation').focus();
  const until = logUntil(from, to), soon = '<p class="rl-empty">Next week\u2019s programs are posted on Saturday.</p>';
  // Today's hold what began last night and is still on, too (no program runs across the week's turn).
  const now = nowS(), today = RL.day === 0, h0 = new Date(now * 1000).getHours(), eve = Math.max(from - 6 * HOUR, weekStart(weekAt(from)));
  const listed = (S) => (today && eve < from ? SCH.between(S, eve, from).filter((u) => u.end > now) : []).concat(SCH.between(S, from, until))
    .filter((u) => !S.sun || holds(S, u.at) || holds(S, u.end - 1)).map((u) => Object.assign(u, { S })); // 840's stations: what's on while each has it
  const shows = until === null ? [] : (sel ? [sel] : STATIONS.filter((S) => S.type !== 'music')).flatMap(listed).sort((a, b) => a.at - b.at || STATIONS.indexOf(a.S) - STATIONS.indexOf(b.S));
  // Today opens at the present hour, with whatever began before it and is still on at its head: it used to open at the hour
  // the oldest of those began, on some forty programs that were over.
  const hours = new Map(), hourIn = (u) => { const h = new Date(u.at * 1000).getHours(); return today && u.end > now && (u.at < from || h < h0) ? h0 : h; };
  for (const u of shows) { const h = hourIn(u); if (!hours.has(h)) hours.set(h, []); hours.get(h).push(u); }
  const music = sel || until === null ? '' : `<p class="rl-music">${andList(STATIONS.filter((S) => S.type === 'music').map((S) => `<b>${S.call}</b>`))} play records around the clock. Choose one above for its playlist.</p>`;
  const item = (u) => `<li data-at="${u.at}" data-end="${u.end}"><time datetime="${new Date(u.at * 1000).toISOString()}">${fmtTime(u.at).replace(/\s?[AP]M$/i, '')}</time><button type="button" class="rl-call" data-tune="${u.S.key}" aria-label="Tune to ${u.S.call} ${esc(u.S.fLabel)}">${u.S.call}</button><span class="rl-t"><a href="${details(u.seg.id)}" target="_blank" rel="noopener">${titled(progLabel(u.S, u.seg))}</a><span class="rl-len">${Math.max(1, Math.round((u.end - u.at) / 60))} min</span></span></li>`;
  // Another day opens at 7 PM. About forty listings show, and the hours before and after fold behind a button each (a
  // whole day is some 360 listings, two tab stops each).
  const groups = [...hours].sort((a, b) => a[0] - b[0]).map(([h, list]) => ({ h, list, early: false, later: false }));
  if (today || shows.length > LOG_WHOLE) {
    let i = groups.findIndex((g) => g.h >= (today ? h0 : LOG_EVENING)), shown = 0;
    if (i < 0) i = today ? groups.length : 0;
    groups.forEach((g, k) => { if (k < i) g.early = true; else { g.later = shown >= LOG_SOON; shown += g.list.length; } });
  }
  RL.turn = today ? new Date(now * 1000).setMinutes(60, 0, 0) / 1000 : Infinity; // when Today's folds move on: with the hour
  const early = groups.filter((g) => g.early), later = groups.filter((g) => g.later);
  const hourOf = (h) => new Date(new Date(from * 1000).setHours(h)).toLocaleTimeString([], { hour: 'numeric' }), edge = (h) => (h % 24 ? hourOf(h) : 'midnight');
  const when = today ? 'today' : RL.day === 1 ? 'tomorrow' : 'on ' + new Date(from * 1000).toLocaleDateString([], { weekday: 'long' });
  const fold = (k, word, gs) => gs.length ? `<button type="button" class="rl-fold rl-${k}" aria-expanded="${RL[k]}">${RL[k] ? 'Hide' : 'Show'} ${word} ${when} <small>${edge(gs[0].h)} to ${edge(gs[gs.length - 1].h + 1)}</small></button>` : '';
  const sec = (g) => `<section class="rl-hour"${(g.early && !RL.early) || (g.later && !RL.later) ? ' hidden' : ''}><h3>${hourOf(g.h)}</h3><ul>${g.list.map(item).join('')}</ul></section>`;
  const hoursOf = (gs) => (gs.length ? `<div class="rl-hours">${gs.map(sec).join('')}</div>` : '');
  const none = groups.length === early.length ? `<p class="rl-empty">${early.length ? 'Nothing more today.' : 'Nothing listed.'}</p>` : '';
  $('#rlBody').innerHTML = until === null ? soon : music + fold('early', 'earlier', early) + hoursOf(groups.filter((g) => !g.later)) + none + fold('later', 'later', later) + hoursOf(later) + (until < to ? soon : '');
  updateRadioLog();
}
// Marks what's over and what's on now, without redrawing (so keyboard focus stays put).
function updateRadioLog() {
  if (dayStart(0) !== RL.today) return renderRadioLog(); // past midnight: Today is a new day
  if (nowS() >= RL.turn && !document.querySelector('.radiolog').contains(document.activeElement)) return renderRadioLog(); // an hour is over
  const now = nowS();
  for (const li of $('#rlBody').querySelectorAll('li')) { const at = +li.dataset.at, end = +li.dataset.end; li.classList.toggle('now', at <= now && now < end); li.classList.toggle('past', end <= now); if (at <= now && now < end) li.setAttribute('aria-current', 'time'); else li.removeAttribute('aria-current'); }
}
function renderRights() { $('#rightsList').innerHTML = STATIONS.map(S => `<li><b>${S.call}${S.name === S.call ? '' : ' ' + esc(S.name)}:</b> ${esc(S.rights.replace('{pd}', () => pdYear(weekAt(nowS()))))}${S.note ? ' ' + esc(S.note) : ''}</li>`).join('') + '<li><b>Commercials:</b> from the Archive’s Old Time Radio Advertisements collection.</li>'; }
renderRights();
{ const beds = STATIONS.filter((S) => ANN[S.key] && ANN[S.key].bed); // the jingles' music, credited station by station
  $('#jingleList').innerHTML = beds.map((S) => `<li><b>${S.call}:</b> ${esc(ANN[S.key].bed)}</li>`).join('');
  $('#jinglesh').hidden = $('#jingleNote').hidden = !beds.length; }

