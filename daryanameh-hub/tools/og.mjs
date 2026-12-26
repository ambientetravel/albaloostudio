/* Share cards, 1200×630: the picture a link shows in Telegram, WhatsApp and Google.
   A browser draws them because Persian needs real shaping.
     python3 build.py && node tools/og.mjs [key …] && python3 build.py
   Needs Playwright (NODE_PATH or PLAYWRIGHT=/path/to/playwright/index.mjs). Only missing cards
   are drawn; name a key, or --all, to redraw. */
import fs from 'fs'; import path from 'path'; import { fileURLToPath } from 'url';
const { chromium } = await import(process.env.PLAYWRIGHT || 'playwright').then(m => m.default || m);
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..'), S = f => path.join(root, 'static', f), P = f => path.join(root, 'public', f);
const list = JSON.parse(fs.readFileSync(path.join(root, 'tools/og-list.json'))), args = process.argv.slice(2), out = k => S(`img/og/${k}.jpg`);
const want = list.filter(c => args.includes('--all') || args.includes(c.key) || (!args.length && !fs.existsSync(out(c.key))));
const mime = { webp: 'image/webp', svg: 'image/svg+xml', jpg: 'image/jpeg', png: 'image/png', woff2: 'font/woff2' };
const uri = f => { const p = fs.existsSync(P(f)) ? P(f) : S(f); return `data:${mime[f.split('.').pop()]};base64,${fs.readFileSync(p).toString('base64')}`; };
const face = (n, f, w = 400, x = '') => `@font-face{font-family:${n};src:url(${uri('fonts/' + f)});font-weight:${w};${x}}`;
const css = face('V', 'vazirmatn-ar.woff2', '100 900') + face('M', 'markazi-ar.woff2', '400 700') + face('G', 'gulzar-brand.woff2') + face('C', 'cormorant-la.woff2') + `
*{box-sizing:border-box;margin:0} body{width:1200px;height:630px;overflow:hidden;background:#060b10;color:#f1ebdf;font-family:V;direction:rtl;position:relative}
.bg{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:50% 60%} .sh{position:absolute;inset:0}
.photo .sh{background:linear-gradient(to top,rgba(6,11,16,.93),rgba(6,11,16,.25) 70%,rgba(6,11,16,.35))} .map .bg{left:0;right:auto;width:64%} .map .sh{background:linear-gradient(to left,#060b10 40%,transparent 66%)}
.b{position:absolute;top:34px;right:56px;font:400 60px/1.4 G} .t{position:absolute;right:56px;bottom:112px;max-width:1040px;font:500 112px/1.02 M;text-wrap:balance} .map .t{max-width:600px;font-size:98px} .s{position:absolute;right:56px;bottom:50px;font-size:27px;color:#dcb987;max-width:1000px;white-space:nowrap}
.home .cab{position:absolute;inset:0;background:50% 50%/1640px no-repeat} .home .sh{background:linear-gradient(to left,rgba(6,11,16,.72),transparent 45%,transparent 60%,rgba(6,11,16,.6))} .home .b{font-size:250px;top:20px;right:44px;line-height:1.3;text-shadow:0 4px 40px rgba(6,11,16,.6)} .home .s{color:#f1ebdf;font-size:30px;text-shadow:0 2px 14px #060b10} .home .la{position:absolute;left:52px;bottom:52px;font:400 26px C;letter-spacing:.42em;color:#dcb987}`;
const esc = t => t.replace(/&/g, '&amp;').replace(/</g, '&lt;');
const html = c => `<style>${css}</style><body class="${c.kind}">${c.kind === 'home' ? `<img class="bg" src="${uri('img/sea-dusk.webp')}"><div class="cab" style="background-image:url(${uri('img/cabin.webp')})"></div>` : c.bg ? `<img class="bg" src="${uri(c.bg)}">` : ''}<div class="sh"></div><div class="b">دریانامه</div>${c.kind === 'home' ? '<div class="la" dir="ltr">DARYANAMEH</div>' : `<div class="t">${esc(c.title)}</div>`}<div class="s">${esc(c.small || '')}</div>`;
fs.mkdirSync(S('img/og'), { recursive: true }); const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 1200, height: 630 } });
for (const c of want) { await p.setContent(html(c)); await p.evaluate(() => Promise.all([document.fonts.ready, ...[...document.images].map(i => i.decode().catch(() => {}))])); await p.screenshot({ path: out(c.key), type: 'jpeg', quality: 84 }); }
await b.close(); console.log('drew', want.length, 'of', list.length, 'share cards');
