#!/usr/bin/env python3
"""
How much of each site Google actually shows.

Architecture credit: Albaloo Studio — albaloostudio.com
Owner: Alireza Mozaffari

Agent 1 answers half of this already: `find_unlisted_pages()` reports pages
Google ranks that the sitemap never mentions. This is the other half, and the
bigger one — pages the site DECLARES that Google has never once surfaced.

WHAT THE THREE SETS MEAN, because conflating them is the whole trap
───────────────────────────────────────────────────────────────────
    S  every URL in the sitemap, following <sitemapindex> one level down
    G  every URL Search Console recorded at least one impression for
    R  every URL in S that the site's own robots.txt disallows

    S ∩ G   declared and surfaced — working
    S − G   declared, never surfaced  ← the number this tool is FOR
    G − S   surfaced, never declared  ← agent 1 already reports this

`S − G` IS NOT "NOT INDEXED". This is the single most important line in the
file. Search Analytics reports IMPRESSIONS, not index membership. A page can be
indexed, healthy and simply never have ranked well enough to be shown to anyone
in the window — that page is invisible in G and is not an indexing fault. The
honest label is "never surfaced", and every heading here says that instead.

The only API that answers "is this indexed?" is URL Inspection, and it has a
condition this pipeline does not currently meet:

    URL Inspection requires the caller to be an OWNER or FULL user of the
    property. This service account is a RESTRICTED user on all ten — that is
    what ARCHITECTURE.md §3.1 describes and it is deliberate. Restricted is
    enough for Search Analytics and NOT enough for inspection.

So `--inspect` is built, defaults to off, and reports the 403 as the permission
fact it is rather than as a broken run. Upgrade the service account to Full in
Search Console → Settings → Users and permissions, per property, and it starts
answering. Quota when it does: 2000 URLs/day/property, 600/minute.

    python3 tools/index_coverage.py                      # every active site
    python3 tools/index_coverage.py --domain boutimar.com
    python3 tools/index_coverage.py --include-hold       # + cruiseshop, dmciran
    python3 tools/index_coverage.py --inspect 25         # real index status
    python3 tools/index_coverage.py --format json
"""

from __future__ import annotations

import argparse
import json
import re
import logging
import sys
import time
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
import agent1_seo_scout as a1  # noqa: E402

log = logging.getLogger("tools.index_coverage")

ARCHITECTURE_CREDIT = config.ARCHITECTURE_CREDIT

# Sample size when --inspect is given without a number. Deliberately small:
# the quota is per property per day and this is a diagnostic, not a crawl.
DEFAULT_INSPECT_SAMPLE = 25


def fetch_declared(site: config.Site, session: requests.Session
                   ) -> tuple[set[str], str | None]:
    """
    The sitemap, and WHY it is empty when it is empty.

    agent1.fetch_sitemap_urls() swallows every failure into an empty set, which
    is right for its purpose — it degrades to "unknown supply" and lets the LLM
    judge. It is wrong for this one. Run #2 reported exploreorient.com as
    `declared 0, coverage —` when the site declares 70 URLs; the sitemap had
    come back as an HTML error page and "could not read" was rendered as "has
    nothing". That understated the portfolio by 70 pages and would have sent
    someone to write content for a site that already has it.

    So this returns the reason alongside, and reports the shape of what actually
    arrived. `mismatched tag: line 93, column 2` is what ElementTree says when
    it is handed a web page; it is not a diagnosis anyone can act on.
    """
    # Two tries: on 26 Dec 2026 cruise24.me's host answered one request with a web page
    # (its own, not the site's) and the next with the real sitemap.
    for attempt in (1, 2):
        try:
            resp = session.get(site.sitemap, timeout=20,
                               headers={"User-Agent": config.USER_AGENT})
        except requests.RequestException as exc:
            return set(), f"request failed: {str(exc)[:120]}"
        if resp.status_code >= 400:
            return set(), f"HTTP {resp.status_code}"
        ctype = (resp.headers.get("Content-Type") or "").split(";")[0].strip()
        head = resp.content[:200].lstrip()[:80].decode("utf-8", "replace")
        if attempt == 1 and head.lower().startswith(("<!doctype html", "<html")):
            title = re.search(r"<title[^>]*>(.*?)</title>", resp.text, re.S | re.I)
            log.warning("%s — sitemap came back as a web page (HTTP %s, title %r); asking once more",
                        site.domain, resp.status_code, (title.group(1).strip()[:80] if title else None))
            time.sleep(20)
            continue
        break
    if not head.startswith("<?xml") and "<urlset" not in head and "<sitemapindex" not in head:
        return set(), (f"served {ctype or 'unknown type'}, not XML — begins "
                       f"{head[:60]!r}")

    urls = a1.fetch_sitemap_urls(site, session)
    if not urls:
        return set(), f"parsed as {ctype or 'XML'} but listed no URLs"
    return urls, None


def surfaced_urls(service, site: config.Site) -> tuple[set[str], int]:
    """
    Every URL Search Console showed at least once, over the long window.

    Dimension is ["page"] alone, not agent 1's ["query","page"]. The query pair
    is capped per request and a page that ranks for many low-volume queries can
    fall off the end of it; ["page"] is one row per page and cannot.
    """
    from datetime import timedelta
    end = (a1.utc_now() - timedelta(days=site.data_lag_days)).date()
    start = end - timedelta(days=site.lookback_days)
    rows = a1._search_analytics(service, site.property_uri,
                                start.isoformat(), end.isoformat(), ["page"])
    urls, impressions = set(), 0
    for r in rows:
        keys = r.get("keys") or []
        if not keys:
            continue
        urls.add(a1._canon_url(keys[0]))
        impressions += int(r.get("impressions", 0) or 0)
    return urls, impressions


def page_metrics(service, site: config.Site) -> dict[str, dict[str, int]]:
    """Impressions and clicks per page (canonical key) over the long window."""
    from datetime import timedelta
    end = (a1.utc_now() - timedelta(days=site.data_lag_days)).date()
    start = end - timedelta(days=site.lookback_days)
    out: dict[str, dict[str, int]] = {}
    for r in a1._search_analytics(service, site.property_uri,
                                  start.isoformat(), end.isoformat(), ["page"]):
        keys = r.get("keys") or []
        if keys:
            m = out.setdefault(a1._canon_url(keys[0]), {"impressions": 0, "clicks": 0})
            m["impressions"] += int(r.get("impressions", 0) or 0)
            m["clicks"] += int(r.get("clicks", 0) or 0)
    return out


def robots_blocked(site: config.Site, sitemap_urls: set[str],
                   session: requests.Session) -> dict[str, Any]:
    """
    Declared URLs the site's own robots.txt forbids.

    Worth its own column because it is the one cause of "declared but never
    surfaced" that is both extremely common and entirely self-inflicted —
    boutimar.ir spent weeks with a robots.txt that starved its own JS-rendered
    pages. A page in this set will never surface no matter how much is written.
    """
    root = f"{urlparse(site.base_url).scheme}://{urlparse(site.base_url).netloc}"
    rp = RobotFileParser()
    try:
        resp = session.get(f"{root}/robots.txt", timeout=20,
                           headers={"User-Agent": config.USER_AGENT})
        if resp.status_code >= 400:
            return {"available": False, "reason": f"HTTP {resp.status_code}", "blocked": []}
        rp.parse(resp.text.splitlines())
    except requests.RequestException as exc:
        return {"available": False, "reason": str(exc)[:120], "blocked": []}

    blocked = [u for u in sorted(sitemap_urls) if not rp.can_fetch("Googlebot", u)]
    return {"available": True, "reason": None, "blocked": blocked}


QUOTA_PER_RUN = 1900      # URL Inspection allows 2000/day/property; leave headroom


def inspectable(canon: list[str], raw: Iterable[str]) -> list[str]:
    """Canonical keys → the absolute URLs the sitemap declared (https:// fallback)."""
    back: dict[str, str] = {}
    for u in raw:
        back.setdefault(a1._canon_url(u), u.strip())
    return [back.get(c) or f"https://{c}" for c in canon]


INSPECT_WORKERS = 6       # one call takes ~5 s; the quota is 600/minute/property


def _inspect_one(service, site: config.Site, url: str) -> dict[str, Any]:
    """One URL's index status. Raises whatever the client raises."""
    resp = service.urlInspection().index().inspect(body={
        "inspectionUrl": url,
        "siteUrl": site.property_uri,
    }).execute()
    idx = (resp.get("inspectionResult") or {}).get("indexStatusResult") or {}
    return {
        "url": url,
        "verdict": idx.get("verdict"),
        "coverage_state": idx.get("coverageState"),
        "indexing_state": idx.get("indexingState"),
        "last_crawl": idx.get("lastCrawlTime"),
        "robots_state": idx.get("robotsTxtState"),
        # For a "Duplicate…" state, which page Google kept instead (16 Oct:
        # boutimar.ir/persian-gulf-ports.html, with no way to see which).
        "google_canonical": idx.get("googleCanonical"),
        "user_canonical": idx.get("userCanonical"),
    }


def inspect_urls(service, site: config.Site, urls: list[str],
                 service_factory=None) -> dict[str, Any]:
    """
    Real index status, for as many URLs as the caller asked for.

    Returns a `permitted: False` result rather than raising when the service
    account is Restricted — that is a fact about the grant, not a failure of
    the run, and every other column on this report is still valid without it.

    The first URL is asked alone: a refused grant is then one call, not hundreds.
    With `service_factory` the rest run INSPECT_WORKERS at a time, each worker
    thread on its own client, because the Google client (httplib2) is not
    thread-safe. One at a time, ten sites took over 40 minutes and every
    scheduled run from 26 Oct to 21 Dec 2026 was killed. Order is kept.
    """
    import threading
    from concurrent.futures import ThreadPoolExecutor

    def ask(svc, url: str) -> tuple[dict[str, Any] | None, str | None]:
        """(result, refusal). (None, None) is one failed URL, logged and skipped."""
        try:
            return _inspect_one(svc, site, url), None
        except Exception as exc:  # googleapiclient raises HttpError, but not only
            status = getattr(getattr(exc, "resp", None), "status", None)
            said = config.redact(str(exc))
            if status in (403, 401):
                # Google uses ONE message for a Restricted grant and for a URL
                # outside the property ("You do not own this site, or the
                # inspected URL is not part of this property"), so quote it
                # rather than assert which of the two it was.
                return None, (
                    "URL Inspection needs an OWNER or FULL user; this service "
                    "account may be Restricted on this property, or the URL "
                    f"({url}) is outside it. Google said: {said[:200]}")
            log.warning("%s — inspect failed for %s: %s", site.domain, url, said[:160])
            return None, None

    if not urls:
        return {"permitted": True, "reason": None, "results": []}
    answers = [ask(service, urls[0])]
    rest = urls[1:]
    if answers[0][1] is None and rest:
        if service_factory is None:
            for url in rest:
                answers.append(ask(service, url))
                if answers[-1][1]:
                    break
        else:
            local = threading.local()
            refused = threading.Event()

            def work(url: str):
                if refused.is_set():
                    return None, None
                if not hasattr(local, "service"):
                    local.service = service_factory()
                got = ask(local.service, url)
                if got[1]:
                    refused.set()
                return got

            with ThreadPoolExecutor(max_workers=INSPECT_WORKERS) as pool:
                answers += list(pool.map(work, rest))
    results = [r for r, _ in answers if r]
    reason = next((why for _, why in answers if why), None)
    return {"permitted": reason is None, "reason": reason, "results": results}


def assess(service, site: config.Site, session: requests.Session,
           *, inspect: int = 0, inspect_all: bool = False, match: str | None = None,
           service_factory=None) -> dict[str, Any]:
    declared_raw, sitemap_error = fetch_declared(site, session)
    declared = {a1._canon_url(u) for u in declared_raw}
    try:
        surfaced, impressions = surfaced_urls(service, site)
    except PermissionError as exc:
        return {"domain": site.domain, "error": config.redact(str(exc))[:200]}

    never = sorted(declared - surfaced)
    undeclared = sorted(surfaced - declared)
    robots = robots_blocked(site, declared_raw, session)
    blocked_canon = {a1._canon_url(u) for u in robots["blocked"]}

    row: dict[str, Any] = {
        "domain": site.domain,
        "market": site.market,
        "on_hold": bool(getattr(site, "on_hold", False)),
        # None when the sitemap could not be READ, 0 only when it genuinely
        # declares nothing. Every count derived from it is None too — a site
        # whose supply is unknown has an unknown gap, not a gap of zero, and
        # summing it into a portfolio total silently understates the total.
        "sitemap_error": sitemap_error,
        "declared": None if sitemap_error else len(declared),
        "surfaced": len(surfaced),
        "declared_and_surfaced": None if sitemap_error else len(declared & surfaced),
        "declared_never_surfaced": None if sitemap_error else len(never),
        # This one stays a real number either way: every surfaced URL genuinely
        # is undeclared when nothing could be read from the sitemap. It is the
        # only column an unreadable sitemap does not poison.
        "surfaced_never_declared": len(undeclared),
        "robots_blocked": None if sitemap_error else len(blocked_canon),
        "robots_available": robots["available"],
        "impressions": impressions,
        # Share of what the site DECLARES that Google has shown at least once.
        # None, not 0.0, when nothing is declared — a site with no sitemap has
        # no coverage ratio, and printing 0% would read as a failing site
        # rather than an unmeasurable one.
        "coverage": (None if sitemap_error or not declared
                     else round(len(declared & surfaced) / len(declared), 3)),
        "sample_never_surfaced": never[:15],
        "sample_undeclared": undeclared[:15],
    }
    if inspect_all and declared:
        # Every declared page, each with its own impressions/clicks — the per-URL
        # answer to a Search Console "Duplicate, Google chose different
        # canonical" email, whose page list has no API (22 Oct, boutimar.ir).
        # `match` narrows it to some addresses: a site over the daily limit is read
        # in parts, on different days (cruise24.me, 2,083 pages, Dec 2026).
        want = re.compile(match or "")
        undeclared = [u for u in undeclared if want.search(u)]
        metrics = page_metrics(service, site)
        canon = [u for u in sorted(declared) if want.search(u)][:QUOTA_PER_RUN]
        urls = inspectable(canon, declared_raw)
        # Plus every URL Google SHOWED that the sitemap never declared — query-
        # string variants (journey.html?id=…) are where "Google chose a different
        # canonical" lives, and they are in no sitemap.
        urls += [f"https://{u}" for u in undeclared][:max(0, QUOTA_PER_RUN - len(urls))]
        res = inspect_urls(service, site, urls, service_factory)
        for item in res.get("results", []):
            item.update(metrics.get(a1._canon_url(item["url"]), {"impressions": 0, "clicks": 0}))
        row["inspection"] = res
    elif inspect and (never or undeclared):
        # Pipeline articles first: whether a page the writer shipped actually got
        # indexed is the question this quota is best spent on.
        art = re.compile(r"/(journal|daryanameh|blog|guides)/")
        order = [u for u in never if art.search(u)] + [u for u in never if not art.search(u)]
        # `never` holds CANONICAL keys ("host/path", no scheme) — fine for set
        # arithmetic, but URL Inspection needs the real address. Sent bare, Google
        # answers 403 "not part of this property", which reads exactly like a
        # Restricted grant: that is how Full users kept being reported as
        # Restricted (30 Sep). Map each key back to the sitemap's own spelling.
        # Plus the same number of URLs Google SHOWS that no sitemap declares —
        # query-string variants like journey.html?id=… are where canonical and
        # noindex decisions land (22 Oct), and they are in no sitemap.
        row["inspection"] = inspect_urls(service, site,
                                         inspectable(order[:inspect], declared_raw)
                                         + [f"https://{u}" for u in undeclared[:inspect]],
                                         service_factory)
    return row


def render_markdown(rows: list[dict[str, Any]]) -> str:
    L = ["# How much of each site Google actually shows", "",
         f"Architecture credit: **{ARCHITECTURE_CREDIT}**", "",
         "**`Never surfaced` is not the same as `not indexed`.** Search Analytics "
         "reports impressions, not index membership: a page can be indexed, "
         "healthy, and simply never have ranked well enough to be shown to anyone "
         "in the window. Only URL Inspection answers indexing, and it needs a "
         "permission level this service account does not have — see the foot of "
         "this report.", "",
         "| Site | Declared | Surfaced | Never surfaced | Undeclared but ranking | Robots-blocked | Coverage |",
         "|---|---:|---:|---:|---:|---:|---:|"]
    num = lambda v: "?" if v is None else f"{v:,}"
    for r in sorted(rows, key=lambda x: -(x.get("declared") or 0)):
        if r.get("error"):
            L.append(f"| {r['domain']} | — | — | — | — | — | not readable |")
            continue
        cov = "—" if r["coverage"] is None else f"{r['coverage']:.0%}"
        if r.get("sitemap_error"):
            cov = "sitemap unreadable"
        hold = " *(on hold)*" if r["on_hold"] else ""
        L.append(f"| {r['domain']}{hold} | {num(r['declared'])} | {num(r['surfaced'])} | "
                 f"{num(r['declared_never_surfaced'])} | {num(r['surfaced_never_declared'])} | "
                 f"{num(r['robots_blocked'])} | {cov} |")
    L.append("")

    # Totals over the sites that could actually be measured, and an explicit
    # count of the ones that could not. A total that quietly drops the
    # unreadable sites reads as a complete portfolio figure and is not one.
    unreadable = [r for r in rows if r.get("sitemap_error")]
    measured = [r for r in rows if not r.get("sitemap_error") and not r.get("error")]
    totals_declared = sum(r["declared"] for r in measured)
    totals_never = sum(r["declared_never_surfaced"] for r in measured)
    totals_undeclared = sum(r.get("surfaced_never_declared") or 0 for r in rows)
    scope = (f" across the {len(measured)} propert(ies) whose sitemap could be read"
             if unreadable else "")
    L.append(f"**{totals_never:,} of {totals_declared:,} declared pages have never been "
             f"surfaced**{scope}, and **{totals_undeclared:,} pages rank without being "
             f"declared.**")
    L.append("")
    if unreadable:
        L.append(f"### {len(unreadable)} sitemap(s) could not be read")
        L.append("These sites are counted in NEITHER total above. `?` is not zero — "
                 "their declared pages are unknown, so their gap is unknown too.")
        L.append("")
        for r in unreadable:
            L.append(f"- **{r['domain']}** — {r['sitemap_error']}")
        L.append("")

    for r in sorted(rows, key=lambda x: -(x.get("declared_never_surfaced") or 0)):
        if r.get("error") or r.get("sitemap_error") or not r.get("declared_never_surfaced"):
            continue
        L.append(f"## {r['domain']} — {r['declared_never_surfaced']:,} declared, never surfaced")
        if r["robots_blocked"]:
            L.append(f"{r['robots_blocked']:,} of them are disallowed by the site's own "
                     f"robots.txt and cannot surface however much is written.")
        elif not r["robots_available"]:
            L.append("robots.txt could not be read, so the blocked count is unknown "
                     "rather than zero.")
        L.append("")
        for u in r["sample_never_surfaced"]:
            L.append(f"- `{u}`")
        if r["declared_never_surfaced"] > len(r["sample_never_surfaced"]):
            L.append(f"- …and {r['declared_never_surfaced'] - len(r['sample_never_surfaced']):,} more")
        L.append("")
        insp = r.get("inspection")
        if insp and not insp["permitted"]:
            L.append(f"> Index status not read: {insp['reason']}")
            L.append("")
        elif insp and insp["results"]:
            from collections import Counter
            for state, n in Counter(i["coverage_state"] or "—" for i in insp["results"]).most_common():
                L.append(f"- {state}: **{n}**")
            L.append("")
            L.append("| URL | Verdict | Coverage state | Last crawl | Impr. | Clicks |")
            L.append("|---|---|---|---|---:|---:|")
            for i in insp["results"]:
                state = i['coverage_state'] or '—'
                if i.get("google_canonical") and i["google_canonical"] != i["url"]:
                    state += f" → Google kept `{i['google_canonical']}`"
                L.append(f"| `{i['url']}` | {i['verdict'] or '—'} | "
                         f"{state} | {i['last_crawl'] or 'never'} | "
                         f"{i.get('impressions', '')} | {i.get('clicks', '')} |")
            L.append("")
    return "\n".join(L)


def render(rows: list[dict[str, Any]], fmt: str) -> str:
    return (render_markdown(rows) if fmt == "md"
            else json.dumps(rows, ensure_ascii=False, indent=2))


def write_reports(rows: list[dict[str, Any]], args) -> None:
    for path, fmt in ((args.out, args.format), (args.json_out, "json")):
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(render(rows, fmt), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--domain", action="append")
    ap.add_argument("--include-hold", action="store_true")
    ap.add_argument("--format", choices=["md", "json"], default="md")
    ap.add_argument("--inspect", nargs="?", type=int, const=DEFAULT_INSPECT_SAMPLE,
                    default=0, help="also read real index status for N URLs per site")
    ap.add_argument("--inspect-all", action="store_true",
                    help="inspect EVERY sitemap URL (with its impressions/clicks); use with --domain")
    ap.add_argument("--match", help="with --inspect-all: only addresses (host/path) this regex finds")
    ap.add_argument("--out", type=Path)
    # One assessment, both files: the weekly workflow used to run the whole thing
    # twice (md, then json) at ~2m40s a site — 36 min against a 25-min limit, so
    # the 5 and 12 Oct runs were killed before either report was kept.
    ap.add_argument("--json-out", type=Path, help="also write the JSON rows here")
    args = ap.parse_args(argv)
    if args.match:
        try:
            re.compile(args.match)
        except re.error as exc:
            ap.error(f"--match is not a valid pattern: {exc}")
        if not args.inspect_all:
            ap.error("--match only narrows --inspect-all")

    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)-7s %(name)s | %(message)s",
                        datefmt="%H:%M:%S")
    try:
        sites = config.load_sites(only=args.domain, include_hold=args.include_hold)
        service = a1.build_gsc_client()
    except config.ConfigError as exc:
        log.error("%s", exc)
        return 2

    session = requests.Session()
    rows = []
    for site in sites:
        try:
            rows.append(assess(service, site, session, inspect=args.inspect,
                               inspect_all=args.inspect_all, match=args.match,
                               service_factory=a1.build_gsc_client))
        except PermissionError as exc:
            log.error("%s — skipped: %s", site.domain, config.redact(str(exc))[:160])
        else:
            r = rows[-1]
            if not r.get("error"):
                if r.get("sitemap_error"):
                    log.warning("%s — sitemap UNREADABLE (%s); declared count is "
                                "unknown, not zero", r["domain"], r["sitemap_error"])
                else:
                    log.info("%s — declared %d, surfaced %d, never surfaced %d",
                             r["domain"], r["declared"], r["surfaced"],
                             r["declared_never_surfaced"])
            write_reports(rows, args)     # after every site: a killed run keeps what it had
    if not rows:
        log.error("no readable properties")
        return 1

    if args.out:
        log.info("wrote %s (%d bytes)", args.out, args.out.stat().st_size)
    else:
        print(render(rows, args.format))
    if args.json_out:
        log.info("wrote %s", args.json_out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
