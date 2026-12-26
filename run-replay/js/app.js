/* Run Replay — 앱 컨트롤러 (화면 전환 · GPX · 실시간 · 보관함 · 영상 저장 UI) */
(function () {
  'use strict';
  var RR = window.RR;
  var $ = function (id) { return document.getElementById(id); };

  /* ── 샘플 기록 (삼성헬스 2026.12.24 오전 러닝, 공식 캡처값 포함) ── */
  var SAMPLE = {
    title: '2026.12.24 오전 러닝',
    sourceLabel: '삼성 헬스',
    official: {
      distance: 4885.415, durationSec: 2004, elevGain: 8.254,
      avgPace: 410, bestPace: 370,
      avgHr: 145, maxHr: 162, avgCad: 179, maxCad: 184,
      calories: 367, steps: 6002, vo2: 43.5,
      avgSpeedKmh: 8.7, maxSpeedKmh: 9.7
    }
  };
  var STORE_KEY = 'rr.records.v1';
  var SET_KEY = 'rr.settings.v1';
  var MAX_RECORDS = 20;

  var current = null;          // { activity, proc }
  var currentSport = 'run';
  var player = null;
  var live = null;
  var activeTab = 'replay';
  var scrubbing = false;
  var lastDom = 0;
  var deferredPrompt = null;
  var sampleLoaded = null;   // loadSample() 약속 — 공유로 받은 GPX는 샘플 로드 뒤에 연다

  /* ── DOM ── */
  var canvas = $('replayCanvas');
  var topbar = $('topbar'), tabbar = $('tabbar');
  var toasts = $('toast');

  function toast(msg, type) {
    toasts.textContent = msg;
    toasts.className = 'toast on ' + (type || '');
    clearTimeout(toast._t);
    toast._t = setTimeout(function () { toasts.className = 'toast ' + (type || ''); }, 3800);
  }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c];
    });
  }

  /* ── 설정 ── */
  function loadSettings() {
    try { return JSON.parse(localStorage.getItem(SET_KEY)) || {}; } catch (e) { return {}; }
  }
  function saveSettings(patch) {
    var s = loadSettings(); for (var k in patch) s[k] = patch[k];
    try { localStorage.setItem(SET_KEY, JSON.stringify(s)); } catch (e) {}
  }

  /* ── 보관함 저장소 ── */
  function loadRecords() {
    try { var a = JSON.parse(localStorage.getItem(STORE_KEY)); return Array.isArray(a) ? a : []; } catch (e) { return []; }
  }
  function writeRecords(list) {
    try { localStorage.setItem(STORE_KEY, JSON.stringify(list)); return true; } catch (e) { return false; }
  }
  function saveRecord(act) {
    if (!act || act.source === 'sample') return;
    var list = loadRecords();
    var summary = current && current.activity === act && current.proc ? current.proc.summary : null;
    var rec = {
      id: act.id || ('rec-' + Date.now()),
      title: act.title, sport: act.sport, source: act.source || 'gpx', sourceLabel: act.sourceLabel || '',
      startedAtMs: act.startedAtMs, createdAt: Date.now(),
      raw: act.raw.map(function (r) {
        return [Math.round(r[0] * 1e5) / 1e5, Math.round(r[1] * 1e5) / 1e5, Math.round(r[2] * 10) / 10, Math.round(r[3] * 10) / 10, r[4] | 0, r[5] | 0];
      }),
      official: act.official || {},
      sum: summary ? { distanceM: summary.distanceM, durationSec: summary.durationSec } : null
    };
    var idx = -1;
    for (var i = 0; i < list.length; i++) if (list[i].id === rec.id) { idx = i; break; }
    if (idx >= 0) list[idx] = rec; else list.unshift(rec);
    // 너무 많으면 오래된 것부터 버리고, 저장 용량이 모자라면 더 버린다
    while (list.length > MAX_RECORDS) list.pop();
    while (!writeRecords(list) && list.length > 1) list.pop();
    return rec;
  }
  /* 삼성헬스 요약만 저장 (경로 없음 → raw 없이 수치만 보관) */
  function saveSummaryRecord(act) {
    if (!act) return null;
    var list = loadRecords();
    var o = act.official || {};
    var rec = {
      id: act.id || ('hc-' + Date.now()),
      title: act.title, sport: act.sport, source: 'hc', sourceLabel: act.sourceLabel || '삼성 헬스',
      startedAtMs: act.startedAtMs, createdAt: Date.now(),
      raw: [], official: o,
      sum: { distanceM: o.distance || 0, durationSec: o.durationSec || 0 },
      summaryOnly: true
    };
    var idx = -1;
    for (var i = 0; i < list.length; i++) if (list[i].id === rec.id) { idx = i; break; }
    if (idx >= 0) list[idx] = rec; else list.unshift(rec);
    while (list.length > MAX_RECORDS) list.pop();
    while (!writeRecords(list) && list.length > 1) list.pop();
    return rec;
  }
  function recordToActivity(r) {
    return {
      id: r.id, title: r.title, sport: r.sport, source: r.source || 'gpx', sourceLabel: r.sourceLabel || '',
      startedAtMs: r.startedAtMs, raw: r.raw, official: r.official || {}
    };
  }
  function deleteRecord(id) {
    var list = loadRecords().filter(function (r) { return r.id !== id; });
    writeRecords(list);
  }

  /* ── 활동 적용 ── */
  function reprocess(opts) {
    if (!current) return;
    var p = RR.process(current.activity);
    if (!p) { toast('기록을 계산하지 못했어요', 'warn'); return; }
    current.proc = p;
    player.setActivity(p, { title: current.activity.title, sourceLabel: current.activity.sourceLabel });
    fillEditPanel();
    updateStageTag();
    if (!(opts && opts.quiet)) player.redraw();
  }
  function applyActivity(act, opts) {
    current = { activity: act, proc: null };
    var p = RR.process(act);
    if (!p) { toast('기록을 계산하지 못했어요 (지점이 너무 적어요)', 'warn'); current = null; return false; }
    current.proc = p;
    currentSport = act.sport;
    player.setActivity(p, { title: act.title, sourceLabel: act.sourceLabel });
    markSport(act.sport);
    fillEditPanel();
    updateStageTag();
    if (opts && opts.autoplay) { player.seek(0); player.play(); }
    else player.redraw();
    return true;
  }
  function updateStageTag() {
    var note = $('replayNote');
    if (!note || !current) return;
    var fmt = RR.videoFormatInfo();
    var srcLabel = current.activity.source === 'sample' ? '샘플' : current.activity.source === 'live' ? '실시간 기록' : current.activity.source === 'hc' ? '삼성헬스' : 'GPX';
    note.innerHTML = '지금 보는 기록: <b>' + esc(current.activity.title) + '</b> (' + srcLabel + ') · 영상 저장 형식: <b>' + (fmt.mp4 ? 'MP4' : 'WebM') + '</b>' +
      (fmt.mp4 ? '' : ' — 이 브라우저는 MP4 녹화를 지원하지 않아 WebM으로 저장돼요');
  }
  function markSport(sport) {
    currentSport = sport;
    live && live.setSport(sport);
    Array.prototype.forEach.call(document.querySelectorAll('#sportSeg button'), function (b) {
      var on = b.getAttribute('data-sport') === sport;
      b.classList.toggle('on', on); b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
  }

  /* ── GPX · 편집 패널 ── */
  function fillEditStats() {
    if (!current) return;
    var pr = current.proc, s = pr.summary, act = current.activity;
    var chips = [
      RR.SPORTS[pr.sport].icon + ' ' + RR.SPORTS[pr.sport].label,
      RR.fmtKm(s.distanceM) + ' km',
      RR.fmtClock(s.durationSec, s.durationSec >= 3600),
      (pr.sport === 'bike' ? s.avgSpeedKmh.toFixed(1) + ' km/h' : '평균 ' + RR.fmtPace(s.avgPaceSec, true) + '/km'),
      pr.hasHr ? '심박 ✓' : '심박 없음',
      pr.hasCad ? '케이던스 ✓' : '케이던스 없음'
    ];
    $('editStats').innerHTML = chips.map(function (c) { return '<span>' + esc(c) + '</span>'; }).join('');
  }
  function pacePlain(sec) {
    if (!sec) return '';
    var s = Math.round(sec), m = Math.floor(s / 60), ss = s % 60;
    return m + ':' + RR.pad2(ss);
  }
  function fillEditPanel() {
    if (!current) return;
    var act = current.activity, o = act.official || {};
    $('titleInput').value = act.title || '';
    $('editSource').textContent = act.source === 'sample' ? '샘플' : (act.source === 'live' ? '실시간' : act.source === 'hc' ? '삼성헬스' : 'GPX') + (act.sourceLabel && act.source !== 'hc' ? ' · ' + act.sourceLabel : '');
    fillEditStats();
    $('ovAvgPace').value = o.avgPace ? pacePlain(o.avgPace) : '';
    $('ovBestPace').value = o.bestPace ? pacePlain(o.bestPace) : '';
    $('ovCal').value = o.calories || '';
    $('ovSteps').value = o.steps || '';
    $('ovVo2').value = o.vo2 || '';
    $('ovAvgHr').value = o.avgHr || '';
    $('ovMaxHr').value = o.maxHr || '';
    $('ovAvgCad').value = o.avgCad || '';
    $('ovMaxCad').value = o.maxCad || '';
    $('ovAvgSpeed').value = o.avgSpeedKmh || '';
    $('ovMaxSpeed').value = o.maxSpeedKmh || '';
    $('ovGain').value = (o.elevGain != null && o.elevGain !== '') ? o.elevGain : '';
  }
  function numVal(id, parse) {
    var v = parse($(id).value.trim());
    return (isFinite(v) && v > 0) ? v : 0;
  }
  function applyEdit() {
    if (!current) return;
    var act = current.activity, prev = act.official || {};
    act.title = ($('titleInput').value || '').trim().slice(0, 40) || RR.defaultTitle(act.startedAtMs, act.sport);
    var o = {};
    if (prev.distance > 0) o.distance = prev.distance;
    if (prev.durationSec > 0) o.durationSec = prev.durationSec;
    var ap = RR.parsePaceInput($('ovAvgPace').value.trim()); if (ap > 0) o.avgPace = ap;
    var bp = RR.parsePaceInput($('ovBestPace').value.trim()); if (bp > 0) o.bestPace = bp;
    var cal = numVal('ovCal', parseFloat); if (cal) o.calories = cal;
    var st = numVal('ovSteps', parseFloat); if (st) o.steps = st;
    var vo2 = numVal('ovVo2', parseFloat); if (vo2) o.vo2 = vo2;
    var ah = numVal('ovAvgHr', parseFloat); if (ah) o.avgHr = ah;
    var mh = numVal('ovMaxHr', parseFloat); if (mh) o.maxHr = mh;
    var ac = numVal('ovAvgCad', parseFloat); if (ac) o.avgCad = ac;
    var mc = numVal('ovMaxCad', parseFloat); if (mc) o.maxCad = mc;
    var as = numVal('ovAvgSpeed', parseFloat); if (as) o.avgSpeedKmh = as;
    var ms = numVal('ovMaxSpeed', parseFloat); if (ms) o.maxSpeedKmh = ms;
    var gn = $('ovGain').value.trim(); if (gn !== '' && isFinite(parseFloat(gn)) && parseFloat(gn) >= 0) o.elevGain = parseFloat(gn);
    act.official = o;
    reprocess();
    if (act.source !== 'sample') saveRecord(act);
    switchTab('replay');
    player.seek(0); player.play();
    toast('적용했어요. 리플레이를 처음부터 재생합니다.', 'ok');
  }

  function guessSport(parsed) {
    var t = parsed.raw; if (!t || t.length < 2) return 'run';
    var d = 0;
    for (var i = 1; i < t.length; i++) d += RR.haversine(t[i - 1][0], t[i - 1][1], t[i][0], t[i][1]);
    var dur = t[t.length - 1][3] - t[0][3];
    if (dur <= 0) return 'run';
    var kmh = d / dur * 3.6;
    if (kmh >= 15) return 'bike';
    if (kmh < 7) return 'hike';
    return 'run';
  }

  function handleGpxText(text, opts) {
    try {
      var parsed = RR.parseGPX(String(text));
      var sport = RR.sportFromCode(parsed.info.typeCode) || guessSport(parsed);
      var title = RR.defaultTitle(parsed.startedAtMs, sport);
      var label = RR.sourceLabelFromCreator(parsed.creator);
      var official = {};
      if (parsed.info.distance > 0) official.distance = parsed.info.distance;
      if (parsed.info.durationSec > 0) official.durationSec = parsed.info.durationSec;
      if (parsed.info.elevGain != null && isFinite(parsed.info.elevGain)) official.elevGain = parsed.info.elevGain;
      if (parsed.info.avgSpeed > 0) official.avgSpeedKmh = Math.round(parsed.info.avgSpeed * 3.6 * 10) / 10;
      var act = {
        id: 'gpx-' + parsed.startedAtMs + '-' + Math.round(parsed.info.distance || 0),
        title: title, sport: sport, source: 'gpx', sourceLabel: label,
        startedAtMs: parsed.startedAtMs, raw: parsed.raw, official: official
      };
      if (!applyActivity(act, { autoplay: false })) return false;
      saveRecord(act);
      switchTab('replay');
      player.seek(0); player.play();
      var s = current.proc.summary;
      var word = (opts && opts.shared) ? '공유한 GPX를 열었어요' : 'GPX 불러왔어요';
      toast(word + ' · ' + RR.fmtKm(s.distanceM) + ' km · ' + RR.fmtClock(s.durationSec, s.durationSec >= 3600) + ' · ' + RR.SPORTS[sport].label, 'ok');
      return true;
    } catch (e) {
      toast((e && e.message) ? e.message : 'GPX를 해석하지 못했어요', 'warn');
      return false;
    }
  }
  function handleGpxFile(file) {
    if (!file) return;
    var reader = new FileReader();
    reader.onerror = function () { toast('파일을 읽지 못했어요', 'warn'); };
    reader.onload = function () { handleGpxText(String(reader.result)); };
    reader.readAsText(file, 'utf-8');
  }

  /* ── GPX 내보내기 ── */
  function exportGPX(act) {
    var code = act.sport === 'bike' ? 11007 : act.sport === 'hike' ? 13001 : 1002;
    var lines = ['<?xml version="1.0" encoding="UTF-8"?>',
      '<gpx xmlns="http://www.topografix.com/GPX/1/1" xmlns:gpxtpx="http://www.garmin.com/xmlschemas/TrackPointExtension/v1" version="1.1" creator="Run Replay">',
      '<metadata><time>' + new Date(act.startedAtMs).toISOString() + '</time></metadata>',
      '<trk><name>' + esc(act.title || 'Run Replay') + '</name><trkseg>'];
    for (var i = 0; i < act.raw.length; i++) {
      var r = act.raw[i];
      var iso = new Date(act.startedAtMs + r[3] * 1000).toISOString();
      var ext = '';
      if (r[4] || r[5]) ext = '<extensions><gpxtpx:TrackPointExtension>' + (r[4] ? '<gpxtpx:hr>' + Math.round(r[4]) + '</gpxtpx:hr>' : '') + (r[5] ? '<gpxtpx:cad>' + Math.round(r[5]) + '</gpxtpx:cad>' : '') + '</gpxtpx:TrackPointExtension></extensions>';
      lines.push('<trkpt lat="' + r[0] + '" lon="' + r[1] + '"><ele>' + (r[2] || 0) + '</ele><time>' + iso + '</time>' + ext + '</trkpt>');
    }
    lines.push('</trkseg></trk>');
    var o = act.official || {};
    var info = ['<exerciseinfo><exercisetype>' + code + '</exercisetype>'];
    if (o.distance > 0) info.push('<distance>' + o.distance + '</distance>');
    if (o.durationSec > 0) info.push('<duration>' + Math.round(o.durationSec * 1000) + '</duration>');
    if (o.elevGain != null) info.push('<elevationgain>' + o.elevGain + '</elevationgain>');
    info.push('</exerciseinfo>');
    lines.push(info.join(''));
    lines.push('</gpx>');
    download(new Blob([lines.join('\n')], { type: 'application/gpx+xml' }), safeName(act.title || 'run-replay') + '.gpx');
  }
  function safeName(s) { return String(s).replace(/[\\/:*?"<>|\s]+/g, '_').slice(0, 60); }
  function download(blob, name) {
    if (RR.saveBlob && RR.saveBlob(blob, name, function (res) {
      if (res && res.ok) toast('파일 저장 완료 · ' + res.path, 'ok');
      else toast('파일을 저장하지 못했어요' + (res && res.message ? ' (' + res.message + ')' : ''), 'warn');
    })) return;
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url; a.download = name; document.body.appendChild(a); a.click();
    setTimeout(function () { try { a.remove(); } catch (e) {} URL.revokeObjectURL(url); }, 60000);
  }

  /* ── 보관함 목록 ── */
  function renderSaved() {
    var list = loadRecords();
    var box = $('savedList');
    if (!list.length) { box.innerHTML = '<div class="empty">아직 저장된 기록이 없어요. GPX를 불러오거나 <b>기록</b> 탭에서 실시간으로 달려 보세요.</div>'; return; }
    box.innerHTML = list.map(function (r) {
      var sp = RR.SPORTS[r.sport] || { icon: '🏅', label: '운동' };
      var s = r.sum || {};
      var sub = [RR.dateOnly(r.startedAtMs), sp.icon + ' ' + sp.label, s.distanceM ? RR.fmtKm(s.distanceM) + ' km' : '', s.durationSec ? RR.fmtClock(s.durationSec) : '', r.sourceLabel || '', r.summaryOnly ? '요약만' : ''].filter(Boolean).join(' · ');
      var acts = r.summaryOnly
        ? '<div class="acts"><span class="pill">경로 없음 · 요약 기록</span><button type="button" data-act="del">🗑 삭제</button></div>'
        : '<div class="acts"><button type="button" class="go" data-act="open">▶ 보기</button><button type="button" data-act="gpx">⬇ GPX 내보내기</button><button type="button" data-act="del">🗑 삭제</button></div>';
      return '<div class="savedItem" data-id="' + esc(r.id) + '">' +
        '<div class="ico">' + sp.icon + '</div>' +
        '<div class="body"><div class="ttl">' + esc(r.title || '이름 없는 기록') + '</div><div class="sub">' + esc(sub) + '</div>' +
        acts + '</div></div>';
    }).join('');
  }

  /* ── 리플레이 UI 갱신 ── */
  function onPlayerState(s, ev) {
    var now = performance.now();
    var force = ev !== 'tick' && ev !== 'rec';
    if (!force && now - lastDom < 110) return;
    lastDom = now;
    $('btnPlay').textContent = s.playing ? '⏸' : '▶';
    if (!scrubbing) $('scrub').value = Math.round(s.p * 1000);
    $('clockNow').textContent = '영상 ' + RR.fmtClock(s.p * s.D) + ' / ' + RR.fmtClock(s.D);
    $('clockWork').textContent = '운동 ' + RR.fmtClock(s.workoutT, s.T >= 3600) + ' / ' + RR.fmtClock(s.T, s.T >= 3600);
    var recOn = s.recording;
    $('recBar').classList.toggle('on', recOn);
    $('recFill').style.width = (s.recP * 100).toFixed(1) + '%';
    $('btnRecord').textContent = recOn ? ('■ 녹화 중 ' + Math.round(s.recP * 100) + '% · 누르면 취소') : '🎬 영상 저장';
    $('btnRecord').classList.toggle('danger', recOn);
    $('btnRecord').classList.toggle('primary', !recOn);
    $('scrub').disabled = recOn;
  }

  /* ── 실시간 기록 UI ── */
  function updateLiveUi() {
    if (!live) return;
    var s = live.snapshot();
    $('liveDist').textContent = (s.dist / 1000).toFixed(2);
    var pace = s.curSpeed > 0.4 ? 1000 / s.curSpeed : 0;
    var kmh = s.curSpeed * 3.6;
    if (s.sport === 'bike') { $('livePace').textContent = kmh > 0.5 ? kmh.toFixed(1) : '0.0'; $('livePaceL').textContent = '현재 속도 (km/h)'; }
    else { $('livePace').textContent = pace ? RR.fmtPace(pace) : '—'; $('livePaceL').textContent = '현재 페이스 (/km)'; }
    $('liveEle').textContent = Math.round(s.ele || 0);
    $('liveGain').textContent = Math.round(s.gain || 0);
    $('liveTime').textContent = RR.fmtClock(s.elapsed);
    var dot = $('liveDot'), st = $('liveStatus');
    dot.className = 'dot' + (s.status === 'recording' ? ' on' : s.status === 'paused' ? ' pause' : s.status === 'acquiring' ? ' on' : '');
    if (s.status === 'idle') st.textContent = '시작을 누르면 GPS로 기록을 시작해요';
    else if (s.status === 'acquiring') st.textContent = s.gpsMsg || 'GPS 위치를 잡는 중…';
    else if (s.status === 'paused') st.textContent = '일시정지됨';
    else st.textContent = '기록 중' + (s.acc ? ' · ±' + Math.round(s.acc) + 'm' : '') + (s.gpsMsg ? ' · ' + s.gpsMsg : '');
    $('btnLiveStart').hidden = !(s.status === 'idle');
    $('btnLivePause').hidden = !(s.status === 'recording' || s.status === 'paused');
    $('btnLivePause').textContent = s.status === 'paused' ? '▶ 재개' : '⏸ 일시정지';
    $('btnLiveStop').hidden = !(s.status === 'recording' || s.status === 'paused' || s.status === 'acquiring');
    $('btnLiveStop').textContent = s.status === 'acquiring' ? '✕ 취소' : '■ 종료';
    $('liveWake').textContent = '화면 꺼짐 방지(Wake Lock): ' + (s.wake ? '켜짐 ✓' : (s.status === 'recording' || s.status === 'paused' ? '지원 안 됨' : '대기'));
  }

  /* ── v7: ? 사용법 도움말 모달 ── */
  var helpOpen = false;
  function openHelp() {
    var m = $('helpModal'); if (!m) return;
    helpOpen = true; m.hidden = false;
    document.body.classList.add('helpOpen');
    var c = $('helpClose'); if (c) { try { c.focus({ preventScroll: true }); } catch (e) {} }
  }
  function closeHelp() {
    var m = $('helpModal'); if (!m || m.hidden) return;
    m.hidden = true; helpOpen = false;
    document.body.classList.remove('helpOpen');
    var b = $('helpBtn'); if (b) { try { b.focus({ preventScroll: true }); } catch (e) {} }
  }

  /* ── 화면 전환 ── */
  function switchTab(name) {
    if (player && player.isRecording() && name !== 'replay') {
      toast('영상 녹화 중에는 화면을 옮길 수 없어요. 끝나거나 취소한 뒤에 이동해 주세요.', 'warn');
      return;
    }
    activeTab = name;
    Array.prototype.forEach.call(document.querySelectorAll('main .screen'), function (el) {
      el.classList.toggle('on', el.id === 'scr-' + name);
    });
    Array.prototype.forEach.call(document.querySelectorAll('#tabbar button'), function (b) {
      b.classList.toggle('on', b.getAttribute('data-tab') === name);
    });
    if (name === 'replay') {
      player.start();
      requestAnimationFrame(sizeCanvas);
    } else {
      if (player.state().playing) player.pause();
      player.stop();
    }
    if (name === 'saved') renderSaved();
    if (name === 'gpx') fillEditPanel();
    if (name === 'live') updateLiveUi();
    window.scrollTo(0, 0);
  }

  /* ── 캔버스 크기 맞추기 (9:16 비율 유지, 한 화면에 들어오게) ── */
  function sizeCanvas() {
    if (activeTab !== 'replay') return;
    var top = topbar.getBoundingClientRect().bottom;
    var bottom = tabbar.getBoundingClientRect().top;
    var below = 0;
    ['hcEntry', 'transport', 'optRow', 'actRow', 'replayNote'].forEach(function (id) {
      var el = $(id); if (el) below += el.getBoundingClientRect().height + 7;
    });
    var availH = Math.max(280, bottom - top - below - 14 - 8);
    var maxW = Math.min(window.innerWidth - 20, 440);
    var h = Math.min(availH, maxW * 16 / 9, 780);
    var w = h * 9 / 16;
    canvas.style.width = Math.round(w) + 'px';
    canvas.style.height = Math.round(h) + 'px';
    if (player && player.hasActivity()) player.redraw();
  }

  /* ── 삼성헬스(Health Connect)에서 고른 운동 열기 ── */
  function openHealthActivity(act) {
    if (!act || !act.raw || act.raw.length < 2) { toast('경로 지점이 너무 적어 3D 리플레이를 만들 수 없어요', 'warn'); return false; }
    if (!applyActivity(act, { autoplay: false })) return false;
    saveRecord(act);
    switchTab('replay');
    player.seek(0); player.play();
    var s = current.proc.summary;
    toast('삼성헬스 기록으로 리플레이를 시작합니다 · ' + RR.fmtKm(s.distanceM) + ' km · ' + RR.fmtClock(s.durationSec, s.durationSec >= 3600), 'ok');
    return true;
  }

  /* ── 껍데기 앱(WebView) 연결 ── */
  function setupNative() {
    if (!RR.native || !RR.native.available()) return false;
    document.body.classList.add('native');
    ['hcEntry', 'hcCard'].forEach(function (id) { var el = $(id); if (el) el.hidden = false; });
    var ins = $('btnInstall'); if (ins) ins.hidden = true;
    var card = $('savedInstallCard'); if (card) card.hidden = true;
    if (RR.healthConnect) {
      RR.healthConnect.init({
        onOpen: openHealthActivity,
        onSaveSummary: saveSummaryRecord,
        onNeedGpxTab: function () { switchTab('gpx'); },
        toast: toast
      });
    }
    return true;
  }

  /* ── 초기화 ── */
  function initPlayer() {
    player = RR.createPlayer({
      canvas: canvas,
      onState: onPlayerState,
      onToast: toast
    });
  }

  function loadSample() {
    return fetch('data/sample.gpx', { cache: 'no-cache' }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.text();
    }).then(function (text) {
      var parsed = RR.parseGPX(text);
      var act = {
        id: 'sample', title: SAMPLE.title, sport: 'run', source: 'sample', sourceLabel: SAMPLE.sourceLabel,
        startedAtMs: parsed.startedAtMs, raw: parsed.raw, official: SAMPLE.official
      };
      applyActivity(act, { autoplay: false });
    });
  }

  function bindUi() {
    // 종목 세그먼트
    $('sportSeg').addEventListener('click', function (e) {
      var b = e.target.closest('button[data-sport]'); if (!b) return;
      var sport = b.getAttribute('data-sport');
      if (live && (live.status() === 'recording' || live.status() === 'paused' || live.status() === 'acquiring')) {
        toast('기록 중에는 종목을 바꿀 수 없어요. 종료한 뒤 바꿔 주세요.', 'warn'); return;
      }
      if (current) {
        var act = current.activity;
        var m = /^(\d{4}\.\d{2}\.\d{2} (?:오전|오후) )(.+)$/.exec(act.title || '');
        var words = RR.SPORT_ORDER.map(function (k) { return RR.SPORTS[k].word; });
        if (m && words.indexOf(m[2]) >= 0) act.title = m[1] + RR.SPORTS[sport].word;
        act.sport = sport;
        currentSport = sport;
        markSport(sport);
        reprocess();
        if (act.source !== 'sample') saveRecord(act);
        toast(RR.SPORTS[sport].icon + ' ' + RR.SPORTS[sport].label + ' 기준으로 지표와 색을 바꿨어요.', 'info');
      } else markSport(sport);
    });

    // 탭바
    $('tabbar').addEventListener('click', function (e) {
      var b = e.target.closest('button[data-tab]'); if (!b) return;
      switchTab(b.getAttribute('data-tab'));
    });

    // v7: ? 도움말 열기·닫기 (버튼 · 바깥 탭 · ✕ · Esc)
    var hb = $('helpBtn'); if (hb) hb.addEventListener('click', function () { if (helpOpen) closeHelp(); else openHelp(); });
    var hcl = $('helpClose'); if (hcl) hcl.addEventListener('click', closeHelp);
    var hbk = $('helpBack'); if (hbk) hbk.addEventListener('click', closeHelp);
    document.addEventListener('keydown', function (e) { if ((e.key === 'Escape' || e.key === 'Esc') && helpOpen) closeHelp(); });

    // 재생/스크럽
    $('btnPlay').addEventListener('click', function () {
      if (player.isRecording()) return;
      player.toggle();
    });
    var scrub = $('scrub');
    scrub.addEventListener('input', function () {
      if (player.isRecording()) return;
      scrubbing = true; player.seek(scrub.value / 1000);
    });
    ['change', 'pointerup', 'touchend', 'blur'].forEach(function (ev) {
      scrub.addEventListener(ev, function () { scrubbing = false; });
    });

    // 영상 길이 · 카메라
    $('lenSeg').addEventListener('click', function (e) {
      var b = e.target.closest('button[data-len]'); if (!b || player.isRecording()) return;
      var len = +b.getAttribute('data-len');
      Array.prototype.forEach.call($('lenSeg').children, function (c) { c.classList.toggle('on', c === b); });
      player.setVideoDur(len); saveSettings({ len: len });
    });
    $('camSeg').addEventListener('click', function (e) {
      var b = e.target.closest('button[data-cam]'); if (!b) return;
      var cam = b.getAttribute('data-cam');
      Array.prototype.forEach.call($('camSeg').children, function (c) { c.classList.toggle('on', c === b); });
      player.setCameraMode(cam); saveSettings({ cam: cam });
    });

    // 영상 저장
    $('btnRecord').addEventListener('click', function () {
      if (player.isRecording()) { player.cancelRecord(); return; }
      if (!player.hasActivity()) return;
      if (activeTab !== 'replay') switchTab('replay');
      player.record();
    });
    $('btnGotoGpx').addEventListener('click', function () {
      switchTab('gpx');
      setTimeout(function () { var t = $('titleInput'); if (t) { t.focus(); t.scrollIntoView({ block: 'center', behavior: 'smooth' }); } }, 60);
    });

    // GPX 파일
    $('gpxFile').addEventListener('change', function (e) {
      var f = e.target.files && e.target.files[0];
      handleGpxFile(f);
      e.target.value = '';
    });
    $('btnApplyEdit').addEventListener('click', applyEdit);
    $('btnSample').addEventListener('click', function () {
      loadSample().then(function () {
        switchTab('replay'); player.seek(0); player.play();
        toast('샘플 기록(2026.12.24 오전 러닝)을 불러왔어요.', 'ok');
      }).catch(function () { toast('샘플을 불러오지 못했어요', 'warn'); });
    });

    // 실시간 기록
    $('btnLiveStart').addEventListener('click', function () {
      live.setSport(currentSport);
      live.start(currentSport);
      updateLiveUi();
    });
    $('btnLivePause').addEventListener('click', function () {
      var st = live.status();
      if (st === 'recording') live.pause(); else if (st === 'paused') live.resume();
      updateLiveUi();
    });
    $('btnLiveStop').addEventListener('click', function () {
      var st = live.status();
      if (st === 'acquiring') { live.cancel(); updateLiveUi(); return; }
      var act = live.stop();
      updateLiveUi();
      if (!act) { toast('기록이 너무 짧아 저장하지 않았어요 (10m 이상 움직여야 저장돼요).', 'warn'); return; }
      current = { activity: act, proc: null };
      if (!applyActivity(act, { autoplay: false })) return;
      saveRecord(act);
      switchTab('replay');
      player.seek(0); player.play();
      toast('기록을 저장했어요 · 3D 리플레이를 시작합니다', 'ok');
    });
    $('darkToggle').addEventListener('change', function (e) {
      document.body.classList.toggle('darkrun', e.target.checked);
    });

    // 보관함 목록
    $('savedList').addEventListener('click', function (e) {
      var btn = e.target.closest('button[data-act]'); if (!btn) return;
      var item = btn.closest('.savedItem'); if (!item) return;
      var id = item.getAttribute('data-id');
      var rec = null, list = loadRecords();
      for (var i = 0; i < list.length; i++) if (list[i].id === id) rec = list[i];
      if (!rec) return;
      var act = btn.getAttribute('data-act');
      if (act === 'open') {
        if (rec.summaryOnly || !rec.raw || rec.raw.length < 2) {
          toast('경로(GPS)가 없는 요약 기록이라 3D 리플레이는 만들 수 없어요. 삼성헬스에서 GPX로 공유하면 영상으로 만들 수 있어요.', 'info');
          return;
        }
        if (!applyActivity(recordToActivity(rec), { autoplay: false })) return;
        switchTab('replay');
        player.seek(0); player.play();
      } else if (act === 'gpx') {
        exportGPX(recordToActivity(rec));
        toast('GPX 파일로 내보냈어요', 'ok');
      } else if (act === 'del') {
        if (btn.getAttribute('data-armed') === '1') {
          deleteRecord(id);
          if (current && current.activity && current.activity.id === id) { /* 화면은 그대로 둔다 */ }
          renderSaved();
          toast('기록을 삭제했어요', 'info');
        } else {
          btn.setAttribute('data-armed', '1');
          btn.textContent = '한 번 더 누르면 삭제';
          setTimeout(function () { if (btn.isConnected) { btn.removeAttribute('data-armed'); btn.textContent = '🗑 삭제'; } }, 4000);
        }
      }
    });

    // 설치 배너
    window.addEventListener('beforeinstallprompt', function (e) {
      e.preventDefault(); deferredPrompt = e; $('btnInstall').hidden = false;
    });
    $('btnInstall').addEventListener('click', function () {
      if (!deferredPrompt) return;
      deferredPrompt.prompt();
      deferredPrompt.userChoice.finally(function () { deferredPrompt = null; $('btnInstall').hidden = true; });
    });
    window.addEventListener('appinstalled', function () { $('btnInstall').hidden = true; });

    window.addEventListener('resize', function () { requestAnimationFrame(sizeCanvas); });
    window.addEventListener('orientationchange', function () { setTimeout(sizeCanvas, 250); });
    document.addEventListener('visibilitychange', function () {
      if (!document.hidden && activeTab === 'replay' && !player.isRecording()) player.start();
    });
  }

  function registerSw() {
    if (!('serviceWorker' in navigator)) return;
    // v6: 새 서비스 워커가 활성화되어 이 페이지를 넘겨받으면 한 번 새로고침해
    //     옛 v5 화면이 남아 있지 않고 곧바로 최신 버전으로 바뀌게 한다.
    var hadController = !!navigator.serviceWorker.controller;
    var reloaded = false;
    navigator.serviceWorker.addEventListener('controllerchange', function () {
      if (!hadController || reloaded) return;
      reloaded = true;
      location.reload();
    });
    navigator.serviceWorker.register('./sw.js', { scope: './', updateViaCache: 'none' }).then(function (reg) {
      if (reg.waiting) { try { reg.waiting.postMessage('SKIP_WAITING'); } catch (e) {} }
      try { reg.update(); } catch (e) {}
      if (reg.active) { try { reg.active.postMessage('PRUNE_TILES'); } catch (e) {} }
    }).catch(function (e) { console.warn('SW 등록 실패', e); });
  }

  function boot() {
    initPlayer();
    live = RR.createLive({ onToast: toast, onChange: function () {} });
    bindUi();
    var vb = $('verBadge');
    if (vb && RR.VERSION) vb.textContent = RR.VERSION;
    registerSw();

    var st = loadSettings();
    if (st.len === 15 || st.len === 30 || st.len === 45) {
      player.setVideoDur(st.len);
      Array.prototype.forEach.call($('lenSeg').children, function (c) { c.classList.toggle('on', +c.getAttribute('data-len') === st.len); });
    }
    if (st.cam === 'track' || st.cam === 'overview') {
      player.setCameraMode(st.cam);
      Array.prototype.forEach.call($('camSeg').children, function (c) { c.classList.toggle('on', c.getAttribute('data-cam') === st.cam); });
    }
    var fmt = RR.videoFormatInfo();
    $('replayNote').innerHTML = '열자마자 샘플 기록이 재생돼요. GPX를 불러오면 내 기록으로 바뀝니다. · 영상 저장 형식: <b>' + (fmt.mp4 ? 'MP4' : 'WebM') + '</b>' + (fmt.mp4 ? '' : ' (이 브라우저는 MP4 녹화를 지원하지 않아 WebM으로 저장돼요)');
    setTimeout(updateStageTag, 0);

    setupNative();

    player.start();
    sizeCanvas();
    sampleLoaded = loadSample().then(function () {
      sizeCanvas();
      if (!current) return;
      player.seek(0);
      // 첫 화면 지도 타일이 다 들어올 때까지(최대 2.2초) 기다렸다가 재생을 시작한다
      var t0 = performance.now();
      (function waitTiles() {
        var ms = player.mapStats();
        if ((ms.miss === 0 && ms.tiles > 0) || performance.now() - t0 > 2200) { player.play(); return; }
        requestAnimationFrame(waitTiles);
      })();
    }).catch(function (e) {
      toast('샘플 기록을 불러오지 못했어요: ' + e.message, 'warn');
    });

    setInterval(function () { if (activeTab === 'live') updateLiveUi(); }, 250);
    document.addEventListener('visibilitychange', function () { updateLiveUi(); });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();

  // 껍데기 앱 → 웹 진입점
  window.__rrNativeOpenGpx = function (text) {
    var run = function () { handleGpxText(String(text || ''), { shared: true }); };
    if (sampleLoaded && sampleLoaded.then) sampleLoaded.then(run); else setTimeout(run, 300);
  };
  window.__rrNativeCloseSheet = function () { if (RR.healthConnect) RR.healthConnect.close(); };

  // 테스트·디버그용
  window.__rr = {
    player: function () { return player; },
    current: function () { return current; },
    switchTab: switchTab,
    openHelp: openHelp,
    closeHelp: closeHelp,
    helpOpen: function () { return helpOpen; },
    applyEdit: applyEdit,
    loadSample: loadSample,
    handleGpxFile: handleGpxFile,
    handleGpxText: handleGpxText,
    openHealthActivity: openHealthActivity,
    saveSummaryRecord: saveSummaryRecord,
    saved: loadRecords
  };
})();
