/* دریانامه service worker.
   Pages: the network first, the saved copy when there is no network or it takes over four
   seconds (ship wifi). A magazine must never show yesterday's news because it is quicker.
   Versioned files (?v=) and fonts never change under one address: cache first.
   Pages the reader saved for the ship live in dn-saved and survive every update. */
const SAVED = 'dn-saved';
const current = async () => (await caches.keys()).filter(k => k.startsWith('dn-') && k !== SAVED).pop();
self.addEventListener('install', e => e.waitUntil((async () => {
  const m = await fetch('/precache.json', { cache: 'no-store' }).then(r => r.json()).catch(() => null);
  if (m) { const c = await caches.open('dn-' + m.version); await Promise.allSettled(m.shell.map(u => c.add(u))); }
  self.skipWaiting();
})()));
self.addEventListener('activate', e => e.waitUntil((async () => {
  const m = await fetch('/precache.json', { cache: 'no-store' }).then(r => r.json()).catch(() => null);
  if (m) await Promise.all((await caches.keys()).filter(k => k.startsWith('dn-') && k !== SAVED && k !== 'dn-' + m.version).map(k => caches.delete(k)));
  self.clients.claim();
})()));
self.addEventListener('fetch', e => {
  const req = e.request; if (req.method !== 'GET') return;
  const url = new URL(req.url); if (url.origin !== location.origin || /\.(mp4|webm)$/.test(url.pathname)) return;
  const keep = async r => { if (r && r.ok) { const k = await current(); if (k) (await caches.open(k)).put(req, r.clone()); } return r; };
  const page = req.mode === 'navigate' || /\.(json|xml)$/.test(url.pathname);
  if (page) return e.respondWith((async () => {
    const old = () => caches.match(req, { ignoreSearch: true });
    const net = fetch(req).then(r => { const c = r.clone(); e.waitUntil(keep(c).catch(() => {})); return r; });
    const slow = new Promise(ok => setTimeout(async () => ok(await old()), 4000));
    try { return (await Promise.race([net, slow])) || await net; }
    catch (_) { return (await old()) || (req.mode === 'navigate' && await caches.match('/offline/')) || new Response('', { status: 503 }); }
  })());
  e.respondWith((async () => {
    const hit = await caches.match(req); if (hit) return hit;
    try { return await keep(await fetch(req)); } catch (_) { return (await caches.match(req, { ignoreSearch: true })) || new Response('', { status: 504 }); }
  })());
});
