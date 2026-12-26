"""
build_styles.py: one page per style of travel (all-suite, yacht, sail, expedition, river).

Architecture credit: Albaloo Studio — albaloostudio.com

These answer what high-end travellers search for ("luxury yacht cruises", "all-suite cruises").
The copy says only what lines.html already says about each line; counts, lines, voyages, dates and
fares come from the inventory on every build.
"""
from __future__ import annotations
from collections import Counter
from datetime import date, timedelta

# key -> page, name, photo, search title, headline, two paragraphs
STYLES = {
    "suite": dict(page="all-suite-cruises.html", name="All-suite ships", img="media/home/st-suite.webp", hero="media/90fa22a1-EXIII_01_Clean.webp",
                  short="Every cabin a suite, most of the evening already in the fare.",
                  title="All-Suite Luxury Cruises", h1="All-suite cruises",
                  copy=["On these ships there is no other kind of cabin. Explora Journeys feels closest to a very good hotel: ocean-facing suites, most restaurants and drinks in the fare, no announcements. Silversea gives every suite a butler.",
                        "Regent Seven Seas puts shore excursions, drinks and gratuities in the fare. Seabourn's ships are smaller, with a marina at the stern for swimming."]),
    "yacht": dict(page="luxury-yacht-cruises.html", name="Yachts and small ships", img="media/home/st-yacht.webp", hero="media/cruisehost/LA.jpg",
                  short="Late nights in small harbours, and a swim off the stern.",
                  title="Luxury Yacht Cruises", h1="Yacht cruises",
                  copy=["A yacht goes where a ship cannot, and stays later. SeaDream's two yachts carry 112 guests each and anchor off beaches the big ships pass by. Variety Cruises sails yachts of 50 to 72 guests from Athens and beyond.",
                        "Ponant brings French small ships to the same waters, and Scenic Eclipse is an ocean yacht that sails from the Mediterranean to Antarctica."]),
    "sail": dict(page="sailing-ship-cruises.html", name="Under sail", img="media/home/st-sail.webp", hero="media/cruisehost/QC.jpg",
                 short="Tall ships, with the sails set by hand.",
                 title="Luxury Sailing Ship Cruises", h1="Cruises under sail",
                 copy=["Sea Cloud's tall ships have a small number of cabins, and the crew sets the sails by hand. Star Clippers' ships are relaxed and outdoors, on the Greek, Turkish and Italian coasts.",
                       "Le Ponant, Ponant's own three-masted yacht, completes the group."]),
    "expedition": dict(page="luxury-expedition-cruises.html", name="Expedition", img="media/home/st-expedition.webp", hero="media/cruisehost/SF.jpg",
                       short="Antarctica, the Arctic and the Galápagos, with a suite to come back to.",
                       title="Luxury Expedition Cruises: Antarctica, Arctic, Galápagos", h1="Expedition cruises",
                       copy=["The far places, without giving up the good dinner. Silversea keeps an expedition fleet for the polar regions and the Galápagos, with a butler for every suite.",
                             "Scenic Eclipse sails to Antarctica and the Arctic as an ocean yacht. There are two of them, Eclipse I and Eclipse II."]),
    "river": dict(page="luxury-river-cruises.html", name="River", img="media/home/st-river.webp", hero="media/home/budapest.webp",
                  short="The middle of the city, a few steps from your suite.",
                  title="Luxury River Cruises", h1="River cruises",
                  copy=["Scenic's river ships sail the Danube, Rhine, Moselle, Seine, Rhône and Douro in Europe, and the Mekong in Asia. Drinks, excursions and a butler for every suite are in the fare.",
                        "You walk off the ship into the old town, and the ship is never far from the café you chose."]),
}
SAIL = {"Sea Cloud II", "Sea Cloud Spirit", "Royal Clipper", "Star Clipper", "Star Flyer", "Le Ponant"}
EXPEDITION = {"Silver Cloud Expedition", "Silver Endeavour", "Silver Origin", "Silver Wind", "Seabourn Pursuit"}
YACHT_LINES = {"seadream", "variety-cruises", "ponant", "scenic"}


def style_of(s) -> str:
    """The one style a sailing belongs to. Small ships in polar waters count as expedition."""
    if s.get("kind") == "RIVER":
        return "river"
    ship = s["ships"][0]
    if ship in SAIL:
        return "sail"
    if ship in EXPEDITION or (s["lineKey"] in YACHT_LINES and "polar" in s["areas"]):
        return "expedition"
    return "yacht" if s["lineKey"] in YACHT_LINES else "suite"


def voyages(J, sailings, n: int, slots=None) -> list[tuple]:
    """Voyages worth opening: departing in 2 to 16 months, 7 to 18 nights, the most ports first,
    never the same line-and-region twice. `slots` = [(label, test)] picks one for each; a test may be
    a list, tried in order."""
    lo, hi = (date.today() + timedelta(days=60)).isoformat(), (date.today() + timedelta(days=490)).isoformat()
    # A fare far above what the same ship usually costs is an event sailing or a slip in the source:
    # it stays on its own page, but it is not one to put forward.
    usual: dict[str, list] = {}
    for s in sailings:
        if s["priceFrom"]:
            usual.setdefault(s["ships"][0], []).append(s["priceFrom"] / s["nights"])
    usual_ = {k: sorted(v)[len(v) // 2] for k, v in usual.items()}
    pool = []
    for s in sailings:
        if s["priceFrom"] and s["priceFrom"] / s["nights"] > 2 * usual_[s["ships"][0]]:
            continue
        ds = [d for d in s["departures"] if d.get("priceFrom") and not d.get("soldOut") and lo <= d["date"] <= hi]
        if ds and 7 <= s["nights"] <= 18:
            ports = len({p for p in map(J.pretty_port, s["route"]) if p != "At sea"})
            pool.append((-ports, ds[0]["date"], s["id"], ds[0]["priceFrom"], s))
    pool.sort(key=lambda t: t[:3])
    out, seen = [], set()
    if slots:
        for label, ok in slots:
            tests = ok if isinstance(ok, list) else [ok]   # first choice, then the wider one
            hit = next((t for f in tests for t in pool if t[2] not in seen and f(t[4])), None)
            if hit:
                seen.add(hit[2])
                out.append((label, hit[3], hit[1], hit[4]))
        return out
    lines = Counter()
    for cap in (1, 3, 99):   # spread over the lines and regions first, then fill up
        for t in pool:
            key = (t[4]["lineKey"], t[4]["region"])
            if len(out) == n:
                return out
            if t[2] in seen or key in seen or (lines[t[4]["lineKey"]] >= cap and cap < 99):
                continue
            seen |= {t[2], key}
            lines[t[4]["lineKey"]] += 1
            out.append((t[4]["region"], t[3], t[1], t[4]))
    return out


def request(J, where: str = "", kicker: str = "Plan a voyage", head: str = "Tell us how you like to travel") -> str:
    return f'''<section class="section" id="request"><div class="wrap request">
  <div><span class="kicker">{kicker}</span><h2>{head}</h2><p class="lede">Within one working day a named planner writes back with two or three voyages chosen for you, the suites still free on each, and the full price. Nothing to pay until you say yes.</p></div>
  <form class="form" action="api/enquiry.php" method="post" data-enquiry>
    <input type="hidden" name="where" value="{J.esc(where)}">
    <label>Name <input type="text" name="name" autocomplete="name" required></label>
    <label>Email <input type="email" name="email" autocomplete="email" required></label>
    <label>Travellers <select name="pax"><option>2</option><option>1</option><option>3</option><option>4</option><option>5+</option></select></label>
    <label>Phone or WhatsApp (optional) <input type="tel" name="phone" autocomplete="tel"></label>
    <label class="full">Roughly when <input type="text" name="when" placeholder="e.g. two weeks in September 2027"></label>
    <label class="full">What would make it perfect <textarea name="notes" placeholder="The occasion, the suite you have in mind, a place you have always wanted to see"></textarea></label>
    {J.HONEYPOT}
    <button class="btn solid full" type="submit">Send request</button>
    <p class="note" role="status" aria-live="polite">No payment now. We check the suite and the final fare with the line before you commit.</p>
  </form>
</div></section>'''


def build(J, sailings, page, card) -> dict[str, str]:
    out = {}
    for key, st in STYLES.items():
        ss = [s for s in sailings if style_of(s) == key]
        if not ss:
            raise SystemExit(f"style page '{key}' has no sailings: check style_of() against the inventory")
        lines = Counter((s["lineKey"], s["line"]) for s in ss)
        areas = [(k, sum(k in s["areas"] for s in ss)) for k in J.AREAS]
        years = sorted({d["date"][:4] for s in ss for d in s["departures"]})
        span = f"{years[0]}–{years[-1]}" if years[0] != years[-1] else years[0]
        others = "".join(f'<li><a href="{o["page"]}">{o["name"]}</a></li>' for k, o in STYLES.items() if k != key)
        body = f'''<section class="page-hero"><img src="{st["hero"]}" alt="" loading="eager">
  <div class="wrap"><span class="kicker">Ways to travel</span><h1>{st["h1"]}</h1><p>{st["short"]}</p></div></section>
<section class="section light"><div class="wrap">
  <div class="styletop"><div><p class="lede">{st["copy"][0]}</p><p class="lede">{st["copy"][1]}</p>
    <p style="margin-top:28px"><a class="btn solid" href="journeys.html#all.any.any.t-{key}">See all {len(ss)} voyages</a></p></div>
    <div><h2 class="h-sub">The lines</h2><ul class="toproutes">{"".join(f'<li><a href="journeys.html#all.any.{k}.t-{key}">{J.esc(n)}</a><span>{c} voyages</span></li>' for (k, n), c in lines.most_common())}</ul></div></div>
  <div class="head" style="margin-top:72px"><h2>Voyages to look at first</h2><p>The routes with the most ports, across lines and regions. Fares are per person, two sharing.</p></div>
  <div class="jgrid2">{"".join(card(J, *v) for v in voyages(J, ss, 9))}</div>
  <div class="styletop" style="margin-top:72px"><div><h2 class="h-sub">Where they sail</h2><ul class="toproutes">{"".join(f'<li><a href="journeys.html#{k}.any.any.t-{key}">{J.esc(J.AREAS[k])}</a><span>{c} voyages</span></li>' for k, c in areas if c)}</ul></div>
    <div><h2 class="h-sub">Other ways to travel</h2><ul class="toproutes">{others}</ul></div></div>
</div></section>
{request(J, st["name"], head="Tell us what you have in mind")}
'''
        names = J.and_list([n for (_, n), _ in lines.most_common(4)])
        out[st["page"]] = page(slug=st["page"], title=f'{st["title"]} {span} · Cruise24' if len(st["title"]) < 40 else f'{st["title"]} · Cruise24',
                               desc=f'{st["short"]} {len(ss)} voyages with {names}, with dates, routes and fares, and one planner for the whole journey.', body=body)
    return out
