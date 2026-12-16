# boutimar.com: AI-visibility changes (QUEUED, do not ship until the freeze lifts)

boutimar.com is frozen until Alireza confirms Netafraz's written email has arrived.
Do not hand this to the boutimar.com session before then. Why: AI-VISIBILITY-dec16.md.

## 1. Corroborate age and scale in the first lines (Gemini called us "younger")
- /about/ and /travel-agents/: the first sentence states "Licensed Iranian tour operator and DMC since 2001,
  IATA 33-213180". Add a count of partner agencies or travellers only if Alireza supplies a real figure. Never estimate one.
- Organization schema (SiteSchema.astro): add `iataCode`-style identifier as `identifier`
  `{ "@type":"PropertyValue", "propertyID":"IATA", "value":"33-213180" }`; keep `foundingDate: '2001'`.

## 2. /about/ schema: subOrganization (HELD for his decision, see the flag in the report)
`src/pages/about/index.astro` lines 17-20 declare Ambiente Tours GmbH and Ambiente Turizm (foundingDate 2023)
as `subOrganization` of Boutimar. Per reference_atz_company the group link is branding only. If he chooses to
separate them, remove `subOrganization` and describe them on /contact/ as "partner offices", not "our EU office".

## 3. sameAs cleanup (SiteSchema.astro)
- Remove `https://dmciran.ir` (301 → boutimar.com/travel-agents/ since 2 Dec).
- evintra: use the final URL `https://www.evintra.com/profile/564/boutimar-travel-co-ltd-564/456/ir`
  (the current one 301s there).
- Add, once they exist: TripAdvisor listing URL, Wikidata `https://www.wikidata.org/wiki/Q…`,
  travelshopbooking supplier page `https://travelshopbooking.com/suppliers/boutimar-travel-co-ltd`.

## 4. /travel-agents/: "Why agencies work with Boutimar" Q&A (FAQPage schema)
Answer the B2B question in agents' words. Content must come from facts on the site or from him; no invented
claims. Questions:
- Do you work with FIT and small groups as well as series groups?
- How fast do you quote? (only if he gives a real SLA)
- Do you invoice in EUR, and from which entity? (wording depends on the decision in item 2)
- Which languages do your guides speak? (from the existing guides data)
- Which nationalities need a guide, and do you handle the visa authorisation code?
  (UK/US/CA rules: only from an official source, dated)

## 5. Farsi summary block on /travel-agents/
Two paragraphs in Farsi (`lang="fa" dir="rtl"`) stating the same facts. There is no Farsi page anywhere on the
web that answers "which inbound operator for B2B". Gemini answered Parisa's Farsi question from English pages.

## Verify after shipping
- Rich Results test on /about/ and /travel-agents/ (no errors).
- Re-run `ai_visibility.py --domain boutimar.com` from the workflow (dispatch) and compare with the
  Dec baseline.
