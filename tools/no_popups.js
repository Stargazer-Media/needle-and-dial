// SPDX-License-Identifier: MPL-2.0
// For a script that opens the radio's page in a browser to press its controls or take its picture: every pop-up closed
// already, as it is for a listener who has seen them. One due on the day the script runs would lie over the page from
// the start and take its presses (src/page/19-popup.js). What a pop-up does itself is tools/test_popups.js's.
//
//   const browser = noPopups(await pw.chromium.launch(…));     in every context made from this browser
//   await noPopups.in(ctx);                                    in a context made some other way
const fs = require('fs');
const path = require('path');

const ids = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'src', 'updates.json'), 'utf8')).entries.filter((e) => e.popup).map((e) => e.popup.id);
const closed = (kept) => { try { for (const s of [localStorage, sessionStorage]) s.setItem('needle-dial.popups', kept); } catch (e) {} }; // a blank page has nowhere to keep it
function noPopups(browser) {
  const make = browser.newContext.bind(browser);
  browser.newContext = async (...how) => { const ctx = await make(...how); await noPopups.in(ctx); return ctx; };
  return browser;
}
noPopups.in = (ctx) => ctx.addInitScript(closed, JSON.stringify(ids));
module.exports = noPopups;
