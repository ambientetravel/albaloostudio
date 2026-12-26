/* AmbiMare — shared behaviour for every page. */

/* Media. Photos carry their own src and use the browser's lazy loading. Videos cost 1–5 MB
   each and hold a connection while they stream, which on shared hosting starves the photos,
   so a video gets its file only when it is needed: the hero at once, sticky-panel videos when
   they come near the screen, destination-card videos on first hover. data-media is a local path;
   media/index.json is only consulted for an old remote URL that is still somewhere in the pages. */
(function(){
  const mobile = window.matchMedia('(max-width: 700px)').matches;
  let index = null;
  const resolve = u => (!u || !/^https?:/.test(u)) ? Promise.resolve(u)
    : (index ? Promise.resolve(index) : fetch('media/index.json').then(r => r.ok ? r.json() : {}).catch(() => ({})).then(j => (index = j)))
        .then(i => i[u] || u);
  const load = v => {
    if (v.dataset.loaded) return Promise.resolve(v);
    v.dataset.loaded = '1';
    const u = (mobile && v.dataset.mediaMobile) ? v.dataset.mediaMobile : v.dataset.media;
    return Promise.all([resolve(u), resolve(v.dataset.poster)]).then(([src, poster]) => {
      if (poster && !v.poster) v.poster = poster;
      v.addEventListener('error', () => v.classList.add('missing'), {once:true});
      v.src = src;
      return v;
    });
  };
  document.querySelectorAll('img[data-media]').forEach(img => {
    const u = (mobile && img.dataset.mediaMobile) ? img.dataset.mediaMobile : img.dataset.media;
    resolve(u).then(src => { img.addEventListener('error', () => img.classList.add('missing'), {once:true}); img.src = src; });
  });
  const hero = document.querySelector('video.hero-video[data-media]');
  if (hero) load(hero).then(v => { v.addEventListener('canplay', () => v.classList.add('ready'), {once:true}); v.play().catch(()=>{}); });
  const near = new IntersectionObserver(es => es.forEach(e => {
    const v = e.target;
    if (e.isIntersecting) load(v).then(() => v.play().catch(()=>{})); else if (v.dataset.loaded) v.pause();
  }), {rootMargin:'200px'});
  document.querySelectorAll('video[data-media]:not(.hero-video):not(.region video)').forEach(v => near.observe(v));
  // destination cards: cover image when near, the film only when someone hovers
  const posters = new IntersectionObserver(es => es.forEach(e => {
    if (!e.isIntersecting) return;
    const v = e.target; posters.unobserve(v);
    resolve(v.dataset.poster).then(p => { if (p && !v.poster) v.poster = p; });
  }), {rootMargin:'300px'});
  document.querySelectorAll('.region video').forEach(v => {
    posters.observe(v);
    const card = v.closest('.region');
    card.addEventListener('mouseenter', () => load(v).then(() => v.play().catch(()=>{})));
    card.addEventListener('mouseleave', () => v.pause());
  });
})();

/* Nav: scrolled state, burger, close on tap. Same on every page. */
(function(){
  const nav = document.getElementById('nav'), burger = document.getElementById('burger');
  if (!nav || !burger) return;
  burger.addEventListener('click', () => burger.setAttribute('aria-expanded', nav.classList.toggle('open')));
  document.querySelectorAll('#menu a').forEach(a => a.addEventListener('click', () => { nav.classList.remove('open'); burger.setAttribute('aria-expanded', 'false'); }));
  const onScroll = () => nav.classList.toggle('scrolled', scrollY > 40); addEventListener('scroll', onScroll, {passive:true}); onScroll();
  const here = location.pathname.split('/').pop() || 'index.html';
  document.querySelectorAll('#menu a').forEach(a => { if ((a.getAttribute('href') || '').split('#')[0] === here) a.setAttribute('aria-current', 'page'); });
})();

/* Inner pages: soft reveal of rows and cards when GSAP is present; plain otherwise. */
(function(){
  if (document.body.dataset.page === 'home') return;
  const els = document.querySelectorAll('.post, .ship-row, .rlist li, .days li, .article, .region, .office, .hours > div');
  if (typeof gsap === 'undefined' || typeof ScrollTrigger === 'undefined' || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  gsap.registerPlugin(ScrollTrigger);
  els.forEach(el => gsap.fromTo(el, {opacity:0, y:14}, {opacity:1, y:0, duration:.7, ease:'power3.out', scrollTrigger:{trigger:el, start:'top 90%', once:true}}));
  const r = document.getElementById('route');
  if (r) gsap.to(r, {strokeDashoffset:0, ease:'none', scrollTrigger:{trigger:'.map', start:'top 85%', end:'center 55%', scrub:.5}});
})();

/* Contact page: arriving from a sailing page as contact.html#<sailing id>, name that
   sailing in the message so the planner knows what the question is about. */
(function(){
  if (document.body.dataset.page !== 'contact') return;
  var id = (location.hash || '').replace(/^#/, '');
  var box = document.querySelector('form.form textarea');
  if (!id || !box || box.value) return;
  fetch('data/journeys-index.json').then(function (r) { return r.ok ? r.json() : null; }).then(function (d) {
    var s = d && d.filter(function (x) { return x.id === id; })[0];
    if (!s || box.value) return;
    var dep = s.d ? ', departing ' + s.d : '';
    box.value = 'About: ' + s.t + ' (' + s.l + ', ' + s.s.join(' or ') + ', ' + s.n + ' nights' + dep + '). Ref ' + s.id + '.\n\n';
    box.focus();
  }).catch(function () {});
})();

/* Request forms: post to api/enquiry.php and say "thank you" only when the
   server confirms it stored the request. A failure is shown as a failure. */
(function(){
  document.querySelectorAll('form[data-enquiry]').forEach(function (form) {
    var note = form.querySelector('.note'), btn = form.querySelector('button[type=submit]');
    var idle = note ? note.textContent : '', label = btn ? btn.textContent : '';
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      if (!form.reportValidity()) return;
      var data = new FormData(form);
      data.append('page', location.pathname);
      if (document.body.dataset.page === 'contact') data.append('sailing', (location.hash || '').replace(/^#/, ''));
      btn.disabled = true; btn.textContent = 'Sending…';
      note.classList.remove('ok', 'err'); note.textContent = idle;
      fetch(form.getAttribute('action'), { method: 'POST', body: data, headers: { 'Accept': 'application/json' } })
        .then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { return { status: r.status, body: j }; }); })
        .then(function (res) {
          if (res.body && res.body.ok) {
            form.reset();
            note.classList.add('ok');
            note.textContent = 'Thank you. Your request has reached us, and a planner will reply within one working day.';
            btn.textContent = 'Sent';
            return;
          }
          var msg = res.status === 429 ? 'Too many requests from this connection. Please wait a few minutes and send it again.'
                  : res.status === 400 ? 'Please check your name and email address, then send it again.'
                  : 'Your request did not go through. Please try again in a moment.';
          throw { user: msg };
        })
        .catch(function (err) {
          note.classList.add('err');
          note.textContent = (err && err.user) || 'Your request did not go through. Please check your connection and try again.';
          btn.disabled = false; btn.textContent = label;
        });
    });
  });
})();

/* Departures are shown from today. The pages are built once a day and uploaded when they
   are, so the browser drops every date before the visitor's today: a fares row, a card or a
   guide row that has only past dates is hidden, the "next departure" moves to the next date
   still ahead, and past months leave the month menus. The build applies the same rule. */
window.C24Today = (function () {
  var d = new Date();
  return d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2);
})();
(function () {
  var today = window.C24Today, month = today.slice(0, 7);
  var MON = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  var day = function (iso) { var p = iso.split('-'); return (+p[2]) + ' ' + MON[+p[1] - 1] + ' ' + p[0]; };
  var ahead = function (list) { return (list || '').split(' ').filter(function (x) { return x && x >= today; }); };

  // Sailing pages: fares rows. If none is left, say so instead of an empty table.
  document.querySelectorAll('table.fares').forEach(function (t) {
    var rows = t.querySelectorAll('tbody tr[data-date]'), left = 0;
    rows.forEach(function (r) { if (r.dataset.date < today) r.hidden = true; else left++; });
    if (rows.length && !left) {
      var wrap = t.closest('.fares-wrap'), note = wrap && wrap.parentNode.querySelector('.fares-past');
      if (wrap) wrap.hidden = true;
      if (note) note.hidden = false;
    }
  });
  // Listing cards written into the HTML.
  document.querySelectorAll('.jcard2[data-dates]').forEach(function (c) {
    if (!c.dataset.dates) return;                       // dates on request: nothing to drop
    var d = ahead(c.dataset.dates);
    if (!d.length) { c.hidden = true; return; }
    c.dataset.date = d[0];
    var em = c.querySelector('.jc-when');
    if (em) em.textContent = 'Next departure ' + day(d[0]) + (d.length > 1 ? ' · ' + d.length + ' dates' : '');
  });
  // Guide tables.
  document.querySelectorAll('tr[data-dates]').forEach(function (r) {
    var d = ahead(r.dataset.dates);
    if (!d.length) { r.hidden = true; return; }
    var nd = r.querySelector('.next-date'), more = r.querySelector('.more-dates');
    if (nd) nd.textContent = day(d[0]);
    if (more) { if (d.length > 1) more.textContent = '+' + (d.length - 1) + ' more'; else more.remove(); }
  });
  // Month menus (journeys filter, home search): no month that is already over.
  document.querySelectorAll('select option').forEach(function (o) {
    if (/^\d{4}-\d{2}$/.test(o.value) && o.value < month) o.remove();
    else if (o.dataset.date && o.dataset.date < today) o.remove();     // departures in a sailing page's form
  });
})();

/* Fares in the visitor's own currency, and the shortlist. Both live on this device only
   (localStorage), nothing is sent anywhere, and the page works the same without them.
   Rates are our own file, data/fx.json, refreshed nightly from the European Central Bank. */
window.C24 = (function () {
  var CURS = ['EUR', 'USD', 'AED', 'SAR', 'QAR', 'BHD', 'OMR'];
  var ZONE = { 'Asia/Dubai': 'AED', 'Asia/Riyadh': 'SAR', 'Asia/Qatar': 'QAR', 'Asia/Bahrain': 'BHD', 'Asia/Muscat': 'OMR', 'Asia/Kuwait': 'USD' };
  var get = function (k) { try { return localStorage.getItem(k); } catch (e) { return null; } };
  var put = function (k, v) { try { localStorage.setItem(k, v); } catch (e) {} };
  var cur = get('c24.cur');
  if (CURS.indexOf(cur) < 0) { try { cur = ZONE[Intl.DateTimeFormat().resolvedOptions().timeZone] || 'EUR'; } catch (e) { cur = 'EUR'; } }
  var fx = null, asked = null;
  function rates() {
    return asked || (asked = fetch('data/fx.json').then(function (r) { return r.json(); }).then(function (j) {
      // A stale rate is worse than none: after ten days without a refresh only euros are shown.
      if ((Date.now() - Date.parse(j.date)) / 864e5 < 10) fx = j;
    }).catch(function () {}));
  }
  function paintMoney(root) {
    var draw = function () {
      (root || document).querySelectorAll('[data-eur]').forEach(function (el) {
        var was = el.nextElementSibling; if (was && was.classList.contains('fx')) was.remove();
        if (cur === 'EUR' || !fx || !fx.rates[cur]) return;
        var n = +el.dataset.eur * fx.rates[cur], s = document.createElement('span');
        s.className = 'fx'; s.title = 'Approximate, at the European Central Bank rate of ' + fx.date + '. You pay in euros.';
        s.textContent = '≈ ' + cur + ' ' + (n < 1000 ? Math.round(n) : Math.round(n / 10) * 10).toLocaleString('en-GB');
        el.after(s);
      });
    };
    if (cur === 'EUR' || fx) draw(); else rates().then(draw);
  }

  var saved = []; try { saved = JSON.parse(get('c24.saved') || '[]').filter(function (x) { return typeof x === 'string'; }); } catch (e) { saved = []; }
  function paintSaved(root) {
    (root || document).querySelectorAll('[data-save]').forEach(function (b) {
      var on = saved.indexOf(b.dataset.save) > -1; b.setAttribute('aria-pressed', on);
      var t = b.querySelector('span'); if (t) t.textContent = on ? 'Saved' : 'Save to shortlist';
    });
    document.querySelectorAll('.nav-saved').forEach(function (a) {
      a.querySelector('b').textContent = saved.length || ''; a.setAttribute('aria-label', 'Your shortlist, ' + saved.length + ' saved');
    });
  }
  function setSaved(list) { saved = list; put('c24.saved', JSON.stringify(saved)); paintSaved(); dispatchEvent(new Event('c24:saved')); }
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-save]');
    if (b) {
      var id = b.dataset.save, i = saved.indexOf(id);
      setSaved(i > -1 ? saved.filter(function (x) { return x !== id; }) : saved.concat(id)); return;
    }
    var sh = e.target.closest && e.target.closest('[data-share]');
    if (sh) {
      var url = location.href.split('#')[0], text = sh.dataset.share;
      if (navigator.share) navigator.share({ title: text, text: text, url: url }).catch(function () {});
      else open('https://wa.me/?text=' + encodeURIComponent(text + '\n' + url), '_blank', 'noopener');
    }
  });
  addEventListener('storage', function (e) { if (e.key === 'c24.saved') { try { saved = JSON.parse(e.newValue || '[]'); } catch (x) { saved = []; } paintSaved(); dispatchEvent(new Event('c24:saved')); } });

  // Nav: currency and shortlist. Added here because neither does anything without JavaScript.
  var bar = document.querySelector('.nav .wrap'), burger = document.getElementById('burger');
  if (bar && burger) {
    var t = document.createElement('div'); t.className = 'nav-tools';
    t.innerHTML = '<label><span class="sr">Show fares in</span><select class="cur">' + CURS.map(function (c) { return '<option' + (c === cur ? ' selected' : '') + '>' + c + '</option>'; }).join('') + '</select></label>' +
      '<a class="nav-saved" href="shortlist.html"><svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="M12 20.3 4.6 13a4.8 4.8 0 0 1 0-6.8 4.8 4.8 0 0 1 6.8 0l.6.6.6-.6a4.8 4.8 0 0 1 6.8 6.8z"/></svg><b></b></a>';
    bar.insertBefore(t, bar.querySelector('.btn') || burger);
    t.querySelector('select').addEventListener('change', function () { cur = this.value; put('c24.cur', cur); paintMoney(); dispatchEvent(new Event('c24:cur')); });
  }
  paintSaved(); paintMoney();

  // Sailing page on a phone: the fare and "Ask" stay in reach until the form itself is on screen.
  var sticky = document.getElementById('stickybar'), ask = document.getElementById('ask');
  if (sticky && ask && 'IntersectionObserver' in window) {
    var past = false, inForm = false, show = function () { sticky.classList.toggle('on', past && !inForm); };
    new IntersectionObserver(function (es) { past = !es[0].isIntersecting; show(); }).observe(document.querySelector('.page-hero'));
    new IntersectionObserver(function (es) { inForm = es[0].isIntersecting || es[0].boundingClientRect.top < 0; show(); }).observe(ask);
  }
  return { paintMoney: paintMoney, paintSaved: paintSaved, saved: function () { return saved.slice(); }, setSaved: setSaved };
})();
