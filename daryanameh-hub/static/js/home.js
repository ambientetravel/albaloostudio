/* دریانامه — home.js: the front page, told by scroll.
   One loop. Scroll sets a target, the picture eases toward it. Runs only under
   html.js-story; without it (no script, reduced motion) every part rests finished. */
(function () {
  window.__home = 1;
  const root = document.documentElement, $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v)), seg = (p, a, b) => clamp((p - a) / (b - a)), lerp = (a, b, t) => a + (b - a) * t;
  const io = t => t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2, out = t => 1 - Math.pow(1 - t, 3), soft = t => t * t * (3 - 2 * t);
  const fa = n => String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, '٬').replace(/\d/g, d => '۰۱۲۳۴۵۶۷۸۹'[d]);
  const story = root.classList.contains('js-story'), save = !!(navigator.connection && navigator.connection.saveData);
  let vw = innerWidth, vh = innerHeight; const nav = $('#nav');

  /* clocks: what time it is where the readers are */
  const cl = $('.clocks');
  if (cl) { const tick = () => $$('[data-tz]', cl).forEach(e => { e.textContent = new Intl.DateTimeFormat('fa-IR', { hour: '2-digit', minute: '2-digit', hour12: false, timeZone: e.dataset.tz }).format(new Date()); });
    try { tick(); cl.hidden = false; setInterval(tick, 20000); } catch (e) { /* no such zone: the row stays hidden */ } }

  /* sections: opening one shows its picture */
  const rooms = $$('.room'), pics = $$('.rooms__pic img');
  rooms.forEach(r => r.addEventListener('toggle', () => { if (!r.open) return; rooms.forEach(o => { if (o !== r) o.open = false; }); pics.forEach(i => i.classList.toggle('is-on', i.dataset.k === r.dataset.k)); }));

  /* the globe is drawn for everyone with script; it only turns by scroll when motion is welcome */
  const gsec = $('.globe'), gcv = $('.globe__c'), cards = $$('.gcard'); let globe = null, G = null;
  const place = el => el.dataset.lon ? { lon: +el.dataset.lon, lat: +el.dataset.lat, zoom: +el.dataset.zoom || 1, mark: el.dataset.mark } : null;
  const stops = cards.map(place); stops.forEach((s, i) => { if (!s) stops[i] = stops[i - 1] || { lon: 45, lat: 20, zoom: 1, mark: '' }; });
  const frameG = () => { const wide = vw >= 900, r = wide ? Math.min(vh * .40, vw * .27) : Math.min(vw * .43, vh * .25); return { r, cx: wide ? vw * .335 : vw * .5, cy: wide ? vh * .53 : vh * .34 }; };
  const paintGlobe = p => {
    if (!globe) return; const n = stops.length, t = clamp(p * n - .5, 0, n - 1), i = Math.min(n - 2, Math.floor(t)), f = soft(seg(t - i, .22, .78)), a = stops[Math.max(0, i)], b = stops[i + 1] || a;
    let dl = b.lon - a.lon; dl = ((dl + 540) % 360) - 180; const dist = Math.hypot(dl, b.lat - a.lat);
    const dip = Math.sin(f * Math.PI) * clamp(dist / 140) * .45, z = Math.exp(lerp(Math.log(a.zoom), Math.log(b.zoom), f)) * (1 - dip), near = f < .5 ? a : b;
    const enter = p < .5 / n ? soft(seg(p, 0, .5 / n)) : 1;
    globe.look({ ...frameG(), lon: a.lon + dl * f - (1 - enter) * 60, lat: lerp(a.lat, b.lat, f), zoom: z, mark: near.mark, mlon: near.lon, mlat: near.lat, glow: Math.pow(Math.abs(f - .5) * 2, 1.5) * enter }); globe.draw();
    const on = clamp(Math.floor(p * n), 0, n - 1); if (on !== G) { cards.forEach((c, k) => { c.classList.toggle('is-on', k === on); c.classList.toggle('is-past', k < on); }); G = on; }
  };
  if (gcv && window.Globe) { let asked = false; const get = () => { if (asked) return; asked = true; fetch(gcv.dataset.globe).then(r => r.json()).then(async d => { try { await document.fonts.load('500 16px Vazirmatn', 'خ'); } catch (e) {} globe = Globe(gcv, d); globe.size(); gsec.classList.add('has-globe'); story ? (dirty = true, kick()) : paintGlobe(story ? 0 : .625); }).catch(() => {}); };
    new IntersectionObserver((e, o) => { if (e.some(x => x.isIntersecting)) { o.disconnect(); get(); } }, { rootMargin: '120% 0px' }).observe(gsec); }
  let dirty = false;
  if (!story) { addEventListener('resize', () => { vw = innerWidth; vh = innerHeight; if (globe) { globe.size(); paintGlobe(.625); } }); nav && nav.classList.add('is-solid'); return; }

  /* reveals */
  const rv = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add('in'); rv.unobserve(e.target); } }), { rootMargin: '0px 0px -10% 0px' });
  $$('.rv').forEach(e => rv.observe(e));

  /* the cover: cabin → porthole → sea → under → the floor of the deepest sea */
  const win = $('.win'), pin = $('.win__pin'), wall = $('.win__wall'), cv = $('.win__sea'), face = $('.win__face'), mast = $('.win__mast'), ln = $('.win__line'), note = $('.win__note'), go = $('.win__go'), sky = $('.win__sky'), latin = $('.win__latin'), say = $('.win__say'), deep = $('.deep'), credit = $('.win__credit'), shade = $('.win__shade');
  const sea = !save && window.Sea ? Sea(cv) : null; if (sea) win.classList.add('has-sea');
  const M = deep ? JSON.parse(deep.dataset.deep) : [], num = deep && $('.deep__n', deep), lis = deep ? $$('.deep__list li', deep) : []; let shown = -1, seaOn = false;
  const A = .30, B = .47, C = .53; // through the glass by A, waterline by B, the descent from C to the end
  const cover = p => {
    const z = io(seg(p, .02, A)), k = Math.exp(Math.log(5.2) * z);
    wall.style.transform = `translate(-50%,-50%) scale(${k.toFixed(4)})`; wall.style.opacity = (1 - seg(p, A * .80, A * .97)).toFixed(3); wall.style.visibility = p > A ? 'hidden' : 'visible';
    shade.style.opacity = (1 - seg(p, .02, A * .7)).toFixed(3);
    const f = seg(p, .015, .15); face.style.visibility = f >= 1 ? 'hidden' : 'visible';
    mast.style.transform = `translate3d(${(f * f * 16).toFixed(2)}vw,${(-f * f * 10).toFixed(2)}vh,0)`; ln.style.transform = `translate3d(${(-f * f * 16).toFixed(2)}vw,${(f * f * 10).toFixed(2)}vh,0)`;
    mast.style.opacity = ln.style.opacity = (1 - soft(f)).toFixed(3); note.style.opacity = go.style.opacity = (1 - seg(p, .01, .06)).toFixed(3);
    const s1 = seg(p, A * .9, A + .05), s2 = 1 - seg(p, B - .07, B - .015); sky.style.opacity = (s1 * s2).toFixed(3);
    latin.style.letterSpacing = `${lerp(.9, .46, out(seg(p, A * .9, B))).toFixed(3)}em`; say.style.opacity = seg(p, A + .035, A + .075).toFixed(3); sky.style.transform = `translate3d(0,${(-seg(p, A, B) * 6).toFixed(2)}vh,0)`;
    const d = seg(p, C, .97), h = lerp(1.25, -1.25, soft(seg(p, A - .02, C - .02)));
    if (sea && sea.ok) sea.at(h, Math.pow(d, 1.55));
    if (deep) {
      const on = seg(p, C - .035, C + .02) * (1 - seg(p, .975, 1)); deep.style.opacity = on.toFixed(3); deep.style.visibility = on > 0 ? 'visible' : 'hidden';
      const t = d * M.length, i = Math.min(M.length - 1, Math.floor(t)), a = i ? M[i - 1] : 0, m = t >= M.length ? M[M.length - 1] : lerp(a, M[i], soft(seg(t - i, 0, .72)));
      num.textContent = fa(m); deep.style.setProperty('--d', d.toFixed(4)); let r = -1; M.forEach((v, j) => { if (m >= v - .5) r = j; });
      if (r !== shown) { lis.forEach((l, j) => { l.classList.toggle('is-on', j === r); l.classList.toggle('is-past', j < r); }); shown = r; }
    }
    if (credit) credit.style.opacity = (1 - seg(p, .02, .1)).toFixed(3);
  };

  /* voyages: the ship crosses the page, and leaves the stories in its wake */
  const hull = $('.hull'), hship = $('.hull__ship'), ht = hull ? $$('.hull__t span', hull) : [], hs = hull ? $$('.hs', hull) : [];
  const sail = p => {
    const t = seg(p, 0, .62), y = lerp(112, 0, out(t)) - seg(p, .86, 1) * 9;
    hship.style.transform = `translate3d(-50%,${y.toFixed(2)}vh,0)`; hship.style.setProperty('--wk', (1 - seg(p, .30, .78)).toFixed(3));
    const o = 1 - seg(p, .22, .44); ht.forEach((s, i) => { s.style.opacity = o.toFixed(3); s.style.transform = `translate3d(${((i ? -1 : 1) * seg(p, .06, .44) * 12).toFixed(2)}vw,0,0)`; });
    hs.forEach((s, i) => { const q = out(seg(p, .46 + i * .055, .64 + i * .055)); s.style.opacity = q.toFixed(3); s.style.transform = `translate3d(0,${((1 - q) * 46).toFixed(1)}px,0)`; s.style.pointerEvents = q > .5 ? 'auto' : 'none'; });
  };

  const prog = el => { const r = el.getBoundingClientRect(); return { p: clamp(-r.top / Math.max(1, r.height - vh)), vis: r.bottom > -60 && r.top < vh + 60, top: r.top, bottom: r.bottom }; };
  let raf = 0, c1 = -1, g1 = -1, h1 = -1, was = null; const ease = (cur, to) => cur < 0 || Math.abs(to - cur) < .0004 ? to : cur + (to - cur) * .13;
  const wideHull = () => vw >= 900;
  function frame(ms) {
    raf = 0; let again = false;
    const w = prog(win); if (w.vis) { const n = ease(c1, w.p); if (n !== c1 || dirty) { c1 = n; cover(n); } again = again || n !== w.p; if (sea && sea.ok) { sea.draw(ms); again = true; seaOn = true; } } else if (seaOn) { sea.rest(); seaOn = false; }
    if (gsec && globe) { const g = prog(gsec); if (g.vis) { const n = ease(g1, g.p); if (n !== g1 || dirty) { g1 = n; paintGlobe(n); } again = again || n !== g.p; } }
    if (hull && wideHull()) { const h = prog(hull); if (h.vis) { const n = ease(h1, h.p); if (n !== h1 || dirty) { h1 = n; sail(n); } again = again || n !== h.p; } }
    const st = w.p < .03 ? 'cover' : w.bottom > 80 ? 'sea' : 'page'; if (st !== was) { nav.classList.toggle('is-cover', st === 'cover'); nav.classList.toggle('is-hidden', st === 'sea'); nav.classList.toggle('is-solid', st === 'page'); was = st; }
    dirty = false; if (again && !document.hidden) kick();
  }
  function kick() { if (!raf) raf = requestAnimationFrame(frame); }
  const fit = () => { vw = innerWidth; vh = innerHeight; sea && sea.size(); globe && globe.size(); if (hull && !wideHull()) { [hship, ...ht, ...hs].forEach(e => { e.style.transform = e.style.opacity = e.style.pointerEvents = ''; }); } dirty = true; kick(); };
  addEventListener('scroll', kick, { passive: true }); addEventListener('resize', fit); document.addEventListener('visibilitychange', () => { if (!document.hidden) { sea && sea.rest(); kick(); } });
  kick();
})();
