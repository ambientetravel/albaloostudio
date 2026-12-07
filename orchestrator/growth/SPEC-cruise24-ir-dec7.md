# cruise24.ir — "cruise for individual travellers" spec (7 Dec 2026)

Owner: "Cruise24.ir storefront build" session. Live tree: /Users/alimozzy/cruise24.ir/ (NOT claude websitebuilder/cruise24-ir/). Approved by Alireza 7 Dec.

## Why
- boutimar.ir, cruise24.ir and cruisebaz all sell the same cruises to the same Farsi searchers and compete with each other. cruise24.ir sits at avg position 37 with 24 clicks in 3 months.
- Alireza's goal for cruise24.ir: reach individual clients all over Iran for cruise requests. So it stops being a third copy of the catalogue and becomes the simple shop for one person or one family.

## Work
1. **Positioning.** Homepage H1, title and meta: cruise for individual travellers and families, request in 1 minute. Remove or shorten anything that duplicates boutimar.ir's long editorial pages. Keep the catalogue but lead with the request.
2. **Short request form** on every sailing and every page: name, mobile, month, people (adults/children), departure city. Hidden page code `[C24-<page>]`. Honeypot spam field. Requests go to NikAfarid's quotes channel. Use the same inbox the site uses today: don't add a new recipient without telling the orchestration session.
3. **Prices in toman next to EUR/USD.** Only if there is a dated rate source already in the repo or feed. Show the date of the rate. If there is no source, keep the current currency and report it. Never invent a rate.
4. **"Cruise from your city" pages:** Tehran, Mashhad, Shiraz, Isfahan, Tabriz. Each page: how people from that city usually reach the ship (flight to Dubai / Istanbul, honest and with no invented fares or schedules), the next 6 matching sailings from the feed, and the request form. Unique text per city, not one template with the city name swapped.
5. **WhatsApp** links use whatsapp:// (wa.me dies in Iran without VPN). Prefill with the page code.
6. **No new outbound requests to CruiseHost.** Alireza wants zero extra daily calls. Build from the existing feed / boutimar.ir API.

## Rules
- Visa accuracy and «خلیج فارس» as on boutimar.ir. Never invent rate, date, inclusion or photo credit.
- Local proxy.php holds a dead key: never deploy it.
- Verify LIVE after deploy: homepage, one city page, the form (test to his own address only) and the WhatsApp deep link.
- cruise24-ir WARN PRs #7, #16, #24 (gate run #291): fix them yourself or close them.

## Report back
Commit shas, city pages live, whether toman pricing shipped or why not, live checks.
