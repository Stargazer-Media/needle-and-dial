// src/page/17-reminders.js, part of the page's own script (audit M9): a program still to come, put in the listener's own calendar.
// SPDX-License-Identifier: MPL-2.0
/* ---------- Program reminders (the owner, 2 January 2027) ---------- */
/* In the Radio Log, the time of a program still to come is a button. A press of it asks which calendar to put the program in,
   on a sheet like the pop-ups' (src/page/19-popup.js). Google's opens with the program filled in. Any other takes it from a
   file (RFC 5545), which the page writes itself, so that the site never hears of it. On an iPhone or iPad such a file opens
   in the calendar there if it's followed as a link, and is saved without a word if it's asked for as a download; anywhere
   else it's saved, and opening it adds the program. */
const CAL = $('#cal'), ASK = { at: 0, beside: false }; // the sheet; when it came up, and whether the last press began beside it
const REMIND = 10; // minutes before the program, when the calendar says so. Google's goes by what the listener has set there
const utc = (t) => new Date(t * 1000).toISOString().replace(/[-:]|\.\d+/g, ''); // 20270103T203000Z
// Each line ends as the standard has it, and none is over 75 bytes: the rest of a longer one goes on the next, after a space.
function calendarFile({ id, name, says, url, from, to }) {
  const bytes = (c) => new TextEncoder().encode(c).length, text = (s) => s.replace(/[\\;,]/g, '\\$&');
  const fold = (line) => { let out = '', n = 0; for (const c of line) { n += bytes(c); if (n > 75) { out += '\r\n '; n = 1 + bytes(c); } out += c; } return out + '\r\n'; };
  return ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Needle & Dial//Radio Log//EN', 'METHOD:PUBLISH',
    'BEGIN:VEVENT', `UID:${id}`, `DTSTAMP:${utc(Date.now() / 1000)}`, `DTSTART:${utc(from)}`, `DTEND:${utc(to)}`, `SUMMARY:${text(name)}`, `DESCRIPTION:${text(says)}`, `URL:${url}`, 'TRANSP:TRANSPARENT',
    'BEGIN:VALARM', 'ACTION:DISPLAY', `DESCRIPTION:${text(name)}`, `TRIGGER:-PT${REMIND}M`, 'END:VALARM', 'END:VEVENT', 'END:VCALENDAR'].map(fold).join('');
}
// Asks it of a listing. The times are as the log has them, to the minute, and the listener stays free for the length of the program.
function remind(li) {
  const S = STATIONS.find((x) => x.key === li.querySelector('.rl-call').dataset.tune), show = li.querySelector('a').textContent, mins = parseInt(li.querySelector('.rl-len').textContent, 10);
  const from = Math.floor(li.dataset.at / 60) * 60, to = from + mins * 60, on = asWritten(S), url = new URL(String(S.f), document.baseURI).href;
  const p = { id: `${from}-${S.key}@${location.host}`, name: `${show} on ${on}`, says: `Tune in to ${on}: ${url}`, url, from, to }, google = $('#calGoogle'), file = $('#calFile');
  $('#calWhat').innerHTML = titled(show);
  $('#calWhen').innerHTML = `${new Date(from * 1000).toLocaleDateString([], { weekday: 'long', month: 'long', day: 'numeric' })}, ${fmtTime(from)}<br>${esc(on)} · ${mins} min`;
  google.href = 'https://calendar.google.com/calendar/render?' + new URLSearchParams({ action: 'TEMPLATE', text: p.name, dates: `${utc(from)}/${utc(to)}`, details: p.says, crm: 'AVAILABLE' });
  URL.revokeObjectURL(file.href); file.href = URL.createObjectURL(new Blob([calendarFile(p)], { type: 'text/calendar;charset=utf-8' }));
  file.textContent = IOS ? 'Apple Calendar' : 'Apple, Outlook, or another'; $('#calSaid').textContent = '';
  if (IOS) google.before(file); else file.download = show.replace(/[\\/:*?"<>|]+/g, '') + '.ics';
  CAL.showModal(); holdPage(); $('#calh').focus(); ASK.at = performance.now(); // on its title, as a pop-up is: Safari would draw a ring round the first button for a finger too
}
CAL.addEventListener('pointerdown', (e) => { ASK.beside = besidePop(e, CAL); });
CAL.addEventListener('click', (e) => {
  if (performance.now() - ASK.at < POP_MEANT) { e.preventDefault(); return; } // the second press of two in a row, which was for the time
  const b = e.target.closest('a,button');
  if (!b ? ASK.beside && besidePop(e, CAL) : IOS || b.id !== 'calFile') CAL.close();
  else if (b) { b.textContent = 'Saved. Open it to add the program'; $('#calSaid').textContent = 'The file is saved. Open it to add the program to your calendar.'; }
});
CAL.addEventListener('close', () => holdPage()); // a newer build that has come meanwhile waits for the next look (checkBuild): loaded now, it could stop a file on its way to an iPhone's calendar
