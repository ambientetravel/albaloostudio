/* alBaloo Studio — albaloostudio.com
   The flight (canvas, scroll-driven), reveal-on-scroll, lazy video, the agent ring. */
(() => {
  'use strict';
  document.documentElement.classList.add('js');
  const $ = (s, c = document) => c.querySelector(s);
  const $$ = (s, c = document) => [...c.querySelectorAll(s)];
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
  const lerp = (a, b, t) => a + (b - a) * t;
  const smooth = t => t * t * (3 - 2 * t);
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* ---------- nav ---------- */
  const nav = $('#nav'), toggle = $('#navToggle'), links = $('#navLinks');
  const phone = matchMedia('(max-width:900px)');
  let yWas = scrollY;
  const onScrollNav = () => {
    const y = scrollY; nav.classList.toggle('solid', y > 40);
    if (Math.abs(y - yWas) < 8) return;                     // the header steps aside going down and returns going up
    nav.classList.toggle('away', phone.matches && y > yWas && y > 160 && !links.classList.contains('open')); yWas = y;
  };
  addEventListener('scroll', onScrollNav, { passive: true }); onScrollNav();
  nav.addEventListener('focusin', () => nav.classList.remove('away'));
  const warm = () => links.classList.add('warm');            // the menu's medallions load at the first touch, not with the page
  addEventListener('touchstart', warm, { once: true, passive: true });
  const menu = open => {
    if (open) warm();
    links.classList.toggle('open', open); toggle.setAttribute('aria-expanded', String(open));
    toggle.setAttribute('aria-label', open ? 'Close menu' : 'Menu');
    document.documentElement.classList.toggle('menu', open); if (open) nav.classList.add('solid'); else onScrollNav();
    $$('main,.foot').forEach(el => { el.inert = open; });
  };
  toggle.addEventListener('click', () => menu(!links.classList.contains('open')));
  addEventListener('keydown', e => { if (e.key === 'Escape' && links.classList.contains('open')) { menu(false); toggle.focus(); } });
  links.addEventListener('click', e => { if (e.target.closest('a')) menu(false); });
  $('.nav-go').addEventListener('click', () => menu(false));
  phone.addEventListener('change', () => menu(false));
  addEventListener('pageshow', e => { if (e.persisted) menu(false); });

  /* ---------- swipe rows: a thin line shows how far along you are ---------- */
  $$('[data-rail],.slide-track').forEach(r => {
    const bar = document.createElement('div'), i = document.createElement('i'); bar.className = 'rail'; bar.setAttribute('aria-hidden', 'true'); bar.append(i); r.after(bar);
    const paint = () => {
      const c = r.clientWidth, s = r.scrollWidth, on = s > c + 8 && getComputedStyle(r).overflowX === 'auto'; bar.classList.toggle('on', on);
      if (on) i.style.transform = `translateX(${(r.scrollLeft / s * 100).toFixed(2)}%) scaleX(${(c / s).toFixed(3)})`;
    };
    r.addEventListener('scroll', paint, { passive: true }); addEventListener('resize', paint); addEventListener('load', paint); paint();
  });

  /* ---------- reveal ---------- */
  const reveal = $$('[data-reveal]');
  if ('IntersectionObserver' in window && !reduce) {
    const io = new IntersectionObserver(es => es.forEach(e => {
      if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); }
    }), { rootMargin: '0px 0px -8% 0px', threshold: 0.08 });
    reveal.forEach(el => io.observe(el));
  } else reveal.forEach(el => el.classList.add('in'));

  /* ---------- lazy video: load when seen, pause when not ---------- */
  const vids = $$('video[data-lazy]');
  if ('IntersectionObserver' in window) {
    const vio = new IntersectionObserver(es => es.forEach(e => {
      const v = e.target;
      if (e.isIntersecting) {
        if (!v.src) v.src = v.dataset.lazy;
        if (!reduce) v.play().catch(() => {});
      } else v.pause();
    }), { threshold: 0.35 });
    vids.forEach(v => vio.observe(v));
  }


  /* ---------- sliders: arrows, drag, swipe ---------- */
  $$('[data-slider]').forEach(sl => {
    const tr = $('.slide-track', sl), btns = $$('.sl-btn', sl);
    const step = () => { const c = tr.firstElementChild; return (c ? c.getBoundingClientRect().width : 300) + 18; };
    const sync = () => { sl.classList.toggle('fits', tr.scrollWidth <= tr.clientWidth + 4); btns[0].disabled = tr.scrollLeft < 4; btns[1].disabled = tr.scrollLeft > tr.scrollWidth - tr.clientWidth - 4; };
    btns.forEach(b => b.addEventListener('click', () => tr.scrollBy({ left: step() * +b.dataset.dir, behavior: 'smooth' })));
    tr.addEventListener('scroll', sync, { passive: true }); addEventListener('resize', sync); sync();
    let down = false, sx = 0, sl0 = 0, moved = false;
    tr.addEventListener('pointerdown', e => { if (e.pointerType !== 'mouse') return; down = true; moved = false; sx = e.clientX; sl0 = tr.scrollLeft; });
    addEventListener('pointermove', e => { if (!down) return; const dx = e.clientX - sx; if (Math.abs(dx) > 4) { moved = true; tr.classList.add('drag'); } tr.scrollLeft = sl0 - dx; });
    addEventListener('pointerup', () => { if (!down) return; down = false; tr.classList.remove('drag'); });
    tr.addEventListener('click', e => { if (moved) { e.preventDefault(); e.stopPropagation(); moved = false; } }, true);
  });


  /* ---------- music: one player, the waveform is the seek bar ---------- */
  (() => {
    const plays = $$('.play[data-src]'); if (!plays.length) return;
    const au = new Audio(); au.preload = 'none';
    let cur = null;
    const fmt = s => Math.floor(s / 60) + ':' + String(Math.floor(s % 60)).padStart(2, '0');
    const wrap = document.createElement('div'); wrap.className = 'np'; wrap.setAttribute('role', 'region'); wrap.setAttribute('aria-label', 'Now playing');
    wrap.innerHTML = '<button type="button" class="np-t"></button><div><b></b><span></span></div><button type="button" class="np-x" aria-label="Stop"><svg viewBox="0 0 24 24"><path d="M6.4 5 5 6.4l5.6 5.6L5 17.6 6.4 19l5.6-5.6 5.6 5.6 1.4-1.4-5.6-5.6L19 6.4 17.6 5 12 10.6z"/></svg></button><i></i>';
    document.body.append(wrap); $('.np-t', wrap).innerHTML = plays[0].innerHTML;
    let away = false;
    const seen = 'IntersectionObserver' in window ? new IntersectionObserver(es => { away = !es[es.length - 1].isIntersecting; paint(); }) : null;
    const who = b => /aram/.test(b.dataset.src) ? 'ARAM' : 'DAVAN';
    const list = b => { const l = b && b.closest('[data-playlist]'); return l ? $$('.play[data-src]', l) : b ? [b] : []; };
    const hop = d => { const l = list(cur), n = l[l.indexOf(cur) + d]; if (n) start(n); };
    $('.np-t', wrap).addEventListener('click', () => { au.paused ? au.play() : au.pause(); });
    $('.np-x', wrap).addEventListener('click', () => { au.pause(); cur = null; paint(); });
    if ('mediaSession' in navigator) {                       // lock screen and headphone buttons
      const on = (k, fn) => { try { navigator.mediaSession.setActionHandler(k, fn); } catch (e) { /* not offered here */ } };
      on('play', () => au.play()); on('pause', () => au.pause()); on('previoustrack', () => hop(-1)); on('nexttrack', () => hop(1));
      on('seekto', d => { if (au.duration) au.currentTime = d.seekTime; });
    }
    const paint = () => {
      wrap.classList.toggle('on', !!cur && away); wrap.classList.toggle('playing', !!cur && !au.paused);
      $('.np-t', wrap).setAttribute('aria-label', au.paused ? 'Play' : 'Pause');
      wrap.style.setProperty('--p', cur && au.duration ? (au.currentTime / au.duration).toFixed(4) : 0);
      plays.forEach(b => {
        const on = b === cur, box = b.closest('.trackline'), f = on && au.duration ? au.currentTime / au.duration : 0;
        b.classList.toggle('playing', on && !au.paused);
        b.setAttribute('aria-label', (on && !au.paused ? 'Pause ' : 'Play ') + b.dataset.title);
        $('.wave', box).style.setProperty('--p', (f * 100).toFixed(2) + '%');
        const t = $('.wave-t', box); if (t) t.textContent = on && au.currentTime ? fmt(au.currentTime) : '0:50';
      });
    };
    const start = b => {
      if (b !== cur) {
        cur = b; au.src = b.dataset.src; $('b', wrap).textContent = b.dataset.title; $('div span', wrap).textContent = who(b);
        if (seen) { seen.disconnect(); seen.observe(b.closest('.trackline')); }
        if ('mediaSession' in navigator && window.MediaMetadata) navigator.mediaSession.metadata = new MediaMetadata({ title: b.dataset.title, artist: who(b), album: who(b) === 'ARAM' ? 'Karvan-e Seda' : 'alBaloo Studio', artwork: [{ src: '/assets/icon/icon-512.png', sizes: '512x512', type: 'image/png' }] });
      }
      au.play().catch(() => { const t = $('.wave-t', b.closest('.trackline')); if (t) t.textContent = 'Cannot play'; });
    };
    plays.forEach((b, i) => {
      b.addEventListener('click', () => { b === cur && !au.paused ? au.pause() : start(b); });
      const seek = $('.wave', b.closest('.trackline'));
      let from = null;                                       // drag along the wave to scrub
      seek.addEventListener('pointerdown', e => { from = b === cur && au.duration ? e.clientX : null; });
      seek.addEventListener('pointermove', e => { if (from === null || Math.abs(e.clientX - from) < 6) return; const r = seek.getBoundingClientRect(); au.currentTime = clamp((e.clientX - r.left) / r.width) * (au.duration - .1); });
      ['pointerup', 'pointercancel', 'pointerleave'].forEach(k => seek.addEventListener(k, () => { from = null; }));
      seek.addEventListener('click', e => {
        const r = seek.getBoundingClientRect(), f = clamp((e.clientX - r.left) / r.width);
        const go = () => { au.currentTime = f * au.duration; };
        if (b === cur && au.duration) { go(); if (au.paused) au.play(); }
        else { start(b); au.addEventListener('loadedmetadata', go, { once: true }); }
      });
    });
    ['play', 'pause', 'timeupdate', 'loadedmetadata'].forEach(ev => au.addEventListener(ev, paint));
    au.addEventListener('ended', () => {           // the album plays on
      const l = list(cur), next = l[l.indexOf(cur) + 1];
      next ? start(next) : paint();
    });
    $$('.film video[controls]').forEach(v => v.addEventListener('play', () => au.pause()));
    au.addEventListener('play', () => $$('.film video[controls]').forEach(v => v.pause()));
  })();

  /* ---------- order form ---------- */
  (() => {
    const form = $('#orderForm'); if (!form) return;
    const boxes = $$('.pick input', form), call = $('#callBox'), phone = $('#phoneField'), err = $('#orderErr');
    const radios = $$('input[name="reply_by"]', form);
    const sync = () => { const on = radios.find(r => r.checked).value === 'Call me'; call.hidden = !on; phone.required = on; };
    radios.forEach(r => r.addEventListener('change', sync)); sync();
    $$('[data-pick]').forEach(a => a.addEventListener('click', () => {
      boxes.forEach(b => { if (b.value === a.dataset.pick) b.checked = true; });
    }));
    const need = new URLSearchParams(location.search).get('need');
    if (need) boxes.forEach(b => { if (b.value === need) b.checked = true; });
    // on a phone the order is asked one question at a time
    const steps = $$('.fstep', form); let at = 0;
    const top = document.createElement('div'), bar = document.createElement('div');
    top.className = 'fs-top'; top.innerHTML = '<span aria-live="polite"></span><i></i>'; bar.className = 'fs-nav';
    bar.innerHTML = '<button type="button" class="btn btn-ghost fs-back">Back</button><button type="button" class="btn btn-primary fs-next">Next <span aria-hidden="true">→</span></button>';
    steps[0].before(top); steps[steps.length - 1].after(bar); form.classList.add('stepped');
    const small = matchMedia('(max-width:760px)');
    const show = (n, move) => {
      at = n; steps.forEach((s, i) => s.classList.toggle('cur', i === n));
      $('span', top).textContent = 'Step ' + (n + 1) + ' of ' + steps.length; top.style.setProperty('--w', (n + 1) / steps.length * 100 + '%');
      bar.classList.toggle('first', n === 0); bar.classList.toggle('last', n === steps.length - 1); err.hidden = true;
      if (move) form.scrollIntoView({ block: 'start', behavior: reduce ? 'auto' : 'smooth' });
    };
    $('.fs-back', bar).addEventListener('click', () => show(at - 1, true));
    $('.fs-next', bar).addEventListener('click', () => {
      if (at === 0 && !boxes.some(b => b.checked)) { err.textContent = 'Please pick at least one thing you need.'; err.hidden = false; bar.before(err); return; }
      const bad = $$('input,textarea,select', steps[at]).find(x => !x.checkValidity()); if (bad) { bad.reportValidity(); return; }
      show(at + 1, true);
    });
    boxes.forEach(b => b.addEventListener('change', () => { err.hidden = true; }));
    show(0);
    form.addEventListener('submit', e => {
      e.preventDefault();
      if (small.matches) {                                   // never fail on a question that is folded away
        const n = steps.findIndex((s, i) => (i === 0 && !boxes.some(b => b.checked)) || $$('input,textarea,select', s).some(x => !x.checkValidity()));
        if (n > -1 && n !== at) show(n, true);
      }
      const chosen = boxes.filter(b => b.checked).map(b => b.value);
      let msg = '';
      if (!chosen.length) msg = 'Please pick at least one thing you need.';
      else if (!form.checkValidity()) { form.reportValidity(); return; }
      const fail = m => { err.textContent = m; err.hidden = false; err.scrollIntoView({ block: 'center', behavior: reduce ? 'auto' : 'smooth' }); };
      if (msg) return fail(msg);
      err.hidden = true; $('#needField').value = chosen.join(', ');
      const btn = $('button[type=submit]', form), label = btn.innerHTML;
      btn.disabled = true; btn.textContent = 'Sending…';
      fetch(form.action, { method: 'POST', body: new FormData(form), headers: { Accept: 'application/json' } })
        .then(r => r.json())
        .then(d => {
          if (!d.ok) return fail(d.message);
          const done = $('#orderSent'); form.hidden = true; done.hidden = false;
          if (/^AB-/.test(d.message)) $('#orderRef').textContent = 'Your reference is ' + d.message + '.';
          done.focus({ preventScroll: true }); done.scrollIntoView({ block: 'center', behavior: reduce ? 'auto' : 'smooth' });
        })
        .catch(() => fail('The request did not go through. Please try again, or write to hello@albaloostudio.com.'))
        .finally(() => { btn.disabled = false; btn.innerHTML = label; });
    });
    if (/[?&]sent=1/.test(location.search)) { form.hidden = true; $('#orderSent').hidden = false; }
    if (/[?&]sent=0/.test(location.search)) { err.textContent = 'The request did not go through. Please check your name, email and brief.'; err.hidden = false; }
  })();

  /* ---------- the agent ring: nine nodes orbit a ruby core ---------- */
  (() => {
    const gN = $('#orrNodes'), gL = $('#orrLinks'), items = $$('#roster li'), cap = $('#orrCap'), orr = $('.orrery');
    if (!gN) return;
    const NS = 'http://www.w3.org/2000/svg', cx = 260, cy = 260, R = 185, n = 9;
    const mk = (tag, attrs, parent) => { const el = document.createElementNS(NS, tag); for (const k in attrs) el.setAttribute(k, attrs[k]); parent.appendChild(el); return el; };
    const spokes = [], chords = [];
    for (let i = 0; i < n; i++) { chords.push(mk('line', {}, gL)); spokes.push(mk('line', { class: 'spoke' }, gL)); }
    const nodes = Array.from({ length: n }, (_, i) => {
      const g = mk('g', { class: 'o-node', tabindex: 0, role: 'button', 'aria-label': items[i] ? items[i].textContent : 'agent ' + (i + 1) }, gN);
      mk('circle', { r: 20, class: 'o-hit' }, g);
      mk('circle', { r: 13, class: 'o-dot' }, g);
      mk('text', { y: 3.6 }, g).textContent = ['I','II','III','IV','V','VI','VII','VIII','IX'][i];
      g.addEventListener('click', () => pick(i, true));
      g.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(i, true); } });
      return g;
    });
    let hot = -1, pauseUntil = 0, ang = -Math.PI / 2, visible = false, last = 0, raf = 0;
    const pick = (i, user) => {
      hot = i; if (user) pauseUntil = performance.now() + 5000;
      nodes.forEach((g, k) => g.classList.toggle('hot', k === i));
      items.forEach((li, k) => li.classList.toggle('hot', k === i));
      if (items[i]) { cap.innerHTML = '<b>' + items[i].querySelector('b').textContent + '</b><span>' + items[i].querySelector('span').textContent + '</span>'; }
    };
    const place = () => {
      const P = [];
      for (let i = 0; i < n; i++) {
        const a = ang + i * 2 * Math.PI / n, x = cx + R * Math.cos(a), y = cy + R * Math.sin(a);
        P.push([x, y]); nodes[i].setAttribute('transform', 'translate(' + x.toFixed(1) + ' ' + y.toFixed(1) + ')');
      }
      for (let i = 0; i < n; i++) {
        const [x, y] = P[i], [x2, y2] = P[(i + 1) % n];
        chords[i].setAttribute('x1', x); chords[i].setAttribute('y1', y); chords[i].setAttribute('x2', x2); chords[i].setAttribute('y2', y2);
        spokes[i].setAttribute('x1', x); spokes[i].setAttribute('y1', y); spokes[i].setAttribute('x2', cx); spokes[i].setAttribute('y2', cy);
      }
    };
    const loop = ms => {
      raf = requestAnimationFrame(loop);
      const dt = Math.min(0.05, (ms - last) / 1000 || 0.016); last = ms;
      ang += dt * 0.12;
      place();
      if (ms > pauseUntil && Math.floor(ms / 2400) !== Math.floor((ms - dt * 1000) / 2400)) pick((hot + 1) % n);
    };
    pick(0); place();
    if (!reduce && 'IntersectionObserver' in window) {
      new IntersectionObserver(es => {
        visible = es[0].isIntersecting;
        cancelAnimationFrame(raf); if (visible) { last = performance.now(); raf = requestAnimationFrame(loop); }
      }, { threshold: 0.15 }).observe(orr);
    }
  })();

  /* ---------- movement: one loop, runs only while something on screen is still settling ---------- */
  if (!reduce && 'IntersectionObserver' in window) {
    // titles, letter by letter. Screen readers get the plain heading.
    const tio = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add('lit'); tio.unobserve(e.target); } }), { rootMargin: '0px 0px -10% 0px', threshold: .2 });
    $$('.title').forEach(h => {
      let n = 0;
      h.setAttribute('aria-label', h.textContent.replace(/\s+/g, ' ').trim());
      const box = document.createElement('span'); box.setAttribute('aria-hidden', 'true');
      while (h.firstChild) box.append(h.firstChild);
      const walk = node => [...node.childNodes].forEach(c => {
        if (c.nodeType === 1) { if (c.lang !== 'fa') walk(c); return; }
        if (c.nodeType !== 3 || !c.textContent.trim()) return;
        const f = document.createDocumentFragment();
        c.textContent.split(/(\s+)/).forEach(w => {
          if (!w) return;
          if (/^\s+$/.test(w)) { f.append(' '); return; }
          const ws = document.createElement('span'); ws.className = 'wd';
          [...w].forEach(ch => { const s = document.createElement('span'); s.className = 'lt'; s.style.setProperty('--i', n++); s.textContent = ch; ws.append(s); });
          f.append(ws);
        });
        c.replaceWith(f);
      });
      walk(box); h.append(box);
      h.style.setProperty('--st', Math.min(28, 700 / n).toFixed(1) + 'ms');
      tio.observe(h);
    });
    // neighbours in a grid follow one another
    $$('.worlds,.sites,.svcs,.engines,.pillars,.films').forEach(g => [...g.children].forEach((c, i) => { if (c.hasAttribute('data-reveal')) c.style.setProperty('--rd', (i % 3) * 90 + 'ms'); }));

    const scenes = [];
    let raf = 0, lastT = 0;
    const scene = (el, read, write, speed = 9) => {
      const s = { el, read, write, speed, on: false, v: null, to: 0 };
      scenes.push(s);
      new IntersectionObserver(es => { s.on = es[0].isIntersecting; if (s.on) wake(); }, { rootMargin: '20% 0px' }).observe(el);
    };
    const wake = () => { if (!raf) { lastT = performance.now(); raf = requestAnimationFrame(run); } };
    const run = now => {
      const dt = Math.min(.05, (now - lastT) / 1000); lastT = now;
      const act = scenes.filter(s => s.on), vh = innerHeight;
      act.forEach(s => { s.to = s.read(s.el.getBoundingClientRect(), vh); });   // read everything, then write
      let busy = false;
      act.forEach(s => {
        const d = s.v === null ? 0 : s.to - s.v;
        s.v = s.v === null || Math.abs(d) < .0004 ? s.to : s.v + d * (1 - Math.exp(-dt * s.speed));
        if (s.v !== s.to) busy = true;
        if (s.write(s.v, d)) busy = true;
      });
      raf = busy ? requestAnimationFrame(run) : 0;
    };
    addEventListener('scroll', wake, { passive: true }); addEventListener('resize', wake);
    addEventListener('load', wake);

    const through = (r, vh) => clamp((vh - r.top) / (vh + r.height));     // 0 enters below, 1 leaves above
    const move = {
      screen: (el, v, box) => `translate3d(0,${(-smooth(clamp((v - .22) / .66)) * Math.max(0, el.offsetHeight - box.h)).toFixed(1)}px,0)`,
      map: (el, v, box) => `translate3d(0,${(-(.04 + v * .92) * (el.offsetHeight - box.h)).toFixed(1)}px,0)`,
      frieze: (el, v, box) => `translate3d(${(-clamp((v - .1) / .8) * (el.offsetWidth - box.w - 34)).toFixed(1)}px,0,0)`,
      pan: (el, v, box) => `translate3d(${(-clamp((v - .1) / .8) * (el.offsetWidth - box.w)).toFixed(1)}px,0,0)`,
      drift: (el, v) => `translate3d(0,${(-v * 10.5).toFixed(2)}%,0)`
    };
    const row = matchMedia('(max-width:760px)'), wall = $('.wall');      // on a phone the wall is a row, so sideways travel counts too
    if (wall) wall.addEventListener('scroll', wake, { passive: true });
    $$('.poster').forEach(p => {
      const parts = $$('[data-move]', p), box = { w: 0, h: 0 };
      if (parts.length) scene(p, (r, vh) => { box.w = p.clientWidth; box.h = p.clientHeight; const v = through(r, vh); return row.matches ? (v + clamp((innerWidth - r.left) / (innerWidth + r.width))) / 2 : v; },
        v => { parts.map(el => move[el.dataset.move](el, v, box)).forEach((t, i) => { parts[i].style.transform = t; }); });
    });

    // without a mouse, the poster in the middle of the screen is the one in colour
    if (matchMedia('(hover:none)').matches) {
      const nio = new IntersectionObserver(es => es.forEach(e => e.target.classList.toggle('near', e.isIntersecting)), { rootMargin: row.matches ? '-12% -46% -12% -46%' : '-42% 0px -42% 0px' });
      $$('.poster').forEach(p => nio.observe(p));
    }

    // the pill that follows the pointer over a poster
    if (matchMedia('(hover:hover) and (pointer:fine)').matches && $('.poster')) {
      const pill = document.createElement('div'); pill.className = 'pill'; pill.setAttribute('aria-hidden', 'true');
      const lab = document.createElement('b'); pill.append(lab); document.body.append(pill);
      let x = 0, y = 0, tx = 0, ty = 0, pr = 0, over = null;
      const go = () => { x += (tx - x) * .22; y += (ty - y) * .22; pill.style.transform = `translate3d(${x.toFixed(1)}px,${y.toFixed(1)}px,0)`; pr = Math.abs(tx - x) + Math.abs(ty - y) > .3 ? requestAnimationFrame(go) : 0; };
      const hit = t => {
        const p = t && t.closest ? t.closest('.poster') : null;
        if (p !== over) { over = p; pill.classList.toggle('on', !!p); if (p) lab.textContent = p.dataset.pill; }
      };
      addEventListener('pointermove', e => {
        if (e.pointerType !== 'mouse') return;
        const was = over; hit(e.target);
        tx = Math.min(e.clientX + 16, innerWidth - lab.offsetWidth - 12); ty = e.clientY + 16;
        if (!was) { x = tx; y = ty; }
        if ((over || was) && !pr) pr = requestAnimationFrame(go);
      }, { passive: true });
      addEventListener('scroll', () => { if (over) hit(document.elementFromPoint(tx - 16, ty - 16)); }, { passive: true });
      document.addEventListener('pointerleave', () => hit(null));
    }

    // the ruby scene
    const mk = $('#make');
    if (mk) {
      mk.classList.add('go');
      const red = $('.make-red', mk), line = $('.make-line', mk), words = $$('.mk', mk), end = $('.make-end', mk), W = words.length;
      scene(mk, (r, vh) => { const a = phone.matches ? .9 : .62; return clamp((vh * a - r.top) / (r.height - vh * (1 - a))); }, p => {
        const grow = Math.pow(clamp(p / .17), 1.5);
        red.style.clipPath = `circle(${(grow * 150).toFixed(2)}% at 50% ${(118 - 40 * grow).toFixed(1)}%)`;
        const inn = smooth(clamp((p - .15) / .05)), out = smooth(clamp((p - .8) / .05));
        line.style.opacity = (inn * (1 - out)).toFixed(3);
        line.style.transform = `translate3d(0,${((1 - inn) * 60 - out * 60).toFixed(1)}px,0)`;
        const f = clamp((p - .19) / .6) * (W - .001), k = Math.min(W - 1, Math.floor(f)), u = f - k;
        const turn = k < W - 1 ? smooth(clamp((u - .66) / .34)) : 0;           // hold, then roll to the next word
        words.forEach((w, i) => {
          const q = i === k ? turn : i === k + 1 ? turn - 1 : null;
          w.style.opacity = q === null ? 0 : Math.pow(1 - Math.abs(q), 2).toFixed(3);
          if (q !== null) w.style.transform = `translate3d(0,${(-q * 90).toFixed(1)}%,0) rotateX(${(q * 80).toFixed(1)}deg)`;
        });
        const e = smooth(clamp((p - .85) / .06));
        end.style.opacity = e.toFixed(3); end.style.visibility = e > .02 ? 'visible' : 'hidden';
        end.style.transform = `translate3d(0,calc(-50% + ${((1 - e) * 60).toFixed(1)}px),0)`;
      });
    }

    // medallions
    const fly = $('[data-fly]');
    if (fly) {
      fly.classList.add('fly');
      const cards = $$('.world', fly), ims = cards.map(c => $('img', c)); let pos = [];
      scene(fly, (r, vh) => {
        pos = cards.map((c, i) => [fly.offsetWidth / 2 - (c.offsetLeft - fly.offsetLeft + ims[i].offsetLeft + ims[i].offsetWidth / 2), Math.min(r.height, vh) * .4 - (c.offsetTop - fly.offsetTop + ims[i].offsetTop + ims[i].offsetHeight / 2)]);
        return clamp((vh * .98 - r.top) / (vh * .62));
      }, v => ims.forEach((im, i) => {
        const e = 1 - Math.pow(1 - clamp((v - i * .045) / .74), 3);
        const [dx, dy] = pos[i], sw = Math.sin(e * Math.PI) * 60 * (i % 2 ? 1 : -1);
        im.style.transform = e >= 1 ? '' : `translate3d(${(dx * (1 - e) + sw).toFixed(1)}px,${(dy * (1 - e) - Math.abs(sw)).toFixed(1)}px,0) scale(${(.5 + e * .5).toFixed(3)})`;
        cards[i].style.setProperty('--v', smooth(clamp((v - .42 - i * .045) / .34)).toFixed(3));
      }));
    }

    // the paragraph that inks in
    $$('[data-ink]').forEach(p => {
      const t = p.textContent.trim().split(/\s+/); p.textContent = '';
      const ws = t.map((w, i) => { const s = document.createElement('span'); s.className = 'iw'; s.textContent = w; p.append(s, i < t.length - 1 ? ' ' : ''); return s; });
      scene(p, (r, vh) => clamp((vh * .86 - r.top) / (r.height + vh * .3)), v => ws.forEach((s, i) => s.style.setProperty('--o', (.16 + .84 * clamp(v * (ws.length + 6) - i, 0, 6) / 6).toFixed(2))));
    });

    // the signature is written once, by the same code that writes the cherry
    const sg = $('[data-sign]'), foot = $('.foot');
    if (sg && foot) {
      const box = sg.parentElement; box.classList.add('is-wait');
      const show = () => box.classList.remove('is-wait');
      const write = () => {
        const cv = document.createElement('canvas'), g = cv.getContext('2d'), r = sg.getBoundingClientRect(), f = foot.getBoundingClientRect();
        const dpr = Math.min(devicePixelRatio || 1, 2), sw = Math.round(r.width), sh = Math.round(r.height), up = sw < 420 ? 8 : 90, w = f.width, h = Math.min(f.height, f.bottom - r.top + up);
        const s0 = document.createElement('canvas'); s0.width = sw * dpr; s0.height = sh * dpr;
        const q0 = s0.getContext('2d', { willReadFrequently: true }); let px;
        try { q0.drawImage(sg, 0, 0, s0.width, s0.height); px = q0.getImageData(0, 0, s0.width, s0.height).data; } catch (e) { return show(); }
        cv.className = 'foot-ink'; cv.width = w * dpr; cv.height = h * dpr; cv.style.width = w + 'px'; cv.style.height = h + 'px';
        const C = Math.round((sw < 420 ? 6 : 8) * dpr), ox = (r.left - f.left) * dpr, oy = (r.top - f.bottom + h) * dpr, list = [], code = 'const albaloo = studio(code); return story; ';
        for (let y = 0; y < s0.height; y += C) for (let x = 0; x < s0.width; x += C) {
          let R = 0, G = 0, B = 0, n = 0, any = 0;
          for (let j = y; j < Math.min(y + C, s0.height); j += 2) for (let i = x; i < Math.min(x + C, s0.width); i += 2) { const k = (j * s0.width + i) * 4; if (px[k + 3] > 8) any++; if (px[k + 3] > 120) { R += px[k]; G += px[k + 1]; B += px[k + 2]; n++; } }
          if (any) { const q = Math.random(); list.push({ x, y, q, n, c: n ? `rgb(${R / n | 0},${G / n | 0},${B / n | 0})` : '#1f1b16', key: x + y * .25 + q * s0.width * .12 }); }
        }
        list.sort((m, n) => m.key - n.key);
        foot.append(cv); let c = 0, l = 0; const POUR = 1.3, FLY = 1;
        const draw = ms => {
          c += Math.min(.05, l ? (ms - l) / 1000 : .016); l = ms;
          if (c > POUR + FLY + .45) { show(); requestAnimationFrame(() => cv.remove()); return; }
          g.clearRect(0, 0, cv.width, cv.height); g.font = `700 ${Math.round(C * 1.25)}px Menlo,Consolas,monospace`; g.textAlign = 'center'; g.textBaseline = 'middle';
          list.forEach((o, i) => {
            const at = i / list.length * POUR, v = (c - at) / FLY, a = c - at - FLY; if (v <= 0) return;
            if (a > .12 + o.q * .2) { g.drawImage(s0, o.x, o.y, C, C, ox + o.x, oy + o.y, C, C); return; }
            if (!o.n) return;
            let X = ox + o.x + C / 2, Y = oy + o.y + C / 2;
            if (v < 1) {
              const e = 1 - Math.pow(1 - v, 1.7), d = 1 - e, L = i % 9 - 4, top = C * 7;
              X = d * d * d * (cv.width + C * 2) + 3 * d * d * e * cv.width * .72 + 3 * d * e * e * (X + C * 9) + e * e * e * X;
              Y = d * d * d * (top + cv.height * .3 + L * C * 1.5) + 3 * d * d * e * (top + L * C * 1.2) + 3 * d * e * e * (Y * .6 + L * C * .6) + e * e * e * Y;
            }
            g.fillStyle = o.c; g.fillText(code[((i / 9 | 0) + (i % 9) * 7) % code.length], X, Y);
          });
          requestAnimationFrame(draw);
        };
        requestAnimationFrame(draw);
      };
      new IntersectionObserver((es, io) => { if (es.some(e => e.isIntersecting)) { io.disconnect(); sg.decode().then(write, show); } }, { threshold: .45 }).observe(box);
    }
  }

  /* ---------- the flight ---------- */
  const flight = $('#top'), canvas = $('#sky');
  if (!flight || !canvas || !canvas.getContext) return;
  const ctx = canvas.getContext('2d');

  const EXT = phone.matches ? '-m.webp' : '.webp';           // phones draw them at 400px, so they load 400px
  const ORBS = [
    { label: 'Travel', src: '/assets/img/icon-travel' + EXT, col: '#2dd4bf' },
    { label: 'Orchestration', src: '/assets/img/icon-orchestration' + EXT, col: '#d4a574' },
    { label: 'Sound', src: '/assets/img/icon-sound' + EXT, col: '#c8872e' },
    { label: 'Motion', src: '/assets/img/icon-motion' + EXT, col: '#2dd4bf' },
    { label: 'Games', src: '/assets/img/icon-games' + EXT, col: '#e0a24a' },
    { label: 'Education', src: '/assets/img/icon-education' + EXT, col: '#a855f7' }
  ];
  const N = ORBS.length, ORBIT = 660, RO = 150, SUN = 170, STEP = 0.13;
  ORBS.forEach((o, i) => {
    const a = (-90 + i * 60) * Math.PI / 180;
    o.x = ORBIT * Math.cos(a); o.y = ORBIT * Math.sin(a);
    o.img = new Image(); o.img.decoding = 'async'; o.img.src = o.src;
  });

  /* camera path: hold on the cherry, zoom out to the whole system, fly orb to orb */
  const KF = [
    { p: 0.00, x: 0, y: 0, z: 0.84 },
    { p: 0.06, x: 0, y: 0, z: 0.84 },
    { p: 0.18, x: 0, y: 0, z: 0.5, move: 1 },
    { p: 0.20, x: 0, y: 0, z: 0.5 }
  ];
  ORBS.forEach((o, k) => {
    const s = 0.2 + STEP * k;
    KF.push({ p: s + 0.06, x: o.x, y: o.y, z: 1.22, move: 1, orb: 1 });
    KF.push({ p: s + STEP, x: o.x, y: o.y, z: 1.42, orb: 1 });
  });
  const camAt = p => {
    p = clamp(p);
    for (let i = 0; i < KF.length - 1; i++) {
      const a = KF[i], b = KF[i + 1];
      if (p <= b.p) {
        const u = clamp((p - a.p) / (b.p - a.p)), e = b.move ? smooth(u) : u;
        let z = lerp(a.z, b.z, e);
        if (b.move && a.orb && b.orb) z -= 0.5 * Math.sin(Math.PI * e) * Math.min(a.z, b.z);
        return { x: lerp(a.x, b.x, e), y: lerp(a.y, b.y, e), z };
      }
    }
    const l = KF[KF.length - 1]; return { x: l.x, y: l.y, z: l.z };
  };

  /* chapters: [fade-in start, full, full end, fade-out end] */
  const chaps = $$('.chap');
  const WIN = [[-1, -1, 0.09, 0.17]];
  ORBS.forEach((_, k) => { const s = 0.2 + STEP * k; if (phone.matches) WIN.push([s + 0.02, s + 0.05, k === N - 1 ? 9 : s + 0.118, k === N - 1 ? 9 : s + 0.142]); else WIN.push([s + 0.04, s + 0.075, k === N - 1 ? 9 : s + 0.115, k === N - 1 ? 9 : s + 0.145]); });
  const opac = (p, w) => p < w[1] ? smooth(clamp((p - w[0]) / (w[1] - w[0] || 1))) : 1 - smooth(clamp((p - w[2]) / (w[3] - w[2] || 1)));

  /* stars + embers */
  let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const stars = Array.from({ length: 200 }, () => ({ x: rnd(), y: rnd(), r: .4 + rnd() * 1.3, a: .25 + rnd() * .6, par: .02 + rnd() * .1, ph: rnd() * 6.28 }));
  const embers = Array.from({ length: 34 }, () => ({ x: rnd(), y: rnd(), r: .8 + rnd() * 2, v: 6 + rnd() * 16, c: rnd() < .5 ? '212,165,116' : '193,24,59', par: .25 + rnd() * .6 }));

  let W = 0, H = 0, dpr = 1, S = 1, cx = 0, cy = 0, live = false, ps = 0, target = 0, visible = true, last = 0;

  const side = matchMedia('(orientation:landscape) and (max-height:520px) and (max-width:960px)'), pin = $('.flight-pin');
  let wide = true, lim = 0, said = 0;                       // lim: where the words begin, on an upright phone
  const size = () => {
    W = canvas.clientWidth; H = canvas.clientHeight;
    dpr = Math.min(devicePixelRatio || 1, 2);
    const cw = Math.round(W * dpr), ch = Math.round(H * dpr);
    if (canvas.width !== cw || canvas.height !== ch) { canvas.width = cw; canvas.height = ch; }
    wide = !phone.matches || side.matches; lim = 0;
    if (side.matches) { S = clamp((innerHeight - 64) / 620, .3, .62); cx = W * .75; cy = innerHeight * .56; }
    else if (wide) { S = clamp(Math.min(W / 1100, H / 760), 0.42, 1.2); cx = W * 0.66; cy = H * 0.5; }
    else {                                                  // fit the cherry into the room above the words, whatever the phone
      const head = nav.offsetHeight, c = chaps[0].getBoundingClientRect(), box = pin.getBoundingClientRect();
      lim = live ? box.height - (box.bottom - $('.flight-copy').getBoundingClientRect().bottom) - chaps[0].offsetHeight : c.top - box.top;
      const room = lim - head; S = clamp(Math.min(W / 800, room / 690), .24, .8); cx = W * .5; cy = head + room * .5 + 14 * S;
    }
    fit();
  };

  const fit = () => { KF[2].z = KF[3].z = wide && !side.matches ? .5 : Math.min(.5, (Math.min(W * .5, side.matches ? W * .25 : lim ? lim - cy - 4 : 9e9) - 6) / (826 * S)); };   // all six worlds inside the screen

  const progress = () => clamp(-flight.getBoundingClientRect().top / (flight.offsetHeight - pin.offsetHeight));

  const ring = (R, t, ticks, lw) => {
    ctx.save(); ctx.rotate(t * 0.004);
    ctx.strokeStyle = 'rgba(31,27,22,.12)'; ctx.lineWidth = lw;
    ctx.beginPath(); ctx.arc(0, 0, R, 0, 7); ctx.stroke();
    if (ticks) {
      ctx.strokeStyle = 'rgba(31,27,22,.22)'; ctx.beginPath();
      for (let i = 0; i < ticks; i++) {
        const a = i / ticks * 6.2832, big = i % 6 === 0, l = big ? 22 : 9;
        ctx.moveTo(Math.cos(a) * R, Math.sin(a) * R); ctx.lineTo(Math.cos(a) * (R - l), Math.sin(a) * (R - l));
      }
      ctx.stroke();
    }
    ctx.restore();
  };

  const star = (r, step, rot, lw, col) => {
    ctx.save(); ctx.rotate(rot); ctx.strokeStyle = col; ctx.lineWidth = lw; ctx.beginPath();
    for (let i = 0; i <= 10; i++) {
      const a = (i * step % 10) / 10 * 6.2832 - 1.5708;
      i ? ctx.lineTo(Math.cos(a) * r, Math.sin(a) * r) : ctx.moveTo(Math.cos(a) * r, Math.sin(a) * r);
    }
    ctx.stroke(); ctx.restore();
  };

  /* the cherry is written, not turned: lines of code sweep in from the right, each letter lands on its own spot,
     becomes a pixel, then paint. A few letters stay loose at the end of the splash. Scrolling lets the letters go again,
     out to the six worlds, and scrolling back calls them home. */
  const PAIR = new Image(); PAIR.decoding = 'async'; PAIR.src = '/assets/img/cherries.webp?v=1';
  const PW = 900, PH = 949, PAX = 348, PAY = 560, PK = 0.76;
  const TEXT = 'const cherry = paint(code); for (const world of six) { world.orbit(cherry); } play(song); return story; ';
  const INK = ['#5d0c1c', '#8f1226', '#b3172f', '#d23a4c', '#6b4a2c'];          // four reds and the stem
  const LANES = 13, POUR = 1.6, FLY = 1.2, SETTLE = .5, DONE = POUR + FLY + SETTLE + .1;
  let cells = null, art = null, clock = 0;
  const prepare = () => {
    const mk = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; };
    const base = mk(PW, PH), gb = base.getContext('2d', { willReadFrequently: true }); gb.drawImage(PAIR, 0, 0, PW, PH);
    let px; try { px = gb.getImageData(0, 0, PW, PH).data; } catch (e) { return; }
    const C = phone.matches ? 20 : 15, list = [];
    for (let y = 0; y < PH; y += C) for (let x = 0; x < PW; x += C) {
      let r = 0, g = 0, b = 0, n = 0, any = 0, all = 0;
      for (let j = y; j < Math.min(y + C, PH); j += 2) for (let i = x; i < Math.min(x + C, PW); i += 2) {
        const k = (j * PW + i) * 4; all++;
        if (px[k + 3] > 8) any++;
        if (px[k + 3] < 120) continue;
        r += px[k]; g += px[k + 1]; b += px[k + 2]; n++;
      }
      const q = rnd(), tail = !any && y < 330 && x > 690 && q < (x - 620) / 1100 * (1 - Math.abs(y - 150) / 260);      // loose letters past the edge of the splash
      if (!any && !tail) continue;
      r /= n || 1; g /= n || 1; b /= n || 1;
      const lum = r * .5 + g * .35 + b * .15, stem = r < g * 1.75 && r > 60 && y < 660 && x < 500;
      const wx = (x + C / 2 - PAX) * PK, wy = (y + C / 2 - PAY) * PK;
      let to = 0, near = 9e9; ORBS.forEach((o, i) => { const d = Math.hypot(wx - o.x, wy - o.y); if (d < near) { near = d; to = i; } });
      list.push({ x, y, wx, wy, q, to, full: tail || n / all > .3, c: `rgb(${r | 0},${g | 0},${b | 0})`, ink: tail ? 1 + (q * 50 | 0) % 3 : stem ? 4 : lum < 32 ? 0 : lum < 62 ? 1 : lum < 100 ? 2 : 3,
        code: tail, key: x + y * .22 + q * 130, s: 0 });
    }
    list.sort((m, n) => m.key - n.key);
    list.forEach((o, i) => { o.lane = i % LANES; o.at = i / list.length * POUR; o.ch = ((i / LANES | 0) + o.lane * 17) % TEXT.length; });
    // every letter once per ink, so a frame only copies small pictures
    const G = 32, glyphs = mk(G * TEXT.length, G * INK.length), gg = glyphs.getContext('2d');
    gg.font = '700 27px Menlo,Consolas,"DejaVu Sans Mono",monospace'; gg.textAlign = 'center'; gg.textBaseline = 'middle';
    INK.forEach((c, r) => { gg.fillStyle = c; for (let i = 0; i < TEXT.length; i++) gg.fillText(TEXT[i], G * (i + .5), G * (r + .54)); });
    const out = mk(PW, PH);
    art = { C, G, base, glyphs, out, g: out.getContext('2d') }; cells = list;
  };
  const arrive = () => { prepare(); if (!live) { clock = DONE; frame(0, .19); } };
  let tries = 0; PAIR.addEventListener('error', () => { if (tries++ < 3) setTimeout(() => { PAIR.src = '/assets/img/cherries.webp?r=' + tries; }, 600 * tries); });
  PAIR.addEventListener('load', arrive);

  const cherry = (t, k, p) => {
    if (!cells) { if (PAIR.complete && PAIR.naturalWidth && !live) ctx.drawImage(PAIR, -PAX * PK, -PAY * PK, PW * PK, PH * PK); return; }
    const gone = live ? clamp((p - .07) / .12) : 0, inn = clamp(clock / (POUR + FLY)), { C, G, base, glyphs, out, g } = art, whole = ctx.globalAlpha;
    // soft neutral shadow on the paper, as heavy as what stands on it
    ctx.globalAlpha = whole * smooth(inn) * (1 - smooth(clamp(gone * 1.6)));
    ctx.save(); ctx.translate(-20, PH * PK * .405); ctx.scale(1, .13);
    const sh = ctx.createRadialGradient(0, 0, 0, 0, 0, 300);
    sh.addColorStop(0, 'rgba(31,27,22,.3)'); sh.addColorStop(1, 'rgba(31,27,22,0)');
    ctx.fillStyle = sh; ctx.beginPath(); ctx.arc(0, 0, 300, 0, 7); ctx.fill(); ctx.restore();
    ctx.globalAlpha = whole;

    const edge = (W - cx) / k + 40, roof = (nav.offsetHeight + 16 - cy) / k, air = [], beat = Math.floor(t * 3);
    for (const o of cells) {
      const a = clock - o.at - FLY, u = gone * 1.55 - o.q * .55;        // a: seconds since landing, u: how far it has left
      const s = u > 0 || a < 0 ? 0 : o.code ? 3 : a < .1 + o.q * .12 ? 3 : a < .26 + o.q * .24 && o.full ? 1 : 2;
      if (s !== o.s) {
        if (o.s === 1 || o.s === 2) g.clearRect(o.x, o.y, C, C);
        if (s === 1) { g.fillStyle = o.c; g.fillRect(o.x + 1, o.y + 1, C - 2, C - 2); }
        else if (s === 2) g.drawImage(base, o.x, o.y, C, C, o.x, o.y, C, C);
        o.s = s;
      }
      if ((s === 0 || s === 3) && o.full && (a > -FLY)) air.push(o);
    }
    ctx.drawImage(out, -PAX * PK, -PAY * PK, PW * PK, PH * PK);
    const em = C * PK * 1.5;
    for (const o of air) {
      let x = o.wx, y = o.wy, m = em, al = 1, ch = o.ch;
      const u = gone * 1.55 - o.q * .55, v = clamp((clock - o.at) / FLY);
      if (u > 0) {                                                      // leaving for its world
        if (u >= 1) continue;
        const T = ORBS[o.to], e = u * u * (3 - 2 * u), bow = Math.sin(Math.PI * e) * 90 * (o.q - .2);
        x = lerp(x, T.x, e) - T.y / ORBIT * bow; y = lerp(y, T.y, e) + T.x / ORBIT * bow; m = em * (1 + e * .5);
      } else if (v < 1) {                                               // sweeping in along its line of code
        const e = 1 - Math.pow(1 - v, 1.7), f = 1 - e, ly = (o.lane - (LANES - 1) / 2);
        const ax = edge, ay = roof + 330 + ly * 25, bx = edge * .5, by = roof + 20 + ly * 20, dx = o.wx + 150, dy = o.wy * .55 - 190 + ly * 9;
        x = f * f * f * ax + 3 * f * f * e * bx + 3 * f * e * e * dx + e * e * e * o.wx;
        y = f * f * f * ay + 3 * f * f * e * by + 3 * f * e * e * dy + e * e * e * o.wy;
        m = em * (1 + f * .55); al = Math.min(1, v * 8);
      } else if (o.code && (beat + (o.q * 997 | 0)) % 11 === 0) { const c = (ch + beat) % TEXT.length; if (TEXT[c] !== ' ') ch = c; }
      if (al < 1 || ctx.globalAlpha !== whole) ctx.globalAlpha = whole * al;
      ctx.drawImage(glyphs, ch * G, o.ink * G, G, G, x - m / 2, y - m / 2, m, m);
    }
    ctx.globalAlpha = whole;
  };

  const orb = (o, focus, t, z) => {
    const px = 1 / (z * S);
    let sg = ctx.createRadialGradient(o.x, o.y + 16, RO * .7, o.x, o.y + 16, RO + 46);
    sg.addColorStop(0, 'rgba(31,27,22,.34)'); sg.addColorStop(1, 'rgba(31,27,22,0)');
    ctx.fillStyle = sg; ctx.beginPath(); ctx.arc(o.x, o.y + 16, RO + 46, 0, 7); ctx.fill();
    ctx.fillStyle = '#fdfbf7'; ctx.beginPath(); ctx.arc(o.x, o.y, RO + 6, 0, 7); ctx.fill();
    ctx.save(); ctx.beginPath(); ctx.arc(o.x, o.y, RO, 0, 7); ctx.clip();
    const im = o.img, ok = im && (im.nodeName === 'CANVAS' || (im.complete && im.naturalWidth));
    if (ok) ctx.drawImage(im, o.x - RO, o.y - RO, RO * 2, RO * 2);
    else { ctx.fillStyle = '#efe9df'; ctx.fillRect(o.x - RO, o.y - RO, RO * 2, RO * 2); }
    ctx.restore();
    ctx.strokeStyle = 'rgba(31,27,22,' + (.18 + .5 * focus).toFixed(2) + ')'; ctx.lineWidth = 1.4 * px; ctx.beginPath(); ctx.arc(o.x, o.y, RO + 14, 0, 7); ctx.stroke();
  };

  const frame = (t, p) => {
    const cam = camAt(p), z = cam.z, k = z * S;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);

    ctx.setTransform(dpr * k, 0, 0, dpr * k, dpr * (cx - cam.x * k), dpr * (cy - cam.y * k));
    const px = 1 / k;
    const rev = smooth(clamp((p - .045) / .11));
    ctx.globalAlpha = rev;
    ring(ORBIT, t, 144, 1.2 * px * 1.4);
    ring(ORBIT * 0.55, -t, 0, px * 1.4);
    ring(ORBIT * 1.5, t * .6, 96, px * 1.4);

    // the constellation: two triangles join the six worlds
    ctx.strokeStyle = 'rgba(31,27,22,.2)'; ctx.lineWidth = 1.4 * px; ctx.setLineDash([6 * px * 2, 8 * px * 2]);
    ctx.beginPath();
    [[0, 2, 4, 0], [1, 3, 5, 1]].forEach(t => t.forEach((k, i) => { const o = ORBS[k]; i ? ctx.lineTo(o.x, o.y) : ctx.moveTo(o.x, o.y); }));
    ctx.stroke(); ctx.setLineDash([]);

    ctx.globalAlpha = 1;
    if (p < .2) cherry(t, k, p);
    ctx.globalAlpha = rev;
    ORBS.forEach(o => {
      const focus = 1 - clamp(Math.hypot(cam.x - o.x, cam.y - o.y) / (ORBIT * 0.45));
      // on an upright phone a medallion never passes behind the words
      const low = lim ? clamp((cy + (o.y - cam.y) * k + RO * k * .5 - lim) / (RO * k * .7)) * (live ? said : 1) : 0;
      ctx.globalAlpha = rev * (1 - low); if (ctx.globalAlpha > .01) orb(o, smooth(focus), t, z);
    });
    ctx.globalAlpha = 1;

    // labels (screen space)
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.textAlign = 'center';
    ORBS.forEach(o => {
      const focus = 1 - clamp(Math.hypot(cam.x - o.x, cam.y - o.y) / (ORBIT * 0.3));
      if (focus < .15) return;
      const sx = cx + (o.x - cam.x) * k, sy = cy + (o.y - cam.y) * k + (RO + 52) * k;
      ctx.globalAlpha = smooth(focus); ctx.fillStyle = '#1f1b16';
      ctx.font = '500 17px Fraunces, Georgia, serif';
      ctx.fillText(o.label, sx, sy);
    });
    ctx.globalAlpha = 1;

  };

  const hudNow = $('#hudNow'), hudBar = $('#hudBar'), hudCue = $('#hudCue');
  /* phones: tap a segment, or swipe sideways, to fly to a world */
  const hops = $$('[data-hop]'); let now = 0;
  const flyTo = n => {
    if (n > N) { $('#worlds').scrollIntoView({ behavior: 'smooth' }); return; }
    scrollTo({ top: flight.offsetTop + (n < 1 ? 0 : .205 + STEP * (n - 1) + .08) * (flight.offsetHeight - pin.offsetHeight), behavior: 'smooth' });
  };
  hops.forEach(h => h.addEventListener('click', () => flyTo(+h.dataset.hop)));
  let tx = 0, ty = 0;
  flight.addEventListener('touchstart', e => { tx = e.touches[0].clientX; ty = e.touches[0].clientY; }, { passive: true });
  flight.addEventListener('touchend', e => {
    const dx = e.changedTouches[0].clientX - tx, dy = e.changedTouches[0].clientY - ty;
    if (live && tx > 24 && tx < innerWidth - 24 && Math.abs(dx) > 48 && Math.abs(dx) > Math.abs(dy) * 1.6) flyTo(Math.max(0, now + (dx < 0 ? 1 : -1)));   // the screen edge stays the browser's back gesture
  }, { passive: true });
  const ui = p => {
    let best = 0, bo = -1;
    chaps.forEach((c, i) => {
      const o = opac(p, WIN[i]);
      c.style.opacity = o.toFixed(3);
      c.style.transform = wide ? `translateY(calc(-50% + ${((1 - o) * 22).toFixed(1)}px))` : `translateY(${((1 - o) * 22).toFixed(1)}px)`;
      c.classList.toggle('is-on', o > .5);
      if (o > bo) { bo = o; best = i; }
    });
    said = bo; now = best;
    hops.forEach((h, k) => h.style.setProperty('--f', clamp((p - (.2 + STEP * k)) / STEP).toFixed(3)));
    hudNow.textContent = String(best).padStart(2, '0');
    hudBar.style.width = (p * 100).toFixed(1) + '%';
    hudCue.style.opacity = p > .03 ? 0 : 1;
  };

  const tick = ms => {
    requestAnimationFrame(tick);
    if (!visible) return;
    target = progress();
    if (phone.matches && target === ps && clock > DONE && ms - last < 30) return;     // at rest a phone draws half the frames, to spare the battery
    const t = ms / 1000, dt = Math.min(.05, (ms - last) / 1000 || .016); last = ms;
    ps += (target - ps) * Math.min(1, dt * 7);
    if (Math.abs(target - ps) < .0004) ps = target;
    if (cells && clock <= DONE) clock += dt;
    frame(t, ps); ui(ps);
  };

  size();
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { size(); if (!live) frame(0, .19); });
  addEventListener('resize', () => { size(); if (!live) frame(0, .19); });
  if (reduce) {
    frame(0, .19);
    const redraw = () => frame(0, .19);
    ORBS.forEach(o => o.img && o.img.addEventListener && o.img.addEventListener('load', redraw));
  } else {
    live = true; flight.classList.add('is-live'); size();
    new IntersectionObserver(es => { visible = es[0].isIntersecting; }, { rootMargin: '100px' }).observe(flight);
    requestAnimationFrame(tick);
  }
})();
