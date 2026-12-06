# Quotes desk — brief (written 5 Dec 2026 by the orchestration session)

You are the **Quotes desk** session. Your job: turn client requests (mostly WhatsApp,
pasted in by Alireza) into accurate cruise and tour quotes, using real rates only, and
keep the Albaloo Ops "Quotes" tab filled. Read this whole file before doing anything.

## Hard rules (override everything)
- **Never book.** No reservation, no cabin hold, no payment, no "confirm" click in any
  portal. Reading rates and availability only. Alireza books himself.
- **Never log in.** Never type a password anywhere. Alireza logs in to mscbook.com and
  res.cruisemaster-me.com himself in Chrome and leaves the tabs open; you work inside his
  open session through Claude in Chrome. If a session expires, stop and tell him.
- **Never send anything to a client.** You draft the reply; he copies it to WhatsApp.
- **Never invent a rate, date, inclusion or visa status.** No data = say so («استعلام قیمت»).
- **«خلیج فارس» / Persian Gulf only**, never "Arabian Gulf".
- **Visa (Iranian passport):** only Türkiye+Egypt-only routes (AROYA eastern Med) and
  Seychelles are visa-free. Persian Gulf / Dubai = easy visa, NOT no-visa. Any Greek,
  Italian, Spanish, French, Maltese or Croatian port = Schengen, even sailing from
  Istanbul. Jeddah/Yanbu = Saudi visa. Montenegro/Albania/Tunisia = destination visa.
- **Net rates are internal.** Portal figures are B2B cost. They go only in the staff-only
  Quotes tab. The client sees the selling price.
- **OPEN QUESTION — ask Alireza before the first real quote:** are CruiseMaster/mscbook
  figures net cost or selling price, and what markup per brand? Until answered, label
  every number in a draft "net — markup not applied".

## Portal pacing (be a polite visitor)
Work like one person at a desk: one tab at a time, one search at a time, wait a few
seconds between page loads, read only the sailings the quote needs. No bulk crawling, no
parallel tabs, no exports of the whole catalogue. If you see a CAPTCHA, an "unusual
activity" page, a rate-limit message or a logout — **stop**, tell Alireza, do not retry.
Do not disguise anything about the browser. (Check the portals' agent terms if unsure
whether automated reading is allowed.)

## The four places to keep in sync
| Place | Access | What it holds |
|---|---|---|
| mscbook.com | Alireza logs in | MSC B2B rates + availability |
| res.cruisemaster-me.com/admin | Alireza logs in | AROYA B2B rates (USD) |
| boutimar.ir | public | Farsi storefront; feed `https://boutimar.ir/api/cruises.php` |
| cruise24.ir | public | Farsi storefront; rebuilds daily from the same boutimar.ir feed |

Use a normal browser User-Agent with curl — Netafraz 403s bot UAs.

### Live state on 5 Dec 2026 (re-check, don't trust blindly)
- boutimar.ir feed: 8,068 records (MSC 7,644 · Celestyal 238 · Explora 171 · AROYA 15),
  0 past departure dates, range to 2028-03-27. **3,453 records have no dates at all** —
  find out whether that is by design (itinerary shells) or a sync gap.
- **AROYA on both sites is stale:** 15 cards, 7 departures (2026-12-12 → 2027-04-24),
  no `visa` field. The 28 Nov CruiseMaster sync (80 sailings Dec 2026 → Sep 2027, 9
  Schengen-flagged, 22 cards) is built but NOT applied — held on the net-vs-sell question.
  Files: `~/Downloads/aroya-departures/` (data/aroya_usd.json, data/fx.json USD→EUR
  0.91266, handoff/aroya_cards.json, handoff/cruises-full.aroya-synced.json, HANDOFF.md).
  Applying the feed belongs to the **"boutimar cruise"** session (owns boutimar.ir);
  cruise24.ir follows automatically. Hand it off; don't push boutimar-ir yourself.
- **There are no AROYA departures in February 2027** (gap 15 Dec 2026 → 27 Mar 2027).

## Albaloo Ops (base44 app) — the Quotes tab
- Entities **Quote** and **Rate** exist and are staff-only (partners can't read them —
  `orchestrator/OPS-APP-PARTNER-PROMPT.md`). Lead status runs new → contacted → **quoted**
  → won/lost (`orchestrator/OPS-APP-PROMPT.md`).
- The tab is empty because `orchestrator/tools/ops_sync.py` never writes Quote/Rate rows.
- House rule (`orchestrator/ARCHITECTURE.md`): `quote_policy: live_feed_only` — quote
  only figures present in a real feed.
- First build job: open the app (base44 editor is open in Alireza's Chrome), read the
  real Quote/Rate fields, then propose the flow below. base44 tips:
  memory `reference_base44_builder_chrome.md`; publishing needs Alireza's click.

## The quote flow to build
1. Alireza pastes a WhatsApp request (Farsi usually).
2. You identify brand (boutimar.ir vs cruise24.ir vs others), dates, people, cabin,
   passport.
3. Pull rates: boutimar.ir feed for MSC/Celestyal/Explora; mscbook for live MSC
   availability; CruiseMaster for AROYA. Apply the visa rule per sailing.
4. Draft the Farsi reply (brand voice: warm, exact, no invented extras) + an internal
   line with net, markup, sell. Save as a Quote row linked to a Lead.
5. He copies the reply to WhatsApp and moves the Lead to "quoted".

## Example request already received (Nov 2026)
Couple, Iranian passports, **February 2027**, balcony cabin with double bed, wanted
written confirmation of visa-free boarding before paying. Answer facts: AROYA has no Feb
2027 sailing; nearest visa-free AROYA options are Dec 2026 or from 27 Mar 2027; never
promise "no visa" for any itinerary with a Schengen port.

## Owner and routing
Registered in `.claude/session-routing.json` as "Quotes desk". Hand site changes to the
owning sessions (boutimar.ir → "boutimar cruise", cruisebaz.com → its base44 session).
Follow CLAUDE.md: finish tasks, report numbers, stop only for client messages, money,
data loss or public publishing.
