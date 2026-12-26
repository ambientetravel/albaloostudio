#!/usr/bin/env python3
"""
deploy_update.py — ship only what changed, and know it shipped by reading it back live.

Architecture credit: Albaloo Studio — albaloostudio.com
Owner: Alireza Mozaffari

The daily inventory sync (.github/workflows/cruise24-inventory-sync.yml) rebuilds the site.
This finds which built files are not yet what https://cruise24.me serves, and either packs
them for a manual upload or uploads them over SSH.

    python3 deploy_update.py            # dist/update-<date>.zip + .txt: files that differ from live
    python3 deploy_update.py --ssh      # ... and upload them, then read them back to confirm

"Live" is checked, not assumed (CLAUDE.md: never infer shipped from edited). deploy/live.sha256
records the hash of every file last seen live (HTML compared without the analytics
snippet GoDaddy appends to every page it serves); a file whose built hash matches it is skipped,
anything else is fetched from cruise24.me and compared. So after a manual upload the next run
notices by itself, and the very first run reads the whole site once to fill the record.

Scope: what the build generates and the media it uses. Never .htaccess or PHP: Apache does
not serve those as files, so they cannot be read back, and they change by hand, not by a sync.

Sailing pages the build no longer makes (every departure sailed, or the line dropped it)
are MOVED on the server to ~/retired/<date>/, never deleted.
A file on the server that this script never wrote (e.g. cPanel's own 404.shtml) is copied to
~/retired/<date>/replaced/ before an upload replaces it.

GoDaddy answers some GitHub runners with its "are you a browser?" page instead of the site,
for every URL, existing or not. That page is never taken for ours. It is a verdict on the
runner's address, so asking again gets it again, and nothing here tries to pass it: with --ssh
the files are read from the server's disk over the login that uploads them; without --ssh
nothing can be compared and the script exits 75. An address that does not answer is treated
the same way. Only a 404 means "not on the site".

--ssh needs CRUISE24_SSH_KEY_FILE (a private key authorised in cPanel → SSH Access) and
reads CRUISE24_SSH_TARGET (default ekrd2r2976p9@92.205.251.216). It uploads only to a server whose
ED25519 host key matches HOST_FINGERPRINT (override: CRUISE24_HOST_FINGERPRINT).
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import difflib
import hashlib
import io
import os
import re
import shlex
import subprocess
import sys
import tarfile
import threading
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_bundle  # noqa: E402

SITE = os.environ.get("CRUISE24_SITE", "https://cruise24.me/")   # override only to test against a copy
MANIFEST = HERE / "deploy" / "live.sha256"
UA = "Mozilla/5.0 (compatible; deploy-check/1.0)"
DOCROOT = "public_html"
EXIT_TURNED_AWAY = 75      # same code Agent 4 uses: the host answered, or nothing did, not the site
UNREAD = "unread"          # in place of a hash: this file could not be read over the web
_turned_away = threading.Event()   # set once, so the other few hundred requests are not made
# Why files could not be read over the web. They mean different things:
#   "check"  the host refused this runner (its browser check, 403, 429); visitors are not affected
#   "silent" no answer at all; this runner blocked or the site down, one runner cannot tell
#   "error"  the server answered with an error (5xx and the like); visitors see it too
_why: set[str] = set()


class Unread(RuntimeError):
    """The site could not be read from here. Says nothing about whether a file exists."""


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# GoDaddy's shared hosting appends its own analytics snippet (_trfq / tccl, secureserver.net)
# to every HTML response, just before </html>. The file on disk is ours byte for byte; what a
# visitor receives is not. Compare with that snippet taken out, or every page differs forever.
GODADDY_TAG = re.compile(rb"<script>\s*'undefined'\s*===\s*typeof _trfq.*?(?=</html>)", re.S)


def norm(rel: str, b: bytes) -> bytes:
    if rel.endswith((".html", ".shtml")):
        b = GODADDY_TAG.sub(b"", b)
        return b.rstrip()
    return b


def fingerprint(rel: str, b: bytes) -> str:
    return sha(norm(rel, b))


def in_scope(rel: str) -> bool:
    name = rel.rsplit("/", 1)[-1]
    return not name.startswith(".") and not rel.endswith(".php")


def load_manifest() -> dict[str, str]:
    if not MANIFEST.exists():
        return {}
    out = {}
    for line in MANIFEST.read_text(encoding="utf-8").splitlines():
        h, _, rel = line.partition("  ")
        if h and rel:
            out[rel] = h
    return out


def save_manifest(m: dict[str, str]) -> None:
    MANIFEST.parent.mkdir(exist_ok=True)
    MANIFEST.write_text("".join(f"{m[k]}  {k}\n" for k in sorted(m)), encoding="utf-8")


def is_challenge(ctype: str, b: bytes) -> bool:
    """The host's browser-check page: HTTP 200, a few KB of script, no heading, no link.
    A small page of ours taken for it costs only a check over SSH instead of the web."""
    if "text/html" not in ctype.lower() or len(b) > 20000:
        return False
    low = b.lower()
    return b"<script" in low and b"<h1" not in low and b"<a " not in low


def live_bytes(rel: str) -> bytes | None:
    """The file as cruise24.me serves it; None only when the site says 404. Raises Unread when
    the host's browser check answers, or nothing usable does."""
    if _turned_away.is_set():
        raise Unread("this runner was already turned away")
    why = kind = ""
    url = SITE + urllib.parse.quote(rel)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Cache-Control": "no-cache"})
    for _ in range(2):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                b = r.read()
                ctype = r.headers.get("Content-Type") or ""
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            why = f"HTTP {e.code}"
            kind = "check" if e.code in (403, 429) else "error"
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            why = f"no answer ({e})"
            kind = "silent"
        else:
            if is_challenge(ctype, b):
                _why.add("check")
                _turned_away.set()
                raise Unread(f"the host's browser check answered for /{rel}")
            return b
    _why.add(kind)
    if kind == "silent":
        _turned_away.set()
    raise Unread(f"/{rel}: {why}")


def live_hash(rel: str) -> str | None:
    try:
        b = live_bytes(rel)
    except Unread:
        return UNREAD
    return None if b is None else fingerprint(rel, b)


def live_sailing_pages(target: str = "", key: str = "") -> set[str]:
    """journeys/… pages the LIVE sitemap still lists: on a first run, before any record
    exists, this is how pages that are over are found."""
    try:
        b = live_bytes("sitemap.xml") or b""
    except Unread:
        if not key:
            raise
        b = ssh(target, key, f"cd {DOCROOT} && if [ -f sitemap.xml ]; then cat sitemap.xml; fi", capture=True)
    return set(re.findall(r"<loc>https://cruise24\.me/(journeys/[^<]+)</loc>", b.decode("utf-8", "ignore")))


def explain(rels: list[str], n: int) -> None:
    """Print how the first n differing text files differ from live, to tell a real change
    from something the server adds to every page."""
    for r in [r for r in rels if r.endswith((".html", ".xml", ".json", ".txt"))][:n]:
        try:
            live = norm(r, live_bytes(r) or b"").decode("utf-8", "ignore").splitlines()
        except Unread as e:
            print(f"--- {r}: not compared, {e}")
            continue
        mine = (HERE / r).read_text(encoding="utf-8").splitlines()
        d = list(difflib.unified_diff(live, mine, "live/" + r, "built/" + r, n=0, lineterm=""))
        print(f"--- {r}: {len(d)} diff lines")
        for line in d[:24]:
            print("   " + line[:220])


def live_hashes(rels: list[str]) -> dict[str, str | None]:
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        return dict(zip(rels, ex.map(live_hash, rels)))


# The server's own ED25519 host key, as Alireza's first login saw it on 7 Nov 2026. A fresh
# runner has no known_hosts, so without this every run would trust whichever server answered.
HOST_FINGERPRINT = "SHA256:/n5QGcIgdD/OCKdcBsNWGyTVWd0VspZIBanozvBwslM"
_known_hosts: str | None = None


def pinned_known_hosts(target: str) -> str:
    """A known_hosts file holding the server's key, written only if its fingerprint is the pinned one."""
    global _known_hosts
    if _known_hosts:
        return _known_hosts
    host = target.rsplit("@", 1)[-1]
    want = os.environ.get("CRUISE24_HOST_FINGERPRINT", HOST_FINGERPRINT)
    scan = subprocess.run(["ssh-keyscan", "-T", "20", "-t", "ed25519", host], capture_output=True, text=True).stdout
    lines = [l for l in scan.splitlines() if l and not l.startswith("#")]
    if not lines:
        raise SystemExit(f"--ssh: {host} offered no ed25519 host key")
    path = os.path.join(os.environ.get("RUNNER_TEMP", "/tmp"), "cruise24_known_hosts")
    with open(path, "w") as fh:
        fh.write("\n".join(lines) + "\n")
    got = subprocess.run(["ssh-keygen", "-lf", path], capture_output=True, text=True).stdout.split()
    if want not in got:
        raise SystemExit(f"--ssh: {host} host key is {got[1] if len(got) > 1 else '?'}, expected {want}; refusing to upload")
    _known_hosts = path
    return path


def ssh(target: str, key: str, command: str, stdin: bytes | None = None, capture: bool = False) -> bytes:
    r = subprocess.run(["ssh", "-i", key, "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
                    "-o", f"UserKnownHostsFile={pinned_known_hosts(target)}",
                    "-o", "ConnectTimeout=20", target, command], input=stdin, check=True,
                   stdout=subprocess.PIPE if capture else None)
    return r.stdout or b""


# Reads names on stdin, sends back the ones that exist as one archive.
READ_BACK = ("while IFS= read -r f; do if [ -f \"$f\" ]; then printf './%s\\n' \"$f\"; fi; done "
             "| tar czf - -T -")


def server_hashes(rels: list[str], target: str, key: str) -> dict[str, str | None]:
    """The same answer as live_hashes, from the files on the server's disk; None when not there."""
    out: dict[str, str | None] = dict.fromkeys(rels)
    data = ssh(target, key, f"cd {DOCROOT} && {READ_BACK}", "".join(r + "\n" for r in rels).encode(), capture=True)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as t:
        for m in t:
            rel = m.name.removeprefix("./")
            if m.isfile() and rel in out:
                out[rel] = fingerprint(rel, t.extractfile(m).read())
    return out


def read_live(rels: list[str], target: str = "", key: str = "") -> tuple[dict[str, str | None], int]:
    """Hashes of what is on the site, and how many of them had to be read over SSH."""
    seen = live_hashes(rels)
    unread = [r for r in rels if seen[r] == UNREAD]
    if not unread:
        return seen, 0
    if not key:
        raise Unread(f"{len(unread)} of {len(rels)} files could not be read from {SITE}")
    seen.update(server_hashes(unread, target, key))
    print(f"{len(unread)} of {len(rels)} files could not be read over the web from this runner; "
          f"read from the server over SSH instead")
    return seen, len(unread)


def web_verdict(over_ssh: int) -> list[str]:
    """What a run says when the files are on the server but were not seen on the site."""
    if not over_ssh:
        return []
    if "error" in _why:
        return ["::error title=cruise24.me is answering with errors::The files are on the server, but the site "
                "returned server errors. Visitors probably see them too. Open cruise24.me and check."]
    if "silent" in _why:
        return ["::warning title=cruise24.me did not answer::The files are on the server, but the site did not "
                "answer this runner. Open cruise24.me to make sure it is up. Bing was not notified."]
    return ["::warning title=Checked on the server, not on the site::GoDaddy turned this runner away. The files "
            "are on the server. If this happens every night, open cruise24.me and check it."]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ssh", action="store_true", help="upload the changed files and confirm them live")
    ap.add_argument("--explain", type=int, default=0, metavar="N", help="print how N differing files differ from live")
    ap.add_argument("--live-urls", default="", metavar="FILE",
                    help="after --ssh, write the URLs of pages confirmed changed or removed (for IndexNow)")
    ap.add_argument("--selftest", action="store_true", help="check this script against a pretend site; no network")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    key = os.environ.get("CRUISE24_SSH_KEY_FILE", "") if args.ssh else ""
    target = os.environ.get("CRUISE24_SSH_TARGET", "ekrd2r2976p9@92.205.251.216")
    today = dt.date.today().isoformat()

    every = build_bundle.deployable()
    files = [p for p in every if in_scope(p.relative_to(HERE).as_posix())]
    blockers, _ = build_bundle.check(every)
    if blockers:
        print("NOT shipping, the pre-launch check failed:\n  " + "\n  ".join(blockers))
        return 2
    local = {p.relative_to(HERE).as_posix(): fingerprint(p.relative_to(HERE).as_posix(), p.read_bytes()) for p in files}
    known = load_manifest()

    candidates = sorted(r for r, h in local.items() if known.get(r) != h)
    gone = sorted({r for r in known if r.startswith("journeys/")} | live_sailing_pages(target, key))
    gone = [r for r in gone if r not in local]
    print(f"{len(local)} files in scope; {len(candidates)} differ from the last-known live copy; "
          f"{len(gone)} sailing pages no longer built")

    seen, _ = read_live(candidates + gone, target, key)
    for r in candidates:
        if seen[r] == local[r]:
            known[r] = local[r]                      # already live (a manual upload, or first run)
    changed = [r for r in candidates if seen[r] != local[r]]
    # On the server but never written by this script (cPanel's own 404.shtml, a hand upload):
    # copied to ~/retired/<date>/replaced/ before the upload overwrites it.
    foreign = [r for r in changed if seen[r] is not None and r not in known]
    retire = [r for r in gone if seen[r] is not None]
    for r in gone:
        if seen[r] is None:
            known.pop(r, None)                       # already off the server
    if args.explain:
        explain(changed, args.explain)
    print(f"to ship: {len(changed)} files ({sum((HERE / r).stat().st_size for r in changed) / 1e6:.1f} MB); "
          f"to retire: {len(retire)} pages")

    dist = HERE / "dist"
    dist.mkdir(exist_ok=True)
    if changed or retire:
        zpath = dist / f"update-{today}.zip"
        with zipfile.ZipFile(zpath, "w") as z:
            for r in changed:
                z.write(HERE / r, r, zipfile.ZIP_STORED if (HERE / r).suffix.lower() in build_bundle.STORED else zipfile.ZIP_DEFLATED)
        (dist / f"update-{today}.txt").write_text(
            f"Extract update-{today}.zip INTO public_html (it replaces {len(changed)} files).\n"
            + (f"\nThen move these {len(retire)} pages out of public_html (sailings that are over):\n"
               + "".join(f"  {r}\n" for r in retire) if retire else ""), encoding="utf-8")
        print(f"wrote {zpath.relative_to(HERE)}")

    if args.ssh and (changed or retire):
        if not key:
            print("--ssh: CRUISE24_SSH_KEY_FILE is not set"); return 1
        if foreign:
            dest = f"retired/{today}/replaced"
            ssh(target, key, f"mkdir -p {dest} && cd {DOCROOT} && tar cf - -- "
                + " ".join(shlex.quote(r) for r in foreign) + f" | tar xf - -C ../{dest}")
            print(f"kept a copy of {len(foreign)} server files before replacing them: ~/{dest}/")
        if changed:
            buf = io.BytesIO()
            with tarfile.open(fileobj=buf, mode="w:gz") as t:
                for r in changed:
                    t.add(HERE / r, arcname=r)
            ssh(target, key, f"cd {DOCROOT} && tar xzf -", buf.getvalue())
        if retire:
            dest = f"retired/{today}"
            ssh(target, key, f"mkdir -p {dest}/journeys && cd {DOCROOT} && mv -f -- "
                + " ".join(shlex.quote(r) for r in retire) + f" ../{dest}/journeys/")
        after, over_ssh = read_live(changed + retire, target, key)
        ok = [r for r in changed if after[r] == local[r]]
        for r in ok:
            known[r] = local[r]
        for r in retire:
            if after[r] is None:
                known.pop(r, None)
        bad = [r for r in changed if r not in ok] + [r for r in retire if after[r] is not None]
        print(f"uploaded and read back: {len(ok)}/{len(changed)} files live, "
              f"{len(retire) - sum(1 for r in retire if after[r] is not None)}/{len(retire)} pages retired"
              + (f" ({over_ssh} confirmed on the server's disk over SSH, not over the web)" if over_ssh else ""))
        save_manifest(known)
        for line in web_verdict(over_ssh):
            print(line)
        # Never point Bing at a site that may be down.
        if args.live_urls and not (over_ssh and _why & {"error", "silent"}):
            # Only what was read back: a changed page now live, or a retired page now gone.
            gone = [r for r in retire if after[r] is None]
            urls = [SITE + ("" if r == "index.html" else r) for r in ok + gone if r.endswith(".html")]
            Path(args.live_urls).write_text("".join(u + "\n" for u in urls), encoding="utf-8")
            print(f"{len(urls)} page URLs for IndexNow -> {args.live_urls}")
        if bad:
            print("NOT live after upload: " + ", ".join(bad[:10]))
            return 1
        return 1 if over_ssh and "error" in _why else 0

    save_manifest(known)
    return 0


def selftest() -> int:
    """The cases of 25 Dec 2026: 350 files uploaded, then "0/350 live", because every URL
    answered with the host's browser check. No network: the web and the server are stand-ins."""
    import tempfile
    from unittest import mock

    challenge = b"<!DOCTYPE html><html><head><script nonce='x'>(function(){})()</script></head><body></body></html>"
    page = b"<html><body><h1>Hi</h1><a href='/'>home</a></body></html>"
    fails = []

    def ok(name: str, cond: bool) -> None:
        print(("ok    " if cond else "FAIL  ") + name)
        if not cond:
            fails.append(name)

    class Resp(io.BytesIO):
        def __init__(self, b: bytes, ctype: str = "text/html; charset=UTF-8"):
            super().__init__(b)
            self.headers = {"Content-Type": ctype}

    def web(answer):
        calls.clear()
        _turned_away.clear()
        _why.clear()

        def opened(req, timeout=0):
            calls.append(req.full_url)
            a = answer(req.full_url)
            if isinstance(a, Exception):
                raise a
            return a
        return mock.patch.object(urllib.request, "urlopen", opened)

    def missing(url: str) -> Exception:
        return urllib.error.HTTPError(url, 404, "Not Found", {}, None)

    calls: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / DOCROOT
        (root / "journeys").mkdir(parents=True)
        (root / "a.html").write_bytes(page + b"\n")
        (root / "journeys/x y's.html").write_bytes(page)

        def server(target, key, command, stdin=None, capture=False):
            return subprocess.run(["sh", "-c", command], input=stdin, cwd=tmp, check=True,
                                  stdout=subprocess.PIPE).stdout

        names = ["a.html", "journeys/x y's.html", "nope.html"]
        want = {"a.html": fingerprint("a.html", page), "journeys/x y's.html": fingerprint("b.html", page), "nope.html": None}
        with mock.patch.object(sys.modules[__name__], "ssh", server):
            with web(lambda u: missing(u) if "nope" in u else Resp(page)):
                ok("a normal site is read over the web; 404 is the only 'not there'", read_live(names, "t", "k") == (want, 0))
            with web(lambda u: Resp(challenge)):
                got = read_live(names, "t", "k")
                ok("browser check: every file is read from the server, a missing one stays missing", got == (want, 3))
            many = [f"p{i}.html" for i in range(300)]
            with web(lambda u: Resp(challenge)):
                live_hashes(many)
                ok("browser check: the rest of the requests are not made", len(calls) <= 12)
            with web(lambda u: urllib.error.URLError("timed out")):
                ok("no answer: read from the server too", read_live(names, "t", "k") == (want, 3))
            with web(lambda u: urllib.error.HTTPError(u, 503, "busy", {}, None)):
                ok("HTTP 503 is not 'not there'", live_hash("a.html") == UNREAD)
                ok("HTTP 503 is reported as the site failing", web_verdict(1)[0].startswith("::error"))
            with web(lambda u: urllib.error.HTTPError(u, 403, "no", {}, None)):
                live_hash("a.html")
                ok("HTTP 403 is this runner refused: a warning", _why == {"check"} and web_verdict(1)[0].startswith("::warning"))
            for what, answer in (("browser check", Resp(challenge)), ("no answer", urllib.error.URLError("x"))):
                with web(lambda u: answer):
                    try:
                        read_live(["a.html"]); raised = False
                    except Unread:
                        raised = True
                    ok(f"{what} without --ssh: refuses to guess", raised)
            with web(lambda u: Resp(challenge)):
                ok("nothing on the server yet: an empty answer, not an error", server_hashes(["nope.html"], "t", "k") == {"nope.html": None})
    _turned_away.clear()
    _why.clear()
    # None of our own finished pages may look like the check (redirect stubs and the embed may; see is_challenge).
    odd = [p.relative_to(HERE).as_posix() for p in build_bundle.deployable()
           if p.suffix == ".html" and p.parent.name in ("journeys", "guides") and is_challenge("text/html", p.read_bytes())]
    ok("no sailing page or guide of ours looks like the browser check", not odd)
    print("ALL PASS" if not fails else f"{len(fails)} FAILED")
    return 1 if fails else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Unread as e:
        print(f"NOT compared, nothing shipped: {e}")
        sys.exit(EXIT_TURNED_AWAY)
