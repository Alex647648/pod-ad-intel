/* pod-ad-intel service worker: media cache-first (immutable), data/page stale-while-revalidate */
const VER = '2026-12-21-6d295b36';
const C_MEDIA = 'pai-media-v1', C_PAGE = 'pai-page-' + VER;
self.addEventListener('install', (e) => { self.skipWaiting(); });
self.addEventListener('activate', (e) => { e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k.startsWith('pai-page-') && k !== C_PAGE).map((k) => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', (e) => {
  const req = e.request; if (req.method !== 'GET') return;
  const url = new URL(req.url);
  const same = url.origin === location.origin;
  const isMedia = same && /\/media\/[^/]+\.(webp|mp4|jpg|png)$/.test(url.pathname);
  const isExtVideo = /^https:\/\/(files\.adscan\.ai|thumbnail2\.admanage\.ai)\//.test(req.url);
  if (isMedia) {
    // same-origin immutable media: cache first, keep forever (names carry content ids)
    e.respondWith(caches.open(C_MEDIA).then(async (c) => { const hit = await c.match(req); if (hit) return hit; const res = await fetch(req); if (res.ok && res.status === 200) c.put(req, res.clone()); return res; }));
    return;
  }
  if (isExtVideo) {
    // external videos use Range requests; let the browser's HTTP cache handle them (server sends immutable, 1 year)
    return;
  }
  if (same && (url.pathname.endsWith('/') || /\/(index\.html|data\.json|sw\.js)$/.test(url.pathname))) {
    e.respondWith(caches.open(C_PAGE).then(async (c) => {
      const hit = await c.match(req);
      const net = fetch(req).then((res) => { if (res.ok) c.put(req, res.clone()); return res; }).catch(() => hit);
      if (hit) { e.waitUntil(net); return hit; }
      return net;
    }));
  }
});
