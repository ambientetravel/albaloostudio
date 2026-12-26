#!/usr/bin/env python3
"""
Every picture on cruise24.me, checked on the live server. Reads only, sends nothing.

  1. Every picture and video any page names (img, poster, background, share picture, voyage list)
     is fetched once: it must answer 200, open as a picture, and match the file in the repository.
  2. With --browser: every page that is not a single sailing, and enough sailing pages to show
     every picture they use, is opened live at desktop and phone size.

    python3 check_pictures.py [--browser]        exit 1 when anything is broken

The sailing pages are not in git: run build_journeys.py first.
"""
import collections
import hashlib
import io
import json
import re
import sys
import threading
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import unquote, urljoin

HERE = Path(__file__).resolve().parent
SITE = "https://cruise24.me/"
UA = {"User-Agent": "Mozilla/5.0 (cruise24 picture check)"}
KIND = r"\.(?:jpe?g|png|webp|avif|gif|svg|mp4)"

LOOK = """async () => {
  const all = [...document.images]; all.forEach(i => i.loading = 'eager');
  await Promise.race([Promise.all(all.map(i => i.complete ? 1 : new Promise(k => { i.onload = i.onerror = k }))),
                      new Promise(k => setTimeout(k, 15000))]);
  const seen = all.filter(i => i.offsetParent), src = x => x.map(i => i.getAttribute('src'));
  return {n: seen.length, broken: src(seen.filter(i => !i.naturalWidth)),
          oversized: src(seen.filter(i => i.offsetHeight > innerHeight * 1.1))}; }"""


def pages():
    out = [p for p in HERE.glob("*.html") if not p.name.startswith("_")]
    for d in ("guides", "routes", "journeys", "embed"):
        out += sorted((HERE / d).glob("*.html"))
    return {p.relative_to(HERE).as_posix(): p.read_text(encoding="utf-8") for p in out}


def pictures(page, text):
    base = re.search(r'<base href="([^"]+)"', text)
    root = urljoin(SITE + page, base.group(1)) if base else SITE + page
    found = re.findall(r'(?:src|href|content|poster|data-[\w-]+)="([^"]+?' + KIND + r')"', text)
    found += [u for u in re.findall(r"url\(['\"]?([^'\")]+)", text) if re.search(KIND + "$", u)]
    return {u for u in (urljoin(root, f) for f in found) if u.startswith(SITE)}


def fetch(url):
    """None when the file is fine, else what is wrong with it."""
    from PIL import Image
    video = url.endswith(".mp4")
    req = urllib.request.Request(url, headers={**UA, **({"Range": "bytes=0-65535"} if video else {})})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            kind, body = r.headers.get("Content-Type", ""), r.read(65536 if video else -1)
    except urllib.error.HTTPError as e:
        return f"HTTP {e.code}"
    except OSError as e:
        return f"no answer: {e}"
    if video:
        return None if kind.startswith("video/") and body[4:8] == b"ftyp" else f"not a video ({kind})"
    if not url.endswith(".svg"):
        try:
            Image.open(io.BytesIO(body)).load()
        except Exception as e:
            return f"does not open as a picture ({kind}, {len(body)} bytes): {e}"
    here = HERE / unquote(url[len(SITE):])
    if here.exists() and hashlib.sha256(here.read_bytes()).digest() != hashlib.sha256(body).digest():
        return "differs from the repository"
    return None


def browse(paths):
    from playwright.sync_api import sync_playwright
    queue, lock, bad, done = list(paths), threading.Lock(), [], collections.Counter()

    def worker(_):
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx = {w: b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce") for w, h in ((1440, 900), (390, 844))}
            while True:
                with lock:
                    if not queue:
                        break
                    path = queue.pop(0)
                for w, c in ctx.items():
                    for attempt in (1, 2):   # a page that fails once is opened again before it counts
                        pg, fails = c.new_page(), []
                        pg.on("response", lambda r: r.status >= 400 and SITE in r.url and fails.append(f"{r.status} {r.url}"))
                        try:
                            pg.goto(SITE + path, wait_until="load", timeout=60000)
                            r = pg.evaluate(LOOK)
                        except Exception as e:
                            r = {"n": 0, "broken": [f"page did not open: {str(e)[:100]}"], "oversized": []}
                        pg.close()
                        wrong = r["broken"] + r["oversized"] + fails
                        if not wrong:
                            break
                        print(f"  {w} {path} try {attempt}: {wrong[:4]}")
                    with lock:
                        done["views"] += 1
                        done["pictures"] += r["n"]
                        if wrong:
                            bad.append((w, path, wrong[:4]))
            b.close()

    with ThreadPoolExecutor(3) as ex:     # shared hosting: three visitors at a time, no more
        list(ex.map(worker, range(3)))
    return done, bad


def main():
    text = pages()
    used = {p: pictures(p, t) for p, t in text.items()}
    where = collections.defaultdict(list)
    for p, us in used.items():
        for u in us:
            where[u].append(p)
    for v in json.loads((HERE / "data" / "journeys-index.json").read_text(encoding="utf-8")):
        if v.get("i"):
            where[urljoin(SITE, v["i"])].append("the voyage list")
    for css in (HERE / "assets").rglob("*.css"):
        for u in re.findall(r"url\(['\"]?([^'\")]+?" + KIND + ")", css.read_text(encoding="utf-8")):
            where[urljoin(SITE + css.relative_to(HERE).as_posix(), u)].append(css.name)
    urls = sorted(where)
    with ThreadPoolExecutor(4) as ex:
        found = [(u, w) for u, w in zip(urls, ex.map(fetch, urls)) if w]
    print(f"FILES {len(text)} pages name {len(urls)} pictures and videos; {len(urls) - len(found)} fine on the live server, {len(found)} not")
    for u, w in found:
        print(f"  {u}: {w}; used on {len(where[u])} page(s), e.g. {where[u][0]}")
    bad = []
    if "--browser" in sys.argv:
        # Sailing pages share one layout: open just enough of them to see every picture they use.
        one = [p for p in used if not p.startswith("journeys/")]
        sailing = {p: us for p, us in used.items() if p.startswith("journeys/")}
        left = set().union(*sailing.values())
        while left:
            p = max(sailing, key=lambda q: len(sailing[q] & left))
            left -= sailing.pop(p)
            one.append(p)
        n = sum(p.startswith("journeys/") for p in one)
        done, bad = browse(one)
        print(f"BROWSER {len(one)} live pages ({n} sailing pages, enough to show every picture) at 2 sizes: "
              f"{done['views']} views, {done['pictures']} pictures seen, {len(bad)} views with a fault")
        for b in bad:
            print("  ", *b)
    return 1 if found or bad else 0


if __name__ == "__main__":
    sys.exit(main())
