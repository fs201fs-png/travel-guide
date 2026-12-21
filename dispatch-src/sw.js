const C = 'dispatch-shell-v2';
const SHELL = ['/', '/manifest.webmanifest', '/icon-192.png', '/icon-512.png'];

self.addEventListener('install', function (e) {
  e.waitUntil(
    caches.open(C)
      .then(function (c) { return c.addAll(SHELL); })
      .catch(function () {})
      .then(function () { return self.skipWaiting(); })
  );
});

self.addEventListener('activate', function (e) {
  e.waitUntil((async function () {
    const keys = await caches.keys();
    await Promise.all(keys.filter(function (k) { return k !== C; }).map(function (k) { return caches.delete(k); }));
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', function (e) {
  const req = e.request;
  if (req.method !== 'GET') return;
  let u;
  try { u = new URL(req.url); } catch (err) { return; }
  if (u.origin !== self.location.origin) return;
  if (u.pathname.indexOf('/api/') === 0) return;   /* 상태 조회는 항상 네트워크 */

  e.respondWith((async function () {
    const cache = await caches.open(C);
    const isDoc = req.mode === 'navigate' || (req.headers.get('accept') || '').indexOf('text/html') >= 0;
    if (isDoc) {
      try {
        const r = await fetch(req);
        if (r && r.ok) cache.put('/', r.clone());
        return r;
      } catch (err) {
        const s = await cache.match('/');
        if (s) return s;
        throw err;
      }
    }
    const hit = await cache.match(req);
    if (hit) {
      fetch(req).then(function (r) { if (r && r.ok) cache.put(req, r.clone()); }).catch(function () {});
      return hit;
    }
    try {
      const r = await fetch(req);
      if (r && r.ok) cache.put(req, r.clone());
      return r;
    } catch (err) {
      const s = await cache.match('/');
      if (s) return s;
      throw err;
    }
  })());
});

/* ================= 앱 알림 (Web Push) =================
 *  배차표 알림을 받으면 그대로 띄우고, 누르면 배차표 화면으로 연다.
 *  서버(Worker)가 보내는 본문: { title, body, url, tag, urgency }
 *  알림 tag 는 항상 'dispatch' 하나(2026-12-21) — 새 알림이 이전 배차 알림을 덮어써 알림창에 최신 1개만 남는다.
 */
self.addEventListener('push', function (e) {
  var d = {};
  try {
    d = e.data ? e.data.json() : {};
  } catch (err) {
    try { d = { body: e.data ? e.data.text() : '' }; } catch (e2) { d = {}; }
  }
  if (!d || typeof d !== 'object') d = {};
  var title = d.title || '📋 배차표';
  var opts = {
    body: d.body || '눌러서 배차표를 확인하세요.',
    icon: '/icon-192.png',
    badge: '/icon-192.png',
    tag: 'dispatch',   /* 서버가 보내는 tag 와 무관하게 단일 고정값 — 이전 배차 알림을 덮어쓴다 */
    renotify: true,
    vibrate: [120, 60, 120],
    data: { url: d.url || '/' },
    lang: 'ko',
    requireInteraction: false
  };
  e.waitUntil(self.registration.showNotification(title, opts));
});

self.addEventListener('notificationclick', function (e) {
  e.notification.close();
  var url = (e.notification.data && e.notification.data.url) || '/';
  e.waitUntil((async function () {
    var all = [];
    try { all = await self.clients.matchAll({ type: 'window', includeUncontrolled: true }); } catch (err) { all = []; }
    for (var i = 0; i < all.length; i++) {
      var c = all[i];
      if (!c || String(c.url).indexOf(self.location.origin) !== 0) continue;
      try {
        await c.focus();
        if (c.navigate) { try { await c.navigate(url); } catch (e3) {} }
        return;
      } catch (err) { /* 다음 창으로 */ }
    }
    if (self.clients.openWindow) { try { await self.clients.openWindow(url); } catch (err) {} }
  })());
});
