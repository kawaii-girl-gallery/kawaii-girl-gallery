// Service Worker（/sw.js として配信）
const CACHE = 'korekawaii-v1';
const SHELL = [
  '/app/',
  '/static/app/app.css',
  '/static/app/app.js',
  '/static/app/icons/icon-192.png',
];

self.addEventListener('install', (e) => {
  e.waitUntil(
    caches.open(CACHE)
      .then((c) => Promise.allSettled(SHELL.map((u) => c.add(u))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);

  // CSS・JS・アイコンはキャッシュ優先（表示が速くなる）
  if (url.origin === location.origin && url.pathname.startsWith('/static/')) {
    e.respondWith(
      caches.match(req).then((hit) => hit || fetch(req).then((res) => {
        const copy = res.clone();
        caches.open(CACHE).then((c) => c.put(req, copy));
        return res;
      }))
    );
    return;
  }

  // ページは常に最新を取りに行き、圏外のときだけキャッシュを表示
  if (req.mode === 'navigate') {
    e.respondWith(fetch(req).catch(() => caches.match('/app/')));
  }
});
