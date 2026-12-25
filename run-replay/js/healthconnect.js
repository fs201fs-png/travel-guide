/* Run Replay — 삼성헬스(Health Connect) 최근 운동 불러오기
 *
 *  껍데기 앱(window.RunReplayNative)에서만 동작한다. 일반 브라우저에서는 아무 UI도 보이지 않는다.
 *   - Health Connect에서 최근 30일 운동 세션(운동 종류·시각·거리·칼로리·걸음·속도·심박·고도)을 읽는다.
 *   - 경로(GPS)가 들어 있으면 GPX와 같은 raw 배열로 바꿔 3D 리플레이 파이프라인에 넘긴다.
 *   - 삼성헬스는 Health Connect로 운동 경로를 넘기지 않으므로, 경로가 없으면 요약만 보여 주고
 *     보관함에 요약 기록으로 저장하거나 삼성헬스의 GPX 공유로 안내한다.
 */
(function () {
  'use strict';
  var RR = window.RR;
  var $ = function (id) { return document.getElementById(id); };

  var EXERCISE_PERM = 'android.permission.health.READ_EXERCISE';
  var TYPE_LABEL = {
    RUNNING: '달리기', RUNNING_TREADMILL: '트레드밀 달리기', BIKING: '자전거', BIKING_STATIONARY: '실내 자전거',
    HIKING: '하이킹', WALKING: '걷기', SWIMMING_POOL: '수영(풀)', SWIMMING_OPEN_WATER: '수영(야외)',
    STRENGTH_TRAINING: '근력 운동', YOGA: '요가', HIGH_INTENSITY_INTERVAL_TRAINING: '고강도 인터벌',
    ELLIPTICAL: '일립티컬', ROWING_MACHINE: '로잉머신', STAIR_CLIMBING_MACHINE: '계단 오르기', OTHER_WORKOUT: '기타 운동'
  };
  var ROUTE_NOTE = '삼성헬스는 Health Connect로 <b>운동 경로(GPS)</b>를 넘기지 않아요. 3D 영상을 만들려면 삼성헬스 → 그 운동 → ⋮ → <b>GPX 파일로 경로 공유</b>에서 Run Replay를 고르거나(파일을 옮기지 않고 바로 열림), GPX 파일을 저장한 뒤 <b>GPX</b> 탭에서 선택해 주세요.';

  var cfg = null;
  var state = { open: false, status: null, data: null, loading: false, expanded: {}, saved: {} };

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c];
    });
  }
  function toast(msg, type) { if (cfg && cfg.toast) cfg.toast(msg, type); else if (RR.toast) RR.toast(msg, type); }

  /* ── 열기/닫기 ─────────────────────────────────────────────── */
  function isOpen() { return state.open; }
  function open() {
    if (!RR.native || !RR.native.available()) return;
    if (!state.open) {
      state.open = true;
      var sh = $('hcSheet'); if (sh) sh.hidden = false;
      document.body.classList.add('sheetOpen');
      RR.native.call('setSheetOpen', true);
    }
    refresh();
  }
  function close() {
    if (!state.open) return;
    state.open = false;
    var sh = $('hcSheet'); if (sh) sh.hidden = true;
    document.body.classList.remove('sheetOpen');
    RR.native.call('setSheetOpen', false);
  }

  /* ── 상태 확인 · 불러오기 ─────────────────────────────────── */
  function refresh() {
    if (!RR.native || !RR.native.available()) return;
    var st = null;
    try { st = JSON.parse(RR.native.call('getHealthStatus')); } catch (e) { st = null; }
    if (!st || typeof st !== 'object') st = { sdkStatus: 'unavailable', granted: [], needed: [], missing: [], allGranted: false };
    state.status = st;
    state.data = null;
    state.loading = false;
    render();
    if (st.sdkStatus === 'available' && (st.granted || []).indexOf(EXERCISE_PERM) >= 0) load();
  }
  function load() {
    if (state.loading) return;
    state.loading = true;
    state.data = null;
    state.expanded = {};
    render();
    RR.native.call('getRecentWorkouts', 5);
  }

  /* ── 어댑터: Health Connect 운동 → Run Replay 활동 ─────────── */
  function interp(samples, t) {
    if (!samples || !samples.length) return 0;
    var lo = 0, hi = samples.length - 1;
    if (t <= samples[0][0]) return samples[0][1];
    if (t >= samples[hi][0]) return samples[hi][1];
    while (hi - lo > 1) {
      var mid = (lo + hi) >> 1;
      if (samples[mid][0] <= t) lo = mid; else hi = mid;
    }
    var a = samples[lo], b = samples[hi], span = b[0] - a[0];
    var f = span > 0 ? (t - a[0]) / span : 0;
    return a[1] + (b[1] - a[1]) * f;
  }
  function isNum(v) { return typeof v === 'number' && isFinite(v); }

  function maxHR(w) { return isNum(w.maxHeartRate) ? w.maxHeartRate : 0; }

  function buildOfficial(w, dur, dist) {
    var o = { durationSec: dur };
    if (dist > 0) o.distance = dist;
    if (isNum(w.calories) && w.calories > 0) o.calories = w.calories;
    else if (isNum(w.activeCalories) && w.activeCalories > 0) o.calories = w.activeCalories;
    if (isNum(w.steps) && w.steps > 0) o.steps = w.steps;
    if (isNum(w.avgHeartRate) && w.avgHeartRate > 0) o.avgHr = Math.round(w.avgHeartRate);
    if (maxHR(w) > 0) o.maxHr = Math.round(maxHR(w));
    if (isNum(w.avgSpeedKmh) && w.avgSpeedKmh > 0) o.avgSpeedKmh = w.avgSpeedKmh;
    if (isNum(w.maxSpeedKmh) && w.maxSpeedKmh > 0) o.maxSpeedKmh = w.maxSpeedKmh;
    if (isNum(w.elevationGainM) && w.elevationGainM > 0) o.elevGain = w.elevationGainM;
    if (dist > 0 && dur > 0 && w.sport !== 'bike') o.avgPace = Math.round(dur / (dist / 1000));
    return o;
  }
  function workoutTitle(w) {
    var sp = RR.SPORTS[w.sport];
    var t = (w.title && String(w.title).trim()) || '';
    if (t) return t.slice(0, 40);
    if (sp) return RR.defaultTitle(w.startMs, w.sport);
    return RR.dateOnly(w.startMs) + ' ' + (TYPE_LABEL[w.exerciseTypeName] || '운동');
  }
  function buildActivity(w) {
    var pts = (w.routePoints || []).filter(function (p) {
      return p && isNum(p[0]) && isNum(p[1]) && isNum(p[2]) && !(p[1] === 0 && p[2] === 0);
    });
    if (pts.length < 2) return null;
    pts.sort(function (a, b) { return a[0] - b[0]; });
    var t0 = pts[0][0];
    var hr = (w.heartRateSamples || []).slice().sort(function (a, b) { return a[0] - b[0]; });
    var raw = pts.map(function (p) {
      var alt = isNum(p[3]) ? Math.round(p[3] * 10) / 10 : 0;
      var h = hr.length ? Math.round(interp(hr, p[0])) : 0;
      return [
        Math.round(p[1] * 1e6) / 1e6,
        Math.round(p[2] * 1e6) / 1e6,
        alt,
        Math.round((p[0] - t0) * 100) / 100,
        h > 0 ? h : 0,
        0
      ];
    });
    var lastT = pts[pts.length - 1][0] - t0;
    var dur = isNum(w.durationSec) && w.durationSec > 0 ? w.durationSec : lastT;
    var dist = isNum(w.distanceM) && w.distanceM > 0 ? w.distanceM : 0;
    var startMs = w.startMs + t0 * 1000;
    return {
      id: 'hc-' + w.id, title: workoutTitle(w), sport: w.sport, source: 'hc',
      sourceLabel: w.appName || '삼성 헬스', startedAtMs: Math.round(startMs),
      raw: raw, official: buildOfficial(w, dur, dist)
    };
  }
  /* 요약만 보관함에 저장할 때 쓰는 활동(경로 없음 → raw 없음) */
  function summaryActivity(w) {
    var dur = isNum(w.durationSec) ? w.durationSec : 0;
    var dist = isNum(w.distanceM) ? w.distanceM : 0;
    return {
      id: 'hc-' + w.id, title: workoutTitle(w), sport: w.sport, source: 'hc',
      sourceLabel: w.appName || '삼성 헬스', startedAtMs: w.startMs,
      raw: [], official: buildOfficial(w, dur, dist), summaryOnly: true
    };
  }

  /* ── HTML 조각 ─────────────────────────────────────────────── */
  function msgHtml(title, body, btn) {
    return '<div class="hcMsg"><b>' + esc(title) + '</b><p>' + (body || '') + '</p>' + (btn || '') + '</div>';
  }
  function chips(w) {
    var out = [];
    var dur = isNum(w.durationSec) ? w.durationSec : 0;
    var dist = isNum(w.distanceM) ? w.distanceM : 0;
    if (dist > 0) out.push('거리 ' + RR.fmtKm(dist) + ' km');
    if (dur > 0) out.push('시간 ' + RR.fmtClock(dur, dur >= 3600));
    if (dist > 0 && dur > 0) out.push('평균 페이스 ' + RR.fmtPace(dur / (dist / 1000), true) + '/km');
    if (isNum(w.avgSpeedKmh) && w.avgSpeedKmh > 0) out.push('평균 속도 ' + w.avgSpeedKmh.toFixed(1) + ' km/h');
    if (isNum(w.calories) && w.calories > 0) out.push('칼로리 ' + Math.round(w.calories) + ' kcal');
    else if (isNum(w.activeCalories) && w.activeCalories > 0) out.push('활동 칼로리 ' + Math.round(w.activeCalories) + ' kcal');
    if (isNum(w.steps) && w.steps > 0) out.push('걸음 ' + RR.fmtInt(w.steps));
    if (isNum(w.avgHeartRate) && w.avgHeartRate > 0) out.push('평균 심박 ' + Math.round(w.avgHeartRate) + (maxHR(w) > 0 ? ' / 최대 ' + Math.round(maxHR(w)) : '') + ' bpm');
    if (isNum(w.elevationGainM) && w.elevationGainM > 0) out.push('누적 상승 ' + Math.round(w.elevationGainM) + ' m');
    if (!out.length) return '';
    return '<div class="hcChips">' + out.map(function (c) { return '<span>' + esc(c) + '</span>'; }).join('') + '</div>';
  }

  function detailHtml(w, i) {
    var sp = RR.SPORTS[w.sport];
    var why;
    if (!sp) why = '<b>' + esc(TYPE_LABEL[w.exerciseTypeName] || w.exerciseTypeName || '이 운동') + '</b>은(는) 달리기·자전거·하이킹만 지원하는 3D 리플레이로 만들 수 없어요.';
    else if (w.routeStatus === 'consent_required') why = '이 기록은 Health Connect의 <b>경로 읽기 동의</b>가 필요해요. Health Connect 앱에서 Run Replay의 경로 접근을 허용해 주세요.';
    else if (w.routeStatus === 'error') why = '운동 경로를 읽지 못했어요. 잠시 뒤 다시 시도해 주세요.';
    else why = '이 기록에는 <b>운동 경로(GPS)</b>가 들어 있지 않아요. 삼성헬스는 Health Connect로 경로를 넘기지 않기 때문에, 삼성헬스가 쓴 운동은 요약만 볼 수 있어요.';
    var saved = !!state.saved[i];
    var acts = '';
    if (sp) {
      acts += saved
        ? '<button type="button" class="btn" data-hc-act="saved" disabled>보관함에 저장됨 ✓</button>'
        : '<button type="button" class="btn primary" data-hc-act="save-summary" data-idx="' + i + '">요약을 보관함에 저장</button>';
    }
    acts += '<button type="button" class="btn" data-hc-act="goto-gpx">GPX 파일 고르기</button>';
    return '<div class="hcDetail">' +
      '<p class="hcWhy">' + why + '</p>' +
      chips(w) +
      '<div class="hcActs">' + acts + '</div>' +
      '</div>';
  }

  function itemHtml(w, i) {
    if (w && w.error) {
      return '<div class="hcItem err"><div class="hcIcon">⚠️</div><div class="hcMain"><div class="hcName">기록을 읽지 못했어요</div><div class="hcMeta">' + esc(w.error) + '</div></div></div>';
    }
    var sp = RR.SPORTS[w.sport];
    var routable = w.routeStatus === 'ok' && !!sp;
    var icon = sp ? sp.icon : '🏅';
    var dateMs = w.startMs;
    var dur = isNum(w.durationSec) ? w.durationSec : 0;
    var meta = [RR.dateOnly(dateMs) + ' ' + RR.hhmm(dateMs), RR.fmtClock(dur, dur >= 3600)];
    if (isNum(w.distanceM) && w.distanceM > 0) meta.push(RR.fmtKm(w.distanceM) + ' km');
    if (isNum(w.calories) && w.calories > 0) meta.push(Math.round(w.calories) + ' kcal');
    if (isNum(w.avgHeartRate) && w.avgHeartRate > 0) meta.push('♥ ' + Math.round(w.avgHeartRate));
    var badge = routable
      ? '<span class="hcBadge ok">▶ 3D 영상 만들기</span>'
      : '<span class="hcBadge none">' + (sp ? '경로 없음 · 요약만' : esc(TYPE_LABEL[w.exerciseTypeName] || '기타 운동') + ' · 요약만') + '</span>';
    var open = !!state.expanded[i];
    if (routable) {
      return '<div class="hcItem go" data-hc-act="item" data-idx="' + i + '" role="button" tabindex="0">' +
        '<div class="hcIcon">' + icon + '</div>' +
        '<div class="hcMain"><div class="hcName">' + esc(workoutTitle(w)) + ' ' + badge + '</div>' +
        '<div class="hcMeta">' + esc(meta.join(' · ')) + '</div>' +
        '<div class="hcSub">' + esc(w.appName || '삼성 헬스') + '</div></div></div>';
    }
    return '<div class="hcItemBlock">' +
      '<div class="hcItem' + (open ? ' on' : '') + '" data-hc-act="item" data-idx="' + i + '" role="button" tabindex="0">' +
      '<div class="hcIcon">' + icon + '</div>' +
      '<div class="hcMain"><div class="hcName">' + esc(workoutTitle(w)) + ' ' + badge + '</div>' +
      '<div class="hcMeta">' + esc(meta.join(' · ')) + '</div>' +
      '<div class="hcSub">' + esc(w.appName || '삼성 헬스') + ' <span class="hcMore">' + (open ? '접기 ▲' : '자세히 ▼') + '</span></div></div></div>' +
      (open ? detailHtml(w, i) : '') +
      '</div>';
  }

  function render() {
    if (!state.open) return;
    var box = $('hcBody'); if (!box) return;
    var s = state.status;
    if (!s) { box.innerHTML = '<div class="hcMsg">상태를 확인하지 못했어요.</div>'; return; }

    if (s.sdkStatus === 'unavailable') {
      box.innerHTML = msgHtml('Health Connect가 설치되어 있지 않아요',
        '삼성헬스 기록을 읽으려면 Play 스토어의 <b>Health Connect</b> 앱이 필요해요. 설치한 뒤 다시 시도해 주세요.',
        '<button type="button" class="btn primary" data-hc-act="open-hc">Health Connect 설치하기</button>');
      return;
    }
    if (s.sdkStatus === 'update_required') {
      box.innerHTML = msgHtml('Health Connect 업데이트가 필요해요',
        'Play 스토어에서 <b>Health Connect</b>를 업데이트한 뒤 다시 시도해 주세요.',
        '<button type="button" class="btn primary" data-hc-act="open-hc">Health Connect 업데이트</button>');
      return;
    }
    if ((s.granted || []).indexOf(EXERCISE_PERM) < 0) {
      box.innerHTML = msgHtml('건강 데이터 읽기 권한이 필요해요',
        '삼성헬스에 저장된 <b>운동 기록</b>(종류·시간·거리·칼로리·심박·걸음·속도·고도·경로)을 Health Connect를 통해 <b>읽기만</b> 해요. 다음 화면에서 <b>모두 허용</b>을 눌러 주세요.',
        '<button type="button" class="btn primary" data-hc-act="perm">권한 허용하기</button>');
      return;
    }

    var html = '';
    if (!s.allGranted) {
      html += '<div class="hcWarn">일부 권한이 없어 거리·심박·칼로리 같은 수치가 비어 있을 수 있어요. <button type="button" class="linkBtn" data-hc-act="perm">나머지 권한 허용</button></div>';
    }
    if (state.loading) { box.innerHTML = html + '<div class="hcMsg">최근 운동을 불러오는 중…</div>'; return; }
    var d = state.data;
    if (!d) { box.innerHTML = html + '<div class="hcMsg">최근 운동을 불러오는 중…</div>'; return; }
    if (!d.ok) {
      var code = d.code || '';
      if (code === 'permission_required') {
        box.innerHTML = html + msgHtml('권한이 필요해요', 'Health Connect에서 Run Replay의 건강 데이터 읽기 권한을 허용해 주세요.',
          '<button type="button" class="btn primary" data-hc-act="perm">권한 허용하기</button>');
      } else if (code === 'health_connect_unavailable' || code === 'health_connect_update_required') {
        box.innerHTML = html + msgHtml('Health Connect를 쓸 수 없어요', esc(d.message || ''),
          '<button type="button" class="btn primary" data-hc-act="open-hc">Health Connect 열기</button>');
      } else {
        box.innerHTML = html + msgHtml('기록을 읽지 못했어요', esc(d.message || '') + '<br>잠시 뒤 다시 시도해 주세요.',
          '<button type="button" class="btn" data-hc-act="reload">다시 불러오기</button>');
      }
      return;
    }
    var list = d.workouts || [];
    if (!list.length) {
      box.innerHTML = html + msgHtml('최근 30일 동안 운동 기록이 없어요',
        '삼성헬스 → 설정 → <b>건강 데이터 연결</b>(Health Connect)에서 삼성헬스를 연결하고, 삼성헬스에 이 운동 기록이 있는지 확인해 주세요.',
        '<button type="button" class="btn" data-hc-act="reload">다시 불러오기</button>');
      return;
    }
    for (var i = 0; i < list.length; i++) html += itemHtml(list[i], i);
    html += '<div class="hcFoot"><button type="button" class="linkBtn" data-hc-act="reload">↻ 최근 운동 다시 불러오기</button></div>';
    html += '<p class="hcNote">' + ROUTE_NOTE + '</p>';
    box.innerHTML = html;
  }

  /* ── 동작 ─────────────────────────────────────────────────── */
  function onClick(e) {
    var el = e.target.closest ? e.target.closest('[data-hc-act]') : null;
    if (!el) return;
    var act = el.getAttribute('data-hc-act');
    var idx = +el.getAttribute('data-idx');
    var list = (state.data && state.data.workouts) || [];
    var w = list[idx];
    if (act === 'perm') {
      RR.native.call('requestHealthPermissions');
    } else if (act === 'open-hc') {
      RR.native.call('openHealthConnect');
    } else if (act === 'reload') {
      refresh();
    } else if (act === 'goto-gpx') {
      close();
      if (cfg && cfg.onNeedGpxTab) cfg.onNeedGpxTab();
    } else if (act === 'saved') {
      /* nothing */
    } else if (act === 'save-summary') {
      if (!w || !cfg || !cfg.onSaveSummary) return;
      state.saved[idx] = true;
      cfg.onSaveSummary(summaryActivity(w));
      toast('보관함에 요약 기록을 저장했어요', 'ok');
      render();
    } else if (act === 'item') {
      if (!w) return;
      if (w.sport && RR.SPORTS[w.sport] && w.routeStatus === 'ok') {
        var a = buildActivity(w);
        if (!a) { toast('경로 지점이 너무 적어 3D 리플레이를 만들 수 없어요', 'warn'); return; }
        close();
        if (cfg && cfg.onOpen) cfg.onOpen(a);
        return;
      }
      state.expanded[idx] = !state.expanded[idx];
      render();
    }
  }

  function bind() {
    var ids = ['hcEntry', 'hcOpenFromCard'];
    ids.forEach(function (id) {
      var b = $(id);
      if (b) b.addEventListener('click', function () { open(); });
    });
    var c = $('hcClose'); if (c) c.addEventListener('click', close);
    var bk = $('hcBack'); if (bk) bk.addEventListener('click', close);
    var body = $('hcBody');
    if (body) {
      body.addEventListener('click', onClick);
      body.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' || e.key === ' ') { if (e.target.classList && e.target.classList.contains('hcItem')) { e.preventDefault(); onClick(e); } }
      });
    }
    if (RR.native && RR.native.available()) {
      RR.native.on('permissions', function (p) {
        if (p && p.result === 'error') toast('권한 화면을 열지 못했어요', 'warn');
        refresh();
      });
      RR.native.on('workouts', function (p) {
        state.loading = false;
        state.data = (p && typeof p === 'object') ? p : { ok: false, code: 'read_failed' };
        render();
      });
    }
  }

  function init(opts) {
    cfg = opts || {};
    bind();
  }

  RR.healthConnect = {
    init: init,
    open: open,
    close: close,
    isOpen: isOpen,
    // 테스트용
    _buildActivity: buildActivity,
    _summaryActivity: summaryActivity
  };
})();
