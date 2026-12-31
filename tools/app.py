# SPDX-License-Identifier: MPL-2.0
"""The site as an app (docs/app.md): what a phone or a computer needs to put Needle & Dial on its home screen or among
its apps, and what lets the app open with no connection. tools/build.py writes both beside the page.

  app.webmanifest  the app's name, icons, colours and how it opens, and the pictures an install window shows
  sw.js            src/sw.js, with the build's copy of the site written in: the name of each file the app keeps, and
                   what's in it
"""
import hashlib
import html
import json
import re

from ndlib import ROOT, SITE, page_template, versioned
from site_pages import PAGES

# The app's pictures (tools/logo.py prints the icons, tools/app_pictures.js takes the others): file, size, and what a picture shows.
ICONS = [('icons/app-192.png', 192, 'any'), ('icons/app-512.png', 512, 'any'), ('icons/app-mask.png', 512, 'maskable')]
PICTURES = [('icons/app-phone.webp', 786, 1660, 'narrow', 'A station on the air: its poster, the dial, what’s playing and the presets'),
            ('icons/app-stations.webp', 786, 1660, 'narrow', 'The stations on the dial, with what each is playing now and next'),
            ('icons/app-computer.webp', 1920, 1200, 'wide', 'A station on the air, on a computer: its poster, the dial, what’s playing and the presets')]


def manifest(slug=''):
    """The app's details, for the browser that installs it. A branch's preview (slug: its folder) is an app of its own,
    named as one, so it can be tried on a phone beside the site's; its id is written from the site's root, where a
    browser reads it from."""
    tpl = page_template()
    said = lambda pattern: html.unescape(re.search(pattern, tpl).group(1))  # noqa: E731
    colour = said(r'<meta name="theme-color" content="(#[0-9a-f]{6})" media="\(prefers-color-scheme: light\)">')
    return {
        'id': f'/preview/{slug}/' if slug else '/', 'name': 'Needle & Dial (preview)' if slug else 'Needle & Dial', 'short_name': 'N&D preview' if slug else 'Needle & Dial',
        'description': said(r'<meta name="description" content="([^"]+)">'), 'lang': 'en', 'dir': 'ltr', 'categories': ['music', 'entertainment'],
        'start_url': './', 'scope': './', 'display': 'standalone', 'theme_color': colour, 'background_color': colour,
        # opened again, it comes to the front as it is, the radio playing on (src/page/18-events.js)
        'launch_handler': {'client_mode': ['focus-existing', 'auto']},
        'icons': [{'src': versioned(f), 'sizes': f'{px}x{px}', 'type': 'image/png', 'purpose': use} for f, px, use in ICONS],
        'screenshots': [{'src': f, 'sizes': f'{w}x{h}', 'type': 'image/webp', 'form_factor': form, 'label': label} for f, w, h, form, label in PICTURES],
    }


def file_of(dist, address):
    """The file a build has at one of the addresses the app keeps."""
    return dist / ('index.html' if address == './' else f'{address}.html' if address in dict(PAGES) else address.split('?')[0])


def kept(dist, weeks, takes):
    """The files the app keeps, as [address, the first 16 digits of its SHA-256]: the page and the pages beside it; its
    weeks, their stations' records and the Jukebox's; the typeface and the posters; and each station's "please stand by",
    for when there's no connection to play anything else over. Not the icons, nor the other announcements, which are for
    a radio that's playing."""
    files = ['./', *(f for f, _ in PAGES)]
    for w in weeks:
        crate = json.loads((dist / w['src']).read_text(encoding='utf-8'))['catalog'].get('jukebox') or {}
        files += [w['src'], *w.get('parts', []), *([crate['src']] if 'src' in crate else [])]
    files += [f'{d}/{p.name}' for d in ('fonts', 'posters') for p in sorted((dist / d).iterdir()) if p.suffix in ('.woff2', '.webp', '.svg')]
    files += [t['file'] for kinds in takes.values() for t in kinds.get('trouble', [])]
    return [[f, hashlib.sha256(file_of(dist, f).read_bytes()).hexdigest()[:16]] for f in dict.fromkeys(files)]


def write_app(dist, weeks, takes, slug=''):
    """Writes both into dist, once everything the copy lists is there: weeks, the page's list of them; takes, the
    announcements by station and kind; slug, a branch preview's folder. Returns how many files the copy has, and their
    bytes. With offline false in src/site.json the copy has none, and sw.js takes itself and its copy off every device
    that has them."""
    (dist / 'app.webmanifest').write_text(json.dumps(manifest(slug), ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    files = kept(dist, weeks, takes) if SITE['offline'] else []
    name = f"needle-dial:{f'/preview/{slug}/' if slug else '/'}:{hashlib.sha256(json.dumps(files).encode()).hexdigest()[:16]}"
    src = (ROOT / 'src' / 'sw.js').read_text(encoding='utf-8')
    assert src.count('__COPY__') == 1, 'src/sw.js should hold __COPY__ once'
    (dist / 'sw.js').write_text(src.replace('__COPY__', json.dumps({'name': name, 'files': files}, separators=(',', ':'))), encoding='utf-8')
    return len(files), sum(file_of(dist, f).stat().st_size for f, _ in files)
