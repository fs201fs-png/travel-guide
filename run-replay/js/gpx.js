/* Run Replay — GPX 파싱 · 트랙 다듬기 · 지표 계산
 *
 * 전역 RR 아래에 붙는다. (index.html 에서 일반 스크립트로 순서대로 불러 쓴다)
 *   RR.parseGPX(text)      → { raw:[[lat,lon,ele,t,hr,cad]...], info:{...}, creator, name, startedAtMs }
 *   RR.process(activity)   → 1초 격자 시계열(dist·speed·pace·ele·hr·cad·heat) + summary
 *   RR.SPORTS              → 종목 3종 설정
 */
(function () {
  'use strict';
  var RR = (window.RR = window.RR || {});

  var D2R = Math.PI / 180;
  var R_EARTH = 6371000;

  RR.haversine = function (la1, lo1, la2, lo2) {
    var p1 = la1 * D2R, p2 = la2 * D2R;
    var dp = (la2 - la1) * D2R, dl = (lo2 - lo1) * D2R;
    var a = Math.sin(dp / 2) * Math.sin(dp / 2) + Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) * Math.sin(dl / 2);
    return 2 * R_EARTH * Math.asin(Math.min(1, Math.sqrt(a)));
  };

  /* ── 종목 설정 ─────────────────────────────────────────────── */
  RR.SPORTS = {
    run: {
      key: 'run', label: '달리기', icon: '🏃', word: '러닝',
      samsungCodes: [1002, 1001, 15005],
      vmax: 9.5,           // 이보다 빠른 1초 이동은 GPS 튐으로 본다 (m/s)
      primaryLabel: '현재 페이스', primaryUnit: '/km',
      gradientStops: [[300, 0], [360, 0.30], [410, 0.62], [460, 0.88], [520, 1]],
      graphLegend: '페이스 (/km)'
    },
    bike: {
      key: 'bike', label: '자전거', icon: '🚴', word: '라이딩',
      samsungCodes: [11007, 13004, 15003],
      vmax: 28,
      primaryLabel: '현재 속도', primaryUnit: 'km/h',
      gradientStops: [[12, 0], [20, 0.30], [28, 0.60], [36, 0.85], [45, 1]],
      graphLegend: '속도 (km/h)'
    },
    hike: {
      key: 'hike', label: '하이킹', icon: '🥾', word: '하이킹',
      samsungCodes: [13001, 13003],
      vmax: 7,
      primaryLabel: '현재 페이스', primaryUnit: '/km',
      gradientStops: null,  // 경사 + 속도 결합
      graphLegend: '페이스 (/km)'
    }
  };
  RR.SPORT_ORDER = ['run', 'bike', 'hike'];

  /* 삼성헬스 <exercisetype> 코드 → 종목 */
  RR.sportFromCode = function (code) {
    code = Number(code);
    if (!isFinite(code) || !code) return null;
    if (code === 11007 || code === 13004 || code === 15003) return 'bike';
    if (code === 13001 || code === 13003) return 'hike';
    if (code === 1002) return 'run';
    if (code === 1001) return 'hike';       // 걷기 → 하이킹(가장 가까운 종목)
    return null;
  };

  /* ── 색 그라데이션 ─────────────────────────────────────────── */
  var RAMP = [
    [0.00, [45, 212, 191]],
    [0.22, [52, 232, 158]],
    [0.45, [255, 214, 74]],
    [0.65, [255, 154, 60]],
    [0.85, [255, 90, 77]],
    [1.00, [255, 45, 111]]
  ];
  var heatCache = {};
  RR.rampColor = function (heat) {
    var q = Math.round(Math.max(0, Math.min(1, heat)) * 64) / 64;
    if (heatCache[q]) return heatCache[q];
    var c = RAMP[RAMP.length - 1][1];
    for (var i = 1; i < RAMP.length; i++) {
      if (q <= RAMP[i][0]) {
        var a = RAMP[i - 1], b = RAMP[i];
        var f = (q - a[0]) / (b[0] - a[0]);
        c = [Math.round(a[1][0] + (b[1][0] - a[1][0]) * f),
             Math.round(a[1][1] + (b[1][1] - a[1][1]) * f),
             Math.round(a[1][2] + (b[1][2] - a[1][2]) * f)];
        break;
      }
    }
    heatCache[q] = c;
    return c;
  };
  RR.rgb = function (c, a) {
    return a == null ? 'rgb(' + c[0] + ',' + c[1] + ',' + c[2] + ')' : 'rgba(' + c[0] + ',' + c[1] + ',' + c[2] + ',' + a + ')';
  };

  /* 종목별 열기(heat 0..1) — 색·그래프에 쓴다 */
  RR.heatFor = function (sport, speed, grade, paceSec) {
    if (sport === 'bike') {
      var kmh = speed * 3.6;
      return clamp((kmh - 12) / (45 - 12), 0, 1) < 0.0001 ? 0 : clamp((kmh - 12) / 33, 0, 1);
    }
    if (sport === 'hike') {
      var kmh2 = speed * 3.6;
      return clamp(0.35 + (grade || 0) * 0.05 + (kmh2 - 4) * 0.07, 0, 1);
    }
    // 달리기: 페이스(초/km) 기준 — 빠를수록 초록, 느릴수록 빨강
    var pace = paceSec != null ? paceSec : (speed > 0.05 ? 1000 / speed : 900);
    var stops = RR.SPORTS.run.gradientStops;
    if (pace <= stops[0][0]) return 0;
    for (var i = 1; i < stops.length; i++) {
      if (pace <= stops[i][0]) {
        var a = stops[i - 1], b = stops[i];
        return a[1] + (b[1] - a[1]) * (pace - a[0]) / (b[0] - a[0]);
      }
    }
    return 1;
  };

  function clamp(v, a, b) { return v < a ? a : v > b ? b : v; }
  RR.clamp = clamp;

  /* ── GPX 파싱 ─────────────────────────────────────────────── */
  function childrenByLocal(el, name) {
    var out = [];
    if (!el) return out;
    // getElementsByTagNameNS('*', name) 이 네임스페이스 접두어를 가리지 않는다
    var list = el.getElementsByTagNameNS('*', name);
    for (var i = 0; i < list.length; i++) out.push(list[i]);
    return out;
  }
  function firstText(el, name) {
    var list = childrenByLocal(el, name);
    for (var i = 0; i < list.length; i++) {
      if (list[i].textContent && list[i].textContent.trim() !== '') return list[i].textContent.trim();
    }
    return '';
  }

  RR.parseGPX = function (text) {
    var doc = new DOMParser().parseFromString(text, 'application/xml');
    if (!doc || doc.getElementsByTagName('parsererror').length) throw new Error('GPX 파일을 읽지 못했어요. 파일이 손상되었거나 GPX 형식이 아니에요.');
    var trkpts = doc.getElementsByTagNameNS('*', 'trkpt');
    if (!trkpts.length) trkpts = doc.getElementsByTagNameNS('*', 'rtept');
    if (!trkpts.length) throw new Error('GPX 안에 기록 지점(trkpt)이 없어요.');

    var pts = [];
    for (var i = 0; i < trkpts.length; i++) {
      var el = trkpts[i];
      var lat = parseFloat(el.getAttribute('lat'));
      var lon = parseFloat(el.getAttribute('lon'));
      if (!isFinite(lat) || !isFinite(lon) || (lat === 0 && lon === 0)) continue;
      var ele = parseFloat(firstText(el, 'ele'));
      var timeStr = firstText(el, 'time');
      var ms = timeStr ? Date.parse(timeStr) : NaN;
      var hr = parseFloat(firstText(el, 'hr'));
      var cad = parseFloat(firstText(el, 'cad'));
      pts.push({ la: lat, lo: lon, e: isFinite(ele) ? ele : 0, ms: isFinite(ms) ? ms : NaN,
                 hr: isFinite(hr) && hr > 0 ? hr : 0, cad: isFinite(cad) && cad > 0 ? cad : 0 });
    }
    if (!pts.length) throw new Error('GPX 안에 쓸 수 있는 기록 지점이 없어요.');

    // 시간이 있는 지점만 시각 기준으로 정렬. 시간이 아예 없으면 1초 간격으로 채운다.
    var withTime = pts.filter(function (p) { return isFinite(p.ms); });
    var hasTime = withTime.length > pts.length * 0.8;
    if (hasTime) {
      pts = withTime;
      pts.sort(function (a, b) { return a.ms - b.ms; });
    } else {
      pts.forEach(function (p, k) { p.ms = k * 1000; });
    }
    var startedAtMs = pts[0].ms;
    var raw = pts.map(function (p) {
      return [round(p.la, 6), round(p.lo, 6), round(p.e, 1), round((p.ms - startedAtMs) / 1000, 2), Math.round(p.hr), Math.round(p.cad)];
    });

    // <exerciseinfo>
    var infoEl = childrenByLocal(doc, 'exerciseinfo')[0];
    var info = {};
    if (infoEl) {
      var code = parseFloat(firstText(infoEl, 'exercisetype'));
      var dist = parseFloat(firstText(infoEl, 'distance'));
      var dur = parseFloat(firstText(infoEl, 'duration'));
      var gain = parseFloat(firstText(infoEl, 'elevationgain'));
      var loss = parseFloat(firstText(infoEl, 'elevationloss'));
      var avgv = parseFloat(firstText(infoEl, 'avgspeed'));
      if (isFinite(code)) info.typeCode = code;
      if (isFinite(dist) && dist > 0) info.distance = dist;
      if (isFinite(dur) && dur > 0) info.durationSec = dur > 100000 ? dur / 1000 : dur;   // 삼성헬스는 밀리초
      if (isFinite(gain)) info.elevGain = gain;
      if (isFinite(loss)) info.elevLoss = loss;
      if (isFinite(avgv) && avgv > 0) info.avgSpeed = avgv;
    }
    var creator = doc.documentElement ? (doc.documentElement.getAttribute('creator') || '') : '';
    var name = firstText(doc, 'name');
    var metaTime = '';
    var meta = childrenByLocal(doc, 'metadata')[0];
    if (meta) metaTime = firstText(meta, 'time');

    return {
      raw: raw, info: info, creator: creator, name: name,
      startedAtMs: startedAtMs, metaTime: metaTime,
      hasHr: pts.some(function (p) { return p.hr > 0; }),
      hasCad: pts.some(function (p) { return p.cad > 0; })
    };
  };

  function round(v, n) { var m = Math.pow(10, n); return Math.round(v * m) / m; }

  /* 제조 앱 이름 → 화면 표기 */
  RR.sourceLabelFromCreator = function (creator) {
    var c = (creator || '').toLowerCase();
    if (c.indexOf('samsung') >= 0) return '삼성 헬스';
    if (c.indexOf('garmin') >= 0) return 'Garmin';
    if (c.indexOf('strava') >= 0) return 'Strava';
    if (c.indexOf('apple') >= 0) return 'Apple 건강';
    if (c.indexOf('coros') >= 0) return 'COROS';
    if (c.indexOf('suunto') >= 0) return 'Suunto';
    if (c.indexOf('polar') >= 0) return 'Polar';
    if (c.indexOf('run replay') >= 0) return '실시간 기록';
    if (c) return creator.slice(0, 14);
    return 'GPX';
  };

  /* GPX 날짜 + 오전/오후 + 종목명 → 기본 제목 */
  RR.defaultTitle = function (startedAtMs, sport) {
    var d = new Date(startedAtMs);
    if (!isFinite(d.getTime())) d = new Date();
    var y = d.getFullYear(), m = pad2(d.getMonth() + 1), dd = pad2(d.getDate());
    var h = d.getHours();
    var ampm = h < 12 ? '오전' : '오후';
    return y + '.' + m + '.' + dd + ' ' + ampm + ' ' + RR.SPORTS[sport].word;
  };
  function pad2(n) { return (n < 10 ? '0' : '') + n; }
  RR.pad2 = pad2;
  RR.dateOnly = function (ms) {
    var d = new Date(ms);
    return d.getFullYear() + '.' + pad2(d.getMonth() + 1) + '.' + pad2(d.getDate());
  };
  RR.hhmm = function (ms) {
    var d = new Date(ms);
    return pad2(d.getHours()) + ':' + pad2(d.getMinutes());
  };

  /* ── 트랙 처리 ─────────────────────────────────────────────── */
  /* activity = { sport, raw:[[la,lo,e,t,hr,cad]...], official:{...} } */
  RR.process = function (act) {
    var sport = act.sport || 'run';
    var sp = RR.SPORTS[sport];
    var official = act.official || {};
    var raw = act.raw || [];
    if (!raw.length) return null;

    var pts = [];
    for (var i = 0; i < raw.length; i++) {
      var r = raw[i];
      if (!isFinite(r[0]) || !isFinite(r[1]) || !isFinite(r[3])) continue;
      pts.push({ la: +r[0], lo: +r[1], e: +r[2] || 0, t: +r[3], hr: +r[4] || 0, cad: +r[5] || 0 });
    }
    pts.sort(function (a, b) { return a.t - b.t; });
    var t0 = pts[0].t;
    pts.forEach(function (p) { p.t -= t0; });
    if (pts.length < 2) return null;

    // 1) 같은 자리에서 멈춰 있던 중복 지점 제거 (자동일시정지 중 쌓인 점)
    var ded = [pts[0]];
    for (var k = 1; k < pts.length; k++) {
      var p = pts[k], q = ded[ded.length - 1];
      if (RR.haversine(q.la, q.lo, p.la, p.lo) > 0.02) ded.push(p);
      else { if (!q.hr && p.hr) q.hr = p.hr; if (!q.cad && p.cad) q.cad = p.cad; if (p.e) q.e = p.e; }
    }

    // 2) 순간 튐(GPS 스파이크) 제거
    var clean = [ded[0]];
    for (var c = 1; c < ded.length; c++) {
      var cur = ded[c], prev = clean[clean.length - 1];
      var dt = cur.t - prev.t, d = RR.haversine(prev.la, prev.lo, cur.la, cur.lo);
      if (dt > 0 && d / dt > sp.vmax && c < ded.length - 1) {
        var nx = ded[c + 1];
        var dn = RR.haversine(prev.la, prev.lo, nx.la, nx.lo);
        var dtn = nx.t - prev.t;
        if (dn / Math.max(dtn, 1) < sp.vmax * 0.7) continue;     // 튐 → 버림
      }
      clean.push(cur);
    }
    if (clean.length < 2) clean = ded;

    // 3) 1초 격자로 다시 샘플링
    var lastT = clean[clean.length - 1].t;
    var T = Math.max(Math.ceil(lastT), Math.ceil(official.durationSec || 0));
    if (T < 1) T = 1;
    var N = T + 1;

    // 2b) 긴 공백(자동 일시정지 · GPS 끊김)은 1초 격자에서 '멈춤'으로 둔다
    var paused = new Uint8Array(N);
    for (var gk = 1; gk < clean.length; gk++) {
      var ga = clean[gk - 1], gb = clean[gk];
      if (gb.t - ga.t > 3.5) {
        var gs = Math.min(T, Math.ceil(ga.t) + 1), ge = Math.min(T, Math.floor(gb.t) - 1);
        for (var gt = gs; gt <= ge; gt++) paused[gt] = 1;
      }
    }
    var pausePrefix = new Int32Array(N + 1);
    for (var pt = 0; pt < N; pt++) pausePrefix[pt + 1] = pausePrefix[pt] + paused[pt];
    function hasPause(a, b) { return pausePrefix[Math.min(N - 1, b) + 1] - pausePrefix[Math.max(0, a)] > 0; }

    var lat = new Float64Array(N), lon = new Float64Array(N), ele = new Float32Array(N),
        hr = new Float32Array(N), cad = new Float32Array(N);
    var j = 0;
    for (var t = 0; t <= T; t++) {
      while (j < clean.length - 2 && clean[j + 1].t < t) j++;
      var a = clean[j], b = clean[Math.min(j + 1, clean.length - 1)];
      var span = b.t - a.t;
      var f = span > 0 ? clamp((t - a.t) / span, 0, 1) : 0;
      if (paused[t]) f = 0;                    // 멈춘 동안은 멈춘 자리에 그대로
      lat[t] = a.la + (b.la - a.la) * f;
      lon[t] = a.lo + (b.lo - a.lo) * f;
      ele[t] = a.e + (b.e - a.e) * f;
      if (a.hr && b.hr) hr[t] = a.hr + (b.hr - a.hr) * f;
      else hr[t] = a.hr || b.hr || 0;
      if (a.cad && b.cad) cad[t] = a.cad + (b.cad - a.cad) * f;
      else cad[t] = a.cad || b.cad || 0;
    }

    // 4) 누적 거리 (공식 거리가 있으면 끝값을 맞춰 준다)
    var dist = new Float64Array(N);
    for (t = 1; t <= T; t++) dist[t] = dist[t - 1] + RR.haversine(lat[t - 1], lon[t - 1], lat[t], lon[t]);
    var computedDist = dist[T];
    var scale = 1;
    if (official.distance > 0 && computedDist > 0) {
      var ratio = official.distance / computedDist;
      if (ratio > 0.85 && ratio < 1.15) scale = ratio;
    }
    if (scale !== 1) for (t = 1; t <= T; t++) dist[t] *= scale;

    // 5) 고도 스무딩 (전후 3초)
    var eleS = new Float32Array(N);
    for (t = 0; t <= T; t++) {
      var s = 0, n = 0;
      for (var u = Math.max(0, t - 3); u <= Math.min(T, t + 3); u++) { s += ele[u]; n++; }
      eleS[t] = s / n;
    }

    // 6) 속도(전후 2초 = 5초 창) · 경사 · 열기
    var speed = new Float32Array(N), grade = new Float32Array(N), heat = new Float32Array(N),
        pace = new Float32Array(N);
    for (t = 0; t <= T; t++) {
      var ta = Math.max(0, t - 2), tb = Math.min(T, t + 2);
      if (hasPause(ta, tb)) speed[t] = 0;
      else speed[t] = tb > ta ? (dist[tb] - dist[ta]) / (tb - ta) : 0;
      var ga2 = Math.max(0, t - 5), gb2 = Math.min(T, t + 5);
      var dd = dist[gb2] - dist[ga2];
      grade[t] = (!hasPause(ga2, gb2) && dd > 1.5) ? (eleS[gb2] - eleS[ga2]) / dd * 100 : 0;
      pace[t] = speed[t] > 0.15 ? 1000 / speed[t] : 0;
      heat[t] = hasPause(t - 1, t + 1) ? 0 : RR.heatFor(sport, speed[t], grade[t], pace[t] || null);
    }
    // 열기(색)를 앞뒤 5초로 부드럽게 — 경로 색이 매끄럽게 이어지도록
    var heatS = new Float32Array(N);
    for (var pass = 0; pass < 2; pass++) {
      var srcH = pass === 0 ? heat : heatS;
      var dst = pass === 0 ? heatS : heat;
      for (t = 0; t <= T; t++) {
        if (hasPause(t - 1, t + 1)) { dst[t] = 0; continue; }
        var hs = 0, hn = 0;
        for (var hu = Math.max(0, t - 5); hu <= Math.min(T, t + 5); hu++) { if (!hasPause(hu - 1, hu + 1)) { hs += srcH[hu]; hn++; } }
        dst[t] = hn ? hs / hn : 0;
      }
    }
    if (T >= 0) { /* 2패스 스무딩 결과가 heat 에 들어감 */ }


    // 6b) 누적 상승 (HUD · 누적 표시용)
    var gainCum = new Float32Array(N);
    for (t = 1; t <= T; t++) {
      var de = eleS[t] - eleS[t - 1];
      gainCum[t] = gainCum[t - 1] + (de > 0.08 ? de : 0);
    }

    // 7) km 마커 위치
    var kmMarks = [];
    var nextKm = 1000;
    for (t = 1; t <= T && dist[T] >= nextKm; t++) {
      if (dist[t] >= nextKm) {
        kmMarks.push({ km: Math.round(nextKm / 1000), t: t });
        nextKm += 1000;
      }
    }

    // 8) 그래프용 샘플 (약 360칸)
    var B = Math.min(360, Math.max(60, T));
    var chart = { n: B, val: new Float32Array(B), ele: new Float32Array(B), heat: new Float32Array(B) };
    for (var bI = 0; bI < B; bI++) {
      var t1 = Math.floor(bI * T / B), t2 = Math.max(t1 + 1, Math.floor((bI + 1) * T / B));
      var sv = 0, se = 0, sh = 0, sn = 0;
      for (t = t1; t < t2 && t <= T; t++) { sv += speed[t]; se += eleS[t]; sh += heat[t]; sn++; }
      if (!sn) { sv = speed[Math.min(T, t1)]; se = eleS[Math.min(T, t1)]; sh = heat[Math.min(T, t1)]; sn = 1; }
      chart.val[bI] = sv / sn; chart.ele[bI] = se / sn; chart.heat[bI] = sh / sn;
    }
    // 그래프 선이 잔물결이 아닌 흐름으로 보이게 한 번 더 부드럽게 (앞뒤 2칸 ≈ 11초)
    smoothSeries(chart.val, 2); smoothSeries(chart.ele, 2); smoothSeries(chart.heat, 2);

    // 9) 요약
    var summary = computeSummary(act, sport, official, T, dist, speed, eleS, hr, cad, grade, paused);

    return {
      activity: act, sport: sport, T: T, N: N,
      lat: lat, lon: lon, ele: eleS, hr: hr, cad: cad, dist: dist,
      speed: speed, pace: pace, grade: grade, heat: heat,
      kmMarks: kmMarks, chart: chart, summary: summary, gainCum: gainCum, paused: paused,
      hasHr: hr[T] > 0, hasCad: cad[T] > 0,
      distScale: scale
    };
  };

  function smoothSeries(arr, w) {
    var n = arr.length, out = new Float32Array(n);
    for (var i = 0; i < n; i++) {
      var s = 0, c = 0;
      for (var k = Math.max(0, i - w); k <= Math.min(n - 1, i + w); k++) {
        if (arr[k] === 0 && arr[i] > 0 && w >= 2 && k === i) { /* keep */ }
        s += arr[k]; c++;
      }
      out[i] = s / c;
    }
    for (i = 0; i < n; i++) arr[i] = out[i];
  }

  function computeSummary(act, sport, off, T, dist, speed, eleS, hr, cad, grade, paused) {
    var N = T + 1;
    var distanceM = off.distance > 0 ? off.distance : dist[T];
    var durationSec = off.durationSec > 0 ? off.durationSec : T;
    var avgSpeed = distanceM / Math.max(durationSec, 1);              // m/s

    // 최고 속도: 5초 창 최대 (멈춤 구간 제외)
    var maxV = 0;
    for (var t = 0; t <= T; t++) if (speed[t] > maxV) maxV = speed[t];
    // 최고 페이스: 가장 빠른 30초 창
    var bestWin = 0, w = Math.min(30, Math.max(5, Math.floor(T / 10)));
    for (t = w; t <= T; t++) {
      var skipWin = false;
      for (var u = t - w; u <= t; u++) if (paused[u]) { skipWin = true; break; }
      if (skipWin) continue;
      var v = (dist[t] - dist[t - w]) / w; if (v > bestWin) bestWin = v;
    }

    var hrSum = 0, hrN = 0, hrMax = 0, cadSum = 0, cadN = 0, cadMax = 0;
    for (t = 0; t <= T; t++) {
      if (hr[t] > 0) { hrSum += hr[t]; hrN++; if (hr[t] > hrMax) hrMax = hr[t]; }
      if (cad[t] > 0) { cadSum += cad[t]; cadN++; if (cad[t] > cadMax) cadMax = cad[t]; }
    }
    var eleMin = Infinity, eleMax = -Infinity, gain = 0;
    for (t = 0; t <= T; t++) { if (eleS[t] < eleMin) eleMin = eleS[t]; if (eleS[t] > eleMax) eleMax = eleS[t]; }
    for (t = 1; t <= T; t++) { var d = eleS[t] - eleS[t - 1]; if (d > 0.08) gain += d; }

    var avgCad = off.avgCad > 0 ? off.avgCad : (cadN ? cadSum / cadN : 0);
    var avgHr = off.avgHr > 0 ? off.avgHr : (hrN ? hrSum / hrN : 0);

    // 칼로리 추정 (공식 값이 없을 때만): 체중 65kg 기준
    var calEst = false, calories = off.calories > 0 ? off.calories : 0;
    if (!calories) {
      calEst = true;
      var km = distanceM / 1000, hours = durationSec / 3600;
      if (sport === 'bike') calories = 7.5 * 65 * hours;
      else if (sport === 'hike') calories = 65 * km * 0.85 + Math.max(0, (off.elevGain != null ? off.elevGain : gain)) * 0.6;
      else calories = 65 * km * 1.02;
    }
    var stepEst = false, steps = off.steps > 0 ? off.steps : 0;
    if (!steps && sport !== 'bike' && avgCad > 0) { stepEst = true; steps = Math.round(avgCad * durationSec / 60); }

    var gainOut = off.elevGain != null && off.elevGain !== '' && isFinite(off.elevGain) ? +off.elevGain : gain;

    return {
      distanceM: distanceM, durationSec: durationSec,
      avgSpeedKmh: off.avgSpeedKmh > 0 ? off.avgSpeedKmh : avgSpeed * 3.6,
      maxSpeedKmh: off.maxSpeedKmh > 0 ? off.maxSpeedKmh : maxV * 3.6,
      avgPaceSec: off.avgPace > 0 ? off.avgPace : (distanceM > 0 ? durationSec / (distanceM / 1000) : 0),
      bestPaceSec: off.bestPace > 0 ? off.bestPace : (bestWin > 0.5 ? 1000 / bestWin : 0),
      avgHr: avgHr, maxHr: off.maxHr > 0 ? off.maxHr : hrMax,
      avgCad: avgCad, maxCad: off.maxCad > 0 ? off.maxCad : cadMax,
      eleMin: eleMin, eleMax: eleMax, elevGain: gainOut,
      calories: calories, calEst: calEst,
      steps: steps, stepEst: stepEst,
      vo2: off.vo2 > 0 ? off.vo2 : 0,
      hasHr: hrN > 0, hasCad: cadN > 0,
      startedAtMs: act.startedAtMs || Date.now()
    };
  }

  /* ── 표기 도우미 ───────────────────────────────────────────── */
  RR.fmtPace = function (sec, padStart) {
    if (!sec || !isFinite(sec) || sec <= 0) return "—'--\"";
    var s = Math.round(sec);
    var m = Math.floor(s / 60), ss = s % 60;
    return (padStart && m < 10 ? '0' : '') + m + "'" + pad2(ss) + '"';
  };
  RR.fmtClock = function (sec, withHours) {
    sec = Math.max(0, Math.round(sec || 0));
    var h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = sec % 60;
    if (h > 0 || withHours) return h + ':' + pad2(m) + ':' + pad2(s);
    return m + ':' + pad2(s);
  };
  RR.fmtKm = function (m) {
    var km = (m || 0) / 1000;
    if (km >= 100) return (Math.floor(km * 10) / 10).toFixed(1);
    return (Math.floor(km * 100) / 100).toFixed(2);
  };
  RR.km2 = function (m) { return (Math.floor((m || 0) / 10) / 100).toFixed(2); };
  RR.fmtInt = function (n) {
    if (!isFinite(n)) return '—';
    return Math.round(n).toLocaleString('ko-KR');
  };
  RR.fmtNum = function (n, d) {
    if (!isFinite(n) || n === 0) return '—';
    return (Math.round(n * Math.pow(10, d || 1)) / Math.pow(10, d || 1)).toFixed(d || 1);
  };

  /* 평균 페이스 입력 "6:50" / "6'50" → 초 */
  RR.parsePaceInput = function (str) {
    if (!str) return 0;
    var m = String(str).replace(/["'′″초\s]/g, '').match(/^(\d+)[:.]?(\d{0,2})$/);
    if (!m) { var n = parseFloat(str); return isFinite(n) && n > 0 ? n : 0; }
    var mm = parseInt(m[1], 10), ss = m[2] ? parseInt(m[2], 10) : 0;
    return mm * 60 + ss;
  };
})();
