import re, sys, html
src, out, base_dir = sys.argv[1], sys.argv[2], sys.argv[3]
text = open(src, encoding='utf-8').read()
text = re.sub(r'</?div[^>]*>', '', text)
fa = lambda s: bool(re.search(r'[؀-ۿ]', s))
def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', s)
    s = re.sub(r'(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?!\w)', r'<i>\1</i>', s)
    s = re.sub(r'`([^`]+)`', r'<code>\1</code>', s)
    return s
lines = text.split('\n'); o = []; i = 0
while i < len(lines):
    l = lines[i]
    if l.startswith('```'):
        j = i + 1; buf = []
        while j < len(lines) and not lines[j].startswith('```'): buf.append(lines[j]); j += 1
        blk = '\n'.join(buf); d = 'rtl' if fa(blk) else 'ltr'
        o.append(f'<pre dir="{d}" class="{d}">{html.escape(blk)}</pre>'); i = j + 1; continue
    if l.startswith('|'):
        rows = []
        while i < len(lines) and lines[i].startswith('|'): rows.append(lines[i]); i += 1
        cells = lambda r: [c.strip() for c in r.strip().strip('|').split('|')]
        t = '<table><tr>' + ''.join(f'<th>{inline(c)}</th>' for c in cells(rows[0])) + '</tr>'
        for r in rows[2:]: t += '<tr>' + ''.join(f'<td>{inline(c)}</td>' for c in cells(r)) + '</tr>'
        o.append(t + '</table>'); continue
    m = re.match(r'(#{1,3}) (.*)', l)
    if m: o.append(f'<h{len(m[1])}>{inline(m[2])}</h{len(m[1])}>'); i += 1; continue
    if l.strip() == '---': o.append('<hr>'); i += 1; continue
    if re.match(r'\s*- ', l):
        items = []
        while i < len(lines) and re.match(r'\s*- ', lines[i]): items.append(re.sub(r'^\s*- ', '', lines[i])); i += 1
        o.append('<ul>' + ''.join(f'<li>{inline(x)}</li>' for x in items) + '</ul>'); continue
    if l.strip(): o.append(f'<p>{inline(l)}</p>')
    i += 1
rtl = fa(text[:400])
d = 'rtl' if rtl else 'ltr'; al = 'right' if rtl else 'left'
css = f'''@font-face{{font-family:V;src:url({base_dir}/vazirmatn-arabic-400-normal.woff2);font-weight:400}}
@font-face{{font-family:V;src:url({base_dir}/vazirmatn-arabic-700-normal.woff2);font-weight:700}}
@font-face{{font-family:V;src:url({base_dir}/vazirmatn-latin-400-normal.woff2);font-weight:400;unicode-range:U+0000-00FF}}
@font-face{{font-family:V;src:url({base_dir}/vazirmatn-latin-700-normal.woff2);font-weight:700;unicode-range:U+0000-00FF}}
@page{{size:A4;margin:15mm 14mm}}
body{{font-family:V,Tahoma,sans-serif;direction:{d};font-size:10.5pt;line-height:1.7;color:#1d2b2f}}
h1{{color:#0e4a52;font-size:17pt;border-bottom:3px solid #0e4a52;padding-bottom:4px}}
h2{{color:#0e4a52;font-size:13pt;margin-top:18px;page-break-after:avoid}}
table{{border-collapse:collapse;width:100%;margin:8px 0;page-break-inside:avoid}}
th{{background:#0e4a52;color:#fff;padding:4px 7px;text-align:{al}}}
td{{border-bottom:1px solid #d5e2e3;padding:4px 7px}}
tr:nth-child(even) td{{background:#f3f8f8}}
pre{{font-family:V,Menlo,monospace;white-space:pre-wrap;background:#f6f9f9;border:1px solid #d5e2e3;border-radius:6px;padding:10px 14px;font-size:9.6pt;line-height:1.65;page-break-inside:avoid}}
pre.rtl{{direction:rtl;text-align:right}} pre.ltr{{direction:ltr;text-align:left;font-family:Menlo,monospace;font-size:8.8pt}}
code{{direction:ltr;unicode-bidi:embed;font-size:9pt;background:#eef;padding:1px 4px}}
hr{{border:0;border-top:1px solid #cfdcdd;margin:14px 0}}'''
open(out, 'w', encoding='utf-8').write(f'<!DOCTYPE html><html dir="{d}"><head><meta charset="utf-8"><style>{css}</style></head><body>' + '\n'.join(o) + '</body></html>')
