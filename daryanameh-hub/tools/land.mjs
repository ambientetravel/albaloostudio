/* Coastlines for the globe: Natural Earth 1:50m land (public domain) → static/data/land.json.
   Run once; the output is committed.   node tools/land.mjs <path to node_modules with world-atlas and topojson-client> */
import { createRequire } from 'module'; import fs from 'fs';
const base = process.argv[2]; const req = createRequire(base + '/x.js');
const topo = JSON.parse(fs.readFileSync(base + '/world-atlas/land-50m.json')); const { feature } = req('topojson-client');
const f = feature(topo, topo.objects.land); const polys = f.features ? f.features.flatMap(x => x.geometry.type === 'Polygon' ? [x.geometry.coordinates] : x.geometry.coordinates) : f.geometry.coordinates;
const area = r => { let a = 0; for (let i = 0, j = r.length - 1; i < r.length; j = i++) a += (r[j][0] - r[i][0]) * (r[j][1] + r[i][1]); return Math.abs(a / 2) * Math.cos(r[0][1] * Math.PI / 180); };
const home = ([x, y]) => x > 30 && x < 66 && y > 10 && y < 48;   // home waters keep four times the detail
const dp = (p, e) => { if (p.length < 3) return p; let m = 0, k = 0; const [a, b] = [p[0], p[p.length - 1]], L = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1e-9;
  for (let i = 1; i < p.length - 1; i++) { const same = L < 1e-6, d = same ? Math.hypot(p[i][0] - a[0], p[i][1] - a[1]) : Math.abs((b[0] - a[0]) * (a[1] - p[i][1]) - (a[0] - p[i][0]) * (b[1] - a[1])) / L; const h = home(p[i]) ? d * 4 : d; if (h > m) { m = h; k = i; } }
  return m > e ? [...dp(p.slice(0, k + 1), e).slice(0, -1), ...dp(p.slice(k), e)] : [a, b]; };
const near = r => r.some(([x, y]) => x > 40 && x < 66 && y > 21 && y < 48);   // home waters keep finer detail
const rings = [];
for (const p of polys) for (const r of p) { const h = near(r) && area(r) < 60; if (area(r) < (near(r) ? .06 : 1.0)) continue;
  const s = dp(r, h ? .16 : .22); if (s.length > 3) rings.push(s.flatMap(([x, y]) => [Math.round(x * 10), Math.round(y * 10)])); }
// dots of land, equal-area spacing
const inside = (x, y) => { let n = 0; for (const p of polys) for (const r of p) for (let i = 0, j = r.length - 1; i < r.length; j = i++) if ((r[i][1] > y) !== (r[j][1] > y) && x < (r[j][0] - r[i][0]) * (y - r[i][1]) / (r[j][1] - r[i][1]) + r[i][0]) n++; return n % 2; };
const dots = []; for (let la = -84; la <= 84; la += 1.8) { const n = Math.round(200 * Math.cos(la * Math.PI / 180)); for (let i = 0; i < n; i++) { const lo = -180 + 360 * (i + .5) / n; if (inside(lo, la)) dots.push(Math.round(lo * 10), Math.round(la * 10)); } }
const fine = []; for (const p of polys) for (const r of p) { if (area(r) < .012) continue; const s = dp(r, .06); if (s.length > 3) fine.push(s.flatMap(([x, y]) => [Math.round(x * 100), Math.round(y * 100)])); }
fs.writeFileSync(new URL('./land-fine.json', import.meta.url), JSON.stringify(fine));   // hundredths of a degree; read by build.py only
fs.writeFileSync(new URL('../static/data/land.json', import.meta.url), JSON.stringify({ src: 'Natural Earth 1:50m, public domain', rings, dots }));
console.log(rings.length, 'rings', rings.reduce((a, r) => a + r.length / 2, 0), 'points', dots.length / 2, 'dots');
