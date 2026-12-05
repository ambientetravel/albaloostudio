import sys, html, os
P = sys.argv[1]; OUT = sys.argv[2]
FA_D = str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹')
fa = lambda s: str(s).translate(FA_D)
def eur(n, lang): return (f"€ {n:,}" if lang=='en' else fa(f"{n:,}".replace(',', '٬')) + ' یورو')
# (day_en, day_fa, port_en, port_fa, time_en, time_fa)
S = [
 dict(key='armonia-13jun', ship='MSC Armonia', ship_fa='ام‌اس‌سی آرمونیا', n=7,
  route='Adriatic & Greek Islands · Venice round trip', route_fa='دریای آدریاتیک و جزایر یونان · رفت‌وبرگشت از ونیز',
  dates='Sun 13 June – Sun 20 June 2027', dates_fa='یکشنبه ۱۳ ژوئن تا یکشنبه ۲۰ ژوئن ۲۰۲۷',
  it=[('Sun 13 Jun','یکشنبه ۱۳ ژوئن','Venice (Marghera), Italy','ونیز (مارگرا)، ایتالیا','departs 19:00','حرکت ۱۹:۰۰'),
      ('Mon 14 Jun','دوشنبه ۱۴ ژوئن','At sea','روز در دریا','',''),
      ('Tue 15 Jun','سه‌شنبه ۱۵ ژوئن','Dubrovnik, Croatia','دوبروونیک، کرواسی','07:00 – 19:00','۰۷:۰۰ تا ۱۹:۰۰'),
      ('Wed 16 Jun','چهارشنبه ۱۶ ژوئن','Corfu, Greece','کورفو، یونان','09:00 – 18:00','۰۹:۰۰ تا ۱۸:۰۰'),
      ('Thu 17 Jun','پنجشنبه ۱۷ ژوئن','Kotor, Montenegro (tender)','کوتور، مونته‌نگرو (با قایق به ساحل)','08:00 – 18:00','۰۸:۰۰ تا ۱۸:۰۰'),
      ('Fri 18 Jun','جمعه ۱۸ ژوئن','Brindisi, Italy','بریندیزی، ایتالیا','07:00 – 18:00','۰۷:۰۰ تا ۱۸:۰۰'),
      ('Sat 19 Jun','شنبه ۱۹ ژوئن','Split, Croatia','اسپلیت، کرواسی','08:00 – 17:00','۰۸:۰۰ تا ۱۷:۰۰'),
      ('Sun 20 Jun','یکشنبه ۲۰ ژوئن','Venice (Marghera), Italy','ونیز (مارگرا)، ایتالیا','arrives 08:00','رسیدن ۰۸:۰۰')],
  p=[('Inside','داخلی',1043),('Ocean view','با پنجره (رو به دریا)',1183),('Balcony','بالکن‌دار',None),('Suite (Aurea)','سوئیت (Aurea)',1803)],
  visa='Schengen visa required (Italy, Croatia, Greece). Kotor (Montenegro) needs a separate visa check.',
  visa_fa='ویزای شنگن لازم است (ایتالیا، کرواسی، یونان). برای بندر کوتور (مونته‌نگرو) شرایط ویزای جداگانه باید بررسی شود.'),
 dict(key='orchestra-12jun', ship='MSC Orchestra', ship_fa='ام‌اس‌سی اورکسترا', n=7,
  route='Greek Islands · Bari round trip', route_fa='جزایر یونان · رفت‌وبرگشت از باری',
  dates='Sat 12 June – Sat 19 June 2027', dates_fa='شنبه ۱۲ ژوئن تا شنبه ۱۹ ژوئن ۲۰۲۷',
  it=[('Sat 12 Jun','شنبه ۱۲ ژوئن','Bari, Italy','باری، ایتالیا','departs 19:00','حرکت ۱۹:۰۰'),
      ('Sun 13 Jun','یکشنبه ۱۳ ژوئن','At sea','روز در دریا','',''),
      ('Mon 14 Jun','دوشنبه ۱۴ ژوئن','Santorini, Greece (tender)','سانتورینی، یونان (با قایق به ساحل)','08:00 – 18:00','۰۸:۰۰ تا ۱۸:۰۰'),
      ('Tue 15 Jun','سه‌شنبه ۱۵ ژوئن','Piraeus (Athens), Greece','پیره‌آس (آتن)، یونان','07:00 – 18:00','۰۷:۰۰ تا ۱۸:۰۰'),
      ('Wed 16 Jun','چهارشنبه ۱۶ ژوئن','Katakolon (Olympia), Greece','کاتاکولون (المپیا)، یونان','09:00 – 19:00','۰۹:۰۰ تا ۱۹:۰۰'),
      ('Thu 17 Jun','پنجشنبه ۱۷ ژوئن','Argostoli (Cephalonia), Greece (tender)','آرگوستولی (کفالونیا)، یونان (با قایق به ساحل)','09:00 – 19:00','۰۹:۰۰ تا ۱۹:۰۰'),
      ('Fri 18 Jun','جمعه ۱۸ ژوئن','Corfu, Greece','کورفو، یونان','08:00 – 19:00','۰۸:۰۰ تا ۱۹:۰۰'),
      ('Sat 19 Jun','شنبه ۱۹ ژوئن','Bari, Italy','باری، ایتالیا','arrives 07:00','رسیدن ۰۷:۰۰')],
  p=[('Inside','داخلی',1073),('Ocean view','با پنجره (رو به دریا)',1173),('Balcony','بالکن‌دار',1243),('MSC Yacht Club','یات‌کلاب MSC',2662)],
  visa='Schengen visa required (Italy, Greece).', visa_fa='ویزای شنگن لازم است (ایتالیا، یونان).'),
 dict(key='orchestra-15jun', ship='MSC Orchestra', ship_fa='ام‌اس‌سی اورکسترا', n=7,
  route='Greek Islands & Italy · Piraeus (Athens) round trip', route_fa='جزایر یونان و ایتالیا · رفت‌وبرگشت از پیره‌آس (آتن)',
  dates='Tue 15 June – Tue 22 June 2027', dates_fa='سه‌شنبه ۱۵ ژوئن تا سه‌شنبه ۲۲ ژوئن ۲۰۲۷',
  it=[('Tue 15 Jun','سه‌شنبه ۱۵ ژوئن','Piraeus (Athens), Greece','پیره‌آس (آتن)، یونان','departs 18:00','حرکت ۱۸:۰۰'),
      ('Wed 16 Jun','چهارشنبه ۱۶ ژوئن','Katakolon (Olympia), Greece','کاتاکولون (المپیا)، یونان','09:00 – 19:00','۰۹:۰۰ تا ۱۹:۰۰'),
      ('Thu 17 Jun','پنجشنبه ۱۷ ژوئن','Argostoli (Cephalonia), Greece (tender)','آرگوستولی (کفالونیا)، یونان (با قایق به ساحل)','09:00 – 19:00','۰۹:۰۰ تا ۱۹:۰۰'),
      ('Fri 18 Jun','جمعه ۱۸ ژوئن','Corfu, Greece','کورفو، یونان','08:00 – 19:00','۰۸:۰۰ تا ۱۹:۰۰'),
      ('Sat 19 Jun','شنبه ۱۹ ژوئن','Bari, Italy','باری، ایتالیا','07:00 – 19:00','۰۷:۰۰ تا ۱۹:۰۰'),
      ('Sun 20 Jun','یکشنبه ۲۰ ژوئن','At sea','روز در دریا','',''),
      ('Mon 21 Jun','دوشنبه ۲۱ ژوئن','Santorini, Greece (tender)','سانتورینی، یونان (با قایق به ساحل)','08:00 – 18:00','۰۸:۰۰ تا ۱۸:۰۰'),
      ('Tue 22 Jun','سه‌شنبه ۲۲ ژوئن','Piraeus (Athens), Greece','پیره‌آس (آتن)، یونان','arrives 07:00','رسیدن ۰۷:۰۰')],
  p=[('Inside','داخلی',1033),('Ocean view','با پنجره (رو به دریا)',1123),('Balcony','بالکن‌دار',None),('MSC Yacht Club','یات‌کلاب MSC',2662)],
  visa='Schengen visa required (Greece, Italy).', visa_fa='ویزای شنگن لازم است (یونان، ایتالیا).'),
 dict(key='splendida-11jun', ship='MSC Splendida', ship_fa='ام‌اس‌سی اسپلندیدا', n=9,
  route='Eastern Mediterranean · Istanbul round trip', route_fa='مدیترانهٔ شرقی · رفت‌وبرگشت از استانبول',
  dates='Fri 11 June – Sun 20 June 2027', dates_fa='جمعه ۱۱ ژوئن تا یکشنبه ۲۰ ژوئن ۲۰۲۷',
  it=[('Fri 11 Jun','جمعه ۱۱ ژوئن','Istanbul, Türkiye','استانبول، ترکیه','departs 23:00','حرکت ۲۳:۰۰'),
      ('Sat 12 Jun','شنبه ۱۲ ژوئن','At sea','روز در دریا','',''),
      ('Sun 13 Jun','یکشنبه ۱۳ ژوئن','Corfu, Greece','کورفو، یونان','13:00 – 21:00','۱۳:۰۰ تا ۲۱:۰۰'),
      ('Mon 14 Jun','دوشنبه ۱۴ ژوئن','Bari, Italy','باری، ایتالیا','07:00 – 14:00','۰۷:۰۰ تا ۱۴:۰۰'),
      ('Tue 15 Jun','سه‌شنبه ۱۵ ژوئن','Trieste (Venice), Italy','تریسته (ونیز)، ایتالیا','09:00 – 19:00','۰۹:۰۰ تا ۱۹:۰۰'),
      ('Wed 16 Jun','چهارشنبه ۱۶ ژوئن','Split, Croatia','اسپلیت، کرواسی','09:00 – 18:00','۰۹:۰۰ تا ۱۸:۰۰'),
      ('Thu 17 Jun','پنجشنبه ۱۷ ژوئن','At sea','روز در دریا','',''),
      ('Fri 18 Jun','جمعه ۱۸ ژوئن','Piraeus (Athens), Greece','پیره‌آس (آتن)، یونان','08:00 – 18:00','۰۸:۰۰ تا ۱۸:۰۰'),
      ('Sat 19 Jun','شنبه ۱۹ ژوئن','Kuşadası, Türkiye','کوش‌آداسی، ترکیه','07:00 – 15:00','۰۷:۰۰ تا ۱۵:۰۰'),
      ('Sun 20 Jun','یکشنبه ۲۰ ژوئن','Istanbul, Türkiye','استانبول، ترکیه','arrives 10:00','رسیدن ۱۰:۰۰')],
  p=[('Inside','داخلی',1505),('Ocean view','با پنجره (رو به دریا)',1585),('Balcony','بالکن‌دار',1675),('Suite','سوئیت',2195)],
  visa='Schengen visa required. The ship sails from Istanbul but calls at Greek, Italian and Croatian ports.',
  visa_fa='با اینکه حرکت از استانبول است، کشتی به بندرهای یونان، ایتالیا و کرواسی می‌رود و ویزای شنگن لازم است.'),
 dict(key='splendida-14jun', ship='MSC Splendida', ship_fa='ام‌اس‌سی اسپلندیدا', n=9,
  route='Eastern Mediterranean · Bari round trip', route_fa='مدیترانهٔ شرقی · رفت‌وبرگشت از باری',
  dates='Mon 14 June – Wed 23 June 2027', dates_fa='دوشنبه ۱۴ ژوئن تا چهارشنبه ۲۳ ژوئن ۲۰۲۷',
  it=[('Mon 14 Jun','دوشنبه ۱۴ ژوئن','Bari, Italy','باری، ایتالیا','departs 14:00','حرکت ۱۴:۰۰'),
      ('Tue 15 Jun','سه‌شنبه ۱۵ ژوئن','Trieste (Venice), Italy','تریسته (ونیز)، ایتالیا','09:00 – 19:00','۰۹:۰۰ تا ۱۹:۰۰'),
      ('Wed 16 Jun','چهارشنبه ۱۶ ژوئن','Split, Croatia','اسپلیت، کرواسی','09:00 – 18:00','۰۹:۰۰ تا ۱۸:۰۰'),
      ('Thu 17 Jun','پنجشنبه ۱۷ ژوئن','At sea','روز در دریا','',''),
      ('Fri 18 Jun','جمعه ۱۸ ژوئن','Piraeus (Athens), Greece','پیره‌آس (آتن)، یونان','08:00 – 18:00','۰۸:۰۰ تا ۱۸:۰۰'),
      ('Sat 19 Jun','شنبه ۱۹ ژوئن','Kuşadası, Türkiye','کوش‌آداسی، ترکیه','07:00 – 15:00','۰۷:۰۰ تا ۱۵:۰۰'),
      ('Sun 20 Jun','یکشنبه ۲۰ ژوئن','Istanbul, Türkiye','استانبول، ترکیه','10:00 – 23:00','۱۰:۰۰ تا ۲۳:۰۰'),
      ('Mon 21 Jun','دوشنبه ۲۱ ژوئن','At sea','روز در دریا','',''),
      ('Tue 22 Jun','سه‌شنبه ۲۲ ژوئن','Corfu, Greece','کورفو، یونان','13:00 – 21:00','۱۳:۰۰ تا ۲۱:۰۰'),
      ('Wed 23 Jun','چهارشنبه ۲۳ ژوئن','Bari, Italy','باری، ایتالیا','arrives 07:00','رسیدن ۰۷:۰۰')],
  p=[('Inside','داخلی',1505),('Ocean view','با پنجره (رو به دریا)',1625),('Balcony','بالکن‌دار',1725),('Suite','سوئیت',2245)],
  visa='Schengen visa required (Italy, Croatia, Greece).', visa_fa='ویزای شنگن لازم است (ایتالیا، کرواسی، یونان).'),
]
T = {'en': dict(dir='ltr', quote='CRUISE QUOTATION', line='MSC CRUISES', nights='{} nights', pax='Passengers', paxv='2 Adults · Double cabin',
   it='Itinerary', day='Day', port='Port', time='Time', rate='Rate per person', so='Sold out',
   inc='Included', incv=['Cruise fare (cabin on board)','Port taxes and fees','Hotel service charge'],
   exc='Not included', excv=['Flights','Transfers to/from the port','Visa','Travel insurance','Drinks packages','Wi-Fi','Shore excursions','Specialty restaurants','Spa','Personal expenses'],
   visa='Visa', val='Validity', valv='Special fare ends 8 December 2026. Subject to availability at the time of booking.',
   date='Issued 6 December 2026', by='Prepared by NikAfarid · Cruise Desk', agent='Authorised Sales Agent of MSC Cruises'),
 'fa': dict(dir='rtl', quote='پیشنهاد قیمت کروز', line='MSC CRUISES', nights='{} شب', pax='مسافران', paxv='۲ بزرگسال · کابین دونفره',
   it='برنامهٔ سفر', day='روز', port='بندر', time='ساعت', rate='قیمت برای هر نفر', so='ظرفیت تکمیل',
   inc='شامل', incv=['هزینهٔ سفر دریایی (کابین در کشتی)','عوارض بندر','هزینهٔ خدمات هتلی کشتی'],
   exc='شامل نیست', excv=['بلیت هواپیما','ترانسفر به بندر و از بندر','ویزا','بیمهٔ مسافرتی','بستهٔ نوشیدنی','اینترنت (وای‌فای)','گشت‌های ساحلی','رستوران‌های ویژه','اسپا','هزینه‌های شخصی'],
   visa='ویزا', val='اعتبار قیمت', valv='این نرخ ویژه ۸ دسامبر ۲۰۲۶ تمام می‌شود؛ تا زمان رزرو بسته به ظرفیت.',
   date='تاریخ صدور: ۶ دسامبر ۲۰۲۶', by='تهیه‌کننده: نیک‌آفرید · میز کروز', agent='نمایندهٔ رسمی فروش MSC Cruises')}
e = html.escape
def page(s, L):
    t = T[L]; en = L=='en'
    ship = s['ship'] if en else f"{s['ship_fa']} <span class='lat'>({s['ship']})</span>"
    rows = ''.join(f"<tr><td class='d'>{e(r[0] if en else r[1])}</td><td>{e(r[2] if en else r[3])}</td><td class='t'>{e(r[4] if en else r[5])}</td></tr>" for r in s['it'])
    cards = ''.join(f"<div class='card{' so' if v is None else ''}'><div class='cat'>{e(a if en else b)}</div><div class='amt'>{t['so'] if v is None else eur(v,L)}</div></div>" for a,b,v in s['p'])
    nights = t['nights'].format(s['n'] if en else fa(s['n']))
    li = lambda xs: ''.join(f'<li>{e(x)}</li>' for x in xs)
    return f"""<section class='pg' dir='{t['dir']}' lang='{L}'>
<header><div class='brand'>{t['line']}</div><div class='doc'>{t['quote']}<br><small>{t['date']}</small></div></header>
<div class='redrule'></div>
<h1>{ship}</h1>
<div class='sub'>{e(s['route'] if en else s['route_fa'])} · {nights}</div>
<div class='meta'><div><b>{e(s['dates'] if en else s['dates_fa'])}</b></div><div>{t['pax']}: <b>{t['paxv']}</b></div></div>
<h2>{t['it']}</h2>
<table class='itin'><tr><th>{t['day']}</th><th>{t['port']}</th><th>{t['time']}</th></tr>{rows}</table>
<h2>{t['rate']}</h2><div class='cards'>{cards}</div>
<div class='cols'><div><h3>{t['inc']}</h3><ul class='inc'>{li(t['incv'])}</ul></div><div><h3>{t['exc']}</h3><ul class='exc'>{li(t['excv'])}</ul></div></div>
<div class='note'><b>{t['visa']}:</b> {e(s['visa'] if en else s['visa_fa'])}</div>
<div class='note'><b>{t['val']}:</b> {t['valv']}</div>
<div class='sig'>{t['by']}</div>
<footer><img src='{P}/logo.png'><div class='ag'>{t['agent']}<br><span>boutimar.ir</span></div></footer>
</section>"""
CSS = f"""@font-face{{font-family:V;src:url({P}/vazirmatn-arabic-400-normal.woff2);font-weight:400}}
@font-face{{font-family:V;src:url({P}/vazirmatn-arabic-700-normal.woff2);font-weight:700}}
@font-face{{font-family:V;src:url({P}/vazirmatn-latin-400-normal.woff2);font-weight:400;unicode-range:U+0000-00FF,U+2013,U+20AC}}
@font-face{{font-family:V;src:url({P}/vazirmatn-latin-700-normal.woff2);font-weight:700;unicode-range:U+0000-00FF,U+2013,U+20AC}}
@page{{size:A4;margin:0}}
*{{box-sizing:border-box}} body{{margin:0;font-family:V,Arial,sans-serif;color:#000033;font-size:9.6pt;line-height:1.5}}
.pg{{width:210mm;height:297mm;position:relative;padding:0 15mm 26mm;page-break-after:always;overflow:hidden}}
header{{background:#000033;color:#fff;margin:0 -15mm;padding:9mm 15mm 7mm;display:flex;justify-content:space-between;align-items:flex-end}}
.brand{{font-weight:700;font-size:20pt;letter-spacing:4px;direction:ltr}}
.doc{{font-weight:700;font-size:10pt;letter-spacing:1.5px;text-align:end}} .doc small{{font-weight:400;letter-spacing:0;opacity:.8}}
.redrule{{height:2.2mm;background:#BA0C2F;margin:0 -15mm}}
h1{{font-size:20pt;margin:5.5mm 0 0;line-height:1.2}} h1 .lat{{font-size:12pt;font-weight:400;color:#5a5a7a}}
.sub{{color:#BA0C2F;font-weight:700;font-size:11pt;margin-top:1mm}}
.meta{{display:flex;justify-content:space-between;border-top:1px solid #d8d8e2;border-bottom:1px solid #d8d8e2;padding:2.5mm 0;margin:4mm 0 2mm}}
h2{{font-size:10.5pt;text-transform:uppercase;letter-spacing:1px;margin:4mm 0 2mm;border-inline-start:3px solid #BA0C2F;padding-inline-start:3mm}}
h3{{font-size:10pt;margin:0 0 1mm}}
table.itin{{width:100%;border-collapse:collapse}} .itin th{{background:#000033;color:#fff;text-align:start;padding:1.6mm 3mm;font-size:8.8pt}}
.itin td{{padding:1.05mm 3mm;border-bottom:1px solid #e4e4ec}} .itin tr:nth-child(odd) td{{background:#f4f4f8}}
.itin .d{{white-space:nowrap;width:30%;font-weight:700}} .itin .t{{white-space:nowrap;text-align:end;direction:ltr}}
.pg[dir=rtl] .itin .t{{text-align:left;direction:rtl}}
.cards{{display:flex;gap:3mm}} .card{{flex:1;border:1px solid #000033;border-top:4px solid #BA0C2F;padding:2.5mm 3mm;text-align:center}}
.card .cat{{font-size:8.6pt;color:#44445f}} .card .amt{{font-size:14pt;font-weight:700;margin-top:.5mm}}
.card.so{{border-color:#bbb;border-top-color:#bbb;color:#999}} .card.so .amt{{font-size:11pt;color:#999}}
.cols{{display:flex;gap:8mm;margin-top:4mm}} .cols>div:first-child{{flex:0 0 38%}} .cols>div{{flex:1}} ul{{margin:0;padding-inline-start:5mm}} li{{margin:.3mm 0}}
ul.inc li::marker{{color:#1a7f3c}} ul.exc{{columns:2;column-gap:5mm}} ul.exc li::marker{{color:#BA0C2F}}
.note{{margin-top:3mm;background:#f4f4f8;padding:2.2mm 3.5mm;border-inline-start:3px solid #000033}}
.sig{{margin-top:4mm;font-weight:700}}
footer{{position:absolute;left:0;right:0;bottom:0;height:22mm;border-top:2.2mm solid #BA0C2F;background:#fff;display:flex;align-items:center;justify-content:space-between;padding:0 15mm;direction:ltr}}
footer img{{height:9mm}} footer .ag{{text-align:right;font-size:8.6pt;font-weight:700;color:#000033}} footer .ag span{{color:#BA0C2F;font-weight:400}}"""
def doc(pages): return f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{''.join(pages)}</body></html>"
os.makedirs(OUT, exist_ok=True)
open(f'{OUT}/all.html','w').write(doc([page(s,L) for s in S for L in ('en','fa')]))
for s in S: open(f"{OUT}/{s['key']}.html",'w').write(doc([page(s,'en'),page(s,'fa')]))
print(len(S))
