# دریانامه hub — handoff

Owner: Alireza Mozaffari · Ambiente Turizm, Kuşadası. Architecture credit: Albaloo Studio — albaloostudio.com.
Owning session: "Daryanameh Farsi cruise domain brainstorm" (session title predates the rename) (see `.claude/session-routing.json`).

## What this is

A static Farsi cruise media site plus PWA, generated from JSON content.

**Scope, decided 8 Oct 2026: a magazine of the waters, not of the cruise industry.** Sections are topics — اقیانوس‌ها و دریاها · قطب‌ها · رودها · سفر دریایی · گفت‌وگو · یادداشت · مدرسهٔ کروز — and cruising is one of them. The atlas (`content/atlas.json`, 16 entries: 5 oceans, 5 seas, Antarctica, 5 rivers) carries numbers with a `source:` line each; keep that discipline. Facts were taken from English Wikipedia on 8 Oct 2026; where sources disagree (Nile and Amazon length, Pacific area) the entry gives a range, not a pick.

**Name, decided 8 Oct 2026: «دریانامه» / Daryanameh — final.** Descriptor: «مجلهٔ فارسیِ دریاها، اقیانوس‌ها و رودها» (`site.json`). The English Substack trade wire is **Daryalog** (a ship's log; "from the publishers of Daryanameh"). Domain: daryanameh.com (not yet registered). Telegram: t.me/daryanameh (placeholder — whether the handle is free is unverified: t.me was unreachable from the build container; check and claim it before launch). The git branch is still called `cruisenameh-hub`; the directory is `daryanameh-hub/`.

**Editorial position, decided 23 Sep 2026.** Daryanameh is Farsi-first and stays that way. Most
Iranian magazines that reach abroad publish in English for a different reader — Aleph in Canada, Trend
for the elite inside Iran. This one goes the other way: the cruise, sea and river subject treated in a
purely Persian manner, with as much content in Farsi as can be made. English exists in the project only
as a separate weekly trade wire for the cruise industry, sold on Substack — a second, smaller product
for people who cannot read the magazine. It is never a translation of the magazine and the magazine is
never translated into it. One paid door per audience: Farsi readers pay on the site, English readers pay
on Substack, nothing is for sale in both. Same stack as cruise24.ir and
boutimar.ir (flat HTML on DirectAdmin), so the same deploy process.

    python3 build.py           # content/ + templates/ + static/  ->  public/   (102 pages today)
    python3 build.py --check   # house rules: «خلیج فارس», no "visa-free" on easy-visa ports
    node tools/og.mjs          # share cards for new articles; then build again
    node tools/shots.mjs out/  # icons, screenshots through the scroll film, real offline test

Deploy: upload the contents of `public/` to the document root of daryanameh.com, **including the hidden `.htaccess`** (https, compression, caching, the 404 page, and the headers the feed and the partner widget need). Verify with
`curl -sI https://daryanameh.com/manifest.webmanifest` (200) and `curl -sI .../sw.js` (200, served from root).

## Adding content — this is the "where do I insert" answer

Every collection is one file in `content/`. Add an object, rebuild, deploy.

| File               | Section                        | Fact keys used in the sidebar                                   |
|--------------------|--------------------------------|-----------------------------------------------------------------|
| ports.json         | بندرنامه                       | country, terminal, walkable, visa, distance_city, unesco_nearby |
| ships.json         | کشتی‌نامه                      | line, year, gt, length_m, guests, cabins, class                 |
| river-ships.json   | کشتی‌های رودخانه‌ای            | line, year, river, length_m, guests, cabins                     |
| lines.json         | خطوط کروز                      | hq, founded, fleet_size, style, iranian_passport                |
| rivers.json        | رودخانه‌ها                     | length_km, countries, season, classic_route                     |
| river-ports.json   | شهرهای رودخانه‌ای              | river, country, dock, unesco_nearby                             |
| excursions.json    | گشت و اقامت کوتاه              | port, duration, type, distance                                  |
| unesco.json        | میراث جهانی نزدیک بندرها       | country, inscribed, nearest_port, distance                      |
| hotels.json        | هتل‌ها                          | chain, city, near_port, opened                                  |
| landmarks.json     | مکان‌های تاریخی                | country, nearest_port, distance, era                            |
| gatherings.json    | نوروز و گردهمایی‌ها            | season, status, city  (+ optional `cta`)                        |
| didyouknow.json    | «می‌دانستید؟» slider           | text, link                                                      |
| glossary.json      | واژه‌نامه                      | term, def                                                       |
| articles/*.md      | مجله                           | front matter: title, date, kicker, summary                      |
| news/*.md          | اخبار                          | front matter: title, date, category, summary, **source**        |

Item shape (all collections):

    {"slug": "kusadasi", "title": "کوش‌آداسی", "latin": "Kuşadası", "kicker": "ترکیه · دریای اژه",
     "summary": "one line", "body": ["paragraph", "paragraph"], "facts": {...},
     "related": [{"collection": "unesco", "slug": "ephesus"}],
     "image": {"src": "/img/ports/kusadasi.jpg", "alt": "", "credit": "photographer / licence"},
     "offline": true}

`image` is optional; without it the page shows a colour field. Never fill `credit` with a guess: a photo with
no known credit does not go up. `offline: true` adds the "ذخیره برای خواندن روی کشتی" button (ports have it).
New collection: add a row to `content/collections.json` and a file with the same slug; nav is in `site.json`.

## The front page, the photographs, the film (changed 26 Dec 2026)

The owner's note: "more like a magazine and online articles about sea and cruise and river cruises, not like
travel agency and cruise seller websites". So:

- **No prices, no sailings.** `/offers/`, `content/offers.json`, `static/js/offers.js` and the live feed are gone.
  The house partners are one labelled «آگهی» line in the footer. `/visa/` stays, as reference, out of the menu.
- **Front page** = `templates/front.html` + `static/css/front.css`. What leads is `content/issue.json` → `front`
  (`lead`, `side`); every other row fills itself from its section, and no story appears twice.
  `note` is the short "about this magazine" box.
- **River cruise** (`/river-cruise/`) is a section like the others: put `section: river-cruise` in an article.
- **The porthole film, the dive and the globe** moved to `/deep/` (`templates/deep.html`, `home.css`, `sea.js`,
  `globe.js`, `home.js`). The front page links to it and loads none of it.
- **Photographs**: `photos.json` maps a page (`journal/<slug>`, `ports/<slug>`, `atlas/<slug>`, …) to a file on
  Wikimedia Commons. `python3 tools/photo.py` fetches the file and copies photographer and licence from its own
  page (Wikimedia asks for a contact address: `COMMONS_CONTACT=… python3 tools/photo.py`); only public domain, CC0, CC BY and CC BY-SA are accepted. Inside an article write `![](photo:NAME)` with an
  `inline/NAME` entry. Credits print under the picture and on `/credits/`. An entry not fetched yet is not shown:
  the page keeps its illustration (`tools/art.mjs`, list `ART` in `build.py`) or its map.
- A photo of your own: put `NAME.webp` (1600 px) and `NAME-800.webp` in `static/img/ph/` and write the entry by hand
  with `file`, `w`, `h`, `alt`, `artist`, `license`, `page`.

## The news desk

`content/news/*.md`, newest first, built to `/news/` and `/news/<slug>/`. Front matter:

    ---
    title: one sentence
    date: 2026-09-06
    category: مسیرها | بندرها | کشتی‌ها | ویزا | ایمنی
    summary: two sentences — what happened and why it matters to a Farsi reader
    source: whose fact this is          # REQUIRED
    source_url: https://...             # optional
    related: ports:kusadasi, lines:aroya
    ---

**A news item without a `source:` line is not published.** Same discipline as an offer
needing `verified_on`: we report other people's facts, so every item says whose fact it
is. The build prints what it held back — watch for `news held back (no source: line)`.
`content/news/_example.md` is the writer's template; files starting with `_` are skipped.

`related:` is `collection:slug` pairs. Use it — a route story that lands the reader on the
port and line pages is the whole reason the news desk sits next to an encyclopaedia.

Body Markdown supports `## heading`, `- list`, `**bold**`, `[link](/path)`, plus three
magazine devices: `> line` is a pull quote, `---` is a chapter rule, and
`![alt](/img/x.webp "credit")` is a full-bleed figure. The last one takes a real credit or
no credit — never a guessed one.

## Syndication — the news column on other sites

Built at every build, no server involved:

- `/news/feed.json` — headline, summary, date, category, source, canonical URL
- `/news/feed.xml` — the same as RSS
- `/embed/news.js` — a drop-in column for a partner site:

      <script src="https://daryanameh.com/embed/news.js" data-count="5"></script>

  Optional: `data-category`, `data-theme="dark"`, `data-title`. No cookies, no dependencies.

Two rules built into it. **Teasers only, never full text** — the canonical copy stays here
so search engines never have to choose between us and a partner. **No prices in the feed** —
a stale rate republished on someone else's site under our name is the one mistake the
masthead cannot absorb.

This is *not* the offers widget. That one is white-label because it runs as the agency; this
one carries the دریانامه name, because a wire item is worth nothing without attribution.
Keep them in separate files so nobody merges them.

## Dates — both calendars, always

`jalali.py` converts Gregorian to Solar Hijri with no dependencies (Pournader/Toossi, the
jalaali-js algorithm). `templates/_date.html` is the single partial every date goes through:
Jalali in the reading weight, Gregorian under it in muted type, ISO Gregorian in the
`datetime` attribute so feeds and search engines are unaffected.

    {% with d=item.date, compact=True %}{% include "_date.html" %}{% endwith %}

Omit `compact` for the stacked form used in the news wire. Two traps if you ever touch
`jalali.py`: the algorithm needs division that **truncates toward zero** (Python's `//`
floors and will shift dates by a whole year), and the previous-year branch uses the leap
flag of the year being *left*, not entered. Both were live bugs during the build. It is
verified against nine reference dates and a day-by-day scan from 1990 to 2050.

## The interactive feature, `/deep/` (was the front page until 26 Dec 2026)

Alireza asked for the idea of the Aerive template (an aircraft window you scroll through) carried over to a
ship. The template's terms give no right to reuse its code or pictures, so **only the idea and the
choreography were taken; every line of code, picture and word here is ours.**

Order: porthole → through the glass → half under water → down to the deepest point of each sea → the globe with
the dossier → a list of further reading.

| File | What it does |
|---|---|
| `static/js/home.js` | the scroll film: one loop, all timings at the top |
| `static/js/sea.js` | the moving sea, drawn live (WebGL); a still picture where that is missing |
| `static/js/globe.js`, `static/data/land.json` | the globe; coastlines from Natural Earth (public domain), made by `tools/land.mjs` |
| `static/css/home.css` | this page only; everything shared is in `hub.css` |
| `locator.py`, `places.json` | the map at the head of every place. **A new port, city or sea needs a line in `places.json`**: `"ports/slug": [longitude, latitude, zoom]`; `--check` lists what is missing |
| `tools/render/` | the 3D scenes behind the pictures (Blender). Credit: «تصویرسازی سه‌بعدی: دریانامه» |
| `tools/og.mjs` | the card a link shows in Telegram and WhatsApp |

- The depths in the descent are read from `content/atlas.json`, not typed into the page.
- Without JavaScript or with reduced motion the page is a finished still page with everything on it. Keep it so.
- Fonts are served from the site (Vazirmatn, Markazi Text, Cormorant Garamond, all open licence). The masthead
  is Gulzar, a Nastaliq; `gulzar-brand.woff2` holds only the letters of «دریانامه» and cannot set anything else.
- Every asset address carries a hash of its content, so a new deploy is seen at once.
- `issue.json` has one new optional key, `dossier.places` (which place the globe shows for each story).

## The quay → cabin film (inside the Istanbul article)

`static/img/scene-{galataport,ship,balcony,cabin}.webp` are the four hero scenes (1600×900, VP8 WebP,
55–166 KB each). They are AI-generated with Higgsfield (nano_banana_pro, 16:9) on 6 Sep 2026 and every scene
carries the credit «تصویر تولیدشده با هوش مصنوعی (Higgsfield)» in `site.json` → `hero.scenes[].credit` — keep
the credit if the images stay, change it if they are replaced with licensed photographs. The build sandbox
cannot reach the Higgsfield CDN, so the files were moved through the Higgsfield sandbox as base64 chunks and
md5-checked on both ends; if you regenerate, do it from a machine with normal egress.
Shot list, should you reshoot with a camera: (1) Galataport quay at dusk with a ship moored, (2) the ship's
side, rows of balconies, from the quay, (3) a balcony looking through the open door, (4) the cabin interior
with the sea in the glass. Same file names, or edit `site.json` → `hero.scenes`, and the film works unchanged.
The engine is `static/js/story.js` (no library; a sticky stage scrubbed against scroll with damping).
`prefers-reduced-motion` and no-JS get the cabin scene and the full interface immediately.

## PWA

`manifest.webmanifest`, `sw.js`, `precache.json` (written by the build). Verified in Chromium with the server
killed: a saved port guide opens, an unsaved page shows the offline screen. iOS installs via Share → Add to
Home Screen; Android prompts. Store wrappers (Capacitor, Cafe Bazaar, Myket) are a later step.

## Commercial page and distribution (13 Oct 2026)

- **Rates approved** by Alireza, 13 Oct 2026. They live in `content/advertise.json` and render at
  `/work-with-us/` («همکاری با ما»), linked from the footer, the menu's extra links, the policy page
  and search. That file is commercial, owned by Alireza, not by the content owner (see CLAUDE.md).
  `--check` fails on a rate row with no price.
- The page quotes rates per thousand readers and never an audience size: there is none measured yet.
  The diaspora line cites the foreign ministry's 2021 figure (4,037,258), not the 7 million in
  circulation, which has no source we could find.
- **Contact address missing.** `site.json` → `channels.partners_email` is unset, so the page says
  the address comes after the domain is registered; the build prints a note until it is set.
- **Distribution decision:** the Farsi weekly letter goes on Substack, free for everyone, with a
  paid tier for the diaspora (€5 / €48 / €120 founding). The planned €24 site membership is
  dropped, so nothing is sold in two places. Daryalog (English) also on Substack. Before the paid
  tier opens: confirm Stripe payouts (Türkiye has not been a Stripe country) and test Farsi
  right-to-left in a free test publication. The full case is in the "Daryanameh Channels and
  Rates" brief.

## How articles reach Substack (12 Dec 2026)

- **Rule:** the site publishes first and stays the home. Substack carries the same piece to inboxes
  and the Substack app; every post ends «این نوشته نخست در دریانامه منتشر شد» with the link.
  Long reads stay free in both places, because reach is what sponsors pay for. The paid diaspora
  tier (when payouts are solved) sells extras, not the articles.
- **Thursday letter:** the newest long read in full, the week's news as linked headlines with
  their sources, one «می‌دانستید؟» fact, and a sponsor line to fill or delete.
- **Tool:** `python3 tools/substack_kit.py [--letter YYYY-MM-DD]` writes
  `distribution/substack/` (gitignored): one ready-to-paste page per long read, the letter draft,
  and an index. Copy buttons for title, subtitle, and body as rich text. Links and images are
  absolute to daryanameh.com, so images only appear in Substack once the site is live there. It
  runs the Persian Gulf check on everything it writes, and when the news desk has nothing from
  the past week it says so in an editor's note instead of passing old news off as new.
- **Site:** `site.json` → `channels.substack` (empty). Set it to the publication's address and
  both sign-up forms (home, and the new box at the end of every long read) send the reader to
  `<address>/subscribe` with their email filled in. Whether Substack fills the email in was not
  verifiable from here (substack.com blocked); the reader lands on the sign-up page either way.
  While it is empty there is no form at all.
  It used to say «ایمیل ثبت شد» while saving nothing; that is gone.
- **Feed:** `/journal/feed.xml`, full text of every long read with absolute links and the
  «نخست در» line, RFC 822 dates (the news feed's dates were fixed to the same format). For feed
  readers, Google News, Flipboard, and any platform that imports by RSS.

## The balcony film (24 Oct 2026)

- The «بالکن» chapter of the quay → cabin film (top of `/journal/istanbul-az-eskele-ta-kabin/`)
  is now moving footage, not the AI still. Source: the cruise24.me hero
  (`main:cruise24-me/media/hero-balcony-1920.mp4`), which is Explora Journeys' own hero film,
  trimmed there to open on the balcony. Here: its first shot only (0–2.80 s), played forward then
  back so the loop has no jump; trimmed and resized, no colour change. `static/video/scene-balcony`
  `.webm` 177 KB, `.mp4` 211 KB, poster `img/scene-balcony-film.webp` 27 KB.
- It plays only while the scene is on screen, never on Save-Data, and is never fetched with
  reduced motion or without JavaScript (those readers never see that scene). The service worker
  leaves video requests to the browser so range requests work.
- Credit «فیلم: Explora Journeys» rides inside the scene; the AI credit is hidden while it plays.
  `--check` fails on a hero scene with a missing file, no credit, or a film with no `source` note.
- **Rights are not confirmed.** Same question as cruise24.me HANDOFF item 3: nobody has seen the
  agreement behind "used with permission of the line". An editorial magazine is a different use
  from an agency promoting the line. Confirm before daryanameh.com goes live; to revert, point
  the balcony scene back at `img/scene-balcony.webp` (kept) and delete its `video` and `source`.

## After the independent review (26 Dec 2026)

A fresh reviewer's verdict: the design is ahead of the writing. What changed on the build side, and the rules it left:

- **«بدون ویزا» now asks which line, not only which ports.** The offers page that needed it is gone; the rule stays for
  anything that ever labels a sailing: free only for Seychelles-only routes or AROYA's Türkiye/Egypt routes; the same ports
  on any other line are «نیازمند بررسی». The shared `cruise24-ir/_visa.py` is untouched and still answers
  «free» from ports alone, so cruise24.ir may have the same gap. That is its own session's call.
- **`/visa/` is grouped by country** from `PORT_COUNTRY`. A port added to the shared list and not to that map
  still shows, under «دیگر», and the build prints it.
- **An entry without `body` has no page.** It is a row, with an `id`, in its list. Write a `body` and the page
  appears; links written as `/coll/slug/` are pointed at the row meanwhile. 61 of 122 are rows today.
- **Department pages are gone** (`/waters/`, `/journeys/`, `/destinations/`, `/vessels/`); `/guides/` does their job.
- **A section with fewer than three pieces leaves the menu** and returns by itself. Sections also list their atlas or port entries.
- **Read time shows from three minutes up.**
- **Front page:** the opening film is 5 screens on a desktop and 4.2 on a phone (was 7.6 and 6.4), with a visible
  way past it, and the menu returns on upward scroll. The sections accordion and the clocks are gone: they
  showed the same ten stories a third time.
- **`/policy/` says who publishes this**: a travel agency in Kuşadası.
- **`drafts/`** is outside the build: a sourced long piece and the editorial list for Golbarg.

## Not done, deliberately

- Port/article photographs. Only the hero scenes exist (three AI-generated stills and the Explora balcony film, all credited); places show a map, ships and lines show their name on a night horizon, until licensed photos exist.
- Newsletter: goes to Substack once `channels.substack` is set; until then there is no form, only a line saying the letter starts with the first issue.
- Telegram: the handle `t.me/daryanameh` is not claimed, so no page links to it. Once it is, add `"telegram_live": true` to `site.json` → `channels`; the link and the «پرسش شما» column come back.
- Responsible editor: `site.json` → `kunye.responsible_editor` is a placeholder in brackets, so the footer leaves the line out until a real name is there.
- Podcast section says «به‌زودی».
- News is three seed items only; the desk needs 3–6 a week to do its job.
- No Jalali date *input* — front matter dates are ISO Gregorian and converted for display.
- Domain not registered; nothing deployed.
- `/work-with-us/` has no contact address until `channels.partners_email` is set.
- Explora rights for the balcony film unconfirmed (see above).

## Parked ideas

- **More Caspian and Persian Gulf stories** (parked 13 Oct 2026, Alireza). The two
  seas we share deserve a run of their own, not one atlas entry each. Starting
  points already in `content/atlas.json`: Caspian (largest enclosed body of water,
  ~28 m below sea level, a third of seawater's salinity, Volga ~80% of inflow,
  six sturgeon species, Caspian seal down to under 10% of a century ago) and
  Persian Gulf (50 m average depth, 90 m max, saltier than the ocean, ~7,500
  dugongs, pearl oysters). Candidate pieces: the Caspian seal; sturgeon and
  caviar; why the Caspian level moves; pearling in the Persian Gulf; the dugong;
  Hormuz, Qeshm and the islands; the Sea of Oman as the deep door. Same rule as
  the atlas: every number with a source line, ranges where sources disagree.
