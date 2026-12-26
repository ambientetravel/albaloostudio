/* دریانامه — globe.js: an orthographic globe on a 2D canvas, from Natural Earth coastlines.
   const g = Globe(canvas, land); g.look({lon, lat, zoom, mark, glow}); g.draw(); */
(function () {
  const R = Math.PI / 180, clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  // Waters every reader of this magazine should find on any globe, at any zoom that has room for the name.
  const NAMES = [['خلیج فارس', 51.6, 27.1, 1.7], ['دریای خزر', 50.6, 41.6, 1.7], ['دریای عمان', 59.4, 24.4, 2.4], ['دریای سرخ', 38.2, 20.2, 2.2],
    ['اقیانوس هند', 76, -18, 0], ['اقیانوس اطلس', -32, 24, 0], ['اقیانوس آرام', -150, 6, 0], ['اقیانوس جنوبی', 62, -61, 0], ['اقیانوس منجمد شمالی', -160, 80, 0]];
  window.Globe = function (cv, land) {
    const c = cv.getContext('2d'); let W = 0, H = 0, dpr = 1, v = { lon: 40, lat: 25, zoom: 1, mark: '', mlon: 0, mlat: 0, glow: 0, cx: .5, cy: .5, r: .4 };
    const vec = a => { const n = a.length / 2, o = new Float32Array(n * 3); for (let i = 0; i < n; i++) { const lo = a[i * 2] / 10 * R, la = a[i * 2 + 1] / 10 * R, k = Math.cos(la); o[i * 3] = k * Math.sin(lo); o[i * 3 + 1] = Math.sin(la); o[i * 3 + 2] = k * Math.cos(lo); } return o; };
    const rings = land.rings.map(vec), dots = vec(land.dots), grat = [];
    for (let lo = -180; lo < 180; lo += 30) { const a = []; for (let la = -80; la <= 80; la += 4) a.push(lo * 10, la * 10); grat.push(vec(a)); }
    for (let la = -60; la <= 60; la += 30) { const a = []; for (let lo = -180; lo <= 180; lo += 4) a.push(lo * 10, la * 10); grat.push(vec(a)); }
    const size = () => { const r = cv.getBoundingClientRect(); dpr = Math.min(devicePixelRatio || 1, 2); W = r.width; H = r.height; cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); };
    const draw = () => {
      if (!W) size();
      const S = v.r * v.zoom, cx = v.cx, cy = v.cy, cl = Math.cos(v.lon * R), sl = Math.sin(v.lon * R), cp = Math.cos(v.lat * R), sp = Math.sin(v.lat * R);
      const X = (x, z) => x * cl - z * sl, Z0 = (x, z) => x * sl + z * cl;
      const pt = (x, y, z) => { const X1 = X(x, z), z1 = Z0(x, z); return [cx + S * X1, cy - S * (y * cp - z1 * sp), y * sp + z1 * cp]; };
      c.setTransform(dpr, 0, 0, dpr, 0, 0); c.clearRect(0, 0, W, H);
      // body: near-black water, lit from the upper left like the cabin
      const halo = c.createRadialGradient(cx, cy, S * .96, cx, cy, S * 1.22); halo.addColorStop(0, 'rgba(120,190,205,.20)'); halo.addColorStop(.25, 'rgba(90,150,170,.07)'); halo.addColorStop(1, 'rgba(90,150,170,0)');
      c.fillStyle = halo; c.beginPath(); c.arc(cx, cy, S * 1.22, 0, 7); c.fill();
      const g = c.createRadialGradient(cx - S * .38, cy - S * .46, S * .05, cx, cy, S * 1.02); g.addColorStop(0, '#12384a'); g.addColorStop(.42, '#0b2230'); g.addColorStop(.8, '#071520'); g.addColorStop(1, '#040c13');
      c.fillStyle = g; c.beginPath(); c.arc(cx, cy, S, 0, 7); c.fill();
      c.save(); c.beginPath(); c.arc(cx, cy, S, 0, 7); c.clip();
      const line = a => { let on = false; for (let i = 0; i < a.length; i += 3) { const p = pt(a[i], a[i + 1], a[i + 2]); if (p[2] > 0) { on ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1]); on = true; } else on = false; } };
      c.lineWidth = .6; c.strokeStyle = 'rgba(160,200,210,.10)'; c.beginPath(); grat.forEach(line); c.stroke();
      const ds = clamp(S / 330, .7, 1.9); 
      for (let b = 0; b < 3; b++) { // three brightness steps instead of 3,500 separate fills
        c.fillStyle = ['rgba(220,185,135,.20)', 'rgba(220,185,135,.36)', 'rgba(226,194,146,.56)'][b]; c.beginPath();
        for (let i = 0; i < dots.length; i += 3) { const p = pt(dots[i], dots[i + 1], dots[i + 2]); if (p[2] < .04) continue; if (Math.min(2, Math.floor(p[2] * 3)) !== b) continue; if (p[0] < -4 || p[0] > W + 4 || p[1] < -4 || p[1] > H + 4) continue; c.moveTo(p[0] + ds, p[1]); c.arc(p[0], p[1], ds, 0, 7); }
        c.fill(); }
      c.lineWidth = clamp(.7 + v.zoom * .12, .8, 1.4); c.strokeStyle = 'rgba(226,194,146,.62)'; c.lineJoin = 'round'; c.beginPath(); rings.forEach(r => { line(r); }); c.stroke();
      c.restore();
      c.lineWidth = 1; c.strokeStyle = 'rgba(190,220,225,.22)'; c.beginPath(); c.arc(cx, cy, S, 0, 7); c.stroke();
      // names
      const f = clamp(W / 90, 12, 16); c.textAlign = 'center'; c.direction = 'rtl'; c.textBaseline = 'middle';
      const at = (lo, la) => { const k = Math.cos(la * R); return pt(k * Math.sin(lo * R), Math.sin(la * R), k * Math.cos(lo * R)); };
      const m = v.mark ? at(v.mlon, v.mlat) : null;
      NAMES.forEach(([t, lo, la, z]) => { if (t === v.mark && v.glow > .3) return; if (v.zoom < z || (z === 0 && v.zoom > 2.6)) return; const p = at(lo, la); if (p[2] < .38) return; if (m && Math.hypot(p[0] - m[0], p[1] - m[1]) < f * 4) return;
        c.font = `400 ${z ? f * 1.12 : f}px Vazirmatn, sans-serif`; c.fillStyle = `rgba(176,214,222,${(clamp((p[2] - .38) * 3, 0, 1) * .8).toFixed(2)})`; c.fillText(t, p[0], p[1]); });
      if (m && m[2] > .05 && v.glow > .02) { const [x, y] = m, a = v.glow; c.globalAlpha = a;
        const gl = c.createRadialGradient(x, y, 0, x, y, 46); gl.addColorStop(0, 'rgba(255,205,135,.55)'); gl.addColorStop(1, 'rgba(255,205,135,0)'); c.fillStyle = gl; c.beginPath(); c.arc(x, y, 46, 0, 7); c.fill();
        c.fillStyle = '#ffe2b4'; c.beginPath(); c.arc(x, y, 3.6, 0, 7); c.fill(); c.strokeStyle = 'rgba(255,226,180,.8)'; c.beginPath(); c.arc(x, y, 10 + (1 - a) * 16, 0, 7); c.stroke();
        c.font = `500 ${f * 1.25}px Vazirmatn, sans-serif`; c.fillStyle = '#fff3df'; c.shadowColor = 'rgba(4,12,19,.95)'; c.shadowBlur = 8; c.fillText(v.mark, x, y + 28); c.shadowBlur = 0; c.globalAlpha = 1; }
    };
    return { size, draw, look(o) { Object.assign(v, o); }, get w() { return W; }, get h() { return H; } };
  };
})();
