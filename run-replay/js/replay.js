/* Run Replay — 3D 리플레이 렌더러 · 재생 · 영상 저장
 *
 * 캔버스 한 장(720×1280)에 위성지도(WebGL → drawImage) · 경로 · HUD · 그래프 · 완주 카드를
 * 모두 그린다. 이 캔버스에 captureStream(30) + MediaRecorder 를 걸어 영상으로 저장한다.
 */
(function () {
  'use strict';
  var RR = (window.RR = window.RR || {});
  RR.VERSION = 'v6';
  var W = 720, H = 1280;
  var GRAPH_Y = 1000;                      // 아래 그래프 패널의 윗변 — 경로·배지는 이 위(지도 영역)에만 그린다
  var D2R = Math.PI / 180;
  var FONT = '"Noto Sans KR","Apple SD Gothic Neo","Malgun Gothic","SamsungOne",system-ui,sans-serif';

  var COL = {
    teal: '#2ee6a6',
    white: '#ffffff',
    soft: 'rgba(255,255,255,0.62)',
    dim: 'rgba(255,255,255,0.42)',
    hr: '#ff5370',
    faint: 'rgba(255,255,255,0.14)'
  };

  function clamp(v, a, b) { return v < a ? a : v > b ? b : v; }
  function smooth(t) { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); }
  function angDiff(a, b) { var d = a - b; while (d > Math.PI) d -= 2 * Math.PI; while (d < -Math.PI) d += 2 * Math.PI; return d; }

  function rr(ctx, x, y, w, h, r) {
    ctx.beginPath();
    if (ctx.roundRect) { ctx.roundRect(x, y, w, h, r); return; }
    ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
  }

  function pickMime() {
    if (typeof MediaRecorder === 'undefined') return '';
    var cands = ['video/mp4;codecs=avc1.640028', 'video/mp4;codecs=avc1.4D4028', 'video/mp4;codecs=avc1.42E01E', 'video/mp4;codecs=avc1', 'video/mp4',
                 'video/webm;codecs=vp9', 'video/webm;codecs=vp8', 'video/webm'];
    for (var i = 0; i < cands.length; i++) {
      try { if (MediaRecorder.isTypeSupported(cands[i])) return cands[i]; } catch (e) {}
    }
    return '';
  }
  RR.videoFormatInfo = function () {
    var m = pickMime();
    return { mime: m, mp4: m.indexOf('mp4') >= 0, ext: m.indexOf('mp4') >= 0 ? 'mp4' : 'webm', supported: !!m };
  };

  RR.createPlayer = function (opts) {
    var canvas = opts.canvas;
    var ctx = canvas.getContext('2d');
    var glCanvas = document.createElement('canvas');
    glCanvas.width = W; glCanvas.height = H;
    var map = RR.createMapRenderer(glCanvas);
    var blurOK = ('filter' in ctx);
    var blurCv = null, blurCtx = null, blurStamp = -1, frameStamp = 0;   // 한 프레임에 한 번만 블러한 지도 스냅샷

    var state = {
      p: 0, playing: false, D: 30, camMode: 'track',
      recording: false, recP: 0, recError: ''
    };
    var proc = null, meta = null;
    var X = null, Y = null;                 // 로컬 미터 좌표
    var hdg = null;                         // 1초 격자 진행 방위(라디안). NaN 칸 없음
    var overviewCam = null;
    var yawCur = 0, yawInit = false, yawSnap = false;
    var YAW_TAU = 0.32;                     // 영상 시간 기준 방위 추종 시정수(초)
    var ovOff = 0, ovInit = false;          // 전체 보기 전환 때 방위 차이(±180° 경계에서 안 끊기게)
    var active = true;
    var rafId = 0, lastNow = 0;
    var recorder = null, chunks = [], recStart = 0, recStopping = false, recMime = '', recTicker = null;
    var projX = null, projY = null, projZ = null;
    var lastCam = null;
    var timeAnim = 0;                        // pulse 용

    /* ── 활동 설정 ─────────────────────────────────────────── */
    function setActivity(processed, m) {
      proc = processed; meta = m || {};
      if (!proc) return;
      var N = proc.N;
      X = new Float64Array(N); Y = new Float64Array(N);
      var lat0 = 0, lon0 = 0, cnt = 0;
      for (var i = 0; i < N; i += Math.max(1, Math.floor(N / 200))) { lat0 += proc.lat[i]; lon0 += proc.lon[i]; cnt++; }
      lat0 /= cnt; lon0 /= cnt;
      RR.world.setOrigin(lat0, lon0);
      for (i = 0; i < N; i++) {
        var ll = RR.world.toLocal(proc.lat[i], proc.lon[i]);
        X[i] = ll[0]; Y[i] = ll[1];
      }
      projX = new Float32Array(N); projY = new Float32Array(N); projZ = new Float32Array(N);
      hdg = buildHeading();
      overviewCam = computeOverview();
      yawInit = false; yawSnap = true;
    }

    /* ── 진행 방위(1초 격자) ─────────────────────────────────────
     * GPS 잔떨림·정지 구간에 흔들리지 않도록, 좌우로 '경로 6 m 이상 + 순이동 5.5 m 이상'
     * 떨어진 기준점까지의 방향을 단위벡터로 더해 구한다. (예전처럼 ±3초 위치차를 그대로
     * 쓰면 제자리 떨림이나 출발 직후 GPS 튐에서 방위가 150~180°씩 뒤집혔다)
     *  · 정지·미세 떨림: 이동이 모자라 방향 미정 → 앞 방향 유지
     *  · 급회전(U턴): 들어오는 방향과 나가는 방향이 상쇄 → 미정(앞 방향 유지) 뒤
     *    회전이 끝나면 새 방향으로 넘어간다 */
    function buildHeading() {
      var T = proc.T, dist = proc.dist;
      var h = new Float32Array(T + 1);
      var WIN = 6, NET = 5.5, MAXS = 14;
      var i, j;
      for (i = 0; i <= T; i++) {
        h[i] = NaN;
        var back = -1, fwd = -1;
        j = i;
        while (j > 0 && i - j < MAXS) {
          j--;
          if (dist[i] - dist[j] >= WIN && Math.hypot(X[i] - X[j], Y[i] - Y[j]) >= NET) { back = j; break; }
        }
        j = i;
        while (j < T && j - i < MAXS) {
          j++;
          if (dist[j] - dist[i] >= WIN && Math.hypot(X[j] - X[i], Y[j] - Y[i]) >= NET) { fwd = j; break; }
        }
        var vx = 0, vy = 0, n = 0;
        if (back >= 0) { var ax = X[i] - X[back], ay = Y[i] - Y[back], am = Math.hypot(ax, ay); vx += ax / am; vy += ay / am; n++; }
        if (fwd >= 0) { var bx = X[fwd] - X[i], by = Y[fwd] - Y[i], bm = Math.hypot(bx, by); vx += bx / bm; vy += by / bm; n++; }
        if (!n) continue;
        if (n === 2 && Math.hypot(vx, vy) < 0.45) continue;   // 급회전 한가운데: 방향 미정
        h[i] = Math.atan2(vx, vy);
      }
      // 빈칸은 앞 방향을 잇고, 맨 앞 빈칸은 첫 유효 방향으로 채운다
      var last = NaN;
      for (i = 0; i <= T; i++) { if (!isNaN(h[i])) last = h[i]; else if (!isNaN(last)) h[i] = last; }
      last = NaN;
      for (i = T; i >= 0; i--) { if (!isNaN(h[i])) last = h[i]; else if (!isNaN(last)) h[i] = last; }
      return h;
    }

    function setMeta(m) { meta = m || {}; }

    function computeOverview() {
      var T = proc.T, N = proc.N, step = Math.max(1, Math.floor(N / 400));
      var mx = 0, my = 0, n = 0, i;
      for (i = 0; i < N; i += step) { mx += X[i]; my += Y[i]; n++; }
      mx /= n; my /= n;
      var sxx = 0, sxy = 0, syy = 0;
      for (i = 0; i < N; i += step) { var dx = X[i] - mx, dy = Y[i] - my; sxx += dx * dx; sxy += dx * dy; syy += dy * dy; }
      var th = 0.5 * Math.atan2(2 * sxy, sxx - syy);
      var dirX = Math.cos(th), dirY = Math.sin(th);
      // 시작점이 화면 아래(가까운 쪽)에 오도록 방향을 고른다
      if ((X[0] - mx) * dirX + (Y[0] - my) * dirY > 0) { dirX = -dirX; dirY = -dirY; }
      var yaw = Math.atan2(dirX, dirY);
      var pitch = 50 * D2R, fov = 55 * D2R;
      var tanP = Math.tan(pitch);
      // HUD(위)·그래프(아래)·완주 카드 자리를 뺀 지도 영역에 경로 전체를 넣는다
      var bounds = { x0: 56, x1: 664, y0: 210, y1: 795 };
      function fitFor(s) {
        var tgx = mx - dirX * s, tgy = my - dirY * s;
        function camFor(h) { return { eye: [tgx - dirX * (h / tanP), tgy - dirY * (h / tanP), h], yaw: yaw, pitch: pitch, fov: fov }; }
        function fits(h) {
          var cam = camFor(h);
          for (var k = 0; k < N; k += step) {
            var pr = RR.camMath.project(cam, X[k], Y[k], 0, W, H);
            if (!pr || pr.x < bounds.x0 || pr.x > bounds.x1 || pr.y < bounds.y0 || pr.y > bounds.y1) return false;
          }
          return true;
        }
        var hi = 60000;
        if (!fits(hi)) return null;
        var lo = 80;
        for (var it = 0; it < 26; it++) { var mid = (lo + hi) / 2; if (fits(mid)) hi = mid; else lo = mid; }
        return { h: hi, cam: camFor(hi) };
      }
      var best = null;
      for (var s = 0; s <= 4000; s += 160) {
        var f = fitFor(s);
        if (f && (!best || f.h < best.h)) best = f;
      }
      if (!best) best = fitFor(0);
      return best.cam;
    }

    function headingAt(t) {
      var T = proc.T, i = Math.round(clamp(t, 0, T));
      if (!hdg) return null;
      var a = hdg[i];
      return isNaN(a) ? null : a;
    }

    function trackCam(t) {
      var T = proc.T, i = Math.round(clamp(t, 0, T));
      var h = 640, back = 576, pitch = 45 * D2R, fov = 55 * D2R;
      var yaw = headingAt(t);
      if (yaw == null) yaw = yawCur;
      return { eye: [X[i] - Math.sin(yaw) * back, Y[i] - Math.cos(yaw) * back, h], yaw: yaw, pitch: pitch, fov: fov, idx: i };
    }

    /* 앞으로 보일 카메라들 — 그 화면의 타일을 미리 받아 두어 빈칸·바뀜을 줄인다.
       여러 시점(0.32·0.7·1.3·2.1초 뒤)을 같이 훑어서, 방위가 도는 구간에서도
       회전하는 동안의 화면(중간 방위)까지 미리 받는다. 방위는 실제 카메라처럼
       YAW_TAU 로 부드럽게 따라간 값으로 어림한다 */
    var PREFETCH_HS = [0.32, 0.7, 1.3, 2.1];
    function aheadCams(p, routeT, tm) {
      if (state.camMode === 'overview') return null;
      var endAnimFrac = Math.min(0.4, 2.4 / (state.D * tm.routeFrac));
      if (routeT >= 1 - endAnimFrac - 0.02) return null;       // 전체 보기 전환 구간은 건너뜀
      var out = [];
      for (var k = 0; k < PREFETCH_HS.length; k++) {
        var h = PREFETCH_HS[k];
        var pa = p + h / state.D;
        if (pa >= 1) break;
        var tA = clamp(pa / tm.routeFrac, 0, 1) * proc.T;
        var iA = Math.round(clamp(tA, 0, proc.T));
        var yT = headingAt(tA);
        if (yT == null) yT = yawCur;
        var yA = yawCur + angDiff(yT, yawCur) * (1 - Math.exp(-h / YAW_TAU));
        out.push({ eye: [X[iA] - Math.sin(yA) * 576, Y[iA] - Math.cos(yA) * 576, 640], yaw: yA, pitch: 45 * D2R, fov: 55 * D2R, idx: iA });
      }
      return out.length ? out : null;
    }

    function blendCam(a, b, u, yawB) {
      if (u <= 0) return a;
      if (u >= 1) return b;
      return {
        eye: [a.eye[0] + (b.eye[0] - a.eye[0]) * u, a.eye[1] + (b.eye[1] - a.eye[1]) * u, a.eye[2] + (b.eye[2] - a.eye[2]) * u],
        yaw: yawB != null ? a.yaw + (yawB - a.yaw) * u : a.yaw + angDiff(b.yaw, a.yaw) * u,
        pitch: a.pitch + (b.pitch - a.pitch) * u,
        fov: a.fov + (b.fov - a.fov) * u
      };
    }

    /* ── 시간 계산 ─────────────────────────────────────────── */
    function timing() {
      var D = state.D;
      var holdSec = clamp(D * 0.12, 2.0, 4.0);
      var routeFrac = (D - holdSec) / D;
      return { holdSec: holdSec, routeFrac: routeFrac };
    }

    /* ── 프레임 그리기 ─────────────────────────────────────── */
    function render(p, dt) {
      if (!proc) return;
      timeAnim += dt;
      var T = proc.T, tm = timing();
      var routeT = clamp(p / tm.routeFrac, 0, 1);
      var t = routeT * T;
      var idx = Math.round(t);
      frameStamp++;

      // 카메라
      var endAnimFrac = Math.min(0.4, 2.4 / (state.D * tm.routeFrac));
      var u = state.camMode === 'overview' ? 1 : smooth((routeT - (1 - endAnimFrac)) / endAnimFrac);
      var tc = trackCam(t);
      // 진행 방향(방위) 부드럽게
      // 방위는 항상 '영상 시간' 기준 지수 평활로만 따라간다. 예전에는 45° 넘게 다르면
      // 한 프레임에 그대로 튀어(스냅) 급회전·GPS 튐 구간에서 지도가 통째로 번쩍였다.
      var targetYaw = headingAt(t);
      if (targetYaw != null) {
        if (!yawInit || yawSnap) { yawCur = targetYaw; yawInit = true; yawSnap = false; ovInit = false; }
        else yawCur = yawCur + angDiff(targetYaw, yawCur) * (1 - Math.exp(-dt / YAW_TAU));
      }
      tc.yaw = yawCur;
      tc.eye[0] = X[idx] - Math.sin(yawCur) * 576;
      tc.eye[1] = Y[idx] - Math.cos(yawCur) * 576;
      var cam;
      if (u > 0 && u < 1) {
        // 전체 보기로 넘어갈 때 방위 차이를 연속으로 이어 간다 (±180° 경계에서 부호가
        // 바뀌며 지도가 180° 튀던 문제 방지)
        var d0 = angDiff(overviewCam.yaw, yawCur);
        if (!ovInit) { ovOff = d0; ovInit = true; }
        else ovOff += angDiff(d0, ovOff);
        cam = blendCam(tc, overviewCam, u, yawCur + ovOff);
      } else {
        ovInit = false;
        cam = blendCam(tc, overviewCam, u);
      }
      cam._basis = null; cam._fl = null;
      lastCam = cam;

      // 1) 위성 지도 — WebGL 렌더(map.render)가 끝난(내부에서 gl.flush) 바로 뒤에 2D 캔버스로 복사한다.
      //    렌더와 복사 사이에 GL 을 건드리는 일을 두지 않는다(안드로이드 WebView 합성 깜빡임 방지).
      if (map.ok) map.render(cam);
      ctx.clearRect(0, 0, W, H);
      if (map.ok) ctx.drawImage(glCanvas, 0, 0);
      else { ctx.fillStyle = '#0d151b'; ctx.fillRect(0, 0, W, H); }
      // 지금 화면의 타일이 다 오기 전에, 앞으로(0.32~2.1초 뒤) 보일 타일을 미리 받아 둔다
      if (map.ok && map.prefetch) {
        var pcs = aheadCams(p, routeT, tm);
        if (pcs) for (var pk = 0; pk < pcs.length; pk++) map.prefetch(pcs[pk]);
      }

      // 2) 위·아래 어둡게 (가독성)
      var g = ctx.createLinearGradient(0, 0, 0, 360);
      g.addColorStop(0, 'rgba(5,9,13,0.92)'); g.addColorStop(0.55, 'rgba(5,9,13,0.50)'); g.addColorStop(1, 'rgba(5,9,13,0)');
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, 360);
      var g2 = ctx.createLinearGradient(0, 840, 0, H);
      g2.addColorStop(0, 'rgba(4,7,10,0)'); g2.addColorStop(0.5, 'rgba(4,7,10,0.58)'); g2.addColorStop(1, 'rgba(4,7,10,0.94)');
      ctx.fillStyle = g2; ctx.fillRect(0, 840, W, H - 840);
      var gv = ctx.createLinearGradient(0, 0, W, 0);
      gv.addColorStop(0, 'rgba(0,0,0,0.34)'); gv.addColorStop(0.14, 'rgba(0,0,0,0)'); gv.addColorStop(0.86, 'rgba(0,0,0,0)'); gv.addColorStop(1, 'rgba(0,0,0,0.34)');
      ctx.fillStyle = gv; ctx.fillRect(0, 0, W, H);

      // 3) 경로 · 마커 · 화살표
      drawRoute(cam, t, idx, u);

      // 4) HUD · 스케일바
      drawHud(cam, t, idx, routeT);

      // 5) 그래프
      drawGraph(t, idx, routeT);

      // 6) 완주 카드
      var cardT = clamp((p - tm.routeFrac) / (1 - tm.routeFrac), 0, 1);
      if (cardT > 0) drawSummaryCard(cardT);

      // 7) 출처
      ctx.font = '500 15px ' + FONT; ctx.textAlign = 'right'; ctx.textBaseline = 'alphabetic';
      ctx.fillStyle = 'rgba(255,255,255,0.62)';
      ctx.fillText('위성지도 © Esri World Imagery', W - 22, H - 12);
      ctx.textAlign = 'left';
    }

    /* ── 경로 그리기 ─────────────────────────────────────────── */
    function drawRoute(cam, t, idx, u) {
      // 경로 선 · 배지 · 현재 위치 화살표는 지도 영역(그래프 패널 윗변 위)에만 그린다.
      // 예전에는 아래 그래프 박스 뒤로/밑으로 초록 경로가 삐져나왔다.
      ctx.save();
      ctx.beginPath(); ctx.rect(0, 0, W, GRAPH_Y); ctx.clip();
      drawRouteInner(cam, t, idx, u);
      ctx.restore();
    }

    function drawRouteInner(cam, t, idx, u) {
      var N = proc.N, T = proc.T;
      var step = Math.max(1, Math.floor(N / 2400));
      var fl = RR.camMath.focal(cam, H);
      var i, pr;

      // 이번 프레임 투영 결과 (step 간격)
      var pts = [];
      for (i = 0; i <= T; i += step) {
        pr = RR.camMath.project(cam, X[i], Y[i], 0, W, H);
        projX[i] = pr ? pr.x : NaN; projY[i] = pr ? pr.y : NaN; projZ[i] = pr ? pr.zc : 0;
        if (pr && pr.x > -260 && pr.x < W + 260 && pr.y > -260 && pr.y < H + 340) pts.push(i);
      }
      // 현재 위치 (정확한 지점)
      var i0 = Math.floor(clamp(t, 0, T)), i1 = Math.min(T, i0 + 1), f = clamp(t - i0, 0, 1);
      var cxw = X[i0] + (X[i1] - X[i0]) * f, cyw = Y[i0] + (Y[i1] - Y[i0]) * f;
      var cur = RR.camMath.project(cam, cxw, cyw, 0, W, H);

      // ① 남은 경로 (얇은 흰 선)
      ctx.save();
      ctx.lineJoin = 'round'; ctx.lineCap = 'round';
      ctx.beginPath();
      var started = false;
      for (i = 0; i <= T; i += step) {
        if (i < i0 - step) continue;
        var sx = projX[i], sy = projY[i];
        if (isNaN(sx)) { started = false; continue; }
        var lw = clamp(9000 / projZ[i], 1.6, 5) * 0.9;
        if (!started) { ctx.moveTo(sx, sy); started = true; } else ctx.lineTo(sx, sy);
      }
      ctx.strokeStyle = 'rgba(235,242,248,0.50)';
      ctx.lineWidth = 2.6;
      ctx.stroke();
      ctx.restore();

      // ② 지나온 경로 (굵은 네온 그라데이션)
      var buckets = new Map();
      var prevX = NaN, prevY = NaN, prevZ = 0;
      for (i = 0; i <= i0; i += step) {
        var x = projX[i], y = projY[i], z = projZ[i];
        if (isNaN(x)) { prevX = NaN; continue; }
        if (!isNaN(prevX)) {
          var wpx = clamp(13000 / ((z + prevZ) / 2), 4, 28);
          wpx = Math.round(wpx * 2) / 2;
          var hb = Math.round(proc.heat[i] * 24);
          var key = hb * 100 + Math.round(wpx * 2);
          var b = buckets.get(key);
          if (!b) { b = { hb: hb, w: wpx, segs: [] }; buckets.set(key, b); }
          b.segs.push(prevX, prevY, x, y);
        }
        prevX = x; prevY = y; prevZ = z;
      }
      // 마지막 조각: i0 → 현재 위치
      if (cur && !isNaN(prevX)) {
        var wpx2 = Math.round(clamp(13000 / ((cur.zc + prevZ) / 2), 4, 28) * 2) / 2;
        var hb2 = Math.round(proc.heat[i0] * 24);
        var key2 = hb2 * 100 + Math.round(wpx2 * 2);
        var b2 = buckets.get(key2);
        if (!b2) { b2 = { hb: hb2, w: wpx2, segs: [] }; buckets.set(key2, b2); }
        b2.segs.push(prevX, prevY, cur.x, cur.y);
      }

      ctx.save();
      ctx.lineJoin = 'round'; ctx.lineCap = 'round';
      // 글로우
      buckets.forEach(function (b) {
        var col = RR.rampColor(b.hb / 24);
        ctx.strokeStyle = RR.rgb(col, 0.26); ctx.lineWidth = b.w * 2.0;
        ctx.beginPath();
        for (var k = 0; k < b.segs.length; k += 4) { ctx.moveTo(b.segs[k], b.segs[k + 1]); ctx.lineTo(b.segs[k + 2], b.segs[k + 3]); }
        ctx.stroke();
      });
      // 본선
      buckets.forEach(function (b) {
        var col = RR.rampColor(b.hb / 24);
        ctx.strokeStyle = RR.rgb(col, 0.96); ctx.lineWidth = b.w;
        ctx.beginPath();
        for (var k = 0; k < b.segs.length; k += 4) { ctx.moveTo(b.segs[k], b.segs[k + 1]); ctx.lineTo(b.segs[k + 2], b.segs[k + 3]); }
        ctx.stroke();
      });
      ctx.restore();

      // ③ S / F / km 배지
      drawBadge(cam, X[0], Y[0], 'S', '#25d07a', '#04301c', 0);
      drawBadge(cam, X[T], Y[T], 'F', '#ff4d6d', '#3a0612', 0);
      for (var m = 0; m < proc.kmMarks.length; m++) {
        var km = proc.kmMarks[m];
        if (km.t > T) continue;
        drawKmBadge(cam, X[km.t], Y[km.t], km.km);
      }

      // ④ 현재 위치 화살표 + 펄스
      if (cur) {
        var ahead = Math.min(T, i0 + 3);
        var nx = X[ahead], ny = Y[ahead];
        if (ahead === i0) { nx = X[Math.max(0, i0 - 3)]; ny = Y[Math.max(0, i0 - 3)]; }
        var pa = RR.camMath.project(cam, nx, ny, 0, W, H);
        var ang = pa ? Math.atan2(pa.y - cur.y, pa.x - cur.x) + Math.PI / 2 : 0;
        var ph = (timeAnim * 0.9) % 1;
        ctx.save();
        ctx.translate(cur.x, cur.y);
        // 펄스 링
        ctx.beginPath(); ctx.arc(0, 0, 20 + ph * 30, 0, Math.PI * 2);
        ctx.strokeStyle = 'rgba(255,255,255,' + (0.6 * (1 - ph)) + ')'; ctx.lineWidth = 3.5; ctx.stroke();
        ctx.beginPath(); ctx.arc(0, 0, 19, 0, Math.PI * 2); ctx.fillStyle = 'rgba(10,15,20,0.5)'; ctx.fill();
        ctx.rotate(ang);
        ctx.shadowColor = 'rgba(0,0,0,0.7)'; ctx.shadowBlur = 12; ctx.shadowOffsetY = 2;
        ctx.beginPath();
        ctx.moveTo(0, -25); ctx.lineTo(17, 17); ctx.lineTo(0, 8); ctx.lineTo(-17, 17); ctx.closePath();
        ctx.fillStyle = '#ffffff'; ctx.fill();
        ctx.shadowColor = 'transparent'; ctx.shadowBlur = 0; ctx.shadowOffsetY = 0;
        ctx.strokeStyle = 'rgba(15,25,35,0.55)'; ctx.lineWidth = 1.5; ctx.stroke();
        ctx.restore();
      }
    }

    function drawBadge(cam, x, y, label, fill, color, dy) {
      var pr = RR.camMath.project(cam, x, y, 0, W, H);
      if (!pr || pr.x < -40 || pr.x > W + 40 || pr.y < -40 || pr.y > H + 40) return;
      var sc = clamp(1600 / pr.zc, 0.72, 1.25);
      var r = 14 * sc;
      ctx.save();
      ctx.beginPath(); ctx.arc(pr.x, pr.y, r, 0, Math.PI * 2);
      ctx.fillStyle = fill; ctx.fill();
      ctx.lineWidth = 2.5 * sc; ctx.strokeStyle = 'rgba(255,255,255,0.92)'; ctx.stroke();
      ctx.fillStyle = color; ctx.font = '800 ' + Math.round(16 * sc) + 'px ' + FONT;
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText(label, pr.x, pr.y + 1 * sc);
      ctx.restore();
    }
    function drawKmBadge(cam, x, y, n) {
      var pr = RR.camMath.project(cam, x, y, 0, W, H);
      if (!pr || pr.x < -40 || pr.x > W + 40 || pr.y < -40 || pr.y > H + 40) return;
      var sc = clamp(1700 / pr.zc, 0.7, 1.15);
      var r = 13 * sc;
      ctx.save();
      ctx.beginPath(); ctx.arc(pr.x, pr.y, r, 0, Math.PI * 2);
      ctx.fillStyle = 'rgba(12,18,24,0.88)'; ctx.fill();
      ctx.lineWidth = 2.2 * sc; ctx.strokeStyle = 'rgba(255,255,255,0.88)'; ctx.stroke();
      ctx.fillStyle = '#ffffff'; ctx.font = '800 ' + Math.round(15 * sc) + 'px ' + FONT;
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText(String(n), pr.x, pr.y + 1 * sc);
      ctx.restore();
    }

    /* ── HUD ─────────────────────────────────────────────────── */
    function lastValid(arr, i, lim) {
      for (var k = i; k >= Math.max(0, i - (lim || 90)); k--) if (arr[k] > 0) return arr[k];
      return 0;
    }

    function hudCells(t, idx) {
      var s = proc.summary, sp = proc.sport, T = proc.T;
      var i = clamp(idx, 0, T);
      var atEnd = t >= T - 0.75;
      var pace = proc.speed[i] > 0.4 ? 1000 / proc.speed[i] : 0;
      if (atEnd && s.avgPaceSec > 0) pace = s.avgPaceSec;
      var kmh = proc.speed[i] * 3.6;
      if (atEnd) kmh = s.avgSpeedKmh;
      var ele = Math.round(proc.ele[i]);
      var cadv = proc.cad[i] > 0 ? proc.cad[i] : lastValid(proc.cad, i, 120);
      var cad = cadv > 0 ? Math.round(cadv) : 0;
      var hrv = proc.hr[i] > 0 ? proc.hr[i] : lastValid(proc.hr, i, 120);
      var hr = hrv > 0 ? Math.round(hrv) : 0;
      var gain = Math.round(proc.gainCum ? proc.gainCum[i] : 0);
      var dist = RR.km2(proc.dist[i]);
      var elapsed = RR.fmtClock(t, T >= 3600);
      var cells;
      if (sp === 'bike') {
        cells = [
          { v: dist, u: 'km', l: '누적 거리' },
          { v: kmh > 0.5 ? kmh.toFixed(1) : '0.0', u: 'km/h', l: '현재 속도', c: COL.teal },
          { v: elapsed, u: '', l: '경과 시간' },
          { v: String(ele), u: 'm', l: '현재 고도' },
          { v: String(gain), u: 'm', l: '누적 상승' },
          { v: hr ? String(hr) : '—', u: hr ? 'bpm' : '', l: '심박', c: COL.hr }
        ];
      } else if (sp === 'hike') {
        cells = [
          { v: dist, u: 'km', l: '누적 거리' },
          { v: String(gain), u: 'm', l: '누적 상승' },
          { v: elapsed, u: '', l: '경과 시간' },
          { v: String(ele), u: 'm', l: '현재 고도' },
          { v: pace ? RR.fmtPace(pace) : '—', u: pace ? '/km' : '', l: '현재 페이스', c: COL.teal },
          { v: hr ? String(hr) : '—', u: hr ? 'bpm' : '', l: '심박', c: COL.hr }
        ];
      } else {
        cells = [
          { v: dist, u: 'km', l: '누적 거리' },
          { v: pace ? RR.fmtPace(pace) : '—', u: pace ? '/km' : '', l: '현재 페이스', c: COL.teal },
          { v: elapsed, u: '', l: '경과 시간' },
          { v: String(ele), u: 'm', l: '현재 고도' },
          { v: cad ? String(cad) : '—', u: cad ? 'spm' : '', l: '케이던스' },
          { v: hr ? String(hr) : '—', u: hr ? 'bpm' : '', l: '심박', c: COL.hr }
        ];
      }
      return cells;
    }

    /* 유리 패널 뒤에 깔 흐린 지도 — 패널이 여러 개여도 프레임마다 한 번만 블러한다 */
    function blurSnapshot() {
      if (!blurOK || !map.ok) return false;
      if (!blurCv) { blurCv = document.createElement('canvas'); blurCv.width = W; blurCv.height = H; blurCtx = blurCv.getContext('2d'); }
      if (blurStamp !== frameStamp) {
        blurCtx.clearRect(0, 0, W, H);
        blurCtx.filter = 'blur(14px)';
        blurCtx.drawImage(glCanvas, 0, 0);
        blurCtx.filter = 'none';
        blurStamp = frameStamp;
      }
      return true;
    }

    function glass(x, y, w, h, r, alpha) {
      ctx.save();
      rr(ctx, x, y, w, h, r); ctx.clip();
      if (blurOK && map.ok && blurSnapshot()) ctx.drawImage(blurCv, 0, 0);
      ctx.fillStyle = 'rgba(9,13,18,' + alpha + ')';
      ctx.fillRect(x, y, w, h);
      ctx.restore();
      ctx.save();
      rr(ctx, x + 0.75, y + 0.75, w - 1.5, h - 1.5, r);
      ctx.strokeStyle = 'rgba(255,255,255,0.13)'; ctx.lineWidth = 1.5; ctx.stroke();
      ctx.restore();
    }

    function drawValUnit(v, u, cx, base, size, color, unitColor) {
      ctx.textBaseline = 'alphabetic';
      ctx.font = '800 ' + size + 'px ' + FONT;
      var w1 = ctx.measureText(v).width;
      ctx.font = '500 ' + Math.round(size * 0.44) + 'px ' + FONT;
      var w2 = u ? ctx.measureText(u).width + 7 : 0;
      var x = cx - (w1 + w2) / 2;
      ctx.textAlign = 'left';
      ctx.fillStyle = color; ctx.font = '800 ' + size + 'px ' + FONT;
      ctx.fillText(v, x, base);
      if (u) { ctx.fillStyle = unitColor || COL.soft; ctx.font = '500 ' + Math.round(size * 0.44) + 'px ' + FONT; ctx.fillText(u, x + w1 + 7, base); }
    }

    function drawHud(cam, t, idx, routeT) {
      // 제목
      var title = (meta.title || '운동 기록') + (meta.sourceLabel ? ' · ' + meta.sourceLabel : '');
      ctx.save();
      ctx.fillStyle = COL.teal; rr(ctx, 24, 34, 7, 32, 3.5); ctx.fill();
      ctx.font = '700 27px ' + FONT; ctx.fillStyle = '#ffffff'; ctx.textAlign = 'left'; ctx.textBaseline = 'alphabetic';
      var tt = title;
      var maxW = W - 60;
      while (ctx.measureText(tt).width > maxW && tt.length > 4) tt = tt.slice(0, -2);
      if (tt !== title) tt = tt.replace(/\s*·\s*$/, '') + '…';
      ctx.fillText(tt, 42, 60);
      ctx.restore();

      // HUD 카드
      var hx = 20, hy = 80, hw = 680, hh = 190;
      glass(hx, hy, hw, hh, 26, 0.62);
      var cells = hudCells(t, idx);
      var cols = [128, 360, 592];
      for (var k = 0; k < 6; k++) {
        var row = k < 3 ? 0 : 1, col = k % 3;
        var cell = cells[k];
        var base = row === 0 ? 140 : 226;
        drawValUnit(cell.v, cell.u, cols[col], base, 46, cell.c || '#ffffff', COL.soft);
        ctx.font = '500 19px ' + FONT; ctx.fillStyle = 'rgba(255,255,255,0.55)'; ctx.textAlign = 'center';
        ctx.fillText(cell.l, cols[col], base + 30);
      }
      // 구분선
      ctx.strokeStyle = 'rgba(255,255,255,0.09)'; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.moveTo(hx + 46, hy + 100); ctx.lineTo(hx + hw - 46, hy + 100); ctx.stroke();

      // 스케일 바
      drawScaleBar(cam, 26, 280);
    }

    function drawScaleBar(cam, x, y) {
      var g = RR.camMath.unprojectGround(cam, W / 2, H * 0.5, W, H);
      var mpp;
      if (g) {
        var dx = g.x - cam.eye[0], dy = g.y - cam.eye[1], dz = -cam.eye[2];
        var b = RR.camMath.basis(cam);
        var zc = dx * b.f[0] + dy * b.f[1] + dz * b.f[2];
        mpp = zc / RR.camMath.focal(cam, H);
      } else mpp = cam.eye[2] / 2000;
      var nice = [5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000];
      var pick = nice[0];
      for (var i = 0; i < nice.length; i++) { if (nice[i] / mpp <= 118) pick = nice[i]; }
      var len = clamp(pick / mpp, 16, 120);
      var label = pick >= 1000 ? (pick / 1000) + ' km' : pick + ' m';
      var w = len + 58;
      ctx.save();
      rr(ctx, x, y, w, 36, 18); ctx.fillStyle = 'rgba(8,12,16,0.72)'; ctx.fill();
      ctx.strokeStyle = 'rgba(255,255,255,0.10)'; ctx.lineWidth = 1; ctx.stroke();
      // 눈금 막대
      ctx.strokeStyle = '#ffffff'; ctx.lineWidth = 3; ctx.lineCap = 'round';
      ctx.beginPath();
      ctx.moveTo(x + 14, y + 18); ctx.lineTo(x + 14 + len, y + 18);
      ctx.moveTo(x + 14, y + 10); ctx.lineTo(x + 14, y + 26);
      ctx.moveTo(x + 14 + len, y + 10); ctx.lineTo(x + 14 + len, y + 26);
      ctx.stroke();
      ctx.font = '700 17px ' + FONT; ctx.fillStyle = '#ffffff'; ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
      ctx.fillText(label, x + 14 + len + 10, y + 19);
      ctx.restore();
    }

    /* ── 그래프 ─────────────────────────────────────────────── */
    function drawGraph(t, idx, routeT) {
      var T = proc.T, ch = proc.chart, B = ch.n, sp = proc.sport;
      var gx = 20, gy = GRAPH_Y, gw = 680, gh = 252;
      glass(gx, gy, gw, gh, 24, 0.78);

      // 범례
      ctx.textBaseline = 'middle';
      ctx.strokeStyle = '#ffffff'; ctx.lineWidth = 3; ctx.lineCap = 'round';
      ctx.beginPath(); ctx.moveTo(42, gy + 30); ctx.lineTo(62, gy + 30); ctx.stroke();
      ctx.font = '600 17px ' + FONT; ctx.fillStyle = 'rgba(255,255,255,0.78)'; ctx.textAlign = 'left';
      ctx.fillText('고도 (m)', 70, gy + 31);
      ctx.strokeStyle = COL.teal; ctx.beginPath(); ctx.moveTo(168, gy + 30); ctx.lineTo(188, gy + 30); ctx.stroke();
      ctx.fillStyle = 'rgba(255,255,255,0.78)';
      ctx.fillText(RR.SPORTS[sp].graphLegend, 196, gy + 31);
      ctx.textAlign = 'right'; ctx.font = '700 19px ' + FONT; ctx.fillStyle = '#ffffff';
      var timeTxt = RR.fmtClock(Math.min(t, T), T >= 3600) + ' / ' + RR.fmtClock(proc.summary.durationSec, proc.summary.durationSec >= 3600);
      ctx.fillText(timeTxt, gx + gw - 22, gy + 31);

      // 차트 영역
      var cx0 = 46, cx1 = gx + gw - 22, cy0 = gy + 56, cy1 = gy + 204;
      var wpx = cx1 - cx0, hpx = cy1 - cy0;

      // 값 범위 (속도 기준, 위로 갈수록 빠름)
      var vals = [];
      for (var i = 0; i < B; i++) if (ch.val[i] > 0.35) vals.push(ch.val[i]);
      vals.sort(function (a, b) { return a - b; });
      var lo = vals.length ? vals[Math.floor(vals.length * 0.04)] : 0;
      var hi = vals.length ? vals[Math.floor(vals.length * 0.985)] : 1;
      if (hi - lo < 0.3) { hi = lo + 0.3; }
      var pad = (hi - lo) * 0.16;
      lo = Math.max(0, lo - pad); hi = hi + pad;

      var eMin = Infinity, eMax = -Infinity;
      for (i = 0; i < B; i++) { if (ch.ele[i] < eMin) eMin = ch.ele[i]; if (ch.ele[i] > eMax) eMax = ch.ele[i]; }
      if (eMax - eMin < 1) { eMax = eMin + 1; }
      var ePad = (eMax - eMin) * 0.25;

      var playB = clamp(routeT, 0, 1) * (B - 1);
      var Xp = function (k) { return cx0 + (k / (B - 1)) * wpx; };
      var Yv = function (v) { return cy1 - clamp((v - lo) / (hi - lo), 0, 1.05) * hpx; };
      var Ye = function (e) { return cy1 - clamp((e - (eMin - ePad * 0.2)) / ((eMax + ePad) - (eMin - ePad * 0.2)), 0, 1) * hpx; };

      // 고도 아래 옅은 채움
      ctx.save();
      ctx.beginPath();
      ctx.moveTo(Xp(0), cy1);
      for (i = 0; i < B; i++) ctx.lineTo(Xp(i), Ye(ch.ele[i]));
      ctx.lineTo(Xp(B - 1), cy1); ctx.closePath();
      var gf = ctx.createLinearGradient(0, cy0, 0, cy1);
      gf.addColorStop(0, 'rgba(255,255,255,0.13)'); gf.addColorStop(1, 'rgba(255,255,255,0.01)');
      ctx.fillStyle = gf; ctx.fill();
      ctx.restore();

      // 속도(페이스) 선 — 지나온 부분 색상, 남은 부분 회색
      var lp = new Path2D();
      for (i = 0; i < B; i++) { var xx = Xp(i), yy = Yv(ch.val[i]); if (i === 0) lp.moveTo(xx, yy); else lp.lineTo(xx, yy); }
      ctx.save(); ctx.lineJoin = 'round'; ctx.lineCap = 'round';
      ctx.strokeStyle = 'rgba(255,255,255,0.22)'; ctx.lineWidth = 2.6; ctx.stroke(lp);
      ctx.restore();

      // 지나온 선: 색 구간별로 나눠 그린다 (굵기 3)
      ctx.save(); ctx.lineJoin = 'round'; ctx.lineCap = 'round'; ctx.lineWidth = 3.4;
      var segStart = 0;
      function strokeRange(a, b, color) {
        if (b <= a) return;
        ctx.beginPath();
        ctx.moveTo(Xp(a), Yv(ch.val[a]));
        for (var k = a + 1; k <= b; k++) ctx.lineTo(Xp(k), Yv(ch.val[k]));
        ctx.strokeStyle = color; ctx.stroke();
      }
      var curB = Math.floor(playB);
      var k0 = 0;
      for (var q = 1; q <= curB; q++) {
        if (Math.round(ch.heat[q] * 12) !== Math.round(ch.heat[q - 1] * 12) || q === curB) {
          strokeRange(k0, q, RR.rgb(RR.rampColor((ch.heat[k0] + ch.heat[q]) / 2)) );
          k0 = q;
        }
      }
      ctx.restore();

      // 고도 선 (지나온 부분 흰색, 남은 부분 희미)
      ctx.save(); ctx.lineJoin = 'round'; ctx.lineCap = 'round'; ctx.lineWidth = 2.8;
      ctx.beginPath();
      for (i = 0; i <= Math.min(B - 1, Math.ceil(playB)); i++) { if (i === 0) ctx.moveTo(Xp(i), Ye(ch.ele[i])); else ctx.lineTo(Xp(i), Ye(ch.ele[i])); }
      ctx.strokeStyle = 'rgba(255,255,255,0.95)'; ctx.stroke();
      if (playB < B - 1) {
        ctx.beginPath();
        ctx.moveTo(Xp(Math.ceil(playB)), Ye(ch.ele[Math.min(B - 1, Math.ceil(playB))]));
        for (i = Math.ceil(playB) + 1; i < B; i++) ctx.lineTo(Xp(i), Ye(ch.ele[i]));
        ctx.strokeStyle = 'rgba(255,255,255,0.34)'; ctx.stroke();
      }
      ctx.restore();

      // 재생 헤드
      if (playB > 0 && playB < B - 1) {
        var px = Xp(playB);
        ctx.save();
        ctx.strokeStyle = 'rgba(255,255,255,0.92)'; ctx.lineWidth = 2.2;
        ctx.beginPath(); ctx.moveTo(px, cy0); ctx.lineTo(px, cy1 + 6); ctx.stroke();
        var bi = Math.min(B - 1, Math.round(playB));
        ctx.beginPath(); ctx.arc(px, Ye(ch.ele[bi]), 5.5, 0, Math.PI * 2); ctx.fillStyle = '#ffffff'; ctx.fill();
        ctx.beginPath(); ctx.arc(px, Yv(ch.val[bi]), 4.5, 0, Math.PI * 2); ctx.fillStyle = RR.rgb(RR.rampColor(ch.heat[bi])); ctx.fill();
        ctx.restore();
      }

      // x축 시간 눈금
      var dur = proc.summary.durationSec;
      var stepS = dur <= 600 ? 60 : dur <= 1800 ? 300 : dur <= 3600 ? 300 : 600;
      if (dur <= 180) stepS = 30;
      ctx.font = '500 15px ' + FONT; ctx.fillStyle = 'rgba(255,255,255,0.42)'; ctx.textBaseline = 'alphabetic';
      for (var ts = 0; ts <= dur + 0.5; ts += stepS) {
        var f2 = dur > 0 ? ts / dur : 0;
        var pos = cx0 + f2 * wpx;
        var txt = RR.fmtClock(ts, false);
        if (ts === 0) { ctx.textAlign = 'left'; }
        else if (ts + stepS > dur) { ctx.textAlign = 'left'; }
        else ctx.textAlign = 'center';
        ctx.fillText(txt, pos, gy + 226);
      }
    }

    /* ── 완주 요약 카드 ─────────────────────────────────────── */
    function summarySpec() {
      var s = proc.summary, sp = proc.sport;
      var paceStr = RR.fmtPace(s.avgPaceSec, true), bestStr = RR.fmtPace(s.bestPaceSec, true);
      var big, gridA = [], gridB = [];
      var hrCell = s.avgHr > 0 ? { v: String(Math.round(s.avgHr)), u: 'bpm', l1: '평균 심박', l2: '최대 ' + Math.round(s.maxHr) + ' bpm' } : null;
      var cadCell = s.avgCad > 0 ? { v: String(Math.round(s.avgCad)), u: sp === 'bike' ? 'rpm' : 'spm', l1: '평균 케이던스', l2: '최대 ' + Math.round(s.maxCad) + (sp === 'bike' ? ' rpm' : ' spm') } : null;
      var eleCell = { v: Math.round(s.eleMin) + '~' + Math.round(s.eleMax), u: 'm', l1: '고도', l2: '누적 상승 +' + Math.round(s.elevGain) + ' m' };
      var calCell = { v: RR.fmtInt(s.calories), u: 'kcal', l1: '칼로리', l2: s.calEst ? '예상 칼로리' : '운동 칼로리' };
      var stepCell = s.steps > 0 ? { v: RR.fmtInt(s.steps), u: '걸음', l1: '걸음', l2: s.stepEst ? '케이던스로 계산' : '걸음 수' } : null;
      var vo2Cell = s.vo2 > 0 ? { v: 'VO₂ max ' + s.vo2, u: '', l1: '최대 산소 섭취량', l2: '' } : null;
      var spdCell = { v: s.avgSpeedKmh.toFixed(1), u: 'km/h', l1: '평균 속도', l2: '최고 ' + s.maxSpeedKmh.toFixed(1) + ' km/h' };

      if (sp === 'bike') {
        big = [
          { v: RR.fmtKm(s.distanceM), u: 'km', l: '총 거리' },
          { v: RR.fmtClock(s.durationSec, s.durationSec >= 3600), u: '', l: '운동 시간' },
          { v: s.avgSpeedKmh.toFixed(1), u: 'km/h', l: '평균 속도 · 최고 ' + s.maxSpeedKmh.toFixed(1), c: COL.teal }
        ];
        gridA = [hrCell, cadCell, eleCell, calCell];
        gridB = [{ v: paceStr, u: '/km', l1: '평균 페이스', l2: '최고 ' + bestStr }, vo2Cell, spdCell];
      } else if (sp === 'hike') {
        big = [
          { v: RR.fmtKm(s.distanceM), u: 'km', l: '총 거리' },
          { v: RR.fmtClock(s.durationSec, s.durationSec >= 3600), u: '', l: '운동 시간' },
          { v: paceStr, u: '/km', l: '평균 페이스 · 최고 ' + bestStr, c: COL.teal }
        ];
        gridA = [hrCell, { v: '+' + Math.round(s.elevGain), u: 'm', l1: '누적 상승', l2: '최고 고도 ' + Math.round(s.eleMax) + ' m' }, eleCell, calCell];
        gridB = [stepCell, spdCell, vo2Cell];
      } else {
        big = [
          { v: RR.fmtKm(s.distanceM), u: 'km', l: '총 거리' },
          { v: RR.fmtClock(s.durationSec, s.durationSec >= 3600), u: '', l: '운동 시간' },
          { v: paceStr, u: '/km', l: '평균 페이스 · 최고 ' + bestStr, c: COL.teal }
        ];
        gridA = [hrCell, cadCell, eleCell, calCell];
        gridB = [stepCell, vo2Cell, spdCell];
      }
      gridA = gridA.filter(Boolean); gridB = gridB.filter(Boolean);
      return { big: big, gridA: gridA, gridB: gridB };
    }

    function drawSummaryCard(cardT) {
      var s = proc.summary;
      var a = smooth(Math.min(1, cardT * 2.2));
      var slide = (1 - smooth(Math.min(1, cardT * 1.8))) * 28;
      var cx = 20, cy = 668 + slide, cw = 680, chh = 318;
      ctx.save();
      ctx.globalAlpha = a;
      glass(cx, cy, cw, chh, 26, 0.80);

      // 완주 배지 + 제목 + 출발 시각
      rr(ctx, cx + 24, cy + 18, 94, 42, 21); ctx.fillStyle = COL.teal; ctx.fill();
      ctx.font = '800 22px ' + FONT; ctx.fillStyle = '#04261b'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText('완주', cx + 71, cy + 40);
      ctx.textAlign = 'left'; ctx.fillStyle = '#ffffff'; ctx.font = '700 26px ' + FONT; ctx.textBaseline = 'alphabetic';
      var title = meta.title || '운동 기록';
      var tw = ctx.measureText(title).width;
      var maxTw = cw - 94 - 24 - 150;
      if (tw > maxTw) { while (tw > maxTw && title.length > 4) { title = title.slice(0, -2); tw = ctx.measureText(title + '…').width; } title += '…'; }
      ctx.fillText(title, cx + 134, cy + 47);
      ctx.font = '500 18px ' + FONT; ctx.fillStyle = COL.soft; ctx.textAlign = 'right';
      ctx.fillText('출발 ' + RR.hhmm(s.startedAtMs), cx + cw - 24, cy + 46);

      // 큰 지표 3개
      var spec = summarySpec();
      var bx = [cx + 44, cx + 322, cx + cw - 26];
      var aligns = ['left', 'center', 'right'];
      for (var i = 0; i < 3; i++) {
        var b = spec.big[i];
        var base = cy + 118;
        ctx.textBaseline = 'alphabetic';
        var vFont = '800 50px ' + FONT, uFont = '500 22px ' + FONT;
        ctx.font = vFont; var vw = ctx.measureText(b.v).width;
        ctx.font = uFont; var uw = b.u ? ctx.measureText(b.u).width + 8 : 0;
        var x = aligns[i] === 'left' ? bx[i] : aligns[i] === 'right' ? bx[i] - vw - uw : bx[i] - (vw + uw) / 2;
        ctx.textAlign = 'left';
        ctx.font = vFont; ctx.fillStyle = b.c || '#ffffff'; ctx.fillText(b.v, x, base);
        if (b.u) { ctx.font = uFont; ctx.fillStyle = COL.soft; ctx.fillText(b.u, x + vw + 8, base); }
        ctx.font = '500 16px ' + FONT; ctx.fillStyle = 'rgba(255,255,255,0.55)';
        ctx.textAlign = aligns[i] === 'left' ? 'left' : aligns[i] === 'right' ? 'right' : 'center';
        ctx.fillText(b.l, aligns[i] === 'left' ? bx[i] : aligns[i] === 'right' ? bx[i] : bx[i], base + 25);
      }
      // 구분선
      ctx.strokeStyle = 'rgba(255,255,255,0.09)'; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.moveTo(cx + 30, cy + 158); ctx.lineTo(cx + cw - 30, cy + 158); ctx.stroke();

      // 격자 (4열)
      var colW = (cw - 40) / 4;
      function drawRow(cells, baseY) {
        for (var k = 0; k < cells.length; k++) {
          var c2 = cells[k]; if (!c2) continue;
          var ccx = cx + 20 + colW * k + colW / 2;
          drawValUnit(c2.v, c2.u, ccx, baseY, 25, '#ffffff', COL.soft);
          ctx.textAlign = 'center'; ctx.textBaseline = 'alphabetic';
          if (c2.l1) { ctx.font = '500 15px ' + FONT; ctx.fillStyle = 'rgba(255,255,255,0.55)'; ctx.fillText(c2.l1, ccx, baseY + 21); }
          if (c2.l2) { ctx.font = '400 14px ' + FONT; ctx.fillStyle = 'rgba(255,255,255,0.40)'; ctx.fillText(c2.l2, ccx, baseY + 38); }
        }
      }
      drawRow(spec.gridA, cy + 192);
      drawRow(spec.gridB, cy + 266);
      ctx.restore();
    }

    /* ── 재생 루프 ─────────────────────────────────────────── */
    function emit(ev) { if (opts.onState) opts.onState(publicState(), ev); }
    function publicState() {
      var tm = timing();
      var routeT = clamp(state.p / tm.routeFrac, 0, 1);
      return {
        p: state.p, playing: state.playing, D: state.D, camMode: state.camMode,
        recording: state.recording, recP: state.recP,
        routeT: routeT, workoutT: routeT * (proc ? proc.T : 0), T: proc ? proc.T : 0,
        ended: state.p >= 1, mp4: RR.videoFormatInfo().mp4
      };
    }

    function frame(now) {
      if (!active) { rafId = 0; return; }
      rafId = requestAnimationFrame(frame);
      if (!proc) return;
      var dt = lastNow ? Math.min(0.12, (now - lastNow) / 1000) : 0.016;
      lastNow = now;
      if (state.recording) {
        var el = (now - recStart) / 1000;
        state.p = clamp(el / state.D, 0, 1);
        state.recP = state.p;
        render(state.p, 1 / 30);
        if (state.p >= 1 && !recStopping) {
          if (!recStopAt) recStopAt = now;
          if (now - recStopAt > 350) finishRecord();
        }
        emit('rec');
        return;
      }
      if (state.playing) {
        state.p += dt / state.D;
        if (state.p >= 1) { state.p = 1; state.playing = false; render(1, dt); emit('ended'); return; }
        emit('tick');
      }
      render(state.p, dt);
    }
    var recStopAt = 0;

    function start() {
      active = true;
      if (!rafId) { lastNow = 0; rafId = requestAnimationFrame(frame); }
    }
    function stop() {
      active = false;
      if (rafId) { cancelAnimationFrame(rafId); rafId = 0; }
    }

    /* ── 영상 저장 ─────────────────────────────────────────── */
    function startRecord() {
      if (!proc || state.recording) return false;
      var info = RR.videoFormatInfo();
      if (!info.supported || !canvas.captureStream) { if (opts.onToast) opts.onToast('이 브라우저는 영상 저장(MediaRecorder)을 지원하지 않아요', 'warn'); return false; }
      recMime = info.mime;
      var stream = canvas.captureStream(30);
      var mimeBase = info.mime.split(';')[0];
      try {
        // 720×1280 30fps — 글자·그래프까지 또렷하게: 12 Mbps (H.264 High/Main, 없으면 VP9/VP8)
        recorder = new MediaRecorder(stream, { mimeType: info.mime, videoBitsPerSecond: 12 * 1000 * 1000 });
      } catch (e) {
        try { recorder = new MediaRecorder(stream, { mimeType: mimeBase }); } catch (e2) {
          if (opts.onToast) opts.onToast('영상 녹화를 시작하지 못했어요', 'warn');
          return false;
        }
      }
      chunks = [];
      recorder.ondataavailable = function (e) { if (e.data && e.data.size) chunks.push(e.data); };
      recorder.onerror = function (e) { state.recError = (e && e.error && e.error.name) || 'error'; };
      recorder.onstop = function () {
        var type = recMime.indexOf('mp4') >= 0 ? 'video/mp4' : 'video/webm';
        var ext = type === 'video/mp4' ? 'mp4' : 'webm';
        var blob = new Blob(chunks, { type: type });
        state.recording = false; state.recP = 0; recStopping = false; recStopAt = 0;
        recorder = null;
        if (blob.size < 1000) {
          if (opts.onToast) opts.onToast('영상이 비어 있어요. 다시 시도해 주세요.', 'warn');
          emit('record-done');
          return;
        }
        var name = 'run-replay-' + fileStamp() + '-' + (proc.sport) + '.' + ext;
        downloadBlob(blob, name);
        var mb = Math.max(0.1, Math.round(blob.size / 1048576 * 10) / 10);
        if (opts.onToast) opts.onToast(ext.toUpperCase() + ' 영상 저장 완료 (' + mb + 'MB)' + (ext === 'webm' ? ' · 이 브라우저는 WebM으로 저장돼요' : ''), 'ok');
        emit('record-done');
      };
      state.recording = true; state.playing = false; state.recP = 0; state.recError = '';
      state.p = 0; recStart = performance.now(); recStopAt = 0; recStopping = false; yawInit = false; yawSnap = true;
      // 첫 프레임을 먼저 그려 둔 뒤 녹화 시작
      render(0, 0.016);
      try { recorder.start(1000); } catch (e) { state.recording = false; if (opts.onToast) opts.onToast('녹화 시작 실패: ' + e.message, 'warn'); return false; }
      if (opts.onToast) opts.onToast('3D 리플레이 ' + state.D + '초를 녹화합니다. 화면을 끄거나 다른 앱으로 넘어가지 마세요.', 'info');
      emit('record-start');
      return true;
    }
    function finishRecord() {
      if (!recorder || recStopping) return;
      recStopping = true;
      render(1, 1 / 30);
      try { recorder.stop(); } catch (e) {}
    }
    function cancelRecord() {
      if (!recorder) return;
      recStopping = true;
      state.recording = false; state.recP = 0; recStopAt = 0;
      try { recorder.stop(); } catch (e) {}
      if (opts.onToast) opts.onToast('녹화를 취소했어요', 'info');
      emit('record-cancel');
    }
    function downloadBlob(blob, name) {
      // 껍데기 앱(WebView)에서는 기기 다운로드 폴더(Download/RunReplay)에 직접 저장한다
      if (RR.saveBlob && RR.saveBlob(blob, name, function (res) {
        if (opts.onToast) {
          if (res && res.ok) opts.onToast('영상 저장 완료 · ' + res.path, 'ok');
          else opts.onToast('영상을 저장하지 못했어요' + (res && res.message ? ' (' + res.message + ')' : ''), 'warn');
        }
      })) return;
      var url = URL.createObjectURL(blob);
      var a = document.createElement('a');
      a.href = url; a.download = name; a.rel = 'noopener';
      document.body.appendChild(a); a.click();
      setTimeout(function () { try { a.remove(); } catch (e) {} URL.revokeObjectURL(url); }, 60000);
    }
    function fileStamp() {
      var d = new Date();
      function p2(n) { return (n < 10 ? '0' : '') + n; }
      return d.getFullYear() + p2(d.getMonth() + 1) + p2(d.getDate()) + '-' + p2(d.getHours()) + p2(d.getMinutes());
    }

    /* ── 공개 API ─────────────────────────────────────────── */
    var api = {
      setActivity: setActivity,
      setMeta: setMeta,
      start: start,
      stop: stop,
      play: function () {
        if (!proc) return;
        if (state.recording) return;
        if (state.p >= 1) state.p = 0;
        if (!active) start();
        state.playing = true; lastNow = 0;
        emit('play');
      },
      pause: function () { state.playing = false; emit('pause'); },
      toggle: function () { if (state.playing) api.pause(); else api.play(); },
      seek: function (p) {
        state.p = clamp(p, 0, 1); state.playing = false; lastNow = 0; yawSnap = true;
        emit('seek');
      },
      setVideoDur: function (sec) { state.D = sec; if (state.p >= 1) state.p = 1; yawSnap = true; emit('change'); },
      setCameraMode: function (m) { state.camMode = m; emit('change'); },
      setPlaying: function (v) { state.playing = !!v; lastNow = 0; },
      record: startRecord,
      cancelRecord: cancelRecord,
      isRecording: function () { return state.recording; },
      state: publicState,
      renderOnce: function () { if (proc) render(state.p, 0.016); },
      _renderAt: function (p, dt) { state.p = clamp(p, 0, 1); if (proc) render(state.p, dt); },
      redraw: function () { if (proc) { yawSnap = true; render(state.p, 0.016); } },
      hasActivity: function () { return !!proc; },
      mapOk: function () { return map.ok; },
      mapStats: function () { return map.stats(); },
      getCam: function () { return lastCam; },
      _proc: function () { return proc; }
    };
    return api;
  };
})();
