/* دریانامه — hub.js: nav, reveals, did-you-know, filter, search. */
(function () {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const nav = $('#nav'), burger = $('#burger');
  burger && burger.addEventListener('click', () => { const o = nav.classList.toggle('is-open'); burger.setAttribute('aria-expanded', o); });
  const shut = back => { if (!nav || !nav.classList.contains('is-open')) return; nav.classList.remove('is-open'); burger.setAttribute('aria-expanded', false); if (back) burger.focus(); };
  addEventListener('keydown', e => { if (e.key === 'Escape') shut(true); });
  nav && nav.addEventListener('click', e => { if (e.target.closest('a')) shut(); });

  /* ---------- hero ----------
     The homepage camera move and every scroll-told section live in story.js. If the
     reader has asked for reduced motion, or story.js never arrived, the page falls
     back to a still hero and plain sections: nothing waits on a script to be seen. */
  const hero = $('#hero'), root = document.documentElement;
  const still = () => { root.classList.remove('js-story'); hero && hero.classList.add('hero--static'); nav && nav.classList.add('is-solid'); };
  if (hero && !root.classList.contains('js-story')) still();
  else if (hero) addEventListener('load', () => { if (!window.__story) still(); });
  // The front page runs on home.js. If it never arrives, rest everything and show the masthead.
  const home = document.body.classList.contains('home');
  if (home) addEventListener('load', () => { if (!window.__home) still(); });
  else if (!hero && nav) nav.classList.add('is-solid');

  /* ---------- reveals ---------- */
  const io = new IntersectionObserver(es => es.forEach(e => e.isIntersecting && (e.target.classList.add('is-in'), io.unobserve(e.target))), { rootMargin: '0px 0px -8% 0px' });
  $$('.reveal').forEach(el => io.observe(el));

  /* ---------- did you know ---------- */
  const slider = $('#dyk-slider');
  if (slider) {
    const items = $$('.dyk__item', slider), dots = $('#dyk-dots'); let i = 0, t;
    items.forEach((_, n) => { const d = document.createElement('button'); d.type = 'button'; d.setAttribute('aria-label', 'نکتهٔ ' + (n + 1).toLocaleString('fa-IR')); n === 0 && d.classList.add('is-on'); d.addEventListener('click', () => go(n)); dots.appendChild(d); });
    const go = n => { items[i].classList.remove('is-on'); dots.children[i].classList.remove('is-on'); i = n % items.length; items[i].classList.add('is-on'); dots.children[i].classList.add('is-on'); clearInterval(t); if (!reduce) t = setInterval(() => go(i + 1), 7000); };
    if (!reduce) t = setInterval(() => go(i + 1), 7000);
  }

  /* ---------- Persian text, folded for matching ----------
     Arabic ي/ك, hamza forms, diacritics, half-space or none, Persian or Latin digits:
     a reader types any of them and means the same word. Kuşadası is also kusadasi. */
  const fold = t => String(t || '').toLowerCase().normalize('NFKD').replace(/[\u0300-\u036f\u064b-\u065f\u0670\u0640]/g, '').replace(/ı/g, 'i').replace(/[يى]/g, 'ی').replace(/ك/g, 'ک').replace(/[ەة]/g, 'ه').replace(/ٱ/g, 'ا')
    .replace(/[۰-۹]/g, d => '۰۱۲۳۴۵۶۷۸۹'.indexOf(d)).replace(/[٠-٩]/g, d => '٠١٢٣٤٥٦٧٨٩'.indexOf(d)).replace(/[\u200c\u200e\u200f\-–·،؛:()«»]/g, ' ').replace(/\s+/g, ' ').trim();
  const words = q => fold(q).split(' ').filter(Boolean);
  const has = (text, ws) => { const t = fold(text), j = t.replace(/ /g, ''); return ws.every(w => t.includes(w) || j.includes(w)); };

  /* ---------- listing filter ---------- */
  $$('[data-filter]').forEach(inp => { const list = $(inp.dataset.filter); inp.addEventListener('input', () => { const q = words(inp.value); $$('[data-text]', list).forEach(el => { el.hidden = q.length > 0 && !has(el.dataset.text, q); }); }); });

  /* ---------- search: a panel under the masthead, over every built page ---------- */
  let idx = null;
  const loadIdx = () => idx || (idx = fetch('/data/search.json').then(r => r.json()).catch(() => []));
  const panel = $('#searchPanel'), sbtn = $('#searchBtn'), results = $('#searchResults'), input = panel && $('input', panel);
  const esc = t => String(t).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const openSearch = on => { if (!panel) return; panel.hidden = !on; sbtn && sbtn.setAttribute('aria-expanded', on); if (on) { loadIdx(); setTimeout(() => input.focus(), 30); } };
  sbtn && sbtn.addEventListener('click', () => openSearch(panel.hidden));
  panel && $('[data-close-search]', panel).addEventListener('click', () => openSearch(false));
  addEventListener('keydown', e => { if (e.key === 'Escape' && panel && !panel.hidden) openSearch(false); });
  // Title first, then name in Latin or kicker, then the summary.
  const rank = (list, q) => list.map(p => [has(p.t, q) ? 0 : has(p.t + ' ' + (p.l || '') + ' ' + (p.k || ''), q) ? 1 : has([p.t, p.l, p.k, p.d].join(' '), q) ? 2 : 9, p]).filter(x => x[0] < 9).sort((a, b) => a[0] - b[0]).map(x => x[1]);
  if (input) {
    input.addEventListener('input', async () => {
      const q = words(input.value); if (q.join('').length < 2) { results.innerHTML = ''; return; }
      const hits = rank(await loadIdx(), q).slice(0, 12);
      results.innerHTML = hits.map(h => `<a href="${esc(h.u)}"><small>${esc(h.c)}</small>${esc(h.t)}</a>`).join('') || '<p>چیزی پیدا نشد.</p>';
    });
    window.hubSearch = f => { const q = words(f.q.value); if (!q.length) return false; loadIdx().then(l => { const h = rank(l, q)[0]; if (h) location.href = h.u; }); return false; };
  }

  /* ---------- magazine: department chips and "more stories" ---------- */
  $$('[data-chips]').forEach(bar => {
    const grid = $(bar.dataset.chips), more = $(`[data-more="${bar.dataset.chips}"]`), PAGE = 12; let shown = PAGE, f = '';
    const cards = $$('.sc', grid).filter(c => !c.closest('[data-only-pick]'));
    const apply = () => {
      let n = 0;
      cards.forEach(c => {
        const ok = !f || (f === 'picks' ? !!c.dataset.pick : c.dataset.dept === f);
        c.hidden = !ok || (ok && ++n > shown);
        c.style.order = f === 'picks' && c.dataset.pick ? c.dataset.pick : ''; // picks read in the editor's order
      });
      $$('[data-only-pick]', grid).forEach(w => { w.hidden = f !== 'picks'; w.style.order = f === 'picks' ? (($('.sc', w) || {}).dataset || {}).pick || '' : ''; });
      if (more) more.hidden = n <= shown;
    };
    $$('.chip2', bar).forEach(b => b.addEventListener('click', () => {
      $$('.chip2', bar).forEach(x => { x.classList.toggle('is-on', x === b); x.setAttribute('aria-selected', x === b); });
      f = b.dataset.f; shown = PAGE; apply();
    }));
    more && more.addEventListener('click', () => { shown += PAGE; apply(); });
    apply();
  });

  /* ---------- longform: reading bar, hero + figure parallax, reveals ---------- */
  const bar = $('#readingBar'), art = $('.lf__body');
  if (bar && art && !reduce) {
    const tick = () => {
      const top = art.offsetTop, h = art.offsetHeight - innerHeight;
      const p = h > 0 ? Math.min(1, Math.max(0, (scrollY - top) / h)) : 0;
      bar.style.width = (p * 100).toFixed(2) + '%';
    };
    addEventListener('scroll', tick, { passive: true }); addEventListener('resize', tick); tick();
  }
  const shots = [...$$('[data-hero] img'), ...$$('.figure[data-parallax] img')];
  if (shots.length && !reduce) {
    let raf = 0;
    const move = () => {
      raf = 0;
      shots.forEach(im => {
        const r = im.parentElement.getBoundingClientRect();
        if (r.bottom < -200 || r.top > innerHeight + 200) return;
        const mid = (r.top + r.height / 2 - innerHeight / 2) / innerHeight;
        im.style.transform = `translateY(${(-mid * 8).toFixed(2)}%)`;
      });
    };
    addEventListener('scroll', () => { if (!raf) raf = requestAnimationFrame(move); }, { passive: true });
    addEventListener('resize', move); move();
  }
  const revealables = $$('[data-reveal]');
  if (revealables.length) {
    if (reduce || !('IntersectionObserver' in window)) revealables.forEach(el => el.classList.add('in'));
    else {
      const io = new IntersectionObserver((es) => es.forEach(e => {
        if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); }
      }), { rootMargin: '0px 0px -8% 0px' });
      revealables.forEach(el => io.observe(el));
    }
  }

  $$('[data-copy]').forEach(b => b.addEventListener('click', async () => { try { await navigator.clipboard.writeText(b.dataset.copy); const t = b.textContent; b.textContent = 'رونوشت شد'; setTimeout(() => { b.textContent = t; }, 2200); } catch (e) { toast(b.dataset.copy); } }));

  // Shown only while the letter has no home yet (site.json channels.substack empty): say so, never pretend.
  window.hubNewsletter = f => { toast('خبرنامه با نخستین شماره راه می‌افتد. ایمیل شما هنوز جایی ذخیره نشد.'); return false; };
  window.toast = (msg, action) => { const t = document.createElement('div'); t.className = 'toast'; t.innerHTML = `<span>${msg}</span>`; if (action) { const b = document.createElement('button'); b.textContent = action.label; b.onclick = () => { action.fn(); t.remove(); }; t.appendChild(b); } document.body.appendChild(t); setTimeout(() => t.remove(), 6000); };
})();
