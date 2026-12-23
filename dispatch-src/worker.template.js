/**
 * 배차표 — Cloudflare Worker (my-dispatch)
 *   GET  /                      앱 화면(HTML) · PWA
 *   GET  /manifest.webmanifest  PWA 매니페스트
 *   GET  /icon-*.png            홈 화면 아이콘
 *   GET  /sw.js                 오프라인 셸 서비스워커
 *   GET  /api/leave-state       B조 연차달력(my-leave-cal) 공개 상태 프록시 (CORS 없이 서버에서 조회)
 *   GET  /api/board             반장이 수동으로 고친 배차(날짜별) + 야드카 + 장비 호기 전체
 *   POST /api/board             그 날 배차 저장 (헤더 x-board-pin: 반장 코드) · {date, t,x,o,s, g, e, at}
 *                               g = 주말·휴일 반장 갱수 지정(0~6, null이면 해제) / 야간 갱수 코드("n2","na-3"…) · e = 야간 후반(01:00 이후) 종료 시각(1~7시, null이면 07:00) · g·e만 보내면 배차는 그대로 둔다
 *   DELETE /api/board?date=     그 날 배차를 자동 편성으로 되돌림
 *   GET  /api/yard              그 날 야드카(1.5배차 휴식 타임 중 시작·끝 타임 08·11 / 13·17 / 19·(21) / 01시) 전체
 *   POST /api/yard              그 날 야드카 저장 (헤더 x-board-pin: 반장 코드)
 *   DELETE /api/yard?date=      그 날 야드카 비움
 *   GET  /api/host              그 날 장비 호기 배정(전반 줄 · 21시 퇴근 줄 · 후반 줄의 2번·3번 자리) 전체
 *   POST /api/host              그 날 장비 호기 저장 (헤더 x-board-pin: 반장 코드)
 *   DELETE /api/host?date=      그 날 장비 호기 비움
 *   GET  /api/seq               🔢 반장이 고친 순번 시작 번호(상시 · 토요일 3번 자리 · 21시) 전체
 *   POST /api/seq               순번 시작 번호 저장 (헤더 x-board-pin) · {kind:'auto'|'sat'|'night', date, no} · no=null 이면 그 날 지정 해제
 *   DELETE /api/seq?kind=&date= 그 날 순번 지정 해제 · ?all=1 이면 세 가지 모두 자동으로
 *   GET  /api/pulse             10:00·14:00 정기 반영 ICT 스냅샷 읽기
 *   POST /api/pulse             my-ict /api/ict 응답을 받아 스냅샷 저장
 *   GET  /api/hist?date=YYYY-MM-DD[&id=]  그 날 발송된 알림 스냅샷 이력(hist:{iso}) — 알림 보낸 순간의 페이지 (같은 날·같은 시점 p 는 최신 1개만)
 *   POST /api/hist              (헤더 x-board-pin) 알림 없이 지금 화면을 확정본 페이지로 저장 {date,p,sum,ctx} — 같은 p 기존 항목은 교체(최신 1개 유지)
 *   GET  /api/health            상태 확인
 *
 *  ── 🔐 번호 · 비밀번호 인증 (KV auth_v1 · 평문 저장 없음 · 1·8·9번=반장 권한) ──
 *   GET  /api/auth/status?no=N           번호가 비번을 바꿨는지 {ok, no, changed} (비번·해시는 반환 안 함)
 *   POST /api/auth/login  {no, pw}       로그인 → {ok, no, isLead, changed, token} (처음이면 1234)
 *   POST /api/auth/change-pw {no,oldPw,newPw}|{token,newPw} → {ok, no, changed:true} (최소 4자)
 *   POST /api/auth/reset-pw {actorNo,token,targetNo} → {ok, targetNo, changed:false} (1·8·9번 인증만)
 *   편집 API(/api/board·yard·host·seq·hist·push/send)는 x-board-pin: 기존 PIN 또는 1·8·9번 토큰(x-auth-token) 둘 다 통과
 *
 *  ── 웹 푸시(앱 알림) ──
 *   GET  /api/push/key          VAPID 공개키 (앱이 PushSubscription 에 넣는다)
 *   POST /api/push/sub          이 기기 구독 등록·갱신 {sub, me, role}
 *   POST /api/push/unsub        이 기기 구독 해제 {endpoint}
 *   GET  /api/push/stat         구독 기기 수·최근 발송 상태 (반장 화면용)
 *   POST /api/push/send         반장 수동 알림 (헤더 x-board-pin: 반장 코드) {title, body, target:'auto'|'all', date, snap:{p,sum,ctx}}
 *                               snap 을 함께 보내면 hist:{date} 에 새 페이지로 쌓고 푸시 URL 을 /?d=날짜&snap=id 로 보낸다
 *  발송 시점 스냅샷 이력(hist:{iso}) — 자동 14:00·22:00(runSlot)·반장 수동 발송 직전에 그 순간의 입력(연차달력·ICT·반차배·야드카·호기·순번)을
 *  한 페이지로 저장한다. 기존 board·yard·host·seq_anchors·pulse 키는 건드리지 않는다(별도 키 hist:{iso}).
 *   GET  /api/push/cron?slot=1400|2200&pin=1234   정기 알림 즉시 실행(중복 방지 · force=1 로 무시 · 옛 1430 별칭)
 *   GET  /api/push/ict-check?pin=1234[&dry=1][&sim=1][&send=1]  ICT 본선 변동 감시 즉시 실행(기본은 ict_watch 기록만 · send=1 일 때만 반장 기기에 푸시 · 2026-12-21 푸시 끔)
 *   GET  /api/dispatch-check?slot=14|22[&date=]   13:50·21:50 사전 확인 — 요약 + 애매한 조건(ambiguous[])
 *   GET  /api/dispatch-precheck?slot=14|22&pin=1234[&dry=1][&send=1]  사전 확인 크론 즉시 실행(기록만 · send=1 일 때만 반장 기기에 푸시 · 2026-12-21 푸시 끔)
 *  🔔 알림 tag 는 모두 PUSH_TAG='dispatch' 하나 — 새 알림이 이전 배차 알림을 덮어써 알림창에 최신 1개만 남는다.
 *   Cloudflare Cron(triggers) → scheduled():
 *     0 5 * * *  = 14:00 KST 자동 배차 알림        (0 13 * * *  = 22:00 KST 야간 후반/24시 퇴근 알림)
 *     50 4,12 * * * = 13:50 KST 사전 확인(14) · 21:50 KST 사전 확인(22)  — Workers 무료 Cron 5개 한도라 한 줄로 묶음
 *     0,30 6-13 * * * = 15:00~22:30 KST ICT 본선 변동 감시(ict_watch 동기화만 · 푸시 끔) · 0 0,4 * * * = 09:00·13:00 KST 연차달력 동기화
 *     (계정 Cron 5개: 0 0,4 · 50 4,12 · 0,30 6-13 · 0 5 · 0 13. 옛 30 5(14:30) · 50 4 · 50 12 · 0 0/0 4 도 같은 뜻으로 받아 준다)
 *
 *  연차달력 조회는 서비스 바인딩(env.LEAVE_CAL) 우선, 없으면 공개 API 직접 조회.
 *  연차달력 데이터는 읽기만 한다. 반장 수동 편집본만 BOARD_KV 에 저장해
 *  반원들이 같은 화면을 함께 본다.
 */

const HTML = __HTML__;
const MANIFEST = __MANIFEST__;
const SW_JS = __SW__;
const ICONS = __ICONS__;

const UPSTREAM = 'https://my-leave-cal.201fs.workers.dev';
const CORS = {
  'access-control-allow-origin': '*',
  'access-control-allow-headers': 'content-type,x-board-pin,x-auth-token',
  'access-control-allow-methods': 'GET,POST,DELETE,OPTIONS'
};
const BOARD_PIN = '1234';
/* 🔐 번호 · 비밀번호 인증 — 1·8·9번(반장·부반장)이 [반장] 화면 권한을 가진다 */
const AUTH_KEY = 'auth_v1';
const AUTH_LEAD_NOS = [1, 8, 9];
const AUTH_INIT_PW = '1234';      /* 안내된 초기 기본 비밀번호 — 저장은 해시로만, 비교도 해시로만 한다 */
const AUTH_MIN_LEN = 4, AUTH_MAX_LEN = 32, AUTH_MAX_NO = 22;
const AUTH_SESS_DAYS = 180, AUTH_MAX_SESS = 80;
const BOARD_KEY = 'board';
const BOARD_MAX_DATES = 400;
/* 🔢 순번 수정 — 기존 board · yard · host 와 섞지 않도록 별도 키를 쓴다(기존 데이터는 그대로) */
const SEQ_KEY = 'seq_anchors';
const SEQ_MAX_DATES = 80;
const SEQ_KINDS = { auto: 22, sat: 22, night: 17 };
/* 🗂️ 발송 시점 스냅샷 이력 — 알림 보낸 순간의 배차표를 1페이지씩 hist:{iso} 에 쌓는다(기존 키 건드리지 않음) */
const HIST_PREFIX = 'hist:';
const HIST_KEEP_DAYS = 30;          /* 최근 30일 보관 */
const HIST_MAX_ITEMS = 12;          /* 하루 최대 페이지 수(넘으면 오래된 것부터 버림) */
const HIST_CTX_MAX = 220000;        /* ctx JSON 최대 길이(약 220KB) */

function json(data, status, extra) {
  const headers = Object.assign({
    'content-type': 'application/json; charset=utf-8',
    'cache-control': 'no-store'
  }, CORS, extra || {});
  return new Response(JSON.stringify(data), { status: status || 200, headers: headers });
}

function bytesFromB64(b64) {
  const bin = atob(b64);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

function objOf(o) {
  return (o && typeof o === 'object' && !Array.isArray(o)) ? o : {};
}

/* 연차달력 상태에서 배차표에 필요한 값만 남긴다 (반장 코드 pin 등은 넘기지 않는다) */
function pickState(d) {
  d = d || {};
  const days = {}, assign = {};
  const dIn = objOf(d.days), aIn = objOf(d.assign);
  for (const k of Object.keys(dIn)) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(k) || !Array.isArray(dIn[k])) continue;
    const arr = dIn[k].map(function (x) { return Math.round(+x); })
      .filter(function (x) { return x >= 1 && x <= 22; });
    if (arr.length) days[k] = Array.from(new Set(arr)).sort(function (a, b) { return a - b; });
  }
  for (const k of Object.keys(aIn)) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(k) || !Array.isArray(aIn[k])) continue;
    const arr = aIn[k].map(function (x) { return Math.round(+x); })
      .filter(function (x) { return x >= 1 && x <= 22; });
    if (arr.length) assign[k] = Array.from(new Set(arr));
  }
  const names = {}, holidays = {}, holOff = {}, nightGangs = {};
  const nIn = objOf(d.names), hIn = objOf(d.holidays), hoIn = objOf(d.holOff), gIn = objOf(d.nightGangs);
  for (const k of Object.keys(nIn)) {
    if (typeof nIn[k] === 'string' && nIn[k].trim()) names[k] = nIn[k].trim().slice(0, 12);
  }
  for (const k of Object.keys(hIn)) {
    if (/^\d{4}-\d{2}-\d{2}$/.test(k) && typeof hIn[k] === 'string' && hIn[k].trim()) holidays[k] = hIn[k].trim();
  }
  for (const k of Object.keys(hoIn)) {
    if (/^\d{4}-\d{2}-\d{2}$/.test(k) && hoIn[k]) holOff[k] = 1;
  }
  for (const k of Object.keys(gIn)) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(k)) continue;
    let v = String(gIn[k] == null ? '' : gIn[k]);
    if (v === '5') v = '4';
    if (v === '0' || v === '2' || v === '3' || v === '4') nightGangs[k] = v;
  }
  const iso = function (v) { return (typeof v === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(v)) ? v : ''; };
  return {
    days: days,
    assign: assign,
    names: names,
    holidays: holidays,
    holOff: holOff,
    nightGangs: nightGangs,
    startWd: Math.round(+d.startWd) || 7,
    startWe: Math.round(+d.startWe) || 1,
    startWdFrom: iso(d.startWdFrom),
    startWeFrom: iso(d.startWeFrom),
    weAuto: d.weAuto !== false
  };
}

/* ---------- 반장 수동 편집본 (KV) ----------
 *  board[iso] = { t, x, o, s, sm, at, by }  ← 반장이 고친 그날 배차(선택) · sm = 단독 줄 자리별 개별 메모 {키: 글}
 *  board[iso].g = 0~6                  ← 주말·휴일 반장 갱수 지정(선택, 0 = 전원 휴무)
 *  board[iso].g = "n0"|"n2"|"n3"|"n4"  ← 야간 평일 반장 갱수 지정(전·후반 같은 값)
 *  board[iso].g = "na-2"|"n0-3"|"n4-a"…  ← 야간 전반-후반 갱수를 따로 지정(a = 그 구간 자동(ICT))
 *  g만 있는 날은 t를 넣지 않으므로 배차 자동 편성에 영향을 주지 않는다. */
/* 야간 갱수 코드 검사 — 앞이 전반(19~24시: a·0·2·3·4·e) · 뒤가 후반(24시~07시: a·0·2·3·4·5·e)
 *  🦅 e = 독수리만(배차 줄 0줄 + 단독 칸 sx2) — 2026-12-23 추가 */
function nightGVal(raw) {
  if (typeof raw !== 'string') return null;
  const m = /^n(a|[0-5]|e)(?:-(a|[0-5]|e))?$/.exec(raw);
  if (!m) return null;
  const a = m[1];
  if (a === '5') return null;                 /* 전반은 4갱(4~5갱)까지만 */
  return raw;
}
/* 주간조 일요일 갱수 코드 — s + 주간 전반·주간 후반·야간 전반·야간 후반 (각 a = 자동(ICT), 0~6 = 반장 지정 · 주간 최대 6갱=12대, 야간 최대 5갱=10대) */
function sunGVal(raw) {
  if (typeof raw !== 'string') return null;
  return /^s(a|[0-6])(?:-(a|[0-6])){3}$/.test(raw) ? raw : null;
}
function gangCodeVal(raw) {
  if (raw === 'e') return 'e';                /* 🦅 독수리만(휴일·일요일 주간) */
  return nightGVal(raw) || sunGVal(raw);
}
/* 후발조 출근 시각 지정(board[iso].lt) — "08"~"24" · "01"~"06"(두 자리 시) · "x"(본선 취소 · 후발조 휴식) */
const LT_HOUR_RE = /^(?:0[8-9]|1[0-9]|2[0-4]|0[1-6])$/;
function boardLTVal(v) {
  if (!v || typeof v !== 'object') return null;
  const raw = v.lt;
  if (raw === undefined || raw === null || raw === '') return null;
  const s = String(raw);
  if (s === 'x') return 'x';
  if (LT_HOUR_RE.test(s)) return s;
  const n = Math.round(+s);
  if (isFinite(n) && n >= 1 && n <= 24) {
    const t = (n < 10 ? '0' : '') + n;
    if (LT_HOUR_RE.test(t)) return t;
  }
  return null;
}
function boardGangVal(v) {
  if (!v || typeof v !== 'object') return null;
  const raw = v.g;
  if (raw === undefined || raw === null || raw === '') return null;
  if (typeof raw === 'string') return gangCodeVal(raw);   /* 야간·일요일 갱수 코드 */
  const n = Math.round(+raw);
  return (isFinite(n) && n >= 0 && n <= 6) ? n : null;
}
function boardEndVal(v){
  if (!v || typeof v !== 'object') return null;
  const raw = v.e;
  if (raw === undefined || raw === null || raw === '') return null;
  const n = Math.round(+raw);
  return (isFinite(n) && n >= 1 && n <= 7) ? n : null;
}
/* 야간 평일 전반(19:00~24:00) 종료 시각 — 20~23시(없으면 24:00 기본). 전반 녹색 바 표시용 */
function boardE1Val(v){
  if (!v || typeof v !== 'object') return null;
  const raw = v.e1;
  if (raw === undefined || raw === null || raw === '') return null;
  const n = Math.round(+raw);
  return (isFinite(n) && n >= 20 && n <= 23) ? n : null;
}
/* 종료 시각 1분 올림 규칙 (2026-12-23) — "종료 시간이 1분이라도 넘기면 다음 시간" 06:30→7 · 03:00→3 · 03:10→4 (앱 endCeilHourOfTime 과 같은 규칙) */
function endCeilHourS(t) {
  const m = /^(\d{1,2}):(\d{2})$/.exec(String(t || '').trim());
  if (!m) return null;
  const hh = Math.round(+m[1]), mi = Math.round(+m[2]);
  if (!(hh >= 0 && hh <= 23) || !(mi >= 0 && mi <= 59)) return null;
  return hh + (mi > 0 ? 1 : 0);
}
/* ✂ 분리 종료 구분선(se2 · se) 중 가장 늦은 시각을 1분 올림 — se2 는 1~7시, se 는 20~24시로 다듬는다 */
function seEndHourS(rec, key) {
  const arr = (rec && Array.isArray(rec[key])) ? rec[key] : [];
  let mx = null;
  arr.forEach(function (x) {
    if (!x || typeof x !== 'object') return;
    let h = endCeilHourS(x.t); if (h === null) return;
    if (key === 'se2') h = Math.min(7, Math.max(1, h));
    else h = Math.min(24, Math.max(20, h));
    if (mx === null || h > mx) mx = h;
  });
  return mx;
}
/* 야간 평일 후반 종료 시각 — 앱 nightEndHour 와 같은 규칙:
 *  반장 지정(e) 우선 → ✂ 분리 종료(se2) 1분 올림과 ICT 자동 중 늦은 쪽 → 기본 07:00 */
function nightEndEffS(rec, ne) {
  const manE = (rec && Math.round(+rec.e) >= 1 && Math.round(+rec.e) <= 7) ? Math.round(+rec.e) : null;
  if (manE !== null) return manE;
  const seH = seEndHourS(rec, 'se2');
  const autoE = (ne && ne.seg2 && ne.e) ? ne.e : null;
  if (seH !== null) return Math.max(seH, autoE !== null ? autoE : 0);
  return autoE !== null ? autoE : 7;
}
/* 일요일·공휴일 퇴근(끝나는) 시각 — [전반, 후반, 야간전반, 야간후반] (1~24시) 또는 null */
function boardTEVal(v){
  if (!v || typeof v !== 'object') return null;
  const raw = v.te;
  if (!Array.isArray(raw)) return null;
  const out = []; let any = false;
  for (let i = 0; i < 4; i++) {
    const x = raw[i];
    if (x === null || x === undefined || x === '') { out.push(null); continue; }
    const n = Math.round(+x);
    if (isFinite(n) && n >= 1 && n <= 24) { out.push(n); any = true; } else out.push(null);
  }
  return any ? out : null;
}
/* 출퇴근 직접 지정 — [{k:'0'..'3'(일요일 구간)|'h'(공휴일)|'n2'(야간 후반)|'n1'(야간 평일 전반), h:1~24, d:'in'|'out', f:1~22, t:1~22}] 또는 null */
function boardTCVal(v) {
  if (!v || typeof v !== 'object') return null;
  const raw = v.tc;
  if (!Array.isArray(raw)) return null;
  const out = [];
  raw.slice(0, 24).forEach(function (e) {
    if (!e || typeof e !== 'object') return;
    const k = String(e.k == null ? '' : e.k);
    if (['0', '1', '2', '3', 'h', 'n2', 'n1'].indexOf(k) < 0) return;
    const h = Math.round(+e.h);
    if (!(isFinite(h) && h >= 1 && h <= 24)) return;
    if (e.d !== 'in' && e.d !== 'out') return;
    let f = Math.round(+e.f), t = Math.round(+e.t);
    if (!(isFinite(f) && isFinite(t) && f >= 1 && t >= 1 && f <= 22 && t <= 22)) return;
    if (f > t) { const tmp = f; f = t; t = tmp; }
    out.push({ k: k, h: h, d: e.d, f: f, t: t });
  });
  return out.length ? out : null;
}
/* 야간 후반 배차 방식 — 'same'(전반과 동일) | 'chg'(후반만 변경) 또는 null */
function boardN2Val(v) {
  if (!v || typeof v !== 'object') return null;
  const raw = v.n2;
  return (raw === 'same' || raw === 'chg') ? raw : null;
}
/* 야간 후반 수동 자리(board[iso].t2) — 후반 줄 [[a,b,gt], ...] 최대 6줄 · 번호 1~22 또는 null */
function boardT2Val(v) {
  if (!v || typeof v !== 'object' || !Array.isArray(v.t2)) return null;
  const out = [];
  v.t2.slice(0, 6).forEach(function (row) {
    if (!Array.isArray(row)) return;
    const r = [null, null, null];
    for (let k = 0; k < 3; k++) {
      const x = row[k];
      if (x === null || x === undefined || x === '') continue;
      const n = Math.round(+x);
      if (isFinite(n) && n >= 1 && n <= 22) r[k] = n;
    }
    out.push(r);
  });
  return out;   /* 빈 [] 도 의미 있음 — 후반 배차 줄 0줄(단독 칸만) */
}
/* 한 줄 메모 80자까지(옛 board[iso].memo 필드 호환) */
function cleanMemo(v) {
  return String(v == null ? '' : v).replace(/\s+/g, ' ').trim().slice(0, 80);
}
/* 단독 배차 줄 자리별 개별 메모(board[iso].sm {키: 메모}) — 키는 자리 기준(x21_1a · s2_1a 등) · 글 60자 · 최대 30칸 */
function cleanSlotMemo(v) {
  return String(v == null ? '' : v).replace(/\s+/g, ' ').trim().slice(0, 60);
}
function cleanSM(v) {
  const out = {};
  if (!v || typeof v !== 'object' || Array.isArray(v)) return out;
  let n = 0;
  Object.keys(v).forEach(function (k) {
    if (n >= 30) return;
    if (!/^[a-z0-9_]{1,16}$/.test(k)) return;
    const mv = cleanSlotMemo(v[k]);
    if (mv) { out[k] = mv; n++; }
  });
  return out;
}
/* 추가 단독 칸(board[iso].sx · 야·후 sx2) — 사람 번호(1~22) 또는 null(빈 칸) 최대 12칸(주간 12대 상한). 빈 칸도 자리로 유지한다. */
function cleanSX(v) {
  if (!Array.isArray(v)) return [];
  const out = [];
  v.slice(0, 12).forEach(function (x) {
    if (x === null || x === undefined || x === '') { out.push(null); return; }
    const n = Math.round(+x);
    out.push((isFinite(n) && n >= 1 && n <= 22) ? n : null);
  });
  return out;
}
/* ✂ 분리 종료 구분선(board[iso].se · se2) — {k:'r'|'s', n:0..12, t:'HH:MM', m?:메모} · n=0 은 맨 위(첫 줄 앞) */
function cleanSE(v) {
  if (!Array.isArray(v)) return [];
  const out = [], seen = {};
  v.slice(0, 16).forEach(function (x) {
    if (!x || typeof x !== 'object') return;
    const k = (x.k === 's') ? 's' : 'r';
    const n = Math.round(+x.n);
    if (!(n >= 0 && n <= 12)) return;
    const mm = /^(\d{1,2}):(\d{2})$/.exec(String(x.t == null ? '' : x.t).trim());
    if (!mm) return;
    const hh = Math.round(+mm[1]), mi = Math.round(+mm[2]);
    if (!(hh >= 0 && hh <= 23) || !(mi >= 0 && mi <= 59)) return;
    const key = k + ':' + n; if (seen[key]) return; seen[key] = 1;
    const e = { k: k, n: n, t: (hh < 10 ? '0' : '') + hh + ':' + (mi < 10 ? '0' : '') + mi };
    const m = (typeof x.m === 'string') ? x.m.replace(/\s+/g, ' ').trim().slice(0, 40) : '';
    if (m) e.m = m;
    out.push(e);
  });
  return out;
}
function recHasFields(rec) {
  if (!rec || typeof rec !== 'object') return false;
  return Object.keys(rec).some(function (k) { return k !== 'at' && k !== 'by' && rec[k] !== undefined && rec[k] !== null; });
}
/* 메모만 저장(t 없음) — 기존 배차·지정 레코드를 그대로 두고 memo·sm·at·by 만 바꾼 새 레코드를 돌려준다.
 * body 에 memo 만 있으면 sm 유지, sm 만 있으면 memo 유지(둘 다 오면 둘 다 반영). */
function memoRecOf(prev, body) {
  const rec = Object.assign({}, prev || {});
  if (body && Object.prototype.hasOwnProperty.call(body, 'memo')) {
    const mv = cleanMemo(body.memo);
    if (mv) rec.memo = mv; else delete rec.memo;
  }
  let smOut = null;
  if (body && Object.prototype.hasOwnProperty.call(body, 'sm')) {
    smOut = cleanSM(body.sm);
    if (Object.keys(smOut).length) rec.sm = smOut; else delete rec.sm;
  } else if (rec.sm !== undefined) {
    const smKeep = cleanSM(rec.sm);
    if (Object.keys(smKeep).length) rec.sm = smKeep; else delete rec.sm;
  }
  rec.at = (body && typeof body.at === 'string' && /^\d{4}-\d{2}-\d{2}T/.test(body.at)) ? body.at : new Date().toISOString();
  rec.by = (body && typeof body.by === 'string') ? body.by.trim().slice(0, 12) : '반장';
  return { rec: rec, memo: (typeof rec.memo === 'string') ? rec.memo : '', sm: smOut !== null ? smOut : (rec.sm || {}) };
}
function boardRec(v) {
  if (!v || typeof v !== 'object') return null;
  const hasG = Object.prototype.hasOwnProperty.call(v, 'g');
  let g = null;
  if (hasG) {
    if (v.g === null || v.g === '') g = null;          /* 지정 해제 */
    else if (typeof v.g === 'string') {                 /* 야간·일요일 갱수 코드 */
      g = gangCodeVal(v.g);
      if (g === null) return null;
    } else {
      const n = Math.round(+v.g);
      if (!(isFinite(n) && n >= 0 && n <= 6)) return null;
      g = n;
    }
  }
  const hasE = Object.prototype.hasOwnProperty.call(v, 'e');
  let e = null;
  if (hasE) {
    if (v.e === null || v.e === '') e = null;          /* 지정 해제 → 기본 07:00 */
    else {
      const n = Math.round(+v.e);
      if (!(isFinite(n) && n >= 1 && n <= 7)) return null;
      e = n;
    }
  }
  const hasE1 = Object.prototype.hasOwnProperty.call(v, 'e1');
  let e1 = null;
  if (hasE1) {
    if (v.e1 === null || v.e1 === '') e1 = null;       /* 지정 해제 → 기본 24:00 */
    else {
      const n = Math.round(+v.e1);
      if (!(isFinite(n) && n >= 20 && n <= 24)) return null;
      e1 = (n < 24) ? n : null;                        /* 24시 = 기본값(저장 안 함) */
    }
  }
  const at0 = (typeof v.at === 'string' && /^\d{4}-\d{2}-\d{2}T/.test(v.at)) ? v.at : new Date().toISOString();
  const by0 = (typeof v.by === 'string') ? v.by.trim().slice(0, 12) : '반장';
  /* 자리 비움(반차·조퇴) 목록 */
  function parseV(src, skip) {
    if (!Array.isArray(src)) return [];
    const out = [], seen = {}, skip2 = skip || {};
    src.slice(0, 22).forEach(function (it) {
      if (!it || typeof it !== 'object') return;
      const n = Math.round(+it.n);
      if (!(n >= 1 && n <= 22) || seen[n] || skip2[n]) return;
      seen[n] = 1;
      const o = { n: n };
      if (it.t !== null && it.t !== undefined && it.p) {
        const t2 = Math.round(+it.t);
        if (t2 >= 1 && t2 <= 6 && ['a', 'b', 'gt'].indexOf(it.p) >= 0) { o.t = t2; o.p = it.p; }
      }
      if (it.s !== null && it.s !== undefined && it.s !== '') {
        const s2 = Math.round(+it.s);
        if (s2 >= 1 && s2 <= 22 && s2 !== n) {
          o.s = s2;
          if (it.sf === 'x' || it.sf === 'o' || it.sf === 't') {
            o.sf = it.sf;
            if (it.sf === 't') {
              const st2 = Math.round(+it.st);
              if (st2 >= 1 && st2 <= 6 && ['a', 'b', 'gt'].indexOf(it.sp) >= 0) { o.st = st2; o.sp = it.sp; }
              else { delete o.sf; }
            }
          }
        }
      }
      out.push(o);
    });
    return out;
  }
  const hasTE = Object.prototype.hasOwnProperty.call(v, 'te');
  let te = null;
  if (hasTE) {
    if (v.te === null || v.te === '') te = null;
    else te = boardTEVal(v);
  }
  /* 🕘 21시 퇴근 인원수 수동 지정(board[iso].ec) — 0~6, null 이면 자동(갱수 기준) */
  const hasEC = Object.prototype.hasOwnProperty.call(v, 'ec');
  let ecV = null;
  if (hasEC) {
    if (v.ec === null || v.ec === '') ecV = null;
    else {
      const n = Math.round(+v.ec);
      if (!(isFinite(n) && n >= 0 && n <= 6)) return null;
      ecV = n;
    }
  }
  const hasTC = Object.prototype.hasOwnProperty.call(v, 'tc');
  let tc = null;
  if (hasTC) {
    if (v.tc === null || v.tc === '') tc = null;
    else tc = boardTCVal(v);
  }
  const hasLT = Object.prototype.hasOwnProperty.call(v, 'lt');
  let lt = null;
  if (hasLT) {
    if (v.lt === null || v.lt === '') lt = null;
    else { lt = boardLTVal(v); if (lt === null) return null; }
  }
  const hasN2 = Object.prototype.hasOwnProperty.call(v, 'n2');
  let n2 = null;
  if (hasN2) {
    if (v.n2 === null || v.n2 === '') n2 = null;
    else if (v.n2 === 'same' || v.n2 === 'chg') n2 = v.n2;
    else return null;
  }
  const hasT2 = Object.prototype.hasOwnProperty.call(v, 't2');
  let t2 = null;
  if (hasT2) {
    if (v.t2 === null || v.t2 === '') t2 = null;
    else { t2 = boardT2Val(v); if (t2 === null) return null; }
  }
  const hasMemo = Object.prototype.hasOwnProperty.call(v, 'memo');
  const memoV = hasMemo ? cleanMemo(v.memo) : '';
  const hasSM = Object.prototype.hasOwnProperty.call(v, 'sm');
  let smV = {};
  if (hasSM) {
    if (v.sm === null || v.sm === '') smV = {};
    else if (typeof v.sm !== 'object' || Array.isArray(v.sm)) return null;
    else smV = cleanSM(v.sm);
  }
  const hasSX = Object.prototype.hasOwnProperty.call(v, 'sx');
  let sxV = null;
  if (hasSX) {
    if (v.sx === null || v.sx === '') sxV = null;
    else if (!Array.isArray(v.sx)) return null;
    else { const sxA = cleanSX(v.sx); sxV = sxA.length ? sxA : null; }
  }
  /* 야간 후반 단독 칸(board[iso].sx2) — 빈 [] 도 그대로 저장(전반 sx 와 독립, 없으면 하위 호환 sx) */
  const hasSX2 = Object.prototype.hasOwnProperty.call(v, 'sx2');
  let sx2V = null;
  if (hasSX2) {
    if (v.sx2 === null || v.sx2 === '') sx2V = null;
    else if (!Array.isArray(v.sx2)) return null;
    else sx2V = cleanSX(v.sx2);
  }
  /* ✂ 분리 종료 구분선(se = 주·야·전 / se2 = 야·후) */
  const hasSE = Object.prototype.hasOwnProperty.call(v, 'se');
  let seV = null;
  if (hasSE) {
    if (v.se === null || v.se === '') seV = null;
    else if (!Array.isArray(v.se)) return null;
    else { const seA = cleanSE(v.se); seV = seA.length ? seA : null; }
  }
  const hasSE2 = Object.prototype.hasOwnProperty.call(v, 'se2');
  let se2V = null;
  if (hasSE2) {
    if (v.se2 === null || v.se2 === '') se2V = null;
    else if (!Array.isArray(v.se2)) return null;
    else { const se2A = cleanSE(v.se2); se2V = se2A.length ? se2A : null; }
  }
  if (!Array.isArray(v.t)) {
    const onlyV = parseV(v.v, {});
    if ((!hasG || g === null) && (!hasEC || ecV === null) && (!hasE || e === null) && (!hasE1 || e1 === null) && (!hasTE || te === null) && (!hasTC || tc === null) && (!hasLT || lt === null) && (!hasN2 || n2 === null) && (!hasT2 || t2 === null) && (!hasSX || sxV === null) && (!hasSX2 || sx2V === null) && (!hasSE || seV === null) && (!hasSE2 || se2V === null) && !memoV && !Object.keys(smV).length && !onlyV.length) return null;
    const only = { at: at0, by: by0 };                 /* 갱수·종료 시각·끝나는 시간·출퇴근 지정·후발조 시각·후반 방식·자리 비움·추가 단독 칸만 지정한 날 */
    if (hasG && g !== null) only.g = g;
    if (hasEC && ecV !== null) only.ec = ecV;
    if (hasE && e !== null) only.e = e;
    if (hasE1 && e1 !== null) only.e1 = e1;
    if (hasTE && te !== null) only.te = te;
    if (hasTC && tc !== null) only.tc = tc;
    if (hasLT && lt !== null) only.lt = lt;
    if (hasN2 && n2 !== null) only.n2 = n2;
    if (hasT2 && t2 !== null) only.t2 = t2;
    if (memoV) only.memo = memoV;
    if (hasSM && Object.keys(smV).length) only.sm = smV;
    if (hasSX && sxV !== null) only.sx = sxV;
    if (hasSX2 && sx2V !== null) only.sx2 = sx2V;
    if (hasSE && seV !== null) only.se = seV;
    if (hasSE2 && se2V !== null) only.se2 = se2V;
    if (onlyV.length) only.v = onlyV;
    return only;
  }
  const t = v.t.slice(0, 6).map(function (row) {
    if (!Array.isArray(row)) return null;
    return row.slice(0, 3).map(function (n) {
      const x = Math.round(+n);
      return (x >= 1 && x <= 22) ? x : null;
    });
  });
  const x = Array.isArray(v.x) ? v.x.map(function (n) {
    const y = Math.round(+n);
    return (y >= 1 && y <= 22) ? y : null;
  }).filter(function (n) { return n !== null; }).slice(0, 22) : [];
  /* 배차표에 선 사람은 여유·휴무 목록에서 뺀다 */
  const onBoard = {};
  t.forEach(function (row) { (row || []).forEach(function (n) { if (n) onBoard[n] = 1; }); });
  x.forEach(function (n) { onBoard[n] = 1; });
  if (sxV) sxV.forEach(function (n) { if (n) onBoard[n] = 1; });
  if (sx2V) sx2V.forEach(function (n) { if (n) onBoard[n] = 1; });
  /* o = 배차 바꿈으로 휴무(교대)가 된 사람 */
  const o = Array.isArray(v.o) ? v.o.map(function (n) {
    const y = Math.round(+n);
    return (y >= 1 && y <= 22) ? y : null;
  }).filter(function (n) { return n !== null && !onBoard[n]; }).slice(0, 22) : [];
  /* s = 배차 바꿈 기록 [{a, b, at, la, lb}] (la·lb = 바꾸기 전 자리/휴무) */
  const s = Array.isArray(v.s) ? v.s.slice(-40).map(function (it) {
    if (!it || typeof it !== 'object') return null;
    const a = Math.round(+it.a), b = Math.round(+it.b);
    if (!(a >= 1 && a <= 22) || !(b >= 1 && b <= 22) || a === b) return null;
    const sat = (typeof it.at === 'string' && /^\d{4}-\d{2}-\d{2}T/.test(it.at)) ? it.at : '';
    const sla = (typeof it.la === 'string') ? it.la.trim().slice(0, 20) : '';
    const slb = (typeof it.lb === 'string') ? it.lb.trim().slice(0, 20) : '';
    return { a: a, b: b, at: sat, la: sla, lb: slb };
  }).filter(function (it) { return it !== null; }) : [];
  const at = (typeof v.at === 'string' && /^\d{4}-\d{2}-\d{2}T/.test(v.at)) ? v.at : new Date().toISOString();
  const by = (typeof v.by === 'string') ? v.by.trim().slice(0, 12) : '반장';
  const rec = { t: t, x: x, at: at, by: by, o: o, s: s };
  if (hasG && g !== null) rec.g = g;
  if (hasEC && ecV !== null) rec.ec = ecV;
  if (hasE && e !== null) rec.e = e;
  if (hasE1 && e1 !== null) rec.e1 = e1;
  if (hasTE && te !== null) rec.te = te;
  if (hasTC && tc !== null) rec.tc = tc;
  if (hasLT && lt !== null) rec.lt = lt;
  if (hasN2 && n2 !== null) rec.n2 = n2;
  if (hasT2 && t2 !== null) rec.t2 = t2;
  if (memoV) rec.memo = memoV;
  if (hasSM && Object.keys(smV).length) rec.sm = smV;
  if (hasSX && sxV !== null) rec.sx = sxV;
  if (hasSX2 && sx2V !== null) rec.sx2 = sx2V;
  if (hasSE && seV !== null) rec.se = seV;
  if (hasSE2 && se2V !== null) rec.se2 = se2V;
  const skipV = {}; x.forEach(function (n) { skipV[n] = 1; }); Object.keys(onBoard).forEach(function (k) { skipV[k] = 1; });
  const vv = parseV(v.v, skipV);
  if (vv.length) rec.v = vv;
  return rec;
}

/* 야드카(날짜별) — { y: [{s:'08'|'10'|'11'|'13'|'15'|'17'|'19'|'21'|'23'|'01'|'03'|'05'| 옛 12·18·24·02·04·06, no:'1'..'14', w:[회원번호], who:'옛 자유입력'}], at, by } */
function yardRec(v) {
  if (!v || typeof v !== 'object' || !Array.isArray(v.y)) return null;
  const seen = {};
  const y = v.y.slice(0, 20).map(function (it) {
    if (!it || typeof it !== 'object') return null;
    const s = String(it.s == null ? '' : it.s);
    if (!/^(?:0[1-9]|1[0-9]|2[0-4])$/.test(s)) return null;
    if (seen[s]) return null;
    let no = String(it.no == null ? '' : it.no).replace(/[^0-9]/g, '').slice(0, 2);
    if (no) {
      const nn = Math.round(+no);
      no = (nn >= 1 && nn <= 14) ? String(nn) : '';
    }
    let w = [];
    if (Array.isArray(it.w)) {
      w = Array.from(new Set(it.w.map(function (x) { return Math.round(+x); })
        .filter(function (x) { return x >= 1 && x <= 22; }))).slice(0, 8);
    }
    const who = (typeof it.who === 'string') ? it.who.trim().slice(0, 24) : '';
    if (!no && !w.length && !who) {
      /* 야간 4번째 야드카(01~06시)는 사람이 비어 있어도 고른 시각을 남긴다 */
      if (['01', '02', '03', '04', '05', '06'].indexOf(s) >= 0) { seen[s] = 1; return { s: s, no: '', w: [], who: '' }; }
      return null;
    }
    seen[s] = 1;
    return { s: s, no: no, w: w, who: who };
  }).filter(function (it) { return it !== null; });
  const at = (typeof v.at === 'string' && /^\d{4}-\d{2}-\d{2}T/.test(v.at)) ? v.at : new Date().toISOString();
  const by = (typeof v.by === 'string') ? v.by.trim().slice(0, 12) : '반장';
  return { y: y, at: at, by: by };
}

/* 장비 호기(날짜별) — { h: { '1a': 3, '1b': 7, ... }, at, by }
 *  키: 전반 줄 '1a'/'1b' (6줄) · 21시 퇴근 줄 'x21_1a'/'x21_1b' · 후반 줄 's2_1a'/'s2_1b' · 추가 단독 칸 'sx_1a'~'sx_6a' */
const HOST_KEY_RE = /^(?:[1-6][ab]|x21_[1-9][ab]|s2_(?:[1-9]|10)[ab]|sx_(?:[1-9]|1[0-2])a|s2x_(?:[1-9]|1[0-2])a)$/;
function hostRec(v) {
  if (!v || typeof v !== 'object') return null;
  const src = (v.h && typeof v.h === 'object' && !Array.isArray(v.h)) ? v.h : {};
  const h = {};
  Object.keys(src).slice(0, 80).forEach(function (k) {
    if (!HOST_KEY_RE.test(k)) return;
    const n = Math.round(+src[k]);
    if (n >= 1 && n <= 14) h[k] = n;
  });
  const at = (typeof v.at === 'string' && /^\d{4}-\d{2}-\d{2}T/.test(v.at)) ? v.at : new Date().toISOString();
  const by = (typeof v.by === 'string') ? v.by.trim().slice(0, 12) : '반장';
  return { h: h, at: at, by: by };
}

async function readBoard(env) {
  if (!env || !env.BOARD_KV) return { rev: 0, board: {}, yard: {}, host: {}, stored: false };
  try {
    const raw = await env.BOARD_KV.get(BOARD_KEY);
    if (!raw) return { rev: 0, board: {}, yard: {}, host: {}, stored: true };
    const j = JSON.parse(raw);
    return {
      rev: Number(j && j.rev) || 0,
      board: (j && j.board && typeof j.board === 'object' && !Array.isArray(j.board)) ? j.board : {},
      yard: (j && j.yard && typeof j.yard === 'object' && !Array.isArray(j.yard)) ? j.yard : {},
      host: (j && j.host && typeof j.host === 'object' && !Array.isArray(j.host)) ? j.host : {},
      stored: true
    };
  } catch (e) {
    return { rev: 0, board: {}, yard: {}, host: {}, stored: false };
  }
}

async function writeBoard(env, rev, board, yard, host) {
  await env.BOARD_KV.put(BOARD_KEY, JSON.stringify({ rev: rev, board: board, yard: yard, host: host || {} }));
}

function trimDates(obj, max) {
  const keys = Object.keys(obj).sort();
  if (keys.length > max) keys.slice(0, keys.length - max).forEach(function (k) { delete obj[k]; });
  return obj;
}

/* ---------- 🔢 순번 수정 (KV seq_anchors) ----------
 *  { rev, at, a: { auto:{ "2026-12-18": 5 }, sat:{ … }, night:{ … } } }
 *  각 항목은 "그 날부터 그 번호로 시작"이라는 뜻이고, 그 뒤 근무일은 앱이 그 번호에서 이어서 계산한다. */
function seqRec(v) {
  const a = { auto: {}, sat: {}, night: {} };
  if (!v || typeof v !== 'object') return a;
  for (const k of Object.keys(SEQ_KINDS)) {
    const src = objOf(v[k]);
    for (const d of Object.keys(src)) {
      if (!/^\d{4}-\d{2}-\d{2}$/.test(d)) continue;
      const n = Math.round(+src[d]);
      if (isFinite(n) && n >= 1 && n <= SEQ_KINDS[k]) a[k][d] = n;
    }
    trimDates(a[k], SEQ_MAX_DATES);
  }
  return a;
}
async function readSeq(env) {
  if (!env || !env.BOARD_KV) return { rev: 0, at: null, a: seqRec(null), stored: false };
  try {
    const raw = await env.BOARD_KV.get(SEQ_KEY);
    if (!raw) return { rev: 0, at: null, a: seqRec(null), stored: true };
    const j = JSON.parse(raw);
    return {
      rev: Number(j && j.rev) || 0,
      at: (j && typeof j.at === 'string') ? j.at : null,
      a: seqRec(j && j.a),
      stored: true
    };
  } catch (e) {
    return { rev: 0, at: null, a: seqRec(null), stored: false };
  }
}
async function writeSeq(env, rev, a) {
  await env.BOARD_KV.put(SEQ_KEY, JSON.stringify({ rev: rev, at: new Date().toISOString(), a: a }));
}

/* ================= 🔐 번호 · 비밀번호 인증 (KV auth_v1) =================
 *  전 조원(1~22번)이 자기 번호 + 비밀번호로 인증한다. 처음 기본 비밀번호는 1234 이고 인증 뒤 본인이 바꾼다.
 *  번호별 비밀번호는 평문 저장 없이 salt + SHA-256 해시로만 저장한다(KV auth_v1 · 비번/해시는 절대 응답에 내보내지 않는다).
 *  [반장] 화면 권한은 1·8·9번(LEAD_NOS) 인증 세션만. 기존 PIN 헤더(x-board-pin)도 호환 유지.
 *    GET  /api/auth/status?no=N              → { ok, no, changed }
 *    POST /api/auth/login      {no, pw}      → { ok, no, isLead, changed, token }
 *    POST /api/auth/change-pw  {no, oldPw, newPw} 또는 {token, newPw} → { ok, no, changed:true }
 *    POST /api/auth/reset-pw   {actorNo, token, targetNo} → { ok, targetNo, changed:false }  (1·8·9 인증만)
 *  auth_v1 = { v:1, rev, t, users:{ "8": { salt, hash, changed:true, at } }, sessions:{ "<token>": { no, at, exp } } } */
function authNoOf(v) {
  if (v === null || v === undefined || typeof v === 'boolean' || typeof v === 'object') return 0;
  if (String(v).trim() === '') return 0;
  const n = Number(v);
  if (!isFinite(n) || Math.floor(n) !== n || n < 1 || n > AUTH_MAX_NO) return 0;
  return n;
}
function authHex(buf) {
  const b = new Uint8Array(buf); let s = '';
  for (let i = 0; i < b.length; i++) s += (b[i] < 16 ? '0' : '') + b[i].toString(16);
  return s;
}
function authRandHex(nBytes) {
  const a = new Uint8Array(nBytes); crypto.getRandomValues(a); return authHex(a);
}
async function authSha256(s) {
  const buf = await crypto.subtle.digest('SHA-256', utf8(String(s)));
  return authHex(buf);
}
async function authHashPw(salt, pw) { return authSha256(String(salt) + ':' + String(pw)); }
function authInitSalt(no) { return 'init:' + no; }
function authIsChanged(doc, no) {
  const u = doc && doc.users ? doc.users[String(no)] : null;
  return !!(u && u.changed === true && u.salt && u.hash);
}
async function authCheckPw(doc, no, pw) {
  const u = doc && doc.users ? doc.users[String(no)] : null;
  if (u && u.changed === true && u.salt && u.hash) return (await authHashPw(u.salt, pw)) === u.hash;
  /* 아직 안 바꾼 번호 — 초기값 1234 도 해시로 비교한다(평문 비교 없음) */
  return (await authHashPw(authInitSalt(no), pw)) === (await authHashPw(authInitSalt(no), AUTH_INIT_PW));
}
async function authLoad(env) {
  const empty = { v: 1, rev: 0, t: null, users: {}, sessions: {} };
  if (!env || !env.BOARD_KV) return empty;
  try {
    const raw = await env.BOARD_KV.get(AUTH_KEY);
    if (!raw) return empty;
    const j = JSON.parse(raw);
    const users = {}, sessions = {};
    const ju = objOf(j && j.users), js = objOf(j && j.sessions);
    for (const k of Object.keys(ju)) {
      const n = authNoOf(k); const u = ju[k];
      if (!n || !u || typeof u !== 'object') continue;
      if (u.changed === true && typeof u.salt === 'string' && typeof u.hash === 'string') users[String(n)] = { salt: u.salt, hash: u.hash, changed: true, at: String(u.at || '') };
    }
    const now = Date.now();
    for (const k of Object.keys(js)) {
      const s = js[k]; const n = authNoOf(s && s.no);
      if (!n || !/^[0-9a-f]{32,128}$/.test(k)) continue;
      if (s.exp && Number(s.exp) < now) continue;
      sessions[k] = { no: n, at: Number(s.at) || now, exp: Number(s.exp) || (now + AUTH_SESS_DAYS * 86400000) };
    }
    return { v: 1, rev: Number(j && j.rev) || 0, t: (j && j.t) || null, users: users, sessions: sessions };
  } catch (e) { return empty; }
}
async function authSave(env, doc) {
  doc.rev = (Number(doc.rev) || 0) + 1;
  doc.t = new Date().toISOString();
  await env.BOARD_KV.put(AUTH_KEY, JSON.stringify(doc));
  return doc.rev;
}
function authSessionOf(doc, token) {
  const tk = String(token || '');
  if (!tk || !/^[0-9a-f]{32,128}$/.test(tk)) return null;
  const s = doc && doc.sessions ? doc.sessions[tk] : null;
  if (!s) return null;
  if (s.exp && Number(s.exp) < Date.now()) return null;
  return s;
}
function authPruneSessions(doc) {
  const now = Date.now();
  Object.keys(doc.sessions || {}).forEach(function (k) { const s = doc.sessions[k]; if (!s || (s.exp && s.exp < now)) delete doc.sessions[k]; });
  const left = Object.keys(doc.sessions || {});
  if (left.length > AUTH_MAX_SESS) {
    left.sort(function (a, b) { return (doc.sessions[a].at || 0) - (doc.sessions[b].at || 0); });
    left.slice(0, left.length - AUTH_MAX_SESS).forEach(function (k) { delete doc.sessions[k]; });
  }
}
/* 반장 편집 API 인증 — 기존 PIN 헤더(x-board-pin: 1234) 또는 1·8·9번 인증 토큰(x-auth-token) 둘 다 통과 */
async function leadAuthOk(request, env) {
  if (request.headers.get('x-board-pin') === BOARD_PIN) return true;
  const tk = String(request.headers.get('x-auth-token') || '');
  if (!tk) return false;
  const doc = await authLoad(env);
  const s = authSessionOf(doc, tk);
  return !!(s && AUTH_LEAD_NOS.indexOf(s.no) >= 0);
}

/* ================= 🗂️ 발송 시점 스냅샷 이력 (KV hist:{iso}) =================
 *  hist:{iso} = { rev, date, items: [ { id, at, hhmm, date, p, src, by, title, body, sum, ctx } ] }
 *    p   = day(주) | n1(야·전) | n2(야·후)
 *    src = auto1400 · auto2200 · manual
 *    ctx = 그 순간 화면을 그대로 다시 그리는 입력: leave(연차달력) · ict · boards · board · yard · host · anch · seq · early
 *  앱(app.html)은 /api/hist 로 받아 이력 탭을 만들고, 스냅샷 페이지는 ctx 로 그 순간 그대로 다시 그린다(읽기 전용). */
function kstHhmmS(ms) {
  const d = new Date((ms || Date.now()) + 9 * 3600000);
  return p2s(d.getUTCHours()) + ':' + p2s(d.getUTCMinutes());
}
function histKeyOf(iso) { return HIST_PREFIX + String(iso || ''); }
function histMetaOf(it) {
  return { id: it.id, at: it.at, hhmm: it.hhmm, date: it.date, p: it.p, src: it.src, by: it.by || null,
    title: it.title || '', body: it.body || '', sum: it.sum || '' };
}
async function readHist(env, iso) {
  if (!env || !env.BOARD_KV || !/^\d{4}-\d{2}-\d{2}$/.test(String(iso || ''))) return { rev: 0, date: iso, items: [] };
  try {
    const raw = await env.BOARD_KV.get(histKeyOf(iso));
    if (!raw) return { rev: 0, date: iso, items: [] };
    const j = JSON.parse(raw);
    const items = (j && Array.isArray(j.items)) ? j.items.filter(function (x) { return x && typeof x === 'object' && x.id; }) : [];
    return { rev: Number(j && j.rev) || 0, date: iso, items: items };
  } catch (e) { return { rev: 0, date: iso, items: [] }; }
}
function histViewVal(v) { return (v === 'n1' || v === 'n2') ? v : 'day'; }
async function histPrune(env, today) {
  /* 30일 지난 hist:{iso} 키 정리 — KV list 를 못 쓰는 환경이면 조용히 넘어간다 */
  if (!env || !env.BOARD_KV || typeof env.BOARD_KV.list !== 'function') return 0;
  const cutoff = addDaysS(today || kstToday(), -HIST_KEEP_DAYS);
  let removed = 0, cursor = null, guard = 0;
  try {
    do {
      const res = await env.BOARD_KV.list({ prefix: HIST_PREFIX, cursor: cursor, limit: 100 });
      const keys = (res && res.keys) || [];
      for (let i = 0; i < keys.length; i++) {
        const nm = String((keys[i] && keys[i].name) || '');
        const iso = nm.slice(HIST_PREFIX.length);
        if (/^\d{4}-\d{2}-\d{2}$/.test(iso) && iso < cutoff) {
          if (typeof env.BOARD_KV.delete === 'function') { await env.BOARD_KV.delete(nm); removed++; }
        }
      }
      cursor = (res && res.list_complete === false) ? res.cursor : null;
    } while (cursor && guard++ < 20);
  } catch (e) { return removed; }
  return removed;
}
async function histAdd(env, rec) {
  if (!env || !env.BOARD_KV || !rec || !/^\d{4}-\d{2}-\d{2}$/.test(String(rec.date || ''))) return null;
  const iso = rec.date;
  const h = await readHist(env, iso);
  const used = {};
  h.items.forEach(function (x) { used[x.id] = 1; });
  let id;
  do { id = 's' + Date.now().toString(36) + Math.random().toString(36).slice(2, 5); } while (used[id]);
  const at = (typeof rec.at === 'string' && /^\d{4}-\d{2}-\d{2}T/.test(rec.at)) ? rec.at : new Date().toISOString();
  const item = {
    id: id, at: at, hhmm: kstHhmmS(Date.parse(at) || Date.now()), date: iso, p: histViewVal(rec.p),
    src: (rec.src === 'auto1400' || rec.src === 'auto2200' || rec.src === 'manual' || rec.src === 'saved') ? rec.src : 'manual',
    by: (typeof rec.by === 'string') ? rec.by.trim().slice(0, 12) : null,
    title: String(rec.title || '').slice(0, 80), body: String(rec.body || '').slice(0, 240),
    sum: String(rec.sum || '').slice(0, 160),
    ctx: (rec.ctx && typeof rec.ctx === 'object') ? rec.ctx : null
  };
  /* 같은 날·같은 시점(p: day · n1 야·전 · n2 야·후)은 최신 1개만 남긴다 — 기존 같은 p 항목은 교체하고
   *  맨 뒤(가장 최근)로 옮긴다. 다른 날짜·다른 p·과거 확정본은 건드리지 않는다.
   *  기존에 실제 발송본(auto1400·auto2200·manual)이 있었는데 새 항목이 점검용 저장본(saved)으로 교체하면
   *  그 날은 이미 발송이 나간 날이므로 sentCarry 로 표시해 연차달력 발송 확정(sent)이 풀리지 않게 한다. */
  const sameP = h.items.filter(function (x) { return x.p === item.p; });
  if (item.src === 'saved' && sameP.some(lsHasSentItemS)) item.sentCarry = 1;
  let items = h.items.filter(function (x) { return x.p !== item.p; }).concat([item]);
  if (items.length > HIST_MAX_ITEMS) items = items.slice(items.length - HIST_MAX_ITEMS);
  try { await env.BOARD_KV.put(histKeyOf(iso), JSON.stringify({ rev: (h.rev || 0) + 1, date: iso, items: items })); }
  catch (e) { return null; }
  try { await histPrune(env, kstToday()); } catch (e) {}
  return histMetaOf(item);
}
/* 서버가 가진 ICT(packed) 를 앱이 쓰는 ICT.data 모양으로 — 스냅샷 ctx.ict 는 앱 모양 그대로다 */
function ictAppShapeS(ict) {
  if (!ict || !Array.isArray(ict.list)) return null;
  const vl = (ict.vessels && Array.isArray(ict.vessels.list)) ? ict.vessels.list : [];
  const vs = [];
  vl.forEach(function (v) {
    if (!v || !v.atb || v.atd) return;
    vs.push({ vslvvd: String(v.vslvvd || ''), name: String(v.name || v.vslvvd || ''), berth: String(v.berth || ''),
      statusText: String(v.statusText || ''), atb: v.atb || null, atd: v.atd || null, etd: v.etd || null,
      cranes: (Array.isArray(v.cranes) ? v.cranes : []).map(function (c) { return { n: String((c && (c.name || c.n)) || ''), estDone: String((c && c.estDone) || '') }; }) });
  });
  return { base: String(ict.base || ''), days: Math.round(+ict.days) || 9, schedule: ict.list.slice(0, 120),
    vessels: vs.slice(0, 12), yardShift: Math.max(0, Math.round(+((ict.yard || {}).shiftCnt)) || 0) };
}
/* 자동 알림(runSlot) 직전 스냅샷 ctx — 그 순간 서버가 가진 연차달력·ICT·반차배·야드카·호기·순번 */
async function snapCtxServer(env, iso) {
  const ctx = { leave: null, ict: null, boards: {}, board: null, yards: {}, yard: null, host: null, anch: { auto: {}, sat: {}, night: {} } };
  try { const ls = await fetchLeaveStateRaw(env); if (ls && ls.data) ctx.leave = pickState(ls.data); } catch (e) {}
  try { ctx.ict = ictAppShapeS(await ictData(env)); } catch (e) {}
  try {
    const st = await readBoard(env);
    ctx.boards = (st.board && typeof st.board === 'object') ? st.board : {};
    ctx.board = ctx.boards[iso] || null;
    ctx.yards = (st.yard && typeof st.yard === 'object') ? st.yard : {};
    ctx.yard = (st.yard || {})[iso] || null;
    ctx.host = (st.host || {})[iso] || null;
  } catch (e) {}
  try { const sq = await readSeq(env); ctx.anch = (sq && sq.a) ? sq.a : ctx.anch; } catch (e) {}
  return ctx;
}
/* 클라이언트가 보낸 스냅샷 ctx 에서 필요한 키만 남긴다 */
function cleanSnapCtx(v) {
  if (!v || typeof v !== 'object' || Array.isArray(v)) return null;
  const out = {};
  if (v.leave && typeof v.leave === 'object') out.leave = v.leave;
  if (v.ict && typeof v.ict === 'object') out.ict = v.ict;
  if (v.boards && typeof v.boards === 'object' && !Array.isArray(v.boards)) out.boards = v.boards;
  if (v.board && typeof v.board === 'object' && !Array.isArray(v.board)) out.board = v.board;
  if (v.yards && typeof v.yards === 'object' && !Array.isArray(v.yards)) out.yards = v.yards;
  if (v.yard && typeof v.yard === 'object') out.yard = v.yard;
  if (v.host && typeof v.host === 'object' && !Array.isArray(v.host)) out.host = v.host;
  if (v.anch && typeof v.anch === 'object' && !Array.isArray(v.anch)) out.anch = v.anch;
  if (v.seq && typeof v.seq === 'object' && !Array.isArray(v.seq)) out.seq = v.seq;
  if (v.early && typeof v.early === 'object' && !Array.isArray(v.early)) out.early = v.early;
  return out;
}
/* 알림 URL 에서 배차 날짜·시점 읽기 — "/?d=2026-12-21&p=n1" → { date:'2026-12-21', p:'n1' } */
function snapViewOfUrl(u) {
  const s = String(u || '');
  const dm = /[?&]d=(\d{4}-\d{2}-\d{2})/.exec(s);
  const pm = /[?&]p=(day|n1|n2)/.exec(s);
  return { date: dm ? dm[1] : null, p: pm ? pm[1] : 'day' };
}

async function fetchLeaveState(env) {
  const init = { headers: { accept: 'application/json' }, cf: { cacheTtl: 0 } };
  let res = null, source = '';

  /* ① 서비스 바인딩 — 워커끼리 *.workers.dev 공개 주소로 부르면 404가 나므로 바인딩을 쓴다 */
  if (env && env.LEAVE_CAL && typeof env.LEAVE_CAL.fetch === 'function') {
    try {
      res = await env.LEAVE_CAL.fetch(new Request('https://leave-cal.internal/api/state', init));
      if (res && res.ok) source = 'binding';
      else res = null;
    } catch (e) { res = null; }
  }

  /* ② 바인딩이 없거나 실패하면 공개 API 직접 조회 */
  if (!res) {
    try {
      res = await fetch(UPSTREAM + '/api/state', init);
      if (res && res.ok) source = 'public';
      else res = null;
    } catch (e) { res = null; }
  }

  if (!res) return json({ ok: false, error: 'upstream_unreachable' }, 502);

  let body;
  try { body = await res.json(); } catch (e) { return json({ ok: false, error: 'upstream_bad_json' }, 502); }
  if (!body || body.ok !== true || !body.data) return json({ ok: false, error: 'upstream_bad_state' }, 502);

  return json({
    ok: true,
    source: source,
    rev: Number(body.rev) || 0,
    savedAt: body.savedAt || null,
    fetchedAt: new Date().toISOString(),
    data: pickState(body.data)
  });
}

/* ================= 웹 푸시 (Web Push · VAPID · aes128gcm) =================
 *  BOARD_KV 새 키만 쓴다 — 기존 board · yard · host · pulse 는 건드리지 않는다.
 *    push_subs   [{ e: endpoint, s: sub, me: 1~22, role: 'lead'|'member', at, ua }]
 *    push_vapid  { pub, priv }              없으면 처음 쓸 때 만들어 저장
 *    push_sent   { '1430:2026-12-18': {at, sent, fail} }   같은 슬롯 중복 발송 방지
 */
const PUSH_SUBS_KEY = 'push_subs';
const PUSH_VAPID_KEY = 'push_vapid';
const PUSH_SENT_KEY = 'push_sent';
const PUSH_MAX_SUBS = 300;
const PUSH_SUBJECT = 'mailto:201fs@naver.com';
const PUSH_TTL = 86400;
/* 🔔 알림 tag 통일(2026-12-21) — 자동(14:00·22:00)·반장 수동·사전 확인 모두 같은 tag 라
 * 새 알림이 이전 알림을 덮어써서 안드로이드 알림창에 항상 최신 1개만 남는다(renotify 로 다시 울림). */
const PUSH_TAG = 'dispatch';
/* 2026-12-21 최동경님 요청 — 알림이 여러 개 쌓이고 자주 울리는 문제 해결:
 * 30분마다 오던 본선 변동(ICT) 푸시와 13:50·21:50 사전 확인 푸시는 끈다.
 * 푸시로 나가는 것은 14:00·22:00 정기 배차 알림(runSlot)과 반장 수동 발송(🔔 조원에게 알림 보내기)만.
 * ICT 감시(ict_watch 스냅샷 갱신)와 사전 확인(dispatch_check 기록)은 그대로 유지한다. */
const ICT_PUSH_ENABLED = false;
const PRECHECK_PUSH_ENABLED = false;
/* 주간 상주(18~22번) — 야간 근무 주 평일에는 야간 알림에서 뺀다 */
const RES_NOS = [18, 19, 20, 21, 22];
const WEEK_ANCHOR = '2026-11-16';          /* 이 주가 주간 근무 주 (앱과 같은 기준) */
const DOW_KO = ['일', '월', '화', '수', '목', '금', '토'];
const ICT_URL = 'https://my-ict.201fs.workers.dev/api/ict';
const HOLIDAYS = {
  '2026-01-01': '신정',
  '2026-02-16': '설날 연휴', '2026-02-17': '설날', '2026-02-18': '설날 연휴',
  '2026-03-01': '삼일절', '2026-03-02': '삼일절 대체',
  '2026-05-01': '노동절', '2026-05-05': '어린이날',
  '2026-05-24': '부처님오신날', '2026-05-25': '부처님오신날 대체',
  '2026-06-03': '지방선거일', '2026-06-06': '현충일', '2026-07-17': '제헌절',
  '2026-08-15': '광복절', '2026-08-17': '광복절 대체',
  '2026-09-24': '추석 연휴', '2026-09-25': '추석', '2026-09-26': '추석 연휴',
  '2026-10-03': '개천절', '2026-10-05': '개천절 대체', '2026-10-09': '한글날',
  '2026-12-25': '성탄절',
  '2027-01-01': '신정',
  '2027-02-06': '설날 연휴', '2027-02-07': '설날', '2027-02-08': '설날 연휴', '2027-02-09': '설날 대체',
  '2027-03-01': '삼일절', '2027-05-01': '노동절', '2027-05-03': '노동절 대체', '2027-05-05': '어린이날',
  '2027-05-13': '부처님오신날', '2027-06-06': '현충일', '2027-07-17': '제헌절', '2027-07-19': '제헌절 대체',
  '2027-08-15': '광복절', '2027-08-16': '광복절 대체',
  '2027-09-14': '추석 연휴', '2027-09-15': '추석', '2027-09-16': '추석 연휴',
  '2027-10-03': '개천절', '2027-10-04': '개천절 대체', '2027-10-09': '한글날', '2027-10-11': '한글날 대체',
  '2027-12-25': '성탄절', '2027-12-27': '성탄절 대체'
};

/* ---- base64url ---- */
function b64uDec(s) {
  s = String(s || '').replace(/-/g, '+').replace(/_/g, '/');
  while (s.length % 4) s += '=';
  const bin = atob(s);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}
function b64uEnc(buf) {
  const b = (buf instanceof Uint8Array) ? buf : new Uint8Array(buf);
  let s = '';
  for (let i = 0; i < b.length; i++) s += String.fromCharCode(b[i]);
  return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}
function utf8(s) { return new TextEncoder().encode(String(s)); }
function catBuf() {
  let len = 0;
  const parts = [];
  for (let i = 0; i < arguments.length; i++) {
    const a = arguments[i];
    if (!a) continue;
    const u = (a instanceof Uint8Array) ? a : new Uint8Array(a);
    parts.push(u); len += u.length;
  }
  const out = new Uint8Array(len);
  let p = 0;
  parts.forEach(function (u) { out.set(u, p); p += u.length; });
  return out;
}
function u32(n) { return new Uint8Array([(n >>> 24) & 255, (n >>> 16) & 255, (n >>> 8) & 255, n & 255]); }
async function hkdf(salt, ikm, info, len) {
  const k = await crypto.subtle.importKey('raw', ikm, 'HKDF', false, ['deriveBits']);
  const bits = await crypto.subtle.deriveBits({ name: 'HKDF', hash: 'SHA-256', salt: salt, info: info }, k, len * 8);
  return new Uint8Array(bits);
}

/* ---- VAPID 키 (KV 에 한 번 만들어 두고 계속 쓴다) ---- */
let VAPID_MEM = null;
async function getVapid(env) {
  if (VAPID_MEM) return VAPID_MEM;
  if (env && env.VAPID_PUBLIC && env.VAPID_PRIVATE) {
    VAPID_MEM = { pub: String(env.VAPID_PUBLIC), priv: String(env.VAPID_PRIVATE) };
    return VAPID_MEM;
  }
  if (env && env.BOARD_KV) {
    try {
      const raw = await env.BOARD_KV.get(PUSH_VAPID_KEY);
      if (raw) {
        const j = JSON.parse(raw);
        if (j && j.pub && j.priv) { VAPID_MEM = { pub: String(j.pub), priv: String(j.priv) }; return VAPID_MEM; }
      }
    } catch (e) { /* 새로 만든다 */ }
  }
  const kp = await crypto.subtle.generateKey({ name: 'ECDSA', namedCurve: 'P-256' }, true, ['sign', 'verify']);
  const jwk = await crypto.subtle.exportKey('jwk', kp.privateKey);
  const pub = catBuf(new Uint8Array([4]), b64uDec(jwk.x), b64uDec(jwk.y));
  VAPID_MEM = { pub: b64uEnc(pub), priv: String(jwk.d), x: jwk.x, y: jwk.y };
  if (env && env.BOARD_KV) {
    try { await env.BOARD_KV.put(PUSH_VAPID_KEY, JSON.stringify({ pub: VAPID_MEM.pub, priv: VAPID_MEM.priv, at: new Date().toISOString() })); }
    catch (e) { /* 저장 실패해도 이 요청은 진행 */ }
  }
  return VAPID_MEM;
}
async function vapidAuth(env, endpoint) {
  const v = await getVapid(env);
  const aud = new URL(endpoint).origin;
  const header = b64uEnc(utf8(JSON.stringify({ typ: 'JWT', alg: 'ES256' })));
  const exp = Math.floor(Date.now() / 1000) + 12 * 3600;
  const payload = b64uEnc(utf8(JSON.stringify({ aud: aud, exp: exp, sub: PUSH_SUBJECT })));
  let x = v.x, y = v.y;
  if (!x || !y) {
    const p = b64uDec(v.pub);
    x = b64uEnc(p.slice(1, 33)); y = b64uEnc(p.slice(33, 65));
  }
  const key = await crypto.subtle.importKey('jwk',
    { kty: 'EC', crv: 'P-256', x: x, y: y, d: v.priv, ext: true }, { name: 'ECDSA', namedCurve: 'P-256' }, false, ['sign']);
  const sig = await crypto.subtle.sign({ name: 'ECDSA', hash: 'SHA-256' }, key, utf8(header + '.' + payload));
  return 'vapid t=' + header + '.' + payload + '.' + b64uEnc(new Uint8Array(sig)) + ', k=' + v.pub;
}

/* ---- 본문 암호화 (RFC 8291 · aes128gcm / RFC 8188) ---- */
async function encryptPush(sub, text, opt) {
  opt = opt || {};
  const uaPub = b64uDec(sub.keys.p256dh);
  const authSecret = b64uDec(sub.keys.auth);
  let asPriv = null, asPub = null;
  if (opt.asJwk) {
    asPriv = await crypto.subtle.importKey('jwk', opt.asJwk, { name: 'ECDH', namedCurve: 'P-256' }, false, ['deriveBits']);
    asPub = opt.asPub ? b64uDec(opt.asPub) : null;
  } else {
    const kp = await crypto.subtle.generateKey({ name: 'ECDH', namedCurve: 'P-256' }, true, ['deriveBits']);
    asPriv = kp.privateKey;
    asPub = new Uint8Array(await crypto.subtle.exportKey('raw', kp.publicKey));
  }
  if (!asPub) throw new Error('asPub required');
  const uaKey = await crypto.subtle.importKey('raw', uaPub, { name: 'ECDH', namedCurve: 'P-256' }, false, []);
  const shared = new Uint8Array(await crypto.subtle.deriveBits({ name: 'ECDH', public: uaKey }, asPriv, 256));
  const ikm = await hkdf(authSecret, shared, catBuf(utf8('WebPush: info\u0000'), uaPub, asPub), 32);
  const salt = opt.salt ? b64uDec(opt.salt) : crypto.getRandomValues(new Uint8Array(16));
  const cek = await hkdf(salt, ikm, utf8('Content-Encoding: aes128gcm\u0000'), 16);
  const nonce = await hkdf(salt, ikm, utf8('Content-Encoding: nonce\u0000'), 12);
  const aesKey = await crypto.subtle.importKey('raw', cek, { name: 'AES-GCM' }, false, ['encrypt']);
  const plain = catBuf(utf8(text), new Uint8Array([2]));            /* [2] = 마지막 레코드 구분자 */
  const ct = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv: nonce }, aesKey, plain));
  return catBuf(salt, u32(4096), new Uint8Array([asPub.length]), asPub, ct);
}

/* ---- 구독 저장소 ---- */
async function readSubs(env) {
  if (!env || !env.BOARD_KV) return [];
  try {
    const raw = await env.BOARD_KV.get(PUSH_SUBS_KEY);
    if (!raw) return [];
    const j = JSON.parse(raw);
    return Array.isArray(j) ? j.filter(function (r) { return r && typeof r.e === 'string'; }) : [];
  } catch (e) { return []; }
}
async function writeSubs(env, list) {
  if (!env || !env.BOARD_KV) return false;
  try { await env.BOARD_KV.put(PUSH_SUBS_KEY, JSON.stringify(list.slice(0, PUSH_MAX_SUBS))); return true; }
  catch (e) { return false; }
}
function pushSubRec(sub, me, role) {
  if (!sub || typeof sub !== 'object') return null;
  const ep = String(sub.endpoint || '').trim();
  if (!/^https:\/\//.test(ep) || ep.length > 900) return null;
  const k = sub.keys || {};
  const p = String(k.p256dh || ''), a = String(k.auth || '');
  if (p.length < 40 || p.length > 200 || a.length < 8 || a.length > 80) return null;
  const n = Math.round(+me);
  return {
    e: ep,
    s: { endpoint: ep, expirationTime: sub.expirationTime || null, keys: { p256dh: p, auth: a } },
    me: (isFinite(n) && n >= 1 && n <= 22) ? n : null,
    role: (role === 'lead') ? 'lead' : 'member'
  };
}

/* ---- 발송 ---- */
async function sendPushTo(env, rec, msg) {
  const body = await encryptPush(rec.s, JSON.stringify(msg));
  const auth = await vapidAuth(env, rec.s.endpoint);
  const res = await fetch(rec.s.endpoint, {
    method: 'POST',
    headers: {
      'authorization': auth,
      'content-encoding': 'aes128gcm',
      'content-type': 'application/octet-stream',
      'ttl': String(PUSH_TTL),
      'urgency': msg.urgency || 'normal'
    },
    body: body
  });
  return res.status;
}
async function pushRound(env, subs, msg) {
  const out = { ok: true, sent: 0, failed: 0, removed: 0, errors: [] };
  const list = await readSubs(env);
  const dead = {};
  for (let i = 0; i < subs.length; i++) {
    const rec = subs[i];
    try {
      const st = await sendPushTo(env, rec, msg);
      if (st >= 200 && st < 300) out.sent++;
      else {
        out.failed++;
        if (out.errors.length < 6) out.errors.push(st + ' ' + String(rec.e).slice(0, 60));
        if (st === 404 || st === 410) dead[rec.e] = 1;   /* 만료된 구독은 지운다 */
      }
    } catch (e) {
      out.failed++;
      if (out.errors.length < 6) out.errors.push('err ' + String(e && e.message || e).slice(0, 60));
    }
  }
  if (Object.keys(dead).length) {
    const keep = list.filter(function (r) { return !dead[r.e]; });
    out.removed = list.length - keep.length;
    await writeSubs(env, keep);
  }
  return out;
}

/* ================= 날짜·근무 계산 (앱 app.html 과 같은 규칙) ================= */
function p2s(n) { return n < 10 ? '0' + n : '' + n; }
function parseIsoS(s) { const a = String(s).split('-'); return { y: +a[0], m: +a[1], d: +a[2] }; }
function isoOfS(y, m, d) { return y + '-' + p2s(m) + '-' + p2s(d); }
function dateNumS(iso) { const p = parseIsoS(iso); return Date.UTC(p.y, p.m - 1, p.d); }
function dowOfS(iso) { return new Date(dateNumS(iso)).getUTCDay(); }
function addDaysS(iso, n) { const p = parseIsoS(iso); const t = new Date(dateNumS(iso) + n * 86400000); return isoOfS(t.getUTCFullYear(), t.getUTCMonth() + 1, t.getUTCDate()); }
function mondayOfS(iso) { return addDaysS(iso, -((dowOfS(iso) + 6) % 7)); }
function shiftOfS(iso) {
  const w = Math.round((dateNumS(mondayOfS(iso)) - dateNumS(WEEK_ANCHOR)) / 86400000 / 7);
  return ((((w % 2) + 2) % 2) === 0) ? 'day' : 'night';
}
function kstToday() { return new Date(Date.now() + 9 * 3600000).toISOString().slice(0, 10); }
function kstHour() { return new Date(Date.now() + 9 * 3600000).getUTCHours(); }
function isHolS(iso, state) {
  if (state && state.holOff && state.holOff[iso]) return '';
  const v = (state && state.holidays) ? state.holidays[iso] : '';
  return (typeof v === 'string' && v) ? v : (HOLIDAYS[iso] || '');
}
/* 야간 평일 근무일 = 야간 근무 주 · 월~금 · 공휴일 아님 */
function isNightWorkday(iso, state) {
  const w = dowOfS(iso);
  return shiftOfS(iso) === 'night' && w >= 1 && w <= 5 && !isHolS(iso, state);
}
function ictKstMin(s) {
  const m = String(s || '').replace(/\//g, '-').match(/^(\d{4})-(\d{1,2})-(\d{1,2})[ T](\d{1,2}):(\d{2})/);
  if (!m) return null;
  return Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5]) - 9 * 3600000;
}
async function ictData(env) {
  const out = await ictLoad(env);
  return out.data;
}
/* my-ict /api/ict 응답에서 배차 계산에 필요한 최소값만 추린다 — 일정(list) + 본선 작업현황(vessels: 크레인 estDone) + 야드(shiftCnt) */
function ictPack(j) {
  const sc = j && j.schedule;
  if (!sc || !Array.isArray(sc.list)) return null;
  const vIn = (j.vessels && Array.isArray(j.vessels.list)) ? j.vessels.list : [];
  const vessels = [];
  vIn.forEach(function (v) {
    if (!v) return;
    const cr = [];
    if (Array.isArray(v.cranes)) v.cranes.forEach(function (c) { if (c && c.estDone) cr.push({ n: String(c.name || '').slice(0, 12), estDone: String(c.estDone).slice(0, 20) }); });
    vessels.push({ vslvvd: String(v.vslvvd || '').slice(0, 20), name: String(v.name || v.vslvvd || '').slice(0, 40),
      berth: String(v.berth || '').slice(0, 8), status: String(v.status || '').slice(0, 4), statusText: String(v.statusText || '').slice(0, 16),
      atb: v.atb || null, atd: v.atd || null, etd: v.etd || null, qcQty: String(v.qcQty || '').slice(0, 12), cranes: cr });
  });
  let shiftCnt = 0;
  const yardBlocks = [];
  if (j.yard && Array.isArray(j.yard.blocks)) {
    j.yard.blocks.forEach(function (b) {
      const n = Math.round(+(b && b.shiftCnt));
      if (isFinite(n) && n > 0) { shiftCnt += n; yardBlocks.push({ blockNo: String((b && b.blockNo) || '').slice(0, 6), shiftCnt: n }); }
    });
  } else if (j.yard && j.yard.totals) { shiftCnt = Math.max(0, Math.round(+j.yard.totals.shiftCnt) || 0); }
  return { base: String(sc.base || ''), days: Math.round(+sc.days) || 9, list: sc.list,
    vessels: { list: vessels }, yard: { shiftCnt: shiftCnt, blocks: yardBlocks }, updatedAt: String(j.updatedAt || '') };
}
let ICT_ERR = null;
async function ictLoad(env) {
  const init = { headers: { accept: 'application/json' } };
  /* ① 서비스 바인딩 — 워커끼리 *.workers.dev 공개 주소로 부르면 404가 나므로 바인딩을 쓴다 */
  if (env && env.ICT && typeof env.ICT.fetch === 'function') {
    try {
      const r = await env.ICT.fetch(new Request('https://ict.internal/api/ict', init));
      if (r && r.ok) {
        const j = await r.json();
        const pk = ictPack(j);
        if (pk) {
          ICT_ERR = null;
          return { data: pk };
        }
        ICT_ERR = 'binding_bad_json';
      } else ICT_ERR = 'binding_status ' + (r ? r.status : 'null');
    } catch (e) { ICT_ERR = 'binding ' + String(e && e.message || e); }
  }
  try {
    const r = await fetch(ICT_URL, init);
    if (!r.ok) { ICT_ERR = (ICT_ERR ? ICT_ERR + ' / ' : '') + 'status ' + r.status; return { data: null }; }
    const j = await r.json();
    const pk = ictPack(j);
    if (!pk) { ICT_ERR = (ICT_ERR ? ICT_ERR + ' / ' : '') + 'bad_json'; return { data: null }; }
    ICT_ERR = null;
    return { data: pk };
  } catch (e) { ICT_ERR = (ICT_ERR ? ICT_ERR + ' / ' : '') + String(e && e.message || e); return { data: null }; }
}
function ictSegWindows(iso) {
  const p = parseIsoS(iso);
  const mid = Date.UTC(p.y, p.m - 1, p.d, 24, 0) - 9 * 3600000;
  return [{ s: Date.UTC(p.y, p.m - 1, p.d, 19, 0) - 9 * 3600000, e: mid },
          { s: mid, e: Date.UTC(p.y, p.m - 1, p.d + 1, 7, 0) - 9 * 3600000 }];
}
function ictVesselsIn(ict, w) {
  const out = [];
  const list = (ict && Array.isArray(ict.list)) ? ict.list : [];
  list.forEach(function (v) {
    const st = ictKstMin(v.atb || v.tb), en = ictKstMin(v.atd || v.td);
    if (st === null || en === null) return;
    if (st < w.e && en > w.s) out.push(v);
  });
  return out;
}
function ictNightCovers(iso, ict) {
  if (!ict || !Array.isArray(ict.list)) return false;
  const base = ictKstMin(ict.base || '');
  if (base === null) return ict.list.length > 0;
  const w = ictSegWindows(iso);
  return w[0].s >= base && w[1].e <= base + ict.days * 86400000;
}
/* qcQty("주간/야간") — "/" 왼쪽=주간(D) · 오른쪽=야간(N). 비어 있는 쪽은 0(다른 쪽 값을 끌어다 쓰지 않는다).
 * "/" 없는 한 숫자는 주간·야간 모두 그 숫자, 숫자가 없으면 둘 다 2(기본). */
function qcPartsS(v) {
  const s = (v === null || v === undefined) ? '' : String(v);
  const hasSlash = s.indexOf('/') >= 0;
  const p = s.split('/');
  const a = String(p[0] === undefined ? '' : p[0]).replace(/[^0-9]/g, '');
  const b = (p.length > 1) ? String(p[1] === undefined ? '' : p[1]).replace(/[^0-9]/g, '') : '';
  if (hasSlash) {
    if (!a && !b) return { d: 2, n: 2 };
    return { d: a ? Math.round(+a) : 0, n: b ? Math.round(+b) : 0 };
  }
  if (a) return { d: Math.round(+a), n: Math.round(+a) };
  return { d: 2, n: 2 };
}
function qcNightOf(v) { return qcPartsS(v).n; }
function segGangsFromQc(list) {
  if (!list || !list.length) return 0;
  let sum = 0;
  list.forEach(function (v) { sum += qcNightOf(v && v.qcQty); });
  if (sum <= 0) return 0;
  return Math.max(2, Math.min(5, sum));
}
/* ================= 본선 작업현황(estDone) · 야드 이적(shiftCnt) 자동 분석 =================
 *  my-ict 데이터 그대로:
 *    · 본선 작업현황 vessels.list[] — 작업중인 본선의 크레인별 예상 종료시각 cranes[].estDone
 *    · 본선 스케줄 schedule.list[] — tb/td(예정) · atb/atd(실제) · qcQty("주간/야간" QC 대수)
 *    · 야드 현황 yard.blocks[].shiftCnt 합계 — 이적 물량
 *  공휴일·일요일(이적 없음): 실제 종료시각 = 스케줄 종료(atd/td) vs 작업현황 estDone 중 늦은 쪽.
 *    그 종료시각이 어느 구간(주간 전·후반 / 야간 전·후반)까지 걸치는지로 갱수·후반 편성·끝나는 시간을 정한다.
 *  야간 평일(이적 있음): 본선 종료시각 + 이적 시간 — shiftCnt 50개당 +1시간(1~50개 +1시간 · 51~100개 +2시간 · 101~150개 +3시간 …) · 0개 +0시간.
 *    합산 종료시각이 24:00 이전이면 후반 없음(24시 전원 퇴근), 24:00을 넘기면 후반 편성 + 후반 종료 시각(01~07시).
 *  반장 지정(board[iso].g · e · tc 등)은 언제나 이 자동 계산보다 우선한다. */
const ICT_SHIFT_LIMIT = 50;
function ictWorkEstDone(v) {
  if (!v || !Array.isArray(v.cranes)) return null;
  let mx = null;
  v.cranes.forEach(function (c) { const t = ictKstMin(c && c.estDone); if (t !== null && (mx === null || t > mx)) mx = t; });
  return mx;
}
function ictWorkEstMap(ict) {
  const out = {};
  const wl = (ict && ict.vessels && Array.isArray(ict.vessels.list)) ? ict.vessels.list : [];
  wl.forEach(function (v) {
    const t = ictWorkEstDone(v); if (t === null) return;
    if (v.vslvvd) out['V:' + String(v.vslvvd)] = t;
    if (v.name) out['N:' + String(v.name)] = t;
  });
  return out;
}
function ictEstOfS(est, v) {
  const a = (v && v.vslvvd) ? est['V:' + String(v.vslvvd)] : undefined;
  const b = (v && v.name) ? est['N:' + String(v.name)] : undefined;
  let m = null;
  if (a !== undefined) m = a;
  if (b !== undefined && (m === null || b > m)) m = b;
  return m;
}
/* 구간 창 w 에 걸치는 본선들 — 스케줄 종료(atd/td)가 작업현황 estDone 보다 이르면 estDone 으로 연장한 '실제 종료'(_effEnd) */
function ictVesselsEffIn(ict, w) {
  const est = ictWorkEstMap(ict);
  const out = [], used = {};
  const list = (ict && Array.isArray(ict.list)) ? ict.list : [];
  list.forEach(function (v) {
    const st = ictKstMin(v.atb || v.tb);
    let en = ictKstMin(v.atd || v.td);
    const e2 = ictEstOfS(est, v);
    if (e2 !== null && (en === null || e2 > en)) en = e2;
    if (st === null || en === null) return;
    if (!(st < w.e && en > w.s)) return;
    const key = String(v.vslvvd || v.name || '');
    out.push(Object.assign({}, v, { _effEnd: en, _est: (e2 !== null && e2 > (ictKstMin(v.atd || v.td) || -Infinity)) ? e2 : null }));
    used[key] = 1;
  });
  ((ict && ict.vessels && Array.isArray(ict.vessels.list)) ? ict.vessels.list : []).forEach(function (v) {
    const key = String(v.vslvvd || v.name || '');
    if (used[key]) return;
    const st = ictKstMin(v.atb || v.tb), en = ictWorkEstDone(v);
    if (st === null || en === null) return;
    if (!(st < w.e && en > w.s)) return;
    out.push({ vslvvd: v.vslvvd || '', name: v.name || v.vslvvd || '', berth: v.berth || '', tb: v.atb || v.tb, td: v.etd || null,
      atb: v.atb || null, atd: v.atd || null, qcQty: String(v.qcQty || ''), state: v.status || '', stateNm: v.statusText || '',
      _effEnd: en, _est: en });
    used[key] = 1;
  });
  return out;
}
/* 작업현황 크레인 중 이 구간에서 아직 작업 중(estDone > 구간 시작)인 크레인 수 — QC 대수가 0으로 잡힌 본선이 실제로는 구간까지 이어질 때 갱수 대신 쓴다 */
function ictCranesIn(ict, w) {
  let n = 0;
  ((ict && ict.vessels && Array.isArray(ict.vessels.list)) ? ict.vessels.list : []).forEach(function (v) {
    if (!Array.isArray(v.cranes)) return;
    const st = ictKstMin(v.atb || v.tb);
    if (st === null || st >= w.e) return;
    const en = ictWorkEstDone(v);
    if (en === null || en <= w.s) return;
    v.cranes.forEach(function (c) { const t = ictKstMin(c && c.estDone); if (t !== null && t > w.s) n++; });
  });
  return n;
}
function ictShiftTotal(ict) {
  const yard = (ict && ict.yard) ? ict.yard : null;
  if (!yard) return 0;
  if (Array.isArray(yard.blocks) && yard.blocks.length) {
    let s = 0;
    yard.blocks.forEach(function (b) { const n = Math.round(+(b && b.shiftCnt)); if (isFinite(n) && n > 0) s += n; });
    return s;
  }
  if (yard.totals) { const n = Math.round(+yard.totals.shiftCnt); return (isFinite(n) && n > 0) ? n : 0; }
  const n0 = Math.round(+yard.shiftCnt);
  return (isFinite(n0) && n0 > 0) ? n0 : 0;
}
function ictShiftAddH(n) { n = Math.round(+n) || 0; return n <= 0 ? 0 : Math.ceil(n / ICT_SHIFT_LIMIT); }
/* 구간 창의 자동 갱수 — 그 구간에 걸치는 실제 본선들의 QC 합(주간/야간) → 0이면 작업현황 크레인 수로 대신 */
function ictBandGangsS(ict, w, isNight, minG) {
  const ev = ictVesselsEffIn(ict, w);
  if (!ev.length) return { g: 0, n: 0, src: 'none', crane: 0, ev: ev };
  let sum = 0;
  ev.forEach(function (v) { sum += isNight ? qcNightOf(v && v.qcQty) : qcPartsS(v && v.qcQty).d; });
  if (sum > 0) return { g: Math.max(minG, Math.min(5, sum)), n: ev.length, src: 'qc', crane: 0, ev: ev };
  const cr = ictCranesIn(ict, w);
  if (cr > 0) return { g: Math.max(minG, Math.min(5, cr)), n: ev.length, src: 'crane', crane: cr, ev: ev };
  return { g: 0, n: ev.length, src: 'none', crane: 0, ev: ev };
}
/* 날짜 기준 시각(에포크, KST) → "HH:MM"(자정 넘으면 "익일 HH:MM") */
function ictHmS(t) {
  if (t === null || t === undefined) return '';
  const d = new Date(t + 9 * 3600000);
  const hh = d.getUTCHours(), mm = d.getUTCMinutes();
  return ((hh < 12) ? '익일 ' : '') + p2s(hh) + ':' + p2s(mm);
}
function ictClockS(t) { const d = new Date(t + 9 * 3600000); return p2s(d.getUTCHours()) + ':' + p2s(d.getUTCMinutes()); }
/* 야간(19:00~익일 07:00) 종료 자동 계산 — useShift=true(야간 평일)면 야드 이적 시간을 더한다 */
function ictNightEndCalc(iso, ict, useShift) {
  const w = ictSegWindows(iso);
  const mid = w[0].e, win = { s: w[0].s, e: w[1].e };
  const ev = ictVesselsEffIn(ict, win);
  const hasVessel = ev.length > 0;
  let vesselEnd = null, vesselEndRaw = null, schedEnd = null, estDoneMax = null, estName = '';
  ev.forEach(function (v) {
    const en = v._effEnd;
    if (vesselEndRaw === null || en > vesselEndRaw) vesselEndRaw = en;
    const clip = Math.min(en, win.e);
    if (vesselEnd === null || clip > vesselEnd) vesselEnd = clip;
    const sc = ictKstMin(v.atd || v.td);
    if (sc !== null) { const s2 = Math.min(sc, win.e); if (schedEnd === null || s2 > schedEnd) schedEnd = s2; }
    if (v._est !== null && v._est !== undefined && (estDoneMax === null || v._est > estDoneMax)) { estDoneMax = v._est; estName = v.name || v.vslvvd || ''; }
  });
  const shiftCnt = ictShiftTotal(ict);
  const shiftAdd = useShift ? ictShiftAddH(shiftCnt) : 0;
  let endTotal = null, seg2 = false, e = null;
  if (hasVessel && vesselEnd !== null) {
    endTotal = vesselEnd + shiftAdd * 3600000;
    seg2 = endTotal > mid;
    if (seg2) e = Math.min(7, Math.max(1, Math.ceil((endTotal - mid) / 3600000)));
  }
  const b1 = ictBandGangsS(ict, w[0], true, 2), b2 = ictBandGangsS(ict, w[1], true, 2);
  const g1 = hasVessel ? b1.g : 0;
  let g2 = 0;
  if (seg2) g2 = b2.g > 0 ? b2.g : (g1 > 0 ? g1 : 2);
  const vOut = ev.map(function (v) {
    return { name: v.name || v.vslvvd || '', vslvvd: v.vslvvd || '', qcQty: v.qcQty || '', tb: v.tb || null, td: v.td || null,
      atb: v.atb || null, atd: v.atd || null, _planned: !v.atb, _est: v._est || null, _effEnd: v._effEnd };
  });
  return { iso: iso, hasVessel: hasVessel, vesselEnd: vesselEnd, vesselEndRaw: vesselEndRaw, schedEnd: schedEnd,
    estDoneMax: estDoneMax, estName: estName, shiftCnt: shiftCnt, shiftAdd: shiftAdd, endTotal: endTotal,
    seg2: seg2, e: e, mid: mid, win: win, g1: g1, g2: g2, b1: b1, b2: b2, vessels: vOut,
    endHHMM: (endTotal !== null) ? ictHmS(endTotal) : '', vesselHHMM: (vesselEnd !== null) ? ictHmS(vesselEnd) : '' };
}
/* 낮 구간(주간 전·후반, 공휴일 주간)의 종료 시각 자동 — 그 구간 본선들이 다 끝나는 시각을 올림한 정시(최대 구간 끝) */
function ictBandEndHourS(ict, w, minH, maxH) {
  const ev = ictVesselsEffIn(ict, w);
  if (!ev.length) return null;
  let mx = 0, past = false;
  ev.forEach(function (v) { if (v._effEnd >= w.e) past = true; const c = Math.min(v._effEnd, w.e); if (c > mx) mx = c; });
  if (past || mx <= w.s) return null;
  const d = new Date(mx + 9 * 3600000);
  let h = d.getUTCHours() + (d.getUTCMinutes() > 0 ? 1 : 0);
  if (h < minH) h = minH;
  if (h > maxH) h = maxH;
  return h;
}
/* 주간조 일요일 4구간 자동 끝나는 시각 [주간전반, 주간후반, 야간전반, 야간후반] (null = 기본 끝 시각) */
function ictSunAutoEndsS(iso, ict) {
  const p = parseIsoS(iso);
  const t = function (dd, hh) { return Date.UTC(p.y, p.m - 1, p.d + dd, hh, 0) - 9 * 3600000; };
  const w = [{ s: t(0, 8), e: t(0, 12) }, { s: t(0, 13), e: t(0, 18) }, { s: t(0, 19), e: t(0, 24) }, { s: t(1, 1), e: t(1, 7) }];
  const ne = ictNightEndCalc(iso, ict, false);
  const out = [ictBandEndHourS(ict, w[0], 9, 12), ictBandEndHourS(ict, w[1], 14, 18), null, null];
  if (ne.seg2) { out[2] = 24; out[3] = Math.min(7, Math.max(2, ne.e)); }
  else if (ne.hasVessel) { out[2] = ictBandEndHourS(ict, w[2], 20, 24); out[3] = null; }
  return { ends: out, night: ne };
}
function nightCodeReadS(v) {
  if (typeof v !== 'string') return null;
  const m = /^n(a|[0-5]|e)(?:-(a|[0-5]|e))?$/.exec(v);
  if (!m) return null;
  if (m[1] === '5') return null;
  const cv = function (x) { return (x === 'a') ? null : (x === 'e' ? 'e' : +x); };
  return { f: cv(m[1]), b: cv(m[2] === undefined ? m[1] : m[2]) };
}
function nightSegLabelS(g, seg2) {
  const s = String(g);
  if (s === 'e') return '독수리만';
  if (!seg2) return s === '0' ? '본선없음(0갱)' : (s === '2' ? '2갱' : (s === '3' ? '3갱' : (s === '4' ? '4~5갱' : '')));
  return s === '0' ? '24시 전원 퇴근(0갱)' : (s === '2' ? '2갱(6명)' : (s === '3' ? '3갱(9명)' : (s === '4' ? '4갱(12명)' : (s === '5' ? '5갱(15명)' : ''))));
}
/* ===== 야간 후반 1인 1장비 단독 배차 경계 (2026-12-20 확정) =====
 *  · 평일 야간(월~금·공휴일 아님): 후반 종료 03시 이하(te <= 3 — 2시간 이하 승무) → 1인 1장비 단독 배차
 *      · 후반 N갱이면 장비 2×N대 = 2×N명이 각자 장비 1대씩 단독 승무 · 04시 이상(te >= 4)은 1.5배차 교대(3×N명)
 *  · 평일 외(토·일·공휴일 야간): 후반 종료 02시 이하(te <= 2 — 1시간 승무)만 1인 1장비 단독 · 03시 이상(te >= 3)은 1.5배차 교대 */
function nightSoloRuleS(iso, endH, weekdayNight) {
  const h = Math.round(+endH);
  if (!(isFinite(h) && h >= 1 && h <= 7)) return false;
  return weekdayNight ? (h <= 3) : (h <= 2);
}
function nightSeg2SoloTxtS(g2, eh) {
  const n = 2 * (Math.round(+g2) || 0);
  return '1인 1장비 단독 배차 (' + n + '명 · ' + p2s(eh) + ':00 종료)';
}
/* 후반 배차 한 마디 — 단독 배차면 "1인 1장비 단독 배차 (6명 · 03:00 종료)", 교대 배차면 "3갱(9명) · 교대 배차" */
function nightSeg2DescS(g2, eh, solo) {
  return solo ? nightSeg2SoloTxtS(g2, eh) : (nightSegLabelS(g2, true) + ' · 교대 배차');
}
/* 그 날 야간 갱수 — 앱과 같은 우선순위: 반장 지정(밤 코드) → ICT 자동 → 연차달력 → 기본 3갱
 *  돌려주는 값: { g1, g2, src, known }  (g2 = 24:00~07:00 후반 갱수, 0 이면 후반 배차 없음) */
async function nightInfoServer(env, iso) {
  if (!isNightWorkday(iso, null)) return null;
  const st = await readBoard(env);
  const rec = (st.board || {})[iso] || null;
  const nc = rec ? nightCodeReadS(rec.g) : null;
  const ict = await ictData(env);
  const cover = ictNightCovers(iso, ict);
  let cal = '';
  try {
    const ls = await fetchLeaveStateRaw(env);
    const m = (ls && ls.data && ls.data.nightGangs) ? ls.data.nightGangs : {};
    let v = m[iso];
    v = (v === undefined || v === null) ? '' : String(v);
    if (v === '5') v = '4';
    cal = (v === '0' || v === '2' || v === '3' || v === '4') ? v : '';
  } catch (e) { cal = ''; }
  const wins = ictSegWindows(iso);
  /* 본선 작업현황(estDone) + 야드 이적(shiftCnt) 자동 분석 — 야간 평일은 이적 시간을 더한다 */
  const ne = cover ? ictNightEndCalc(iso, ict, true) : null;
  const seg = function (i) {
    const seg2 = i === 1;
    const pick = nc ? (seg2 ? nc.b : nc.f) : null;
    if (pick === 'e') return { g: 0, src: 'foreman', known: true, eagle: true };   /* 🦅 독수리만 */
    if (pick !== null && pick !== undefined) return { g: pick, src: 'foreman', known: true };
    if (cover) {
      const vs = ictVesselsEffIn(ict, wins[i]);
      return { g: seg2 ? ne.g2 : ne.g1, src: 'ict', known: true, n: vs.length };
    }
    if (cal !== '') return { g: +cal, src: 'cal', known: false };
    return { g: 3, src: 'default', known: false };
  };
  const s1 = seg(0), s2 = seg(1);
  const src = (s1.src === s2.src) ? s1.src : ((s1.src === 'foreman' || s2.src === 'foreman') ? 'foreman' : 'mixed');
  const eagle2 = !!s2.eagle;
  const endH = (s2.g > 0 || eagle2) ? nightEndEffS(rec, ne) : null;
  const solo = s2.g > 0 && nightSoloRuleS(iso, endH, true);
  return { g1: s1.g, g2: s2.g, src: src, known: (s1.known && s2.known), n1: s1.n, n2: s2.n, ict: !!ict, end: ne, endH: endH, solo: solo, eagle2: eagle2 };
}
async function fetchLeaveStateRaw(env) {
  const init = { headers: { accept: 'application/json' }, cf: { cacheTtl: 0 } };
  let res = null;
  if (env && env.LEAVE_CAL && typeof env.LEAVE_CAL.fetch === 'function') {
    try {
      res = await env.LEAVE_CAL.fetch(new Request('https://leave-cal.internal/api/state', init));
      if (!res || !res.ok) res = null;
    } catch (e) { res = null; }
  }
  if (!res) {
    try { res = await fetch(UPSTREAM + '/api/state', init); if (!res.ok) res = null; } catch (e) { res = null; }
  }
  if (!res) return null;
  try { const b = await res.json(); return (b && b.ok === true && b.data) ? b : null; } catch (e) { return null; }
}

/* ================= 주간조 일요일 4구간 (앱과 같은 규칙) =================
 *  주간 전반 08:00~12:00 · 주간 후반 13:00~18:00 · 야간 전반 19:00~24:00 · 야간 후반 01:00~07:00
 *  구간별 본선 QC 합계로 갱수를 정하고(주간 = / 앞 숫자, 야간 = / 뒤 숫자), 같으면 합쳐서 본다.
 *  반장 지정: board[iso].g = "s3-5-a-a" (a = 자동(ICT)) 또는 예전 숫자(0~6 = 전체 통일). */
function qcDayOfS(v) { return qcPartsS(v).d; }
function dayGangsFromQcS(list) {
  if (!list || !list.length) return 0;
  let sum = 0;
  list.forEach(function (v) { sum += qcDayOfS(v && v.qcQty); });
  if (sum <= 0) return 0;
  return Math.max(1, Math.min(5, sum));
}
function sunCodeReadS(v) {
  if (typeof v !== 'string') return null;
  if (!/^s(a|[0-6])(?:-(a|[0-6])){3}$/.test(v)) return null;
  const p = v.slice(1).split('-');
  const cv = function (x) { return (x === 'a') ? null : +x; };
  return { raw: v, v: [cv(p[0]), cv(p[1]), cv(p[2]), cv(p[3])] };
}
function sunWindowsS(iso) {
  const p = parseIsoS(iso);
  const t = function (dd, hh) { return Date.UTC(p.y, p.m - 1, p.d + dd, hh, 0) - 9 * 3600000; };
  return [
    { k: 'd1', part: 'day', label: '주간 전반', from: '08:00', to: '12:00', s: t(0, 8), e: t(0, 12) },
    { k: 'd2', part: 'day', label: '주간 후반', from: '13:00', to: '18:00', s: t(0, 13), e: t(0, 18) },
    { k: 'n1', part: 'night', label: '야간 전반', from: '19:00', to: '24:00', s: t(0, 19), e: t(0, 24) },
    { k: 'n2', part: 'night', label: '야간 후반', from: '01:00', to: '07:00', s: t(1, 1), e: t(1, 7) }
  ];
}
function isSunDayWeekS(iso) { return shiftOfS(iso) === 'day' && dowOfS(iso) === 0 && !isHolS(iso, null); }
/* 야간 근무 주 일요일 = 야간조 쉬는 날(비근무) — 배차·알림 없음 */
function isSunNightWeekS(iso) { return shiftOfS(iso) === 'night' && dowOfS(iso) === 0; }
/* 19:00에 작업 중인 본선이 0척이고 첫 야간 본선이 19:00 이후(예: 20:00)에 시작하면 야간 시작 시각을 그 시각으로 — 앱 sunNightStartShift 와 같은 규칙 */
function sunNightStartShiftS(ict, w) {
  const vs = ictVesselsEffIn(ict, w[2]);
  if (!vs || !vs.length) return null;
  let mn = null;
  vs.forEach(function (v) {
    const st = ictKstMin(v.atb || v.tb);
    if (st === null) return;
    const ef = Math.max(st, w[2].s);
    if (mn === null || ef < mn) mn = ef;
  });
  if (mn === null || mn <= w[2].s || mn >= w[2].e) return null;
  const d = new Date(mn + 9 * 3600000), hh = d.getUTCHours(), mm = d.getUTCMinutes();
  return { txt: p2s(hh) + ':' + p2s(mm), hour: hh, absH: hh + mm / 60 };
}
async function sunInfoServer(env, iso) {
  if (!isSunDayWeekS(iso)) return null;
  const ict = await ictData(env);
  if (!ict || !Array.isArray(ict.list) || !ict.list.length) return null;
  const base = ictKstMin(ict.base || '');
  const w = sunWindowsS(iso);
  if (base !== null && !(w[0].s >= base && w[3].e <= base + (Math.round(+ict.days) || 9) * 86400000)) return null;
  const st = await readBoard(env);
  const rec = (st.board || {})[iso] || null;
  const gv = rec ? rec.g : null;
  const sc = (typeof gv === 'string') ? sunCodeReadS(gv) : null;
  const numG = (typeof gv === 'number' && gv >= 0 && gv <= 6) ? Math.round(gv) : null;
  const raw = w.map(function (x) {
    /* 실제 종료(스케줄 종료 vs 작업현황 estDone 중 늦은 쪽)로 구간에 걸치는 본선을 세고,
     * QC 합이 0인데 작업현황상 그 구간까지 이어지는 본선이 있으면 작업 중 크레인 수로 갱수를 대신한다 */
    const bg = ictBandGangsS(ict, x, x.part === 'night', x.part === 'day' ? 1 : 2);
    return { k: x.k, part: x.part, g: bg.g, n: bg.n, src: bg.src };
  });
  const autoEnds = ictSunAutoEndsS(iso, ict).ends;
  const gs = raw.map(function (b, i) {
    if (sc && sc.v[i] !== null && sc.v[i] !== undefined) return sc.v[i];
    if (numG !== null) return numG;
    return b.g;
  });
  const gsPre = gs.slice();       /* 본선 취소 전 — 앱 sunInfo.maxG(출근 인원 기준)와 같다 */
  /* 후발조 출근 시각 원터치 board[iso].lt — "x"(본선 취소)면 늘어난 갱수를 앞 구간 값으로 되돌린다 */
  const ltV = rec ? boardLTVal(rec) : null;
  if (ltV === 'x') {
    for (let li = 1; li < 4; li++) { if (gs[li] > gs[li - 1]) gs[li] = gs[li - 1]; }
  }
  const nightStart = gs[2] > 0 ? sunNightStartShiftS(ict, w) : null;
  return {
    iso: iso, raw: raw, gs: gs, maxG: Math.max.apply(null, gs), maxPre: Math.max.apply(null, gsPre),
    allSame: gs[0] === gs[1] && gs[1] === gs[2] && gs[2] === gs[3],
    daySame: gs[0] === gs[1], nightSame: gs[2] === gs[3],
    src: (sc || numG !== null || ltV === 'x') ? 'foreman' : 'ict', code: sc ? sc.raw : null, numG: numG, lt: ltV,
    nightStart: nightStart,
    autoEnds: autoEnds
  };
}
function sunGangTxtS(g) {
  const n = Math.round(+g) || 0;
  if (n <= 0) return '0갱';
  return nightSegLabelS(n, true) || (n + '갱');
}
/* 주간조 일요일 구간 갱수 표기 — "5갱(15명)" / 0갱은 "0갱" */
function sunBandNumTxtS(g) {
  const n = Math.round(+g) || 0;
  return n <= 0 ? '0갱' : (n + '갱(' + (n * 3) + '명)');
}
/* 주간조 일요일 배차표 한 줄 요약 — 같은 갱수면 합쳐서 (주간 / 야간 전·후반) */
function sunBandsTextS(si) {
  const g = si.gs;
  const gt = function (x) { const n = Math.round(+x) || 0; return n <= 0 ? '0갱' : (n + '갱'); };
  if (si.allSame) return '주간·야간 ' + gt(g[0]);
  const parts = [];
  if (g[0] === g[1]) parts.push('주간 ' + gt(g[0]));
  else { parts.push('주간 전반 ' + gt(g[0])); parts.push('주간 후반 ' + gt(g[1])); }
  if (!(g[2] === 0 && g[3] === 0)) {
    if (g[2] === g[3]) parts.push('야간 ' + gt(g[2]));
    else { parts.push('야간 전반 ' + gt(g[2])); parts.push('야간 후반 ' + gt(g[3])); }
  }
  return parts.join(' · ');
}
/* 주간 토요일 갱수 — 주간(08~18시) 본선이 있으면 5갱, 없으면 기본 4갱 (반장 숫자 지정 우선) */
async function satInfoServer(env, iso) {
  if (!(shiftOfS(iso) === 'day' && dowOfS(iso) === 6 && !isHolS(iso, null))) return null;
  const ict = await ictData(env);
  if (!ict || !Array.isArray(ict.list) || !ict.list.length) return null;
  const p = parseIsoS(iso);
  const s = Date.UTC(p.y, p.m - 1, p.d, 8, 0) - 9 * 3600000;
  const e = Date.UTC(p.y, p.m - 1, p.d, 18, 0) - 9 * 3600000;
  const base = ictKstMin(ict.base || '');
  if (base !== null && !(s >= base && e <= base + (Math.round(+ict.days) || 9) * 86400000)) return null;
  const vs = ictVesselsEffIn(ict, { s: s, e: e });
  const st = await readBoard(env);
  const rec = (st.board || {})[iso] || null;
  const gv = rec ? rec.g : null;
  const numG = (typeof gv === 'number' && gv >= 0 && gv <= 6) ? Math.round(gv) : null;
  return { g: (numG !== null) ? numG : (vs.length ? 5 : 4), n: vs.length, src: (numG !== null) ? 'foreman' : 'ict' };
}

/* ================= 연차달력 ↔ 배차표 휴일 휴무 순번 자동 동기화 =================
 *  09:00·13:00 정기 반영(POST /api/pulse) · Worker Cron(0 0 / 0 4 UTC = 09:00·13:00 KST) ·
 *  GET /api/sync-leave?pin=1234[&dry=1] 에서 실행한다(0원).
 *  ① 다가오는 주말·공휴일(오늘 ~ 오늘+14일): 배차표 규칙(ICT 본선 + 신청 연차 + 반장 지정)으로
 *     남는 인원(휴일 순번 휴무 offB)을 계산해 연차달력 /api/state 의 assign(지정 휴무)에 자동으로 쓴다.
 *     주간 근무 주 주말·공휴일은 주간(08:00~18:00) 본선의 주간 QC, 야간 근무 주 공휴일·토요일(야간조 출근일)은
 *     야간(19:00~익일 07:00) 본선의 야간 QC 로 자동 계산한다(앱 wePlanDay 와 같은 규칙 · ICT 범위 밖이면 기본 4갱).
 *     반장이 배차표(board[iso].g · 숫자/야간 코드)나 연차달력(assign · nightGangs)에 직접 지정한 날은 그 값을 따른다.
 *  ② 평일 야간(야간 근무 주 월~금, 공휴일 제외): ICT 본선 기준 갱수를 연차달력 nightGangs 에 자동으로 맞춘다.
 *  ③ 안전장치 — 이미 지난 날, 반장이 연차달력에서 직접 지정한 날(assign 이 다른 값),
 *     우리가 쓴 값과 달라진 날은 다시 덮어쓰지 않는다. 우리가 자동으로 쓴 값은 BOARD_KV 'leave_sync' 에
 *     남겨 두고, 다음 실행 때도 그대로일 때만 새 값으로 갱신한다.
 */
const LEAVE_SYNC_KEY = 'leave_sync';
const LEAVE_SYNC_DAYS = 14;
const LS_ANCHOR = '2026-11-18';        /* 앱 ANCHOR 와 같은 순환휴무 기준일 */
const LS_WEEK_ANCHOR = '2026-11-16';   /* 이 주가 주간 근무 주 */
const LS_POOL = 17;

function lsWrapN(n, max) { return ((n - 1) % max + max) % max + 1; }
function lsMondayOfS(iso) { return addDaysS(iso, -((dowOfS(iso) + 6) % 7)); }
function lsShiftOfS(iso) {
  const w = Math.round((dateNumS(lsMondayOfS(iso)) - dateNumS(LS_WEEK_ANCHOR)) / 86400000 / 7);
  return ((((w % 2) + 2) % 2) === 0) ? 'day' : 'night';
}
function lsHolidayName(iso, state) {
  if (state && state.holOff && state.holOff[iso]) return '';
  const v = (state && state.holidays) ? state.holidays[iso] : '';
  if (typeof v === 'string' && v) return v;
  return HOLIDAYS[iso] || '';
}
function lsIsRestDay(iso, state) { const w = dowOfS(iso); return w === 0 || w === 6 || !!lsHolidayName(iso, state); }
function lsLeavesOf(state, iso) {
  const a = (state && state.days) ? state.days[iso] : null;
  if (!Array.isArray(a)) return [];
  return a.map(function (x) { return Math.round(+x); }).filter(function (x) { return x >= 1 && x <= 22; });
}
function lsAssignOf(state, iso) {
  const a = (state && state.assign) ? state.assign[iso] : null;
  if (!Array.isArray(a)) return [];
  const seen = {}, out = [];
  a.forEach(function (x) { const n = Math.round(+x); if (n >= 1 && n <= LS_POOL && !seen[n]) { seen[n] = 1; out.push(n); } });
  return out;
}
function lsSameList(a, b) {
  const x = a || [], y = b || [];
  return x.length === y.length && x.every(function (v, i) { return +v === +y[i]; });
}
function lsPickHolidayOff(avail, count, p) {
  const out = []; let q = lsWrapN(p, LS_POOL), g = 0;
  while (out.length < count && g++ < LS_POOL * 4) {
    if (avail.indexOf(q) >= 0 && out.indexOf(q) < 0) out.push(q);
    q = lsWrapN(q + 1, LS_POOL);
  }
  return out;
}
/* 휴일 순번 커서 — 앱 ensureWeChain 과 같이 그날 휴일 순번 휴무(offB)와 반장 지정 휴무(assign)를 모두 지나 다음 번호로 */
function lsAdvanceHolidayP(p, offB, assign) {
  const adv = (offB || []).concat((assign || []).filter(function (n) { return (offB || []).indexOf(n) < 0; }));
  if (!adv.length) return p;
  const pb = lsWrapN(p, LS_POOL); let bestN = pb, bestD = -1;
  adv.forEach(function (n) { const d = (lsWrapN(n, LS_POOL) - pb + LS_POOL) % LS_POOL; if (d > bestD) { bestD = d; bestN = n; } });
  return lsWrapN(bestN + 1, LS_POOL);
}
function ictDayCoversS(iso, ict) {
  if (!ict || !Array.isArray(ict.list)) return false;
  const base = ictKstMin(ict.base || '');
  if (base === null) return ict.list.length > 0;
  const days = Math.round(+ict.days) || 9;
  const p = parseIsoS(iso);
  const ds = Date.UTC(p.y, p.m - 1, p.d, 0, 0) - 9 * 3600000, de = ds + 86400000;
  return ds < base + days * 86400000 && de > base;
}
function ictDayWindowS(iso) {
  const p = parseIsoS(iso);
  return { s: Date.UTC(p.y, p.m - 1, p.d, 8, 0) - 9 * 3600000, e: Date.UTC(p.y, p.m - 1, p.d, 18, 0) - 9 * 3600000 };
}
function weAutoGangsS(iso, ict) {
  const dow = dowOfS(iso), known = ictDayCoversS(iso, ict);
  const w = ictDayWindowS(iso), vs = known ? ictVesselsEffIn(ict, w) : [];
  if (!known) return { known: false, gangs: 4, src: 'default' };
  if (dow === 6) return { known: true, gangs: vs.length ? 5 : 4, src: 'ict', n: vs.length };
  const bg = ictBandGangsS(ict, w, false, 1);
  return { known: true, gangs: bg.g, src: 'ict', n: bg.n };
}
/* 야간 근무 주 공휴일·토요일(야간조 출근일) 자동 갱수 — 야간 본선(19:00~익일 07:00) 기준.
 *  전반(19~24)·후반(24~07) 각 구간의 야간 QC 합계 → 구간 갱수(0 · 2~5), 출근 인원은 두 구간 중 큰 쪽(max) → 그 갱수×3명 출근.
 *  ICT 범위 밖이면 주간 주말·공휴일 weAutoGangsS 와 같은 기본 4갱(임시). */
function weAutoGangsNightS(iso, ict) {
  if (!ictNightCovers(iso, ict)) return { known: false, gangs: 4, src: 'default', g1: null, g2: null };
  /* 공휴일·토요일 야간(이적 없음) — 작업현황 estDone 종료시각 기준. 24:00을 넘기면 후반 있음 */
  const ne = ictNightEndCalc(iso, ict, false);
  return { known: true, gangs: Math.max(ne.g1, ne.g2), src: 'ict', g1: ne.g1, g2: ne.g2, end: ne };
}
/* 야간 근무 주 공휴일·토요일의 목표 갱수 — 반장 지정(연차달력 nightGangs · 배차표 야간 코드) → ICT 야간 자동 → 기본 4갱.
 *  (배차표에 숫자 g 로 지정한 날은 lsPlanRestOff 에서 먼저 처리한다) */
function lsNightRestWantS(iso, ict, state, rec) {
  const nc = rec ? nightCodeReadS(rec.g) : null;
  const rawCal = (state && state.nightGangs) ? state.nightGangs[iso] : '';
  let cal = (rawCal === undefined || rawCal === null) ? '' : String(rawCal);
  if (cal === '5') cal = '4';
  if (!(cal === '0' || cal === '2' || cal === '3' || cal === '4')) cal = '';
  if (!nc && cal !== '') return { want: +cal, src: 'cal' };       /* 연차달력에 반장이 직접 지정한 값 */
  const cover = ictNightCovers(iso, ict), wins = ictSegWindows(iso);
  const ne = cover ? ictNightEndCalc(iso, ict, false) : null;   /* 공휴일·토요일 밤 = 이적 없음 */
  const seg = function (i) {
    const pick = nc ? (i === 1 ? nc.b : nc.f) : null;
    if (pick === 'e') return { g: 0, src: 'foreman', eagle: true };
    if (pick !== null && pick !== undefined) return { g: pick, src: 'foreman' };
    if (cover) return { g: i === 1 ? ne.g2 : ne.g1, src: 'ict' };
    if (cal !== '') return { g: +cal, src: 'cal' };
    return { g: 4, src: 'default' };
  };
  const s1 = seg(0), s2 = seg(1);
  const g = (nc && s1.src === 'foreman') ? s1.g : Math.max(s1.g, s2.g);
  return { want: g, src: (s1.src === s2.src) ? s1.src : 'mixed', g1: s1.g, g2: s2.g, eagle2: !!s2.eagle };
}
/* 그 날 휴일 순번 휴무(offB) — 앱 wePlanDay(iso, p, r) 의 교대조 1~17번 몫과 같은 계산.
 *  manualAssign = 반장이 직접 지정한 휴무(우리가 자동으로 쓴 값은 빼고 넘긴다). */
async function lsPlanRestOff(env, iso, p, state, ict, boardMap, manualAssign) {
  const dow = dowOfS(iso), sh = lsShiftOfS(iso), hol = lsHolidayName(iso, state);
  if (sh === 'night' && dow === 0) return { offB: [], p: p, restAll: true };   /* 야간 근무 주 일요일 = 전원 휴무 */
  const ann = lsLeavesOf(state, iso);
  const abs = {};
  ann.forEach(function (n) { abs[n] = 1; });
  (manualAssign || []).forEach(function (n) { abs[n] = 1; });
  const bAvail = [];
  for (let n = 1; n <= LS_POOL; n++) if (!abs[n]) bAvail.push(n);
  const rec = (boardMap || {})[iso] || null;
  const gv = rec ? boardGangVal(rec) : null;
  const gNum = (typeof gv === 'number') ? Math.round(gv) : null;
  let want = null;
  if (gv === 'e') want = 0;                         /* 🦅 독수리만 — 갱수 0줄(단독 칸만) */
  else if (sh === 'day' && dow === 0 && !hol) {
    const si = await sunInfoServer(env, iso);      /* 주간조 일요일 4구간 — 반장 지정(코드·숫자·취소) 포함 */
    want = si ? (si.maxPre != null ? si.maxPre : si.maxG) : ((gNum !== null) ? gNum : weAutoGangsS(iso, ict).gangs);
  } else if (gNum !== null) {
    want = gNum;                                    /* 반장이 숫자(0~6)로 지정한 날 */
  } else if (sh === 'day' && (dow === 0 || dow === 6 || hol)) {
    want = weAutoGangsS(iso, ict).gangs;            /* 주말·공휴일 주간 — ICT 본선 (범위 밖이면 기본 4갱) */
  } else if (sh === 'night' && (dow === 6 || hol)) {
    /* 야간 근무 주 공휴일·토요일(야간조 출근일) — 반장 지정(연차달력 nightGangs · 배차표 야간 코드)이 있으면
     *  그 값, 없으면 야간 본선(19:00~익일 07:00) ICT 자동 (범위 밖이면 기본 4갱 — 주간 주말 weAutoGangsS 와 같음) */
    want = lsNightRestWantS(iso, ict, state, rec).want;
  }
  if (want === null || want === undefined) return { offB: [], p: p };
  want = Math.min(6, Math.max(0, Math.round(want)));
  const need = want * 3;
  let offB = [];
  if (need > 0 && bAvail.length >= need) offB = lsPickHolidayOff(bAvail, bAvail.length - need, p);
  return { offB: offB, p: p, want: want, need: need };
}
/* 평일 야간 출근 갱수 → 연차달력 nightGangs 코드(0·2·3·4) — 앱 nightInfoServer 의 eff(max(g1,g2)) 기준 */
function lsNightCodeFromG(g) {
  const n = Math.round(+g) || 0;
  if (n <= 0) return '0';
  if (n === 2) return '2';
  if (n === 3) return '3';
  if (n >= 4) return '4';
  return '2';
}
async function postLeaveState(env, payload) {
  const init = {
    method: 'POST',
    headers: { 'content-type': 'application/json', accept: 'application/json' },
    body: JSON.stringify(payload),
    cf: { cacheTtl: 0 }
  };
  let res = null;
  if (env && env.LEAVE_CAL && typeof env.LEAVE_CAL.fetch === 'function') {
    try { res = await env.LEAVE_CAL.fetch(new Request('https://leave-cal.internal/api/state', init)); } catch (e) { res = null; }
  }
  if (!res) {
    try { res = await fetch(UPSTREAM + '/api/state', init); } catch (e) { res = null; }
  }
  if (!res) return { ok: false, error: 'post_unreachable' };
  let j = null;
  try { j = await res.json(); } catch (e) { j = null; }
  if (res.status === 409) return { ok: false, conflict: true, rev: (j && j.rev) || null };
  if (!res.ok || !j || !j.ok) return { ok: false, error: 'post_failed', status: res.status };
  return { ok: true, rev: j.rev || null, savedAt: j.savedAt || null };
}
/* ===== 🗓️ 배차 발송(확정) 지도 — 알림 스냅샷이 실제로 나간 날만 '확정' =====
 * 연차달력(my-leave-cal)의 '평일 쉬는 순번' · '휴일 순번 시작' 과 그 날 휴무 반영은 그 날 배차 알림이
 * 실제로 나간 뒤에만 움직여야 한다(현장 확인: "2시에 배차가 나간 다음에 바뀌는 거야. 주간도 똑같아").
 *   - 과거(오늘 전) 날짜는 이미 지나갔으므로 전부 확정('past').
 *   - 오늘~+14일은 KV hist:{날짜} 에 실제 발송본(auto1400 · auto2200 · manual)이 있는 날만 확정(hhmm).
 *     점검용 저장본(src:'saved')은 발송이 아니라서 빼고 본다.
 * 이 지도는 leave-cal state 의 sent 필드로 함께 넘어가서 앱이 순번을 계산할 때 쓴다. */
function lsHasSentItemS(x) { return !!(x && x.src && (x.src !== 'saved' || x.sentCarry === 1)); }
const LS_SENT_BACK = 7;      /* 지난 날 발송본도 실제 휴무 역산에 쓰려고 오늘-7일까지 hist 를 본다 */
async function lsSentInfoS(env, today) {
  const map = {}, items = {};
  for (let d = LS_ANCHOR; d < today; d = addDaysS(d, 1)) map[d] = 'past';
  for (let i = -LS_SENT_BACK; i <= LEAVE_SYNC_DAYS; i++) {
    const iso = addDaysS(today, i);
    const h = await readHist(env, iso);
    const sent = (h.items || []).filter(lsHasSentItemS);
    if (sent.length) { const last = sent[sent.length - 1]; items[iso] = last; map[iso] = last.hhmm || map[iso] || 'sent'; }
  }
  return { map: map, items: items };
}
function lsSameSentS(a, b) {
  const ak = Object.keys(a || {}), bk = Object.keys(b || {});
  if (ak.length !== bk.length) return false;
  for (let i = 0; i < ak.length; i++) {
    const k = ak[i];
    if (!(b && Object.prototype.hasOwnProperty.call(b, k)) || String(a[k]) !== String(b[k])) return false;
  }
  return true;
}
/* 순번 커서 p 에서 시작하는 순환 순서로 번호 목록 정렬 (leave-cal assign 배열과 같은 순서) */
function lsOrderByCursor(list, p) {
  const pb = lsWrapN(p, LS_POOL);
  return (list || []).slice().sort(function (a, c) {
    return ((lsWrapN(a, LS_POOL) - pb + LS_POOL) % LS_POOL) - ((lsWrapN(c, LS_POOL) - pb + LS_POOL) % LS_POOL);
  });
}
/* 두 번호 목록을 합쳐(중복 제거) 커서 순서로 — 반장 지정(assign)과 계산된 추가 휴무(offB)를 합친 실제 휴무 */
function lsUnionOrderS(a, b, p) {
  const seen = {}, all = [];
  (a || []).concat(b || []).forEach(function (n) { n = Math.round(+n); if (n >= 1 && n <= LS_POOL && !seen[n]) { seen[n] = 1; all.push(n); } });
  return lsOrderByCursor(all, p);
}
async function leaveSyncOnce(env, dry) {
  const ls = await fetchLeaveStateRaw(env);
  if (!ls || !ls.data) return { ok: false, error: 'leave_state_unreachable' };
  const state = ls.data;
  const rev0 = Number(ls.rev) || 0;
  let rec = { assign: {}, night: {}, skip: {}, skipN: {} };
  try {
    const raw = await env.BOARD_KV.get(LEAVE_SYNC_KEY);
    if (raw) {
      const j = JSON.parse(raw);
      if (j && typeof j === 'object') {
        rec.assign = objOf(j.assign); rec.night = objOf(j.night);
        rec.skip = objOf(j.skip); rec.skipN = objOf(j.skipN);
      }
    }
  } catch (e) {}
  const ict = await ictData(env);
  const st = await readBoard(env);
  const boardMap = st.board || {};
  const today = kstToday();
  const toIso = addDaysS(today, LEAVE_SYNC_DAYS);
  const assign = Object.assign({}, objOf(state.assign));
  const nightG = Object.assign({}, objOf(state.nightGangs));
  const changes = { assign: [], night: [] };
  const kept = { assign: [], manual: [], skip: [], hold: [] };
  const protectedNow = { assign: [], night: [] };

  /* ① 우리가 자동으로 쓴 기록 점검 — 그 사이 값이 달라진 날(반장이 손댄 날)은 기록을 지우고 다시 안 쓴다 */
  Object.keys(rec.assign).forEach(function (iso) {
    const curA = lsAssignOf(state, iso);
    if (!lsSameList(curA, rec.assign[iso])) { delete rec.assign[iso]; rec.skip[iso] = 1; protectedNow.assign.push(iso); }
  });
  Object.keys(rec.night).forEach(function (iso) {
    const curV = (state.nightGangs && state.nightGangs[iso] != null) ? String(state.nightGangs[iso]) : '';
    if (curV !== String(rec.night[iso])) { delete rec.night[iso]; rec.skipN[iso] = 1; protectedNow.night.push(iso); }
  });
  /* 오래 지난 보호 표시는 정리 */
  const pruneBefore = addDaysS(today, -14);
  Object.keys(rec.skip).forEach(function (iso) { if (iso < pruneBefore) delete rec.skip[iso]; });
  Object.keys(rec.skipN).forEach(function (iso) { if (iso < pruneBefore) delete rec.skipN[iso]; });

  /* ②-0 발송 확정 지도 — 과거는 모두 확정, 오늘~+14일은 실제 발송본(hist)이 있는 날만 확정 */
  const sentInfo = await lsSentInfoS(env, today);
  const sent = sentInfo.map;
  const sentChanged = !lsSameSentS(objOf(state.sent), sent);

  /* ② 휴일 순번 커서 — startWe/startWeFrom 부터 오늘+14일까지 차례대로 (앱 ensureWeChain 과 같은 순서) */
  let p = lsWrapN(Math.round(+state.startWe) || 1, LS_POOL);
  let cur = (typeof state.startWeFrom === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(state.startWeFrom)) ? state.startWeFrom : today;
  if (cur < LS_ANCHOR) cur = LS_ANCHOR;
  let guard = 0;
  while (cur <= toIso && guard++ < 4000) {
    if (lsIsRestDay(cur, state)) {
      const curA = lsAssignOf(state, cur);
      const ours = !!rec.assign[cur] && lsSameList(curA, rec.assign[cur]);
      const past = cur < today;
      const confirmed = past || !!sent[cur];
      const sentIt = sentInfo.items[cur] || null;
      let manual = ours ? [] : curA;
      const plan = await lsPlanRestOff(env, cur, p, state, ict, boardMap, manual);
      let outList = curA, advOff = plan.offB, advAsg = curA;
      if (!confirmed) {
        /* 배차 알림이 아직 안 나간 날 — 확정 전이다. 우리가 미리 써 둔 자동값은 지우고(반장 직접 지정은 그대로),
         * 순번 커서는 예정 편성대로 넘겨 다음 날 계산이 어긋나지 않게 한다 */
        if (ours) {
          delete assign[cur]; delete rec.assign[cur];
          changes.assign.push({ iso: cur, from: curA, to: [], kind: 'hold' });
          outList = []; advOff = []; advAsg = plan.offB;
        } else {
          outList = assign[cur] || [];
          advOff = plan.offB; advAsg = curA;
        }
        kept.hold.push(cur);
      } else if (ours) {
        /* 이미 확정·기록된 날 — 발송본대로 굳은 값이므로 다시 덮지 않는다 */
        outList = curA; advOff = []; advAsg = curA;
        kept.assign.push(cur);
      } else if (past && !sentIt) {
        /* 지난 날(발송본 기록 이전) — 이미 지나간 값은 그대로, 비어 있을 때만 계산값으로 채운다 */
        outList = curA.length ? curA : plan.offB;
        if (!curA.length && outList.length) {
          assign[cur] = outList.slice();
          changes.assign.push({ iso: cur, from: curA, to: outList.slice(), kind: 'past' });
          rec.assign[cur] = outList.slice();
          kept.assign.push(cur);
        } else if (curA.length) kept.manual.push(cur);
        advOff = plan.offB; advAsg = curA;
      } else if (!curA.length) {
        /* 확정된 날 — 아직 휴무가 비어 있으면 계산값(휴일 순번 휴무)을 확정 기록 */
        outList = plan.offB;
        if (!lsSameList(outList, curA)) {
          if (outList.length) assign[cur] = outList.slice(); else delete assign[cur];
          changes.assign.push({ iso: cur, from: curA, to: outList.slice(), kind: 'new' });
        }
        if (outList.length) { rec.assign[cur] = outList.slice(); kept.assign.push(cur); }
        else delete rec.assign[cur];
        advOff = []; advAsg = outList;
      } else {
        /* 확정된 날 — 반장 지정(assign)이 일부만 있어도 계산된 추가 휴무(offB)까지 합친 실제 휴무로 갱신 */
        outList = lsUnionOrderS(curA, plan.offB, p);
        if (!lsSameList(outList, curA)) {
          changes.assign.push({ iso: cur, from: curA, to: outList.slice(), kind: 'actual' });
        }
        if (outList.length) { assign[cur] = outList.slice(); rec.assign[cur] = outList.slice(); kept.assign.push(cur); }
        else { delete assign[cur]; delete rec.assign[cur]; }
        advOff = []; advAsg = outList;
      }
      p = lsAdvanceHolidayP(p, advOff, advAsg);
    }
    cur = addDaysS(cur, 1);
  }

  /* ③ 평일 야간 갱수 — 야간 근무 주 월~금(공휴일 제외), 오늘 ~ 오늘+14일 */
  for (let i = 0; i <= LEAVE_SYNC_DAYS; i++) {
    const iso = addDaysS(today, i);
    if (!isNightWorkday(iso, state)) continue;
    const curV = (state.nightGangs && state.nightGangs[iso] != null) ? String(state.nightGangs[iso]) : '';
    const ours = !!rec.night[iso] && curV === String(rec.night[iso]);
    if (rec.skipN[iso]) continue;
    if (curV && !ours) continue;                    /* 반장 직접 지정(또는 우리가 손대지 않은 수동 값) — 보호 */
    if (!ictNightCovers(iso, ict)) continue;        /* ICT 선석 스케줄이 이 날 야간을 덮지 않으면 쓰지 않는다 */
    const ni = await nightInfoServer(env, iso);
    if (!ni) continue;
    if (!(ni.known || ni.src === 'foreman')) continue;
    const eff = Math.max(ni.g1, ni.g2);
    const val = lsNightCodeFromG(eff);
    if (val !== curV) {
      nightG[iso] = val;
      changes.night.push({ iso: iso, from: curV, to: val, g1: ni.g1, g2: ni.g2, src: ni.src });
    }
    rec.night[iso] = val;
  }

  return {
    ok: true, dry: !!dry, today: today, windowTo: toIso, rev: rev0,
    changed: !!(changes.assign.length || changes.night.length || sentChanged),
    sentChanged: sentChanged, sent: sent,
    assignChanges: changes.assign, nightChanges: changes.night,
    protectedNow: protectedNow, kept: kept, assign: assign, nightGangs: nightG, state: state, rec: rec
  };
}
async function leaveSyncRun(env, opts) {
  opts = opts || {};
  if (!env || !env.BOARD_KV) return { ok: false, error: 'no_storage' };
  let last = null;
  for (let attempt = 0; attempt < 2; attempt++) {
    const r = await leaveSyncOnce(env, !!opts.dry);
    if (!r.ok) return r;
    last = r;
    if (opts.dry) {
      return { ok: true, dry: true, today: r.today, windowTo: r.windowTo, rev: r.rev,
        changed: r.changed, sentChanged: r.sentChanged, sent: r.sent,
        assignChanges: r.assignChanges, nightChanges: r.nightChanges,
        protectedNow: r.protectedNow, kept: r.kept, record: r.rec };
    }
    let pr = { ok: true, rev: r.rev };
    if (r.changed) {
      const payload = { data: Object.assign({}, r.state, { assign: r.assign, nightGangs: r.nightGangs, sent: r.sent }), baseRev: r.rev };
      pr = await postLeaveState(env, payload);
      if (pr.conflict) continue;                    /* 그 사이 누가 저장 — 최신 상태로 한 번 더 계산 */
    }
    if (!pr.ok) {
      return { ok: false, error: pr.error || 'leave_post_failed', status: pr.status || null,
        today: r.today, windowTo: r.windowTo, rev: r.rev, changed: r.changed,
        assignChanges: r.assignChanges, nightChanges: r.nightChanges, kept: r.kept };
    }
    try {
      await env.BOARD_KV.put(LEAVE_SYNC_KEY, JSON.stringify({
        at: new Date().toISOString(), src: opts.src || '',
        assign: r.rec.assign, night: r.rec.night, skip: r.rec.skip, skipN: r.rec.skipN
      }));
    } catch (e) {}
    return { ok: true, dry: false, today: r.today, windowTo: r.windowTo, rev: r.rev, writtenRev: pr.rev,
      changed: r.changed, sentChanged: r.sentChanged, assignChanges: r.assignChanges, nightChanges: r.nightChanges, kept: r.kept };
  }
  return { ok: false, error: 'conflict_retry', today: last && last.today };
}

/* ================= 정기 알림 · 13:50/21:50 사전 확인 (dispatch-check) =================
 *  Cloudflare Cron(KST) — scheduled() 가 부른다:
 *    13:50 (50 4 * * *) · 21:50 (50 12 * * *) — dispatchPreCheck → 애매한 조건이 있으면 반장 기기에만 확인 알림
 *    14:00 (0 5 * * *) — 자동 배차 알림
 *        · 주간 근무 주 월~토: 내일(다음 날) 배차 알림
 *        · 주간 근무 주 일요일(주간조 일요일): 오늘(일요일 주간조 일요일 · 야간까지) 배차 알림
 *        · 야간 근무 주 월~토: 오늘(당일) 야간 배차 알림
 *        · 야간 주가 끝나는 일요일 14:00 부터는 내일(월요일 · 주간 주 시작) 배차 → 월~토 배차가 이어진다
 *        · 주간 상주(18~22)는 그 시간(일요일 14:00 ~ 금요일 14:00 → 월~토 배차)에 포함하고 주말·야간 알림에서는 뺀다
 *    22:00 (0 13 * * *) — 오늘 야간 후반(01:00~07:00) 배차 알림. 후반이 없으면 "전원 24시 퇴근" 알림을 보낸다
 *  본선 작업현황(vessels.estDone) · 야드 이적(shiftCnt) 자동 분석 결과를 문구와 애매함 판정에 함께 쓴다.
 *  반장 지정이 있으면 그 값이 항상 우선한다(자동 계산은 참고값).
 */
function dateTxtS(iso) { const p = parseIsoS(iso); return p.m + '월 ' + p.d + '일(' + DOW_KO[dowOfS(iso)] + ') '; }
/* 14:00 알림이 가리키는 배차 날짜
 *   주간 주 월~토: 내일(다음 날) / 주간 주 일요일(주간조 일요일): 오늘(오늘 야간까지 이어지는 배차)
 *   야간 주 월~토: 오늘 야간 / 야간 주 일요일(야간조 쉬는 날): 내일(월, 주간 주 시작) */
function target1400S(today) {
  const sh = shiftOfS(today);
  if (sh === 'day') return dowOfS(today) === 0 ? today : addDaysS(today, 1);
  if (dowOfS(today) === 0) return addDaysS(today, 1);
  return today;
}
/* 주간 상주(18~22)가 배차되는 날 — 주간 근무 주의 월~토 (야간 주가 끝나는 일요일 14:00 ~ 금요일 14:00 알림이 가리키는 날) */
function resWorkdayS(iso) { return shiftOfS(iso) === 'day' && dowOfS(iso) !== 0; }
/* 야간 주 공휴일·토요일(야간조 출근일) 갱수 — 반장 숫자 → 배차표 야간 코드 → 연차달력 nightGangs → ICT 야간 자동(이적 없음) */
function nightRestGangsS(iso, ict, state, rec) {
  const gv = rec ? rec.g : null;
  const numG = (typeof gv === 'number' && gv >= 0 && gv <= 6) ? Math.round(gv) : null;
  const nc = nightCodeReadS(gv);
  let cal = (state && state.nightGangs) ? String(state.nightGangs[iso] == null ? '' : state.nightGangs[iso]) : '';
  if (cal === '5') cal = '4';
  if (!(cal === '0' || cal === '2' || cal === '3' || cal === '4')) cal = '';
  const cover = !!(ict && ictNightCovers(iso, ict));
  const ne = cover ? ictNightEndCalc(iso, ict, false) : null;
  if (gv === 'e') return { g1: 0, g2: 0, want: 0, src: 'foreman', end: ne, eagle2: true };   /* 🦅 독수리만(휴일 메인 페이지) */
  let g1, g2, src, eagle2 = false;
  if (numG !== null) { g1 = numG; g2 = numG; src = 'foreman'; }
  else if (nc) {
    const eb = (nc.b === 'e');
    eagle2 = eb;
    g1 = (nc.f !== null && nc.f !== undefined && nc.f !== 'e') ? nc.f : (cover ? ne.g1 : (cal !== '' ? +cal : 4));
    g2 = eb ? 0 : ((nc.b !== null && nc.b !== undefined) ? nc.b : (cover ? ne.g2 : (cal !== '' ? +cal : 4)));
    src = 'foreman';
  } else if (cal !== '') { g1 = +cal; g2 = +cal; src = 'cal'; }
  else if (cover) { g1 = ne.g1; g2 = ne.g2; src = 'ict'; }
  else { g1 = 4; g2 = 4; src = 'default'; }
  return { g1: g1, g2: g2, want: (eagle2 ? g1 : ((nc && nc.f !== null && nc.f !== undefined) ? g1 : Math.max(g1, g2))), src: src, end: ne, eagle2: eagle2 };
}
/* 야간조 출근일(토·공휴일 야간) 후반 종료 시각 — 공휴일은 반장 지정 te[0] → 자동 e(2~7시) → 07:00, 토요일 야간은 e → 자동 e → 07:00 (앱 nightRestEndH 와 같은 규칙) */
function nightRestEndHS(iso, rec, nr, state) {
  const autoE = (nr && nr.end && nr.end.seg2) ? Math.min(7, Math.max(2, nr.end.e)) : 7;
  const manE = (rec && Math.round(+rec.e) >= 1 && Math.round(+rec.e) <= 7) ? Math.round(+rec.e) : null;
  if (isHolS(iso, state)) {
    const te0 = (rec && Array.isArray(rec.te) && rec.te[0] != null) ? Math.round(+rec.te[0]) : null;
    if (te0 >= 1 && te0 <= 7) return te0;
    return autoE;
  }
  return manE || autoE;
}
/* 밤 종료 분석 한 줄 문구 — 예: "본선 종료 예상 23:10 + 야드 이적 88개(+2시간) → 익일 01:10 · 후반 02:00 종료" */
function nightEndNoteS(ne, useShift) {
  if (!ne) return '';
  if (!ne.hasVessel) return '야간 본선 없음 → 24시 전원 퇴근(후반 없음)';
  let s = '본선 종료 예상 ' + ne.vesselHHMM;
  if (useShift) {
    if (ne.shiftAdd > 0) s += ' + 야드 이적 ' + ne.shiftCnt + '개(+' + ne.shiftAdd + '시간) → ' + ne.endHHMM;
    else s += ' + 야드 이적 ' + ne.shiftCnt + '개(0시간)';
  }
  s += ne.seg2 ? (' · 후반 ' + p2s(ne.e) + ':00 종료') : ' · 24시 전원 퇴근(후반 없음)';
  return s;
}
function nightSegsTxtS(g1, g2, e, solo, eagle2) {
  return '전반 ' + nightSegLabelS(g1, false) + ' · ' +
    (eagle2 ? '후반 🦅 독수리(1인 1장비 단독) 배차' :
      (g2 > 0 ? ('후반 ' + (solo ? nightSeg2SoloTxtS(g2, e) : (nightSegLabelS(g2, true) + ' · 교대 배차' + (e ? (' · ' + p2s(e) + '시 종료') : '')))) : '24시 전원 퇴근(후반 없음)'));
}
async function pushMsg2200(env, today) {
  const st = await readBoard(env);
  const rec = (st.board || {})[today] || null;
  const dateTxt = dateTxtS(today);
  if (isSunNightWeekS(today)) return { skip: 'rest_day' };          /* 야간 주 일요일 = 야간조 쉬는 날 */
  const ni = await nightInfoServer(env, today);
  if (ni) {
    const ne = ni.end || null;
    const eh = nightEndEffS(rec, ne);
    const note = nightEndNoteS(ne, true);
    if (ni.eagle2) {
      return {
        title: '\u{1F319} 야간 후반 독수리 배차 있어요',
        body: (dateTxt + '01:00~' + p2s(eh) + ':00 야간 후반 독수리(1인 1장비 단독) 배차 — 배차 줄 없이 단독 칸만.' +
          (note ? (' (' + note + ')') : '') + ' 눌러서 후반 줄을 확인하세요.').slice(0, 230),
        url: '/?d=' + today + '&p=n2', tag: PUSH_TAG, urgency: 'high'
      };
    }
    if (ni.g2 > 0) {
      const solo = !!ni.solo || nightSoloRuleS(today, eh, true);
      const desc = solo ? nightSeg2DescS(ni.g2, eh, true) : (nightSeg2DescS(ni.g2, eh, false) + ' · ' + eh + '시 종료');
      return {
        title: '\u{1F319} 야간 후반 배차 있어요',
        body: (dateTxt + '01:00~' + p2s(eh) + ':00 야간 후반 배차 — ' + desc + '.' +
          (note ? (' (' + note + ')') : '') + ' 눌러서 후반 줄을 확인하세요.').slice(0, 230),
        url: '/?d=' + today + '&p=n2', tag: PUSH_TAG, urgency: 'high'
      };
    }
    return {
      title: '\u{1F319} 24:00 전원 퇴근',
      body: (dateTxt + '야간 후반 배차 없음 — 전반 ' + nightSegLabelS(ni.g1, false) + '만 편성 · 24:00 전원 퇴근.' +
        (note ? (' (' + note + ')') : '') + ' 눌러서 확인하세요.').slice(0, 230),
      url: '/?d=' + today + '&p=n2', tag: PUSH_TAG, urgency: 'normal'
    };
  }
  const ict = await ictData(env);
  const ls2 = await fetchLeaveStateRaw(env);
  const state = (ls2 && ls2.data) ? ls2.data : null;
  if (shiftOfS(today) === 'night' && (dowOfS(today) === 6 || isHolS(today, state))) {
    /* 야간 주 공휴일·토요일(야간조 출근일) */
    const nr = nightRestGangsS(today, ict, state, rec);
    const eh = nightRestEndHS(today, rec, nr, state);
    const note = nightEndNoteS(nr.end, false);
    if (nr.eagle2) {
      return {
        title: '\u{1F319} 야간 후반 독수리 배차 있어요',
        body: (dateTxt + '01:00~' + p2s(eh) + ':00 야간 후반 독수리(1인 1장비 단독) 배차 — 배차 줄 없이 단독 칸만.' +
          (note ? (' (' + note + ')') : '') + ' 눌러서 확인하세요.').slice(0, 230),
        url: '/?d=' + today + '&p=n2', tag: PUSH_TAG, urgency: 'high'
      };
    }
    if (nr.g2 > 0) {
      const solo = nightSoloRuleS(today, eh, false);
      const desc = solo ? nightSeg2DescS(nr.g2, eh, true) : (nightSeg2DescS(nr.g2, eh, false) + ' · ' + eh + '시 종료');
      return {
        title: '\u{1F319} 야간 후반 배차 있어요',
        body: (dateTxt + '01:00~' + p2s(eh) + ':00 야간 후반 배차 — ' + desc + '.' +
          (note ? (' (' + note + ')') : '') + ' 눌러서 후반 줄을 확인하세요.').slice(0, 230),
        url: '/?d=' + today + '&p=n2', tag: PUSH_TAG, urgency: 'high'
      };
    }
    return {
      title: '\u{1F319} 24:00 전원 퇴근',
      body: (dateTxt + '야간 후반 배차 없음 — 24:00 전원 퇴근.' + (note ? (' (' + note + ')') : '') + ' 눌러서 확인하세요.').slice(0, 230),
      url: '/?d=' + today + '&p=n2', tag: PUSH_TAG, urgency: 'normal'
    };
  }
  const si = await sunInfoServer(env, today);
  if (si) {
    const n1 = si.gs[2], n2 = si.gs[3];
    if (n1 <= 0 && n2 <= 0) return { skip: 'no_night_shift' };
    const te = (rec && Array.isArray(rec.te) && rec.te[3] != null) ? Math.round(+rec.te[3]) : null;
    const ae = (si.autoEnds && si.autoEnds[3] != null) ? si.autoEnds[3] : null;
    const eh = te || ae || 7;
    if (n2 > 0) {
      const solo = nightSoloRuleS(today, eh, false);
      const desc = solo ? nightSeg2DescS(n2, eh, true) : (sunBandNumTxtS(n2) + ' · 교대 배차 · ' + eh + '시 종료');
      return {
        title: '\u{1F319} 야간 후반 배차 있어요',
        body: (dateTxt + '01:00~' + p2s(eh) + ':00 야간 후반 배차 — ' + desc + '. 눌러서 후반 줄을 확인하세요.').slice(0, 230),
        url: '/?d=' + today + '&p=n2', tag: PUSH_TAG, urgency: 'high'
      };
    }
    return {
      title: '\u{1F319} 24:00 전원 퇴근',
      body: (dateTxt + '야간 후반 배차 없음 — 야간 전반 ' + sunBandNumTxtS(n1) + '만 편성 · 24:00 전원 퇴근. 눌러서 확인하세요.').slice(0, 230),
      url: '/?d=' + today + '&p=n2', tag: PUSH_TAG, urgency: 'normal'
    };
  }
  return { skip: 'no_night_shift' };                                 /* 주간 근무 주 월~토 — 22:00 야간 알림 없음 */
}
async function pushMsg1400(env, today, target) {
  const st = await readBoard(env);
  const dateTxt = dateTxtS(target);
  const isTomorrow = (target !== today);
  let title = isTomorrow ? '\u{1F4CB} 내일 배차표 확인' : '\u{1F4CB} 오늘 배차표 확인';
  let body = dateTxt + '배차표가 확정됐어요. 눌러서 자리·야드카를 확인하세요.';
  if (isSunNightWeekS(target)) return { skip: 'rest_day' };
  const ni = await nightInfoServer(env, target);
  if (ni) {
    const ne = ni.end || null;
    const rec = (st.board || {})[target] || null;
    const eh = (ni.g2 > 0 || ni.eagle2) ? nightEndEffS(rec, ne) : null;
    const note = nightEndNoteS(ne, true);
    body = dateTxt + '야간 배차 — ' + nightSegsTxtS(ni.g1, ni.g2, eh, ni.solo, ni.eagle2) + '. ' + (note ? (note + '. ') : '') + '눌러서 확인하세요.';
    if (!isTomorrow) title = '\u{1F4CB} 오늘 야간 배차표 확인';
    else title = '\u{1F4CB} 내일 야간 배차표 확인';
    return { title: title, body: body.slice(0, 240), url: '/?d=' + target + '&p=n1', tag: PUSH_TAG, urgency: 'normal' };
  }
  const ict = await ictData(env);
  const ls = await fetchLeaveStateRaw(env);
  const state = (ls && ls.data) ? ls.data : null;
  async function nightRestMsg() {
    const rec = (st.board || {})[target] || null;
    const nr = nightRestGangsS(target, ict, state, rec);
    const eh = (nr.g2 > 0 || nr.eagle2) ? nightRestEndHS(target, rec, nr, state) : null;
    const note = nightEndNoteS(nr.end, false);
    const nrSolo = nr.g2 > 0 && nightSoloRuleS(target, eh, false);
    return {
      title: isTomorrow ? '\u{1F4CB} 내일 야간 배차표 확인' : '\u{1F4CB} 오늘 야간 배차표 확인',
      body: (dateTxt + '야간 배차(야간조 출근일) — ' + nightSegsTxtS(nr.g1, nr.g2, eh, nrSolo, nr.eagle2) + '. ' + (note ? (note + '. ') : '') + '눌러서 확인하세요.').slice(0, 240),
      url: '/?d=' + target + '&p=n1', tag: PUSH_TAG, urgency: 'normal'
    };
  }
  if (shiftOfS(target) === 'night' && dowOfS(target) !== 0 && (dowOfS(target) === 6 || isHolS(target, state))) {
    return await nightRestMsg();                                  /* 야간 주 공휴일·토요일(야간조 출근일) */
  }
  const si = await sunInfoServer(env, target);
  if (si) {
    const d1 = si.gs[0], d2 = si.gs[1], n1 = si.gs[2], n2 = si.gs[3];
    let dt;
    if (d1 <= 0 && d2 <= 0) dt = '주간 근무 없음(0갱)';
    else if (d1 === d2) dt = '주간 ' + sunBandNumTxtS(d1);
    else dt = '주간 전반 ' + sunBandNumTxtS(d1) + ' · 주간 후반 ' + sunBandNumTxtS(d2);
    let nt = '';
    if (!(n1 <= 0 && n2 <= 0)) {
      const rec = (st.board || {})[target] || null;
      const te3 = (rec && Array.isArray(rec.te) && rec.te[3] != null) ? Math.round(+rec.te[3]) : null;
      const ae3 = (si.autoEnds && si.autoEnds[3] != null) ? si.autoEnds[3] : null;
      const end3 = te3 || ae3 || 7;
      const nTag = si.nightStart ? ('야간 ' + si.nightStart.txt + ' 출근 · ') : '야간 ';
      if (n1 === n2) nt = ' · ' + nTag + sunBandNumTxtS(n1) + (n2 > 0 ? (' · ' + (nightSoloRuleS(target, end3, false) ? ('전반 ' + sunBandNumTxtS(n1) + ' · 야간 후반 ' + nightSeg2SoloTxtS(n2, end3)) : p2s(end3) + '시 종료')) : ' · 24시 전원 퇴근');
      else nt = ' · ' + nTag + '전반 ' + sunBandNumTxtS(n1) + ' · 야간 후반 ' + (n2 > 0 ? ((nightSoloRuleS(target, end3, false) ? nightSeg2SoloTxtS(n2, end3) : sunBandNumTxtS(n2) + ' · ' + p2s(end3) + '시 종료')) : '0갱(24시 전원 퇴근)');
    }
    body = dateTxt + '주간조 일요일 배차 — ' + dt + nt + '. 눌러서 확인하세요.';
    return { title: title, body: body.slice(0, 240), url: '/?d=' + target + '&p=n1', tag: PUSH_TAG, urgency: 'normal' };
  }
  const sa = await satInfoServer(env, target);
  if (sa) {
    body = dateTxt + '토요일 배차표 — ' + sa.g + '갱 · ' + (sa.g * 3) + '명 출근. 눌러서 확인하세요.';
    return { title: title, body: body.slice(0, 240), url: '/?d=' + target + '&p=day', tag: PUSH_TAG, urgency: 'normal' };
  }
  if (resWorkdayS(target)) body = dateTxt + '주간 배차표가 확정됐어요(주간 상주 포함). 눌러서 자리·야드카를 확인하세요.';
  return { title: title, body: body, url: '/?d=' + target + '&p=day', tag: PUSH_TAG, urgency: 'normal' };
}
async function pushMsgFor(env, slot, today, target) {
  today = today || kstToday();
  target = target || today;
  const slotN = (slot === '1400' || slot === '1430') ? '1400' : String(slot);
  if (slotN === '2200') return await pushMsg2200(env, today);
  return await pushMsg1400(env, today, target);
}
/* 반장 수동 발송(/api/push/send) 메시지 — 자동 알림과 같은 tag(PUSH_TAG)라 이전 알림을 덮어쓴다 */
function pushManualMsg(title, text, url) {
  return { title: title, body: text, url: url, tag: PUSH_TAG, urgency: 'high' };
}
/* 대상 고르기 — 14:00: 알림이 가리키는 날이 주간 상주 근무일(주간 주 월~토)이면 상주 포함, 아니면 제외.
 * 22:00: 야간 알림이라 상주 제외 */
async function pushTargets(env, slot, iso, target) {
  const subs = await readSubs(env);
  if (target === 'all') return { list: subs, excluded: 0, res: false };
  const slotN = (slot === '1400' || slot === '1430') ? '1400' : String(slot);
  let excl = false;
  if (slotN === '2200') excl = true;
  else if (slotN === '1400') excl = !resWorkdayS(iso);
  else {
    const ls = await fetchLeaveStateRaw(env);
    excl = isNightWorkday(iso, (ls && ls.data) ? ls.data : null);        /* 반장 수동 발송 = 예전 규칙 그대로 */
  }
  if (!excl) return { list: subs, excluded: 0, res: false };
  const keep = subs.filter(function (r) { return !(r.me && RES_NOS.indexOf(r.me) >= 0); });
  return { list: keep, excluded: subs.length - keep.length, res: true };
}
async function runSlot(env, slot, opts) {
  opts = opts || {};
  const today = opts.iso || kstToday();
  if (!env || !env.BOARD_KV) return { ok: false, error: 'no_storage' };
  const slotN = (slot === '1400' || slot === '1430') ? '1400' : (slot === '2200' ? '2200' : String(slot));
  const target = (slotN === '1400') ? (opts.target || target1400S(today)) : today;
  let sent = {};
  try {
    const raw = await env.BOARD_KV.get(PUSH_SENT_KEY);
    sent = raw ? (JSON.parse(raw) || {}) : {};
  } catch (e) { sent = {}; }
  const mk = slotN + ':' + today;
  if (sent[mk] && !opts.force) return { ok: true, skipped: 'already_sent', slot: slotN, date: today, target: target, at: sent[mk].at };
  const msg = opts.msg || await pushMsgFor(env, slotN, today, target);
  if (!msg) return { ok: true, skipped: 'no_message', slot: slotN, date: today, target: target };
  if (msg.skip) return { ok: true, skipped: msg.skip, slot: slotN, date: today, target: target };
  const t = await pushTargets(env, slotN, target, opts.target || 'auto');
  if (opts.dry) return { ok: true, dry: true, slot: slotN, date: today, target: target, title: msg.title, body: msg.body, url: msg.url, subs: t.list.length, excluded: t.excluded, residents_excluded: t.res };
  if (!t.list.length) return { ok: true, skipped: 'no_subscribers', slot: slotN, date: today, target: target, excluded: t.excluded };
  /* 🗂️ 발송 직전 — 그 순간의 배차표를 1페이지 스냅샷으로 hist:{날짜} 에 쌓고 푸시 URL 을 그 페이지로 보낸다 */
  let snap = null;
  try {
    const sp = snapViewOfUrl(msg.url);
    const sDate = sp.date || target;
    const ctx = await snapCtxServer(env, sDate);
    snap = await histAdd(env, { at: new Date().toISOString(), date: sDate, p: sp.p, src: (slotN === '2200' ? 'auto2200' : 'auto1400'), title: msg.title, body: msg.body, sum: null, ctx: ctx });
    if (snap) msg.url = '/?d=' + sDate + '&snap=' + snap.id;
  } catch (e) { snap = null; }
  const r = await pushRound(env, t.list, msg);
  sent[mk] = { at: new Date().toISOString(), sent: r.sent, fail: r.failed, excluded: t.excluded, target: target, src: opts.src || 'cron', snap: snap ? snap.id : null };
  const keys = Object.keys(sent).sort();
  if (keys.length > 60) keys.slice(0, keys.length - 60).forEach(function (k) { delete sent[k]; });
  try { await env.BOARD_KV.put(PUSH_SENT_KEY, JSON.stringify(sent)); } catch (e) {}
  /* 🗓️ 발송 완료 → 이 날 배차가 실제로 나갔다(확정). 연차달력에 확정 휴무·발송 확정(sent)을 바로 반영한다.
   * (반영이 실패해도 알림 발송 결과에는 영향 없음) */
  let lsync = null;
  try { lsync = await leaveSyncRun(env, { src: 'push-' + slotN }); } catch (e) { lsync = null; }
  return {
    ok: true, slot: slotN, date: today, target: target, title: msg.title, body: msg.body, url: msg.url,
    subs: t.list.length, excluded: t.excluded, residents_excluded: t.res, snap: snap ? snap.id : null,
    sent: r.sent, failed: r.failed, removed: r.removed, errors: r.errors,
    leaveSync: lsync ? { ok: !!lsync.ok, changed: !!lsync.changed, error: lsync.error || null } : null
  };
}

/* ================= 13:50 / 21:50 사전 확인 — GET /api/dispatch-check?slot=14|22 =================
 *  현재 ICT(vessels · schedule · yard)와 배차표(board)를 분석해 그 slot 의 요약(summary)과
 *  배차하기 애매한 조건(ambiguous[])을 돌려준다.
 *  애매한 조건이 있으면 13:50·21:50 크론(dispatchPreCheck)이 반장 기기에만 확인 알림을 보낸다. */
const DISPATCH_CHECK_KEY = 'dispatch_check';
const AMBIG_BOUND_LO = 23 * 60 + 30;     /* 23:30 */
const AMBIG_BOUND_HI = 24 * 60 + 30;     /* 00:30 */
function ictEpochDayStartS(iso) { const p = parseIsoS(iso); return Date.UTC(p.y, p.m - 1, p.d, 0, 0) - 9 * 3600000; }
function ictMinOfDayS(t, iso) { return (t - ictEpochDayStartS(iso)) / 60000; }
function ictDiffTxtS(ms) { const m = Math.round(Math.abs(ms) / 60000); return (m >= 60 ? (Math.floor(m / 60) + '시간 ') : '') + (m % 60) + '분'; }
function ictEstVsSchedAmb(out, iso, ict, win) {
  /* ② 작업현황 estDone 과 스케줄 td/etd 가 2시간 이상 차이 — 그 날 창(win)에 걸치는 본선만 */
  const est = ictWorkEstMap(ict), seen = {};
  const w = win || { s: ictEpochDayStartS(iso), e: ictEpochDayStartS(iso) + 86400000 };
  ((ict && Array.isArray(ict.list)) ? ict.list : []).forEach(function (v) {
    const e = ictEstOfS(est, v); if (e === null) return;
    const sc = ictKstMin(v.atd || v.td); if (sc === null) return;
    const st = ictKstMin(v.atb || v.tb);
    if (st === null || !(st < w.e && Math.max(e, sc) > w.s)) return;
    const key = String(v.vslvvd || v.name || '');
    if (seen[key]) return; seen[key] = 1;
    const d = e - sc;
    if (Math.abs(d) >= 2 * 3600000) {
      out.ambiguous.push('작업현황 종료 예상(' + (v.name || key) + ' ' + ictHmS(e) + ')과 스케줄 종료(' + ictHmS(sc) + ')가 ' + ictDiffTxtS(d) + ' 차이 나요');
    }
  });
}
function ictNightWinS(iso) { const w = ictSegWindows(iso); return { s: w[0].s, e: w[1].e }; }
function ictNightAmbig(out, iso, ne, rec, autoInfo, plannedAmb) {
  /* ① 종료(+이적)가 23:30~00:30 경계 · ③ 19:00 경계 · ④ 야간 본선 없음 + 이적 50개 초과(+2시간 이상) · 반장 지정과 충돌 */
  if (ne && ne.endTotal !== null) {
    const md = ictMinOfDayS(ne.endTotal, iso);
    if (md >= AMBIG_BOUND_LO && md <= AMBIG_BOUND_HI) {
      out.ambiguous.push('본선 종료(+이적) 예상 ' + ne.endHHMM + ' 이 23:30~00:30 경계에 걸려 야간 후반 배차 여부가 아슬아슬해요');
    }
    if (md >= 18 * 60 + 30 && md <= 19 * 60 + 30) {
      out.ambiguous.push('본선 종료(+이적) 예상 ' + ne.endHHMM + ' 이 19:00 주간/야간 전환 경계에 걸려요');
    }
  }
  if (ne && !ne.hasVessel && ne.shiftCnt > ICT_SHIFT_LIMIT) {
    out.ambiguous.push('야간 본선은 없는데 야드 이적 물량이 ' + ne.shiftCnt + '개 남아 있어요(+' + ictShiftAddH(ne.shiftCnt) + '시간 기준) — 퇴근 시각 확인이 필요해요');
  }
  if (rec && autoInfo) {
    const nc = nightCodeReadS(rec.g);
    const gNum = (typeof rec.g === 'number' && rec.g >= 0 && rec.g <= 6) ? Math.round(rec.g) : null;
    const mf = nc ? nc.f : gNum, mb = nc ? nc.b : gNum;
    if (mf !== null && mf !== undefined && mf !== 'e' && +mf !== +autoInfo.g1) {
      out.ambiguous.push('반장 지정 전반 ' + mf + '갱이 ICT 자동 전반 ' + autoInfo.g1 + '갱과 달라요');
    }
    if (mb !== null && mb !== undefined && mb !== 'e' && +mb !== +autoInfo.g2) {
      out.ambiguous.push('반장 지정 후반 ' + mb + '갱이 ICT 자동 후반 ' + autoInfo.g2 + '갱과 달라요');
    }
    if (rec.e != null) {
      const me = Math.round(+rec.e);
      if (me >= 1 && me <= 7 && autoInfo.seg2 && autoInfo.e && Math.abs(me - autoInfo.e) >= 2) {
        out.ambiguous.push('반장 지정 후반 종료 ' + p2s(me) + ':00 이 자동 계산 종료 ' + p2s(autoInfo.e) + ':00 과 달라요');
      }
    }
  }
  /* 아직 접안 전(입항 예정) 본선이 밤에 걸침 → 변동 가능 (21:50 오늘 밤 확인 때만 — 13:50 확인은 날짜가 멀어 늘 미접안이라 뺀다) */
  if (plannedAmb && ne && Array.isArray(ne.vessels)) {
    ne.vessels.forEach(function (v) {
      if (v && !v.atb && v._planned) out.ambiguous.push('아직 접안 전인 본선 ' + (v.name || v.vslvvd) + ' 이 ' + (v.tb || '?') + ' 입항 예정이라 변동 가능해요');
    });
  }
}
function ictNightSlim(ne) {
  if (!ne) return null;
  return {
    hasVessel: !!ne.hasVessel, vesselEnd: ne.vesselHHMM || null, schedEnd: ne.schedEnd ? ictHmS(ne.schedEnd) : null,
    estDone: ne.estDoneMax ? ictHmS(ne.estDoneMax) : null, estVessel: ne.estName || null,
    shiftCnt: ne.shiftCnt, shiftAddH: ne.shiftAdd, endTotal: ne.endHHMM || null,
    seg2: !!ne.seg2, e: ne.e, g1: ne.g1, g2: ne.g2,
    vessels: (ne.vessels || []).map(function (v) { return { name: v.name || v.vslvvd || '', qcQty: v.qcQty || '', start: v.atb || v.tb || null, schedEnd: v.atd || v.td || null, est: v._est ? ictHmS(v._est) : null, planned: !v.atb }; })
  };
}
async function dispatchCheck(env, slot, opts) {
  opts = opts || {};
  slot = String(slot || '14'); if (slot !== '14' && slot !== '22') slot = '14';
  const today = opts.iso || kstToday();
  const out = { ok: true, slot: slot, today: today, checkedAt: new Date().toISOString(), ambiguous: [] };
  if (!env || !env.BOARD_KV) { out.ok = false; out.error = 'no_storage'; return out; }
  let st = { board: {} };
  try { st = await readBoard(env); } catch (e) { st = { board: {} }; }
  const ict = await ictData(env);
  if (!ict) {
    out.ok = false; out.error = 'ict_unreachable'; out.ictError = ICT_ERR || '';
    out.ambiguous.push('ICT 본선현황을 불러오지 못해 자동 분석을 할 수 없어요 — 직접 확인이 필요해요');
    return out;
  }
  const ls = await fetchLeaveStateRaw(env);
  const state = (ls && ls.data) ? ls.data : null;
  const target = (slot === '14') ? target1400S(today) : today;
  out.target = target;
  out.targetTxt = dateTxtS(target).trim();
  out.residentsIncluded = (slot === '14') ? resWorkdayS(target) : false;
  if (slot === '14') {
    if (isSunNightWeekS(target)) {
      out.kind = 'rest'; out.summary = dateTxtS(target) + '야간조 쉬는 날 — 배차·알림 없음'; out.message = null; return out;
    }
    const rec = (st.board || {})[target] || null;
    const ni = await nightInfoServer(env, target);
    if (ni) {
      out.kind = 'night';
      const ne = ni.end || null;
      const manE = (rec && Math.round(+rec.e) >= 1 && Math.round(+rec.e) <= 7) ? Math.round(+rec.e) : null;
      const eh = (ni.g2 > 0 || ni.eagle2) ? nightEndEffS(rec, ne) : null;
      const nSolo = ni.g2 > 0 && nightSoloRuleS(target, eh, true);
      out.result = { g1: ni.g1, g2: ni.g2, endHour: eh, solo: nSolo, soloPeople: nSolo ? 2 * ni.g2 : null, eagle2: !!ni.eagle2, manual: { g: (rec && rec.g != null) ? rec.g : null, e: manE } };
      out.analysis = ictNightSlim(ne);
      out.summary = dateTxtS(target) + '야간 배차 — ' + nightSegsTxtS(ni.g1, ni.g2, eh, nSolo, ni.eagle2) + ' · ' + nightEndNoteS(ne, true);
      ictNightAmbig(out, target, ne, rec, { g1: ne ? ne.g1 : 0, g2: ne ? ne.g2 : 0, seg2: ne ? ne.seg2 : false, e: ne ? ne.e : null });
      ictEstVsSchedAmb(out, target, ict, ictNightWinS(target));
      out.message = await pushMsgFor(env, '1400', today, target);
      return out;
    }
    if (shiftOfS(target) === 'night' && dowOfS(target) !== 0 && (dowOfS(target) === 6 || isHolS(target, state))) {
      out.kind = 'night_rest';
      const nr = nightRestGangsS(target, ict, state, rec);
      const eh = (nr.g2 > 0 || nr.eagle2) ? nightRestEndHS(target, rec, nr, state) : null;
      const nrSolo = nr.g2 > 0 && nightSoloRuleS(target, eh, false);
      out.result = { g1: nr.g1, g2: nr.g2, endHour: eh, src: nr.src, solo: nrSolo, soloPeople: nrSolo ? 2 * nr.g2 : null, eagle2: !!nr.eagle2 };
      out.analysis = ictNightSlim(nr.end);
      out.summary = dateTxtS(target) + '야간(야간조 출근일) 배차 — ' + nightSegsTxtS(nr.g1, nr.g2, eh, nrSolo, nr.eagle2) + ' · ' + nightEndNoteS(nr.end, false);
      ictNightAmbig(out, target, nr.end, rec, { g1: nr.end ? nr.end.g1 : 0, g2: nr.end ? nr.end.g2 : 0, seg2: nr.end ? nr.end.seg2 : false, e: nr.end ? nr.end.e : null });
      ictEstVsSchedAmb(out, target, ict, ictNightWinS(target));
      out.message = await pushMsgFor(env, '1400', today, target);
      return out;
    }
    const si = await sunInfoServer(env, target);
    if (si) {
      out.kind = 'sun_day';
      const ne = ictNightEndCalc(target, ict, false);
      out.result = { gs: si.gs.slice(), autoEnds: si.autoEnds ? si.autoEnds.slice() : null, nightStart: si.nightStart ? si.nightStart.txt : null };
      out.analysis = ictNightSlim(ne);
      out.summary = dateTxtS(target) + '주간조 일요일 배차 — ' + sunBandsTextS(si) +
        ' · 야간 종료 예상 ' + (ne.seg2 ? (p2s(ne.e) + ':00') : (ne.endTotal !== null ? ictHmS(ne.endTotal) : '야간 근무 없음'));
      if (ne.endTotal !== null) {
        const md = ictMinOfDayS(ne.endTotal, target);
        if (md >= AMBIG_BOUND_LO && md <= AMBIG_BOUND_HI) out.ambiguous.push('본선 종료 예상 ' + ne.endHHMM + ' 이 23:30~00:30 경계에 걸려 야간 후반 편성이 아슬아슬해요');
        if (md >= 18 * 60 + 30 && md <= 19 * 60 + 30) out.ambiguous.push('본선 종료 예상 ' + ne.endHHMM + ' 이 19:00 주간/야간 전환 경계에 걸려요');
      }
      ictEstVsSchedAmb(out, target, ict, { s: ictEpochDayStartS(target) + 8 * 3600000, e: ictEpochDayStartS(target) + 31 * 3600000 });
      out.message = await pushMsgFor(env, '1400', today, target);
      return out;
    }
    const sa = await satInfoServer(env, target);
    if (sa) {
      out.kind = 'sat';
      out.result = { g: sa.g, src: sa.src };
      out.summary = dateTxtS(target) + '토요일 배차 — ' + sa.g + '갱 · ' + (sa.g * 3) + '명 출근';
      out.message = await pushMsgFor(env, '1400', today, target);
      return out;
    }
    out.kind = (shiftOfS(target) === 'day' && dowOfS(target) !== 0 && !isHolS(target, state)) ? 'day' : 'other';
    out.summary = dateTxtS(target) + (out.kind === 'day' ? ('주간 배차(주간 상주 ' + (resWorkdayS(target) ? '포함' : '제외') + ') — 6줄 18명 출근') : '배차표 확인');
    out.message = await pushMsgFor(env, '1400', today, target);
    return out;
  }
  /* slot 22 — 오늘 야간 후반 */
  if (isSunNightWeekS(today)) {
    out.kind = 'rest'; out.summary = dateTxtS(today) + '야간조 쉬는 날 — 22:00 알림 없음'; out.message = null; return out;
  }
  const rec = (st.board || {})[today] || null;
  const ni = await nightInfoServer(env, today);
  if (ni) {
    out.kind = 'night';
    const ne = ni.end || null;
    const manE = (rec && Math.round(+rec.e) >= 1 && Math.round(+rec.e) <= 7) ? Math.round(+rec.e) : null;
    const eh = (ni.g2 > 0 || ni.eagle2) ? nightEndEffS(rec, ne) : null;
    const nSolo = ni.g2 > 0 && nightSoloRuleS(today, eh, true);
    out.result = { g1: ni.g1, g2: ni.g2, endHour: eh, secondHalf: (ni.g2 > 0 || !!ni.eagle2), eagle2: !!ni.eagle2, solo: nSolo, soloPeople: nSolo ? 2 * ni.g2 : null };
    out.analysis = ictNightSlim(ne);
    out.summary = dateTxtS(today) + (ni.eagle2 ? ('야간 후반 독수리 배차 — 01:00~' + p2s(eh) + ':00 · 🦅 독수리(1인 1장비 단독) 배차') : (ni.g2 > 0 ? ('야간 후반 배차 — 01:00~' + p2s(eh) + ':00 · ' + nightSeg2DescS(ni.g2, eh, nSolo) + (nSolo ? '' : (' · ' + p2s(eh) + '시 종료'))) : '야간 후반 배차 없음 — 전원 24:00 퇴근(전반 ' + nightSegLabelS(ni.g1, false) + '만 편성)')) + ' · ' + nightEndNoteS(ne, true);
    ictNightAmbig(out, today, ne, rec, { g1: ne ? ne.g1 : 0, g2: ne ? ne.g2 : 0, seg2: ne ? ne.seg2 : false, e: ne ? ne.e : null }, true);
    ictEstVsSchedAmb(out, today, ict, ictNightWinS(today));
    out.message = await pushMsgFor(env, '2200', today, today);
    return out;
  }
  if (shiftOfS(today) === 'night' && (dowOfS(today) === 6 || isHolS(today, state))) {
    out.kind = 'night_rest';
    const nr = nightRestGangsS(today, ict, state, rec);
    const eh = (nr.g2 > 0 || nr.eagle2) ? nightRestEndHS(today, rec, nr, state) : null;
    const nrSolo = nr.g2 > 0 && nightSoloRuleS(today, eh, false);
    out.result = { g1: nr.g1, g2: nr.g2, endHour: eh, secondHalf: (nr.g2 > 0 || !!nr.eagle2), eagle2: !!nr.eagle2, src: nr.src, solo: nrSolo, soloPeople: nrSolo ? 2 * nr.g2 : null };
    out.analysis = ictNightSlim(nr.end);
    out.summary = dateTxtS(today) + (nr.eagle2 ? ('야간 후반 독수리 배차 — 01:00~' + p2s(eh) + ':00 · 🦅 독수리(1인 1장비 단독) 배차') : (nr.g2 > 0 ? ('야간 후반 배차 — 01:00~' + p2s(eh) + ':00 · ' + nightSeg2DescS(nr.g2, eh, nrSolo) + (nrSolo ? '' : (' · ' + p2s(eh) + '시 종료'))) : '야간 후반 배차 없음 — 전원 24:00 퇴근')) + ' · ' + nightEndNoteS(nr.end, false);
    ictNightAmbig(out, today, nr.end, rec, { g1: nr.end ? nr.end.g1 : 0, g2: nr.end ? nr.end.g2 : 0, seg2: nr.end ? nr.end.seg2 : false, e: nr.end ? nr.end.e : null }, true);
    ictEstVsSchedAmb(out, today, ict, ictNightWinS(today));
    out.message = await pushMsgFor(env, '2200', today, today);
    return out;
  }
  const si = await sunInfoServer(env, today);
  if (si) {
    const n1 = si.gs[2], n2 = si.gs[3];
    if (n1 <= 0 && n2 <= 0) { out.kind = 'sun_day'; out.summary = dateTxtS(today) + '주간조 일요일 — 야간 근무 없음(22:00 알림 없음)'; out.message = null; return out; }
    out.kind = 'sun_day';
    const ne = ictNightEndCalc(today, ict, false);
    const te = (rec && Array.isArray(rec.te) && rec.te[3] != null) ? Math.round(+rec.te[3]) : null;
    const eh = n2 > 0 ? (te || (ne.seg2 ? ne.e : 7)) : null;
    const sunSolo = n2 > 0 && nightSoloRuleS(today, eh, false);
    out.result = { gs: si.gs.slice(), endHour: eh, secondHalf: n2 > 0, solo: sunSolo, soloPeople: sunSolo ? 2 * n2 : null };
    out.analysis = ictNightSlim(ne);
    out.summary = dateTxtS(today) + (n2 > 0 ? ('야간 후반 배차 — 01:00~' + p2s(eh) + ':00 · ' + nightSeg2DescS(n2, eh, sunSolo) + (sunSolo ? '' : (' · ' + p2s(eh) + '시 종료'))) : ('야간 후반 배차 없음 — 전원 24:00 퇴근(야간 전반 ' + sunBandNumTxtS(n1) + '만)')) + ' · ' + nightEndNoteS(ne, false);
    if (ne.endTotal !== null) {
      const md = ictMinOfDayS(ne.endTotal, today);
      if (md >= AMBIG_BOUND_LO && md <= AMBIG_BOUND_HI) out.ambiguous.push('본선 종료 예상 ' + ne.endHHMM + ' 이 23:30~00:30 경계에 걸려 야간 후반 편성이 아슬아슬해요');
    }
    ictEstVsSchedAmb(out, today, ict, { s: ictEpochDayStartS(today) + 8 * 3600000, e: ictEpochDayStartS(today) + 31 * 3600000 });
    out.message = await pushMsgFor(env, '2200', today, today);
    return out;
  }
  out.kind = 'none';
  out.summary = dateTxtS(today) + '오늘은 야간 근무가 없는 날 — 22:00 알림 없음';
  out.message = null;
  return out;
}
/* 13:50 · 21:50 사전 확인 크론 — 결과를 KV 'dispatch_check' 에 남기고, 애매한 조건이 있으면 notice 를 만든다.
 * 2026-12-21 부터 사전 확인 푸시는 끈다(PRECHECK_PUSH_ENABLED=false) — 푸시는 14:00·22:00 정기와 반장 수동만.
 * opts.allowPush(=GET /api/dispatch-precheck?...&send=1) 를 주면 명시적으로만 반장 기기에 보낸다. */
async function dispatchPreCheck(env, slot, opts) {
  opts = opts || {};
  const out = await dispatchCheck(env, slot, opts);
  out.src = opts.src || 'cron';
  try {
    if (env && env.BOARD_KV) {
      let box = {};
      try { const raw = await env.BOARD_KV.get(DISPATCH_CHECK_KEY); box = raw ? (JSON.parse(raw) || {}) : {}; } catch (e) { box = {}; }
      box['slot' + slot] = out; box.at = new Date().toISOString();
      await env.BOARD_KV.put(DISPATCH_CHECK_KEY, JSON.stringify(box));
    }
  } catch (e) {}
  if (out.ok && out.ambiguous && out.ambiguous.length) {
    const subs = await readSubs(env);
    const lead = subs.filter(function (r) { return r.role === 'lead'; });
    const msg = {
      title: '\u{1F914} 배차 확인이 필요해요 (' + slot + ':00 알림 전)',
      body: (dateTxtS(out.target || out.today) + ' · ' + out.ambiguous.slice(0, 2).join(' / ')).slice(0, 230),
      url: '/?d=' + (out.target || out.today), tag: PUSH_TAG, urgency: 'high'
    };
    out.notice = msg;
    out.leadSubs = lead.length;
    const pushOn = PRECHECK_PUSH_ENABLED || opts.allowPush === true;
    out.noticePush = pushOn;
    if (pushOn && lead.length && !opts.dry) {
      try {
        const r = await pushRound(env, lead, msg);
        out.noticeSent = r.sent; out.noticeFailed = r.failed;
        try {
          const rawS = await env.BOARD_KV.get(PUSH_SENT_KEY);
          const sent = rawS ? (JSON.parse(rawS) || {}) : {};
          sent['check' + slot + ':' + out.today] = { at: new Date().toISOString(), sent: r.sent, fail: r.failed, lead: lead.length, ambig: out.ambiguous.length, src: opts.src || 'cron' };
          const keys = Object.keys(sent).sort();
          if (keys.length > 60) keys.slice(0, keys.length - 60).forEach(function (k) { delete sent[k]; });
          await env.BOARD_KV.put(PUSH_SENT_KEY, JSON.stringify(sent));
        } catch (e) {}
      } catch (e) { out.noticeError = String((e && e.message) || e); }
    } else { out.noticeSent = 0; }
  }
  return out;
}

/* ================= ICT 본선 변동 자동 감시 (2026-12-21 부터 푸시 끔 · ict_watch 스냅샷만 갱신) =================
 *  Cloudflare Cron "0,30 6-13 * * *"(KST 15:00~22:30, 30분 간격)마다 my-ict /api/ict 를 조회해
 *  오늘·내일 주요 본선의 입항 시각(tb)·출항(td)·갱수(qcQty) 스냅샷을 BOARD_KV 'ict_watch' 와 비교한다.
 *  변동이 감지되면 ict_watch 에 latest(diffs) 를 기록만 하고, 반장 기기로 가던 Web Push 는 보내지 않는다
 *  (ICT_PUSH_ENABLED=false — 2026-12-21 최동경님 요청: 30분마다 오는 본선 변동 푸시 끄기).
 *  푸시는 14:00·22:00 정기 배차 알림(runSlot)과 반장 수동 발송(/api/push/send)만 나간다.
 *  명시적 opts.allowPush(=GET /api/push/ict-check?...&send=1) 일 때만 반장 기기에 보낸다. */
const ICT_WATCH_KEY = 'ict_watch';
function ictWatchKeyOf(v) { return String((v && v.vslvvd) || (v && v.name) || ''); }
function ictWatchItemOf(v) {
  return {
    n: String((v && (v.name || v.vslvvd)) || '').slice(0, 40),
    tb: String((v && v.tb) || '').slice(0, 16),
    td: String((v && v.td) || '').slice(0, 16),
    qc: String((v && v.qcQty) || '').slice(0, 12)
  };
}
function ictWatchDateOf(it) {
  const m = /^(\d{4}-\d{2}-\d{2})/.exec(String((it && it.tb) || ''));
  return m ? m[1] : '';
}
function ictWatchSnap(ict, today) {
  const tomorrow = addDaysS(today, 1);
  const items = {}, all = {};
  const list = (ict && Array.isArray(ict.list)) ? ict.list : [];
  list.forEach(function (v) {
    const k = ictWatchKeyOf(v);
    if (!k) return;
    const it = ictWatchItemOf(v);
    all[k] = it;
    const d = ictWatchDateOf(it);
    if (d === today || d === tomorrow) items[k] = it;
  });
  const sig = Object.keys(items).sort().map(function (k) { const it = items[k]; return [k, it.tb, it.td, it.qc].join('~'); }).join('\n');
  return { sig: sig, items: items, all: all, count: Object.keys(items).length, today: today, tomorrow: tomorrow };
}
function ictHhmm(s) {
  const m = /(\d{1,2}):(\d{2})/.exec(String(s || ''));
  if (!m) return String(s || '?');
  return (m[1].length < 2 ? '0' + m[1] : m[1]) + ':' + m[2];
}
/* 이전 스냅샷 ↔ 지금 스냅샷의 변동만 골라 문구로 — 창(오늘·내일) 밖으로 밀려난 배는 변동으로 치지 않는다 */
function ictTbShort(a, b) {
  const ta = ictHhmm(a), tb = ictHhmm(b);
  if (ta !== tb) return ta + ' → ' + tb;
  return String(a || '').slice(5, 10) + ' ' + ta + ' → ' + String(b || '').slice(5, 10) + ' ' + tb;
}
function ictWatchDiffs(prevItems, prevAll, curItems, curAll, today) {
  const out = [];
  const prev = prevItems || {}, pa = prevAll || null, cur = curItems || {}, ca = curAll || {};
  Object.keys(cur).sort().forEach(function (k) {
    const b = cur[k], a = prev[k] || (pa ? pa[k] : null);
    if (!a) {
      if (!pa || !(k in pa)) out.push(b.n + ' ' + ictHhmm(b.tb) + ' 입항 예정 추가');
      else if (String(a.tb || '') !== String(b.tb || '')) out.push(b.n + ' ' + ictTbShort(a.tb, b.tb));
      return;
    }
    if (String(a.tb || '') !== String(b.tb || '')) { out.push(b.n + ' ' + ictTbShort(a.tb, b.tb)); return; }
    if (String(a.td || '') !== String(b.td || '')) { out.push(b.n + ' 출항 ' + ictHhmm(a.td) + ' → ' + ictHhmm(b.td)); return; }
    if (String(a.qc || '') !== String(b.qc || '')) { out.push(b.n + ' QC ' + (a.qc || '?') + ' → ' + (b.qc || '?')); }
  });
  Object.keys(prev).sort().forEach(function (k) {
    if (k in cur) return;
    const a = prev[k], b = ca[k];
    const oldDate = ictWatchDateOf(a);
    if (!b) {
      /* ICT 목록에서 사라짐 — 오늘·내일 배였을 때만 '빠짐'으로 알린다 */
      if (oldDate === today || oldDate === addDaysS(today || kstToday(), 1)) out.push(a.n + ' 입항 예정 빠짐');
      return;
    }
    if (String(a.tb || '') !== String(b.tb || '')) out.push(b.n + ' ' + ictTbShort(a.tb, b.tb));
    else if (String(a.qc || '') !== String(b.qc || '')) out.push(b.n + ' QC ' + (a.qc || '?') + ' → ' + (b.qc || '?'));
  });
  return out;
}
async function ictWatchRun(env, opts) {
  opts = opts || {};
  if (!env || !env.BOARD_KV) return { ok: false, error: 'no_storage' };
  const ict = await ictData(env);
  if (!ict || !Array.isArray(ict.list)) return { ok: false, error: 'ict_unreachable', detail: ICT_ERR };
  const today = opts.iso || kstToday();
  const snap = ictWatchSnap(ict, today);
  let prev = null;
  try { const raw = await env.BOARD_KV.get(ICT_WATCH_KEY); if (raw) prev = JSON.parse(raw); } catch (e) { prev = null; }
  const now = new Date().toISOString();
  if (!prev || !prev.items) {
    /* 첫 실행 — 기준선만 저장하고 알림은 보내지 않는다 */
    if (!opts.dry) { try { await env.BOARD_KV.put(ICT_WATCH_KEY, JSON.stringify({ sig: snap.sig, items: snap.items, all: snap.all, at: now, last: null })); } catch (e) {} }
    const ls0 = (await readSubs(env)).filter(function (r) { return r.role === 'lead'; });
    return { ok: true, baseline: true, changed: false, sent: 0, saved: !opts.dry, lead_subs: ls0.length, count: snap.count, today: today };
  }
  let prevItems = prev.items, prevAll = prev.all || null;
  if (opts.sim) {  /* 드라이런 변동 시험 — 이전 스냅샷에서 첫 배 입항 시각을 3시간 앞으로 바꿔 '변동'을 만들어 본다 */
    prevItems = JSON.parse(JSON.stringify(prev.items));
    const k0 = Object.keys(prevItems).sort()[0];
    if (k0) {
      const m = /(\d{1,2}):(\d{2})/.exec(prevItems[k0].tb || '');
      if (m) { const hh = ('0' + ((+m[1] + 21) % 24)).slice(-2); prevItems[k0].tb = String(prevItems[k0].tb).replace(/(\d{1,2}):(\d{2})/, hh + ':' + m[2]); }
      else prevItems[k0].tb = '2000-01-01 00:00';
    }
  }
  const sigChanged = (prev.sig !== snap.sig);
  const diffs = ictWatchDiffs(prevItems, prevAll, snap.items, snap.all, today);
  const changed = sigChanged || !!opts.sim;
  const leadSubs = (await readSubs(env)).filter(function (r) { return r.role === 'lead'; });
  const detail = diffs.length ? diffs.join(' / ') : '본선 입항 일정이 바뀌었어요';
  const msg = { title: '\u{1F6A2} 본선 변동', body: ('\u{1F6A2} 본선 변동: ' + detail + ' (출근 확인 필요)').slice(0, 200), url: '/?d=' + today, tag: PUSH_TAG, urgency: 'high' };
  const pushOn = ICT_PUSH_ENABLED || opts.allowPush === true;
  const out = { ok: true, changed: changed, diffs: diffs, lead_subs: leadSubs.length, count: snap.count, today: today, message: changed ? msg : null, push: pushOn };
  if (opts.dry || !changed) {
    if (!opts.dry) {
      try { await env.BOARD_KV.put(ICT_WATCH_KEY, JSON.stringify({ sig: snap.sig, items: snap.items, all: snap.all, at: now, last: prev.last || null })); } catch (e) {}
    }
    out.sent = 0;
    out.saved = !opts.dry;
    return out;
  }
  if (!pushOn) {
    /* 본선 변동 푸시 끔 — ict_watch 스냅샷만 최신으로 두고(동기화 유지) 반장 기기로 보내지 않는다 */
    if (!opts.dry) {
      try { await env.BOARD_KV.put(ICT_WATCH_KEY, JSON.stringify({ sig: snap.sig, items: snap.items, all: snap.all, at: now, last: { at: now, diffs: diffs, msg: msg.body, sent: 0, note: 'push_disabled' } })); } catch (e) {}
    }
    out.sent = 0;
    out.saved = !opts.dry;
    out.note = 'push_disabled';
    return out;
  }
  if (!leadSubs.length) {
    if (!opts.dry) { try { await env.BOARD_KV.put(ICT_WATCH_KEY, JSON.stringify({ sig: snap.sig, items: snap.items, all: snap.all, at: now, last: { at: now, diffs: diffs, msg: msg.body, sent: 0, note: 'no_lead_subscribers' } })); } catch (e) {} }
    out.sent = 0; out.note = 'no_lead_subscribers';
    return out;
  }
  const r = await pushRound(env, leadSubs, msg);
  try {
    await env.BOARD_KV.put(ICT_WATCH_KEY, JSON.stringify({ sig: snap.sig, items: snap.items, all: snap.all, at: now, last: { at: now, diffs: diffs, msg: msg.body, sent: r.sent, failed: r.failed } }));
  } catch (e) {}
  try {   /* /api/push/stat 최근 발송에 보이도록 push_sent 에도 남긴다(14:30·22:00 중복 방지 키와는 별도) */
    const rawS = await env.BOARD_KV.get(PUSH_SENT_KEY);
    const sent = rawS ? (JSON.parse(rawS) || {}) : {};
    sent['ict:' + now] = { at: now, sent: r.sent, fail: r.failed, lead: leadSubs.length, diffs: diffs.length, src: opts.src || 'cron' };
    const keys = Object.keys(sent).sort();
    if (keys.length > 60) keys.slice(0, keys.length - 60).forEach(function (k) { delete sent[k]; });
    await env.BOARD_KV.put(PUSH_SENT_KEY, JSON.stringify(sent));
  } catch (e) {}
  out.sent = r.sent; out.failed = r.failed; out.removed = r.removed; out.errors = r.errors;
  return out;
}

/* Cloudflare Cron 문자열 → 할 일 (KST 기준)
 *   14:00 (0 5 * * *) = 알림 1400 · 22:00 (0 13 * * *) = 알림 2200
 *   13:50 (50 4 * * *) = 사전 확인 14 · 21:50 (50 12 * * *) = 사전 확인 22
 *   15:00~22:30 30분 (0,30 6-13 * * *) = ICT 본선 변동 감시 · 09:00·13:00 (0 0 / 0 4 * * *) = 연차달력 동기화
 *   예전 14:30 (30 5 * * *) 은 14:00 알림으로 받아 준다(옛 크론이 남아 있어도 같은 알림이 가게) */
function cronRouteS(cron, whenMs) {
  cron = String(cron || '');
  if (/^(30 5|0 5) /.test(cron)) return { kind: 'slot', slot: '1400' };
  if (/^0 13 /.test(cron)) return { kind: 'slot', slot: '2200' };
  /* 사전 확인 — Workers 무료 한도(계정당 Cron 5개) 안에서 13:50·21:50 을 "50 4,12 * * *" 하나로 묶어 돌린다.
   *  어느 쪽인지는 걸린 시각(scheduledTime, UTC 4시=13:50 KST → 14 / UTC 12시=21:50 KST → 22)으로 가른다. */
  if (/^50 4,12 /.test(cron)) {
    let h = null;
    if (typeof whenMs === 'number' && isFinite(whenMs)) h = new Date(whenMs + 9 * 3600000).getUTCHours();
    return { kind: 'pre', slot: (h === 21 ? '22' : '14') };
  }
  if (/^50 4 /.test(cron)) return { kind: 'pre', slot: '14' };
  if (/^50 12 /.test(cron)) return { kind: 'pre', slot: '22' };
  if (/^0,30 6-13 /.test(cron) || /^0,30 15-22 /.test(cron)) return { kind: 'ict' };
  if (/^0 0(,4)? \* \* \*$/.test(cron) || /^0 4 \* \* \*$/.test(cron)) return { kind: 'leave' };
  return { kind: 'probe' };
}

export default {
  async scheduled(event, env, ctx) {
    const cron = String((event && event.cron) || '');
    const r = cronRouteS(cron, event && event.scheduledTime);
    const run = function (p) { if (ctx && ctx.waitUntil) ctx.waitUntil(p); else return p; };
    if (r.kind === 'slot') { return run(runSlot(env, r.slot, { src: 'cloudflare-cron' })); }
    if (r.kind === 'pre') { return run(dispatchPreCheck(env, r.slot, { src: 'cloudflare-cron' })); }
    if (r.kind === 'ict') { return run(ictWatchRun(env, { src: 'cloudflare-cron' })); }
    if (r.kind === 'leave') { return run(leaveSyncRun(env, { src: 'cloudflare-cron' })); }
    /* 모르는 cron 이 걸렸을 때 — 걸린 시각을 남겨 둔다(/api/push/stat 의 probe) */
    const p = (async function () {
      if (env && env.BOARD_KV) {
        try { await env.BOARD_KV.put('push_cron_probe', JSON.stringify({ cron: cron, at: new Date().toISOString() })); } catch (e) {}
      }
    })();
    return run(p);
  },
  async fetch(request, env) {
    const url = new URL(request.url);
    const p = url.pathname;

    if (request.method === 'OPTIONS') {
      return new Response(null, { status: 204, headers: CORS });
    }

    if (p === '/' || p === '/index.html') {
      return new Response(HTML, {
        headers: {
          'content-type': 'text/html; charset=utf-8',
          'cache-control': 'no-store',
          'x-content-type-options': 'nosniff',
          'referrer-policy': 'no-referrer'
        }
      });
    }

    if (p === '/manifest.webmanifest') {
      return new Response(MANIFEST, {
        headers: { 'content-type': 'application/manifest+json; charset=utf-8', 'cache-control': 'no-cache' }
      });
    }

    if (p === '/sw.js') {
      return new Response(SW_JS, {
        headers: {
          'content-type': 'application/javascript; charset=utf-8',
          'cache-control': 'no-cache',
          'service-worker-allowed': '/'
        }
      });
    }

    if (ICONS[p]) {
      return new Response(bytesFromB64(ICONS[p]), {
        headers: { 'content-type': 'image/png', 'cache-control': 'public, max-age=86400' }
      });
    }

    if (p === '/api/leave-state') {
      if (request.method !== 'GET') return json({ ok: false, error: 'method_not_allowed' }, 405);
      return fetchLeaveState(env);
    }

    if (p === '/api/pulse') {
      if (request.method === 'GET') {
        if (!env || !env.BOARD_KV) return json({ ok: true, pulse: null });
        try {
          const raw = await env.BOARD_KV.get('pulse');
          return json({ ok: true, pulse: raw ? JSON.parse(raw) : null });
        } catch (e) { return json({ ok: true, pulse: null }); }
      }
      if (request.method === 'POST') {
        if (!env || !env.BOARD_KV) return json({ ok: false, error: 'no_storage' }, 503);
        let body = null;
        try { body = await request.json(); } catch (e) { return json({ ok: false, error: 'bad_json' }, 400); }
        const src = (body && body.ict) ? body.ict : body;
        const sc = src && src.schedule;
        if (!sc || !Array.isArray(sc.list)) return json({ ok: false, error: 'bad_ict' }, 400);
        const list = sc.list.slice(0, 80).map(function (v) {
          v = v || {};
          return {
            vslvvd: String(v.vslvvd || '').slice(0, 20),
            name: String(v.name || v.vslvvd || '').slice(0, 40),
            berth: String(v.berth || '').slice(0, 8),
            tb: v.tb || null, td: v.td || null, atb: v.atb || null, atd: v.atd || null,
            qcQty: String(v.qcQty || '').slice(0, 12),
            state: String(v.state || '').slice(0, 4)
          };
        });
        const at = new Date().toISOString();
        /* 작업현황(estDone) · 야드 이적(shiftCnt) 요약도 같이 보관 — ICT 직접 조회가 안 될 때 앱 대체값으로 쓴다 */
        const vPk = ictPack(src) || {};
        const pulse = {
          at: at,
          ictAt: (typeof src.updatedAt === 'string' && src.updatedAt) ? src.updatedAt : at,
          leaveRev: (body && Number.isFinite(+body.leaveRev)) ? Math.round(+body.leaveRev) : null,
          schedule: { base: String(sc.base || '').slice(0, 40), days: Math.round(+sc.days) || 9, list: list },
          vessels: { list: (vPk.vessels && vPk.vessels.list) ? vPk.vessels.list.slice(0, 12) : [] },
          yard: { shiftCnt: (vPk.yard && vPk.yard.shiftCnt) || 0 }
        };
        try { await env.BOARD_KV.put('pulse', JSON.stringify(pulse)); }
        catch (e) { return json({ ok: false, error: 'kv_write' }, 500); }
        /* 09:00·13:00 정기 반영 때 배차표 → 연차달력 휴일 휴무 순번·야간 갱수 자동 동기화 */
        let lsOut = null;
        try { lsOut = await leaveSyncRun(env, { src: 'pulse' }); }
        catch (e) { lsOut = { ok: false, error: 'sync_failed' }; }
        return json({ ok: true, at: at, ictAt: pulse.ictAt, count: list.length,
          leaveSync: lsOut ? { ok: !!lsOut.ok, changed: !!lsOut.changed,
            assign: (lsOut.assignChanges || []).map(function (x) { return x.iso + ':' + x.to.join(','); }),
            night: (lsOut.nightChanges || []).map(function (x) { return x.iso + ':' + x.to; }),
            error: lsOut.error || null } : null });
      }
      return json({ ok: false, error: 'method_not_allowed' }, 405);
    }

    /* ---------- 연차달력 휴일 휴무 순번·야간 갱수 자동 동기화 (수동·점검용) ---------- */
    if (p === '/api/sync-leave') {
      const pin = String(request.headers.get('x-board-pin') || url.searchParams.get('pin') || '');
      if (pin !== BOARD_PIN) return json({ ok: false, error: 'pin' }, 403);
      const dry = url.searchParams.get('dry') === '1';
      let out = null;
      try { out = await leaveSyncRun(env, { dry: dry, src: 'endpoint' }); }
      catch (e) { out = { ok: false, error: String((e && e.message) || e) }; }
      return json(out, out.ok ? 200 : 500);
    }

    if (p === '/api/health') {
      return json({ ok: true, time: new Date().toISOString() });
    }

    /* ---------- 🔐 번호 · 비밀번호 인증 — /api/auth/status · login · change-pw · reset-pw ---------- */
    if (p === '/api/auth/status') {
      if (request.method !== 'GET') return json({ ok: false, error: 'method_not_allowed' }, 405);
      const no = authNoOf(url.searchParams.get('no'));
      if (!no) return json({ ok: false, error: 'bad_no' }, 400);
      const doc = await authLoad(env);
      return json({ ok: true, no: no, changed: authIsChanged(doc, no) });
    }
    if (p === '/api/auth/login') {
      if (request.method !== 'POST') return json({ ok: false, error: 'method_not_allowed' }, 405);
      if (!env || !env.BOARD_KV) return json({ ok: false, error: 'no_storage' }, 503);
      let body = null;
      try { body = await request.json(); } catch (e) { return json({ ok: false, error: 'bad_json' }, 400); }
      const no = authNoOf(body && body.no);
      if (!no) return json({ ok: false, error: 'bad_no' }, 400);
      const pw = String((body && body.pw) == null ? '' : body.pw);
      if (!pw) return json({ ok: false, error: 'bad_pw' }, 400);
      const doc = await authLoad(env);
      if (!(await authCheckPw(doc, no, pw))) return json({ ok: false, error: 'bad_pw' }, 401);
      const token = authRandHex(32);
      const now = Date.now();
      doc.sessions[token] = { no: no, at: now, exp: now + AUTH_SESS_DAYS * 86400000 };
      authPruneSessions(doc);
      await authSave(env, doc);
      return json({ ok: true, no: no, isLead: AUTH_LEAD_NOS.indexOf(no) >= 0, changed: authIsChanged(doc, no), token: token });
    }
    if (p === '/api/auth/change-pw') {
      if (request.method !== 'POST') return json({ ok: false, error: 'method_not_allowed' }, 405);
      if (!env || !env.BOARD_KV) return json({ ok: false, error: 'no_storage' }, 503);
      let body = null;
      try { body = await request.json(); } catch (e) { return json({ ok: false, error: 'bad_json' }, 400); }
      let no = authNoOf(body && body.no);
      const newPw = String((body && body.newPw) == null ? '' : body.newPw);
      const tk = String((body && body.token) || request.headers.get('x-auth-token') || '');
      const doc = await authLoad(env);
      let ok = false;
      const sess = authSessionOf(doc, tk);
      if (sess && (!no || sess.no === no)) { no = sess.no; ok = true; }
      else if (no) {
        const oldPw = String((body && body.oldPw) == null ? '' : body.oldPw);
        if (oldPw) ok = await authCheckPw(doc, no, oldPw);
      }
      if (!no) return json({ ok: false, error: tk ? 'auth' : 'bad_no' }, tk ? 403 : 400);
      if (!ok) return json({ ok: false, error: 'auth' }, 403);
      if (newPw.length < AUTH_MIN_LEN || newPw.length > AUTH_MAX_LEN) return json({ ok: false, error: 'short_pw' }, 400);
      const salt = authRandHex(16);
      doc.users[String(no)] = { salt: salt, hash: await authHashPw(salt, newPw), changed: true, at: new Date().toISOString() };
      await authSave(env, doc);
      return json({ ok: true, no: no, changed: true });
    }
    if (p === '/api/auth/reset-pw') {
      if (request.method !== 'POST') return json({ ok: false, error: 'method_not_allowed' }, 405);
      if (!env || !env.BOARD_KV) return json({ ok: false, error: 'no_storage' }, 503);
      let body = null;
      try { body = await request.json(); } catch (e) { return json({ ok: false, error: 'bad_json' }, 400); }
      const actorNo = authNoOf(body && body.actorNo);
      const targetNo = authNoOf(body && body.targetNo);
      const tk = String((body && body.token) || request.headers.get('x-auth-token') || '');
      const doc = await authLoad(env);
      const sess = authSessionOf(doc, tk);
      if (!sess || !actorNo || sess.no !== actorNo || AUTH_LEAD_NOS.indexOf(actorNo) < 0) return json({ ok: false, error: 'auth' }, 403);
      if (!targetNo) return json({ ok: false, error: 'bad_target' }, 400);
      delete doc.users[String(targetNo)];
      Object.keys(doc.sessions).forEach(function (k) { if (doc.sessions[k] && doc.sessions[k].no === targetNo) delete doc.sessions[k]; });
      await authSave(env, doc);
      return json({ ok: true, targetNo: targetNo, changed: false });
    }

    /* ---------- 🗂️ 발송 시점 스냅샷 이력 — GET/POST /api/hist?date=YYYY-MM-DD[&id=] ----------
     *  GET : 그 날 발송된 페이지 목록
     *  POST: 반장 PIN — 알림을 보내지 않고 지금 화면을 확정본 페이지로 저장(점검·미리보기용) {date, p, sum, ctx} */
    if (p === '/api/hist') {
      if (request.method === 'POST') {
        if (!(await leadAuthOk(request, env))) return json({ ok: false, error: 'pin' }, 403);
        if (!env || !env.BOARD_KV) return json({ ok: false, error: 'no_storage' }, 503);
        let body = null;
        try { body = await request.json(); } catch (e) { return json({ ok: false, error: 'bad_json' }, 400); }
        const iso0 = String((body && body.date) || '');
        if (!/^\d{4}-\d{2}-\d{2}$/.test(iso0)) return json({ ok: false, error: 'bad_date' }, 400);
        const ctx0 = cleanSnapCtx(body && body.ctx);
        let len0 = 0;
        try { len0 = ctx0 ? JSON.stringify(ctx0).length : 0; } catch (e) { len0 = HIST_CTX_MAX + 1; }
        if (!ctx0) return json({ ok: false, error: 'no_ctx' }, 400);
        if (len0 > HIST_CTX_MAX) return json({ ok: false, error: 'ctx_too_large' }, 413);
        const item0 = await histAdd(env, { date: iso0, p: histViewVal(body.p), src: 'saved', by: '반장',
          title: String(body.title || '📌 저장한 배차표').slice(0, 80), body: '', sum: String(body.sum || '').slice(0, 160), ctx: ctx0 });
        if (!item0) return json({ ok: false, error: 'hist_write' }, 500);
        return json({ ok: true, item: item0 });
      }
      if (request.method !== 'GET') return json({ ok: false, error: 'method_not_allowed' }, 405);
      const iso = String(url.searchParams.get('date') || '');
      if (!/^\d{4}-\d{2}-\d{2}$/.test(iso)) return json({ ok: false, error: 'bad_date' }, 400);
      const h = await readHist(env, iso);
      const id = String(url.searchParams.get('id') || '');
      if (id) {
        let one = null;
        for (let i = 0; i < h.items.length; i++) if (h.items[i].id === id) { one = h.items[i]; break; }
        return json({ ok: true, date: iso, rev: h.rev, item: one });
      }
      return json({ ok: true, date: iso, rev: h.rev, items: h.items });
    }

    /* ---------- 웹 푸시(앱 알림) ---------- */
    if (p === '/api/push/key') {
      const v = await getVapid(env);
      return json({ ok: true, key: v.pub });
    }

    if (p === '/api/push/sub') {
      if (request.method !== 'POST') return json({ ok: false, error: 'method_not_allowed' }, 405);
      if (!env || !env.BOARD_KV) return json({ ok: false, error: 'no_storage' }, 503);
      const len = Number(request.headers.get('content-length') || 0);
      if (len > 8000) return json({ ok: false, error: 'too_large' }, 413);
      let body = null;
      try { body = await request.json(); } catch (e) { return json({ ok: false, error: 'bad_json' }, 400); }
      const rec = pushSubRec(body && body.sub, body && body.me, body && body.role);
      if (!rec) return json({ ok: false, error: 'bad_sub' }, 400);
      rec.at = new Date().toISOString();
      rec.ua = String((request.headers.get('user-agent') || '')).slice(0, 60);
      const list = await readSubs(env);
      const keep = list.filter(function (r) { return r.e !== rec.e; });
      keep.push(rec);
      const okw = await writeSubs(env, keep);
      if (!okw) return json({ ok: false, error: 'kv_write' }, 500);
      return json({ ok: true, count: keep.length, me: rec.me, role: rec.role });
    }

    if (p === '/api/push/unsub') {
      if (request.method !== 'POST') return json({ ok: false, error: 'method_not_allowed' }, 405);
      let body = null;
      try { body = await request.json(); } catch (e) { return json({ ok: false, error: 'bad_json' }, 400); }
      const ep = String((body && body.endpoint) || '').trim();
      if (!ep) return json({ ok: false, error: 'bad_endpoint' }, 400);
      const list = await readSubs(env);
      const keep = list.filter(function (r) { return r.e !== ep; });
      await writeSubs(env, keep);
      return json({ ok: true, count: keep.length, removed: list.length - keep.length });
    }

    if (p === '/api/push/stat') {
      const list = await readSubs(env);
      const mem = {};
      list.forEach(function (r) { if (r.me) mem[r.me] = 1; });
      let sent = {};
      try { if (env && env.BOARD_KV) { const raw = await env.BOARD_KV.get(PUSH_SENT_KEY); sent = raw ? JSON.parse(raw) : {}; } } catch (e) { sent = {}; }
      const keys = Object.keys(sent || {}).sort().slice(-6);
      const recent = {};
      keys.forEach(function (k) { recent[k] = sent[k]; });
      let probe = null;
      try { if (env && env.BOARD_KV) { const raw = await env.BOARD_KV.get('push_cron_probe'); probe = raw ? JSON.parse(raw) : null; } } catch (e) { probe = null; }
      return json({ ok: true, devices: list.length, members: Object.keys(mem).length, lead: list.filter(function (r) { return r.role === 'lead'; }).length, recent: recent, probe: probe });
    }

    if (p === '/api/push/send') {
      if (request.method !== 'POST') return json({ ok: false, error: 'method_not_allowed' }, 405);
      if (!(await leadAuthOk(request, env))) return json({ ok: false, error: 'pin' }, 403);
      if (!env || !env.BOARD_KV) return json({ ok: false, error: 'no_storage' }, 503);
      let body = null;
      try { body = await request.json(); } catch (e) { return json({ ok: false, error: 'bad_json' }, 400); }
      const title = String((body && body.title) || '').trim().slice(0, 60) || '\u{1F4CB} 배차표';
      const text = String((body && body.body) || '').trim().slice(0, 200) || '배차표가 바뀌었어요. 눌러서 확인하세요.';
      const target = (body && body.target === 'all') ? 'all' : 'auto';
      const iso = kstToday();
      const durl = /^\d{4}-\d{2}-\d{2}$/.test(String((body && body.date) || '')) ? String(body.date) : iso;
      /* 🗂️ 스냅샷 이력 — 클라이언트가 지금 보고 있는 시점의 ctx 를 보내면 hist:{date} 에 새 페이지로 쌓는다 */
      let snap = null, snapErr = null;
      if (body && body.snap && typeof body.snap === 'object') {
        const sp = histViewVal(body.snap.p);
        const ctx = cleanSnapCtx(body.snap.ctx);
        let ctxLen = 0;
        try { ctxLen = ctx ? JSON.stringify(ctx).length : 0; } catch (e) { ctxLen = HIST_CTX_MAX + 1; }
        if (!ctx) snapErr = 'no_ctx';
        else if (ctxLen > HIST_CTX_MAX) snapErr = 'ctx_too_large';
        else {
          snap = await histAdd(env, { at: new Date().toISOString(), date: durl, p: sp, src: 'manual', by: '반장', title: title, body: text, sum: String(body.snap.sum || '').slice(0, 160), ctx: ctx });
          if (!snap) snapErr = 'hist_write';
        }
      }
      const msg = pushManualMsg(title, text, snap ? ('/?d=' + durl + '&snap=' + snap.id) : ('/?d=' + durl));
      const t = await pushTargets(env, 'manual', durl, target);
      if (!t.list.length) return json({ ok: true, sent: 0, subs: 0, excluded: t.excluded, note: 'no_subscribers', snap: snap, snapError: snapErr });
      const r = await pushRound(env, t.list, msg);
      /* 🗓️ 반장 수동 알림 발송 완료 → 그 날 배차 확정. 연차달력에 확정 휴무·발송 확정(sent)을 바로 반영 */
      try { await leaveSyncRun(env, { src: 'manual' }); } catch (e) {}
      return json({ ok: true, title: title, body: text, target: target, url: msg.url, snap: snap, snapError: snapErr, subs: t.list.length, excluded: t.excluded, residents_excluded: t.res, sent: r.sent, failed: r.failed, removed: r.removed, errors: r.errors });
    }

    /* ---------- 푸시 자체 점검 — 규격 시험값(RFC 8291 §5)과 VAPID 서명을 확인한다 ---------- */
    if (p === '/api/push/selftest') {
      const pin = String(request.headers.get('x-board-pin') || url.searchParams.get('pin') || '');
      if (pin !== BOARD_PIN) return json({ ok: false, error: 'pin' }, 403);
      const out = { ok: true };
      const UA_PUB = 'BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4';
      const AS_PUB = 'BP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A8';
      const AS_PRIV = 'yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw';
      const EXPECT = 'DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A_yl95bQpu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN';
      try {
        const ap = b64uDec(AS_PUB);
        const body = await encryptPush(
          { endpoint: 'https://push.example.net/x', keys: { p256dh: UA_PUB, auth: 'BTBZMqHH6r4Tts7J_aSIgg' } },
          'When I grow up, I want to be a watermelon',
          { asPub: AS_PUB, salt: 'DGv6ra1nlYgDCS1FRnbzlw',
            asJwk: { kty: 'EC', crv: 'P-256', x: b64uEnc(ap.slice(1, 33)), y: b64uEnc(ap.slice(33, 65)), d: AS_PRIV, ext: true } });
        out.aes128gcm_rfc8291 = (b64uEnc(body) === EXPECT);
        out.body_len = body.length;
      } catch (e) { out.aes128gcm_rfc8291 = false; out.encrypt_err = String(e && e.message || e); }
      try {
        const auth = await vapidAuth(env, 'https://push.example.net/x');
        const m = /^vapid t=([^,]+), k=(.+)$/.exec(auth);
        const parts = m ? m[1].split('.') : [];
        const v = await getVapid(env);
        const pp = b64uDec(v.pub);
        const key = await crypto.subtle.importKey('jwk',
          { kty: 'EC', crv: 'P-256', x: b64uEnc(pp.slice(1, 33)), y: b64uEnc(pp.slice(33, 65)), ext: true },
          { name: 'ECDSA', namedCurve: 'P-256' }, false, ['verify']);
        const okSig = await crypto.subtle.verify({ name: 'ECDSA', hash: 'SHA-256' }, key, b64uDec(parts[2] || ''), utf8((parts[0] || '') + '.' + (parts[1] || '')));
        let pl = {};
        try { pl = JSON.parse(new TextDecoder().decode(b64uDec(parts[1] || ''))); } catch (e) { pl = {}; }
        out.vapid = { signature_ok: okSig, aud: pl.aud, sub: pl.sub, exp_in_h: Math.round((pl.exp - Date.now() / 1000) / 3600), key: v.pub.slice(0, 12) + '…' };
      } catch (e) { out.vapid = { signature_ok: false, err: String(e && e.message || e) }; }
      const subs = await readSubs(env);
      out.subscribers = subs.length;
      out.ok = (out.aes128gcm_rfc8291 === true) && (out.vapid && out.vapid.signature_ok === true);
      return json(out, out.ok ? 200 : 500);
    }

    /* ---------- 야간 갱수 판정 확인(점검용) ---------- */
    if (p === '/api/push/night') {
      const pin = String(request.headers.get('x-board-pin') || url.searchParams.get('pin') || '');
      if (pin !== BOARD_PIN) return json({ ok: false, error: 'pin' }, 403);
      const iso = /^\d{4}-\d{2}-\d{2}$/.test(String(url.searchParams.get('date') || '')) ? url.searchParams.get('date') : kstToday();
      const ict = await ictData(env);
      const ni = await nightInfoServer(env, iso);
      const si = await sunInfoServer(env, iso);
      const cover = ictNightCovers(iso, ict);
      const wins = ictSegWindows(iso);
      return json({
        ok: true, date: iso, shift: shiftOfS(iso), dow: dowOfS(iso),
        ict: ict ? { ok: true, base: ict.base, days: ict.days, n: ict.list.length } : { ok: false, err: ICT_ERR },
        cover: cover,
        seg1: cover ? ictVesselsIn(ict, wins[0]).map(function (v) { return v.name + ' ' + (v.qcQty || ''); }) : null,
        seg2: cover ? ictVesselsIn(ict, wins[1]).map(function (v) { return v.name + ' ' + (v.qcQty || ''); }) : null,
        night: ni,
        sun: si
      });
    }

    /* ---------- ICT 본선 변동 감시 즉시 점검(드라이런) ---------- */
    if (p === '/api/push/ict-check') {
      const pin = String(request.headers.get('x-board-pin') || url.searchParams.get('pin') || '');
      if (pin !== BOARD_PIN) return json({ ok: false, error: 'pin' }, 403);
      const dry = url.searchParams.get('dry') === '1';
      const sim = url.searchParams.get('sim') === '1';
      const send = url.searchParams.get('send') === '1';   /* 명시적 send=1 일 때만 푸시 — 기본은 ict_watch 기록만 */
      const iso = /^\d{4}-\d{2}-\d{2}$/.test(String(url.searchParams.get('date') || '')) ? url.searchParams.get('date') : undefined;
      let watch = null;
      try { if (env && env.BOARD_KV) { const rawW = await env.BOARD_KV.get(ICT_WATCH_KEY); if (rawW) { const jw = JSON.parse(rawW); watch = { at: jw.at || null, sigLen: String(jw.sig || '').length, count: jw.items ? Object.keys(jw.items).length : 0, last: jw.last || null }; } } } catch (e) { watch = null; }
      const out = await ictWatchRun(env, { dry: dry, sim: sim, iso: iso, src: 'endpoint', allowPush: send });
      out.watch = watch;
      return json(out, out.ok ? 200 : 500);
    }

    if (p === '/api/push/cron') {
      const slot = String(url.searchParams.get('slot') || '1400');
      const pin = String(request.headers.get('x-board-pin') || url.searchParams.get('pin') || '');
      if (pin !== BOARD_PIN) return json({ ok: false, error: 'pin' }, 403);
      if (slot !== '1400' && slot !== '1430' && slot !== '2200') return json({ ok: false, error: 'bad_slot' }, 400);
      const force = url.searchParams.get('force') === '1';
      const dry = url.searchParams.get('dry') === '1';
      const iso = /^\d{4}-\d{2}-\d{2}$/.test(String(url.searchParams.get('date') || '')) ? url.searchParams.get('date') : undefined;
      const out = await runSlot(env, slot, { force: force, dry: dry, iso: iso, src: 'endpoint' });
      return json(out, out.ok ? 200 : 500);
    }

    /* ---------- 13:50·21:50 사전 확인 — GET /api/dispatch-check?slot=14|22[&date=YYYY-MM-DD] ---------- */
    if (p === '/api/dispatch-check') {
      if (request.method !== 'GET') return json({ ok: false, error: 'method_not_allowed' }, 405);
      const slot = String(url.searchParams.get('slot') || '14');
      const iso = /^\d{4}-\d{2}-\d{2}$/.test(String(url.searchParams.get('date') || '')) ? url.searchParams.get('date') : undefined;
      const out = await dispatchCheck(env, slot, { iso: iso });
      return json(out, out.ok ? 200 : 500);
    }
    /* 사전 확인 크론 즉시 실행(점검용 · 반장 PIN) */
    if (p === '/api/dispatch-precheck') {
      const pin = String(request.headers.get('x-board-pin') || url.searchParams.get('pin') || '');
      if (pin !== BOARD_PIN) return json({ ok: false, error: 'pin' }, 403);
      const slot = String(url.searchParams.get('slot') || '14');
      const dry = url.searchParams.get('dry') === '1';
      const send = url.searchParams.get('send') === '1';   /* 명시적 send=1 일 때만 푸시 — 기본은 dispatch_check 기록만 */
      const iso = /^\d{4}-\d{2}-\d{2}$/.test(String(url.searchParams.get('date') || '')) ? url.searchParams.get('date') : undefined;
      const out = await dispatchPreCheck(env, slot, { dry: dry, iso: iso, src: 'endpoint', allowPush: send });
      return json(out, out.ok ? 200 : 500);
    }

    /* ---------- 반장 수동 편집본 ---------- */
    if (p === '/api/board') {
      const st = await readBoard(env);

      if (request.method === 'GET') {
        return json({ ok: true, rev: st.rev, stored: st.stored, board: st.board, yard: st.yard, host: st.host });
      }

      if (!(await leadAuthOk(request, env))) {
        return json({ ok: false, error: 'pin' }, 403);
      }
      if (!st.stored) return json({ ok: false, error: 'no_storage' }, 503);

      if (request.method === 'POST') {
        const len = Number(request.headers.get('content-length') || 0);
        if (len > 20000) return json({ ok: false, error: 'too_large' }, 413);
        let body = null;
        try { body = await request.json(); } catch (e) { return json({ ok: false, error: 'bad_json' }, 400); }
        const date = body && body.date;
        if (!/^\d{4}-\d{2}-\d{2}$/.test(String(date))) return json({ ok: false, error: 'bad_date' }, 400);
        /* 메모만 저장(t 없음 · memo 또는 sm 있음) — 기존 배차·지정은 그대로 두고 메모만 덮어쓴다 */
        const hasTkey0 = Object.prototype.hasOwnProperty.call(body, 't');
        const hasMemo0 = Object.prototype.hasOwnProperty.call(body, 'memo');
        const hasSm0 = Object.prototype.hasOwnProperty.call(body, 'sm');
        /* 메모만 저장 — 본문에 date·at·by·memo·sm 외에 배차·지정 키(t·g·e·e1·te·tc·lt·n2·t2·sx·x·o·s·v)가
         * 하나도 없을 때만. 갱수(g)·빠른 갱수 바·단독 칸(sx)만 바꾸는 저장(t 없음 + sm 포함)은
         * 아래 boardRec 경로로 가야 g·sx 가 실제로 저장된다(memoRecOf 는 메모 외에는 전부 옛 값 유지). */
        const memoOnly0 = !hasTkey0 && (hasMemo0 || hasSm0) && Object.keys(body).every(function (k) {
          return k === 'date' || k === 'at' || k === 'by' || k === 'memo' || k === 'sm';
        });
        if (memoOnly0) {
          const prev0 = (st.board || {})[date] || null;
          const mr0 = memoRecOf(prev0, body);
          const mv0 = mr0.memo;
          const msm0 = mr0.sm || {};
          if (!prev0 && !mv0 && !Object.keys(msm0).length) return json({ ok: true, rev: st.rev, date: date, memo: '', sm: {} });
          const boardM = Object.assign({}, st.board);
          if (recHasFields(mr0.rec)) boardM[date] = mr0.rec; else delete boardM[date];
          trimDates(boardM, BOARD_MAX_DATES);
          const revM = st.rev + 1;
          try { await writeBoard(env, revM, boardM, st.yard, st.host); }
          catch (e) { return json({ ok: false, error: 'kv_write' }, 500); }
          return json({ ok: true, rev: revM, date: date, memo: mv0, sm: msm0 });
        }
        const rec = boardRec(body);
        if (!rec) return json({ ok: false, error: 'bad_board' }, 400);
        /* 갱수(g)를 보내지 않은 배차 편집은 그 날 기존 갱수 지정을 이어받는다 */
        const hasGkey = Object.prototype.hasOwnProperty.call(body, 'g');
        if (!hasGkey && rec.g === undefined) {
          const prevG = boardGangVal((st.board || {})[date]);
          if (prevG !== null) rec.g = prevG;
        }
        const hasECkey = Object.prototype.hasOwnProperty.call(body, 'ec');
        if (!hasECkey && rec.ec === undefined) {
          const prevR = (st.board || {})[date] || {};
          if (typeof prevR.ec === 'number' || typeof prevR.ec === 'string') {
            const pn = Math.round(+prevR.ec);
            if (isFinite(pn) && pn >= 0 && pn <= 6) rec.ec = pn;
          }
        }
        const hasEkey = Object.prototype.hasOwnProperty.call(body, 'e');
        if (!hasEkey && rec.e === undefined) {
          const prevE = boardEndVal((st.board || {})[date]);
          if (prevE !== null) rec.e = prevE;
        }
        const hasE1key = Object.prototype.hasOwnProperty.call(body, 'e1');
        if (!hasE1key && rec.e1 === undefined) {
          const prevE1 = boardE1Val((st.board || {})[date]);
          if (prevE1 !== null) rec.e1 = prevE1;
        }
        const hasTEkey = Object.prototype.hasOwnProperty.call(body, 'te');
        if (!hasTEkey && rec.te === undefined) {
          const prevTE = boardTEVal((st.board || {})[date]);
          if (prevTE !== null) rec.te = prevTE;
        }
        const hasTCkey = Object.prototype.hasOwnProperty.call(body, 'tc');
        if (!hasTCkey && rec.tc === undefined) {
          const prevTC = boardTCVal((st.board || {})[date]);
          if (prevTC !== null) rec.tc = prevTC;
        }
        const hasLTkey = Object.prototype.hasOwnProperty.call(body, 'lt');
        if (!hasLTkey && rec.lt === undefined) {
          const prevLT = boardLTVal((st.board || {})[date]);
          if (prevLT !== null) rec.lt = prevLT;
        }
        const hasN2key = Object.prototype.hasOwnProperty.call(body, 'n2');
        if (!hasN2key && rec.n2 === undefined) {
          const prevN2 = boardN2Val((st.board || {})[date]);
          if (prevN2 !== null) rec.n2 = prevN2;
        }
        const hasT2key = Object.prototype.hasOwnProperty.call(body, 't2');
        if (!hasT2key && rec.t2 === undefined) {
          const prevT2 = boardT2Val((st.board || {})[date]);
          if (prevT2 !== null) rec.t2 = prevT2;
        }
        const hasSmKey = Object.prototype.hasOwnProperty.call(body, 'sm');
        if (!hasSmKey && rec.sm === undefined) {
          const prevSm = cleanSM(((st.board || {})[date] || {}).sm);
          if (Object.keys(prevSm).length) rec.sm = prevSm;
        }
        const hasSxKey = Object.prototype.hasOwnProperty.call(body, 'sx');
        if (!hasSxKey && rec.sx === undefined) {
          const prevSx = cleanSX(((st.board || {})[date] || {}).sx);
          if (prevSx.length) rec.sx = prevSx;
        }
        const prevRecB = (st.board || {})[date] || {};
        const hasSx2Key = Object.prototype.hasOwnProperty.call(body, 'sx2');
        if (!hasSx2Key && rec.sx2 === undefined && Object.prototype.hasOwnProperty.call(prevRecB, 'sx2') && Array.isArray(prevRecB.sx2)) {
          rec.sx2 = cleanSX(prevRecB.sx2);
        }
        const hasSeKey = Object.prototype.hasOwnProperty.call(body, 'se');
        if (!hasSeKey && rec.se === undefined) {
          const prevSe = cleanSE(prevRecB.se);
          if (prevSe.length) rec.se = prevSe;
        }
        const hasSe2Key = Object.prototype.hasOwnProperty.call(body, 'se2');
        if (!hasSe2Key && rec.se2 === undefined) {
          const prevSe2 = cleanSE(prevRecB.se2);
          if (prevSe2.length) rec.se2 = prevSe2;
        }

        const board = Object.assign({}, st.board);
        board[date] = rec;
        trimDates(board, BOARD_MAX_DATES);
        const rev = st.rev + 1;
        try { await writeBoard(env, rev, board, st.yard, st.host); }
        catch (e) { return json({ ok: false, error: 'kv_write' }, 500); }
        return json({ ok: true, rev: rev, date: date });
      }

      if (request.method === 'DELETE') {
        const date = url.searchParams.get('date') || '';
        if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) return json({ ok: false, error: 'bad_date' }, 400);
        const board = Object.assign({}, st.board);
        delete board[date];
        const rev = st.rev + 1;
        try { await writeBoard(env, rev, board, st.yard, st.host); }
        catch (e) { return json({ ok: false, error: 'kv_write' }, 500); }
        return json({ ok: true, rev: rev, date: date });
      }

      return json({ ok: false, error: 'method_not_allowed' }, 405);
    }

    /* ---------- 야드카 (날짜별 · 서버 공유) ---------- */
    if (p === '/api/yard') {
      const st = await readBoard(env);

      if (request.method === 'GET') {
        return json({ ok: true, rev: st.rev, stored: st.stored, yard: st.yard, host: st.host });
      }

      if (!(await leadAuthOk(request, env))) {
        return json({ ok: false, error: 'pin' }, 403);
      }
      if (!st.stored) return json({ ok: false, error: 'no_storage' }, 503);

      const date = (request.method === 'DELETE')
        ? (url.searchParams.get('date') || '')
        : null;

      if (request.method === 'POST') {
        const len = Number(request.headers.get('content-length') || 0);
        if (len > 20000) return json({ ok: false, error: 'too_large' }, 413);
        let body = null;
        try { body = await request.json(); } catch (e) { return json({ ok: false, error: 'bad_json' }, 400); }
        const d = body && body.date;
        if (!/^\d{4}-\d{2}-\d{2}$/.test(String(d))) return json({ ok: false, error: 'bad_date' }, 400);
        const rec = yardRec(body);
        if (!rec) return json({ ok: false, error: 'bad_yard' }, 400);
        const yard = Object.assign({}, st.yard);
        yard[d] = rec;
        trimDates(yard, BOARD_MAX_DATES);
        const rev = st.rev + 1;
        try { await writeBoard(env, rev, st.board, yard, st.host); }
        catch (e) { return json({ ok: false, error: 'kv_write' }, 500); }
        return json({ ok: true, rev: rev, date: d });
      }

      if (request.method === 'DELETE') {
        if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) return json({ ok: false, error: 'bad_date' }, 400);
        const yard = Object.assign({}, st.yard);
        delete yard[date];
        const rev = st.rev + 1;
        try { await writeBoard(env, rev, st.board, yard, st.host); }
        catch (e) { return json({ ok: false, error: 'kv_write' }, 500); }
        return json({ ok: true, rev: rev, date: date });
      }

      return json({ ok: false, error: 'method_not_allowed' }, 405);
    }

    /* ---------- 장비 호기 (날짜별 · 전반 줄 · 21시 퇴근 줄 · 후반 줄) ---------- */
    if (p === '/api/host') {
      const st = await readBoard(env);

      if (request.method === 'GET') {
        return json({ ok: true, rev: st.rev, stored: st.stored, host: st.host });
      }

      if (!(await leadAuthOk(request, env))) {
        return json({ ok: false, error: 'pin' }, 403);
      }
      if (!st.stored) return json({ ok: false, error: 'no_storage' }, 503);

      if (request.method === 'POST') {
        const len = Number(request.headers.get('content-length') || 0);
        if (len > 20000) return json({ ok: false, error: 'too_large' }, 413);
        let body = null;
        try { body = await request.json(); } catch (e) { return json({ ok: false, error: 'bad_json' }, 400); }
        const d = body && body.date;
        if (!/^\d{4}-\d{2}-\d{2}$/.test(String(d))) return json({ ok: false, error: 'bad_date' }, 400);
        const rec = hostRec(body);
        if (!rec) return json({ ok: false, error: 'bad_host' }, 400);
        const host = Object.assign({}, st.host);
        if (Object.keys(rec.h).length) host[d] = rec;
        else delete host[d];
        trimDates(host, BOARD_MAX_DATES);
        const rev = st.rev + 1;
        try { await writeBoard(env, rev, st.board, st.yard, host); }
        catch (e) { return json({ ok: false, error: 'kv_write' }, 500); }
        return json({ ok: true, rev: rev, date: d });
      }

      if (request.method === 'DELETE') {
        const date = url.searchParams.get('date') || '';
        if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) return json({ ok: false, error: 'bad_date' }, 400);
        const host = Object.assign({}, st.host);
        delete host[date];
        const rev = st.rev + 1;
        try { await writeBoard(env, rev, st.board, st.yard, host); }
        catch (e) { return json({ ok: false, error: 'kv_write' }, 500); }
        return json({ ok: true, rev: rev, date: date });
      }

      return json({ ok: false, error: 'method_not_allowed' }, 405);
    }

    /* ---------- 🔢 순번 수정 (상시 · 토요일 3번 자리 · 21시 퇴근 시작 번호) ---------- */
    if (p === '/api/seq') {
      const st = await readSeq(env);

      if (request.method === 'GET') {
        return json({ ok: true, rev: st.rev, at: st.at, anchors: st.a });
      }

      if (!(await leadAuthOk(request, env))) {
        return json({ ok: false, error: 'pin' }, 403);
      }
      if (!st.stored) return json({ ok: false, error: 'no_storage' }, 503);

      if (request.method === 'POST') {
        const len = Number(request.headers.get('content-length') || 0);
        if (len > 4000) return json({ ok: false, error: 'too_large' }, 413);
        let body = null;
        try { body = await request.json(); } catch (e) { return json({ ok: false, error: 'bad_json' }, 400); }
        const kind = String((body && body.kind) || '');
        if (!Object.prototype.hasOwnProperty.call(SEQ_KINDS, kind)) return json({ ok: false, error: 'bad_kind' }, 400);
        const date = (body && body.date);
        if (!/^\d{4}-\d{2}-\d{2}$/.test(String(date))) return json({ ok: false, error: 'bad_date' }, 400);
        const raw = (body && body.no);
        const a = seqRec(st.a);
        if (raw === null || raw === undefined || raw === '') {
          delete a[kind][date];                       /* 그 날 지정 해제 → 자동 계산 */
        } else {
          const n = Math.round(+raw);
          if (!(isFinite(n) && n >= 1 && n <= SEQ_KINDS[kind])) return json({ ok: false, error: 'bad_no' }, 400);
          a[kind][date] = n;
          trimDates(a[kind], SEQ_MAX_DATES);
        }
        const rev = st.rev + 1;
        try { await writeSeq(env, rev, a); }
        catch (e) { return json({ ok: false, error: 'kv_write' }, 500); }
        return json({ ok: true, rev: rev, kind: kind, date: date, anchors: a });
      }

      if (request.method === 'DELETE') {
        const a = seqRec(st.a);
        const all = url.searchParams.get('all') === '1';
        if (all) {
          a.auto = {}; a.sat = {}; a.night = {};
        } else {
          const kind = String(url.searchParams.get('kind') || '');
          if (!Object.prototype.hasOwnProperty.call(SEQ_KINDS, kind)) return json({ ok: false, error: 'bad_kind' }, 400);
          const date = url.searchParams.get('date') || '';
          if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) return json({ ok: false, error: 'bad_date' }, 400);
          delete a[kind][date];
        }
        const rev = st.rev + 1;
        try { await writeSeq(env, rev, a); }
        catch (e) { return json({ ok: false, error: 'kv_write' }, 500); }
        return json({ ok: true, rev: rev, anchors: a });
      }

      return json({ ok: false, error: 'method_not_allowed' }, 405);
    }

    return new Response('Not found', { status: 404, headers: { 'content-type': 'text/plain; charset=utf-8' } });
  }
};
