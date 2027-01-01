// SPDX-License-Identifier: MPL-2.0
// The visit counter (docs/runbook.md, "Counting visits"): Cloudflare Web Analytics, which sets no cookie and keeps nothing on
// the device. The build writes this into the head of each page of the live site (tools/ndlib.py, with_counter), with what it
// needs where it says COUNT: the site's address, its token at Cloudflare and Cloudflare's script. A branch's preview, and the
// build's other copies of the radio, go without.
(() => {
  const C = __COUNT__;
  if (location.origin !== C.site) return; // another copy of the site: a test's, or somebody's own

  // A station's address (needleanddial.com/640) sends its visitor on to the radio, and the browser then has them coming from
  // there, and not from the post they pressed it in. So the page at that address leaves a note of where they did come from
  // (tools/site_pages.py, address_page). It's thrown away here, and put where Cloudflare's script will look.
  try {
    const from = sessionStorage.getItem(C.note);
    sessionStorage.removeItem(C.note);
    if (from !== null) Object.defineProperty(document, 'referrer', { value: from });
  } catch (e) {} // a browser that keeps nothing

  // Only once the page has loaded, so that Cloudflare, slow, down or blocked, holds up neither the page nor the radio. And not
  // when it's the same page loaded again, as one left open does by itself at each new build (src/page/18-events.js).
  addEventListener('load', () => {
    const [how] = performance.getEntriesByType('navigation');
    if (how && how.type === 'reload') return;
    const s = document.createElement('script');
    s.type = 'module'; s.src = C.script;
    s.dataset.cfBeacon = JSON.stringify({ token: C.token, spa: false }); // spa: whether a new address on the same page counts as another
    document.head.append(s);
  });
})();
