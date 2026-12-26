/* Cruise24 journeys: search, filter, sort and page through every sailing on journeys.html.
   The first cards are plain HTML (crawlers, no-JS). With JS, the full list comes from
   data/journeys-index.json and is shown 24 at a time. The choices travel in the hash,
   "<area>.<month>[.<line>][.v-<visa>][.t-<river|sea>][.b-<max fare>][.n-<nights>][.s-<sort>][.q-<text>]"
   (e.g. #greece.2027-05, #all.any.silversea, #all.any.any.v-n), so a filtered list can be sent on. */
(function () {
  var grid = document.getElementById('jgrid');
  if (!grid) return;
  var PAGE = 24, shown = PAGE, all = null, list = [];
  var $ = function (id) { return document.getElementById(id); };
  var f = { area: $('f-area'), month: $('f-month'), line: $('f-line'), nights: $('f-nights'), sort: $('f-sort'),
            visa: $('f-visa'), kind: $('f-kind'), budget: $('f-budget'), q: $('f-q') };
  var TOK = { v: 'visa', t: 'kind', b: 'budget', n: 'nights', s: 'sort' };
  var names = {}; try { names = JSON.parse($('c24-countries').textContent); } catch (e) {}
  var fold = function (t) { return String(t || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/ı/g, 'i'); };
  var NOTE = {
    o: 'Every port on these routes is in the Schengen area. Tell us which visa you hold and we check what it has to allow.',
    n: 'No port on these routes is in the Schengen area. Each country on the route still has its own entry rules: they are on the sailing page.',
    x: 'No Schengen and no US port. Each country on the route still has its own entry rules: they are on the sailing page.',
    u: 'At least one US port: a US visa, or an ESTA if your passport is in the Visa Waiver Program.'
  };
  var count = document.getElementById('fcount'), empty = document.getElementById('fempty'), more = document.getElementById('fmore');
  var MON = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]; }); }
  function euro(n) { return '€' + Number(n).toLocaleString('en-GB'); }
  function day(iso) { var p = iso.split('-'); return (+p[2]) + ' ' + MON[+p[1] - 1] + ' ' + p[0]; }
  var CHIP = { o: 'Schengen ports only', s: 'Schengen rules', u: 'US visa or ESTA', su: 'Schengen and US rules', n: 'No Schengen port', v: 'Visa-free on arrival' };
  var HEART = (document.querySelector('.save svg') || {}).outerHTML || '';
  function card(r) {
    var when = r.d ? 'Next departure ' + day(r.d) : 'Departure dates on request';
    var moreDates = r.dc > 1 ? ' · ' + r.dc + ' dates' : '';
    var price = r.p ? '<span class="jc-price">from <b class="eur" data-eur="' + r.p + '">' + euro(r.p) + '</b><em>per person</em></span>'
                    : '<span class="jc-price"><b style="font-size:1rem">Fare on request</b></span>';
    return '<article class="jcard2"><a class="jc-link" href="' + esc(r.u) + '">' +
      (r.i ? '<img src="' + esc(r.i) + '" alt="" loading="lazy">' : '<div class="noimg"></div>') +
      '<div class="jc-body"><small>' + esc(r.l) + ' · ' + esc(r.s.join(' or ')) + '</small><h3>' + esc(r.t) + '</h3>' +
      '<p class="jc-route">' + esc(r.r.join(' · ')) + '</p><div class="jc-chips">' +
      (CHIP[r.v] ? '<span class="chip v-' + r.v + '">' + CHIP[r.v] + '</span>' : '') + '</div>' +
      '<div class="jc-foot"><span>' + r.n + ' nights<br><em>' + esc(when) + moreDates + '</em></span>' + price + '</div></div></a>' +
      '<button class="save" type="button" data-save="' + esc(r.id) + '" aria-pressed="false" aria-label="Save ' + esc(r.t) + ' to your shortlist">' + HEART + '</button></article>';
  }
  function readHash() {
    var t = (location.hash || '').replace(/^#/, '').split('.');
    var has = function (sel, v) { return [].some.call(sel.options, function (o) { return o.value === v; }); };
    var set = function (k, v) { f[k].value = v && has(f[k], v) ? v : k === 'sort' ? 'focus' : ''; };
    // Every part of the hash sets its filter, and a missing, "all" or "any" part clears it: an
    // in-page hash change (back/forward, a second link) must not keep the previous area or line.
    var got = {}, plain = [];
    t.forEach(function (p, i) { var m = i > 1 && /^([vtbnsq])-(.+)$/.exec(p); if (m) got[m[1]] = m[2]; else plain.push(p); });
    set('area', plain[0]); set('month', plain[1]); set('line', plain[2]);
    Object.keys(TOK).forEach(function (k) { set(TOK[k], got[k]); });
    try { f.q.value = got.q ? decodeURIComponent(got.q) : ''; } catch (e) { f.q.value = ''; }
    if (f.kind.value || f.budget.value || f.nights.value || f.line.value) openAdv(true);
  }
  function writeHash() {
    var tail = Object.keys(TOK).filter(function (k) { var v = f[TOK[k]].value; return v && v !== 'focus'; })
      .map(function (k) { return '.' + k + '-' + f[TOK[k]].value; }).join('') +
      (f.q.value.trim() ? '.q-' + encodeURIComponent(f.q.value.trim()).replace(/\./g, '%2E') : '');
    var tok = (f.area.value || 'all') + '.' + (f.month.value || 'any') + (f.line.value || tail ? '.' + (f.line.value || 'any') : '') + tail;
    var want = tok === 'all.any' ? '' : '#' + tok;
    if (location.hash !== want) { try { history.replaceState(null, '', location.pathname + location.search + want); } catch (e) {} }
  }
  function filter() {
    var a = f.area.value, mo = f.month.value, ln = f.line.value, nr = f.nights.value, lo = 0, hi = 999;
    var vi = f.visa.value, kd = f.kind.value, max = +f.budget.value || 0;
    var words = fold(f.q.value).split(/[\s,]+/).filter(Boolean);
    if (nr) { lo = +nr.split('-')[0]; hi = +nr.split('-')[1]; }
    list = all.filter(function (r) {
      return (!a || r.a.indexOf(a) > -1) &&
             (!mo || (mo === 'request' ? !r.m.length : r.m.indexOf(mo) > -1)) &&
             (!ln || r.k === ln) && r.n >= lo && r.n <= hi &&
             (!vi || (vi === 'o' ? r.v === 'o' : vi === 'n' ? /^[nuv]$/.test(r.v) : vi === 'x' ? /^[nv]$/.test(r.v) : r.v.indexOf('u') > -1)) &&
             (!kd || (kd === 'river') === (r.o === 'r')) && (!max || (r.p && r.p <= max)) &&
             words.every(function (w) { return r.x.indexOf(w) > -1; });
    });
    var key = f.sort.value, D = function (r) { return r.d || '9999'; }, P = function (r) { return r.p || 1e9; };
    list.sort(function (x, y) {
      if (key === 'price') return P(x) - P(y);
      if (key === 'night') return P(x) / x.n - P(y) / y.n;
      if (key === 'date') return D(x) < D(y) ? -1 : D(x) > D(y) ? 1 : P(x) - P(y);
      return ((y.f || 0) - (x.f || 0)) || (D(x) < D(y) ? -1 : D(x) > D(y) ? 1 : P(x) - P(y));
    });
  }
  function render() {
    grid.innerHTML = list.slice(0, shown).map(card).join('');
    count.textContent = list.length + (list.length === 1 ? ' sailing' : ' sailings') + (list.length > shown ? ', showing ' + shown : '');
    empty.hidden = list.length > 0;
    more.hidden = list.length <= shown;
    $('fclear').hidden = !/^#/.test(location.hash) || location.hash === '#';
    $('fvisa').hidden = !f.visa.value; $('fvisa').textContent = NOTE[f.visa.value] || '';
    if (window.C24) { C24.paintMoney(grid); C24.paintSaved(grid); }
  }
  function apply() { if (!all) return; shown = PAGE; filter(); writeHash(); render(); }
  more.addEventListener('click', function () { shown += PAGE; render(); });
  function openAdv(on) { $('filters').classList.toggle('open', on); $('f-adv').setAttribute('aria-expanded', on); $('f-adv').textContent = on ? 'Fewer filters' : 'More filters'; }
  $('f-adv').addEventListener('click', function () { openAdv(!$('filters').classList.contains('open')); });
  $('fclear').addEventListener('click', function () { Object.keys(f).forEach(function (k) { f[k].value = k === 'sort' ? 'focus' : ''; }); apply(); });
  // The text box is left out: its 'change' fires as it loses focus and would redraw the list under a click.
  Object.keys(f).forEach(function (k) { if (k !== 'q') f[k].addEventListener('change', apply); });
  var typing; f.q.addEventListener('input', function () { clearTimeout(typing); typing = setTimeout(apply, 180); });
  addEventListener('hashchange', function () { readHash(); apply(); });
  readHash();
  more.hidden = true;
  // Departures from today (site.js): drop dates that have passed since the build, move the
  // next departure on, and leave out a sailing whose every date is behind us.
  function fresh(d) {
    var today = window.C24Today || '', month = today.slice(0, 7);
    return d.filter(function (r) {
      if (!r.ds || !r.ds.length) return true;          // dates on request
      var ds = r.ds.filter(function (x) { return x >= today; });
      if (!ds.length) return false;
      r.d = ds[0]; r.dc = ds.length;
      r.m = r.m.filter(function (m) { return m >= month; });
      return true;
    });
  }
  fetch(grid.dataset.index).then(function (r) { return r.json(); }).then(function (d) {
    all = fresh(d);
    all.forEach(function (r) { r.x = fold([r.t, r.l, r.s.join(' '), r.r.join(' '), r.g, r.c.map(function (c) { return names[c]; }).join(' ')].join(' ')); });
    apply();
  })
    .catch(function () { more.hidden = true; count.textContent = 'Showing the first sailings. Reload to see them all.'; });
})();
