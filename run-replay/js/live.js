/* Run Replay — 실시간 기록 (navigator.geolocation.watchPosition + Wake Lock)
 *
 *  시작 → 일시정지/재개 → 종료. 종료하면 만든 activity 를 onFinish 로 넘긴다.
 *  (앱이 저장하고 곧바로 3D 리플레이로 전환한다)
 */
(function () {
  'use strict';
  var RR = (window.RR = window.RR || {});

  RR.createLive = function (opts) {
    var st = {
      status: 'idle',        // idle | acquiring | recording | paused
      sport: 'run',
      startedAtMs: 0,
      elapsed: 0,            // 초 (일시정지 제외)
      acc: 0,                // 최근 GPS 정확도(m)
      dist: 0,
      ele: 0,
      gain: 0,
      curSpeed: 0,
      pts: [],
      gpsMsg: '',
      wake: false
    };
    var watchId = null;
    var accBeforePause = 0;
    var runSince = 0;        // performance.now() at last start/resume
    var wakeLock = null;
    var reanchor = false;
    var eleSmooth = null;

    function now() { return performance.now(); }
    function curElapsed() {
      if (st.status === 'recording') return accBeforePause + (now() - runSince) / 1000;
      return accBeforePause;
    }

    function acquireWake() {
      if (!('wakeLock' in navigator)) { st.wake = false; return; }
      navigator.wakeLock.request('screen').then(function (lock) {
        wakeLock = lock; st.wake = true;
        lock.addEventListener('release', function () { st.wake = false; });
      }).catch(function () { st.wake = false; });
    }
    function releaseWake() {
      if (wakeLock) { try { wakeLock.release(); } catch (e) {} wakeLock = null; }
      st.wake = false;
    }
    function onVisible() {
      if (document.visibilityState === 'visible' && (st.status === 'recording' || st.status === 'paused') && !wakeLock) acquireWake();
    }
    document.addEventListener('visibilitychange', onVisible);

    function start(sport) {
      if (st.status !== 'idle') return;
      if (!navigator.geolocation) { if (opts.onToast) opts.onToast('이 브라우저는 위치 기능을 지원하지 않아요', 'warn'); return; }
      st.sport = sport || st.sport;
      st.status = 'acquiring';
      st.startedAtMs = Date.now();
      st.elapsed = 0; accBeforePause = 0; st.dist = 0; st.gain = 0; st.curSpeed = 0;
      st.pts = []; st.acc = 0; st.gpsMsg = 'GPS 위치를 잡는 중…'; eleSmooth = null; reanchor = false;
      acquireWake();
      watchId = navigator.geolocation.watchPosition(onPos, onErr, { enableHighAccuracy: true, maximumAge: 0, timeout: 20000 });
      if (opts.onChange) opts.onChange(snapshot());
    }

    function onPos(pos) {
      var c = pos.coords;
      st.acc = c.accuracy || 0;
      st.lastFixAt = Date.now();
      if (st.status === 'acquiring') {
        st.status = 'recording'; runSince = now(); accBeforePause = 0; st.gpsMsg = '';
        if (opts.onChange) opts.onChange(snapshot());
      }
      if (st.status !== 'recording') return;
      if (st.acc > 80) { st.gpsMsg = 'GPS 정확도가 낮아요 (±' + Math.round(st.acc) + 'm)'; return; }
      st.gpsMsg = '';
      var t = curElapsed();
      var la = c.latitude, lo = c.longitude;
      var ele = (c.altitude != null && isFinite(c.altitude)) ? c.altitude : (st.pts.length ? st.pts[st.pts.length - 1][2] : 0);

      if (!st.pts.length) {
        st.pts.push([la, lo, ele, t, 0, 0]);
        st.ele = ele; eleSmooth = ele; st.dist = 0;
        return;
      }
      var last = st.pts[st.pts.length - 1];
      var d = RR.haversine(last[0], last[1], la, lo);
      var dt = t - last[3];
      var vmax = RR.SPORTS[st.sport].vmax;
      if (reanchor) {                       // 일시정지 뒤 첫 지점: 거리 계산 없이 기준점만 옮긴다
        reanchor = false;
        st.pts.push([la, lo, ele, t, 0, 0]);
        st.dist += 0; st.ele = ele; eleSmooth = ele;
        return;
      }
      if (dt <= 0) return;
      var v = d / dt;
      if (v > vmax) {                       // 순간 튐 → 버리고 기준점을 새 위치로
        st.pts[st.pts.length - 1] = [la, lo, ele, last[3], 0, 0];
        return;
      }
      if (d < 0.35 && dt < 3) return;       // 제자리 떨림
      st.pts.push([la, lo, ele, t, 0, 0]);
      st.dist += d;
      // 고도 스무딩 + 누적 상승
      eleSmooth = eleSmooth == null ? ele : eleSmooth + (ele - eleSmooth) * 0.25;
      st.ele = eleSmooth;
      var de = eleSmooth - (st.lastEleSmooth == null ? eleSmooth : st.lastEleSmooth);
      if (de > 0.15) st.gain += de;
      st.lastEleSmooth = eleSmooth;
      // 최근 8초 속도
      updateSpeed(t);
      if (opts.onChange) opts.onChange(snapshot());
    }

    function updateSpeed(t) {
      var pts = st.pts;
      var i = pts.length - 1;
      while (i > 0 && t - pts[i][3] < 8) i--;
      var dt = pts[pts.length - 1][3] - pts[i][3];
      var dd = 0;
      for (var k = i + 1; k < pts.length; k++) dd += RR.haversine(pts[k - 1][0], pts[k - 1][1], pts[k][0], pts[k][1]);
      st.curSpeed = dt > 0.5 ? dd / dt : 0;
      // 6초 넘게 새 지점이 없으면 0
      if (t - pts[pts.length - 1][3] > 6) st.curSpeed = 0;
    }

    function onErr(err) {
      var msg = 'GPS 오류';
      if (err.code === 1) msg = '위치 권한이 필요해요. 브라우저 설정에서 위치를 허용해 주세요.';
      else if (err.code === 2) msg = 'GPS 신호를 찾는 중… 하늘이 보이는 곳으로 나와 주세요.';
      else if (err.code === 3) msg = 'GPS 신호가 늦어요. 잠시 기다려 주세요.';
      st.gpsMsg = msg;
      if (err.code === 1 && st.status === 'acquiring') { stopWatch(); st.status = 'idle'; releaseWake(); if (opts.onToast) opts.onToast(msg, 'warn'); }
      if (opts.onChange) opts.onChange(snapshot());
    }

    function stopWatch() {
      if (watchId != null) { try { navigator.geolocation.clearWatch(watchId); } catch (e) {} watchId = null; }
    }

    function pause() {
      if (st.status !== 'recording') return;
      accBeforePause = curElapsed();
      st.status = 'paused';
      if (opts.onChange) opts.onChange(snapshot());
    }
    function resume() {
      if (st.status !== 'paused') return;
      runSince = now();
      st.status = 'recording';
      reanchor = true;
      if (opts.onChange) opts.onChange(snapshot());
    }

    /* 종료 → activity 객체 (너무 짧으면 null) */
    function stop() {
      if (st.status === 'idle' || st.status === 'acquiring') { cancel(); return null; }
      accBeforePause = curElapsed();
      stopWatch(); releaseWake();
      st.status = 'idle';
      var pts = st.pts;
      st.pts = [];
      if (opts.onChange) opts.onChange(snapshot());
      if (pts.length < 2 || st.dist < 8) return null;
      var sport = st.sport;
      return {
        id: 'live-' + st.startedAtMs,
        title: RR.defaultTitle(st.startedAtMs, sport),
        sport: sport,
        source: 'live',
        sourceLabel: '실시간 기록',
        startedAtMs: st.startedAtMs,
        raw: pts,
        official: {}
      };
    }
    function cancel() {
      stopWatch(); releaseWake(); st.status = 'idle'; st.acc = 0; st.pts = []; st.dist = 0; st.elapsed = 0; st.gpsMsg = '';
      if (opts.onChange) opts.onChange(snapshot());
    }

    function snapshot() {
      var el = curElapsed();
      st.elapsed = el;
      if (st.status === 'recording') {
        // 새 지점이 한동안 없으면 현재 속도 0
        if (st.pts.length && Date.now() - (st.lastFixAt || 0) > 8000) st.curSpeed = 0;
      } else st.curSpeed = 0;
      return {
        status: st.status, sport: st.sport, elapsed: el, dist: st.dist, ele: st.ele, gain: st.gain,
        curSpeed: st.curSpeed, acc: st.acc, gpsMsg: st.gpsMsg, wake: st.wake, points: st.pts.length
      };
    }

    return {
      start: start, pause: pause, resume: resume, stop: stop, cancel: cancel,
      snapshot: snapshot,
      status: function () { return st.status; },
      setSport: function (s) { if (st.status === 'idle') st.sport = s; }
    };
  };
})();
