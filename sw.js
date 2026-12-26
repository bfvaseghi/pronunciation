// Keeps a copy of the app so it opens without a connection, or on one that has all but stopped (the Metro). The page itself comes from
// the network when that answers within SOON, and otherwise the kept copy opens and the new one is kept for the next time.
// Fonts and icons only change together with CACHE, so the kept ones are used at once.
const CACHE = 'pron-v29', SOON = 1800;
const SHELL = ['./', 'icon-180.png?v=4', 'icon-192.png?v=4', 'icon-512.png?v=4', 'manifest.webmanifest?v=5', 'fonts/jost.woff2', 'fonts/newsreader.woff2', 'fonts/vazirmatn.woff2'];
self.addEventListener('install', (e) => { self.skipWaiting(); e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).catch(() => {})); });
self.addEventListener('activate', (e) => { e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', (e) => {
  const r = e.request;
  const url = new URL(r.url);
  if (r.method !== 'GET' || url.origin !== location.origin || /\/(packs|keys)\/|version\.json$/.test(url.pathname)) return;
  const kept = () => caches.match(r, { ignoreSearch: true });
  const fresh = () => fetch(r).then((resp) => {
    if (resp.status !== 200) return resp;
    const copy = resp.clone(), saved = caches.open(CACHE).then((c) => c.put(r, copy)).catch(() => {});
    e.waitUntil(saved);
    return r.mode === 'navigate' ? saved.then(() => resp) : resp;   // the page has answered once all of it is here
  });
  if (/\/fonts\/|\/icon-/.test(url.pathname)) { e.respondWith(kept().then((m) => m || fresh())); return; }
  const net = fresh();
  e.waitUntil(net.catch(() => {}));
  e.respondWith(new Promise((done, fail) => {
    const t = setTimeout(() => { kept().then((m) => { if (m) done(m); }, () => {}); }, SOON);
    net.then((resp) => { clearTimeout(t); done(resp); }, (err) => {   // no connection: this page if it was ever kept, or else the app
      clearTimeout(t); kept().then((m) => m || (r.mode === 'navigate' ? caches.match('./') : undefined)).then((m) => { if (m) done(m); else fail(err); }, () => fail(err));
    });
  }));
});
