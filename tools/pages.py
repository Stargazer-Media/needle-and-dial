#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Branch previews on the site (audit O2, 4 Dec 2026).

The Preview a branch workflow (.github/workflows/preview.yml) builds a branch and publishes it to preview/<slug>/ on
gh-pages, beside the live site, and puts the link on the branch's pull request. CI's publish replaces gh-pages with
main's build each time; before it does, it keeps each preview whose branch is still on GitHub with something main lacks,
and drops the rest. So a preview lasts until its branch is merged or deleted.

  python3 tools/pages.py slug BRANCH               the preview's folder for a branch: its name with anything but
                                                   letters, digits, '.', '_' and '-' made '-', at most 80 characters
  python3 tools/pages.py keep OLD NEW BRANCHES     copies OLD/preview/<slug>/ to NEW/preview/<slug>/ for each branch
                                                   named in the file BRANCHES (one a line), and says which it kept
                                                   and which it dropped. It asks GitHub about each branch that has one:
                                                   a branch main has whole is as good as gone (audit C11)

  python3 tools/pages.py newer VERSION SHA          exits 0, saying so, when the site's version.json (VERSION) names a
                                                   commit main has after SHA: a publish of SHA would put an older build
                                                   over a newer one (audit O7); 1 otherwise. Run in a clone with main's
                                                   recent history.
  python3 tools/pages.py live SHA [PUSHED [SECS]]  asks the live site for its version.json, past the cache, every ten
                                                   seconds, and exits 0 once it names SHA or a commit main has after
                                                   it; 1 if it never does (audit O13: GitHub Pages deploys gh-pages in
                                                   a run of its own, which can fail). It waits for as long as GitHub
                                                   Pages has a run for gh-pages' commit PUSHED, or a later one, in line
                                                   or under way, up to 40 minutes, and SECS (300) besides (audit O19).
                                                   The site is src/site.json's, or SITE_URL's. Run in a clone with
                                                   main's history.
  python3 tools/pages.py untagged TAGS             prints the tag the build on the live site should have and the
                                                   commit it names, if none of the site's tags in the file TAGS names
                                                   that commit: its own publish ended before the site served it (O19)
  python3 tools/pages.py size DIR [MB]             says how big the site in DIR is, its previews apart, and warns (a
                                                   GitHub warning line) when it passes MB, 500 by default, half
                                                   GitHub's limit for a site (audit P6)

keep and live ask GitHub's API with GH_TOKEN about GITHUB_REPOSITORY. Without them, or without an answer, keep keeps the
preview and live waits five minutes.

tools/test_pages.py tests it.
"""
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent

SAFE = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,79}')
AGENT = 'needle-and-dial publish check (github.com/Stargazer-Media/needle-and-dial)'


def slug(branch):
    """The preview folder's name for a branch, or '' for a name with nothing to make one from."""
    s = re.sub(r'[^A-Za-z0-9._-]+', '-', branch).strip('-._')[:80].rstrip('-._')
    return s if SAFE.fullmatch(s) else ''


def github(path):
    """What GitHub's API says at path, under this repository, or None: no token here, or no answer."""
    token, repo = os.environ.get('GH_TOKEN'), os.environ.get('GITHUB_REPOSITORY')
    if not token or not repo:
        return None
    req = urllib.request.Request(f'{os.environ.get("GITHUB_API_URL", "https://api.github.com")}/repos/{repo}/{path}',
                                 headers={'Authorization': f'Bearer {token}', 'Accept': 'application/vnd.github+json', 'User-Agent': AGENT})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode('utf-8'))
    except (OSError, ValueError):
        return None


def merged(branch):
    """Whether main has everything the branch has: such a branch is done with, though nobody deleted it. GitHub deletes a
    branch when its own pull request is merged, not when its commits reach main by another: one left so on 19 Dec 2026
    kept its preview on the site for ten days, where no fix and no takedown on main reached it (audit C11)."""
    d = github(f'compare/main...{urllib.parse.quote(branch, safe="")}?per_page=1')
    return bool(d) and d.get('ahead_by') == 0


def keep(old, new, branches, merged=lambda b: False):
    """Copies the previews in old/preview/ whose branches are listed, and that main hasn't whole, into new/preview/;
    returns (kept, dropped)."""
    want = {slug(b): b for b in branches}
    src, dst = pathlib.Path(old) / 'preview', pathlib.Path(new) / 'preview'
    kept, dropped = [], []
    for d in sorted(src.iterdir()) if src.is_dir() else []:
        if not d.is_dir() or d.is_symlink() or not SAFE.fullmatch(d.name):
            continue
        if d.name in want and not merged(want[d.name]):
            shutil.copytree(d, dst / d.name, symlinks=True, dirs_exist_ok=False)
            kept.append(d.name)
        else:
            dropped.append(d.name)
    return kept, dropped


def built_from(version):
    """The commit a site was built from, as its version.json names it ({"build": "9efe4ec 2026-12-08 03:51Z"}), or ''."""
    try:
        b = json.loads(version).get('build', '')
    except (ValueError, AttributeError):
        return ''
    m = re.match(r'([0-9a-f]{7,40})\b', b if isinstance(b, str) else '')
    return m.group(1) if m else ''


def newer(repo, site, ours):
    """Whether main has the site's commit after ours (ours its ancestor, not the same): a publish of ours would then put
    an older build over a newer one, as two merges a minute apart once did (audit O7, 8 Dec 2026)."""
    def git(*a):
        return subprocess.run(['git', '-C', str(repo), *a], capture_output=True, text=True)
    if not site:
        return False
    full = [git('rev-parse', '--verify', '--quiet', x + '^{commit}').stdout.strip() for x in (site, ours)]
    return all(full) and full[0] != full[1] and git('merge-base', '--is-ancestor', full[1], full[0]).returncode == 0


def site_url():
    """The live site's address, from SITE_URL or src/site.json, ending in '/'."""
    url = os.environ.get('SITE_URL') or json.loads((ROOT / 'src' / 'site.json').read_text(encoding='utf-8'))['url']
    return url if url.endswith('/') else url + '/'


def live_version(url):
    """The live site's version.json, fresh: a query string GitHub Pages' cache hasn't seen; '' if it can't be had."""
    req = urllib.request.Request(f'{url}version.json?pages-check={time.time_ns()}',
                                 headers={'User-Agent': AGENT})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.read().decode('utf-8', 'replace')
    except OSError:
        return ''


def serves(repo, version, ours):
    """Whether a live version.json shows our build: our commit, or one main has after it (a later publish landed first)."""
    site = built_from(version)
    if not site:
        return False
    if ours.startswith(site):
        return True
    return newer(repo, site, ours)


def deployments(pushed):
    """GitHub Pages' own runs for gh-pages from the one for its commit `pushed` on, the newest first, each as (status,
    conclusion); [] while it has none, None if GitHub doesn't say. A later push replaces the run under way with its own,
    which puts ours up too."""
    d = github('actions/runs?branch=gh-pages&event=dynamic&per_page=30') if pushed else None
    if not d or not isinstance(d.get('workflow_runs'), list):
        return None
    runs = d['workflow_runs']
    ours = next((i for i, r in enumerate(runs) if r.get('head_sha') == pushed), None)
    return [] if ours is None else [(r.get('status'), r.get('conclusion')) for r in runs[:ours + 1]]


def live(repo, ours, runs=lambda: None, spare=300, longest=2400, url=None, pause=10, ask=30):
    """Waits for the live site to serve our build; returns (served, what the site last said, how GitHub Pages' run stands).
    For as long as GitHub Pages has a run for it in line or under way (runs, asked every `ask` seconds), up to `longest` in
    all, and `spare` seconds from the start or from that run's end (audit O19, 29 Dec 2026: it waited 300 s whatever
    Pages was doing, and in a week 12 of main's runs ended red over a site that served the build minutes later). A run that
    failed, with none after it, won't put the build up: a minute more, and it says so."""
    url, start = url or site_url(), time.time()
    busy, asked, stands = start, 0, ''
    while True:
        last = live_version(url)
        if serves(repo, last, ours):
            return True, last.strip(), stands
        now = time.time()
        if now - asked >= ask:
            asked, seen = now, runs()
            if seen is not None:
                stands = 'none yet' if not seen else 'under way' if any(status != 'completed' for status, _c in seen) else seen[0][1]
        if stands == 'under way':
            busy = now
        over = busy + (spare if stands in ('', 'none yet', 'under way', 'success') else min(spare, 60))
        if now + pause > min(over, start + longest):
            return False, last.strip(), stands
        time.sleep(pause)


def untagged(version, tags):
    """(tag, commit) for the build in the site's version.json, or None if one of the site's tags names its commit. A publish
    tags its commit once the site serves it, so one whose wait ended first leaves it without, and a rollback can't find it
    (docs/runbook.md). The tag carries the build's own time."""
    try:
        build = json.loads(version)['build']
    except (ValueError, KeyError, TypeError):
        return None
    m = re.fullmatch(r'([0-9a-f]{7,40}) (\d{4}-\d\d-\d\d) (\d\d):(\d\d)Z', build if isinstance(build, str) else '')
    if not m or any(re.search(rf'refs/tags/site/[\d-]+-{m.group(1)[:7]}$', t.strip()) for t in tags):
        return None
    return f'site/{m.group(2)}-{m.group(3)}{m.group(4)}-{m.group(1)[:7]}', m.group(1)


def size(d):
    """The site in folder d: (bytes, files) in all and in its previews (preview/), .git left out."""
    total = files = pbytes = pfiles = 0
    for p in pathlib.Path(d).rglob('*'):
        if p.is_symlink() or not p.is_file() or '.git' in p.relative_to(d).parts:
            continue
        n = p.stat().st_size
        total, files = total + n, files + 1
        if p.relative_to(d).parts[0] == 'preview':
            pbytes, pfiles = pbytes + n, pfiles + 1
    return total, files, pbytes, pfiles


def main(argv):
    if len(argv) == 2 and argv[0] == 'slug':
        s = slug(argv[1])
        if not s:
            print(f'no preview folder can be named for {argv[1]!r}', file=sys.stderr)
            return 1
        print(s)
        return 0
    if len(argv) == 4 and argv[0] == 'keep':
        branches = [b.strip() for b in pathlib.Path(argv[3]).read_text(encoding='utf-8').splitlines() if b.strip()]
        kept, dropped = keep(argv[1], argv[2], branches, merged)
        print('previews kept: ' + (', '.join(kept) or 'none') + '; dropped, their branches gone or merged: ' + (', '.join(dropped) or 'none'))
        return 0
    if len(argv) == 3 and argv[0] == 'newer':
        site = built_from(pathlib.Path(argv[1]).read_text(encoding='utf-8')) if pathlib.Path(argv[1]).exists() else ''
        if newer('.', site, argv[2]):
            print(f'the site has {site}, which main has after {argv[2][:7]}: not publishing over it')
            return 0
        return 1
    if len(argv) in (2, 3, 4) and argv[0] == 'live':
        pushed, spare, t0 = (argv + [''])[2], float(argv[3]) if len(argv) == 4 else 300, time.time()
        ok, said, stands = live('.', argv[1], runs=lambda: deployments(pushed), spare=spare)
        if ok:
            print(f'the site serves {argv[1][:7]} or later, after {time.time() - t0:.0f} s: {said}')
            return 0
        print(f'::error title=Not on the site::after {time.time() - t0:.0f} s the site still says {said or "nothing"}, not {argv[1][:7]}: GitHub Pages '
              f'has not deployed it (Actions, pages build and deployment: {stands or "no word from GitHub"}). Re-run this job to publish again.')
        return 1
    if len(argv) == 2 and argv[0] == 'untagged':
        found = untagged(live_version(site_url()), pathlib.Path(argv[1]).read_text(encoding='utf-8').splitlines())
        if found:
            print(*found)
        return 0
    if len(argv) in (2, 3) and argv[0] == 'size':
        limit = float(argv[2]) if len(argv) == 3 else 500
        total, files, pbytes, pfiles = size(argv[1])
        mb = lambda n: n / 1e6  # noqa: E731
        print(f'the site: {mb(total):.1f} MB in {files} files; the live site {mb(total - pbytes):.1f} MB, its previews {mb(pbytes):.1f} MB in {pfiles} files')
        if mb(total) > limit:
            print(f'::warning title=Site size::the site is {mb(total):.0f} MB, past {limit:.0f} MB (GitHub allows a site 1 GB); its previews are '
                  f'{mb(pbytes):.0f} MB of it. A preview goes when its branch is deleted (docs/runbook.md).')
        return 0
    print(__doc__.split('\n\n')[1], file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
