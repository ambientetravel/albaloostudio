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
    const sync = () => { btns[0].disabled = tr.scrollLeft < 4; btns[1].disabled = tr.scrollLeft > tr.scrollWidth - tr.clientWidth - 4; };
    btns.forEach(b => b.addEventListener('click', () => tr.scrollBy({ left: step() * +b.dataset.dir, behavior: 'smooth' })));
    tr.addEventListener('scroll', sync, { passive: true }); addEventListener('resize', sync); sync();
    let down = false, sx = 0, sl0 = 0, moved = false;
    tr.addEventListener('pointerdown', e => { if (e.pointerType !== 'mouse') return; down = true; moved = false; sx = e.clientX; sl0 = tr.scrollLeft; });
    addEventListener('pointermove', e => { if (!down) return; const dx = e.clientX - sx; if (Math.abs(dx) > 4) { moved = true; tr.classList.add('drag'); } tr.scrollLeft = sl0 - dx; });
    addEventListener('pointerup', () => { if (!down) return; down = false; tr.classList.remove('drag'); });
    tr.addEventListener('click', e => { if (moved) { e.preventDefault(); e.stopPropagation(); moved = false; } }, true);
  });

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
      mk('text', { y: 4 }, g).textContent = i + 1;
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
    { p: 0.00, x: 0, y: 0, z: 2.0 },
    { p: 0.06, x: 0, y: 0, z: 2.0 },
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
    cy = wide ? H * 0.5 : H * 0.34;
  };

  const progress = () => {
    const r = flight.getBoundingClientRect();
    return clamp(-r.top / (flight.offsetHeight - innerHeight));
  };

  const ring = (R, t, ticks, lw) => {
    ctx.save(); ctx.rotate(t * 0.004);
    ctx.strokeStyle = 'rgba(212,165,116,.2)'; ctx.lineWidth = lw;
    ctx.beginPath(); ctx.arc(0, 0, R, 0, 7); ctx.stroke();
    if (ticks) {
      ctx.strokeStyle = 'rgba(212,165,116,.34)'; ctx.beginPath();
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

  const cherry = (t, z) => {
    const r = SUN, px = 1 / (z * S);
    let g = ctx.createRadialGradient(0, 0, r * 0.7, 0, 0, r * 2.8);
    g.addColorStop(0, 'rgba(193,24,59,.34)'); g.addColorStop(1, 'rgba(193,24,59,0)');
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(0, 0, r * 2.8, 0, 7); ctx.fill();
    const pulse = 1 + Math.sin(t * 1.3) * 0.012;
    ctx.save(); ctx.scale(pulse, pulse);
    g = ctx.createRadialGradient(-r * .36, -r * .42, r * .08, 0, 0, r * 1.06);
    g.addColorStop(0, '#ff7b93'); g.addColorStop(.34, '#d11f47'); g.addColorStop(.74, '#8e0f2a'); g.addColorStop(1, '#3a0612');
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(0, 0, r, 0, 7); ctx.fill();
    star(r * .84, 3, t * 0.05, 1.4 * px * 1.6, 'rgba(255,214,160,.55)');
    star(r * .5, 3, -t * 0.07, 1.2 * px * 1.6, 'rgba(255,214,160,.4)');
    ctx.strokeStyle = 'rgba(255,170,190,.4)'; ctx.lineWidth = 2 * px; ctx.beginPath(); ctx.arc(0, 0, r - px, 0, 7); ctx.stroke();
    ctx.fillStyle = 'rgba(255,255,255,.26)'; ctx.beginPath(); ctx.ellipse(-r * .4, -r * .46, r * .22, r * .11, -.62, 0, 7); ctx.fill();
    ctx.lineCap = 'round'; ctx.strokeStyle = '#c8a064'; ctx.lineWidth = 9; ctx.beginPath();
    ctx.moveTo(0, -r * .95); ctx.quadraticCurveTo(r * .08, -r * 1.5, r * .55, -r * 1.78); ctx.stroke();
    ctx.fillStyle = '#6f8a45'; ctx.beginPath();
    ctx.moveTo(r * .3, -r * 1.46); ctx.quadraticCurveTo(r * .8, -r * 1.86, r * 1.12, -r * 1.42);
    ctx.quadraticCurveTo(r * .66, -r * 1.14, r * .3, -r * 1.46); ctx.fill();
    ctx.restore();
  };

  const orb = (o, focus, t, z) => {
    const px = 1 / (z * S);
    let g = ctx.createRadialGradient(o.x, o.y, RO * .8, o.x, o.y, RO * 2.1);
    g.addColorStop(0, o.col + (focus > .5 ? '66' : '33')); g.addColorStop(1, o.col + '00');
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(o.x, o.y, RO * 2.1, 0, 7); ctx.fill();
    ctx.save(); ctx.beginPath(); ctx.arc(o.x, o.y, RO, 0, 7); ctx.clip();
    const im = o.img, ok = im && (im.nodeName === 'CANVAS' || (im.complete && im.naturalWidth));
    if (ok) ctx.drawImage(im, o.x - RO, o.y - RO, RO * 2, RO * 2);
    else { ctx.fillStyle = o.col + '55'; ctx.fillRect(o.x - RO, o.y - RO, RO * 2, RO * 2); }
    g = ctx.createRadialGradient(o.x, o.y, RO * .62, o.x, o.y, RO);
    g.addColorStop(0, 'rgba(8,8,12,0)'); g.addColorStop(1, 'rgba(8,8,12,.55)');
    ctx.fillStyle = g; ctx.fillRect(o.x - RO, o.y - RO, RO * 2, RO * 2);
    ctx.restore();
    ctx.strokeStyle = 'rgba(250,250,250,.9)'; ctx.lineWidth = 2.2 * px; ctx.beginPath(); ctx.arc(o.x, o.y, RO + 2 * px, 0, 7); ctx.stroke();
    ctx.save(); ctx.translate(o.x, o.y); ctx.rotate(t * 0.05 * (o.x > 0 ? 1 : -1));
    ctx.setLineDash([2 * px * 3, 9 * px * 3]); ctx.strokeStyle = o.col; ctx.lineWidth = 2 * px; ctx.globalAlpha = .55 + .4 * focus;
    ctx.beginPath(); ctx.arc(0, 0, RO + 22, 0, 7); ctx.stroke(); ctx.restore();
  };

  const frame = (t, p) => {
    const cam = camAt(p), z = cam.z, k = z * S;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);

    // stars (screen space, shifted a little by the camera)
    for (const s of stars) {
      const x = ((s.x * W - cam.x * k * s.par) % W + W) % W, y = ((s.y * H - cam.y * k * s.par) % H + H) % H;
      ctx.globalAlpha = s.a * (.7 + .3 * Math.sin(t * .8 + s.ph));
      ctx.fillStyle = '#f6e7d3'; ctx.fillRect(x, y, s.r, s.r);
    }
    ctx.globalAlpha = 1;

    ctx.setTransform(dpr * k, 0, 0, dpr * k, dpr * (cx - cam.x * k), dpr * (cy - cam.y * k));
    const px = 1 / k;
    ring(ORBIT, t, 144, 1.2 * px * 1.4);
    ring(ORBIT * 0.55, -t, 0, px * 1.4);
    ring(ORBIT * 1.5, t * .6, 96, px * 1.4);

    // the constellation: two triangles join the six worlds
    ctx.strokeStyle = 'rgba(212,165,116,.22)'; ctx.lineWidth = 1.4 * px; ctx.setLineDash([6 * px * 2, 8 * px * 2]); ctx.lineDashOffset = -t * 6 * px * 2;
    ctx.beginPath();
    [[0, 2, 4, 0], [1, 3, 5, 1]].forEach(t => t.forEach((k, i) => { const o = ORBS[k]; i ? ctx.lineTo(o.x, o.y) : ctx.moveTo(o.x, o.y); }));
    ctx.stroke(); ctx.setLineDash([]);

    cherry(t, z);
    ORBS.forEach(o => {
      const focus = 1 - clamp(Math.hypot(cam.x - o.x, cam.y - o.y) / (ORBIT * 0.45));
      orb(o, smooth(focus), t, z);
    });

    // labels (screen space)
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.textAlign = 'center';
    ORBS.forEach(o => {
      const focus = 1 - clamp(Math.hypot(cam.x - o.x, cam.y - o.y) / (ORBIT * 0.3));
      if (focus < .15) return;
      const sx = cx + (o.x - cam.x) * k, sy = cy + (o.y - cam.y) * k + (RO + 52) * k;
      ctx.globalAlpha = smooth(focus); ctx.fillStyle = '#fafafa';
      ctx.font = '600 12px Inter, sans-serif'; if ('letterSpacing' in ctx) ctx.letterSpacing = '3px';
      ctx.fillText(o.label.toUpperCase(), sx, sy);
    });
    if ('letterSpacing' in ctx) ctx.letterSpacing = '0px';
    ctx.globalAlpha = 1;

    // embers drift up
    for (const e of embers) {
      const y = ((e.y * H - t * e.v) % H + H) % H, x = ((e.x * W - cam.x * k * e.par * .1) % W + W) % W;
      ctx.fillStyle = `rgba(${e.c},${.18 + .3 * e.par})`; ctx.beginPath(); ctx.arc(x, y, e.r, 0, 7); ctx.fill();
    }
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
