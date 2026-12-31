// SPDX-License-Identifier: MPL-2.0
// Serves a build as GitHub Pages does the site, to see and hear it on this computer:
//
//   node tools/serve.js                 dist, at http://localhost:8000/
//   node tools/serve.js FOLDER PORT     another build, or at another port
//
// The site's links have a page's address without .html (/about is about.html), which GitHub Pages answers and Python's
// http.server doesn't. The tests that open the built site serve it from here too.
const fs = require('fs');
const http = require('http');
const path = require('path');

const TYPES = {
  '.html': 'text/html; charset=utf-8', '.xml': 'application/xml', '.css': 'text/css', '.js': 'text/javascript', '.json': 'application/json', '.webmanifest': 'application/manifest+json',
  '.txt': 'text/plain', '.woff2': 'font/woff2', '.ico': 'image/x-icon', '.jpg': 'image/jpeg', '.png': 'image/png', '.svg': 'image/svg+xml', '.webp': 'image/webp', '.mp3': 'audio/mpeg', '.wav': 'audio/wav',
};
const is = (f, what) => fs.existsSync(f) && fs.statSync(f)[what]();

// The file a folder has at an address, if any: its own, the page of that name, or the page in the folder there.
function fileAt(root, address) {
  const at = path.join(root, decodeURIComponent(address));
  return at.startsWith(path.join(root, path.sep)) ? [at, `${at}.html`, path.join(at, 'index.html')].find((f) => is(f, 'isFile')) : undefined;
}

// Answers for a folder: an address with nothing at it gets the page that says so, and a folder's a slash after it. home is
// the page at /.
const pages = (root, home = 'index.html') => (req, res) => {
  const { pathname } = new URL(req.url, 'http://x'), f = fileAt(root, pathname === '/' ? `/${home}` : pathname);
  if (f && path.basename(f) === 'index.html' && is(path.join(root, decodeURIComponent(pathname)), 'isDirectory') && !pathname.endsWith('/')) { res.writeHead(301, { location: `${pathname}/` }); res.end(); return; }
  const body = f || fileAt(root, '/404.html');
  res.writeHead(f ? 200 : 404, { 'content-type': TYPES[path.extname(body || '')] || 'application/octet-stream' });
  if (body) fs.createReadStream(body).pipe(res); else res.end();
};

module.exports = { TYPES, fileAt, pages };

if (require.main === module) {
  const [root = path.join(__dirname, '..', 'dist'), port = 8000] = process.argv.slice(2);
  http.createServer(pages(path.resolve(root))).listen(port, 'localhost', () => console.log(`http://localhost:${port}/`));
}
