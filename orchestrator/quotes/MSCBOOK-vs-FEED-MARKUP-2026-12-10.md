# mscbook.com vs boutimar.ir / cruise24.ir feed — what markup brings the sites to mscbook level
NikAfarid · 10 Dec 2026 · INTERNAL

## Sample
- mscbook.com (DE, agent login), 2 adults, cruise only incl. hotel service charge, "best price" per cabin ÷ 2 = per person.
  Months searched: Jan, Apr, Jun, Aug 2027 → 1,003 priced sailings.
- Feed: boutimar.ir/api/cruises.php (CruiseHost, same data as book.cruise24.ir), visible MSC sailings, price = per person, cheapest cabin, two sharing.
- Matched on ship + date + nights (+ embark port when ambiguous): 739 sailings. 21 dropped as likely mis-matches (ratio <0.75 or >1.6) → 718 used.

## Result
mscbook ÷ feed: **median 1.096 (+9.6%)**, mean 1.101. Middle half of sailings: +1% to +17%.

| Rule for the sites | Median error vs mscbook | Within ±5% | Within ±10% | Site >2% BELOW mscbook |
|---|---|---|---|---|
| feed as-is | −8.8% | 29% | 52% | 73% |
| feed +8% | −1.5% | 34% | 75% | 46% |
| **feed +9%** | **−0.5%** | 34% | **76%** | 43% |
| feed +10% | +0.4% | 36% | 64% | 41% |
| feed +12% | +2.2% | 39% | 64% | 35% |
| **≤60 days out: +0%, later: +11%** | **0.0%** | **49%** | **76%** | 40% |

By time to departure (the strongest pattern):
| Departs in | n | mscbook ÷ feed |
|---|---|---|
| ≤ 60 days | 141 | 1.000 (feed already equals mscbook) |
| 61–180 days | 228 | 1.137 |
| 181 days + | 349 | 1.105 |

By region (median): Mediterranean 1.107 · Northern Europe 1.093 · South America 1.000 · Canaries 1.000 · Asia 1.000 (these three are mostly January sailings).
By length: 2–5N 1.000 · 6–8N 1.097 · 9N+ 1.127.

## Conclusion
1. One number: **+9%** on the feed price puts the sites at mscbook level on the median sailing (error −0.5%).
2. Better: **+0% for sailings within 60 days, +11% beyond 60 days.** Same median, half the sailings within ±5% (vs a third).
3. Spread is wide either way: about 1 sailing in 4 stays more than 10% off. The site price is a "from" guide, the quote still comes from mscbook / CruiseMaster.
4. The gap is not a fixed per-night service charge (per-night gap ranges €4–30), so a percentage is the right tool.
5. Under the quote rule, the client quote is still the higher of mscbook / CruiseMaster + €84 (7N), so the site price will sit about €84 below the final quote.

Files: MSCBOOK-vs-FEED-2026-12-10.csv (one row per sailing: region, ship, date, nights, port, mscbook pp, feed pp, ratio).
