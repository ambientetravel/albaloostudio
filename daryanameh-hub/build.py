#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""دریانامه — static generator for the Farsi cruise hub + PWA.

Owner: Alireza Mozaffari · Ambiente Turizm, Kuşadası
Architecture credit: Albaloo Studio — albaloostudio.com

    python3 build.py            # content/ + templates/ + static/  ->  public/
    python3 build.py --check    # house rules: «خلیج فارس», no "visa-free" on easy-visa ports

HOW CONTENT GETS IN
───────────────────
Every collection is one JSON file in content/ (ports.json, ships.json, ...). Add an
object to the list, rebuild, deploy. collections.json names the collection, its
Farsi title and which `facts` keys appear in the fact table. Articles are Markdown
files in content/articles/ with a small front-matter block. Photographs are listed in
photos.json with their photographer and licence. The magazine carries no prices and no
sailings: the offers page went on 26 Dec 2026, because it made a magazine look like a shop.

NOTHING IS INVENTED
───────────────────
No rate, date or inclusion appears unless it is in content/ with its source.
Visa levels come from cruise24-ir/_visa.py, the one classifier all properties share.
"""
from __future__ import annotations
import hashlib
import locator
import argparse, datetime, html, json, re, shutil, sys
from email.utils import format_datetime
from pathlib import Path
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup, escape

HERE = Path(__file__).resolve().parent
CONTENT, TEMPLATES, STATIC, PUBLIC = HERE/"content", HERE/"templates", HERE/"static", HERE/"public"
sys.path.insert(0, str(HERE.parent/"cruise24-ir"))
import _visa  # noqa: E402  (shared visa classifier — the single source of truth)
import jalali  # noqa: E402  (Jalali dates; readers live on two calendars)

FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
FACT_LABELS = {
    "country": "کشور", "terminal": "ترمینال", "walkable": "پیاده تا شهر", "visa": "ویزا برای گذرنامهٔ ایرانی",
    "distance_city": "فاصله تا شهر", "unesco_nearby": "میراث جهانی نزدیک", "line": "خط کروز", "year": "سال ساخت",
    "gt": "تناژ ناخالص", "length_m": "طول (متر)", "guests": "مسافر", "cabins": "کابین", "class": "کلاس",
    "river": "رودخانه", "hq": "دفتر مرکزی", "founded": "تأسیس", "fleet_size": "ناوگان", "style": "سبک",
    "iranian_passport": "گذرنامهٔ ایرانی", "length_km": "طول (کیلومتر)", "countries": "کشورها", "season": "فصل",
    "classic_route": "مسیر کلاسیک", "dock": "اسکله", "port": "بندر", "duration": "مدت", "type": "نوع",
    "distance": "فاصله", "inscribed": "سال ثبت", "nearest_port": "نزدیک‌ترین بندر", "chain": "زنجیره",
    "city": "شهر", "near_port": "تا بندر", "opened": "افتتاح", "era": "دوره", "status": "وضعیت",
    # the atlas of waters
    "kind": "گونه", "area": "مساحت", "length": "درازا", "share": "سهم از آب‌های زمین", "max_depth": "بیشترین ژرفا",
    "deepest": "ژرف‌ترین نقطه", "width": "پهنا", "salinity": "شوری", "discharge": "آبدهی", "basin": "حوضه",
    "source_river": "سرچشمه", "mouth": "دهانه", "ice": "یخ", "coldest": "سردترین دمای ثبت‌شده", "treaty": "پیمان",
    "borders": "کشورهای کرانه",
}
VISA_LABEL = {"schengen": "شینگن", "hard": "ویزای دشوار (آمریکا/بریتانیا/کانادا)", "easy": "ویزای آسان",
              "free": "بدون ویزا", "unknown": "نیازمند بررسی"}

# The visa page, by country. The lists themselves are the shared ones (../cruise24-ir/_visa.py);
# this only says which country each port is in and which spellings are the same port, so a port
# added there and not here still shows, under «دیگر», and the build says so.
PORT_COUNTRY = {
    "schengen": {
        "یونان": "پیره‌آس (آتن)|سانتورینی|میکونوس|کورفو|رودس|هراکلیون|کاتاکولون|کفالونیا|زاکینتوس|پاتموس|ولوس|تسالونیکی",
        "ایتالیا": "چیویتاوکیا (رم)|ناپل|جنوا|لیورنو|پالرمو|مسینا|باری|ونیز|تریسته|لا اسپتزیا|کالیاری|سالرنو|کاتانیا|آنکونا|ساوونا|سیراکوز",
        "اسپانیا": "بارسلون|والنسیا|پالما د مایورکا|ایبیتزا|تاراگونا|مالاگا|کادیز|آلیکانته|لاس پالماس|سانتا کروز د تنریفه|بیلبائو|ویگو|لا کرونیا",
        "فرانسه": "مارسی|کن|نیس|تولون|اجاکسیو|بستیا|لو هاور|شربور",
        "نروژ": "اسلو|برگن|گایرانگر|استاوانگر|تروسو|هونینگسواگ|فلام",
        "پرتغال": "لیسبون|پورتو|فونشال", "آلمان": "هامبورگ|کیل|وارنمونده", "هلند": "روتردام|آمستردام",
        "کرواسی": "دوبروونیک", "اسلوونی": "کوپر", "مالت": "والتا", "دانمارک": "کپنهاگ", "سوئد": "استکهلم", "فنلاند": "هلسینکی", "استونی": "تالین", "لتونی": "ریگا"},
    "hard": {
        "آمریکا": "میامی|پورت کاناورال|فورت لادردیل|نیویورک|گالوستون|تامپا|سیاتل|نیواورلئان|سن دیگو|لس آنجلس|هونولولو|بوستون|سن خوان|شارلوت آمالی (سنت توماس)|کی وست|بالتیمور",
        "بریتانیا": "ساوتهمپتون|دوور|لندن|لیورپول|گلاسگو|بلفاست|گرینوک", "کانادا": "ونکوور|مونترال|کبک|هالیفاکس|ویکتوریا"},
    "easy": {"امارات": "دبی|ابوظبی|شارجه|راس الخیمه", "عمان": "مسقط|صلاله", "عربستان": "جده|ینبع|الدمام", "قطر": "دوحه", "بحرین": "منامه", "کویت": "کویت"},
    "free": {"سیشل": "ماهه|ویکتوریا (سیشل)|پرالین", "ترکیه": "استانبول|کوش‌آداسی|ازمیر|بدروم|مارماریس|آنتالیا|چشمه|دیکیلی|سینوپ|ترابزون", "مصر": "اسکندریه|پورت سعید|سفاگا|شرم الشیخ|العین السخنه"},
}
SAME_PORT = {"کوش اداسی": "کوش‌آداسی", "بارسلونا": "بارسلون", "چیویتاوکیا": "چیویتاوکیا (رم)", "پیره‌آس": "پیره‌آس (آتن)", "آتن": "پیره‌آس (آتن)",
             "تنریفه": "سانتا کروز د تنریفه", "بحرین": "منامه"}
NOT_A_PORT = {"لیوبلیانا"}  # in the shared list, but inland
SHOW_AS = {"ویکتوریا": "ویکتوریا (بریتیش کلمبیا)", "ویکتوریا (سیشل)": "ویکتوریا"}

def visa_countries(level: str, shared: set) -> list[dict]:
    have = {SAME_PORT.get(p, p) for p in shared} - NOT_A_PORT
    out = []
    for country, names in PORT_COUNTRY[level].items():
        ports = [n for n in names.split("|") if n in have]
        have -= set(ports)
        spell = [k for k, v in SAME_PORT.items() if v in ports]
        if ports: out.append({"country": country, "ports": [SHOW_AS.get(x, x) for x in ports], "text": " ".join([country, *ports, *spell])})
    if have:
        print(f"  /visa/: no country yet in PORT_COUNTRY[{level!r}] for: " + "، ".join(sorted(have)))
        out.append({"country": "دیگر", "ports": sorted(have), "text": " ".join(sorted(have))})
    return out

# The homepage voyage: one example route, told stop by stop, to show the rule that
# matters most — a sailing from Istanbul becomes a Schengen trip the moment it
# calls at a Greek port. Levels are computed by the shared classifier on the route
# so far, never typed in. x/y are the ports' real lon/lat projected onto the SVG.
VOYAGE = ["istanbul-galataport", "kusadasi", "rhodes", "santorini", "piraeus"]
VOYAGE_LONLAT = {"istanbul-galataport": (28.98, 41.03), "kusadasi": (27.26, 37.86), "rhodes": (28.23, 36.44),
                 "santorini": (25.43, 36.39), "piraeus": (23.64, 37.94)}

def port_name(it: dict) -> str:
    return it["title"].split(" ·")[0].split(" (")[0]

def build_voyage(ports: list[dict]) -> dict:
    by = {p["slug"]: p for p in ports}
    stops, names = [], []
    for slug in VOYAGE:
        it = by[slug]; names.append(port_name(it) if slug != "piraeus" else it["title"])
        lon, lat = VOYAGE_LONLAT[slug]
        lvl = _visa.classify(list(names))["level"]
        stops.append({"slug": slug, "title": it["title"], "short": port_name(it), "kicker": it.get("kicker", ""), "summary": it["summary"],
                      "port_visa": it["facts"].get("visa", ""), "level": lvl, "label": VISA_LABEL.get(lvl, "نیازمند بررسی"),
                      "x": round((lon - 22.6) * 52, 1), "y": round((41.7 - lat) * 78, 1)})
    segs = []
    for a, b in zip(stops, stops[1:]):
        # a gentle arc between stops, bowed to the sailing side, so the line reads as a course
        mx, my = (a["x"] + b["x"]) / 2, (a["y"] + b["y"]) / 2
        dx, dy = b["x"] - a["x"], b["y"] - a["y"]
        cx, cy = round(mx - dy * .18, 1), round(my + dx * .18, 1)
        segs.append({"d": f"M{a['x']} {a['y']} Q{cx} {cy} {b['x']} {b['y']}", "level": b["level"]})
    return {"stops": stops, "segs": segs}

# ── The magazine ────────────────────────────────────────────────────────────
# Daryanameh is edited as a magazine, not browsed as a catalogue. Every page is a
# story in one of four departments; the collections (ports, ships, …) are the guide
# desk behind them. Department words live in site.json; which collection feeds which
# department is structure, and lives here.
DEPT_OF_COLLECTION = {
    "atlas": "waters",
    "ports": "destinations", "river-ports": "destinations", "unesco": "destinations",
    "landmarks": "destinations", "excursions": "destinations", "hotels": "destinations",
    "rivers": "journeys", "gatherings": "journeys",
    "ships": "vessels", "river-ships": "vessels", "lines": "vessels",
}
# Articles belong to editorial sections (روایت، گزارش، یادداشت …), set by `section:` in
# their front matter; older pieces without it are placed by their kicker.
SECTION_OF_KICKER = {"سرمقاله": "notes", "مدرسهٔ کروز": "school"}
BYLINE = "تحریریهٔ دریانامه"
WORDS_PER_MINUTE = 180  # Persian prose, read on a phone

def read_minutes(text: str) -> int:
    """0 means «say nothing»: «۱ دقیقه خواندن» under every headline only advertised how short the pieces are."""
    n = round(len(re.findall(r"\S+", re.sub(r"<[^>]+>", " ", text or ""))) / WORDS_PER_MINUTE)
    return n if n >= 3 else 0

def entry_href(coll: str, it: dict) -> str:
    """An entry with something to read has a page. One with only facts is a row in its list:
    61 of 122 pages were a headline, a four-line table and a footer longer than both."""
    return f"/{coll}/{it['slug']}/" if it.get("body") else f"/{coll}/#{it['slug']}"

def build_stories(collections, data, articles, depts, sections=(), photos=None):
    """One list, newest editorial first: articles, then each collection's entries in
    the order the content owner keeps them. Nothing here invents a date: guide
    entries have none, so they carry none."""
    label = {d["slug"]: d["label"] for d in depts}
    out = []
    sec_label = {x["slug"]: x["label"] for x in sections}
    for a in articles:
        d = a.get("section") or SECTION_OF_KICKER.get(a.get("kicker", ""), "features")
        a["section"], a["section_label"] = d, sec_label.get(d, "")
        a["byline"] = a.get("byline") or BYLINE
        out.append({"kind": "article", "key": f"journal/{a['slug']}", "href": f"/journal/{a['slug']}/", "dept": d, "dept_label": sec_label.get(d, ""),
                    "byline": a["byline"], "lead_html": "".join(re.findall(r"<p>.*?</p>", a.get("html", ""))[:2]),
                    "kicker": a.get("kicker", ""), "title": a["title"], "latin": "", "dek": a.get("summary", ""),
                    "minutes": read_minutes(a.get("html", "")), "date": a.get("date"),
                    "image": {"src": "/" + a["hero"], "alt": a.get("hero_alt") or a["title"], "credit": a.get("hero_credit", "")} if a.get("hero") else None,
                    "slug": a["slug"], "coll": "journal", "coll_title": "مجله", "film": a.get("film") == "yes"})
    for c in collections:
        d = DEPT_OF_COLLECTION.get(c["slug"], "destinations")
        for it in data[c["slug"]]:
            img = it.get("image") if isinstance(it.get("image"), dict) and it["image"].get("src") else None
            out.append({"kind": "guide", "key": f"{c['slug']}/{it['slug']}", "href": entry_href(c["slug"], it), "stub": not it.get("body"), "facts": it.get("facts") or {}, "dept": d, "dept_label": label.get(d, ""),
                        "kicker": it.get("kicker", ""), "title": it["title"], "latin": it.get("latin", ""), "dek": it.get("summary", ""),
                        "minutes": read_minutes(" ".join(it.get("body") or [])), "date": None, "image": img,
                        "slug": it["slug"], "coll": c["slug"], "coll_title": c.get("singular") or c["title"],
                        "visa": (it.get("facts") or {}).get("visa", "")})
    for x in out:  # photos.json wins over a `hero:` line: that is how a real photograph replaced the generated ones
        if x["key"] in (photos or {}): x["image"] = photo(photos[x["key"]])
        elif x["kind"] == "article": x["image"] = art(x["slug"]) or x["image"]
    return out

def load_places() -> dict:
    return {k: v for k, v in json.loads((HERE/"places.json").read_text(encoding="utf-8")).items() if not k.startswith("_")}

def load_photos() -> dict:
    return {k: v for k, v in json.loads((HERE/"photos.json").read_text(encoding="utf-8")).items() if not k.startswith("_")}

# No photographer or licence, no picture: an entry tools/photo.py has not filled in yet is left out.
PHOTOS = {k: v for k, v in load_photos().items() if v.get("license") and v.get("artist") and v.get("file")}
OPEN_LICENCE = {"Public domain": "مالکیت عمومی", "No restrictions": "بدون محدودیت"}

# House illustrations (tools/art.mjs), shown until the article has a photograph: slug -> what the picture shows.
ART = {
    "avalin-safar-1891": "تصویرسازی: کشتی بخار سه‌دودکشه با دو دکل، جلو خورشید پایین زمستان",
    "pol-va-kashti": "تصویرسازی: کشتی رودخانه‌ای درازی که از زیر طاق سنگی پل رد می‌شود",
    "bist-ruz-ta-aswan": "تصویرسازی: قایق بادبانی نیل میان نخل‌ها و تپه‌های شنی",
    "mary-tharp": "تصویرسازی: برش اقیانوس؛ کشتی بالا، رشته‌کوه زیر آب و دره‌ای در میان قله‌اش",
    "darya-yani-rud": "تصویرسازی: رودی که از کوه به شن می‌رسد، و قایقی به گل نشسته",
    "khalij-fars-kamoq": "تصویرسازی: لنجی روی دریایی کم‌عمق با مرجان و ماهی",
    "panj-oqyanus": "تصویرسازی: موجی بلند پیش از شکستن",
    "do-qotb": "تصویرسازی: کوه یخ با بخش بزرگ زیر آبش، و کشتی سرخ کوچکی در کنار",
    "karun-arvand": "تصویرسازی: پل سفید اهواز با دو طاق، روی کارون",
    "kusadasi-bandar-shahr": "تصویرسازی: قلعهٔ جزیرهٔ کبوتر، شهر روی تپه و کشتی کروزی در اسکله",
    "dubai-zemestan": "تصویرسازی: لنج چوبی باری جلو برج‌های دبی",
    "amudarya-aral": "تصویرسازی: کشتی زنگ‌زده‌ای روی شن",
}

def art(slug: str):
    if slug not in ART or not (STATIC/"img"/"art"/f"{slug}.webp").exists(): return None
    return {"src": f"/img/art/{slug}.webp", "small": f"/img/art/{slug}-800.webp", "w": 1600, "h": 1067, "alt": ART[slug],
            "caption": "", "credit": "تصویرسازی: دریانامه", "pos": "50% 50%", "real": True, "art": True}

def photo(p: dict) -> dict:
    """A photograph as the templates want it. The credit names the photographer and the licence and links
    both, which is what the licences ask; nothing here is typed by hand twice."""
    name = OPEN_LICENCE.get(p["license"], p["license"])
    lic = Markup('<a href="{}" target="_blank" rel="license noopener">{}</a>').format(p["license_url"], name) if p.get("license_url") else escape(name)
    html_ = Markup('عکس: <a href="{}" target="_blank" rel="noopener"><bdi>{}</bdi></a>، <bdi>{}</bdi>').format(p["page"], p["artist"], lic)
    return {"src": f"/img/ph/{p['file']}.webp", "small": f"/img/ph/{p['file']}-800.webp", "w": p["w"], "h": p["h"], "alt": p["alt"], "caption": p.get("caption", ""),
            "credit": f"عکس: {p['artist']}، {name}", "credit_html": html_, "pos": p.get("pos", "50% 50%"), "real": True}

def asset_version() -> str:
    """Changes only when a stylesheet, script, face or picture changes: the ?v= on every asset
    and the service worker's cache name. (A date did not: two deploys in one day looked the same.)"""
    h = hashlib.sha1()
    for f in sorted(p for p in STATIC.rglob("*") if p.is_file() and p.suffix in (".css", ".js", ".woff2", ".webp", ".svg", ".json")):
        h.update(f.name.encode()); h.update(f.read_bytes())
    return h.hexdigest()[:10]

def ld_json(d: dict) -> str:
    return json.dumps({"@context": "https://schema.org", **d}, ensure_ascii=False).replace("</", "<\\/")

# A section's share card shows its lead story's photograph; these renders of ours stand in where there is none.
SECTION_IMAGE = {
    "oceans": ("img/w-sea.webp", "موج‌های اقیانوس در غروب"), "polar": ("img/w-ice.webp", "کوه یخ در آب آرام"),
    "rivers-stories": ("img/w-river.webp", "رودی که میان کوه‌ها پیچ می‌خورد"), "voyages": ("img/w-ship.webp", "کشتی کروز با چراغ‌های روشن، پس از غروب"),
    "notes": ("img/w-porthole.webp", "پنجرهٔ گردِ کابین رو به دریا، با یک استکان چای"), "school": ("img/w-porthole.webp", "پنجرهٔ گردِ کابین رو به دریا، با یک استکان چای"),
}
RENDER_CREDIT = "تصویرسازی سه‌بعدی: دریانامه"

# The descent on the front page: the floors of real seas, shallow to deep. Depths are read
# from content/atlas.json, where each carries its source; none is typed here.
DESCENT = ["persian-gulf", "caspian", "red-sea", "sea-of-oman", "mediterranean", "atlantic", "pacific"]

def in_section(sec: str, x: dict) -> bool:
    """Which library entries stand under a section's stories: the atlas by kind of water, the ports under voyages."""
    if x.get("stub"): return False
    if x.get("coll") == "ports": return sec == "voyages"
    if x.get("coll") in ("rivers", "river-ports"): return sec == "river-cruise"
    if x.get("coll") != "atlas": return False
    kind, polar = x["facts"].get("kind", ""), x["slug"] in ("arctic", "antarctica", "southern")
    return polar if sec == "polar" else kind.startswith("رود") if sec == "rivers-stories" else (sec == "oceans" and not polar and not kind.startswith("رود"))

def first_number(t: str) -> int:
    m = re.search(r"[۰-۹0-9][۰-۹0-9٬,]*", t or "")
    return int(re.sub(r"[٬,]", "", m.group(0)).translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))) if m else 0

def build_descent(atlas: list[dict]) -> list[dict]:
    by = {a["slug"]: a for a in atlas}
    out = [{"slug": k, "title": by[k]["title"], "m": first_number(by[k]["facts"].get("max_depth", "")),
            "approx": "حدود" in by[k]["facts"].get("max_depth", ""), "spot": by[k]["facts"].get("deepest", "")} for k in DESCENT if k in by]
    return sorted((x for x in out if x["m"]), key=lambda x: x["m"])

def load_issue() -> dict:
    f = CONTENT/"issue.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}

def two_scripts(t: str) -> Markup:
    """«بندر مبدأ (Home port)» on a narrow screen breaks inside the brackets and the two
    directions tangle. The Latin half gets a line and a direction of its own."""
    m = re.fullmatch(r"(.+?)\s*\(([A-Za-z][^()]*)\)", t)
    return Markup('{} <span class="term__la" dir="ltr">{}</span>').format(m[1], m[2]) if m else escape(t)


def resolve_issue(issue: dict, stories: list[dict], glossary: list[dict]) -> dict | None:
    """Turn issue.json's page addresses into stories. Returns None when there is no
    issue file, and the homepage falls back to the newest articles."""
    if not issue: return None
    by = {x["key"]: x for x in stories}
    get = lambda k: by.get((k or "").strip().strip("/"))
    contents = [x for x in (get(k) for k in issue.get("contents", [])) if x]
    dossier = dict(issue.get("dossier") or {})
    dossier["stories"] = [x for x in (get(k) for k in dossier.get("stories", [])) if x]
    for k, pl in (dossier.get("places") or {}).items():
        if get(k): get(k)["place"] = pl
    in_dossier = {x["href"] for x in dossier["stories"]}
    for x in contents: x["in_dossier"] = x["href"] in in_dossier
    word = next((g for g in glossary if g["term"] == issue.get("word")), None)
    ed = get(issue.get("editorial"))
    rest = [x for x in contents if x["href"] not in in_dossier and x is not ed]
    return {**issue, "contents": contents, "dossier": dossier, "editorial": ed, "word": word, "rest": rest}

def build_front(issue: dict, articles: list[dict], sections: list[dict]) -> dict:
    """The front page: one lead, the stories beside it, then a row for each section with what is left.
    No story is shown twice. Lead and side stories are chosen in content/issue.json («front»)."""
    by = {x["key"]: x for x in articles}
    f = issue.get("front") or {}
    get = lambda k: by.get((k or "").strip().strip("/"))
    lead = get(f.get("lead")) or next((x for x in articles if x.get("image")), articles[0])
    side = [x for x in (get(k) for k in f.get("side", [])) if x and x is not lead]
    used = {x["key"] for x in [lead, *side]} | ({issue["editorial"]["key"]} if issue.get("editorial") else set())
    rows = {}
    for sec in sections:
        pool = sec["stories"] + ([x for x in articles if x["dept"] == "school"] if sec["slug"] == "voyages" else [])
        left = [x for x in pool if x["key"] not in used]
        rows[sec["slug"]] = {"sec": sec, "stories": left}
    return {"lead": lead, "side": side, "rows": rows}

def check_photos(real: set) -> int:
    bad, waiting = 0, 0
    for k, p in load_photos().items():
        if k not in real and not k.startswith("inline/"): print("PHOTO: photos.json names a page that does not exist:", k); bad += 1
        if not p.get("license"): waiting += 1; continue  # chosen, not fetched: the page shows its illustration or map meanwhile
        for f in (f"img/ph/{p.get('file')}.webp", f"img/ph/{p.get('file')}-800.webp"):
            if not (STATIC/f).exists(): print("PHOTO: file missing:", f); bad += 1
        for need in ("alt", "artist", "license", "page"):
            if not p.get(need, "").strip(): print(f"PHOTO: no {need} for", k, "in photos.json"); bad += 1
    if waiting: print(f"  {waiting} photographs are chosen but not fetched yet (python3 tools/photo.py)")
    return bad

def check_issue(issue: dict, real: set, terms: set) -> int:
    bad = 0
    refs = list(issue.get("contents", [])) + list((issue.get("dossier") or {}).get("stories", [])) \
        + list((issue.get("front") or {}).get("side", [])) + [(issue.get("front") or {}).get("lead"), issue.get("editorial")]
    for r in refs:
        if r and r.strip().strip("/") not in real: print("ISSUE: no such story:", r, "in content/issue.json"); bad += 1
    if issue.get("word") and issue["word"] not in terms: print("ISSUE: word not in glossary.json:", issue["word"]); bad += 1
    return bad

def load_picks() -> list[dict]:
    """Editor's picks, chosen by hand in content/picks.json (the content owner's file).
    Missing file means no picks; the filter simply does not appear."""
    f = CONTENT/"picks.json"
    if not f.exists(): return []
    return [p for p in json.loads(f.read_text(encoding="utf-8")).get("picks", []) if p.get("story")]

def apply_picks(stories: list[dict], picks: list[dict]) -> list[str]:
    """Mark picked stories with their rank; return the picks that match no story."""
    by = {x["key"]: x for x in stories}
    unknown = []
    for rank, p in enumerate(picks, 1):
        x = by.get(p["story"].strip().strip("/"))
        if not x: unknown.append(p["story"]); continue
        x["pick"], x["pick_why"] = rank, (p.get("why") or "").strip()
    return unknown

def fa(n) -> str:
    return str(n).translate(FA_DIGITS)

def rfc822(iso) -> str:
    """'2026-10-08' → 'Thu, 08 Oct 2026 08:00:00 +0000' (RSS wants RFC 822 dates)."""
    try:
        return format_datetime(datetime.datetime.fromisoformat(iso[:10]).replace(hour=8, tzinfo=datetime.timezone.utc))
    except ValueError:
        return ""

def eur(n) -> str:
    """1500 → '۱٬۵۰۰ یورو'."""
    return fa(f"{int(n):,}".replace(",", "٬")) + " یورو"

def jdate(iso) -> str:
    """'2026-09-06' → '۱۵ شهریور ۱۴۰۵'."""
    return jalali.jalali_str(iso)

def gdate(iso) -> str:
    """'2026-09-06' → '۶ سپتامبر ۲۰۲۶'."""
    return jalali.gregorian_str(iso)

def load(name):
    return json.loads((CONTENT/f"{name}.json").read_text(encoding="utf-8"))

def md_to_html(md: str) -> str:
    """Editorial Markdown: headings, paragraphs, lists, bold, links, plus the three
    magazine devices the journal layout needs — a pull quote (> line), a full-bleed
    figure (![alt](/img/x.webp "credit")) and a chapter break (---)."""
    out, para, ul = [], [], False
    def flush():
        nonlocal para
        if para:
            out.append("<p>" + inline(" ".join(para)) + "</p>"); para = []
    def close_ul():
        nonlocal ul
        if ul: out.append("</ul>"); ul = False
    def inline(t):
        t = html.escape(t, quote=False)
        t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
        t = re.sub(r"(?<!\*)\*([^*\s][^*]*?)\*(?!\*)", r"<em>\1</em>", t)
        t = re.sub(r"\[(.+?)\]\((.+?)\)", r'<a href="\2">\1</a>', t)
        return t
    for line in md.splitlines():
        s = line.rstrip()
        m_img = re.match(r'^!\[(.*?)\]\((\S+?)(?:\s+"(.*?)")?\)$', s)
        if s.startswith("## "):
            flush(); close_ul(); out.append(f"<h2>{inline(s[3:])}</h2>")
        elif s.startswith("### "):
            flush(); close_ul(); out.append(f"<h3>{inline(s[4:])}</h3>")
        elif m_img:
            flush(); close_ul()
            alt, src, credit = m_img.group(1), m_img.group(2), m_img.group(3) or ""
            if src.startswith("photo:"):  # ![](photo:NAME): a photograph from photos.json, with its caption and credit
                if "inline/" + src[6:] not in PHOTOS: continue
                p = photo(PHOTOS["inline/" + src[6:]])
                out.append(f'<figure class="figure figure--ph"><img src="{p["small"]}" srcset="{p["small"]} 800w, {p["src"]} {p["w"]}w" sizes="(max-width:800px) 94vw, 780px" width="{p["w"]}" height="{p["h"]}" '
                           f'alt="{html.escape(p["alt"])}" loading="lazy" decoding="async"><figcaption>{html.escape(p["caption"])} <small>{p["credit_html"]}</small></figcaption></figure>')
                continue
            cap = f'<figcaption>{inline(credit)}</figcaption>' if credit else ""
            out.append(f'<figure class="figure" data-parallax><img src="{html.escape(src)}" '
                       f'alt="{html.escape(alt)}" loading="lazy" decoding="async">{cap}</figure>')
        elif s.startswith("> "):
            flush(); close_ul()
            out.append(f'<blockquote class="pull">{inline(s[2:])}</blockquote>')
        elif s.strip() in ("---", "***"):
            flush(); close_ul(); out.append('<hr class="chapter">')
        elif s.startswith("- "):
            flush()
            if not ul: out.append("<ul>"); ul = True
            out.append(f"<li>{inline(s[2:])}</li>")
        elif not s:
            flush(); close_ul()
        else:
            para.append(s)
    flush(); close_ul()
    return "\n".join(out)

def _read_md_dir(folder: str):
    """Markdown files with a `key: value` front-matter block. Files starting with _ are
    skipped, so `_example.md` can sit next to real copy as a writer's template."""
    items = []
    d = CONTENT/folder
    if not d.exists():
        return items
    for p in sorted(d.glob("*.md")):
        if p.name.startswith("_"):
            continue
        txt = p.read_text(encoding="utf-8")
        meta, body = {}, txt
        if txt.startswith("---"):
            _, fm, body = txt.split("---", 2)
            for ln in fm.strip().splitlines():
                k, _, v = ln.partition(":"); meta[k.strip()] = v.strip()
        meta.setdefault("title", p.stem); meta.setdefault("date", ""); meta.setdefault("summary", "")
        meta["slug"] = p.stem
        meta["raw"] = body
        meta["html"] = md_to_html(body.strip())
        meta["text"] = re.sub(r"<[^>]+>", " ", meta["html"])
        items.append(meta)
    items.sort(key=lambda a: a["date"], reverse=True)
    return items

def load_articles():
    return _read_md_dir("articles")

def load_news():
    """News items, newest first.

    HOUSE RULE, no exceptions: a news item without a
    `source` is not published. We report other people's facts, so every item says
    whose fact it is. `source_url` is optional; `source` is not.
    """
    items, dropped = [], []
    for it in _read_md_dir("news"):
        if not it.get("source"):
            dropped.append(it["slug"]); continue
        it["related"] = [dict(zip(("collection", "slug"), r.strip().split(":", 1)))
                         for r in it.get("related", "").split(",") if ":" in r]
        items.append(it)
    return items, dropped

def build(check_only=False):
    site, collections = load("site"), load("collections")
    data = {c["slug"]: load(c["slug"]) for c in collections}
    didyouknow, glossary = load("didyouknow"), load("glossary")
    for d in didyouknow:  # its links are typed as page addresses; an entry without a page is a row in its list
        cs, _, sl = d.get("link", "").strip("/").partition("/")
        it = next((x for x in data.get(cs, []) if x["slug"] == sl), None)
        if it: d["link"] = entry_href(cs, it).lstrip("/")
    articles = load_articles()
    news, news_dropped = load_news()
    index = {(c["slug"], it["slug"]): it for c in collections for it in data[c["slug"]]}
    # Writers link to entries by page address. While an entry has no text of its own, that link goes to its row.
    row = {f'href="/{c}/{sl}/"': f'href="{entry_href(c, it)}"' for (c, sl), it in index.items() if not it.get("body")}
    for a in articles + news:
        a["html"] = re.sub(r'href="/[^"#]+/"', lambda m: row.get(m[0], m[0]), a["html"])
    coll_by_slug = {c["slug"]: c for c in collections}

    def resolve(rel):
        it = index.get((rel["collection"], rel["slug"]))
        return {"href": entry_href(rel["collection"], it), "title": it["title"],
                "kicker": coll_by_slug[rel["collection"]]["singular"]} if it else None

    env = Environment(loader=FileSystemLoader(str(TEMPLATES)), autoescape=select_autoescape(["html"]))
    env.filters["fa"] = fa
    env.filters["eur"] = eur
    env.filters["jdate"] = jdate
    env.filters["term"] = two_scripts
    env.filters["gdate"] = gdate
    built = datetime.date.today().isoformat()
    editor = site["kunye"].get("responsible_editor", "").strip()
    if not editor or editor.startswith("["):
        editor = ""; print("  no responsible editor yet (content/site.json, kunye.responsible_editor): the line is left out of the footer")
    base = dict(editor=editor, site=site, nav=site["nav"], collections=collections, labels=FACT_LABELS, built=built, v=asset_version(),
                year_fa=fa(datetime.date.today().year), resolve=resolve)

    if PUBLIC.exists(): shutil.rmtree(PUBLIC)
    shutil.copytree(STATIC, PUBLIC)
    (PUBLIC/"data").mkdir(exist_ok=True)
    (PUBLIC/"data"/"didyouknow.json").write_text(json.dumps(didyouknow, ensure_ascii=False), encoding="utf-8")

    search = [{"u": entry_href(c["slug"], it), "t": it["title"], "l": it.get("latin", ""), "k": it.get("kicker", ""), "d": it.get("summary", ""),
               "c": c["singular"]} for c in collections for it in data[c["slug"]]]
    search += [{"u": f"/journal/{a['slug']}/", "t": a["title"], "l": "", "k": a.get("kicker", ""), "d": a.get("summary", ""), "c": "مجله"} for a in articles]
    search += [{"u": f"/news/{n['slug']}/", "t": n["title"], "l": "", "k": n.get("category", ""), "d": n.get("summary", ""), "c": "خبر"} for n in news]
    search += [{"u": "/visa/", "t": "ویزانامه", "l": "visa", "k": "ویزا", "c": "راهنما"}, {"u": "/glossary/", "t": "واژه‌نامهٔ کروز", "l": "glossary", "k": "", "c": "راهنما"},
               {"u": "/work-with-us/", "t": "همکاری با ما", "l": "advertise", "k": "آگهی و حمایت", "c": "دریانامه"}]
    (PUBLIC/"data"/"search.json").write_text(json.dumps(search, ensure_ascii=False), encoding="utf-8")

    urls = []
    dom0 = site["brand"]["domain"]
    og_for = lambda k: f"/img/og/{k}.jpg" if (STATIC/"img"/"og"/f"{k}.jpg").exists() else "/img/og/home.jpg"
    publisher = {"@type": "Organization", "name": site["brand"]["fa"], "alternateName": site["brand"]["latin"], "url": dom0,
                 "logo": {"@type": "ImageObject", "url": dom0 + "/img/icon-512.png"}}
    def crumbs(*pairs):
        return {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i, "name": n, "item": dom0 + u}
                                                               for i, (n, u) in enumerate(pairs, 1)]}
    def write(path: str, tpl: str, **ctx):
        out = PUBLIC/path
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(env.get_template(tpl).render(**base, **ctx, path=path), encoding="utf-8")
        urls.append("/" + path.replace("index.html", ""))

    depts = site["departments"]
    sections = site.get("sections", [])
    photos = PHOTOS
    stories = build_stories(collections, data, articles, depts, sections, photos)
    editorial_stories = [x for x in stories if x["kind"] == "article"]
    base.update(sections=[x for x in sections if any(y["dept"] == x["slug"] for y in editorial_stories)])
    unknown_picks = apply_picks(stories, load_picks())
    if unknown_picks: print("  editor's picks not found (check the address): " + ", ".join(unknown_picks))
    # Locator maps: one file per place, shared by every page that names it.
    (PUBLIC/"img"/"at").mkdir(parents=True, exist_ok=True)
    places = load_places()
    for x in stories:
        k = x["key"]
        if k in places and not x.get("stub"):
            f = f"img/at/{k.replace('/', '-')}.svg"
            (PUBLIC/f).write_text(locator.svg(*places[k]), encoding="utf-8")
            x["map"] = "/" + f
    picks = sorted((x for x in stories if x.get("pick")), key=lambda x: x["pick"])
    base.update(depts=depts, guides=[{"slug": c["slug"], "title": c["title"], "n": len(data[c["slug"]]), "full": sum(bool(x.get("body")) for x in data[c["slug"]]),
                                      "dept": DEPT_OF_COLLECTION.get(c["slug"])} for c in collections])
    issue = resolve_issue(load_issue(), stories, glossary)
    oceans = [it for it in data.get("atlas", []) if it.get("nums")]
    if oceans:
        amax, dmax = max(o["nums"]["area"] for o in oceans), max(o["nums"]["depth"] for o in oceans)
        oceans = [{"slug": o["slug"], "title": o["title"], "area": o["nums"]["area"], "depth": o["nums"]["depth"],
                   "aw": round(100 * o["nums"]["area"] / amax, 1), "dw": round(100 * o["nums"]["depth"] / dmax, 1),
                   "area_fa": o["facts"].get("share", ""), "depth_fa": o["facts"].get("max_depth", ""),
                   "deepest": o["facts"].get("deepest", "")} for o in oceans]
    for sec in base["sections"]:
        order_ = [x["href"] for x in (issue or {}).get("contents", [])]
        sec["stories"] = sorted((x for x in editorial_stories if x["dept"] == sec["slug"]), key=lambda x: order_.index(x["href"]) if x["href"] in order_ else 99)
        first = next((x["image"] for x in sec["stories"] if (x.get("image") or {}).get("real")), None)
        img = SECTION_IMAGE.get(sec["slug"])
        sec["image"] = {"src": first["src"].lstrip("/"), "credit": first["credit"]} if first else ({"src": img[0]} if img else None)
        sec["shelf"] = [x for x in stories if in_section(sec["slug"], x)]
    thin = {sec["slug"] for sec in base["sections"] if len(sec["stories"]) + len(sec["shelf"]) < 3}
    base["nav"] = [n for n in site["nav"] if n["href"].strip("/") not in thin]
    if thin: print("  sections kept out of the menu until they have three pieces: " + ", ".join(sorted(thin)))
    for x in ((issue or {}).get("dossier") or {}).get("stories", []):
        pl = x.get("place")
        if pl and not x.get("map"):
            f = f"img/at/{x['href'].strip('/').replace('/', '-')}.svg"
            (PUBLIC/f).write_text(locator.svg(pl["lon"], pl["lat"], pl.get("zoom", 1), mark=pl.get("zoom", 1) > 1.05), encoding="utf-8")
            x["map"], x["map_name"] = "/" + f, pl.get("mark", "")
    front = build_front(issue or {}, editorial_stories, base["sections"])
    write("guides/index.html", "guides.html")
    for sec in base["sections"]:
        write(f"{sec['slug']}/index.html", "section.html", sec=sec, og=og_for(f"section-{sec['slug']}"), stories=sec["stories"])
    write("deep/index.html", "deep.html", og=og_for("home"), issue=issue, descent=build_descent(data.get("atlas", [])), render_credit=RENDER_CREDIT,
          more=[x for x in editorial_stories if x["dept"] in ("oceans", "polar", "rivers-stories") and x not in ((issue or {}).get("dossier") or {}).get("stories", [])])
    credits_ = [{"story": x, "p": photos[x["key"]], "img": x["image"]} for x in stories if x["key"] in photos and not photos[x["key"]].get("same")]
    for a in articles:  # photographs inside the text
        for n in re.findall(r"photo:([\w-]+)", a["raw"]):
            if "inline/" + n not in photos: continue
            credits_.append({"story": next(x for x in stories if x["key"] == f"journal/{a['slug']}"), "p": photos["inline/" + n], "img": photo(photos["inline/" + n])})
    write("credits/index.html", "credits.html", credits=credits_)
    write("index.html", "front.html", og=og_for("home"), ld=ld_json({"@graph": [
              {"@type": "WebSite", "name": site["brand"]["fa"], "alternateName": site["brand"]["latin"], "url": dom0, "inLanguage": "fa", "publisher": publisher},
              {"@type": "Periodical", "name": site["brand"]["fa"], "inLanguage": "fa", "url": dom0, "publisher": publisher}]}), issue=issue, front=front, didyouknow=didyouknow, news=news[:4])
    for c in collections:
        cs = [x for x in stories if x["coll"] == c["slug"]]
        dept = next((d for d in depts if d["slug"] == DEPT_OF_COLLECTION.get(c["slug"])), None)
        write(f"{c['slug']}/index.html", "listing.html", coll=c, items=data[c["slug"]], stories=cs, dept=dept,
              oceans=oceans if c["slug"] == "atlas" else None)
        for it in data[c["slug"]]:
            if not it.get("body"): continue
            rel = [r for r in (resolve(x) for x in it.get("related", [])) if r]
            here = entry_href(c["slug"], it)
            told = [{"href": f"/journal/{a['slug']}/", "title": a["title"], "kicker": a.get("section_label") or "مجله"} for a in articles if f'href="{here}"' in a["html"]]
            rel = told + rel
            st = next(x for x in cs if x["slug"] == it["slug"])
            write(f"{c['slug']}/{it['slug']}/index.html", "detail.html", coll=c, item=it, related=rel, story=st, dept=dept,
                  ld=ld_json(crumbs((site["brand"]["fa"], "/"), (c["title"], f"/{c['slug']}/"), (it["title"], st["href"]))))
    write("visa/index.html", "visa.html", voyage=build_voyage(data["ports"]), schengen=visa_countries("schengen", _visa.SCHENGEN_PORTS),
          free=visa_countries("free", _visa.VISA_FREE_PORTS), easy=visa_countries("easy", _visa.EASY_VISA_PORTS), hard=visa_countries("hard", _visa.HARD_VISA_PORTS))
    write("glossary/index.html", "glossary.html", glossary=glossary)
    write("news/index.html", "news.html", news=news)
    for n in news:
        rel = [r for r in (resolve(x) for x in n.get("related", [])) if r]
        write(f"news/{n['slug']}/index.html", "news-item.html", item=n, related=rel,
              ld=ld_json({"@type": "NewsArticle", "headline": n["title"], "description": n["summary"], "datePublished": str(n["date"]), "inLanguage": "fa",
                          "mainEntityOfPage": f"{dom0}/news/{n['slug']}/", "image": dom0 + og_for("home"), "author": publisher, "publisher": publisher,
                          **({"isBasedOn": n["source_url"]} if n.get("source_url") else {})}),
              more=[o for o in news if o["slug"] != n["slug"]][:3])
    write("journal/index.html", "journal.html", articles=articles, stories=editorial_stories, picks=[x for x in picks if x["kind"] == "article"])
    for a in articles:
        st = next(x for x in stories if x["href"] == f"/journal/{a['slug']}/")
        seq = (issue or {}).get("contents", [])
        i = next((k for k, x in enumerate(seq) if x is st), None)
        nxt = seq[(i + 1) % len(seq)] if i is not None and len(seq) > 1 else None
        near = [x for x in editorial_stories if x is not st and x is not nxt and x["dept"] == st["dept"]] + [x for x in editorial_stories if x is not st and x is not nxt and x["dept"] != st["dept"]]
        write(f"journal/{a['slug']}/index.html", "article.html", article=a, story=st, issue=issue, near=near[:3], og=og_for(a["slug"]),
              ld=ld_json({"@type": "Article", "headline": a["title"], "description": a.get("summary", ""), "datePublished": str(a["date"]), "inLanguage": "fa",
                          "articleSection": a.get("section_label", ""), "mainEntityOfPage": f"{dom0}/journal/{a['slug']}/", "image": dom0 + og_for(a["slug"]),
                          "author": {"@type": "Organization", "name": a["byline"], "url": dom0}, "publisher": publisher}),
              in_issue=i is not None, next_in_issue=nxt, film=st.get("film"))
    write("policy/index.html", "policy.html")
    write("work-with-us/index.html", "advertise.html", ad=load("advertise"))
    if not site.get("channels", {}).get("partners_email"):
        print("  /work-with-us/: no partners_email in site.json channels, so the page says the address comes later")
    write("offline/index.html", "offline.html")
    write("404.html", "404.html"); urls.remove("/404.html")

    # Share cards (Telegram, WhatsApp, Google) are drawn by tools/og.mjs from this list.
    cards = [{"key": "home", "kind": "home", "title": site["brand"]["fa"], "small": site["brand"]["descriptor_fa"]}]
    cards += [{"key": f"section-{x['slug']}", "kind": "photo", "title": x["label"], "small": x["desc"], "bg": x["image"]["src"], "credit": x["image"].get("credit", "")} for x in base["sections"] if x.get("image")]
    for x in editorial_stories:
        bg = (x["image"] or {}).get("src", "") if x.get("image") else x.get("map", "")
        cards.append({"key": x["slug"], "kind": "photo" if x.get("image") else ("map" if bg else "plain"), "title": x["title"], "small": x["dept_label"], "bg": bg.lstrip("/"), "credit": (x["image"] or {}).get("credit", "") if x.get("image") else ""})
    (HERE/"tools"/"og-list.json").write_text(json.dumps(cards, ensure_ascii=False, indent=1), encoding="utf-8")
    lost = [c["key"] for c in cards if not (STATIC/"img"/"og"/f"{c['key']}.jpg").exists()]
    if lost: print("  no share card yet (run: node tools/og.mjs, then build again): " + ", ".join(lost))

    sm = ["<?xml version='1.0' encoding='UTF-8'?>", "<urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'>"]
    for u in urls:
        if u.startswith("/offline"): continue
        sm.append(f"  <url><loc>{site['brand']['domain']}{u}</loc><lastmod>{built}</lastmod></url>")
    sm.append("</urlset>")
    (PUBLIC/"sitemap.xml").write_text("\n".join(sm), encoding="utf-8")
    (PUBLIC/"robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {site['brand']['domain']}/sitemap.xml\n")

    # ── Syndication ────────────────────────────────────────────────────────────
    # Teasers only, never full text: partners get headline + summary + a link home, so
    # the canonical copy stays here and Google does not have to choose between us and
    # a partner. Prices are deliberately absent — a stale rate on someone else's site
    # with our name on it is the one mistake the whole masthead cannot absorb.
    dom = site["brand"]["domain"]
    feed_items = [{"title": n["title"], "summary": n["summary"], "date": n["date"],
                   "category": n.get("category", ""), "source": n["source"],
                   "url": f"{dom}/news/{n['slug']}/"} for n in news]
    (PUBLIC/"news").mkdir(parents=True, exist_ok=True)
    (PUBLIC/"news"/"feed.json").write_text(json.dumps(
        {"title": f"{site['brand']['fa']} · اخبار", "home": dom, "updated": built,
         "terms": "نقل با ذکر نام دریانامه و پیوند به صفحهٔ اصلی خبر آزاد است.",
         "items": feed_items}, ensure_ascii=False, indent=1), encoding="utf-8")
    rss = ["<?xml version='1.0' encoding='UTF-8'?>",
           "<rss version='2.0'><channel>",
           f"<title>{html.escape(site['brand']['fa'])} · اخبار</title>",
           f"<link>{dom}/news/</link>",
           f"<description>{html.escape(site['brand']['tagline_fa'])}</description>",
           "<language>fa-IR</language>"]
    for n in news:
        rss += ["<item>", f"<title>{html.escape(n['title'])}</title>",
                f"<link>{dom}/news/{n['slug']}/</link>",
                f"<guid isPermaLink='true'>{dom}/news/{n['slug']}/</guid>",
                f"<description>{html.escape(n['summary'])}</description>",
                f"<pubDate>{rfc822(n['date'])}</pubDate>", "</item>"]
    rss += ["</channel></rss>"]
    (PUBLIC/"news"/"feed.xml").write_text("\n".join(rss), encoding="utf-8")
    # Long reads as a full-text feed: for feed readers, Google News and Flipboard, and for
    # any platform that imports by RSS. Each item ends with the line naming where it ran first.
    jr = ["<?xml version='1.0' encoding='UTF-8'?>",
          "<rss version='2.0' xmlns:content='http://purl.org/rss/1.0/modules/content/'><channel>",
          f"<title>{html.escape(site['brand']['fa'])} · نوشته‌ها</title>",
          f"<link>{dom}/journal/</link>",
          f"<description>{html.escape(site['brand']['tagline_fa'])}</description>",
          "<language>fa</language>"]
    for a in articles:
        u = f"{dom}/journal/{a['slug']}/"
        full = re.sub(r'(href|src)="/(?!/)', lambda m: f'{m.group(1)}="{dom}/', a["html"]) + \
            (f"<p>منبع رقم‌ها: {html.escape(a['source'])}</p>" if a.get("source") else "") + \
            f"<p>نخست در <a href='{u}'>{html.escape(site['brand']['fa'])}</a> منتشر شد.</p>"
        jr += ["<item>", f"<title>{html.escape(a['title'])}</title>", f"<link>{u}</link>",
               f"<guid isPermaLink='true'>{u}</guid>", f"<description>{html.escape(a.get('summary', ''))}</description>",
               f"<content:encoded><![CDATA[{full.replace(']]>', ']]&gt;')}]]></content:encoded>",
               f"<pubDate>{rfc822(a['date'])}</pubDate>", "</item>"]
    jr += ["</channel></rss>"]
    (PUBLIC/"journal").mkdir(parents=True, exist_ok=True)
    (PUBLIC/"journal"/"feed.xml").write_text("\n".join(jr), encoding="utf-8")

    embed = (STATIC/"embed"/"news.js")
    if embed.exists():
        (PUBLIC/"embed").mkdir(parents=True, exist_ok=True)
        (PUBLIC/"embed"/"news.js").write_text(
            embed.read_text(encoding="utf-8").replace("__ORIGIN__", dom), encoding="utf-8")
    # Precache manifest for the service worker: shell + every port page (offline port guides).
    v = base["v"]
    shell = ["/", "/news/", "/offline/", "/manifest.webmanifest", "/data/land.json", "/data/search.json",
             "/img/icon.svg", "/img/icon-192.png"] \
        + [f"/fonts/{p.name}" for p in sorted((STATIC/"fonts").glob("*.woff2"))] \
        + [f"/{d}/{f}?v={v}" for d, f in (("css", "hub.css"), ("css", "front.css"), ("js", "hub.js"), ("js", "pwa.js"))]
    for u in shell:
        if not u.endswith("/") and not (PUBLIC/u.split("?")[0].lstrip("/")).exists(): print("  PRECACHE: missing", u)
    (PUBLIC/"precache.json").write_text(json.dumps({"version": base["v"] + "-" + built, "shell": shell,
                                                    "pages": urls}, ensure_ascii=False), encoding="utf-8")
    print(f"built {len(urls)} pages · news: {len(news)}  "
          f"· {sum(len(v) for v in data.values())} items")
    if news_dropped:
        print("  news held back (no `source:` line): " + ", ".join(news_dropped))
    return urls

def check():
    """House rules, checked at SOURCE and in the built output.

    Source first, deliberately: `--check` on its own does not rebuild, so scanning
    only public/ silently passed a violation that had been written into content/
    but not yet built. Anyone editing content can now run --check before a build
    and get a true answer.
    """
    bad = 0
    banned = (("خلیج عربی", "«خلیج عربی»"), ("Arabian Gulf", "'Arabian Gulf'"))
    sources = list(CONTENT.rglob("*.json")) + list(CONTENT.rglob("*.md")) \
        + list(TEMPLATES.rglob("*.html")) + list((STATIC/"js").rglob("*.js"))
    for p in sources:
        t = p.read_text(encoding="utf-8")
        for needle, label in banned:
            if needle in t: print(f"HOUSE RULE: {label} in", p.relative_to(HERE)); bad += 1
    for p in PUBLIC.rglob("*.html"):
        t = p.read_text(encoding="utf-8")
        for needle, label in banned:
            if needle in t: print(f"HOUSE RULE: {label} in", p.relative_to(HERE)); bad += 1
    # Every picture a page points at must exist. A deleted image fails the build here,
    # not silently on the live site (scene-galataport.webp was removed while an
    # article still used it as its opening photograph).
    for p in sources:
        for ref in set(re.findall(r"\bimg/[A-Za-z0-9._-]+\.(?:webp|jpe?g|png|svg)", p.read_text(encoding="utf-8"))):
            if not (STATIC/ref).exists(): print("MISSING IMAGE:", ref, "in", p.relative_to(HERE)); bad += 1
    # Every editor's pick must name a page that exists: a typo would silently drop it.
    real = {f"journal/{a['slug']}" for a in load_articles()} | {f"{c['slug']}/{it['slug']}" for c in load("collections") for it in load(c["slug"])}
    for k in load_places():
        if k not in real: print("PLACE: places.json names a page that does not exist:", k); bad += 1
    bad += check_photos(real)
    bad += check_issue(load_issue(), real, {g["term"] for g in load("glossary")})
    # Every article must sit in a section that exists, and every menu link must reach a page:
    # a misspelt `section:` silently left /rivers-stories/ unbuilt while the menu pointed at it.
    site = load("site"); secs = {x["slug"] for x in site.get("sections", [])}
    arts = load_articles(); used = set()
    for a in arts:
        for n in re.findall(r"photo:([\w-]+)", a["raw"]):
            if "inline/" + n not in load_photos(): print("PHOTO: no such photograph:", n, "in content/articles/" + a["slug"] + ".md"); bad += 1
        sec = a.get("section") or SECTION_OF_KICKER.get(a.get("kicker", ""), "features")
        used.add(sec)
        if sec not in secs: print("SECTION: unknown section", repr(sec), "in content/articles/" + a["slug"] + ".md"); bad += 1
    pages = used | {c["slug"] for c in load("collections")} | {"news", "journal", "guides", "visa", "glossary", "deep", "credits", "policy", "work-with-us", ""}
    for n in site.get("nav", []):
        if n["href"].strip("/").split("/")[0] not in pages: print("NAV: menu link to a page that is not built:", n["href"]); bad += 1
    # Every hero scene needs its files and a credit; a film scene names its source in site.json.
    for sc in site.get("hero", {}).get("scenes", []):
        for ref in [sc["src"]] + list((sc.get("video") or {}).values()):
            if not (STATIC/ref).exists(): print("MISSING HERO FILE:", ref, "in content/site.json hero.scenes"); bad += 1
        if not sc.get("credit", "").strip(): print("CREDIT: hero scene without a credit:", sc["id"]); bad += 1
        if sc.get("video") and not sc.get("source", "").strip(): print("SOURCE: film scene without a source note:", sc["id"]); bad += 1
    for g in load("advertise")["groups"]:
        for r in g["rows"]:
            if not (isinstance(r.get("eur"), int) or r.get("text")): print("RATE: row without a price in content/advertise.json:", r.get("place")); bad += 1
    for p in load_picks():
        if p["story"].strip().strip("/") not in real: print("PICK: no such story:", p["story"], "in content/picks.json"); bad += 1
    for it in load("ports"):
        v = it["facts"].get("visa", "")
        name = port_name(it)
        if "بدون ویزا" in v and any(name.startswith(e) for e in _visa.EASY_VISA_PORTS):
            print("VISA RULE: easy-visa port labelled visa-free:", it["slug"]); bad += 1
    print("check:", "OK" if not bad else f"{bad} problem(s)")
    return bad

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.check: sys.exit(1 if check() else 0)
    build(); sys.exit(1 if check() else 0)
