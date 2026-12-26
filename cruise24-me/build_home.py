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
from datetime import date, timedelta

# Region tiles: photo (media/home/<key>.webp) and the short name a tile has room for.
TILES = [("greece", "Greek islands"), ("turkiye", "Türkiye"), ("italy", "Italy, Sicily, Malta"), ("adriatic", "Croatia, Adriatic"),
         ("rivers", "River cruises"), ("western-med", "Western Mediterranean"), ("northern-europe", "Fjords and the north"),
         ("americas", "Caribbean, Americas"), ("asia-pacific", "Asia and the Pacific"), ("tahiti", "Tahiti, Polynesia"), ("seychelles", "Seychelles")]
# What each line is, in one phrase that lines.html also uses.
LINE_NOTE = {"explora-journeys": "All-suite ocean ships", "silversea": "All-suite, a butler for every suite", "scenic": "River ships and two ocean yachts",
             "variety-cruises": "Yachts of 50 to 72 guests", "seabourn": "Small all-suite ships", "regent-seven-seas": "All-suite, excursions in the fare",
             "ponant": "French small ships and expeditions", "seadream": "Two 112-guest yachts", "sea-cloud": "Tall ships under real sail",
             "star-clippers": "Four-masted clipper ships"}


def _deals(J, sailings) -> list[tuple]:
    """The lowest fare per night in six parts of the world, one line at most once where possible."""
    lo, hi = (date.today() + timedelta(days=30)).isoformat(), (date.today() + timedelta(days=335)).isoformat()
    slots = [("Greece and Türkiye", lambda s: s["focus"] and "IT" not in s["focus"][:1] and s["kind"] != "RIVER"),
             ("European rivers", lambda s: s["kind"] == "RIVER" and "northern-europe" not in s["areas"] and set(s["countries"]) & J.SCHENGEN),
             ("No Schengen port", lambda s: J.visa_group(s) == "n"),
             ("Italy and the Adriatic", lambda s: s["kind"] != "RIVER" and {"italy", "adriatic"} & set(s["areas"])),
             ("Caribbean and Americas", lambda s: "americas" in s["areas"] and s["kind"] != "RIVER"),
             ("Fjords and the north", lambda s: "northern-europe" in s["areas"] and s["kind"] != "RIVER")]
    out, lines, seen = [], Counter(), set()
    for label, ok in slots:
        pool = [(d["priceFrom"] / s["nights"], d["date"], s["id"], d["priceFrom"], s) for s in sailings if ok(s) and 5 <= s["nights"] <= 16 and s["id"] not in seen
                for d in s["departures"] if d.get("priceFrom") and not d.get("soldOut") and lo <= d["date"] <= hi]
        if not pool:
            continue
        best = min(pool, key=lambda t: (lines[t[4]["lineKey"]] >= 2, t[:3]))
        lines[best[4]["lineKey"]] += 1
        seen.add(best[2])
        out.append((label, best[3], best[1], best[4]))
    return out


def _deal_card(J, label, fare, day, s) -> str:
    vg = J.visa_group(s)
    ship = " or ".join(s["ships"])
    who = ship if ship.lower().startswith(s["line"].lower().split()[0]) else f"{s['line']} · {ship}"
    ports = list(dict.fromkeys(p for p in (J.pretty_port(x) for x in s["route"]) if p != "At sea"))
    return (f'<article class="jcard2" data-dates="{day}"><a class="jc-link" href="{J.esc(s["url"])}">'
            + (f'<img src="{J.esc(s["image"])}" alt="" loading="lazy">' if s.get("image") else '<div class="noimg"></div>') +
            f'<div class="jc-body"><small>{J.esc(label)}</small><h3>{J.esc(s["title"])}</h3>'
            f'<p class="jc-route">{J.esc(who)}<br>{J.esc(" · ".join(ports))}</p>'
            f'<div class="jc-chips">' + (f'<span class="chip v-{vg}">{J.VISA_CHIP[vg]}</span>' if vg in J.VISA_CHIP else "") + "</div>"
            f'<div class="jc-foot"><span>{s["nights"]} nights<br><em>{date.fromisoformat(day).strftime("%-d %b %Y")}</em></span>'
            f'<span class="jc-price">from <b class="eur" data-eur="{fare}">{J.euro(fare)}</b><em>{J.euro(round(fare / s["nights"]))} a night</em></span></div></div></a>{J.save_button(s)}</article>')


def home(J, html_: str, sailings) -> str:
    months = sorted({mo for s in sailings for mo in s["months"]})
    n = len(sailings)
    lines = Counter(s["lineKey"] for s in sailings)
    names = {s["lineKey"]: s["line"] for s in sailings}
    group = Counter(J.visa_group(s) for s in sailings)
    no_sch = group["n"] + group["u"] + group["v"]
    us = group["u"] + group["su"]
    low = lambda ss: min((s["priceFrom"] for s in ss if s["priceFrom"]), default=None)
    deps = sum(len([d for d in s["departures"] if not d.get("soldOut")]) for s in sailings)
    countries = len({c for s in sailings for c in s["countries"]})

    where = '<option value="">Anywhere</option>' + "".join(f'<option value="{k}">{J.esc(v)}</option>' for k, v in J.AREAS.items() if any(k in s["areas"] for s in sailings))
    when = '<option value="">Any time</option>' + "".join(f'<option value="{mo}">{J.month_label(mo)}</option>' for mo in months)

    tiles = []
    for key, label in TILES:
        ss = [s for s in sailings if key in s["areas"]]
        if ss:
            tiles.append(f'<a class="tile" href="journeys.html#{key}.any"><img src="media/home/{key}.webp" alt="" width="760" height="570" loading="lazy">'
                         f'<span class="tile-t"><b>{J.esc(label)}</b><small>{len(ss)} sailings' + (f" · from {J.euro(low(ss))}" if low(ss) else "") + "</small></span></a>")
    rest = [(k, sum(k in s["areas"] for s in sailings)) for k in ("polar", "atlantic", "africa-arabia")]
    tiles.append('<div class="tile plain"><span class="tile-t"><b>Further out</b><small>' +
                 "<br>".join(f'<a href="journeys.html#{k}.any">{J.esc(J.AREAS[k])} ({c})</a>' for k, c in rest if c) + "</small></span></div>")

    by_route: dict[tuple, list] = {}
    for s in sailings:
        if s["id"] in J.ROUTE_LINKS:
            by_route.setdefault(J.ROUTE_LINKS[s["id"]][:2], []).append(s)
    top = sorted(by_route.items(), key=lambda kv: (-sum(len(s["departures"]) for s in kv[1]), kv[0]))[:10]
    routes = "".join(f'<li><a href="{J.esc(u)}">{J.esc(name)}</a><span>{sum(len(s["departures"]) for s in ss)} departures' +
                     (f", from {J.euro(low(ss))}" if low(ss) else "") + "</span></li>" for (u, name), ss in top)

    line_li = "".join(f'<li><a href="journeys.html#all.any.{k}"><b>{J.esc(names[k])}</b><small>{J.esc(LINE_NOTE.get(k, ""))}</small><span>{c} sailings</span></a></li>'
                      for k, c in lines.most_common())

    gen = {
        "stats": f"<div><b>{n:,}</b><span>sailings to book</span></div><div><b>{deps:,}</b><span>departures with a fare</span></div>"
                 f"<div><b>{len(lines)}</b><span>small-ship and luxury lines</span></div><div><b>{countries}</b><span>countries, each with its entry rule</span></div>",
        "deals": "".join(_deal_card(J, *d) for d in _deals(J, sailings)),
        "visa": f'''<a class="vcard" href="journeys.html#all.any.any.v-o"><span class="chip v-o">{J.VISA_CHIP["o"]}</span><b>{group["o"]:,}</b><h3>You have a Schengen visa</h3><p>Every port on these routes is in the Schengen area: the rivers, Italy, Spain, France, the Greek islands. We check with you what your visa has to allow.</p></a>
<a class="vcard" href="journeys.html#all.any.any.v-n"><span class="chip v-n">{J.VISA_CHIP["n"]}</span><b>{no_sch:,}</b><h3>You would rather not apply for one</h3><p>No port in the Schengen area. The countries on the route keep their own entry rules, and every sailing page lists them.</p></a>
<a class="vcard" href="journeys.html#all.any.any.v-u"><span class="chip v-u">{J.VISA_CHIP["u"]}</span><b>{us:,}</b><h3>You can enter the United States</h3><p>Alaska, Hawaii, New England and much of the Caribbean start or call at a US port: a US visa, or an ESTA if your passport is in the Visa Waiver Program.</p></a>''',
        "seychelles": (f'Sailings that stay in the <a href="journeys.html#seychelles.any">Seychelles</a> need no visa from any passport, only the online travel authorisation every visitor fills in.' if group["v"] else ""),
        "ocean": f'{lines["explora-journeys"]} sailings from {J.euro(low([s for s in sailings if s["lineKey"] == "explora-journeys"]))}' if lines["explora-journeys"] else "On request",
        "river": f'{sum(s["kind"] == "RIVER" for s in sailings)} river sailings from {J.euro(low([s for s in sailings if s["kind"] == "RIVER"]))}',
        "tiles": "".join(tiles),
        "routes": routes,
        "lines": line_li,
        "nlines": str(len(lines)),
        "n": f"{n:,}",
    }
    for key, val in gen.items():
        html_, hits = re.subn(rf"(<!--gen:{key}-->).*?(<!--/gen:{key}-->)", lambda m: m.group(1) + val + m.group(2), html_, flags=re.S)
        if not hits:
            raise SystemExit(f"index.html has no place for the live part '{key}'")
    for name, opts in (("hs-where", where), ("hs-when", when)):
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
  <div><span class="kicker">Ask about all of them</span><h2>Which one is right for you?</h2><p class="lede">We check every sailing on the list for a free cabin, the final fare and the entry rules for your passport, and write back within one working day.</p></div>
  <form class="form" action="api/enquiry.php" method="post" data-enquiry>
    <label>Name <input type="text" name="name" autocomplete="name" required></label>
    <label>Email <input type="email" name="email" autocomplete="email" required></label>
    <label>Travellers <select name="pax"><option>2</option><option>1</option><option>3</option><option>4</option><option>5+</option></select></label>
    <label>Phone or WhatsApp (optional) <input type="tel" name="phone" autocomplete="tel"></label>
    <label class="full">Passports, and any visa or residence permit you hold (optional) <input type="text" name="passport" placeholder="e.g. Indian passport, UAE resident, no Schengen visa yet"></label>
    <label class="full">Your list and anything we should know <textarea name="notes" id="sl-notes" rows="6"></textarea></label>
    {J.HONEYPOT}
    <button class="btn solid full" type="submit">Send request</button>
    <p class="note" role="status" aria-live="polite">No payment now. We check capacity and the final fare with the line before you commit.</p>
  </form>
</div></section>
{J.countries_json(sailings)}
'''
    out = page(slug="shortlist.html", title="Your shortlist · Cruise24", desc="The sailings you saved, side by side: ship, dates, fare, ports and visa rules.", body=body)
    return out.replace('<meta name="viewport"', '<meta name="robots" content="noindex">\n<meta name="viewport"', 1).replace('<body data-page="journeys">', '<body data-page="shortlist">').replace('assets/journeys.js', 'assets/shortlist.js')
