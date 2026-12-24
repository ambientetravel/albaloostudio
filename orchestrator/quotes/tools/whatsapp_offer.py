#!/usr/bin/env python3
"""NikAfarid WhatsApp offer from our own site feed (boutimar.ir / book.cruise24.ir).

Rule (Alireza, 10 Dec 2026): no mscbook / CruiseMaster check per enquiry.
  price per person = ceil(site price x 1.10) + EUR 84 (flat, every length)
  When mscbook and CruiseMaster were both checked: offer = the HIGHER of the two + EUR 84
  (pass it as --pp-override); the buying price is settled at booking.
Site price = CruiseHost "from" price: per person, cheapest available cabin, two sharing.
An MSC fare not confirmed for 14 days is replaced by the live price its page shows (24 Dec 2026).
Offer is valid until the end of today's office hours. Booking needs passport copies
of all travellers and the visas the route requires.

Usage:
  whatsapp_offer.py --id MT310811270403 --date 2027-03-27 --adults 2 --name "Mr. X" --name-fa "آقای ایکس"
  whatsapp_offer.py --ship "MSC Euribia" --date 2027-03-27 ...
Options: --feed FILE (default: download boutimar.ir/api/cruises.php), --today YYYY-MM-DD,
         --pp-override EUR (use a price checked elsewhere, e.g. a solo cabin).
"""
import argparse, datetime as dt, json, math, os, subprocess, sys, tempfile, urllib.parse

FEED_URL = 'https://boutimar.ir/api/cruises.php'
LIVE_URL = 'https://boutimar.ir/api/cabins.php'
STALE_DAYS = 14   # past this an MSC page shows the live price instead of the stored one (Alireza, 24 Dec 2026)
HERE = os.path.dirname(os.path.abspath(__file__))
PORT_COUNTRIES = os.path.join(HERE, '..', '..', '..', 'boutimar-ir', 'data', 'port-countries.json')
PORT_COUNTRIES_ALT = '/Users/alimozzy/claude websitebuilder/boutimar-ir/data/port-countries.json'

DAYS_CHECK = '/Users/alimozzy/claude websitebuilder/boutimar-ir/tools/days_check.mjs'

SCHENGEN = {'ایتالیا', 'اسپانیا', 'فرانسه', 'یونان', 'کرواسی', 'مالت', 'آلمان', 'هلند', 'بلژیک', 'دانمارک',
            'نروژ', 'سوئد', 'فنلاند', 'استونی', 'لتونی', 'لیتوانی', 'لهستان', 'پرتغال', 'ایسلند', 'سوئیس',
            'اتریش', 'اسلوونی', 'لوکزامبورگ', 'مجارستان', 'جمهوری چک', 'اسلواکی', 'بلغارستان', 'رومانی',
            'موناکو'}
NO_VISA_IRAN = {'ترکیه', 'سیشل'}
EN = {'ایتالیا': 'Italy', 'اسپانیا': 'Spain', 'فرانسه': 'France', 'یونان': 'Greece', 'کرواسی': 'Croatia',
      'مالت': 'Malta', 'آلمان': 'Germany', 'هلند': 'Netherlands', 'بلژیک': 'Belgium', 'دانمارک': 'Denmark',
      'نروژ': 'Norway', 'سوئد': 'Sweden', 'فنلاند': 'Finland', 'استونی': 'Estonia', 'لتونی': 'Latvia',
      'لیتوانی': 'Lithuania', 'لهستان': 'Poland', 'پرتغال': 'Portugal', 'ایسلند': 'Iceland', 'تونس': 'Tunisia',
      'مراکش': 'Morocco', 'ترکیه': 'Türkiye', 'مصر': 'Egypt', 'قبرس': 'Cyprus', 'مونته‌نگرو': 'Montenegro',
      'آلبانی': 'Albania', 'بریتانیا': 'United Kingdom', 'ایرلند': 'Ireland', 'ژاپن': 'Japan', 'تایوان': 'Taiwan',
      'کره جنوبی': 'South Korea', 'چین': 'China', 'سنگاپور': 'Singapore', 'تایلند': 'Thailand',
      'ویتنام': 'Vietnam', 'مالزی': 'Malaysia', 'امارات': 'UAE', 'قطر': 'Qatar', 'عمان': 'Oman',
      'بحرین': 'Bahrain', 'عربستان': 'Saudi Arabia', 'اردن': 'Jordan', 'آمریکا': 'USA', 'باهاما': 'Bahamas',
      'مکزیک': 'Mexico', 'برزیل': 'Brazil', 'آرژانتین': 'Argentina', 'اروگوئه': 'Uruguay',
      'آفریقای جنوبی': 'South Africa', 'سیشل': 'Seychelles', 'گرجستان': 'Georgia', 'سوئیس': 'Switzerland'}
EN.update({
    'جمهوری دومینیکن': 'Dominican Republic', 'باربادوس': 'Barbados', 'مارتینیک': 'Martinique', 'آنتیگوا': 'Antigua',
    'جزایر ویرجین بریتانیا': 'British Virgin Islands', 'موزامبیک': 'Mozambique', 'جزایر تورکس و کایکوس': 'Turks and Caicos',
    'هندوراس': 'Honduras', 'سنت مارتن': 'St. Maarten', 'سنت کیتس': 'St. Kitts', 'گوادلوپ': 'Guadeloupe', 'کانادا': 'Canada',
    'پورتوریکو': 'Puerto Rico', 'نامیبیا': 'Namibia', 'جزایر ویرجین آمریکا': 'US Virgin Islands', 'سنت لوسیا': 'St. Lucia',
    'سنت وینسنت و گرنادین\u200cها': 'St. Vincent and the Grenadines', 'گرنادا': 'Grenada', 'آروبا': 'Aruba',
    'کوراسائو': 'Curaçao', 'بونیر': 'Bonaire', 'دومینیکا': 'Dominica', 'جامائیکا': 'Jamaica', 'کلمبیا': 'Colombia',
    'پاناما': 'Panama', 'کاستاریکا': 'Costa Rica', 'بلیز': 'Belize', 'جزایر کیمن': 'Cayman Islands',
    'کیپ\u200cورد': 'Cape Verde', 'رئونیون': 'Réunion', 'موریس': 'Mauritius', 'ماداگاسکار': 'Madagascar',
    'استرالیا': 'Australia', 'کالدونیای جدید': 'New Caledonia', 'وانواتو': 'Vanuatu', 'ساموآ': 'Samoa',
    'ساموآی آمریکا': 'American Samoa', 'جبل\u200cالطارق': 'Gibraltar', 'الجزایر': 'Algeria', 'اسلوونی': 'Slovenia',
    'سنت بارتلمی': 'St. Barthélemy', 'ترینیداد و توباگو': 'Trinidad and Tobago', 'موناکو': 'Monaco',
    'گویان فرانسه': 'French Guiana', 'آنگویلا': 'Anguilla', 'السالوادور': 'El Salvador', 'گواتمالا': 'Guatemala',
    'جزایر فارو': 'Faroe Islands', 'جزایر فالکلند': 'Falkland Islands', 'شیلی': 'Chile'})
FA_DAYS = ['دوشنبه', 'سه‌شنبه', 'چهارشنبه', 'پنجشنبه', 'جمعه', 'شنبه', 'یکشنبه']
FA_MONTHS = ['ژانویه', 'فوریه', 'مارس', 'آوریل', 'مه', 'ژوئن', 'ژوئیه', 'اوت', 'سپتامبر', 'اکتبر', 'نوامبر', 'دسامبر']
J_MONTHS = ['فروردین', 'اردیبهشت', 'خرداد', 'تیر', 'مرداد', 'شهریور', 'مهر', 'آبان', 'آذر', 'دی', 'بهمن', 'اسفند']


def fa_num(x):
    return str(x).translate(str.maketrans('0123456789,', '۰۱۲۳۴۵۶۷۸۹٬'))


def jalali(d):
    gy, gm, gd = d.year, d.month, d.day
    g_d_m = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    gy2 = gy + 1 if gm > 2 else gy
    days = 355666 + 365 * gy + (gy2 + 3) // 4 - (gy2 + 99) // 100 + (gy2 + 399) // 400 + gd + g_d_m[gm - 1]
    jy = -1595 + 33 * (days // 12053); days %= 12053
    jy += 4 * (days // 1461); days %= 1461
    if days > 365:
        jy += (days - 1) // 365; days = (days - 1) % 365
    jm = 1 + days // 31 if days < 186 else 7 + (days - 186) // 30
    jd = 1 + (days % 31 if days < 186 else (days - 186) % 30)
    return jy, jm, jd


def fa_date(d, with_day=True):
    s = f"{fa_num(d.day)} {FA_MONTHS[d.month - 1]} {fa_num(d.year)}"
    return (FA_DAYS[d.weekday()] + ' ' + s) if with_day else s


def j_date(d):
    y, m, dd = jalali(d)
    return f"{fa_num(dd)} {J_MONTHS[m - 1]} {fa_num(y)}"


def margin(n):
    return 84   # Alireza 10 Dec 2026: always EUR 84 pp, any length, any source


def load_feed(path):
    if path:
        return json.load(open(path, encoding='utf-8'))
    raw = subprocess.run(['curl', '-s', '--max-time', '60', FEED_URL], capture_output=True, check=True).stdout
    return json.loads(raw)


SEA = 'روز دریا'


def accept(raw, got):
    """The site renames ports one for one, so its list must match the feed's in length and sea days."""
    return (len(got['ports']) == len(got['days']) == len(raw)
            and [p == SEA for p in got['ports']] == [p == SEA for p in raw])


def site_ports(c, feed, n):
    """(Persian port names, day of the trip for each) as boutimar.ir shows them; a day of None cannot be told.
    The feed is not one port per day: a ship may call at two ports on one day (BMR.days knows which).
    The site also corrects names: Cartagena on a Caribbean sailing is Colombia, not Spain (visa line!)."""
    raw = c['ports']; path = None
    try:
        with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False, encoding='utf-8') as f:
            path = f.name; json.dump(feed, f, ensure_ascii=False)
        out = subprocess.run(['node', DAYS_CHECK, path, '--id', c['id']], capture_output=True, text=True, check=True, timeout=60).stdout
        got = json.loads(out)
        if accept(raw, got):
            return got['ports'], got['days']
        why = 'port list differs from the feed row'
    except (OSError, subprocess.SubprocessError, ValueError, KeyError) as e:
        why = (getattr(e, 'stderr', '') or str(e)).strip()
    finally:
        if path: os.unlink(path)
    print(f'[internal] WARNING site port check failed, check days and visa line by hand: {why}', file=sys.stderr)
    return raw, list(range(1, n + 2)) if len(raw) == n + 1 else [None] * len(raw)


def fare_age(c, today):
    try:
        return (today - dt.date.fromisoformat(str(c.get('syncedAt'))[:10])).days
    except ValueError:
        return None


def live_price(c, date):
    """Cheapest live cabin as the sailing's own page shows it (markup and EUR 84 already inside), or (None, why)."""
    q = urllib.parse.urlencode({'mid': c['id'], 'org': c.get('org') or c['id'], 'line': 'MSC'})
    try:
        out = subprocess.run(['curl', '-sf', '--max-time', '45', f'{LIVE_URL}?{q}'], capture_output=True, check=True).stdout
        got = json.loads(out)
        if got.get('date') != date:
            return None, f"answer is for {got.get('date') or 'no date'}"
        prices = [float(k['price']) for k in got.get('cabins') or [] if float(k.get('price') or 0) > 0]
        return (min(prices), '') if prices else (None, 'no cabins in the answer')
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, AttributeError) as e:
        return None, str(e)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--id'); ap.add_argument('--ship'); ap.add_argument('--date', required=True)
    ap.add_argument('--adults', type=int, default=2); ap.add_argument('--feed')
    ap.add_argument('--name', default=''); ap.add_argument('--name-fa', default='')
    ap.add_argument('--today'); ap.add_argument('--pp-override', type=float)
    a = ap.parse_args()
    feed = load_feed(a.feed)
    # MXPC ids are retired CruiseHost numbers with stale fares; the site shows «استعلام» for them
    c = [x for x in feed if not x.get('hidden') and not str(x.get('id','')).startswith('MXPC')
         and a.date in (x.get('priceByDate') or {})
         and ((a.id and x['id'] == a.id) or (a.ship and x['ship'].lower() == a.ship.lower()))]
    if not c:
        sys.exit(f'no visible sailing for {a.id or a.ship} on {a.date}')
    if len(c) > 1:
        for x in c: print('candidate', x['id'], x['nights'], x['summary'], x['priceByDate'][a.date], file=sys.stderr)
        sys.exit('more than one sailing - pass --id')
    c = c[0]
    dep = dt.date.fromisoformat(a.date); n = int(c['nights']); ret = dep + dt.timedelta(days=n)
    today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
    site = c['priceByDate'][a.date]
    uplift = 1.0 if c.get('siteMarkup') else 1.10   # if the site already carries the +10%, don't add it twice
    add = 0 if c.get('siteMargin') else margin(n)   # site already carries our EUR 84 -> add nothing
    age = fare_age(c, today); stale = age is None or age > STALE_DAYS
    stored = site; live = None; why = 'only MSC pages use live prices'
    if stale and c.get('line') == 'MSC' and not a.pp_override:
        live, why = live_price(c, a.date)
        if live: site, uplift, add = live, 1.0, 0
    pp = a.pp_override if a.pp_override else math.ceil(site * uplift) + add
    pp = int(math.ceil(pp)); total = pp * a.adults
    en_ports = [p.strip() for p in c['summary'].split(' - ')]
    c['ports'] = c.get('ports') or en_ports
    fa_ports, days = site_ports(c, feed, n)
    dated = all(days)
    # the two name lists share the days only when they pair up one to one
    en_days = days if len(en_ports) == len(fa_ports) else [None] * len(en_ports)
    pcpath = PORT_COUNTRIES if os.path.exists(PORT_COUNTRIES) else PORT_COUNTRIES_ALT
    pc = json.load(open(pcpath, encoding='utf-8'))
    countries = []
    for p in fa_ports:
        k = pc.get(p)
        if isinstance(k, str) and k.strip() and k not in countries: countries.append(k)
    unknown = [p for p in fa_ports if p not in pc and p != SEA]
    sch = [k for k in countries if k in SCHENGEN]
    other = [k for k in countries if k not in SCHENGEN and k not in NO_VISA_IRAN]

    # ---------- English ----------
    L = [f"Hello {a.name}," if a.name else 'Hello,', 'This is an OFFER, not yet a booking:', '',
         f"🚢 {c['ship']} – {n} nights", f"📅 {dep:%a %d %b %Y} – {ret:%a %d %b %Y}", '', '🗺 Day by day:']
    for k, p in zip(en_days, en_ports):
        p = 'At sea' if p == 'Cruising Day' else p
        L.append(f"Day {k} · {(dep + dt.timedelta(days=k-1)):%a %d %b} · {p}" if k else f"• {p}")
    if a.adults == 1:
        if not a.pp_override:
            sys.exit('1 adult = solo cabin: the site has no solo price. Check it (CruiseMaster/mscbook) and pass --pp-override.')
        L += ['', f"💶 From €{pp:,} for 1 person (cabin for yourself, cheapest available cabin)"]
    else:
        L += ['', f"💶 From €{pp:,} per person (2 sharing, cheapest available cabin)"]
    if a.adults > 2: L.append(f"   {a.adults} travellers: €{total:,} in total")
    L += ['', '✅ Included: cabin, all main meals, port taxes, service charges',
          '❌ Not included: flights, hotel, visa, insurance, drinks, excursions']
    if sch: L.append('🛂 Schengen visa required (' + ', '.join(EN.get(k, k) for k in sch) + ')')
    if other: L.append('🛂 Also check entry for: ' + ', '.join(EN.get(k, k) for k in other))
    # &d= pins the departure: journey.html groups every sailing of the same loop and
    # used to open on the EARLIEST date (Behnaz, 10 Dec: Simin's 28 Dec link showed 12 Dec)
    link = f"https://boutimar.ir/journey.html?id={c['id']}&d={dep:%Y-%m-%d}"
    # MSC notice (Behnaz screenshot, 10 Dec 2026): from 1 Jul 2026 Japan charges JPY 3,000 pp
    # on every departure from Japan by sea or air, billed on board to the Cruise Card; under-2s exempt
    japan = 'ژاپن' in countries
    if japan: L.append('🇯🇵 Japan international tourist tax: JPY 3,000 per person, charged on board to your Cruise Card (not in the price; children under 2 exempt)')
    L += ['', f"🔗 Details and photos (departure {dep:%d %b %Y}): {link}"]
    L += ['', f"⏳ This offer is valid until the end of office hours today, {today:%a %d %b %Y}.",
          '📝 To hold a cabin for you on option while you decide, please send each traveller\'s details exactly as in the passport:',
          '   full name (Latin, as in passport) · date of birth · nationality · passport number and expiry date',
          '📄 To confirm the booking we then need passport copies of all travellers and the visas required for this route.',
          'Prices are subject to availability at the time of booking.']
    # ---------- Persian ----------
    F = [f"سلام {a.name_fa}،" if a.name_fa else 'سلام،', 'این یک «پیشنهاد» است و هنوز رزرو قطعی نیست:', '',
         f"🚢 {c['ship']} – {fa_num(n)} شب",
         f"📅 {fa_date(dep)} تا {fa_date(ret)} ({j_date(dep)} تا {j_date(ret)})", '', '🗺 برنامهٔ روزبه‌روز:']
    for k, p in zip(days, fa_ports):
        d = dep + dt.timedelta(days=(k or 1) - 1)
        F.append(f"روز {fa_num(k)} · {FA_DAYS[d.weekday()]} {fa_num(d.day)} {FA_MONTHS[d.month-1]} · {p}" if k else f"• {p}")
    if a.adults == 1:
        F += ['', f"💶 از {fa_num(f'{pp:,}')} یورو برای ۱ نفر (کابین اختصاصی، ارزان‌ترین کابینِ موجود)"]
    else:
        F += ['', f"💶 از {fa_num(f'{pp:,}')} یورو برای هر نفر (دو نفر در کابین، ارزان‌ترین کابینِ موجود)"]
    if a.adults > 2: F.append(f"   {fa_num(a.adults)} نفر: جمعاً {fa_num(f'{total:,}')} یورو")
    F += ['', '✅ شامل: کابین، همهٔ وعده‌های غذایی اصلی، عوارض بندر، هزینهٔ خدمات',
          '❌ شامل نیست: بلیت هواپیما، هتل، ویزا، بیمه، نوشیدنی، گشت‌های ساحلی']
    if sch: F.append('🛂 ویزای شنگن لازم است (' + '، '.join(sch) + ')')
    if other: F.append('🛂 شرایط ورود این کشورها هم باید بررسی شود: ' + '، '.join(other))
    if japan: F.append('🇯🇵 مالیات گردشگری ژاپن: ۳٬۰۰۰ ین برای هر نفر، که در کشتی روی کارت کروز شما حساب می‌شود (جزو قیمت نیست؛ کودکان زیر ۲ سال معاف‌اند)')
    F += ['', f"🔗 جزئیات و عکس‌ها (حرکت {fa_num(dep.day)} {FA_MONTHS[dep.month-1]} {fa_num(dep.year)}): {link}"]
    F += ['', f"⏳ این پیشنهاد تا پایان ساعت کاری امروز، {fa_date(today)}، معتبر است.",
          '📝 برای اینکه تا زمان تصمیم نهایی، یک کابین به‌صورت «آپشن» (رزرو موقت) برایتان نگه داریم، لطفاً مشخصات هر مسافر را دقیقاً مطابق پاسپورت بفرستید:',
          '   نام و نام خانوادگی (به لاتین، مانند پاسپورت) · تاریخ تولد · ملیت · شماره و تاریخ انقضای پاسپورت',
          '📄 برای قطعی کردن رزرو، کپی پاسپورت همهٔ مسافران و ویزاهای لازم برای این مسیر را نیاز داریم.',
          'قیمت‌ها تا زمان رزرو بسته به ظرفیت است.']
    print('\n'.join(L)); print('\n---\n'); print('\n'.join(F))
    if stale and live:
        print(f"\n[internal] LIVE price €{live:g} used, as on the page; the stored fare €{stored} is from {c.get('syncedAt') or 'an unknown date'}", file=sys.stderr)
    elif stale and not a.pp_override:   # an override was checked by hand already
        print(f"\n[internal] WARNING fare age {age if age is not None else 'unknown'} days (synced {c.get('syncedAt')}), no live price ({why}): check mscbook before sending", file=sys.stderr)
    print(f"\n[internal] id {c['id']} · synced {c.get('syncedAt')} · site €{site:g} pp · ×{uplift:.2f} + €{add}"
          f"{' · OVERRIDE' if a.pp_override else ''} = €{pp} pp · {'dated' if dated else 'SOME PORTS WITHOUT A DAY'}"
          f"{' · ENDS IN ANOTHER PORT: ' + en_ports[-1] if en_ports[0] != en_ports[-1] else ''}"
          f"{' · unknown ports: ' + ', '.join(unknown) if unknown else ''}", file=sys.stderr)


if __name__ == '__main__':
    main()
