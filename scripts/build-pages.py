#!/usr/bin/env python3
"""
Build albaloostudio.com's pages (home + about, products, services and the six
worlds) from scripts/src-full.html, the single long source of the section copy.

    python3 scripts/build-pages.py

Writes index.html and <slug>/index.html at the repo root, plus sitemap.xml and
llms.txt. Every page carries its own title, description, canonical, one h1,
Open Graph tags, a breadcrumb and JSON-LD. All asset and page links are
root-absolute so they work one folder down.

Content rules (see CLAUDE.md / advisor): no Iranian-market sites, no agent names,
no supplier/partner/tester names, no invented dates, counts or ratings. Anything
unreleased says so.
"""
from __future__ import annotations
import html, json, re, sys, urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = (ROOT / "scripts" / "src-full.html").read_text(encoding="utf-8")
V = "20270102a"
SITE = "https://albaloostudio.com"
LASTMOD = "2027-01-02"

WORLDS = [  # slug, nav label, number, icon, one-liner (from the home copy)
    ("travel", "Travel", "01", "icon-travel.webp", "Travel websites, search and booking flows and partner widgets for tourism businesses worldwide."),
    ("orchestration", "Orchestration", "02", "icon-orchestration.webp", "Nine agents that scout, write, audit and report, every week."),
    ("sound", "Sound", "03", "icon-sound.webp", "Five AI artists, from war drums to Persian stillness."),
    ("motion", "Motion", "04", "icon-motion.webp", "Music videos and motion portraits for every artist."),
    ("games", "Games", "05", "icon-games.webp", "Persia at War and Karvansara, built from sources, not myths."),
    ("education", "Education", "06", "icon-education.webp", "FAlingua: Persian, Turkish and Italian along painted city maps."),
]
NEED = {  # service value -> world page
    "Travel website or booking engine": "/travel/", "Orchestration agents": "/orchestration/",
    "App or custom software": "/products/", "Music or film": "/sound/", "A game": "/games/",
    "Learning app": "/education/", "Something else": "/about/",
}
PAGEURL = {"#travel": "/travel/", "#pipeline": "/orchestration/", "#sound": "/sound/", "#motion": "/motion/",
           "#games": "/games/", "#languages": "/education/", "#studio": "/about/", "#worlds": "/#worlds"}

# ---------------------------------------------------------------- extraction
def section(sid: str) -> str:
    m = re.search(r'  <section class="[^"]*" id="%s"[^>]*>.*?\n  </section>' % re.escape(sid), SRC, re.S)
    assert m, sid
    return m.group(0)

def fix_links(h: str) -> str:
    h = re.sub(r'href="#order"([^>]*?) data-pick="([^"]+)"',
               lambda m: 'href="/?need=%s#order"%s' % (urllib.parse.quote(m.group(2)), m.group(1)), h)
    h = h.replace('href="#order"', 'href="/#order"')
    for k, v in PAGEURL.items():
        h = h.replace('href="%s"' % k, 'href="%s"' % v)
    for a in ("src", "poster"):
        h = h.replace('%s="assets/' % a, '%s="/assets/' % a)
    h = re.sub(r'data-lazy="([^/"][^"]*)"', r'data-lazy="/\1"', h)
    return h

def as_h1(h: str) -> str:
    return re.sub(r'<h2 class="title">(.*?)</h2>', r'<h1 class="title">\1</h1>', h, count=1, flags=re.S)

def level_up(h: str) -> str:
    """On an inner page the section title is the h1, so its cards move up one level."""
    h = re.sub(r'<(/?)h3\b', r'<\1h2', h)
    return re.sub(r'<(/?)h4\b', r'<\1h3', h)

def retag(h: str, old: str, new: str) -> str:
    assert old in h, old
    return h.replace(old, new, 1)

# -------------------------------------------------------------------- shell
OGK = {"/privacy/": "home"}
NAV = [("travel", "Travel"), ("orchestration", "Orchestration"), ("sound", "Sound"), ("motion", "Motion"),
       ("games", "Games"), ("education", "Education"), ("products", "Products"), ("about", "About")]

# a page starts loading when a finger lands on its link (browsers that do not know this ignore it)
SPEC = json.dumps({"prefetch": [{"where": {"and": [{"href_matches": "/*"}, {"not": {"href_matches": "/*\\?*"}}, {"not": {"href_matches": "/*.php"}}]}, "eagerness": "moderate"}]})

def head(p: dict) -> str:
    url = SITE + p["path"]
    ld = "\n".join('  <script type="application/ld+json">\n  %s\n  </script>' % json.dumps(j, ensure_ascii=False, indent=2).replace("\n", "\n  ") for j in p["ld"])
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
  <title>{html.escape(p["title"])}</title>
  <meta name="description" content="{html.escape(p["desc"], quote=True)}">
  <link rel="canonical" href="{url}">
  <meta name="theme-color" content="#f7f4ee">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="alBaloo Studio">
  <meta property="og:title" content="{html.escape(p.get("og", p["title"]), quote=True)}">
  <meta property="og:description" content="{html.escape(p["desc"], quote=True)}">
  <meta property="og:url" content="{url}">
  <meta property="og:image" content="{SITE}/assets/og/{OGK.get(p["path"], p["path"].strip("/") or "home")}.jpg">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="{html.escape(p.get("og", p["title"]), quote=True)}">
  <meta name="twitter:card" content="summary_large_image">
{ld}
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="preload" as="style" href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,400;9..144,500&family=Instrument+Sans:wght@400;500;600&family=Vazirmatn:wght@400;700&display=swap" onload="this.onload=null;this.rel='stylesheet'">
  <noscript><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,400;9..144,500&family=Instrument+Sans:wght@400;500;600&family=Vazirmatn:wght@400;700&display=swap"></noscript>
  <link rel="icon" href="/favicon.ico" sizes="48x48">
  <link rel="icon" href="/assets/icon/favicon-96.png" type="image/png" sizes="96x96">
  <link rel="apple-touch-icon" href="/assets/icon/apple-touch-icon.png">
  <link rel="manifest" href="/site.webmanifest">
  <link rel="stylesheet" href="/styles.css?v={V}">
  <script type="speculationrules">{SPEC}</script>
</head>
<body>
'''

def header(active: str, home: bool, go: str = "/#order") -> str:
    """One menu for both sizes: a row of words on a computer, a full sheet of medallions on a phone."""
    icon = {w[0]: '<img src="/assets/img/%s" alt="" loading="lazy" width="240" height="240">' % w[3].replace(".webp", "-s.webp") for w in WORLDS}
    def link(s, l, cls=""):
        cls = " ".join(c for c in (cls, "on" if s == active else "") if c)
        return '        <a href="/%s/"%s%s>%s%s</a>' % (s, ' class="%s"' % cls if cls else "", ' aria-current="page"' if s == active else "", icon.get(s, ""), l)
    rows = [link(s, l, "nl-w" if s in icon else "") for s, l in NAV]
    rows.insert(len(rows) - 1, link("services", "Services", "nl-m"))
    links = "\n".join(rows)
    skip = '  <a class="skip" href="#worlds">Skip the flight</a>\n\n' if home else '  <a class="skip" href="#main">Skip to content</a>\n\n'
    return f'''{skip}  <header class="nav" id="nav">
    <div class="wrap nav-in">
      <a href="/" class="brand" aria-label="ALBAloo Studio, home"><img src="/assets/img/albaloo-wordmark-b.webp" alt="ALBAloo Studio" width="166" height="68"></a>
      <a href="{go}" class="nav-go">Start a project</a>
      <button class="nav-toggle" id="navToggle" aria-label="Menu" aria-expanded="false" aria-controls="navLinks"><span></span><span></span></button>
      <nav class="nav-links" id="navLinks" aria-label="Main">
{links}
        <a href="{go}" class="nav-cta">Start a project</a>
      </nav>
    </div>
  </header>

'''

def footer() -> str:
    w = "\n".join('          <li><a href="/%s/">%s</a></li>' % (s, l) for s, l, *_ in WORLDS)
    return f'''  <footer class="foot">
    <div class="wrap foot-grid">
      <div class="foot-brand">
        <p class="foot-line">The sweet sour cherry. Travel software, music, games and learning, built from code.</p>
        <div class="social">
          <a href="https://www.instagram.com/albaloostudio" aria-label="Instagram" rel="noopener"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="2" width="20" height="20" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r="1" fill="currentColor"/></svg></a>
          <a href="https://www.facebook.com/albaloostudio" aria-label="Facebook" rel="noopener"><svg viewBox="0 0 24 24" fill="currentColor"><path d="M24 12.07C24 5.44 18.63.07 12 .07S0 5.44 0 12.07c0 5.99 4.39 10.95 10.13 11.85v-8.39H7.08v-3.46h3.05V9.43c0-3.01 1.79-4.67 4.53-4.67 1.31 0 2.69.23 2.69.23v2.96h-1.51c-1.49 0-1.96.93-1.96 1.88v2.26h3.33l-.53 3.46h-2.8v8.39C19.61 23.02 24 18.06 24 12.07z"/></svg></a>
        </div>
      </div>
      <nav aria-label="Worlds">
        <h2>Worlds</h2>
        <ul>
{w}
        </ul>
      </nav>
      <nav aria-label="Studio">
        <h2>Studio</h2>
        <ul>
          <li><a href="/about/">About</a></li>
          <li><a href="/products/">Products</a></li>
          <li><a href="/services/">Services</a></li>
          <li><a href="/#order">Start a project</a></li>
          <li><a href="mailto:hello@albaloostudio.com">hello@albaloostudio.com</a></li>
        </ul>
      </nav>
    </div>
    <p class="foot-c wrap">&copy; 2027 alBaloo Studio. All rights reserved. <a href="/privacy/">Privacy</a></p>
    <a class="wrap foot-sign" href="/" aria-label="ALBAloo Studio, home"><img src="/assets/img/albaloo-signature-2.webp" alt="" width="1366" height="917" loading="lazy" data-sign></a>
  </footer>

  <script src="/script.js?v={V}" defer></script>
</body>
</html>
'''

def crumbs(label: str) -> str:
    return f'''    <div class="wrap crumbs-wrap"><nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a><span aria-hidden="true">/</span><span aria-current="page">{html.escape(label)}</span></nav></div>
'''

def bc(label: str, path: str) -> dict:
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
        {"@type": "ListItem", "position": 2, "name": label, "item": SITE + path}]}

ORG = {"@type": "Organization", "name": "alBaloo Studio", "url": SITE + "/"}

def webpage(p: dict, kind="WebPage", extra=None) -> dict:
    d = {"@context": "https://schema.org", "@type": kind, "name": p["title"], "description": p["desc"],
         "url": SITE + p["path"], "inLanguage": "en", "isPartOf": {"@type": "WebSite", "name": "alBaloo Studio", "url": SITE + "/"},
         "publisher": ORG}
    d.update(extra or {})
    return d

def cta(need: str, line: str, label: str) -> str:
    return f'''  <section class="sec cta-band">
    <div class="wrap cta-in" data-reveal>
      <div><h2 class="title title-s">{line}</h2><p class="sub">Tell us what you need and how to reach you. A person reads every request.</p></div>
      <div class="cta-btns"><a class="btn btn-primary" href="/?need={urllib.parse.quote(need)}#order">{label} <span aria-hidden="true">→</span></a><a class="btn btn-ghost" href="/services/">See all services</a></div>
    </div>
  </section>
'''

def more(current: str) -> str:
    cards = "\n".join(f'''        <a class="world" href="/{s}/">
          <img src="/assets/img/{ic.replace(".webp", "-s.webp")}" alt="" loading="lazy" width="240" height="240">
          <span class="world-n">{n}</span>
          <h3>{l}</h3>
          <p>{t}</p>
        </a>''' for s, l, n, ic, t in WORLDS if s != current)
    return f'''  <section class="sec sec-alt more">
    <div class="wrap">
      <header class="sec-head" data-reveal><p class="tag">The other worlds</p><h2 class="title title-s">Keep <em>exploring.</em></h2></header>
      <div class="worlds">
{cards}
      </div>
    </div>
  </section>
'''

def page(p: dict, body: str, active: str) -> str:
    m = re.search(r'class="btn btn-primary" href="(/\?need=[^"]+)"', body)   # the phone header orders what the page is about
    return head(p) + header(active, False, m.group(1) if m else "/#order") + '  <main id="main" class="page">\n' + body + '  </main>\n\n' + footer()

# -------------------------------------------------------------- world pages
def world_page(slug, label, sec_id, title, desc, need, cta_line, cta_label, ld_extra, tweaks=()):
    s = fix_links(section(sec_id))
    for old, new in tweaks:
        s = retag(s, old, new)
    s = as_h1(level_up(s))
    p = {"path": f"/{slug}/", "title": title, "desc": desc}
    p["ld"] = [webpage(p, "CollectionPage" if slug in ("sound", "games") else "WebPage", ld_extra.get("page")), bc(label, p["path"])] + ld_extra.get("more", [])
    body = crumbs(label) + s + "\n" + cta(need, cta_line, cta_label) + more(slug)
    return p, page(p, body, slug)

def svc(name, desc):
    return {"@context": "https://schema.org", "@type": "Service", "name": name, "description": desc, "provider": ORG, "serviceType": name}

PAGES: dict[str, str] = {}
META: dict[str, dict] = {}

def add(slug, p, h):
    PAGES[slug] = h; META[slug] = p

p, h = world_page("travel", "Travel", "travel",
    "Travel website and booking engine development — alBaloo Studio",
    "We design, code and run travel websites, cruise search, enquiry flows, partner widgets and agent panels for tour operators, agencies and cruise sellers worldwide. See three live samples.",
    "Travel website or booking engine", "Want a travel site or engine like these?", "Order a travel site",
    {"more": [svc("Travel website and booking engine development", "Websites, cruise and tour search, enquiry flows, embeddable partner widgets, apps and API access for tourism businesses around the world.")]},
    tweaks=[('<p class="tag">01 · Travel software</p>', '<p class="tag">01 · Travel software</p>')])
add("travel", p, h)

p, h = world_page("orchestration", "Orchestration", "pipeline",
    "Nine-agent content and growth pipeline — alBaloo Studio",
    "A pipeline of nine agents that scouts gaps, drafts sourced pages, audits them and reports every week, with a person approving everything before it goes live. Built for search and answer engines.",
    "Orchestration agents", "Want a pipeline like this for your content?", "Order an agent pipeline",
    {"more": [svc("Agent orchestration for content and growth", "A weekly pipeline of agents that finds gaps, drafts from your own catalogue, audits against your rules and reports, stopping at a person before anything goes live.")]})
add("orchestration", p, h)

p, h = world_page("sound", "Sound", "sound",
    "AI music from Persian myth: five artists, one album — alBaloo Studio",
    "Five AI-assisted artists — DAVAN, ROXANA, ARAM, XIROCCO and FRAVAR — and ARAM's album Karvan-e Seda, in production. Persian, Greek, Roman and Anatolian stories in music, composed with code.",
    "Music or film", "Need music or a film for your project?", "Order music or film",
    {"more": [{"@context": "https://schema.org", "@type": "MusicGroup", "name": n, "description": d, "url": SITE + "/sound/", "founder": ORG}
              for n, d in [("DAVAN", "Percussion-driven electronic on war-cry shouts and 808s."), ("ROXANA", "Persian and Turkish poetry over dance rhythms."),
                           ("ARAM", "Beatless, close-miked Persian instruments for deep focus."), ("XIROCCO", "Afro-Oriental house: desert wind, darbuka and chanted Arabic fragments."),
                           ("FRAVAR", "Songs and spoken word for freedom and human rights, set to the poets of Iran.")]]},
    tweaks=[('<p class="tag">03–04 · Sound &amp; motion</p>', '<p class="tag">03 · Sound</p>'),
            ('<div class="roster-artists" id="motion">', '<div class="roster-artists" id="artists" data-rail>')])
add("sound", p, h)

p, h = world_page("games", "Games", "games",
    "Games from real history: Persia at War and Karvansara — alBaloo Studio",
    "Persia at War, a draft-and-fight battler on 37 real battles, and Karvansara, a trading game that follows a family house for 700 years. Both are built from sources and in closed testing.",
    "A game", "Want a game built from sources?", "Order a game",
    {"more": [{"@context": "https://schema.org", "@type": "CreativeWork", "genre": "Strategy game", "name": "Persia at War", "description": "A draft-and-fight battler on real battles of Achaemenid, Parthian and Safavid Iran. In closed testing.", "author": ORG},
              {"@context": "https://schema.org", "@type": "CreativeWork", "genre": "Trading game", "name": "Karvansara", "description": "A trading game where your family's house survives 700 years, starting from Pera in 1275. In closed testing, built for phones.", "author": ORG}]})
add("games", p, h)

p, h = world_page("education", "Education", "languages",
    "FAlingua app: learn Persian, Turkish, Italian — alBaloo Studio",
    "FAlingua teaches a language by travelling its map: painted city maps, spoken lessons, pictures and stories, in Persian, Turkish and Italian. In closed testing with learners.",
    "Learning app", "Want a learning app of your own?", "Order a learning app",
    {"more": [{"@context": "https://schema.org", "@type": "CreativeWork", "genre": "Language-learning app", "name": "FAlingua",
               "description": "A language-learning app that teaches Persian, Turkish and Italian along painted city maps. In closed testing with learners.", "author": ORG}]},
    tweaks=[('<span class="wm">LinguaFA</span>.<br>', '<span class="wm">LinguaFA</span><br>')])
add("education", p, h)

# motion: built only from what exists (two motion portraits + the line on the home page)
motion_body = f'''  <section class="sec" id="motion">
    <div class="wrap">
      <header class="sec-head" data-reveal>
        <p class="tag">04 · Motion</p>
        <h1 class="title">Every song <em>gets a film.</em></h1>
        <p class="sub">Music videos and motion portraits for each artist, made with AI video tools and directed by hand. DAVAN and ROXANA already move; the other three artists have their faces and are next. The music itself is on the <a class="inline" href="/sound/">Sound page</a>.</p>
        <a class="chap-link order-link" href="/?need=Music%20or%20film#order">Order this <span aria-hidden="true">→</span></a>
      </header>
      <article class="feature" data-reveal>
        <div class="feature-frame"><video controls playsinline preload="none" poster="/assets/img/film-davan-poster.webp" src="/assets/film/davan-the-runner.mp4" aria-label="DAVAN, The Runner: short film"></video></div>
        <div>
          <p class="tag">Short film</p>
          <h2>DAVAN: The Runner</h2>
          <p>One man, one desert, twenty-six seconds. Portrait, body and landscape were generated shot by shot, then cut and titled in code. Made vertical, for the phone in a runner’s hand.</p>
          <p><a class="chap-link" href="/sound/#davan">Hear DAVAN <span aria-hidden="true">→</span></a></p>
        </div>
      </article>
      <div class="films">
        <figure class="film" data-reveal>
          <div class="film-frame"><video muted loop playsinline preload="none" data-lazy="/assets/film/davan-card-motion-m.mp4" poster="/assets/img/davan-portrait.webp" aria-label="DAVAN, motion portrait"></video></div>
          <figcaption><b>DAVAN</b><span>DA1 · The Runner. A motion portrait to match percussion-driven electronic music.</span></figcaption>
        </figure>
        <figure class="film" data-reveal>
          <div class="film-frame"><video muted loop playsinline preload="none" data-lazy="/assets/film/roxana-motion-m.mp4" poster="/assets/img/roxana-portrait.webp" aria-label="ROXANA, motion portrait"></video></div>
          <figcaption><b>ROXANA</b><span>RX1 · The Poet. A motion portrait for Persian and Turkish poetry over dance rhythms.</span></figcaption>
        </figure>
      </div>
    </div>
  </section>
'''
p = {"path": "/motion/", "title": "AI music videos and motion portraits — alBaloo Studio",
     "desc": "Music videos and motion portraits for every alBaloo Studio artist, made with AI video tools and directed by hand. See DAVAN and ROXANA in motion."}
p["ld"] = [webpage(p), bc("Motion", p["path"])]
add("motion", p, page(p, crumbs("Motion") + motion_body + cta("Music or film", "Need a film for your music?", "Order a film") + more("motion"), "motion"))

# ------------------------------------------------------------------- privacy
priv = """  <section class="sec">
    <div class="wrap prose">
      <p class="tag">Privacy</p>
      <h1 class="title">What we keep, <em>and why.</em></h1>
      <h2>When you send a request</h2>
      <p>The order form sends us what you type: what you need, your brief, budget and timing, your name, email, and your phone number and company if you give them. We use it to answer you and to do the work you ask for. It arrives in our mailbox, and a copy is kept on our web server, outside the public site, so that a mail fault cannot lose it. We do not sell it or pass it to advertisers.</p>
      <h2>When you visit</h2>
      <p>This site sets no cookies and runs no analytics or advertising scripts. Like any web server, ours writes routine access logs. To stop abuse of the form we keep a scrambled form of the sender\u2019s network address for about an hour.</p>
      <p>The typefaces load from Google Fonts, so your browser asks Google for the font files. The samples on the Travel page link to other sites, which have their own policies.</p>
      <h2>See it, correct it, delete it</h2>
      <p>Write to <a class="inline" href="mailto:hello@albaloostudio.com">hello@albaloostudio.com</a> and we will show you what we hold about you, correct it or delete it.</p>
    </div>
  </section>
"""
p = {"path": "/privacy/", "title": "Privacy: what alBaloo Studio keeps, and why",
     "desc": "No cookies, no analytics, no advertising scripts. What the order form collects, where it is kept, and how to have it corrected or deleted."}
p["ld"] = [webpage(p), bc("Privacy", p["path"])]
add("privacy", p, page(p, crumbs("Privacy") + priv, ""))

# --------------------------------------------------------------------- about
studio = fix_links(section("studio")).replace('<h2 class="title">Why <em>albaloo?</em></h2>', '<h2 class="title">Why <em>albaloo?</em></h2>')
studio = studio.replace('class="sec-head sec-head-c"', 'class="sec-head"').replace('class="sub sub-c"', 'class="sub"')
steps = re.search(r'<ol class="steps">.*?</ol>', SRC, re.S).group(0)
about_body = crumbs("About") + f'''  <section class="sec page-head">
    <div class="wrap">
      <header class="sec-head" data-reveal>
        <p class="tag">About the studio</p>
        <h1 class="title">One small studio. <em>One cherry, six worlds.</em></h1>
        <p class="sub">alBaloo Studio builds travel software and the agents that keep it found, composes AI-assisted music and film, makes games from real history and teaches languages along painted maps. Everything is made by the same small team with the same habit: start from a source, build it in code, check it twice.</p>
      </header>
    </div>
  </section>
''' + studio + f'''
  <section class="sec sec-alt">
    <div class="wrap">
      <header class="sec-head" data-reveal><p class="tag">How we work</p><h2 class="title title-s">From a brief to <em>working pages.</em></h2></header>
      <div data-reveal class="steps-wrap">{steps}</div>
    </div>
  </section>
''' + more("about") + cta("Something else", "Tell us what you are building.", "Start a project")
p = {"path": "/about/", "title": "About alBaloo Studio — travel software, music, games and learning",
     "desc": "A small studio that builds travel software and agent pipelines, composes AI music and film, makes games from real history and teaches languages on painted maps. Why albaloo, and how we work."}
p["ld"] = [webpage(p, "AboutPage", {"mainEntity": {"@type": "Organization", "name": "alBaloo Studio", "url": SITE + "/", "alternateName": ["Albaloo Studio", "آلبالو"],
           "slogan": "Where code meets mythology", "sameAs": ["https://www.instagram.com/albaloostudio", "https://www.facebook.com/albaloostudio"]}}), bc("About", p["path"])]
add("about", p, page(p, about_body, "about"))

# ------------------------------------------------------------------ products
def pcard(img, alt, meta, status, h3, text, href, cta_label, ar=None):
    return f'''        <article class="site" data-reveal>
          <a class="shot" href="{href}"><img src="/assets/img/{img}" alt="{alt}" loading="lazy" width="1200" height="750"></a>
          <div class="site-body">
            <p class="site-meta"><b>{meta}</b><span>{status}</span></p>
            <h3>{h3}</h3>
            <p>{text}</p>
            <a class="site-link" href="{href}">{cta_label} <span aria-hidden="true">→</span></a>
          </div>
        </article>'''
cards = "\n\n".join([
    pcard("lingua-pair.svg", "FAlingua and LinguaFA logos", "FAlingua", "In closed testing", "Learn a language by travelling its map",
          "Persian, Turkish and Italian, taught from the learner’s own language in graded levels, along painted city maps with pictures, sound, dialogues and stories.", "/education/", "About FAlingua"),
    pcard("paw-unit-immortal.webp", "A Persian Immortal from Persia at War", "Persia at War", "In closed testing", "A draft-and-fight battler on real battles",
          "37 real battles, 40 units, 14 arenas and 18 commanders across Achaemenid, Parthian and Safavid Iran. Cards never sell power, only looks and story.", "/games/", "About Persia at War"),
    pcard("kv-pera.webp", "Pera harbour in 1275, Karvansara", "Karvansara", "In closed testing · built for phones", "A trading game where your family’s house survives 700 years",
          "Open the old account books in Pera, 1275. Prices, roads and rivals are drawn from the historical record.", "/games/", "About Karvansara"),
    pcard("face-aram.webp", "ARAM, the Still One", "Karvan-e Seda", "Album in production", "The Caravan of Sound, seven journeys of Persian instruments",
          "ARAM’s album follows each instrument out of Persia, across the Silk Road and sometimes home.", "/sound/", "Hear the artists"),
    pcard("site-cruise24-me.webp", "Cruise24.me, a cruise site built by alBaloo Studio", "Travel software", "Three live samples", "Travel sites, search and booking engines",
          "Websites, cruise and tour search, enquiry flows, embeddable partner widgets, an agent reservation panel and open feeds, with apps and API access for tourism businesses worldwide.", "/travel/", "See the samples"),
    pcard("icon-orchestration.webp", "The nine-agent pipeline", "Agent pipeline", "Running weekly", "Nine agents, one weekly cycle",
          "Scouts find the gaps, writers draft from your own catalogue, auditors check, and a person approves every page before it goes live.", "/orchestration/", "Meet the pipeline"),
])
products_body = crumbs("Products") + f'''  <section class="sec">
    <div class="wrap">
      <header class="sec-head" data-reveal>
        <p class="tag">Products</p>
        <h1 class="title">What we have <em>built.</em></h1>
        <p class="sub">Our own products, each with its honest status, and the travel software and agents we also build for others. Unreleased things say so.</p>
      </header>
      <div class="sites">
{level_up(cards)}
      </div>
    </div>
  </section>
''' + cta("App or custom software", "Need an app or custom software?", "Start a project") + more("products")
p = {"path": "/products/", "title": "Products: FAlingua, Persia at War, Karvansara — alBaloo Studio",
     "desc": "The FAlingua language app, the games Persia at War and Karvansara, the Karvan-e Seda album, travel software and a nine-agent growth pipeline, each with its honest status."}
items = [("FAlingua", "/education/"), ("Persia at War", "/games/"), ("Karvansara", "/games/"), ("Karvan-e Seda", "/sound/"), ("Travel software", "/travel/"), ("Agent pipeline", "/orchestration/")]
p["ld"] = [webpage(p, "CollectionPage", {"mainEntity": {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "url": SITE + u} for i, (n, u) in enumerate(items)]}}), bc("Products", p["path"])]
add("products", p, page(p, products_body, "products"))

# ------------------------------------------------------------------ services
picks = re.findall(r'<label class="pick"><input type="checkbox" value="(.*?)"><span><b>(.*?)</b><i>(.*?)</i></span></label>', SRC)
assert len(picks) == 7, picks
srows = "\n".join(f'''        <article class="svc" data-reveal>
          <h3><a href="{NEED[v]}">{b}</a></h3>
          <p>{i}.</p>
          <p class="svc-links"><a class="chap-link" href="/?need={urllib.parse.quote(v)}#order">Order this <span aria-hidden="true">→</span></a><a class="svc-more" href="{NEED[v]}">Read more</a></p>
        </article>''' for v, b, i in picks)
services_body = crumbs("Services") + f'''  <section class="sec">
    <div class="wrap">
      <header class="sec-head" data-reveal>
        <p class="tag">Services</p>
        <h1 class="title">What you can <em>order from us.</em></h1>
        <p class="sub">Websites and engines, agent pipelines, apps, music and film, games and learning apps. Choose what you need, send a short brief, and a person replies by email, or calls you if you ask for a call. We will tell you honestly whether we are the right studio.</p>
      </header>
      <div class="svcs">
{level_up(srows)}
      </div>
    </div>
  </section>
  <section class="sec sec-alt">
    <div class="wrap">
      <header class="sec-head" data-reveal><p class="tag">How it works</p><h2 class="title title-s">Three steps, <em>no surprises.</em></h2></header>
      <div data-reveal class="steps-wrap">{steps}</div>
    </div>
  </section>
''' + cta("Something else", "Ready when you are.", "Start a project")
p = {"path": "/services/", "title": "Services: websites, agents, apps, music, games — alBaloo Studio",
     "desc": "Order travel websites and booking engines, agent pipelines, apps and custom software, music and film, games and learning apps from alBaloo Studio. Send a brief, or ask for a call."}
p["ld"] = [webpage(p, "CollectionPage", {"mainEntity": {"@type": "ItemList", "itemListElement": [
    {"@type": "ListItem", "position": i + 1, "item": svc(b, re.sub('<[^>]+>', '', t))} for i, (v, b, t) in enumerate(picks)]}}), bc("Services", p["path"])]
add("services", p, page(p, services_body, "services"))

# ---------------------------------------------------------------------- home
flight = fix_links(section("top")).replace('id="top" aria-label="alBaloo Studio: six worlds"', 'id="top" aria-label="alBaloo Studio: six worlds"')
HOPS = "".join(f'<button type="button" data-hop="{i + 1}" aria-label="Fly to {w[1]}"><i></i></button>' for i, w in enumerate(WORLDS))
flight = retag(flight, '      <div class="flight-hud"', f'      <div class="hops" role="group" aria-label="Six worlds">{HOPS}</div>\n      <div class="flight-hud"')
worlds = fix_links(section("worlds"))
worlds = re.sub(r'(<a class="world" href=")[^"]+(")', lambda m: m.group(0), worlds)
studio_home = fix_links(section("studio")).replace('</header>', '</header>', 1)
studio_home = studio_home.replace('<div class="pillars">', '<p class="fine-c" data-reveal><a class="chap-link" href="/about/">About the studio <span aria-hidden="true">→</span></a></p>\n      <div class="pillars">', 1)
order = section("order").replace('<a class="chap-link order-link" href="#order"', '<a class="chap-link order-link" href="#order"')
def stepped(h: str) -> str:
    """Three parts a phone can show one at a time; a computer shows them all."""
    h = retag(h, '        <fieldset class="fs">\n          <legend><span class="n">1</span>', '        <div class="fstep">\n        <fieldset class="fs">\n          <legend><span class="n">1</span>')
    h = retag(h, '        <label class="full"><span class="n">2</span>', '        </div>\n        <div class="fstep">\n        <label class="full"><span class="n">2</span>')
    h = retag(h, '        <fieldset class="fs">\n          <legend><span class="n">3</span>', '        </div>\n        <div class="fstep">\n        <fieldset class="fs">\n          <legend><span class="n">3</span>')
    h = retag(h, '        <p class="note">', '        </div>\n        <p class="note">')
    h = retag(h, 'autocomplete="tel"', 'autocomplete="tel" inputmode="tel" enterkeyhint="next"')
    h = retag(h, 'autocomplete="name"', 'autocomplete="name" autocapitalize="words" enterkeyhint="next"')
    h = retag(h, 'autocomplete="email"', 'autocomplete="email" inputmode="email" autocapitalize="off" spellcheck="false" enterkeyhint="next"')
    return retag(h, 'autocomplete="organization"', 'autocomplete="organization" enterkeyhint="send"')
order = stepped(order)

def poster(kind, href, name, line, status, pill, inner):
    """One frame for every work: same shape, picture edge to edge, no lettering on it. The name stands once, below."""
    return f"""          <article class="work" data-reveal>
            <a class="poster p-{kind}" href="{href}" data-pill="{pill}" aria-label="{name}: {pill.lower()}">
              <span class="p-art" aria-hidden="true">{inner}</span>
              <span class="p-go" aria-hidden="true">→</span>
            </a>
            <div class="work-cap"><h3>{name}</h3><span>{status}</span><p>{line}</p></div>
          </article>"""

def art(img, w, h, move):
    return f'<img class="a-{move}" data-move="{move}" src="/assets/img/{img}" alt="" loading="lazy" decoding="async" width="{w}" height="{h}">'

UNITS = "".join(f'<img src="/assets/img/paw-unit-{u}.webp" alt="" loading="lazy" decoding="async" width="480" height="650">' for u in ("immortal", "parthian", "sasanian", "safavid"))
col1 = "\n".join([
    poster("paw", "/games/", "Persia at War", "A draft-and-fight battler on 37 real battles, with sources.", "In closed testing", "See the game",
           f'<span class="a-frieze" data-move="frieze">{UNITS}</span>'),
    poster("c24", "/travel/", "Cruise24.me", "A cruise site whose sailings refresh from a daily inventory run.", "Live", "See the samples",
           art("screen-cruise24-me.webp", 1000, 1688, "screen")),
    poster("fal", "/education/", "FAlingua", "Learn Persian, Turkish or Italian by travelling a painted city.", "In closed testing", "See the map",
           art("map-kusadasi-long.webp", 840, 3360, "map")),
    poster("seda", "/sound/", "Karvan-e Seda", "ARAM’s album follows seven Persian instruments along the Silk Road.", "Album in production", "Hear the tracks",
           art("face-aram.webp", 420, 420, "drift")),
])
col2 = "\n".join([
    poster("eo", "/travel/", "ExploreOrient.com", "Request-based journeys through the Orient, on a quiet editorial site.", "Live", "See the samples",
           art("screen-exploreorient.webp", 1000, 2000, "screen")),
    poster("davan", "/motion/", "DAVAN", "War drums at running pace, with a short film, The Runner.", "Short film to watch", "Watch the films",
           '<video muted loop playsinline preload="none" data-lazy="/assets/film/davan-card-motion-m.mp4" poster="/assets/img/davan-portrait.webp"></video>'),
    poster("kv", "/games/", "Karvansara", "A trading game where your family’s house survives 700 years.", "In closed testing", "See the game",
           art("kv-han-l.webp", 1600, 893, "pan")),
    poster("at", "/travel/", "AmbienteTravel.com", "Four travel houses under one roof, for groups and the trade.", "Live", "See the samples",
           art("screen-ambientetravel.webp", 1000, 1984, "screen")),
])
tease = f"""  <section class="sec works" id="products">
    <div class="wrap">
      <header class="sec-head" data-reveal>
        <p class="tag">Products</p>
        <h2 class="title">Selected <em>works.</em></h2>
        <p class="sub">Live travel sites, a language app, two games, an album and a film, each with its honest status. <a class="inline" href="/products/">All products</a></p>
      </header>
      <div class="wall" data-rail>
        <div class="wall-col">
{col1}
        </div>
        <div class="wall-col wall-col-b">
{col2}
        </div>
      </div>
    </div>
  </section>
"""
MAKES = [("travel", "booking engines"), ("orchestration", "agent teams"), ("sound", "songs"), ("motion", "films"), ("games", "games"), ("education", "language apps")]
makes = "".join(f'<span class="mk"><img src="/assets/img/icon-{i}-s.webp" alt="" loading="lazy" width="240" height="240"><b>{w}</b></span>' for i, w in MAKES)
statement = f"""  <section class="make" id="make" aria-label="What we build">
    <div class="make-pin">
      <div class="make-red" aria-hidden="true"></div>
      <div class="make-copy">
        <h2 class="sr">We build {", ".join(w for _, w in MAKES[:-1])} and {MAKES[-1][1]} from code.</h2>
        <p class="make-line" aria-hidden="true"><span>We build</span><span class="mks">{makes}</span><span>from code.</span></p>
        <p class="make-end"><span>What shall we build for you?</span><a class="btn btn-paper" href="/#order">Start a project</a></p>
      </div>
    </div>
  </section>
"""
studio_home = retag(studio_home, 'class="sub sub-c"', 'class="sub ink" data-ink')
studio_home = retag(studio_home, 'class="sec-head sec-head-c"', 'class="sec-head"')
worlds = retag(worlds, '<div class="worlds">', '<div class="worlds" data-fly>')
home_meta = re.search(r'<meta name="description" content="(.*?)">', SRC).group(1)
p = {"path": "/", "title": "alBaloo Studio — Travel software, music, games and learning",
     "og": "alBaloo Studio — One cherry, six worlds, built from code", "desc": "alBaloo Studio builds travel websites and booking engines, runs nine-agent growth pipelines, makes AI-assisted music and film and games from real Persian history, and the FAlingua language app."}
org_ld = json.loads(re.search(r'<script type="application/ld\+json">\s*(\{.*?\})\s*</script>', SRC, re.S).group(1))
org_ld["@id"] = SITE + "/#org"
p["ld"] = [org_ld, {"@context": "https://schema.org", "@type": "WebSite", "name": "alBaloo Studio", "url": SITE + "/", "inLanguage": "en", "publisher": {"@id": SITE + "/#org"}}]
home = head(p) + header("", True) + "  <main>\n" + flight + "\n" + worlds + "\n" + tease + "\n" + statement + "\n" + studio_home + "\n" + order + "\n  </main>\n\n" + footer()
home = home.replace('class="foot-c wrap"', 'class="foot-c wrap"')
(ROOT / "index.html").write_text(home, encoding="utf-8")
META[""] = p

# ----------------------------------------------------------------------- 404
nf = """  <section class="sec">
    <div class="wrap">
      <header class="sec-head">
        <p class="tag">404</p>
        <h1 class="title">This cherry <em>has been picked.</em></h1>
        <p class="sub">There is no page at this address. Try one of the six worlds, or go <a class="inline" href="/">back to the start</a>.</p>
      </header>
    </div>
  </section>
"""
p = {"path": "/404.html", "title": "Page not found — alBaloo Studio", "desc": "There is no page at this address. Go back to alBaloo Studio, or pick one of its six worlds.", "ld": []}
h404 = page(p, nf + more(""), "").replace('<link rel="canonical" href="%s/404.html">' % SITE, '<meta name="robots" content="noindex">').replace("/assets/og/404.html.jpg", "/assets/og/home.jpg")
(ROOT / "404.html").write_text(h404, encoding="utf-8")
(ROOT / "site.webmanifest").write_text(json.dumps({"name": "alBaloo Studio", "short_name": "alBaloo", "start_url": "/", "display": "browser",
    "background_color": "#f7f4ee", "theme_color": "#f7f4ee", "icons": [{"src": f"/assets/icon/icon-{z}.png", "sizes": f"{z}x{z}", "type": "image/png"} for z in (192, 512)]}, indent=2) + "\n", encoding="utf-8")

# --------------------------------------------------------------------- write
for slug, h in PAGES.items():
    d = ROOT / slug; d.mkdir(exist_ok=True)
    (d / "index.html").write_text(h, encoding="utf-8")

order_urls = ["", "about", "products", "services", "travel", "orchestration", "sound", "motion", "games", "education", "privacy"]
sm = ['<?xml version="1.0" encoding="UTF-8"?>',
      "<!-- Generated by scripts/build-pages.py. lastmod is the build date of the page content. -->",
      '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
for s in order_urls:
    sm.append("  <url>\n    <loc>%s/%s%s</loc>\n    <lastmod>%s</lastmod>\n    <changefreq>monthly</changefreq>\n    <priority>%s</priority>\n  </url>"
              % (SITE, s, "/" if s else "", LASTMOD, "1.0" if not s else "0.8"))
sm.append("</urlset>\n")
(ROOT / "sitemap.xml").write_text("\n".join(sm), encoding="utf-8")

llm = ["# alBaloo Studio", "", "> A small studio that builds travel software and agent pipelines, composes AI-assisted music and film, makes games from real history and teaches languages along painted maps.", ""]
for s in order_urls[1:]:
    llm.append("- [%s](%s/%s/): %s" % (META[s]["title"].split(" — ")[0], SITE, s, META[s]["desc"]))
llm += ["", "Contact: hello@albaloostudio.com", ""]
(ROOT / "llms.txt").write_text("\n".join(llm), encoding="utf-8")
print("built", len(PAGES) + 1, "pages")
