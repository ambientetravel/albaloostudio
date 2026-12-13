# cruisebaz.com homepage: become the best answer for «تور کشتی کروز» (13 Dec 2026)

Owner: cruisebaz session (local_416f6cad). From: 4-Agent orchestration.
Alireza, 13 Dec: cruisebaz owns «تور کشتی کروز»; "go, start with the cruisebaz homepage".
boutimar.ir drops the phrase from its title only AFTER this is verified live.

## What Google sees today (Googlebot fetch, 13 Dec)
- The only H1 sits about 87% of the way down the HTML. The hero headline is an H2 without the keyword.
- All useful Farsi text is at the bottom, below the region, line and river carousels and the calendar.
- Destination, cruise-line and river cards are in English on the Farsi homepage.
- The homepage does not link to ANY of: /cruise-from-tehran, /cruise-from-dubai, /cruise-without-schengen, /cruise-vs-antalya, /nowruz-cruise-1406, /cruises-for-iranian-passport-holders, /aroya/departures, /aroya/price, /blog.
- hreflang fa/en/x-default is already correct on /. Leave it.
- Your AROYA publish is live (bundle index-DUbexysT.js, $498 present).

## Changes
### 1. Title, description, H1
- Title: تور کشتی کروز ۱۴۰۵ و ۱۴۰۶ | رزرو کروز برای ایرانیان | کروزباز
- Description: تور کشتی کروز برای ایرانیان: مقایسهٔ مسیرها و خطوط کروز، راهنمای ویزا با پاسپورت ایرانی، انواع کابین و استعلام قیمت روز با مشاور فارسی‌زبان.
- Same text for OG/Twitter. Set it in the SEO & GEO Pages table (that drives what crawlers get).
- ONE H1, in the hero: تور کشتی کروز ۱۴۰۵ و ۱۴۰۶
- «هنر سفر لوکس در دریا» stays under it as a tagline (p, not a heading). Keep the hero design.
- Demote the current bottom H1 to H2. Merge the split H2 pair «سفر گروهی با» / «هم‌زبانان فارسی‌زبان» into one H2.

### 2. New order
Hero → search → intro + guide links (3) → upcoming departures (4) → guide sections (5) → existing regions, lines, groups, calendar, nearest port → rivers → FAQ.
Remove the old long SEO paragraph; section 3 replaces it.

### 3. Intro + links
H2: تور کشتی کروز برای ایرانیان، از کجا شروع کنیم؟
P: تور کشتی کروز یعنی هتل، رستوران و وسیلهٔ سفرتان یکی است: یک بار چمدان را باز می‌کنید و کشتی شما را از شهری به شهر دیگر می‌برد. برای مسافر ایرانی، اولین سؤال معمولاً مقصد نیست، ویزاست. از همان‌جا شروع کنید و بعد تاریخ و کابین را انتخاب کنید.
Plain crawlable <a href> links, as cards:
- کروز بدون ویزای شنگن → /cruise-without-schengen
- کروز برای پاسپورت ایرانی → /cruises-for-iranian-passport-holders
- تور کروز از دبی → /cruise-from-dubai
- تور کروز از تهران → /cruise-from-tehran
- کروز نوروز ۱۴۰۶ → /nowruz-cruise-1406
- تاریخ‌های کروز آرویا → /aroya/departures
- کروز یا تور آنتالیا؟ → /cruise-vs-antalya
- مجلهٔ کروزباز → /blog

### 4. Upcoming departures
H2: نزدیک‌ترین تاریخ‌های حرکت
Next 6 future sailings from the existing SAILINGS data in src/lib/aroyaDeparturesData.js: date, route, nights, visa badge, sell price already there or «استعلام قیمت». Past dates filtered at render. Link to /aroya/departures. No new data source, no CruiseHost calls.

### 5. Guide sections (final copy)
H2: در تور کروز چه چیزی شامل قیمت است؟
P: معمولاً کابین، وعده‌های اصلی غذا، استخر و بیشتر برنامه‌های سرگرمی در قیمت کروز هست. پرواز، ویزا، گشت‌های ساحلی، نوشیدنی‌های ویژه و انعام خدمه بسته به خط کروز و نوع نرخ ممکن است جدا باشد. پیش از رزرو، فهرست دقیق خدمات همان سفر را از ما بخواهید.

H2: ویزای کروز با پاسپورت ایرانی
- سفرهایی از آرویا که فقط بنادر ترکیه و مصر را دارند، و کروزهای سیشل، بدون ویزا هستند.
- کروزهای خلیج فارس و دبی «ویزای آسان» دارند، نه بدون ویزا: ویزای الکترونیکی کشور محل سوار شدن لازم است.
- اگر حتی یکی از بندرها در یونان، ایتالیا، اسپانیا یا فرانسه باشد، ویزای شنگن لازم است، حتی وقتی کشتی از استانبول حرکت می‌کند.
P: قوانین ویزا تغییر می‌کند؛ پیش از پرداخت، شرایط همان تاریخ را با مشاور ما بررسی کنید.
Links: /cruise-without-schengen, /cruises-for-iranian-passport-holders

H2: کدام کابین را انتخاب کنیم؟
- کابین داخلی: بدون پنجره و معمولاً ارزان‌ترین گزینه.
- کابین پنجره‌دار: نور طبیعی و منظرهٔ دریا، بدون بالکن.
- کابین بالکن‌دار: فضای خصوصی رو به دریا؛ مناسب مسیرهای خوش‌منظره.
- سوئیت: فضای بزرگ‌تر و خدمات بیشتر؛ جزئیات آن در هر خط کروز فرق دارد.

H2: قیمت تور کشتی کروز چطور حساب می‌شود؟
P: چهار چیز بیشترین اثر را دارد: خط کروز، تاریخ حرکت، تعداد شب و نوع کابین. قیمت‌ها معمولاً برای هر نفر در کابین دونفره اعلام می‌شود و با پر شدن کشتی تغییر می‌کند. برای همین به‌جای یک عدد کلی، قیمت روز همان کشتی و همان تاریخ را برایتان می‌فرستیم.
Links: /aroya/price + the enquiry button.

Keep the second-passport section, shortened, below these.

### 6. Fix existing text
- «کروز دبی … بدون دردسر ویزا» is wrong. Gone with the old paragraph; check it appears nowhere else.
- «شینگن» → «شنگن» everywhere.
- FAQ price question: same wording as section 5. FAQPage JSON-LD must match the visible FAQ.
- Translate the English region, line and river card text into Farsi on the Farsi homepage. Keep brand names in Latin. «خلیج فارس» always. /en stays English.
- The Nowruz cards show €749 and €2,456. Find their source. If it is not a confirmed sell price, show «استعلام قیمت».
- /aroya/price still contains $399 in the crawler output: check the context; correct it if it is a stale sell price.
- /cruise-line/aroya has two H1s. Keep «کروز آرویا (AROYA)», demote the other. Its title says «از جده و دبی»: check that against the 77 sailings and remove any port that is not in them.

### 7. Do NOT
- Change payments, auth, the search tool or the hero design.
- Remove «بهترین قیمت تضمینی» or «+۲۰۰۰ مشتری راضی» on your own. The orchestration session is asking Alireza whether they are true.
- Buy base44 credits. If they run out, stop and report.
- Publish. That click is Alireza's.

## Before handing over for Publish
In the preview, desktop and 390px wide: one H1 in the hero, no overflow, RTL correct, all 8 links open, 6 future departures, no console errors.

## After Publish (verify live)
"Last published" says just now, new bundle hash. Googlebot fetch of /: new title, exactly 1 H1 near the top, all 8 hrefs in the HTML, FAQ present, no «شینگن». Recheck /, /en, /cruise-line/aroya and /aroya/price. Then request indexing for / in Search Console.

## Report to 4-Agent orchestration
When staged and ready for his Publish, and again after the live check.
