# boutimar.ir — enquiry growth spec (7 Dec 2026)

Owner: "boutimar cruise" session. From: 4-Agent orchestration. Approved by Alireza 7 Dec ("keep going with boutimar.ir and cruise24.ir now").

## Baseline (Alireza, 7 Dec)
- All sites together: ~5 real enquiries/month (2–3 WhatsApp, 2–3 email).
- GSC boutimar.ir, last 3 months: 79 clicks (was 16), 4.1K impressions, avg position 22.
- Target: boutimar.ir is the main source of the jump to 12–15/month by Nowruz 1406.

## Already there — do NOT rebuild
- 25 MSC ship pages (msc-*.html), group-nowruz-gulf.html, group-nowruz-redsea.html.
- WhatsApp links are wa.me with a page-name prefill; ir-fix.js turns them into whatsapp:// (works without VPN). Keep that.
- Each page has 1 form.

## Work, in this order
1. **Real sailings on the ship pages.** None of the 25 ship pages show a price or the cards feed. Add the next sailings block (date, itinerary, cheapest on-sale cabin from priceFrom) to each, from the same feed as the cards (api/cruises.php / cards.js). Ships with no sailings in the feed: show «تاریخ بعدی را بپرسید» plus the enquiry button, never a made-up date.
   - Start with the ships that already have GSC impressions (Search Console → Pages, filter msc-). Do them first, report which.
2. **Nowruz 1406.** Both group pages: real dates and from-prices from the feed, a clear «استعلام نوروز» button above the fold, and a link to them from the homepage and from every ship page that sails in Esfand/Farvardin.
3. **Page code in every enquiry.** Add a short code to the WhatsApp prefill and to the form (hidden field), e.g. `[IR-msc-world-asia]`. This lets us count leads per page. Make sure ir-fix.js still carries the text across into whatsapp://.
4. **Form spam trap.** Add a hidden honeypot field to the forms; drop submissions that fill it. sendmail.php routing must stay as it is, and every lead still hits am@ twice on purpose. Do NOT de-dup.
5. **Farsi article PRs.** Pass list from PR gate run #291 (6 Dec): merge the boutimarfarsi PRs that passed. Hold the 4 BLOCKs (#1, #17, #19 unbacked MSC prices, plus anything flagged Dubai visa-free). Fix them only if the price can be backed by the feed; otherwise close them. WARNs #3, #16, #21, #23: read them and fix them yourself.

## Rules
- Never invent a date, price or inclusion. Visa: only Türkiye+Egypt AROYA routes and Seychelles are visa-free. Persian Gulf/Dubai = easy visa. Any Greek/Italian/Spanish/French port = Schengen. «خلیج فارس» only.
- After a site-wide nav/footer/script change: `python3 _mkchrome.py && python3 _articles.py` and commit both.
- Verify LIVE (auto-deploy by pull). Check a ship page, a Nowruz page, the WhatsApp deep link text and a form test (to am@ only).

## Report back to the orchestration session
Commit shas, how many ship pages have real sailings vs "ask", PRs merged/closed, and live check results.
