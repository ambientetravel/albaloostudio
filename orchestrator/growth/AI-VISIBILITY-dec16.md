# Why Gemini leaves Boutimar off its shortlist (16 Dec 2026)

Trigger: Parisa asked Gemini (on her laptop, in Farsi) for the best Iranian inbound
operator and then the best one for B2B. Boutimar was not named either time. Only when
she asked "is Boutimar good?" did Gemini write about us. Its answer is the PDF
`~/Downloads/راهنمای جامع انتخاب تور اپراتور ورودی (Inbound) و همکاری B2B در ایران.pdf`.

## The short answer

**Gemini knows who we are. It just doesn't think of us.** Asked about Boutimar by name, it
gave the right phone, address, Telegram, Türkiye and Germany offices: all read from
boutimar.com. So the site is reachable and indexed (checked today: Googlebot and
Google-Extended get HTTP 200).

An unbranded question ("best Iran DMC") is answered from the pages that rank for that
question: listicles, TripAdvisor, DMC directories, trade-fair exhibitor lists. Boutimar
is on none of the ones that matter. The rivals Gemini named are on all of them, and have
been for 10–20 years. Gemini's own text gives the reason for Iran Doostan: "constant
presence at ITB and WTM".

## Seven reasons, with evidence

| # | Reason | Evidence (checked 16 Dec) |
|---|---|---|
| 1 | **Not in the lists AIs copy from** | "best Iran tour operators" pages: Pirsik's "Best Iran Travel Agencies 2026" (updated 28 Oct 2026), TripAdvisor "10 best Iran tours", evintra Iran DMCs, dmc.inside.travel (Pasargad), Rick Steves forum. Boutimar appears only on evintra. |
| 2 | **No TripAdvisor, no reviews** | Still no TripAdvisor listing (open since the 8 Nov audit). TripAdvisor holds a page-1 slot for every one of these queries, and Gemini leans on review counts for "best". |
| 3 | **The name is noisy** | Of 20 web results for "boutimar iran travel": 7 are other Boutimars (a Kurdish activist named Boutimar; a Tehran poetry publisher called Boutimar); 2 are a sanctions story (next row). Only 11 are us. |
| 4 | **A sanctions mention sits next to the name** | Carnival's 2014 SEC 10-Q, mirrored on UANI: Costa signed a sales agreement with "Boutimar Travel Co. Ltd … contrary to our compliance policy", ended 2014. Plausible (not proven) reason an assistant avoids *recommending* us as a B2B partner to foreign agencies. We can't remove it; we can only outweigh it. |
| 5 | **Our age is not corroborated anywhere else** | Gemini called us "younger and agile" and warned about capacity. We say "since 2001" only on our own site. No directory, Wikidata item or press piece states it, so the model treats us as new. |
| 6 | **Third-party profiles are thin or wrong** | tourismrendezvous lists Boutimar with Nepal trekking and a +977 phone. evintra profile is a stub. travelshopbooking has our tours but no company story. |
| 7 | **CCBot (Common Crawl) is blocked** | robots.txt (your 16 Nov policy) and the Netafraz host both block CCBot. Common Crawl is the main text source most language models are trained on. Blocking it keeps copiers out, but it also keeps Boutimar out of future models' memory. ClaudeBot is still blocked by the host. |

**Not the reason:**
- **Technical access.** Every Google, OpenAI, Perplexity and Bing crawler gets HTTP 200, and `llms.txt` is live.
- **Wikidata.** None of the rivals has an item either.
- **Language.** The Farsi web has no page at all on "best inbound operator for B2B". Gemini answered Parisa's Farsi question from English sources.

## What we know vs what we don't
- The PDF is a single answer. Gemini's answers change between runs and between accounts. From 1 Jan the monthly probe
  (`tools/ai_visibility.py`, now with Parisa's three questions) measures it the same way each month.
- I did not see which sources Gemini cited for Parisa. The Chrome prompt in the handoff folder reads them; those are the
  exact pages to get onto.

## The plan

### A. Off-site, his clicks (accounts / publishing under the company name)
1. **TripAdvisor owner listing** for Boutimar Travel (Tehran) + ask the last 20 inbound clients for a review.
   Biggest single lever for "best" questions. Chrome prompt ready.
2. **Google Business Profile**: it exists (Maps cid 8359459566014272168). Check it's claimed, category
   "Tour operator", description stating 2001 + IATA 33-213180, photos, and reviews.
3. **Wikidata item**: draft ready. Separates us from the other two Boutimars and states 2001 / IATA / Tehran to every
   AI that reads Wikidata (all of them).
4. **Trade fairs:** being listed as an exhibitor or co-exhibitor at ITB, WTM or ATM (Arabian Travel Market) is what
   the model credits Iran Doostan for. Even a shared stand under the Iran pavilion makes an exhibitor-list page. Decide for 2027.

### B. Outreach, drafted and not sent
- Pirsik: inclusion request for their 2026 list.
- dmc.inside.travel: DMC listing request.
- tourismrendezvous: correction (Nepal / +977 is wrong).
- evintra: profile update text.

### C. boutimar.com: queued (FROZEN until the Netafraz email)
Spec: `orchestrator/growth/SPEC-boutimar-com-ai-visibility-QUEUED.md`. Short version:
- State "since 2001, IATA 33-213180, N agencies served" (real number only) in the first lines of /about/ and
  /travel-agents/.
- **Fix /about/ structured data:** it lists Ambiente Tours GmbH and Ambiente Turizm as *subOrganizations* of
  Boutimar (i.e. owned by us). Your ATZ notes say the group link is branding only. See the flag below.
- sameAs cleanup: dmciran.ir now 301s to us (drop it); evintra URL redirects (use the final one); add
  TripAdvisor + Wikidata once they exist.
- A "Why agencies work with Boutimar" Q&A block on /travel-agents/ that answers the B2B question in the words
  agents use (FIT, small groups, net rates, response time, EUR invoicing), with FAQPage schema.

### D. Done today
- `tools/ai_visibility.py`: Parisa's three questions added to the boutimar.com probe (2 Farsi, 1 English), and the 7
  rivals Gemini named added to the rival list. The monthly run (1st of each month, 08:00 UTC) measures it.

## ⚠ Flag: your call, not acted on
Gemini's answer now tells anyone who asks that **Ambiente Tours GmbH (Rennerod) is Boutimar's EU office "for euro
contracts and ticketing"**, and Ambiente Turizm is its Türkiye arm. It read that from boutimar.com (/contact/,
/about/ and its schema). The same search page shows the SEC/UANI sanctions item. Together, that is a public link
from the EU and TR entities to an Iranian company in a sanctions context. It is the opposite of what the entity
separation is for. Options: leave as is; or (when the freeze lifts) describe the EU/TR offices as partners and remove the
subOrganization schema. A sanctions lawyer should weigh in. Not legal advice.
