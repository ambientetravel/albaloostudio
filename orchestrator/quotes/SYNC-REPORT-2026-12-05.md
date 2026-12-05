# Quotes desk: four-source sync report, 5 Dec 2026

Sources, from most to least reliable (Alireza, 5 Dec):
mscbook.com (MSC, direct) and CruiseMaster (AROYA, direct) are **net** rates →
boutimar.ir feed (CruiseHost XML) → cruise24.ir (rebuilt from the boutimar.ir feed).

## What is wrong, worst first

1. **boutimar.ir prices are not "net + markup".** For the 5 MSC June 2027 sailings checked,
   the site "from" price is **below mscbook net on 3** (−€60, −€59, −€19 pp) and at most €50 above
   net on the others. If a client is quoted from the site, we lose money. Detail:
   `2026-12-05-msc-june-2027.md` §3.
2. **The AROYA February answer in the brief is wrong.** CruiseMaster (live, 5 Dec) lists
   **2 AROYA sailings in Feb 2027**: 2 Feb (4 N, Alexandria → Marmaris → Kuşadası → Istanbul) and
   27 Feb (7 N, Istanbul round trip via Alexandria, Marmaris, Kuşadası). Both carry **no published
   rate** ("–" in every cabin column), so they are on request, and both are Türkiye + Egypt only,
   so visa-free on the brief's rule. The gap is 3–26 Feb, not 15 Dec → 27 Mar. The sites show
   nothing between 15 Dec 2026 and 27 Mar 2027, but the 28 Nov CruiseMaster crawl has **32 sailings** in
   that window (Dec 6, Jan 13, Feb 2, Mar 11).
3. **AROYA on both sites is stale**, and worse than the brief says:
   - Sites: 15 cards, 7 dated departures (12 Dec, 15 Dec, 27 Mar, 3 / 10 / 17 / 24 Apr), price €690–849,
     no `visa` field. cruise24.ir API returns the same 7 (meta.total 7).
   - CruiseMaster 28 Nov crawl: 80 sailings (78 still in the future). **CruiseMaster live now says
     "46 itineraries, 139 sailings" for Aroya.** The 28 Nov crawl is already out of date, so the
     held `cruises-full.aroya-synced.json` should **not** be applied as is. It needs a fresh crawl first.
   - Live site price vs net: 12 Dec 7 N, site €690 "from" vs CruiseMaster Balcony $789 net
     (≈ €720). The €690 is the old July aroya.com Inside price; CruiseMaster sells no Inside.
   - 15 Dec card says "7 nights from Alexandria". CruiseMaster has both a 4 N and a 7 N on 15 Dec.
4. **Duplicate MSC cards on the sites.** 482 sailings (same ship, date, nights and itinerary)
   show as 2+ visible cards, 552 extra cards in all. Most carry different prices. Example: Orchestra
   12 Jun 2027 shows twice (MXPC1M0000355024 synced 18 Sep, MXPC1M0000363903 synced 18 Oct).
5. **283 visible cards have no `syncedAt`** (275 MSC, 7 Aroya, 1 Celestyal), and 404 visible cards
   were last synced more than 30 days ago. Of 2,492 visible: 978 ≤ 7 days old, 827 at 8–30 days,
   404 > 30 days, 283 unknown.

## What is fine

- Feed: 8,068 records (MSC 7,644 · Celestyal 238 · Explora 171 · Aroya 15). 5,715 departure dates,
  **0 in the past**, range 2026-12-05 → 2028-03-27.
- **The 3,453 records with no dates are by design, not a sync gap.** All 3,453 are `hidden: true`
  and none is shown. 3,274 are sailings that have already departed (the date code in `org` is
  before today). 171 are Dec 2026 departures (5–28 Dec) that dropped off sale. 8 are the old Oct–Nov
  AROYA shells. They only inflate the record count.
- 2,123 further hidden records are dedup losers (every one shares its `org` with a visible record).
- cruise24.ir mirrors boutimar.ir exactly: `book.cruise24.ir/proxy.php` returns meta.total **2,492** =
  boutimar.ir visible count, and 7 AROYA.

## Hand-off to "boutimar cruise" (sent 5 Dec)
Items 1, 3, 4 and 5 are feed fixes on boutimar.ir. They were handed to that session, not done here.

---

# Albaloo Ops: Quote + Rate (read 5 Dec 2026 from the base44 schema editor)

Both tables are **empty (0 rows)**.

**Rate** fields: property, supplier, item_type (hotel · transfer · guide · cruise · other),
item_name, city, season_from, season_to, unit (per person · per room · per night · per trip),
currency, net_price, source_file, verified (yes/no, default no), verified_by, verified_at, synced_at.

**Quote** fields: property, lead_source (text, "links to Lead.source"), client_name, travellers,
start_date, end_date, status (draft · sent · accepted · lost, default draft),
lines[] {day, rate_id, description, quantity, unit_price, total}, margin_percent, total_price,
currency, notes, created_by, synced_at.

## What a cruise quote needs that these fields lack

| Need | Gap | Proposed field |
|---|---|---|
| Link the quote to the actual lead | only `lead_source` text | `lead_id` (Lead reference) |
| Cabin grade per line | none | Rate.`cabin_category` (inside · oceanview · balcony · suite · yacht club) |
| Which sailing | `season_from/to` only | Rate.`ship`, Rate.`sail_date`, Rate.`nights`, Rate.`fare_code` (e.g. BLACK FRIDAY) |
| Price basis | `unit` lacks per-cabin | add unit `per cabin`, Rate.`occupancy` (default 2) |
| How long the rate holds | none | Rate.`valid_until`, Quote.`valid_until` |
| Flat markup (€84 / €117 pp) | only `margin_percent` | Quote.`markup_per_person`, Quote.`net_total`, Quote.`sell_total` |
| Sold out | none | Rate.`availability` (available · sold out · on request) |
| Visa answer per sailing | none | Quote.`visa_note` (Schengen / easy visa / visa-free) |
| Client text | none | Quote.`reply_fa`, Quote.`reply_en` (long text) |
| Source check | `source_file` | use `source_file` for "mscbook 2026-12-05", `verified=yes`, `verified_by=Quotes desk` |

## The flow

1. Alireza pastes the WhatsApp request into the Quotes desk session.
2. The Quotes desk reads net rates (mscbook / CruiseMaster, one tab, read only) and writes one **Rate**
   row per cabin category: `verified=yes`, with `source_file` naming the portal and date.
3. It builds the **Quote**: one line per offered cabin. `unit_price` = net pp; `markup_per_person`
   = 84 or 117; `sell_total`, `visa_note`, and `reply_fa` + `reply_en` hold the drafts above.
   `status=draft`.
4. Alireza reads it in the Quotes tab, copies `reply_fa` / `reply_en` to WhatsApp, and sets the Quote to
   `sent` and the Lead to `quoted`.
5. Partners never see Quote or Rate (staff-only, already enforced).

The rows get written through the same base44 REST path `ops_sync.py` already uses for other entities.
That needs the new fields first.

## base44 builder prompt (paste into the Albaloo Ops editor chat; publishing needs your click)

```
Extend two existing entities. Do not rename or delete any existing field, do not touch
permissions (Quote and Rate stay staff-only), and do not change any other entity or page.

Rate: add
- ship (text), sail_date (date), nights (number), fare_code (text)
- cabin_category (text; options: inside, oceanview, balcony, suite, yacht club)
- occupancy (number, default 2)
- availability (text; options: available, sold out, on request; default available)
- valid_until (date)
- add "per cabin" to the existing unit options

Quote: add
- lead_id (reference to Lead)
- markup_per_person (number), net_total (number), sell_total (number)
- valid_until (date)
- visa_note (text)
- reply_fa (long text), reply_en (long text)

On the Quotes tab: show client_name, property, start_date, sell_total, status and valid_until
in the list. On the quote detail, show reply_fa (right-to-left, Vazirmatn) and reply_en, each
with a Copy button, and a button "Mark as sent" that sets status=sent and sets the linked
Lead's status to quoted. Net figures (lines.unit_price, net_total, markup_per_person) are shown
only to admins.
```
