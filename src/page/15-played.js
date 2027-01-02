// src/page/15-played.js, part of the page's own script (audit M9): the ticket's back, with what the station has just played, and Share, its address.
// SPDX-License-Identifier: MPL-2.0
/* ---------- Just played, and Share (the owner, 1 January 2027) ---------- */
// "What was that song?" Just played turns the ticket over. On its back are the last three things the station had on, each as
// the ticket had it and a link to its page on the Archive: records, shows, readings and tapes, never a commercial, a newscast
// or a station break. They come from the schedule, so a listener who has only just tuned in has them too. On now turns it
// back, and so does another station, the power, an emergency alert or anything going wrong (render).
let BACK = null; // the station whose ticket lies on its face, and what was wrong as it was turned
// The last n things heard at T's place on the dial before what's on at t, the latest first, each as the ticket had it (d) and
// when it began. A show that stops for breaks is one, and so is a story in parts; a movement or a track has a name of its own.
// Two stations share 840, so it asks whichever had it. The page knows no week before its first: as that begins, there are fewer.
function justPlayed(T, t, n) {
  const here = STATIONS.filter((S) => S.band === T.band && S.f === T.f);
  const piece = (at) => {
    const S = here.find((x) => holds(x, at)) || T, { seg, start } = SCH.at(S, at), from = Math.max(...here.map((x) => SCH.at(x, at).start));
    return { S, seg, from, at: Math.max(from, start + (seg.lead || 0)), d: describe(S, seg), heard: isMedia(seg) && !/^(ad|psa|news)$/.test(seg.k) };
  };
  const out = []; let g = piece(t), was = g.heard ? g : null, row = null;
  for (let k = 0; k < 500 && weekAt(g.from - 0.5) >= SNAPS[0].week; k++) {
    g = piece(g.from - 0.5); if (!g.heard) continue;
    if (was && (was.seg === g.seg || (was.seg.pi > 0 && was.d.title === g.d.title))) { if (row) row.at = g.at; } // the same one, before its break, or before a piece of 840's other station, unheard
    else if (out.length === n) break;
    else out.push((row = g));
    was = g;
  }
  return out;
}
// A show's name goes under its episode's; for anything else that line of the ticket says only what kind of thing it is.
function ticketBack(now) {
  const rows = justPlayed(TUNED, now, 3).map(({ S, seg, d, at }) => `<li><a href="${details(seg.id)}" target="_blank" rel="noopener" title="${esc(d.title)}"><b><span>${esc(d.title)}</span></b> <span>${
    esc([fmtTime(at), seg.k === 'prog' && !/^(tapers|nocturne|storytime|numbers)$/.test(S.key) && d.kick, d.line].filter(Boolean).join(' · '))}</span></a></li>`);
  return `<div class="kicker"><span>Just played</span>${ticketKeys('On now')}</div>` + (rows[0] ? `<ul class="played">${rows.join('')}</ul>` : '<div class="pline">Nothing yet. A new week has just begun.</div>');
}
const ticketKeys = (turn) => `<span class="acts"><button type="button" id="turn">${turn}</button><button type="button" id="share" aria-label="Share ${esc(asWritten(TUNED))}">Share</button></span>`;
function turnTicket() {
  BACK = BACK ? null : { S: TUNED, wrong: null }; render();
  tell(BACK ? 'Just played: ' + [...document.querySelectorAll('.played li')].map((li) => li.textContent).join('; ') : 'On now: ' + $('#card .ptitle').textContent);
}
// Share sends the station's own address, needleanddial.com/640, which opens the radio with the needle there, on whatever's on by then.
const asWritten = (S) => (S.name !== S.call ? S.name + ' ' + fqOf(S.band, S.f) : S.band === 'SW' ? S.call + ' kHz shortwave' : S.fLabel); // as the owner writes them: Whodunit 640, 87.9 FM
const shareStation = () => shareLink($('#share'), new URL(String(TUNED.f), document.baseURI).href, `${asWritten(TUNED)} on Needle & Dial`, `It opens the radio on ${asWritten(TUNED)}.`, $('#turn'));
