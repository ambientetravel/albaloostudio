#!/usr/bin/env python3
"""
build_routes.py — one stable page per route (first port to last port), from the live inventory.

Architecture credit: Albaloo Studio — albaloostudio.com
Owner: Alireza Mozaffari

Called by build_journeys.py. Why it exists (Search Console, 26 Dec 2026): people search for a
route ("amsterdam to budapest cruise", "zurich to amsterdam river cruise"), and Google answered
with whichever single-departure sailing page it had picked that week, several of them competing,
each one retired the day it sails. A route page keeps its address across seasons and lists every
departure, so what it earns in search is not thrown away with one ship.

Nothing on a route page is typed by hand: every number, date, port, fare and visa line is read
from the inventory at build time.

A route gets a page when MIN_NEW itineraries sail it, and keeps it while at least one does (the
committed sitemap.xml remembers which pages exist). A route a hand-written guide already covers
gets no page of its own: two of our pages would compete for one search.
"""

from __future__ import annotations

import collections
import re
import unicodedata

import build_guides as g

MIN_NEW = 3
RIVER_WHERE = "River (Danube, Rhine, Douro)"
WHERE = [({"greece", "turkiye", "italy", "adriatic", "western-med"}, "Mediterranean"),
         ({"northern-europe"}, "Northern Europe"), ({"asia-pacific"}, "Asia")]


def slugify(t: str) -> str:
    t = unicodedata.normalize("NFKD", t.replace("ı", "i").replace("ß", "ss").replace("ø", "o").replace("Ø", "O"))
    return re.sub(r"[^a-z0-9]+", "-", t.encode("ascii", "ignore").decode().lower()).strip("-")


def name_of(a: str, b: str, river: bool) -> str:
    what = "river cruises" if river else "cruises"
    return f"Round-trip {what} from {a}" if a == b else f"{a} to {b} {what}"


def path_of(a: str, b: str) -> str:
    return "routes/" + (f"round-trip-cruises-from-{slugify(a)}" if a == b else f"{slugify(a)}-to-{slugify(b)}-cruises") + ".html"


def years(ss) -> str:
    ys = sorted({d["date"][:4] for s in ss for d in s["departures"]})
    return "" if not ys else ys[0] if len(ys) == 1 else f"{ys[0]}–{ys[-1]}"


def low(ss) -> int | None:
    ps = [d["priceFrom"] for s in ss for d in s["departures"] if d.get("priceFrom") and not d.get("soldOut")]
    ps = ps or [s["priceFrom"] for s in ss if s.get("priceFrom")]
    return min(ps) if ps else None


def nights_txt(ss) -> str:
    n = sorted({s["nights"] for s in ss})
    return f"{n[0]} nights" if len(n) == 1 else f"{n[0]} to {n[-1]} nights"


def n_deps(ss) -> int:
    return sum(len(s["departures"]) for s in ss)


def plural(n: int, one: str) -> str:
    return f"{n} {one}" + ("" if n == 1 else "s")


def where_of(ss) -> str:
    if all(s.get("kind") == "RIVER" for s in ss):
        return RIVER_WHERE
    areas = collections.Counter(a for s in ss for a in s["areas"])
    for keys, label in WHERE:
        if areas and areas.most_common(1)[0][0] in keys:
            return label
    return "Not sure yet"


def eur(n, euro) -> str:
    """The fare in euros, marked so assets/site.js can add the visitor's own currency."""
    return f'<span class="eur" data-eur="{n}">{euro(n)}</span>'


def rows(ss, euro) -> str:
    out = []
    for d, s in sorted(((d, s) for s in ss for d in s["departures"]), key=lambda x: (x[0]["date"], x[1]["title"])):
        fare = "Sold out" if d.get("soldOut") else eur(d["priceFrom"], euro) if d.get("priceFrom") else "On request"
        ship = d.get("ship") or " / ".join(s["ships"])
        out.append(f'<tr data-date="{d["date"]}"{" class=sold" if d.get("soldOut") else ""}>'
                   f'<td><a href="{g.esc(s["url"])}">{g.esc(g.fmt_date(d["date"]))}</a></td><td>{s["nights"]}</td>'
                   f'<td>{g.esc(s["line"])} · {g.esc(ship)}</td><td>{fare}</td></tr>')
    undated = [s for s in ss if not s["departures"]]
    for s in undated:
        out.append(f'<tr><td><a href="{g.esc(s["url"])}">Dates on request</a></td><td>{s["nights"]}</td>'
                   f'<td>{g.esc(s["line"])} · {g.esc(" / ".join(s["ships"]))}</td>'
                   f'<td>{eur(s["priceFrom"], euro) if s.get("priceFrom") else "On request"}</td></tr>')
    return ('<div class="fares-wrap all"><table class="fares by-ship"><thead><tr><th>Departure</th><th>Nights</th><th>Line · ship</th>'
            '<th>From, per person</th></tr></thead><tbody>' + "".join(out) + "</tbody></table></div>"
            '<p class="fine fares-past" hidden>Every departure listed here has sailed. Ask us for the next dates.</p>')


def fares_note(ss) -> str:
    basis = sorted({s["priceBasis"] for s in ss if s.get("priceBasis")})
    asof = sorted({s["asOf"] for s in ss if s.get("asOf")})
    when = "" if not asof else (f" Read between {g.fmt_date(asof[0])} and {g.fmt_date(asof[-1])}." if asof[0] != asof[-1] else f" Read on {g.fmt_date(asof[0])}.")
    return f'<p class="fine">{g.esc("; ".join(basis))}.{when} Each date opens its own page with the ports, the ship and the visa rule. We confirm the live fare and cabin with the line before you commit.</p>'


def route_page(r, routes, guide_links, page_fn, euro) -> str:
    ss, a, b, name = r["ss"], r["a"], r["b"], r["name"]
    back = next((x for x in routes if a != b and x["a"] == b and x["b"] == a), None)
    near = [x for x in sorted(routes, key=lambda x: -len(x["ss"])) if x is not r and x is not back and (x["a"] == a or x["b"] == b)][:6]
    guides = list(dict.fromkeys(gl for s in ss for gl in guide_links.get(s["id"], [])))[:3]
    rel = ([f'<li><a href="{g.esc(back["path"])}">{g.esc(back["name"])}</a> <span class="fine">· the other direction</span></li>'] if back else [])
    rel += [f'<li><a href="{g.esc(x["path"])}">{g.esc(x["name"])}</a></li>' for x in near]
    rel += [f'<li><a href="{g.esc(u)}">Guide: {g.esc(t)}</a></li>' for u, t in guides]
    price, deps = low(ss), n_deps(ss)
    lines = g.and_list(sorted({s["line"] for s in ss}))
    count = plural(deps, "departure") if deps else plural(len(ss), "itinerary").replace("itinerarys", "itineraries")
    lead = f"{count} with {lines}, {nights_txt(ss)}" + (f", from {euro(price)} per person." if price else ".")
    body = f'''<section class="page-hero" style="min-height:auto;padding-bottom:40px">
  <div class="wrap"><span class="kicker"><a href="routes.html">Cruise routes</a></span><h1>{g.esc(name)}</h1>
  <p>{g.esc(lead)}</p></div>
</section>
<section class="section light" style="padding-top:40px"><div class="wrap sailing">
  <div>
    <h2 class="h-sub" style="margin-top:0">Every departure and fare</h2>
    {rows(ss, euro)}
    {fares_note(ss)}
    {g.facts(ss)}
    {g.visa_block(ss)}
  </div>
  <aside class="farebox">
    <span class="kicker">Ask about this route</span>
    {g.form(where_of(ss), name)}
    {('<h2 class="h-sub" style="font-size:1.1rem">Related routes</h2><ul class="ticks">' + "".join(rel) + "</ul>") if rel else ""}
  </aside>
</div></section>
'''
    span = years(ss)
    title = f"{name}{' ' + span if span else ''}" + (f", from {euro(price)}" if price else "") + " · Cruise24"
    desc = (f"{name}: {count}, {nights_txt(ss)}, with {lines}." + (f" From {euro(price)} per person." if price else "")
            + " Every date and fare, the ports on the way and the visa rule.")
    return page_fn(slug=r["path"], base="../", title=title, desc=desc, body=body,
                   name=name, crumbs=[("Cruise routes", "routes.html")], items=[s["url"] for s in ss])


def index_page(routes, guide_entries, page_fn, euro) -> str:
    def group(title, rs):
        li = "".join(f'<li><a href="{g.esc(r["path"])}">{g.esc(r["name"])}</a> <span class="fine">· {plural(n_deps(r["ss"]), "departure") if n_deps(r["ss"]) else "dates on request"}'
                     + (f', from {euro(low(r["ss"]))}' if low(r["ss"]) else "") + "</span></li>" for r in sorted(rs, key=lambda r: r["name"]))
        return f'<h2 class="h-sub">{title}</h2><ul class="ticks routes-list">{li}</ul>' if rs else ""
    river = [r for r in routes if r["river"]]
    trips = [r for r in routes if not r["river"] and r["a"] == r["b"]]
    sea = [r for r in routes if not r["river"] and r["a"] != r["b"]]
    guides = "".join(f'<li><a href="{g.esc(u)}">{g.esc(t)}</a></li>' for u, t in guide_entries)
    body = f'''<section class="page-hero" style="min-height:auto;padding-bottom:40px">
  <div class="wrap"><span class="kicker">Cruise routes</span><h1>Cruises by route</h1>
  <p>{len(routes)} routes in our inventory, from first port to last. Each page lists every departure with its fare, the ports on the way and the visa rule.</p></div>
</section>
<section class="section light" style="padding-top:40px"><div class="wrap routes-index">
  <h2 class="h-sub" style="margin-top:0">Route guides</h2><ul class="ticks routes-list">{guides}</ul>
  {group("River cruises", river)}
  {group("Ocean cruises between two ports", sea)}
  {group("Round trips", trips)}
</div></section>
'''
    return page_fn(slug="routes.html", title="Cruises by route: every departure and fare · Cruise24",
                   desc=f"{len(routes)} cruise routes, from Barcelona to Rome to round trips from Athens. Every departure with its fare, ports and visa rule.",
                   body=body)


def build(sailings, page_fn, short_port, euro, guide_links, old_sitemap: str):
    """Returns (files, link per sailing id, lastmod per path)."""
    pairs = collections.defaultdict(list)
    for s in sailings:
        pairs[(short_port(s["route"][0]), short_port(s["route"][-1]))].append(s)
    had = set(re.findall(r"<loc>https://cruise24\.me/(routes/[^<]+)</loc>", old_sitemap))
    routes = []
    for (a, b), ss in pairs.items():
        path = path_of(a, b)
        if any(all(guide["match"](s) for s in ss) for guide in g.GUIDES if guide["slug"] in {u.split("/")[-1][:-5] for s in ss for u, _ in guide_links.get(s["id"], [])}):
            continue
        if len(ss) < MIN_NEW and path not in had:
            continue
        river = all(s.get("kind") == "RIVER" for s in ss)
        routes.append({"a": a, "b": b, "ss": ss, "path": path, "river": river, "name": name_of(a, b, river)})
    if len({r["path"] for r in routes}) != len(routes):
        dup = [p for p, n in collections.Counter(r["path"] for r in routes).items() if n > 1]
        raise SystemExit(f"two routes share one address: {dup[:5]}")
    out, links, lastmod = {}, {}, {}
    for r in routes:
        out[r["path"]] = route_page(r, routes, guide_links, page_fn, euro)
        lastmod[r["path"]] = max((s["asOf"] for s in r["ss"] if s.get("asOf")), default=None)
        for s in r["ss"]:
            links[s["id"]] = (r["path"], r["name"], n_deps(r["ss"]))
    entries = [(f"guides/{x['slug']}.html", x["title"]) for x in g.GUIDES
               if any(u == f"guides/{x['slug']}.html" for v in guide_links.values() for u, _ in v)]
    out["routes.html"] = index_page(routes, entries, page_fn, euro)
    return out, links, lastmod
