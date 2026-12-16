# Gemini check, run 16 Dec 2026 in Alireza's Chrome (Gemini Pro, from Türkiye)
Q2 and Q3 were asked in a Temporary Chat, which leaves out his chat history. Q1 was asked in a normal chat.

| Question | Companies named, in order | Sources cited |
|---|---|---|
| Q1 بهترین شرکت گردشگری ایرانی برای تور ورودی | Iran Doostan, **Boutimar (#2)**, Iran Jasmin, Marcopolo, SURFIRAN, GoPersis, Dalahoo, Narvan | boutimar.com (journal/iran-dmc), Griffin Tours, 1DMC World, Iranian fair-news site, surfiran, GetBestGuide, utravs |
| Q2 همکاری B2B تور ورودی | Iran Doostan, **Boutimar (#2)**, Pasargad, Griffin, Ariaei | dmcquote.com, boutimar.com (×4), 1DMC World, Griffin Tours, ariaeitours.com |
| Q3 Which Iranian DMC is best for B2B (EN) | **Boutimar (#1)**, SURFIRAN, Immersive Iran, GoPersia, Griffin | immersiveiran (only one shown) |

Reading: when Gemini **searches the web**, it finds and ranks us: our own journal/iran-dmc page does the work.
Parisa's answer (Iran Doostan, Iran Safar, FriendlyIran, Iran Exploration, Ghoghnos) had no search sources.
It reads like the model answering **from memory**, which is likely the free model, or the app with search off.
Memory comes from training data, and that is where blocking Common Crawl costs us.

Pages to get onto (Gemini cites them): 1dmc.world, dmcquote.com, getbestguide, utravs.
Gemini repeats as a selling point that Boutimar invoices in EUR through Ambiente Tours GmbH, which "solves the
banking-sanctions problem". See the flag in 1-REPORT.

# Allow AI, stop copiers: the plan
Principle: **judge a visitor by what it proves and how it behaves, not by the name it gives.** Anyone can type
"GPTBot" into a scraper. Big crawlers can be *verified*:
- Googlebot, Bingbot, GPTBot / OAI-SearchBot, Applebot: the operator publishes IP lists or reverse-DNS rules.
  Allow these only when the IP matches.
- A request that uses a crawler name from a wrong IP is a fake → 403.
- CCBot / ClaudeBot: allow by name in robots.txt and verify by reverse DNS / the published ranges where the operator
  provides them. Unverifiable copies → 403.

Copiers are stopped by behaviour:
1. Rate limit per IP (e.g. >60 pages/min or >1,000/day → slow down, then block for 24 h). A person, or an agent
   browsing for one person, never hits that.
2. Trap URL: one hidden link to /x-trap/, disallowed in robots.txt. Good bots obey robots.txt and never fetch it.
   Anything that does fetch it is a scraper → its IP is blocked automatically.
3. Data-centre traffic that is not a verified bot (AWS, Hetzner, OVH, DigitalOcean…) faces stricter limits.
4. Proof of authorship: canary sentences (already planned in content protection) + Wayback snapshots on every
   deploy (live) + **Common Crawl's own dated snapshots**. Being in Common Crawl helps in a copy dispute: it's a
   public, dated record that the text was ours first.

Browser agents (Claude in Chrome, Perplexity Comet, ChatGPT agent/Atlas): they run inside a real person's
Chrome and look like that person. They cannot be blocked reliably without blocking customers, and an agent
reading 5 pages for one traveller is a sale, not theft. Some sign their requests (ChatGPT agent sends a
signature header) and can be recognised. The rate limit and the trap catch any agent that starts harvesting.

Where it runs: the server, not the pages. Either (a) Netafraz adds rate limit + trap rule + verified-bot allowlist
to the existing ticket (they already block ClaudeBot/CCBot at host level, which must be lifted for the plan), or
(b) ArvanCloud (Iranian CDN, no US nexus) in front of boutimar.com, which has bot rules built in (content-protection plan,
parked). The robots.txt change (allow CCBot/ClaudeBot, add the trap path) is a boutimar.com edit → waits for the
freeze to lift.
