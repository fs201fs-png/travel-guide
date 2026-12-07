/* 원스톱 여행 가이드북 — 서비스 워커
 *
 * 목적: 홈 화면에 설치한 앱을 두 가지로 챙긴다.
 *   1) 네트워크 우선 — 코스 데이터·문구가 고쳐지면 새로고침에서 바로 반영된다.
 *   2) 오프라인 폴백 — 비행기·지하철에서도 마지막으로 받은 가이드북이 열린다.
 *
 * 캐시 정책
 *   · 페이지 요청(navigation)  : 네트워크 → 실패 시 캐시된 index.html
 *   · 아이콘·매니페스트 등 정적: 캐시 우선 + 뒤에서 갱신(stale-while-revalidate)
 *   · 그 밖의 요청(GET, 같은 출처) : 네트워크 → 실패 시 캐시
 *   · POST·외부 도메인 요청은 건드리지 않는다.
 *
 * 배포 시 파일을 바꿨다면 CACHE_VERSION 을 올린다.
 */
var CACHE_VERSION = 'travel-guide-v15';
var SHELL = [
  './',
  './index.html',
  './manifest.webmanifest',
  './icons/icon-192.png',
  './icons/icon-512.png',
  './icons/icon-512-maskable.png',
  './icons/apple-touch-icon.png'
];

/* 설치: 앱 껍데기를 미리 받아 둔다. 한 파일이 없어도 설치는 계속한다. */
self.addEventListener('install', function (event) {
  event.waitUntil(
    caches.open(CACHE_VERSION).then(function (cache) {
      return Promise.all(SHELL.map(function (url) {
        return cache.add(new Request(url, { cache: 'reload' })).catch(function () { /* 없는 파일은 넘어간다 */ });
      }));
    }).then(function () { return self.skipWaiting(); })
  );
});

/* 활성화: 이전 버전 캐시를 지운다. */
self.addEventListener('activate', function (event) {
  event.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.map(function (k) {
        if (k !== CACHE_VERSION) return caches.delete(k);
      }));
    }).then(function () { return self.clients.claim(); })
  );
});

function putInCache(request, response) {
  if (!response || response.status !== 200 || response.type === 'opaque') return;
  var copy = response.clone();
  caches.open(CACHE_VERSION).then(function (cache) { cache.put(request, copy); });
}

self.addEventListener('fetch', function (event) {
  var req = event.request;
  if (req.method !== 'GET') return;

  var url;
  try { url = new URL(req.url); } catch (e) { return; }
  if (url.protocol !== 'http:' && url.protocol !== 'https:') return;
  if (url.origin !== self.location.origin) return;   // 외부 링크·지도는 브라우저에 맡긴다

  /* 1) 페이지 이동 — 네트워크 우선, 실패하면 마지막으로 받은 페이지 */
  if (req.mode === 'navigate') {
    event.respondWith(
      fetch(req).then(function (res) {
        putInCache(req, res);
        return res;
      }).catch(function () {
        return caches.match(req).then(function (hit) {
          return hit || caches.match('./index.html') || caches.match('./');
        }).then(function (hit) {
          return hit || new Response(
            '<!doctype html><meta charset="utf-8"><title>오프라인</title>' +
            '<body style="font-family:system-ui;padding:24px;line-height:1.6">' +
            '<h1 style="font-size:18px">인터넷에 연결되어 있지 않습니다</h1>' +
            '<p style="color:#6b6b70;font-size:14px">연결된 뒤 다시 열어 주세요. 한 번 열었던 가이드는 오프라인에서도 보입니다.</p>',
            { status: 200, headers: { 'Content-Type': 'text/html; charset=utf-8' } }
          );
        });
      })
    );
    return;
  }

  /* 2) 아이콘·매니페스트 — 캐시 먼저 보여 주고 조용히 갱신 */
  var isStatic = /\.(png|jpg|jpeg|svg|webp|ico|webmanifest|json|css|js)$/.test(url.pathname);
  if (isStatic) {
    event.respondWith(
      caches.match(req).then(function (hit) {
        var network = fetch(req).then(function (res) {
          putInCache(req, res);
          return res;
        }).catch(function () { return hit; });
        return hit || network;
      })
    );
    return;
  }

  /* 3) 그 밖의 GET — 네트워크 우선, 실패하면 캐시 */
  event.respondWith(
    fetch(req).then(function (res) {
      putInCache(req, res);
      return res;
    }).catch(function () {
      return caches.match(req);
    })
  );
});

/* 새 버전을 기다리지 않고 바로 적용하고 싶을 때 페이지에서 호출한다. */
self.addEventListener('message', function (event) {
  if (event.data === 'SKIP_WAITING') self.skipWaiting();
});
