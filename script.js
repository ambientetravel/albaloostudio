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
      const chosen = boxes.filter(b => b.checked).map(b => b.value);
      let msg = '';
      if (!chosen.length) msg = 'Please pick at least one thing you need.';
      else if (!form.checkValidity()) { form.reportValidity(); e.preventDefault(); return; }
      if (msg) { e.preventDefault(); err.textContent = msg; err.hidden = false; err.scrollIntoView({ block: 'center', behavior: 'smooth' }); return; }
      err.hidden = true; $('#needField').value = chosen.join(', ');
    });
    if (/[?&]sent=1/.test(location.search)) { form.hidden = true; $('#orderSent').hidden = false; }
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

  /* ---------- the flight ---------- */
  const flight = $('#top'), canvas = $('#sky');
  if (!flight || !canvas || !canvas.getContext) return;
  const ctx = canvas.getContext('2d');

  const ORBS = [
    { label: 'Travel', src: 'assets/img/icon-travel.webp', col: '#2dd4bf' },
    { label: 'Orchestration', src: 'assets/img/icon-orchestration.webp', col: '#d4a574' },
    { label: 'Sound', src: 'assets/img/icon-sound.webp', col: '#c8872e' },
    { label: 'Motion', src: 'assets/img/icon-motion.webp', col: '#2dd4bf' },
    { label: 'Games', src: 'assets/img/icon-games.webp', col: '#e0a24a' },
    { label: 'Education', src: 'assets/img/icon-education.webp', col: '#a855f7' }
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

  /* the logo pair: two cherries on one stalk, twisted like rope as you scroll */
  const PAIR = new Image(); PAIR.decoding = 'async'; PAIR.src = 'assets/img/cherries.webp?v=1';
  const PW = 900, PH = 949, PAX = 348, PAY = 560, PK = 0.76;
  const cherry = (t, z, p) => {
    const base = p * 11 + Math.sin(t * .6) * .1;
    const k = 1.05 * Math.sin(p * 15) + Math.sin(t * .5) * .06;
    // soft neutral shadow on the paper
    ctx.save(); ctx.translate(0, PH * PK * .5); ctx.scale(1, .16);
    const sh = ctx.createRadialGradient(0, 0, 0, 0, 0, 300);
    sh.addColorStop(0, 'rgba(31,27,22,.28)'); sh.addColorStop(1, 'rgba(31,27,22,0)');
    ctx.fillStyle = sh; ctx.beginPath(); ctx.arc(0, 0, 300, 0, 7); ctx.fill(); ctx.restore();
    if (!(PAIR.complete && PAIR.naturalWidth)) return;
    const flat = Math.abs(base) < .002 && Math.abs(k) < .002;
    if (flat) { ctx.drawImage(PAIR, -PAX * PK, -PAY * PK, PW * PK, PH * PK); return; }
    const SH = 2;                                   // source rows per strip
    for (let y = 0; y < PH; y += SH) {
      const v = y / PH - .5, ang = base + k * v * 3.1416, c = Math.cos(ang);
      const w = PW * PK * c, x0 = -PAX * PK * c;    // negative width mirrors the back of the pair
      ctx.drawImage(PAIR, 0, y, PW, SH + 1, x0, (y - PAY) * PK, w, SH * PK + 1);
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
