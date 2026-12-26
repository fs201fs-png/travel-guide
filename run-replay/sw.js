/* Run Replay — 3D 운동 리플레이 서비스 워커
 *
 *  · 앱 껍데기(HTML·CSS·JS·샘플 GPX·아이콘)를 캐시해 두어 지하·비행기에서도 열린다.
 *  · 위성 타일(Esri World Imagery)은 한 번 받은 것을 캐시에 쌓아 두고 다시 쓴다(최대 600장) — 캐시 우선.
 *  · v6부터는 앱 껍데기도 네트워크 우선(실패 시 캐시) — 앱을 다시 열면 항상 최신 버전이 바로 반영된다.
 *  · 파일을 바꿔 배포할 때는 CACHE_VERSION 을 올린다.
 */
var CACHE_VERSION = 'run-replay-v7';
var TILE_CACHE = 'run-replay-tiles-v1';
var TILE_MAX = 600;
var SHELL = [
  './',
  './index.html',
  './css/app.css',
  './js/gpx.js',
  './js/native.js',
  './js/tiles.js',
  './js/replay.js',
  './js/live.js',
  './js/healthconnect.js',
  './js/app.js',
  './data/sample.gpx',
  './manifest.json',
  './icons/icon-192.png',
  './icons/icon-512.png',
  './icons/icon-512-maskable.png',
  './icons/apple-touch-icon.png'
];

self.addEventListener('install', function (event) {
  event.waitUntil(
    caches.open(CACHE_VERSION).then(function (cache) {
      return Promise.all(SHELL.map(function (url) {
        return cache.add(new Request(url, { cache: 'reload' })).catch(function () { /* 없는 파일은 건너뜀 */ });
      }));
    }).then(function () { return self.skipWaiting(); })
  );
});

self.addEventListener('activate', function (event) {
  event.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.map(function (k) {
        // 이 앱이 만든 옛 캐시만 지운다. (부모 여행 가이드북 SW 캐시는 건드리지 않는다)
        if (k.indexOf('run-replay-') === 0 && k !== CACHE_VERSION && k !== TILE_CACHE) return caches.delete(k);
      }));
    }).then(function () { return self.clients.claim(); })
  );
});

function putInCache(name, request, response) {
  if (!response || response.status !== 200) return;
  var copy = response.clone();
  caches.open(name).then(function (cache) { cache.put(request, copy).catch(function () {}); });
}

var tilesInFlight = 0;

self.addEventListener('fetch', function (event) {
  var req = event.request;
  if (req.method !== 'GET') return;
  var url;
  try { url = new URL(req.url); } catch (e) { return; }

  /* 위성 타일 — 캐시 우선 */
  if (url.hostname === 'server.arcgisonline.com') {
    event.respondWith(
      caches.open(TILE_CACHE).then(function (cache) {
        return cache.match(req).then(function (hit) {
          if (hit) return hit;
          if (tilesInFlight > 8) return fetch(req);
          tilesInFlight++;
          return fetch(req).then(function (res) {
            tilesInFlight--;
            putInCache(TILE_CACHE, req, res);
            return res;
          }).catch(function (e) { tilesInFlight--; throw e; });
        });
      })
    );
    return;
  }

  if (url.origin !== self.location.origin) return;
  if (url.pathname.indexOf(self.registration.scope.replace(location.origin, '')) !== 0) return;

  /* 페이지 이동 — 네트워크 우선, 실패하면 캐시 */
  if (req.mode === 'navigate') {
    event.respondWith(
      netFirst(req, true)
    );
    return;
  }

  /* 앱 껍데기(HTML·CSS·JS·샘플·아이콘) — v6: 네트워크 우선, 실패하면 캐시.
     (예전처럼 캐시 우선이면 새 버전을 내도 폰에 옛 v5 가 계속 남는다. 위성 타일은 위에서 캐시 우선 유지) */
  event.respondWith(netFirst(req, false));
});

function netFirst(req, isNav) {
  return fetch(req, { cache: 'no-cache' }).then(function (res) {
    putInCache(CACHE_VERSION, req, res);
    return res;
  }).catch(function () {
    return caches.open(CACHE_VERSION).then(function (cache) {
      return cache.match(req).then(function (hit) {
        if (hit) return hit;
        return isNav ? cache.match('./index.html') : undefined;
      });
    });
  });
}

/* 타일 캐시가 너무 커지면 오래된 것부터 버린다. */
self.addEventListener('message', function (event) {
  if (event.data === 'SKIP_WAITING') self.skipWaiting();
  if (event.data === 'PRUNE_TILES') {
    caches.open(TILE_CACHE).then(function (cache) {
      return cache.keys().then(function (keys) {
        if (keys.length <= TILE_MAX) return;
        var extra = keys.slice(0, keys.length - TILE_MAX);
        return Promise.all(extra.map(function (k) { return cache.delete(k); }));
      });
    });
  }
});
