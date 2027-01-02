// SPDX-License-Identifier: MPL-2.0
// The ratings book's page (docs/ratings.md): how many listened to each station, hour by hour, for the owner alone. The program
// at Cloudflare that counts the listeners keeps the figures (listeners/book.js), and gives them to whoever has the key, which
// comes in the private link, after its #. This browser then keeps the key and the address loses it, so that neither a picture
// of the page nor its address, sent to somebody, lets them in. tools/ratings.py writes the page, with what this needs where
// it says BOOK: where the book is, and the stations in the dial's order, each [its key, its call letters, its name, both].
(() => {
  const B = __BOOK__, NAMED = new Map(B.stations.map(([k, call, name, both]) => [k, { k, call, name, both }]));
  const HOUR = 3600000, KEY = 'needle-dial.ratings', OWN = 'needle-dial.own'; // the key; and the mark by which the radio leaves itself out of the book (src/page/10-company.js)
  const $ = (id) => document.getElementById(id);
  const kept = (k, v) => { try { if (v === undefined) return localStorage.getItem(k); if (v) localStorage.setItem(k, v); else localStorage.removeItem(k); } catch (e) {} return null; };
  const el = (tag, as, ...inside) => { const e = Object.assign(document.createElement(tag), as); e.append(...inside); return e; };

  // ---- Days and hours, by this device's clock. The book numbers its hours from 1970, in Greenwich.
  const midnight = (d, n = 0) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n), monday = (d, weeks = 0) => midnight(d, 7 * weeks - (d.getDay() + 6) % 7);
  const today = () => midnight(new Date()), days = (d, n) => Array.from({ length: n }, (_, i) => midnight(d, i));
  const hoursIn = (from, to) => { const out = []; for (let n = Math.floor(from / HOUR); n * HOUR < to; n++) out.push(n); return out; };
  const onClock = (n) => new Date((n + .5) * HOUR).getHours(), oclock = (h) => `${h % 12 || 12} ${h % 24 < 12 ? 'AM' : 'PM'}`;
  const during = (h) => `${(h + 1) % 12 ? h % 12 || 12 : oclock(h)} to ${oclock(h + 1)}`; // 8 to 9 PM, and 11 AM to 12 PM
  const date = (d, how) => d.toLocaleDateString('en-US', { month: 'long', day: 'numeric', ...how });
  const weekday = (d) => d.toLocaleDateString('en-US', { weekday: 'long' }), dated = (d) => date(d, { weekday: 'long', ...(d.getFullYear() !== today().getFullYear() && { year: 'numeric' }) });
  const plain = (v) => (v >= 9.95 ? Math.round(v).toLocaleString('en-US') : v > 0 && v < .05 ? '<0.1' : v.toFixed(1).replace('.0', '')), many = (n, one, more = one + 's') => `${n.toLocaleString('en-US')} ${n === 1 ? one : more}`;
  const listed = (x, last) => (x.length < 3 ? x.join(` ${last} `) : `${x.slice(0, -1).join(', ')}, ${last} ${x.at(-1)}`); // one, two, and three

  // ---- What's on the page: the day, or its week; the station whose week is at the foot, or '' for all of them; and the book,
  // as far as it has been read (had: from one hour to another). page is how many weeks of days there are to pick from at once.
  const WIDE = ['1000', '600'].map((w) => matchMedia(`(min-width:${w}px)`)), page = () => (WIDE[0].matches ? 5 : WIDE[1].matches ? 3 : 2), AT = { day: today(), week: false, station: '' };
  let key = '', book = null, had = null, drawn = null, asked = 0;
  const start = () => (book && book.first !== null ? midnight(new Date(book.first * HOUR)) : today()); // the book's first day
  const shown = () => { // the weeks that AT's is among: the newest of them end with this one, or start with the book's first
    const n = page(), newest = Math.max(monday(today()), book ? monday(start(), n - 1) : 0), back = Math.floor(Math.round((newest - monday(AT.day)) / (7 * 24 * HOUR)) / n), last = monday(new Date(newest), -n * back);
    return [monday(last, 1 - n), monday(last, 1)];
  };
  // Some hours' figures for a station, or for all: the time listened, the times tuned in, the most at once and when that was, and
  // how long those hours have been so far, since the book began.
  function sum(hours, station) {
    const t = { ms: 0, came: 0, most: 0, when: null, past: 0 };
    for (const n of hours) {
      const hour = book.hours[n] || {}, lines = station ? [hour[station]] : Object.entries(hour).filter(([k]) => NAMED.has(k)).map(([, x]) => x);
      if (book.first !== null && n >= book.first) t.past += Math.max(0, Math.min(HOUR, Date.now() - n * HOUR));
      let most = 0; for (const x of lines) if (x) { t.ms += x[0]; t.came += x[1]; most = Math.max(most, x[2]); }
      if (!station && hour['']) most = Math.max(most, hour[''][2]);
      if (most > t.most) { t.most = most; t.when = n; }
    }
    return t;
  }

  // ---- Reading it: the weeks shown, and from then on, each minute, only what's new. That's from the hour before the last one
  // read, which can still get the time of a radio that has just gone. The first time it opens, this browser keeps the key, and
  // its own radio is marked as the owner's, or the book would be mostly the owner listening.
  const LEDE = $('now'), tell = (words) => { if (LEDE.textContent !== words) LEDE.textContent = words; };
  const span = () => { const [a, b] = shown(); return [Math.floor(a / HOUR), Math.min(Math.ceil(b / HOUR), Math.floor(Date.now() / HOUR) + 1)]; };
  async function ask(from, to) { // null, if the key isn't the book's; undefined, if there's no answer
    try { const r = await fetch(B.at, { method: 'POST', body: JSON.stringify({ key, from, to }) }); return r.status === 403 ? null : await r.json(); } catch (e) { return undefined; }
  }
  async function read() {
    const [from, to] = span(), mine = ++asked, on = had && had[0] <= from && from <= had[1], got = await ask(on ? Math.min(had[1] - 2, to) : from, to);
    if (mine !== asked) return; // something else has been asked for since
    if (!got) { Object.assign(AT, drawn); lost(got); return; }
    book = { ...got, hours: on ? { ...book.hours, ...got.hours } : got.hours }; had = on ? [had[0], Math.max(had[1], to)] : [from, to];
    if (!kept(KEY)) kept(OWN, '1');
    kept(KEY, key); draw();
  }
  function lost(got) {
    if (got !== null) { tell('The ratings book can’t be reached right now. It’s tried again every minute.'); return; }
    if (kept(KEY) === key) kept(KEY, '');
    key = ''; $('book').hidden = true; tell('That link doesn’t open the ratings book. It’s private, and opens only with its owner’s own.');
  }
  // Turned to another day, or to another station's week: what's there stays until the rest has come, if that has to be asked for.
  async function turn(to) {
    Object.assign(AT, to); const [from] = span();
    if (had[0] <= from && from < had[1]) { draw(); return; }
    $('book').classList.add('waits'); await read(); $('book').classList.remove('waits');
  }

  // ---- Showing it. It's all drawn anew, and what had the keyboard's focus gives it to what's in its place (data-at).
  const at = (e, name) => { e.dataset.at = name; return e; }, find = (name) => document.querySelector(`[data-at="${name}"]`);
  function draw() {
    drawn = { ...AT }; const { at: focus } = (document.activeElement && document.activeElement.dataset) || {};
    const on = Object.entries(book.now).filter(([k]) => NAMED.has(k)).sort((a, b) => b[1] - a[1]), all = on.reduce((n, [, x]) => n + x, 0);
    const most = on.length > 5 ? on.slice(0, 4) : on, others = on.slice(most.length), where = most.map(([k, n]) => `${on.length > 1 ? `${n.toLocaleString('en-US')} ` : ''}on ${NAMED.get(k).both}`);
    if (others.length) where.push(`${others.reduce((n, [, x]) => n + x, 0).toLocaleString('en-US')} on ${others.length} other stations`);
    tell(!all ? `Nobody${kept(OWN) ? ' else' : ''} is listening right now.` : `${many(all, 'radio is', 'radios are')} on right now${where.length > 1 ? ':' : ','} ${listed(where, 'and')}.`);
    $('book').hidden = false;
    const mon = monday(AT.day), [from, to] = AT.week ? [mon, midnight(mon, 7)] : [AT.day, midnight(AT.day, 1)], hours = hoursIn(from, to), t = sum(hours, '');
    const weekOf = `the week of ${date(mon, mon.getFullYear() !== today().getFullYear() ? { year: 'numeric' } : {})}`;
    $('when').textContent = AT.week ? weekOf.replace('the', 'The') : dated(AT.day);
    for (const [id, is] of [['day', !AT.week], ['week', AT.week]]) $(id).ariaPressed = is;
    $('back').disabled = from <= start(); $('on').disabled = to > new Date();
    $('back').ariaLabel = AT.week ? 'The week before' : 'The day before'; $('on').ariaLabel = AT.week ? 'The week after' : 'The day after';
    drawDays(from, to);

    $('sums').replaceChildren(...[
      ['Hours listened', plain(t.ms / HOUR), ''],
      ['Listeners on average', plain(t.past ? t.ms / t.past : 0), ''],
      ['Most at once', t.most.toLocaleString('en-US'), t.most ? (AT.week ? `${weekday(new Date(t.when * HOUR))}, ` : '') + during(onClock(t.when)) : ''],
      ['Times tuned in', t.came.toLocaleString('en-US'), t.came ? `${t.ms / t.came < 30000 ? 'under a minute' : many(Math.round(t.ms / t.came / 60000), 'minute')} each` : ''],
    ].map(([what, n, more]) => el('div', {}, el('dt', { textContent: what }), el('dd', { textContent: n }), ...(more ? [el('dd', { className: 'more', textContent: more })] : []))));

    const heard = [...NAMED.values()].map((s) => ({ s, t: sum(hours, s.k) })).filter((x) => x.t.ms).sort((a, b) => b.t.ms - a.t.ms), quiet = [...NAMED.values()].filter((s) => !heard.some((x) => x.s === s));
    const pick = (k, ...inside) => { const b = at(el('button', { type: 'button', ariaPressed: AT.station === k, onclick: () => turn({ station: k }) }, ...inside), `each ${k}`); if (k) b.dataset.key = k; return b; };
    const stamp = () => el('i', { className: 'stamp' });
    table($('each'), 'Station', [
      { id: '', head: pick('', stamp(), el('span', {}, el('b', { textContent: 'All' }), 'stations')), who: 'All stations', hours, station: '', share: 1, total: true },
      ...heard.map(({ s, t: x }) => ({ id: s.k, head: pick(s.k, stamp(), el('span', {}, el('b', { textContent: s.call }), s.name)), who: s.both, hours, station: s.k, share: x.ms / t.ms })),
    ]);
    $('quiet').textContent = !heard.length ? 'Nobody was listening.' : quiet.length ? `Nobody listened to ${listed(quiet.map((s) => s.both), 'or')}.` : '';

    $('weekOf').textContent = `${AT.station ? NAMED.get(AT.station).both : 'All stations'}, ${weekOf}`;
    table($('by'), 'Day', days(mon, 7).filter((d) => d < new Date()).map((d) => ({ id: +d, head: el('span', {}, el('b', { textContent: weekday(d) }), date(d)), who: dated(d), hours: hoursIn(d, midnight(d, 1)), station: AT.station })));
    $('own').textContent = kept(OWN) ? 'What you listen to in this browser is left out of the book.' : 'What you listen to in this browser is in the book, with everybody else’s.';
    $('mine').textContent = kept(OWN) ? 'Put it in' : 'Leave it out';
    if (focus && find(focus)) find(focus).focus({ preventScroll: true });
  }

  // The days to pick from, in weeks: a bar each, as high as it was listened to, to one scale, which is an hour's at least
  function drawDays(from, to) {
    const [first] = shown(), since = start(), weeks = Array.from({ length: page() }, (_, i) => days(monday(first, i), 7)), ms = (d) => sum(hoursIn(d, midnight(d, 1)), '').ms, longest = Math.max(...weeks.flat().map(ms)), top = Math.max(HOUR, longest);
    let marked = false;
    $('days').replaceChildren(...weeks.map((week) => el('div', {}, el('span', { textContent: date(week[0]) }), ...week.map((d) => {
      const n = ms(d), bar = el('i', { className: n ? 'bar' : '' }), b = at(el('button', { type: 'button', disabled: d < since || d > new Date(), ariaPressed: d >= from && d < to, ariaLabel: `${dated(d)}: ${plain(n / HOUR).replace('<', 'under ')} ${plain(n / HOUR) === '1' ? 'hour' : 'hours'} listened`, onclick: () => turn({ day: d }) }), `day ${+d}`);
      bar.style.setProperty('--v', n / top);
      if (n && n === longest && !marked) { marked = true; bar.dataset.most = `${plain(n / HOUR)} h`; } // the longest says how long
      b.append(bar, el('span', { textContent: weekday(d)[0] })); return b;
    }))));
  }

  // A table of hours: each line's totals, and then how many were listening in each hour of the day, on average, as a figure and a
  // bar. A line that's for more than one day has the average of them. The bars of a table are to one scale, which is one
  // listener's at least; the line for all the stations has none, as it would leave theirs too small to tell apart.
  function table(t, what, lines) {
    const share = lines.some((l) => l.share !== undefined), now = new Date().getHours(), stop = t.querySelector('td[tabindex="0"]');
    for (const l of lines) { l.t = sum(l.hours, l.station); l.by = Array.from({ length: 24 }, (_, h) => sum(l.hours.filter((n) => onClock(n) === h), l.station)); }
    const top = Math.max(1, ...lines.filter((l) => !l.total).flatMap((l) => l.by.map((x) => (x.past ? x.ms / x.past : 0)))), present = lines.some((l) => l.hours.includes(Math.floor(Date.now() / HOUR)));
    const names = [what, 'Hours listened', ...(share ? ['Share'] : []), 'Times tuned in', 'Most at once', ...Array.from({ length: 24 }, (_, h) => (h % 12 ? String(h % 12) : oclock(h)))], own = names.length - 24;
    t.replaceChildren(el('thead', {}, el('tr', {}, ...names.map((n, i) => { const th = el('th', { scope: 'col', textContent: n, className: i < own ? '' : present && i - own === now ? 'hour now' : 'hour' }); if (i >= own) th.ariaLabel = during(i - own); return th; }))),
      el('tbody', {}, ...lines.map((l) => el('tr', { className: l.total ? 'total' : '' }, el('th', { scope: 'row' }, l.head), ...[plain(l.t.ms / HOUR), ...(share ? [l.t.ms ? `${Math.round(l.share * 100)}%` : ''] : []), l.t.came.toLocaleString('en-US'), l.t.most.toLocaleString('en-US')].map((textContent) => el('td', { textContent })),
        ...l.by.map((x, h) => {
          const v = x.past ? x.ms / x.past : 0, td = at(el('td', { className: x.past ? 'hour' : 'hour not', tabIndex: -1 }), `${t.id} ${l.id} ${h}`), bar = el('i');
          if (v) { bar.style.setProperty('--v', v / top); td.append(el('span', { textContent: v < .05 ? '·' : plain(v) }), ...(l.total ? [] : [bar])); }
          td.says = [x.past ? `${plain(v).replace('<', 'Under ')} on average` : '', `${l.who}, ${during(h)}`, v ? `${x.most} at most, ${x.came ? `tuned in ${x.came === 1 ? 'once' : x.came === 2 ? 'twice' : `${x.came} times`}, ` : ''}${many(Math.max(1, Math.round(x.ms / 60000)), 'minute')} in all` : ''];
          return td;
        })))));
    ((stop && find(stop.dataset.at)) || t.querySelector('td.hour')).tabIndex = 0; // one stop for the keyboard, which the arrows move
  }

  // ---- What an hour's figure stands for, beside it: under the pointer, on a press, and by the arrow keys
  const TIP = $('tip');
  function say(td) {
    if (!td || !td.says || !td.says[0]) { TIP.hidden = true; return; }
    TIP.replaceChildren(...td.says.filter(Boolean).map((textContent, i) => el(i ? 'span' : 'b', { textContent }))); TIP.hidden = false;
    const b = td.getBoundingClientRect(), { offsetWidth: w, offsetHeight: h } = TIP;
    TIP.style.left = Math.max(8, Math.min(document.documentElement.clientWidth - w - 8, b.left + b.width / 2 - w / 2)) + 'px'; TIP.style.top = (b.top > h + 12 ? b.top - h - 4 : b.bottom + 4) + 'px';
  }
  const hour = (e) => e.target.closest && e.target.closest('td.hour');
  for (const t of [$('each'), $('by')]) {
    t.addEventListener('pointerover', (e) => { if (e.pointerType === 'mouse') say(hour(e)); });
    t.addEventListener('pointerleave', (e) => { if (e.pointerType === 'mouse') say(null); });
    t.addEventListener('click', (e) => { const td = hour(e); if (td) td.focus(); }); // a finger's press, which not every browser gives the focus
    t.addEventListener('focusin', (e) => { const td = hour(e); if (!td) return; for (const x of t.querySelectorAll('td[tabindex="0"]')) x.tabIndex = -1; td.tabIndex = 0; td.setAttribute('aria-describedby', 'tip'); say(td); });
    t.addEventListener('focusout', (e) => { const td = hour(e); if (td) { td.removeAttribute('aria-describedby'); say(null); } });
    t.addEventListener('keydown', (e) => {
      const td = hour(e), [x, y] = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key] || [];
      if (e.key === 'Escape') say(null);
      if (!td || x === undefined) return;
      const row = t.rows[td.parentElement.rowIndex + y], to = row && row.cells[td.cellIndex + x]; e.preventDefault();
      if (to && to.matches('td.hour')) to.focus();
    });
  }
  addEventListener('scroll', () => say(null), { passive: true, capture: true });

  // ---- The controls
  $('day').onclick = () => turn({ week: false }); $('week').onclick = () => turn({ week: true });
  for (const [id, by] of [['back', -1], ['on', 1]]) $(id).onclick = () => { const d = midnight(AT.day, AT.week ? 7 * by : by); turn({ day: d > today() ? today() : d }); };
  for (const w of WIDE) w.addEventListener('change', () => { if (had) turn({}); }); // more weeks to pick from, or fewer
  $('mine').onclick = () => { kept(OWN, kept(OWN) ? '' : '1'); draw(); };
  // Every hour there is, in a file for a spreadsheet
  $('save').onclick = async () => {
    const got = await ask(book.first || 0, Math.floor(Date.now() / HOUR) + 1), two = (n) => String(n).padStart(2, '0'); if (!got) { lost(got); return; }
    const lines = Object.entries(got.hours).flatMap(([n, hour]) => { const d = new Date(n * HOUR), at = `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())} ${two(d.getHours())}:00`; return [...NAMED.values()].filter((s) => hour[s.k]).map((s) => [at, s.both, (hour[s.k][0] / HOUR).toFixed(3), (hour[s.k][0] / 60000).toFixed(1), hour[s.k][1], hour[s.k][2]].join()); });
    const a = el('a', { href: URL.createObjectURL(new Blob([['Hour,Station,Listeners on average,Minutes listened,Times tuned in,Most at once', ...lines].join('\n') + '\n'], { type: 'text/csv' })), download: 'needle-and-dial-ratings.csv' });
    a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 60000);
  };

  // ---- Opening it, with the key that came in the link or the one this browser has
  const link = /^#([\w-]{16,})$/.exec(location.hash);
  key = link ? link[1] : kept(KEY) || '';
  if (link) history.replaceState(null, '', location.pathname + location.search);
  if (!key) return;
  const again = () => { if (key && !document.hidden) read(); };
  tell('Opening the book…'); read(); setInterval(again, 60000); document.addEventListener('visibilitychange', again);
})();
