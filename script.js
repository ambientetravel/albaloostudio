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
  const onScrollNav = () => nav.classList.toggle('solid', scrollY > 40);
  addEventListener('scroll', onScrollNav, { passive: true }); onScrollNav();
  toggle.addEventListener('click', () => {
    const open = links.classList.toggle('open');
    toggle.setAttribute('aria-expanded', String(open));
  });
  addEventListener('keydown', e => {
    if (e.key === 'Escape' && links.classList.contains('open')) { links.classList.remove('open'); toggle.setAttribute('aria-expanded', 'false'); toggle.focus(); }
  });
  links.addEventListener('click', e => {
    if (e.target.closest('a')) { links.classList.remove('open'); toggle.setAttribute('aria-expanded', 'false'); }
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
    const paint = () => {
      plays.forEach(b => {
        const on = b === cur, box = b.closest('.trackline'), f = on && au.duration ? au.currentTime / au.duration : 0;
        b.classList.toggle('playing', on && !au.paused);
        b.setAttribute('aria-label', (on && !au.paused ? 'Pause ' : 'Play ') + b.dataset.title);
        $('.wave', box).style.setProperty('--p', (f * 100).toFixed(2) + '%');
        const t = $('.wave-t', box); if (t) t.textContent = on && au.currentTime ? fmt(au.currentTime) : '0:50';
      });
    };
    const start = b => {
      if (b !== cur) { cur = b; au.src = b.dataset.src; }
      au.play().catch(() => { const t = $('.wave-t', b.closest('.trackline')); if (t) t.textContent = 'Cannot play'; });
    };
    plays.forEach((b, i) => {
      b.addEventListener('click', () => { b === cur && !au.paused ? au.pause() : start(b); });
      const seek = $('.wave', b.closest('.trackline'));
      seek.addEventListener('click', e => {
        const r = seek.getBoundingClientRect(), f = clamp((e.clientX - r.left) / r.width);
        const go = () => { au.currentTime = f * au.duration; };
        if (b === cur && au.duration) { go(); if (au.paused) au.play(); }
        else { start(b); au.addEventListener('loadedmetadata', go, { once: true }); }
      });
    });
    ['play', 'pause', 'timeupdate', 'loadedmetadata'].forEach(ev => au.addEventListener(ev, paint));
    au.addEventListener('ended', () => {           // the album plays on
      const list = cur && cur.closest('[data-playlist]');
      const next = list && $$('.play[data-src]', list)[$$('.play[data-src]', list).indexOf(cur) + 1];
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
    form.addEventListener('submit', e => {
      e.preventDefault();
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
      screen: (el, v, box) => `translate3d(0,${(-smooth(clamp((v - .22) / .66)) * Math.max(0, el.offsetHeight - box.h * .76)).toFixed(1)}px,0)`,
      map: (el, v, box) => `translate3d(0,${(-(.04 + v * .92) * (el.offsetHeight - box.h)).toFixed(1)}px,0)`,
      frieze: (el, v, box) => `translate3d(${(box.w * .3 - v * (el.offsetWidth - box.w * .5)).toFixed(1)}px,0,0)`,
      pan: (el, v, box) => `translate3d(${(-clamp((v - .1) / .8) * (el.offsetWidth - box.w)).toFixed(1)}px,0,0)`,
      drift: (el, v) => `translate3d(0,${(-v * 13).toFixed(2)}%,0)`,
      word: (el, v) => `translate3d(0,${((.5 - v) * 70).toFixed(1)}px,0)`
    };
    $$('.poster').forEach(p => {
      const parts = $$('[data-move]', p), box = { w: 0, h: 0 };
      if (parts.length) scene(p, (r, vh) => { box.w = p.clientWidth; box.h = p.clientHeight; return through(r, vh); },
        v => { parts.map(el => move[el.dataset.move](el, v, box)).forEach((t, i) => { parts[i].style.transform = t; }); });
    });

    // seven strings: scrolling plucks them, and so does the pointer
    $$('[data-strings]').forEach(svg => {
      const ps = $$('path', svg), host = svg.closest('.poster'); let amp = 0, ph = 0;
      const draw = () => ps.forEach((p, i) => {
        const x = 110 + i * 80, a = amp * Math.sin(ph * (1 + i * .13) + i);
        p.setAttribute('d', `M${x} -10Q${(x + a).toFixed(1)} ${300 + i * 20} ${x} 710`);
      });
      draw();
      host.addEventListener('pointermove', e => { amp = Math.min(34, amp + Math.abs(e.movementX || 0) * .5); wake(); });
      scene(host, through, (v, d) => {
        amp = Math.min(34, amp + Math.abs(d) * 40) * .95; ph += .55;
        if (amp < .15) amp = 0;
        draw(); return amp > 0;
      });
    });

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
      scene(mk, (r, vh) => clamp((vh * .62 - r.top) / (r.height - vh * .38)), p => {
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
        pos = cards.map((c, i) => [fly.offsetWidth / 2 - (c.offsetLeft - fly.offsetLeft + ims[i].offsetWidth / 2 + 24), Math.min(r.height, vh) * .4 - (c.offsetTop - fly.offsetTop + c.offsetHeight / 2)]);
        return clamp((vh * .98 - r.top) / (vh * .62));
      }, v => ims.forEach((im, i) => {
        const e = 1 - Math.pow(1 - clamp((v - i * .045) / .74), 3), a = (1 - e) * (i % 2 ? 1 : -1);
        const [dx, dy] = pos[i], sw = Math.sin(e * Math.PI) * 60 * (i % 2 ? 1 : -1);
        im.style.transform = e >= 1 ? '' : `translate3d(${(dx * (1 - e) + sw).toFixed(1)}px,${(dy * (1 - e) - Math.abs(sw)).toFixed(1)}px,0) rotate(${(a * 200).toFixed(1)}deg) scale(${(.5 + e * .5).toFixed(3)})`;
        cards[i].style.setProperty('--v', smooth(clamp((v - .42 - i * .045) / .34)).toFixed(3));
      }));
    }

    // the paragraph that inks in
    $$('[data-ink]').forEach(p => {
      const t = p.textContent.trim().split(/\s+/); p.textContent = '';
      const ws = t.map((w, i) => { const s = document.createElement('span'); s.className = 'iw'; s.textContent = w; p.append(s, i < t.length - 1 ? ' ' : ''); return s; });
      scene(p, (r, vh) => clamp((vh * .86 - r.top) / (r.height + vh * .3)), v => ws.forEach((s, i) => s.style.setProperty('--o', (.16 + .84 * clamp(v * (ws.length + 6) - i, 0, 6) / 6).toFixed(2))));
    });

    // the signature rises out of the page's last line
    const sg = $('[data-sign]');
    if (sg) scene(sg.parentElement, (r, vh) => clamp((vh - r.top) / (r.height || 1)), v => {
      const e = smooth(v); sg.style.transform = `translate3d(0,${((1 - e) * 62).toFixed(2)}%,0)`; sg.style.filter = e > .995 ? 'none' : `blur(${((1 - e) * 16).toFixed(1)}px)`;
    });
  }

  /* ---------- the flight ---------- */
  const flight = $('#top'), canvas = $('#sky');
  if (!flight || !canvas || !canvas.getContext) return;
  const ctx = canvas.getContext('2d');

  const ORBS = [
    { label: 'Travel', src: '/assets/img/icon-travel.webp', col: '#2dd4bf' },
    { label: 'Orchestration', src: '/assets/img/icon-orchestration.webp', col: '#d4a574' },
    { label: 'Sound', src: '/assets/img/icon-sound.webp', col: '#c8872e' },
    { label: 'Motion', src: '/assets/img/icon-motion.webp', col: '#2dd4bf' },
    { label: 'Games', src: '/assets/img/icon-games.webp', col: '#e0a24a' },
    { label: 'Education', src: '/assets/img/icon-education.webp', col: '#a855f7' }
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
  ORBS.forEach((_, k) => { const s = 0.2 + STEP * k; WIN.push([s + 0.04, s + 0.075, k === N - 1 ? 9 : s + 0.115, k === N - 1 ? 9 : s + 0.145]); });
  const opac = (p, w) => p < w[1] ? smooth(clamp((p - w[0]) / (w[1] - w[0] || 1))) : 1 - smooth(clamp((p - w[2]) / (w[3] - w[2] || 1)));

  /* stars + embers */
  let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const stars = Array.from({ length: 200 }, () => ({ x: rnd(), y: rnd(), r: .4 + rnd() * 1.3, a: .25 + rnd() * .6, par: .02 + rnd() * .1, ph: rnd() * 6.28 }));
  const embers = Array.from({ length: 34 }, () => ({ x: rnd(), y: rnd(), r: .8 + rnd() * 2, v: 6 + rnd() * 16, c: rnd() < .5 ? '212,165,116' : '193,24,59', par: .25 + rnd() * .6 }));

  let W = 0, H = 0, dpr = 1, S = 1, cx = 0, cy = 0, live = false, ps = 0, target = 0, visible = true, last = 0;

  const size = () => {
    W = canvas.clientWidth; H = canvas.clientHeight;
    dpr = Math.min(devicePixelRatio || 1, 2);
    canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
    const wide = W > 900;
    S = clamp(Math.min(W / 1100, H / 760), 0.42, 1.2);
    cx = wide ? W * 0.66 : W * 0.5;
    cy = wide ? H * 0.5 : H * 0.27;
  };

  const progress = () => {
    const r = flight.getBoundingClientRect();
    return clamp(-r.top / (flight.offsetHeight - innerHeight));
  };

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

  /* the logo pair: the left cherry is painted and finished, the right one is still being built, from code to pixels to paint.
     Scrolling finishes it. The pair then twists like rope. */
  const PAIR = new Image(); PAIR.decoding = 'async'; PAIR.src = '/assets/img/cherries.webp?v=1';
  const PW = 900, PH = 949, PAX = 348, PAY = 560, PK = 0.76;
  const BODY = [[358,640],[368,590],[400,562],[440,552],[478,545],[512,494],[575,478],[635,498],[674,550],[677,620],[672,690],[648,760],[600,800],[540,815],[480,800],[430,775],[385,725],[366,690]];
  const SPLASH = [[330,0],[900,0],[900,330],[660,430],[520,470],[420,520],[385,500],[395,420],[345,360],[330,250]];
  const CODE = '01{}<>/=;()[]+*';
  let ART = PAIR, build = null;
  const prepare = () => {
    const mk = () => { const c = document.createElement('canvas'); c.width = PW; c.height = PH; return c; };
    const path = (g, P) => { g.beginPath(); P.forEach((q, i) => i ? g.lineTo(q[0], q[1]) : g.moveTo(q[0], q[1])); g.closePath(); };
    const base = mk(), gb = base.getContext('2d', { willReadFrequently: true }); gb.drawImage(PAIR, 0, 0, PW, PH);
    let px; try { px = gb.getImageData(0, 0, PW, PH).data; } catch (e) { return; }
    const mask = (P) => { const c = mk(), g = c.getContext('2d', { willReadFrequently: true }); path(g, P); g.fill(); if (P === BODY) { g.lineWidth = 22; g.lineJoin = 'round'; g.stroke(); } return g.getImageData(0, 0, PW, PH).data; };
    const mB = mask(BODY), mS = mask(SPLASH), cells = [];
    const scan = (m, C, x0, y0, x1, y1, fall) => {
      for (let y = y0; y < y1; y += C) for (let x = x0; x < x1; x += C) {
        let r = 0, g = 0, b = 0, n = 0;
        for (let j = y; j < Math.min(y + C, PH); j += 2) for (let i = x; i < Math.min(x + C, PW); i += 2) {
          const k = (j * PW + i) * 4;
          if (m[k + 3] < 128 || px[k + 3] < 120 || (fall && px[k] < px[k + 1] * 1.6)) continue;
          r += px[k]; g += px[k + 1]; b += px[k + 2]; n++;
        }
        if (n < C * C / 4 * .2) continue;
        const t = fall ? .42 + clamp((x - 380) / 520) * .75 : clamp(((x - 370) * .62 - (y - 800) * .55) / 330, 0, 1);
        cells.push({ x, y, C, t: t + (rnd() - .5) * .1, c: 'rgb(' + [r / n, g / n, b / n].map(Math.round) + ')', q: rnd(), ch: rnd() * CODE.length | 0, fall });
      }
    };
    const k = innerWidth > 900 ? 1 : 1.5;
    scan(mB, Math.round(18 * k), 322, 460, 700, 840, false);
    scan(mS, Math.round(13 * k), 330, 0, 900, 520, true);
    // what never changes: the picture without the right fruit and its splash
    const still = mk(), gs = still.getContext('2d'); gs.drawImage(base, 0, 0); gs.globalCompositeOperation = 'destination-out';
    path(gs, BODY); gs.fill(); gs.lineWidth = 22; gs.lineJoin = 'round'; gs.stroke(); path(gs, SPLASH); gs.fill();
    const paint = mk(), gp = paint.getContext('2d');  // the painted fruit and splash, revealed cell by cell
    path(gp, BODY); gp.fill(); gp.lineWidth = 22; gp.lineJoin = 'round'; gp.stroke(); path(gp, SPLASH); gp.fill(); gp.globalCompositeOperation = 'source-in'; gp.drawImage(base, 0, 0);
    const out = mk(), g = out.getContext('2d'); g.textAlign = 'center'; g.textBaseline = 'middle';
    let at = -1, beat = -1;
    build = (front, t) => {
      const b = Math.floor(t * 4);
      if (front >= 1.6) { ART = PAIR; return; }
      ART = out;
      if (Math.abs(front - at) < .022 && b === beat) return;
      at = front; beat = b;
      g.clearRect(0, 0, PW, PH); g.drawImage(still, 0, 0);
      for (const o of cells) {
        const d = front - o.t, C = o.C;
        if (d > .2) { g.drawImage(paint, o.x, o.y, C, C, o.x, o.y, C, C); continue; }
        if (d < -.34) continue;
        const lift = o.fall ? 0 : Math.max(0, -d) * 46, x = o.x + lift * .8, y = o.y - lift;
        g.fillStyle = o.c;
        if (d > .06) g.fillRect(x + .5, y + .5, C - 1, C - 1);
        else if (d > -.08 && o.q < .72) g.fillRect(x + 1.5, y + 1.5, C - 3, C - 3);
        else if (o.q < .84) {
          const flick = (o.ch + (((b + (o.q * 97 | 0)) % 9) ? 0 : b)) % CODE.length;
          g.fillStyle = o.fall ? o.c : '#a8142e'; g.font = '700 ' + Math.round(C * 1.02) + 'px Menlo,Consolas,monospace';
          g.fillText(CODE[flick], x + C / 2, y + C / 2);
        }
      }
    };
  };
  PAIR.addEventListener('load', () => { size0 = 0; prepare(); });
  let tries = 0; PAIR.addEventListener('error', () => { if (tries++ < 3) setTimeout(() => { PAIR.src = '/assets/img/cherries.webp?r=' + tries; }, 600 * tries); });
  let size0 = 0;                                    // when the pair first appeared
  const cherry = (t, z, p) => {
    if (build) {
      if (!size0) size0 = t || .001;
      const intro = reduce ? 1 : smooth(clamp((t - size0) / 2.6));
      build(.12 + intro * (.52 + Math.sin(t * .7) * .035) + smooth(clamp((p - .01) / .09)) * 1.05, t);
    }
    const base = p * 11 + Math.sin(t * .6) * .1;
    const k = 1.05 * Math.sin(p * 15) + Math.sin(t * .5) * .06;
    // soft neutral shadow on the paper
    ctx.save(); ctx.translate(0, PH * PK * .5); ctx.scale(1, .16);
    const sh = ctx.createRadialGradient(0, 0, 0, 0, 0, 300);
    sh.addColorStop(0, 'rgba(31,27,22,.28)'); sh.addColorStop(1, 'rgba(31,27,22,0)');
    ctx.fillStyle = sh; ctx.beginPath(); ctx.arc(0, 0, 300, 0, 7); ctx.fill(); ctx.restore();
    if (!(PAIR.complete && PAIR.naturalWidth)) return;
    const flat = Math.abs(base) < .002 && Math.abs(k) < .002;
    if (flat) { ctx.drawImage(ART, -PAX * PK, -PAY * PK, PW * PK, PH * PK); return; }
    const SH = 2;                                   // source rows per strip
    for (let y = 0; y < PH; y += SH) {
      const v = y / PH - .5, ang = base + k * v * 3.1416, c = Math.cos(ang);
      const w = PW * PK * c, x0 = -PAX * PK * c;    // negative width mirrors the back of the pair
      ctx.drawImage(ART, 0, y, PW, SH + 1, x0, (y - PAY) * PK, w, SH * PK + 1);
    }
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

    ctx.globalAlpha = 1 - smooth(clamp((p - .17) / .05));
    if (ctx.globalAlpha > .01) cherry(t, z, p);
    ctx.globalAlpha = rev;
    ORBS.forEach(o => {
      const focus = 1 - clamp(Math.hypot(cam.x - o.x, cam.y - o.y) / (ORBIT * 0.45));
      orb(o, smooth(focus), t, z);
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
  const ui = p => {
    let best = 0, bo = -1;
    chaps.forEach((c, i) => {
      const o = opac(p, WIN[i]);
      c.style.opacity = o.toFixed(3);
      c.style.transform = window.innerWidth > 900 ? `translateY(calc(-50% + ${((1 - o) * 22).toFixed(1)}px))` : `translateY(${((1 - o) * 22).toFixed(1)}px)`;
      c.classList.toggle('is-on', o > .5);
      if (o > bo) { bo = o; best = i; }
    });
    hudNow.textContent = String(best).padStart(2, '0');
    hudBar.style.width = (p * 100).toFixed(1) + '%';
    hudCue.style.opacity = p > .03 ? 0 : 1;
  };

  const tick = ms => {
    requestAnimationFrame(tick);
    if (!visible) return;
    const t = ms / 1000, dt = Math.min(.05, (ms - last) / 1000 || .016); last = ms;
    target = progress();
    ps += (target - ps) * Math.min(1, dt * 7);
    if (Math.abs(target - ps) < .0004) ps = target;
    frame(t, ps); ui(ps);
  };

  size();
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
