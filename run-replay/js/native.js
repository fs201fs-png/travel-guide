/* Run Replay — Android 껍데기 앱(WebView) 브리지 도우미
 *
 *  · 일반 브라우저에는 window.RunReplayNative 가 없으므로 아무 일도 하지 않는다.
 *  · 껍데기 앱에서는 window.RunReplayNative 로 Health Connect(삼성헬스) 운동을 읽고,
 *    만든 영상·GPX 파일을 기기 다운로드 폴더(Download/RunReplay)에 저장한다.
 *  · 네이티브 → 웹 이벤트는 window.__rrNativeEvent(name, payloadJson) 로 들어온다.
 */
(function () {
  'use strict';
  var RR = (window.RR = window.RR || {});
  var listeners = {};

  function bridge() {
    var n = window.RunReplayNative;
    return (n && typeof n.getInfo === 'function') ? n : null;
  }

  RR.native = {
    available: function () { return !!bridge(); },
    info: function () {
      var n = bridge(); if (!n) return null;
      try { return JSON.parse(n.getInfo()); } catch (e) { return { native: true }; }
    },
    call: function (name) {
      var n = bridge(); if (!n || typeof n[name] !== 'function') return null;
      var args = Array.prototype.slice.call(arguments, 1);
      try { return n[name].apply(n, args); } catch (e) { console.warn('native.' + name + ' 실패', e); return null; }
    },
    on: function (name, fn) { (listeners[name] = listeners[name] || []).push(fn); }
  };

  window.__rrNativeEvent = function (name, payloadJson) {
    var payload = {};
    try { payload = payloadJson ? JSON.parse(payloadJson) : {}; } catch (e) { payload = {}; }
    (listeners[name] || []).forEach(function (fn) { try { fn(payload); } catch (e) { console.warn(e); } });
  };

  /* Blob을 기기 다운로드 폴더에 저장한다(청크 전송). 네이티브를 쓸 수 없으면 false. */
  RR.saveBlob = function (blob, name, done) {
    var n = bridge();
    if (!n || typeof n.beginSave !== 'function' || !blob) return false;
    var id = '';
    try { id = n.beginSave(String(name || 'run-replay.bin'), blob.type || 'application/octet-stream'); } catch (e) { id = ''; }
    if (!id) return false;

    var CHUNK = 384 * 1024, off = 0;
    function toB64(buf) {
      var bytes = new Uint8Array(buf), s = '', step = 0x8000;
      for (var i = 0; i < bytes.length; i += step) {
        s += String.fromCharCode.apply(null, bytes.subarray(i, Math.min(bytes.length, i + step)));
      }
      return btoa(s);
    }
    function fail(msg) {
      try { if (n.cancelSave) n.cancelSave(id); } catch (e) {}
      if (done) done({ ok: false, message: msg });
    }
    function next() {
      if (off >= blob.size) {
        var obj = null;
        try { obj = JSON.parse(n.endSave(id)); } catch (e) { obj = null; }
        if (done) done(obj || { ok: false, message: '저장 결과를 받지 못했어요' });
        return;
      }
      var part = blob.slice(off, off + CHUNK);
      off += CHUNK;
      var fr = new FileReader();
      fr.onload = function () {
        var ok = false;
        try { ok = n.writeChunk(id, toB64(fr.result)); } catch (e) { ok = false; }
        if (!ok) { fail('파일을 쓰지 못했어요'); return; }
        setTimeout(next, 0);
      };
      fr.onerror = function () { fail('파일을 읽지 못했어요'); };
      fr.readAsArrayBuffer(part);
    }
    setTimeout(next, 0);
    return true;
  };
})();
