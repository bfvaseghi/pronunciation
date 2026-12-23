// Keeps a copy of the app so it opens without a connection. The network copy always wins when there is one.
const CACHE = 'pron-v28';
const SHELL = ['./', 'icon-180.png?v=4', 'icon-192.png?v=4', 'icon-512.png?v=4', 'manifest.webmanifest?v=5', 'fonts/jost.woff2', 'fonts/newsreader.woff2', 'fonts/vazirmatn.woff2'];
self.addEventListener('install', (e) => { self.skipWaiting(); e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).catch(() => {})); });
self.addEventListener('activate', (e) => { e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', (e) => {
  const r = e.request;
  const url = new URL(r.url);
  if (r.method !== 'GET' || url.origin !== location.origin || /\/(packs|keys)\/|version\.json$/.test(url.pathname)) return;
  e.respondWith(fetch(r).then((resp) => { if (resp.status === 200) { const copy = resp.clone(); caches.open(CACHE).then((c) => c.put(r, copy)).catch(() => {}); } return resp; }).catch(() => caches.match(r, { ignoreSearch: true }).then((m) => m || (r.mode === 'navigate' ? caches.match('./') : Response.error()))));
});
