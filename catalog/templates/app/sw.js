// Service Worker（/sw.js として配信）
// アプリ画面のCSS・JS・アイコンだけをキャッシュする。管理画面のファイルには触らない。
const CACHE = 'kawaii-app-v1';
const SHELL = [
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
  if (url.origin !== location.origin || !url.pathname.startsWith('/static/app/')) return;

  // 最新を取りに行き、圏外のときだけキャッシュを使う（更新がすぐ反映される）
  e.respondWith(
    fetch(req)
      .then((res) => {
        const copy = res.clone();
        caches.open(CACHE).then((c) => c.put(req, copy));
        return res;
      })
      .catch(() => caches.match(req))
  );
});
