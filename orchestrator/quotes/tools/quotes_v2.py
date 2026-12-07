import sys, os, html
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quotes_data import S, T, fa
P, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)
e = html.escape
def eur(n, L): return f"€ {n:,}" if L=='en' else fa(f"{n:,}".replace(',', '٬')) + ' یورو'
# buy data: mscbook € pp, CruiseMaster $ pp, site € from
BUY = {'armonia-13jun': dict(mb=[959,1099,None,1719], cm=[1171,1301,None,1941], site=899),
       'orchestra-12jun': dict(mb=[989,1089,1159,2578], cm=[1101,1181,1281,2876], site=999),
       'orchestra-15jun': dict(mb=[949,1039,None,2578], cm=[1041,1141,None,2876], site=999),
       'splendida-11jun': dict(mb=[1388,1468,1558,2078], cm=[1613,1673,1783,2453], site=1329),
       'splendida-14jun': dict(mb=[1388,1508,1608,2128], cm=[1663,1793,1883,2433], site=1369)}
FX = 0.92584
FONTS = f"""@font-face{{font-family:V;src:url({P}/vazirmatn-arabic-400-normal.woff2);font-weight:400}}
@font-face{{font-family:V;src:url({P}/vazirmatn-arabic-700-normal.woff2);font-weight:700}}
@font-face{{font-family:V;src:url({P}/vazirmatn-latin-400-normal.woff2);font-weight:400;unicode-range:U+0000-00FF,U+2013,U+20AC}}
@font-face{{font-family:V;src:url({P}/vazirmatn-latin-700-normal.woff2);font-weight:700;unicode-range:U+0000-00FF,U+2013,U+20AC}}
@page{{size:A4;margin:0}} *{{box-sizing:border-box}} body{{margin:0;font-family:V,Arial,sans-serif;color:#000033}}
.pg{{width:210mm;height:297mm;position:relative;padding:0 13mm;page-break-after:always;overflow:hidden}}
header{{background:#000033;color:#fff;margin:0 -13mm;padding:5mm 13mm 4mm;display:flex;justify-content:space-between;align-items:center;direction:ltr}}
.brand{{font-weight:700;font-size:16pt;letter-spacing:4px}} .doc{{text-align:right;font-weight:700;font-size:9pt;letter-spacing:1px}} .doc small{{font-weight:400;opacity:.8;letter-spacing:0}}
.redrule{{height:1.8mm;background:#BA0C2F;margin:0 -13mm}}
footer{{position:absolute;left:0;right:0;bottom:0;height:17mm;border-top:1.8mm solid #BA0C2F;display:flex;align-items:center;justify-content:space-between;padding:0 13mm;direction:ltr}}
footer img{{height:7.5mm}} footer .ag{{text-align:right;font-size:8pt;font-weight:700}} footer .ag span{{color:#BA0C2F;font-weight:400}}"""
# ---------------- CLIENT: one page per sailing, EN top half / FA bottom half
CCSS = FONTS + """
body{font-size:8.3pt;line-height:1.42}
.half{height:122mm;padding-top:3.5mm;overflow:hidden}
.half+.half{border-top:1px dashed #BA0C2F}
h1{font-size:14pt;margin:0;line-height:1.2} h1 .lat{font-size:9.5pt;font-weight:400;color:#5a5a7a}
.sub{color:#BA0C2F;font-weight:700;font-size:9pt}
.meta{display:flex;justify-content:space-between;border-top:1px solid #d8d8e2;border-bottom:1px solid #d8d8e2;padding:1mm 0;margin:1.5mm 0}
h2{font-size:8.6pt;text-transform:uppercase;letter-spacing:.8px;margin:2mm 0 1mm;border-inline-start:3px solid #BA0C2F;padding-inline-start:2mm}
.grid{display:flex;gap:4mm} .grid table{flex:1;border-collapse:collapse;align-self:flex-start}
.grid td{padding:.55mm 1.6mm;border-bottom:1px solid #e4e4ec;white-space:nowrap} .grid tr:nth-child(odd) td{background:#f4f4f8}
.grid .d{font-weight:700} .grid .t{text-align:end;color:#44445f}
.cards{display:flex;gap:2.5mm} .card{flex:1;border:1px solid #000033;border-top:3px solid #BA0C2F;padding:1mm 2mm;text-align:center}
.card .cat{font-size:7.6pt;color:#44445f} .card .amt{font-size:11.5pt;font-weight:700}
.card.so{border-color:#bbb;color:#999} .card.so .amt{font-size:9pt}
.ln{margin-top:1.3mm} .ln b{color:#000033}
"""
def half(s, L):
    t = T[L]; en = L=='en'
    ship = s['ship'] if en else f"{s['ship_fa']} <span class='lat'>({s['ship']})</span>"
    rows = [f"<tr><td class='d'>{e(r[0] if en else r[1])}</td><td>{e(r[2] if en else r[3])}</td><td class='t'>{e(r[4] if en else r[5])}</td></tr>" for r in s['it']]
    k = (len(rows)+1)//2
    grid = f"<div class='grid'><table>{''.join(rows[:k])}</table><table>{''.join(rows[k:])}</table></div>"
    cards = ''.join(f"<div class='card{' so' if v is None else ''}'><div class='cat'>{e(a if en else b)}</div><div class='amt'>{t['so'] if v is None else eur(v,L)}</div></div>" for a,b,v in s['p'])
    nights = t['nights'].format(s['n'] if en else fa(s['n']))
    sep = ', ' if en else '، '
    return f"""<div class='half' dir='{t['dir']}'>
<h1>{ship}</h1><div class='sub'>{e(s['route'] if en else s['route_fa'])} · {nights}</div>
<div class='meta'><b>{e(s['dates'] if en else s['dates_fa'])}</b><span>{t['pax']}: <b>{t['paxv']}</b></span></div>
<h2>{t['it']}</h2>{grid}
<h2>{t['rate']}</h2><div class='cards'>{cards}</div>
<div class='ln'><b>{t['inc']}:</b> {sep.join(t['incv'])}</div>
<div class='ln'><b>{t['exc']}:</b> {sep.join(t['excv'])}</div>
<div class='ln'><b>{t['visa']}:</b> {e(s['visa'] if en else s['visa_fa'])}</div>
<div class='ln'><b>{t['val']}:</b> {t['valv']}</div></div>"""
def cpage(s):
    return f"""<section class='pg'><header><div class='brand'>MSC CRUISES</div><div class='doc'>CRUISE QUOTATION · پیشنهاد قیمت کروز<br><small>Issued 6 December 2026 · Prepared by NikAfarid, Cruise Desk</small></div></header><div class='redrule'></div>
{half(s,'en')}{half(s,'fa')}
<footer><img src='{P}/logo.png'><div class='ag'>Authorised Sales Agent of MSC Cruises · نمایندهٔ رسمی فروش MSC Cruises<br><span>boutimar.ir</span></div></footer></section>"""
def cdoc(pages): return f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{CCSS}</style></head><body>{''.join(pages)}</body></html>"
open(f'{OUT}/client-all.html','w').write(cdoc([cpage(s) for s in S]))
for s in S: open(f"{OUT}/client-{s['key']}.html",'w').write(cdoc([cpage(s)]))
# ---------------- INTERNAL / ACCOUNTING (Persian)
ICSS = FONTS + """
body{font-size:9.2pt;line-height:1.6}
.pg{direction:rtl} .body{padding-top:4mm}
h1{font-size:15pt;margin:0 0 1mm} h2{font-size:10.5pt;margin:4mm 0 1.5mm;border-inline-start:3px solid #BA0C2F;padding-inline-start:2mm}
.warn{background:#BA0C2F;color:#fff;font-weight:700;padding:1.5mm 3mm;margin:2mm 0;text-align:center}
table{width:100%;border-collapse:collapse;margin:1mm 0} th{background:#000033;color:#fff;padding:1.2mm 2mm;text-align:right;font-size:8.6pt}
td{padding:1.1mm 2mm;border-bottom:1px solid #e4e4ec} tr:nth-child(even) td{background:#f4f4f8}
td.n,th.n{text-align:left;direction:ltr;white-space:nowrap} .hl{font-weight:700;background:#eaf3ea!important}
.box{border:1px solid #000033;padding:2mm 3mm;margin:1.5mm 0} .blank{display:inline-block;min-width:55mm;border-bottom:1px solid #000033;height:4.5mm;vertical-align:bottom}
ul,ol{margin:.5mm 0;padding-inline-start:5mm} li{margin:.4mm 0} .lat{direction:ltr;unicode-bidi:embed}
.files td:first-child{font-weight:700;direction:ltr;text-align:left;white-space:nowrap}
"""
def ipage(inner, sub):
    return f"""<section class='pg'><header><div class='brand'>MSC CRUISES</div><div class='doc'>INTERNAL · ACCOUNTING · فقط داخلی<br><small>{sub}</small></div></header><div class='redrule'></div>
<div class='body'>{inner}</div>
<footer><img src='{P}/logo.png'><div class='ag'>فقط داخلی — برای مسافر ارسال نشود · NikAfarid<br><span>boutimar.ir</span></div></footer></section>"""
n = lambda x: f"{x:,}"
CAT = ['کابین داخلی','کابین با پنجره','کابین بالکن‌دار','سوئیت / یات‌کلاب']
cover = f"""<h1>راهنمای فروش و پرداخت — MSC ژوئن ۲۰۲۷</h1>
<div>به: بهناز، دپارتمان کروز · رونوشت: حسابداری · از: نیک‌آفرید · ۶ دسامبر ۲۰۲۶</div>
<div class='warn'>این فایل داخلی است. فقط فایل‌هایی که اسمشان با CLIENT شروع می‌شود برای مسافر فرستاده شود.</div>
<h2>کدام فایل برای کیست؟</h2>
<table class='files'><tr><th>فایل</th><th>برای</th><th>چه چیزی دارد</th></tr>
<tr><td>CLIENT-MSC-&lt;کشتی&gt;-&lt;تاریخ&gt;.pdf</td><td><b>مسافر</b></td><td>یک صفحه: نیمهٔ بالا انگلیسی، نیمهٔ پایین فارسی. برنامهٔ سفر، <b>قیمت فروش</b>، شامل/غیرشامل، ویزا، اعتبار. بدون نرخ خرید.</td></tr>
<tr><td>CLIENT-MSC-JUNE-2027-ALL.pdf</td><td><b>مسافر</b></td><td>همان ۵ صفحه در یک فایل (برای مسافری که چند تاریخ را مقایسه می‌کند).</td></tr>
<tr><td>INTERNAL-ACCOUNTING-MSC-JUNE-2027.pdf</td><td><b>بهناز + حسابداری</b></td><td>همین فایل: نرخ خرید، منبع، محتوای نرخ، سود، و مراحل پرداخت. <b>هرگز برای مسافر نه.</b></td></tr></table>
<h2>خلاصه در یک نگاه</h2>
<ul>
<li><b>منبع خرید هر ۵ سفر: mscbook.com</b> (سامانهٔ آژانس‌های MSC، بازار آلمان). در هر کابین از CruiseMaster ارزان‌تر است.</li>
<li><b>قیمت فروش = نرخ خرید mscbook + ۸۴ یورو</b> هر نفر (۷ شب) یا <b>+ ۱۱۷ یورو</b> هر نفر (۹ شب). سود هر کابین دونفره: ۱۶۸ یورو (۷ شب) / ۲۳۴ یورو (۹ شب).</li>
<li>همهٔ نرخ‌ها کرایهٔ <b class='lat'>BLACK FRIDAY</b> است و حدود <b>۸ دسامبر ۲۰۲۶</b> تمام می‌شود. قبل از گرفتن پول از مسافر، قیمت را در mscbook دوباره چک کنید.</li></ul>
<h2>داخل نرخ چیست؟ (طبق mscbook)</h2>
<ul><li>کرایهٔ «فقط کروز» (<span class='lat'>BLACK FRIDAY, cruise only</span>): کابین در کشتی، بدون پرواز، بدون بستهٔ نوشیدنی.</li>
<li><span class='lat'>inkl. HSC</span> = هزینهٔ خدمات هتلی (سرویس) داخل قیمت است.</li>
<li><b>عوارض بندر:</b> صفحهٔ mscbook جدا ننوشته است. در CruiseMaster صریحاً داخل قیمت است. <b>در صفحهٔ رزرو mscbook چک کنید</b>؛ اگر جدا اضافه شد، به آقای مظفری خبر بدهید چون قیمت مسافر باید اصلاح شود.</li>
<li><b>سطح تجربه</b> (<span class='lat'>Bella / Fantastica</span>) در mscbook دیده نشد. CruiseMaster «Fantastica» است.</li></ul>
<h2>پرداخت — مراحل برای اطلاع حسابداری</h2>
<table><tr><th style='width:30%'>مرحله</th><th style='width:14%'>چه کسی</th><th>چطور</th></tr>
<tr><td><b>۱. پرداخت مسافر به ما</b><br>مسافر خارج از ایران</td><td>مسافر</td><td><b>کارت اعتباری</b> یا <b>حوالهٔ بانکی</b> به حساب شرکت ما (<span class='lat'>ATZ Ambiente Turizm</span> یا <span class='lat'>Ambiente Tours GmbH</span>).</td></tr>
<tr><td><b>۱. پرداخت مسافر به ما</b><br>مسافر داخل ایران</td><td>مسافر → بهناز</td><td><b>یورو نقد</b> در دفتر تهران (بهناز رسید می‌دهد)، <b>یا</b> حواله از طریق صرافی؛ مسافر <b>کپی رسید حواله</b> را به بهناز در دفتر تهران می‌دهد.</td></tr>
<tr><td><b>۲. رزرو</b></td><td>حساب آژانس</td><td>رزرو در mscbook. mscbook شمارهٔ رزرو و تأییدیه با مبلغ و مهلت پرداخت می‌دهد. (نیک‌آفرید رزرو نمی‌کند.)</td></tr>
<tr><td><b>۳. پرداخت ما به MSC</b></td><td>شرکت ما</td><td>معمولاً <b><span class='lat'>ATZ Ambiente Turizm</span> (ترکیه)</b> خریدار است: درخواست را به <b><span class='lat'>Ambiente Tours GmbH</span> (آلمان، آقای سیروس نوری‌شاد)</b> می‌دهد، شرکت آلمان از MSC رزرو می‌کند و به MSC می‌پردازد، و ATZ مبلغ را به شرکت آلمان می‌پردازد. قاعده: هر شرکتی که پول مسافر را دریافت کرده، به شرکت دیگر پرداخت می‌کند. مبلغ را از تأییدیهٔ MSC بردارید.</td></tr>
<tr><td><b>۴. مدارک برای حسابداری</b></td><td>بهناز</td><td>فرم صفحهٔ همان سفر + تأییدیهٔ mscbook + رسید پول مسافر (رسید نقدی، رسید کارت، یا کپی حوالهٔ بانکی/صرافی).</td></tr></table>
<div class='box'>هیچ پرداختی از حساب‌های ایران به MSC انجام نمی‌شود؛ پرداخت به MSC فقط از طریق <span class='lat'>ATZ</span> ← <span class='lat'>Ambiente Tours GmbH</span>.</div>"""
_i = cover.index("<h2>پرداخت — مراحل")
pages = [ipage(cover[:_i], 'Guide · 6 December 2026'), ipage("<h1>پرداخت و حسابداری — MSC ژوئن ۲۰۲۷</h1>" + cover[_i:], 'Payment · 6 December 2026')]
for s in S:
    b = BUY[s['key']]; per = 84 if s['n']==7 else 117
    rows = ''
    for i,(cat_en,cat_fa,sell) in enumerate(s['p']):
        mb, cm = b['mb'][i], b['cm'][i]
        if mb is None: rows += f"<tr><td>{cat_fa}</td><td colspan='6'>ظرفیت تکمیل — نفروشید</td></tr>"; continue
        cme = round(cm*FX)
        rows += f"<tr><td>{cat_fa}</td><td class='n hl'>€ {n(mb)}</td><td class='n'>€ {n(mb*2)}</td><td class='n'>$ {n(cm)} ≈ € {n(cme)}</td><td class='n'>€ {n(sell)}</td><td class='n'>€ {n(sell*2)}</td><td class='n'>€ {n(per*2)}</td></tr>"
    inner = f"""<h1>{s['ship_fa']} <span class='lat'>({s['ship']})</span> · {fa(s['n'])} شب</h1>
<div>{e(s['dates_fa'])} · {e(s['route_fa'])}</div>
<h2>نرخ خرید و فروش (۲ بزرگسال، کابین دونفره)</h2>
<table><tr><th>کابین</th><th class='n'>خرید mscbook / نفر</th><th class='n'>خرید / کابین</th><th class='n'>CruiseMaster / نفر</th><th class='n'>فروش / نفر</th><th class='n'>فروش / کابین</th><th class='n'>سود / کابین</th></tr>{rows}</table>
<ul><li><b>منبع خرید: mscbook.com</b>، کرایهٔ <span class='lat'>BLACK FRIDAY</span>، فقط کروز، <span class='lat'>inkl. HSC</span>. خوانده‌شده ۵ دسامبر ۲۰۲۶ ساعت ۲۱:۰۰.</li>
<li>CruiseMaster فقط برای مقایسه (نرخ ECB ۴ دسامبر: ۱ دلار = ۰٫۹۲۵۸۴ یورو). از آن نخرید؛ گران‌تر است.</li>
<li>قیمت سایت boutimar.ir و cruise24.ir برای این سفر: <b>€ {n(b['site'])}</b> (از). برای قیمت‌دادن استفاده نشود.</li></ul>
<h2>فرم پرداخت برای حسابداری</h2>
<div class='box'>
نام مسافران: <span class='blank'></span> &nbsp; کابین انتخاب‌شده: <span class='blank'></span><br>
مبلغ دریافتی از مسافر (یورو): <span class='blank'></span> &nbsp; تاریخ دریافت: <span class='blank'></span><br>
روش دریافت: ☐ کارت اعتباری &nbsp; ☐ حوالهٔ بانکی &nbsp; ☐ یورو نقد (دفتر تهران) &nbsp; ☐ حواله از صرافی (کپی ضمیمه)<br>
شمارهٔ رزرو mscbook: <span class='blank'></span> &nbsp; مبلغ پرداختی به MSC طبق تأییدیه: <span class='blank'></span><br>
مهلت پرداخت به MSC: <span class='blank'></span><br>پرداخت ATZ به GmbH: تاریخ و مبلغ <span class='blank'></span> &nbsp; پرداخت GmbH به MSC: ☐ انجام شد &nbsp; تاریخ پرداخت: <span class='blank'></span><br>
سود این رزرو (دریافتی − پرداختی): <span class='blank'></span> &nbsp; امضای بهناز: <span class='blank'></span></div>
<h2>شرایط کنسلی (CruiseMaster، MSC تا ۱۵ شب — برای mscbook از تأییدیه چک شود)</h2>
<div>۶۰ روز یا بیشتر: ۶۵ دلار هر نفر · ۵۹–۳۰ روز: ۲۵٪ · ۲۹–۲۲ روز: ۴۰٪ · ۲۱–۱۵ روز: ۶۰٪ · ۱۴–۶ روز: ۸۰٪ · ۵ روز یا کمتر / عدم حضور: ۱۰۰٪</div>"""
    pages.append(ipage(inner, f"{s['ship']} · {s['dates']}"))
open(f'{OUT}/internal.html','w').write(f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{ICSS}</style></head><body>{''.join(pages)}</body></html>")
print('ok')
