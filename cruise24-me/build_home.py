"""
build_home.py — the parts of the home page that come from the live inventory, and the shortlist page.

Architecture credit: Albaloo Studio — albaloostudio.com

index.html is written by hand; between <!--gen:NAME--> and <!--/gen:NAME--> this file puts counts,
fares and links read from the same records as the sailing pages, on every build. So the home page
can never promise a line, a region or a fare that is not on the site. Every number links to the
sailings it counts.
"""
from __future__ import annotations
import re
from collections import Counter
from datetime import date
from build_styles import STYLES, request, style_of, voyages

# Region tiles: photo (media/home/<key>.webp) and the short name a tile has room for.
TILES = [("greece", "Greek islands"), ("turkiye", "Türkiye"), ("italy", "Italy, Sicily, Malta"), ("adriatic", "Croatia, Adriatic"),
         ("rivers", "River cruises"), ("western-med", "Western Mediterranean"), ("northern-europe", "Fjords and the north"),
         ("americas", "Caribbean, Americas"), ("asia-pacific", "Asia and the Pacific"), ("tahiti", "Tahiti, Polynesia"), ("seychelles", "Seychelles")]
# What each line is, in one phrase that lines.html also uses.
LINE_NOTE = {"explora-journeys": "All-suite ocean ships", "silversea": "All-suite, a butler for every suite", "scenic": "River ships and two ocean yachts",
             "variety-cruises": "Yachts of 50 to 72 guests", "seabourn": "Small all-suite ships", "regent-seven-seas": "All-suite, excursions in the fare",
             "ponant": "French small ships and expeditions", "seadream": "Two 112-guest yachts", "sea-cloud": "Tall ships under real sail",
             "star-clippers": "Four-masted clipper ships"}


def voyage_card(J, label, fare, day, s) -> str:
    ship = " or ".join(s["ships"])
    who = ship if ship.lower().startswith(s["line"].lower().split()[0]) else f"{s['line']} · {ship}"
    ports = list(dict.fromkeys(p for p in (J.pretty_port(x) for x in s["route"]) if p != "At sea"))
    return (f'<article class="jcard2" data-dates="{day}"><a class="jc-link" href="{J.esc(s["url"])}">'
            + (f'<img src="{J.esc(s["image"])}" alt="" loading="lazy">' if s.get("image") else '<div class="noimg"></div>') +
            f'<div class="jc-body"><small>{J.esc(label)}</small><h3>{J.esc(s["title"])}</h3>'
            f'<p class="jc-route">{J.esc(who)}<br>{J.esc(" · ".join(ports))}</p>'
            f'<div class="jc-chips">' + f'<span class="chip">{STYLES[style_of(s)]["name"]}</span></div>'
            f'<div class="jc-foot"><span>{s["nights"]} nights<br><em>{date.fromisoformat(day).strftime("%-d %b %Y")}</em></span>'
            f'<span class="jc-price">from <b class="eur" data-eur="{fare}">{J.euro(fare)}</b><em>per person</em></span></div></div></a>{J.save_button(s)}</article>')


def home(J, html_: str, sailings) -> str:
    months = sorted({mo for s in sailings for mo in s["months"]})
    n = len(sailings)
    lines = Counter(s["lineKey"] for s in sailings)
    names = {s["lineKey"]: s["line"] for s in sailings}
    style = Counter(style_of(s) for s in sailings)
    ships = len({x for s in sailings for x in s["ships"]})
    countries = len({c for s in sailings for c in s["countries"]})

    where = '<option value="">Anywhere</option>' + "".join(f'<option value="{k}">{J.esc(v)}</option>' for k, v in J.AREAS.items() if any(k in s["areas"] for s in sailings))
    when = '<option value="">Any time</option>' + "".join(f'<option value="{mo}">{J.month_label(mo)}</option>' for mo in months)

    styles = '<option value="">Any style</option>' + "".join(f'<option value="{k}">{st["name"]}</option>' for k, st in STYLES.items())

    tiles = []
    for key, label in TILES:
        ss = [s for s in sailings if key in s["areas"]]
        if ss:
            tiles.append(f'<a class="tile" href="journeys.html#{key}.any"><img src="media/home/{key}.webp" alt="" width="760" height="570" loading="lazy">'
                         f'<span class="tile-t"><b>{J.esc(label)}</b><small>{len(ss)} voyages</small></span></a>')
    rest = [(k, sum(k in s["areas"] for s in sailings)) for k in ("polar", "atlantic", "africa-arabia")]
    tiles.append('<div class="tile plain"><span class="tile-t"><b>Further out</b><small>' +
                 "<br>".join(f'<a href="journeys.html#{k}.any">{J.esc(J.AREAS[k])} ({c})</a>' for k, c in rest if c) + "</small></span></div>")

    by_route: dict[tuple, list] = {}
    for s in sailings:
        if s["id"] in J.ROUTE_LINKS:
            by_route.setdefault(J.ROUTE_LINKS[s["id"]][:2], []).append(s)
    top = sorted(by_route.items(), key=lambda kv: (-sum(len(s["departures"]) for s in kv[1]), kv[0]))[:10]
    routes = "".join(f'<li><a href="{J.esc(u)}">{J.esc(name)}</a><span>{sum(len(s["departures"]) for s in ss)} departures</span></li>' for (u, name), ss in top)

    line_li = "".join(f'<li><a href="journeys.html#all.any.{k}"><b>{J.esc(names[k])}</b><small>{J.esc(LINE_NOTE.get(k, ""))}</small><span>{c} voyages</span></a></li>'
                      for k, c in lines.most_common())

    gen = {
        "stats": f"<div><b>{len(lines)}</b><span>luxury and small-ship lines</span></div><div><b>{ships}</b><span>ships, from tall ships to all-suite</span></div>"
                 f"<div><b>{n:,}</b><span>voyages to choose from</span></div><div><b>{countries}</b><span>countries on their routes</span></div>",
        "styles": "".join(f'<a class="tile tall" href="{st["page"]}"><img src="{st["img"]}" alt="" width="700" height="875" loading="lazy"><span class="tile-t"><b>{st["name"]}</b><small>{st["short"]}</small></span></a>'
                          for st in STYLES.values()),
        "voyages": "".join(voyage_card(J, *v) for v in voyages(J, sailings, 6, [
            ("Greek islands", [lambda s: s["lineKey"] == "seadream" and "Athens" in s["route"][0] and set(s["countries"]) <= {"GR", "TR"}, lambda s: s["lineKey"] == "seadream" and "greece" in s["areas"]]),
            ("Italy", [lambda s: s["lineKey"] == "explora-journeys" and set(s["countries"]) <= {"IT", "FR", "MT", "MC"} and "IT" in s["countries"], lambda s: s["lineKey"] == "explora-journeys" and "italy" in s["areas"]]),
            ("Antarctica", lambda s: style_of(s) == "expedition" and s["region"] == "Antarctica"),
            ("Japan and the Far East", lambda s: s["lineKey"] == "silversea" and s["region"] == "Far East"),
            ("Under sail", lambda s: style_of(s) == "sail" and s["lineKey"] == "sea-cloud"),
            ("The Danube", lambda s: s["region"] == "River - Danube")])),
        "request": request(J),
        "tiles": "".join(tiles),
        "routes": routes,
        "lines": line_li,
        "nlines": str(len(lines)),
    }
    for key, val in gen.items():
        html_, hits = re.subn(rf"(<!--gen:{key}-->).*?(<!--/gen:{key}-->)", lambda m: m.group(1) + val + m.group(2), html_, flags=re.S)
        if not hits:
            raise SystemExit(f"index.html has no place for the live part '{key}'")
    for name, opts in (("hs-where", where), ("hs-when", when), ("hs-style", styles)):
        html_, hits = re.subn(rf'(<select name="[a-z]+" id="{name}">).*?(</select>)', lambda m: m.group(1) + opts + m.group(2), html_, flags=re.S)
        if hits != 1:
            raise SystemExit(f"home search menu {name} not found in index.html")
    return html_


def shortlist(J, sailings, page) -> str:
    body = f'''<section class="page-hero" style="min-height:auto;padding-bottom:40px">
  <div class="wrap"><span class="kicker">Your shortlist</span><h1>Side by side</h1>
  <p>The sailings you saved, on this device only. Compare them, send the list to whoever is travelling with you, or ask us about all of them at once.</p></div>
</section>
<section class="section light" style="padding-top:36px"><div class="wrap">
  <div class="sl-acts" id="sl-acts" hidden><a class="btn" id="sl-wa" href="https://wa.me/" target="_blank" rel="noopener">Send by WhatsApp</a><button class="btn" id="sl-copy" type="button">Copy link</button><button class="linkbtn" id="sl-clear" type="button">Empty the list</button></div>
  <p class="fine" id="sl-shared" hidden>This is a list someone sent you. Nothing on it is saved on this device until you press a heart.</p>
  <div class="sl-scroll"><table class="sl" id="sl"></table></div>
  <div id="sl-empty"><p class="lede">Nothing saved yet.</p><p style="margin-top:14px">Press the heart on any sailing and it appears here.</p><p style="margin-top:24px"><a class="btn solid" href="journeys.html">Browse sailings</a></p></div>
  <noscript><p>The shortlist needs JavaScript. You can always <a href="contact.html">write to us</a> with the names of the sailings.</p></noscript>
</div></section>
<section class="section" id="ask" hidden><div class="wrap request">
  <div><span class="kicker">Ask about all of them</span><h2>Which one is right for you?</h2><p class="lede">We check every sailing on the list for free suites and cabins, what the fare includes and the final price, and write back within one working day.</p></div>
  <form class="form" action="api/enquiry.php" method="post" data-enquiry>
    <label>Name <input type="text" name="name" autocomplete="name" required></label>
    <label>Email <input type="email" name="email" autocomplete="email" required></label>
    <label>Travellers <select name="pax"><option>2</option><option>1</option><option>3</option><option>4</option><option>5+</option></select></label>
    <label>Phone or WhatsApp (optional) <input type="tel" name="phone" autocomplete="tel"></label>
    <label class="full">Your list and anything we should know <textarea name="notes" id="sl-notes" rows="6"></textarea></label>
    {J.HONEYPOT}
    <button class="btn solid full" type="submit">Send request</button>
    <p class="note" role="status" aria-live="polite">No payment now. We check capacity and the final fare with the line before you commit.</p>
  </form>
</div></section>
{J.countries_json(sailings)}
'''
    out = page(slug="shortlist.html", title="Your shortlist · Cruise24", desc="The sailings you saved, side by side: ship, dates, fare and ports.", body=body)
    return out.replace('<meta name="viewport"', '<meta name="robots" content="noindex">\n<meta name="viewport"', 1).replace('<body data-page="journeys">', '<body data-page="shortlist">').replace('assets/journeys.js', 'assets/shortlist.js')
