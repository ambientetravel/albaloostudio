#!/usr/bin/env python3
"""
Every property on one page: who sees it, where, for what, and what is winnable.

Architecture credit: Albaloo Studio — albaloostudio.com
Owner: Alireza Mozaffari

The other reports each answer one question for one site. This one puts the whole
portfolio side by side from Search Console, 90 days against the 90 before:

  * totals from the DATE dimension (query rows leave out anonymised queries, so
    totals added up from queries are always too low);
  * brand and non-brand queries, because clicks on our own name are not reach;
  * countries, devices, the sitemap status Google reports;
  * near-misses: non-brand queries at positions 4-20, with the page Google picks;
  * pages shown on page one and not clicked (a title/description problem);
  * queries where two or more of our own pages compete.

Positions are impression-weighted. Nothing here is a search volume.

    python3 tools/seo_snapshot.py --out snapshot.md --json-out snapshot.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
import agent1_seo_scout as a1  # noqa: E402

BRAND = {
    "boutimar.com": r"bout?i?\s?mar|بوتیمار",
    "boutimar.ir": r"bout?i?\s?mar|بوتیمار",
    "exploreorient.com": r"explore\s?orient|orient\s?explor",
    "ambientetravel.com": r"ambient",
    "cruisebaz.com": r"cruise\s?ba[zs]|کروز\s?باز",
    "cruise24.ir": r"cruise\s?24|کروز\s?(24|۲۴)",
    "cruise24.me": r"cruise\s?24",
    "albaloostudio.com": r"albalo|آلبالو",
    "cruiseshop.ir": r"cruise\s?shop|کروز\s?شاپ",
    "dmciran.ir": r"dmc\s?iran\.ir",
}
# Rough organic CTR by position; the same yardstick tools/ctr_gap.py uses.
EXPECTED = {1: .28, 2: .15, 3: .10, 4: .07, 5: .055, 6: .045, 7: .035, 8: .03, 9: .025, 10: .02}


def total(rows: list[dict[str, Any]]) -> dict[str, float]:
    imp = sum(r["impressions"] for r in rows)
    clk = sum(r["clicks"] for r in rows)
    pos = sum(r["position"] * r["impressions"] for r in rows) / imp if imp else 0.0
    return {"imp": int(imp), "clk": int(clk), "ctr": round(100 * clk / imp, 2) if imp else 0.0,
            "pos": round(pos, 1)}


def fold(q: str) -> str:
    """Lower case, and Arabic ي ك as Persian ی ک: «بوتيمار» is our name too."""
    return q.lower().replace("ي", "ی").replace("ك", "ک")


def near_misses(rows: list[dict[str, Any]], brand: re.Pattern, lo=3.5, hi=20.5, floor=5) -> list[dict]:
    """Non-brand queries one push from page one, each with the page Google shows most."""
    best: dict[str, dict] = {}
    for r in rows:                                  # keys: query, page
        q, page = r["keys"][0], r["keys"][1]
        if brand.search(fold(q)):
            continue
        b = best.setdefault(q, {"q": q, "rows": [], "page": page, "top": 0})
        b["rows"].append(r)
        if r["impressions"] > b["top"]:
            b["top"], b["page"] = r["impressions"], page
    out = []
    for b in best.values():
        t = total(b["rows"])
        if lo <= t["pos"] <= hi and t["imp"] >= floor:
            out.append({"q": b["q"], "page": b["page"], **t})
    return sorted(out, key=lambda x: -x["imp"])


def unclicked(rows: list[dict[str, Any]], floor=60) -> list[dict]:
    out = []
    for r in rows:                                  # keys: page
        want = r["impressions"] * EXPECTED.get(max(1, round(r["position"])), 0)
        if r["impressions"] >= floor and want >= 3 and r["clicks"] < want * 0.5:
            out.append({"page": r["keys"][0], "imp": int(r["impressions"]), "clk": int(r["clicks"]),
                        "pos": round(r["position"], 1), "missed": round(want - r["clicks"])})
    return sorted(out, key=lambda x: -x["missed"])


def competing(rows: list[dict[str, Any]], brand: re.Pattern, floor=15) -> list[dict]:
    """Queries where a second page of ours takes at least a quarter of the impressions."""
    by: dict[str, list] = {}
    for r in rows:
        if not brand.search(fold(r["keys"][0])):
            by.setdefault(r["keys"][0], []).append(r)
    out = []
    for q, rs in by.items():
        imp = sum(r["impressions"] for r in rs)
        rs = sorted(rs, key=lambda r: -r["impressions"])
        if len(rs) > 1 and imp >= floor and rs[1]["impressions"] >= imp * 0.25:
            out.append({"q": q, "imp": int(imp),
                        "pages": [[r["keys"][1], round(r["position"], 1)] for r in rs[:3]]})
    return sorted(out, key=lambda x: -x["imp"])


def snapshot(site: config.Site, days: int = 90) -> dict[str, Any]:
    svc = a1.build_gsc_client()                     # one client per site: not thread-safe
    end = (a1.utc_now() - timedelta(days=site.data_lag_days)).date()

    def rows(dims, back=0, n=days):
        e = end - timedelta(days=back)
        return a1._search_analytics(svc, site.property_uri, str(e - timedelta(days=n - 1)), str(e), dims)

    brand = re.compile(BRAND.get(site.domain, re.escape(site.domain.split(".")[0])), re.I)
    q, qp, pages = rows(["query"]), rows(["query", "page"]), rows(["page"])
    isb = lambda r: bool(brand.search(fold(r["keys"][0])))
    maps = svc.sitemaps().list(siteUrl=site.property_uri).execute().get("sitemap", [])
    weeks: dict[str, list] = {}
    for r in rows(["date"], n=182):
        weeks.setdefault(str((end - date.fromisoformat(r["keys"][0])).days // 7), []).append(r)
    return {
        "domain": site.domain, "market": site.market, "locale": site.locale, "end": str(end), "days": days,
        "now": total(rows(["date"])), "before": total(rows(["date"], back=days)),
        "m": total(rows(["date"], n=28)), "m_before": total(rows(["date"], back=28, n=28)),
        "weeks": [total(weeks.get(str(w), [])) for w in range(25, -1, -1)],
        "brand": total([r for r in q if isb(r)]), "nonbrand": total([r for r in q if not isb(r)]),
        "queries": len(q), "pages_shown": len(pages),
        "countries": [{"c": r["keys"][0], **total([r])} for r in
                      sorted(rows(["country"]), key=lambda r: -r["impressions"])[:8]],
        "devices": [{"d": r["keys"][0], **total([r])} for r in rows(["device"])],
        "top_queries": [{"q": r["keys"][0], **total([r])} for r in
                        sorted((r for r in q if not isb(r)), key=lambda r: -r["impressions"])[:25]],
        "top_pages": [{"p": r["keys"][0], **total([r])} for r in
                      sorted(pages, key=lambda r: -r["impressions"])[:20]],
        "near": near_misses(qp, brand)[:30], "unclicked": unclicked(pages)[:12],
        "competing": competing(qp, brand)[:12],
        "sitemaps": [{"path": m.get("path"), "read": (m.get("lastDownloaded") or "")[:10],
                      "errors": m.get("errors"), "warnings": m.get("warnings"),
                      "submitted": sum(int(c.get("submitted") or 0) for c in m.get("contents", []))}
                     for m in maps],
    }


def render(snaps: list[dict[str, Any]]) -> str:
    L = ["# Search snapshot — every property", "",
         "| Site | Market | Impr. 90d | before | Clicks | before | Avg pos | Named non-brand clicks* | Queries | Pages shown |",
         "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for s in snaps:
        if "error" in s:
            L.append(f"| {s['domain']} | — | {s['error'][:120]} | | | | | | | |")
            continue
        n, b = s["now"], s["before"]
        L.append(f"| {s['domain']} | {s['market']} | {n['imp']:,} | {b['imp']:,} | {n['clk']} | {b['clk']} | "
                 f"{n['pos']} | {s['nonbrand']['clk']} | {s['queries']} | {s['pages_shown']} |")
    L += ["", "\\* Only clicks on queries Google names. It hides rare ones, so the real figure is higher."]
    for s in snaps:
        if "error" in s:
            continue
        L += ["", f"## {s['domain']}", "",
              f"28 days: {s['m']} · 28 before: {s['m_before']}",
              f"brand {s['brand']} · non-brand {s['nonbrand']}",
              "weekly impressions/clicks: " + " ".join(f"{w['imp']}/{w['clk']}" for w in s["weeks"]),
              "countries: " + "; ".join(f"{c['c']} {c['imp']}i {c['clk']}c p{c['pos']}" for c in s["countries"]),
              "devices: " + "; ".join(f"{c['d']} {c['imp']}i {c['clk']}c p{c['pos']}" for c in s["devices"]),
              "sitemaps: " + ("; ".join(f"{m['path']} read {m['read']} urls {m['submitted']} err {m['errors']} "
                                        f"warn {m['warnings']}" for m in s["sitemaps"]) or "NONE SUBMITTED")]
        for title, key, fmt in (
            ("top non-brand queries", "top_queries", lambda r: f"{r['q']} | {r['imp']}i {r['clk']}c p{r['pos']}"),
            ("top pages", "top_pages", lambda r: f"{r['p']} | {r['imp']}i {r['clk']}c p{r['pos']}"),
            ("near misses (pos 4-20)", "near", lambda r: f"{r['q']} | {r['imp']}i {r['clk']}c p{r['pos']} | {r['page']}"),
            ("on page one, not clicked", "unclicked", lambda r: f"{r['page']} | {r['imp']}i {r['clk']}c p{r['pos']} missed~{r['missed']}"),
            ("our own pages competing", "competing", lambda r: f"{r['q']} | {r['imp']}i | " + " / ".join(f"{p} p{x}" for p, x in r["pages"])),
        ):
            L += ["", f"### {title}", ""] + ([f"- {fmt(r)}" for r in s[key]] or ["- none"])
    return "\n".join(L) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--domain", default="")
    ap.add_argument("--days", type=int, default=90)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--json-out", type=Path)
    a = ap.parse_args(argv)
    sites = [s for s in config.load_sites(include_hold=True) if not a.domain or s.domain == a.domain]

    def one(site):
        try:
            return snapshot(site, a.days)
        except Exception as exc:  # one unreadable property must not hide the others
            return {"domain": site.domain, "error": config.redact(f"{type(exc).__name__}: {exc}")}

    with ThreadPoolExecutor(max_workers=5) as pool:
        snaps = list(pool.map(one, sites))
    md = render(snaps)
    if a.out:
        a.out.write_text(md, encoding="utf-8")
    else:
        print(md)
    if a.json_out:
        a.json_out.write_text(json.dumps(snaps, ensure_ascii=False, indent=1), encoding="utf-8")
    return 1 if all("error" in s for s in snaps) else 0


if __name__ == "__main__":
    sys.exit(main())
