/* Shortlist page: the saved sailings side by side. The list is on this device; a link that
   someone sends carries the sailing ids after the # and is shown without being saved. */
(function () {
  var table = document.getElementById('sl');
  if (!table) return;
  var $ = function (id) { return document.getElementById(id); };
  var names = {}; try { names = JSON.parse($('c24-countries').textContent); } catch (e) {}
  var MON = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  var VISA = { o: 'Schengen ports only', s: 'Schengen rules, plus the other countries', u: 'US visa or ESTA, plus the other countries', su: 'Schengen and US rules, plus the other countries',
               n: 'No Schengen or US port; each country has its own rules', v: 'Visa-free on arrival', '?': 'Ask us' };
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]; }); };
  var euro = function (n) { return '€' + Number(n).toLocaleString('en-GB'); };
  var day = function (iso) { var p = iso.split('-'); return (+p[2]) + ' ' + MON[+p[1] - 1] + ' ' + p[0]; };
  var sent = (location.hash || '').slice(1).split(',').filter(function (x) { return /^[A-Za-z0-9-]{3,40}$/.test(x) && x !== 'ask'; });
  var index = null, notesWas = '';

  function row(label, list, fn) { return '<tr><th scope="row">' + label + '</th>' + list.map(function (r) { return '<td>' + fn(r) + '</td>'; }).join('') + '</tr>'; }
  function render() {
    var ids = sent.length ? sent : C24.saved();
    var list = ids.map(function (id) { return index[id]; }).filter(Boolean);
    var gone = ids.length - list.length;
    $('sl-empty').hidden = list.length > 0; $('sl-acts').hidden = $('ask').hidden = !list.length; $('sl-shared').hidden = !sent.length;
    $('sl-clear').hidden = !!sent.length;
    if (!list.length) { table.innerHTML = ''; return; }
    table.innerHTML = '<thead><tr><td></td>' + list.map(function (r) {
        return '<th scope="col">' + (r.i ? '<img src="' + esc(r.i) + '" alt="">' : '') + '<a href="' + esc(r.u) + '">' + esc(r.t) + '</a>' +
          '<button class="save wide" type="button" data-save="' + esc(r.id) + '"><span></span></button></th>'; }).join('') + '</tr></thead><tbody>' +
      row('Fare from', list, function (r) { return r.p ? '<b class="eur" data-eur="' + r.p + '">' + euro(r.p) + '</b>' : 'On request'; }) +
      row('Per night', list, function (r) { var n = Math.round(r.p / r.n); return r.p ? '<span class="eur" data-eur="' + n + '">' + euro(n) + '</span>' : ''; }) +
      row('Nights', list, function (r) { return r.n; }) +
      row('Departures', list, function (r) { var a = r.ds.filter(function (d) { return d >= C24Today; }); return !r.ds.length ? 'On request' : !a.length ? 'All have sailed' : a.slice(0, 4).map(day).join('<br>') + (a.length > 4 ? '<br>+' + (a.length - 4) + ' more' : ''); }) +
      row('Line and ship', list, function (r) { return esc(r.l) + '<br>' + esc(r.s.join(' or ')); }) +
      row('Visa', list, function (r) { return '<a href="' + esc(r.u) + '#visa">' + VISA[r.v] + '</a>'; }) +
      row('Countries', list, function (r) { return esc(r.c.map(function (c) { return names[c]; }).join(', ')); }) +
      row('Ports in order', list, function (r) { return esc(r.r.join(' · ')); }) + '</tbody>';
    C24.paintMoney(table); C24.paintSaved(table);
    var link = location.origin + location.pathname + '#' + list.map(function (r) { return r.id; }).join(',');
    $('sl-wa').href = 'https://wa.me/?text=' + encodeURIComponent('Cruises to look at:\n' + list.map(function (r) { return '• ' + r.t + ', ' + r.n + ' nights, ' + r.l + (r.p ? ', from ' + euro(r.p) : ''); }).join('\n') + '\n' + link);
    $('sl-copy').onclick = function () { var b = this; navigator.clipboard.writeText(link).then(function () { b.textContent = 'Link copied'; setTimeout(function () { b.textContent = 'Copy link'; }, 2200); }, function () { prompt('Copy this link', link); }); };
    var box = $('sl-notes'), text = 'Please check these for me:\n' + list.map(function (r) { return '- ' + r.t + ' (' + r.l + ', ' + r.s.join(' or ') + ', ' + r.n + ' nights' + (r.d ? ', ' + r.d : '') + '), ref ' + r.id; }).join('\n') + '\n\n';
    if (box && (!box.value || box.value === notesWas)) { box.value = notesWas = text; }
    var g = document.getElementById('sl-gone'); if (g) g.remove();
    if (gone > 0) { g = document.createElement('p'); g.id = 'sl-gone'; g.className = 'fine'; g.textContent = gone + (gone === 1 ? ' saved sailing is' : ' saved sailings are') + ' no longer on sale, so not shown.'; table.parentNode.after(g); }
  }
  $('sl-clear').addEventListener('click', function () { C24.setSaved([]); });
  addEventListener('c24:saved', function () { if (index) render(); });
  fetch('data/journeys-index.json').then(function (r) { return r.json(); }).then(function (d) {
    index = {}; d.forEach(function (r) { index[r.id] = r; }); render();
  }).catch(function () { $('sl-empty').firstElementChild.textContent = 'The list could not be loaded. Please reload the page.'; });
})();
