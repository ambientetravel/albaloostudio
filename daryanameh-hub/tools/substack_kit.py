#!/usr/bin/env python3
"""Substack kit — turns what is already on daryanameh.com into Substack posts.

    python3 tools/substack_kit.py              # every long read + this Thursday's letter
    python3 tools/substack_kit.py --letter 2026-10-15

Writes distribution/substack/ (not deployed, not committed; rebuild any time):

  index.html           what is there and how to post it
  post-<slug>.html     one long read, ready to paste into Substack's editor
  letter-<date>.html   the Thursday letter: the newest long read in full, the week's
                       news as headlines, one fact from the reference desk

How it travels (decided 12 Dec 2026, see HANDOFF.md):
  the site publishes first and stays the home; Substack carries the same piece to
  readers' inboxes and the Substack app, and every post ends with the line naming
  where it ran first. Long reads stay free on both: reach is what sponsors pay for.

Each page has three copy buttons: title, subtitle, body. Copy the body as rich text
and paste it into a new Substack post; headings, lists, quotes and links survive.
Links and images point at daryanameh.com, so images only come through once the site
is live there. The same hard-rule check as build.py runs on every page written.
"""
from __future__ import annotations
import argparse, datetime, html, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import build  # noqa: E402  (same loaders, so the kit can never drift from the site)

OUT = HERE / "distribution" / "substack"
BANNED = re.compile(r"خلیج\s*عربی|arabian\s+gulf", re.I)


def absolute(fragment: str, dom: str) -> str:
    """Site-relative links and images become absolute: a pasted post has no site around it."""
    return re.sub(r'(href|src)="/(?!/)', lambda m: f'{m.group(1)}="{dom}/', fragment)


def thursday(d: datetime.date) -> datetime.date:
    return d + datetime.timedelta(days=(3 - d.weekday()) % 7)


PAGE = """<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<style>
:root{{--bg:#f5f0e7;--ink:#141a24;--muted:#5b6473;--line:rgba(20,26,36,.14);--accent:#1d3b5c;--card:#fff}}
@media (prefers-color-scheme:dark){{:root{{--bg:#0e1116;--ink:#e9e4da;--muted:#9aa3b0;--line:rgba(233,228,218,.16);--accent:#8dbbe0;--card:#151a22}}}}
body{{margin:0;background:var(--bg);color:var(--ink);font:17px/1.9 Vazirmatn,Tahoma,sans-serif}}
.wrap{{max-width:720px;margin:0 auto;padding:2rem 16px 4rem;display:flex;flex-direction:column;gap:1.2rem}}
.bar{{display:flex;flex-wrap:wrap;gap:.5rem;align-items:center;font-size:.85rem;color:var(--muted)}}
button{{font:inherit;font-size:.85rem;border:1px solid var(--accent);color:var(--accent);background:transparent;border-radius:999px;padding:.35rem .9rem;cursor:pointer}}
.field{{background:var(--card);border:1px solid var(--line);border-radius:6px;padding:.8rem 1rem}}
.field small{{display:block;color:var(--muted);font-size:.75rem}}
.post{{background:var(--card);border:1px solid var(--line);border-radius:6px;padding:1.4rem}}
.post img{{max-width:100%;height:auto}} .post a{{color:var(--accent)}}
.note{{font-size:.85rem;color:var(--muted)}}
</style></head><body><div class="wrap">
{body}
</div>
<script>
async function cp(id, rich){{
  const el = document.getElementById(id), btn = event.currentTarget;
  try {{
    if (rich && window.ClipboardItem) {{
      await navigator.clipboard.write([new ClipboardItem({{'text/html': new Blob([el.innerHTML], {{type:'text/html'}}),
                                                           'text/plain': new Blob([el.innerText], {{type:'text/plain'}})}})]);
    }} else {{ await navigator.clipboard.writeText(el.innerText.trim()); }}
    btn.textContent = 'کپی شد';
  }} catch (e) {{
    const r = document.createRange(); r.selectNodeContents(el); const s = getSelection(); s.removeAllRanges(); s.addRange(r);
    btn.textContent = 'انتخاب شد؛ Ctrl+C';
  }}
}}
</script></body></html>"""


def post_page(kind: str, title: str, subtitle: str, body_html: str, back: str) -> str:
    return PAGE.format(title=html.escape(title), body=f"""
<p class="bar"><a href="index.html">← همهٔ پست‌ها</a> · {html.escape(kind)}</p>
<div class="field"><small>عنوان</small><div id="t">{html.escape(title)}</div></div>
<p class="bar"><button onclick="cp('t')">کپی عنوان</button></p>
<div class="field"><small>زیرعنوان</small><div id="s">{html.escape(subtitle)}</div></div>
<p class="bar"><button onclick="cp('s')">کپی زیرعنوان</button></p>
<div class="post" id="b" dir="rtl">{body_html}</div>
<p class="bar"><button onclick="cp('b', true)">کپی متن (با قالب)</button> {back}</p>
""")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--letter", help="date of the Thursday letter, YYYY-MM-DD (default: the coming Thursday)")
    a = ap.parse_args()

    site = build.load("site")
    dom = site["brand"]["domain"].rstrip("/")
    brand = site["brand"]["fa"]
    articles = build.load_articles()
    news, _ = build.load_news()
    facts = build.load("didyouknow")
    OUT.mkdir(parents=True, exist_ok=True)
    written, bad = [], 0

    def first_ran(url: str) -> str:
        return f'<p><em>این نوشته نخست در <a href="{url}">{html.escape(brand)}</a> منتشر شد.</em></p>'

    def body_of(art: dict) -> str:
        url = f"{dom}/journal/{art['slug']}/"
        hero = ""
        if art.get("hero"):
            hero = f'<p><img src="{dom}/{art["hero"]}" alt="{html.escape(art.get("hero_alt", ""))}"></p>'
            if art.get("hero_credit"):
                hero += f"<p><small>{html.escape(art['hero_credit'])}</small></p>"
        src = f"<p><small>منبع رقم‌ها: {html.escape(art['source'])}</small></p>" if art.get("source") else ""
        return absolute(hero + art["html"] + src + first_ran(url), dom)

    for art in articles:
        url = f"{dom}/journal/{art['slug']}/"
        page = post_page("نوشتهٔ بلند", art["title"], art.get("summary", ""), body_of(art),
                         f'<a href="{url}">روی سایت</a>')
        name = f"post-{art['slug']}.html"
        (OUT / name).write_text(page, encoding="utf-8")
        written.append((name, art["title"], art.get("date", "")))

    # The Thursday letter: newest long read in full, the week's news, one reference fact.
    day = datetime.date.fromisoformat(a.letter) if a.letter else thursday(datetime.date.today())
    lead = articles[0] if articles else None
    week = [n for n in news if n.get("date") and day - datetime.timedelta(days=7) < datetime.date.fromisoformat(n["date"][:10]) <= day]
    news_note = ""
    if not week:
        week = news[:3]
        news_note = "<p><small>[ویراستار: این هفته خبر تازه‌ای در میز خبر نیست؛ این سه، آخرین خبرهای منتشرشده‌اند. پیش از ارسال عوض کنید یا این بخش را بردارید.]</small></p>"
    fact = facts[(day.toordinal() // 7) % len(facts)] if facts else None
    parts = [f"<p>{html.escape(day.isoformat())} · {html.escape(build.jdate(day.isoformat()))}</p>",
             "<p><small>[جایگاه حامی: اگر این هفته حامی رزرو شده، متن او با برچسب «آگهی» اینجا؛ وگرنه این خط را پاک کنید.]</small></p>"]
    if lead:
        # the lead's own subheadings drop a level, so the letter's sections stay on top
        lead_body = re.sub(r"<(/?)h2>", r"<\1h3>", body_of(lead))
        parts += [f"<h2>{html.escape(lead['title'])}</h2>", lead_body]
    if week:
        parts += ["<h2>خبرهای هفته</h2>", news_note, "<ul>"] + [
            f'<li><a href="{dom}/news/{n["slug"]}/">{html.escape(n["title"])}</a>: {html.escape(n.get("summary", ""))} '
            f'<small>(منبع: {html.escape(n["source"])})</small></li>' for n in week] + ["</ul>"]
    if fact:
        link = f' <a href="{dom}/{fact["link"]}">بیشتر</a>' if fact.get("link") else ""
        parts += ["<h2>می‌دانستید؟</h2>", f"<p>{html.escape(fact['text'])}{link}</p>"]
    parts += [f'<p>همهٔ نوشته‌ها در <a href="{dom}/">{html.escape(brand)}</a>.</p>']
    letter_title = f"نامهٔ پنجشنبه · {build.jdate(day.isoformat())}"
    sub = lead["title"] if lead else ""
    name = f"letter-{day.isoformat()}.html"
    (OUT / name).write_text(post_page("نامهٔ پنجشنبه", letter_title, sub, absolute("".join(parts), dom), ""), encoding="utf-8")
    written.insert(0, (name, letter_title, day.isoformat()))

    rows = "".join(f'<li><a href="{n}">{html.escape(t)}</a> <small>{html.escape(d)}</small></li>' for n, t, d in written)
    (OUT / "index.html").write_text(PAGE.format(title="Substack kit · " + brand, body=f"""
<h1>{html.escape(brand)} روی سابستک</h1>
<p class="note">سایت اول منتشر می‌کند و خانه می‌ماند؛ سابستک همان نوشته را به صندوق ایمیل و اپ سابستک می‌برد.
هر پست با «نخست در {html.escape(brand)} منتشر شد» تمام می‌شود. نوشته‌های بلند در هر دو جا رایگان‌اند.</p>
<ol class="note"><li>یک پست تازه در سابستک باز کنید.</li><li>عنوان و زیرعنوان را جدا کپی کنید.</li>
<li>«کپی متن (با قالب)» را بزنید و در بدنهٔ پست بچسبانید.</li><li>پیش از انتشار، راست‌به‌چپ بودن را در پیش‌نمایش موبایل ببینید.</li></ol>
<p class="note">تصویرها از {html.escape(dom)} می‌آیند و تا سایت آنجا بالا نیامده، در سابستک نمایش داده نمی‌شوند.</p>
<ul>{rows}</ul>"""), encoding="utf-8")

    for p in OUT.glob("*.html"):
        if BANNED.search(p.read_text(encoding="utf-8")):
            print("HARD RULE: banned name for the Persian Gulf in", p.name); bad += 1
    print(f"substack kit: {len(written)} pages in {OUT.relative_to(HERE)} · letter {day.isoformat()} "
          f"({len(week)} news{', none this week' if news_note else ''})" + (f" · {bad} problem(s)" if bad else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
