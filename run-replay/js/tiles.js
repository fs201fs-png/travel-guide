/* Run Replay — 3D 위성지도 (Esri World Imagery) 렌더러
 *
 * WebGL 로 지면 평면(타일)을 카메라(위치·방위·피치·화각)에 맞춰 그린다.
 *  · 카메라 좌표계: 로컬 동(x)·북(y)·상(z) 미터
 *  · 지도는 z=0 평면, 결과는 720×1280 glCanvas (메인 2D 캔버스에 drawImage 로 합성)
 *  · 타일은 거리에 따라 줌을 섞어 고르고(z15~18), 메모리 캐시 + (서비스 워커가) Cache Storage 에도 쌓는다
 */
(function () {
  'use strict';
  var RR = (window.RR = window.RR || {});

  var TILE_URL = 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}';

  /* ── 카메라 수학 ───────────────────────────────────────────── */
  var camMath = RR.camMath = {};

  camMath.basis = function (cam) {
    var cy = Math.cos(cam.yaw), sy = Math.sin(cam.yaw);
    var cp = Math.cos(cam.pitch), sp = Math.sin(cam.pitch);
    return { f: [sy * cp, cy * cp, -sp], r: [cy, -sy, 0], u: [sy * sp, cy * sp, cp] };
  };
  camMath.focal = function (cam, H) { return (H / 2) / Math.tan(cam.fov / 2); };

  /* 로컬 미터 (x,y,z) → 화면 픽셀. 카메라 뒤면 null */
  camMath.project = function (cam, x, y, z, W, H) {
    var b = camMath.basis(cam);
    var dx = x - cam.eye[0], dy = y - cam.eye[1], dz = z - cam.eye[2];
    var zc = dx * b.f[0] + dy * b.f[1] + dz * b.f[2];
    if (zc < 1.5) return null;
    var xc = dx * b.r[0] + dy * b.r[1];
    var yc = dx * b.u[0] + dy * b.u[1] + dz * b.u[2];
    var fl = camMath.focal(cam, H);
    return { x: W / 2 + fl * xc / zc, y: H / 2 - fl * yc / zc, zc: zc };
  };

  /* 화면 픽셀 → 지면(z=0) 교점. 하늘을 보면 null */
  camMath.unprojectGround = function (cam, sx, sy, W, H) {
    var b = camMath.basis(cam);
    var fl = camMath.focal(cam, H);
    var a = (sx - W / 2) / fl, c = (H / 2 - sy) / fl;
    var dir = [b.f[0] + b.r[0] * a + b.u[0] * c,
               b.f[1] + b.r[1] * a + b.u[1] * c,
               b.f[2] + b.r[2] * a + b.u[2] * c];
    if (dir[2] >= -1e-6) return null;
    var t = -cam.eye[2] / dir[2];
    if (t <= 0) return null;
    return { x: cam.eye[0] + dir[0] * t, y: cam.eye[1] + dir[1] * t };
  };

  /* WebGL 용 MVP (열 우선 column-major). z_clip=0, w=깊이 */
  camMath.matrix = function (cam, W, H) {
    var b = camMath.basis(cam);
    var fl = camMath.focal(cam, H);
    var kx = fl / (W / 2), ky = fl / (H / 2);
    var e = cam.eye;
    var r = b.r, u = b.u, f = b.f;
    var rd = r[0] * e[0] + r[1] * e[1] + r[2] * e[2];
    var ud = u[0] * e[0] + u[1] * e[1] + u[2] * e[2];
    var fd = f[0] * e[0] + f[1] * e[1] + f[2] * e[2];
    return new Float32Array([
      r[0] * kx, u[0] * ky, 0, f[0],
      r[1] * kx, u[1] * ky, 0, f[1],
      r[2] * kx, u[2] * ky, 0, f[2],
      -rd * kx, -ud * ky, 0, -fd
    ]);
  };

  /* ── 좌표 변환 (로컬 미터 ↔ 위도·경도 ↔ 타일) ─────────────── */
  var world = RR.world = {};
  world.setOrigin = function (lat0, lon0) {
    var phi = lat0 * Math.PI / 180;
    world.lat0 = lat0; world.lon0 = lon0;
    world.KY = 111132.92 - 559.82 * Math.cos(2 * phi) + 1.175 * Math.cos(4 * phi);
    world.KX = 111412.84 * Math.cos(phi) - 93.5 * Math.cos(3 * phi) + 0.118 * Math.cos(5 * phi);
    world.mercScale = 156543.03392 * Math.cos(phi);     // z=0 에서 1px 당 지상 m
  };
  world.toLocal = function (lat, lon) {
    return [(lon - world.lon0) * world.KX, (lat - world.lat0) * world.KY];
  };
  world.tileToLon = function (tx, z) { return tx / Math.pow(2, z) * 360 - 180; };
  world.tileToLat = function (ty, z) {
    var n = Math.PI - 2 * Math.PI * ty / Math.pow(2, z);
    return 180 / Math.PI * Math.atan(0.5 * (Math.exp(n) - Math.exp(-n)));
  };
  world.tileOfLocal = function (x, y, z) {
    var lat = world.lat0 + y / world.KY, lon = world.lon0 + x / world.KX;
    var n = Math.pow(2, z);
    var tx = Math.floor((lon + 180) / 360 * n);
    var lr = lat * Math.PI / 180;
    var ty = Math.floor((1 - Math.log(Math.tan(lr) + 1 / Math.cos(lr)) / Math.PI) / 2 * n);
    return [tx, ty];
  };

  /* ── WebGL 렌더러 ─────────────────────────────────────────── */
  RR.createMapRenderer = function (glCanvas) {
    var W = glCanvas.width, H = glCanvas.height;
    var gl = null;
    try {
      gl = glCanvas.getContext('webgl', { antialias: true, alpha: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' }) ||
           glCanvas.getContext('experimental-webgl');
    } catch (e) { gl = null; }
    if (!gl) return { ok: false, render: function () {}, stats: function () { return { tiles: 0, ready: 0 }; } };

    var vsSrc = 'attribute vec2 aPos; attribute vec2 aUV; uniform mat4 uM; varying vec2 vUV;' +
      'void main(){ vUV = aUV; gl_Position = uM * vec4(aPos, 0.0, 1.0); }';
    var fsSrc = 'precision mediump float; varying vec2 vUV; uniform sampler2D uTex; uniform float uBright;' +
      'void main(){ vec3 c = texture2D(uTex, vUV).rgb; float l = dot(c, vec3(0.299, 0.587, 0.114));' +
      'c = mix(vec3(l), c, 1.24); c = (c - 0.5) * 1.15 + 0.50;' +
      'c = clamp(c, 0.0, 1.0) * uBright; gl_FragColor = vec4(c, 1.0); }';
    var prog = null, loc = null, posBuf = null, uvBuf = null, ctxLost = false;
    var quadPos = new Float32Array(12), quadUV = new Float32Array(12);
    var cache = new Map();       // key → {tex, state(0 loading/1 ready/2 error), last, tries, retryAt}
    var queue = [];              // 지금 화면에 바로 필요한 타일 (높은 우선순위)
    var queueLow = [];           // 앞으로 보일 화면의 타일 미리 받기 (낮은 우선순위)
    var queued = {};             // key → 대기 항목 {z,x,y,key,low}
    var lodMem = new Map();      // key → {s: 분할 여부, f: 프레임}  줌 경계 히스테리시스
    var HYS = 0.32;              // 줌 경계 왕복(깜빡임) 방지 여유 (±log2 줌)
    var PREFETCH_RESERVE = 2;    // 미리 받기용으로 비워 두는 동시 요청 자리
    var frameNo = 0, readyCount = 0, drawnCount = 0, fallbackCount = 0, missingCount = 0, lastZoom = 0, inflight = 0, startedTotal = 0;
    var MAX_TEX = 360, MAX_INFLIGHT = 8;   // v6: 220 → 360 (조상 타일 보호와 함께 넉넉히)
    var ANCESTOR_MAX_Z = 15;               // v6: 이 줌 이하의 저해상도 조상 타일은 캐시 정리에서 절대 지우지 않는다
    var boundTex = null;                   // v6: 같은 텍스처를 연달아 그릴 때 불필요한 bindTexture 를 줄인다
    var lastBase = null;                   // v6: visibleTiles 가 구한 z14 베이스 타일 범위

    function initGL() {
      prog = makeProgram(gl, vsSrc, fsSrc);
      if (!prog) return false;
      gl.useProgram(prog);
      loc = {
        aPos: gl.getAttribLocation(prog, 'aPos'),
        aUV: gl.getAttribLocation(prog, 'aUV'),
        uM: gl.getUniformLocation(prog, 'uM'),
        uTex: gl.getUniformLocation(prog, 'uTex'),
        uBright: gl.getUniformLocation(prog, 'uBright')
      };
      posBuf = gl.createBuffer(); uvBuf = gl.createBuffer();
      gl.disable(gl.DEPTH_TEST);
      gl.disable(gl.BLEND);
      gl.enableVertexAttribArray(loc.aPos);
      gl.enableVertexAttribArray(loc.aUV);
      // v6: 정점 버퍼는 한 번만 할당하고 매 타일은 bufferSubData 로 값만 갱신한다
      gl.bindBuffer(gl.ARRAY_BUFFER, posBuf);
      gl.bufferData(gl.ARRAY_BUFFER, quadPos, gl.DYNAMIC_DRAW);
      gl.vertexAttribPointer(loc.aPos, 2, gl.FLOAT, false, 0, 0);
      gl.bindBuffer(gl.ARRAY_BUFFER, uvBuf);
      gl.bufferData(gl.ARRAY_BUFFER, quadUV, gl.DYNAMIC_DRAW);
      gl.vertexAttribPointer(loc.aUV, 2, gl.FLOAT, false, 0, 0);
      boundTex = null;
      gl.uniform1i(loc.uTex, 0);
      gl.uniform1f(loc.uBright, 1.06);
      return true;
    }
    if (!initGL()) return { ok: false, render: function () {}, stats: function () { return { tiles: 0, ready: 0 }; } };

    // 모바일에서 WebGL 컨텍스트가 잃어버려도(검은 화면 고정) 복구되면 다시 그린다
    glCanvas.addEventListener('webglcontextlost', function (ev) { ev.preventDefault(); ctxLost = true; });
    glCanvas.addEventListener('webglcontextrestored', function () {
      ctxLost = false;
      if (!initGL()) return;
      // 옛 컨텍스트의 텍스처는 모두 무효 → 다시 받아오게 한다 (조상 타일도 drawAncestor 가 다시 요청)
      cache.forEach(function (v) { v.tex = null; v.state = 2; v.tries = 0; v.retryAt = 0; });
      queue.length = 0; queued = {}; inflight = 0;
    });

    function makeProgram(gl, vs, fs) {
      function sh(type, src) {
        var s = gl.createShader(type);
        gl.shaderSource(s, src); gl.compileShader(s);
        if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) { console.warn(gl.getShaderInfoLog(s)); return null; }
        return s;
      }
      var a = sh(gl.VERTEX_SHADER, vs), b = sh(gl.FRAGMENT_SHADER, fs);
      if (!a || !b) return null;
      var p = gl.createProgram();
      gl.attachShader(p, a); gl.attachShader(p, b); gl.linkProgram(p);
      if (!gl.getProgramParameter(p, gl.LINK_STATUS)) { console.warn(gl.getProgramInfoLog(p)); return null; }
      return p;
    }

    function tileKey(z, x, y) { return z + '/' + x + '/' + y; }

    function requestTile(z, x, y, low) {
      if (z < 2 || z > 19) return;
      var n = Math.pow(2, z);
      if (x < 0 || y < 0 || x >= n || y >= n) return;
      var key = tileKey(z, x, y);
      var q = queued[key];
      if (q) {
        // 미리 받기로 대기 중이던 타일이 이제 바로 필요해지면 높은 우선순위로 올린다
        if (!low && q.low) {
          q.low = false;
          var qi = queueLow.indexOf(q);
          if (qi >= 0) queueLow.splice(qi, 1);
          queue.push(q);
        }
        return;
      }
      var e = cache.get(key);
      if (e && (e.state === 0 || e.state === 1)) return;
      var it = { z: z, x: x, y: y, key: key, low: !!low };
      queued[key] = it;
      if (low) queueLow.push(it); else queue.push(it);
    }

    function startLoad(item) {
      var img = new Image();
      img.crossOrigin = 'anonymous';
      img.decoding = 'async';
      var prev = cache.get(item.key);
      var entry = { tex: prev ? prev.tex : null, state: 0, last: frameNo, tries: (prev ? prev.tries : 0) + 1, retryAt: 0, z: item.z };
      cache.set(item.key, entry);
      inflight++; startedTotal++;
      img.onload = function () {
        inflight--;
        try {
          var tex = gl.createTexture();
          gl.bindTexture(gl.TEXTURE_2D, tex);
          boundTex = null;   // 텍스처 결합이 바뀌었으니 다음 drawQuad 에서 다시 결합
          gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
          gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
          gl.generateMipmap(gl.TEXTURE_2D);
          entry.tex = tex; entry.state = 1;
        } catch (e) { entry.state = 2; entry.retryAt = frameNo + 120; }
      };
      img.onerror = function () { inflight--; entry.state = 2; entry.retryAt = frameNo + 150; };
      img.src = TILE_URL.replace('{z}', item.z).replace('{y}', item.y).replace('{x}', item.x);
    }

    /* 타일 하나의 지면 사각형(로컬 미터) */
    function tileRect(z, x, y) {
      var n = Math.pow(2, z);
      var lonL = x / n * 360 - 180, lonR = (x + 1) / n * 360 - 180;
      var latT = world.tileToLat(y, z), latB = world.tileToLat(y + 1, z);
      var a = world.toLocal(latB, lonL), b = world.toLocal(latT, lonR);
      return { x0: a[0], y0: a[1], x1: b[0], y1: b[1] };
    }

    function drawQuad(r, u0, v0, uw, vh, tex) {
      quadPos[0] = r.x0; quadPos[1] = r.y0; quadPos[2] = r.x1; quadPos[3] = r.y0; quadPos[4] = r.x1; quadPos[5] = r.y1;
      quadPos[6] = r.x0; quadPos[7] = r.y0; quadPos[8] = r.x1; quadPos[9] = r.y1; quadPos[10] = r.x0; quadPos[11] = r.y1;
      quadUV[0] = u0; quadUV[1] = v0 + vh; quadUV[2] = u0 + uw; quadUV[3] = v0 + vh; quadUV[4] = u0 + uw; quadUV[5] = v0;
      quadUV[6] = u0; quadUV[7] = v0 + vh; quadUV[8] = u0 + uw; quadUV[9] = v0; quadUV[10] = u0; quadUV[11] = v0;
      if (tex !== boundTex) { gl.bindTexture(gl.TEXTURE_2D, tex); boundTex = tex; }
      // v6: 버퍼 재할당(bufferData) 대신 미리 잡아 둔 버퍼에 값만 넣는다(bufferSubData)
      gl.bindBuffer(gl.ARRAY_BUFFER, posBuf);
      gl.bufferSubData(gl.ARRAY_BUFFER, 0, quadPos);
      gl.bindBuffer(gl.ARRAY_BUFFER, uvBuf);
      gl.bufferSubData(gl.ARRAY_BUFFER, 0, quadUV);
      gl.drawArrays(gl.TRIANGLES, 0, 6);
    }

    /* 아직 안 온 타일은 조상 타일의 '해당 구역'으로 타일 자신의 사각형 안에만 덮는다.
       (예전에는 부모의 전체 사각형에 아이 구역을 늘려 그려서, 엉뚱하게 확대된 블록이
        이웃 타일 위까지 덮쳐 한 프레임씩 깜빡였다)
       v6: k 를 z=8 까지 넓히고, 준비된 '가장 가까운' 조상으로 덮는다. 조상이 없거나
       실패 상태면 함께 요청해 둔다(컨텍스트 복구 후에도 조상 타일이 다시 차도록). */
    function drawAncestor(t) {
      for (var k = 1; k <= 12 && t.z - k >= 8; k++) {
        var az = t.z - k, ax = t.x >> k, ay = t.y >> k;
        var ae = cache.get(tileKey(az, ax, ay));
        if (ae && ae.state === 1 && ae.tex) {
          var s = 1 / (1 << k);
          ae.last = frameNo;
          drawQuad(t.rect, (t.x - (ax << k)) * s, (t.y - (ay << k)) * s, s, s, ae.tex);
          return true;
        }
        if (az >= 14 && (!ae || (ae.state === 2 && ae.tries < 3 && frameNo > ae.retryAt))) requestTile(az, ax, ay);
      }
      return false;
    }

    /* 타일 그리기 — 준비된 타일이면 제대로, 아직이면 조상 타일로 임시로 덮는다 */
    function drawTile(t) {
      var key = tileKey(t.z, t.x, t.y);
      var e = cache.get(key);
      if (e && e.state === 1 && e.tex) {
        e.last = frameNo;
        drawQuad(t.rect, 0, 0, 1, 1, e.tex);
        drawnCount++;
        return;
      }
      if (drawAncestor(t)) fallbackCount++; else missingCount++;
    }

    /* 거리별 원하는 줌 (연속값 log2). 타일 한 장이 화면 1px 이 덮는 지상 거리(res)보다
       촘촘해지는 첫 줌이 ceil(이 값)이다 */
    function zoomNeed(d, fl) {
      var res = Math.max(0.3, d / fl * 1.9);
      return Math.log2(world.mercScale / res);
    }

    /* 화면에 보이는 타일 목록 — 쿼드트리로 내려가며 거리에 맞는 줌을 고른다 (빈칸 없이)
       opt.noMem 이면(미리 받기용) 히스테리시스 상태를 건드리지 않는다 */
    function visibleTiles(cam, fl, opt) {
      var noMem = !!(opt && opt.noMem);
      var hits = [];
      // v6: 화면 네 모서리·가장자리 밀에 더해 상하·좌우 바깥 여유 샘플까지 지면에 내려
      //     회전·이동 중에도 화면을 덮는 범위가 잘리지 않게 한다
      var pts = [[0, 0], [W, 0], [W, H], [0, H], [W / 2, H * 0.93], [W * 0.15, H * 0.5], [W * 0.85, H * 0.5], [W * 0.5, H * 0.35],
                 [-48, H + 48], [W + 48, H + 48], [W / 2, H + 72], [-48, H * 0.6], [W + 48, H * 0.6], [-48, 0], [W + 48, 0]];
      for (var i = 0; i < pts.length; i++) {
        var g = camMath.unprojectGround(cam, pts[i][0], pts[i][1], W, H);
        if (g) hits.push(g);
      }
      var cx = cam.eye[0], cy = cam.eye[1];
      var far = cam.eye[2] * 10 + 800;
      var fx = Math.sin(cam.yaw), fy = Math.cos(cam.yaw);
      if (hits.length < 4) {
        hits.push({ x: cx + fx * far + fy * far * 0.6, y: cy + fy * far - fx * far * 0.6 });
        hits.push({ x: cx + fx * far - fy * far * 0.6, y: cy + fy * far + fx * far * 0.6 });
      }
      if (!hits.length) return [];
      var minx = Infinity, maxx = -Infinity, miny = Infinity, maxy = -Infinity;
      for (i = 0; i < hits.length; i++) {
        if (hits[i].x < minx) minx = hits[i].x; if (hits[i].x > maxx) maxx = hits[i].x;
        if (hits[i].y < miny) miny = hits[i].y; if (hits[i].y > maxy) maxy = hits[i].y;
      }
      var maxSpan = cam.eye[2] * 12 + 700;
      minx = Math.max(minx, cx - maxSpan); maxx = Math.min(maxx, cx + maxSpan);
      miny = Math.max(miny, cy - maxSpan); maxy = Math.min(maxy, cy + maxSpan);

      var list = [];
      var z0 = 14, n0 = Math.pow(2, z0);
      var t0 = world.tileOfLocal(minx, miny, z0), t1 = world.tileOfLocal(maxx, maxy, z0);
      var xa = Math.max(0, Math.min(t0[0], t1[0])), xb = Math.min(n0 - 1, Math.max(t0[0], t1[0]));
      var ya = Math.max(0, Math.min(t0[1], t1[1])), yb = Math.min(n0 - 1, Math.max(t0[1], t1[1]));
      if (!noMem) lastBase = { xa: xa, xb: xb, ya: ya, yb: yb };   // v6: z14 베이스 타일 범위
      var stack = [];
      for (var ty = ya; ty <= yb; ty++) for (var tx = xa; tx <= xb; tx++) stack.push({ z: z0, x: tx, y: ty });
      var CULL = 120;   // v6: 화면 밖 컬링 여유 24 → 120px (회전 중 가장자리 타일 깜빡임 방지)
      var guard = 0;
      while (stack.length && guard++ < 4000) {
        var t = stack.pop();
        var r = tileRect(t.z, t.x, t.y);
        var cs = [[r.x0, r.y0], [r.x1, r.y0], [r.x1, r.y1], [r.x0, r.y1]];
        var inFront = 0, minSx = Infinity, maxSx = -Infinity, minSy = Infinity, maxSy = -Infinity, dmin = Infinity;
        for (var c = 0; c < 4; c++) {
          var pr = camMath.project(cam, cs[c][0], cs[c][1], 0, W, H);
          if (pr) { inFront++; if (pr.x < minSx) minSx = pr.x; if (pr.x > maxSx) maxSx = pr.x; if (pr.y < minSy) minSy = pr.y; if (pr.y > maxSy) maxSy = pr.y; }
          var dd = Math.hypot(cs[c][0] - cx, cs[c][1] - cy);
          if (dd < dmin) dmin = dd;
        }
        var underCam = cx >= r.x0 && cx <= r.x1 && cy >= r.y0 && cy <= r.y1;
        if (!inFront) {
          // v6: 꼭짓점이 모두 카메라 뒤여도 타일 중심이 앞이거나 카메라 발밑(마진 60m)이면 버리지 않는다
          var cproj = camMath.project(cam, (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2, 0, W, H);
          var nearCam = cx >= r.x0 - 60 && cx <= r.x1 + 60 && cy >= r.y0 - 60 && cy <= r.y1 + 60;
          if (!cproj && !nearCam) continue;
        }
        if (inFront === 4 && (maxSx < -CULL || minSx > W + CULL || maxSy < -CULL || minSy > H + CULL)) continue;
        if (underCam) dmin = 0;
        var zd = zoomNeed(Math.max(30, dmin), fl);
        var split = false;
        if (t.z < 18) {
          if (noMem) split = zd > t.z;
          else {
            var lk = tileKey(t.z, t.x, t.y);
            var prev = lodMem.get(lk);
            // 같은 칸이 경계에서 한 프레임씩 분할↔병합을 오가며 깜빡이지 않게 히스테리시스
            if (!prev) split = zd > t.z;
            else split = prev.s ? (zd > t.z - HYS) : (zd > t.z + HYS);
            lodMem.set(lk, { s: split, f: frameNo });
          }
        }
        if (!split) {
          list.push({ z: t.z, x: t.x, y: t.y, rect: r, d: dmin });
        } else {
          var nz = t.z + 1;
          stack.push({ z: nz, x: t.x * 2, y: t.y * 2 }, { z: nz, x: t.x * 2 + 1, y: t.y * 2 },
                     { z: nz, x: t.x * 2, y: t.y * 2 + 1 }, { z: nz, x: t.x * 2 + 1, y: t.y * 2 + 1 });
        }
      }
      list.sort(function (a, b) { return a.z !== b.z ? a.z - b.z : b.d - a.d; });
      return list;
    }

    /* v6: 매 프레임 배경을 지운 직후, 현재 뷰를 덮는 z14 베이스 타일을 먼저 한 번 깐다.
       위 자식 타일이 아직 없거나 조상도 없을 때 검은 구멍이 드러나지 않게 하는 밑바닥. */
    function drawBase() {
      if (!lastBase) return 0;
      var bw = lastBase.xb - lastBase.xa + 1, bh = lastBase.yb - lastBase.ya + 1;
      if (bw * bh > 36) return 0;   // 전체 보기처럼 아주 넓게 내려다보는 경우는 자식 타일이 곧 베이스
      var n = 0;
      for (var by = lastBase.ya; by <= lastBase.yb; by++) for (var bx = lastBase.xa; bx <= lastBase.xb; bx++) {
        var be = cache.get(tileKey(14, bx, by));
        if (be && be.state === 1 && be.tex) {
          be.last = frameNo;
          drawQuad(tileRect(14, bx, by), 0, 0, 1, 1, be.tex);
          n++;
        } else if (!be || (be.state === 2 && be.tries < 3 && frameNo > be.retryAt)) {
          requestTile(14, bx, by);
        }
      }
      return n;
    }
    function render(cam) {
      frameNo++;
      if (ctxLost || (gl.isContextLost && gl.isContextLost())) return;
      gl.viewport(0, 0, W, H);
      gl.clearColor(0.055, 0.075, 0.085, 1);
      gl.clear(gl.COLOR_BUFFER_BIT);
      drawnCount = 0; fallbackCount = 0; missingCount = 0;
      boundTex = null;
      var fl = camMath.focal(cam, H);
      var M = camMath.matrix(cam, W, H);
      gl.uniformMatrix4fv(loc.uM, false, M);
      var tiles = visibleTiles(cam, fl);
      lastZoom = tiles.length ? tiles[tiles.length - 1].z : 0;

      // v6: 밑바닥 z14 베이스 먼저 — 없으면 대기열 맨 앞에 넣어 가장 먼저 받는다
      drawBase();

      // 요청은 가까운 타일부터 (그리는 순서는 먼 것→가까운 것 그대로)
      var need = [];
      for (var i = 0; i < tiles.length; i++) {
        var tt = tiles[i];
        var te = cache.get(tileKey(tt.z, tt.x, tt.y));
        if (te && (te.state === 0 || te.state === 1)) continue;
        if (te && te.state === 2) {
          if (!(frameNo > te.retryAt && te.tries < 3)) continue;
          cache.delete(tileKey(tt.z, tt.x, tt.y));
        }
        need.push(tt);
      }
      need.sort(function (a, b) { return a.d - b.d; });
      for (i = 0; i < need.length; i++) requestTile(need[i].z, need[i].x, need[i].y, false);
      for (i = 0; i < tiles.length; i++) drawTile(tiles[i]);
      gl.flush();   // v6: 2D 캔버스로 drawImage 하기 전에 GPU 명령을 밀어 둔다

      // 대기열에서 동시 8장까지만 내려받기 시작 (바로 필요한 타일 먼저, 남는 자리로 미리 받기)
      while (inflight < MAX_INFLIGHT) {
        var it = queue.length ? queue.shift()
               : (queueLow.length && inflight < MAX_INFLIGHT - PREFETCH_RESERVE) ? queueLow.shift() : null;
        if (!it) break;
        delete queued[it.key];
        var e = cache.get(it.key);
        if (e && (e.state === 1 || (e.state === 0 && e.tries >= 1))) continue;
        startLoad(it);
      }
      // 오래된 줌 기억은 정리
      if (lodMem.size > 900) {
        lodMem.forEach(function (v, k) { if (frameNo - v.f > 240) lodMem.delete(k); });
      }
      // 텍스처 캐시 정리 — v6: 저해상도 조상 타일(z<=15)은 절대 지우지 않는다.
      // z>=16 만 오래된 순으로: ① 오래 안 쓴 것부터 0.75×MAX_TEX 까지 ② 그래도 MAX_TEX 를 넘으면 오래된 것부터
      if (cache.size > MAX_TEX) {
        var old = [], old2 = [];
        cache.forEach(function (v, k) {
          var vz = v.z != null ? v.z : parseInt(k, 10);
          if (vz <= ANCESTOR_MAX_Z) return;     // 조상 타일 보호
          if (v.state === 0) return;             // 받는 중
          old.push([k, v]);
          if (frameNo - v.last > 120 || v.state === 2) old2.push([k, v]);
        });
        old.sort(function (a, b) { return a[1].last - b[1].last; });
        old2.sort(function (a, b) { return a[1].last - b[1].last; });
        var target = Math.floor(MAX_TEX * 0.75);
        for (var j = 0; j < old2.length && cache.size > target; j++) {
          if (old2[j][1].tex) { try { gl.deleteTexture(old2[j][1].tex); } catch (err) {} }
          cache.delete(old2[j][0]);
        }
        for (j = 0; j < old.length && cache.size > MAX_TEX; j++) {
          if (!cache.has(old[j][0])) continue;
          if (old[j][1].tex) { try { gl.deleteTexture(old[j][1].tex); } catch (err) {} }
          cache.delete(old[j][0]);
        }
        boundTex = null;
      }
      readyCount = 0;
      cache.forEach(function (v) { if (v.state === 1) readyCount++; });
    }

    /* 앞으로 보일 카메라의 타일을 미리 받아 둔다 (그리지는 않음 · 낮은 우선순위) */
    function prefetch(cam) {
      if (ctxLost || (gl.isContextLost && gl.isContextLost())) return 0;
      if (queueLow.length > 320) return 0;
      var fl = camMath.focal(cam, H);
      var tiles = visibleTiles(cam, fl, { noMem: true });
      var n = 0;
      for (var i = 0; i < tiles.length; i++) {
        var t = tiles[i], key = tileKey(t.z, t.x, t.y);
        var e = cache.get(key);
        if (e && (e.state === 0 || e.state === 1 || e.state === 2)) continue;
        requestTile(t.z, t.x, t.y, true); n++;
      }
      return n;
    }

    return {
      ok: true,
      render: render,
      prefetch: prefetch,
      stats: function () { var s0 = 0, s1 = 0, s2 = 0; cache.forEach(function (v) { if (v.state === 0) s0++; else if (v.state === 1) s1++; else s2++; }); return { tiles: drawnCount, fallback: fallbackCount, miss: fallbackCount + missingCount, empty: missingCount, ready: readyCount, zoom: lastZoom, queued: queue.length, queuedLow: queueLow.length, inflight: inflight, started: startedTotal, s0: s0, s1: s1, s2: s2, cache: cache.size, ctxLost: ctxLost || !!(gl.isContextLost && gl.isContextLost()) }; }
    };
  };
})();
