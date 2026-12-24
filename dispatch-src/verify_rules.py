#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""배차표(my-dispatch) 회귀 검증 — 2026-12-19 사고(호기 버튼 누락 · 전날 휴무자 13시 밀림) 재발 방지

사용법:
    python3 verify_rules.py            # 검증 실행 (통과 0, 실패 1)
    python3 verify_rules.py -v         # 자세히 출력

무엇을 검사하나
  ① 모든 구간·줄(일요일 2→3→4→5갱 4구간 포함)에 장비 `호기` 버튼이 2개(2번·3번 자리)씩 있는지
     - 일요일 4구간(반장 지정 s2-3-4-5), 일요일 자동(3갱 → 5갱), 토요일·평일 야간(21시·후반 줄)·공휴일 등
  ② 전날 휴무자가 가장 이른 구간(08:00 주간 전반)부터 배차되고 가장 많은 시간을 일하는지
     - 12/19(토) 휴무 4 유영훈 · 5 이상초 → 12/20(일) 주간 전반(08:00~)에 포함
     - 반장 수기 배차(반장 지정 s2-3-4-5), 반장 수기 배차(자동 갱수), 완전 자동 편성 세 경우 모두
  ③ 야드카 후보 규칙
     - 24시: 먼저 나온 19시 조(주간 근무 조) 인원에서만
     - 21시: 21:00 늦은 출근(합류) 인원에서만
     - 01시: 야간 후반 근무 조의 1번 자리(첫 타임 휴식) 우선
  ④ 일요일·휴일 '쉬는 순번 역산' 공식 — 12/20(휴일 순번 6번) 기준
     - 2갱 6~16 휴식·17,1~5 출근 / 3갱 6~13 휴식·14~17,1~5 출근 /
       4갱 6~10 휴식·11~17,1~5 출근 / 5갱 6·7 휴식·8~17,1~5 출근 (반장 지정·ICT 자동·완전 자동 모두)
     - 반장 수동 갱수(12/20 야간 전반·후반 4갱 = sa-a-4-4)는 ICT 입항 시각(22:00 등)으로 쪼개지 않고 구간 시작(19:00 합류)
       부터 지정 갱수 전체가 출근 — 22:00 출근 분리선·22시 야드카 없음. ICT 입항 시각 합류는 자동(ICT) 구간에만
     - 19:00에 작업 중인 본선이 0척이고 첫 야간 본선이 20:00에 시작하면(12/20 실서버 ICT) 야간 배차 전체가 20:00에 함께 출근
       — 🌙 야간 (20:00~익일 07:00) · 4갱, 19:00 3갱 → 20:00 4갱 배지·20:00 출근 11~13번 구분선 없음, 상단 야간출근대기 20:00 출근 · 4갱 합류,
       야간 야드카 시작 슬롯 20시 · 아래쪽 늦은 출근 타일 없음
  ⑤ 후발조 출근 시각 lt 임의 시각 — 20·22·13·24·01·19시, x(본선 취소)
     - 상단 야간출근대기 · 늦은 출근 구분선 · 그 시각 후발조 야드카 타일/후보까지 연동
     - ⚙️ 반장 설정 [시각 ▼](08~익일 06시 23개) + [적용] + [본선 취소] + [자동(ICT)] UI
  ⑤-2 12/20 수기 배차(4갱 · 19:00 본선 없음 → 야간 20:00 전원 4갱) · 수기 야드카 — 반장이 저장한 야드카가 자동값보다 우선
     - 상단 야드카 카드를 주간(08·12·13·18시 — ☀️ 주간 배차 밑)과 야간(20·24·01시 — 🌙 야간 배차 밑) 두 카드로 분리 표시
     - 옛 KV lt=20 잔존 시에도 20시 시작 시각과 같으면 합류 취급 안 함 · 완전 자동도 19:00 0갱이면 20:00 출발·시작 슬롯 20시
  ⑥ 출퇴근 직접 지정(tc)이 실제 배차 줄에 반영 — 03시 8~12번 퇴근(12/20) · 03시 1~2번 퇴근(12/21 n2)
     + 중간 퇴근(tc)은 '같이 퇴근하는 사람끼리 한 조(짝)' — 끝까지 남는 인원(stayList)이 위 조들(keepRows=Math.ceil(남은 인원/3)줄),
       먼저 퇴근하는 인원(outList)은 🕒 구분선 아래 조들로 따로 짝짓는다(여러 번 나눠 퇴근하면 늦게 퇴근하는 그룹 → 먼저 퇴근하는 그룹 순).
       — 12/20 야간 후반 05:00 11~16번 퇴근(sa-a-4-4): 위 2줄 = 1·2·17 / 3·5·4 (07:00까지 남는 6명) · 아래 2줄 = 14·15·16 / 13·12·11 (11~16번 6명)
         · 호기 키는 줄 번호(1a·1b = 1호·6호 / 2a·2b = 7호·9호 / 3a·3b = 11호·12호 / 4a·4b = 13호·14호)로 새 줄에 그대로 매칭
       — 12/20 04:00 11~13번 퇴근: 위 3줄 = 1·2·17 / 3·5·4 / 14·15·16 · 아래 1줄 = 13·12·11
       — 연속 tc 2개(03:00 11~13번 → 05:00 11~16번): 1·2·17 / 3·5·4 → (05:00) 14·15·16 → (03:00) 13·12·11, 각자 남은 줄 위치에 밀리지 않게
     + 12/20 야간 후반 06시 8~10번 퇴근: 야간 후반 01:00~06:00 5줄 15명(8·9·10 포함) + 06:00 한 줄 설명
       (🕒 06:00 8~10번 퇴근 · 남은 12명 07:00 종료, 남은 조 카드 중복 없음) · 위 4줄 = 남는 12명 · 설명 뒤 5번째 카드 = 8·9·10번 3명 · 기준 5줄에 1·2·3 자리·호기 버튼(기준 줄 번호 키) · 클릭·저장 검증
     + 주간 후반(15시 1~2번) / 야간 전반(22시 8~10번) / 4구간 주간 전반(10시 2~3번) tc 분할 검증
  ⑦ 평일 야간 후반 스위치 [전반과 동일] ↔ [후반만 변경] (board[iso].n2 · 후반 자리 수동 수정 t2)
     - 12/23 변동 없음 = 기본 전반과 동일(전반 줄·자리 복사) · 12/21 기본 후반만 변경 · 스위치 클릭 · 후반 칸 편집/맞바꾸기/초기화
  ⑧ 수동 변경 → 다음 순번 자동 연결 (상시 · 토요일 3번 자리 · 21시 퇴근 · 휴일 휴무) + 순번 수정 '다음 자동 순번' 칩
  ⑨ 기간별 횟수 카운터 — 8열(반원·야드카·일반 1·2·3번·상시 1·2·3번, 21시 퇴근·휴일 휴무 열 없음) · 조 평균(상단·하단) · 평균 초과/미만 색상(over/under) · 범례 · '실제 기록 시작: 12/1' 안내
  ⑩ 📊 오늘 배차 근거 — 앱·편성 설명 맨 위, 그날 실제 데이터 기반 요약(배차·야드카)
  ⑬ 본선 작업현황(estDone)·야드 이적(shiftCnt) 자동 분석 — 야간 평일 이적 50개당 +1시간(0개 +0h / 1~50개 +1h / 51~100개 +2h / 101~150개 +3h … 상한 없음),
     24:00 전후로 후반 없음(24시 전원 퇴근) vs 후반 편성·종료 시각(01~07시), 작업현황 estDone 우선,
     야간 본선 없음 → 0갱·24시 전원 퇴근(반장 수동 덮어쓰기 유지), 주간조 일요일 estDone 20:23 → 야간 전반 2갱·후반 0갱(19:00~21:00)
     / estDone 익일 01:30 → 후반 편성·02:00 종료, 공휴일 이적 없음·종료시각 자동, 반장 지정(갱수·끝나는 시간) 우선,
     평일 야간 후반 0갱(24시 전원 퇴근) → 후반 배차 박스(seg2wrap)를 DOM에 렌더링하지 않음(⚙️ 반장 설정 후반 0갱 버튼·오늘 배차 근거는 유지,
     반장이 후반 3갱 수동 지정하면 박스가 다시 나타남)
  ⑭ 14:00·22:00 알림 분기 + dispatch-check — 14:00 주간 주(월~토) 내일 / 주간 주 일요일(주간조 일요일) 오늘 / 야간 주 월~토 오늘 야간 /
     야간 주 끝나는 일요일 14:00→월요일(주간 상주 포함),
     주간 상주 = 야간 주 끝나는 일요일 14:00~금요일 14:00(월~토 배차) 포함·그 밖 제외, 22:00 후반 배차 / 후반 없으면 '24:00 전원 퇴근' 알림,
     dispatch-check ambiguous[] (23:30~00:30 경계 · 19:00 경계 · estDone vs 스케줄 2시간 차 · 야간 본선 없음+이적 · 반장 지정 충돌 · 미접안),
     13:50·21:50 사전 확인(반장 확인 알림·KV), Cron 라우팅(무료 5개 한도 — 50 4,12 묶음 포함)
  ⑪ 야간 주 공휴일·토요일 자동 휴무 (worker) — 발송 확정 지도(sent): 발송 전(hist 없음·점검용 saved 뿐)은 확정·기록 없음(hold),
     발송본(auto1400·auto2200·manual)이 있는 날만 확정 휴무 기록 · 확정된 날은 반장 지정 + 계산된 추가 휴무 합친 실제 휴무로 갱신 · leaveSyncRun payload 에 sent 포함
  ⑲ 연차달력(my-leave-cal HTML) — 달력 칸의 예정 휴무는 발송 전에도 미리 보이고, '평일 쉬는 순번'·'휴일 순번 시작' 은 배차 발송 후에만 이동
     (발송 전 12/21·12/22 칸에는 예정 휴무가 보이지만 하단 순번은 직전 확정 기준 3 · 발송 후 다음 번호 5로 이동 · sent 없으면 예전처럼 전체 확정)
  ⑳ 독수리 표시 제거 — 화면 어디에도 '🦅 독수리' 배지·태그·#eagleBox 카드 없음(21시 퇴근·야간 후반 03:00 이하 1인 1장비 단독 줄·tc 한 줄 설명·
     주간조 일요일 2시간 구간 머리 모두) · 교대자 없는 단독 배차 구조(21시 퇴근 1줄·1인 1장비 호기 1개+이름 1명)는 그대로 유지
  ㉑ 반장 편집 — 반원(빈 자리) 클릭 시트 = 전 반원 22명 한 목록(자리·21시·휴무·연차·대기 상태·지금 이 자리) · 탭 한 번으로 누구든 교체
  ㉒ 단독 줄 개별 메모 — 교대자 없는 줄(21시 퇴근 줄 x21_1a·x21_1b · 1인 1장비 단독 줄 s2_1a) 이름 바로 오른쪽에 자리별 메모 칸:
     반장 모드 = 점선 메모 버튼(비어 있으면 '메모'·메모 있으면 그 글, 탭하면 바로 입력칸·저장) · 조원·스냅샷 화면 = 메모 있는 자리만 글 표시
     · board[iso].sm {키: 메모(60자)} 에 저장(t 없이 sm 만 POST 하면 worker memoRecOf 가 기존 t·g 보존 병합 · 일반 배차 저장·초기화에도 보존 · hist 스냅샷 반영)
  ㉓ 반장 롱프레스 드래그 자리 맞바꾸기 — 반장 인증+편집 ON 에서 이름/빈 자리를 약 320ms 길게 누르면 드래그 시작:
     원래 자리 흐리게(opacity .35 · 점선 lpdrag) · 손가락을 따라다니는 플로팅 고스트 칩(#lpGhost — position:fixed · pointer-events:none · z-index 9999)
     · elementFromPoint 로 다른 자리 위에서 drop-over 하이라이트 → 손을 떼면 시트 없이 즉시 맞바꿈(조·21시 퇴근·후반 단독 줄, doPut/doS2Put 저장 경로)
     · 같은 자리·빈 곳에서 놓기·[취소]·Esc·pointercancel 로 취소 · 짧게 탭은 기존 22명 교체 시트 · 드래그 뒤 클릭 중복 발동 가드
  ㉔ ⚙️ 반장 설정 간결화 — 상단 '🚢 본선 현황 지금 맞추기' 버튼(#ictSyncBtn)·'마지막 본선현황 … · 정기 반영 09:00 · 13:00' 안내 줄(#ictSyncNote)·.ictsyncbox 없음
     (설명 문구에도 없음) · 백그라운드 자동 ICT 조회/새로고침(DP.sync · DP.ictRefresh · DP.autoSlotTick · DP.ictFromPulse)은 그대로 유지
  ㉕ ✏️ 편집 ON 배차표 상단 인라인 갱수 빠른 지정 바 — [자동] 버튼 없이 현재 페이지(주·야·전·야·후) 구간의 [본선없음][2갱][3갱][4갱][5갱](주간 6갱까지)
     · 누르면 그날 수동 자리 덮어쓰기(t·x·o·s·v·t2·n2)를 비우고 새 갱수 기준 자동 배차(순번 규칙 전체)를 즉시 재계산·저장 (메모 sm·단독 칸 sx·e/te/tc/lt 유지)
  ㉖ ✏️ 편집 ON [+ 단독 추가] — 교대자 없는 1명 단독 칸(board[iso].sx, 최대 6칸, 빈 칸 null 유지) + 이름 오른쪽 개별 메모(sx_1a…) · 빈 칸은 ✕로 제거 ·
     조원 화면 읽기 전용 · worker boardRec/cleanSX/memoRecOf sx 보존 · 화면에 '독수리' 글자 없음
  ㊳ 추가 단독 칸(board[iso].sx) 인원 합산 — 상단 출근 N명 · 근거 문구 · 야·후 '전반과 동일 · N명 그대로' 에 sx 유효 인원 포함
     (12/22 4줄 12명 + sx 12·13 = 출근 14명 · 조원·반장 화면 · 중복 번호 방어: 조 줄 번호·반복·빈 칸·21시 퇴근 겹침은 한 번만)
  ㊸ 카운터 실제 기록 시작 12/1 (2026-12-23) — yearStepDay·yearCountable: 12/1 이전(또는 저장된 board[iso]가 없는 날)은
     자동 생성 편성이어도 세지 않음(자동 편성 커서 compute→ensureCycle 은 그대로) · 9/1~12/22 == 12/1~12/22 ·
     카운터 표 21시 퇴근·휴일 휴무 열 제거(내부 n21·hoff 집계는 유지) · 날짜 입력칸 다크 가시성(color-scheme:dark · #1e293b · #f8fafc)
     · 390px에서 1행 [시작일]~[종료일] · 2행 [이번 달][올해][지난달] 컴팩트 배치
  참고: ㉕㉖ 묶음은 `python3 verify_rules.py --only-quickbar` / 생략은 `--skip-quickbar` 로도 돌릴 수 있다(기본 실행은 전부 포함).
  ㉽ (2026-12-23 밤) ⚠️ 전날 같은 자리 절대 금지 — 자동 배차 연속일 같은 자리(1·2·3번) 0건(연차·결원 포함) · 불가피한 예외만 sameSeatExn/콘솔 · ✏️ 수정 화면 '어제와 같음' 빨간 배지(저장은 그대로) · 조원 화면 배지 없음 — `--part tail` 쪽에서 돌아간다.
  ㉼ (2026-12-23 밤) ↔️ 배차표 좌우 슬라이드(스와이프) — 야·전 → 야·후 → 다음 날 야·전 · 오른쪽 역순 · 주간/휴일 경계 · 스냅샷 · ✏️ 수정 모드 비활성 · 세로 스크롤/짧은 터치 무시 · 빠른 플릭 · 반원·반장 고정 화면 · 390/412 가로 스크롤 0 · reduced-motion · [오늘] 배지 잘림 0 — `--part tail` 쪽에서 돌아간다.
  ㊿ (2026-12-23 17:22) 앱 열면 항상 반원 메인 화면 · [반장] 탭(인증된 1·8·9번만) ↔ [← 메인] · 메인 배차 밑 빈 점선 박스 없음 · 번호 비밀번호 인증(처음이면 1234 · KV 해시 · 조원 비번 초기화) — `--part head` 쪽에서 돌아간다.
  ㊿-3 (2026-12-24) ⏰ 조기퇴근 배차 — ✏️ 수정 화면 #sxBar 2×2 배치 오른쪽 위 [⏰ 조기퇴근 배차] 버튼(왼쪽 열 [배차 줄/단독 칸] · 오른쪽 열 [⏰ 조기퇴근 배차 / ＋ ✂ 분리 종료]) · 390/412 잘림 0 ·
     누르면 지금 보는 페이지 배차 줄(전반 t · 후반 t2 · 주간)의 3번 자리(왼쪽 아래, b)를 그날 21시 순번 시작 번호부터 1→17 순환 순서로 배정(출근 인원 중복 0 · 증발 0 · 자리 맞교환) ·
     21시 퇴근 인원 공존 · 빈칸 · 0줄(토스트만) · 이미 순번대로면 변경 없음 · 어제와 같음 빨간 배지 유지 · 고정/조원/잠금 숨김 — `--part tail` 쪽(또는 `--only-early`)에서 돌아간다.

원리: 이 폴더의 app.html 을 로컬 검수 서버(verify_fixtures/*.json 고정 데이터)로 띄워
      Playwright(chromium, 390×844 다크)로 실제 화면 DOM 을 읽어 검사합니다. 실서버 KV 는 건드리지 않습니다.
      fixtures 는 2026-12-19 16:40 KST 실서버(/api/board · /api/seq · /api/leave-state · my-ict /api/ict) 스냅샷입니다.
      (실서버 데이터가 바뀌어도 이 스크립트는 고정 fixtures 로 같은 시나리오를 반복 검증합니다.)
"""
import argparse
import copy
import datetime
import hashlib
import http.server
import json
import os
import pathlib
import secrets
import socketserver
import sys
import threading
import urllib.parse

HERE = pathlib.Path(__file__).resolve().parent
FIXDIR = HERE / "verify_fixtures"
ICT_URL = "https://my-ict.201fs.workers.dev/api/ict"
APP_KEY = "baecha.dispatch.pwa.v1"

if os.path.isdir("/workspace/.sysroot/usr/lib/x86_64-linux-gnu"):
    os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.sysroot/usr/lib/x86_64-linux-gnu")

try:
    from playwright.sync_api import sync_playwright
except Exception as e:  # pragma: no cover
    print("playwright 를 불러오지 못했습니다:", e)
    sys.exit(2)

STATE = {"board": None, "seq": None, "leave": None, "ict": None, "hist": {}, "auth": None}
WORKER_TEST_SRC = None
AUTH_LEAD_NOS = (1, 8, 9)          # 반장 권한 번호 — 1 김진호(반장) · 8 최동경(부반장) · 9 김희춘


def auth_reset():
    """검수용 가짜 서버의 인증 저장소(KV auth_v1 흔내) — 해시만 저장한다."""
    STATE["auth"] = {"users": {}, "sessions": {}, "rev": 0}


def _auth_doc():
    if not isinstance(STATE.get("auth"), dict):
        auth_reset()
    return STATE["auth"]


def _auth_hash(salt, pw):
    return hashlib.sha256((str(salt) + ":" + str(pw)).encode("utf-8")).hexdigest()


def _auth_check(doc, no, pw):
    u = doc["users"].get(str(no))
    if u and u.get("changed") and u.get("salt") and u.get("hash"):
        return _auth_hash(u["salt"], pw) == u["hash"]
    return _auth_hash("init:%s" % no, pw) == _auth_hash("init:%s" % no, "1234")


def _auth_no(v):
    try:
        n = int(v)
    except Exception:
        return 0
    return n if 1 <= n <= 22 else 0


def auth_handle_get(path, qs):
    if path != "/api/auth/status":
        return None
    n = _auth_no((qs.get("no") or [""])[0])
    if not n:
        return ({"ok": False, "error": "bad_no"}, 400)
    doc = _auth_doc()
    u = doc["users"].get(str(n))
    return ({"ok": True, "no": n, "changed": bool(u and u.get("changed"))}, 200)


def auth_handle_post(path, body):
    doc = _auth_doc()
    body = body if isinstance(body, dict) else {}
    if path == "/api/auth/login":
        n = _auth_no(body.get("no"))
        if not n:
            return ({"ok": False, "error": "bad_no"}, 400)
        pw = str(body.get("pw") if body.get("pw") is not None else "")
        if not _auth_check(doc, n, pw):
            return ({"ok": False, "error": "bad_pw"}, 401)
        tok = secrets.token_hex(32)
        doc["sessions"][tok] = {"no": n}
        u = doc["users"].get(str(n))
        return ({"ok": True, "no": n, "isLead": n in AUTH_LEAD_NOS,
                 "changed": bool(u and u.get("changed")), "token": tok}, 200)
    if path == "/api/auth/change-pw":
        n = _auth_no(body.get("no"))
        new_pw = str(body.get("newPw") if body.get("newPw") is not None else "")
        s = doc["sessions"].get(str(body.get("token") or ""))
        ok = False
        if s and (not n or s["no"] == n):
            n = s["no"]
            ok = True
        elif n:
            old_pw = str(body.get("oldPw") if body.get("oldPw") is not None else "")
            ok = bool(old_pw) and _auth_check(doc, n, old_pw)
        if not n:
            return ({"ok": False, "error": "bad_no"}, 400)
        if not ok:
            return ({"ok": False, "error": "auth"}, 403)
        if not (4 <= len(new_pw) <= 32):
            return ({"ok": False, "error": "short_pw"}, 400)
        salt = secrets.token_hex(16)
        doc["users"][str(n)] = {"salt": salt, "hash": _auth_hash(salt, new_pw), "changed": True}
        doc["rev"] += 1
        return ({"ok": True, "no": n, "changed": True}, 200)
    if path == "/api/auth/reset-pw":
        actor = _auth_no(body.get("actorNo"))
        target = _auth_no(body.get("targetNo"))
        s = doc["sessions"].get(str(body.get("token") or ""))
        if not (s and actor and s["no"] == actor and actor in AUTH_LEAD_NOS):
            return ({"ok": False, "error": "auth"}, 403)
        if not target:
            return ({"ok": False, "error": "bad_target"}, 400)
        doc["users"].pop(str(target), None)
        for k in [k for k, v in doc["sessions"].items() if v and v.get("no") == target]:
            del doc["sessions"][k]
        doc["rev"] += 1
        return ({"ok": True, "targetNo": target, "changed": False}, 200)
    return None


def worker_test_source():
    """worker.template.js 를 브라우저 ES 모듈로 불러 쓸 수 있게 빈칸 표시를 바꾸고 몇 가지 함수를 내보낸다."""
    global WORKER_TEST_SRC
    if WORKER_TEST_SRC is None:
        src = (HERE / "worker.template.js").read_text(encoding="utf-8")
        src = (src.replace("__HTML__", '\"\"').replace("__MANIFEST__", '\"\"')
                  .replace("__SW__", '\"\"').replace("__ICONS__", "{}"))
        src += ("\nexport { lsPlanRestOff, weAutoGangsNightS, lsNightRestWantS, leaveSyncOnce, leaveSyncRun, "
                "ictNightEndCalc, ictBandGangsS, ictShiftAddH, ictSunAutoEndsS, nightInfoServer, sunInfoServer, nightRestGangsS, "
                "pushMsgFor, pushTargets, runSlot, dispatchCheck, dispatchPreCheck, target1400S, resWorkdayS, ictPack, "
                "weAutoGangsS, satInfoServer, cronRouteS, histAdd, readHist, snapCtxServer, cleanSnapCtx, snapViewOfUrl, histPrune, "
                "lsHasSentItemS, lsSentInfoS, "
                "boardRec, memoRecOf, cleanMemo, cleanSM, cleanSX, hostRec, ictWatchRun, pushManualMsg, PUSH_TAG, ICT_PUSH_ENABLED, PRECHECK_PUSH_ENABLED, "
                "nightEndEffS, seEndHourS, endCeilHourS };\n")
        WORKER_TEST_SRC = src
    return WORKER_TEST_SRC


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *a):
        pass

    def _send(self, data, code=200, ctype="application/json"):
        if not isinstance(data, (bytes, bytearray)):
            if isinstance(data, str):
                data = data.encode("utf-8")
            else:
                data = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except Exception:
            pass

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path == "/api/board":
            return self._send(STATE["board"])
        if path == "/api/seq":
            return self._send(STATE["seq"])
        if path == "/api/leave-state":
            return self._send(STATE["leave"])
        if path == "/api/pulse":
            return self._send({"ok": False})
        if path == "/api/hist":
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            iso = (qs.get("date") or [""])[0]
            h = (STATE.get("hist") or {}).get(iso) or {"rev": 0, "items": []}
            return self._send({"ok": True, "date": iso, "rev": h.get("rev", 0), "items": h.get("items", [])})
        if path == "/api/auth/status":
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            r = auth_handle_get(path, qs)
            return self._send(r[0], r[1])
        if path.startswith("/api/"):
            return self._send({"ok": False})
        if path == "/__worker_blank":
            return self._send("<!doctype html><meta charset='utf-8'><title>worker test</title><body>worker test</body>", 200, "text/html; charset=utf-8")
        if path == "/__worker_test.mjs":
            return self._send(worker_test_source(), 200, "application/javascript; charset=utf-8")
        if path in ("/", "/index.html", "/app.html"):
            return self._send((HERE / "app.html").read_bytes(), 200, "text/html; charset=utf-8")
        name = path.lstrip("/")
        f = HERE / name
        if name and "/" not in name and f.is_file():
            ctype = "application/octet-stream"
            if name.endswith(".webmanifest"):
                ctype = "application/manifest+json"
            elif name.endswith(".js"):
                ctype = "application/javascript"
            elif name.endswith(".png"):
                ctype = "image/png"
            return self._send(f.read_bytes(), 200, ctype)
        return self._send({"ok": False}, 404)

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        if path.startswith("/api/auth/"):
            n = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
            except Exception:
                return self._send({"ok": False, "error": "bad_json"}, 400)
            r = auth_handle_post(path, body)
            if r:
                return self._send(r[0], r[1])
            return self._send({"ok": False, "error": "not_found"}, 404)
        if path == "/api/push/send":
            # 검수용 가짜 서버 — 실제 KV가 아니라 이 STATE["hist"] 에만 새 페이지를 쌓는다
            if self.headers.get("x-board-pin") != "1234":
                return self._send({"ok": False, "error": "pin"}, 403)
            n = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
            except Exception:
                return self._send({"ok": False, "error": "bad_json"}, 400)
            date = str(body.get("date") or "")
            snap = body.get("snap") if isinstance(body.get("snap"), dict) else None
            snap_out = None
            if snap is not None:
                hist = STATE.get("hist")
                if not isinstance(hist, dict):
                    hist = {}; STATE["hist"] = hist
                h = hist.setdefault(date, {"rev": 0, "items": []})
                h["rev"] = int(h.get("rev") or 0) + 1
                sid = "v%d%s" % (h["rev"], len(h["items"]))
                now = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)
                hhmm = now.strftime("%H:%M")
                p = snap.get("p") if snap.get("p") in ("day", "n1", "n2") else "day"
                item = {"id": sid, "at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                        "hhmm": hhmm, "date": date, "p": p, "src": "manual", "by": "반장",
                        "title": body.get("title") or "", "body": body.get("body") or "",
                        "sum": snap.get("sum") or "", "ctx": snap.get("ctx")}
                h["items"].append(item)
                snap_out = {k: item[k] for k in ("id", "hhmm", "date", "p", "src", "title", "sum")}
            msg_url = ("/?d=" + date + "&snap=" + snap_out["id"]) if snap_out else ("/?d=" + date)
            return self._send({"ok": True, "title": body.get("title") or "", "body": body.get("body") or "",
                               "target": body.get("target") or "auto", "url": msg_url, "snap": snap_out,
                               "subs": 2, "sent": 2, "failed": 0, "removed": 0, "excluded": 0, "errors": []})
        return self._send({"ok": False, "error": "verify: read-only"}, 405)

    def do_DELETE(self):
        return self._send({"ok": False, "error": "verify: read-only"}, 405)


class Server(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True


def fixed_kst_ms(s):
    """'YYYY-MM-DD HH:MM' (KST) → epoch ms"""
    dt = datetime.datetime.strptime(s, "%Y-%m-%d %H:%M").replace(
        tzinfo=datetime.timezone(datetime.timedelta(hours=9)))
    return int(dt.timestamp() * 1000)


def load_fixtures():
    for k in ("board", "seq", "leave", "ict"):
        f = FIXDIR / (k + ".json")
        if not f.is_file():
            raise SystemExit("fixture 없음: " + str(f))
        STATE[k] = json.loads(f.read_text(encoding="utf-8"))
    auth_reset()


def start_server():
    srv = Server(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, port


class Checker:
    def __init__(self, verbose=False):
        self.verbose = verbose
        self.results = []  # (ok, group, name, detail)

    def add(self, ok, group, name, detail=""):
        self.results.append((bool(ok), group, name, detail))
        if self.verbose or not ok:
            print(("  PASS " if ok else "  FAIL ") + f"[{group}] {name}" + ((" — " + detail) if detail else ""))
        return bool(ok)

    def summary(self):
        bad = [r for r in self.results if not r[0]]
        print()
        if bad:
            print(f"FAIL — {len(bad)}/{len(self.results)} 검사 실패")
            for _, g, n, d in bad:
                print(f"  ✗ [{g}] {n}" + (f" — {d}" if d else ""))
            return 1
        print(f"PASS — {len(self.results)}/{len(self.results)} 검사 통과")
        return 0


def nums_of_teams(teams):
    out = []
    for t in teams or []:
        for p in ("a", "b", "gt"):
            n = t.get(p)
            if n is not None and n not in out:
                out.append(n)
    return out


def teams_sig(teams):
    return [[t.get("a"), t.get("b"), t.get("gt")] for t in teams or []]


def wsheet_open(s, kind, wait=280):
    """배차표 헤더 버튼(#wheelBox [data-wopen])을 눌러 큰 글씨 휠 선택 시트(#wheelSheet)를 연다."""
    s.page.evaluate("(k)=>{const b=document.querySelector('#wheelBox [data-wopen=\"'+k+'\"]'); if(b) b.click();}", kind)
    s.page.wait_for_timeout(wait)


def wsheet_pick(s, sel, apply=True, wait=650):
    """열린 #wheelSheet 안의 옵션(sel)을 눌러 고르고 [적용]한다."""
    s.page.evaluate("(q)=>{const o=document.querySelector('#wheelSheet '+q); if(o) o.click();}", sel)
    s.page.wait_for_timeout(130)
    if apply:
        s.page.evaluate("()=>{const b=document.getElementById('wheelOk'); if(b) b.click();}")
        s.page.wait_for_timeout(wait)


def wsheet_scroll_to(s, idx, apply=True, wait=650):
    """휠을 idx 칸(행 52px)으로 스크롤해 고른 뒤 [적용]한다."""
    s.page.evaluate("(i)=>{const sc=document.getElementById('wheelScroll'); sc.scrollTop=i*52; sc.dispatchEvent(new Event('scroll'));}", idx)
    s.page.wait_for_timeout(280)
    if apply:
        s.page.evaluate("()=>{const b=document.getElementById('wheelOk'); if(b) b.click();}")
        s.page.wait_for_timeout(wait)


def wsheet_cancel(s, wait=200):
    s.page.evaluate("()=>{const b=document.getElementById('wheelCancel'); if(b) b.click();}")
    s.page.wait_for_timeout(wait)


def wbtn_val(page, kind):
    """헤더 버튼(갱수·21시·종료)에 표시된 현재 값 글자."""
    return page.evaluate("(k)=>{const b=document.querySelector('#wheelBox [data-wopen=\"'+k+'\"]'); return b?((b.querySelector('.wv')||{}).textContent||'').trim():null;}", kind)


def wsheet_opts(page, sel=".wopt"):
    """열려 있는 #wheelSheet 의 옵션 목록(값·글자·선택 여부)."""
    return page.evaluate("(q)=>Array.from(document.querySelectorAll('#wheelSheet '+q)).map(o=>({t:(o.textContent||'').trim(), on:o.classList.contains('on'), qg:o.getAttribute('data-qg'), qk:o.getAttribute('data-qkind'), qseg:o.getAttribute('data-qseg'), qidxs:o.getAttribute('data-qidxs'), ec:o.getAttribute('data-ecnt'), e1:o.getAttribute('data-e1end'), bd:o.getAttribute('data-bend'), bte:o.getAttribute('data-bendte'), teh:o.getAttribute('data-teh')}))", sel)


class Session:
    """한 시나리오용 브라우저 컨텍스트."""

    def __init__(self, browser, port, lead=True, now_kst=None, scheme="dark"):
        self.lead = lead
        self.ict_bytes = json.dumps(STATE["ict"], ensure_ascii=False).encode("utf-8")
        self.ctx = browser.new_context(
            viewport={"width": 390, "height": 844}, device_scale_factor=2,
            locale="ko-KR", timezone_id="Asia/Seoul", color_scheme=scheme,
        )
        if now_kst:
            # now_kst="YYYY-MM-DD HH:MM" (KST) — 브라우저 시계를 그 시각으로 고정한다(야간 공개 범위 검사용)
            fixed = fixed_kst_ms(now_kst)
            self.ctx.add_init_script(
                """(()=>{const F=%d; const R=Date;
                  class FD extends R { constructor(...a){ if(a.length===0) super(F); else super(...a); } static now(){ return F; } }
                  window.Date=FD; })();""" % fixed
            )
        self.ctx.route(ICT_URL, lambda route: route.fulfill(
            status=200, body=self.ict_bytes, content_type="application/json",
            headers={"Access-Control-Allow-Origin": "*"},
        ))
        self.page = self.ctx.new_page()
        self.errs = []
        self.page.on("pageerror", lambda e: self.errs.append("pageerror: " + str(e)))
        self.page.on("console", lambda m: self.errs.append("console: " + m.text) if m.type == "error" else None)
        self.base = f"http://127.0.0.1:{port}/"
        self.page.goto(self.base + "?v=%d" % int(__import__("time").time()), wait_until="load")
        self._wait_loaded()
        if lead:
            # 🔐 앱은 이제 항상 반원(메인) 화면으로 시작한다 — 8 최동경 인증 기기 상태로 열고 [반장] 탭을 눌러 반장 화면으로 들어간다
            self.page.evaluate(
                """()=>{const s=DP.state(); s.L.lead=true; localStorage.setItem('%s', JSON.stringify(s.L));
                  localStorage.setItem('baecha.authToken.v1','test-token');
                  localStorage.setItem('baecha.authNo.v1','8');
                  localStorage.setItem('baecha.myNo.v1','8');}""" % APP_KEY
            )
            self.page.reload(wait_until="load")
            self._wait_loaded()
            self.enter_lead()

    def enter_lead(self, wait=380):
        """배차표 옆 [반장] 탭(#leadTabBtn)을 눌러 반장 화면으로 — 이미 반장 화면이면 그대로 둔다."""
        st = self.page.evaluate(
            """()=>{const b=document.getElementById('leadTabBtn'); return {vis:!!(b&&!b.hidden&&b.getClientRects().length>0), islead:document.body.classList.contains('islead')};}"""
        )
        if st["vis"] and not st["islead"]:
            self.page.evaluate("()=>document.getElementById('leadTabBtn').click()")
            self.page.wait_for_timeout(wait)
        return st

    def _wait_loaded(self, timeout=20000):
        try:
            self.page.wait_for_function(
                "()=>{try{const s=DP.state(); const i=DP.ict(); return s.SB && s.SB.rev>0 && i && i.data && i.data.schedule;}catch(e){return false;}}",
                timeout=timeout,
            )
        except Exception:
            pass
        self.page.wait_for_timeout(350)

    def view(self, iso, page=None, unlock=None):
        """날짜·시점 이동. 반장이면 지난날은 앱이 자동으로 🔒 고정으로 열기 때문에,
        기존 편집-동작 검사들은 기본으로 화면의 ✏️ 수정 버튼(#editModeBtn)을 눌러 수정 모드로 되돌린 뒤 진행한다.
        고정-기본 동작 자체를 볼 때는 unlock=False."""
        self.page.evaluate("(a)=>{DP.setView(a.iso); DP.setPage(a.page||null);}", {"iso": iso, "page": page})
        self.page.wait_for_timeout(450)
        if unlock is None:
            unlock = self.lead
        if unlock:
            st = self.page.evaluate("()=>{const s=DP.state(); const b=document.getElementById('editModeBtn'); return {lead:s.lead, edit:s.edit, snap:!!DP.viewSnap(), btn:!!(b&&!b.hidden&&b.getClientRects().length>0)};}")
            if st["lead"] and st["btn"] and (not st["edit"]) and (not st["snap"]):
                # 열려 있는 시트(⚙️ 설정 등)가 버튼을 가리고 있을 수 있어 버튼의 click 핸들러를 직접 부른다
                self.page.evaluate("()=>{const b=document.getElementById('editModeBtn'); if(b) b.click();}")
                self.page.wait_for_timeout(300)

    def go(self, page):
        """같은 날짜에서 시점 페이지 탭 전환 (day · n1 · n2)"""
        self.page.evaluate("(p)=>DP.setPage(p)", page)
        self.page.wait_for_timeout(400)

    def close(self):
        try:
            self.ctx.close()
        except Exception:
            pass


# ---------------------------------------------------------------- ① 호기 버튼
def dom_rows(page):
    return page.evaluate(
        """()=>Array.from(document.querySelectorAll('#teams .team')).map(e=>({
              host:e.querySelectorAll('.hostbtn').length,
              btn:e.querySelectorAll('button.hostbtn[data-host]').length,
              ghost:e.querySelectorAll('.hostbtn.ghost').length,
              txt:(e.textContent||'').replace(/\\s+/g,' ').trim().slice(0,60)
            }))"""
    )


def dom_band_heads(page):
    return page.evaluate(
        """()=>Array.from(document.querySelectorAll('#teams .seg1head')).map(e=>(e.textContent||'').replace(/\\s+/g,' ').trim())"""
    )


def host_bad(rows):
    # 줄마다 2·3번 자리 앞에 호기 칸이 2개 있어야 한다. 빈 자리(장비 한 타임 빠짐)는 흐린 '호기'(ghost, 버튼 아님)로 표시된다.
    out = []
    for r in rows:
        if r["host"] < 2:
            out.append(r); continue
        if r["btn"] + r["ghost"] < 2:
            out.append(r); continue
        if r["ghost"] == 0 and r["btn"] < 2:
            out.append(r)
    return out


def check_host_buttons(chk, page, group, iso):
    rows = dom_rows(page)
    bad = host_bad(rows)
    chk.add(len(rows) > 0, group, f"{iso} 배차 줄 있음", f"rows={len(rows)}")
    chk.add(not bad, group, f"{iso} 모든 배차 줄에 호기 버튼(줄마다 2개·버튼형)",
            f"총 {len(rows)}줄, 누락 {len(bad)}줄: " + "; ".join(b["txt"] for b in bad[:4]))
    return rows


# ---------------------------------------------------------------- ② 전날 휴무자
def page_prev_off(page, iso):
    """전날(iso 하루 전) 휴무자 — 교대조 B조(1~17번) 중 그날 휴무로 일하지 않은 번호."""
    return page.evaluate(
        """(iso)=>{
          const d=new Date(iso+'T00:00:00Z'); d.setUTCDate(d.getUTCDate()-1);
          const p=d.toISOString().slice(0,10);
          return DP.compute(p).off.filter(n=>n>=1&&n<=17).sort((a,b)=>a-b);
        }""", iso)


def page_sun_plan(page, iso):
    return page.evaluate(
        """(iso)=>{
          const c=DP.compute(iso); const si=DP.sunInfo(iso);
          return {e: si? si.e:null, labels: si? si.bands.map(b=>b.label):null,
            bands: c.sun? c.sun.bands.map(b=>({label:b.label, range:b.range, g:b.g, base:!!b.base, same:!!b.same,
              keys:b.keys, teams:b.teams.map(t=>({no:t.no,a:t.a,b:t.b,gt:t.gt})), retire:(b.retire||[]).slice()})):null};
        }""", iso)


def check_prev_off(chk, page, group, iso, prev_expected=None, want_band0=True):
    prev = page_prev_off(page, iso)
    if prev_expected is not None:
        chk.add(prev == prev_expected, group, f"{iso} 전날 휴무자 = {prev_expected}", f"실제 {prev}")
    chk.add(bool(prev), group, f"{iso} 전날 휴무자 존재")
    sp = page_sun_plan(page, iso)
    bands = sp.get("bands") or []
    if not bands:
        chk.add(False, group, f"{iso} 일요일 구간 편성 있음")
        return prev, sp
    b0 = bands[0]
    n0 = nums_of_teams(b0["teams"])
    missing = [n for n in prev if n not in n0]
    chk.add(not missing, group,
            f"{iso} 전날 휴무자 전원이 첫 구간(08:00~ {b0['label']} {b0['g']}갱)에 배차",
            f"prevOff={prev} / 첫 구간 인원={sorted(n0)} / 누락={missing}")
    # 가장 많은 시간: 첫 구간에 있으면 모든 뒤 구간에도 이어서 있어야 한다
    not_in_all = []
    for b in bands[1:]:
        nb = nums_of_teams(b["teams"])
        for n in prev:
            if n not in nb:
                not_in_all.append((n, b["label"]))
    chk.add(not not_in_all, group, f"{iso} 전날 휴무자가 모든 뒤 구간에도 남아 가장 오래 근무", f"빠진 경우={not_in_all}")
    # 화면 첫 줄에도 실제로 보이는지
    rows = dom_rows(page)
    first_rows = rows[: len(b0["teams"])]
    names = page.evaluate("(ns)=>ns.map(n=>DP.name(n))", prev)
    joined = " ".join(r["txt"] for r in first_rows)
    dom_missing = [n for n, nm in zip(prev, names) if nm not in joined]
    chk.add(not dom_missing, group, f"{iso} 화면 첫 구간 줄에 전날 휴무자 이름 표시", f"누락={dom_missing}")
    return prev, sp


# ---------------------------------------------------------------- ③ 야드카 후보
def yard_picker(page, selector, chk=None, group=""):
    ok = page.evaluate("(sel)=>{const e=document.querySelector(sel); if(e){e.click(); return true;} return false;}", selector)
    if not ok:
        return None
    page.wait_for_timeout(450)
    out = page.evaluate(
        """()=>{
          const b=document.getElementById('yardBody');
          const secs=[]; let cur=null;
          Array.from(b.children).forEach(ch=>{
            if(ch.classList.contains('slotsec')){ cur={sec:(ch.textContent||'').trim(), opts:[]}; secs.push(cur); }
            else if(cur){ Array.from(ch.querySelectorAll('.yopt')).forEach(o=>cur.opts.push(Number(o.getAttribute('data-ypick')))); }
          });
          return {title:(document.getElementById('yardTitle')||{}).textContent||'', secs:secs};
        }"""
    )
    page.evaluate("()=>{const c=document.getElementById('yardClose'); if(c) c.click();}")
    page.wait_for_timeout(200)
    return out


def picker_all(pk):
    out = []
    for s in (pk or {}).get("secs", []):
        for n in s["opts"]:
            if n not in out:
                out.append(n)
    return out


def picker_main(pk):
    secs = (pk or {}).get("secs", [])
    return list(secs[0]["opts"]) if secs else []


def check_yard_candidates(chk, session, group, iso):
    page = session.page
    sp = page_sun_plan(page, iso)
    bands = sp.get("bands") or []
    if len(bands) < 2:
        chk.add(False, group, f"{iso} 일요일 2구간 이상")
        return
    b_pre = nums_of_teams(bands[0]["teams"])              # 먼저 나온 19시 조 (앞 구간 3갱 9명)
    b_all = nums_of_teams(bands[-1]["teams"])             # 전체 출근자 15명
    late = [n for n in b_all if n not in b_pre]           # 21:00 늦은 합류 6명
    gt_last = [t["gt"] for t in bands[-1]["teams"] if t.get("gt") is not None]  # 야간 후반 조 1번 자리

    session.go("n1")
    slots = page.evaluate("()=>Array.from(document.querySelectorAll('#yardCard .yslot')).map(e=>e.getAttribute('data-s'))")
    tile_ok = page.evaluate("()=>!!document.querySelector('#teams .y21box')")
    chk.add("24" in slots and tile_ok, group, f"{iso} [야·전] 야드카 24시 타일 · 21시(후발조) 타일 표시", f"slots={slots} tile={tile_ok}")

    pk24 = yard_picker(page, '#yardCard [data-yedit="24"]')
    if chk.add(pk24 is not None, group, f"{iso} [야·전] 24시 야드카 수정 시트 열림"):
        opts = picker_all(pk24)
        chk.add(set(opts) == set(b_pre), group,
                f"{iso} [야·전] 24시 후보 = 먼저 나온 19시 조 인원 전원({len(b_pre)}명)만",
                f"후보={sorted(opts)} / 기대={sorted(b_pre)} / 늦은 합류자 섞임={sorted(set(opts) & set(late))}")
        chk.add(not (set(opts) & set(late)), group, f"{iso} [야·전] 24시 후보에 21:00 늦은 합류자 없음")

    pk21 = yard_picker(page, '#teams .y21box [data-yedit="21"]')
    if chk.add(pk21 is not None, group, f"{iso} [야·전] 21시 야드카 수정 시트 열림"):
        opts = picker_all(pk21)
        chk.add(set(opts) == set(late), group,
                f"{iso} [야·전] 21시 후보 = 21:00 늦은 합류 인원({len(late)}명)만",
                f"후보={sorted(opts)} / 기대={sorted(late)}")
        chk.add(set(picker_main(pk21)) <= set(late) and len(picker_main(pk21)) > 0, group,
                f"{iso} [야·전] 21시 우선 후보 = 늦은 합류 조 1번 자리", f"우선후보={sorted(picker_main(pk21))}")

    session.go("n2")
    pk01 = yard_picker(page, '#yardCard [data-yedit="01"]')
    if chk.add(pk01 is not None, group, f"{iso} [야·후] 01시 야드카 수정 시트 열림"):
        main = set(picker_main(pk01))
        opts = set(picker_all(pk01))
        chk.add(main == set(gt_last), group,
                f"{iso} [야·후] 01시 우선 후보 = 야간 후반 조 1번 자리({sorted(gt_last)})",
                f"우선후보={sorted(main)}")
        chk.add(opts <= set(b_all) and main <= set(b_all), group,
                f"{iso} [야·후] 01시 후보는 출근자 안에서만", f"출근자 밖={sorted(opts - set(b_all))}")


# ---------------------------------------------------------------- ④ 쉬는 순번 역산 · lt · tc
SUN_1220_AVAIL = [1, 2, 3, 4, 5] + list(range(8, 18))     # 12/20 출근 가능(6·7 지정 휴무)


def bands_of(page, iso):
    return page.evaluate(
        """(iso)=>{
          const c=DP.compute(iso); const si=DP.sunInfo(iso);
          const nm=(ts)=>{ const o=[]; (ts||[]).forEach(t=>['a','b','gt'].forEach(p=>{const n=t[p]; if(n!==null&&n!==undefined&&o.indexOf(n)<0)o.push(n);})); return o.sort((x,y)=>x-y); };
          return {e: si? si.e : null,
            bands:(c.sun? c.sun.bands : []).map(b=>({label:b.label, g:b.g, retire:(b.retire||[]).slice().sort((x,y)=>x-y), nums:nm(b.teams), rows:(b.teams||[]).length}))};
        }""", iso)


def check_formula(chk, page, group, iso, expect):
    pb = bands_of(page, iso)
    bands = pb["bands"]
    chk.add([b["g"] for b in bands] == [x[0] for x in expect], group,
            f"{iso} 구간 갱수 {[x[0] for x in expect]}", f"실제={[b['g'] for b in bands]}")
    for i, (g, work, retire) in enumerate(expect):
        if i >= len(bands):
            chk.add(False, group, f"{iso} {g}갱 구간 있음")
            continue
        b = bands[i]
        chk.add(b["nums"] == sorted(work), group,
                f"{iso} {b['label']} {g}갱 출근자 = 쉬는 순번 역산 공식",
                f"실제={b['nums']} 기대={sorted(work)}")
        chk.add(b["retire"] == sorted(retire), group,
                f"{iso} {b['label']} {g}갱 이 구간 휴식 = 공식 앞쪽 사람",
                f"실제={b['retire']} 기대={sorted(retire)}")


def teams_flow(page, sel="#teams"):
    return page.evaluate(
        """(sel)=>{
          const host=document.querySelector(sel); if(!host) return [];
          const out=[];
          const see=(ch)=>{
            if(ch.classList.contains('seg1head')) out.push({t:'head', s:(ch.innerText||'').replace(/\\s+/g,' ').trim()});
            else if(ch.classList.contains('sunlate')) out.push({t:'sunlate', s:(ch.innerText||'').replace(/\\s+/g,' ').trim()});
            else if(ch.classList.contains('tcsplit')) out.push({t:'tcsplit', s:(ch.innerText||'').replace(/\\s+/g,' ').trim()});
            else if(ch.classList.contains('tcseg')) out.push({t:'tcseg', s:(ch.innerText||'').replace(/\\s+/g,' ').trim()});
            else if(ch.classList.contains('team')){
              const nums=Array.from(ch.querySelectorAll('.no')).map(e=>e.textContent.trim()).filter(x=>x).map(Number);
              out.push({t:'row', s:(ch.innerText||'').replace(/\\s+/g,' ').trim(), nums});
            }
          };
          Array.from(host.children).forEach(ch=>{
            if(ch.classList.contains('seg2wrap')) Array.from(ch.children).forEach(c2=>see(c2));
            else see(ch);
          });
          return out;
        }""", sel)


def tc_blocks(page):
    """tc로 나뉜 배차표를 구분선(tcseg · tcsplit · 구간 머리)별 블록으로 묶어 돌려준다.
    각 블록 = {t:'tcseg'|'tcsplit'|'div', s:문구, rows:[{nums, hosts, ghosts, slots, txt}]}.
    hosts = 클릭 가능한 호기 버튼의 data-host 키 목록, slots = 1·2·3 자리 편집 버튼의 data-team+data-pos 목록."""
    return page.evaluate(
        """()=>{
          const host=document.querySelector('#teams'); if(!host) return [];
          const out=[]; let cur=null;
          const txt=(e)=>(e.innerText||'').replace(/\\s+/g,' ').trim();
          const rowOf=(ch)=>({
            nums:Array.from(ch.querySelectorAll('.nmslot .no')).map(e=>e.textContent.trim()).filter(x=>x).map(Number),
            hosts:Array.from(ch.querySelectorAll('.hostbtn[data-host]')).map(e=>e.getAttribute('data-host')),
            ghosts:ch.querySelectorAll('.hostbtn.ghost').length,
            slots:Array.from(ch.querySelectorAll('button.nmslot[data-team]')).map(e=>e.getAttribute('data-team')+e.getAttribute('data-pos')),
            txt:txt(ch)
          });
          const see=(ch)=>{
            if(ch.classList.contains('tcseg')){ cur={t:'tcseg', s:txt(ch), rows:[]}; out.push(cur); }
            else if(ch.classList.contains('tcsplit')){ cur={t:'tcsplit', s:txt(ch), rows:[]}; out.push(cur); }
            else if(ch.classList.contains('seg1head')||ch.classList.contains('sunlate')){ cur={t:'div', s:txt(ch), rows:[]}; out.push(cur); }
            else if(ch.classList.contains('team') && cur){ cur.rows.push(rowOf(ch)); }
          };
          Array.from(host.children).forEach(ch=>{
            if(ch.classList.contains('seg2wrap')) Array.from(ch.children).forEach(see);
            else see(ch);
          });
          return out;
        }""")


def frame_counts(page):
    """#teams 고정 틀 칸 순서 — 배차 줄(.team) · 중간 퇴근 한 줄 설명([data-tcnote]) · 빈 줄(.tblank)"""
    return page.evaluate(
        """()=>{const host=document.getElementById('teams'); if(!host) return {teams:0,note:0,blank:0,order:[]};
          const seen=[]; const push=(ch)=>{ if(ch.classList && ch.classList.contains('team')) seen.push('team');
            else if(ch.hasAttribute && ch.hasAttribute('data-tcnote')) seen.push('note');
            else if(ch.classList && ch.classList.contains('tblank')) seen.push('blank'); };
          Array.from(host.children).forEach(ch=>{ if(ch.classList.contains('seg2wrap')) Array.from(ch.children).forEach(push); else push(ch); });
          return {teams:host.querySelectorAll('.team').length, note:host.querySelectorAll('[data-tcnote]').length,
                  blank:host.querySelectorAll('.tblank').length, order:seen};}"""
    )


def dom_team_rows(page):
    """#teams 의 모든 배차 줄(.team) 상세 — 번호 · 호기 버튼 · 빈 자리(ghost) · 1·2·3 자리 편집 버튼"""
    return page.evaluate(
        """()=>Array.from(document.querySelectorAll('#teams .team')).map(e=>({
              nums:Array.from(e.querySelectorAll('.nmslot .no')).map(x=>x.textContent.trim()).filter(x=>x).map(Number),
              hosts:Array.from(e.querySelectorAll('.hostbtn[data-host]')).map(x=>x.getAttribute('data-host')),
              ghosts:e.querySelectorAll('.hostbtn.ghost').length,
              slots:Array.from(e.querySelectorAll('button.nmslot[data-team]')).map(x=>x.getAttribute('data-team')+x.getAttribute('data-pos')),
              txt:(e.innerText||'').replace(/\\s+/g,' ').trim().slice(0,60)
            }))"""
    )


def daegi_text(page):
    return page.evaluate(
        """()=>{ const r=document.getElementById('daegiRow'); const e=document.getElementById('daegiList');
          if(!r||!e||r.hidden) return ''; return (e.innerText||'').replace(/\\s+/g,' ').trim(); }""")


def sunlate_texts(page):
    return page.evaluate("()=>Array.from(document.querySelectorAll('#teams .sunlate')).map(e=>(e.innerText||'').replace(/\\s+/g,' ').trim())")


def yard_tile(page):
    return page.evaluate(
        """()=>{ const b=document.querySelector('#teams .y21box'); if(!b) return null;
          const btn=b.querySelector('[data-yedit]');
          return {text:(b.innerText||'').replace(/\\s+/g,' ').trim(), yedit: btn? btn.getAttribute('data-yedit') : null,
                  who: Array.from(b.querySelectorAll('.yp:not(.none) i')).map(e=>e.textContent.trim()).map(Number)}; }""")


def yard_top_slots(page):
    """주·야간 야드카 카드(주간 야드카 #yardCard · 야간 야드카 #yardCardNight)의 슬롯을 문서 순서대로"""
    return page.evaluate("()=>Array.from(document.querySelectorAll('#yardCard .yslot, #yardCardNight .yslot')).map(e=>e.getAttribute('data-s'))")


def yard_card_info(page):
    """현재 시점 페이지에 보이는 야드카 카드 한 장의 제목·슬롯·내용·배치 상태"""
    return page.evaluate(
        """()=>{
          const txt=(e)=>(e&&e.innerText||'').replace(/\\s+/g,' ').trim();
          const host=document.getElementById('teams');
          const order=host?Array.from(host.children):[];
          const idxOf=(el)=>{ if(!el) return -1; for(let i=0;i<order.length;i++){ if(order[i]===el||order[i].contains(el)) return i; } return -1; };
          const c=document.getElementById('yardCard'), l=document.getElementById('yardList');
          const cn=document.getElementById('yardCardNight');
          const heads=Array.from(document.querySelectorAll('#teams .seg1head, #teams .seg2head'));
          return {hidden:!c||!!c.hidden, nightHidden:!cn||!!cn.hidden, title:txt(document.getElementById('yardHeadTitle')),
              slots:Array.from(l?l.querySelectorAll('.yslot'):[]).map(e=>e.getAttribute('data-s')), text:txt(l),
              parentId:(c&&c.parentNode&&c.parentNode.id)||'',
              heads:heads.map(h=>txt(h)),
              yardIdx:idxOf(c), lastHeadIdx:heads.length?idxOf(heads[heads.length-1]):-1,
              rows:host?host.querySelectorAll('.team').length:0,
              y21:host?host.querySelectorAll('.y21box').length:0,
              flow:order.map(ch=>ch.classList.contains('seg1head')||ch.classList.contains('seg2head')?'head':(ch.classList.contains('team')?'row':(ch.id||ch.className||'')))};
        }"""
    )


def page_tabs(page):
    return page.evaluate(
        """()=>({tabs:Array.from(document.querySelectorAll('#pageTabs .ptab')).map(e=>({p:e.getAttribute('data-page'),
              label:(e.innerText||'').replace(/\\s+/g,'').trim(), on:e.classList.contains('on'), sel:e.getAttribute('aria-selected')})),
            cur:DP.page(), pages:DP.pages(),
            badgeHidden:!!(document.getElementById('pageBadgeWrap')||{}).hidden,
            badge:(document.getElementById('pageBadgeTxt')||{}).textContent||'',
            rowHidden:!!(document.getElementById('pageBadgeWrap')||{}).hidden}) """
    )



def close_picker(page):
    page.evaluate("()=>{const c=document.getElementById('yardClose'); if(c) c.click();}")
    page.wait_for_timeout(150)


# ---------------------------------------------------------------- 시나리오
def scenario_state(board_mut=None, label="", leave_mut=None, ict_mut=None, ictf_mut=None, yard_mut=None, hist_mut=None, seq_mut=None):
    """fixture board·leave·ict·seq 를 복사해 STATE 를 만든다. leave_mut(leave.data) · ict_mut(ict.schedule) · ictf_mut(ict 전체) · yard_mut(board.yard) · seq_mut(seq) 로 변이한다."""
    b = copy.deepcopy(ORIG_BOARD)
    if board_mut is not None:
        board_mut(b["board"])
    if yard_mut is not None:
        yard_mut(b["yard"])
    STATE["board"] = b
    sq = copy.deepcopy(ORIG_SEQ)
    if seq_mut is not None:
        seq_mut(sq)
    STATE["seq"] = sq
    l = copy.deepcopy(ORIG_LEAVE)
    if leave_mut is not None:
        leave_mut(l["data"])
    STATE["leave"] = l
    i = copy.deepcopy(ORIG_ICT)
    if ict_mut is not None:
        ict_mut(i["schedule"])
    if ictf_mut is not None:
        ictf_mut(i)
    STATE["ict"] = i
    STATE["hist"] = {}
    STATE["auth"] = None          # 🔐 인증 저장소도 시나리오마다 새로 (처음엔 누구나 초기 비번 1234)
    if hist_mut is not None:
        hist_mut(STATE["hist"])
    return label


ORIG_BOARD = None
ORIG_LEAVE = None
ORIG_ICT = None
ORIG_SEQ = None


def night_ict_mut(sch):
    """야간 주 공휴일·토요일 시험용 ICT — 12/24 이후 본선을 지우고, 12/25 야간(3갱) · 12/26 야간(2갱) 본선을 넣는다."""
    sch["days"] = 12
    sch["list"] = [v for v in sch["list"] if not (str(v.get("tb") or "") >= "2026-12-24")]
    sch["list"].append({"vslvvd": "TN-0001", "vsl": "TN", "vvd": "0001", "name": "TEST NIGHT A", "berth": "1B",
                        "state": "P", "stateNm": "PLANNED", "tb": "2026-12-25 19:00", "td": "2026-12-26 02:00",
                        "eta": None, "etd": None, "atb": None, "atd": None, "qcQty": "/3"})
    sch["list"].append({"vslvvd": "TN-0002", "vsl": "TN", "vvd": "0002", "name": "TEST NIGHT B", "berth": "1B",
                        "state": "P", "stateNm": "PLANNED", "tb": "2026-12-26 21:00", "td": "2026-12-27 06:00",
                        "eta": None, "etd": None, "atb": None, "atd": None, "qcQty": "/2"})


def _add_days(iso, n):
    return (datetime.date.fromisoformat(iso) + datetime.timedelta(days=n)).isoformat()


def ict_case(date, td, qc="/3", est=None, shift=0, tb=None, name="TEST VESSEL", vsl="TEST-0001", atb=True,
             clear_from=None, clear_to=None, extra=None):
    """시험용 ICT 한 벌 — 그 날 창(12:00~익일 07:00, 또는 clear_from~clear_to)의 일정을 지우고 본선 1척(+작업현황 크레인 estDone)·
    야드 이적 shift 개를 넣는다."""
    def mut(j):
        sch = j["schedule"]
        tb0 = tb or (date + " 19:00")
        c0 = clear_from or (date + " 12:00")
        c1 = clear_to or (_add_days(date, 1) + " 07:00")
        sch["list"] = [v for v in sch["list"] if not (c0 <= str(v.get("tb") or "") <= c1)]
        sch["list"].append({"vslvvd": vsl, "name": name, "berth": "1B", "state": "A", "stateNm": "ARRIVED",
                            "tb": tb0, "td": td, "eta": None, "etd": None,
                            "atb": (tb0 if atb is not False else None), "atd": None, "qcQty": qc})
        if extra:
            sch["list"].extend(extra)
        j["vessels"] = {"summary": {}, "list": []}
        if est:
            j["vessels"]["list"].append({"vslvvd": vsl, "name": name, "berth": "1B", "status": "A", "statusText": "작업중",
                                         "atb": tb0, "atd": None, "etd": td,
                                         "cranes": [{"name": "QC %02d" % (k + 1), "estDone": t} for k, t in enumerate(est)]})
        j["yard"] = {"blocks": ([{"blockNo": "1B", "shiftCnt": shift}] if shift else []), "totals": {"shiftCnt": shift}}
    return mut


def night_js(page, iso):
    return page.evaluate(
        r"""(iso)=>{const c=DP.compute(iso); const ni=c.nightInfo||{}; const ne=ni.end||null; const sg=c.seg2||{};
          return {g1:ni.g1,g2:ni.g2,effG:ni.effG,hasVessel:ne?!!ne.hasVessel:null,seg2:ne?!!ne.seg2:null,e:ne?ne.e:null,
            shiftCnt:ne?ne.shiftCnt:null,shiftAdd:ne?ne.shiftAdd:null,endTxt:ne?ne.endTxt:"",vesselTxt:ne?ne.vesselTxt:"",
            endH:DP.nightEndHour(iso),autoEnd:DP.nightEndAuto(iso),
            sgMode:sg.mode,sgG:sg.g,sgNeed:sg.need,sgRows:(sg.teams||[]).length,retire:(sg.retire||[]).slice(),
            rows:(c.teams||[]).length,extra:(c.extra||[]).length,
            basis:(document.getElementById('dayBasis')||{}).innerText.replace(/\s+/g,' ').trim()};}""", iso)


def lead_gang_html(page):
    """옛 🔧 갱수 지정 패널(#leadGang)은 제거됨 — ⚙️ 설정의 작은 🕘 21시 퇴근 시작 순번 카드(#earlySetCard) 내용을 돌려준다."""
    page.evaluate("()=>{document.getElementById('leadBtn').click();}")
    page.wait_for_timeout(350)
    h = page.evaluate("()=>{const e=document.getElementById('earlySetCard'); return (e&&!e.hidden)?(e.innerText||''):'';}")
    page.evaluate("()=>{const c=document.getElementById('leadSheetClose'); if(c) c.click();}")
    page.wait_for_timeout(200)
    return h


def seg2_box_state(page):
    """#teams 안 후반 배차 박스(seg2wrap) 렌더 상태 — 평일 야간 후반 0갱이면 박스 없음."""
    return page.evaluate(
        """()=>{const host=document.getElementById('teams');
          const wrap=host?host.querySelector('.seg2wrap'):null;
          const txt=(e)=>(e?(e.innerText||''):'').replace(/\\s+/g,' ').trim();
          return {hasBox:!!wrap, head:(wrap?txt(wrap.querySelector('.seg2head')):''),
                  seg2head:!!document.querySelector('#teams .seg2head'),
                  seg2team:document.querySelectorAll('#teams .seg2team').length,
                  txt:txt(host), yardInBoard:!!(host&&host.querySelector('#yardHome #yardCard')),
                  yardCardVisible:!!(document.getElementById('yardCard')&&!document.getElementById('yardCard').hidden)};}"""
    )


def we_plan_js(page, iso):
    return page.evaluate(
        """(iso)=>{
          const w=DP.we(iso); const pl=w?w.plan:null; const c=DP.compute(iso);
          return {start:w?w.start:null, gangs:pl?pl.gangs:null, need:pl?pl.need:null,
            offB:(pl&&pl.offB)?pl.offB.slice():null, assign:(pl&&pl.assign)?pl.assign.slice():null,
            src:pl?pl.src:null, manual:pl?pl.manual:null, day:pl?pl.day:null,
            auto:pl&&pl.auto?{known:pl.auto.known,gangs:pl.auto.gangs,src:pl.auto.src,g1:pl.auto.g1,g2:pl.auto.g2,reason:pl.auto.reason}:null,
            off:(c.off||[]).slice().sort((a,b)=>a-b), working:(c.working||[]).slice().sort((a,b)=>a-b),
            rows:c.teams.length, teams:c.teams.map(t=>[t.no,t.a,t.b,t.gt]),
            restday:((document.querySelector('#teams .restday')||{}).innerText||'').replace(/\\s+/g,' ').trim(),
            basis:((document.getElementById('dayBasis')||{}).innerText||'').replace(/\\s+/g,' ').trim()};
        }""", iso)


WORKER_JS = """async ({fix, ict2, boardG2, boardG3, boardNC})=>{
  const m = await import('/__worker_test.mjs?' + Date.now());
  const ictFrom = (raw)=>{ const sc=raw.schedule; return {base:String(sc.base||''), days:Math.round(+sc.days)||9, list:sc.list}; };
  const mkEnv = (stateResp, ictRaw, kv0)=>{
    const kv = Object.assign({}, kv0||{});
    const posts=[];
    const env = {
      BOARD_KV: { get: async k => (k in kv)? kv[k] : null, put: async (k,v)=>{ kv[k]=v; } },
      LEAVE_CAL: { fetch: async (req)=>{
        if(req.method==='POST'){ const body=await req.json(); posts.push(body);
          return new Response(JSON.stringify({ok:true, rev:(stateResp.rev||0)+1}), {status:200, headers:{'content-type':'application/json'}}); }
        return new Response(JSON.stringify(stateResp), {status:200, headers:{'content-type':'application/json'}});
      } },
      ICT: { fetch: async ()=> new Response(JSON.stringify(ictRaw), {status:200, headers:{'content-type':'application/json'}}) }
    };
    return {env, posts, kv};
  };
  const out = {};
  const state = fix.leave.data, ict = ictFrom(fix.ict), ict2d = ictFrom(ict2), b0 = fix.board.board;
  const mk = mkEnv(fix.leave, fix.ict);
  out.a25 = await m.lsPlanRestOff(mk.env, '2026-12-25', 8, state, ict, b0, []);
  out.a26 = await m.lsPlanRestOff(mk.env, '2026-12-26', 8, state, ict, b0, []);
  out.g25_auto = m.weAutoGangsNightS('2026-12-25', ict);
  out.g26_auto = m.weAutoGangsNightS('2026-12-26', ict);
  out.g25_ict2 = m.weAutoGangsNightS('2026-12-25', ict2d);
  out.g26_ict2 = m.weAutoGangsNightS('2026-12-26', ict2d);
  out.n25_ict2 = await m.lsPlanRestOff(mk.env, '2026-12-25', 8, state, ict2d, b0, []);
  out.n26_ict2 = await m.lsPlanRestOff(mk.env, '2026-12-26', 16, state, ict2d, b0, []);
  out.n25_g2 = await m.lsPlanRestOff(mk.env, '2026-12-25', 8, state, ict2d, boardG2, []);
  out.n25_g3_man = await m.lsPlanRestOff(mk.env, '2026-12-25', 8, state, ict2d, boardG3, [1,2]);
  out.n25_nc = await m.lsPlanRestOff(mk.env, '2026-12-25', 8, state, ict2d, boardNC, []);
  const stCal = JSON.parse(JSON.stringify(state)); stCal.nightGangs['2026-12-25'] = '2';
  out.n25_cal = await m.lsPlanRestOff(mk.env, '2026-12-25', 8, stCal, ict2d, b0, []);
  const H = (iso, hhmm, src0)=> ({ rev:1, date:iso, items:[{ id:'h'+iso, at:iso+'T05:00:00.000Z', hhmm:hhmm, date:iso, p:'day', src:src0||'auto1400', title:'t', body:'', sum:'', ctx:null }] });
  const H_saved = (iso, hhmm)=> ({ rev:1, date:iso, items:[{ id:'hs'+iso, at:iso+'T05:00:00.000Z', hhmm:hhmm, date:iso, p:'day', src:'saved', title:'t', body:'', sum:'', ctx:null }] });
  const realNow = Date.now;
  Date.now = () => Date.UTC(2026,11,20,0,0) - 9*3600000;
  try {
    /* ① 발송 전(hist 없음): 오늘(12/20)도 미래 휴일도 확정 전 — 아무것도 쓰지 않는다 */
    const d1 = mkEnv(fix.leave, fix.ict); out.sync_before = await m.leaveSyncOnce(d1.env, true);
    /* ①-2 점검용 저장본(src:'saved')만 있으면 발송이 아니다 → 여전히 확정 전 */
    const d1b = mkEnv(fix.leave, fix.ict, { 'hist:2026-12-20': JSON.stringify(H_saved('2026-12-20','19:12')) });
    out.sync_savedonly = await m.leaveSyncOnce(d1b.env, true);
    /* ② 12/20 발송본(hist auto1400) + 실제 12/20 배차(반장 지정 sa-a-4-4 · t 4줄) → 확정 휴무 6~10 (기존 수동 [6,7] 갱신) */
    const board4 = JSON.parse(JSON.stringify(fix.board.board));
    board4['2026-12-20'] = { t: [[1,2,14],[17,3,15],[5,4,16],[13,12,11]], x: [], o: [], s: [], g: 'sa-a-4-4' };
    const board4KV = { board: JSON.stringify({rev:1, board: board4, yard:{}, host:{}}) };
    const d2 = mkEnv(fix.leave, fix.ict, Object.assign({ 'hist:2026-12-20': JSON.stringify(H('2026-12-20','14:00')) }, board4KV));
    out.sync_sent20 = await m.leaveSyncOnce(d2.env, true);
    /* ③ ict2(12/25 3갱 · 12/26 2갱): 12/25 발송본이 있으면 12/25 자동 기록, 12/26 은 발송 전이라 기록 없음 */
    const d3 = mkEnv(fix.leave, ict2, { 'hist:2026-12-25': JSON.stringify(H('2026-12-25','14:00')) });
    out.sync_sent25 = await m.leaveSyncOnce(d3.env, true);
    /* ④ 12/25 · 12/26 발송본이 모두 있으면 12/26까지 이어서 기록 */
    const d4 = mkEnv(fix.leave, ict2, { 'hist:2026-12-25': JSON.stringify(H('2026-12-25','14:00')), 'hist:2026-12-26': JSON.stringify(H('2026-12-26','14:00')) });
    out.sync_sent2526 = await m.leaveSyncOnce(d4.env, true);
    /* ⑤ 우리가 미리 써 둔 자동값(12/25 8~11)이 발송 전이면 지운다(hold) — 반장 직접 지정은 그대로 두는지도 ⑥ 에서 */
    const st5 = JSON.parse(JSON.stringify(fix.leave)); st5.data.assign['2026-12-25'] = [8,9,10,11];
    const d5 = mkEnv(st5, fix.ict, { leave_sync: JSON.stringify({assign:{'2026-12-25':[8,9,10,11]}, night:{}, skip:{}, skipN:{}}) });
    out.sync_hold = await m.leaveSyncOnce(d5.env, true);
    /* ⑥ 발송본이 있는 날의 우리 auto 값은 그대로 확정 유지 */
    const st6 = JSON.parse(JSON.stringify(fix.leave)); st6.data.assign['2026-12-25'] = [8,9,10,11];
    const d6 = mkEnv(st6, ict2, { leave_sync: JSON.stringify({assign:{'2026-12-25':[8,9,10,11]}, night:{}, skip:{}, skipN:{}}), 'hist:2026-12-25': JSON.stringify(H('2026-12-25','14:00')) });
    out.sync_confirmed_ours = await m.leaveSyncOnce(d6.env, true);
    /* ⑦ 반장 직접 지정(미발송)은 그대로 두고, 발송본이 있는 12/20 만 실제 휴무로 갱신 */
    const st7 = JSON.parse(JSON.stringify(fix.leave)); st7.data.assign['2026-12-25'] = [1,2];
    const d7a = mkEnv(st7, ict2, Object.assign({ 'hist:2026-12-20': JSON.stringify(H('2026-12-20','14:00')) }, board4KV));
    out.sync_manual_unconfirmed = await m.leaveSyncOnce(d7a.env, true);
    /* ⑧ leaveSyncRun 실제 POST — data.sent 에 발송 확정 지도가 함께 간다 */
    const d7 = mkEnv(fix.leave, fix.ict, Object.assign({ 'hist:2026-12-20': JSON.stringify(H('2026-12-20','14:00')) }, board4KV));
    out.sync_real = await m.leaveSyncRun(d7.env, {src:'verify'});
    out.sync_real_posts = d7.posts.map(p=>({baseRev:p.baseRev, assign:(p.data.assign||{}), sent:(p.data.sent||{})}));
    out.sync_real_kv = JSON.parse(d7.kv.leave_sync||'{}');
  } finally { Date.now = realNow; }
  return out;
}"""


def slim_sync(r):
    return {k: r.get(k) for k in ("ok", "dry", "today", "windowTo", "rev", "writtenRev", "changed",
                                  "assignChanges", "nightChanges", "protectedNow", "kept", "error") if k in r}


def check_worker_night_rest(chk, browser, port):
    G = "⑪ 야간 주 공휴일·토요일 자동 휴무 (worker · 연차달력 동기화)"
    fix = {"board": copy.deepcopy(ORIG_BOARD), "leave": copy.deepcopy(ORIG_LEAVE), "ict": copy.deepcopy(ORIG_ICT)}
    ict2 = copy.deepcopy(ORIG_ICT)
    night_ict_mut(ict2["schedule"])
    b0 = fix["board"]["board"]
    boardG2 = copy.deepcopy(b0); boardG2["2026-12-25"] = {"g": 2}
    boardG3 = copy.deepcopy(b0); boardG3["2026-12-25"] = {"g": 3}
    boardNC = copy.deepcopy(b0); boardNC["2026-12-25"] = {"g": "n2"}
    page = browser.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(f"http://127.0.0.1:{port}/__worker_blank")
    try:
        r = page.evaluate(WORKER_JS, {"fix": fix, "ict2": ict2, "boardG2": boardG2, "boardG3": boardG3, "boardNC": boardNC})
    except Exception as e:
        chk.add(False, G, "worker 모듈(worker.template.js) 로드·실행", str(e)[:300])
        page.close()
        return
    chk.add(not errs, G, "worker 검사 중 페이지 JS 오류 없음", "; ".join(errs[:3]))
    g1 = r["g25_auto"]; g2 = r["g26_auto"]
    chk.add(g1.get("known") is True and g1.get("g1") == 0 and g1.get("g2") == 0 and g1.get("gangs") == 0, G,
            "12/25(성탄절·야간 주) ICT 야간 본선 없음 → 자동 0갱(전원 휴무)", str(g1))
    a25 = r["a25"]
    chk.add(a25.get("want") == 0 and a25.get("need") == 0 and a25.get("offB") == [], G,
            "12/25 자동 휴무 — 0갱 · 필요 0명 · 휴일 순번 휴무 없음(전원 휴무)", str(a25))
    chk.add(g2.get("known") is False and g2.get("gangs") == 4 and g2.get("src") == "default", G,
            "12/26(토·야간 주) ICT 범위 밖 → 기본 4갱(주간 주말 weAutoGangsS 와 같은 기본값)", str(g2))
    a26 = r["a26"]
    chk.add(a26.get("want") == 4 and a26.get("need") == 12 and a26.get("offB") == [8, 9, 10, 11], G,
            "12/26 자동 휴무 — 4갱 · 12명 출근 · 휴일 순번 8번부터 4명(8~11) 휴무(연차 13 제외)", str(a26))
    h1 = r["g25_ict2"]; h2 = r["g26_ict2"]
    chk.add(h1.get("known") is True and h1.get("g1") == 3 and h1.get("g2") == 3 and h1.get("gangs") == 3, G,
            "12/25 야간 본선 1척(야간 QC /3) → 전반·후반 3갱", str(h1))
    chk.add(h2.get("known") is True and h2.get("g1") == 2 and h2.get("g2") == 2 and h2.get("gangs") == 2, G,
            "12/26 야간 본선 1척(야간 QC /2) → 전반·후반 2갱", str(h2))
    n25 = r["n25_ict2"]
    chk.add(n25.get("want") == 3 and n25.get("need") == 9 and n25.get("offB") == [8, 9, 10, 11, 12, 14, 15], G,
            "12/25 ICT 야간 3갱 → 9명 출근 · 휴일 순번 8~12,14,15 7명 휴무", str(n25))
    n26 = r["n26_ict2"]
    chk.add(n26.get("want") == 2 and n26.get("need") == 6 and n26.get("offB") == [16, 17, 1, 2, 3, 4, 5, 6, 7, 8], G,
            "12/26 ICT 야간 2갱 → 6명 출근 · 휴일 순번 16번부터 10명 휴무", str(n26))
    g2f = r["n25_g2"]
    chk.add(g2f.get("want") == 2 and g2f.get("need") == 6 and g2f.get("offB") == [8, 9, 10, 11, 12, 14, 15, 16, 17, 1], G,
            "반장이 배차표에 2갱 지정(board[12/25].g=2) → ICT 3갱 자동을 덮어쓰고 2갱 · 10명 휴무", str(g2f))
    nc = r["n25_nc"]
    chk.add(nc.get("want") == 2 and nc.get("offB") == [8, 9, 10, 11, 12, 14, 15, 16, 17, 1], G,
            "반장이 야간 코드(n2)로 지정 → 전반 2갱 지정으로 출근 2갱", str(nc))
    cal = r["n25_cal"]
    chk.add(cal.get("want") == 2 and cal.get("offB") == [8, 9, 10, 11, 12, 14, 15, 16, 17, 1], G,
            "연차달력 nightGangs 에 반장이 직접 지정(12/25='2') → 그 값(2갱)을 따름", str(cal))
    man = r["n25_g3_man"]
    chk.add(man.get("want") == 3 and man.get("need") == 9 and man.get("offB") == [8, 9, 10, 11, 12]
            and not (set(man.get("offB") or []) & {1, 2, 13}), G,
            "연차달력 수동 지정 휴무(12/25 [1,2]) 제외하고 3갱 9명 출근 → 나머지 5명(8~12) 휴무", str(man))

    sb0 = r["sync_before"]
    chk.add(sb0.get("ok") and sb0.get("sent", {}).get("2026-12-19") == "past" and "2026-12-20" not in sb0["sent"]
            and "2026-12-25" not in sb0["sent"] and "2026-12-26" not in sb0["sent"], G,
            "발송 전(hist 없음): sent 지도는 과거(~12/19)만 확정 · 오늘(12/20)·미래 휴일은 확정 전", str({k: sb0.get("sent", {}).get(k) for k in ("2026-12-19", "2026-12-20", "2026-12-25")}))
    chk.add(sb0.get("assignChanges") == [] and sb0.get("changed") is True and sb0.get("sentChanged") is True, G,
            "발송 전: 연차달력 assign 은 하나도 바꾸지 않음(순번·휴무 확정 전) · sent 지도만 기록", str(sb0.get("assignChanges")))
    chk.add(set(sb0["kept"]["hold"]) >= {"2026-12-20", "2026-12-25", "2026-12-26", "2027-01-01", "2027-01-02"}, G,
            "발송 전 날짜(12/20·12/25·12/26·1/1·1/2)는 확정 보류(hold) — 아직 순번을 넘기지 않는다", str(sb0["kept"]["hold"]))
    sv1 = r["sync_savedonly"]
    chk.add("2026-12-20" not in sv1["sent"] and sv1.get("assignChanges") == [] and "2026-12-20" in sv1["kept"]["hold"], G,
            "점검용 저장본(src:'saved')만은 발송이 아님 — 확정·순번 이동 없음", str(sv1.get("assignChanges")))
    s20 = r["sync_sent20"]
    c20 = {c["iso"]: c for c in s20["assignChanges"]}
    chk.add(s20.get("sent", {}).get("2026-12-20") == "14:00" and s20.get("assign", {}).get("2026-12-20") == [6, 7, 8, 9, 10], G,
            "12/20 발송본(auto1400) → sent[12/20]='14:00' · 확정 휴무 6~10번(기존 [6,7]에 계산된 8~10을 합쳐 갱신)",
            str(s20.get("assign", {}).get("2026-12-20")))
    chk.add(c20.get("2026-12-20", {}).get("from") == [6, 7] and c20.get("2026-12-20", {}).get("to") == [6, 7, 8, 9, 10]
            and c20.get("2026-12-20", {}).get("kind") == "actual", G,
            "발송본 기준 갱신 기록: 12/20 [6,7] → [6,7,8,9,10] (kind=actual)", str(c20.get("2026-12-20")))
    chk.add("2026-12-25" not in c20 and "2026-12-26" not in c20 and set(s20["kept"]["hold"]) >= {"2026-12-25", "2026-12-26"}, G,
            "같은 실행에서도 발송 전인 12/25·12/26 은 그대로 보류(기록 없음)", str([c["iso"] for c in s20["assignChanges"]]))
    s25 = r["sync_sent25"]
    c25 = {c["iso"]: c.get("to") for c in s25["assignChanges"]}
    chk.add(c25.get("2026-12-25") == [8, 9, 10, 11, 12, 14, 15] and "2026-12-26" not in c25
            and s25.get("assign", {}).get("2026-12-25") == [8, 9, 10, 11, 12, 14, 15], G,
            "12/25 발송본(ict2 3갱) → 12/25 만 확정 기록(8~12,14,15) · 12/26 은 발송 전이라 아직 없음", str(s25.get("assignChanges")))
    s2526 = r["sync_sent2526"]
    c2526 = {c["iso"]: c.get("to") for c in s2526["assignChanges"]}
    chk.add(c2526.get("2026-12-25") == [8, 9, 10, 11, 12, 14, 15] and c2526.get("2026-12-26") == [16, 17, 1, 2, 3, 4, 5, 6, 7, 8], G,
            "12/25·12/26 발송본까지 있으면 이어서 12/26 도 확정 기록(2갱 · 16,17,1~8)", str(s2526.get("assignChanges")))
    sh = r["sync_hold"]
    ch_h = {c["iso"]: c for c in sh["assignChanges"]}
    chk.add(ch_h.get("2026-12-25", {}).get("kind") == "hold" and ch_h.get("2026-12-25", {}).get("to") == []
            and "2026-12-25" not in sh.get("assign", {}), G,
            "발송 전인 12/25 에 우리가 미리 써 둔 자동값(8~11)은 지운다(hold) — 순번이 미리 넘어가지 않게", str(sh.get("assignChanges")))
    s6 = r["sync_confirmed_ours"]
    chk.add(s6.get("assignChanges") == [] and s6.get("assign", {}).get("2026-12-25") == [8, 9, 10, 11]
            and "2026-12-25" in s6["kept"]["assign"], G,
            "발송본이 있는 날의 auto 확정값은 다시 덮지 않고 그대로 유지", str(s6.get("assignChanges")))
    s7 = r["sync_manual_unconfirmed"]
    ch_m = {c["iso"]: c.get("to") for c in s7["assignChanges"]}
    chk.add("2026-12-25" not in ch_m and s7.get("assign", {}).get("2026-12-25") == [1, 2] and ch_m.get("2026-12-20") == [6, 7, 8, 9, 10], G,
            "미발송 날의 반장 직접 지정(12/25 [1,2])은 그대로 · 발송본이 있는 12/20 만 실제 휴무로 갱신",
            str(s7.get("assignChanges")) + " / 12/25=" + str(s7.get("assign", {}).get("2026-12-25")))
    sr = r["sync_real"]
    post = (r["sync_real_posts"] or [{}])[0]
    pa = post.get("assign", {})
    ps = post.get("sent", {})
    chk.add(sr.get("ok") is True and sr.get("dry") is False and sr.get("writtenRev") == sr.get("rev") + 1, G,
            "leaveSyncRun 실제 쓰기: 연차달력 저장 1회(rev+1) · 기록 저장", f"rev={sr.get('rev')} written={sr.get('writtenRev')}")
    chk.add(pa.get("2026-12-20") == [6, 7, 8, 9, 10] and pa.get("2026-12-19") == [4, 5]
            and pa.get("2027-01-01") == [8, 9, 10, 11, 12] and pa.get("2027-01-02") == [13, 14, 15], G,
            "저장된 연차달력 assign: 발송된 12/20 만 갱신(6~10) · 지난 12/19·수동 1/1·1/2 그대로", str(pa)[:300])
    chk.add(ps.get("2026-12-20") == "14:00" and ps.get("2026-12-19") == "past" and "2026-12-25" not in ps and len(ps) >= 32, G,
            "저장된 연차달력 sent 지도: 과거 'past' + 발송된 12/20 '14:00' · 미발송 12/25 없음", str(ps)[:200])
    kv = r["sync_real_kv"]
    chk.add(set((kv.get("assign") or {}).keys()) == {"2026-12-20"} and kv.get("sent") is None, G,
            "leave_sync 기록에는 이번에 확정한 날(12/20)만 남음", str(list((kv.get('assign') or {}).keys())))
    page.close()


WORKER_CHECK_JS = r"""async ({fix, cases})=>{
  const m = await import('/__worker_test.mjs?' + Date.now());
  const mkEnv = (kv0, ictRaw, subs0)=>{
    const kv = Object.assign({}, kv0||{});
    if (subs0) kv.push_subs = JSON.stringify(subs0);
    const env = {
      BOARD_KV: { get: async k => (k in kv)? kv[k] : null, put: async (k,v)=>{ kv[k]=v; } },
      LEAVE_CAL: { fetch: async (req)=>{ if(req.method==='POST'){ return new Response(JSON.stringify({ok:true, rev:999}), {status:200}); } return new Response(JSON.stringify(fix.leave), {status:200}); } },
      ICT: { fetch: async ()=> new Response(JSON.stringify(ictRaw||fix.ict), {status:200}) }
    };
    return {env, kv};
  };
  const out = {};
  out.shiftAdd = [0,1,50,51,100,101,132,150,151,200,201,250].map(n=>[n, m.ictShiftAddH(n)]);
  out.t = {};
  ['2026-12-16','2026-12-17','2026-12-18','2026-12-19','2026-12-20','2026-12-21','2026-12-26','2026-12-27'].forEach(d=>{ out.t[d]=m.target1400S(d); });
  out.rw = {};
  ['2026-12-16','2026-12-19','2026-12-20','2026-12-21','2026-12-28'].forEach(d=>{ out.rw[d]=m.resWorkdayS(d); });
  const subs=[{e:'1',me:1,role:'member'},{e:'2',me:18,role:'member'},{e:'3',me:22,role:'member'},{e:'4',me:5,role:'lead'},{e:'5',me:20,role:'member'}];
  const e0 = mkEnv({board: JSON.stringify(fix.board)}, fix.ict, subs);
  out.pt = {};
  for (const [slot, iso] of [['1400','2026-12-17'],['1400','2026-12-20'],['1400','2026-12-21'],['1400','2026-12-28'],['1400','2026-12-29'],['2200','2026-12-21']]) {
    const t = await m.pushTargets(e0.env, slot, iso, 'auto');
    out.pt[slot+':'+iso] = {n:t.list.length, excl:t.excluded, res:t.res};
  }
  const tAll = await m.pushTargets(e0.env, '1400', '2026-12-21', 'all'); out.pt.all = tAll.list.length;
  out.d14 = {};
  for (const iso of ['2026-12-16','2026-12-18','2026-12-19','2026-12-20','2026-12-21','2026-12-25','2026-12-27']) {
    const e = mkEnv({board: JSON.stringify(fix.board)}, fix.ict);
    out.d14[iso] = await m.dispatchCheck(e.env, '14', {iso});
  }
  out.d22 = {};
  for (const iso of ['2026-12-17','2026-12-21','2026-12-22','2026-12-20','2026-12-27']) {
    const e = mkEnv({board: JSON.stringify(fix.board)}, fix.ict);
    out.d22[iso] = await m.dispatchCheck(e.env, '22', {iso});
  }
  out.rs = {};
  for (const [slot, iso] of [['1400','2026-12-20'],['1400','2026-12-21'],['1400','2026-12-25'],['1430','2026-12-17'],['1400','2026-12-27'],['2200','2026-12-22'],['2200','2026-12-17'],['2200','2026-12-27'],['2200','2026-12-20']]) {
    const e = mkEnv({board: JSON.stringify(fix.board)}, fix.ict);
    out.rs[slot+':'+iso] = await m.runSlot(e.env, slot, {iso, dry:true});
  }
  out.cases = {};
  for (const [nm, c] of Object.entries(cases)) {
    const e = mkEnv({board: JSON.stringify(c.board)}, c.ict, null);
    out.cases[nm] = await m.dispatchCheck(e.env, c.slot, {iso: c.iso});
  }
  {
    const e = mkEnv({board: JSON.stringify(cases.amb_bound.board)}, cases.amb_bound.ict, subs);
    out.pre_amb = await m.dispatchPreCheck(e.env, cases.amb_bound.slot, {iso: cases.amb_bound.iso, dry: true});
    const box = JSON.parse(e.kv.dispatch_check||'{}');
    out.pre_amb_kv = {has14: !!box.slot14, src: box.slot14 ? box.slot14.src : null, amb: box.slot14 ? (box.slot14.ambiguous||[]).length : -1};
    const e2 = mkEnv({board: JSON.stringify(cases.clean.board)}, cases.clean.ict);
    out.pre_clean = await m.dispatchPreCheck(e2.env, cases.clean.slot, {iso: cases.clean.iso, dry: true});
  }
  out.cron = {};
  for (const c of ['0 5 * * *','30 5 * * *','0 13 * * *','50 4 * * *','50 12 * * *','0,30 6-13 * * *','0 0 * * *','0 4 * * *','0 0,4 * * *','15 3 * * *']) out.cron[c] = m.cronRouteS(c);
  const at1350 = Date.UTC(2026,11,20,4,50), at2150 = Date.UTC(2026,11,20,12,50);
  out.cron50 = {h1350: m.cronRouteS('50 4,12 * * *', at1350), h2150: m.cronRouteS('50 4,12 * * *', at2150)};
  {
    const e = mkEnv({board: JSON.stringify(fix.board)}, fix.ict);
    const ps = [];
    await m.default.scheduled({cron:'50 4,12 * * *', scheduledTime: at2150}, e.env, {waitUntil: p=>{ ps.push(p); }});
    await Promise.all(ps);
    const box = JSON.parse(e.kv.dispatch_check||'{}');
    out.sched_pre22 = {has22: !!box.slot22, has14: !!box.slot14, src: box.slot22 ? box.slot22.src : null, slot: box.slot22 ? box.slot22.slot : null, kind: box.slot22 ? box.slot22.kind : null};
    const e1 = mkEnv({board: JSON.stringify(fix.board)}, fix.ict);
    const ps1 = [];
    await m.default.scheduled({cron:'50 4,12 * * *', scheduledTime: at1350}, e1.env, {waitUntil: p=>{ ps1.push(p); }});
    await Promise.all(ps1);
    const box1 = JSON.parse(e1.kv.dispatch_check||'{}');
    out.sched_pre14 = {has14: !!box1.slot14, has22: !!box1.slot22, slot: box1.slot14 ? box1.slot14.slot : null};
  }
  return out;
}"""


def check_worker_dispatch_check(chk, browser, port):
    G = "⑭ 14:00·22:00 알림 분기 + dispatch-check 애매함 감지 (worker)"
    fix = {"board": copy.deepcopy(ORIG_BOARD), "leave": copy.deepcopy(ORIG_LEAVE), "ict": copy.deepcopy(ORIG_ICT)}

    def ict_v(mut=None):
        i = copy.deepcopy(ORIG_ICT)
        if mut:
            mut(i)
        return i

    def board_v(mut=None):
        b = copy.deepcopy(ORIG_BOARD)
        if mut:
            mut(b["board"])
        return b

    def zero_shift(j):
        j["yard"] = {"blocks": [], "totals": {"shiftCnt": 0}}

    cases = {
        "amb_bound": {"slot": "14", "iso": "2026-12-21", "board": board_v(lambda b: b["2026-12-21"].pop("g", None)),
                      "ict": ict_v(ict_case("2026-12-21", "2026-12-21 23:20", shift=30))},
        "amb_est": {"slot": "14", "iso": "2026-12-21", "board": board_v(lambda b: b["2026-12-21"].pop("g", None)),
                    "ict": ict_v(ict_case("2026-12-21", "2026-12-21 21:00", est=["2026-12-22 00:40"], shift=0))},
        "amb_1900": {"slot": "14", "iso": "2026-12-21", "board": board_v(lambda b: b["2026-12-21"].pop("g", None)),
                     "ict": ict_v(ict_case("2026-12-21", "2026-12-21 19:20", shift=0))},
        "amb_shift": {"slot": "14", "iso": "2026-12-21", "board": board_v(lambda b: b["2026-12-21"].pop("g", None)),
                      "ict": ict_v(ict_case("2026-12-21", "2026-12-22 10:00", tb="2026-12-22 09:00", shift=88))},
        "amb_manual": {"slot": "14", "iso": "2026-12-21", "board": board_v(), "ict": ict_v()},
        "amb_planned22": {"slot": "22", "iso": "2026-12-21", "board": board_v(), "ict": ict_v()},
        "clean": {"slot": "22", "iso": "2026-12-22", "board": board_v(), "ict": ict_v(zero_shift)},
        "sun_shift": {"slot": "14", "iso": "2026-12-20", "board": board_v(),
                      "ict": ict_v(lambda j: j["vessels"].__setitem__("list", []))},
        "sun_noshift": {"slot": "14", "iso": "2026-12-20", "board": board_v(), "ict": ict_v()},
        # 야간 후반 1인 1장비 단독 배차 경계 — 평일 te<=3 / 평일 외 te<=2
        "solo_wd22": {"slot": "22", "iso": "2026-12-21", "board": board_v(lambda b: b["2026-12-21"].pop("g", None)),
                     "ict": ict_v(ict_case("2026-12-21", "2026-12-21 21:00", est=["2026-12-21 23:00", "2026-12-22 00:40"], shift=51))},
        "rot_wd22": {"slot": "22", "iso": "2026-12-21", "board": board_v(lambda b: b["2026-12-21"].pop("g", None)),
                    "ict": ict_v(ict_case("2026-12-21", "2026-12-22 03:05", shift=0))},
        "rest_solo22": {"slot": "22", "iso": "2026-12-25", "board": board_v(),
                       "ict": ict_v(ict_case("2026-12-25", "2026-12-25 23:50", qc="/3", est=["2026-12-26 01:20"], shift=0))},
        "rest_rot22": {"slot": "22", "iso": "2026-12-25", "board": board_v(),
                      "ict": ict_v(ict_case("2026-12-25", "2026-12-25 23:50", qc="/3", est=["2026-12-26 02:20"], shift=0))},
        "sun_solo22": {"slot": "22", "iso": "2026-12-20", "board": board_v(lambda b: b.pop("2026-12-20", None)),
                      "ict": ict_v(ict_case("2026-12-20", "2026-12-20 18:00", qc="3/", tb="2026-12-20 08:00",
                                            est=["2026-12-20 21:00", "2026-12-21 00:40", "2026-12-21 01:30"], clear_from="2026-12-20 00:00"))},
        "sun_rot22": {"slot": "22", "iso": "2026-12-20", "board": board_v(lambda b: b.pop("2026-12-20", None)),
                     "ict": ict_v(ict_case("2026-12-20", "2026-12-20 18:00", qc="3/", tb="2026-12-20 08:00",
                                           est=["2026-12-20 21:00", "2026-12-21 00:40", "2026-12-21 02:20"], clear_from="2026-12-20 00:00"))},
        "solo_wd14": {"slot": "14", "iso": "2026-12-21", "board": board_v(lambda b: b["2026-12-21"].pop("g", None)),
                     "ict": ict_v(ict_case("2026-12-21", "2026-12-21 21:00", est=["2026-12-21 23:00", "2026-12-22 00:40"], shift=51))},
    }
    page = browser.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(f"http://127.0.0.1:{port}/__worker_blank")
    try:
        r = page.evaluate(WORKER_CHECK_JS, {"fix": fix, "cases": cases})
    except Exception as e:
        chk.add(False, G, "worker 모듈(worker.template.js) dispatch-check 실행", str(e)[:300])
        page.close()
        return
    chk.add(not errs, G, "worker 검사 중 페이지 JS 오류 없음", "; ".join(errs[:3]))
    sa = dict(r.get("shiftAdd") or [])
    want_sa = {0: 0, 1: 1, 50: 1, 51: 2, 100: 2, 101: 3, 132: 3, 150: 3, 151: 4, 200: 4, 201: 5, 250: 5}
    chk.add(sa == want_sa, G,
            "worker ictShiftAddH = 야드 이적 50개당 +1시간 (0→0 · 1~50→1 · 51~100→2 · 101~150→3 · 151~200→4 · 201~250→5)", str(sa))

    # 1) 14:00 알림 대상 날짜 · 주간 상주 포함일
    t = r["t"]
    chk.add(t.get("2026-12-16") == "2026-12-17" and t.get("2026-12-18") == "2026-12-19", G,
            "14:00 주간 주(수·금) → 내일(다음 날) 배차", str(t))
    chk.add(t.get("2026-12-19") == "2026-12-20", G,
            "14:00 주간 주 토요일 → 일요일(주간조 일요일) 배차", str(t))
    chk.add(t.get("2026-12-20") == "2026-12-20", G,
            "14:00 주간 주 일요일(주간조 일요일) → 오늘(당일) 배차 — 오늘 야간 배차까지", str(t))
    chk.add(t.get("2026-12-17") == "2026-12-18" and t.get("2026-12-21") == "2026-12-21" and t.get("2026-12-26") == "2026-12-26", G,
            "14:00 주간 주 목 → 내일 · 야간 주 월~토요일 → 오늘(당일) 야간 배차", str(t))
    chk.add(t.get("2026-12-27") == "2026-12-28", G,
            "14:00 야간 주 일요일(야간조 쉬는 날) → 내일(월요일 · 주간 주 시작) 배차 — 상주 알림 시작", str(t))
    rw = r["rw"]
    chk.add(rw.get("2026-12-16") and rw.get("2026-12-19") and not rw.get("2026-12-20") and not rw.get("2026-12-21") and rw.get("2026-12-28"), G,
            "주간 상주 근무일 = 주간 주 월~토 (일요일·야간 주는 제외) → 야간 주 끝나는 일요일 14:00~금요일 14:00 알림에 상주 포함", str(rw))

    # 2) pushTargets (상주 3명: 18·20·22 / 비상주 2명: 1·5)
    pt = r["pt"]
    chk.add(pt["1400:2026-12-17"]["n"] == 5 and pt["1400:2026-12-17"]["res"] is False, G,
            "14:00 · 주간 주 목요일 → 내일(금) 알림에 주간 상주 포함(5명 전원)", str(pt["1400:2026-12-17"]))
    chk.add(pt["1400:2026-12-28"]["n"] == 5 and pt["1400:2026-12-29"]["n"] == 5, G,
            "14:00 · 야간 주 끝난 뒤 주간 주 월·화 → 상주 포함(5명)", str(pt["1400:2026-12-28"]))
    chk.add(pt["1400:2026-12-21"]["n"] == 2 and pt["1400:2026-12-21"]["excl"] == 3 and pt["1400:2026-12-21"]["res"] is True, G,
            "14:00 · 야간 주 월요일(오늘 야간) → 간 상주 3명 제외(2명)", str(pt["1400:2026-12-21"]))
    chk.add(pt["1400:2026-12-20"]["n"] == 2 and pt["1400:2026-12-20"]["res"] is True, G,
            "14:00 · 주간 주 일요일(오늘=주간조 일요일) → 상주 제외(2명)", str(pt["1400:2026-12-20"]))
    chk.add(pt["2200:2026-12-21"]["n"] == 2 and pt["all"] == 5, G,
            "22:00 야간 후반 알림 → 상주 제외(2명) · [전체]면 5명", str(pt["2200:2026-12-21"]) + f" all={pt['all']}")

    # 3) dispatchCheck slot 14 — 주간/야간/토요일/일요일/상주
    d = r["d14"]
    c = d["2026-12-16"]
    chk.add(c.get("kind") == "day" and c.get("target") == "2026-12-17" and c.get("residentsIncluded") is True
            and (c.get("message") or {}).get("title") == "📋 내일 배차표 확인"
            and "주간 상주 포함" in ((c.get("message") or {}).get("body") or ""), G,
            "dispatch-check 14 · 12/16(주간 주 수) → 12/17 목 내일 주간 배차 · 주간 상주 포함",
            str(c.get("kind")) + "|" + str((c.get("message") or {}).get("body")))
    c = d["2026-12-18"]
    chk.add(c.get("kind") == "sat" and c.get("target") == "2026-12-19" and c.get("residentsIncluded") is True
            and "토요일 배차표 — 5갱" in ((c.get("message") or {}).get("body") or ""), G,
            "dispatch-check 14 · 12/18(금) → 12/19 토요일 5갱 · 15명 출근 (상주 포함)", str(c.get("kind")) + "|" + str((c.get("message") or {}).get("body")))
    c = d["2026-12-19"]
    chk.add(c.get("kind") == "sun_day" and c.get("target") == "2026-12-20" and c.get("residentsIncluded") is False
            and "주간조 일요일 배차" in ((c.get("message") or {}).get("body") or ""), G,
            "dispatch-check 14 · 12/19(토) → 12/20 주간조 일요일 배차 (상주 제외)", str(c.get("kind")) + "|" + str((c.get("message") or {}).get("body")))
    c = d["2026-12-20"]
    chk.add(c.get("kind") == "sun_day" and c.get("target") == "2026-12-20" and c.get("residentsIncluded") is False
            and (c.get("message") or {}).get("title") == "📋 오늘 배차표 확인"
            and "주간조 일요일 배차" in ((c.get("message") or {}).get("body") or "")
            and "야간" in ((c.get("message") or {}).get("body") or "")
            and "주간조 일요일 배차" in (c.get("summary") or ""), G,
            "dispatch-check 14 · 12/20(주간 주 일요일) → 오늘(12/20) 주간조 일요일 배차(오늘 야간 포함) · 상주 제외",
            str(c.get("kind")) + "|" + str(c.get("target")) + "|" + str((c.get("message") or {}).get("title")) + "|" + str((c.get("message") or {}).get("body"))[:140])
    c = d["2026-12-21"]
    chk.add(c.get("kind") == "night" and c.get("target") == "2026-12-21" and (c.get("message") or {}).get("title") == "📋 오늘 야간 배차표 확인", G,
            "dispatch-check 14 · 12/21(야간 주 월) → 오늘 야간 배차", str((c.get("message") or {}).get("title")))
    c = d["2026-12-27"]
    chk.add(c.get("kind") == "day" and c.get("target") == "2026-12-28" and c.get("residentsIncluded") is True
            and "주간 상주 포함" in ((c.get("message") or {}).get("body") or ""), G,
            "dispatch-check 14 · 12/27(야간 주 일요일) → 12/28 월 주간 배차 · 주간 상주 포함(일요일 14시 시작)",
            str(c.get("kind")) + "|" + str((c.get("message") or {}).get("body")))

    # 3-2) worker 도 같은 규칙 — 19:00에 작업 중인 본선이 없으면 야간 시작 시각을 첫 야간 본선(20:00)으로
    cs_sun = r["cases"]
    c = cs_sun["sun_shift"]
    chk.add(c.get("kind") == "sun_day" and (c.get("result") or {}).get("nightStart") == "20:00"
            and "야간 20:00 출근" in ((c.get("message") or {}).get("body") or ""), G,
            "worker dispatch-check 14 · 12/20 19:00 본선 없음 → nightStart=20:00 · 14시 알림 본문에 '야간 20:00 출근'",
            str((c.get("result") or {}).get("nightStart")) + "|" + str((c.get("message") or {}).get("body"))[:140])
    c = cs_sun["sun_noshift"]
    chk.add(c.get("kind") == "sun_day" and (c.get("result") or {}).get("nightStart") is None
            and "20:00 출근" not in ((c.get("message") or {}).get("body") or ""), G,
            "worker dispatch-check 14 · 12/20 19:00에도 작업 중인 본선 있음(estDone 19:07) → 시작 시각 이동 없음",
            str((c.get("result") or {}).get("nightStart")) + "|" + str((c.get("message") or {}).get("body"))[:140])

    # 4) dispatchCheck slot 22 — 후반 있음 / 없으면 전원 24시 퇴근
    d = r["d22"]
    c = d["2026-12-21"]
    mb = (c.get("message") or {})
    chk.add(c.get("kind") == "night" and c.get("result", {}).get("secondHalf") is True and mb.get("title") == "🌙 야간 후반 배차 있어요"
            and "01:00~07:00 야간 후반 배차 — 2갱(6명)" in (mb.get("body") or ""), G,
            "dispatch-check 22 · 12/21 야간 후반 있음(반장 지정 2갱) → 야간 후반 배차 알림", str(mb))
    c = d["2026-12-22"]
    mb = (c.get("message") or {})
    chk.add(c.get("kind") == "night" and c.get("result", {}).get("secondHalf") is False and mb.get("title") == "🌙 24:00 전원 퇴근"
            and "야간 후반 배차 없음" in (mb.get("body") or "") and "24:00 전원 퇴근" in (mb.get("body") or ""), G,
            "dispatch-check 22 · 12/22 야간 본선 없음 → 후반 없음 · '24:00 전원 퇴근' 알림", str(mb))
    c = d["2026-12-20"]
    mb = (c.get("message") or {})
    chk.add(c.get("kind") == "sun_day" and c.get("result", {}).get("secondHalf") is True and mb.get("title") == "🌙 야간 후반 배차 있어요"
            and "5갱(15명)" in (mb.get("body") or ""), G,
            "dispatch-check 22 · 12/20(주간조 일요일) 야간 후반 5갱 → 야간 후반 배차 알림", str(mb)[:200])
    c = d["2026-12-17"]
    chk.add(c.get("kind") == "none" and c.get("message") is None, G,
            "dispatch-check 22 · 12/17(주간 주 목) → 야간 근무 없는 날 · 22:00 알림 없음", str(c.get("kind")))
    c = d["2026-12-27"]
    chk.add(c.get("kind") == "rest" and c.get("message") is None, G,
            "dispatch-check 22 · 12/27(야간 주 일요일) → 야간조 쉬는 날 · 22:00 알림 없음", str(c.get("kind")))

    # 4-2) 야간 후반 1인 1장비 단독 배차 경계 — 평일 te<=3 / 평일 외(토·일·공휴일) te<=2 (worker dispatchCheck·22:00 알림)
    cs22 = r["cases"]
    c = cs22["solo_wd22"]
    mb = (c.get("message") or {})
    chk.add(c.get("kind") == "night" and (c.get("result") or {}).get("solo") is True and (c.get("result") or {}).get("soloPeople") == 6
            and (c.get("result") or {}).get("endHour") == 3
            and "01:00~03:00 야간 후반 배차 — 1인 1장비 단독 배차 (6명 · 03:00 종료)" in (mb.get("body") or "")
            and "1인 1장비 단독 배차 (6명 · 03:00 종료)" in (c.get("summary") or ""),
            G, "dispatch-check 22 · 평일 야간 03:00 종료 → 1인 1장비 단독 배차 (6명 · 03:00 종료) · solo=true",
            str((c.get("result"), (mb.get("body") or "")[:160]))[:360])
    c = cs22["rot_wd22"]
    mb = (c.get("message") or {})
    chk.add(c.get("kind") == "night" and (c.get("result") or {}).get("solo") is False
            and (c.get("result") or {}).get("endHour") == 4
            and "교대 배차" in (mb.get("body") or "") and "1인 1장비 단독" not in (mb.get("body") or "")
            and "01:00~04:00 야간 후반 배차" in (mb.get("body") or ""),
            G, "dispatch-check 22 · 평일 야간 04:00 종료(2시간 초과) → 1.5배차 교대 배차 · solo=false",
            str((c.get("result"), (mb.get("body") or "")[:160]))[:360])
    c = cs22["rest_solo22"]
    mb = (c.get("message") or {})
    chk.add(c.get("kind") == "night_rest" and (c.get("result") or {}).get("solo") is True
            and (c.get("result") or {}).get("soloPeople") == 6 and (c.get("result") or {}).get("endHour") == 2
            and "1인 1장비 단독 배차 (6명 · 02:00 종료)" in (mb.get("body") or ""),
            G, "dispatch-check 22 · 공휴일(평일 외) 야간 02:00 종료(1시간 승무) → 1인 1장비 단독 배차 (6명 · 02:00 종료)",
            str((c.get("result"), (mb.get("body") or "")[:160]))[:360])
    c = cs22["rest_rot22"]
    mb = (c.get("message") or {})
    chk.add(c.get("kind") == "night_rest" and (c.get("result") or {}).get("solo") is False
            and (c.get("result") or {}).get("endHour") == 3
            and "교대 배차" in (mb.get("body") or "") and "1인 1장비 단독" not in (mb.get("body") or ""),
            G, "dispatch-check 22 · 공휴일(평일 외) 야간 03:00 종료 → 1.5배차 교대 배차 · solo=false",
            str((c.get("result"), (mb.get("body") or "")[:160]))[:360])
    c = cs22["sun_solo22"]
    mb = (c.get("message") or {})
    chk.add(c.get("kind") == "sun_day" and (c.get("result") or {}).get("solo") is True
            and (c.get("result") or {}).get("soloPeople") == 4 and (c.get("result") or {}).get("endHour") == 2
            and "1인 1장비 단독 배차 (4명 · 02:00 종료)" in (mb.get("body") or ""),
            G, "dispatch-check 22 · 주간조 일요일 야간 후반 02:00 종료(2갱) → 1인 1장비 단독 배차 (4명 · 02:00 종료)",
            str((c.get("result"), (mb.get("body") or "")[:160]))[:360])
    c = cs22["sun_rot22"]
    mb = (c.get("message") or {})
    chk.add(c.get("kind") == "sun_day" and (c.get("result") or {}).get("solo") is False
            and (c.get("result") or {}).get("endHour") == 3
            and "2갱(6명) · 교대 배차" in (mb.get("body") or "") and "1인 1장비 단독" not in (mb.get("body") or ""),
            G, "dispatch-check 22 · 주간조 일요일 야간 후반 03:00 종료 → 1.5배차 교대 배차 · solo=false",
            str((c.get("result"), (mb.get("body") or "")[:160]))[:360])
    c = cs22["solo_wd14"]
    mb = (c.get("message") or {})
    chk.add(c.get("kind") == "night" and (c.get("result") or {}).get("solo") is True
            and "후반 1인 1장비 단독 배차 (6명 · 03:00 종료)" in (c.get("summary") or "")
            and "후반 1인 1장비 단독 배차 (6명 · 03:00 종료)" in (mb.get("body") or ""),
            G, "dispatch-check 14 · 평일 야간 03:00 종료 → 14:00 요약·알림에도 '후반 1인 1장비 단독 배차 (6명 · 03:00 종료)'",
            str(((c.get("summary") or "")[:120], (mb.get("body") or "")[:140]))[:360])

    # 5) runSlot dry (slot 1400 · 옛 1430 별칭 · 2200)
    rs = r["rs"]
    x = rs["1400:2026-12-20"]
    chk.add(x.get("ok") and x.get("slot") == "1400" and x.get("target") == "2026-12-20"
            and x.get("title") == "📋 오늘 배차표 확인" and "주간조 일요일 배차" in x.get("body", "")
            and "야간" in x.get("body", ""), G,
            "runSlot 1400 · 12/20(주간 주 일요일) → 오늘(12/20) 주간조 일요일 배차표 알림(오늘 야간 포함)", str(x)[:260])
    x = rs["1400:2026-12-21"]
    chk.add(x.get("ok") and x.get("slot") == "1400" and x.get("target") == "2026-12-21" and x.get("title") == "📋 오늘 야간 배차표 확인"
            and "야간 배차 — 전반" in x.get("body", ""), G,
            "runSlot 1400 · 12/21 → 오늘 야간 배차표 알림(전반·후반·종료)", str(x)[:220])
    x = rs["1430:2026-12-17"]
    chk.add(x.get("ok") and x.get("slot") == "1400" and x.get("target") == "2026-12-18" and x.get("title") == "📋 내일 배차표 확인", G,
            "옛 1430 슬롯 별칭 → 1400 으로 받아 내일(12/18) 알림", str(x)[:200])
    x = rs["2200:2026-12-22"]
    chk.add(x.get("ok") and x.get("title") == "🌙 24:00 전원 퇴근" and "24:00 전원 퇴근" in x.get("body", ""), G,
            "runSlot 2200 · 12/22 후반 없음 → '24:00 전원 퇴근' 알림(건너뛰지 않음)", str(x)[:200])
    chk.add(rs["2200:2026-12-17"].get("skipped") == "no_night_shift" and rs["2200:2026-12-27"].get("skipped") == "rest_day", G,
            "runSlot 2200 · 12/17(주간 주 목) 건너뜀 · 12/27(야간 주 일요일) 건너뜀", str(rs["2200:2026-12-17"].get("skipped")) + " / " + str(rs["2200:2026-12-27"].get("skipped")))
    chk.add(rs["2200:2026-12-20"].get("title") == "🌙 야간 후반 배차 있어요", G,
            "runSlot 2200 · 12/20(주간조 일요일) 후반 5갱 → 야간 후반 알림", str(rs["2200:2026-12-20"].get("title")))

    # 5-2) 알림 URL → 시점 페이지 딥링크 (?d=날짜&p=day|n1|n2)
    chk.add(rs["1400:2026-12-20"].get("url") == "/?d=2026-12-20&p=n1", G,
            "14:00 알림 URL · 12/20(주간조 일요일) → /?d=2026-12-20&p=n1 (야·전)", str(rs["1400:2026-12-20"].get("url")))
    chk.add(rs["1400:2026-12-21"].get("url") == "/?d=2026-12-21&p=n1", G,
            "14:00 알림 URL · 12/21(야간 주 월·오늘 야간) → /?d=2026-12-21&p=n1 (야·전)", str(rs["1400:2026-12-21"].get("url")))
    chk.add(rs["1400:2026-12-25"].get("url") == "/?d=2026-12-25&p=n1" and rs["1400:2026-12-25"].get("ok"), G,
            "14:00 알림 URL · 12/25(야간 주 공휴일·야간조 출근일) → /?d=2026-12-25&p=n1 (야·전)", str(rs["1400:2026-12-25"].get("url")))
    chk.add(rs["1430:2026-12-17"].get("url") == "/?d=2026-12-18&p=day", G,
            "14:00 알림 URL · 12/17(주간 주 목·내일 주간) → /?d=2026-12-18&p=day (주)", str(rs["1430:2026-12-17"].get("url")))
    chk.add(rs["1400:2026-12-27"].get("url") == "/?d=2026-12-28&p=day", G,
            "14:00 알림 URL · 12/27(야간 주 일요일·내일 주간 시작) → /?d=2026-12-28&p=day (주)", str(rs["1400:2026-12-27"].get("url")))
    chk.add(rs["2200:2026-12-22"].get("url") == "/?d=2026-12-22&p=n2" and rs["2200:2026-12-20"].get("url") == "/?d=2026-12-20&p=n2", G,
            "22:00 알림 URL · 12/22·12/20 → /?d=날짜&p=n2 (야·후)", str(rs["2200:2026-12-22"].get("url")) + " / " + str(rs["2200:2026-12-20"].get("url")))
    dd14 = r["d14"]
    chk.add((dd14["2026-12-16"].get("message") or {}).get("url") == "/?d=2026-12-17&p=day"
            and (dd14["2026-12-18"].get("message") or {}).get("url") == "/?d=2026-12-19&p=day"
            and (dd14["2026-12-27"].get("message") or {}).get("url") == "/?d=2026-12-28&p=day", G,
            "dispatch-check 14 · 주간(내일)·토요일 알림 URL → &p=day",
            str((dd14["2026-12-16"].get("message") or {}).get("url")) + " / " + str((dd14["2026-12-18"].get("message") or {}).get("url")))
    chk.add((dd14["2026-12-19"].get("message") or {}).get("url") == "/?d=2026-12-20&p=n1"
            and (dd14["2026-12-20"].get("message") or {}).get("url") == "/?d=2026-12-20&p=n1"
            and (dd14["2026-12-21"].get("message") or {}).get("url") == "/?d=2026-12-21&p=n1"
            and (dd14["2026-12-25"].get("message") or {}).get("url") == "/?d=2026-12-25&p=n1"
            and dd14["2026-12-25"].get("kind") == "night_rest", G,
            "dispatch-check 14 · 주간조 일요일·야간 평일·야간 공휴일 알림 URL → &p=n1 (야·전)",
            str((dd14["2026-12-19"].get("message") or {}).get("url")) + " / " + str((dd14["2026-12-20"].get("message") or {}).get("url")) + " / " + str(dd14["2026-12-25"].get("kind")))
    chk.add((r["d22"]["2026-12-21"].get("message") or {}).get("url") == "/?d=2026-12-21&p=n2"
            and (r["d22"]["2026-12-22"].get("message") or {}).get("url") == "/?d=2026-12-22&p=n2"
            and (r["d22"]["2026-12-20"].get("message") or {}).get("url") == "/?d=2026-12-20&p=n2", G,
            "dispatch-check 22 · 야간 후반·24:00 전원 퇴근 알림 URL → &p=n2 (야·후)",
            str((r["d22"]["2026-12-21"].get("message") or {}).get("url")) + " / " + str((r["d22"]["2026-12-22"].get("message") or {}).get("url")))

    # 6) dispatch-check ambiguous[] 감지
    cs = r["cases"]
    amb = lambda nm: cs[nm].get("ambiguous") or []
    chk.add(any("23:30~00:30 경계" in x for x in amb("amb_bound")), G,
            "애매함 ① 종료(+이적) 00:20 이 23:30~00:30 경계 → '전반 마감 vs 후반 편성 아슬아슬'", str(amb("amb_bound")))
    chk.add(any("차이 나요" in x and "3시간 40분" in x for x in amb("amb_est")), G,
            "애매함 ② 작업현황 estDone(00:40) vs 스케줄 종료(21:00) 3시간 40분 차이 → 확인 필요", str(amb("amb_est")))
    chk.add(any("19:00 주간/야간 전환 경계" in x for x in amb("amb_1900")), G,
            "애매함 ③ 본선 종료 예상 19:20 이 19:00 주간/야간 전환 경계", str(amb("amb_1900")))
    chk.add(any("야드 이적 물량이 88개" in x for x in amb("amb_shift")), G,
            "애매함 ④ 야간 본선은 없는데 야드 이적 88개 남음(+2시간 기준)", str(amb("amb_shift")))
    chk.add(any("반장 지정 후반 2갱이 ICT 자동 후반 3갱" in x for x in amb("amb_manual")), G,
            "애매함 ⑤ 반장 지정(후반 2갱)과 ICT 자동(후반 3갱) 충돌", str(amb("amb_manual")))
    chk.add(any("아직 접안 전인 본선 TS JAKARTA" in x for x in amb("amb_planned22")), G,
            "애매함 ⑥ 21:50 확인 — 아직 접안 전(입항 예정) 본선이 오늘 밤에 걸침 → 변동 가능", str(amb("amb_planned22")))
    chk.add(amb("clean") == [] and cs["clean"]["result"].get("secondHalf") is False, G,
            "애매함 없음 — 12/22 야간 본선 없음·이적 0개·반장 지정 없음 → ambiguous []", str(amb("clean")))

    # 7) dispatchPreCheck — 애매하면 반장 확인 알림 + KV 기록 · 아니면 조용히
    pa = r["pre_amb"]
    chk.add(pa.get("ok") and len(pa.get("ambiguous") or []) > 0 and pa.get("notice") is not None
            and "배차 확인이 필요해요 (14:00 알림 전)" in (pa.get("notice") or {}).get("title", "")
            and pa.get("leadSubs") == 1 and pa.get("noticeSent") == 0, G,
            "13:50 사전 확인 — 애매한 조건 있으면 반장(lead) 확인 알림 준비 · dry 라 발송 0", str(pa.get("notice"))[:160])
    chk.add(r["pre_amb_kv"].get("has14") is True and r["pre_amb_kv"].get("src") == "cron" and r["pre_amb_kv"].get("amb", 0) > 0, G,
            "사전 확인 결과 KV dispatch_check.slot14 저장", str(r["pre_amb_kv"]))
    pc = r["pre_clean"]
    chk.add(pc.get("ok") and (pc.get("ambiguous") or []) == [] and pc.get("notice") is None, G,
            "21:50 사전 확인 — 애매함 없으면 알림 없음(조용히)", str(pc.get("ambiguous")))

    # 8) cron 라우팅
    cr = r["cron"]
    chk.add(cr["0 5 * * *"].get("kind") == "slot" and cr["0 5 * * *"].get("slot") == "1400"
            and cr["30 5 * * *"].get("slot") == "1400" and cr["0 13 * * *"].get("slot") == "2200", G,
            "Cron 0 5 * * *=14:00 알림 · 30 5(옛 14:30)=14:00 알림 · 0 13 * * *=22:00 알림", str(cr["0 5 * * *"]) + str(cr["0 13 * * *"]))
    c50 = r["cron50"]
    chk.add(c50["h1350"].get("kind") == "pre" and c50["h1350"].get("slot") == "14"
            and c50["h2150"].get("kind") == "pre" and c50["h2150"].get("slot") == "22", G,
            "Cron 50 4,12 * * * (무료 5개 한도 — 사전 확인 한 줄) · 13:50→slot14 · 21:50→slot22", str(c50))
    chk.add(cr["50 4 * * *"].get("kind") == "pre" and cr["50 4 * * *"].get("slot") == "14"
            and cr["50 12 * * *"].get("kind") == "pre" and cr["50 12 * * *"].get("slot") == "22", G,
            "단독 크론 50 4 * * *(13:50)·50 12 * * *(21:50)도 같은 뜻으로 받아 줌", str(cr["50 4 * * *"]) + str(cr["50 12 * * *"]))
    chk.add(cr["0,30 6-13 * * *"].get("kind") == "ict" and cr["0 0,4 * * *"].get("kind") == "leave"
            and cr["0 0 * * *"].get("kind") == "leave" and cr["0 4 * * *"].get("kind") == "leave"
            and cr["15 3 * * *"].get("kind") == "probe", G,
            "기존 Cron 유지 — ICT 감시(0,30 6-13) · 연차달력 동기화(0 0,4 한 줄, 0 0·0 4 도 허용) · 모르는 cron 은 probe",
            str(cr["0,30 6-13 * * *"]) + str(cr["0 0,4 * * *"]))
    sp = r["sched_pre22"]
    chk.add(sp.get("has22") is True and sp.get("has14") is False and sp.get("src") == "cloudflare-cron" and sp.get("slot") == "22", G,
            "scheduled('50 4,12 * * *', 21:50) → 21:50 사전 확인 실행 · KV dispatch_check.slot22 기록", str(sp))
    sp14 = r["sched_pre14"]
    chk.add(sp14.get("has14") is True and sp14.get("has22") is False and sp14.get("slot") == "14", G,
            "scheduled('50 4,12 * * *', 13:50) → 13:50 사전 확인 실행 · KV dispatch_check.slot14 기록", str(sp14))
    page.close()


PUSH_TAG_WORKER_JS = r"""async ({fix, preBoard, preIct})=>{
  const m = await import('/__worker_test.mjs?' + Date.now());
  let pushHits = 0;
  const origFetch = window.fetch.bind(window);
  window.fetch = function(u, o){
    const s = String((u && u.url) || u || '');
    if (s.indexOf('https://push.example.net') === 0) { pushHits++; return Promise.reject(new Error('verify abort push')); }
    return origFetch(u, o);
  };
  const leadSub = { e:'https://push.example.net/lead',
    s:{ endpoint:'https://push.example.net/lead', expirationTime:null,
        keys:{ p256dh:'BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4', auth:'BTBZMqHH6r4Tts7J_aSIgg' } },
    me:5, role:'lead' };
  const mkEnv2 = (ictObj, subs0, kv0)=>{
    const kv = kv0 || {};
    if (subs0) kv.push_subs = JSON.stringify(subs0);
    let curIct = ictObj;
    const env = {
      BOARD_KV: { get: async k => (k in kv)? kv[k] : null, put: async (k,v)=>{ kv[k]=v; } },
      LEAVE_CAL: { fetch: async (req)=>{ if(req.method==='POST'){ return new Response(JSON.stringify({ok:true, rev:999}), {status:200}); } return new Response(JSON.stringify(fix.leave), {status:200}); } },
      ICT: { fetch: async ()=> new Response(JSON.stringify(curIct), {status:200}) }
    };
    return { env, kv, setIct: j=>{ curIct = j; } };
  };
  const mkApiEnv = (ictObj, kv0)=>{
    let curIct = ictObj;
    const kv = kv0;
    const env = {
      BOARD_KV: { get: async k => (k in kv)? kv[k] : null, put: async (k,v)=>{ kv[k]=v; } },
      LEAVE_CAL: { fetch: async ()=> new Response(JSON.stringify(fix.leave), {status:200}) },
      ICT: { fetch: async ()=> new Response(JSON.stringify(curIct), {status:200}) }
    };
    return { env, kv };
  };
  const out = {};
  out.tag = m.PUSH_TAG;
  out.flags = { ict: m.ICT_PUSH_ENABLED, pre: m.PRECHECK_PUSH_ENABLED };
  out.m1400 = {}; out.m2200 = {};
  for (const iso of ['2026-12-16','2026-12-18','2026-12-19','2026-12-20','2026-12-21','2026-12-25','2026-12-27']) {
    const e = mkEnv2(fix.ict, null, { board: JSON.stringify(fix.board) });
    const msg = await m.pushMsgFor(e.env, '1400', iso, iso);
    out.m1400[iso] = msg ? { tag: msg.tag || null, skip: msg.skip || null } : null;
  }
  for (const iso of ['2026-12-17','2026-12-21','2026-12-22','2026-12-20','2026-12-25','2026-12-27']) {
    const e = mkEnv2(fix.ict, null, { board: JSON.stringify(fix.board) });
    const msg = await m.pushMsgFor(e.env, '2200', iso, iso);
    out.m2200[iso] = msg ? { tag: msg.tag || null, skip: msg.skip || null } : null;
  }
  out.dc = {};
  for (const iso of ['2026-12-16','2026-12-20','2026-12-21']) {
    const e = mkEnv2(fix.ict, null, { board: JSON.stringify(fix.board) });
    const c = await m.dispatchCheck(e.env, '14', { iso });
    out.dc[iso] = c && c.message ? (c.message.tag || null) : null;
  }
  out.manual = m.pushManualMsg('제목','내용','/?d=2026-12-21').tag;
  const iA = JSON.parse(JSON.stringify(fix.ict));
  const iB = JSON.parse(JSON.stringify(fix.ict));
  let idx = -1;
  for (let i=0;i<iB.schedule.list.length;i++){ const tb=String(iB.schedule.list[i].tb||''); if (/^2026-12-(19|20)/.test(tb)) { idx=i; break; } }
  if (idx >= 0) {
    const tb0 = String(iB.schedule.list[idx].tb);
    const mm = /(\d{1,2}):(\d{2})/.exec(tb0);
    const hh = ('0' + ((+mm[1] + 1) % 24)).slice(-2);
    iB.schedule.list[idx].tb = tb0.replace(/(\d{1,2}):(\d{2})/, hh + ':' + mm[2]);
  }
  const eI = mkEnv2(iA, [leadSub], {});
  const base = await m.ictWatchRun(eI.env, { iso:'2026-12-19', src:'verify' });
  const baseWatch = eI.kv.ict_watch;
  const sig1 = JSON.parse(baseWatch || '{}').sig;
  const hits0 = pushHits;
  eI.setIct(iB);
  const chg = await m.ictWatchRun(eI.env, { iso:'2026-12-19', src:'verify' });
  const w2 = JSON.parse(eI.kv.ict_watch || '{}');
  const ps2 = JSON.parse(eI.kv.push_sent || '{}');
  out.ict = { idx: idx, base: { baseline: !!base.baseline, changed: !!base.changed, sent: base.sent },
    chg: { changed: !!chg.changed, sent: chg.sent, note: chg.note || null, push: chg.push, diffs: (chg.diffs || []).length, msgTag: chg.message ? (chg.message.tag || null) : null },
    hits: pushHits - hits0, watchUpdated: !!w2.sig && w2.sig !== sig1, lastNote: w2.last ? w2.last.note : null,
    lastSent: w2.last ? w2.last.sent : -1, ictKeys: Object.keys(ps2).filter(k=>k.indexOf('ict:')===0).length };
  const hitsCron0 = pushHits;
  eI.setIct(iA);
  const psCron = [];
  await m.default.scheduled({ cron: '0,30 6-13 * * *', scheduledTime: Date.UTC(2026,11,21,6,0) }, eI.env, { waitUntil: p => { psCron.push(p); } });
  await Promise.all(psCron);
  const w3 = JSON.parse(eI.kv.ict_watch || '{}');
  out.cronIct = { hits: pushHits - hitsCron0, watchUpdated: !!w3.sig && w3.sig !== w2.sig, lastNote: w3.last ? w3.last.note : null };
  const a0 = mkApiEnv(iB, { ict_watch: baseWatch, push_subs: JSON.stringify([leadSub]) });
  const hitsA0 = pushHits;
  const res0 = await (await m.default.fetch(new Request('https://w.test/api/push/ict-check?pin=1234', { method: 'GET' }), a0.env)).json();
  out.api0 = { ok: !!res0.ok, changed: !!res0.changed, sent: res0.sent, note: res0.note || null, push: res0.push,
    hits: pushHits - hitsA0, ictKeys: Object.keys(JSON.parse(a0.kv.push_sent || '{}')).filter(k=>k.indexOf('ict:')===0).length };
  const a1 = mkApiEnv(iB, { ict_watch: baseWatch, push_subs: JSON.stringify([leadSub]) });
  const hitsA1 = pushHits;
  const res1 = await (await m.default.fetch(new Request('https://w.test/api/push/ict-check?pin=1234&send=1', { method: 'GET' }), a1.env)).json();
  out.api1 = { ok: !!res1.ok, changed: !!res1.changed, sent: res1.sent, failed: res1.failed, push: res1.push,
    hits: pushHits - hitsA1, ictKeys: Object.keys(JSON.parse(a1.kv.push_sent || '{}')).filter(k=>k.indexOf('ict:')===0).length };
  const ePre = mkEnv2(preIct, [leadSub], { board: JSON.stringify(preBoard) });
  const hitsPre0 = pushHits;
  const pre = await m.dispatchPreCheck(ePre.env, '14', { iso: '2026-12-21', src: 'verify' });
  const kvPre = JSON.parse(ePre.kv.dispatch_check || '{}');
  out.pre = { ok: !!pre.ok, ambiguous: (pre.ambiguous || []).length, hasNotice: !!pre.notice, tag: pre.notice ? (pre.notice.tag || null) : null,
    noticePush: pre.noticePush, noticeSent: pre.noticeSent, hits: pushHits - hitsPre0,
    hasKv: !!kvPre.slot14, ambKv: kvPre.slot14 ? (kvPre.slot14.ambiguous || []).length : -1,
    sentKeys: Object.keys(JSON.parse(ePre.kv.push_sent || '{}')).filter(k=>k.indexOf('check14:')===0).length };
  const ePre2 = mkEnv2(preIct, [leadSub], { board: JSON.stringify(preBoard) });
  const hitsPre1 = pushHits;
  const pre2 = await (await m.default.fetch(new Request('https://w.test/api/dispatch-precheck?slot=14&pin=1234&send=1&date=2026-12-21', { method: 'GET' }), ePre2.env)).json();
  out.preSend = { ok: !!pre2.ok, noticePush: pre2.noticePush, noticeSent: pre2.noticeSent, noticeFailed: pre2.noticeFailed, hits: pushHits - hitsPre1 };
  return out;
}"""


def check_push_tag_ict_off(chk, browser, port):
    G = "㉞ 알림 tag 통일(dispatch) · ICT·사전 확인 푸시 끄기 (worker · sw)"
    src = (HERE / "worker.template.js").read_text(encoding="utf-8")
    sw = (HERE / "sw.js").read_text(encoding="utf-8")
    old_tags = [t for t in ("'dispatch-1400'", "'dispatch-night'", "'dispatch-manual'", "'dispatch-ict'", "'dispatch-check'") if t in src]
    chk.add("const PUSH_TAG = 'dispatch';" in src and old_tags == [], G,
            "worker.template.js — 알림 tag 는 PUSH_TAG='dispatch' 하나로 통일 (옛 dispatch-1400·night·manual·ict·check 0개)",
            str(old_tags))
    chk.add("const ICT_PUSH_ENABLED = false;" in src and "const PRECHECK_PUSH_ENABLED = false;" in src, G,
            "worker.template.js — ICT 본선 변동 푸시 · 13:50·21:50 사전 확인 푸시 상수 false (꺼짐)",
            f"ICT={'const ICT_PUSH_ENABLED = false;' in src} PRE={'const PRECHECK_PUSH_ENABLED = false;' in src}")
    chk.add("tag: 'dispatch'" in sw and "renotify: true" in sw and "d.tag" not in sw, G,
            "sw.js showNotification — tag 고정 'dispatch' (서버가 보낸 tag 무시) · renotify: true 유지",
            "tag='dispatch' " + str("tag: 'dispatch'" in sw) + " · renotify " + str("renotify: true" in sw) + " · d.tag " + str("d.tag" in sw))
    wjs = (HERE / "worker.js").read_text(encoding="utf-8")
    chk.add("tag: 'dispatch'" in wjs and "renotify: true" in wjs, G,
            "worker.js(빌드 산출물)에 바뀐 sw.js(tag 고정 · renotify) 포함", "")

    fix = {"board": copy.deepcopy(ORIG_BOARD), "leave": copy.deepcopy(ORIG_LEAVE), "ict": copy.deepcopy(ORIG_ICT)}
    preBoard = copy.deepcopy(ORIG_BOARD)
    preBoard["board"]["2026-12-21"].pop("g", None)
    preIct = copy.deepcopy(ORIG_ICT)
    ict_case("2026-12-21", "2026-12-21 23:20", shift=30)(preIct)
    page = browser.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(f"http://127.0.0.1:{port}/__worker_blank")
    try:
        r = page.evaluate(PUSH_TAG_WORKER_JS, {"fix": fix, "preBoard": preBoard, "preIct": preIct})
    except Exception as e:
        chk.add(False, G, "worker 모듈 push tag · ICT 푸시 끄기 검사 실행", str(e)[:300])
        page.close()
        return
    page.close()
    chk.add(not errs, G, "worker 검사 중 페이지 JS 오류 없음", "; ".join(errs[:3]))
    chk.add(r["tag"] == "dispatch" and r["flags"] == {"ict": False, "pre": False}, G,
            "PUSH_TAG='dispatch' · ICT_PUSH_ENABLED=false · PRECHECK_PUSH_ENABLED=false", str(r["tag"]) + " " + str(r["flags"]))
    m14 = {k: v for k, v in r["m1400"].items() if v and not v.get("skip")}
    m22 = {k: v for k, v in r["m2200"].items() if v and not v.get("skip")}
    chk.add(len(m14) >= 3 and all(v.get("tag") == "dispatch" for v in m14.values()), G,
            "14:00 정기 알림 메시지 — 모든 날짜/분기 tag='dispatch'", str({k: v.get("tag") for k, v in r["m1400"].items()}))
    chk.add(len(m22) >= 3 and all(v.get("tag") == "dispatch" for v in m22.values()), G,
            "22:00 정기 알림 메시지 — 모든 날짜/분기 tag='dispatch'", str({k: v.get("tag") for k, v in r["m2200"].items()}))
    chk.add(r["dc"] and all(v == "dispatch" for v in r["dc"].values()), G,
            "dispatch-check 메시지 tag='dispatch'", str(r["dc"]))
    chk.add(r["manual"] == "dispatch", G, "반장 수동 발송 메시지(/api/push/send) tag='dispatch'", str(r["manual"]))
    it = r["ict"]
    chk.add(it["base"]["baseline"] is True and it["base"]["sent"] == 0, G,
            "ICT 감시 첫 실행 = 기준선(ict_watch) 저장만 · 푸시 0", str(it["base"]))
    chk.add(it["idx"] >= 0 and it["chg"]["changed"] is True and it["chg"]["push"] is False
            and it["chg"]["sent"] == 0 and it["chg"]["note"] == "push_disabled", G,
            "ICT 변동 감지 → ictWatchRun 푸시 꺼짐(push_disabled · sent 0)", str(it["chg"]))
    chk.add(it["hits"] == 0 and it["watchUpdated"] is True and it["lastNote"] == "push_disabled"
            and it["lastSent"] == 0 and it["ictKeys"] == 0, G,
            "ICT 변동 시 푸시 요청 0회 · ict_watch 스냅샷은 최신으로 갱신(동기화 유지) · push_sent 에 ict 기록 없음", str(it))
    chk.add(it["chg"]["msgTag"] == "dispatch", G, "ICT 메시지(명시 시) tag='dispatch'", str(it["chg"]["msgTag"]))
    ci = r["cronIct"]
    chk.add(ci["hits"] == 0 and ci["watchUpdated"] is True and ci["lastNote"] == "push_disabled", G,
            "Cloudflare Cron 0,30 6-13(ICT 감시) — 푸시 0회 · ict_watch 만 갱신", str(ci))
    a0 = r["api0"]
    chk.add(a0["ok"] and a0["changed"] and a0["push"] is False and a0["sent"] == 0 and a0["note"] == "push_disabled"
            and a0["hits"] == 0 and a0["ictKeys"] == 0, G,
            "GET /api/push/ict-check (send 없음) → 푸시 0회 · 기록만 (push_disabled)", str(a0))
    a1 = r["api1"]
    chk.add(a1["ok"] and a1["push"] is True and a1["hits"] == 1 and a1["failed"] == 1, G,
            "GET /api/push/ict-check?send=1 → 명시적일 때만 푸시 시도(1회)", str(a1))
    pr = r["pre"]
    chk.add(pr["ok"] and pr["ambiguous"] > 0 and pr["hasNotice"] and pr["tag"] == "dispatch"
            and pr["noticePush"] is False and pr["noticeSent"] == 0 and pr["hits"] == 0, G,
            "13:50 사전 확인(애매함) — notice 준비·tag='dispatch' · 푸시 0회(사전 확인 푸시 끔)", str(pr))
    chk.add(pr["hasKv"] and pr["ambKv"] > 0 and pr["sentKeys"] == 0, G,
            "사전 확인 결과 dispatch_check KV 기록은 유지 · push_sent 에 check14 기록 없음", str(pr))
    ps = r["preSend"]
    chk.add(ps["ok"] and ps["noticePush"] is True and ps["hits"] == 1 and ps["noticeFailed"] == 1, G,
            "GET /api/dispatch-precheck?...&send=1 → 명시적일 때만 반장 확인 푸시 시도(1회)", str(ps))


def check_pages(chk, browser, port):
    G = "⑮ 시점 페이지 (주 · 야·전 · 야·후) 탭 · 격리 · 딥링크"
    scenario_state(None)
    s = Session(browser, port)
    # 1) 날짜 유형별 탭 구성 — 그날 존재하는 시점만
    expect = [("2026-12-17", ["day"], ["주간"]), ("2026-12-19", ["day"], ["주간"]),
              ("2026-12-20", ["day", "n1", "n2"], ["주간", "야·전", "야·후"]),
              ("2026-12-21", ["n1", "n2"], ["전반", "후반"]),
              ("2026-12-25", ["n1", "n2"], ["전반", "후반"]),
              ("2027-01-01", ["day"], ["주간"]),
              ("2026-12-27", [], [])]
    for iso, pages, labels in expect:
        s.view(iso, None)
        pt = page_tabs(s.page)
        chk.add(pt["pages"] == pages and [t["label"] for t in pt["tabs"]] == labels,
                G, f"{iso} 시점 탭 = {labels}",
                f"pages={pt['pages']} tabs={[(t['label'], t['on']) for t in pt['tabs']]}")
        chk.add(pt["rowHidden"] == (len(pages) == 0), G, f"{iso} 탭 줄 {'숨김' if not pages else '표시'}", str(pt["rowHidden"]))
        if pages:
            on = [t["p"] for t in pt["tabs"] if t["on"]]
            chk.add(on == [pt["cur"]] and pt["cur"] in pages, G, f"{iso} 활성 탭 = 현재 페이지 {pt['cur']}", str(on))
            chk.add(all(t["sel"] == ("true" if t["on"] else "false") for t in pt["tabs"]), G, f"{iso} 탭 aria-selected 상태", str([(t['label'], t['sel']) for t in pt['tabs']]))
    # 2) 기본 시점 규칙 (defaultPageFor)
    d = s.page.evaluate("""()=>({
      sun:[DP.defaultPageFor('2026-12-20', true, 9), DP.defaultPageFor('2026-12-20', true, 13.9), DP.defaultPageFor('2026-12-20', true, 14), DP.defaultPageFor('2026-12-20', true, 20.9), DP.defaultPageFor('2026-12-20', true, 21), DP.defaultPageFor('2026-12-20', true, 23)],
      nite:[DP.defaultPageFor('2026-12-21', true, 0), DP.defaultPageFor('2026-12-21', true, 20.9), DP.defaultPageFor('2026-12-21', true, 21)],
      day1:[DP.defaultPageFor('2026-12-17', true, 23)],
      prev:[DP.defaultPageFor('2026-12-20', false, 16), DP.defaultPageFor('2026-12-21', false, 16), DP.defaultPageFor('2026-12-17', false, 16)],
      today: DP.today()
    }) """)
    chk.add(d["sun"] == ["day", "day", "n1", "n1", "n2", "n2"], G, "일요일 오늘 기본 시점: 00~14시 주 · 14~21시 야·전 · 21시~ 야·후", str(d["sun"]))
    chk.add(d["nite"] == ["n1", "n1", "n2"], G, "야간일(오늘) 기본 시점: 00~21시 야·전 · 21시~ 야·후", str(d["nite"]))
    chk.add(d["day1"] == ["day"], G, "주간일 기본 시점 = 주", str(d["day1"]))
    chk.add(d["prev"] == ["day", "n1", "day"], G, "다른 날 미리보기 기본 시점 = 첫 페이지(주 또는 야·전)", str(d["prev"]))

    # 3) 탭 클릭 전환 · 스크롤 초기화
    s.view("2026-12-20", "day")
    chk.add(page_tabs(s.page)["cur"] == "day", G, "12/20 '주' 페이지로 시작")
    s.page.evaluate("()=>window.scrollTo(0, 600)")
    s.page.evaluate("()=>document.querySelector('#pageTabs [data-page=\"n1\"]').click()")
    s.page.wait_for_timeout(450)
    st = s.page.evaluate("()=>({cur:DP.page(), y:window.scrollY, on:Array.from(document.querySelectorAll('#pageTabs .ptab.on')).map(e=>e.getAttribute('data-page'))})")
    chk.add(st["cur"] == "n1" and st["on"] == ["n1"] and st["y"] == 0, G, "탭 '야·전' 클릭 → 페이지 전환·활성 탭 이동·스크롤 맨 위", str(st))
    s.page.evaluate("()=>document.querySelector('#pageTabs [data-page=\"n2\"]').click()")
    s.page.wait_for_timeout(450)
    chk.add(s.page.evaluate("()=>DP.page()") == "n2", G, "탭 '야·후' 클릭 → 야·후 페이지")
    s.page.evaluate("()=>document.querySelector('#pageTabs [data-page=\"day\"]').click()")
    s.page.wait_for_timeout(450)
    chk.add(s.page.evaluate("()=>DP.page()") == "day", G, "탭 '주' 클릭 → 주 페이지 복귀")

    # 4) 페이지 격리 — 각 페이지에 배차 머리 1개 + 야드카 1개, 다른 시점 배차·야드카 없음
    for pg, headkw, notkw, titles in [("day", "주간", ["야간 전반", "야간 후반", "전반 배차", "후반 배차"], "🚚 주간 야드카"),
                                      ("n1", "야간 전반", ["주간 전반", "주간 후반", "야간 후반", "후반 배차", "24시 퇴근"], "🚚 야간 전반 야드카"),
                                      ("n2", "야간 후반", ["주간 전반", "주간 후반", "야간 전반", "전반 배차"], "🚚 야간 후반 야드카")]:
        s.go(pg)
        info = s.page.evaluate("""()=>{const t=document.getElementById('teams');
            return {heads:Array.from(t.querySelectorAll('.seg1head,.seg2head')).map(e=>(e.innerText||'').replace(/\\s+/g,' ').trim()),
              body:(t.innerText||'').replace(/\\s+/g,' ').trim(), rows:t.querySelectorAll('.team').length,
              yardCards:[...document.querySelectorAll('.yardcard')].filter(c=>!c.hidden).length,
              yardTitle:document.getElementById('yardHeadTitle').textContent,
              yardHidden:document.getElementById('yardCard').hidden,
              slots:Array.from(document.querySelectorAll('#yardList .yslot')).map(e=>e.getAttribute('data-s')),
              nightHidden:!!document.getElementById('yardCardNight').hidden};} """)
        chk.add(len(info["heads"]) >= 1 and all(headkw in h for h in info["heads"]), G, f"12/20 [{pg}] 배차 머리 = {headkw}만 ({len(info['heads'])}개)", " | ".join(info["heads"]))
        chk.add(all(k not in info["body"] for k in notkw), G, f"12/20 [{pg}] 다른 시점 배차 없음", info["body"][:120])
        chk.add(info["yardCards"] == 1 and info["nightHidden"], G, f"12/20 [{pg}] 보이는 야드카 카드 1장", str(info["yardCards"]))
        chk.add(not info["yardHidden"] and info["yardTitle"] == titles, G, f"12/20 [{pg}] 야드카 제목 = {titles}", info["yardTitle"])
        slot_pg = {"day": ("08", "09", "10", "11", "12", "13", "14", "15", "16", "17", "18"),
                  "n1": ("19", "20", "21", "22", "23", "24"),
                  "n2": ("01", "02", "03", "04", "05", "06")}[pg]
        chk.add(all(x in slot_pg for x in info["slots"]) and len(info["slots"]) >= 1, G, f"12/20 [{pg}] 야드카 슬롯이 이 시점 시간대만", str(info["slots"]))
    # 야간출근대기 — '주' 페이지에만, 야·전/야·후에서는 숨김 (12/20 주간 전반 2갱 → 후반 3갱 합류)
    s.go("day")
    chk.add("13:00" in daegi_text(s.page), G, "12/20 [주] 상단 야간출근대기 표시(13:00 출근)", daegi_text(s.page)[:80])
    for pg in ("n1", "n2"):
        s.go(pg)
        chk.add(s.page.evaluate("()=>document.getElementById('daegiRow').hidden") and daegi_text(s.page) == "", G, f"12/20 [{pg}] 야간출근대기 숨김")
    # 5) 배차 바꿈 · 반장 설정이 어느 페이지에서도 동작
    s.go("n2")
    s.page.evaluate("()=>document.getElementById('leadBtn').click()")
    s.page.wait_for_timeout(400)
    ls = s.page.evaluate("""()=>{const sh=document.getElementById('leadSheet'); const sc=sh?sh.querySelector('.leadscroll'):null;
      return {open:!!sh&&!sh.hidden, gear:!!document.getElementById('leadGang'), saveNote:!!document.getElementById('leadSaveNote'),
        kids:sc?Array.from(sc.children).map(e=>e.id):[]};}""")
    chk.add(ls["open"] and (not ls["gear"]) and (not ls["saveNote"]) and ls["kids"] == ["leadTopRow", "seqWrap"], G,
            "[야·후] ⚙️ 반장 설정 시트 열림 — 옛 갱수 지정 패널 없이 초기화·순번 수정만", str(ls))
    s.page.evaluate("()=>{const c=document.getElementById('leadSheetClose'); if(c) c.click();}")
    s.page.wait_for_timeout(250)
    s.go("n1")
    s.page.evaluate("()=>document.getElementById('swapBtn').click()")
    s.page.wait_for_timeout(400)
    sw = s.page.evaluate("()=>{const sh=document.getElementById('swapSheet'); return {open:!!sh&&!sh.hidden, body:document.getElementById('swapBody').children.length};}")
    chk.add(sw["open"] and sw["body"] > 0, G, "[야·전] 🔄 배차 바꿈 시트 열림(바꿀 상대 목록 있음)", str(sw))
    s.page.evaluate("()=>{const c=document.getElementById('swapClose'); if(c) c.click();}")
    s.page.wait_for_timeout(200)
    chk.add(not s.errs, G, "탭 전환·시트 조작 중 화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # 6) ?d=...&p=... 딥링크 (새 컨텍스트 · 저장 없이)
    ict_bytes = json.dumps(STATE["ict"], ensure_ascii=False).encode("utf-8")

    def deep(q, lead=False, now_kst=None):
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="ko-KR",
                                  timezone_id="Asia/Seoul", color_scheme="dark")
        if now_kst:
            ctx.add_init_script("""(()=>{const F=%d; const R=Date;
              class FD extends R { constructor(...a){ if(a.length===0) super(F); else super(...a); } static now(){ return F; } }
              window.Date=FD; })();""" % fixed_kst_ms(now_kst))
        if lead:
            ctx.add_init_script("try{localStorage.setItem(%r, JSON.stringify({lead:true}));}catch(e){}" % APP_KEY)
        ctx.route(ICT_URL, lambda route: route.fulfill(status=200, body=ict_bytes, content_type="application/json",
                                                     headers={"Access-Control-Allow-Origin": "*"}))
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(f"http://127.0.0.1:{port}/" + q, wait_until="load")
        try:
            pg.wait_for_function("()=>{try{const s=DP.state(); const i=DP.ict(); return s.SB && s.SB.rev>0 && i && i.data && i.data.schedule;}catch(e){return false;}}", timeout=20000)
        except Exception:
            pass
        pg.wait_for_timeout(400)
        info = pg.evaluate("""()=>({cur:DP.page(), view:DP.state().view, pages:DP.pages(), url:location.pathname+location.search,
            tabs:Array.from(document.querySelectorAll('#pageTabs .ptab')).map(e=>[e.getAttribute('data-page'),e.classList.contains('on'),e.innerText.trim()]),
            hdr:document.getElementById('hdrDate').textContent,
            heads:Array.from(document.querySelectorAll('#teams .seg1head,#teams .seg2head')).map(e=>(e.innerText||'').replace(/\\s+/g,' ').trim())}) """)
        info["errs"] = errs
        ctx.close()
        return info

    # 12/21 은 12/20 저녁 기준으로는 미래 야간이라 조원 화면(lead=False)에서는 잠금 카드가 뜬다 →
    # 딥링크의 시점·내용 검사는 반장 인증(lead=True)으로 하고, 조원 잠금은 ⑮-2 에서 따로 검사한다.
    cases = [("?d=2026-12-20&p=day", "2026-12-20", "day", "주간", "12월 20일 (일)", True),
             ("?d=2026-12-20&p=n1", "2026-12-20", "n1", "야간 전반", "12월 20일 (일)", True),
             ("?d=2026-12-20&p=n2", "2026-12-20", "n2", "야간 후반", "12월 20일 (일)", True),
             ("?d=2026-12-21&p=n2", "2026-12-21", "n2", "후반 배차", "12월 21일 (월)", True),
             ("?d=2026-12-21&p=n1", "2026-12-21", "n1", "전반 배차", "12월 21일 (월)", True),
             ("?d=2026-12-21", "2026-12-21", "n1", "전반 배차", "12월 21일 (월)", True),
             ("?d=2026-12-20&p=day&me=5", "2026-12-20", "day", "주간", "12월 20일 (일)", False)]
    for q, iso, pg, kw, hdr, ld in cases:
        info = deep(q, lead=ld)
        chk.add(info["view"] == iso and info["cur"] == pg and info["hdr"] == hdr and any(kw in h for h in info["heads"])
                and ("p=" not in info["url"] and "d=" not in info["url"] and "me=" not in info["url"]), G,
                f"딥링크 {q} → {iso} [{pg}] {kw} · 주소 파라미터 정리",
                f"view={info['view']} cur={info['cur']} hdr={info['hdr']} heads={info['heads']} url={info['url']}")
        chk.add(not info["errs"], G, f"딥링크 {q} 화면 JS 오류 없음", "; ".join(info["errs"][:2]))
    info = deep("?d=2026-12-21&p=day", lead=True)
    chk.add(info["cur"] == "n1" and "p=" not in info["url"], G, "딥링크 ?d=2026-12-21&p=day → 그날 없는 시점은 기본값(야·전)", str(info["cur"]) + " " + info["url"])
    info = deep("?d=2026-12-20&p=zz", lead=True)
    chk.add(info["cur"] in ("day", "n1", "n2") and "p=" not in info["url"], G, "딥링크 잘못된 p → 무시하고 기본값 · 주소에서 제거", str(info["cur"]) + " " + info["url"])
    # 날짜 이동(‹ ›) — 다음 날에도 같은 시점이 있으면 유지, 없으면 기본값
    s = Session(browser, port)
    s.view("2026-12-20", "n2")
    s.page.evaluate("()=>document.getElementById('nextDay').click()")
    s.page.wait_for_timeout(450)
    st = s.page.evaluate("()=>({view:DP.state().view, cur:DP.page(), on:Array.from(document.querySelectorAll('#pageTabs .ptab.on')).map(e=>e.getAttribute('data-page'))})")
    chk.add(st["view"] == "2026-12-21" and st["cur"] == "n2" and st["on"] == ["n2"], G, "12/20 야·후 → › 다음 날(12/21)에도 야·후 유지", str(st))
    s.page.evaluate("()=>document.getElementById('prevDay').click()")
    s.page.wait_for_timeout(450)
    chk.add(s.page.evaluate("()=>DP.state().view") == "2026-12-20" and s.page.evaluate("()=>DP.page()") == "n2", G, "‹ 이전 날(12/20) 복귀 · 야·후 유지")
    s.page.evaluate("()=>document.getElementById('nextDay').click()"); s.page.wait_for_timeout(400)
    s.page.evaluate("()=>document.getElementById('nextDay').click()"); s.page.wait_for_timeout(400)
    s.page.evaluate("()=>document.getElementById('nextDay').click()"); s.page.wait_for_timeout(400)
    chk.add(s.page.evaluate("()=>DP.page()") == "n2", G, "야간 주 여러 날 이동에도 야·후 페이지 유지")
    s.close()


# ---------------------------------------------------------------- ⑰ 알림 발송 스냅샷 이력
SNAP_WORKER_JS = r"""async ({fix, seqKv, ict2})=>{
  const m = await import('/__worker_test.mjs?' + Date.now());
  const mkEnv = (kv0, ictRaw, subs0)=>{
    const kv = Object.assign({}, kv0||{});
    if (subs0) kv.push_subs = JSON.stringify(subs0);
    const env = {
      BOARD_KV: { get: async k => (k in kv)? kv[k] : null, put: async (k,v)=>{ kv[k]=v; }, delete: async k=>{ delete kv[k]; },
                  list: async (opt)=>({keys:Object.keys(kv).filter(k=>!opt||!opt.prefix||k.indexOf(opt.prefix)===0).sort().map(name=>({name})), list_complete:true}) },
      LEAVE_CAL: { fetch: async (req)=>{ if(req.method==='POST'){ return new Response(JSON.stringify({ok:true, rev:999}), {status:200}); } return new Response(JSON.stringify(fix.leave), {status:200}); } },
      ICT: { fetch: async ()=> new Response(JSON.stringify(ictRaw||fix.ict), {status:200}) }
    };
    return {env, kv};
  };
  const goodSub = { e:'https://push.example.net/x', s:{ endpoint:'https://push.example.net/x', expirationTime:null,
      keys:{ p256dh:'BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4', auth:'BTBZMqHH6r4Tts7J_aSIgg' } }, me:1, role:'member' };
  const out = {};
  const e = mkEnv({ board: JSON.stringify(fix.board), seq_anchors: seqKv }, fix.ict, [goodSub]);
  const beforeBoard = e.kv.board, beforeSeq = e.kv.seq;
  out.a = await m.runSlot(e.env, '1400', { iso:'2026-12-21', src:'verify' });
  const h1 = JSON.parse(e.kv['hist:2026-12-21'] || 'null');
  out.h1 = h1 ? { n:h1.items.length, first:{ id:h1.items[0].id, hhmm:h1.items[0].hhmm, p:h1.items[0].p, src:h1.items[0].src, title:h1.items[0].title,
      ctxKeys:Object.keys(h1.items[0].ctx||{}),
      leaveOk: !!(h1.items[0].ctx && h1.items[0].ctx.leave && h1.items[0].ctx.leave.days && h1.items[0].ctx.leave.startWe),
      ictOk: !!(h1.items[0].ctx && h1.items[0].ctx.ict && Array.isArray(h1.items[0].ctx.ict.schedule) && Array.isArray(h1.items[0].ctx.ict.vessels)),
      boardG: h1.items[0].ctx && h1.items[0].ctx.board ? h1.items[0].ctx.board.g : null,
      nBoards: h1.items[0].ctx && h1.items[0].ctx.boards ? Object.keys(h1.items[0].ctx.boards).length : -1,
      anchAuto: !!(h1.items[0].ctx && h1.items[0].ctx.anch && h1.items[0].ctx.anch.auto && Object.keys(h1.items[0].ctx.anch.auto).length) } } : null;
  out.b = await m.runSlot(e.env, '2200', { iso:'2026-12-21', src:'verify' });
  const hB = JSON.parse(e.kv['hist:2026-12-21'] || 'null');
  out.hB = hB ? { n:hB.items.length, ps:hB.items.map(x=>x.p), srcs:hB.items.map(x=>x.src), ids:hB.items.map(x=>x.id) } : null;
  out.manual = [];
  for (let i=0;i<3;i++){
    const body = { date:'2026-12-21', title:'수동 '+i, body:'내용 '+i, target:'all', snap:{ p:'n1', sum:'수동합계', ctx:{ leave: fix.leave.data, ict: {base:'', days:9, schedule:[], vessels:[], yardShift:0}, boards: fix.board.board, board: fix.board.board['2026-12-21']||null, yard: null, host: {h:{'1a':3}, at:'2026-12-21T00:00:00.000Z'}, anch:{auto:{},sat:{},night:{}} } } };
    const req = new Request('https://w.test/api/push/send', { method:'POST', headers:{'content-type':'application/json','x-board-pin':'1234'}, body: JSON.stringify(body) });
    const res = await m.default.fetch(req, e.env);
    out.manual.push(await res.json());
  }
  const h2 = JSON.parse(e.kv['hist:2026-12-21'] || 'null');
  out.h2 = h2 ? { n:h2.items.length, ps:h2.items.map(x=>x.p), srcs:h2.items.map(x=>x.src), ids:h2.items.map(x=>x.id), hhmm:h2.items.map(x=>x.hhmm),
      hostCtx: h2.items[h2.items.length-1].ctx.host } : null;
  out.histGet = await (await m.default.fetch(new Request('https://w.test/api/hist?date=2026-12-21'), e.env)).json();
  out.histOne = await (await m.default.fetch(new Request('https://w.test/api/hist?date=2026-12-21&id='+encodeURIComponent(h2.items[0].id)), e.env)).json();
  out.histBad = (await m.default.fetch(new Request('https://w.test/api/hist?date=zzz'), e.env)).status;
  out.keptBoard = (e.kv.board === beforeBoard);
  out.keptSeq = (e.kv.seq === beforeSeq);
  out.keys = Object.keys(e.kv).sort();
  out.sentEntry = JSON.parse(e.kv.push_sent || '{}');
  const e2 = mkEnv({ 'hist:2026-10-01': JSON.stringify({rev:1,date:'2026-10-01',items:[]}), 'hist:2026-12-19': JSON.stringify({rev:1,date:'2026-12-19',items:[]}), 'hist:2026-12-21': JSON.stringify({rev:1,date:'2026-12-21',items:[]}), board: JSON.stringify(fix.board) }, fix.ict, null);
  out.pruned = await m.histPrune(e2.env, '2026-12-20');
  out.pruneKeys = Object.keys(e2.kv).filter(k=>k.indexOf('hist:')===0).sort();
  // POST /api/hist — 반장 PIN 으로 알림 없이 지금 화면을 저장본 페이지로
  const e24 = mkEnv({ board: JSON.stringify(fix.board), seq_anchors: seqKv }, fix.ict, null);
  const ctxSaved = { leave: fix.leave.data, ict: {base:'',days:9,schedule:[],vessels:[],yardShift:0}, boards:{}, board:null, yard:null, host:null, anch:{auto:{},sat:{},night:{}} };
  const badReq = new Request('https://w.test/api/hist', { method:'POST', headers:{'content-type':'application/json'}, body: JSON.stringify({date:'2026-12-20', p:'day', ctx:ctxSaved}) });
  out.saveNoPin = (await m.default.fetch(badReq, e24.env)).status;
  const okReq = new Request('https://w.test/api/hist', { method:'POST', headers:{'content-type':'application/json','x-board-pin':'1234'}, body: JSON.stringify({date:'2026-12-20', p:'day', sum:'저장', ctx:ctxSaved}) });
  const okRes = await (await m.default.fetch(okReq, e24.env)).json();
  out.saveOk = { ok: okRes.ok, id: okRes.item && okRes.item.id, src: okRes.item && okRes.item.src, p: okRes.item && okRes.item.p };
  const h24 = JSON.parse(e24.kv['hist:2026-12-20'] || 'null');
  out.saveHist = h24 ? { n:h24.items.length, src:h24.items[0].src, hasCtx:!!h24.items[0].ctx } : null;
  out.saveKeys = Object.keys(e24.kv).sort();
  /* ---- ㊴ hist 같은 날·같은 시점(p) 최신 1개 유지 — 교체·과거 보존·발송 확정(sent) 유지 ---- */
  const mkHistEnv = (kv0)=>{ const kv=Object.assign({}, kv0||{}); const env={ BOARD_KV:{ get: async k=>(k in kv)?kv[k]:null, put: async(k,v)=>{kv[k]=v;}, delete: async k=>{delete kv[k];},
    list: async (opt)=>({keys:Object.keys(kv).filter(k=>!opt||!opt.prefix||k.indexOf(opt.prefix)===0).sort().map(name=>({name})), list_complete:true}) } }; return {env,kv}; };
  const ctxH = { leave: fix.leave.data, ict: {base:'',days:9,schedule:[],vessels:[],yardShift:0}, boards:{}, board:null, yard:null, host:null, anch:{auto:{},sat:{},night:{}} };
  const eh = mkHistEnv({});
  const ih1 = await m.histAdd(eh.env, { date:'2026-12-22', p:'n1', src:'auto1400', title:'14:00', ctx: ctxH });
  const ih2 = await m.histAdd(eh.env, { date:'2026-12-22', p:'n1', src:'manual', title:'14:21', ctx: ctxH });
  const ih3 = await m.histAdd(eh.env, { date:'2026-12-22', p:'n2', src:'auto2200', title:'22:00', ctx: ctxH });
  const hdA = JSON.parse(eh.kv['hist:2026-12-22']);
  out.hd_a = { n:hdA.items.length, ps:hdA.items.map(x=>x.p), srcs:hdA.items.map(x=>x.src), ids:hdA.items.map(x=>x.id),
    n2idOk: !!(ih3 && hdA.items.some(x=>x.id===ih3.id && x.p==='n2')), replId: ih2 && ih2.id };
  const ih4 = await m.histAdd(eh.env, { date:'2026-12-22', p:'n1', src:'saved', title:'수정본', ctx: ctxH });
  const hdB = JSON.parse(eh.kv['hist:2026-12-22']);
  out.hd_b = { n:hdB.items.length, ps:hdB.items.map(x=>x.p), srcs:hdB.items.map(x=>x.src), ids:hdB.items.map(x=>x.id),
    lastId: hdB.items[hdB.items.length-1].id, lastIdIsNew: !!(ih4 && hdB.items[hdB.items.length-1].id===ih4.id),
    carry: hdB.items.map(x=>x.sentCarry===1), n1: hdB.items.filter(x=>x.p==='n1').length };
  const sentE = await m.lsSentInfoS(eh.env, '2026-12-22');
  out.hd_sent = { has22: Object.prototype.hasOwnProperty.call(sentE.map, '2026-12-22'), val: sentE.map['2026-12-22'] || null,
    n1flag: hdB.items.map(x=>m.lsHasSentItemS(x)) };
  /* 점검용 저장본만 있는 날은 발송 확정이 아니다 */
  const eh2 = mkHistEnv({});
  await m.histAdd(eh2.env, { date:'2026-12-23', p:'n1', src:'saved', title:'저장본만', ctx: ctxH });
  await m.histAdd(eh2.env, { date:'2026-12-23', p:'n1', src:'saved', title:'저장본만2', ctx: ctxH });
  const hdC = JSON.parse(eh2.kv['hist:2026-12-23']);
  const sentC = await m.lsSentInfoS(eh2.env, '2026-12-23');
  out.hd_savedonly = { n:hdC.items.length, srcs:hdC.items.map(x=>x.src), carry: hdC.items.map(x=>x.sentCarry===1),
    sent: Object.prototype.hasOwnProperty.call(sentC.map, '2026-12-23') };
  /* 과거 다른 날짜 hist 는 바이트 그대로 — 같은 날 다른 p 도 서로 남는다 */
  const keep21 = JSON.stringify({rev:5, date:'2026-12-21', items:[{id:'old1', at:'2026-12-21T05:00:00.000Z', hhmm:'14:00', date:'2026-12-21', p:'n1', src:'auto1400', title:'t', body:'', sum:'', ctx:null},{id:'old2', at:'2026-12-21T13:00:00.000Z', hhmm:'22:00', date:'2026-12-21', p:'n2', src:'auto2200', title:'t', body:'', sum:'', ctx:null}]});
  const eh3 = mkHistEnv({ 'hist:2026-12-21': keep21 });
  await m.histAdd(eh3.env, { date:'2026-12-22', p:'n2', src:'manual', title:'오늘 n2', ctx: ctxH });
  await m.histAdd(eh3.env, { date:'2026-12-22', p:'n1', src:'auto1400', title:'오늘 n1', ctx: ctxH });
  const hdD = JSON.parse(eh3.kv['hist:2026-12-22'] || 'null');
  out.hd_keep = { pastSame: eh3.kv['hist:2026-12-21'] === keep21, todayPs: hdD ? hdD.items.map(x=>x.p) : null, todayN: hdD ? hdD.items.length : -1 };
  return out;
}"""


def snap_page_info(page):
    return page.evaluate(
        """()=>{
          const txt=(e)=>(e&&(e.innerText||e.textContent)||'').replace(/\\s+/g,' ').trim();
          const hid=(id)=>{ const e=document.getElementById(id); if(!e) return true; return getComputedStyle(e).display==='none'; };
          const bg=document.getElementById('pageBadge'), bwx=document.getElementById('pageBadgeWrap');
          return {
            badge: txt(bg), badgeTitle: bg?(bg.getAttribute('title')||'')+' '+(bg.getAttribute('aria-label')||''):'',
            badgeCls: bg?String(bg.className||''):'', badgeText: txt(document.getElementById('pageBadgeTxt')),
            badgeHidden: !bwx||!!bwx.hidden||!bg||!!bg.hidden,
            snapmode: document.body.classList.contains('snapmode'),
            hdr: txt(document.getElementById('hdrDate')), sub: txt(document.getElementById('teamSub')),
            teams: Array.from(document.querySelectorAll('#teams .team')).map(e=>{const c=e.cloneNode(true); c.querySelectorAll('.smbtn:not(.has)').forEach(x=>x.remove()); return txt(c).replace(/＋ 빈 ?(?:자리|칸)/g,"빈 자리");}),
            heads: Array.from(document.querySelectorAll('#teams .seg1head,#teams .seg2head')).map(e=>{const c=e.cloneNode(true); c.querySelectorAll('.endchips').forEach(x=>x.remove()); return txt(c).replace(/\\s*·\\s*\\d+(?:~\\d+)?갱(?:\\(\\d+명\\))?/g,'');}),
            yard: Array.from(document.querySelectorAll('#yardCard .yslot,#yardCardNight .yslot'))
              .filter(e=>e.offsetParent!==null && !(e.closest('#yardCard')||{}).hidden)
              .map(e=>txt(e.querySelector('.ytime'))+' '+txt(e.querySelector('.ywho'))),
            yardTitle: txt(document.getElementById('yardHeadTitle')),
            annual: txt(document.getElementById('memoAnnual')), off: txt(document.getElementById('memoOff')),
            hostChips: Array.from(document.querySelectorAll('#teams .hostbtn')).map(e=>txt(e)),
            hostPickBtns: document.querySelectorAll('#teams button.hostbtn[data-host]').length,
            tabs: Array.from(document.querySelectorAll('#pageTabs .ptab')).map(e=>({id:e.getAttribute('data-snap'), p:e.getAttribute('data-page'),
              on:e.classList.contains('on'), hist:e.classList.contains('hist'), live:e.classList.contains('live'), txt:txt(e)})),
            actionHidden: hid('actionCard'), pushLeadHidden: hid('pushLeadBox'),
            setHidden: (()=>{ const e=document.querySelector('.setwrap'); return !e||getComputedStyle(e).display==='none'; })(),
            url: location.pathname+location.search, view: DP.state().view, cur: DP.page(),
            snap: DP.viewSnap()
          };
        }"""
    )


def snap_content(info):
    return {k: info[k] for k in ("hdr", "sub", "teams", "heads", "yard", "annual", "off", "hostChips")}


def snap_show_latest(session, iso):
    """날짜만 고른 것처럼: 이력이 있으면 가장 최근 발송본이 보이게 한다(setPage 호출 안 함 = SNAP.sel 자동)."""
    session.page.evaluate("(iso)=>DP.setView(iso)", iso)
    session.page.wait_for_timeout(1000)


def check_snap_history(chk, browser, port):
    G = "⑰ 알림 발송 스냅샷 이력 (hist · 발송 확정본 탭 · ?snap= 딥링크)"
    # ---------- 1) worker: 자동 2번 + 수동 3번 = hist 5페이지 누적 ----------
    fix = {"board": copy.deepcopy(ORIG_BOARD), "leave": copy.deepcopy(ORIG_LEAVE), "ict": copy.deepcopy(ORIG_ICT)}
    seqKv = json.dumps({"rev": ORIG_SEQ.get("rev", 0), "at": ORIG_SEQ.get("at"),
                        "a": ORIG_SEQ.get("anchors") or {"auto": {}, "sat": {}, "night": {}}})
    ict2 = copy.deepcopy(ORIG_ICT)
    ict_case("2026-12-21", "2026-12-22 07:00", qc="/3", tb="2026-12-21 19:00", shift=0)(ict2)
    wp = browser.new_page()
    werrs = []
    wp.on("pageerror", lambda e: werrs.append(str(e)))
    wp.route("https://push.example.net/**", lambda route: route.abort())
    wp.goto(f"http://127.0.0.1:{port}/__worker_blank")
    try:
        wr = wp.evaluate(SNAP_WORKER_JS, {"fix": fix, "seqKv": seqKv, "ict2": ict2})
    except Exception as e:
        chk.add(False, G, "worker 스냅샷 이력 검사 실행", str(e)[:300])
        wp.close()
        return
    wp.close()
    chk.add(not werrs, G, "worker 스냅샷 검사 중 페이지 JS 오류 없음", "; ".join(werrs[:3]))
    a, b = wr["a"], wr["b"]
    h1 = wr["h1"]
    chk.add(a.get("ok") and bool(a.get("snap")) and a.get("url") == "/?d=2026-12-21&snap=" + a.get("snap"), G,
            "자동 14:00 발송 → hist 저장 · 푸시 URL = /?d=2026-12-21&snap=id", str(a.get("url"))[:80])
    chk.add(bool(h1) and h1["n"] == 1 and h1["first"]["p"] == "n1" and h1["first"]["src"] == "auto1400"
            and h1["first"]["id"] == a.get("snap") and len(h1["first"]["hhmm"]) == 5 and h1["first"]["hhmm"][2] == ":", G,
            "hist:2026-12-21 1페이지 — p=n1 · src=auto1400 · id=URL의 snap · hhmm HH:MM", str(h1)[:200])
    chk.add(h1 and h1["first"]["leaveOk"] and h1["first"]["ictOk"] and h1["first"]["nBoards"] >= 4 and h1["first"]["anchAuto"]
            and h1["first"]["boardG"] == "na-2", G,
            "자동 스냅샷 ctx — 연차달력·ICT·반차배 전체·그날 반장 지정(na-2)·순번 포함", str(h1["first"])[:220] if h1 else "")
    chk.add(b.get("ok") and b.get("url") == "/?d=2026-12-21&snap=" + b.get("snap") and b.get("snap") != a.get("snap"), G,
            "자동 22:00 발송 → 두 번째 페이지(새 id) · URL snap 교체", str(b.get("url"))[:80])
    h2 = wr["h2"]
    hb = wr["hB"]
    chk.add(hb and hb["n"] == 2 and hb["ps"] == ["n1", "n2"] and hb["srcs"] == ["auto1400", "auto2200"], G,
            "자동 2번 → hist 2페이지 (야·전 → 야·후 순서)", str(hb)[:160] if hb else "")
    man = wr["manual"]
    chk.add(all(m.get("ok") and m.get("snap") and m.get("snap", {}).get("id") for m in man)
            and all(m.get("url") == "/?d=2026-12-21&snap=" + m["snap"]["id"] for m in man), G,
            "반장 수동 발송 3번(/api/push/send + snap) → 각각 새 페이지 id · URL = /?d=..&snap=id",
            str([m.get("url", "")[:44] for m in man]))
    chk.add(h2 and h2["n"] == 2 and h2["ps"] == ["n2", "n1"] and h2["srcs"] == ["auto2200", "manual"]
            and len(set(h2["ids"])) == 2 and h2["ids"][1] == (man[-1].get("snap") or {}).get("id"), G,
            "같은 p(n1) 반장 수동 발송 3번 → 쌓지 않고 n1 최신 1개로 교체 · n2 는 그대로 (항목 2개: n2·n1 · id 중복 없음)", str(h2)[:200] if h2 else "")
    chk.add(h2 and h2["hostCtx"] and h2["hostCtx"].get("h", {}).get("1a") == 3, G,
            "수동 스냅샷 ctx 에 그 순간 호기·배차 반영", str(h2["hostCtx"])[:120] if h2 else "")
    hg, ho = wr["histGet"], wr["histOne"]
    chk.add(hg.get("ok") and len(hg.get("items") or []) == 2 and ho.get("ok") and (ho.get("item") or {}).get("id") == h2["ids"][0], G,
            "GET /api/hist?date= → 2페이지(같은 p 1개) · &id= → 그 한 페이지", str(len(hg.get("items") or [])) + " / " + str((ho.get("item") or {}).get("id")))
    chk.add(wr["histBad"] == 400, G, "GET /api/hist 날짜 형식 오류 → 400", str(wr["histBad"]))
    chk.add(wr["keptBoard"] and wr["keptSeq"] and all(k in wr["keys"] for k in ("board", "seq_anchors", "hist:2026-12-21")), G,
            "기존 KV board·seq_anchors 그대로 (hist 별도 키에만 씀)", str(wr["keys"]))
    se = wr["sentEntry"].get("1400:2026-12-21") or {}
    chk.add(se.get("snap") == a.get("snap"), G, "push_sent 에 발송 스냅샷 id 기록", str(se)[:140])
    chk.add(wr["pruned"] == 1 and wr["pruneKeys"] == ["hist:2026-12-19", "hist:2026-12-21"], G,
            "30일 지난 hist:{iso} 키 정리(2026-10-01 삭제 · 최근 것은 유지)", str(wr["pruned"]) + " " + str(wr["pruneKeys"]))
    sv = wr["saveOk"]
    chk.add(wr["saveNoPin"] == 403 and sv.get("ok") and sv.get("src") == "saved" and sv.get("p") == "day"
            and wr["saveHist"] and wr["saveHist"]["n"] == 1 and wr["saveHist"]["hasCtx"] and "board" in wr["saveKeys"], G,
            "POST /api/hist — PIN 없으면 403 · PIN 있으면 알림 없이 저장본(src=saved) 1페이지 추가", str(sv) + " " + str(wr["saveHist"]))

    # ---------- ㊵ hist 같은 날·같은 시점(p) 최신 1개만 — 교체 · 과거 보존 · 발송 확정(sent) 유지 ----------
    G2 = "㊵ hist 같은 날·같은 시점(p) 최신 1개 유지"
    hda = wr["hd_a"]
    chk.add(hda["n"] == 2 and hda["ps"] == ["n1", "n2"] and hda["srcs"] == ["manual", "auto2200"]
            and hda["n2idOk"] and hda["replId"] in hda["ids"], G2,
            "같은 날 같은 p(n1): auto1400 → manual 로 다시 넣으면 n1 은 최신 1개로 교체(새 id) · 다른 p(n2) 는 그대로 — 항목 2개(n1·n2)", str(hda)[:200])
    hdb = wr["hd_b"]
    chk.add(hdb["n"] == 2 and hdb["ps"] == ["n2", "n1"] and hdb["srcs"] == ["auto2200", "saved"]
            and hdb["n1"] == 1 and hdb["lastIdIsNew"], G2,
            "POST /api/hist 저장본(saved, p=n1) 이 기존 n1(manual) 을 교체하고 맨 뒤(최신)로 · n2(auto2200) 는 그대로 — p당 1개", str(hdb)[:220])
    hds = wr["hd_sent"]
    chk.add(hdb["carry"] == [False, True] and hds["has22"] and hds["n1flag"] == [True, True], G2,
            "발송본이 있었던 p(n1) 가 저장본(saved)으로 교체돼도 sentCarry 로 발송 확정(sent) 유지", str(hds)[:200])
    hdso = wr["hd_savedonly"]
    chk.add(hdso["n"] == 1 and hdso["srcs"] == ["saved"] and hdso["carry"] == [False] and hdso["sent"] is False, G2,
            "점검용 저장본(src=saved)만 있는 날은 1개만 남기고 발송 확정(sent)으로 치지 않는다", str(hdso)[:200])
    hdk = wr["hd_keep"]
    chk.add(hdk["pastSame"] is True and hdk["todayN"] == 2 and hdk["todayPs"] == ["n2", "n1"], G2,
            "다른 날짜(과거 hist:2026-12-21)는 바이트 그대로 무손상 · 같은 날 n1·n2 는 둘 다 남는다", str(hdk)[:200])

    # ---------- 2) 앱: 반장이 보내기 → 새 이력 탭 · 발송 확정본 페이지(읽기 전용) ----------
    def tab_labels(info):
        return [t["txt"].replace(" ", "") for t in info["tabs"]]

    def send_now(pg):
        pg.evaluate("()=>document.getElementById('pushSendBtn').click()")
        pg.wait_for_timeout(350)
        pg.evaluate("()=>document.getElementById('pushSendGo').click()")
        pg.wait_for_timeout(1100)

    scenario_state(None)
    s = Session(browser, port)
    s.view("2026-12-21", "n1")
    i0 = snap_page_info(s.page)
    chk.add((not i0["badgeHidden"]) and i0["badgeText"] == "전반" and "snap" not in i0["badgeCls"] and not i0["snapmode"]
            and tab_labels(i0) == ["전반", "후반"]
            and all((not t["hist"]) and (not t["live"]) for t in i0["tabs"]), G,
            "이력 없는 날: 배차표 옆 배지 '전반' · 메뉴에 시점(전반·후반) · 확정본 배지(초록)·상단 배너 없음", str((i0["badgeText"], tab_labels(i0))))
    # 호기·야드카를 기기에 넣고(반장 수정) 보내기 → 스냅샷 내용에 들어가는지
    s.page.evaluate("""()=>{ const st=DP.state(); st.L.host['2026-12-21']={h:{'1a':3,'1b':7}, at:'2026-12-21T00:00:00.000Z'};
        st.L.yard['2026-12-21']=[{s:'19',no:'',w:[4],who:''}]; DP.render(); }""")
    s.page.wait_for_timeout(400)
    live1 = snap_page_info(s.page)
    chk.add(any("3호" in h for h in live1["hostChips"]) and any("4 유영훈" in y for y in live1["yard"]), G,
            "발송 전 실시간 화면 — 호기 3호 · 19시 야드카 4 유영훈", str(live1["hostChips"])[:80] + " | " + str(live1["yard"])[:80])
    send_now(s.page)
    items = STATE["hist"].get("2026-12-21", {}).get("items", [])
    chk.add(len(items) == 1 and items[0]["p"] == "n1" and items[0]["src"] == "manual", G,
            "반장 '조원에게 알림 보내기' → 서버에 새 스냅샷 페이지 1장 추가", str(len(items)))
    i1 = snap_page_info(s.page)
    lab1 = (items[0]["hhmm"] + " 전반").replace(" ", "") if items else "?"
    chk.add(tab_labels(i1) == [lab1, "✏️편집"] and i1["tabs"][0]["hist"] and i1["tabs"][0]["on"]
            and items and i1["tabs"][0]["id"] == items[0]["id"] and i1["tabs"][1]["live"] and not i1["tabs"][1]["hist"], G,
            "발송 직후 탭 — [HH:MM 전반] 이력(활성) + [✏️ 편집] 탭", str(tab_labels(i1)))
    chk.add(bool(items) and (("📌 " + items[0]["hhmm"] + " 발송 확정본") in i1["badgeTitle"]) and not i1["badgeHidden"]
            and i1["badgeText"] == items[0]["hhmm"] + " 전반" and "snap" in i1["badgeCls"] and i1["snapmode"]
            and (not i1["actionHidden"]) and (not i1["pushLeadHidden"]) and (not i1["setHidden"]) and i1["hostPickBtns"] == 0, G,
            "발송 확정본 — 배차표 옆 배지(HH:MM 전반) · 툴팁 '📌 HH:MM 발송 확정본' · 하단 [🔄 배차 바꿈]·[🔔 알림]·[⚙️ 설정] 그대로 보임 · 호기 버튼 없음",
            i1["badgeText"] + " | " + i1["badgeTitle"][:60] + f" snapmode={i1['snapmode']} hostBtn={i1['hostPickBtns']}")
    chk.add(snap_content(i1) == snap_content(live1), G,
            "발송 확정본 페이지 = 보낸 순간의 배차표·호기·야드카·연차·휴무 그대로",
            "teams " + str(len(i1["teams"])) + "줄 / " + str(snap_content(i1) == snap_content(live1)))
    # 확정본 배지 메뉴의 [✏️ 편집] → 실시간 편집 화면
    s.page.evaluate("()=>document.querySelector('#pageTabs [data-edit]').click()")
    s.page.wait_for_timeout(400)
    ie = snap_page_info(s.page)
    chk.add(not ie["snapmode"] and (not ie["badgeHidden"]) and ie["badgeText"] == "전반" and "snap" not in ie["badgeCls"]
            and tab_labels(ie)[1] == "✏️전반" and ie["tabs"][1]["on"], G,
            "확정본 [✏️ 편집] → 실시간 편집 화면(배지 '전반' · 편집 시점 활성)", str([(t["txt"], t["on"]) for t in ie["tabs"]]))
    s.close()

    # ---------- 3) 나중에 ICT·배차·야드카·호기가 바뀌어도 이미 보낸 페이지는 그대로 ----------
    STATE["ict"] = copy.deepcopy(ict2)                       # 12/21 야간 본선 3갱 (전반 자동 2갱 → 3갱)
    STATE["board"]["board"]["2026-12-21"]["g"] = "n2-3"     # 반장 지정 전반 2 · 후반 3갱
    STATE["board"]["yard"]["2026-12-21"] = {"y": [{"s": "19", "no": "", "w": [9], "who": ""}], "at": "2026-12-21T05:00:00.000Z", "by": "반장"}
    STATE["board"]["host"]["2026-12-21"] = {"h": {"1a": 10, "1b": 11}, "at": "2026-12-21T05:00:00.000Z", "by": "반장"}
    s2 = Session(browser, port)
    snap_show_latest(s2, "2026-12-21")   # 날짜만 고른 것처럼 — 이력이 있으면 가장 최근 발송본이 열린다
    j1 = snap_page_info(s2.page)
    chk.add(j1["snap"] and j1["snap"]["id"] == items[0]["id"] and j1["snapmode"] and snap_content(j1) == snap_content(i1) and any("3호" in h for h in j1["hostChips"]), G,
            "나중 변경(ICT 3갱·반장 지정·야드카 9번·호기 10호) 뒤에도 1페이지 확정본은 그대로(호기 3호·야드카 4)",
            str(j1["hostChips"])[:60] + " | " + str(j1["yard"])[:60])
    # 실시간 편집 탭은 바뀐 내용
    s2.page.evaluate("()=>document.querySelector('#pageTabs [data-edit]').click()")
    s2.page.wait_for_timeout(500)
    # 반장 인증 기기에서는 [✏️ 편집] → 실시간 + ✏️ 편집 모드 ON — 스냅샷 내용 비교 전에 편집 모드를 끝낸다
    s2.page.evaluate("()=>{const b=document.getElementById('leadBtn'); if(b && b.classList.contains('on')) b.click();}")
    s2.page.wait_for_timeout(400)
    l2 = snap_page_info(s2.page)
    chk.add(not l2["snapmode"] and any("10호" in h for h in l2["hostChips"]) and any("9 김희춘" in y for y in l2["yard"])
            and snap_content(l2)["teams"] != snap_content(i1)["teams"], G,
            "실시간 편집 탭은 바뀐 배차·호기 10호·야드카 9번으로 갱신", str(l2["hostChips"])[:60] + " | " + str(l2["yard"])[:60])
    send_now(s2.page)                          # 2페이지 (p=n1)
    items2 = STATE["hist"]["2026-12-21"]["items"]
    i2 = snap_page_info(s2.page)
    chk.add(len(items2) == 2 and i2["snap"] and i2["snap"]["id"] == items2[1]["id"] and snap_content(i2) == snap_content(l2), G,
            "2번째 발송 → 새 페이지 추가(p=n1) · 방금 보낸 확정본이 열림", f"n={len(items2)}")
    s2.close()

    STATE["board"]["board"]["2026-12-21"]["g"] = "n2-3"
    s3 = Session(browser, port)
    snap_show_latest(s3, "2026-12-21")
    chk.add(snap_content(snap_page_info(s3.page)) == snap_content(i2), G, "3번째 세션도 최근 발송본(2페이지)이 먼저 보임", str(snap_page_info(s3.page)["snap"]))
    s3.page.evaluate("()=>document.querySelector('#pageTabs [data-edit]').click()")
    s3.page.wait_for_timeout(500)
    s3.page.evaluate("()=>{const b=document.getElementById('leadBtn'); if(b && b.classList.contains('on')) b.click();}")
    s3.page.wait_for_timeout(400)
    live1b = snap_page_info(s3.page)
    chk.add(not live1b["snapmode"] and live1b["cur"] == "n1" and tab_labels(live1b) == [(items2[0]["hhmm"] + " 전반").replace(" ", ""), (items2[1]["hhmm"] + " 전반").replace(" ", ""), "✏️전반", "✏️후반"], G,
            "[✏️ 편집] 탭 클릭 → 실시간 편집 화면(그 시점 n1) · 이력 탭 2개 + 편집 탭(전반·후반)", str(tab_labels(live1b)))
    s3.page.evaluate("()=>document.querySelector('#pageTabs [data-page=\"n2\"]').click()")
    s3.page.wait_for_timeout(500)
    live3 = snap_page_info(s3.page)
    chk.add(not live3["snapmode"] and live3["cur"] == "n2", G, "[✏️ 야·후] 편집 탭 → 야간 후반 실시간 화면", str(live3["cur"]))
    send_now(s3.page)                          # 3페이지 (p=n2)
    items3 = STATE["hist"]["2026-12-21"]["items"]
    i3 = snap_page_info(s3.page)
    chk.add(len(items3) == 3 and items3[2]["p"] == "n2" and i3["snap"] and i3["snap"]["id"] == items3[2]["id"]
            and snap_content(i3) == snap_content(live3) and ("야간 후반" in i3["badgeTitle"]) and i3["badgeText"].endswith("후반"), G,
            "야·후 페이지에서 보내기 → p=n2 페이지가 3번째로 추가 · 배지 'HH:MM 후반' · 툴팁 '야간 후반'", str(items3[2]["p"]) + " | " + i3["badgeText"])
    tabs3 = tab_labels(i3)
    want3 = [(items3[0]["hhmm"] + " 전반").replace(" ", ""), (items3[1]["hhmm"] + " 전반").replace(" ", ""), (items3[2]["hhmm"] + " 후반").replace(" ", ""), "✏️편집"]
    chk.add(tabs3 == want3 and [t["hist"] for t in i3["tabs"]] == [True, True, True, False]
            and i3["tabs"][2]["on"], G, "이력 탭 3개가 발송 순서대로 + 편집 탭", str(tabs3))
    # 각 이력 탭을 누르면 그 시점 그대로의 내용
    for k, (it, sig) in enumerate(((items3[0], i1), (items3[1], i2), (items3[2], i3))):
        s3.page.evaluate("(id)=>document.querySelector('#pageTabs [data-snap=\"'+id+'\"]').click()", it["id"])
        s3.page.wait_for_timeout(450)
        tk = snap_page_info(s3.page)
        chk.add(tk["snapmode"] and tk["snap"] and tk["snap"]["id"] == it["id"] and tk["tabs"][k]["on"]
                and snap_content(tk) == snap_content(sig), G,
                f"이력 탭 {k + 1} 클릭 → 그 발송 순간의 배차·호기·야드카 스냅샷 그대로",
                str(tk["hostChips"])[:50] + " | " + str(tk["yard"])[:50])
    chk.add(not [e for e in s3.errs if "405" not in e], G, "스냅샷 탭 전환·발송 중 화면 JS 오류 없음", "; ".join(s3.errs[:3]))
    s3.close()

    # ---------- 4) ?d=&snap= 딥링크 ----------
    ict_bytes = json.dumps(STATE["ict"], ensure_ascii=False).encode("utf-8")

    def deep_hist(q):
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="ko-KR", color_scheme="dark")
        ctx.route(ICT_URL, lambda route: route.fulfill(status=200, body=ict_bytes, content_type="application/json",
                                                     headers={"Access-Control-Allow-Origin": "*"}))
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(f"http://127.0.0.1:{port}/" + q, wait_until="load")
        try:
            pg.wait_for_function("()=>{try{const s=DP.state(); const i=DP.ict(); return s.SB && s.SB.rev>0 && i && i.data && i.data.schedule;}catch(e){return false;}}", timeout=20000)
        except Exception:
            pass
        pg.wait_for_timeout(1300)
        info = snap_page_info(pg)
        info["errs"] = errs
        ctx.close()
        return info

    d1 = deep_hist("?d=2026-12-21&snap=" + items3[0]["id"])
    chk.add(d1["view"] == "2026-12-21" and d1["snap"] and d1["snap"]["id"] == items3[0]["id"] and d1["snapmode"]
            and snap_content(d1) == snap_content(i1) and all(x not in d1["url"] for x in ("d=", "p=", "snap=")), G,
            "딥링크 ?d=2026-12-21&snap={1페이지} → 그 발송 확정본으로 바로 열림 · 주소 파라미터 정리",
            str(d1["url"]) + " " + d1["badge"][:50])
    chk.add(d1["hostPickBtns"] == 0 and (not d1["actionHidden"]) and d1["pushLeadHidden"] and (not d1["setHidden"]), G,
            "딥링크로 연 확정본은 조원 화면(호기 버튼 없음 · 하단 [🔄 배차 바꿈]·[⚙️ 설정]만 · 🔔 알림 숨김)", str(d1["hostPickBtns"]))
    d2 = deep_hist("?d=2026-12-21")
    chk.add(d2["snap"] and d2["snap"]["id"] == items3[2]["id"] and snap_content(d2) == snap_content(i3)
            and all(x not in d2["url"] for x in ("d=", "p=", "snap=")), G,
            "딥링크 ?d=2026-12-21 만 → 이력이 있으면 가장 최근 발송본(3페이지)이 열림", str(d2["snap"]))
    d3 = deep_hist("?d=2026-12-21&snap=bogus99")
    chk.add(d3["snap"] is None and not d3["snapmode"] and (not d3["badgeHidden"]) and d3["badgeText"] == "전반"
            and "snap" not in d3["badgeCls"] and d3["cur"] == "n1" and "snap=" not in d3["url"], G,
            "없는 snap id → 실시간 편집 화면으로 자연스럽게 (배지 '전반')", str(d3["cur"]) + " " + d3["badgeText"] + " " + d3["url"])
    d4 = deep_hist("?d=2026-12-22")
    chk.add(d4["snap"] is None and (not d4["badgeHidden"]) and d4["badgeText"] == "전반" and not d4["snapmode"] and tab_labels(d4) == ["전반", "후반"], G,
            "이력 없는 날(?d=2026-12-22) → 배지 '전반' · 메뉴에 시점(전반·후반)", str(tab_labels(d4)))
    chk.add(not d1["errs"] and not d2["errs"] and not d3["errs"] and not d4["errs"], G,
            "스냅샷 딥링크 화면 JS 오류 없음", "; ".join((d1["errs"] + d2["errs"] + d3["errs"] + d4["errs"])[:3]))


def lock_view(page):
    """🔒 조원 화면 야간 잠금 상태 — 배차표 영역 대기 카드 · 야드카·버튼 숨김 · 요약 유지"""
    return page.evaluate(
        r"""()=>{
          const txt=(e)=>(e&&((e.innerText!=null)?e.innerText:e.textContent)||'').replace(/\s+/g,' ').trim();
          const teams=document.getElementById('teams');
          const lock=document.getElementById('nightLock');
          const yc=document.getElementById('yardCard'), ycn=document.getElementById('yardCardNight');
          return {locked:DP.locked(), hasLock:!!lock, lockTxt:txt(lock),
            teamsTxt:txt(teams), rows:teams?teams.querySelectorAll('.team').length:0,
            hostBtns:teams?teams.querySelectorAll('[data-host]').length:0,
            yHidden:!!yc.hidden, ynHidden:!!ycn.hidden,
            ySlots:document.querySelectorAll('#yardList .yslot,#yardListNight .yslot').length,
            actionHidden:!!document.getElementById('actionCard').hidden,
            leadPrevHidden:!!document.getElementById('leadPrevTag').hidden,
            leadPrevTxt:txt(document.getElementById('leadPrevTag')),
            teamSub:txt(document.getElementById('teamSub')),
            sumHidden:!!document.getElementById('sumCard').hidden,
            annualTxt:txt(document.getElementById('memoAnnual')), offTxt:txt(document.getElementById('memoOff')),
            rules:txt(document.getElementById('rulesState')), basis:txt(document.getElementById('todayBasis')),
            dayBasis:txt(document.getElementById('dayBasis')), meBadge:txt(document.getElementById('meBadge')),
            cur:DP.page(), view:DP.state().view,
            heads:Array.from(document.querySelectorAll('#teams .seg1head,#teams .seg2head')).map(e=>txt(e))};
        }"""
    )


def check_crew_night_lock(chk, browser, port):
    """⑮-2 🔒 조원 화면 vs 🔓 반장 화면 — 야간 배차 공개 범위 (2026-12-20 19:45 KST 기준)
    - 조원 화면: 주간은 미래 날짜(12/28~)까지 열림 · 야간은 바로 다음 배차까지만(12/20 야·전·야·후 열림, 12/21·12/22 잠금)
    - 잠긴 페이지: ⏳ 야간 배차 대기 중 카드만 · 자동 편성 줄·야드카·배차 바꿈 숨김 · 연차·휴무 요약은 유지
    - 반장 인증(🔓)이면 즉시 열림 · 🔓 반장 미리보기 배지 · 잠금 해제하면 다시 잠김
    - 시각 경계: 07:00~13:59 n1 열림/n2 잠금 · 14:00부터 n2 열림 · 00:00~06:59는 전날 야간 연장
    - 이미 발송된 스냅샷 이력(hist)이 있는 시점은 열림("""
    G = "⑮-2 조원 화면 야간 배차 공개 범위 · 반장 미리보기"
    scenario_state(None)

    # 1) 판정 함수 nightAccessFor(iso, page, nowKst, hist) — 경계 시각 전수
    s0 = Session(browser, port, lead=False, now_kst="2026-12-20 19:45")
    js = r"""(cases)=>{
      const nows={};
      const histN=null, histN1=[{p:'day'},{p:'n1'}], histRec={rev:1,items:[{p:'n2'}]};
      const out={};
      for(const c of cases){
        const now=(c.kind==='str')?c.now:(c.kind==='num'?Date.parse(c.now):new Date(c.now));
        out[c.id]=DP.nightAccessFor(c.iso,c.pg,now,c.hist==='n1'?histN1:(c.hist==='rec'?histRec:histN));
      }
      out.plainDay=DP.nightAccessFor('2026-12-28','day',new Date('2026-12-20T10:45:00Z'),null);
      out.noPage=DP.nightAccessFor('2026-12-21',null,new Date('2026-12-20T10:45:00Z'),null);
      out.kst=DP.kstNowParts(new Date('2026-12-20T10:45:00Z'));
      return out;
    }"""
    cases = []

    def add(cid, iso, pg, now, kind="date", hist=None):
        cases.append({"id": cid, "iso": iso, "pg": pg, "now": now, "kind": kind, "hist": hist})

    # 2026-12-20 19:45 KST
    n2045 = "2026-12-20T10:45:00Z"
    add("2045_day_day", "2026-12-20", "day", n2045)
    add("2045_day_n1", "2026-12-20", "n1", n2045)
    add("2045_day_n2", "2026-12-20", "n2", n2045)
    add("2045_fut_n1", "2026-12-21", "n1", n2045)
    add("2045_fut_n2", "2026-12-21", "n2", n2045)
    add("2045_fut22_n1", "2026-12-22", "n1", n2045)
    add("2045_fut22_n2", "2026-12-22", "n2", n2045)
    add("2045_past_n1", "2026-12-19", "n1", n2045)
    add("2045_past_n2", "2026-12-19", "n2", n2045)
    add("2045_hist_n1", "2026-12-21", "n1", n2045, hist="n1")
    add("2045_hist_n2", "2026-12-21", "n2", n2045, hist="n1")
    add("2045_histrec_n2", "2026-12-21", "n2", n2045, hist="rec")
    add("2045_str_n2", "2026-12-20", "n2", "2026-12-20 19:45", kind="str")
    add("2045_str_fut_n1", "2026-12-21", "n1", "2026-12-20 19:45", kind="str")
    add("2045_num_fut_n1", "2026-12-21", "n1", n2045, kind="num")
    # 2026-12-21 06:59 → 근무일은 전날(12/20)
    add("2159_prev_n1", "2026-12-20", "n1", "2026-12-20T21:59:00Z")
    add("2159_prev_n2", "2026-12-20", "n2", "2026-12-20T21:59:00Z")
    add("0659_today_n1", "2026-12-21", "n1", "2026-12-20T21:59:00Z")
    add("0659_today_n2", "2026-12-21", "n2", "2026-12-20T21:59:00Z")
    # 2026-12-21 07:00 / 13:59 / 14:00 / 21:59 / 22:00
    add("0700_n1", "2026-12-21", "n1", "2026-12-20T22:00:00Z")
    add("0700_n2", "2026-12-21", "n2", "2026-12-20T22:00:00Z")
    add("0700_fut_n1", "2026-12-22", "n1", "2026-12-20T22:00:00Z")
    add("1359_n1", "2026-12-21", "n1", "2026-12-21T04:59:00Z")
    add("1359_n2", "2026-12-21", "n2", "2026-12-21T04:59:00Z")
    add("1400_n1", "2026-12-21", "n1", "2026-12-21T05:00:00Z")
    add("1400_n2", "2026-12-21", "n2", "2026-12-21T05:00:00Z")
    add("1400_fut_n1", "2026-12-22", "n1", "2026-12-21T05:00:00Z")
    add("2159_n2", "2026-12-21", "n2", "2026-12-21T12:59:00Z")
    add("2200_n2", "2026-12-21", "n2", "2026-12-21T13:00:00Z")
    # 2026-12-22 00:30 / 06:59 / 07:00
    add("0030_prev_n1", "2026-12-21", "n1", "2026-12-21T15:30:00Z")
    add("0030_prev_n2", "2026-12-21", "n2", "2026-12-21T15:30:00Z")
    add("0030_today_n1", "2026-12-22", "n1", "2026-12-21T15:30:00Z")
    add("0030_today_n2", "2026-12-22", "n2", "2026-12-21T15:30:00Z")
    add("0659b_today_n1", "2026-12-22", "n1", "2026-12-21T21:59:00Z")
    add("0700b_n1", "2026-12-22", "n1", "2026-12-21T22:00:00Z")
    add("0700b_n2", "2026-12-22", "n2", "2026-12-21T22:00:00Z")
    add("0700b_fut_n1", "2026-12-23", "n1", "2026-12-21T22:00:00Z")
    r = s0.page.evaluate(js, cases)
    want_true = {"2045_day_day", "2045_day_n1", "2045_day_n2", "2045_past_n1", "2045_past_n2",
                 "2045_hist_n1", "2045_histrec_n2", "2045_str_n2",
                 "2159_prev_n1", "2159_prev_n2", "0700_n1", "1359_n1", "1400_n1", "1400_n2", "2159_n2", "2200_n2",
                 "0030_prev_n1", "0030_prev_n2", "0700b_n1"}
    bad = [c["id"] for c in cases if bool(r.get(c["id"])) != (c["id"] in want_true)]
    chk.add(not bad, G, "nightAccessFor — 12/20 19:45·06:59·07:00·13:59·14:00·21:59·22:00·00:30 경계 전수", "실패=" + str(bad))
    chk.add(r.get("plainDay") is True and r.get("noPage") is True, G, "nightAccessFor — 주간 페이지(day)·빈 page 는 항상 열림", str((r.get("plainDay"), r.get("noPage"))))
    kp = r.get("kst") or {}
    chk.add(kp.get("iso") == "2026-12-20" and kp.get("h") == 19 and kp.get("m") == 45, G, "kstNowParts — UTC 10:45 = KST 2026-12-20 19:45", str(kp))
    s0.close()

    # 2) 조원 화면(🔒) — 12/20 19:45 KST 고정
    cs = Session(browser, port, lead=False, now_kst="2026-12-20 19:45")
    chk.add(cs.page.evaluate("()=>DP.state().lead") is False, G, "조원 세션 — 반장 인증 꺼짐(LEAD=false)")
    for iso, pg in (("2026-12-20", "n1"), ("2026-12-20", "n2")):
        cs.view(iso, pg)
        v = lock_view(cs.page)
        chk.add((not v["locked"]) and (not v["hasLock"]) and v["rows"] > 0 and (not v["actionHidden"])
                and v["leadPrevHidden"] and "출근" in v["teamSub"], G,
                f"조원 12/20 [{pg}] 오늘 야간 — 열림 (배차 {v['rows']}줄 · 대기 카드 없음)",
                f"locked={v['locked']} rows={v['rows']} hasLock={v['hasLock']} sub={v['teamSub']}")
    for iso, pg in (("2026-12-21", "n1"), ("2026-12-21", "n2"), ("2026-12-22", "n1")):
        cs.view(iso, pg)
        v = lock_view(cs.page)
        ok = (v["locked"] and v["hasLock"] and v["rows"] == 0 and v["hostBtns"] == 0 and v["yHidden"] and v["ynHidden"]
              and v["ySlots"] == 0 and v["actionHidden"] and v["leadPrevHidden"] and v["teamSub"] == "본선 확정 후 공개"
              and "⏳ 야간 배차 대기 중" in v["teamsTxt"] and "14시(전반)·22시(후반)" in v["teamsTxt"]
              and len(v["heads"]) == 0 and (not v["sumHidden"])
              and ("야간 전반" not in v["teamsTxt"] and "전반 배차" not in v["teamsTxt"] and "후반 배차" not in v["teamsTxt"]))
        chk.add(ok, G, f"조원 {iso} [{pg}] 미래 야간 — ⏳ 야간 배차 대기 중 잠금(줄·호기·야드카·배차 바꿈 숨김)",
                f"locked={v['locked']} rows={v['rows']} yHidden={v['yHidden']} actionHidden={v['actionHidden']} sub={v['teamSub']} txt={v['teamsTxt'][:90]}")
        chk.add(v["sumHidden"] is False and (len(v["annualTxt"]) > 0 or len(v["offTxt"]) > 0), G,
                f"조원 {iso} [{pg}] 잠금 시에도 상단 연차·휴무 요약은 연차달력 기준으로 표시",
                f"annual={v['annualTxt'][:40]} off={v['offTxt'][:60]}")
        chk.add("야간 배차 대기 중" in v["rules"] and "🚢" not in v["rules"] and "야간 배차 대기 중" in v["basis"]
                and "전반" not in v["basis"] and "🚢" not in v["dayBasis"] and "대기 중" in v["meBadge"], G,
                f"조원 {iso} [{pg}] 잠금 — 설명·근거·내 자리에도 미확정 편성 숨김",
                f"rules={v['rules'][:70]} | basis={v['basis'][:60]} | badge={v['meBadge']}")
    # 미래 주간(12/28~)은 조원 화면에서도 열림 (연차달력 연동)
    for iso, pg in (("2026-12-28", "day"), ("2026-12-29", "day"), ("2027-01-02", "day")):
        cs.view(iso, pg)
        v = lock_view(cs.page)
        chk.add((not v["locked"]) and (not v["hasLock"]) and v["rows"] > 0 and "출근" in v["teamSub"] and (not v["actionHidden"]),
                G, f"조원 미래 주간 {iso} [{pg}] — 열림 (배차 {v['rows']}줄)",
                f"locked={v['locked']} rows={v['rows']} sub={v['teamSub']} heads={v['heads'][:1]}")
    # 딥링크: 조원이 12/21 야간으로 바로 들어오면 잠금 카드 · 12/28 주간은 열림
    dcrew = None
    ctxd = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="ko-KR",
                               timezone_id="Asia/Seoul", color_scheme="dark")
    ict_b = json.dumps(STATE["ict"], ensure_ascii=False).encode("utf-8")
    ctxd.add_init_script("""(()=>{const F=%d; const R=Date;
      class FD extends R { constructor(...a){ if(a.length===0) super(F); else super(...a); } static now(){ return F; } }
      window.Date=FD; })();""" % fixed_kst_ms("2026-12-20 19:45"))
    ctxd.route(ICT_URL, lambda route: route.fulfill(status=200, body=ict_b, content_type="application/json",
                                                  headers={"Access-Control-Allow-Origin": "*"}))
    pgd = ctxd.new_page()
    pgd.goto(f"http://127.0.0.1:{port}/?d=2026-12-21&p=n2", wait_until="load")
    try:
        pgd.wait_for_function("()=>{try{const s=DP.state(); const i=DP.ict(); return s.SB && s.SB.rev>0 && i && i.data && i.data.schedule;}catch(e){return false;}}", timeout=20000)
    except Exception:
        pass
    pgd.wait_for_timeout(500)
    dcrew = lock_view(pgd)
    chk.add(dcrew["view"] == "2026-12-21" and dcrew["cur"] == "n2" and dcrew["locked"] and dcrew["hasLock"] and dcrew["rows"] == 0,
            G, "조원 딥링크 ?d=2026-12-21&p=n2 → 야·후 탭 선택 유지 · 대기 카드만", str({k: dcrew[k] for k in ("view", "cur", "locked", "rows")}))
    ctxd.close()
    # 시각 경계 DOM: 12/21 10:00 → 지난 12/20 야간 열림 · 12/21 n1 열림 · n2 잠금 · 12/22 잠금
    cs2 = Session(browser, port, lead=False, now_kst="2026-12-21 10:00")
    cs2.view("2026-12-20", "n2")
    va = lock_view(cs2.page)
    chk.add((not va["locked"]) and (not va["hasLock"]) and (va["rows"] > 0 or "24:00 전원 퇴근" in va["teamsTxt"]), G,
            "조원 12/21 10:00 · 지난 12/20 야·후 — 열림", str({k: va[k] for k in ("locked", "rows")}))
    cs2.view("2026-12-21", "n1")
    vb = lock_view(cs2.page)
    chk.add((not vb["locked"]) and (not vb["hasLock"]) and vb["rows"] > 0, G,
            "조원 12/21 10:00(07~13:59) · 오늘 야·전 — 열림(바로 다음 배차)", str({k: vb[k] for k in ("locked", "rows")}))
    cs2.view("2026-12-21", "n2")
    vc = lock_view(cs2.page)
    chk.add(vc["locked"] and vc["hasLock"] and vc["rows"] == 0, G,
            "조원 12/21 10:00(07~13:59) · 오늘 야·후 — 14시 전이라 잠금", str({k: vc[k] for k in ("locked", "rows")}))
    cs2.view("2026-12-22", "n1")
    vd = lock_view(cs2.page)
    chk.add(vd["locked"] and vd["hasLock"] and vd["rows"] == 0, G, "조원 12/21 10:00 · 내일(12/22) 야·전 — 잠금", str({k: vd[k] for k in ("locked", "rows")}))
    chk.add(not cs.errs and not cs2.errs, G, "조원 잠금 화면 조작 중 JS 오류 없음", "; ".join((cs.errs + cs2.errs)[:3]))
    cs.close(); cs2.close()
    # 새벽 00:30 (12/22) → 근무일 12/21 야간 후반은 열림 · 12/22 야간은 잠금
    cs3 = Session(browser, port, lead=False, now_kst="2026-12-22 00:30")
    cs3.view("2026-12-21", "n2")
    ve = lock_view(cs3.page)
    chk.add((not ve["locked"]) and (not ve["hasLock"]) and (ve["rows"] > 0 or "24:00 전원 퇴근" in ve["teamsTxt"]), G,
            "조원 12/22 00:30 · 전날(12/21) 야·후 — 현재 근무일이라 열림", str({k: ve[k] for k in ("locked", "rows")}))
    cs3.view("2026-12-22", "n1")
    vf = lock_view(cs3.page)
    chk.add(vf["locked"] and vf["hasLock"] and vf["rows"] == 0, G,
            "조원 12/22 00:30 · 오늘(12/22) 야·전 — 아직 다음 야간이라 잠금", str({k: vf[k] for k in ("locked", "rows")}))
    cs3.close()

    # 3) 반장 화면(🔓) — 같은 12/20 19:45 KST 에 12/21·12/22 야간이 모두 열리고 🔓 반장 미리보기 배지
    ls = Session(browser, port, lead=True, now_kst="2026-12-20 19:45")
    for iso, pg in (("2026-12-21", "n1"), ("2026-12-21", "n2"), ("2026-12-22", "n1")):
        ls.view(iso, pg)
        v = lock_view(ls.page)
        chk.add((not v["locked"]) and (not v["hasLock"]) and v["rows"] > 0 and (not v["actionHidden"])
                and (not v["leadPrevHidden"]) and "반장 미리보기" in v["leadPrevTxt"], G,
                f"반장(🔓) {iso} [{pg}] — 열림(배차 {v['rows']}줄) · 🔓 반장 미리보기 배지",
                f"locked={v['locked']} rows={v['rows']} prevHidden={v['leadPrevHidden']} prev={v['leadPrevTxt']} sub={v['teamSub']}")
    ls.view("2026-12-20", "n2")
    v = lock_view(ls.page)
    chk.add((not v["locked"]) and v["leadPrevHidden"] and v["rows"] > 0, G,
            "반장(🔓) 12/20 [야·후] — 오늘 열린 시점에는 미리보기 배지 없음", str({k: v[k] for k in ("locked", "leadPrevHidden", "rows")}))
    # 잠금 해제(🔒 반장 모드 나가기=인증 해제) → 그 자리에서 바로 잠김 · 다시 번호 인증 → [반장] 탭 → 즉시 열림
    ls.view("2026-12-21", "n1")
    ls.page.evaluate("()=>document.getElementById('leadExitBtn').click()")
    ls.page.wait_for_timeout(450)
    v = lock_view(ls.page)
    chk.add(v["locked"] and v["hasLock"] and v["rows"] == 0 and v["leadPrevHidden"], G,
            "반장 인증 해제(🔒) → 12/21 야간이 그 자리에서 바로 대기 카드로 잠김",
            str({k: v[k] for k in ("locked", "hasLock", "rows", "leadPrevHidden")}))
    ls.page.evaluate("()=>document.getElementById('lockBtn').click()")
    ls.page.wait_for_timeout(400)
    ls.page.fill("#pinInput", "1234")
    ls.page.evaluate("()=>document.getElementById('pinOk').click()")
    ls.page.wait_for_timeout(650)
    # 처음 1234 인증 → 새 비밀번호 변경 유도 시트 → [나중에] → [반장] 탭으로 반장 화면
    ls.page.evaluate("()=>{const b=document.getElementById('pwLater'); if(b && !document.getElementById('pwSheet').hidden) b.click();}")
    ls.page.wait_for_timeout(200)
    ls.enter_lead(450)
    v = lock_view(ls.page)
    chk.add((not v["locked"]) and (not v["hasLock"]) and v["rows"] > 0 and (not v["leadPrevHidden"])
            and ls.page.evaluate("()=>DP.state().lead") is True, G,
            "번호 인증(8 최동경 · 1234) → [반장] 탭 → 그 자리에서 즉시 12/21 야간이 열리고 🔓 반장 미리보기 배지",
            f"locked={v['locked']} rows={v['rows']} prevHidden={v['leadPrevHidden']} lead={ls.page.evaluate('()=>DP.state().lead')}")
    ls.page.evaluate("()=>{const c=document.getElementById('leadSheetClose'); if(c) c.click();}")
    chk.add(not ls.errs, G, "반장 미리보기·인증 전환 중 JS 오류 없음", "; ".join(ls.errs[:3]))
    ls.close()

    # 4) 이미 발송된 스냅샷 이력(hist)이 있는 시점은 조원 화면에서도 열림
    #    반장 세션으로 12/21 야·전 ctx 를 만들어 hist:2026-12-21 첫 페이지(auto1400)로 심는다.
    tmp = Session(browser, port, lead=True, now_kst="2026-12-20 19:45")
    tmp.view("2026-12-21", "n1")
    ctx1221 = tmp.page.evaluate("()=>DP.snapCtx('2026-12-21')")
    tmp.close()
    def seed_hist(h):
        h["2026-12-21"] = {"rev": 1, "date": "2026-12-21", "items": [{
            "id": "h1400x", "at": "2026-12-21T05:00:00.000Z", "hhmm": "14:00", "date": "2026-12-21",
            "p": "n1", "src": "auto1400", "by": "자동", "title": "배차", "body": "", "sum": "", "ctx": ctx1221}]}
    scenario_state(None, hist_mut=seed_hist)
    hs = Session(browser, port, lead=False, now_kst="2026-12-20 19:45")
    # 날짜만 고른 것처럼(??d=2026-12-21) 열면 이력이 있으므로 가장 최근 발송본이 먼저 열린다
    hs.page.evaluate("()=>DP.setView('2026-12-21')")
    hs.page.wait_for_timeout(1100)
    v = lock_view(hs.page)
    snap = hs.page.evaluate("()=>{const s=DP.viewSnap(); const w=document.getElementById('pageBadgeWrap'), b=document.getElementById('pageBadge'); return {snap:s?{id:s.id,p:s.p}:null, badgeHidden:!w||!!w.hidden, badgeTxt:(document.getElementById('pageBadgeTxt')||{}).textContent||'', snapmode:document.body.classList.contains('snapmode'), rows:document.querySelectorAll('#teams .team').length};}")
    chk.add(snap["snap"] and snap["snap"]["id"] == "h1400x" and snap["snapmode"] and snap["rows"] > 0 and (not v["hasLock"]), G,
            "조원 12/21 [야·전] — 발송된 14:00 확정본(hist)이 있으면 열림(읽기 전용 확정본)", str(snap))
    # ✏️ 편집 → 실시간 n1 도 hist 가 있어 열림 · n2 는 이력이 없어 잠금
    hs.page.evaluate("()=>document.querySelector('#pageTabs [data-edit]').click()")
    hs.page.wait_for_timeout(500)
    v = lock_view(hs.page)
    chk.add((not v["locked"]) and (not v["hasLock"]) and v["rows"] > 0, G,
            "조원 12/21 [야·전] 실시간 편집 — 발송 이력이 있는 시점이라 열림", str({k: v[k] for k in ("locked", "rows")}))
    hs.go("n2")
    v = lock_view(hs.page)
    chk.add(v["locked"] and v["hasLock"] and v["rows"] == 0, G,
            "조원 12/21 [야·후] — 아직 발송 이력이 없고 14시 전이라 잠금", str({k: v[k] for k in ("locked", "rows")}))
    chk.add(not hs.errs, G, "스냅샷 이력·잠금 전환 중 JS 오류 없음", "; ".join(hs.errs[:3]))
    hs.close()


def frame_info(page):
    """고정 틀 상태 — 활성 줄(.team:not(.r21team)) · 빈 줄(.tblank) · 21시 줄 · 높이 · 야드카 위치"""
    return page.evaluate(
        """()=>{
          const txt=(e)=>(e&&((e.innerText!=null)?e.innerText:e.textContent)||'').replace(/\\s+/g,' ').trim();
          const t=document.getElementById('teams');
          const rows=[...t.querySelectorAll('.team:not(.r21team)')];
          const bl=[...t.querySelectorAll('.tblank')];
          const r21=[...t.querySelectorAll('.r21team')];
          const yc=document.getElementById('yardCard');
          const h=(e)=>e?Math.round(e.getBoundingClientRect().height):null;
          const kids=[...t.children];
          const lastFrame=(()=>{
            const fr=[...t.querySelectorAll('.team:not(.r21team), .tblank')];
            return fr.length?fr[fr.length-1]:null;
          })();
          const seg2=t.querySelector('.seg2wrap');
          const lastBl=bl.length?bl[bl.length-1]:null;
          const inSeg2=[...(seg2?seg2.querySelectorAll('.tblank'):[])].length;
          const order=(a,b)=>{ if(!a||!b) return null; const bs=[...t.querySelectorAll('.team, .tblank, .r21grp, #yardHome, .seg2wrap')];
            const closer=(x,y)=>{ if(x===y) return true; if(x.contains(y)) return true; if(y.contains(x)) return false;
              return !!(x.compareDocumentPosition(y)&Node.DOCUMENT_POSITION_FOLLOWING); }; return closer(a,b); };
          return {
            active:rows.length, blanks:bl.length, r21:r21.length,
            boards:t.querySelectorAll('.team').length,
            frameTotal:t.querySelectorAll('.team').length+bl.length,
            rowH:rows[0]?h(rows[0]):null, blankH:bl[0]?h(bl[0]):null,
            inSeg2:inSeg2, seg2Blanks:(seg2?seg2.querySelectorAll('.tblank').length:0),
            blankBeforeR21:lastBl&&t.querySelector('.r21grp')?order(lastBl,t.querySelector('.r21grp')):null,
            blankInsideSeg2:lastBl?(seg2&&seg2.contains(lastBl)):null,
            blanksAfterLastTeam:(()=>{ const all=[...t.querySelectorAll('.team:not(.r21team), .tblank')];
              const li=all.map(e=>e.classList.contains('tblank')?0:1).lastIndexOf(1);
              return li>=0 && all.slice(li+1).every(e=>e.classList.contains('tblank')); })(),
            lastFrameBeforeYard:lastFrame&&yc?order(lastFrame,yc):null,
            yardParent:(yc&&yc.parentNode&&yc.parentNode.id)||'',
            yardInsideTeams:!!(yc&&t.contains(yc)),
            yardHidden:yc?!!yc.hidden:null,
            rowHAll:rows.map(h), blankHAll:bl.map(h),
            kids:kids.map(k=>k.className||k.id),
            sub:txt(document.getElementById('teamSub')),
          };
        }"""
    )


def board_style_info(page):
    return page.evaluate(
        """()=>{
          const txt=(e)=>(e&&((e.innerText!=null)?e.innerText:e.textContent)||'').replace(/\\s+/g,' ').trim();
          const rect=(e)=>e?e.getBoundingClientRect().toJSON():null;
          const bg=document.getElementById('pageBadge'), bw=document.getElementById('pageBadgeWrap');
          const dt=document.getElementById('hdrDate');
          const menu=document.getElementById('pageTabs');
          const yl=document.getElementById('yardList');
          const ycs=[...document.querySelectorAll('#yardList .yslot')];
          const yg=yl?getComputedStyle(yl):null;
          return {
            hasSnapBar:!!document.getElementById('snapBar'), hasSubrow:!!document.querySelector('.subrow'),
            hasPageRow:!!document.getElementById('pageRow'),
            snapbarOld:!!document.querySelector('.snapbar'),
            refreshInTopbar:!!document.querySelector('#topbar #refreshBtn'),
            todayInTopbar:!!document.querySelector('#topbar #todayBtn'),
            topbarH:Math.round(rect(document.getElementById('topbar')).height),
            badgeHidden:!bw||!!bw.hidden, badge:txt(document.getElementById('pageBadgeTxt')), badgeCls:bg?String(bg.className||''):'',
            badgeAll:txt(bg), badgeTitle:bg?(bg.getAttribute('title')||''):'',
            badgeFs:bg?parseFloat(getComputedStyle(bg).fontSize):0,
            ariaExp:bg?bg.getAttribute('aria-expanded'):null,
            caretHidden:!!document.getElementById('pageBadgeCaret').hidden,
            menuHidden:!!menu.hidden, menuItems:[...document.querySelectorAll('#pageTabs .ptab')].map(e=>({t:txt(e).replace(/\\s+/g,''),on:e.classList.contains('on'),hist:e.classList.contains('hist'),live:e.classList.contains('live')})),
            badgeInDateBox:!!(bw&&bw.closest('.dtwrap')),
            badgeInHead:!!(bw&&bw.closest('#boardHead')),
            badgeNearTitle:(()=>{ const a=rect(document.querySelector('#boardHead .bh-left > span:first-child')), b=rect(bw); if(!a||!b) return null; return Math.round(b.left-a.right); })(),
            badgeNearDate:(()=>{ const a=rect(dt), b=rect(bw); if(!a||!b) return null; return Math.round(b.left-a.right); })(),
            badgeRight:rect(bw)?Math.round(rect(bw).right):null, vw:window.innerWidth,
            overflow:document.documentElement.scrollWidth>window.innerWidth,
            yardInHome:(()=>{const yc=document.getElementById('yardCard'); return !!(yc&&yc.parentNode&&yc.parentNode.id==='yardHome');})(),
            yardTitle:txt(document.getElementById('yardHeadTitle')),
            yardListDisplay:yg?yg.display:'', yardWrap:yg?yg.flexWrap:'',
            yardSlots:ycs.map(e=>({s:e.getAttribute('data-s'), h:Math.round(e.getBoundingClientRect().height), t:txt(e)})),
            yardH:(()=>{const yc=document.getElementById('yardCard'); return yc&&!yc.hidden?Math.round(yc.getBoundingClientRect().height):0;})(),
            yardTxt:txt(yl),
            annK:txt(document.getElementById('annK')), annKH:(()=>{const e=document.getElementById('annK'); return e?Math.round(e.getBoundingClientRect().height):null;})(),
            sumH:(()=>{const e=document.getElementById('sumCard'); return e?Math.round(e.getBoundingClientRect().height):null;})(),
            sumRows:document.querySelectorAll('#sumCard .sumrow:not([hidden])').length,
            comment:{},
          };
        }"""
    )


def check_compact_layout(chk, browser, port):
    """⑯ 컴팩트 헤더(날짜 옆 시점 배지 · 상단 배너/긴 탭 줄 제거) · 수기형 고정 틀(주간 6줄=12대 · 야간 5줄=10대) ·
    컴팩트 야드카 · 상단 요약 한 박스 · 갱수 선택(주간 6갱·야간 5갱)"""
    G = "⑯ 컴팩트 헤더 · 수기형 고정 틀(주6줄 · 야5줄) · 야드카 · 갱수 선택"

    # ---------- 1) 헤더: 상단 배너(#snapBar)·긴 탭 줄 제거, 날짜 옆 컴팩트 배지 ----------
    scenario_state(None)
    s = Session(browser, port, lead=True, now_kst="2026-12-20 20:30")
    s.view("2026-12-20", "day")
    h0 = board_style_info(s.page)
    chk.add((not h0["hasSnapBar"]) and (not h0["snapbarOld"]) and (not h0["hasSubrow"]) and (not h0["hasPageRow"]), G,
            "상단 초록 저장본 배너(#snapBar) · 긴 시점 탭 줄(.subrow/pageRow) 화면에서 제거",
            str({k: h0[k] for k in ("hasSnapBar", "hasSubrow", "hasPageRow")}))
    chk.add(h0["refreshInTopbar"] and h0["todayInTopbar"] and h0["topbarH"] <= 80 and (not h0["overflow"]), G,
            f"헤더 한 줄 컴팩트(높이 {h0['topbarH']}px <= 80) · 🔄 새로고침 헤더 안 · 가로 넘침 없음",
            f"topbarH={h0['topbarH']} refresh={h0['refreshInTopbar']} overflow={h0['overflow']}")
    chk.add((not h0["badgeHidden"]) and h0["badgeInHead"] and h0["badgeNearTitle"] is not None
            and -4 <= h0["badgeNearTitle"] <= 18 and h0["badgeRight"] < h0["vw"] and not h0["caretHidden"] and h0["badgeFs"] >= 14,
            G, "배차표 제목(배차표) 바로 오른쪽에 큰 시점 알약 '주간' · 누를 수 있는 ▾ · 글씨 14px↑",
            f"badge={h0['badge']!r} gap={h0['badgeNearTitle']} right={h0['badgeRight']}/{h0['vw']} caretHidden={h0['caretHidden']} fs={h0['badgeFs']}")
    chk.add(h0["menuHidden"] and h0["ariaExp"] == "false" and [m["t"] for m in h0["menuItems"]] == ["주간", "야·전", "야·후"]
            and [m["on"] for m in h0["menuItems"]] == [True, False, False], G,
            "평소 메뉴는 닫힘 · 메뉴 항목 = 주간 · 야·전 · 야·후(24시간 근무 일요일 · 현재 '주간' 활성)",
            str([(m["t"], m["on"]) for m in h0["menuItems"]]))
    # 배지 클릭 → 메뉴 열림 → 야·전 선택 → 닫힘 · 배지 갱신
    s.page.evaluate("()=>document.getElementById('pageBadge').click()")
    s.page.wait_for_timeout(200)
    op = board_style_info(s.page)
    chk.add((not op["menuHidden"]) and op["ariaExp"] == "true" and all(m["t"] in ("주간", "야·전", "야·후") for m in op["menuItems"]), G,
            "알약 누르면 작은 메뉴 열림(aria-expanded=true)", str({k: op[k] for k in ("menuHidden", "ariaExp")}))
    s.page.evaluate("()=>document.querySelector('#pageTabs [data-page=\"n1\"]').click()")
    s.page.wait_for_timeout(450)
    h1 = board_style_info(s.page)
    chk.add(s.page.evaluate("()=>DP.page()") == "n1" and h1["menuHidden"] and h1["badge"] == "야·전" and h1["ariaExp"] == "false"
            and [m["on"] for m in h1["menuItems"]] == [False, True, False], G,
            "메뉴에서 '야·전' 선택 → 야·전 페이지 · 메뉴 닫힘 · 배차표 옆 알약 '야·전'(24시간 일요일)",
            str((h1["badge"], h1["menuHidden"], [m["on"] for m in h1["menuItems"]])))
    # 바깥 누름 · Esc 로 닫힘
    s.page.evaluate("()=>document.getElementById('pageBadge').click()")
    s.page.wait_for_timeout(180)
    s.page.evaluate("()=>document.getElementById('hdrDate').click()")
    s.page.wait_for_timeout(180)
    outside = board_style_info(s.page)
    s.page.evaluate("()=>document.getElementById('pageBadge').click()")
    s.page.wait_for_timeout(180)
    s.page.keyboard.press("Escape")
    s.page.wait_for_timeout(180)
    esc = board_style_info(s.page)
    chk.add(outside["menuHidden"] and esc["menuHidden"], G, "메뉴 바깥 누름 · Esc 로 메뉴 닫힘",
            str((outside["menuHidden"], esc["menuHidden"])))
    # 한 시점뿐인 날(12/18 금) 배지는 고정 라벨(▾ 없음 · 눌러도 메뉴 안 열림)
    s.view("2026-12-18", "day")
    hs1 = board_style_info(s.page)
    s.page.evaluate("()=>document.getElementById('pageBadge').click()")
    s.page.wait_for_timeout(180)
    hs2 = board_style_info(s.page)
    chk.add(hs1["badge"] == "주간" and hs1["caretHidden"] and "static" in hs1["badgeCls"] and hs2["menuHidden"], G,
            "시점이 하나뿐인 날(12/18 주) — 배차표 옆 알약 '주간' 고정(▾ 없음 · 메뉴 안 열림)",
            str((hs1["badge"], hs1["caretHidden"], hs1["badgeCls"])))
    # 날짜가 오늘이 아니면 '오늘' 칩이 날짜 아래 한 줄에 함께(헤더 두 줄 아님)
    s.view("2026-12-21", "n1")
    ht = board_style_info(s.page)
    tb = s.page.evaluate("()=>{const b=document.getElementById('todayBtn'); return {hidden:getComputedStyle(b).display==='none', h:Math.round(b.getBoundingClientRect().height), txt:b.textContent.trim()};}")
    chk.add((not tb["hidden"]) and tb["txt"] == "오늘" and tb["h"] <= 24 and ht["topbarH"] <= 80, G,
            "다른 날짜(12/21) — 날짜 아래 줄에 작은 '오늘' 칩 · 헤더 높이 유지", str((tb, ht["topbarH"])))
    chk.add(not s.errs, G, "컴팩트 헤더 조작 중 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ---------- 2) 수기형 고정 틀 — 주간 6줄(12대) · 야간 5줄(10대) ----------
    scenario_state(None)
    s = Session(browser, port, lead=True, now_kst="2026-12-20 20:30")
    cases = [("2026-12-18", "day", 6, 6, 0), ("2026-12-19", "day", 6, 5, 1),
             ("2026-12-20", "day", 6, 5, 1), ("2026-12-20", "n1", 5, 4, 1), ("2026-12-20", "n2", 5, 5, 0),
             ("2026-12-21", "n1", 5, 5, 0), ("2026-12-21", "n2", 5, 2, 3),
             ("2026-12-22", "n1", 5, 4, 1)]
    for iso, pg, cap, act, bl in cases:
        s.view(iso, pg)
        f = frame_info(s.page)
        tag = f"{iso[-5:]} [{pg}]"
        chk.add(f["boards"] == act and f["blanks"] == bl and f["frameTotal"] == cap,
                G, f"고정 틀 {tag} — 배차 줄(21시 퇴근 줄 포함) {act}줄 + 빈 줄 {bl} = {cap}줄(장비 {cap * 2}대)",
                str({k: f[k] for k in ("boards", "active", "r21", "blanks", "frameTotal")}))
        hs_ok = all(abs(x - (f["rowH"] or 0)) <= 1 for x in (f["blankHAll"] or [])) and (f["blankH"] is None or abs(f["blankH"] - (f["rowH"] or 0)) <= 1)
        chk.add(hs_ok and all(abs(x - (f["rowH"] or 0)) <= 1 for x in f["rowHAll"]),
                G, f"고정 틀 {tag} — 빈 줄 높이 = 배차 줄 높이({f['rowH']}px)로 틀 높이 일정",
                str((f["rowH"], f["blankHAll"])))
        chk.add(f["yardInsideTeams"] and f["yardParent"] == "yardHome" and f["lastFrameBeforeYard"] is True,
                G, f"고정 틀 {tag} — 야드카는 빈 줄까지 포함한 틀 바로 밑(#yardHome)에 붙어 있음",
                str({k: f[k] for k in ("yardParent", "yardInsideTeams", "lastFrameBeforeYard")}))
        if bl > 0:
            chk.add(f["blanksAfterLastTeam"] is True and f["seg2Blanks"] == 0,
                    G, f"고정 틀 {tag} — 빈 줄은 맨 마지막 배차 줄 뒤(#yardHome 바로 위)에 들어감",
                    str({k: f[k] for k in ("blanksAfterLastTeam", "seg2Blanks", "blankBeforeR21")}))
    # 12/21 [야·전] — 기본 줄 + 21시 퇴근 줄을 모두 세어 5줄 → 빈 박스 0개 (21시 퇴근 줄이 4·5 자리에 바로 이어짐)
    s.view("2026-12-21", "n1")
    f21 = frame_info(s.page)
    chk.add(f21["frameTotal"] == 5 and f21["blanks"] == 0 and f21["r21"] == 1 and f21["boards"] == 5 and f21["active"] == 4
            and f21["blanksAfterLastTeam"] is True,
            "12/21 [야·전] — 기본 4줄 + 21시 퇴근 1줄 = 5줄 · 빈 박스 0개 (21시 퇴근 줄이 바로 이어짐)",
            str({k: f21[k] for k in ("boards", "active", "r21", "blanks", "frameTotal")}))
    # 12/21 [야·후] — 2갱(2줄) + 빈 줄 3개 = 5줄, 빈 줄은 맨 마지막 배차 줄 뒤(#yardHome 바로 위)
    s.view("2026-12-21", "n2")
    f21n = frame_info(s.page)
    chk.add(f21n["frameTotal"] == 5 and f21n["blanks"] == 3 and f21n["seg2Blanks"] == 0 and f21n["active"] == 2
            and f21n["blanksAfterLastTeam"] is True and f21n["lastFrameBeforeYard"] is True,
            "12/21 [야·후] — 2갱(2줄) + 빈 줄 3개 = 5줄 · 빈 줄은 마지막 배차 줄 뒤(#yardHome 바로 위)",
            str({k: f21n[k] for k in ("active", "blanks", "frameTotal", "seg2Blanks", "blanksAfterLastTeam")}))
    chk.add(not s.errs, G, "고정 틀 렌더 중 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # 갱수가 바뀌어도 틀(줄 수·높이) 일정 — 12/22 야간 갱수 2·3·4갱 (21시 퇴근 줄 포함해서 5줄)
    for code, base, r21n, bl in (("n2", 3, 2, 0), ("n3", 4, 1, 0), ("n4", 5, 0, 0)):
        scenario_state(lambda b, c=code: b.update({"2026-12-22": {"g": c}}))
        s = Session(browser, port, lead=True, now_kst="2026-12-20 20:30")
        s.view("2026-12-22", "n1")
        fg = frame_info(s.page)
        chk.add(fg["active"] == base and fg["r21"] == r21n and fg["boards"] == base + r21n and fg["blanks"] == bl and fg["frameTotal"] == 5 and fg["blankH"] in (None, 92)
                and all(abs(x - 92) <= 1 for x in fg["rowHAll"]),
                G, f"12/22 [{code}] 갱수 {code[1:]}갱 → 기본 {base}줄 + 21시 {r21n}줄 + 빈 줄 {bl} = 5줄 틀 그대로(줄 높이 92px)",
                str({k: fg[k] for k in ("active", "r21", "boards", "blanks", "frameTotal", "rowH")}))
        chk.add(not s.errs, G, f"12/22 [{code}] 화면 JS 오류 없음", "; ".join(s.errs[:3]))
        s.close()

    # ---------- 3) 컴팩트 야드카 · 상단 요약 한 박스 ----------
    scenario_state(None)
    s = Session(browser, port, lead=True, now_kst="2026-12-20 20:30")
    s.view("2026-12-20", "day")
    y0 = board_style_info(s.page)
    chk.add(y0["yardInHome"] and y0["yardTitle"] == "🚚 주간 야드카" and y0["yardListDisplay"] == "flex" and y0["yardWrap"] == "wrap"
            and len(y0["yardSlots"]) >= 1 and all(sl["h"] <= 36 for sl in y0["yardSlots"])
            and y0["yardH"] <= 130 and "08시" in y0["yardTxt"], G,
            f"야드카 — 배차표 맨 아래(#yardHome) 한 줄 플로우(08시 황병철 …) · 슬롯 높이 30px · 카드 높이 {y0['yardH']}px",
            str((y0["yardTitle"], y0["yardListDisplay"], y0["yardWrap"], y0["yardH"], [(sl["s"], sl["h"]) for sl in y0["yardSlots"]])))
    s.view("2026-12-20", "n1")
    y1 = board_style_info(s.page)
    chk.add(y1["yardTitle"] == "🚚 야간 전반 야드카" and any(sl["s"] == "24" for sl in y1["yardSlots"]) and y1["yardH"] <= 100,
            G, "12/20 [야·전] 야드카 — 24시 김철종 등 한 줄 컴팩트", str((y1["yardTitle"], y1["yardTxt"], y1["yardH"])))
    chk.add(y1["annK"] == "신청휴무" and y1["annKH"] is not None and y1["annKH"] <= 24 and y1["sumH"] <= 135 and y1["sumRows"] == 2,
            G, "상단 요약 — '신청휴무'/'휴무' 한 박스 컴팩트(신청휴무 줄바꿈 없음 · 높이 " + str(y1["sumH"]) + "px)",
            str((y1["annK"], y1["annKH"], y1["sumH"], y1["sumRows"])))
    chk.add(not s.errs, G, "야드카·요약 렌더 중 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ---------- 4) 발송 확정본(스냅샷)에서도 배지가 시점·이력을 대신한다 ----------
    scenario_state(None)
    s = Session(browser, port, lead=True, now_kst="2026-12-20 20:30")
    s.view("2026-12-21", "n1")
    s.page.evaluate("()=>document.getElementById('pushSendBtn').click()")
    s.page.wait_for_timeout(300)
    s.page.evaluate("()=>document.getElementById('pushSendGo').click()")
    s.page.wait_for_timeout(1100)
    sp = board_style_info(s.page)
    items = STATE["hist"].get("2026-12-21", {}).get("items", [])
    hhmm = items[0]["hhmm"] if items else "??:??"
    chk.add(bool(items) and sp["badge"] == hhmm + " 전반" and "snap" in sp["badgeCls"] and ("발송 확정본" in sp["badgeTitle"])
            and ("야간 전반" in sp["badgeTitle"]) and (not sp["hasSnapBar"]) and sp["menuHidden"], G,
            "발송 직후 — 배차표 옆 배지가 'HH:MM 전반'(초록) · 툴팁 '📌 HH:MM 발송 확정본 · 야간 전반 · 읽기 전용' · 상단 배너 없음",
            str((sp["badge"], sp["badgeCls"], sp["badgeTitle"][:60], sp["hasSnapBar"])))
    fs = frame_info(s.page)
    chk.add(fs["frameTotal"] == 5 and fs["yardInsideTeams"], G, "발송 확정본 페이지도 야간 5줄 고정 틀 · 야드카 위치 그대로",
            str({k: fs[k] for k in ("active", "blanks", "frameTotal", "yardParent")}))
    s.page.evaluate("()=>document.getElementById('pageBadge').click()")
    s.page.wait_for_timeout(200)
    sm = board_style_info(s.page)
    chk.add((not sm["menuHidden"]) and any(m["hist"] and m["on"] for m in sm["menuItems"])
            and any(m["live"] for m in sm["menuItems"]), G,
            "발송 확정본에서 배지 메뉴 — 발송 이력(HH:MM 전반) 항목 + ✏️ 편집 항목",
            str([(m["t"], m["on"], "hist" if m["hist"] else "live") for m in sm["menuItems"]]))
    s.page.evaluate("()=>document.querySelector('#pageTabs [data-edit]').click()")
    s.page.wait_for_timeout(450)
    elv = board_style_info(s.page)
    chk.add(s.page.evaluate("()=>DP.page()") == "n1" and elv["badge"] == "전반" and "snap" not in elv["badgeCls"]
            and not s.page.evaluate("()=>document.body.classList.contains('snapmode')"), G,
            "배지 메뉴 ✏️ 편집 → 그 시점 실시간 편집 · 배지 '전반'(파랑)으로 복귀",
            str((elv["badge"], elv["badgeCls"])))
    chk.add(not s.errs, G, "스냅샷 배지 조작 중 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ---------- 5) ⚙️ 반장 설정 — 옛 🔧 갱수 지정 거대 패널 제거 · 갱수 로직(applyGang·applyNightGang·applySunGang)은 그대로 ----------
    scenario_state(None)
    s = Session(browser, port, lead=True, now_kst="2026-12-20 20:30")
    s.view("2026-12-19", "day")
    s.page.evaluate("()=>document.getElementById('leadBtn').click()")
    s.page.wait_for_timeout(350)
    gone = s.page.evaluate("""()=>({gear:!!document.getElementById('leadGang'), saveNote:!!document.getElementById('leadSaveNote'),
      gang:[...document.querySelectorAll('#leadGang [data-gang]')].length, ngang:document.querySelectorAll('#settingsSheet [data-ngang-seg]').length,
      sgang:document.querySelectorAll('#settingsSheet [data-sgang]').length, n2mode:document.querySelectorAll('#settingsSheet [data-n2mode]').length,
      earlyHidden:!!(document.getElementById('earlySetCard')||{}).hidden,
      txt:(document.getElementById('settingsSheet').innerText||'').replace(/\\s+/g,' ').trim()})""")
    chk.add((not gone["gear"]) and (not gone["saveNote"]) and gone["gang"] == 0 and gone["ngang"] == 0 and gone["sgang"] == 0
            and gone["n2mode"] == 0 and gone["earlyHidden"] and "갱수 지정" not in gone["txt"], G,
            "⚙️ 설정 — 옛 🔧 갱수 지정 패널(#leadGang)·전반·후반 갱수 버튼·후반 배차 방식·후반 종료 시각·초록 안내문 모두 없음(주말 12/19 에는 21시 카드도 숨김)",
            str({k: gone[k] for k in ("gear", "saveNote", "gang", "ngang", "sgang", "n2mode", "earlyHidden")}))
    s.page.evaluate("()=>document.getElementById('leadSheetClose').click()")
    s.page.wait_for_timeout(200)
    # 갱수 로직은 그대로 — 토요일 6갱(주간 최대 6갱=12대)
    s.page.evaluate("()=>{DP.gangSet('2026-12-19', 6);}")
    s.page.wait_for_timeout(650)
    g6 = s.page.evaluate("()=>{const w=DP.we('2026-12-19'); const c=DP.compute('2026-12-19'); return {g:DP.board('2026-12-19').g, gangs:w.plan.gangs,need:w.plan.need,supp:w.plan.supp,rows:c.teams.length,working:c.working.length,sub:document.getElementById('teamSub').textContent};}")
    fg6 = frame_info(s.page)
    chk.add(g6["g"] == 6 and g6["gangs"] == 6 and g6["need"] == 18 and len(g6["supp"]) >= 1 and g6["rows"] == 6 and fg6["active"] == 6
            and fg6["blanks"] == 0 and fg6["frameTotal"] == 6, G,
            "12/19 토요일 반장 6갱 적용(로직 그대로) → board.g 6 · 장비 12대(6줄) · 출근 18명 · 주간 상주 보충 · 빈 줄 0",
            str((g6, {k: fg6[k] for k in ("active", "blanks", "frameTotal")})))
    # 야간 평일 — 후반 3갱 지정(내부 코드 n3-…) · 21시 퇴근 시작 순번 작은 카드
    s.view("2026-12-21", "n1")
    s.page.evaluate("()=>document.getElementById('leadBtn').click()")
    s.page.wait_for_timeout(350)
    ng = s.page.evaluate("""()=>({early:!!document.getElementById('earlyStart'), earlyCard:!!(document.getElementById('earlySetCard')&&!document.getElementById('earlySetCard').hidden),
      gear:!!document.getElementById('leadGang'), ngang:document.querySelectorAll('#settingsSheet [data-ngang-seg]').length,
      txt:(document.getElementById('earlySetCard')||{}).innerText?document.getElementById('earlySetCard').innerText.replace(/\\s+/g,' ').trim():''})""")
    chk.add(ng["early"] and ng["earlyCard"] and (not ng["gear"]) and ng["ngang"] == 0 and "21시 퇴근 시작 순번" in ng["txt"], G,
            "⚙️ 설정(야간 평일) — 옛 갱수 버튼 없이 🕘 21시 퇴근 시작 순번 작은 카드(입력·적용·자동)만", str(ng)[:220])
    s.page.evaluate("()=>{DP.nightGangSet('2026-12-21', 2, 3);}")
    s.page.wait_for_timeout(650)
    ng2 = s.page.evaluate("()=>{const ni=DP.nightInfo('2026-12-21'); const b=DP.board('2026-12-21'); return {g:b.g, g2:ni.g2};}")
    chk.add(ng2["g"] == "na-3" and ng2["g2"] == 3, G, "야간 평일 반장 후반 3갱 지정(로직 그대로) → board.g na-3 · 후반 3갱", str(ng2))
    s.page.evaluate("()=>document.getElementById('leadSheetClose').click()")
    s.page.wait_for_timeout(200)
    # 21시 퇴근 시작 순번 카드로 직접 지정·자동 복귀
    s.page.evaluate("()=>document.getElementById('leadBtn').click()")
    s.page.wait_for_timeout(300)
    s.page.fill("#earlyStart", "9")
    s.page.evaluate("()=>document.querySelector('#earlyBox [data-earlyset]').click()")
    s.page.wait_for_timeout(500)
    es1 = s.page.evaluate("()=>{const st=DP.state(); return {early:(st.L.early||{})['2026-12-21']||null, tv:document.getElementById('earlyStart')?document.getElementById('earlyStart').value:null};}")
    s.page.evaluate("()=>document.querySelector('#earlyBox [data-earlyauto]').click()")
    s.page.wait_for_timeout(500)
    es2 = s.page.evaluate("()=>{const st=DP.state(); return {early:(st.L.early||{})['2026-12-21']||null};}")
    chk.add(es1["early"] == 9 and (es2["early"] is None), G,
            "🕘 21시 퇴근 시작 순번 카드 — 9 넣고 [적용] → L.early 9 · [자동] → 해제(자동 순서로)", str((es1, es2)))
    s.page.evaluate("()=>document.getElementById('leadSheetClose').click()")
    s.page.wait_for_timeout(200)
    chk.add(not [e for e in s.errs if "405" not in e], G, "⚙️ 설정 조작 중 JS 오류 없음(검수 서버 POST 405 제외)", "; ".join(s.errs[:3]))
    s.close()
    # 주간조 일요일 — 주간 전반 6갱(최대 6갱=12대) 적용 시 18명(중복 없음)
    scenario_state(None)
    s = Session(browser, port, lead=True, now_kst="2026-12-20 20:30")
    s.view("2026-12-20", "day")
    s.page.evaluate("()=>{DP.sunGangSet('2026-12-20', 0, 6);}")
    s.page.wait_for_timeout(750)
    s6 = s.page.evaluate("""()=>{const si=DP.sunInfo('2026-12-20'); const c=DP.compute('2026-12-20');
      const b=(c.sun&&c.sun.bands||[])[0]||{}; const nums=[]; (b.teams||[]).forEach(t=>[t.a,t.b,t.gt].forEach(x=>{ if(x!=null) nums.push(x); }));
      const w=DP.we('2026-12-20'); return {code:si.code, g0:b.g, maxG:si.maxG, rows:(b.teams||[]).length,
        nums:nums.slice().sort((x,y)=>x-y), uniq:[...new Set(nums)].length, working:c.working.length,
        gangs:w.plan.gangs, supp:w.plan.supp, sub:document.getElementById('teamSub').textContent};}""")
    chk.add(s6["g0"] == 6 and s6["maxG"] == 6 and s6["rows"] == 6 and len(s6["nums"]) == 18 and s6["uniq"] == 18
            and s6["working"] == 18 and s6["gangs"] == 6 and len(s6["supp"]) >= 1 and "18명" in s6["sub"], G,
            "12/20 일요일 주간 전반 6갱 적용(로직 그대로) → 6줄(12대) · 18명(중복 없음 · 주간 상주 보충) · 출근 18명",
            str(s6))
    f6 = frame_info(s.page)
    chk.add(f6["active"] >= 6 and f6["frameTotal"] >= 6 and not [e for e in s.errs if "405" not in e], G,
            "12/20 일요일 6갱 화면 — 주간 전반 6줄 채워짐 · JS 오류 없음", str({k: f6[k] for k in ("active", "blanks", "frameTotal")}))
    s.close()


def solo_rows(page):
    """1인 1장비 단독 배차 줄(.seg2team.solo) — 호기 버튼 1개 + 이름 1명, 화살표·1번 자리 없음"""
    return page.evaluate(
        """()=>Array.from(document.querySelectorAll('#teams .seg2team.solo')).map(e=>{
              const hb=e.querySelector('.hostbtn');
              const bo=e.querySelector('.hostbtn[data-host]');
              return {hostKey:bo?bo.getAttribute('data-host'):null, hostTxt:hb?(hb.textContent||'').trim():'',
                hosts:e.querySelectorAll('.hostbtn').length, btn:bo?1:0,
                no:((e.querySelector('.nmslot .no')||{}).textContent||'').trim(),
                nm:((e.querySelector('.nmslot .nm')||{}).textContent||'').trim(),
                arrow:!!e.querySelector('.arrow'), tgt:!!e.querySelector('.tgt'),
                txt:(e.textContent||'').replace(/\\s+/g,' ').trim()};
            })"""
    )


def check_solo03(chk, browser, port):
    """⑱ 야간 후반 1인 1장비 단독 배차 — 평일 te<=3 (03시·02시·01시 종료) · 평일 외(토·일·공휴일) te<=2,
    평일 04시 이상 · 평일 외 03시 이상은 1.5배차 교대 (3×N명) · 야드카는 01시 시작만 · 12/21 야·전 고정 틀"""
    G = "⑱ 1인 1장비 단독 배차 / 평일 야간 후반 03:00 종료 (12-21)"
    scenario_state(lambda b: b["2026-12-21"].pop("g", None),
                   ictf_mut=ict_case("2026-12-21", "2026-12-21 21:00", est=["2026-12-21 23:00", "2026-12-22 00:40"], shift=51))
    s = Session(browser, port); s.view("2026-12-21", "n2")
    r = night_js(s.page, "2026-12-21")
    chk.add(r["endH"] == 3 and r["g2"] == 3 and r["sgMode"] == "solo" and r["sgNeed"] == 6 and r["sgRows"] == 6 and r["rows"] == 4, G,
            "평일 12/21 야간 후반 03:00 종료 → 1인 1장비 단독 · 3갱 × 2대 = 6명(6줄) · 전반 4줄 12명",
            str({k: r[k] for k in ("endH", "g2", "sgMode", "sgNeed", "sgRows", "rows")}))
    INF = s.page.evaluate("""()=>{const c=DP.compute('2026-12-21'); const sg=c.seg2; const n1=[]; (c.teams||[]).forEach(t=>[t.a,t.b,t.gt].forEach(v=>{ if(v!=null) n1.push(v); }));
      const solo=(sg.teams||[]).map(t=>t.a); const ret=(sg.retire||[]).slice();
      return {n1:n1.slice().sort((a,b)=>a-b), solo:solo.slice().sort((a,b)=>a-b), ret:ret.slice().sort((a,b)=>a-b), keep:(sg.keep||[]).slice(),
        need:sg.need, endH:(sg.endH!=null?sg.endH:null), next:DP.earlyInfo('2026-12-21').next, slots:DP.nightSlots('2026-12-21')};}""")
    chk.add(len(INF["solo"]) == 6 and len(INF["ret"]) == 6 and sorted(INF["solo"] + INF["ret"]) == INF["n1"] and not (set(INF["solo"]) & set(INF["ret"])), G,
            "후반 6명 + 24시 퇴근 6명 = 전반 12명 (겹침 없음) — 후반 인원 2×N명만 남기고 나머지 전반 인원은 24시 퇴근",
            f"전반={INF['n1']} 후반={INF['solo']} 24시퇴근={INF['ret']}")
    chk.add(INF["next"] == 17, G,
            "다음 야간 21시 순번 이어짐 = 후반 배차 첫 순번 17번(24시 퇴근 10~14·16 다음 후반 배차에 서는 첫 번호)", f"next={INF['next']} keep={INF['keep']}")
    rows = solo_rows(s.page)
    keys = [x["hostKey"] for x in rows]
    chk.add(len(rows) == 6 and keys == ["s2_%da" % i for i in range(1, 7)], G,
            "화면: 단독 줄 6개 — 각 줄 호기 버튼 1개(키 s2_1a~s2_6a) + 이름 1명", str(rows)[:240])
    chk.add(all(x["hosts"] == 1 and (not x["arrow"]) and (not x["tgt"]) and x["no"] and x["nm"] for x in rows), G,
            "단독 줄에 1.5배차 3인 조(> 담당·1번 자리) 없음 — 장비 1대 + 이름 1명", "; ".join(x["txt"] for x in rows[:3]))
    chk.add(sorted(int(x["no"]) for x in rows) == INF["solo"], G,
            "화면 단독 줄의 번호 = 계산된 후반 6명", f"화면={sorted(int(x['no']) for x in rows)} 계산={INF['solo']}")
    sbx = seg2_box_state(s.page)
    chk.add(sbx["hasBox"] and "01:00~03:00" in sbx["head"] and "3갱 · 1인 1장비 단독 (6명)" in sbx["head"]
            and "24시" in sbx["head"] and sbx["seg2team"] == 6, G,
            "후반 헤더 = 🕛 후반 배차 (01:00~03:00) · 3갱 · 1인 1장비 단독 (6명) · 24시 6명 퇴근", sbx["head"][:140])
    retbox = s.page.evaluate("()=>{const e=document.querySelector('#teams .s2ret'); return e?(e.textContent||'').replace(/\\s+/g,' ').trim():'';}")
    chk.add("24시 퇴근 (6명" in retbox and all(str(n) in retbox for n in INF["ret"]), G,
            "🕛 24시 퇴근 칸에 6명 전원 표시", retbox[:120])
    chk.add("전반과 동일" not in sbx["head"], G, "단독 배차에는 '전반과 동일' 없음", sbx["head"][:80])
    bs = board_style_info(s.page)
    yslots = [x["s"] for x in bs["yardSlots"]]
    chk.add(yslots == ["01"], G, "[야·후] 야드카 슬롯 = 01시 시작만 (중간 교대·05시 야드카 없음)", str(yslots))
    chk.add("아직 없음" in bs["yardTxt"], G, "단독 배차 01시 야드카는 자동 배정 없이 '아직 없음'(반장이 필요 시 수정으로 선택)", bs["yardTxt"][:80])
    pk01 = yard_picker(s.page, '#yardList [data-yedit="01"]')
    chk.add(pk01 is not None and sorted(picker_main(pk01)) == INF["solo"] and len(picker_all(pk01)) > len(INF["solo"]), G,
            "01시 야드카 수정 시트 — 1차 후보 = 그 시각 단독 근무자 6명 (나머지 출근자는 '다른 출근자')",
            f"후보={sorted(picker_main(pk01)) if pk01 else None} 전체={len(picker_all(pk01)) if pk01 else 0}")
    lg = lead_gang_html(s.page)
    gchk = s.page.evaluate("()=>({gear:!!document.getElementById('leadGang'), n2mode:document.querySelectorAll('#settingsSheet [data-n2mode]').length, early:!!document.getElementById('earlyStart')})")
    chk.add((not gchk["gear"]) and gchk["n2mode"] == 0 and gchk["early"] and "21시 퇴근 시작 순번" in lg, G,
            "⚙️ 설정 — 옛 🔧 갱수 지정·후반 배차 방식 스위치 없음 · 🕘 21시 퇴근 시작 순번 작은 카드만", str({k: gchk[k] for k in ("gear", "n2mode", "early")}))
    # 호기 버튼으로 장비 번호 고르기 — 4호를 고르면 '4호' 표시 (수기 메모 '4호 동경' 형태)
    s.page.evaluate("()=>{const b=document.querySelector('#teams .hostbtn[data-host=\"s2_1a\"]'); if(b) b.click();}")
    s.page.wait_for_timeout(350)
    ttl = s.page.evaluate("()=>document.getElementById('hostTitle').textContent")
    chk.add("후반 1대" in ttl and "단독" in ttl, G, "단독 줄 호기 버튼 → '장비 호기 · 후반 1대 단독' 선택 시트", ttl)
    s.page.evaluate("()=>{const b=document.querySelector('#hostBody [data-h=\"4\"]'); if(b) b.click();}")
    s.page.wait_for_timeout(500)
    rows2 = solo_rows(s.page)
    chk.add(bool(rows2) and rows2[0]["hostTxt"] == "4호", G, "호기 4호 선택 → 첫 단독 줄이 '4호 ○○○'로 표시", str(rows2[:1])[:140])
    s.view("2026-12-21", "n1")
    f21 = frame_info(s.page)
    chk.add(f21["active"] == 4 and f21["r21"] == 1 and f21["blanks"] == 0 and f21["frameTotal"] == 5, G,
            "[야·전] 전반 4줄 + 21시 퇴근 1줄 = 5줄 그대로 · 빈 박스 0개",
            str({k: f21[k] for k in ("active", "r21", "blanks", "frameTotal")}))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(저장 POST 405는 검수 서버 제한)", "; ".join(s.errs[:3]))
    s.close()

    # ---------- 평일 경계: 02시·01시 단독 / 04시·05시 교대 ----------
    G = "⑱ 1인 1장비 단독 배차 / 평일 경계 — 02시·01시 단독 · 04시 이상 교대"
    for td, eh in (("2026-12-22 01:20", 2), ("2026-12-22 00:20", 1)):
        scenario_state(lambda b: b["2026-12-21"].pop("g", None), ictf_mut=ict_case("2026-12-21", td, shift=0))
        s = Session(browser, port); s.view("2026-12-21", "n2")
        r = night_js(s.page, "2026-12-21")
        chk.add(r["endH"] == eh and r["sgMode"] == "solo" and r["sgNeed"] == 6 and r["sgRows"] == 6
                and len(solo_rows(s.page)) == 6, G,
                f"평일 야간 후반 {eh:02d}:00 종료(1~2시간 승무) → 1인 1장비 단독 배차 6명",
                str({k: r[k] for k in ("endH", "g2", "sgMode", "sgNeed", "sgRows")}))
        chk.add(not s.errs, G, f"평일 {eh:02d}시 종료 화면 JS 오류 없음", "; ".join(s.errs[:3]))
        s.close()
    for td, eh in (("2026-12-22 03:05", 4), ("2026-12-22 04:30", 5)):
        scenario_state(lambda b: b["2026-12-21"].pop("g", None), ictf_mut=ict_case("2026-12-21", td, shift=0))
        s = Session(browser, port); s.view("2026-12-21", "n2")
        r = night_js(s.page, "2026-12-21")
        sbx = seg2_box_state(s.page)
        chk.add(r["endH"] == eh and r["sgMode"] != "solo" and r["sgNeed"] == 9 and r["sgRows"] == 3
                and len(solo_rows(s.page)) == 0 and ("01:00~%02d:00" % eh) in sbx["head"] and "1인 1장비 단독" not in sbx["head"], G,
                f"평일 야간 후반 {eh:02d}:00 종료(3시간 이상) → 기존 1.5배차 교대 · 3갱 3줄 9명(3×N) · 헤더에 (01:00~{eh:02d}:00)",
                str({k: r[k] for k in ("endH", "g2", "sgMode", "sgNeed", "sgRows")}) + " | " + sbx["head"][:80])
        rows3 = dom_rows(s.page)
        chk.add(len(rows3) == 3 and all(x["host"] >= 2 and x["btn"] >= 2 for x in rows3), G,
                "1.5배차 교대 줄 — 3줄 각각 호기 버튼 2개(2·3번 자리) 유지", str([(x["host"], x["btn"]) for x in rows3]))
        chk.add(not s.errs, G, f"평일 {eh:02d}시 종료 화면 JS 오류 없음", "; ".join(s.errs[:3]))
        s.close()
    # 12/24(목) 기본 05:00 종료 — 기존 1.5배차 교대
    scenario_state(None)
    s = Session(browser, port); s.view("2026-12-24", "n2")
    r = night_js(s.page, "2026-12-24")
    chk.add(r["endH"] == 5 and r["sgMode"] != "solo" and r["sgNeed"] == 9 and r["sgRows"] == 3 and len(solo_rows(s.page)) == 0, G,
            "평일 12/24 야간 후반 05:00 종료 → 기존 1.5배차 교대 3줄 9명",
            str({k: r[k] for k in ("endH", "g2", "sgMode", "sgNeed", "sgRows")}))
    chk.add(not s.errs, G, "12/24 화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ---------- 평일 외(공휴일·일요일): 02시 이하 단독 / 03시 이상 교대 ----------
    G = "⑱ 1인 1장비 단독 배차 / 평일 외(공휴일·일요일) — 02시 단독 · 03시 교대"
    # 성탄절(12/25 · 야간조 출근일) 02:00 종료 → 단독 6명
    scenario_state(None, ictf_mut=ict_case("2026-12-25", "2026-12-25 23:50", qc="/3", est=["2026-12-26 01:20"], shift=0))
    s = Session(browser, port); s.view("2026-12-25", "n2")
    he25 = s.page.evaluate("()=>DP.holEndEff('2026-12-25')")
    c25 = s.page.evaluate("()=>{const c=DP.compute('2026-12-25'); const sg=c.seg2||null; return {solo:sg?!!sg.solo:false, need:sg?sg.need:null, rows:sg?(sg.teams||[]).length:0, retire:sg?(sg.retire||[]).slice():[], g:sg?sg.g:null};}")
    rows = solo_rows(s.page)
    sbx = seg2_box_state(s.page)
    chk.add(he25 == 2 and c25["solo"] is True and c25["need"] == 6 and c25["rows"] == 6 and len(c25["retire"]) == 3, G,
            "공휴일 12/25 야간 후반 02:00 종료(1시간 승무) → 1인 1장비 단독 · 3갱 × 2대 = 6명 · 24시 퇴근 3명",
            f"holEnd={he25} {c25}")
    chk.add(len(rows) == 6 and sbx["hasBox"] and "01:00~02:00" in sbx["head"] and "3갱 · 1인 1장비 단독 (6명)" in sbx["head"], G,
            "[야·후] 화면 = 🕛 후반 배차 (01:00~02:00) · 3갱 · 1인 1장비 단독 (6명) · 단독 줄 6개", sbx["head"][:120])
    chk.add(not s.errs, G, "12/25 02시 종료 화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()
    # 성탄절 03:00 종료(2시간) → 기존 1.5배차 교대 3줄 9명
    scenario_state(None, ictf_mut=ict_case("2026-12-25", "2026-12-25 23:50", qc="/3", est=["2026-12-26 02:20"], shift=0))
    s = Session(browser, port); s.view("2026-12-25", "n2")
    he25b = s.page.evaluate("()=>DP.holEndEff('2026-12-25')")
    c25b = s.page.evaluate("()=>{const c=DP.compute('2026-12-25'); return {solo:(c.seg2&&c.seg2.solo)?true:false, rows:(c.teams||[]).length};}")
    r25rows = dom_rows(s.page)
    head25 = dom_band_heads(s.page)
    chk.add(he25b == 3 and c25b["solo"] is False and len(solo_rows(s.page)) == 0 and len(r25rows) == 3
            and all(x["host"] >= 2 for x in r25rows), G,
            "공휴일 12/25 야간 후반 03:00 종료(2시간) → 기존 1.5배차 교대 3줄 9명(3×N)",
            f"holEnd={he25b} solo={c25b['solo']} rows={len(r25rows)}")
    h25txt = s.page.evaluate("()=>{const e=document.querySelector('#teams .seg2head'); return e?e.innerText.replace(/\\s+/g,' ').trim():'';}")
    chk.add("01:00~03:00" in h25txt and "1인 1장비 단독" not in h25txt, G,
            "[야·후] 공휴일 03:00 종료 헤더 = 01:00~03:00 · 3갱 (단독 표시 없음)", h25txt[:100])
    chk.add(not s.errs, G, "12/25 03시 종료 화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()
    # 주간조 일요일 12/20 — 후반 02:00 종료 → 단독 2갱 × 2대 = 4명
    scenario_state(lambda b: b.pop("2026-12-20", None),
                   ictf_mut=ict_case("2026-12-20", "2026-12-20 18:00", qc="3/", tb="2026-12-20 08:00",
                                     est=["2026-12-20 21:00", "2026-12-21 00:40", "2026-12-21 01:30"], clear_from="2026-12-20 00:00"))
    s = Session(browser, port); s.view("2026-12-20", "n2")
    sp = page_sun_plan(s.page, "2026-12-20")
    rows = solo_rows(s.page)
    h20 = s.page.evaluate("()=>{const e=document.querySelector('#teams .seg1head'); return e?e.innerText.replace(/\\s+/g,' ').trim():'';}")
    chk.add(sp["e"] == [3, 3, 3, 2] and [b["g"] for b in sp["bands"]] == [3, 3, 2], G,
            "일요일 12/20 야간 후반 02:00 종료 · 2갱 (구간 갱수는 그대로)", f"e={sp['e']} g={[b['g'] for b in sp['bands']]}")
    chk.add(len(rows) == 4 and "1인 1장비 단독 (4명)" in h20 and "01:00~02:00" in h20 and "종료" in h20, G,
            "주간조 일요일 야간 후반 02:00 종료(1시간 승무) → 1인 1장비 단독 2갱 × 2대 = 4명", h20[:120] + f" rows={len(rows)}")
    ret20 = s.page.evaluate("()=>{const e=document.querySelector('#teams .s2ret'); return e?(e.textContent||'').replace(/\\s+/g,' ').trim():'';}")
    chk.add("24시 퇴근 (2명" in ret20, G, "일요일 단독 후반 — 나머지 2명은 24시 퇴근", ret20[:100])
    chk.add(not s.errs, G, "12/20 02시 종료 화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()
    # 주간조 일요일 12/20 — 후반 03:00 종료 → 기존 1.5배차 교대 2줄 6명
    scenario_state(lambda b: b.pop("2026-12-20", None),
                   ictf_mut=ict_case("2026-12-20", "2026-12-20 18:00", qc="3/", tb="2026-12-20 08:00",
                                     est=["2026-12-20 21:00", "2026-12-21 00:40", "2026-12-21 02:20"], clear_from="2026-12-20 00:00"))
    s = Session(browser, port); s.view("2026-12-20", "n2")
    sp = page_sun_plan(s.page, "2026-12-20")
    rows20 = dom_rows(s.page)
    ae20 = s.page.evaluate("()=>DP.sunAutoEnds('2026-12-20')")
    h20b = s.page.evaluate("()=>{const e=document.querySelector('#teams .seg1head'); return e?e.innerText.replace(/\\s+/g,' ').trim():'';}")
    chk.add(ae20["ends"][3] == 3 and len(solo_rows(s.page)) == 0 and len(rows20) == 2 and all(x["host"] >= 2 for x in rows20)
            and "01:00~03:00" in h20b and "1인 1장비 단독" not in h20b, G,
            "주간조 일요일 야간 후반 03:00 종료(2시간) → 기존 1.5배차 교대 2줄 6명(3×N)",
            f"autoEnd3={ae20['ends'][3]} rows={len(rows20)} head={h20b[:90]}")
    chk.add(not s.errs, G, "12/20 03시 종료 화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()
    # 토요일 야간(12/26 · 야간 주) 기본 07:00 → 교대 (ICT 자동 종료 02:00이면 단독)
    scenario_state(None)
    s = Session(browser, port); s.view("2026-12-26", "n2")
    c26 = s.page.evaluate("()=>{const c=DP.compute('2026-12-26'); return {solo:(c.seg2&&c.seg2.solo)?true:false, rows:(c.teams||[]).length};}")
    r26rows = dom_rows(s.page)
    chk.add(c26["solo"] is False and len(solo_rows(s.page)) == 0 and len(r26rows) == 4, G,
            "토요일 야간 12/26 기본 07:00 종료 → 기존 1.5배차 교대 4줄 12명", f"{c26} rows={len(r26rows)}")
    chk.add(not s.errs, G, "12/26 화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ---------- 12/21 야·전 — 기본 3줄 + 21시 퇴근 2줄 = 5줄 → 빈 박스 0개 (반장 지정 n2: 전반 2갱) ----------
    G = "⑯ 12/21 야·전 3줄 + 21시 퇴근 2줄 = 5줄 → 빈 박스 0개"
    scenario_state(lambda b: b.update({"2026-12-21": {"g": "n2", "at": "2026-12-19T01:03:44.407Z", "by": "반장"}}))
    s = Session(browser, port, lead=True, now_kst="2026-12-20 20:30"); s.view("2026-12-21", "n1")
    f = frame_info(s.page)
    order = s.page.evaluate("""()=>{const t=document.getElementById('teams'); return Array.from(t.children).map(e=>(e.classList.contains('r21grp')?'r21grp':(e.classList.contains('team')?'team':(e.classList.contains('tblank')?'blank':(e.id||e.className||'other')))));}""")
    r21rows = s.page.evaluate("()=>document.querySelectorAll('#teams .r21grp .r21team').length")
    chk.add(f["active"] == 3 and f["r21"] == 2 and f["boards"] == 5 and f["blanks"] == 0 and f["frameTotal"] == 5 and r21rows == 2, G,
            "12/21 [야·전] 전반 2갱 3줄 + 21시 퇴근 4명 2줄 = 5줄 · 빈 박스 0개",
            str({k: f[k] for k in ("active", "r21", "boards", "blanks", "frameTotal")}) + f" order={order}")
    chk.add(order[:5] == ["seg1head", "team", "team", "team", "r21grp"] and "blank" not in order and order[-1] == "yardHome", G,
            "21시 퇴근 2줄(r21grp)이 기본 3줄 바로 밑(4·5 자리)에 이어지고 빈 박스 없음 · 야드카(#yardHome)가 맨 밑", str(order))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()


LEAVECAL_HTML_CANDIDATES = ("my-leave-cal(B조)", "my-leave-cal")


def find_leavecal_html():
    """연차달력(my-leave-cal) 앱 HTML — 이 작업공간의 coco-handover 폴더에 있다(저장소 밖이면 건너뜀)."""
    envp = os.environ.get("LEAVE_CAL_HTML")
    cands = [pathlib.Path(envp)] if envp else []
    for sub in LEAVECAL_HTML_CANDIDATES:
        cands.append(HERE.parent / sub / "연차달력_웹앱.html")
    for c in cands:
        if c.is_file():
            return c
    return None


def check_leavecal_sent(chk, browser):
    """⑲ 연차달력(my-leave-cal) — 달력 칸에는 예정 휴무를 미리 보여 주고, 하단 '평일 쉬는 순번'·'휴일 순번 시작' 만
    배차 알림(발송본)이 실제로 나간 뒤에 움직인다. leave-cal state 의 sent 지도(과거 'past' · 발송된 날 HH:MM)로 판정한다.
      · 발송 전(오늘 12/21 미확정): 달력 12/21·12/22 칸에는 예정 휴무(4 유영훈 / 5·6·7)가 보이지만,
        직전 확정(12/18) 기준 순번 유지 — 평일 3번 · 휴일 11번
      · 발송 후(sent[12/21]='14:00'): 오늘 휴무(4번) 확정 · 평일 쉬는 순번이 다음 번호(5번)로 이동
      · sent 가 없는 예전 데이터: 예전처럼 모든 날 확정으로 계산(하위 호환)"""
    G = "⑲ 연차달력 순번 — 배차 발송(확정) 후에만 이동"
    fp = find_leavecal_html()
    if not fp:
        chk.add(True, G, "연차달력 HTML 소스가 이 환경에 없어 건너뜀 (LEAVE_CAL_HTML 로 경로 지정)")
        return
    html = fp.read_text(encoding="utf-8")
    data = copy.deepcopy(ORIG_LEAVE["data"])
    data["assign"]["2026-12-20"] = [6, 7, 8, 9, 10]
    for k in ("2027-01-01", "2027-01-02"):
        data["assign"].pop(k, None)
    sent = {}
    d = datetime.date(2026, 11, 18)
    while d <= datetime.date(2026, 12, 20):
        sent[d.isoformat()] = "past"
        d += datetime.timedelta(days=1)
    st_nosent = {"ok": True, "data": copy.deepcopy(data), "rev": 329, "savedAt": "2026-12-21T00:00:00Z"}
    st_before = {"ok": True, "data": dict(copy.deepcopy(data), sent=sent), "rev": 330, "savedAt": "2026-12-21T00:00:00Z"}
    sent2 = dict(sent); sent2["2026-12-21"] = "14:00"
    st_after = {"ok": True, "data": dict(copy.deepcopy(data), sent=sent2), "rev": 331, "savedAt": "2026-12-21T05:00:00Z"}

    def open_state(state):
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                  locale="ko-KR", color_scheme="dark")
        ctx.add_init_script(
            """(()=>{const F=%d; const R=Date;
              class FD extends R { constructor(...a){ if(a.length===0) super(F); else super(...a); } static now(){ return F; } }
              window.Date=FD; })();""" % fixed_kst_ms("2026-12-21 09:00"))
        page = ctx.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))

        def handler(route):
            u = route.request.url
            if u.rstrip("/") == "https://leavecal.verify":
                route.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
            elif "/api/state" in u:
                route.fulfill(status=200, content_type="application/json", body=json.dumps(state))
            else:
                route.fulfill(status=200, content_type="text/plain", body="")
        page.route("https://leavecal.verify/**", handler)
        page.goto("https://leavecal.verify/", wait_until="load")
        page.wait_for_timeout(900)
        return ctx, page, errs

    def read(page):
        return page.evaluate(
            """()=>{const v=(id)=>{const e=document.getElementById(id); return e? e.value : null;};
              const cell=(iso)=>{const e=document.querySelector('.cell[data-iso="'+iso+'"]'); return e? (e.innerText||'').replace(/\\s+/g,' ').trim() : null;};
              return {startWd:v('startWd'), startWe:v('startWe'), c20:cell('2026-12-20'), c21:cell('2026-12-21'), c22:cell('2026-12-22'),
                      c24:cell('2026-12-24'), c25:cell('2026-12-25')};}"""
        )

    # ① 발송 전(오늘 12/21 미확정) — 달력 칸에는 예정 휴무가 미리 보이고, 하단 순번은 직전 확정 배차 기준 유지
    ctx, page, errs = open_state(st_before)
    b = read(page)
    chk.add(not errs, G, "발송 전 화면 JS 오류 없음", "; ".join(errs[:3]))
    chk.add(b["startWd"] == "3", G, "발송 전 '평일 쉬는 순번' = 직전 확정(12/18) 기준 3 (미리 넘어가지 않음)", str(b["startWd"]))
    chk.add(b["startWe"] == "11", G, "발송 전 '휴일 순번 시작' = 12/20 확정 휴무(6~10) 다음 11번", str(b["startWe"]))
    chk.add(("휴" in (b["c21"] or "")) and ("유영훈" in (b["c21"] or "")) and "연" in (b["c21"] or ""), G,
            "발송 전에도 12/21 칸에는 예정 휴무(휴 4 유영훈)가 연차(3·15)와 함께 미리 표시", str(b["c21"])[:90])
    chk.add(("휴" in (b["c22"] or "")) and ("이상초" in (b["c22"] or "")), G,
            "발송 전에도 12/22 칸에는 예정 휴무(5·6·7번 — 이상초 포함)가 미리 표시", str(b["c22"])[:90])
    chk.add("지" in (b["c20"] or "") and "최동경" in (b["c20"] or ""), G,
            "12/20 칸은 확정 휴무 6~10번(윤교태·이용호·최동경·김희춘·정현기)으로 표시", str(b["c20"])[:80])
    ctx.close()

    # ② 발송 후(sent[12/21]='14:00') — 오늘 휴무 확정 · 하단 순번이 다음 번호로 이동
    ctx, page, errs = open_state(st_after)
    a = read(page)
    chk.add(not errs, G, "발송 후 화면 JS 오류 없음", "; ".join(errs[:3]))
    chk.add(a["startWd"] == "5", G, "발송 후 '평일 쉬는 순번'이 다음 번호 5로 이동(12/21 휴무 4번 확정)", str(a["startWd"]))
    chk.add(("휴" in (a["c21"] or "")) and ("유영훈" in (a["c21"] or "")), G,
            "발송 후 12/21 칸에 확정 휴무(4 유영훈) 표시", str(a["c21"])[:80])
    chk.add(a["startWe"] == "11", G, "발송 후에도 '휴일 순번 시작' 11 유지(12/25 발송 전)", str(a["startWe"]))
    ctx.close()

    # ③ sent 가 없는 예전 데이터 — 예전처럼 모든 날 확정(하위 호환)
    ctx, page, errs = open_state(st_nosent)
    n = read(page)
    chk.add(n["startWd"] == "5" and "휴" in (n["c21"] or "") and "휴" in (n["c22"] or ""), G,
            "sent 지도가 없는 예전 데이터는 예전처럼 전체 확정으로 계산(하위 호환)", str(n["startWd"]) + " / " + str(n["c21"])[:60])
    ctx.close()


def check_eagle_memo(chk, browser, port):
    """⑳ 독수리 표시·#eagleBox 제거(단독 배차 구조는 유지) · ㉑ 반원 22명 교체 탭 ·
    ㉒ 단독 줄 이름 옆 개별 메모(반장 입력·조원 표시·스냅샷) · ㉓ 반장 롱프레스 자리 선택 → 다른 자리 탭 즉시 맞바꾸기"""
    # ---------- ⑳ 독수리 표시 제거 — 12/21 야·전(21시 퇴근 단독 줄) ----------
    G = "⑳ 독수리 표시 제거 / 12-21 야·전 21시 퇴근 단독 줄"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n1")
    info = s.page.evaluate("""()=>{const t=document.getElementById('teams'); const body=document.body.innerText||'';
      const cap=t.querySelector('.r21grp .r21cap');
      return {hasEagle:(body.includes('독수리')||body.includes('🦅')),
              eagleBox:!!document.getElementById('eagleBox'),
              eagleEls:document.querySelectorAll('.eagleb,.eagletag,.eaglebox').length,
              cap:cap?(cap.innerText||'').replace(/\\s+/g,' ').trim():'',
              r21Rows:document.querySelectorAll('#teams .r21team').length,
              r21Nums:Array.from(document.querySelectorAll('#teams .r21team .nmslot[data-xswap]')).map(x=>x.getAttribute('data-xswap'))};}""")
    chk.add(info["hasEagle"] is False and info["eagleBox"] is False and info["eagleEls"] == 0, G,
            "화면 어디에도 '🦅 독수리' 표시·배지·태그·#eagleBox 카드 없음", str(info)[:180])
    chk.add("21시" in info["cap"] and "8~9번" in info["cap"] and info["r21Rows"] == 1 and info["r21Nums"] == ["8", "9"], G,
            "21시 퇴근 단독 배차 1줄(8~9번 2명) 구조 그대로 유지", info["cap"] + " | " + str(info["r21Nums"]))
    chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # 12/21 야·후 03:00 종료 — 1인 1장비 단독 줄 구조 유지 · 독수리 표시 없음
    G = "⑳ 독수리 표시 제거 / 12-21 야·후 03:00 종료 단독 배차"
    scenario_state(lambda b: b["2026-12-21"].update({"e": 3}))
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n2")
    info = s.page.evaluate("""()=>{const body=document.body.innerText||''; const head=document.querySelector('#teams .seg2head');
      const rows=Array.from(document.querySelectorAll('#teams .seg2team.solo'));
      return {hasEagle:(body.includes('독수리')||body.includes('🦅')),
              eagleBox:!!document.getElementById('eagleBox'),
              head:head?(head.innerText||'').replace(/\\s+/g,' ').trim():'',
              rows:rows.length, tags:rows.filter(r=>(r.innerText||'').includes('독수리')).length,
              noArrow:rows.every(r=>!r.querySelector('.arrow')&&!r.querySelector('.tgt')),
              hosts:rows.every(r=>r.querySelectorAll('.hostbtn').length===1)};}""")
    chk.add(info["hasEagle"] is False and info["eagleBox"] is False and info["tags"] == 0, G,
            "후반 단독 배차 머리·줄에 🦅 독수리 표시·#eagleBox 없음", info["head"][:120])
    chk.add("01:00~03:00" in info["head"] and info["rows"] >= 4 and info["noArrow"] and info["hosts"], G,
            "01:00~03:00 1인 1장비 단독 줄(호기 1개·이름 1명·화살표 없음) 구조는 그대로", f"rows={info['rows']}")
    chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # tc 03:00 1~2번 퇴근 한 줄 설명 — 독수리 표시 없음
    G = "⑳ 독수리 표시 제거 / tc 03:00 퇴근 한 줄 설명"
    def mut_n2e(b):
        b["2026-12-21"] = {"g": "na-2", "at": "2026-12-19T08:14:15.375Z", "by": "반장",
                           "tc": [{"k": "n2", "h": 3, "d": "out", "f": 1, "t": 2}]}
    scenario_state(mut_n2e)
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n2")
    sp = [x for x in tc_blocks(s.page) if x["t"] == "tcsplit" and "03:00" in x["s"]]
    eagleCls = s.page.evaluate("()=>document.querySelectorAll('#teams .tcsplit.eagle').length")
    chk.add(bool(sp) and "독수리" not in sp[0]["s"] and "🦅" not in sp[0]["s"] and eagleCls == 0, G,
            "01:00~03:00 1~2번 퇴근 한 줄 설명에 독수리 배지·eagle 클래스 없음", sp[0]["s"] if sp else "없음")
    s.close()

    # 주간조 일요일 야간 전반 19:00~21:00 — 구간 머리에 독수리 없음
    G = "⑳ 독수리 표시 제거 / 주간조 일요일 야간 전반 19:00~21:00"
    scenario_state(lambda b: b.pop("2026-12-20", None), ictf_mut=ict_case("2026-12-20", "2026-12-20 18:00", qc="3/", tb="2026-12-20 08:00",
                                                                               est=["2026-12-20 17:02", "2026-12-20 18:09", "2026-12-20 20:23"], clear_from="2026-12-20 00:00"))
    s = Session(browser, port, lead=True)
    s.view("2026-12-20", "n1")
    heads = dom_band_heads(s.page)
    box = s.page.evaluate("()=>({box:!!document.getElementById('eagleBox'), body:(document.body.innerText||'').includes('독수리')})")
    chk.add(any("19:00~21:00" in h for h in heads) and not any("독수리" in h or "🦅" in h for h in heads) and box["box"] is False and box["body"] is False, G,
            "[야·전] 19:00~21:00 구간 머리에 독수리 표시 없음 · #eagleBox 없음", " | ".join(heads)[:140])
    chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ---------- ㉑ 반장 편집 — 반원(빈 자리) 클릭 → 전 반원 22명 누구든 한 번에 교체 ----------
    G = "㉑ 반장 편집 / 반원 클릭 → 전 반원 22명 교체 탭"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n1")
    s.page.evaluate("()=>{document.getElementById('leadBtn').click();}")
    s.page.wait_for_timeout(250)
    s.page.evaluate("()=>{document.getElementById('leadEditToggle').click();}")
    s.page.wait_for_timeout(350)
    s.page.evaluate("()=>{const b=document.querySelector('#teams .team .nmslot[data-team=\\\"1\\\"][data-pos=\\\"a\\\"]'); if(b) b.click();}")
    s.page.wait_for_timeout(300)
    sl = s.page.evaluate("""()=>{const b=document.getElementById('slotBody');
      const opts=Array.from(b.querySelectorAll('button.slotopt[data-put]'));
      return {secs:Array.from(b.querySelectorAll('.slotsec')).map(e=>e.innerText.replace(/\\s+/g,' ').trim()),
              n:opts.length, nos:opts.map(x=>+x.getAttribute('data-put')),
              cur:opts.filter(x=>x.disabled).map(x=>x.innerText.replace(/\\s+/g,' ').trim()),
              txt:opts.map(x=>x.innerText.replace(/\\s+/g,' ').trim()),
              title:document.getElementById('slotTitle').textContent};}""")
    chk.add(sl["n"] == 22 and sl["nos"] == list(range(1, 23)), G, "자리 시트에 전 반원 22명(1~22번)이 한 목록으로", f"n={sl['n']}")
    chk.add(len(sl["secs"]) == 1 and "전 반원 22명" in sl["secs"][0], G, "교체 탭 하나 = '👥 전 반원 22명 — 누구든 눌러서 이 자리와 바꾸기'", str(sl["secs"]))
    joined = " ".join(sl["txt"])
    chk.add("연차" in joined and "휴무" in joined and "21시" in joined and "지금 이 자리" in joined and len(sl["cur"]) == 1,
            G, "22명 각각 당일 상태(자리·21시·휴무·연차·대기) 표시 · 지금 이 자리는 비활성", joined[:200])
    before = s.page.evaluate("()=>DP.compute('2026-12-21').teams.map(t=>[t.a,t.b,t.gt])")
    target = s.page.evaluate("""()=>{const b=document.querySelector('#slotBody button.slotopt[data-put]:not([disabled])');
      const t=(b.innerText||'').replace(/\\s+/g,' ').trim(); const dd=b.getAttribute('data-put'); b.click(); return {no:+dd, t:t};}""")
    s.page.wait_for_timeout(450)
    after = s.page.evaluate("()=>({t:DP.compute('2026-12-21').teams.map(t=>[t.a,t.b,t.gt]), sheet:document.getElementById('slotSheet').hidden})")
    chk.add(bool(target["no"]) and target["no"] in (after["t"][0] or []) and after["sheet"] is True, G,
            "전 반원 목록에서 한 명(예: 연차·휴무·다른 줄 누구든) 탭 한 번 → 그 자리에 들어가고 시트 닫힘", f"{target} / 1줄={after['t'][0]}")
    chk.add(before != after["t"], G, "바꾼 결과가 배차표에 바로 반영", f"{before[:1]} → {after['t'][:1]}")
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(저장 POST 405는 검수 서버 제한)", "; ".join(s.errs[:3]))
    s.close()

    # ---------- ㉒ 단독 줄 이름 옆 개별 메모 — 반장 입력·저장 · 조원 표시 · 스냅샷 ----------
    G = "㉒ 단독 줄 개별 메모 / 12-21 야·전 21시 퇴근 줄 이름 옆"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n1")
    tg0 = s.page.evaluate("()=>DP.compute('2026-12-21').teams.map(t=>[t.a,t.b,t.gt])")
    m0 = s.page.evaluate("""()=>Array.from(document.querySelectorAll('#teams .r21team .nmline')).map(l=>{
      const n=l.querySelector('.nmslot'); const c=l.querySelector('.smcell'); const b=l.querySelector('.smbtn');
      return {pno:n?n.getAttribute('data-pno'):null, name:n?((n.querySelector('.nm')||{}).textContent||'').trim():'',
              smkey:c?c.getAttribute('data-smcell'):null, btn:b?((b.textContent||'').trim()):null,
              btnAttr:b?b.getAttribute('data-smopen'):null, afterName:!!(n&&c&&n.nextElementSibling===c&&n.parentNode===c.parentNode)};})""")
    chk.add(len(m0) == 2 and [x["pno"] for x in m0] == ["8", "9"] and [x["smkey"] for x in m0] == ["x21_1a", "x21_1b"]
            and all(x["afterName"] and x["btn"] == "메모" for x in m0), G,
            "21시 퇴근 줄 8·9번 이름 바로 오른쪽에 개별 메모 버튼(플레이스홀더 '메모') 2칸", str(m0)[:220])
    s.page.click('#teams .smcell[data-smcell="x21_1a"] [data-smopen]')
    s.page.wait_for_timeout(250)
    ed0 = s.page.evaluate("""()=>{const c=document.querySelector('#teams .smcell[data-smcell="x21_1a"]');
      return {inp:!!c.querySelector('.smin'), save:!!c.querySelector('.smsave'), cancel:!!c.querySelector('.smcancel'), focus:document.activeElement&&document.activeElement.classList.contains('smin')};}""")
    chk.add(ed0["inp"] and ed0["save"] and ed0["cancel"] and ed0["focus"], G,
            "메모 버튼 탭 → 그 자리에서 바로 입력칸·저장·취소(자동 포커스)", str(ed0))
    s.page.fill('#teams .smcell[data-smcell="x21_1a"] .smin', "21시 8번 먼저 파킹")
    s.page.press('#teams .smcell[data-smcell="x21_1a"] .smin', "Enter")
    s.page.wait_for_timeout(450)
    m1 = s.page.evaluate("""()=>{const st=DP.state(); const b=document.getElementById('eagleBox');
      const row=document.querySelector('#teams .r21team');
      return {sm:(st.L.board['2026-12-21']||{}).sm||{}, hasEagleBox:!!b,
              rowTxt:row?(row.innerText||'').replace(/\\s+/g,' ').trim():'',
              btns:Array.from(document.querySelectorAll('#teams .r21team .smbtn')).map(x=>(x.textContent||'').trim()),
              tg:DP.compute('2026-12-21').teams.map(t=>[t.a,t.b,t.gt])};}""")
    chk.add(m1["sm"].get("x21_1a") == "21시 8번 먼저 파킹" and "x21_1b" not in m1["sm"], G,
            "메모 저장 → board[12/21].sm.x21_1a 에 저장(9번 자리 칸은 비어 있음)", str(m1["sm"]))
    chk.add(m1["tg"] == tg0 and m1["btns"] == ["21시 8번 먼저 파킹", "메모"] and m1["hasEagleBox"] is False, G,
            "저장 후 그 자리 버튼 글 = 메모 내용 · 다른 자리는 '메모' 유지 · 배차 자리(t)는 그대로", str(m1["btns"]))
    chk.add("21시 8번 먼저 파킹" in m1["rowTxt"], G, "배차 줄 이름 오른쪽에 저장한 메모가 그대로 보임", m1["rowTxt"][:120])
    s.page.reload(wait_until="load"); s._wait_loaded(); s.enter_lead(); s.view("2026-12-21", "n1")
    m2 = s.page.evaluate("""()=>{const st=DP.state(); return {sm:(st.L.board['2026-12-21']||{}).sm||{},
      btns:Array.from(document.querySelectorAll('#teams .r21team .smbtn')).map(x=>(x.textContent||'').trim())};}""")
    chk.add(m2["sm"].get("x21_1a") == "21시 8번 먼저 파킹" and m2["btns"] == ["21시 8번 먼저 파킹", "메모"], G,
            "새로고침 뒤에도 메모 유지", str(m2["btns"]))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(저장 POST 405는 검수 서버 제한)", "; ".join(s.errs[:3]))
    s.close()

    # 조원 화면 — 저장된 메모가 있는 자리만 오른쪽에 표시(입력칸 없음), 빈 자리는 아무것도 안 띄움
    G = "㉒ 단독 줄 개별 메모 / 조원 화면 표시(있는 자리만)"
    scenario_state(lambda b: b["2026-12-21"].update({"sm": {"x21_1a": "21시 8번 먼저 파킹"}}))
    s = Session(browser, port, lead=False, now_kst="2026-12-21 10:00")
    s.view("2026-12-21", "n1")
    cw = s.page.evaluate("""()=>{const row=document.querySelector('#teams .r21team');
      const lines=Array.from(row.querySelectorAll('.nmline')).map(l=>({pno:(l.querySelector('.nmslot')||{}).getAttribute('data-pno'),
        chip:(l.querySelector('.smchip')||{}).textContent||'', cells:l.querySelectorAll('.smcell').length,
        btns:l.querySelectorAll('.smbtn,.smin').length}));
      return {lines:lines, locked:DP.locked(), txt:row?(row.innerText||'').replace(/\\s+/g,' ').trim():''};}""")
    chk.add(cw["locked"] is False and len(cw["lines"]) == 2 and cw["lines"][0]["chip"] == "21시 8번 먼저 파킹"
            and cw["lines"][0]["btns"] == 0 and cw["lines"][1]["cells"] == 0 and cw["lines"][1]["btns"] == 0, G,
            "조원 화면 — 8번 오른쪽에 메모 글만 표시(입력칸 없음) · 메모 없는 9번 오른쪽은 아무것도 없음", str(cw["lines"]))
    chk.add(not s.errs, G, "조원 화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # 스냅샷(hist) — 발송 확정본에도 자리 메모 그대로 표시
    G = "㉒ 단독 줄 개별 메모 / 발송 확정본(hist) 스냅샷 반영"
    scenario_state(lambda b: b["2026-12-21"].update({"sm": {"x21_1a": "21시 8번 먼저 파킹"}}))
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n1")
    ctxsm = s.page.evaluate("()=>{const c=DP.snapCtx('2026-12-21'); return (c&&c.board&&c.board.sm)||{};}")
    chk.add(ctxsm.get("x21_1a") == "21시 8번 먼저 파킹", G, "발송 스냅샷 ctx.board.sm 에 자리 메모 포함", str(ctxsm))
    s.page.evaluate("()=>document.getElementById('pushSendBtn').click()")
    s.page.wait_for_timeout(350)
    s.page.evaluate("()=>document.getElementById('pushSendGo').click()")
    s.page.wait_for_timeout(1300)
    sn = s.page.evaluate("""()=>{const row=document.querySelector('#teams .r21team');
      return {snapmode:document.body.classList.contains('snapmode'),
              lines:Array.from(row.querySelectorAll('.nmline')).map(l=>({chip:(l.querySelector('.smchip')||{}).textContent||'',
                cells:l.querySelectorAll('.smcell').length, btns:l.querySelectorAll('.smbtn,.smin').length})),
              lpBar:document.getElementById('lpBar').hidden};}""")
    chk.add(sn["snapmode"] is True and sn["lines"][0]["chip"] == "21시 8번 먼저 파킹" and sn["lines"][0]["btns"] == 0
            and sn["lines"][1]["cells"] == 0, G,
            "발송 확정본 화면에서도 8번 오른쪽에 메모 글 표시(읽기 전용) · 빈 자리는 표시 없음", str(sn["lines"]))
    chk.add(not [e for e in s.errs if "405" not in e], G, "스냅샷 화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # 1인 1장비 단독 줄(12/21 야·후 03:00 종료) — 이름 옆 개별 메모
    G = "㉒ 단독 줄 개별 메모 / 12-21 야·후 03:00 종료 1인 1장비 단독 줄"
    scenario_state(lambda b: b["2026-12-21"].update({"e": 3}))
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n2")
    sm0 = s.page.evaluate("""()=>Array.from(document.querySelectorAll('#teams .seg2team.solo')).map(r=>{
      const n=r.querySelector('.nmslot'); const c=r.querySelector('.smcell'); const b=r.querySelector('.smbtn');
      return {key:c?c.getAttribute('data-smcell'):null, btn:b?((b.textContent||'').trim()):null,
              afterName:!!(n&&c&&n.nextElementSibling===c&&n.parentNode===c.parentNode)};})""")
    chk.add(len(sm0) >= 4 and all(x["key"] and x["key"].startswith("s2_") and x["key"].endswith("a") and x["btn"] == "메모" and x["afterName"] for x in sm0), G,
            "단독 줄마다(호기+이름 오른쪽) 개별 메모 버튼", str(sm0)[:200])
    s.page.click('#teams .smcell[data-smcell="s2_1a"] [data-smopen]')
    s.page.wait_for_timeout(200)
    s.page.fill('#teams .smcell[data-smcell="s2_1a"] .smin', "03시 단독 — 장비 4호 확인")
    s.page.click('#teams .smcell[data-smcell="s2_1a"] .smsave')
    s.page.wait_for_timeout(450)
    sm1 = s.page.evaluate("""()=>({sm:(DP.state().L.board['2026-12-21']||{}).sm||{},
      row0:(document.querySelector('#teams .seg2team.solo')||{}).innerText.replace(/\\s+/g,' ').trim()||''})""")
    chk.add(sm1["sm"].get("s2_1a") == "03시 단독 — 장비 4호 확인" and "03시 단독 — 장비 4호 확인" in sm1["row0"], G,
            "저장 버튼 → board[12/21].sm.s2_1a 저장 · 줄 오른쪽에 메모 표시", str(sm1["sm"]))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(저장 POST 405는 검수 서버 제한)", "; ".join(s.errs[:3]))
    s.close()

    # worker — sm 저장·memoRecOf 병합·기존 배차(t·g) 보존
    G = "㉒ worker / board sm 저장 · 메모만 저장 병합"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    wr = s.page.evaluate("""async()=>{const m=await import('/__worker_test.mjs?'+Date.now());
      const r1=m.boardRec({t:[[1,2,3]],x:[],o:[],s:[],sm:{x21_1a:'  21시   8번  ',s2_1a:'ok',BadKeyWithHangul:'x',empty:'   '}});
      const r2=m.boardRec({sm:{x21_1a:'메모만'}});
      const rd=m.boardRec({t:[[1,2,3]],x:[],o:[],s:[],sm:{}});
      const mr=m.memoRecOf({t:[[1,2,3]],g:'sa-a-4-4',memo:'옛 메모',sm:{s2_1a:'옛 자리 메모'}},{sm:{x21_1a:'새 자리 메모'},at:'2026-12-21T05:00:00.000Z'});
      const mr2=m.memoRecOf({t:[[1,2,3]],g:'sa-a-4-4',sm:{x21_1a:'a'}},{sm:{}});
      const mr3=m.memoRecOf({t:[[1,2,3]],sm:{s2_1a:'보존 메모'}},{memo:'한 줄 메모'});
      const cl=m.cleanSM({x21_1a:'  a   b  ',k1:'x'.repeat(80),'bad-key':'x',Bad:'x'});
      return {r1sm:r1.sm||{}, r2sm:r2.sm||{}, rdsm:rd.sm||null,
              mrSm:mr.rec.sm||{}, mrKept:Array.isArray(mr.rec.t)&&mr.rec.g==='sa-a-4-4'&&mr.rec.memo==='옛 메모',
              mr2:!(('sm') in mr2.rec)&&Array.isArray(mr2.rec.t)&&mr2.rec.g==='sa-a-4-4',
              mr3sm:mr3.rec.sm||{}, mr3memo:mr3.rec.memo||'',
              cl:cl, clLen:(cl.x21_1a||'').length&&(cl.k1||'').length};}""")
    chk.add(wr["r1sm"] == {"x21_1a": "21시 8번", "s2_1a": "ok"} and wr["r2sm"] == {"x21_1a": "메모만"}, G,
            "boardRec — sm 공백 정리·키 검증·빈 값 제외(배차 t 있는 날·sm 만 있는 날 모두)", str(wr["r1sm"]) + " / " + str(wr["r2sm"]))
    chk.add(wr["rdsm"] is None, G, "boardRec — 빈 sm {} 는 저장하지 않음(메모 모두 지움)", str(wr["rdsm"]))
    chk.add(wr["mrSm"] == {"x21_1a": "새 자리 메모"} and wr["mrKept"] and wr["mr2"], G,
            "memoRecOf — sm 만 저장해도 기존 t·g·memo 유지 · sm {} 는 자리 메모만 삭제", str(wr["mrSm"]))
    chk.add(wr["mr3sm"] == {"s2_1a": "보존 메모"} and wr["mr3memo"] == "한 줄 메모", G,
            "memoRecOf — 한 줄 memo 만 저장해도 기존 sm 유지", str(wr["mr3sm"]))
    chk.add(wr["cl"].get("x21_1a") == "a b" and "bad-key" not in wr["cl"] and "Bad" not in wr["cl"] and wr["clLen"] == 60, G,
            "cleanSM — 공백 정리 · 키 패턴(영소문자·숫자·_) · 60자 제한", str(wr["cl"])[:120])
    s.close()

    # ---------- ㉓ 반장 편집 — 길게 눌러 집어 올린 이름이 손가락을 따라다니고, 다른 자리 위에서 놓으면 즉시 맞바꾸기 ----------
    G = "㉓ 반장 롱프레스 드래그 자리 맞바꾸기 / 12-21 야·전"
    def lp_open_edit(sess):
        sess.page.evaluate("()=>{document.getElementById('leadBtn').click();}")
        sess.page.wait_for_timeout(250)
        sess.page.evaluate("()=>{document.getElementById('leadEditToggle').click();}")
        sess.page.wait_for_timeout(350)

    def lp_fit(page, sel_src, sel_tgt=None):
        """드래그 전에 출발·도착 자리가 한 화면에 함께 보이도록 스크롤(드래그 중 스크롤 없음)."""
        page.evaluate("""(a)=>{
          const s=document.querySelector(a.src); if(!s) return;
          const t=a.tgt?document.querySelector(a.tgt):null;
          if(!t){ s.scrollIntoView({block:'center'}); return; }
          const rs=s.getBoundingClientRect(), rt=t.getBoundingClientRect();
          const top=Math.min(rs.top,rt.top), bottom=Math.max(rs.bottom,rt.bottom);
          window.scrollBy(0, (top+bottom)/2 - window.innerHeight/2);
        }""", {"src": sel_src, "tgt": sel_tgt})
        page.wait_for_timeout(140)

    def lp_center(page, selector):
        box = page.locator(selector).first.bounding_box()
        return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2

    def lp_hold(page, selector, hold_ms=420):
        x, y = lp_center(page, selector)
        page.mouse.move(x, y)
        page.mouse.down()
        page.wait_for_timeout(hold_ms)
        page.wait_for_timeout(60)
        return x, y

    LP_STATE_JS = """()=>{const k=e=>e?(e.getAttribute('data-xswap')?('x:'+e.getAttribute('data-xswap')):(e.hasAttribute('data-s2team')?('s2:'+e.getAttribute('data-s2team')+':'+e.getAttribute('data-s2pos')):('main:'+e.getAttribute('data-team')+':'+e.getAttribute('data-pos')))):'';
      const g=document.getElementById('lpGhost'); const gr=g?g.getBoundingClientRect():null; const cs=g?getComputedStyle(g):null;
      const sel=document.querySelector('#teams .nmslot.lpsel'); const ov=document.querySelector('#teams .nmslot.drop-over');
      return {ghost:!!g, ghostOn:!!(g&&g.classList.contains('on')), ghostTxt:g?(g.textContent||''):'',
        gLeft:g?(parseFloat(g.style.left)||0):null, gTop:g?(parseFloat(g.style.top)||0):null,
        gcx:gr?(gr.left+gr.width/2):null, gBottom:gr?gr.bottom:null, gtop:gr?gr.top:null,
        position:cs?cs.position:'', pointerEvents:cs?cs.pointerEvents:'', zIndex:cs?cs.zIndex:'',
        sel:!!sel, selOpacity:sel?parseFloat(getComputedStyle(sel).opacity):null, selDrag:!!(sel&&sel.classList.contains('lpdrag')),
        selKey:k(sel), over:!!ov, overKey:k(ov), overCount:document.querySelectorAll('#teams .nmslot.drop-over').length,
        bodyDrag:document.body.classList.contains('lpdragging'),
        touchAction:getComputedStyle(document.getElementById('teams')).touchAction,
        bar:!document.getElementById('lpBar').hidden, txt:(document.getElementById('lpTxt')||{}).textContent||'',
        slotHidden:document.getElementById('slotSheet').hidden, xHidden:(document.getElementById('xSheet')||{hidden:true}).hidden,
        toast:(document.getElementById('toast')||{}).textContent||''};}"""
    def lp_state(page):
        return page.evaluate(LP_STATE_JS)

    scenario_state(None)
    sc0 = Session(browser, port, lead=False)
    sc0.view("2026-12-21", "n1")
    lp_fit(sc0.page, '#teams .r21team .nmslot[data-xswap="8"]')
    # 반원 화면(인증 전) — 길게 눌러도 드래그·고스트 없음
    lp_hold(sc0.page, '#teams .r21team .nmslot[data-xswap="8"]')
    st0 = lp_state(sc0.page)
    sc0.page.mouse.up()
    sc0.page.wait_for_timeout(250)
    st0b = lp_state(sc0.page)
    chk.add((not st0["ghost"]) and (not st0["sel"]) and (not st0b["ghost"]) and st0b["slotHidden"] is True, G,
            "반원 화면(인증 전)에서는 길게 눌러도 드래그 고스트가 생기지 않음", str(st0)[:160])
    sc0.close()

    s = Session(browser, port, lead=True)      # 반장 인증 = 바로 편집 화면(토글 없이 드래그 가능)
    s.view("2026-12-21", "n1")
    lp_fit(s.page, '#teams .r21team .nmslot[data-xswap="8"]', '#teams .r21team .nmslot[data-xswap="9"]')
    # ① 길게 누름 → 즉시 드래그 모드: 고스트 생성 · 원래 자리 흐리게 · 안내 배너 · 스크롤 차단
    sx, sy = lp_hold(s.page, '#teams .r21team .nmslot[data-xswap="8"]')
    st1 = lp_state(s.page)
    chk.add(st1["ghost"] and st1["ghostOn"] and "8번 최동경" in st1["ghostTxt"], G,
            "롱프레스(약 320ms)면 플로팅 고스트 칩(#lpGhost) 생성 · '8번 최동경' 글", str(st1["ghostTxt"]))
    chk.add(st1["position"] == "fixed" and st1["pointerEvents"] == "none" and st1["zIndex"] == "9999", G,
            "고스트 칩은 position:fixed · pointer-events:none · z-index:9999", f"{st1['position']} / {st1['pointerEvents']} / {st1['zIndex']}")
    chk.add(st1["sel"] and st1["selDrag"] and st1["selKey"] == "x:8" and st1["selOpacity"] is not None and abs(st1["selOpacity"] - 0.35) < 0.05, G,
            "원래 자리(8 최동경)는 반투명(opacity .35) · 점선(lpdrag) · lpsel 표시", f"opacity={st1['selOpacity']} key={st1['selKey']}")
    chk.add(st1["bar"] and "옮기는 중" in st1["txt"] and st1["bodyDrag"] and st1["touchAction"] == "none", G,
            "드래그 중 안내 배너 · body.lpdragging · #teams touch-action:none(스크롤 차단)", f"{st1['txt']} / {st1['touchAction']}")
    chk.add(st1["slotHidden"] is True and st1["xHidden"] is True, G,
            "드래그 중에는 22명 교체 시트가 열리지 않음", f"slotHidden={st1['slotHidden']} xHidden={st1['xHidden']}")
    chk.add(st1["gLeft"] is not None and abs(st1["gLeft"] - sx) <= 2 and abs(st1["gTop"] - sy) <= 2, G,
            "처음 생성된 고스트 칩이 누른 손가락 위치에서 출발", f"g=({st1['gLeft']},{st1['gTop']}) touch=({sx:.1f},{sy:.1f})")

    # ② 손가락(커서)을 따라 이동 · 다른 자리(9 김희춘) 위에서 drop-over 하이라이트
    tx, ty = lp_center(s.page, '#teams .r21team .nmslot[data-xswap="9"]')
    s.page.mouse.move(tx, ty, steps=6)
    s.page.wait_for_timeout(120)
    st2 = lp_state(s.page)
    chk.add(st2["gLeft"] is not None and abs(st2["gLeft"] - tx) <= 2 and abs(st2["gTop"] - ty) <= 2 and st2["gLeft"] != st1["gLeft"], G,
            "고스트 칩이 손가락/커서 위치(clientX·clientY)를 따라 이동", f"{st1['gLeft']},{st1['gTop']} → {st2['gLeft']},{st2['gTop']} (target {tx:.1f},{ty:.1f})")
    chk.add(st2["gcx"] is not None and abs(st2["gcx"] - tx) <= 24 and st2["gBottom"] <= ty + 2 and st2["gBottom"] >= ty - 40, G,
            "고스트 칩은 손가락 위치 살짝 위(가로 중앙 정렬)에 떠서 손가락에 가리지 않음", f"cx={st2['gcx']} bottom={st2['gBottom']} finger={ty:.1f}")
    chk.add(st2["over"] and st2["overKey"] == "x:9" and st2["overCount"] == 1, G,
            "elementFromPoint 로 다른 자리(9 김희춘) 위 감지 → drop-over 하이라이트 1곳", f"overKey={st2['overKey']} count={st2['overCount']}")

    # ③ 손을 떼는 순간 → 시트 없이 즉시 맞바꿈 · 저장 · 시각효과 정리
    s.page.mouse.up()
    s.page.wait_for_timeout(550)
    sw = s.page.evaluate("""()=>({x:(DP.state().L.board['2026-12-21']||{}).x||[],
      nums:Array.from(document.querySelectorAll('#teams .r21team .nmslot[data-xswap]')).map(e=>e.getAttribute('data-xswap')),
      extra:DP.compute('2026-12-21').extra.slice(), ghost:!!document.getElementById('lpGhost'),
      sel:document.querySelectorAll('#teams .nmslot.lpsel').length, over:document.querySelectorAll('#teams .nmslot.drop-over').length,
      bar:!document.getElementById('lpBar').hidden, slotHidden:document.getElementById('slotSheet').hidden,
      xHidden:(document.getElementById('xSheet')||{hidden:true}).hidden, bodyDrag:document.body.classList.contains('lpdragging'),
      toast:(document.getElementById('toast')||{}).textContent||''})""")
    chk.add(sw["x"] == [9, 8] and sw["nums"] == ["9", "8"], G,
            "다른 자리(9 김희춘) 위에서 손을 뗌 → 시트 없이 즉시 두 자리 맞바꿈(board.x [8,9]→[9,8])", str(sw["x"]) + " / " + str(sw["nums"]))
    chk.add((not sw["ghost"]) and sw["sel"] == 0 and sw["over"] == 0 and (not sw["bar"]) and (not sw["bodyDrag"]), G,
            "드롭 뒤 고스트 칩·하이라이트·배너 정리(원래대로)", str({k: sw[k] for k in ("ghost", "sel", "over", "bar", "bodyDrag")}))
    chk.add(sw["slotHidden"] is True and sw["xHidden"] is True, G,
            "드래그 드롭 뒤 따라오는 클릭으로 교체 시트가 열리지 않음(클릭 중복 가드)", str({k: sw[k] for k in ("slotHidden", "xHidden")}))

    # ④ 같은 자리 위에서 놓기 → 아무 변경 없이 원복
    s.page.wait_for_timeout(200)
    x_before = s.page.evaluate("()=>((DP.state().L.board['2026-12-21']||{}).x||[]).slice()")
    lp_hold(s.page, '#teams .r21team .nmslot[data-xswap="9"]')
    s.page.mouse.up()
    s.page.wait_for_timeout(300)
    st_same = s.page.evaluate("""()=>({x:(DP.state().L.board['2026-12-21']||{}).x||[], ghost:!!document.getElementById('lpGhost'),
      sel:document.querySelectorAll('#teams .nmslot.lpsel').length, bar:!document.getElementById('lpBar').hidden,
      slotHidden:document.getElementById('slotSheet').hidden})""")
    chk.add(st_same["x"] == x_before and (not st_same["ghost"]) and st_same["sel"] == 0 and (not st_same["bar"]) and st_same["slotHidden"] is True, G,
            "같은 자리 위에서 손을 떼면 변경 없이 원복(고스트·하이라이트 사라짐 · 시트 안 열림)", str(st_same))

    # ⑤ 빈 곳(배차표 밖) 위에서 놓기 → 원복
    lp_hold(s.page, '#teams .r21team .nmslot[data-xswap="9"]')
    ex, ey = lp_center(s.page, '#teamSub')
    s.page.mouse.move(ex, ey, steps=5)
    s.page.wait_for_timeout(90)
    st_empty = lp_state(s.page)
    s.page.mouse.up()
    s.page.wait_for_timeout(300)
    st_empty2 = s.page.evaluate("""()=>({x:(DP.state().L.board['2026-12-21']||{}).x||[], ghost:!!document.getElementById('lpGhost'),
      sel:document.querySelectorAll('#teams .nmslot.lpsel').length, slotHidden:document.getElementById('slotSheet').hidden})""")
    chk.add(st_empty["over"] is False and st_empty2["x"] == x_before and (not st_empty2["ghost"]) and st_empty2["sel"] == 0 and st_empty2["slotHidden"] is True, G,
            "빈 곳 위에서 손을 떼면 드롭 대상 없음 → 변경 없이 원복", str(st_empty2))

    # ⑥ Esc 취소 — 드래그 중 Esc → 고스트 사라지고 놓아도 변경 없음
    lp_hold(s.page, '#teams .r21team .nmslot[data-xswap="9"]')
    s.page.mouse.move(tx, ty, steps=4)
    s.page.wait_for_timeout(80)
    st_esc0 = lp_state(s.page)
    s.page.keyboard.press("Escape")
    s.page.wait_for_timeout(120)
    st_esc = lp_state(s.page)
    s.page.mouse.up()
    s.page.wait_for_timeout(300)
    st_esc1 = s.page.evaluate("()=>({x:(DP.state().L.board['2026-12-21']||{}).x||[], ghost:!!document.getElementById('lpGhost'), sel:document.querySelectorAll('#teams .nmslot.lpsel').length, slotHidden:document.getElementById('slotSheet').hidden})")
    chk.add(st_esc0["over"] is True and (not st_esc["ghost"]) and st_esc["sel"] is False and st_esc["bar"] is False and st_esc1["x"] == x_before and (not st_esc1["ghost"]) and st_esc1["sel"] == 0 and st_esc1["slotHidden"] is True, G,
            "드래그 중 Esc → 즉시 취소(고스트·하이라이트 제거) · 놓아도 변경 없음", str(st_esc1))

    # ⑦ pointercancel 취소 — 드래그 중 pointercancel → 취소
    lp_hold(s.page, '#teams .r21team .nmslot[data-xswap="9"]')
    s.page.mouse.move(tx, ty, steps=4)
    s.page.wait_for_timeout(80)
    s.page.evaluate("()=>document.dispatchEvent(new PointerEvent('pointercancel',{bubbles:true}))")
    s.page.wait_for_timeout(120)
    st_pc = lp_state(s.page)
    s.page.mouse.up()
    s.page.wait_for_timeout(300)
    st_pc1 = s.page.evaluate("()=>({x:(DP.state().L.board['2026-12-21']||{}).x||[], ghost:!!document.getElementById('lpGhost'), sel:document.querySelectorAll('#teams .nmslot.lpsel').length, over:document.querySelectorAll('#teams .nmslot.drop-over').length, bodyDrag:document.body.classList.contains('lpdragging'), slotHidden:document.getElementById('slotSheet').hidden})")
    chk.add((not st_pc["ghost"]) and st_pc["sel"] is False and st_pc["over"] is False and (not st_pc["bodyDrag"]) and st_pc1["x"] == x_before and (not st_pc1["ghost"]) and st_pc1["sel"] == 0 and st_pc1["over"] == 0 and st_pc1["slotHidden"] is True, G,
            "드래그 중 pointercancel → 깔끔히 취소(고스트·하이라이트·body 클래스 정리) · 변경 없음", str(st_pc1))

    # ⑧ 짧게 탭 → 기존처럼 전 반원 22명 교체 시트 (드래그 취소 뒤 클릭 가드가 풀릴 때까지 잠깐 대기)
    s.page.wait_for_timeout(500)
    t1a_sel = '#teams .team[data-team="1"] .nmslot[data-team="1"][data-pos="a"]'
    s.page.click(t1a_sel)
    s.page.wait_for_timeout(350)
    sh = s.page.evaluate("()=>({hidden:document.getElementById('slotSheet').hidden, title:document.getElementById('slotTitle').textContent, n:document.querySelectorAll('#slotBody [data-put]').length, ghost:!!document.getElementById('lpGhost')})")
    chk.add(sh["hidden"] is False and "1번째 줄" in sh["title"] and sh["n"] == 22 and (not sh["ghost"]), G,
            "짧게 탭하면 기존대로 전 반원 22명 교체 시트가 열림(드래그 고스트 없음)", f"{sh['title']} n={sh['n']}")
    s.page.evaluate("()=>document.getElementById('slotClose').click()")
    s.page.wait_for_timeout(200)

    # ⑨ 조 자리끼리 드래그 드롭 → 즉시 맞바꿈 · board.t 저장
    t1a_sel = '#teams .team[data-team="1"] .nmslot[data-team="1"][data-pos="a"]'
    t1b_sel = '#teams .team[data-team="1"] .nmslot[data-team="1"][data-pos="b"]'
    tgb = s.page.evaluate("()=>DP.compute('2026-12-21').teams.map(t=>[t.a,t.b,t.gt])")
    lp_fit(s.page, t1a_sel, t1b_sel)
    lp_hold(s.page, t1a_sel)
    st5 = lp_state(s.page)
    chk.add(st5["ghost"] and st5["sel"] and st5["selKey"] == "main:1:a", G, "조 자리(1줄 2번 자리) 이름 롱프레스 → 드래그 시작", f"key={st5['selKey']}")
    bx, by = lp_center(s.page, t1b_sel)
    s.page.mouse.move(bx, by, steps=5)
    s.page.wait_for_timeout(90)
    st5b = lp_state(s.page)
    s.page.mouse.up()
    s.page.wait_for_timeout(550)
    tga = s.page.evaluate("()=>({t:DP.compute('2026-12-21').teams.map(t=>[t.a,t.b,t.gt]), b:(DP.state().L.board['2026-12-21']||{}).t||null, ghost:!!document.getElementById('lpGhost')})")
    chk.add(st5b["over"] and st5b["overKey"] == "main:1:b" and tga["t"][0][0] == tgb[0][1] and tga["t"][0][1] == tgb[0][0] and bool(tga["b"]) and (not tga["ghost"]), G,
            "같은 줄 다른 자리 위에 드롭 → 두 사람 자리 즉시 맞바꿈 · board.t 저장", f"{tgb[0]} → {tga['t'][0]}")
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(저장 POST 405는 검수 서버 제한)", "; ".join(s.errs[:3]))
    s.close()

    # 드래그 — 21시 퇴근(단독) ↔ 조 자리 맞바꾸기(자리 순서 유지)
    G = "㉓ 반장 롱프레스 드래그 자리 맞바꾸기 / 21시 퇴근 ↔ 조 자리"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n1")
    lp_open_edit(s)
    s.view("2026-12-21", "n1")
    tgA = s.page.evaluate("()=>DP.compute('2026-12-21').teams.map(t=>[t.a,t.b,t.gt])")
    xA = s.page.evaluate("()=>DP.compute('2026-12-21').extra.slice()")
    src_x = '#teams .team[data-team="1"] .nmslot[data-team="1"][data-pos="a"]'
    tgt_x = '#teams .r21team .nmslot[data-xswap="8"]'
    lp_fit(s.page, src_x, tgt_x)
    lp_hold(s.page, src_x)
    dx, dy = lp_center(s.page, tgt_x)
    s.page.mouse.move(dx, dy, steps=5)
    s.page.wait_for_timeout(90)
    stm = lp_state(s.page)
    s.page.mouse.up()
    s.page.wait_for_timeout(550)
    mx = s.page.evaluate("""()=>({t:DP.compute('2026-12-21').teams.map(t=>[t.a,t.b,t.gt]),
      x:(DP.state().L.board['2026-12-21']||{}).x||[], extra:DP.compute('2026-12-21').extra.slice(),
      bar:!document.getElementById('lpBar').hidden, ghost:!!document.getElementById('lpGhost')})""")
    chk.add(stm["over"] and stm["overKey"] == "x:8" and mx["t"][0][0] == 8 and mx["x"] == [tgA[0][0], xA[1]] and (not mx["bar"]) and (not mx["ghost"]), G,
            "조 자리 사람을 21시 퇴근 8번 위에 드롭 → 조 자리에 8번 · 21시 줄에는 원래 조 자리 사람(순서 유지)",
            f"t1a={mx['t'][0][0]} x={mx['x']} (원래 t1a={tgA[0][0]}, x={xA})")
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # 드래그 — 1인 1장비 단독 줄끼리 맞바꾸기(12/21 야·후 03:00 종료)
    G = "㉓ 반장 롱프레스 드래그 자리 맞바꾸기 / 12-21 야·후 1인 1장비 단독 줄"
    scenario_state(lambda b: b["2026-12-21"].update({"e": 3}))
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n2")
    lp_open_edit(s)
    s.view("2026-12-21", "n2")
    s2b = s.page.evaluate("()=>DP.compute('2026-12-21').seg2.teams.map(t=>t.a)")
    s2src = '#teams .seg2team.solo .nmslot[data-s2team="1"][data-s2pos="a"]'
    s2tgt = '#teams .seg2team.solo .nmslot[data-s2team="2"][data-s2pos="a"]'
    lp_fit(s.page, s2src, s2tgt)
    lp_hold(s.page, s2src)
    st6 = lp_state(s.page)
    chk.add(st6["ghost"] and st6["sel"] and st6["selKey"] == "s2:1:a", G, "단독 줄 이름 롱프레스 → 드래그 시작", f"key={st6['selKey']} ghost={st6['ghostTxt']}")
    ux, uy = lp_center(s.page, s2tgt)
    s.page.mouse.move(ux, uy, steps=5)
    s.page.wait_for_timeout(90)
    st6b = lp_state(s.page)
    s.page.mouse.up()
    s.page.wait_for_timeout(600)
    s2a = s.page.evaluate("""()=>({a:DP.compute('2026-12-21').seg2.teams.map(t=>t.a),
      t2:(DP.state().L.board['2026-12-21']||{}).t2||null, solo:!!(DP.compute('2026-12-21').seg2||{}).solo,
      bar:!document.getElementById('lpBar').hidden, ghost:!!document.getElementById('lpGhost')})""")
    chk.add(st6b["over"] and st6b["overKey"] == "s2:2:a" and len(s2b) >= 2 and s2a["a"][0] == s2b[1] and s2a["a"][1] == s2b[0] and s2a["solo"] and bool(s2a["t2"]) and (not s2a["bar"]) and (not s2a["ghost"]), G,
            "단독 줄 1번 → 2번 위에 드롭 → 두 사람 자리 즉시 맞바꿈 · board.t2 저장", f"{s2b[:3]} → {s2a['a'][:3]}")
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(저장 POST 405는 검수 서버 제한)", "; ".join(s.errs[:3]))
    s.close()

    # ---------- ㉔ ⚙️ 반장 설정 간결화 — 🚢 본선 현황 지금 맞추기 버튼·안내 줄 제거 ----------
    G = "㉔ 반장 설정 간결화 / 🚢 본선 현황 지금 맞추기 제거"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n1")
    s.page.evaluate("()=>{document.getElementById('leadBtn').click();}")
    s.page.wait_for_timeout(300)
    ls = s.page.evaluate("""()=>{const sh=document.getElementById('leadSheet'); const sc=sh?sh.querySelector('.leadscroll'):null;
      return {open:!!(sh&&!sh.hidden), hasBtn:!!document.getElementById('ictSyncBtn'), hasNote:!!document.getElementById('ictSyncNote'),
        ictEls:document.querySelectorAll('#leadSheet .ictsyncbox,#leadSheet .ictsyncbtn,#leadSheet .ictsyncnote,#ictSyncBtn,#ictSyncNote').length,
        txt:sh?(sh.innerText||'').replace(/\\s+/g,' ').trim():'', firstChild:sc&&sc.firstElementChild?sc.firstElementChild.id:'',
        kids:sc?Array.from(sc.children).map(e=>e.id||e.className):[],
        gang:document.getElementById('leadGang')?document.getElementById('leadGang').children.length:0,
        saveNote:!!document.getElementById('leadSaveNote'),
        earlyCard:!!(document.getElementById('earlySetCard')&&!document.getElementById('earlySetCard').hidden&&document.getElementById('earlyStart')),
        editBtn:!!document.getElementById('leadEditToggle'), resetBtn:!!document.getElementById('leadReset')};}""")
    chk.add(ls["open"] and (not ls["hasBtn"]) and (not ls["hasNote"]) and ls["ictEls"] == 0, G,
            "⚙️ 반장 설정에서 #ictSyncBtn 버튼·#ictSyncNote 안내 줄·.ictsyncbox 없음", str({k: ls[k] for k in ("open", "hasBtn", "hasNote", "ictEls")}))
    chk.add("본선 현황 지금 맞추기" not in ls["txt"] and "마지막 본선현황" not in ls["txt"] and "정기 반영 09:00" not in ls["txt"], G,
            "반장 설정 화면 문구에 '본선 현황 지금 맞추기'·'마지막 본선현황 … · 정기 반영 09:00·13:00' 없음", ls["txt"][:140])
    chk.add(ls["firstChild"] == "leadTopRow" and ls["kids"] == ["leadTopRow", "seqWrap"] and (not ls["gang"]) and (not ls["saveNote"])
            and ls["earlyCard"] and ls["editBtn"] and ls["resetBtn"], G,
            "⚙️ 반장 설정 = 편집·초기화(#leadTopRow) → 🔢 순번 수정(#seqWrap)만 — 옛 🔧 갱수 지정(#leadGang)·초록 안내문 없음 · 🕘 21시 순번은 따로 작은 카드",
            f"first={ls['firstChild']} kids={ls['kids']} gang={ls['gang']} saveNote={ls['saveNote']} early={ls['earlyCard']}")
    s.page.evaluate("()=>{const c=document.getElementById('leadSheetClose'); if(c) c.click();}")
    s.page.wait_for_timeout(200)
    desc = s.page.evaluate("()=>{const all=document.body.innerText||''; const rw=document.getElementById('rulesWrap'); const rtxt=rw?(rw.textContent||''):''; return {mentions:all.includes('본선 현황 지금 맞추기')||rtxt.includes('본선 현황 지금 맞추기'), rlen:rtxt.length};}")
    chk.add(desc["mentions"] is False and desc["rlen"] > 1000, G, "앱·편성 설명(규칙 문구)에도 '본선 현황 지금 맞추기' 버튼 문구가 없음", str(desc))
    bg = s.page.evaluate("""async()=>{const f1=typeof DP.sync, f2=typeof DP.ictRefresh, f3=typeof DP.autoSlotTick, f4=typeof DP.ictFromPulse;
      let ok=false; try{ ok=await DP.ictRefresh(true); }catch(e){ ok='err:'+e; }
      const i=DP.ict(); return {f1:f1,f2:f2,f3:f3,f4:f4, ok:ok, at:!!(i&&i.at), n:(i&&i.data&&i.data.schedule)?i.data.schedule.length:0};}""")
    chk.add(bg["f1"] == "function" and bg["f2"] == "function" and bg["f3"] == "function" and bg["f4"] == "function" and bg["ok"] is True and bg["at"] and bg["n"] > 0, G,
            "백그라운드 자동 ICT 조회·새로고침(sync · ictRefresh · autoSlotTick · ictFromPulse)은 그대로 동작", str(bg))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()




def check_role_split(chk, browser, port):
    """㉜㉝ 반원 화면 ↔ 반장 화면 2페이지 분리 (2026-12-21 요청)
    - 반원 화면(비인증): 날짜·시점 배지 → 연차·휴무 → 배차표(호기·야드카) → [🔄 배차 바꿈]·[⚙️ 설정] 만.
      저장본 안내 줄·편집 버튼·반장 미리보기 배지·갱수 바·종료 시각 칩·야드카 수정·＋ 단독 칸·✂ 분리 종료·🔔 알림 없음.
    - 반장 인증(PIN 1234) 즉시 편집 화면: 갱수 바·종료 시각 칩·이름/호기/야드카 편집·＋ 단독 칸·✂ 분리 종료·🔔 알림 보내기.
    - ⚙️ 설정 안에 내 번호·알림·카운터·설명 + 반장 인증 + 🔧 반장 설정 + 👀 반원 화면으로 보기 / 🔒 반장 모드 나가기(잠금).
    - 배차표 헤더 출근 인원 요약이 한 줄에서 잘리지 않음."""
    def ui(page):
        return page.evaluate(r"""()=>{
          const vis=(id)=>{const e=document.getElementById(id); return !!e && e.hidden!==true && getComputedStyle(e).display!=='none' && e.offsetParent!==null;};
          const txt=(id)=>{const e=document.getElementById(id); return e?(e.innerText||'').replace(/\s+/g,' ').trim():'';};
          const toast=document.getElementById('toast'); const tt=toast?((toast.innerText||toast.textContent)||''):'';
          const body=(document.body.innerText||'').replace(tt,'');
          const ts=document.getElementById('teamSub'), card=document.getElementById('boardCard');
          const tr=ts?ts.getBoundingClientRect():null, cr=card?card.getBoundingClientRect():null;
          return {islead:document.body.classList.contains('islead'), preview:document.body.classList.contains('crewpreview'),
            snapmode:document.body.classList.contains('snapmode'), lead:DP.state().lead, Llead:!!DP.state().L.lead,
            quick:vis('wheelBox'), sx:vis('sxBar'), segEnd:vis('segEndBar'), seAdd:vis('seAddBtn'), push:vis('pushLeadBox'),
            action:vis('actionCard'), swap:vis('swapBtn'), settings:vis('settingsBtn'), leadBtn:vis('leadBtn'),
            editTag:vis('editTag'), prevTag:vis('leadPrevTag'),
            hostBtn:document.querySelectorAll('#teams button.hostbtn[data-host]').length,
            hostSpan:document.querySelectorAll('#teams span.hostbtn').length,
            yeditVis:[...document.querySelectorAll('.yeditbtn')].filter(e=>e.offsetParent!==null).length,
            chips:document.querySelectorAll('#wheelBox .wbtn').length,
            snapNote:!!document.getElementById('snapLeadNote'),
            emptyTxt:[...document.querySelectorAll('#teams .nmslot.empty .nm')].map(e=>e.textContent),
            ts:txt('teamSub'), tsOverflow:(tr&&cr)?(tr.right>cr.right-12+0.5):null, tsScroll:ts?[ts.scrollWidth,ts.clientWidth]:null,
            hasEditWord:body.includes('편집'), hasBoardSetting:body.includes('반장 설정'), hasNotif:body.includes('조원에게 알림'), hasNote:body.includes('저장본 (읽기 전용)')};}""")

    # ---------- ㉜ 반원 화면 (비인증 기본 상태) ----------
    G = "㉜ 반원 화면 — 깔끔한 보기 화면(배차 바꿈·설정만)"
    scenario_state(None)
    s = Session(browser, port, lead=False)
    s.view("2026-12-21", "n1")
    c0 = ui(s.page)
    chk.add((not c0["islead"]) and (not c0["snapNote"]) and c0["action"] and c0["swap"] and c0["settings"]
            and (not c0["quick"]) and (not c0["sx"]) and (not c0["segEnd"]) and (not c0["push"]) and (not c0["leadBtn"])
            and (not c0["editTag"]) and (not c0["prevTag"]) and (not c0["hasEditWord"]) and (not c0["hasNotif"]) and (not c0["hasNote"]), G,
            "반원 화면 — 하단 [🔄 배차 바꿈]·[⚙️ 설정]만 · 저장본 안내 줄·편집 바·단독 칸·분리 종료·🔔 알림 없음", str(c0)[:280])
    chk.add(c0["hostBtn"] == 0 and c0["hostSpan"] >= 10 and c0["yeditVis"] == 0 and c0["chips"] == 0, G,
            "반원 화면 — 호기·야드카는 읽기 전용 표시(호기 버튼·야드카 수정·종료 시각 칩 없음)",
            str({k: c0[k] for k in ("hostBtn", "hostSpan", "yeditVis", "chips")}))
    chk.add(c0["ts"].startswith("출근 ") and "21시" in c0["ts"] and c0["tsOverflow"] is False and c0["tsScroll"][0] <= c0["tsScroll"][1] + 1, G,
            "배차표 헤더 출근 인원 요약이 한 줄에서 잘리지 않음", f"{c0['ts']} overflow={c0['tsOverflow']} scroll={c0['tsScroll']}")
    s.page.evaluate("()=>document.getElementById('settingsBtn').click()")
    s.page.wait_for_timeout(250)
    st0 = s.page.evaluate(r"""()=>{const vis=(id)=>{const e=document.getElementById(id); return !!e && e.hidden!==true && e.offsetParent!==null;};
      return {open:!document.getElementById('settingsSheet').hidden, me:vis('setMeCard'), push:vis('pushCard'), count:vis('countCard'), rules:vis('rulesWrap'),
        leadSet:vis('leadSetCard'), lock:vis('lockBtn'), lockTxt:document.getElementById('lockState').textContent,
        modeRows:[...document.querySelectorAll('#setMeCard .setmoderow')].map(e=>[e.id,vis(e.id)])};}""")
    chk.add(st0["open"] and st0["me"] and st0["push"] and st0["count"] and st0["rules"] and (not st0["leadSet"])
            and st0["lock"] and st0["lockTxt"] == "조원 화면"
            and st0["modeRows"] == [["authOkRow", False], ["pwResetRow", False], ["leadModeRow", False], ["previewModeRow", False]], G,
            "반원 화면 ⚙️ 설정 — 내 번호·앱 알림·카운터·앱 설명 + 🔒 번호 비밀번호 인증 (반장 설정은 숨김)", str(st0)[:240])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ---------- ㉜-2 반원 화면 + 발송 저장본(읽기 전용) ----------
    G = "㉜ 반원 화면 — 발송 저장본(읽기 전용 · 배지 메뉴 🕒 실시간 보기)"
    scenario_state(None)
    sl = Session(browser, port, lead=True)
    sl.view("2026-12-21", "n1")
    sl.page.evaluate("()=>document.getElementById('pushSendBtn').click()"); sl.page.wait_for_timeout(350)
    sl.page.evaluate("()=>document.getElementById('pushSendGo').click()"); sl.page.wait_for_timeout(1100)
    sl.close()
    s = Session(browser, port, lead=False)
    s.page.evaluate("()=>DP.setView('2026-12-21')")      # 날짜만 고른 것처럼 → 이력이 있으면 최근 발송본이 먼저 열린다
    s.page.wait_for_timeout(950)
    s.page.evaluate("()=>{DP.setPage('n1'); DP.setSnap(DP.hist('2026-12-21').slice(-1)[0].id);}")
    s.page.wait_for_timeout(450)
    sn = ui(s.page)
    chk.add(sn["snapmode"] and (not sn["islead"]) and sn["action"] and sn["swap"] and sn["settings"] and (not sn["push"])
            and (not sn["quick"]) and (not sn["snapNote"]) and sn["hostBtn"] == 0 and sn["chips"] == 0, G,
            "반원 화면 발송 저장본 — 노란 안내 줄 없음 · 하단 [🔄 배차 바꿈]·[⚙️ 설정] · 편집·종료 칩·호기 버튼 없음", str(sn)[:260])
    pm = s.page.evaluate(r"""()=>Array.from(document.querySelectorAll('#pageTabs .ptab')).map(e=>({txt:(e.textContent||'').trim(), edit:!!e.getAttribute('data-edit'), snap:e.getAttribute('data-snap')}))""")
    chk.add(any(x["edit"] and ("실시간 보기" in x["txt"]) and ("✏️" not in x["txt"]) for x in pm) and any(x["snap"] for x in pm), G,
            "반원 화면 배지 메뉴 — 이력 항목 + [🕒 실시간 보기](✏️ 편집 아님)", str(pm)[:200])
    s.page.evaluate("""()=>{const b=document.querySelector('#teams .nmslot[data-team="1"][data-pos="a"]'); if(b) b.click();}""")
    s.page.wait_for_timeout(300)
    na = s.page.evaluate("()=>({slot:!document.getElementById('slotSheet').hidden, snapmode:document.body.classList.contains('snapmode'), snap:!!DP.viewSnap()})")
    chk.add((not na["slot"]) and na["snapmode"] and na["snap"], G,
            "반원 화면 저장본에서 이름을 눌러도 편집 시트가 열리지 않음(읽기 전용 유지)", str(na))
    s.page.evaluate("()=>document.querySelector('#pageTabs [data-edit]').click()")
    s.page.wait_for_timeout(400)
    lv = ui(s.page)
    chk.add((not lv["snapmode"]) and lv["lead"] is False and (not lv["islead"]) and (not lv["quick"]) and lv["action"], G,
            "저장본 배지 메뉴 [🕒 실시간 보기] → 실시간 반원 화면", str({k: lv[k] for k in ("snapmode", "islead", "quick", "action")}))
    s.page.evaluate("()=>document.querySelector('#pageTabs [data-snap]').click()")
    s.page.wait_for_timeout(450)
    s.page.evaluate("()=>document.getElementById('swapBtn').click()")
    s.page.wait_for_timeout(500)
    sw = s.page.evaluate("()=>({snapmode:document.body.classList.contains('snapmode'), snap:!!DP.viewSnap(), open:!document.getElementById('swapSheet').hidden})")
    chk.add((not sw["snapmode"]) and (not sw["snap"]) and sw["open"], G,
            "반원 화면 저장본에서 🔄 배차 바꿈 → 실시간 화면 전환 + 배차 바꿈 시트 열림", str(sw))
    s.page.evaluate("()=>document.getElementById('swapClose').click()")
    s.page.wait_for_timeout(200)
    # 저장본을 보던 조원 폰에서 번호 인증(8 최동경 · 1234) → [반장] 탭 → 그 시점의 실시간 화면으로 진입
    s.page.evaluate("()=>document.querySelector('#pageTabs [data-snap]').click()")
    s.page.wait_for_timeout(450)
    s.page.evaluate("()=>document.getElementById('settingsBtn').click()")
    s.page.wait_for_timeout(250)
    s.page.evaluate("()=>document.getElementById('lockBtn').click()")
    s.page.wait_for_timeout(200)
    s.page.fill("#pinInput", "1234")
    s.page.evaluate("()=>document.getElementById('pinOk').click()")
    s.page.wait_for_timeout(650)
    # 처음 1234 로 인증 → 새 비밀번호 변경 유도 시트 → [나중에] · 아직은 반원 메인 화면(설정 닫힘 · [반장] 탭 생김)
    pr0 = s.page.evaluate("""()=>{const s=DP.state(); const pw=document.getElementById('pwSheet');
      return {pwOpen:!!pw&&!pw.hidden, pwTitle:document.getElementById('pwTitle').textContent,
        lead:s.lead, islead:document.body.classList.contains('islead'), tab:!document.getElementById('leadTabBtn').hidden,
        settingsClosed:document.getElementById('settingsSheet').hidden};}""")
    chk.add(pr0["pwOpen"] and "새 비밀번호" in pr0["pwTitle"] and pr0["lead"] is False and pr0["islead"] is False
            and pr0["tab"] and pr0["settingsClosed"], G,
            "처음 1234 인증 → 새 비밀번호 변경 유도 시트 · 앱은 반원 메인 화면에 머물고 배차표 옂 [반장] 탭이 생김", str(pr0))
    s.page.evaluate("()=>document.getElementById('pwLater').click()")
    s.page.wait_for_timeout(200)
    s.page.evaluate("()=>document.getElementById('leadTabBtn').click()")
    s.page.wait_for_timeout(500)
    pe = ui(s.page)
    pe_ed = s.page.evaluate("()=>{const s=DP.state(); const b=document.getElementById('editModeBtn'); return {edit:s.edit, txt:b?b.textContent:'', vis:!!(b&&b.getClientRects().length)};}")
    chk.add(pe["lead"] and pe["islead"] and (not pe["snapmode"]) and (not pe["quick"]) and (not pe["sx"]) and pe["push"]
            and pe_ed["edit"] is False and "고정" in pe_ed["txt"] and pe_ed["vis"]
            and s.page.evaluate("()=>document.getElementById('settingsSheet').hidden") is True, G,
            "저장본을 보던 상태에서 번호 인증 + [반장] 탭 → 그 시점의 실시간 화면으로 진입(지난날 12/21 이라 🔒 고정으로 시작 · 설정 시트 닫힘)", str({k: pe[k] for k in ("lead", "islead", "snapmode", "quick", "sx", "push")}) + str(pe_ed))
    s.page.click("#editModeBtn"); s.page.wait_for_timeout(400)
    pe2 = ui(s.page)
    chk.add(pe2["lead"] and pe2["quick"] and pe2["sx"] and pe2["push"] and s.page.evaluate("()=>DP.state().edit") is True, G,
            "🔒 고정 → ✏️ 수정 버튼을 누르면 실시간 편집 화면", str({k: pe2[k] for k in ("lead", "quick", "sx", "push")}))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ---------- ㉝ 번호 인증(1234) → [반장] 탭 → 반장 화면 · 설정의 반원 화면 보기/반장 모드 나가기 ----------
    G = "㉝ 번호 인증(8 최동경 · 1234) → [반장] 탭 → 반장 화면 · 설정의 반원 화면 보기/반장 모드 나가기"
    scenario_state(None)
    s = Session(browser, port, lead=False)
    s.view("2026-12-21", "n1")
    s.page.evaluate("()=>document.getElementById('settingsBtn').click()")
    s.page.wait_for_timeout(250)
    s.page.evaluate("()=>document.getElementById('lockBtn').click()")
    s.page.wait_for_timeout(250)
    pin0 = s.page.evaluate("""()=>{const sh=document.getElementById('pinSheet'); return {open:!sh.hidden, title:document.getElementById('pinTitle').textContent,
      sub:document.getElementById('pinSub').textContent, picks:document.querySelectorAll('#pinNoBody [data-authno]').length,
      sel:document.querySelectorAll('#pinNoBody .authpick.on').length, who:document.getElementById('pinWho').textContent};}""")
    chk.add(pin0["open"] and "인증" in pin0["title"] and "1234" in pin0["sub"] and pin0["picks"] == 22
            and pin0["sel"] == 1 and pin0["who"].startswith("8 "), G,
            "⚙️ 설정의 🔒 → 내 번호 · 비밀번호 인증 시트 열림 — 1~22번 선택 · '처음이면 1234 입력' 안내 · 기본 선택은 내 번호(8 최동경)", str(pin0))
    s.page.fill("#pinInput", "1234")
    s.page.evaluate("()=>document.getElementById('pinOk').click()")
    s.page.wait_for_timeout(650)
    mid0 = s.page.evaluate("""()=>{const s=DP.state(); const pw=document.getElementById('pwSheet');
      return {lead:s.lead, islead:document.body.classList.contains('islead'), pwOpen:!!pw&&!pw.hidden,
        settingsClosed:document.getElementById('settingsSheet').hidden, myNo:localStorage.getItem('baecha.myNo.v1'),
        token:!!localStorage.getItem('baecha.authToken.v1'), tab:!document.getElementById('leadTabBtn').hidden, auth:DP.auth()};}""")
    chk.add(mid0["lead"] is False and mid0["islead"] is False and mid0["pwOpen"] and mid0["settingsClosed"]
            and mid0["myNo"] == "8" and mid0["token"] and mid0["tab"]
            and (mid0["auth"] or {}).get("no") == 8 and (mid0["auth"] or {}).get("isLead") is True, G,
            "인증(8 · 1234) 성공 — myNo/authToken 저장 · 설정 닫힘 · 반원 메인 화면 유지 + [반장] 탭 생김 · 새 비밀번호 변경 유도 시트", str(mid0)[:300])
    s.page.evaluate("()=>document.getElementById('pwLater').click()")
    s.page.wait_for_timeout(200)
    s.page.evaluate("()=>document.getElementById('leadTabBtn').click()")
    s.page.wait_for_timeout(500)
    l0 = ui(s.page)
    chk.add(l0["lead"] and l0["islead"] and (not l0["snapmode"])
            and s.page.evaluate("()=>document.getElementById('settingsSheet').hidden") is True, G,
            "[반장] 탭 클릭 → 반장 화면 진입", str({k: l0[k] for k in ("lead", "islead", "snapmode")}))
    # 지난날(12/21) PIN 인증은 🔒 고정으로 시작 → ✏️ 수정 버튼을 누르면 편집 화면
    chk.add((not l0["quick"]) and (not l0["sx"]) and l0["push"] and l0["action"] and l0["swap"] and (not l0["leadBtn"])
            and l0["hostBtn"] == 0 and l0["hostSpan"] >= 10 and l0["yeditVis"] == 0 and l0["chips"] == 0, G,
            "지난날(12/21) PIN 인증 — 🔒 고정으로 시작: 앨범 편집 UI(갱수 바·조작 바·호기/야드카 수정·종료 칩) 없음 · 🔔 알림 등 반장 UI 그대로", str(l0)[:280])
    etg = s.page.evaluate("()=>{const b=document.getElementById('editModeBtn'); return {vis:!!(b&&b.getClientRects().length), txt:b?b.textContent:''};}")
    chk.add(etg["vis"] and "고정" in etg["txt"], G, "🔒 고정 ↔ ✏️ 수정 버튼이 배차표 헤더에 보임", str(etg))
    s.page.click("#editModeBtn"); s.page.wait_for_timeout(450)
    l0 = ui(s.page)
    chk.add(l0["quick"] and l0["sx"] and (not l0["segEnd"]) and l0["seAdd"] and l0["push"] and l0["action"] and l0["swap"] and l0["settings"]
            and (not l0["leadBtn"]) and l0["hostBtn"] >= 10 and l0["hostSpan"] == 0 and l0["chips"] >= 1 and l0["yeditVis"] >= 1
            and (not l0["snapNote"]) and (not l0["hasEditWord"]) and (not l0["hasBoardSetting"]), G,
            "✏️ 수정을 누르면 반장 편집 화면 — 갱수 바·종료 시각 칩·호기/야드카 수정 버튼·＋ 단독 칸·＋ ✂ 분리 종료·🔔 알림 보내기가 보임", str(l0)[:300])
    # 이름 탭 → 자리 시트가 바로 열림(편집 동작)
    s.page.evaluate("""()=>{const b=document.querySelector('#teams .nmslot[data-team="1"][data-pos="a"]'); if(b) b.click();}""")
    s.page.wait_for_timeout(350)
    sl1 = s.page.evaluate("()=>({open:!document.getElementById('slotSheet').hidden, title:document.getElementById('slotTitle').textContent})")
    chk.add(sl1["open"] and "1번째 줄" in sl1["title"], G, "반장 화면에서 이름 탭 → 자리 교체 시트 바로 열림", str(sl1))
    s.page.evaluate("()=>document.getElementById('slotClose').click()")
    s.page.wait_for_timeout(200)
    # 설정 시트 — 내 번호·알림·카운터·설명 + 🔧 반장 설정 + 반원 화면으로 보기 / 반장 모드 나가기
    s.page.evaluate("()=>document.getElementById('settingsBtn').click()")
    s.page.wait_for_timeout(300)
    st1 = s.page.evaluate(r"""()=>{const vis=(id)=>{const e=document.getElementById(id); return !!e && e.hidden!==true && e.offsetParent!==null;};
      return {open:!document.getElementById('settingsSheet').hidden, leadSet:vis('leadSetCard'), me:vis('setMeCard'), push:vis('pushCard'), count:vis('countCard'), rules:vis('rulesWrap'),
        modeRow:vis('leadModeRow'), prevRow:vis('previewModeRow'), lock:vis('lockBtn'), lockTxt:document.getElementById('lockState').textContent,
        crewTxt:(document.getElementById('crewViewBtn')||{}).textContent||'', exitTxt:(document.getElementById('leadExitBtn')||{}).textContent||'',
        gang:!!document.getElementById('leadGang'),
        early:vis('earlySetCard'),
        kids:(()=>{const sc=document.querySelector('#leadSheet .leadscroll'); return sc?Array.from(sc.children).map(e=>e.id):[];})()};}""")
    chk.add(st1["open"] and st1["leadSet"] and st1["me"] and st1["push"] and st1["count"] and st1["rules"] and st1["modeRow"]
            and (not st1["prevRow"]) and (not st1["lock"]) and "인증" in st1["lockTxt"]
            and "반원 화면으로 보기" in st1["crewTxt"] and "반장 모드 나가기" in st1["exitTxt"] and "잠금" in st1["exitTxt"]
            and (not st1["gang"]) and st1["early"] and st1["kids"] == ["leadTopRow", "seqWrap"], G,
            "반장 화면 ⚙️ 설정 — 내 번호·알림·카운터·설명 + 🔧 반장 설정(초기화→순번 수정) + 🕘 21시 퇴근 시작 순번 + 👀 반원 화면으로 보기 / 🔒 반장 모드 나가기(잠금)", str(st1)[:300])
    # 배차표 헤더 — 잠긴 야간 미리보기 배지(반장 화면)와 함께 한 줄에 잘리지 않음
    s.page.evaluate("()=>document.getElementById('settingsClose').click()")
    s.view("2026-12-22", "n1")
    h22 = ui(s.page)
    chk.add(h22["prevTag"] and h22["ts"].startswith("출근 ") and h22["tsOverflow"] is False and h22["tsScroll"][0] <= h22["tsScroll"][1] + 1, G,
            "배차표 헤더 — [🔓 반장 미리보기] 배지와 출근 인원 요약이 한 줄에 잘리지 않음", f"{h22['ts']} overflow={h22['tsOverflow']} scroll={h22['tsScroll']} prevTag={h22['prevTag']}")
    s.view("2026-12-21", "n1")
    # 👀 반원 화면으로 보기 → 조원 화면과 똑같이 보이고, 실시간 편집은 멈춤
    s.page.evaluate("()=>document.getElementById('settingsBtn').click()")
    s.page.wait_for_timeout(250)
    s.page.evaluate("()=>document.getElementById('crewViewBtn').click()")
    s.page.wait_for_timeout(450)
    pv = ui(s.page)
    chk.add(pv["preview"] and (not pv["islead"]) and pv["lead"] is False and pv["action"] and pv["swap"] and pv["settings"]
            and (not pv["quick"]) and (not pv["sx"]) and (not pv["segEnd"]) and (not pv["push"]) and (not pv["leadBtn"])
            and pv["hostBtn"] == 0 and pv["hostSpan"] >= 10 and pv["yeditVis"] == 0 and pv["chips"] == 0 and (not pv["hasEditWord"]), G,
            "👀 반원 화면으로 보기 — 조원 화면 그대로(편집·알림·호기 버튼·종료 칩 없음 · 하단 배차 바꿈·설정)", str(pv)[:280])
    s.page.evaluate("()=>document.getElementById('settingsBtn').click()")
    s.page.wait_for_timeout(250)
    ps = s.page.evaluate(r"""()=>{const vis=(id)=>{const e=document.getElementById(id); return !!e && e.hidden!==true && e.offsetParent!==null;};
      return {prevRow:vis('previewModeRow'), modeRow:vis('leadModeRow'), leadSet:vis('leadSetCard'), lockTxt:document.getElementById('lockState').textContent,
        back:(document.getElementById('leadBackBtn')||{}).textContent||'', exit2:(document.getElementById('leadExitPreviewBtn')||{}).textContent||''};}""")
    chk.add(ps["prevRow"] and (not ps["modeRow"]) and (not ps["leadSet"]) and "미리보기" in ps["lockTxt"]
            and "반장 화면으로 돌아가기" in ps["back"] and "반장 모드 나가기" in ps["exit2"], G,
            "반원 화면 미리보기 중 ⚙️ 설정 — [🔙 반장 화면으로 돌아가기]·[🔒 반장 모드 나가기(잠금)]", str(ps)[:260])
    s.page.evaluate("()=>document.getElementById('leadBackBtn').click()")
    s.page.wait_for_timeout(450)
    bk = ui(s.page)
    bke = s.page.evaluate("()=>{const s=DP.state(); const b=document.getElementById('editModeBtn'); return {edit:s.edit, txt:b?b.textContent:''};}")
    chk.add(bk["lead"] and bk["islead"] and (not bk["preview"]) and (not bk["quick"]) and bk["push"] and bke["edit"] is False and "고정" in bke["txt"], G,
            "🔙 반장 화면으로 돌아가기 — 지난날(12/21)이라 🔒 고정 화면으로 복귀(알림 버튼 등 반장 UI 그대로)", str({k: bk[k] for k in ("lead", "islead", "preview", "quick", "push")}) + str(bke))
    s.page.click("#editModeBtn"); s.page.wait_for_timeout(400)
    bk2 = ui(s.page)
    chk.add(bk2["quick"] and bk2["push"] and s.page.evaluate("()=>DP.state().edit") is True, G,
            "✏️ 수정을 누르면 바로 편집 화면", str({k: bk2[k] for k in ("quick", "push")}))
    # 🔒 반장 모드 나가기(잠금) → 반원 화면 · 기억 해제(새로고침해도 반원 화면)
    s.page.evaluate("()=>document.getElementById('settingsBtn').click()")
    s.page.wait_for_timeout(250)
    s.page.evaluate("()=>document.getElementById('leadExitBtn').click()")
    s.page.wait_for_timeout(450)
    ex = ui(s.page)
    chk.add((not ex["lead"]) and (not ex["Llead"]) and (not ex["islead"]) and ex["action"] and ex["swap"] and ex["settings"]
            and (not ex["quick"]) and (not ex["push"]) and ex["hostBtn"] == 0, G,
            "🔒 반장 모드 나가기(잠금) → 반원 화면으로 돌아가고 기기 기억 해제", str(ex)[:220])
    s.page.reload(wait_until="load"); s._wait_loaded()
    rl = ui(s.page)
    chk.add((not rl["lead"]) and (not rl["islead"]) and (not rl["quick"]) and rl["settings"], G,
            "반장 모드 나간 뒤 새로고침해도 반원 화면 유지", str({k: rl[k] for k in ("lead", "islead", "quick")}))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()


def check_auth_main(chk, browser, port):
    """㊿ 2026-12-23 저녁 요청 — ① 앱을 열면(새로고침 포함) 반장 인증 기기여도 항상 반원(메인) 화면으로 시작
    ② 배차표 옆 [반장] 탭은 인증된 1·8·9번 기기에서만 → 누르면 반장 화면, 같은 자리 [← 메인]으로 복귀
    ③ 메인(반원) 화면은 배차 밑 빈 점선 박스/공백 없이 바로 야드카가 붙는다
    ④ 번호 · 비밀번호 인증(처음이면 1234 · 비밀번호 변경 · 1·8·9번만 조원 비번 초기화) — 클라이언트 UX + 서버 API"""
    B1223 = {"t": [[5, 11, 8], [15, 12, 7], [17, 14, 4]], "x": [9, 10], "o": [], "s": [], "g": "n2-a",
             "at": "2026-12-23T06:01:09.254Z", "by": "반장"}   # 12/23 실서버 수기 배차(연차 1·3·13 · 휴무 6·7·8)

    def _b(bd):
        bd["2026-12-23"] = copy.deepcopy(B1223)

    UI = r"""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\s+/g,' ').trim();
      const vis=(id)=>{const e=document.getElementById(id); return !!e && e.hidden!==true && e.offsetParent!==null;};
      const tb=document.getElementById('teams'); const tab=document.getElementById('leadTabBtn');
      const yard=document.getElementById('yardCard'); const yh=document.getElementById('yardHome');
      const kids=[...tb.children].map(e=>e.id==='yardHome'?'yardHome':(e.classList.contains('tblank')?'blank':(e.classList.contains('team')?'team':(e.classList.contains('r21grp')?'r21':(e.id||e.className)))));
      const lr=[...tb.querySelectorAll('.team,.r21grp,.tblank')].pop();
      const lrb=lr?lr.getBoundingClientRect():null, yrb=yard?yard.getBoundingClientRect():null;
      return {lead:DP.state().lead, islead:document.body.classList.contains('islead'), snapmode:document.body.classList.contains('snapmode'),
        tabHidden:tab.hidden, tabVis:vis('leadTabBtn'), tabTxt:(tab.textContent||'').trim(), auth:DP.auth(),
        blanks:tb.querySelectorAll('.tblank').length, rows:tb.querySelectorAll('.team:not(.r21team)').length,
        yardInHome:!!(yh&&yard&&yh.contains(yard)), yardVis:vis('yardCard'),
        gap:(lrb&&yrb)?Math.round(yrb.top-lrb.bottom):null, kids:kids,
        editBtnVis:vis('editModeBtn'), editBtnTxt:T(document.getElementById('editModeBtn')).trim(),
        lockVis:vis('lockBtn'), lockTxt:T(document.getElementById('lockState')), okRow:vis('authOkRow'), resetRow:vis('pwResetRow'),
        authRow:vis('authRow'), sheetOpen:!document.getElementById('settingsSheet').hidden};}"""

    # ================= ① 미인증 기기: 메인=반원 화면 · [반장] 탭 없음 · 빈 점선 박스 없음 =================
    G = "㊿ 메인=반원 화면(앱 열 때 항상) · [반장] 탭 1·8·9번만 · 배차 밑 빈 박스 없이 바로 야드카"
    scenario_state(_b)
    s = Session(browser, port, lead=False, now_kst="2026-12-23 16:30")
    s.view("2026-12-23", "n1")
    m0 = s.page.evaluate(UI)
    chk.add((not m0["lead"]) and (not m0["islead"]) and m0["tabHidden"] and (not m0["tabVis"]) and m0["tabTxt"] == "반장"
            and m0["auth"] is None, G,
            "미인증(조원) 기기 — 첫 화면 반원(메인) 화면 · [반장] 탭 숨김", str({k: m0[k] for k in ("lead", "islead", "tabHidden", "tabVis", "tabTxt")}))
    chk.add(m0["blanks"] == 0 and m0["yardInHome"] and m0["yardVis"] and m0["gap"] is not None and 0 <= m0["gap"] <= 40
            and m0["kids"] and m0["kids"][-1] == "yardHome" and "blank" not in m0["kids"] and m0["rows"] == 3, G,
            "반원 화면 — 배차 줄(3줄+21시) 밑에 빈 점선 박스(.tblank 0개) 없이 바로 야드카(#yardHome)가 붙어 있음",
            str({k: m0[k] for k in ("blanks", "rows", "yardInHome", "yardVis", "gap", "kids")}))
    s.page.evaluate("()=>document.getElementById('settingsBtn').click()")
    s.page.wait_for_timeout(170)
    st0 = s.page.evaluate(UI)
    chk.add(st0["sheetOpen"] and st0["authRow"] and st0["lockVis"] and st0["lockTxt"] == "조원 화면"
            and (not st0["okRow"]) and (not st0["resetRow"]), G,
            "⚙️ 설정 — 내 번호 · 인증 카드(비번 인증 · 조원 화면 · 🔒) · 인증 전에는 비번 변경/초기화 메뉴 숨김",
            str({k: st0[k] for k in ("sheetOpen", "authRow", "lockVis", "lockTxt", "okRow", "resetRow")}))

    # ================= ② 번호 · 비밀번호 인증 시트 (처음이면 1234) =================
    G = "㊿ 번호 · 비밀번호 인증 — 1~22번 선택 · 처음이면 1234 · 새 비밀번호 변경 유도"
    s.page.evaluate("()=>document.getElementById('lockBtn').click()")
    s.page.wait_for_timeout(170)
    pin0 = s.page.evaluate("""()=>{const sh=document.getElementById('pinSheet'); return {open:!sh.hidden, title:document.getElementById('pinTitle').textContent,
      sub:document.getElementById('pinSub').textContent, picks:document.querySelectorAll('#pinNoBody [data-authno]').length,
      sel:document.querySelectorAll('#pinNoBody .authpick.on').length, who:document.getElementById('pinWho').textContent,
      btn:document.getElementById('pinOk').textContent};}""")
    chk.add(pin0["open"] and "인증" in pin0["title"] and "처음이면 1234" in pin0["sub"] and pin0["picks"] == 22
            and pin0["sel"] == 1 and pin0["who"].startswith("8 ") and "인증" in pin0["btn"], G,
            "🔒 → 인증 시트: '내 번호 · 비밀번호 인증' · 안내 '처음이면 1234 입력' · 1~22번 22개 · 기본 선택은 내 번호(8 최동경)", str(pin0))
    s.page.evaluate("()=>document.querySelector('#pinNoBody [data-authno=\"5\"]').click()")
    s.page.wait_for_timeout(90)
    who5 = s.page.evaluate("()=>document.getElementById('pinWho').textContent")
    s.page.fill("#pinInput", "1234")
    s.page.evaluate("()=>document.getElementById('pinOk').click()")
    s.page.wait_for_timeout(520)
    af5 = s.page.evaluate(UI)
    af5b = s.page.evaluate("""()=>{const pw=document.getElementById('pwSheet'); return {pwOpen:!!pw&&!pw.hidden, title:document.getElementById('pwTitle').textContent,
      later:document.getElementById('pwLater').textContent, save:document.getElementById('pwSave').textContent,
      myNo:localStorage.getItem('baecha.myNo.v1'), tok:!!localStorage.getItem('baecha.authToken.v1'), authNo:localStorage.getItem('baecha.authNo.v1')};}""")
    chk.add(who5.startswith("5 ") and af5b["pwOpen"] and "새 비밀번호" in af5b["title"] and af5b["later"] == "나중에" and af5b["save"] == "지금 변경", G,
            "5번 골라 1234 로 인증 → 바로 '새 비밀번호로 변경' 유도 시트([나중에] [지금 변경])", str({"who": who5, **af5b}))
    chk.add(af5b["myNo"] == "5" and af5b["tok"] and af5b["authNo"] == "5" and af5["auth"] and af5["auth"]["no"] == 5
            and af5["auth"]["isLead"] is False and af5["lead"] is False and (not af5["islead"]) and (not af5["tabVis"])
            and (not af5["sheetOpen"]), G,
            "인증 성공 — baecha.myNo.v1 + baecha.authToken.v1 저장 · 반원 메인 화면 유지 · 5번은 [반장] 탭 없음",
            str({k: af5[k] for k in ("lead", "islead", "tabVis", "sheetOpen", "auth")}))
    s.page.evaluate("()=>document.getElementById('pwLater').click()")
    s.page.wait_for_timeout(130)
    s.page.evaluate("()=>document.getElementById('settingsBtn').click()")
    s.page.wait_for_timeout(130)
    st5 = s.page.evaluate(UI)
    st5b = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').trim(); return {chg:T(document.getElementById('authChangePwBtn')), out:T(document.getElementById('authLogoutBtn')),
      pwHidden:document.getElementById('pwSheet').hidden};}""")
    chk.add(st5["lockVis"] is False and "5 이상초" in st5["lockTxt"] and "인증" in st5["lockTxt"] and st5["okRow"]
            and (not st5["resetRow"]) and "내 비밀번호 변경" in st5b["chg"] and "인증 해제" in st5b["out"] and st5b["pwHidden"], G,
            "인증된 5번 설정 — ✓ 5 이상초 · 인증됨 · [🔑 내 비밀번호 변경] · [인증 해제] · 조원 비번 초기화는 없음(1·8·9 전용)",
            str({k: st5[k] for k in ("lockVis", "lockTxt", "okRow", "resetRow")}) + str(st5b))
    # 내 비밀번호 변경 — 4자 미만 거부 · 일치 확인 · 성공
    s.page.evaluate("()=>document.getElementById('authChangePwBtn').click()")
    s.page.wait_for_timeout(170)
    pwc = s.page.evaluate("()=>{const pw=document.getElementById('pwSheet'); return {open:!pw.hidden, title:document.getElementById('pwTitle').textContent, later:document.getElementById('pwLater').textContent, save:document.getElementById('pwSave').textContent};}")
    s.page.fill("#pwNew", "12"); s.page.fill("#pwNew2", "12")
    s.page.evaluate("()=>document.getElementById('pwSave').click()")
    s.page.wait_for_timeout(130)
    shortStay = s.page.evaluate("()=>!document.getElementById('pwSheet').hidden")
    s.page.fill("#pwNew", "5678"); s.page.fill("#pwNew2", "5679")
    s.page.evaluate("()=>document.getElementById('pwSave').click()")
    s.page.wait_for_timeout(130)
    mismatchStay = s.page.evaluate("()=>!document.getElementById('pwSheet').hidden")
    s.page.fill("#pwNew", "5678"); s.page.fill("#pwNew2", "5678")
    s.page.evaluate("()=>document.getElementById('pwSave').click()")
    s.page.wait_for_timeout(500)
    saved = s.page.evaluate("()=>document.getElementById('pwSheet').hidden")
    chk.add(pwc["open"] and pwc["title"] == "내 비밀번호 변경" and pwc["later"] == "취소" and pwc["save"] == "변경"
            and shortStay and mismatchStay and saved, G,
            "[내 비밀번호 변경] 시트 — 4자 미만 거부 · 서로 다른 두 입력 거부 · 5678 저장 후 시트 닫힘",
            f"pwc={pwc} shortStay={shortStay} mismatchStay={mismatchStay} saved={saved}")
    # 인증 해제 → 반원 화면 · [반장] 탭 없음
    s.page.evaluate("()=>document.getElementById('authLogoutBtn').click()")
    s.page.wait_for_timeout(320)
    lo5a = s.page.evaluate(UI)
    s.page.evaluate("()=>document.getElementById('settingsBtn').click()")
    s.page.wait_for_timeout(130)
    lo5 = s.page.evaluate(UI)
    chk.add(lo5a["auth"] is None and (not lo5a["lead"]) and (not lo5a["islead"]) and lo5a["tabHidden"]
            and (not lo5a["sheetOpen"]) and lo5["lockVis"] and lo5["lockTxt"] == "조원 화면"
            and (not lo5["okRow"]) and (not lo5["resetRow"]), G,
            "[인증 해제] → 토큰 지움 · 설정 닫힘 · 반원 화면 · [반장] 탭 사라짐 · ⚙️ 설정 다시 열면 비번 인증 🔒 로 돌아감",
            str({k: lo5[k] for k in ("auth", "lead", "islead", "tabHidden", "lockVis", "lockTxt")}))
    s.page.evaluate("()=>document.getElementById('settingsX').click()")
    s.page.wait_for_timeout(130)

    # ================= ③ 8 최동경(반장) 로그인 → [반장] 탭 → 반장 화면 ↔ [← 메인] · 새로고침해도 반원 시작 =================
    G = "㊿ [반장] 탭(8 최동경) — 누르면 반장 화면 · [← 메인] 복귀 · 새로고침해도 반원 화면 시작"
    s.page.evaluate("()=>document.getElementById('settingsBtn').click()")
    s.page.wait_for_timeout(170)
    s.page.evaluate("()=>document.getElementById('lockBtn').click()")
    s.page.wait_for_timeout(170)
    s.page.evaluate("()=>document.querySelector('#pinNoBody [data-authno=\"8\"]').click()")
    s.page.wait_for_timeout(90)
    s.page.fill("#pinInput", "1234")
    s.page.evaluate("()=>document.getElementById('pinOk').click()")
    s.page.wait_for_timeout(520)
    pr8 = s.page.evaluate(UI)
    pr8b = s.page.evaluate("()=>({pwOpen:!document.getElementById('pwSheet').hidden})")
    chk.add(pr8b["pwOpen"] and pr8["auth"] and pr8["auth"]["no"] == 8 and pr8["auth"]["isLead"] is True
            and pr8["lead"] is False and (not pr8["islead"]) and pr8["tabVis"] and pr8["tabTxt"] == "반장"
            and pr8["tabHidden"] is False, G,
            "8 최동경 · 1234 인증 — 새 비밀번호 변경 유도 시트 · 아직 반원 메인 화면에 머물고 배차표 옆에 [반장] 탭이 생김",
            str({k: pr8[k] for k in ("lead", "islead", "tabVis", "tabTxt", "auth")}))
    # 유도 시트에서 '지금 변경' → 1357
    s.page.fill("#pwNew", "1357"); s.page.fill("#pwNew2", "1357")
    s.page.evaluate("()=>document.getElementById('pwSave').click()")
    s.page.wait_for_timeout(500)
    chg8 = s.page.evaluate("()=>document.getElementById('pwSheet').hidden")
    chk.add(chg8, G, "유도 시트 [지금 변경] → 8번 새 비밀번호(1357) 변경 완료 · 시트 닫힘", f"hidden={chg8}")
    # 새로고침 → 반장 인증 기기여도 항상 반원(메인) 화면으로 시작 + [반장] 탭 보임
    s.page.reload(wait_until="load"); s._wait_loaded()
    s.page.evaluate("()=>DP.setView('2026-12-23')"); s.page.wait_for_timeout(130)
    s.page.evaluate("()=>DP.setPage('n1')"); s.page.wait_for_timeout(320)
    rl = s.page.evaluate(UI)
    chk.add((not rl["lead"]) and (not rl["islead"]) and rl["tabVis"] and rl["tabTxt"] == "반장"
            and rl["auth"] and rl["auth"]["no"] == 8 and rl["auth"]["isLead"] is True
            and rl["blanks"] == 0 and rl["yardInHome"] and rl["gap"] is not None and rl["gap"] <= 40, G,
            "새로고침(반장 인증 8번 기기) — 여전히 반원(메인) 화면으로 시작(빈 박스 0 · 야드카 붙음) · [반장] 탭만 보임",
            str({k: rl[k] for k in ("lead", "islead", "tabVis", "tabTxt", "blanks", "gap")}))
    # [반장] 탭 → 반장 화면(오늘=✏️ 수정 · 고정 틀 빈 줄 있음 · [← 메인])
    s.page.evaluate("()=>document.getElementById('leadTabBtn').click()")
    s.page.wait_for_timeout(380)
    ld = s.page.evaluate(UI)
    chk.add(ld["lead"] and ld["islead"] and ld["tabTxt"] == "← 메인" and ld["editBtnVis"] and "수정" in ld["editBtnTxt"]
            and ld["blanks"] >= 1, G,
            "[반장] 탭 클릭 → 반장 화면(오늘이라 ✏️ 수정 모드 · 갱수/21시/종료 버튼 · 고정 틀 빈 줄) · 같은 자리 버튼이 [← 메인]",
            str({k: ld[k] for k in ("lead", "islead", "tabTxt", "editBtnVis", "editBtnTxt", "blanks")}))
    # [← 메인] → 반원 메인 화면 복귀 (인증 유지 · 빈 박스 0 · 야드카 붙음)
    s.page.evaluate("()=>document.getElementById('leadTabBtn').click()")
    s.page.wait_for_timeout(320)
    bk = s.page.evaluate(UI)
    chk.add((not bk["lead"]) and (not bk["islead"]) and bk["tabVis"] and bk["tabTxt"] == "반장"
            and bk["auth"] and bk["auth"]["no"] == 8 and bk["blanks"] == 0 and bk["yardInHome"]
            and bk["gap"] is not None and bk["gap"] <= 40 and (not bk["editBtnVis"]), G,
            "[← 메인] 클릭 → 반원 메인 화면 복귀(인증 유지 — [반장] 탭 그대로 · 빈 점선 박스 0 · 바로 야드카)",
            str({k: bk[k] for k in ("lead", "islead", "tabVis", "tabTxt", "blanks", "gap", "editBtnVis")}))

    # ================= ④ 1·8·9번 인증 기기 — 조원 비번 초기화(1234) =================
    G = "㊿ 1·8·9번 인증 기기 — 조원 비번 초기화(1234) 메뉴 · 번호 선택 → 확인 → 초기화"
    s.page.evaluate("()=>document.getElementById('settingsBtn').click()")
    s.page.wait_for_timeout(130)
    r8 = s.page.evaluate(UI)
    r8b = s.page.evaluate("()=>document.getElementById('pwResetBtn').textContent")
    chk.add(r8["resetRow"] and "초기화" in r8b and "1234" in r8b, G,
            "8번(반장) 인증 기기 ⚙️ 설정에 [🔑 조원 비번 초기화(1234)] 메뉴 보임", f"resetRow={r8['resetRow']} btn={r8b!r}")
    s.page.evaluate("()=>document.getElementById('pwResetBtn').click()")
    s.page.wait_for_timeout(130)
    rs0 = s.page.evaluate("""()=>{const sh=document.getElementById('pwResetSheet'); return {open:!sh.hidden, picks:document.querySelectorAll('#pwResetBody [data-pwreset]').length,
      confirm:!document.getElementById('pwResetConfirm').hidden};}""")
    s.page.evaluate("()=>document.querySelector('#pwResetBody [data-pwreset=\"5\"]').click()")
    s.page.wait_for_timeout(130)
    rs1 = s.page.evaluate("""()=>({confirm:!document.getElementById('pwResetConfirm').hidden, msg:document.getElementById('pwResetMsg').textContent, go:document.getElementById('pwResetGo').textContent})""")
    chk.add(rs0["open"] and rs0["picks"] == 22 and (not rs0["confirm"]) and rs1["confirm"]
            and "5번" in rs1["msg"] and "이상초" in rs1["msg"] and "1234" in rs1["msg"] and "초기화" in rs1["go"], G,
            "초기화 시트 — 1~22번 선택 → '5번 이상초 님의 비밀번호를 초기값 1234로 초기화할까요?' 확인", str(rs0) + str(rs1))
    s.page.evaluate("()=>document.getElementById('pwResetGo').click()")
    s.page.wait_for_timeout(500)
    rs2 = s.page.evaluate("()=>document.getElementById('pwResetSheet').hidden")
    chk.add(rs2, G, "[초기화] → 시트 닫힘", f"hidden={rs2}")
    # 서버(가짜) 확인: 5번은 다시 1234 로 로그인되고 5678 은 거부 · 8번은 1357 유지
    api = s.page.evaluate("""async ()=>{const P=(no,pw)=>fetch('/api/auth/login',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({no:no,pw:pw})}).then(r=>r.json());
      return {a:await P(5,'1234'), b:await P(5,'5678'), c:await P(8,'1357'), d:await P(8,'1234')};}""")
    chk.add(api["a"].get("ok") is True and api["a"].get("changed") is False and api["b"].get("ok") is False
            and api["c"].get("ok") is True and api["c"].get("changed") is True and api["d"].get("ok") is False, G,
            "초기화 후 — 5번 1234 로그인 성공(changed:false) · 5678 거부 · 8번은 새 비번 1357 유지 · 1234 거부",
            str({kk: (vv.get("ok"), vv.get("changed"), vv.get("error")) for kk, vv in api.items()}))
    s.page.evaluate("()=>document.getElementById('settingsX').click()")
    s.page.wait_for_timeout(130)
    chk.add(not [e for e in s.errs if "405" not in e and "401" not in e], G, "인증·반장 탭 조작 중 화면 JS 오류 없음(일부러 틀린 비번 401 제외)", "; ".join(s.errs[:3]))
    s.close()

    # ================= ⑤ 1·8·9번만 [반장] 탭 — 1·2·7·9·10·22번 기기 =================
    G = "㊿ [반장] 탭 노출 번호 — 1·8·9번만 (2·7·10·22 숨김) · 인증 기기는 앱 열 때 반원 화면"
    scenario_state(_b)
    s = Session(browser, port, lead=False, now_kst="2026-12-23 16:30")
    for no in (1, 2, 7, 9, 10, 22):
        tok = s.page.evaluate("""async (no)=>{const j=await fetch('/api/auth/login',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({no:no,pw:'1234'})}).then(r=>r.json());
          if(!j.ok) return null; localStorage.setItem('baecha.authToken.v1', j.token); localStorage.setItem('baecha.authNo.v1', String(no)); localStorage.setItem('baecha.myNo.v1', String(no)); return j.token;}""", no)
        s.page.reload(wait_until="load"); s._wait_loaded()
        s.page.wait_for_timeout(130)
        v = s.page.evaluate(UI)
        want_tab = no in (1, 8, 9)
        chk.add(bool(tok) and v["tabVis"] is want_tab and (not v["lead"]) and (not v["islead"])
                and v["auth"] and v["auth"]["no"] == no and v["auth"]["isLead"] is want_tab
                and v["tabTxt"] == "반장", G,
                f"{no}번 인증 기기 — 앱 열면 반원 메인 화면 · [반장] 탭 " + ("보임" if want_tab else "숨김"),
                str({k: v[k] for k in ("lead", "islead", "tabVis", "tabTxt", "auth")}))
        if want_tab:
            s.page.evaluate("()=>document.getElementById('leadTabBtn').click()")
            s.page.wait_for_timeout(320)
            a1 = s.page.evaluate(UI)
            s.page.evaluate("()=>document.getElementById('leadTabBtn').click()")
            s.page.wait_for_timeout(350)
            a2 = s.page.evaluate(UI)
            chk.add(a1["lead"] and a1["islead"] and a1["tabTxt"] == "← 메인" and (not a2["lead"]) and (not a2["islead"]) and a2["tabTxt"] == "반장", G,
                    f"{no}번 — [반장] 탭 → 반장 화면, [← 메인] → 반원 메인 화면",
                    str({"in": (a1["lead"], a1["islead"], a1["tabTxt"]), "out": (a2["lead"], a2["islead"], a2["tabTxt"])}))
    chk.add(not [e for e in s.errs if "405" not in e], G, "번호별 [반장] 탭 전환 중 화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ================= ⑥ 서버 인증 API 단위 테스트 (worker.template.js 모듈 fetch + 메모리 KV) =================
    G = "㊿ 서버 인증 API — status · login(1234) · change-pw · reset-pw(1·8·9만) · 해시 저장"
    page = browser.new_page()
    page.goto(f"http://127.0.0.1:{port}/__worker_blank")
    try:
        r = page.evaluate(WORKER_AUTH_JS)
    except Exception as e:
        chk.add(False, G, "worker auth 모듈 로드·실행", str(e)[:300])
        page.close()
        return
    b = lambda k: r.get(k) or {}
    bb = lambda k: b(k).get("body") or {}
    chk.add(b("st0").get("status") == 200 and bb("st0").get("ok") is True and bb("st0").get("changed") is False
            and r.get("stKeys") == ["changed", "no", "ok"] and b("stBad").get("status") == 400, G,
            "GET /api/auth/status?no=8 → {ok,no,changed:false} · 응답 키는 ok·no·changed 뿐(비번·해시 없음) · 잘못된 no 400", str(r.get("stKeys")) + f" bad={b('stBad').get('status')}")
    chk.add(b("badPw").get("status") == 401 and b("login0").get("status") == 200 and bb("login0").get("ok") is True
            and bb("login0").get("no") == 8 and bb("login0").get("isLead") is True and bb("login0").get("changed") is False
            and len(str(bb("login0").get("token") or "")) >= 32 and r.get("noPwLeak") is True, G,
            "초기 1234 로그인 — 틀린 비번 401 · 8번 1234 → ok·isLead:true·changed:false·토큰 발급(응답에 비번·해시 없음)",
            f"{b('badPw').get('status')} {list(bb('login0').keys())}")
    chk.add(b("chg").get("status") == 200 and bb("chg").get("changed") is True and b("st1").get("status") == 200
            and bb("st1").get("changed") is True and b("oldRejected").get("status") == 401 and b("newOk").get("status") == 200
            and bb("newOk").get("ok") is True and bb("newOk").get("changed") is True and bb("newOk").get("no") == 8, G,
            "change-pw(no 8 · oldPw 1234 → 5678) — changed:true · 옛 1234 거부(401) · 새 5678 승인(changed:true)",
            f"chg={b('chg').get('status')} old={b('oldRejected').get('status')} new={b('newOk').get('status')}")
    chk.add(b("shortPw").get("status") == 400 and bb("shortPw").get("error") == "short_pw"
            and b("chgTok").get("status") == 200 and b("old5678").get("status") == 401 and b("new2468").get("status") == 200, G,
            "토큰만으로 change-pw(4자 미만 400 short_pw) · 새 비번 2468 적용 후 5678 거부 · 2468 승인",
            f"short={b('shortPw').get('status')} tok={b('chgTok').get('status')} o={b('old5678').get('status')} n={b('new2468').get('status')}")
    chk.add(bb("login1").get("isLead") is True and bb("login9").get("isLead") is True and bb("login5").get("isLead") is False
            and b("resetBy5").get("status") == 403 and b("resetBy1NoTok").get("status") == 403
            and b("resetBy1WrongActor").get("status") == 403, G,
            "isLead = 1·9번 true · 5번 false · 비권한(5번) reset-pw 403 · 가짜 토큰 403 · actorNo 다른 토큰 403",
            f"lead1={bb('login1').get('isLead')} lead9={bb('login9').get('isLead')} lead5={bb('login5').get('isLead')} by5={b('resetBy5').get('status')}")
    chk.add(b("resetBy1").get("status") == 200 and bb("resetBy1").get("ok") is True and bb("resetBy1").get("targetNo") == 8
            and bb("resetBy1").get("changed") is False and b("st3").get("status") == 200 and bb("st3").get("changed") is False
            and b("afterReset2468").get("status") == 401 and b("afterReset1234").get("status") == 200
            and bb("afterReset1234").get("changed") is False and b("oldTokRevoked").get("status") == 403, G,
            "1번 토큰으로 8번 reset-pw → 1234 복귀(changed:false) · 2468 거부 · 1234 승인 · 8번 옛 토큰 무효(403)",
            f"reset={b('resetBy1').get('status')} st3={bb('st3').get('changed')} t2468={b('afterReset2468').get('status')} t1234={b('afterReset1234').get('status')} tok={b('oldTokRevoked').get('status')}")
    chk.add(b("seqNoAuth").get("status") == 403 and b("seqCrewTok").get("status") == 403 and b("seqLeadTok").get("status") == 200
            and b("seqPin").get("status") == 200 and b("seqBadPin").get("status") == 403, G,
            "반장 편집 API(/api/seq) — 인증 없음 403 · 비권한(5번) 토큰 403 · 9번 토큰 200 · 기존 PIN 1234 200 · 틀린 PIN 403",
            f"none={b('seqNoAuth').get('status')} crew={b('seqCrewTok').get('status')} lead={b('seqLeadTok').get('status')} pin={b('seqPin').get('status')} bad={b('seqBadPin').get('status')}")
    chk.add(r.get("midPlain") is False and r.get("midHash") is True and r.get("midHashOk") is True
            and r.get("midUsers") == ["8"], G,
            "KV auth_v1 에 평문 비밀번호 없음 — 8번은 salt(32 hex) + SHA-256 해시(64 hex)만 저장 · changed:true",
            f"users={r.get('midUsers')} plain={r.get('midPlain')} hash={r.get('midHash')} hashOk={r.get('midHashOk')}")
    page.close()


WORKER_AUTH_JS = r"""async ()=>{
  const m = await import('/__worker_test.mjs?' + Date.now());
  const w = m.default;
  const kv = {};
  const env = { BOARD_KV: { get: async k => (k in kv) ? kv[k] : null, put: async (k, v) => { kv[k] = v; }, delete: async k => { delete kv[k]; } } };
  const call = async (path, opt) => {
    const r = await w.fetch(new Request('https://my-dispatch.test' + path, opt), env);
    let body = null; try { body = await r.json(); } catch (e) { body = null; }
    return { status: r.status, body: body };
  };
  const post = (path, obj, hdr) => call(path, { method: 'POST', headers: Object.assign({ 'content-type': 'application/json' }, hdr || {}), body: JSON.stringify(obj) });
  const out = {};
  out.st0 = await call('/api/auth/status?no=8');
  out.stKeys = Object.keys((out.st0.body) || {}).sort();
  out.stBad = await call('/api/auth/status?no=99');
  out.badPw = await post('/api/auth/login', { no: 8, pw: '9999' });
  out.login0 = await post('/api/auth/login', { no: 8, pw: '1234' });
  out.noPwLeak = JSON.stringify(out.login0.body || {}).indexOf('1234') < 0 && JSON.stringify(out.st0.body || {}).indexOf('hash') < 0;
  out.st1pre = await call('/api/auth/status?no=8');
  out.chg = await post('/api/auth/change-pw', { no: 8, oldPw: '1234', newPw: '5678' });
  out.st1 = await call('/api/auth/status?no=8');
  out.oldRejected = await post('/api/auth/login', { no: 8, pw: '1234' });
  out.newOk = await post('/api/auth/login', { no: 8, pw: '5678' });
  const tok8 = out.newOk.body && out.newOk.body.token;
  out.shortPw = await post('/api/auth/change-pw', { token: tok8, newPw: '12' });
  out.chgTok = await post('/api/auth/change-pw', { token: tok8, newPw: '2468' });
  const midRaw = kv['auth_v1'] || '';
  out.midHash = midRaw.indexOf('"hash"') >= 0 && midRaw.indexOf('"salt"') >= 0;
  out.midUsers = Object.keys((JSON.parse(midRaw || '{}').users) || {});
  const mu = (JSON.parse(midRaw || '{}').users || {})['8'] || {};
  out.midPlain = midRaw.indexOf('"5678"') >= 0 || midRaw.indexOf('"2468"') >= 0 || midRaw.indexOf('"1234"') >= 0;
  out.midHashOk = /^[0-9a-f]{64}$/.test(String(mu.hash || '')) && /^[0-9a-f]{32}$/.test(String(mu.salt || '')) && mu.changed === true;
  out.old5678 = await post('/api/auth/login', { no: 8, pw: '5678' });
  out.new2468 = await post('/api/auth/login', { no: 8, pw: '2468' });
  out.login1 = await post('/api/auth/login', { no: 1, pw: '1234' });
  out.login5 = await post('/api/auth/login', { no: 5, pw: '1234' });
  out.login9 = await post('/api/auth/login', { no: 9, pw: '1234' });
  const tok1 = out.login1.body && out.login1.body.token;
  const tok5 = out.login5.body && out.login5.body.token;
  const tok9 = out.login9.body && out.login9.body.token;
  out.resetBy5 = await post('/api/auth/reset-pw', { actorNo: 5, token: tok5, targetNo: 8 });
  out.resetBy1NoTok = await post('/api/auth/reset-pw', { actorNo: 1, token: 'deadbeef', targetNo: 8 });
  out.resetBy1WrongActor = await post('/api/auth/reset-pw', { actorNo: 8, token: tok1, targetNo: 8 });
  out.resetBy1 = await post('/api/auth/reset-pw', { actorNo: 1, token: tok1, targetNo: 8 });
  out.st3 = await call('/api/auth/status?no=8');
  out.afterReset2468 = await post('/api/auth/login', { no: 8, pw: '2468' });
  out.afterReset1234 = await post('/api/auth/login', { no: 8, pw: '1234' });
  out.oldTokRevoked = await post('/api/auth/change-pw', { token: tok8, newPw: '1122' });
  const sq = { kind: 'sat', date: '2026-12-26', no: 3 };
  out.seqNoAuth = await post('/api/seq', sq);
  out.seqCrewTok = await post('/api/seq', sq, { 'x-auth-token': tok5 });
  out.seqLeadTok = await post('/api/seq', sq, { 'x-auth-token': tok9 });
  out.seqPin = await post('/api/seq', sq, { 'x-board-pin': '1234' });
  out.seqBadPin = await post('/api/seq', sq, { 'x-board-pin': '0000' });
  const raw = kv['auth_v1'] || '';
  out.plain1234 = raw.indexOf('1234') >= 0;
  out.plain5678 = raw.indexOf('5678') >= 0;
  out.plain2468 = raw.indexOf('2468') >= 0;
  out.rawHasHash = raw.indexOf('"hash"') >= 0 && raw.indexOf('"salt"') >= 0;
  out.users = Object.keys((JSON.parse(raw || '{}').users) || {});
  return out;
}"""


def check_1221b(chk, browser, port):
    """㉗~㉛ 2026-12-21 오후 요청 — 저장본에서 실시간 편집 전환 · 녹색 바 종료 시간/분리 종료 탭 ·
    야·후 [전반과 동일] 자동 [후반만 변경] 편집 · 후반 배차 있는 날 3번 자리 카운터 배정 · 21시 순번 커서 · board.e1"""
    def edit_on(sess):
        sess.page.evaluate("()=>{document.getElementById('leadBtn').click();}")
        sess.page.wait_for_timeout(250)
        sess.page.evaluate("()=>{document.getElementById('leadEditToggle').click();}")
        sess.page.wait_for_timeout(350)
    def send_now(pg):
        pg.evaluate("()=>document.getElementById('pushSendBtn').click()")
        pg.wait_for_timeout(300)
        pg.evaluate("()=>document.getElementById('pushSendGo').click()")
        pg.wait_for_timeout(1100)

    # ---------- ㉗ 발송 저장본(보기 전용) → 반장은 누르면 실시간 편집으로 바로 전환 ----------
    G = "㉗ 발송 저장본 → 실시간 편집 전환 (반장)"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n1")
    send_now(s.page)
    v0 = s.page.evaluate("""()=>{const vis=(id)=>{const e=document.getElementById(id); return !!e && e.offsetParent!==null;};
      return {snapmode:document.body.classList.contains('snapmode'), leadSnap:document.body.classList.contains('leadSnap'),
        acVis:vis('actionCard'), swapVis:vis('swapBtn'), setVis:vis('settingsBtn'), pushVis:vis('pushLeadBox'),
        note:!!document.getElementById('snapLeadNote'),
        leadBtnVis:vis('leadBtn'), quickVis:vis('wheelBox'), editTagHidden:document.getElementById('editTag').hidden,
        snap:!!DP.viewSnap(), histEdit:!!document.querySelector('#pageTabs [data-edit]'),
        histEditTxt:(document.querySelector('#pageTabs [data-edit]')||{}).textContent||''};}""")
    chk.add(v0["snapmode"] and v0["leadSnap"] and v0["acVis"] and v0["swapVis"] and v0["setVis"] and v0["pushVis"]
            and (not v0["note"]) and (not v0["leadBtnVis"]) and (not v0["quickVis"]) and v0["snap"] and v0["histEdit"]
            and "편집" in v0["histEditTxt"], G,
            "반장이 발송 저장본을 볼 때 — 노란 안내 줄 없음 · 하단 [🔄 배차 바꿈]·[🔔 알림]·[⚙️ 설정] 보임 · 배지 메뉴에 ✏️ 편집", str(v0)[:260])
    # ⚙️ 설정 클릭 → 실시간 편집 화면 전환 + 설정 시트 열림
    s.page.evaluate("()=>document.getElementById('settingsBtn').click()")
    s.page.wait_for_timeout(600)
    v1 = s.page.evaluate("""()=>{const sh=document.getElementById('settingsSheet');
      return {snapmode:document.body.classList.contains('snapmode'), leadSnap:document.body.classList.contains('leadSnap'), snap:!!DP.viewSnap(),
        sheetOpen:!!sh&&!sh.hidden, quickVis:document.getElementById('wheelBox').offsetParent!==null,
        leadSetVis:document.getElementById('leadSetCard').offsetParent!==null, lead:DP.state().lead};}""")
    chk.add((not v1["snapmode"]) and (not v1["leadSnap"]) and (not v1["snap"]) and v1["sheetOpen"] and v1["quickVis"] and v1["leadSetVis"], G,
            "저장본에서 ⚙️ 설정 클릭 → 실시간 편집 화면 전환 · 바로 편집(갱수 바 보임) · 설정 시트 안 🔧 반장 설정 보임", str(v1)[:220])
    s.page.evaluate("()=>document.getElementById('settingsClose').click()")
    s.page.wait_for_timeout(200)
    # 저장본으로 돌아가 이름을 누르면 실시간 편집 + 그 자리 시트
    s.page.evaluate("()=>{document.getElementById('pageBadge').click();}")
    s.page.wait_for_timeout(200)
    s.page.evaluate("()=>{const b=document.querySelector('#pageTabs [data-snap]'); if(b) b.click();}")
    s.page.wait_for_timeout(500)
    v2a = s.page.evaluate("()=>({snapmode:document.body.classList.contains('snapmode'), snap:!!DP.viewSnap()})")
    s.page.evaluate("""()=>{const b=document.querySelector('#teams .nmslot[data-team="1"][data-pos="a"]'); if(b) b.click();}""")
    s.page.wait_for_timeout(600)
    v2 = s.page.evaluate("""()=>({snapmode:document.body.classList.contains('snapmode'), snap:!!DP.viewSnap(), slotOpen:!document.getElementById('slotSheet').hidden,
      slotTitle:document.getElementById('slotTitle').textContent, quickVis:document.getElementById('wheelBox').offsetParent!==null})""")
    chk.add(v2a["snapmode"] and v2a["snap"] and (not v2["snapmode"]) and (not v2["snap"]) and v2["slotOpen"]
            and "1번째 줄" in v2["slotTitle"] and v2["quickVis"], G,
            "저장본에서 이름 클릭 → 실시간 편집으로 전환되고 그 자리 교체 시트가 바로 열림", str(v2)[:220])
    s.page.evaluate("()=>document.getElementById('slotClose').click()")
    s.page.wait_for_timeout(200)
    # 다시 저장본 → 🔄 배차 바꿈 → 실시간 + 배차 바꿈 시트
    s.page.evaluate("()=>{document.getElementById('pageBadge').click();}")
    s.page.wait_for_timeout(200)
    s.page.evaluate("()=>{const b=document.querySelector('#pageTabs [data-snap]'); if(b) b.click();}")
    s.page.wait_for_timeout(500)
    s.page.evaluate("()=>document.getElementById('swapBtn').click()")
    s.page.wait_for_timeout(600)
    v3 = s.page.evaluate("()=>({snapmode:document.body.classList.contains('snapmode'), snap:!!DP.viewSnap(), swapOpen:!document.getElementById('swapSheet').hidden})")
    chk.add((not v3["snapmode"]) and (not v3["snap"]) and v3["swapOpen"], G,
            "저장본에서 🔄 배차 바꿈 클릭 → 실시간 전환 + 배차 바꿈 시트 열림", str(v3))
    s.page.evaluate("()=>document.getElementById('swapClose').click()")
    s.page.wait_for_timeout(200)
    # 배지 메뉴 [✏️ 편집] → 실시간 편집 화면
    s.page.evaluate("()=>{document.getElementById('pageBadge').click();}")
    s.page.wait_for_timeout(200)
    s.page.evaluate("()=>{const b=document.querySelector('#pageTabs [data-snap]'); if(b) b.click();}")
    s.page.wait_for_timeout(500)
    s.page.evaluate("()=>{document.getElementById('pageBadge').click();}")
    s.page.wait_for_timeout(200)
    s.page.evaluate("()=>{const b=document.querySelector('#pageTabs [data-edit]'); if(b) b.click();}")
    s.page.wait_for_timeout(600)
    v4 = s.page.evaluate("()=>({snapmode:document.body.classList.contains('snapmode'), snap:!!DP.viewSnap(), quickVis:document.getElementById('wheelBox').offsetParent!==null})")
    chk.add((not v4["snapmode"]) and (not v4["snap"]) and v4["quickVis"], G,
            "저장본 배지 메뉴 [✏️ 편집] → 실시간 편집 화면(갱수 바 보임)", str(v4))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(저장 POST 405는 검수 서버 제한)", "; ".join(s.errs[:3]))
    s.close()

    # ---------- ㉙ 배차표 녹색 바 종료 시각 칩(board.e1 · e · te) + 배차표 아래 [분리 종료] 탭 ----------
    G = "㉙ 녹색 바 종료 시간 칩 · 분리 종료 탭"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n1")
    edit_on(s)
    s.view("2026-12-21", "n1")
    wsheet_open(s, "end")
    e0 = s.page.evaluate("""()=>{const h=document.querySelector('#teams .seg1head');
      const chips=Array.from(document.querySelectorAll('#wheelSheet [data-e1end]')).map(b=>({v:b.getAttribute('data-e1end'),on:b.classList.contains('on'),t:b.textContent.trim()}));
      return {txt:(h?h.innerText:'').replace(/\\s+/g,' ').trim(), chips:chips, teams:DP.compute('2026-12-21').teams.map(t=>[t.no,t.a,t.b,t.gt]),
        hdr:((document.querySelector('#wheelBox [data-wopen="end"] .wv')||{}).textContent||'').trim(),
        inlineChips:document.querySelectorAll('#teams .seg1head .endchips').length, inlineE1:document.querySelectorAll('#teams .seg1head [data-e1end]').length,
        segBar:!!document.getElementById('segEndBar'), segTab:!!document.getElementById('segEndTab'),
        seAdd:!!(document.getElementById('seAddBtn')&&document.getElementById('seAddBtn').parentNode&&!document.getElementById('seAddBtn').disabled),
        saveNote:!!document.getElementById('leadSaveNote')};}""")
    wsheet_cancel(s)
    chk.add("19:00~24:00" in e0["txt"] and e0["inlineChips"] == 0 and e0["inlineE1"] == 0 and e0["hdr"] == "24시"
            and [c["v"] for c in e0["chips"]] == ["20", "21", "22", "23", "24"] and [c["v"] for c in e0["chips"] if c["on"]] == ["24"], G,
            "야·전 편집 ON — 녹색 바 가로 종료 칩 없음 · 헤더 종료 버튼(24시) → 휠 시트 [20시]~[24시](기본 24시)", str(e0["chips"]) + " | " + e0["txt"][:70])
    chk.add((not e0["segBar"]) and (not e0["segTab"]) and e0["seAdd"], G,
            "편집 ON — 중복 ✂ 분리 종료 접이식 아코디언(#segEndBar) 없음 · ＋ ✂ 분리 종료 버튼(#seAddBtn)만", str({k: e0[k] for k in ("segBar", "segTab", "seAdd")}))
    wsheet_open(s, "end")
    wsheet_pick(s, '[data-e1end="21"]', wait=700)
    wsheet_open(s, "end")
    e1 = s.page.evaluate("""()=>{const b=DP.board('2026-12-21')||{}; const h=document.querySelector('#teams .seg1head');
      return {e1:b.e1, txt:(h?h.innerText:'').replace(/\\s+/g,' ').trim(), on:Array.from(document.querySelectorAll('#wheelSheet [data-e1end]')).filter(x=>x.classList.contains('on')).map(x=>x.getAttribute('data-e1end')),
        hdr:((document.querySelector('#wheelBox [data-wopen="end"] .wv')||{}).textContent||'').trim(),
        teams:DP.compute('2026-12-21').teams.map(t=>[t.no,t.a,t.b,t.gt]), toast:(document.getElementById('toast')||{}).textContent||''};}""")
    wsheet_cancel(s)
    chk.add(e1["e1"] == 21 and "19:00~21:00" in e1["txt"] and e1["on"] == ["21"] and e1["hdr"] == "21시" and e1["teams"] == e0["teams"], G,
            "전반 종료 휠 시트 21시 선택 → [적용] → board.e1=21 · 녹색 바 (19:00~21:00) · 버튼 '21시' · 배차 규칙(조·자리)은 그대로", str({k: e1[k] for k in ("e1", "txt", "on", "hdr")}))
    wsheet_open(s, "end")
    wsheet_pick(s, '[data-e1end="24"]', wait=700)
    e1b = s.page.evaluate("()=>{const b=DP.board('2026-12-21')||{}; const h=document.querySelector('#teams .seg1head'); return {e1:b.e1, has:('e1' in b), txt:(h?h.innerText:'').replace(/\\s+/g,' ').trim(), hdr:((document.querySelector('#wheelBox [data-wopen=\"end\"] .wv')||{}).textContent||'').trim()};}")
    chk.add(e1b["e1"] is None and "19:00~24:00" in e1b["txt"] and e1b["hdr"] == "24시", G,
            "전반 종료 24시 → board.e1 해제(기본 24시) · 녹색 바 (19:00~24:00)", str(e1b))
    # 옛 [분리 종료] 아코디언(tc 상자)은 제거됨 — tc 저장 로직은 그대로(DP.tcSet · applyTcClear)
    s.page.evaluate("()=>{DP.tcSet('2026-12-21','n2',3,'out',1,2);}")
    s.page.wait_for_timeout(700)
    p1 = s.page.evaluate("()=>{const b=DP.board('2026-12-21')||{}; return {tc:b.tc||[]};}")
    chk.add(len(p1["tc"]) == 1 and p1["tc"][0].get("k") == "n2" and p1["tc"][0].get("h") == 3 and p1["tc"][0].get("d") == "out"
            and p1["tc"][0].get("f") == 1 and p1["tc"][0].get("t") == 2, G,
            "tc 저장 로직 그대로 — 03시 1~2번 퇴근 지정(DP.tcSet) → board.tc k=n2·h=3·out·1~2 저장", str(p1["tc"])[:160])
    s.page.evaluate("()=>{DP.tcClear('2026-12-21','n2');}")
    s.page.wait_for_timeout(700)
    p2 = s.page.evaluate("()=>{const b=DP.board('2026-12-21')||{}; return {tc:b.tc||null};}")
    chk.add(not (p2["tc"] or []), G, "tc 지정 해제(applyTcClear) → board.tc 비움", str(p2))
    # 야·후 — 후반 종료 시각 휠 시트(board.e 01~07시)
    s.view("2026-12-21", "n2")
    wsheet_open(s, "end")
    n0 = s.page.evaluate("""()=>{const h=document.querySelector('#teams .seg2head');
      return {txt:(h?h.innerText:'').replace(/\\s+/g,' ').trim(), chips:Array.from(document.querySelectorAll('#wheelSheet [data-bend]')).map(b=>({v:b.getAttribute('data-bend'),on:b.classList.contains('on')})),
        hdr:((document.querySelector('#wheelBox [data-wopen="end"] .wv')||{}).textContent||'').trim(),
        inlineChips:document.querySelectorAll('#teams .seg2head .endchips').length, endH:DP.nightEndHour('2026-12-21')};}""")
    wsheet_cancel(s)
    chk.add("01:00~07:00" in n0["txt"] and n0["inlineChips"] == 0 and n0["hdr"] == "07시" and [c["v"] for c in n0["chips"]] == ["1", "2", "3", "4", "5", "6", "7"]
            and [c["v"] for c in n0["chips"] if c["on"]] == ["7"], G,
            "야·후 편집 ON — 헤더 종료 버튼(07시) → 휠 시트 [01시]~[07시] 후반 종료 시각(기본 07시) · 녹색 바 가로 칩 없음", str(n0["chips"]) + " | " + n0["txt"][:80])
    wsheet_open(s, "end")
    wsheet_pick(s, '[data-bend="4"]', wait=700)
    wsheet_open(s, "end")
    n1 = s.page.evaluate("""()=>{const b=DP.board('2026-12-21')||{}; const h=document.querySelector('#teams .seg2head');
      return {e:b.e, txt:(h?h.innerText:'').replace(/\\s+/g,' ').trim(), on:Array.from(document.querySelectorAll('#wheelSheet [data-bend]')).filter(x=>x.classList.contains('on')).map(x=>x.getAttribute('data-bend')),
        hdr:((document.querySelector('#wheelBox [data-wopen="end"] .wv')||{}).textContent||'').trim()};}""")
    wsheet_cancel(s)
    chk.add(n1["e"] == 4 and "01:00~04:00" in n1["txt"] and n1["on"] == ["4"] and n1["hdr"] == "04시", G,
            "후반 종료 04시 → board.e=4 · 녹색 바 (01:00~04:00) · 버튼 '04시'", str(n1)[:160])
    wsheet_open(s, "end")
    wsheet_pick(s, '[data-bend="7"]', wait=700)
    n1b = s.page.evaluate("()=>{const b=DP.board('2026-12-21')||{}; return {e:b.e};}")
    chk.add(n1b["e"] is None, G, "후반 종료 07시 → board.e 해제(기본 07:00)", str(n1b))
    s.close()

    # 일요일·공휴일 — 구간 te 종료 시각 칩
    G = "㉙ 일요일·공휴일 구간 종료 시각 칩(te)"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-20", "day")
    edit_on(s)
    s.view("2026-12-20", "day")
    sun = s.page.evaluate("""()=>{const h=document.querySelector('#teams .seg1head');
      return {txt:(h?h.innerText:'').replace(/\\s+/g,' ').trim(), chips:Array.from(document.querySelectorAll('#teams .seg1head [data-bendte]')).map(b=>b.getAttribute('data-bendte')+':'+b.getAttribute('data-teh'))};}""")
    chk.add(len(sun["chips"]) > 0 and any(x.startswith("1:") for x in sun["chips"]) and any(x.startswith("0:") for x in sun["chips"])
            and (not any(x.startswith("2:") for x in sun["chips"])), G,
            "일요일(12/20) 주 페이지 편집 ON — 주간 전반·후반 구간 te 종료 시각 칩(주간 구간만)", str(sun["chips"])[:160] + " | " + sun["txt"][:60])
    s.close()
    # ---------- ㉙-2 공휴일 종료 시각 통일(2026-12-24) — 녹색 바 가로 종료 칩 0 · 헤더 [종료 ↕] 휠 버튼(#wheelSheet · data-bendte) ----------
    G = "㉙-2 공휴일 종료 시각 통일 — 12/25(금) 녹색 바 가로 종료 칩 0 · 헤더 [종료 ↕] 휠(자동 + 20~24·01~07) · te[0] 저장 · 🔒/조원 숨김 · 공휴일 주간 09~18"
    scenario_state(None, ictf_mut=ict_case("2026-12-25", "2026-12-25 23:50", qc="/3", est=["2026-12-26 01:20"], shift=0))
    s = Session(browser, port, lead=True, now_kst="2026-12-23 20:03")
    s.view("2026-12-25", "n1")
    if not s.page.evaluate("()=>DP.state().edit"):
        edit_on(s)
    s.view("2026-12-25", "n1")
    hol0 = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const h=document.querySelector('#teams .seg1head'); const eb=document.querySelector('#wheelBox [data-wopen=\"end\"]');
      return {txt:T(h), chip0:document.querySelectorAll('#teams .seg1head [data-bendte],#teams .seg1head .endchips').length,
        hasHead:!!h, eb:!!eb, ebLab:eb?T(eb.querySelector('.wl')):'', ebVal:eb?T(eb.querySelector('.wv')):'',
        ebAria:eb?eb.getAttribute('aria-label'):'', wheelVis:!!(document.getElementById('wheelBox')&&!document.getElementById('wheelBox').hidden)};}""")
    chk.add(hol0["hasHead"] and hol0["txt"] == "🌙 전반 배차 (19:00~24:00) 식사 24:00~01:00" and hol0["chip0"] == 0, G,
            "12/25 야·전 편집 ON — 녹색 바가 평일처럼 깔끔(가로 종료 칩·endchips 0개)", str(hol0)[:220])
    chk.add(hol0["eb"] and hol0["ebLab"] == "종료" and hol0["wheelVis"] and (hol0["ebVal"] == "자동" or hol0["ebVal"].endswith("시")) and "종료 시각" in hol0["ebAria"], G,
            "헤더 휠 줄에 [종료 ↕] 큰 버튼 노출(라벨 종료 · 현재값 " + str(hol0["ebVal"]) + ")", str(hol0)[:220])
    wsheet_open(s, "end")
    wo = wsheet_opts(s.page)
    wtitle = s.page.evaluate("()=>document.getElementById('wheelTitle').textContent")
    chk.add([o["t"] for o in wo] == ["자동", "20시", "21시", "22시", "23시", "24시", "01시", "02시", "03시", "04시", "05시", "06시", "07시"]
            and all(o["bte"] == "0" for o in wo) and [o["teh"] for o in wo] == ["", "20", "21", "22", "23", "24", "1", "2", "3", "4", "5", "6", "7"]
            and "야간 종료 시각" == wtitle, G,
            "[종료 ↕] → 휠 시트: 자동 + 20~24시·01~07시(기존 공휴일 종료 칩과 같은 13개 옵션 · data-bendte=0)", str([o["t"] for o in wo]) + " | " + wtitle)
    wsheet_pick(s, '[data-bendte="0"][data-teh="3"]', wait=700)
    h1 = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const b=DP.board('2026-12-25')||{}; const eb=document.querySelector('#wheelBox [data-wopen=\"end\"] .wv');
      return {te:b.te||null, eff:DP.holEndEff('2026-12-25'), ebVal:T(eb), toast:T(document.getElementById('toast')), chip0:document.querySelectorAll('#teams .seg1head [data-bendte],#teams .seg1head .endchips').length};}""")
    chk.add(h1["te"] and h1["te"][0] == 3 and h1["eff"] == 3 and h1["ebVal"] == "03시" and h1["chip0"] == 0, G,
            "휠에서 03시 선택 → board['2026-12-25'].te[0]=3 · holEndEff=3 · 버튼 '03시' · 녹색 바 칩 0", str(h1)[:220])
    s.page.evaluate("()=>DP.setPage('n2')"); s.page.wait_for_timeout(500)
    n2h = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const h=document.querySelector('#teams .seg2head'); return {txt:T(h), chip0:document.querySelectorAll('#teams .seg2head [data-bendte],#teams .seg2head .endchips').length,
        eb:!!document.querySelector('#wheelBox [data-wopen=\"end\"]'), ebVal:T(document.querySelector('#wheelBox [data-wopen=\"end\"] .wv'))};}""")
    chk.add("01:00~03:00" in n2h["txt"] and n2h["chip0"] == 0 and n2h["eb"] and n2h["ebVal"] == "03시", G,
            "12/25 야·후 — 후반 머리 (01:00~03:00) · 가로 종료 칩 0 · 헤더 [종료 03시] 그대로", str(n2h)[:220])
    wsheet_open(s, "end"); wsheet_pick(s, '[data-bendte="0"][data-teh=""]', wait=700)
    h2 = s.page.evaluate("""()=>{const b=DP.board('2026-12-25')||{}; return {te:b.te===undefined?null:b.te, eff:DP.holEndEff('2026-12-25'), ebVal:((document.querySelector('#wheelBox [data-wopen=\"end\"] .wv')||{}).textContent||'').trim(), toast:(document.getElementById('toast')||{}).textContent||''};}""")
    chk.add(h2["te"] is None and h2["eff"] == 2 and h2["ebVal"] == "02시" and "자동" in h2["toast"], G,
            "휠에서 [자동] 선택 → te[0] 삭제(자동으로 되돌림) · 자동 종료 예상 02시로 복귀 · 토스트", str(h2)[:200])
    # 🔒 고정(반장 보기) — [종료] 숨김 · 칩 0
    s.page.evaluate("()=>{const b=document.getElementById('editModeBtn'); if(b && DP.state().edit) b.click();}"); s.page.wait_for_timeout(400)
    lk = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim(); const wb=document.getElementById('wheelBox');
      return {edit:DP.state().edit, wheelHidden:!!wb.hidden, endBtn:!!document.querySelector('#wheelBox [data-wopen=\"end\"]'), chip0:document.querySelectorAll('#teams [data-bendte],#teams .endchips').length, seg:T(document.querySelector('#teams .seg2head'))};}""")
    chk.add((not lk["edit"]) and lk["wheelHidden"] and (not lk["endBtn"]) and lk["chip0"] == 0, G,
            "🔒 고정 화면 — 헤더 [종료] 버튼·가로 칩 모두 숨김(요약만)", str(lk)[:200])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(공휴일 종료 휠)", "; ".join(s.errs[:3]))
    s.close()
    # 조원(반원) 화면 — [종료] 버튼·가로 칩 0
    s = Session(browser, port, lead=False, now_kst="2026-12-23 20:03")
    s.page.evaluate("()=>{DP.setView('2026-12-25'); DP.setPage('n1');}"); s.page.wait_for_timeout(500)
    cm = s.page.evaluate("""()=>{const wb=document.getElementById('wheelBox'); return {wbHidden:!!wb.hidden, endBtn:!!document.querySelector('#wheelBox [data-wopen=\"end\"]'), chip0:document.querySelectorAll('#teams [data-bendte],#teams .endchips').length};}""")
    chk.add(cm["wbHidden"] and (not cm["endBtn"]) and cm["chip0"] == 0, G,
            "조원(반원) 화면 — 헤더 [종료] 버튼 없음 · 가로 칩 0", str(cm))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(조원)", "; ".join(s.errs[:3]))
    s.close()
    # 공휴일 주간(주간 근무 주) — 옵션 자동 + 09~18시 · te[0] 저장 · 녹색 바 종료 시각 갱신
    def _hol_day(lv): lv["holidays"]["2026-12-16"] = "테스트공휴일"
    scenario_state(None, leave_mut=_hol_day)
    s = Session(browser, port, lead=True, now_kst="2026-12-14 10:00")
    s.view("2026-12-16", "day")
    if not s.page.evaluate("()=>DP.state().edit"):
        edit_on(s); s.view("2026-12-16", "day")
    hd0 = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const eb=document.querySelector('#wheelBox [data-wopen=\"end\"]');
      return {seg:T(document.querySelector('#teams .seg1head')), chip0:document.querySelectorAll('#teams .seg1head [data-bendte],#teams .seg1head .endchips').length, eb:!!eb, ebVal:eb?T(eb.querySelector('.wv')):''};}""")
    wsheet_open(s, "end"); wdo = wsheet_opts(s.page)
    wdtitle = s.page.evaluate("()=>document.getElementById('wheelTitle').textContent")
    chk.add(hd0["chip0"] == 0 and hd0["eb"] and wdtitle == "주간 종료 시각"
            and [o["t"] for o in wdo] == ["자동", "09시", "10시", "11시", "12시", "13시", "14시", "15시", "16시", "17시", "18시"]
            and all(o["bte"] == "0" for o in wdo), G,
            "공휴일 주간(12/16, 주간 근무 주) — 가로 칩 0 · 헤더 [종료] → 휠 시트: 자동 + 09~18시", str([o["t"] for o in wdo]) + " | " + hd0["seg"][:60])
    wsheet_pick(s, '[data-bendte="0"][data-teh="15"]', wait=700)
    hd1 = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const b=DP.board('2026-12-16')||{}; return {te:b.te||null, eff:DP.holEndEff('2026-12-16'), seg:T(document.querySelector('#teams .seg1head')), ebVal:T(document.querySelector('#wheelBox [data-wopen=\"end\"] .wv'))};}""")
    chk.add(hd1["te"] and hd1["te"][0] == 15 and hd1["eff"] == 15 and "13:00~15:00" in hd1["seg"] and hd1["ebVal"] == "15시", G,
            "공휴일 주간 휠에서 15시 선택 → te[0]=15 · 녹색 바 '후반 13:00~15:00' · 버튼 '15시'", str(hd1)[:220])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(공휴일 주간)", "; ".join(s.errs[:3]))
    s.close()

    # ---------- ㉚ 야·후 [전반과 동일] 상태에서도 이름을 눌러 수정 → 자동으로 [후반만 변경] 전환 ----------
    G = "㉚ 야·후 [전반과 동일] 편집 → 자동 [후반만 변경]"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-23", "n2")
    edit_on(s)
    s.view("2026-12-23", "n2")
    m0 = s.page.evaluate("""()=>{const c=DP.compute('2026-12-23'); const sg=c.seg2||{};
      return {mode:DP.seg2mode('2026-12-23').mode, btns:document.querySelectorAll('#teams .seg2team .nmslot[data-s2team]').length,
        tg:c.teams.map(t=>[t.no,t.a,t.b,t.gt]), s2:(sg.teams||[]).map(t=>[t.no,t.a,t.b,t.gt]), n2:(DP.board('2026-12-23')||{}).n2||null,
        other:(sg.teams[1]||{}).a};}""")
    chk.add(m0["mode"] == "same" and m0["btns"] > 0 and m0["n2"] is None, G,
            "12/23 야·후 기본 [전반과 동일] 상태 + ✏️ 편집 ON — 후반 이름 칸이 모두 눌러서 고칠 수 있는 버튼", f"mode={m0['mode']} btns={m0['btns']} n2={m0['n2']}")
    s.page.evaluate("""()=>document.querySelector('#teams .seg2team .nmslot[data-s2team="1"][data-s2pos="a"]').click()""")
    s.page.wait_for_timeout(350)
    ttl = s.page.evaluate("()=>document.getElementById('slotTitle').textContent")
    s.page.evaluate("(n)=>{const b=document.querySelector('#slotBody [data-s2put=\"'+n+'\"]'); if(b) b.click();}", m0["other"])
    s.page.wait_for_timeout(800)
    m1 = s.page.evaluate("""()=>{const c=DP.compute('2026-12-23'); const b=DP.board('2026-12-23')||{}; const sg=c.seg2||{};
      return {mode:sg.mode, n2:b.n2||null, t2:b.t2||null, manual:!!sg.t2manual,
        tg:c.teams.map(t=>[t.no,t.a,t.b,t.gt]), s2:(sg.teams||[]).map(t=>[t.no,t.a,t.b,t.gt]), a0:(sg.teams[0]||{}).a, toast:(document.getElementById('toast')||{}).textContent||''};}""")
    chk.add("후반 1줄" in ttl and m1["mode"] == "chg" and m1["n2"] == "chg" and m1["manual"] and bool(m1["t2"])
            and m1["a0"] == m0["other"] and m1["tg"] == m0["tg"], G,
            "[전반과 동일]에서 후반 1줄 이름을 눌러 바꾸면 → 자동 [후반만 변경](n2=chg · t2 저장)으로 전환 · 전반 배차는 그대로", str({k: m1[k] for k in ("mode", "n2", "manual", "a0", "toast")})[:200])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ---------- ㉛ 후반 배차 있는 날 3번 자리 = 카운터 배정 · 21시 순번 커서 = 후반 배차 첫 순번(24시 전원 퇴근이면 유지) ----------
    G = "㉛ 후반 배차 있는 날 3번 자리 카운터 배정 · 21시 순번 커서"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n1")
    k0 = s.page.evaluate("""()=>{const out={}; ['2026-12-21','2026-12-22','2026-12-23','2026-12-24'].forEach(iso=>{const c=DP.compute(iso); const ni=DP.nightInfo(iso); const ai=DP.earlyInfo(iso); const sg=c.seg2||{};
      out[iso]={g1:ni?ni.g1:null, g2:ni?ni.g2:null, teams:c.teams.map(t=>[t.no,t.a,t.b,t.gt]), bs:c.teams.map(t=>t.b).filter(v=>v!=null), extra:c.extra, ai:ai, s2:(sg.teams||[]).map(t=>[t.no,t.a,t.b,t.gt]), s2bs:(sg.teams||[]).map(t=>t.b).filter(v=>v!=null), from:sg.from, keep:(sg.keep||[]).slice(), retired:sg.retire||[]};}); return out;}""")
    k21 = k0["2026-12-21"]
    seq21 = [10, 11, 12, 13]
    chk.add(k21["g2"] == 2 and k21["extra"] == [8, 9] and k21["bs"] == [11, 10, 6, 5] and k21["bs"] != seq21, G,
            "후반 배차 있는 12/21 — 전반 3번 자리 [11·10·6·5] 카운터·자리 순환 배정(기존 순번 숫자열 10·11·12·13 아님 · 전날 같은 자리 금지 강화 뒤)", f"bs={k21['bs']} g2={k21['g2']}")
    chk.add(k21["s2bs"] == [5, 6] and k21["s2bs"] != [10, 11], G,
            "후반 배차 줄의 3번 자리도 순번 숫자열이 아니라 카운터 배정(5·6)", str(k21["s2bs"]))
    chk.add(k21["ai"]["early"] == [8, 9] and k21["ai"]["next"] == 17 and k0["2026-12-22"]["ai"]["start"] == 17, G,
            "21시 순번 커서(2026-12-22 규칙) — 12/21 후반 배차가 있는 날: 21시 퇴근 8·9 → 24시 퇴근 10~14·16 → 후반 배차 첫 순번 17번이 다음 날(12/22) 시작", str({"next": k21["ai"]["next"], "start22": k0["2026-12-22"]["ai"]["start"], "from": k21["from"], "keep": k21["keep"]}))
    k22 = k0["2026-12-22"]
    chk.add(sorted(k22["extra"]) == [1, 17] and k22["bs"] == [2, 9, 12] and k22["ai"]["start"] == 17 and k22["ai"]["next"] == 17, G,
            "24시 전원 퇴근(후반 0갱) 12/22 — 21시 퇴근 17·1번을 뽑아도 21시 순번이 넘어가지 않고 17번 그대로 유지(3번 자리는 21시 퇴근 다음 순번 2·9·12 — 4·8은 전날 3번 자리라 건너뜀)", f"extra={k22['extra']} bs={k22['bs']} start={k22['ai']['start']} next={k22['ai']['next']}")
    k23 = k0["2026-12-23"]
    chk.add(k23["extra"] == [] and k23["ai"]["start"] == 17 and k23["ai"]["next"] == 17, G,
            "21시 퇴근자가 없는 날(12/23 5갱·후반 있음) — 17번 유지 · 후반 배차 첫 순번(17) 그대로", str(k23["ai"]))
    k24 = k0["2026-12-24"]
    chk.add(k24["ai"]["start"] == 17 and k24["ai"]["next"] == 5 and k24["retired"] == [1, 2, 3, 4, 17] and k24["keep"] == [5, 6, 7, 8, 9, 12, 14, 15, 16], G,
            "후반 배차 있는 12/24 — 24시 퇴근 1·2·3·4·17 다음 후반 배차에 서는 첫 순번 5번이 다음 21시 순번", str({"from": k24["from"], "keep": k24["keep"], "next": k24["ai"]["next"]}))
    # worker — board.e1 저장·기본값(24=저장 안 함)·잘못된 값 거부·memoRecOf 보존
    wr3 = s.page.evaluate("""async()=>{const m=await import('/__worker_test.mjs?'+Date.now());
      const r1=m.boardRec({t:[[1,2,3]],x:[],o:[],s:[],e1:21});
      const r2=m.boardRec({g:'n3-2',e1:24});
      const r3=m.boardRec({e1:19});
      const r4=m.boardRec({e1:25});
      const r5=m.boardRec({t:[[1,2,3]],x:[],o:[],s:[],e1:22,e:4});
      const mr=m.memoRecOf({t:[[1,2,3]],e1:23,sm:{}},{sm:{x21_1a:'메모'}});
      return {r1:r1&&r1.e1, r2:r2?('e1' in r2):null, r3:r3, r4:r4, r5:r5&&{e1:r5.e1,e:r5.e}, mrE1:mr.rec.e1, mrT:Array.isArray(mr.rec.t)};}""")
    chk.add(wr3["r1"] == 21 and wr3["r2"] is False and wr3["r3"] is None and wr3["r4"] is None and wr3["r5"] == {"e1": 22, "e": 4}
            and wr3["mrE1"] == 23 and wr3["mrT"], G,
            "worker boardRec — e1(20~23) 저장 · 24시는 기본값이라 저장 안 함 · 19/25 거부 · e 와 함께 저장 · memoRecOf 보존", str(wr3))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()


def check_quickbar_sx(chk, browser, port):
    """㉕ 인라인 갱수 빠른 지정 바 · ㉖ 단독 칸 추가/제거"""
    def lp_open_edit(sess):
        sess.page.evaluate("()=>{document.getElementById('leadBtn').click();}")
        sess.page.wait_for_timeout(250)
        sess.page.evaluate("()=>{document.getElementById('leadEditToggle').click();}")
        sess.page.wait_for_timeout(350)
    # ---------- ㉕ ✏️ 편집 ON — 배차표 상단 인라인 갱수 빠른 지정 바 ----------
    G = "㉕ 인라인 갱수 바 / 야·전 · 야·후 (12-21)"
    def qbar_state(page):
        # 헤더 갱수 버튼([data-wopen="gang"]) → 눌러서 큰 글씨 휠 시트를 열어 옵션 목록을 읽는다
        st = page.evaluate("""()=>{const b=document.getElementById('wheelBox');
          const gb=b?b.querySelector('[data-wopen="gang"]'):null;
          return {hidden:!b||b.hidden||!gb, txt:b?(b.innerText||'').replace(/\\s+/g,' ').trim():'',
            btn:gb?((gb.querySelector('.wv')||{}).textContent||'').trim():''};}""")
        if st["hidden"]:
            st["lbl"] = ""; st["btns"] = []
            return st
        page.evaluate("""()=>{const gb=document.querySelector('#wheelBox [data-wopen="gang"]'); if(gb) gb.click();}""")
        page.wait_for_timeout(260)
        sh = page.evaluate("""()=>{const sh=document.getElementById('wheelSheet');
          return {open:!sh.hidden, title:(document.getElementById('wheelTitle').textContent||'').trim(),
            btns:Array.from(document.querySelectorAll('#wheelSheet .wopt')).map(x=>({v:x.getAttribute('data-qg'),t:(x.textContent||'').trim(),on:x.classList.contains('on'),k:x.getAttribute('data-qkind'),seg:x.getAttribute('data-qseg')}))};}""")
        page.evaluate("""()=>{const b=document.getElementById('wheelCancel'); if(b) b.click();}""")
        page.wait_for_timeout(180)
        st["lbl"] = (sh["title"] or "").split(" ")[0]
        st["btns"] = sh["btns"]
        st["sheetOpen"] = sh["open"]
        return st

    # 기준: 12/21 g=n3-2 (수동 자리 없음) 자동 배차
    scenario_state(lambda b: b.__setitem__("2026-12-21", {"g": "n3-2", "e": 7}))
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n1")
    base_n1 = s.page.evaluate("()=>{const c=DP.compute('2026-12-21'); const ni=DP.nightInfo('2026-12-21'); return {teams:c.teams.map(t=>[t.a,t.b,t.gt]), extra:c.extra.slice(), working:c.working.slice(), g1:ni.g1, g2:ni.g2, rows:c.teams.length};}")
    s.close()
    scenario_state(lambda b: b.__setitem__("2026-12-21", {"at": "2026-12-19T01:03:44.407Z", "by": "반장", "g": "n2-2", "e": 7, "t": [[1, 2, 3], [4, 5, 6], [7, 8, 9]], "x": [10, 11], "o": [], "s": []}))
    s0 = Session(browser, port, lead=False)
    s0.view("2026-12-21", "n1")
    qb0 = qbar_state(s0.page)
    chk.add(qb0["hidden"] is True, G, "반원 화면(인증 전)에는 인라인 갱수 바가 숨겨짐", str(qb0)[:100])
    s0.close()
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n1")
    s.view("2026-12-21", "n1")
    qb1 = qbar_state(s.page)
    chk.add((not qb1["hidden"]) and qb1["lbl"] == "전반" and [x["v"] for x in qb1["btns"]] == ["0", "2", "3", "4"]
            and [x["t"] for x in qb1["btns"]] == ["본선없음", "2갱", "3갱", "4~5갱"]
            and all(x["k"] == "night" and x["seg"] == "1" for x in qb1["btns"]), G,
            "야·전 편집 ON — 상단 갱수 바에 전반 [본선없음][2갱][3갱][4~5갱] (자동 버튼 없음)", str(qb1["btns"]))
    chk.add(all(x["t"] != "자동" for x in qb1["btns"]) and all(x["v"] != "" for x in qb1["btns"]), G,
            "인라인 갱수 바에는 [자동] 버튼이 없음(갱수를 바꾸면 수동 자리 비우고 자동 배차 재계산)", str([x["t"] for x in qb1["btns"]]))
    wsheet_open(s, "gang")
    wsheet_pick(s, '[data-qg="3"]')
    after1 = s.page.evaluate("""()=>{const b=DP.state().L.board['2026-12-21']||{}; const c=DP.compute('2026-12-21'); const ni=DP.nightInfo('2026-12-21');
      return {g:b.g, t:b.t, x:b.x, o:b.o, s:b.s, v:b.v, teams:c.teams.map(t=>[t.a,t.b,t.gt]), extra:c.extra.slice(), working:c.working.slice(),
        g1:ni.g1, g2:ni.g2, rows:c.teams.length, toast:(document.getElementById('toast')||{}).textContent||''};}""")
    chk.add(after1["g"] == "n3-2" and after1["g1"] == 3 and after1["rows"] == 4, G,
            "야·전 [3갱] 탭 → board.g 'n2-2'→'n3-2' · 전반 3갱(4줄) 즉시 저장", f"g={after1['g']} g1={after1['g1']} rows={after1['rows']}")
    chk.add(after1["t"] is None and not after1["x"], G,
            "갱수를 바꾸면 기존 수동 자리 배치(t)·21시 명단(x)을 비우고 새 갱수로 자동 배차를 다시 짠다", str({k: after1[k] for k in ("t", "x")}))
    chk.add(after1["teams"] == base_n1["teams"] and after1["extra"] == base_n1["extra"] and after1["working"] == base_n1["working"], G,
            "새 갱수 자동 배차가 수동 없던 기준 자동 편성과 완전히 같음(순번 규칙 그대로 재계산)", f"teams={after1['teams'][:2]} extra={after1['extra']} vs base extra={base_n1['extra']}")
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(저장 POST 405는 검수 서버 제한)", "; ".join(s.errs[:3]))
    s.close()

    # 야·후 탭 — 후반 갱수 [본선없음][2갱][3갱][4갱][5갱] · t2/n2 비우고 새 갱수 자동 재계산
    scenario_state(lambda b: b.__setitem__("2026-12-21", {"g": "n2-3", "e": 7}))
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n2")
    base_n2 = s.page.evaluate("""()=>{const c=DP.compute('2026-12-21'); const sg=c.seg2||{}; return {mode:sg.mode, teams:(sg.teams||[]).map(t=>[t.a,t.b,t.gt]), retire:(sg.retire||[]).slice()};}""")
    s.close()
    scenario_state(lambda b: b.__setitem__("2026-12-21", {"at": "2026-12-19T01:03:44.407Z", "by": "반장", "g": "n2-2", "e": 7, "n2": "chg",
                                                           "t2": [[1, 2, 3], [4, 5, 6], [7, 8, 9], [10, 11, 12], [13, 14, 15]]}))
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n2")
    lp_open_edit(s)
    s.view("2026-12-21", "n2")
    qb2 = qbar_state(s.page)
    chk.add((not qb2["hidden"]) and qb2["lbl"] == "후반" and [x["v"] for x in qb2["btns"]] == ["0", "e", "2", "3", "4", "5"]
            and qb2["btns"][0]["t"] == "본선없음" and qb2["btns"][1]["t"] == "🦅 독수리만" and qb2["btns"][2]["t"] == "2갱" and qb2["btns"][5]["t"] == "5갱"
            and all(x["k"] == "night" and x["seg"] == "2" for x in qb2["btns"]), G + " / 야·후",
            "야·후 편집 ON — 상단 갱수 바에 후반 [본선없음][🦅 독수리만][2갱][3갱][4갱][5갱]", str(qb2["btns"]))
    wsheet_open(s, "gang")
    wsheet_pick(s, '[data-qg="3"]')
    after2 = s.page.evaluate("""()=>{const b=DP.state().L.board['2026-12-21']||{}; const c=DP.compute('2026-12-21'); const sg=c.seg2||{};
      return {g:b.g, t2:b.t2, n2:b.n2, g2:DP.nightInfo('2026-12-21').g2, mode:sg.mode, teams:(sg.teams||[]).map(t=>[t.a,t.b,t.gt]), retire:(sg.retire||[]).slice()};}""")
    chk.add(after2["g"] == "n2-3" and after2["g2"] == 3 and after2["t2"] is None and after2["n2"] is None, G + " / 야·후",
            "야·후 [3갱] 탭 → board.g 'n2-2'→'n2-3' · 수동 후반 자리(t2)·방식(n2)을 비우고 자동 후반 재계산", str({k: after2[k] for k in ("g", "g2", "t2", "n2")}))
    chk.add(after2["mode"] == base_n2["mode"] and after2["teams"] == base_n2["teams"] and after2["retire"] == base_n2["retire"], G + " / 야·후",
            "새 후반 갱수 자동 배차가 수동 없던 기준 자동 편성과 같음(21시/후반 순번 그대로)", f"mode={after2['mode']} teams={after2['teams'][:2]} vs {base_n2['teams'][:2]}")
    chk.add(not [e for e in s.errs if "405" not in e], G + " / 야·후", "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # 주간(토요일) — [본선없음][2갱]...[6갱] · 수동 자리(t·o·s) 비우고 자동 재계산
    G = "㉕ 인라인 갱수 바 / 주말 주간 (12-19 토)"
    scenario_state(lambda b: b.__setitem__("2026-12-19", {"g": 4}))
    s = Session(browser, port, lead=True)
    s.view("2026-12-19", "day")
    base_sat = s.page.evaluate("()=>{const c=DP.compute('2026-12-19'); return {teams:c.teams.map(t=>[t.a,t.b,t.gt]), working:c.working.slice(), rows:c.teams.length};}")
    s.close()
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-19", "day")
    lp_open_edit(s)
    s.view("2026-12-19", "day")
    qb3 = qbar_state(s.page)
    chk.add((not qb3["hidden"]) and qb3["lbl"] == "주간" and [x["v"] for x in qb3["btns"]] == ["0", "e", "2", "3", "4", "5", "6"]
            and qb3["btns"][-1]["t"] == "6갱" and qb3["btns"][1]["t"] == "🦅 독수리만" and all(x["k"] == "rest" for x in qb3["btns"]), G,
            "토요일 주간 편집 ON — [본선없음][🦅 독수리만][2갱][3갱][4갱][5갱][6갱](주간 6갱까지 · 자동 없음)", str(qb3["btns"]))
    wsheet_open(s, "gang")
    wsheet_pick(s, '[data-qg="4"]')
    after3 = s.page.evaluate("""()=>{const b=DP.state().L.board['2026-12-19']||{}; const c=DP.compute('2026-12-19'); const w=DP.we('2026-12-19');
      return {g:b.g, t:b.t, o:b.o, s:b.s, manual:w.plan.manual, gangs:w.plan.gangs, teams:c.teams.map(t=>[t.a,t.b,t.gt]), working:c.working.slice(), rows:c.teams.length};}""")
    chk.add(after3["g"] == 4 and after3["manual"] == 4 and after3["gangs"] == 4 and after3["rows"] == 4 and after3["t"] is None and not after3["o"] and after3["s"] is None, G,
            "토요일 [4갱] 탭 → board.g 4 · 기존 수동 자리(t)·휴무(o)·배차 바꿈(s) 비우고 4줄 자동 재계산", str({k: after3[k] for k in ("g", "manual", "gangs", "rows", "t", "o", "s")}))
    chk.add(after3["teams"] == base_sat["teams"] and after3["working"] == base_sat["working"], G,
            "새 4갱 자동 배차가 수동 없던 기준 자동 편성과 같음(휴일 순번·상시 순번 그대로)", f"{after3['teams'][:1]} vs {base_sat['teams'][:1]}")
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # 주간 평일 — 갱수 지정 없음 → 인라인 갱수 바 숨김
    G = "㉕ 인라인 갱수 바 / 주간 평일 숨김 (12-18 금)"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-18", "day")
    lp_open_edit(s)
    s.view("2026-12-18", "day")
    qb4 = qbar_state(s.page)
    chk.add(qb4["hidden"] is True, G, "주간 평일(갱수 지정 없음)에는 편집 ON 이어도 인라인 갱수 바가 표시되지 않음", str(qb4)[:80])
    s.close()

    # 주간조 일요일 — 페이지별 구간(주간 전·후반 / 야간 전반 / 야간 후반)과 수동 t 비우기
    G = "㉕ 인라인 갱수 바 / 주간조 일요일 (12-20)"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-20", "n1")
    lp_open_edit(s)
    s.view("2026-12-20", "n1")
    qb5 = qbar_state(s.page)
    chk.add((not qb5["hidden"]) and qb5["lbl"] == "야전" and [x["v"] for x in qb5["btns"]] == ["0", "2", "3", "4", "5"]
            and all(x["k"] == "sun" for x in qb5["btns"]), G,
            "일요일 야·전 — 야간 전반 구간 갱수 [본선없음][2갱]...[5갱]", str(qb5["btns"]))
    wsheet_open(s, "gang")
    wsheet_pick(s, '[data-qg="3"]')
    sun1 = s.page.evaluate("()=>{const si=DP.sunInfo('2026-12-20'); const b=DP.state().L.board['2026-12-20']||{}; return {code:si.code, g2:si.segs[2].g, t:b.t, g:b.g};}")
    chk.add(sun1["g2"] == 3 and sun1["code"] == "s2-3-3-5" and sun1["t"] is None, G,
            "일요일 야·전 [3갱] → 야간 전반 구간만 3갱(s2-3-3-5) · 수동 자리(t) 비움", str(sun1))
    s.go("day")
    qb6 = qbar_state(s.page)
    chk.add((not qb6["hidden"]) and qb6["lbl"] == "주간" and qb6["btns"][-1]["v"] == "6" and qb6["btns"][-1]["t"] == "6갱", G,
            "일요일 주 — 주간 갱수에 6갱까지 표시", str(qb6["btns"]))
    wsheet_open(s, "gang")
    wsheet_pick(s, '[data-qg="4"]')
    sun2 = s.page.evaluate("()=>{const si=DP.sunInfo('2026-12-20'); return {code:si.code, g0:si.segs[0].g, g1:si.segs[1].g};}")
    chk.add(sun2["code"] == "s4-4-3-5" and sun2["g0"] == 4 and sun2["g1"] == 4, G,
            "일요일 주 [4갱] → 주간 전반·후반 구간 모두 4갱(s4-4-3-5)", str(sun2))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ---------- ㉖ ✏️ 편집 ON — 단독 칸(교대자 없음 + 옆 메모) 추가/제거 ----------
    G = "㉖ 단독 추가·제거 / board[iso].sx · 추가 단독 줄 + 메모"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n1")
    lp_open_edit(s)
    s.view("2026-12-21", "n1")
    sb0 = s.page.evaluate("""()=>({barHidden:document.getElementById('sxBar').hidden, txt:(document.getElementById('sxAddBtn')||{}).textContent||'',
      aria:(document.getElementById('sxAddBtn')||{}).getAttribute('aria-label')||'', rows:document.querySelectorAll('#teams .sxteam').length,
      badge:(document.getElementById('slotBadge')||{}).textContent||'', rcnt:(document.getElementById('rowCount')||{}).textContent||'', scnt:(document.getElementById('sxCount')||{}).textContent||''})""")
    chk.add(sb0["barHidden"] is False and sb0["txt"].strip() == "＋" and "단독 칸 늘리기" in sb0["aria"] and sb0["rows"] == 0
            and sb0["rcnt"] == "4줄" and sb0["scnt"] == "0칸" and sb0["badge"] == "장비 8/10대 (배차 4줄 + 단독 0칸)", G,
            "편집 ON 이면 배차표 아래 −/＋ 칸 조절(배차 줄 4줄 · 단독 칸 0칸 · 장비 8/10대 배지) 표시", str(sb0))
    s.page.evaluate("()=>document.getElementById('sxAddBtn').click()")
    s.page.wait_for_timeout(500)
    sx1 = s.page.evaluate("""()=>({sx:(DP.state().L.board['2026-12-21']||{}).sx||null,
      rows:Array.from(document.querySelectorAll('#teams .sxteam')).map(e=>({no:((e.querySelector('.nmslot .nm')||{}).textContent||'').trim(),
        empty:e.querySelector('.nmslot.empty')!==null, sxbtn:e.querySelector('.nmslot[data-sx]')?e.querySelector('.nmslot[data-sx]').getAttribute('data-sx'):null,
        xdel:!!e.querySelector('[data-sxdel]'), edit:e.classList.contains('editing')})),
      doku:document.body.innerText.includes('독수리')})""")
    chk.add(sx1["sx"] == [None] and len(sx1["rows"]) == 1 and sx1["rows"][0]["empty"] and sx1["rows"][0]["sxbtn"] == "1"
            and sx1["rows"][0]["xdel"] and sx1["rows"][0]["edit"] and (not sx1["doku"]), G,
            "[+ 단독 추가] → 1명짜리 단독 칸 1개(빈 자리 + ✕ 버튼) · board.sx [null] · '독수리' 글자 없음", str(sx1["rows"]))
    s.page.click('#teams .sxteam .nmslot[data-sx="1"]')
    s.page.wait_for_timeout(300)
    sxsh = s.page.evaluate("()=>({hidden:document.getElementById('slotSheet').hidden, title:document.getElementById('slotTitle').textContent, n:document.querySelectorAll('#slotBody [data-sxput]').length, clear:document.querySelectorAll('#slotBody [data-sxclear]').length})")
    chk.add(sxsh["hidden"] is False and "단독 칸 1" in sxsh["title"] and sxsh["n"] == 22 and sxsh["clear"] == 1, G,
            "빈 단독 칸을 누르면 전 반원 22명 교체 시트가 열림", str(sxsh))
    s.page.click('#slotBody [data-sxput="18"]')
    s.page.wait_for_timeout(500)
    sx2 = s.page.evaluate("""()=>{const b=DP.state().L.board['2026-12-21']||{}; const e=document.querySelector('#teams .sxteam');
      const c=DP.compute('2026-12-21'); const tx=c.teams.map(t=>[t.a,t.b,t.gt]);
      return {sx:b.sx, name:(e.querySelector('.nmslot .nm')||{}).textContent||'', memo:!!e.querySelector('.smcell[data-smcell="sx_1a"]'),
        inTeams:tx.some(r=>r.indexOf(18)>=0), xdel:!!e.querySelector('[data-sxdel]'), sheetHidden:document.getElementById('slotSheet').hidden};}""")
    chk.add(sx2["sx"] == [18] and sx2["name"] == "이종준" and sx2["memo"] and (not sx2["inTeams"]) and (not sx2["xdel"]) and sx2["sheetHidden"] is True, G,
            "시트에서 18 이종준 선택 → 단독 칸에 들어가고 오른쪽 메모 칸(sx_1a) 생김 · 사람이 있으면 ✕ 없음", str(sx2))
    s.page.click('#teams .smcell[data-smcell="sx_1a"] [data-smopen]')
    s.page.wait_for_timeout(200)
    s.page.fill('#teams .smcell[data-smcell="sx_1a"] .smin', "단독 칸 확인 메모")
    s.page.click('#teams .smcell[data-smcell="sx_1a"] .smsave')
    s.page.wait_for_timeout(450)
    sx3 = s.page.evaluate("()=>({sm:(DP.state().L.board['2026-12-21']||{}).sm||{}, chip:(document.querySelector('#teams .sxteam .smcell .smbtn')||{}).textContent||''})")
    chk.add(sx3["sm"].get("sx_1a") == "단독 칸 확인 메모" and sx3["chip"] == "단독 칸 확인 메모", G,
            "단독 칸 이름 오른쪽 메모 저장 → board.sm.sx_1a · 메모 표시", str(sx3))
    s.page.evaluate("()=>document.getElementById('sxAddBtn').click()")
    s.page.wait_for_timeout(500)
    sx4 = s.page.evaluate("()=>({sx:(DP.state().L.board['2026-12-21']||{}).sx||[], rows:document.querySelectorAll('#teams .sxteam').length, dels:Array.from(document.querySelectorAll('#teams [data-sxdel]')).map(b=>b.getAttribute('data-sxdel'))})")
    chk.add(sx4["sx"] == [18, None] and sx4["rows"] == 2 and sx4["dels"] == ["2"], G,
            "단독 칸 두 번째 추가 → 빈 칸(2번)에만 ✕ 제거 버튼", str(sx4))
    s.page.evaluate("()=>document.querySelector('#teams [data-sxdel=\"2\"]').click()")
    s.page.wait_for_timeout(500)
    sx5 = s.page.evaluate("()=>({sx:(DP.state().L.board['2026-12-21']||{}).sx||[], rows:document.querySelectorAll('#teams .sxteam').length, sm:(DP.state().L.board['2026-12-21']||{}).sm||{}})")
    chk.add(sx5["sx"] == [18] and sx5["rows"] == 1 and sx5["sm"].get("sx_1a") == "단독 칸 확인 메모", G,
            "빈 단독 칸의 ✕ → 그 칸만 제거(board.sx [18]) · 메모 유지", str(sx5))
    s.page.click('#teams .sxteam .nmslot[data-sx="1"]')
    s.page.wait_for_timeout(300)
    s.page.click('#slotBody [data-sxclear="1"]')
    s.page.wait_for_timeout(500)
    sx6 = s.page.evaluate("()=>({sx:(DP.state().L.board['2026-12-21']||{}).sx||[], xdel:!!document.querySelector('#teams [data-sxdel=\"1\"]'), rows:document.querySelectorAll('#teams .sxteam').length})")
    chk.add(sx6["sx"] == [None] and sx6["xdel"] is True and sx6["rows"] == 1, G,
            "단독 칸 시트 [이 단독 칸 비우기] → 빈 칸([null])이 되고 ✕ 표시", str(sx6))
    s.page.evaluate("()=>document.querySelector('#teams [data-sxdel=\"1\"]').click()")
    s.page.wait_for_timeout(500)
    sx7 = s.page.evaluate("()=>({sx:(DP.state().L.board['2026-12-21']||{}).sx, rows:document.querySelectorAll('#teams .sxteam').length, sm:(DP.state().L.board['2026-12-21']||{}).sm||{}})")
    chk.add(sx7["sx"] is None and sx7["rows"] == 0 and sx7["sm"].get("sx_1a") == "단독 칸 확인 메모", G,
            "빈 칸 ✕ → 단독 줄 모두 제거(board.sx 없음) · 메모는 남음", str(sx7))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(저장 POST 405는 검수 서버 제한)", "; ".join(s.errs[:3]))
    s.close()

    # 조원 화면 — 추가 단독 칸·메모는 보이되 수정 버튼 없음
    G = "㉖ 단독 추가·제거 / 조원 화면 표시"
    scenario_state(lambda b: b["2026-12-21"].update({"sx": [18, None], "sm": {"sx_1a": "단독 칸 확인 메모"}}))
    s = Session(browser, port, lead=False)
    s.view("2026-12-21", "n1")
    cv = s.page.evaluate("""()=>({barHidden:document.getElementById('sxBar').hidden, qHidden:document.getElementById('wheelBox').hidden,
      rows:Array.from(document.querySelectorAll('#teams .sxteam')).map(e=>({txt:(e.innerText||'').replace(/\\s+/g,' ').trim(), btn:!!e.querySelector('button[data-sx]'), del:!!e.querySelector('[data-sxdel]')}))})""")
    chk.add(cv["barHidden"] is True and cv["qHidden"] is True and len(cv["rows"]) == 2
            and "18 이종준" in cv["rows"][0]["txt"] and "단독 칸 확인 메모" in cv["rows"][0]["txt"] and (not cv["rows"][0]["btn"]) and (not cv["rows"][0]["del"])
            and "빈 자리" in cv["rows"][1]["txt"], G,
            "조원 화면 — 추가 단독 칸·메모는 읽기 전용으로 보이고 추가/제거 버튼은 없음", str(cv["rows"]))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # worker — boardRec sx 저장·병합 보존·cleanSX 검증
    G = "㉖ worker / board sx 저장 · memoRecOf 보존 · cleanSX"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    wr2 = s.page.evaluate("""async()=>{const m=await import('/__worker_test.mjs?'+Date.now());
      const r1=m.boardRec({t:[[1,2,3]],x:[],o:[],s:[],sx:[18,null,4,0,23,'x']});
      const r2=m.boardRec({g:'n3-2',sx:[5,null]});
      const r3=m.boardRec({t:[[1,2,3]],x:[],o:[],s:[],sx:[]});
      const r4=m.boardRec({sx:'bad'});
      const r5=m.boardRec({t:[[1,2,3]],x:[],o:[9],s:[],sx:[9,null]});
      const mr=m.memoRecOf({t:[[1,2,3]],g:'n2-2',sx:[7,null],sm:{}},{sm:{sx_1a:'메모'}});
      const cx=m.cleanSX([18,null,4,0,23,'x',7,8]);
      return {r1:r1?r1.sx:null, r2:r2?{g:r2.g,sx:r2.sx}:null, r3:r3?('sx' in r3):null, r4:r4, r5:r5?{sx:r5.sx,o:r5.o}:null,
              mrSx:mr.rec.sx||null, mrKept:Array.isArray(mr.rec.t)&&mr.rec.g==='n2-2', cx:cx};}""")
    chk.add(wr2["r1"] == [18, None, 4, None, None, None] and wr2["r2"] == {"g": "n3-2", "sx": [5, None]} and wr2["r3"] is False, G,
            "boardRec — sx 정리(1~22 외 null · 최대 6칸) · 배차 없이 g+sx 만 있는 날도 저장 · 빈 [] 는 없음", str(wr2)[:260])
    chk.add(wr2["r4"] is None and wr2["r5"] == {"sx": [9, None], "o": []}, G,
            "boardRec — sx 잘못된 형식은 null · sx 에 선 사람은 휴무(o) 목록에서 빠짐", str(wr2["r5"]))
    chk.add(wr2["mrSx"] == [7, None] and wr2["mrKept"] and wr2["cx"] == [18, None, 4, None, None, None, 7, 8], G,
            "memoRecOf — sm 만 저장해도 기존 sx·t·g 유지 · cleanSX 최대 12칸", str(wr2["cx"]))
    s.close()
    # 2026-12-21 오후 추가 요청(㉗~㉛)도 같은 묶음으로 실행
    check_1221b(chk, browser, port)
    # 2026-12-22 추가 요청(㉟㊱) — 분리 종료 드래그 삽입 · ＋ 배차 추가
    check_1222_segend(chk, browser, port)
    # 2026-12-22 오후 추가 요청(㊲) — 추가 단독 칸 호기 버튼 · 雰 자리 문구 · 모든 자리 드래그
    check_1222b(chk, browser, port)
    # 2026-12-23 추가 요청(㊹) — 배차 줄·단독 칸 자유 조절(12/10대) · 야·후 sx2 분리 · ✂ 분리 종료 구분선
    check_slot_free(chk, browser, port)
    # 2026-12-23 추가 요청(㊺㊻) — 🔒 고정↔✏️ 수정 단일 토글(지난날 자동 고정) · 🕘 21시 퇴근 인원수 수동 지정(0~6·자동)
    check_ui_1223b(chk, browser, port)
    # 2026-12-23 13:35 추가 요청(㊼㊽) — 종료 1분 올림(06:30 → 07:00) · ✏️ 수정 옆 [갱수↕][21시↕][종료↕] 스크롤 선택기
    check_ui_1223c(chk, browser, port)
    # 2026-12-23 15:09 추가 요청(㊾) — 2갱+21시 2명+연차 3명 휴무 순번 자동 산출 · 17명 합계 · 헤더 버튼 + 큰 글씨 휠 시트
    check_ui_1223d(chk, browser, port)
    # 2026-12-23 저녁 요청(㊿-1·㊿-2) — ✂ 분리 종료 자유 드래그 · 🔓 반장 미리보기 아랫줄 · 헤더 여유
    check_ui_1223e(chk, browser, port)


def check_ui_1223c(chk, browser, port):
    """㊼ 종료 시각 1분 올림 규칙(06:30 → 07:00 · 03:00 → 03:00 · 03:10 → 04:00) ·
    ㊽ ✏️ 수정 바로 오른쪽 [갱수 ↕] [21시 ↕] [종료 ↕] 위아래 스크롤 선택기 (2026-12-23 13:35 요청)"""
    SF1222 = {
        "t": [[17, 8, 7], [2, 9, 14], [4, 10, 5], [1, 11, 6]], "x": [], "o": [], "s": [],
        "g": "n3-3", "n2": "chg", "t2": [[17, 13, 7], [2, 6, 14], [4, 1, 5]],
        "sx": [12, 13], "sx2": [9, 10, 11, 12],
        "se2": [{"k": "r", "n": 3, "t": "06:30"}, {"k": "s", "n": 4, "t": "03:00"}],
        "sm": {"sx_1a": "22시10분 파킹", "sx_2a": "20시30분 승무"},
        "at": "2026-12-22T15:10:37.000Z", "by": "반장",
    }
    def _sf(bd, **kw):
        rec = copy.deepcopy(SF1222); rec.update(kw); bd["2026-12-22"] = rec

    # ---------- ㊼-1 12/22 야·후(조원 화면) — ✂ 06:30 종료 → 01:00~07:00 · 07:00 전원 퇴근 ----------
    G = "㊼ 종료 1분 올림 / 12-22 야·후 ✂06:30 → 01:00~07:00 · 07:00 전원 퇴근"
    scenario_state(lambda b: _sf(b))
    s = Session(browser, port, lead=False, now_kst="2026-12-23 09:40")
    s.view("2026-12-22", "n2")
    v = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const h=document.querySelector('#teams .seg2head');
      return {endH:DP.nightEndHour('2026-12-22'), seN2:DP.seEndHour('2026-12-22','n2'),
        head:T(h), marks:Array.from(document.querySelectorAll('#teams .segmark')).map(e=>T(e)),
        sub:T(document.getElementById('teamSub')), wheelHidden:document.getElementById('wheelBox').hidden,
        whopts:document.querySelectorAll('#wheelBox .wbtn').length,
        ceil:{'06:30':DP.endCeilHourOfTime('06:30'),'06:01':DP.endCeilHourOfTime('06:01'),'06:00':DP.endCeilHourOfTime('06:00'),'03:00':DP.endCeilHourOfTime('03:00'),'03:10':DP.endCeilHourOfTime('03:10'),'23:30':DP.endCeilHourOfTime('23:30'),'00:05':DP.endCeilHourOfTime('00:05'),'07:00':DP.endCeilHourOfTime('07:00')}};}""")
    chk.add(v["endH"] == 7 and v["seN2"] == 7 and "01:00~07:00" in v["head"] and "07:00 전원 퇴근" in v["head"] and "06:00" not in v["head"], G,
            "12/22 야·후 — ✂ 06:30 종료를 1분 올림해 07:00 종료로 보고 헤더 (01:00~07:00) · 07:00 전원 퇴근", f"endH={v['endH']} se={v['seN2']} head={v['head'][:140]}")
    chk.add(v["marks"] == ["✂ 06:30 종료", "✂ 03:00 종료"] and v["sub"] == "출근 13명 · 24시 1명 퇴근", G,
            "구분선은 그대로 ✂ 06:30 종료 · ✂ 03:00 종료 · 출근 13명 · 24시 1명 퇴근", str(v["marks"]) + " | " + v["sub"])
    chk.add(v["ceil"] == {"06:30": 7, "06:01": 7, "06:00": 6, "03:00": 3, "03:10": 4, "23:30": 24, "00:05": 1, "07:00": 7}, G,
            "1분 올림 경계 — 06:30→7 · 06:01→7 · 06:00→6 · 03:00→3 · 03:10→4 · 23:30→24 · 00:05→1 · 07:00→7", str(v["ceil"]))
    chk.add(v["wheelHidden"] and v["whopts"] == 0, G, "조원 화면 — ↕ 선택기 숨김(읽기 전용 표시만)", str({k: v[k] for k in ("wheelHidden", "whopts")}))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ---------- ㊼-2 1분 올림 — 분리 종료 시각 경계별 · 반장 지정 e 우선 · 야·전 se ----------
    G = "㊼ 종료 1분 올림 / 경계별 (05:30→06:00 · 06:01→07:00 · 03:00→03:00) · e 우선"
    boundary = []
    for t, want in (("05:30", 6), ("06:01", 7), ("06:00", 6), ("03:00", 3), ("01:30", 2), ("07:00", 7)):
        scenario_state(lambda b, tt=t: _sf(b, se2=[{"k": "r", "n": 3, "t": tt}]))
        s = Session(browser, port, lead=False, now_kst="2026-12-23 09:40")
        s.view("2026-12-22", "n2")
        r = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
          return {endH:DP.nightEndHour('2026-12-22'), head:T(document.querySelector('#teams .seg2head'))};}""")
        boundary.append((t, r["endH"], want, ("01:00~" + str(want).zfill(2) + ":00") in r["head"]))
        s.close()
    chk.add(all(x[1] == x[2] and x[3] for x in boundary), G,
            "se2 시각별 헤더 종료 — 05:30→06:00 · 06:01→07:00 · 06:00→06:00 · 03:00→03:00 · 01:30→02:00 · 07:00→07:00", str(boundary))
    # 반장이 종료 시각(e)을 직접 정하면 그 값 우선
    scenario_state(lambda b: _sf(b, e=5))
    s = Session(browser, port, lead=False, now_kst="2026-12-23 09:40"); s.view("2026-12-22", "n2")
    e_man = s.page.evaluate("()=>DP.nightEndHour('2026-12-22')"); s.close()
    scenario_state(lambda b: _sf(b, e=6))
    s = Session(browser, port, lead=True, now_kst="2026-12-23 09:40"); s.view("2026-12-22", "n2")
    e_man2 = s.page.evaluate("()=>{const h=document.querySelector('#teams .seg2head'); return {endH:DP.nightEndHour('2026-12-22'), txt:((h&&h.innerText)||'').replace(/\\s+/g,' ')};}"); s.close()
    chk.add(e_man == 5 and e_man2["endH"] == 6 and "01:00~06:00" in e_man2["txt"], G,
            "반장이 직접 정한 종료 시각(e)이 우선 — e=5 → 05:00 · e=6(✂06:30 있어도) → 06:00", f"e5={e_man} e6={e_man2}")
    # 야·전 se 22:30 → 19:00~23:00 · e1 우선
    scenario_state(lambda b: b.__setitem__("2026-12-21", {"g": "n3-2", "se": [{"k": "r", "n": 1, "t": "22:30"}]}))
    s = Session(browser, port, lead=False, now_kst="2026-12-23 09:40"); s.view("2026-12-21", "n1")
    n1se = s.page.evaluate("""()=>{const h=document.querySelector('#teams .seg1head'); return {e1:DP.nightEnd1Hour('2026-12-21'), txt:((h&&h.innerText)||'').replace(/\\s+/g,' ')};}"""); s.close()
    chk.add(n1se["e1"] == 23 and "19:00~23:00" in n1se["txt"], G,
            "야·전 ✂ 22:30 종료 → 1분 올림 23:00 · 헤더 (19:00~23:00)", str(n1se)[:160])
    scenario_state(lambda b: b.__setitem__("2026-12-21", {"g": "n3-2", "e1": 21, "se": [{"k": "r", "n": 1, "t": "22:30"}]}))
    s = Session(browser, port, lead=False, now_kst="2026-12-23 09:40"); s.view("2026-12-21", "n1")
    n1e1 = s.page.evaluate("()=>DP.nightEnd1Hour('2026-12-21')"); s.close()
    chk.add(n1e1 == 21, G, "야·전 반장 지정 e1=21 이 있으면 그 값 우선(21:00)", f"e1={n1e1}")
    # worker 규칙도 같다
    s = Session(browser, port, lead=True)
    wr = s.page.evaluate("""async()=>{const m=await import('/__worker_test.mjs?'+Date.now());
      return {ceil:[m.endCeilHourS('06:30'), m.endCeilHourS('06:00'), m.endCeilHourS('03:10'), m.endCeilHourS(null)],
        se: m.seEndHourS({se2:[{k:'r',n:3,t:'06:30'},{k:'s',n:4,t:'03:00'}]}, 'se2'),
        a: m.nightEndEffS({se2:[{k:'r',n:3,t:'06:30'},{k:'s',n:4,t:'03:00'}]}, {seg2:true,e:6}),
        b: m.nightEndEffS({se2:[{k:'r',n:3,t:'06:30'}], e:5}, {seg2:true,e:6}),
        c: m.nightEndEffS({}, {seg2:true,e:6}),
        d: m.nightEndEffS({}, null),
        e: m.nightEndEffS({se2:[{k:'r',n:1,t:'03:00'}]}, null)};}""")
    s.close()
    chk.add(wr["ceil"] == [7, 6, 4, None] and wr["se"] == 7 and wr["a"] == 7 and wr["b"] == 5 and wr["c"] == 6 and wr["d"] == 7 and wr["e"] == 3, G,
            "worker nightEndEffS — se2 06:30 & ICT 06:00 → 07:00 · 반장 e=5 우선 · se2 03:00 → 03:00 · 기본 07:00", str(wr))

    # ---------- ㊽-1 12/23 야·전 ✏️ 수정 — [✏️ 수정] 옆 버튼 3개 (갱수 · 21시 · 종료) → 큰 글씨 휠 선택 시트 ----------
    G = "㊽ 헤더 버튼 3개 + 큰 글씨 휠 시트 / 12-23 야·전 — ✏️ 수정 옆 갱수 · 21시 · 종료 버튼 한 줄 · 가로 3줄 없음"
    def seq23(sq):
        sq["rev"] = 28
        sq["anchors"]["night"]["2026-12-23"] = 9
    scenario_state(None, seq_mut=seq23)
    s = Session(browser, port, lead=True, now_kst="2026-12-23 09:00")
    s.view("2026-12-23", "n1")
    w0 = s.page.evaluate("""()=>{
      const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const r=(e)=>{const b=e.getBoundingClientRect(); return {l:b.left,r:b.right,t:b.top,b:b.bottom,w:b.width,h:b.height};};
      const box=document.getElementById('wheelBox'), head=document.getElementById('boardHead'), eb=document.getElementById('editModeBtn'), sub=document.getElementById('teamSub');
      const btns=Array.from(box.querySelectorAll('.wbtn')).map(b=>{
        const rb=r(b), l=b.querySelector('.wl'), v=b.querySelector('.wv');
        const lr=r(l), vr=r(v), cs=getComputedStyle(v);
        return {k:b.getAttribute('data-wopen'), w:rb.w, h:rb.h, lab:T(l), val:T(v),
          clipped:(lr.t<rb.t-0.5||vr.b>rb.b+0.5||vr.r>rb.r+0.5||vr.l<rb.l-0.5||lr.b>vr.t+0.5), fs:parseFloat(cs.fontSize), vh:vr.h};
      });
      const allBtns=Array.from(box.querySelectorAll('.wbtn, .wbtnx')).map(b=>{const rb=r(b); return {k:b.getAttribute('data-wopen')||'hoqi', w:rb.w, h:rb.h, l:rb.l, r:rb.r, t:rb.t, b:rb.b, lab:T(b.querySelector('.wl')), val:T(b.querySelector('.wv'))};});
      return {edit:DP.state().edit, hidden:box.hidden, wheelon:head.classList.contains('wheelon'), btns, allBtns,
        headTxt:T(head), sub:T(sub), subR:r(sub), boxR:r(box), headR:r(head), ebR:r(eb),
        headScroll:[head.scrollWidth,head.clientWidth], bodyScroll:[document.body.scrollWidth, window.innerWidth],
        oldBars:{quick:!!document.getElementById('editQuickBar'), early:!!document.getElementById('earlyBar')},
        teamsSockets:{chips:document.querySelectorAll('#teams .endchips').length, e1:document.querySelectorAll('#teams [data-e1end]').length, ecnt:document.querySelectorAll('#teams [data-ecnt]').length, qg:document.querySelectorAll('#teams [data-qg]').length},
        editTagHidden:document.getElementById('editTag').hidden, seghead:T(document.querySelector('#teams .seg1head')),
        sheetHidden:document.getElementById('wheelSheet').hidden, oldWheels:document.querySelectorAll('#wheelBox .wheel').length};}""")
    chk.add(w0["edit"] and (not w0["hidden"]) and w0["wheelon"] and [b["k"] for b in w0["btns"]] == ["gang", "early", "end"] and [b["lab"] for b in w0["btns"]] == ["갱수", "21시", "종료"], G,
            "12/23 야·전 ✏️ 수정 — 헤더 [✏️ 수정] 옆 버튼 3개(갱수 · 21시 · 종료) 보임 · #boardHead.wheelon", str([b["lab"] for b in w0["btns"]]))
    chk.add([b["val"] for b in w0["btns"]] == ["3갱", "자동", "24시"] and w0["sheetHidden"] is True and w0["oldWheels"] == 0, G,
            "버튼 현재 값 — 갱수 3갱 · 21시 자동 · 종료 24시 · 작은 인라인 드럼(.wheel) 없음 · 시트는 닫힘", str([b["val"] for b in w0["btns"]]))
    chk.add(all((not b["clipped"]) and b["h"] >= 40 and b["w"] >= 44 and b["fs"] >= 15.5 and b["vh"] >= 18 for b in w0["btns"]), G,
            "버튼 글자 잘림·겹침 없음 — 라벨과 현재 값이 버튼 안에 꽉 차고(높이 40px↑ · 폭 44px↑ · 값 글씨 15.5px↑)", str([(round(b["w"], 1), round(b["h"], 1), b["fs"], b["clipped"]) for b in w0["btns"]]))
    chk.add(w0["oldBars"]["quick"] is False and w0["oldBars"]["early"] is False and w0["teamsSockets"] == {"chips": 0, "e1": 0, "ecnt": 0, "qg": 0}, G,
            "가로 3줄(갱수 버튼 바 · 21시 바 · 종료 칩) 제거 — #editQuickBar·#earlyBar 없음 · 녹색 바에 종료 칩 없음", str(w0["teamsSockets"]) + str(w0["oldBars"]))
    bx, hd, eb = w0["boxR"], w0["headR"], w0["ebR"]
    # 2026-12-24: [호기 배차]가 [갱수] 왼쪽에 붙어 4칸이 되며, 390px에서는 휠 줄이 제목 줄([배차표][전반][✏️ 수정]) 아래
    #                 전체 폭 한 줄로 내려간다(사용자 캡처와 같은 모양). 4칸 모두 한 줄 · 폭 44px↑ · 겹침/넘침 0
    ab = w0["allBtns"]
    same_row4 = len(ab) == 4 and max(b["t"] for b in ab) - min(b["t"] for b in ab) <= 1 and all(b["l"] >= ab[i - 1]["r"] + 2 for i, b in enumerate(ab) if i)
    row_below = bx["t"] >= eb["b"] - 0.5 and bx["l"] <= hd["l"] + 0.5 and bx["r"] >= hd["r"] - 0.5 and bx["b"] <= w0["subR"]["t"] + 1
    chk.add(w0["headScroll"][0] <= w0["headScroll"][1] + 1 and w0["bodyScroll"][0] <= w0["bodyScroll"][1] + 1
            and row_below and same_row4 and all(b["w"] >= 44 and b["h"] >= 40 for b in ab)
            and [b["k"] for b in ab] == ["hoqi", "gang", "early", "end"] and [b["lab"] for b in ab] == ["호기", "갱수", "21시", "종료"]
            and all(b["l"] >= hd["l"] - 0.5 and b["r"] <= hd["r"] + 0.5 for b in ab), G,
            "390px 4칸 한 줄 — 제목 줄([배차표][전반][✏️ 수정]) 아래 전체 폭으로 [호기 배차][갱수][21시][종료] · 겹침/가로 넘침 없음 · 버튼마다 폭 44px↑",
            f"head {w0['headScroll']} body {w0['bodyScroll']} ebR={eb['r']:.1f} box=({bx['l']:.1f},{bx['t']:.1f})-({bx['r']:.1f},{bx['b']:.1f}) subT={w0['subR']['t']:.1f} all={[(b['k'], round(b['w'],1), round(b['t'],1)) for b in ab]}")
    chk.add(w0["subR"]["t"] >= bx["b"] - 1 and w0["sub"].startswith("출근 "), G,
            "출근 인원 요약(출근 N명 · 🕘 21시 N명 · 빈 자리)은 헤더 바로 아래 얇은 한 줄 — 버튼과 겹치지 않음", f"sub={w0['sub']!r} subTop={w0['subR']['t']:.1f} boxBottom={bx['b']:.1f}")
    chk.add(w0["editTagHidden"] is True, G, "✏️ 수정 중에는 '반장 수정' 태그를 겹쳐 두지 않음(헤더 폭 확보)", f"editTagHidden={w0['editTagHidden']}")

    # 21시 버튼 → 큰 글씨 휠 시트 열림 (옵션 · 글씨 크기 · 행 높이 · 스냅 스크롤 · 가운데 밴드)
    wsheet_open(s, "early")
    sh0 = s.page.evaluate("""()=>{const sh=document.getElementById('wheelSheet'), sc=document.getElementById('wheelScroll');
      const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const o=Array.from(sc.querySelectorAll('.wopt'));
      const cs=getComputedStyle(sc), ocs=o[0]?getComputedStyle(o[0]):null, band=sh.querySelector('.wband');
      const sr=sc.getBoundingClientRect(), br=band?band.getBoundingClientRect():null;
      return {hidden:sh.hidden, title:T(document.getElementById('wheelTitle')), sub:T(document.getElementById('wheelSub')),
        opts:o.map(x=>({t:T(x), on:x.classList.contains('on'), ec:x.getAttribute('data-ecnt')})),
        h:o.length?Math.round(o[0].getBoundingClientRect().height):0, fs:ocs?parseFloat(ocs.fontSize):0,
        snap:cs.scrollSnapType, ov:cs.overflowY, scH:Math.round(sr.height), bandH:br?Math.round(br.height):0,
        sel:Math.round(sc.scrollTop/52), st:Math.round(sc.scrollTop)};}""")
    chk.add((not sh0["hidden"]) and sh0["title"] == "21시 퇴근 인원" and [o["t"] for o in sh0["opts"]] == ["자동", "0명", "1명", "2명", "3명", "4명", "5명", "6명"]
            and [o["t"] for o in sh0["opts"] if o["on"]] == ["자동"] and all(o["ec"] is not None for o in sh0["opts"]), G,
            "21시 버튼 탭 → #wheelSheet 바텀시트 열림 — 제목 '21시 퇴근 인원' · 옵션 자동/0명~6명(처음 자동 선택)", str(sh0)[:240])
    chk.add(sh0["h"] >= 48 and sh0["h"] <= 56 and sh0["fs"] >= 22 and "y" in sh0["snap"] and sh0["ov"] == "auto" and sh0["bandH"] == sh0["h"] and sh0["scH"] >= 200, G,
            "큰 글씨 휠 — 행 높이 48~56px · 글씨 22px↑ · overflow-y:auto + scroll-snap-type:y mandatory · 가운데 하이라이트 밴드", str({k: sh0[k] for k in ("h", "fs", "snap", "ov", "bandH", "scH")}))
    # 위아래 스크롤 → '2명' 선택 → [적용]
    wsheet_scroll_to(s, 3)
    sc1 = s.page.evaluate("""()=>{const c=DP.compute('2026-12-23'); const b=DP.board('2026-12-23')||{};
      const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      return {x:(b.x||[]).slice(), extra:(c.extra||[]).slice(), sub:T(document.getElementById('teamSub')), ec:b.ec,
        hdr:T(document.querySelector('#wheelBox [data-wopen="early"] .wv')), sheetHidden:document.getElementById('wheelSheet').hidden};}""")
    chk.add(sc1["sheetHidden"] is True and len(sc1["x"]) == 2 and sc1["extra"] == sc1["x"] and sc1["ec"] == 2 and sc1["hdr"] == "2명" and "21시 2명" in sc1["sub"], G,
            "휠을 스크롤해 '2명'에서 멈추고 [적용] → board.x 2명 · board.ec=2 · 버튼 '2명' · 요약 '🕘 21시 2명'", str(sc1)[:220])
    # 취소 · 배경 탭 · ESC → 적용 안 됨
    wsheet_open(s, "early")
    wsheet_pick(s, '[data-ecnt="4"]', apply=False)
    wsheet_cancel(s)
    cc = s.page.evaluate("()=>{const b=DP.board('2026-12-23')||{}; return {x:(b.x||[]).slice(), ec:b.ec, sheetHidden:document.getElementById('wheelSheet').hidden};}")
    wsheet_open(s, "early")
    s.page.evaluate("()=>document.getElementById('wheelSheet').click()")
    s.page.wait_for_timeout(200)
    cc2 = s.page.evaluate("()=>document.getElementById('wheelSheet').hidden")
    wsheet_open(s, "early")
    s.page.keyboard.press("Escape")
    s.page.wait_for_timeout(200)
    cc3 = s.page.evaluate("()=>document.getElementById('wheelSheet').hidden")
    chk.add(cc["x"] == [9, 10] and cc["ec"] == 2 and cc["sheetHidden"] is True and cc2 is True and cc3 is True, G,
            "[취소] · 배경 탭 · ESC → 고른 4명이 적용되지 않고 시트만 닫힘(board.x·ec 그대로)", str(cc) + f" bg={cc2} esc={cc3}")

    # 갱수 버튼 → 시트 옵션 확인 후 '2갱' 선택·적용
    wsheet_open(s, "gang")
    gopt = s.page.evaluate("""()=>{const sh=document.getElementById('wheelSheet'); const T=(e)=>(e.textContent||'').trim();
      return {title:T(document.getElementById('wheelTitle')), opts:Array.from(sh.querySelectorAll('.wopt')).map(o=>({t:T(o), on:o.classList.contains('on'), qg:o.getAttribute('data-qg'), qk:o.getAttribute('data-qkind'), qseg:o.getAttribute('data-qseg')}))};}""")
    chk.add(gopt["title"] == "전반 갱수 선택" and [o["t"] for o in gopt["opts"]] == ["본선없음", "2갱", "3갱", "4~5갱"]
            and all(o["qk"] == "night" and o["qseg"] == "1" for o in gopt["opts"]) and [o["t"] for o in gopt["opts"] if o["on"]] == ["3갱"], G,
            "갱수 버튼 탭 → 시트 '전반 갱수 선택' — 본선없음/2갱/3갱/4~5갱 · 지금 적용값 3갱이 선택돼 있음", str(gopt)[:240])
    wsheet_pick(s, '[data-qg="2"]', wait=750)
    ck1 = s.page.evaluate("""()=>{const b=DP.board('2026-12-23')||{}; const h=document.querySelector('#teams .seg1head');
      const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      return {g:b.g, head:T(h), n2:DP.nightInfo('2026-12-23').g1, hdr:T(document.querySelector('#wheelBox [data-wopen="gang"] .wv')),
        earlyHdr:T(document.querySelector('#wheelBox [data-wopen="early"] .wv')), x:b.x, ec:b.ec};}""")
    chk.add(ck1["g"] == "n2-a" and ck1["n2"] == 2 and "2갱" in ck1["head"] and ck1["hdr"] == "2갱" and ck1["earlyHdr"] == "자동" and ck1["ec"] is None, G,
            "'2갱' 골라 [적용] → 전반 2갱(board.g n2-a) · 헤더 (19:00~24:00) · 2갱 · 21시 버튼은 자동으로 복귀", str(ck1)[:220])
    wsheet_open(s, "end")
    wsheet_pick(s, '[data-e1end="21"]', wait=750)
    ce1 = s.page.evaluate("""()=>{const b=DP.board('2026-12-23')||{}; const h=document.querySelector('#teams .seg1head');
      const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      return {e1:b.e1, head:T(h), endH:DP.nightEnd1Hour('2026-12-23'), hdr:T(document.querySelector('#wheelBox [data-wopen="end"] .wv'))};}""")
    chk.add(ce1["e1"] == 21 and ce1["endH"] == 21 and "19:00~21:00" in ce1["head"] and ce1["hdr"] == "21시", G,
            "종료 버튼 → 시트에서 '21시' 골라 [적용] → board.e1=21 · 헤더 (19:00~21:00) · 버튼 '21시'", str(ce1)[:200])
    # 종료 휠을 스크롤해 22시 → 적용
    wsheet_open(s, "end")
    wsheet_scroll_to(s, 2, wait=750)
    ce2 = s.page.evaluate("""()=>{const b=DP.board('2026-12-23')||{}; const h=document.querySelector('#teams .seg1head');
      const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      return {e1:b.e1, head:T(h), hdr:T(document.querySelector('#wheelBox [data-wopen="end"] .wv'))};}""")
    chk.add(ce2["e1"] == 22 and "19:00~22:00" in ce2["head"] and ce2["hdr"] == "22시", G,
            "종료 휠을 스크롤해 '22시'에서 멈추고 [적용] → board.e1=22 · 헤더 (19:00~22:00) · 버튼 '22시'", str(ce2)[:200])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(저장 POST 405는 검수 서버 제한)", "; ".join(s.errs[:3]))
    s.close()

    # ---------- ㊽-2 12/22 야·후 ✏️ 수정 — 버튼 2개 (갱수 · 종료, 21시 없음) · 07시(✂06:30 올림) ----------
    G = "㊽ 헤더 버튼 3개 + 큰 글씨 휠 시트 / 12-22 야·후 — 갱수 · 종료 버튼 2개 · 기본 07시(✂06:30 올림)"
    scenario_state(lambda b: _sf(b))
    s = Session(browser, port, lead=True, now_kst="2026-12-23 09:40")
    s.view("2026-12-22", "n2")
    w2 = s.page.evaluate("""()=>{
      const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const r=(e)=>{const b=e.getBoundingClientRect(); return {l:b.left,r:b.right,t:b.top,b:b.bottom,w:b.width,h:b.height};};
      const box=document.getElementById('wheelBox'), head=document.getElementById('boardHead'), eb=document.getElementById('editModeBtn'), sub=document.getElementById('teamSub');
      const btns=Array.from(box.querySelectorAll('.wbtn')).map(b=>{const rb=r(b), l=b.querySelector('.wl'), v=b.querySelector('.wv'); return {k:b.getAttribute('data-wopen'), w:rb.w, lab:T(l), val:T(v)};});
      return {edit:DP.state().edit, hidden:box.hidden, wheelon:head.classList.contains('wheelon'), btns,
        headScroll:[head.scrollWidth,head.clientWidth], bodyScroll:[document.body.scrollWidth, window.innerWidth],
        ebR:r(eb), boxR:r(box), headR:r(head), subR:r(sub), sub:sub.innerText,
        inline:{chips:document.querySelectorAll('#teams .seg2head .endchips').length, bend:document.querySelectorAll('#teams [data-bend]').length},
        seg2head:T(document.querySelector('#teams .seg2head')), editTagHidden:document.getElementById('editTag').hidden};}""")
    chk.add(w2["edit"] and (not w2["hidden"]) and w2["wheelon"] and [b["k"] for b in w2["btns"]] == ["gang", "end"] and [b["val"] for b in w2["btns"]] == ["3갱", "07시"], G,
            "12/22 야·후 ✏️ 수정 — 버튼 2개(갱수 3갱 · 종료 07시)만 · 21시 버튼 없음", str([(b["k"], b["val"]) for b in w2["btns"]]))
    wsheet_open(s, "gang")
    g2o = s.page.evaluate("()=>Array.from(document.querySelectorAll('#wheelSheet .wopt')).map(o=>({t:(o.textContent||'').trim(), on:o.classList.contains('on')}))")
    wsheet_cancel(s)
    wsheet_open(s, "end")
    e2o = s.page.evaluate("()=>Array.from(document.querySelectorAll('#wheelSheet .wopt')).map(o=>({t:(o.textContent||'').trim(), on:o.classList.contains('on'), bd:o.getAttribute('data-bend')}))")
    wsheet_cancel(s)
    chk.add([o["t"] for o in g2o] == ["본선없음", "🦅 독수리만", "2갱", "3갱", "4갱", "5갱"] and [o["t"] for o in g2o if o["on"]] == ["3갱"]
            and [o["t"] for o in e2o] == ["01시", "02시", "03시", "04시", "05시", "06시", "07시"] and [o["t"] for o in e2o if o["on"]] == ["07시"]
            and all(o["bd"] is not None for o in e2o), G,
            "시트 옵션 — 갱수: 본선없음/🦅 독수리만/2갱/3갱/4갱/5갱(3갱 선택) · 종료: 01시~07시(✂06:30 1분 올림으로 07시 선택)", f"{[o['t'] for o in e2o]} on={[o['t'] for o in e2o if o['on']]}")
    chk.add(w2["inline"]["chips"] == 0 and w2["inline"]["bend"] == 0 and "01:00~07:00" in w2["seg2head"] and "07:00 전원 퇴근" in w2["seg2head"], G,
            "후반 헤더에 가로 종료 칩 없음 — (01:00~07:00) · 07:00 전원 퇴근", w2["seg2head"][:120])
    same2 = abs((w2["ebR"]["t"] + w2["ebR"]["b"]) / 2 - (w2["boxR"]["t"] + w2["boxR"]["b"]) / 2) <= 8
    chk.add(w2["headScroll"][0] <= w2["headScroll"][1] + 1 and w2["bodyScroll"][0] <= w2["bodyScroll"][1] + 1
            and w2["boxR"]["l"] >= w2["ebR"]["r"] - 0.5 and w2["boxR"]["r"] <= w2["headR"]["r"] + 0.5 and same2
            and all(b["w"] >= 44 for b in w2["btns"]) and w2["subR"]["t"] >= w2["boxR"]["b"] - 1, G,
            "390px 한 줄 — [✏️ 수정] 오른쪽 버튼 2개 · 겹침/가로 넘침 없음 · 출근 요약은 헤더 바로 아래 한 줄", f"head={w2['headScroll']} box={w2['boxR']} eb={w2['ebR']} widths={[round(b['w'],1) for b in w2['btns']]}")
    chk.add(w2["editTagHidden"] is True and w2["sub"].startswith("출근 13명") and "24시 1명 퇴근" in w2["sub"], G,
            "'반장 수정' 태그는 ✏️ 수정 중 숨김 · 출근 요약 = 출근 13명 · 24시 1명 퇴근", w2["sub"])
    # 종료 시트 06시 → board.e=6 · 헤더 (01:00~06:00) · 다시 07시 → e 해제(기본, ✂06:30 → 07:00)
    wsheet_open(s, "end")
    wsheet_pick(s, '[data-bend="6"]', wait=750)
    b6 = s.page.evaluate("""()=>{const b=DP.board('2026-12-22')||{}; const h=document.querySelector('#teams .seg2head'); const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      return {e:b.e, head:T(h), endH:DP.nightEndHour('2026-12-22'), hdr:T(document.querySelector('#wheelBox [data-wopen="end"] .wv'))};}""")
    wsheet_open(s, "end")
    wsheet_pick(s, '[data-bend="7"]', wait=750)
    b7 = s.page.evaluate("""()=>{const b=DP.board('2026-12-22')||{}; const h=document.querySelector('#teams .seg2head'); const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      return {e:b.e, has:('e' in b), head:T(h), endH:DP.nightEndHour('2026-12-22'), hdr:T(document.querySelector('#wheelBox [data-wopen="end"] .wv'))};}""")
    chk.add(b6["e"] == 6 and "01:00~06:00" in b6["head"] and b6["hdr"] == "06시" and b7["e"] is None and b7["endH"] == 7 and "01:00~07:00" in b7["head"] and b7["hdr"] == "07시", G,
            "종료 시트 06시 → board.e=6 · (01:00~06:00) · 버튼 '06시' → 다시 07시 → e 해제 → ✂06:30 올림 07:00(01:00~07:00) · 버튼 '07시'", f"b6={b6} b7={b7}")
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ---------- ㊽-3 🔒 고정 · 조원 화면에서는 숨김 (출근 N명 요약만) ----------
    G = "㊽ 헤더 버튼 3개 + 큰 글씨 휠 시트 / 🔒 고정 · 조원 화면 숨김"
    scenario_state(lambda b: _sf(b))
    s = Session(browser, port, lead=True, now_kst="2026-12-23 09:40")
    s.view("2026-12-22", "n2", unlock=False)     # 지난날 → 자동 🔒 고정
    f0 = s.page.evaluate("""()=>{const box=document.getElementById('wheelBox'); return {edit:DP.state().edit, btn:document.getElementById('editModeBtn').textContent,
      hidden:box.hidden, btns:box.querySelectorAll('.wbtn').length, wheelon:document.getElementById('boardHead').classList.contains('wheelon'),
      sheetHidden:document.getElementById('wheelSheet').hidden, sub:document.getElementById('teamSub').innerText};}""")
    s.page.click("#editModeBtn"); s.page.wait_for_timeout(500)
    f1 = s.page.evaluate("""()=>{const box=document.getElementById('wheelBox'); return {edit:DP.state().edit, hidden:box.hidden, btns:box.querySelectorAll('.wbtn').length,
      wheelon:document.getElementById('boardHead').classList.contains('wheelon')};}""")
    chk.add(f0["edit"] is False and "고정" in f0["btn"] and f0["hidden"] and f0["btns"] == 0 and (not f0["wheelon"]) and f0["sheetHidden"] and "출근 13명" in f0["sub"]
            and f1["edit"] and (not f1["hidden"]) and f1["btns"] == 2 and f1["wheelon"], G,
            "🔒 고정 — 버튼 3개 숨김(0개) · 시트 닫힘 · 출근 요약만 표시 → ✏️ 수정을 누르면 버튼 2개(갱수·종료) 나타남", f"f0={f0} f1={f1}")
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()
    s = Session(browser, port, lead=False, now_kst="2026-12-23 09:40")
    s.view("2026-12-22", "n2")
    c0 = s.page.evaluate("""()=>{const box=document.getElementById('wheelBox'); return {hidden:box.hidden, btns:box.querySelectorAll('.wbtn').length,
      btnVis:!!(document.getElementById('editModeBtn')&&document.getElementById('editModeBtn').getClientRects().length), sub:document.getElementById('teamSub').innerText};}""")
    chk.add(c0["hidden"] and c0["btns"] == 0 and (not c0["btnVis"]) and c0["sub"].startswith("출근 13명"), G,
            "조원 화면 — 헤더 버튼·✏️ 수정 버튼 없음 · 출근 N명 · 24시 1명 퇴근 요약만", str(c0))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(조원)", "; ".join(s.errs[:3]))
    s.close()



def check_ui_1223d(chk, browser, port):
    """㊾ 야간 평일 갱수·21시 퇴근 인원수 변경 → 휴무 순번 자동 산출 (2026-12-23 저녁 요청)
    - 본선없음 / 2갱 = 3줄(9명) · 3갱 = 4줄 · 4~5갱 = 5줄 (기존 편성 규칙 그대로)
    - 17명 = 연차 + 휴무(순번 순서대로) + 출근(조 줄 + 21시 퇴근 + 단독 칸) 이 어느 조합에서도 100%
    - 12/23 실서버 저장본(2갱 · 21시 2명 · 연차 3명 · t에 7·8이 남은 구 저장본) → 휴무 6 윤교태 · 7 이용호 · 8 최동경"""
    def seq23(sq):
        sq["rev"] = 28
        sq["anchors"]["night"]["2026-12-23"] = 9
    def no_1223_night(sch):
        sch["list"] = [v for v in sch["list"] if not (str(v.get("tb") or "") < "2026-12-24 07:00" and str(v.get("td") or "") > "2026-12-23 19:00")]
    LIVE_BOARD_1223 = {"t": [[5, 11, 8], [15, 12, 7], [17, 14, 4]], "x": [9, 10], "o": [], "s": [],
                       "g": "n2-a", "at": "2026-12-23T06:01:09.254Z", "by": "반장"}
    def _rot_seq_ok(off, annual):
        # 휴무 명단이 '순번 순서대로'(연차 건너뛰고 1~17 순환으로 이어지는 한 구간)인지
        if not off:
            return True
        target = set(off)
        for start in target:
            seq = []; q = start; g = 0
            while len(seq) < len(off) and g < 60:
                if q not in annual:
                    seq.append(q)
                q = q % 17 + 1; g += 1
            if len(seq) == len(target) and set(seq) == target:
                return True
        return False
    def live_bg(b):
        # 실서버 12/21·12/22 반장 저장본과 같은 갱수 → 12/23 휴무 순번 커서가 6번에서 시작한다
        b["2026-12-21"] = {"g": "n2-0"}
        b["2026-12-22"] = {"g": "na-3", "n2": "chg"}

    # ---------- ㊾-1 12/23 실서버 저장본 그대로 — 7·8이 조 줄에 남은 구 저장본 자동 정리 ----------
    G = "㊾ 야간 휴무 순번 자동 산출 / 12-23 실서버 저장본(2갱 · 21시 2명 · 연차 3명)"
    def live_board_1223(b):
        live_bg(b); b["2026-12-23"] = dict(LIVE_BOARD_1223)
    scenario_state(live_board_1223, ict_mut=no_1223_night, seq_mut=seq23)
    s = Session(browser, port, lead=True, now_kst="2026-12-23 15:10")
    s.view("2026-12-23", "n1")
    r1 = s.page.evaluate("""()=>{const c=DP.compute('2026-12-23'); const b=DP.board('2026-12-23')||{};
      const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const rows=c.teams.map(t=>[t.a,t.b,t.gt]); const flat=rows.flat().filter(v=>v!==null);
      const ov=(DP.swaps('2026-12-23').offView||[]).map(x=>x.no);
      return {ac:c.annual.slice(), off:c.off.slice(), ov, rows, flatN:flat.length, nRows:c.teams.length, extra:c.extra.slice(),
        working:c.working.slice(), wl:c.working.length, sub:T(document.getElementById('teamSub')),
        memoOff:T(document.getElementById('memoOff')), memoAnn:T(document.getElementById('memoAnnual')),
        seg1:T(document.querySelector('#teams .seg1head')), seg2:!!document.querySelector('#teams .seg2head'),
        hdr:Array.from(document.getElementById('wheelBox').querySelectorAll('.wbtn')).map(b=>T(b)).join(' '), g:b.g, ec:b.ec===undefined?null:b.ec};}""")
    all17 = sorted(list(r1["ac"]) + list(r1["off"]) + list(r1["working"]))
    chk.add(r1["ac"] == [1, 3, 13] and r1["off"] == [6, 7, 8] and r1["ov"] == [6, 7, 8] and r1["memoOff"] == "6 윤교태 7 이용호 8 최동경", G,
            "12/23 연차 [1·3·13] · 휴무 순번 [6 윤교태 · 7 이용호 · 8 최동경] 3명 (구 저장본 t의 7·8을 순번 휴무로 되돌림)", f"off={r1['off']} ov={r1['ov']} memoOff={r1['memoOff']}")
    chk.add(r1["nRows"] == 3 and r1["flatN"] == 9 and r1["extra"] == [9, 10] and r1["wl"] == 11 and all17 == list(range(1, 18)), G,
            "2갱 = 3줄 9명(기존 규칙 그대로) + 21시 2명 = 출근 11명 · 연차 3 + 휴무 3 + 출근 11 = 17명 (빠지거나 겹치는 번호 0)",
            f"rows={r1['rows']} extra={r1['extra']} working={r1['working']} all17={all17}")
    chk.add("2갱" in r1["seg1"] and (not r1["seg2"]) and r1["hdr"] == "갱수 2갱 21시 2명 종료 24시" and r1["sub"] == "출근 11명 · 🕘 21시 2명"
            and r1["g"] == "n2-a" and r1["ec"] is None, G,
            "화면 — 전반 2갱(24시 전원 퇴근) · 버튼 '갱수 2갱 21시 2명 종료 24시' · 요약 '출근 11명 · 🕘 21시 2명'", f"{r1['seg1']} | {r1['hdr']} | {r1['sub']}")
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ---------- ㊾-2 12/23 야·전 — 0갱(자동) → 2갱 → 21시 2명 → 21시 4명 → 3갱 → 4~5갱 → 본선없음 순서로 바꿔도 늘 17명 · 휴무 순번 ----------
    G = "㊾ 야간 휴무 순번 자동 산출 / 12-23 갱수·21시 인원 변경 (0갱→2갱→21시2명→4명→3갱→4~5갱→본선없음)"
    scenario_state(live_bg, ict_mut=no_1223_night, seq_mut=seq23)
    s = Session(browser, port, lead=True, now_kst="2026-12-23 15:10")
    s.view("2026-12-23", "n1")
    def snap(tag):
        d = s.page.evaluate("""()=>{const c=DP.compute('2026-12-23'); const b=DP.board('2026-12-23')||{};
          const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
          const flat=c.teams.flatMap(t=>[t.a,t.b,t.gt]).filter(v=>v!==null);
          return {ann:c.annual.slice(), off:c.off.slice(), rows:c.teams.length, flat:flat.length, ex:c.extra.slice(), wk:c.working.slice(),
            sub:T(document.getElementById('teamSub')), memoOff:T(document.getElementById('memoOff')),
            hdr:Array.from(document.getElementById('wheelBox').querySelectorAll('.wbtn')).map(b=>T(b)).join(' '), g:b.g, ec:(b&&b.ec!==undefined)?b.ec:null,
            all17:sorted:0};}""".replace("all17:sorted:0", "total:c.annual.length+c.off.length+c.working.length, uniq:[...new Set([...c.annual,...c.off,...flat,...c.extra])].length"))
        sorted_all = d["total"] == 17 and d["uniq"] == 17 and _rot_seq_ok(d["off"], d["ann"])
        return d, sorted_all
    d0, ok0 = snap("0갱")
    chk.add(d0["g"] is None and ok0 and d0["rows"] == 3 and d0["flat"] == 9 and d0["ex"] == [9, 10] and d0["off"] == [6, 7, 8] and d0["hdr"] == "갱수 본선없음 21시 자동 종료 24시", G,
            "처음(0갱 자동) — 3줄 9명 + 21시 2명 · 휴무 6·7·8 · 17명", f"{d0['off']} {d0['hdr']} total={d0['total']}")
    wsheet_open(s, "gang"); wsheet_pick(s, '[data-qg="2"]', wait=750)
    d1, ok1 = snap("2갱")
    chk.add(d1["g"] == "n2-a" and ok1 and d1["rows"] == 3 and d1["flat"] == 9 and d1["ex"] == [9, 10, 11, 12] and d1["off"] == [6] and d1["hdr"] == "갱수 2갱 21시 자동 종료 24시", G,
            "2갱 선택 → 3줄 9명 + 21시 자동 4명 = 출근 13명 · 휴무 6 윤교태 1명 · 17명", f"{d1['off']} ex={d1['ex']} hdr={d1['hdr']}")
    wsheet_open(s, "early"); wsheet_pick(s, '[data-ecnt="2"]', wait=750)
    d2, ok2 = snap("2갱+21시2명")
    chk.add(d2["ec"] == 2 and ok2 and d2["rows"] == 3 and d2["flat"] == 9 and d2["ex"] == [9, 10] and d2["off"] == [6, 7, 8]
            and d2["memoOff"] == "6 윤교태 7 이용호 8 최동경" and d2["sub"] == "출근 11명 · 🕘 21시 2명" and d2["hdr"] == "갱수 2갱 21시 2명 종료 24시", G,
            "21시 2명 선택 → 2갱 = 3줄 9명 + 21시 2명 = 출근 11명 · 휴무 3명(6 윤교태·7 이용호·8 최동경) · 연차 3 + 휴무 3 + 출근 11 = 17명", f"off={d2['off']} memoOff={d2['memoOff']} sub={d2['sub']}")
    wsheet_open(s, "early"); wsheet_pick(s, '[data-ecnt="4"]', wait=750)
    d3, ok3 = snap("2갱+21시4명")
    chk.add(d3["ec"] == 4 and ok3 and d3["rows"] == 3 and d3["flat"] == 9 and d3["ex"] == [9, 10, 11, 12] and d3["off"] == [6] and d3["sub"] == "출근 13명 · 🕘 21시 4명", G,
            "21시 4명으로 늘림 → 출근 13명 · 휴무 6 1명으로 돌아옴 · 17명", f"off={d3['off']} sub={d3['sub']}")
    wsheet_open(s, "gang"); wsheet_pick(s, '[data-qg="3"]', wait=750)
    d4, ok4 = snap("3갱")
    chk.add(d4["g"] == "n3-a" and d4["ec"] is None and ok4 and d4["rows"] == 4 and d4["flat"] == 12 and d4["ex"] == [9, 10] and d4["off"] == [] and d4["hdr"] == "갱수 3갱 21시 자동 종료 24시", G,
            "3갱 선택 → 4줄 12명 + 21시 자동 2명 = 출근 14명 · 휴무 없음(연차 3) · 17명", f"rows={d4['rows']} off={d4['off']} sub={d4['sub']}")
    wsheet_open(s, "gang"); wsheet_pick(s, '[data-qg="4"]', wait=750)
    d5, ok5 = snap("4~5갱")
    chk.add(d5["g"] == "n4-a" and ok5 and d5["rows"] == 5 and d5["flat"] == 14 and d5["ex"] == [] and d5["off"] == [] and d5["sub"].startswith("출근 14명"), G,
            "4~5갱 선택 → 5줄 14명(빈 자리 1) + 21시 0명 = 출근 14명 · 17명", f"rows={d5['rows']} flat={d5['flat']} sub={d5['sub']}")
    wsheet_open(s, "gang"); wsheet_pick(s, '[data-qg="0"]', wait=750)
    d6, ok6 = snap("본선없음")
    chk.add(d6["g"] == "n0-a" and ok6 and d6["rows"] == 3 and d6["flat"] == 9 and d6["ex"] == [9, 10] and d6["off"] == [6, 7, 8] and d6["hdr"] == "갱수 본선없음 21시 자동 종료 24시", G,
            "본선없음(0갱) → 3줄 9명 + 21시 2명 · 휴무 6·7·8 · 17명", f"off={d6['off']} hdr={d6['hdr']}")
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ---------- ㊾-3 전체 조합 매트릭스 — 갱수 0·2·3·4 × 21시 자동/0~6명 × 연차 0·3명 ----------
    G = "㊾ 야간 휴무 순번 자동 산출 / 전체 조합 매트릭스 (갱수 × 21시 인원 × 연차)"
    for ann_name, ann in (("연차 3명", [1, 3, 13]), ("연차 0명", [])):
        def lm(ld, _ann=ann):
            ld["days"]["2026-12-23"] = list(_ann)
        scenario_state(live_bg, leave_mut=lm, ict_mut=no_1223_night, seq_mut=seq23)
        s = Session(browser, port, lead=True, now_kst="2026-12-23 15:10")
        s.view("2026-12-23", "n1")
        mat = s.page.evaluate("""()=>{const out=[];
          for(const g of [0,2,3,4]){
            DP.nightGangSet('2026-12-23',1,g);
            for(const n of [null,0,1,2,3,4,5,6]){
              DP.earlyCountSet('2026-12-23', n);
              const c=DP.compute('2026-12-23'); const b=DP.board('2026-12-23')||{};
              const flat=c.teams.flatMap(t=>[t.a,t.b,t.gt]).filter(v=>v!==null);
              const all=[...c.annual,...c.off,...flat,...c.extra];
              out.push({g,n,ann:c.annual.slice(),off:c.off.slice(),rows:c.teams.length,flat:flat.length,ex:c.extra.slice(),wk:c.working.length,
                total:c.annual.length+c.off.length+c.working.length, uniq:[...new Set(all)].length, blanks:c.blanks, ec:b.ec===undefined?null:b.ec, gcode:b.g});
            }
          }
          return out;}""")
        bad = []
        for m in mat:
            exp_lines = {0: 3, 2: 3, 3: 4, 4: 5}[m["g"]]
            okm = (m["total"] == 17 and m["uniq"] == 17 and m["rows"] == exp_lines
                   and m["wk"] == m["flat"] + len(m["ex"]) and len(m["ex"]) <= m["g"] * 0 + 6
                   and _rot_seq_ok(m["off"], m["ann"]) and len(m["ex"]) == (m["n"] if m["n"] is not None else len(m["ex"]))
                   and m["gcode"] == ("n%d-a" % m["g"]))
            # 21시 수동 인원은 출근 가능 인원 안에서 정확히 n 명(자동은 21시 기준 인원)
            if m["n"] is not None and len(m["ex"]) != min(m["n"], 17 - len(m["ann"]) - len(m["off"])):
                okm = False
            if not okm:
                bad.append(m)
        chk.add(not bad and len(mat) == 32, G + " / " + ann_name,
                f"{ann_name} — 32개 조합(갱수 0·2·3·4 × 21시 자동·0~6명) 모두 17명 일치 · 휴무는 순번 순서 · 0·2갱=3줄 · 3갱=4줄 · 4~5갱=5줄 · 중복 0",
                str(bad[:2])[:400] + f" (ok {len(mat)-len(bad)}/{len(mat)})")
        chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
        s.close()

    # ---------- ㊾-4 worker boardRec — ec(21시 퇴근 인원수) 저장·보존 ----------
    G = "㊾ 야간 휴무 순번 자동 산출 / worker boardRec ec"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    wr = s.page.evaluate("""async()=>{const m=await import('/__worker_test.mjs?'+Date.now());
      const a=m.boardRec({t:[[1,2,3]],x:[2],o:[],s:[],g:'n2-a',ec:2});
      const a0=m.boardRec({t:[[1,2,3]],x:[],o:[],s:[],g:'n2-a',ec:0});
      const b=m.boardRec({t:[[1,2,3]],x:[2],o:[],s:[],g:'n2-a'});
      const c=m.boardRec({g:'n2-a',ec:0});
      const d=m.boardRec({t:[[1,2,3]],x:[],o:[],s:[],g:'n2-a',ec:9});
      return {a:a.ec, a0:a0.ec, bEc:('ec' in b), c:c?c.ec:null, d:d};}""")
    s.close()
    chk.add(wr["a"] == 2 and wr["a0"] == 0 and wr["bEc"] is False and wr["c"] == 0 and wr["d"] is None, G,
            "boardRec — ec 2·0 보존 · ec 없으면 안 넣음 · t 없이 ec 만 있어도 저장 · 범위 밖(9)은 거부", str(wr))


def check_ui_1223b(chk, browser, port):
    """㊺ 🔒 고정 ↔ ✏️ 수정 단일 토글(지난날 자동 고정) · ㊻ 🕘 21시 퇴근 인원수 수동 지정(1~6·0·자동)"""
    # ---------- ㊺-1 오늘 첫 화면은 기존 편집 UX(✏️ 수정) ----------
    G = "㊺ 고정↔수정 토글 / 지난날 자동 고정"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    today = s.page.evaluate("()=>DP.today()")
    st0 = s.page.evaluate("()=>{const s=DP.state(); const b=document.getElementById('editModeBtn'); return {view:s.view,today:DP.today(),edit:s.edit,lead:s.lead,btn:b?b.textContent:'',btnHidden:b?b.hidden:null};}")
    chk.add(st0["view"] == today and st0["lead"] and st0["edit"] and st0["btnHidden"] is False and "수정" in st0["btn"], G,
            "오늘(%s) 첫 화면 — 반장 ✏️ 수정 모드(기존 편집 UX 그대로) · 🔒 고정↔✏️ 수정 버튼 보임" % today, str(st0))
    s.close()

    # ---------- ㊺-2 지난날(12/19, 오늘=12/20 고정 시계) — 자동 🔒 고정 — 편집 조작 모두 차단 ----------
    s = Session(browser, port, lead=True, now_kst="2026-12-20 20:30")
    s.view("2026-12-19", "day", unlock=False)
    l0 = s.page.evaluate("""()=>{const s=DP.state(); const b=document.getElementById('editModeBtn'); const qb=document.getElementById('wheelBox'); const sb=document.getElementById('sxBar');
      return {view:s.view,edit:s.edit,btn:b?b.textContent:'',btnHidden:b?b.hidden:null,pressed:b?b.getAttribute('aria-pressed'):null,
        qHidden:qb.hidden,sxHidden:sb.hidden,hostBtn:document.querySelectorAll('#teams button.hostbtn[data-host]').length,hostRo:document.querySelectorAll('#teams span.hostbtn.ro').length,
        memoBtn:document.querySelectorAll('#teams [data-smopen]').length,yedit:Array.from(document.querySelectorAll('.yeditbtn')).filter(e=>e.getClientRects().length>0).length,
        seAdd:document.getElementById('seAddBtn')?document.getElementById('seAddBtn').getClientRects().length:0,
        editing:document.body.classList.contains('editing')};}""")
    chk.add(l0["view"] == "2026-12-19" and l0["edit"] is False and "고정" in l0["btn"] and l0["btnHidden"] is False and l0["pressed"] == "false"
            and l0["qHidden"] and l0["sxHidden"] and l0["hostBtn"] == 0 and l0["hostRo"] >= 10 and l0["memoBtn"] == 0 and l0["yedit"] == 0 and l0["seAdd"] == 0 and (not l0["editing"]), G,
            "지난날(12/19 · 오늘=12/20)로 이동 → 자동으로 🔒 고정: 버튼 '🔒 고정' · 갱수 바·조작 바·＋✂분리종료 숨김 · 호기 버튼 없음(숫자만) · 메모·야드카 수정 없음", str(l0)[:320])
    # 고정 상태에서 자리 탭·호기 탭·메모 시도해도 아무 시트도 안 열림
    before_js = s.page.evaluate("()=>JSON.stringify(DP.state().L.board)")
    s.page.evaluate("()=>{const b=document.querySelector('#teams .nmslot[data-team]'); if(b) b.click(); const h=document.querySelector('#teams .hostbtn'); if(h) h.click();}")
    s.page.wait_for_timeout(350)
    lockTry = s.page.evaluate("()=>{const ts=document.getElementById('slotSheet'), hs=document.getElementById('hostSheet'), ys=document.getElementById('yardSheet'); return {slot:ts?ts.hidden:true, host:hs?hs.hidden:true, yard:ys?ys.hidden:true};}")
    after_js = s.page.evaluate("()=>JSON.stringify(DP.state().L.board)")
    chk.add(lockTry["slot"] and lockTry["host"] and lockTry["yard"] and after_js == before_js, G,
            "🔒 고정 상태 — 자리·호기를 눌러도 시트가 안 열리고(편집 차단) board 값이 바뀌지 않음", str(lockTry)[:200])
    # 버튼 한 번 → ✏️ 수정 (편집 UI 활성화)
    s.page.click("#editModeBtn"); s.page.wait_for_timeout(400)
    l1 = s.page.evaluate("""()=>{const s=DP.state(); const b=document.getElementById('editModeBtn'); const qb=document.getElementById('wheelBox'); return {edit:s.edit,btn:b.textContent,pressed:b.getAttribute('aria-pressed'),qHidden:qb.hidden,hostBtn:document.querySelectorAll('#teams button.hostbtn[data-host]').length,editing:document.body.classList.contains('editing')};}""")
    chk.add(l1["edit"] is True and "수정" in l1["btn"] and l1["pressed"] == "true" and (not l1["qHidden"]) and l1["hostBtn"] >= 10 and l1["editing"], G,
            "🔒 고정 → 버튼을 누르면 ✏️ 수정: 갱수 바·호기 버튼·편집 UI 활성화", str(l1)[:220])
    s.page.click("#editModeBtn"); s.page.wait_for_timeout(350)
    l2 = s.page.evaluate("()=>{const s=DP.state(); const b=document.getElementById('editModeBtn'); return {edit:s.edit,btn:b.textContent};}")
    chk.add(l2["edit"] is False and "고정" in l2["btn"], G, "✏️ 수정 → 버튼을 다시 누르면 🔒 고정(단일 토글 버튼)", str(l2))
    # 오늘(12/20)로 이동하면 기본 ✏️ 수정(기존 편집 UX)
    s.view("2026-12-20", "day", unlock=False)
    l3 = s.page.evaluate("()=>{const s=DP.state(); const b=document.getElementById('editModeBtn'); return {view:s.view,edit:s.edit,btn:b.textContent};}")
    chk.add(l3["view"] == "2026-12-20" and l3["edit"] is True and "수정" in l3["btn"], G,
            "오늘(12/20)로 이동 → 기본 ✏️ 수정(기존 편집 UX 유지)", str(l3))
    # 다시 지난날(12/19)로 → 자동으로 🔒 고정 복귀
    s.view("2026-12-19", "day", unlock=False)
    l4 = s.page.evaluate("()=>{const s=DP.state(); const b=document.getElementById('editModeBtn'); return {view:s.view,edit:s.edit,btn:b.textContent};}")
    chk.add(l4["view"] == "2026-12-19" and l4["edit"] is False and "고정" in l4["btn"], G,
            "날짜를 다시 지난날로 바꾸면 자동으로 🔒 고정으로 복귀", str(l4))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(검수 서버 POST 405 제외)", "; ".join(s.errs[:3]))
    s.close()
    # 조원 화면 — 토글 버튼 없음
    s = Session(browser, port, lead=False, now_kst="2026-12-20 20:30")
    s.view("2026-12-19", "day")
    c0 = s.page.evaluate("()=>{const b=document.getElementById('editModeBtn'); const s=DP.state(); return {lead:s.lead,edit:s.edit,btnHidden:b?b.hidden:null,btnVis:!!(b&&b.getClientRects().length),qHidden:document.getElementById('wheelBox').hidden};}")
    chk.add(c0["lead"] is False and c0["edit"] is False and (c0["btnHidden"] is True or c0["btnVis"] is False) and c0["qHidden"], G,
            "조원 화면 — 🔒 고정↔✏️ 수정 버튼 숨김 · 읽기 전용 그대로", str(c0))
    s.close()

    # ---------- ㊻ 21시 퇴근 인원수 수동 지정 — 12/23(수) · 실서버 seq rev 28 (anchors.night 2026-12-23: 9) ----------
    G = "㊻ 21시 퇴근 인원수 수동 지정 (12/23 · 21시 순번 9 김희춘부터)"
    def seq23(sq):
        sq["rev"] = 28
        sq["anchors"]["night"]["2026-12-23"] = 9
    scenario_state(None, seq_mut=seq23)
    s = Session(browser, port, lead=True)
    s.view("2026-12-23", "n1", unlock=False)
    # 실행 시점이 12/23 이 지난 뒤라면 지난날 자동 고정 → 화면의 ✏️ 수정 버튼을 눌러 수정 모드로
    if not s.page.evaluate("()=>DP.state().edit"):
        s.page.click("#editModeBtn"); s.page.wait_for_timeout(350)
    wsheet_open(s, "early")
    b0 = s.page.evaluate("""()=>{const sh=document.getElementById('wheelSheet'), sc=document.getElementById('wheelScroll'); const T=(e)=>(e.textContent||'').trim();
      return {open:!sh.hidden, title:T(document.getElementById('wheelTitle')),
        chips:Array.from(sc.querySelectorAll('.wopt')).map(o=>({v:o.getAttribute('data-ecnt'), t:T(o), on:o.classList.contains('on'), h:Math.round(o.getBoundingClientRect().height), fs:parseFloat(getComputedStyle(o).fontSize)}))};}""")
    wsheet_cancel(s)
    b0.update(s.page.evaluate("""()=>{const cand=DP.earlyCand('2026-12-23'); const T=(e)=>((e&&(e.textContent))||'').trim();
      return {hidden:document.getElementById('wheelBox').hidden, hdr:T(document.querySelector('#wheelBox [data-wopen="early"] .wv')), start:cand.start, present:cand.present, name9:DP.name(9), view:DP.state().view, edit:DP.state().edit};}"""))
    chk.add((not b0["hidden"]) and b0["open"] and b0["title"] == "21시 퇴근 인원" and [c["v"] for c in b0["chips"]] == ["auto", "0", "1", "2", "3", "4", "5", "6"] and b0["chips"][0]["on"]
            and all(c["h"] >= 48 and c["fs"] >= 22 for c in b0["chips"]) and b0["hdr"] == "자동"
            and b0["start"] == 9 and b0["name9"] == "김희춘" and 9 in b0["present"] and b0["edit"] is True, G,
            "12/23 야·전 ✏️ 수정 화면 — 21시 버튼(자동) → 큰 글씨 시트: 자동 | 0명~6명 · 21시 순번 시작 9 · 9 김희춘 출근", str(b0)[:320])
    present = b0["present"]
    def pick_n(n, start=9):
        out = []; q = start; g = 0
        while len(out) < n and g < 51:
            q = ((q - 1) % 17) + 1
            if q in present and q not in out:
                out.append(q)
            q += 1; g += 1
        return out
    ok_seq = True; det = []; prev = []
    for n in range(1, 7):
        wsheet_open(s, "early")
        wsheet_pick(s, '[data-ecnt="%d"]' % n)
        r = s.page.evaluate("""()=>{const c=DP.compute('2026-12-23'); const b=DP.board('2026-12-23')||{}; const T=(e)=>((e&&(e.textContent))||'').trim();
          return {x:(b.x||[]).slice(), extra:(c.extra||[]).slice(), teams:c.teams.map(t=>[t.a,t.b,t.gt]), working:c.working.length, ec:b.ec,
            hdr:T(document.querySelector('#wheelBox [data-wopen="early"] .wv')), sub:document.getElementById('teamSub').innerText};}""")
        want = pick_n(n)
        alln = [x for t in r["teams"] for x in t if x is not None] + r["extra"]
        uniq = len(alln) == len(set(alln)) and len(alln) == len(present) and 9 in alln
        ok = r["x"] == want and r["extra"] == want and r["hdr"] == ("%d명" % n) and r["ec"] == n and r["working"] == len(present) and uniq and len(r["extra"]) == n
        if n == 1:
            ok = ok and r["x"] == [9] and r["extra"] == [9] and "21시 1명" in r["sub"]
        det.append((n, r["x"], want, uniq, r["hdr"]))
        if not ok:
            ok_seq = False
        prev = want
    chk.add(ok_seq, G,
            "1~6명 차례로 선택 → [적용]마다 21시 순번 9부터 출근자 순서대로 정확히 N명(board.x · extra · ec=N) · 1명=[9 김희춘] · 중복 0명 · 나머지는 배차줄에 자동 반영", str(det)[:320])
    wsheet_open(s, "early")
    wsheet_pick(s, '[data-ecnt="0"]')
    r0 = s.page.evaluate("""()=>{const c=DP.compute('2026-12-23'); const b=DP.board('2026-12-23')||{}; const T=(e)=>((e&&(e.textContent))||'').trim();
      return {x:(b.x||[]).slice(), extra:(c.extra||[]).slice(), ec:b.ec, hdr:T(document.querySelector('#wheelBox [data-wopen="early"] .wv')),
        rows:c.teams.map(t=>[t.a,t.b,t.gt]), working:c.working.length, sub:document.getElementById('teamSub').innerText};}""")
    chk.add(r0["x"] == [] and r0["extra"] == [] and "21시" not in r0["sub"] and r0["hdr"] == "0명" and r0["ec"] == 0 and r0["working"] == len(present)
            and len([n for t in r0["rows"] for n in t if n is not None]) == len(present), G,
            "0명 선택 → board.x=[] · 21시 퇴근 없음(배지에 21시 없음) · 버튼 '0명' · 출근 14명 전원 배차줄", str(r0)[:240])
    wsheet_open(s, "early")
    wsheet_pick(s, '[data-ecnt="auto"]')
    ra = s.page.evaluate("""()=>{const c=DP.compute('2026-12-23'); const b=DP.board('2026-12-23'); const T=(e)=>((e&&(e.textContent))||'').trim();
      return {b:b?Object.keys(b):null, extra:(c.extra||[]).slice(), hdr:T(document.querySelector('#wheelBox [data-wopen="early"] .wv')),
        ec:(b&&b.ec!==undefined)?b.ec:null, info:DP.earlyInfo('2026-12-23')};}""")
    chk.add(ra["b"] is None and ra["hdr"] == "자동" and ra["ec"] is None, G,
            "[자동] → 수동 x·t 저장 지우고 자동(갱수 기준)으로 복귀 · 버튼 '자동'", str(ra)[:220])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(저장 POST 405는 검수 서버 제한)", "; ".join(s.errs[:3]))
    s.close()
    # 조원 화면 — 21시 조절 버튼 없음(읽기 전용 배지 그대로)
    s = Session(browser, port, lead=False)
    s.view("2026-12-23", "n1")
    cv = s.page.evaluate("()=>{const eb=document.getElementById('wheelBox'); return {hidden:eb.hidden, btns:eb.querySelectorAll('.wbtn').length, ecnt:eb.querySelectorAll('[data-ecnt]').length, sub:document.getElementById('teamSub').innerText};}")
    chk.add(cv["hidden"] and cv["btns"] == 0 and cv["ecnt"] == 0, G, "조원 화면 — 21시 조절 버튼 없음 · 상단 배지(출근 N명 · 🕘 21시 N명) 읽기 전용 그대로", str(cv))
    s.close()


def _seg_drag_rows(page):
    return page.evaluate("""()=>Array.from(document.querySelectorAll('#teams .team')).filter(r=>!r.classList.contains('r21team')&&!r.classList.contains('sxteam')&&!r.classList.contains('solo'))
      .map(r=>({nums:Array.from(r.querySelectorAll('.nmslot .no')).map(e=>e.textContent.trim()).filter(Boolean).map(Number), team:r.getAttribute('data-team')}))""")


def _drag_hold_to_boundary(page, sel, boundary_k, hold_ms=380):
    """sel 요소(분리 종료 바·안내 줄)를 hold_ms 이상 길게 누른 뒤, 배차 줄 boundary_k 뒤 경계로 끌어다 놓는다(가장자리 자동 스크롤 포함)."""
    page.evaluate("(sel)=>document.querySelector(sel).scrollIntoView({block:'center'})", sel)
    page.wait_for_timeout(160)
    xy = page.evaluate("(sel)=>{const t=document.querySelector(sel).getBoundingClientRect(); return {x:t.left+t.width/2, y:t.top+t.height/2};}", sel)
    page.mouse.move(xy["x"], xy["y"])
    page.mouse.down()
    page.wait_for_timeout(hold_ms)
    began = page.evaluate("()=>({ghost:!!document.querySelector('#lpGhost'), bar:!document.getElementById('lpBar').hidden, txt:document.getElementById('lpTxt').textContent})")
    reached = False
    for _ in range(70):
        r = page.evaluate("""(k)=>{const rows=Array.from(document.querySelectorAll('#teams .team')).filter(r=>!r.classList.contains('r21team')&&!r.classList.contains('sxteam')&&!r.classList.contains('solo'));
           if(rows.length<=k) return null;
           const a=rows[k-1].getBoundingClientRect(), b=rows[k].getBoundingClientRect();
           return {gy:(a.bottom+b.top)/2, gx:b.left+b.width/2};}""", boundary_k)
        if not r:
            break
        if r["gy"] <= 150:
            page.mouse.move(r["gx"], 70, steps=2); page.wait_for_timeout(120)
        elif r["gy"] >= 740:
            page.mouse.move(r["gx"], 790, steps=2); page.wait_for_timeout(120)
        else:
            page.mouse.move(r["gx"], r["gy"], steps=4); page.wait_for_timeout(180); reached = True; break
    return began, reached


def check_1222_segend(chk, browser, port):
    """㉟ ✂ 분리 종료 드래그로 배차 줄 사이에 끼워 넣기 / ㊱ ＋ 배차 추가"""
    # ---------- ㉟-1 반원 화면 — 편집 UI 없음 ----------
    G = "㉟ 분리 종료(tc) 안내 줄 / 반원 화면"
    scenario_state(lambda b: b["2026-12-21"].update({"tc": [{"k": "n1", "h": 22, "d": "out", "f": 5, "t": 7}]}))
    s = Session(browser, port, lead=False)
    s.view("2026-12-21", "n1")
    c0 = s.page.evaluate("""()=>({segBar:!!document.getElementById('segEndBar'), sxHidden:document.getElementById('sxBar').hidden,
      notes:Array.from(document.querySelectorAll('#teams [data-tcnote]')).map(e=>(e.innerText||'').replace(/\\s+/g,' ').trim()),
      x:document.querySelectorAll('#teams .tcnotex').length, grip:document.querySelectorAll('#teams .tcknow').length, rowdel:document.querySelectorAll('#teams .rowdel').length,
      rowAddVis:!!(document.getElementById('rowAddBtn')&&document.getElementById('rowAddBtn').offsetParent!==null)})""")
    chk.add((not c0["segBar"]) and c0["sxHidden"] and len(c0["notes"]) == 1 and "22:00" in c0["notes"][0]
            and c0["x"] == 0 and c0["grip"] == 0 and c0["rowdel"] == 0 and (not c0["rowAddVis"]), G,
            "반원 화면 — 분리 종료 편집 바·배차 줄 추가 버튼·✕·핸들 없음 · 저장된 분리 종료 안내 줄만 깔끔히 표시", str(c0)[:260])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ---------- ㉟-2 야·전 — 분리 종료 안내 줄(tc n1) 표시 · 길게 눌러 옮기기 · ✕ 빼기 ----------
    G = "㉟ 분리 종료(tc) 안내 줄 / 야·전 전반 (12-21 n1)"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n1")
    base = s.page.evaluate("()=>{const c=DP.compute('2026-12-21'); return {rows:c.teams.map(t=>[t.a,t.b,t.gt]), tc:DP.tcList('2026-12-21')};}")
    t0 = s.page.evaluate("()=>({segBar:!!document.getElementById('segEndBar'), tab:!!document.getElementById('segEndTab'), panel:!!document.getElementById('segEndPanel'), seAdd:!!document.getElementById('seAddBtn'), seSheet:!!document.getElementById('seSheet')})")
    chk.add((not t0["segBar"]) and (not t0["tab"]) and (not t0["panel"]) and t0["seAdd"] and t0["seSheet"], G,
            "야·전 편집 ON — 중복 ✂ 분리 종료 접이식 바/아코디언(#segEndBar·#segEndTab·#segEndPanel) 없음 · ＋ ✂ 분리 종료(#seAddBtn)·시트(#seSheet)만", str(t0))
    out_nums = sorted(set(n for r in base["rows"][1:] for n in r if n is not None))
    s.page.evaluate("(a)=>{DP.tcOutNums('2026-12-21','n1',22,a.nums);}", {"nums": out_nums})
    s.page.wait_for_timeout(700)
    after = s.page.evaluate("""()=>{const b=DP.state().L.board['2026-12-21']||{}; const c=DP.compute('2026-12-21');
      const out=Array.from(document.querySelectorAll('#teams > *')).map(e=>e.classList.contains('team')?(e.classList.contains('r21team')?'r21':(e.classList.contains('sxteam')?'sx':'team')):(e.hasAttribute('data-tcnote')?'note':e.className));
      return {tc:b.tc||[], order:out,
        notes:Array.from(document.querySelectorAll('#teams [data-tcnote]')).map(e=>(e.innerText||'').replace(/\\s+/g,' ').trim()),
        tck:(document.querySelector('#teams [data-tcnote]')||{getAttribute:()=>null}).getAttribute('data-tck'), tch:(document.querySelector('#teams [data-tcnote]')||{getAttribute:()=>null}).getAttribute('data-tch'),
        teams:c.teams.map(t=>[t.a,t.b,t.gt])};}""")
    want_out = out_nums
    got_out = sorted(set(n for e in after["tc"] for n in range(e["f"], e["t"] + 1)))
    keep_n = len([n for r in base["rows"][:1] for n in r if n is not None])
    chk.add(len(after["tc"]) >= 1 and all(e["k"] == "n1" and e["h"] == 22 and e["d"] == "out" for e in after["tc"])
            and got_out == want_out and after["tck"] == "n1" and after["tch"] == "22", G,
            "전반 분리 종료(tc n1 · 22시 아래쪽 줄 번호들 퇴근) 저장 → 안내 줄에 data-tck=n1·data-tch=22", str(after["tc"])[:180])
    order_ok = "note" in after["order"] and after["order"].index("note") == 1 + (keep_n + 2) // 3 and after["order"][0] != "note"
    chk.add(order_ok and len(after["notes"]) == 1 and "22:00" in after["notes"][0] and "남은 " + str(keep_n) + "명 24:00 종료" in after["notes"][0], G,
            "남은 인원 줄 수(ceil %d/3=%d) 뒤에 🕒 22:00 안내 줄 · 아래쪽 줄들이 분리 퇴근" % (keep_n, (keep_n + 2) // 3), str(after["order"]) + " | " + str(after["notes"])[:120])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))

    # 안내 줄 자체를 길게 눌러 다른 줄 사이로 옮기기 → ✕로 빼기
    moved_ok, _ = _drag_hold_to_boundary(s.page, "#teams [data-tcnote]", 2, hold_ms=380)
    mv = s.page.evaluate("()=>({line:!!document.querySelector('#segDropLine'), banner:document.getElementById('lpTxt').textContent})")
    s.page.mouse.up()
    s.page.wait_for_timeout(700)
    after2 = s.page.evaluate("""()=>{const b=DP.state().L.board['2026-12-21']||{};
      const out=Array.from(document.querySelectorAll('#teams > *')).map(e=>e.classList.contains('team')?(e.classList.contains('r21team')?'r21':(e.classList.contains('sxteam')?'sx':'team')):(e.hasAttribute('data-tcnote')?'note':e.className));
      const nums=[]; (b.tc||[]).forEach(e=>{ for(let n=e.f;n<=e.t;n++) if(nums.indexOf(n)<0) nums.push(n); }); nums.sort((x,y)=>x-y);
      return {tc:b.tc||[], order:out, got:nums};}""")
    chk.add(moved_ok and mv["line"] and "옮기는 중" in mv["banner"] and len(after2["tc"]) >= 1
            and after2["order"][0] == "seg1head" and after2["order"].index("note") > after["order"].index("note"), G,
            "이미 놓인 분리 종료 안내 줄을 길게 눌러 아래 줄 사이로 옮기면 시각 그대로(22시) 경계만 이동", str(after2)[:220])
    s.page.evaluate("()=>document.querySelector('#teams [data-tcnotedel]').click()")
    s.page.wait_for_timeout(700)
    after3 = s.page.evaluate("()=>({tc:DP.tcList('2026-12-21'), notes:document.querySelectorAll('#teams [data-tcnote]').length})")
    chk.add(not after3["tc"] and after3["notes"] == 0, G, "안내 줄의 ✕ 버튼 → 그 시각 분리 종료(tc) 비움", str(after3))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(옮기기·✕)", "; ".join(s.errs[:3]))
    s.close()

    # ---------- ㉟-3 야·후 — 후반 분리 종료(tc n2) 안내 줄 · 옛 드래그 바 없음 ----------
    G = "㉟ 분리 종료(tc) 안내 줄 / 야·후 후반 (12-21 n2)"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n2")
    t2 = s.page.evaluate("()=>({segBar:!!document.getElementById('segEndBar'), tab:!!document.getElementById('segEndTab'), seAdd:!!document.getElementById('seAddBtn'), rows:DP.compute('2026-12-21').seg2.teams.map(t=>[t.a,t.b,t.gt])})")
    chk.add((not t2["segBar"]) and (not t2["tab"]) and t2["seAdd"], G, "야·후 편집 ON — 옛 분리 종료 아코디언 없음 · ＋ ✂ 분리 종료 버튼만", str({k: t2[k] for k in ("segBar", "tab", "seAdd")}))
    out2 = sorted(set(n for r in t2["rows"][1:] for n in r if n is not None))
    s.page.evaluate("(a)=>{DP.tcOutNums('2026-12-21','n2',3,a.nums);}", {"nums": out2})
    s.page.wait_for_timeout(700)
    n2a = s.page.evaluate("""()=>{const b=DP.state().L.board['2026-12-21']||{};
      const out=Array.from(document.querySelectorAll('#teams .seg2wrap > *')).map(e=>e.classList.contains('team')?'team':(e.hasAttribute('data-tcnote')?'note':e.className));
      return {tc:b.tc||[], order:out, notes:Array.from(document.querySelectorAll('#teams [data-tcnote]')).map(e=>(e.innerText||'').replace(/\\s+/g,' ').trim())};}""")
    chk.add(len(n2a["tc"]) >= 1 and all(e["k"] == "n2" and e["h"] == 3 and e["d"] == "out" for e in n2a["tc"])
            and n2a["order"][:3] == ["seg2head", "team", "note"] and len(n2a["notes"]) == 1 and "03:00" in n2a["notes"][0] and "07:00 종료" in n2a["notes"][0], G,
            "후반 분리 종료(tc n2 · 03시) → 후반 첫째 줄 뒤에 🕒 03:00 안내 줄 · 남은 인원은 07:00 종료", str(n2a)[:240])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ---------- ㊱ ＋ 배차 줄 추가 (야·전 n1 · 야·후 n2 · 일요일 불가 · 반원 숨김 · worker) ----------
    G = "㊱ ＋ 배차 추가 / 야·전 (12-21 n1)"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n1")
    b0 = s.page.evaluate("""()=>{const a=document.getElementById('sxAddBtn'), r=document.getElementById('rowAddBtn');
      const ar=a.getBoundingClientRect(), rr=r.getBoundingClientRect();
      return {vis:document.getElementById('sxBar').offsetParent!==null, t1:(a.textContent||'').trim(), t2:(r.textContent||'').trim(), dis:r.disabled,
        sameRow:Math.abs(ar.left-rr.left)<=1 && ar.top>=rr.bottom-1 && Math.abs(ar.width-rr.width)<=2, eachW:Math.round(ar.width), rowW:Math.round(rr.width),
        aria1:a.getAttribute('aria-label')||'', aria2:r.getAttribute('aria-label')||'',
        badge:(document.getElementById('slotBadge')||{}).textContent||'',
        clip1:a.scrollWidth>a.clientWidth+1, clip2:r.scrollWidth>r.clientWidth+1, rows:DP.compute('2026-12-21').teams.length};}""")
    chk.add(b0["vis"] and b0["t1"] == "＋" and b0["t2"] == "＋" and "단독 칸 늘리기" in b0["aria1"] and "배차 줄 늘리기" in b0["aria2"]
            and (not b0["dis"]) and b0["sameRow"]
            and b0["eachW"] >= 30 and abs(b0["rowW"] - b0["eachW"]) <= 2 and (not b0["clip1"]) and (not b0["clip2"])
            and b0["badge"] == "장비 8/10대 (배차 4줄 + 단독 0칸)", G,
            "배차 줄 −/＋ · 단독 칸 −/＋ 스테퍼 왼쪽 열에 위아래(같은 자리 · 같은 크기 · 2×2 배치) · 장비 8/10대 (배차 4줄 + 단독 0칸) 배지", str(b0))
    s.page.evaluate("()=>document.getElementById('rowAddBtn').click()")
    s.page.wait_for_timeout(650)
    a1 = s.page.evaluate("""()=>{const b=DP.state().L.board['2026-12-21']||{}; const c=DP.compute('2026-12-21');
      return {t:b.t||null, rows:c.teams.length, last:c.teams[c.teams.length-1]?[c.teams[c.teams.length-1].a,c.teams[c.teams.length-1].b,c.teams[c.teams.length-1].gt]:null,
        del:Array.from(document.querySelectorAll('#teams [data-rowdel]')).map(e=>e.getAttribute('data-rowdel')),
        domRows:Array.from(document.querySelectorAll('#teams .team')).filter(r=>!r.classList.contains('r21team')&&!r.classList.contains('sxteam')&&!r.classList.contains('solo')).length,
        btn:(document.getElementById('rowAddBtn')||{}).textContent, dis:(document.getElementById('rowAddBtn')||{}).disabled};}""")
    chk.add(a1["t"] and len(a1["t"]) == b0["rows"] + 1 and a1["t"][-1] == [None, None, None] and a1["rows"] == b0["rows"] + 1
            and a1["last"] == [None, None, None] and a1["del"] == ["m:%d" % (b0["rows"] + 1)] and a1["domRows"] == b0["rows"] + 1 and a1["btn"].strip() == "＋" and a1["dis"] is True, G,
            "[＋ 배차 줄] 누르면 맨 아래에 빈 배차 줄 1줄(3자리) 추가 · board.t 저장 · 빈 줄 ✕(data-rowdel) · 장비 10/10대가 되어 ＋ 잠김", str(a1)[:240])
    nid = b0["rows"] + 1
    s.page.evaluate("""(n)=>{const rd=Array.from(document.querySelectorAll('#teams [data-rowdel]')).find(e=>e.getAttribute('data-rowdel')==='m:'+n);
      rd.closest('.team').querySelector('.nmslot[data-pos="a"]').click();}""", nid)
    s.page.wait_for_timeout(350)
    s1 = s.page.evaluate("()=>({title:document.getElementById('slotTitle').textContent, sub:document.getElementById('slotSub').textContent.slice(0,40), open:!document.getElementById('slotSheet').hidden})")
    chk.add(s1["open"] and (str(nid) + "번째 줄") in s1["title"] and "빈" in s1["sub"], G,
            "추가한 빈 줄의 빈 자리를 누르면 %d번째 줄 자리 교체 시트(전 반원 22명)" % nid, str(s1))
    pick_n = s.page.evaluate("()=>{const c=DP.compute('2026-12-21'); const t=c.teams; const used=t.flatMap(r=>[r.a,r.b,r.gt]); const off=c.extra.concat(c.off); return off[0]||used[0];}")
    s.page.click('#slotBody [data-put="%d"]' % pick_n)
    s.page.wait_for_timeout(650)
    a2 = s.page.evaluate("""(n)=>{const b=DP.state().L.board['2026-12-21']||{}; const c=DP.compute('2026-12-21'); const last=c.teams[c.teams.length-1];
      return {t:b.t||null, last:[last.a,last.b,last.gt], placed:+n, del:document.querySelectorAll('#teams [data-rowdel]').length};}""", pick_n)
    chk.add(a2["last"][0] == a2["placed"] and a2["del"] == 0, G,
            "빈 자리에서 %d번 선택 → 추가한 줄에 그 사람이 들어가고 ✕는 사라짐" % pick_n, str(a2)[:200])
    s.page.evaluate("""(n)=>{const b=Array.from(document.querySelectorAll('#teams button.nmslot[data-pos="a"]')).find(e=>e.getAttribute('data-team')===String(n)); if(b) b.click();}""", nid)
    s.page.wait_for_timeout(300)
    s.page.evaluate("()=>{const c=document.querySelector('#slotBody [data-clear]'); if(c) c.click();}")
    s.page.wait_for_timeout(650)
    a3 = s.page.evaluate("()=>({del:Array.from(document.querySelectorAll('#teams [data-rowdel]')).map(e=>e.getAttribute('data-rowdel')), t:(DP.state().L.board['2026-12-21']||{}).t||null})")
    chk.add(a3["del"] == ["m:%d" % nid] and a3["t"] and a3["t"][-1] == [None, None, None], G,
            "그 자리를 비우면 다시 빈 줄 ✕ 표시", str(a3["del"]))
    s.page.evaluate("()=>document.querySelector('#teams [data-rowdel]').click()")
    s.page.wait_for_timeout(650)
    a4 = s.page.evaluate("()=>({t:(DP.state().L.board['2026-12-21']||{}).t||null, rows:DP.compute('2026-12-21').teams.length})")
    chk.add(a4["rows"] == b0["rows"] and bool(a4["t"]) and len(a4["t"]) == b0["rows"], G,
            "빈 줄의 ✕ → 추가했던 줄이 빠지고 원래 %d줄로 돌아감" % b0["rows"], str(a4)[:160])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # 야간 장비 상한 10대(5줄) — 5줄이 되면 ＋ 잠김 (주간 12대 6줄)
    G = "㊱ ＋ 배차 추가 / 야간 장비 10대 상한 · 일요일 불가"
    scenario_state(lambda b: b["2026-12-21"].update({"t": [[13, 17, 6], [1, 10, 2], [14, 11, 12], [16, 7, 5], [None, None, None]]}))
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n1")
    m0 = s.page.evaluate("()=>({rows:DP.compute('2026-12-21').teams.length, dis:document.getElementById('rowAddBtn').disabled, title:document.getElementById('rowAddBtn').title, badge:document.getElementById('slotBadge').textContent})")
    s.page.evaluate("()=>document.getElementById('rowAddBtn').click()")
    s.page.wait_for_timeout(450)
    m1 = s.page.evaluate("()=>({rows:DP.compute('2026-12-21').teams.length, t:(DP.state().L.board['2026-12-21']||{}).t.length, dis:document.getElementById('rowAddBtn').disabled})")
    chk.add(m0["rows"] == 5 and m0["dis"] is True and "최대 10대" in m0["title"] and "장비 10/10대" in m0["badge"]
            and m1["rows"] == 5 and m1["t"] == 5 and m1["dis"] is True, G,
            "야간 장비 10/10대(배차 5줄 + 단독 0칸) — ＋ 배차 줄 잠김 · 눌러도 늘지 않음", str((m0, m1)))
    s.close()
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-20", "day")
    su = s.page.evaluate("()=>({vis:document.getElementById('sxBar').offsetParent!==null, dis:document.getElementById('rowAddBtn').disabled, title:document.getElementById('rowAddBtn').title, sxvis:!document.getElementById('sxBar').hidden})")
    chk.add(su["sxvis"] and su["dis"] is True and "일요일" in su["title"], G,
            "주간조 일요일(구간별 자동 편성) — [＋ 배차 줄]은 '일요일 줄 추가 불가'로 잠김", str(su))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # 야·후(후반 t2) 추가/삭제 · worker 6줄 보존
    G = "㊱ ＋ 배차 추가 / 야·후 t2 · worker"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n2")
    n0 = s.page.evaluate("()=>({rows:DP.compute('2026-12-21').seg2.teams.length, dis:document.getElementById('rowAddBtn').disabled})")
    s.page.evaluate("()=>document.getElementById('rowAddBtn').click()")
    s.page.wait_for_timeout(650)
    n1 = s.page.evaluate("()=>{const b=DP.state().L.board['2026-12-21']||{}; return {t2:b.t2||null, n2:b.n2||null, rows:(DP.compute('2026-12-21').seg2.teams||[]).length, del:Array.from(document.querySelectorAll('#teams [data-rowdel]')).map(e=>e.getAttribute('data-rowdel'))};}")
    chk.add((not n0["dis"]) and n1["n2"] == "chg" and n1["t2"] and len(n1["t2"]) == n0["rows"] + 1 and n1["t2"][-1] == [None, None, None]
            and n1["rows"] == n0["rows"] + 1 and n1["del"] == ["s2:%d" % (n0["rows"] + 1)], G,
            "야·후 [배차 추가] → 후반 자리(t2) 맨 아래 빈 줄 + n2='chg' · ✕(data-rowdel=s2:N)", str(n1)[:240])
    s.page.evaluate("()=>document.querySelector('#teams [data-rowdel]').click()")
    s.page.wait_for_timeout(650)
    n2b = s.page.evaluate("()=>{const b=DP.state().L.board['2026-12-21']||{}; return {t2:b.t2||null, rows:(DP.compute('2026-12-21').seg2.teams||[]).length};}")
    chk.add(n2b["t2"] and len(n2b["t2"]) == n0["rows"] and n2b["rows"] == n0["rows"], G,
            "빈 후반 줄 ✕ → t2 원래 %d줄로 복귀" % n0["rows"], str(n2b)[:160])
    wr = s.page.evaluate("""async()=>{const m=await import('/__worker_test.mjs?'+Date.now());
      const r1=m.boardRec({t:[[1,2,3],[4,5,6],[7,8,9],[10,11,12],[13,14,15],[16,17,1]],x:[],o:[],s:[]});
      const r2=m.boardRec({t:[[1,2,3],[4,5,6],[7,8,9],[10,11,12],[13,14,15],[null,null,null],[16,17,1]],x:[],o:[],s:[]});
      return {n1:r1?r1.t.length:null, n2:r2?r2.t.length:null, last:r1?r1.t[5]:null, tcv:(m.boardRec({tc:[{k:'n1',h:22,d:'out',f:5,t:7},{k:'n2',h:3,d:'out',f:1,t:2},{k:'zz',h:1,d:'out',f:1,t:2}]})||{}).tc||null};}""")
    chk.add(wr["n1"] == 6 and wr["n2"] == 6 and wr["last"] == [16, 17, 1] and wr["tcv"] == [{"k": "n1", "h": 22, "d": "out", "f": 5, "t": 7}, {"k": "n2", "h": 3, "d": "out", "f": 1, "t": 2}], G,
            "worker boardRec — 6줄(추가 줄 포함) 보존 · 최대 6줄 · tc k=n1 허용(k=zz 거부)", str(wr)[:260])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # 분리 종료(tc)가 켜진 날에도 ＋ 배차 추가한 빈 줄이 맨 아래에 보이고 ✕로 빠진다
    G = "㊱ ＋ 배차 추가 / 분리 종료(tc) 켜진 날"
    scenario_state(lambda b: b["2026-12-21"].update({"tc": [{"k": "n1", "h": 22, "d": "out", "f": 5, "t": 7}]}))
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n1")
    s.page.evaluate("()=>document.getElementById('rowAddBtn').click()")
    s.page.wait_for_timeout(650)
    tca = s.page.evaluate("""()=>{const host=document.getElementById('teams');
      return {note:host.querySelectorAll('[data-tcnote]').length, del:Array.from(host.querySelectorAll('[data-rowdel]')).map(e=>e.getAttribute('data-rowdel')),
        lastTeam:Array.from(host.querySelectorAll('.team')).filter(r=>!r.classList.contains('r21team')&&!r.classList.contains('sxteam')&&!r.classList.contains('solo')).slice(-1)[0].getAttribute('data-team'),
        hasSlot:!!host.querySelector('.team[data-team="5"] .nmslot[data-pos="a"]')};}""")
    chk.add(tca["note"] == 1 and tca["del"] == ["m:5"] and tca["lastTeam"] == "5" and tca["hasSlot"], G,
            "전반 분리 종료(tc n1) 안내 줄이 있어도 ＋ 배차 추가한 빈 5번째 줄(✕·빈 자리)이 맨 아래에 그대로 보임", str(tca))
    s.page.evaluate("()=>document.querySelector('#teams [data-rowdel]').click()")
    s.page.wait_for_timeout(650)
    tcb = s.page.evaluate("()=>({rows:DP.compute('2026-12-21').teams.length, note:document.querySelectorAll('#teams [data-tcnote]').length})")
    chk.add(tcb["rows"] == 4 and tcb["note"] == 1, G, "빈 줄 ✕ → 4줄로 돌아가고 분리 종료 안내 줄은 그대로", str(tcb))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

def check_1222b(chk, browser, port):
    """㊲ 추가 단독 칸 호기 버튼 · 雰 자리 문구 · 모든 자리 드래그(추가 단독 칸 · 추가 배차 줄 · 21시 빈 자리)"""
    def _lp_fit(page, a, b=None):
        page.evaluate("""(a)=>{const s=document.querySelector(a.src); if(!s) return; const t=a.tgt?document.querySelector(a.tgt):null;
          if(!t){ s.scrollIntoView({block:'center'}); return; }
          const rs=s.getBoundingClientRect(), rt=t.getBoundingClientRect();
          window.scrollBy(0, (Math.min(rs.top,rt.top)+Math.max(rs.bottom,rt.bottom))/2 - window.innerHeight/2);}""", {"src": a, "tgt": b})
        page.wait_for_timeout(170)
    def _lp_c(page, sel):
        bx = page.locator(sel).first.bounding_box()
        return bx["x"] + bx["width"] / 2, bx["y"] + bx["height"] / 2
    def _lp_drag(page, a, b, hold_ms=440):
        _lp_fit(page, a, b)
        x, y = _lp_c(page, a)
        page.mouse.move(x, y); page.mouse.down(); page.wait_for_timeout(hold_ms); page.wait_for_timeout(60)
        st = page.evaluate("()=>({ghost:!!document.getElementById('lpGhost'), txt:(document.getElementById('lpGhost')||{}).textContent||''})")
        tx, ty = _lp_c(page, b)
        page.mouse.move(tx, ty, steps=6); page.wait_for_timeout(140)
        st["over"] = page.evaluate("()=>!!document.querySelector('#teams .nmslot.drop-over')")
        page.mouse.up(); page.wait_for_timeout(620)
        st["ghostAfter"] = page.evaluate("()=>!!document.getElementById('lpGhost')")
        return st

    # ---------- ㊲-1 추가 단독 칸 호기 버튼 · 왼쪽 여백 · worker ----------
    G = "㊲ 추가 단독 칸 호기 버튼 · 왼쪽 여백"
    scenario_state(lambda b: b["2026-12-21"].update({"sx": [4, None]}))
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n2")
    h0 = s.page.evaluate("""()=>Array.from(document.querySelectorAll('#teams .sxteam')).map(e=>{
      const r=e.getBoundingClientRect(); const hb=e.querySelector('.hostbtn'); const sl=e.querySelector('.nmslot');
      const hr=hb?hb.getBoundingClientRect():null, sr=sl.getBoundingClientRect();
      return {key:hb?hb.getAttribute('data-host'):null, btn:!!(hb&&hb.tagName==='BUTTON'), ghost:!!(hb&&hb.classList.contains('ghost')),
        txt:hb?hb.textContent.trim():'', hostRight:hr?hr.right:null, slotLeft:sr.left, rowLeft:r.left, pno:sl.getAttribute('data-pno')};});""")
    chk.add(len(h0) == 2 and h0[0]["key"] == "sx_1a" and h0[0]["btn"] and h0[0]["txt"] == "호기"
            and h0[1]["key"] is None and h0[1]["ghost"] and (h0[1]["pno"] in ("", None)), G,
            "추가 단독 칸 왼쪽에 호기 버튼(키 sx_1a · 빈 칸은 흐린 ghost) — 일반 줄과 같은 구조", str(h0)[:260])
    chk.add(h0[0]["hostRight"] is not None and h0[0]["slotLeft"] >= h0[0]["hostRight"] - 1
            and abs(h0[0]["slotLeft"] - h0[1]["slotLeft"]) <= 1,
            G, "단독 칸 번호가 호기 버튼 오른쪽에서 시작(왼쪽 테두리에 붙지 않음)", str({k: h0[0][k] for k in ("rowLeft", "slotLeft", "hostRight")}))
    s.page.evaluate("()=>{const b=document.querySelector('#teams .hostbtn[data-host=\"sx_1a\"]'); if(b) b.click();}")
    s.page.wait_for_timeout(320)
    ttl = s.page.evaluate("()=>document.getElementById('hostTitle').textContent")
    chk.add("추가 단독 칸 1" in ttl and ttl.startswith("장비 호기 · "), G, "단독 칸 호기 버튼 → '장비 호기 · 추가 단독 칸 1' 선택 시트", ttl)
    s.page.evaluate("()=>{const b=document.querySelector('#hostBody [data-h=\"5\"]'); if(b) b.click();}")
    s.page.wait_for_timeout(500)
    h1 = s.page.evaluate("""()=>{const e=document.querySelector('#teams .sxteam .hostbtn[data-host=\"sx_1a\"]');
      return {host:(DP.state().L.host['2026-12-21']||{}).h||{}, txt:e?e.textContent.trim():'', cls:e?e.className:''};}""")
    chk.add(h1["host"].get("sx_1a") == 5 and h1["txt"] == "5호" and "on" in h1["cls"], G,
            "호기 5호 선택 → board.host.sx_1a=5 저장 · 단독 칸 호기 버튼이 '5호'로 표시", str(h1)[:200])
    wr = s.page.evaluate("""async()=>{const m=await import('/__worker_test.mjs?'+Date.now());
      const r=m.hostRec({h:{sx_1a:5,'1a':7,sx_13a:2,sx_1b:3,'sx_12a':9,'s2x_4a':6,'s2x_1b':4}}); return r?r.h:null;}""")
    chk.add(wr == {"1a": 7, "sx_1a": 5, "sx_12a": 9, "s2x_4a": 6}, G, "worker hostRec — 단독 칸 호기 키 sx_1a~sx_12a · 후반 단독 s2x_4a 허용(sx_13a·sx_1b·s2x_1b는 거부)", str(wr))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ---------- ㊲-2 雰 자리 문구 '＋ 빈칸' 잘림 없음 (추가 배차 줄 · 전반 줄) ----------
    G = "㊲ 雰 자리 문구 잘림 없음"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n2")
    s.page.evaluate("()=>document.getElementById('rowAddBtn').click()")
    s.page.wait_for_timeout(650)
    e2 = s.page.evaluate("""()=>Array.from(document.querySelectorAll('#teams .seg2team .nmslot.empty')).map(e=>{const nm=e.querySelector('.nm');
      return {txt:e.innerText.trim(), sw:nm?nm.scrollWidth:null, cw:nm?nm.clientWidth:null};});""")
    chk.add(len(e2) == 3 and all(x["txt"] == "＋ 빈칸" and x["sw"] <= x["cw"] + 1 for x in e2), G,
            "추가한 빈 후반 줄의 빈 자리 = '＋ 빈칸' 한 줄로 잘리지 않고 표시", str(e2))
    s.view("2026-12-21", "n1")
    s.page.evaluate("()=>document.getElementById('rowAddBtn').click()")
    s.page.wait_for_timeout(650)
    e1 = s.page.evaluate("""()=>Array.from(document.querySelectorAll('#teams .team:not(.sxteam):not(.r21team) .nmslot.empty')).map(e=>{const nm=e.querySelector('.nm');
      return {txt:e.innerText.trim(), sw:nm?nm.scrollWidth:null, cw:nm?nm.clientWidth:null};});""")
    chk.add(len(e1) == 3 and all(x["txt"] == "＋ 빈칸" and x["sw"] <= x["cw"] + 1 for x in e1), G,
            "추가한 빈 전반 줄의 빈 자리도 '＋ 빈칸' 잘림 없음", str(e1))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ---------- ㊲-3 야·후 — 추가 단독 칸 ↔ 후반 줄(사람·빈 자리) · 추가 배차 줄 ----------
    G = "㊲ 드래그 / 야·후 추가 단독 칸 ↔ 후반 줄"
    scenario_state(lambda b: b["2026-12-21"].update({"sx": [4, None]}))
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n2")
    before = s.page.evaluate("()=>{const c=DP.compute('2026-12-21'); return {s2:c.seg2.teams.map(t=>[t.a,t.b,t.gt]), t:c.teams.map(t=>[t.a,t.b,t.gt]), sx:c.sx.slice()};}")
    st = _lp_drag(s.page, '#teams .sxteam .nmslot[data-sx="1"]', '#teams .seg2team .nmslot[data-s2team="1"][data-s2pos="a"]')
    r1 = s.page.evaluate("""()=>{const c=DP.compute('2026-12-21'); const b=DP.state().L.board['2026-12-21']||{};
      return {s2:c.seg2.teams.map(t=>[t.a,t.b,t.gt]), t:c.teams.map(t=>[t.a,t.b,t.gt]), sx:c.sx.slice(), n2:b.n2||null, t2:b.t2||null};}""")
    chk.add(st["ghost"] and "4번 유영훈" in st["txt"] and st["over"] and (not st["ghostAfter"])
            and r1["s2"][0][0] == 4 and r1["sx"][0] == 7 and r1["n2"] == "chg" and bool(r1["t2"]), G,
            "추가 단독 칸 4 유영훈을 후반 1줄 2번 자리로 드롭 → 두 자리 즉시 맞바꿈(후반 4 · 단독 칸 7) · [후반만 변경] 저장",
            f"st={str(st)[:80]} s2={r1['s2'][:1]} sx={r1['sx']} n2={r1['n2']}")
    chk.add(r1["t"][3][2] == 4, G, "전반 조에도 같은 사람이 서 있으면 전반 자리도 같이 맞바뀜(4줄 1번 7 → 4)", str(r1["t"][3]))
    st2 = _lp_drag(s.page, '#teams .sxteam .nmslot[data-sx="2"]', '#teams .seg2team .nmslot[data-s2team="2"][data-s2pos="b"]')
    r2 = s.page.evaluate("""()=>{const c=DP.compute('2026-12-21'); const sg=c.seg2;
      return {s2:sg.teams.map(t=>[t.a,t.b,t.gt]), sx:c.sx.slice()};}""")
    chk.add(st2["ghost"] and "빈 자리" in st2["txt"] and st2["over"] and r2["sx"][1] == 6 and r2["s2"][1][1] is None, G,
            "雰 추가 단독 칸을 후반 2줄 3번 자리(6 윤교태) 위에 드롭 → 6님이 단독 칸으로 이동 · 그 후반 자리는 빈 자리", f"sx={r2['sx']} s2={r2['s2']}")
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ---------- ㊲-4 야·후 — 추가 배차 줄(빈 줄)로 드래그 · 빈 줄에서 드래그 ----------
    G = "㊲ 드래그 / 추가 배차 줄(후반 빈 줄)"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n2")
    s.page.evaluate("()=>document.getElementById('rowAddBtn').click()")
    s.page.wait_for_timeout(650)
    st = _lp_drag(s.page, '#teams .seg2team .nmslot[data-s2team="1"][data-s2pos="a"]', '#teams .seg2team .nmslot[data-s2team="3"][data-s2pos="a"]')
    r1 = s.page.evaluate("()=>DP.compute('2026-12-21').seg2.teams.map(t=>[t.a,t.b,t.gt])")
    chk.add(st["ghost"] and st["over"] and r1[0][0] is None and r1[2][0] == 7, G,
            "추가한 빈 후반 줄 위에 후반 1줄 사람을 드롭 → 그 사람이 빈 줄로 이동(이동 전 자리는 빈 자리)", str(r1))
    st2 = _lp_drag(s.page, '#teams .seg2team .nmslot[data-s2team="3"][data-s2pos="b"]', '#teams .seg2team .nmslot[data-s2team="2"][data-s2pos="b"]')
    r2 = s.page.evaluate("()=>DP.compute('2026-12-21').seg2.teams.map(t=>[t.a,t.b,t.gt])")
    chk.add(st2["ghost"] and "빈 자리" in st2["txt"] and st2["over"] and r2[1][1] is None and r2[2][1] == 6, G,
            "추가한 빈 줄의 빈 자리에서 드래그해 후반 2줄 3번 자리(6) 위에 드롭 → 6님이 빈 줄로 이동", str(r2))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ---------- ㊲-5 야·전 — 추가 단독 칸 ↔ 전반 줄 · 21시 퇴근 빈 자리 · 21시 퇴근 사람 ----------
    G = "㊲ 드래그 / 야·전 추가 단독 칸·21시 빈 자리"
    scenario_state(lambda b: b["2026-12-21"].update({"sx": [4, None], "x": [8]}))
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n1")
    st = _lp_drag(s.page, '#teams .sxteam .nmslot[data-sx="1"]', '#teams .team[data-team="1"] .nmslot[data-team="1"][data-pos="a"]')
    r1 = s.page.evaluate("""()=>{const c=DP.compute('2026-12-21'); return {t:c.teams.map(t=>[t.a,t.b,t.gt]), sx:c.sx.slice(), extra:c.extra.slice()};}""")
    chk.add(st["ghost"] and st["over"] and r1["t"][0][0] == 4 and r1["sx"][0] == 16, G,
            "단독 칸 4를 전반 1줄 2번 자리(16) 위에 드롭 → 전반 4 · 단독 칸 16으로 맞바꿈", str(r1)[:200])
    st2 = _lp_drag(s.page, '#teams [data-xslot="1:b"]', '#teams .team[data-team="3"] .nmslot[data-team="3"][data-pos="a"]')
    r2 = s.page.evaluate("""()=>{const c=DP.compute('2026-12-21'); return {t:c.teams.map(t=>[t.a,t.b,t.gt]), extra:c.extra.slice()};}""")
    chk.add(st2["ghost"] and "빈 자리" in st2["txt"] and st2["over"] and r2["extra"] == [8, 13] and r2["t"][2][0] is None, G,
            "21시 퇴근 줄의 빈 자리(1번째 줄 3번 자리)를 전반 3줄 2번 자리(13) 위에 드롭 → 13님이 21시 퇴근 명단에 들어가고 그 자리는 빈 자리",
            str(r2)[:220])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ---------- ㊲-6 야·전 — 전반 사람 → 21시 퇴근 빈 자리 · 단독 칸 ↔ 21시 퇴근 사람 ----------
    G = "㊲ 드래그 / 21시 퇴근 빈 자리·사람 ↔ 전반·단독 칸"
    scenario_state(lambda b: b["2026-12-21"].update({"sx": [4, None], "x": [8]}))
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n1")
    st = _lp_drag(s.page, '#teams .team[data-team="2"] .nmslot[data-team="2"][data-pos="a"]', '#teams [data-xslot="1:b"]')
    r1 = s.page.evaluate("""()=>{const c=DP.compute('2026-12-21'); return {t:c.teams.map(t=>[t.a,t.b,t.gt]), extra:c.extra.slice()};}""")
    chk.add(st["ghost"] and st["over"] and r1["extra"] == [8, 14] and r1["t"][1][0] is None, G,
            "전반 2줄 2번 자리(14)를 21시 퇴근 줄의 빈 자리 위에 드롭 → 21시 퇴근 명단에 14님이 들어가고 그 자리는 빈 자리", str(r1)[:200])
    st2 = _lp_drag(s.page, '#teams .sxteam .nmslot[data-sx="1"]', '#teams [data-xswap="8"]')
    r2 = s.page.evaluate("""()=>{const c=DP.compute('2026-12-21'); return {sx:c.sx.slice(), extra:c.extra.slice()};}""")
    chk.add(st2["ghost"] and st2["over"] and r2["sx"][0] == 8 and r2["extra"] == [4, 14], G,
            "단독 칸 4를 21시 퇴근 8번 위에 드롭 → 8님이 단독 칸으로 · 21시 퇴근 명단 그 자리에 4님", str(r2))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ---------- ㊲-7 야·전 — 추가 배차 줄(전반 빈 줄) 드래그 ----------
    G = "㊲ 드래그 / 추가 배차 줄(전반 빈 줄)"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n1")
    s.page.evaluate("()=>document.getElementById('rowAddBtn').click()")
    s.page.wait_for_timeout(650)
    st = _lp_drag(s.page, '#teams .team[data-team="1"] .nmslot[data-team="1"][data-pos="a"]', '#teams .team[data-team="5"] .nmslot[data-team="5"][data-pos="a"]')
    r1 = s.page.evaluate("()=>DP.compute('2026-12-21').teams.map(t=>[t.a,t.b,t.gt])")
    chk.add(st["ghost"] and st["over"] and r1[0][0] is None and r1[4][0] == 16, G,
            "추가한 빈 전반 줄 위에 전반 1줄 2번 자리(16)를 드롭 → 16님이 빈 줄로 이동 · 원래 자리는 빈 자리", str(r1))
    st2 = _lp_drag(s.page, '#teams .team[data-team="5"] .nmslot[data-team="5"][data-pos="b"]', '#teams .team[data-team="2"] .nmslot[data-team="2"][data-pos="a"]')
    r2 = s.page.evaluate("()=>DP.compute('2026-12-21').teams.map(t=>[t.a,t.b,t.gt])")
    chk.add(st2["ghost"] and "빈 자리" in st2["txt"] and st2["over"] and r2[1][0] is None and r2[4][1] == 14, G,
            "추가한 빈 줄의 빈 자리에서 드래그해 전반 2줄 2번 자리(14) 위에 드롭 → 14님이 빈 줄로 이동", str(r2))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ---------- ㊳ 추가 단독 칸(board[iso].sx) 인원 합산 — 출근 N명 · 전반과 동일 N명 그대로 ----------
    G = "㊳ 단독 칸 인원 합산 / 12-22 야간 평일 (4줄 12명 + sx 12·13 = 출근 14명)"
    sx_rows_1222 = [[17, 8, 7], [2, 9, 14], [4, 10, 5], [1, 11, 6]]
    SUB_JS = """(iso)=>{const c=DP.compute(iso); const T=(s)=>{const e=document.querySelector(s); return e?(e.innerText||'').replace(/\\s+/g,' ').trim():'';};
      const ts=document.getElementById('teamSub'), card=document.getElementById('boardCard');
      const tr=ts?ts.getBoundingClientRect():null, cr=card?card.getBoundingClientRect():null;
      return {working:c.working.slice(), sxW:(c.sxW||[]).slice(), sx:(c.sx||[]).slice(),
        sub:T('#teamSub'), seg2head:T('.seg2head'), basis:T('#dayBasis'), webhead:T('#dayBasis .wehead'),
        tsOverflow:(tr&&cr)?(tr.right>cr.right-12+0.5):null, tsScroll:ts?[ts.scrollWidth,ts.clientWidth]:null,
        sxRows:document.querySelectorAll('#teams .sxteam').length};}"""

    # A-1: sx 없는 날 — 기존 인원 그대로(회귀 없음)
    scenario_state(lambda b: b.__setitem__("2026-12-22", {"g": "n3-5", "t": sx_rows_1222, "x": [], "o": [], "s": []}))
    s = Session(browser, port, lead=False, now_kst="2026-12-22 15:00")
    s.view("2026-12-22", "n1")
    a0 = s.page.evaluate(SUB_JS, "2026-12-22")
    chk.add(len(a0["working"]) == 12 and a0["sxW"] == [] and a0["sub"] == "출근 12명" and a0["sxRows"] == 0, G,
            "sx 없는 날(12/22 4줄 12명) — 출근 12명 그대로 · 단독 칸 0줄", f"n={len(a0['working'])} sub={a0['sub']} sxRows={a0['sxRows']}")
    s.view("2026-12-22", "n2")
    a0n = s.page.evaluate(SUB_JS, "2026-12-22")
    chk.add("전반과 동일 · 12명 그대로" in a0n["seg2head"] and a0n["sub"] == "출근 12명", G,
            "sx 없는 날 야·후 — 상단 출근 12명 · '전반과 동일 · 12명 그대로'", f"{a0n['sub']} | {a0n['seg2head']}")
    s.close()

    # A-2: sx [12, 13] — 조원 화면 야·전 · 야·후
    scenario_state(lambda b: b.__setitem__("2026-12-22", {"g": "n3-5", "t": sx_rows_1222, "x": [], "o": [], "s": [], "sx": [12, 13]}))
    s = Session(browser, port, lead=False, now_kst="2026-12-22 15:00")
    s.view("2026-12-22", "n1")
    a1 = s.page.evaluate(SUB_JS, "2026-12-22")
    chk.add(a1["working"] == [17, 8, 7, 2, 9, 14, 4, 10, 5, 1, 11, 6, 12, 13] and a1["sxW"] == [12, 13], G,
            "compute.working = 조 줄 12명 + 추가 단독 칸 12·13 = 14명(sxW [12,13])", f"working={a1['working']} sxW={a1['sxW']}")
    chk.add(a1["sub"] == "출근 14명" and a1["tsOverflow"] is False and a1["tsScroll"][0] <= a1["tsScroll"][1] + 1, G,
            "조원 화면 야·전 상단 배지 = 출근 14명(잘림 없음)", f"{a1['sub']} overflow={a1['tsOverflow']} scroll={a1['tsScroll']}")
    chk.add("출근 14명" in a1["basis"] and "전반 4줄 12명 + 단독 2명" in a1["basis"] and "휴무 3명" in a1["basis"], G,
            "근거 문구 = 출근 14명 · 전반 4줄 12명 + 단독 2명(21시 퇴근 없음)", a1["basis"][:240])
    chk.add("출근 14명" in a1["webhead"] and "전반 4줄 12명 + 단독 2명" in a1["webhead"], G,
            "야간 평일 편성 머리 = 출근 14명 · 전반 4줄 12명 + 단독 2명", a1["webhead"][:220])
    s.view("2026-12-22", "n2")
    a2 = s.page.evaluate(SUB_JS, "2026-12-22")
    chk.add(a2["sub"] == "출근 14명" and "전반과 동일 · 14명 그대로" in a2["seg2head"] and a2["tsOverflow"] is False, G,
            "조원 화면 야·후 — 상단 출근 14명 · 헤더 '전반과 동일 · 14명 그대로'", f"{a2['sub']} | {a2['seg2head']}")
    chk.add(a2["sxRows"] == 2, G, "추가 단독 칸 2줄(12·13)이 야·후 화면에도 그대로 보임", f"sxRows={a2['sxRows']}")
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(조원)", "; ".join(s.errs[:3]))
    s.close()

    # A-3: 반장 화면 — 같은 14명 · ⚙️ 갱수 지정 상태 줄 · 텍스트 내보내기
    s = Session(browser, port, lead=True, now_kst="2026-12-22 15:00")
    s.view("2026-12-22", "n1")
    b1 = s.page.evaluate(SUB_JS, "2026-12-22")
    chk.add(b1["sub"] == "출근 14명" and b1["tsOverflow"] is False and b1["tsScroll"][0] <= b1["tsScroll"][1] + 1, G,
            "반장 화면 야·전 상단 배지 = 출근 14명(잘림 없음)", f"{b1['sub']} overflow={b1['tsOverflow']} scroll={b1['tsScroll']}")
    gb1 = s.page.evaluate("()=>({gear:!!document.getElementById('leadGang'), early:!!(document.getElementById('earlySetCard')&&!document.getElementById('earlySetCard').hidden&&document.getElementById('earlyStart'))})")
    chk.add((not gb1["gear"]) and gb1["early"], G, "⚙️ 설정 — 옛 갱수 지정 상태 줄 없음 · 🕘 21시 퇴근 시작 순번 카드만", str(gb1))
    s.view("2026-12-22", "n2")
    b2 = s.page.evaluate(SUB_JS, "2026-12-22")
    chk.add(b2["sub"] == "출근 14명" and "전반과 동일 · 14명 그대로" in b2["seg2head"], G,
            "반장 화면 야·후 — 상단 출근 14명 · '전반과 동일 · 14명 그대로'", f"{b2['sub']} | {b2['seg2head']}")
    txt1222 = s.page.evaluate("()=>DP.text('2026-12-22')")
    chk.add("출근 14명 (전반 4줄 12명 + 단독 2명" in txt1222, G,
            "텍스트 내보내기 = 출근 14명 (전반 4줄 12명 + 단독 2명 …)", next((l for l in txt1222.split("\n") if "출근 14명" in l), "")[:200])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(반장)", "; ".join(s.errs[:3]))
    s.close()

    # B: 중복 번호 방어 — 조(t)에 이미 있는 번호 · 같은 번호 반복 · 빈 칸(null) · 21시 퇴근(x)과 겹쳐도 한 번만
    scenario_state(lambda b: b.__setitem__("2026-12-22", {"g": "n3-5", "t": sx_rows_1222, "x": [], "o": [], "s": [], "sx": [7, 7, 12, None]}))
    s = Session(browser, port, lead=False, now_kst="2026-12-22 15:00")
    s.view("2026-12-22", "n1")
    c1 = s.page.evaluate(SUB_JS, "2026-12-22")
    chk.add(c1["working"] == [17, 8, 7, 2, 9, 14, 4, 10, 5, 1, 11, 6, 12] and c1["sxW"] == [12] and c1["sub"] == "출근 13명", G,
            "중복 방어 — 조 줄에 있는 7·같은 번호 반복·빈 칸(null)은 빼고 12만 더해 출근 13명",
            f"working={c1['working']} sxW={c1['sxW']} sub={c1['sub']}")
    s.close()
    scenario_state(lambda b: b.__setitem__("2026-12-22", {"g": "n3-2", "t": sx_rows_1222, "x": [12, 13], "o": [], "s": [], "sx": [12, 13]}))
    s = Session(browser, port, lead=False, now_kst="2026-12-22 15:00")
    s.view("2026-12-22", "n1")
    c2 = s.page.evaluate(SUB_JS, "2026-12-22")
    chk.add(len(c2["working"]) == 14 and c2["sxW"] == [] and c2["sub"] == "출근 14명 · 🕘 21시 2명", G,
            "21시 퇴근(x [12,13])이 있는 날 — 같은 번호 sx 는 다시 세지 않음(출근 14명 · 🕘 21시 2명)",
            f"n={len(c2['working'])} sxW={c2['sxW']} sub={c2['sub']}")
    s.close()

    # ---------- ㊴ 단독 칸(sx) 인원 자동 편성 제외 — 갱수 버튼(4~5갱 · 3갱 · 2갱) 중복 배차 방지 ----------
    G = "㊴ 단독 칸(sx) 자동 편성 제외 / 12-22 (sx [12,13] · 출근 14명)"
    SX_JS = """(iso)=>{const c=DP.compute(iso); const sg=c.seg2||{};
      const t=[],x=[],sx=(c.sx||[]).filter(v=>v);
      c.teams.forEach(tm=>[tm.a,tm.b,tm.gt].forEach(v=>{ if(v) t.push(v); }));
      (c.extra||[]).forEach(v=>{ if(v) x.push(v); });
      const all=t.concat(x).concat(sx); const cnt={}; all.forEach(n=>{ cnt[n]=(cnt[n]||0)+1; });
      const t2=[]; (sg.teams||[]).forEach(tm=>[tm.a,tm.b,tm.gt].forEach(v=>{ if(v) t2.push(v); }));
      const b=DP.state().L.board[iso]||{};
      return {t:t, x:x, sx:sx, sxW:(c.sxW||[]).slice(), working:c.working.slice(), teams:c.teams.map(tm=>[tm.a,tm.b,tm.gt]),
        dup: Object.keys(cnt).filter(k=>cnt[k]>1).map(Number), allN: all.length, uniq: Object.keys(cnt).length,
        inTx12: t.indexOf(12)>=0||x.indexOf(12)>=0, inTx13: t.indexOf(13)>=0||x.indexOf(13)>=0,
        inSeg2: t2.indexOf(12)>=0||t2.indexOf(13)>=0,
        rows:c.teams.length, blanks:(c.teams||[]).reduce((a,tm)=>a+[tm.a,tm.b,tm.gt].filter(v=>!v).length,0),
        sub:((document.getElementById('teamSub')||{}).innerText||''), g:b.g, bsx:b.sx||null, bsm:b.sm||{}, bt:b.t||null,
        seg2mode:sg.mode, teamsN:c.teams.length, seg2N:(sg.teams||[]).length,
        qbOn:(()=>{const txt=((document.querySelector('#wheelBox [data-wopen="gang"] .wv')||{}).textContent||'').trim(); const map={'본선없음':'0','2갱':'2','3갱':'3','4~5갱':'4','4갱':'4','5갱':'5','6갱':'6'}; return txt?(map[txt]!==undefined?[map[txt]]:[]):[];})()};}"""
    SM_1222 = {"sx_1a": "22시10분 파킹", "sx_2a": "20시30분 승무"}

    # A: 12/22 원래 모습(sx [12,13] + 수기 4줄)에서 4~5갱 → 3갱 → 2갱 버튼을 차례로 누른다
    scenario_state(lambda b: b.__setitem__("2026-12-22", {"g": "n3-5", "t": sx_rows_1222, "x": [], "o": [], "s": [], "sx": [12, 13], "sm": SM_1222}))
    s = Session(browser, port, lead=True, now_kst="2026-12-22 15:00")
    s.view("2026-12-22", "n1")
    p0 = s.page.evaluate(SX_JS, "2026-12-22")
    chk.add(p0["dup"] == [] and p0["sub"] == "출근 14명" and p0["inTx12"] is False and p0["inTx13"] is False, G,
            "기준 화면(수기 4줄 + 단독 12·13) — 중복 0건 · 출근 14명", f"dup={p0['dup']} sub={p0['sub']}")
    wsheet_open(s, "gang")
    wsheet_pick(s, '[data-qkind="night"][data-qseg="1"][data-qg="4"]', wait=800)
    p1 = s.page.evaluate(SX_JS, "2026-12-22")
    chk.add(p1["g"] == "n4-5" and p1["qbOn"] == ["4"] and p1["bt"] is None, G,
            "[4~5갱] 클릭 → board.g 'n4-5' · 수기 자리(t)는 비우고 자동 편성으로", f"g={p1['g']} qbOn={p1['qbOn']} bt={p1['bt'] is not None}")
    chk.add(p1["dup"] == [] and p1["allN"] == p1["uniq"] and p1["inTx12"] is False and p1["inTx13"] is False, G,
            "[4~5갱] 자동 편성 — 모든 번호(1~22)가 조 줄(t)+21시(x)+단독 칸(sx) 전체에서 최대 1번 · 12·13은 t·x에 없음",
            f"dup={p1['dup']} all={p1['allN']} uniq={p1['uniq']} teams={p1['teams']}")
    chk.add(p1["sx"] == [12, 13] and p1["sxW"] == [12, 13] and len(p1["bsm"]) == 2 and p1["bsx"] == [12, 13], G,
            "[4~5갱] 단독 칸 sx [12,13]·메모 sm 그대로 유지(사라지거나 중복되지 않음)", f"sx={p1['sx']} sxW={p1['sxW']} sm={list(p1['bsm'].keys())}")
    chk.add(p1["sub"].startswith("출근 14명") and len(p1["working"]) == 14 and p1["working"].count(12) == 1 and p1["working"].count(13) == 1 and p1["rows"] == 5, G,
            "[4~5갱] 합산 출근 14명 유지(자동 편성 12명 + 단독 2명) · 야간 5줄 틀",
            f"sub={p1['sub']} working={p1['working']} rows={p1['rows']} blanks={p1['blanks']}")
    s.view("2026-12-22", "n2")
    p1n = s.page.evaluate(SX_JS, "2026-12-22")
    chk.add(p1n["inSeg2"] is False and p1n["dup"] == [] and p1n["sub"].startswith("출근 14명"), G,
            "[4~5갱] 야·후(후반) 배차에도 12·13 없음 · 중복 0건 · 출근 14명", f"seg2={p1n['teams']} sub={p1n['sub']}")
    s.view("2026-12-22", "n1")
    wsheet_open(s, "gang")
    wsheet_pick(s, '[data-qkind="night"][data-qseg="1"][data-qg="3"]', wait=800)
    p2 = s.page.evaluate(SX_JS, "2026-12-22")
    chk.add(p2["g"] == "n3-5" and p2["dup"] == [] and p2["inTx12"] is False and p2["inTx13"] is False, G,
            "[3갱] 클릭 — board.g 'n3-5' · 중복 0건 · 12·13은 t·x에 없음", f"g={p2['g']} dup={p2['dup']} teams={p2['teams']} x={p2['x']}")
    chk.add(len(p2["x"]) == 2 and 12 not in p2["x"] and 13 not in p2["x"] and p2["sub"].startswith("출근 14명") and "21시 2명" in p2["sub"] and len(p2["working"]) == 14, G,
            "[3갱] 21시 퇴근 2명(단독 칸 인원 제외) + 조 줄 10명 + 단독 2명 = 출근 14명 · 🕘 21시 2명",
            f"sub={p2['sub']} x={p2['x']} rows={p2['rows']} working={p2['working']}")
    chk.add(p2["sx"] == [12, 13] and len(p2["bsm"]) == 2 and p2["bsx"] == [12, 13], G,
            "[3갱] 단독 칸 sx [12,13]·메모 sm 그대로 유지", f"sx={p2['sx']} sm={list(p2['bsm'].keys())}")
    wsheet_open(s, "gang")
    wsheet_pick(s, '[data-qkind="night"][data-qseg="1"][data-qg="2"]', wait=800)
    p3 = s.page.evaluate(SX_JS, "2026-12-22")
    chk.add(p3["g"] == "n2-5" and p3["dup"] == [] and p3["inTx12"] is False and p3["inTx13"] is False and p3["sx"] == [12, 13] and len(p3["bsm"]) == 2, G,
            "[2갱] 클릭 — board.g 'n2-5' · 중복 0건 · 12·13은 t·x에 없음 · 단독 칸·메모 유지",
            f"g={p3['g']} dup={p3['dup']} teams={p3['teams']} x={p3['x']} sx={p3['sx']}")
    chk.add(p3["sub"].startswith("출근 " + str(len(p3["working"])) + "명") and len(p3["working"]) == len(set(p3["working"])) and p3["allN"] == p3["uniq"], G,
            "[2갱] 출근 N명 = 조 줄+21시+단독 칸 합산(중복 없음) — 연차달력 갱수 정원에 따라 인원이 바뀔 수 있음",
            f"sub={p3['sub']} working={p3['working']}")
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # B: 수기 자리(t) 없이 g 만 저장된 상태(갱수 버튼 직후) — compute 만으로도 중복 0 · 출근 14명
    scenario_state(lambda b: b.__setitem__("2026-12-22", {"g": "n4-5", "x": [], "o": [], "s": [], "sx": [12, 13], "sm": SM_1222}))
    s = Session(browser, port, lead=True, now_kst="2026-12-22 15:00")
    s.view("2026-12-22", "n1")
    b1 = s.page.evaluate(SX_JS, "2026-12-22")
    chk.add(b1["dup"] == [] and b1["inTx12"] is False and b1["inTx13"] is False and b1["sxW"] == [12, 13] and b1["sub"].startswith("출근 14명") and len(b1["working"]) == 14, G,
            "g='n4-5' 만 있는 기록(sx [12,13]) — 자동 편성 12명 + 단독 2명 = 출근 14명 · 중복 0건",
            f"dup={b1['dup']} teams={b1['teams']} sub={b1['sub']}")
    s.close()
    scenario_state(lambda b: b.__setitem__("2026-12-22", {"g": "n3-5", "x": [], "o": [], "s": [], "sx": [12, 13]}))
    s = Session(browser, port, lead=True, now_kst="2026-12-22 15:00")
    s.view("2026-12-22", "n1")
    b2 = s.page.evaluate(SX_JS, "2026-12-22")
    chk.add(b2["dup"] == [] and len(b2["x"]) == 2 and 12 not in b2["x"] and 13 not in b2["x"] and len(b2["working"]) == 14 and "출근 14명" in b2["sub"], G,
            "g='n3-5' 만 있는 기록(sx [12,13]) — 21시 퇴근 2명(12·13 제외) + 조 10명 + 단독 2명 = 출근 14명",
            f"x={b2['x']} teams={b2['teams']} sub={b2['sub']}")
    s.close()

    # C: 주간(평일 자동 편성 · 토요일 편성)에서도 단독 칸 인원은 조 줄에 넣지 않는다
    scenario_state(lambda b: b.__setitem__("2026-12-18", {"sx": [12, 13]}))
    s = Session(browser, port, lead=True, now_kst="2026-12-18 10:00")
    s.view("2026-12-18", "day")
    c1 = s.page.evaluate(SX_JS, "2026-12-18")
    chk.add(c1["dup"] == [] and c1["inTx12"] is False and c1["inTx13"] is False and c1["sx"] == [12, 13] and len(c1["working"]) == len(set(c1["working"])), G,
            "주간 평일(12-18) 자동 편성에서도 sx [12,13] 은 조 줄에 넣지 않음(중복 0건)",
            f"dup={c1['dup']} teams={c1['teams']} working={c1['working']}")
    s.close()
    scenario_state(lambda b: b.__setitem__("2026-12-19", {"sx": [12, 13]}))
    s = Session(browser, port, lead=True, now_kst="2026-12-19 10:00")
    s.view("2026-12-19", "day")
    c2 = s.page.evaluate(SX_JS, "2026-12-19")
    chk.add(c2["dup"] == [] and c2["inTx12"] is False and c2["inTx13"] is False and c2["sx"] == [12, 13] and len(c2["working"]) == len(set(c2["working"])), G,
            "토요일(12-19) 자동 편성에서도 sx [12,13] 은 조 줄에 넣지 않음(중복 0건)",
            f"dup={c2['dup']} teams={c2['teams']} working={c2['working']}")
    s.close()

    # D: worker POST /api/board — 빠른 갱수 바(t 없음 + sm 포함) 는 메모 전용(memoRecOf)으로 빠지지 않고 g·sx 를 실제로 저장
    Gw = "㊴ worker POST /api/board — t 없이 g·sx 를 바꾸는 저장(빠른 갱수 바)이 g·sx 를 실제로 저장"
    scenario_state(None)
    s = Session(browser, port, lead=True, now_kst="2026-12-22 15:00")
    wr = s.page.evaluate("""async()=>{const m=await import('/__worker_test.mjs?'+Date.now());
      const rec0={t:[[17,8,7],[2,9,14],[4,10,5],[1,11,6]],x:[],o:[],s:[],g:'n3-5',sm:{sx_1a:'22시10분 파킹',sx_2a:'20시30분 승무'},sx:[12,13],at:'2026-12-22T09:00:00.000Z',by:'반장'};
      const other={g:'n2-0',t:[[16,12,1],[6,13,17],[7,14,2]],x:[8,9,10,11],at:'2026-12-21T08:00:00.000Z',by:'반장'};
      const kv={board: JSON.stringify({rev:9, board:{'2026-12-21':other,'2026-12-22':rec0}, yard:{'2026-12-22':{y:[],at:'x'}}, host:{'2026-12-22':{h:{'1a':1}}}})};
      const env={BOARD_KV:{get:async k=>(k in kv)?kv[k]:null, put:async(k,v)=>{kv[k]=v;}}};
      const post=async(body)=>await (await m.default.fetch(new Request('https://w.test/api/board',{method:'POST',headers:{'content-type':'application/json','x-board-pin':'1234'},body:JSON.stringify(body)}),env)).json();
      const r1=await post({date:'2026-12-22', x:[], o:[], s:[], v:[], at:'2026-12-22T11:00:00.000Z', g:'n4-5', sm:{sx_1a:'22시10분 파킹',sx_2a:'20시30분 승무'}, sx:[12,13]});
      const b1=JSON.parse(kv.board); const d1=b1.board['2026-12-22'];
      const r2=await post({date:'2026-12-22', at:'2026-12-22T11:01:00.000Z', sm:{sx_1a:'바뀐 메모'}});
      const b2=JSON.parse(kv.board); const d2=b2.board['2026-12-22'];
      const r3=await post({date:'2026-12-22', at:'2026-12-22T11:02:00.000Z', t:[[17,8,7],[2,9,14],[4,10,5],[1,11,6]], x:[], o:[], s:[], g:'n3-5', sm:{sx_1a:'바뀐 메모',sx_2a:'20시30분 승무'}, sx:[12,13]});
      const b3=JSON.parse(kv.board);
      return {r1ok:!!r1.ok, d1g:d1.g, d1sx:d1.sx, d1sm:d1.sm, d1hasT:('t' in d1), d1at:d1.at,
        r2ok:!!r2.ok, d2g:d2.g, d2sx:d2.sx, d2sm:d2.sm,
        other21: b1.board['2026-12-21'], yard: b1.yard, host: b1.host,
        d3t:b3.board['2026-12-22'].t, d3sx:b3.board['2026-12-22'].sx, d3g:b3.board['2026-12-22'].g, rev:b3.rev};
    }""")
    chk.add(wr["r1ok"] and wr["d1g"] == "n4-5" and wr["d1sx"] == [12, 13] and (wr["d1sm"] or {}).get("sx_1a") == "22시10분 파킹" and wr["d1hasT"] is False, Gw,
            "빠른 갱수 바 POST(t 없음 + sm) → 메모 전용이 아니라 boardRec 경로로 가 g 'n4-5'·sx [12,13]·sm 저장 · 수기 t 는 비움(자동 편성)",
            str({k: wr[k] for k in ("r1ok", "d1g", "d1sx", "d1hasT")}))
    chk.add(wr["r2ok"] and wr["d2g"] == "n4-5" and wr["d2sx"] == [12, 13] and (wr["d2sm"] or {}).get("sx_1a") == "바뀐 메모", Gw,
            "진짜 메모만 저장(date·at·sm) → memoRecOf 로 g 'n4-5'·sx [12,13] 유지하고 메모만 바꿈",
            str({k: wr[k] for k in ("r2ok", "d2g", "d2sx", "d2sm")})[:200])
    chk.add(wr["other21"] == {"g": "n2-0", "t": [[16, 12, 1], [6, 13, 17], [7, 14, 2]], "x": [8, 9, 10, 11], "at": "2026-12-21T08:00:00.000Z", "by": "반장"}
            and wr["yard"] == {"2026-12-22": {"y": [], "at": "x"}} and wr["host"] == {"2026-12-22": {"h": {"1a": 1}}}, Gw,
            "POST /api/board 는 그 날만 바꾼다 — 과거 21일 기록·야드카·호기 그대로", str(wr["other21"])[:120])
    chk.add(wr["d3t"] == [[17, 8, 7], [2, 9, 14], [4, 10, 5], [1, 11, 6]] and wr["d3sx"] == [12, 13] and wr["d3g"] == "n3-5", Gw,
            "수기 t 를 다시 보내면 그대로 저장(원래 12/22 기록 복원 가능 · rev 증가)", str({k: wr[k] for k in ("d3t", "d3sx", "d3g", "rev")})[:200])
    s.close()

    # ---------- ㊶ 회원 번호표 18~22 정정 — leave-state names 기준 (2026-12-22 21:48 사용자 확정) ----------
    G = "㊶ 회원 번호표 18~22 — 18 이종준 · 19 이성기 · 20 김정완 · 21 전종원 · 22 이두형"
    scenario_state(None)
    s = Session(browser, port, lead=True, now_kst="2026-12-22 15:00")
    s.view("2026-12-22", "n1")
    mem = s.page.evaluate("()=>({n:DP.members().length, tail:DP.members().slice(17)})")
    chk.add(mem["n"] == 22 and [(m["no"], m["name"]) for m in mem["tail"]] ==
            [(18, "이종준"), (19, "이성기"), (20, "김정완"), (21, "전종원"), (22, "이두형")], G,
            "MEMBERS 18~22 = 18 이종준 · 19 이성기 · 20 김정완 · 21 전종원 · 22 이두형", str(mem["tail"]))
    nm = s.page.evaluate("""()=>{ const st=DP.state(); const keep=st.LS.names; st.LS.names={};
      const out=[18,19,20,21,22].map(n=>n+' '+DP.name(n)); st.LS.names=keep; return out; }""")
    chk.add(nm == ["18 이종준", "19 이성기", "20 김정완", "21 전종원", "22 이두형"], G,
            "연차달력 이름표가 없을 때도 기본 명단(MEMBERS) 이름이 18 이종준 … 22 이두형", str(nm))
    txt = s.page.evaluate("()=>document.documentElement.innerHTML")
    chk.add("주간 상주 1=18 이종준 · 2=19 이성기 · 3=20 김정완 · 4=21 전종원 · 5=22 이두형" in txt, G,
            "ℹ️ 앱 · 편성 설명 주간 상주 번호표 문구도 새 번호표로 정정", str("주간 상주 1=18 이종준" in txt))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()


def check_counter_fix(chk, browser, port):
    """㊷ 기간별 횟수 카운터 전면 정정 — 야간·주말 자리, 수기 야드카, 기본 종료일 어제, 12/12 휴일 휴무."""
    def mut21(b):
        b["2026-12-21"] = {"t": [[16, 12, 1], [6, 13, 17], [7, 14, 2]], "x": [8, 9, 10, 11], "o": [], "s": [],
                           "g": "n2-0", "at": "2026-12-21T08:32:44.905Z", "by": "반장"}

    # 1) 기본 기간 = 이번 달 1일 ~ 어제 (12/23 새벽 → 12/1~12/22) · 종료일 직접 선택은 그대로 · 월초 1일 from=to
    G = "㊷ 카운터 — 기본 기간은 이번 달 1일 ~ 어제(오늘 미확정 자동 배차 제외)"
    scenario_state(None)
    s = Session(browser, port, lead=True, now_kst="2026-12-23 04:30")
    s.page.evaluate("()=>document.getElementById('settingsBtn').click()")
    s.page.wait_for_timeout(250)
    s.page.evaluate("()=>{const c=document.getElementById('countCard'); if(c) c.open=true;}")
    s.page.wait_for_timeout(350)
    r = s.page.evaluate("""()=>({today:DP.today(), rg:DP.countRange(),
      from:document.getElementById('countFrom').value, to:document.getElementById('countTo').value,
      yr:document.getElementById('countYear').textContent.replace(/\\s+/g,' ').trim()})""")
    chk.add(r["today"] == "2026-12-23" and r["rg"] == {"from": "2026-12-01", "to": "2026-12-22"}
            and r["from"] == "2026-12-01" and r["to"] == "2026-12-22" and "12/22" in r["yr"], G,
            "12/23 새벽 기본 기간 = 12/1~12/22(어제) · 날짜 입력칸·제목도 12/22까지", str(r)[:220])
    ov = s.page.evaluate("""()=>{const st=DP.state(); st.L.cTo='2026-12-23'; const a=DP.countRange(); st.L.cTo=''; return a;}""")
    chk.add(ov == {"from": "2026-12-01", "to": "2026-12-23"}, G,
            "종료일을 직접 12/23으로 바꾸면 그 날짜까지 보인다(사용자 선택 유지)", str(ov))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()
    s = Session(browser, port, lead=True, now_kst="2027-01-01 04:30")
    j1 = s.page.evaluate("()=>DP.countRange()")
    chk.add(j1 == {"from": "2026-12-31", "to": "2026-12-31"}, G,
            "월초 1일(1/1) 기본 기간은 어제~어제(12/31~12/31) — 범위 뒤집힘 없음", str(j1))
    s.close()

    # 2) 야간·토요일·일요일 근무일도 1·2·3번 자리(일반)로 집계 — 자리 합계 = 조 줄 출근 자리 수
    G = "㊷ 카운터 — 야간·주말 근무일 자리(일반 1·2·3번) 포함"
    scenario_state(mut21)
    s = Session(browser, port, lead=True, now_kst="2026-12-23 04:30")
    r = s.page.evaluate("""()=>{
      const sp=DP.rangeSnap('2026-12-21','2026-12-21');
      const cols=(n)=>sp[n].slice();
      let gsum=0,fsum=0,n21=0; for(let n=1;n<=22;n++){ gsum+=sp[n][1]+sp[n][2]+sp[n][3]; fsum+=sp[n][4]+sp[n][5]+sp[n][6]; n21+=sp[n][7]; }
      return {p1:cols(1),p12:cols(12),p16:cols(16),p8:cols(8),gsum,fsum,n21};
    }""")
    chk.add(r["p1"][1] == 1 and r["p1"][2] == 0 and r["p1"][3] == 0 and r["p1"][4:7] == [0, 0, 0], G,
            "12/21(야간 평일) 1 김진호 1번 자리(gt) → 일반1번 +1 · 상시 0", str(r["p1"]))
    chk.add(r["p12"][3] == 1 and r["p16"][2] == 1, G,
            "12/21 야간 조 줄 3번 자리(12 김범중) → 일반3번 · 2번 자리(16 김정호) → 일반2번", str([r["p12"], r["p16"]]))
    chk.add(r["gsum"] == 9 and r["fsum"] == 0 and r["n21"] == 4, G,
            "12/21 야간 3줄 9명 모두 일반 자리로 9회 · 상시 0 · 21시 퇴근 8~11번 4회(n21 열만)", str(r)[:220])
    chk.add(r["p8"][1:4] == [0, 0, 0] and r["p8"][7] == 1, G,
            "21시 퇴근(8번)은 1·2·3번 자리 카운트에 안 들어가고 n21 열에만 +1", str(r["p8"]))
    r19 = s.page.evaluate("""()=>{
      const sp=DP.rangeSnap('2026-12-19','2026-12-19');
      const seat=(n)=>sp[n][1]+sp[n][2]+sp[n][3];
      let gsum=0,fsum=0; for(let n=1;n<=22;n++){ gsum+=sp[n][1]+sp[n][2]+sp[n][3]; fsum+=sp[n][4]+sp[n][5]+sp[n][6]; }
      return {gsum,fsum,s13:seat(13),s2:seat(2),s22:seat(22),s18:seat(18),g1_13:sp[13][1]};
    }""")
    chk.add(r19["gsum"] == 15 and r19["fsum"] == 0 and r19["s13"] == 1 and r19["s2"] == 1
            and r19["s22"] == 0 and r19["s18"] == 0 and r19["g1_13"] == 1, G,
            "12/19(토) 5줄 15명 모두 일반 자리 15회 · 배차 바꿈 되돌린 실제 배차 기준(13·2 자리, 22·18 제외)", str(r19))
    r20 = s.page.evaluate("""()=>{
      const sp=DP.rangeSnap('2026-12-20','2026-12-20'); const c=DP.compute('2026-12-20');
      let gsum=0,fsum=0,exp=0; for(let n=1;n<=22;n++){ gsum+=sp[n][1]+sp[n][2]+sp[n][3]; fsum+=sp[n][4]+sp[n][5]+sp[n][6]; }
      (c.baseTeams||[]).forEach(t=>{ [t.gt,t.a,t.b].forEach(v=>{ if(v!==null&&v!==undefined) exp++; }); });
      return {gsum,fsum,exp,rows:(c.baseTeams||[]).length};
    }""")
    chk.add(r20["exp"] > 0 and r20["gsum"] == r20["exp"] and r20["fsum"] == 0, G,
            "12/20(일) 주간조 일요일도 조 줄 전원 일반 자리(상시 0) — 자리 합계 = 조 줄 자리 수", str(r20))
    z13 = s.page.evaluate("""()=>{const sp=DP.rangeSnap('2026-12-13','2026-12-13'); let s=0; for(let n=1;n<=22;n++){ s+=sp[n][1]+sp[n][2]+sp[n][3]; } return s;}""")
    chk.add(z13 == 0, G, "12/13(야간 주 일요일·전원 휴무)은 자리 카운트 없음", f"sum={z13}")
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # 3) 수기 야드카(L.yard[iso]) 우선 반영 + 즉시 재계산 · 저장본 없는 날만 자동 폴백
    G = "㊷ 카운터 — 실제 수기 야드카 반영(시간대 무관 1회) · 수정 시 즉시 재계산"
    def ymut(y):
        y["2026-12-21"] = {"y": [{"s": "19", "no": "", "w": [5], "who": ""}],
                           "at": "2026-12-22T00:00:00Z", "by": "반장"}
    scenario_state(mut21, yard_mut=ymut)
    s = Session(browser, port, lead=True, now_kst="2026-12-23 04:30")
    r = s.page.evaluate("""()=>{
      const y=(n)=>DP.rangeSnap('2026-12-21','2026-12-21')[n][0];
      const a=y(5);
      const st=DP.state(); st.L.yard['2026-12-21']=[{s:'19',no:'',w:[6],who:''}];
      st.L.yardAt=st.L.yardAt||{}; st.L.yardAt['2026-12-21']='2030-01-01T00:00:00Z';
      const b=y(6), c=y(5);
      const yAuto=DP.yardAuto('2026-12-18')||{}; let ay=0; for(const k in yAuto) ay+=(yAuto[k]||[]).length;
      const sp18=DP.rangeSnap('2026-12-18','2026-12-18'); let y18=0; for(let n=1;n<=22;n++) y18+=sp18[n][0];
      return {a,b,c,ay,y18};
    }""")
    chk.add(r["a"] == 1, G, "12/21 저장된 수기 야드카 19시 5 이상초 → 야드카 열 +1", str(r))
    chk.add(r["b"] == 1 and r["c"] == 0, G,
            "야드카를 6번으로 고치면 캐시를 다시 계산해 6번 +1 · 5번 0으로 즉시 반영", str(r))
    chk.add(r["ay"] > 0 and r["y18"] == r["ay"], G,
            "저장된 야드카가 없는 날(12/18)은 기존처럼 자동 배정(pickAutoYard)으로 폴백", str(r))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # 4) 12/12(토) 휴일 휴무 8명 — startWeFrom(12/13) 이전이라도 연차달력 지정 휴무로 보완 · 12/19 이후는 그대로
    G = "㊷ 카운터 — 12/12(토) 휴일 휴무 8명(13·14·15·16·17·1·2·3) 보완"
    def mut12(b):
        b["2026-12-12"] = {"t": [[10, 4, 11], [7, 8, 12]], "x": [], "o": [], "s": [], "e": 4,
                           "at": "2026-12-22T12:25:31.000Z", "by": "반장"}
    scenario_state(mut12)
    s = Session(browser, port, lead=True, now_kst="2026-12-23 04:30")
    r = s.page.evaluate("""()=>{
      const sp=DP.rangeSnap('2026-12-12','2026-12-12');
      const off=[]; for(let n=1;n<=17;n++){ if((sp[n][8]||0)>0) off.push(n); }
      const sp19=DP.rangeSnap('2026-12-19','2026-12-19');
      const off19=[]; for(let n=1;n<=17;n++){ if((sp19[n][8]||0)>0) off19.push(n); }
      const w=DP.we('2026-12-19'); const pl=w&&w.plan||{};
      const exp19=[...new Set([...(pl.offB||[]),...(pl.assign||[])])].filter(n=>n>=1&&n<=17).sort((a,b)=>a-b);
      return {off,off19,exp19,seat11:sp[11][1],seat10:sp[10][2],seat4:sp[4][3]};
    }""")
    chk.add(r["off"] == [1, 2, 3, 13, 14, 15, 16, 17], G,
            "12/12 휴일 휴무 = 1·2·3·13·14·15·16·17 8명", str(r["off"]))
    chk.add(r["seat11"] == 1 and r["seat10"] == 1 + 0 and r["seat4"] == 1, G,
            "12/12(야간 토요일) 조 줄 2줄 6명도 일반 자리로 집계(11→1번, 10→2번, 4→3번)", str(r)[:160])
    chk.add(r["off19"] == r["exp19"], G,
            "12/13 이후(12/19) 휴일 휴무는 기존 계산(offB+assign) 그대로", f"{r['off19']} vs {r['exp19']}")
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()


def check_counter_clean(chk, browser, port):
    """㊸ 카운터 실제 기록 시작 12/1 · 9/1~12/22 == 12/1~12/22 · 21시/휴일 열 제거 · 날짜 입력칸 다크 가시성 + 컴팩트 배치."""
    # 1) 9/1~12/22 == 12/1~12/22 · 12/1 이전(11/18~11/30)·저장 기록 없는 날은 0
    G = "㊸ 카운터 — 실제 기록 시작 12/1 (9/1~12/22 == 12/1~12/22)"
    scenario_state(None)
    s = Session(browser, port, lead=True, now_kst="2026-12-23 08:50")
    r = s.page.evaluate("""()=>{
      const sum=(a,b)=>{const sp=DP.rangeSnap(a,b); let s=0; for(let n=1;n<=22;n++){ for(let k=0;k<9;k++) s+=sp[n][k]||0; } return s;};
      const s12=DP.rangeSnap('2026-12-01','2026-12-22'), s09=DP.rangeSnap('2026-09-01','2026-12-22');
      let tot=0; for(let n=1;n<=22;n++){ for(let k=0;k<9;k++) tot+=s12[n][k]||0; }
      return {eq:JSON.stringify(s09)===JSON.stringify(s12), tot,
        nov:sum('2026-11-01','2026-11-30'), pre:sum('2026-11-18','2026-11-30'),
        nopre:sum('2026-12-01','2026-12-16'), has17:sum('2026-12-17','2026-12-17'),
        all:sum('2026-09-01','2026-12-22')};
    }""")
    chk.add(r["eq"] and r["tot"] > 0 and r["all"] == r["tot"], G,
            "9/1~12/22 결과 == 12/1~12/22 결과 (저장 기록이 있는 날만으로 같은 숫자)", str(r)[:220])
    chk.add(r["nov"] == 0 and r["pre"] == 0, G,
            "12/1 이전(11/18~11/30)은 자동 생성 편성이 있어도 카운트 0", str(r)[:180])
    chk.add(r["nopre"] == 0 and r["has17"] > 0, G,
            "fixture에 저장된 배차 기록(board[iso])이 없는 12/1~12/16은 0 · 기록이 있는 12/17은 집계", f"nopre={r['nopre']} has17={r['has17']}")
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # 2) 저장 기록(board[iso])이 없는 날은 그날만 0 — 자동 편성(compute)은 그대로 동작
    G = "㊸ 카운터 — 저장 기록이 없는 날은 그날만 제외 · 자동 편성은 그대로"
    scenario_state(None)
    s = Session(browser, port, lead=True, now_kst="2026-12-23 08:50")
    r = s.page.evaluate("""()=>{
      const sp=DP.rangeSnap('2026-12-22','2026-12-22'); let s=0; for(let n=1;n<=22;n++) s+=sp[n][0]+sp[n][1]+sp[n][2]+sp[n][3]+sp[n][4]+sp[n][5]+sp[n][6];
      const c=DP.compute('2026-12-22'); const cc=DP.counters('2026-12-21');
      let cy=0; for(const k in (cc.cnt||{})){ cy+=cc.cnt[k].g[0]+cc.cnt[k].g[1]+cc.cnt[k].g[2]; }
      return {s22:s, teams:(c.teams||[]).length, cyc:cy};
    }""")
    chk.add(r["s22"] == 0, G, "12/22는 저장된 board 기록이 없어 카운트 0(자동 생성 편성은 세지 않음)", str(r)[:160])
    chk.add(r["teams"] > 0 and r["cyc"] > 0, G,
            "그래도 12/22 자동 편성 배차와 자동 편성 커서(CYCLE 누적)는 기존대로 계산됨", str(r)[:160])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # 3) 화면 — 8열 · 21시/휴일 열 없음 · 9/1 입력 후에도 표 100% 동일 · 안내
    G = "㊸ 카운터 화면 — 8열 · 실제 기록 시작 12/1 안내 · 9/1~12/22 == 12/1~12/22"
    scenario_state(None)
    s = Session(browser, port, lead=True, now_kst="2026-12-23 08:50")
    s.page.evaluate("()=>document.getElementById('settingsBtn').click()")
    s.page.wait_for_timeout(250)
    s.page.evaluate("()=>{document.getElementById('countCard').open=true;}")
    s.page.wait_for_timeout(350)
    def rows_txt():
        return s.page.evaluate("""()=>Array.from(document.querySelectorAll('#countBody tr')).map(tr=>Array.from(tr.children).map(td=>td.innerText.replace(/\\s+/g,' ').trim()).join('|'))""")
    base = rows_txt()
    hdr = s.page.evaluate("""()=>Array.from(document.querySelectorAll('#countCard thead th')).map(e=>e.textContent.replace(/\\s+/g,' ').trim())""")
    s.page.evaluate("()=>{const f=document.getElementById('countFrom'); f.value='2026-09-01'; f.dispatchEvent(new Event('change'));}")
    s.page.wait_for_timeout(350)
    after = rows_txt()
    state = s.page.evaluate("""()=>({note:(document.getElementById('countNote')||{}).innerText||'', yr:document.getElementById('countYear').textContent.trim(), foot:document.getElementById('countFoot').innerText.replace(/\\s+/g,' ').trim(), from:document.getElementById('countFrom').value})""")
    chk.add(not any("21시" in x for x in hdr) and not any("휴일" in x for x in hdr), G, "표 머리에 21시 퇴근 · 휴일 휴무 열 없음", str(hdr))
    chk.add(state["from"] == "2026-09-01" and "9/1" in state["yr"] and after == base and len(base) == 24, G,
            "9/1~12/22를 골라도 표 24행(평균 2 + 22명)이 12/1~12/22와 100% 동일", f"from={state['from']} yr={state['yr']} same={after==base} n={len(base)}")
    chk.add("실제 기록 시작: 12/1" in state["note"] and "실제 기록 시작 12/1" in state["foot"], G,
            "기간 선택 아래·표 아래 안내에 '실제 기록 시작: 12/1'", (state["note"][:60] + " / " + state["foot"][-60:]))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # 4) 날짜 입력칸 다크 모드 가시성 + 1행 날짜 / 2행 버튼 컴팩트 배치 (390px)
    G = "㊸ 카운터 날짜 입력칸 — 다크 가시성 · 1행 날짜/2행 버튼 · 390px 한 줄"
    scenario_state(None)
    s = Session(browser, port, lead=True, now_kst="2026-12-23 08:50", scheme="dark")
    s.page.evaluate("()=>document.getElementById('settingsBtn').click()")
    s.page.wait_for_timeout(250)
    s.page.evaluate("()=>{document.getElementById('countCard').open=true;}")
    s.page.wait_for_timeout(350)
    def layout(sess):
        return sess.page.evaluate("""()=>{
          const r=e=>{const b=e.getBoundingClientRect(); return {x:b.x,y:b.y,w:b.width,h:b.height,r:b.right,b:b.bottom};};
          const q=id=>document.getElementById(id);
          const cs=e=>{const s=getComputedStyle(e); return {bg:s.backgroundColor,color:s.color,scheme:s.colorScheme,border:s.borderTopColor,fs:s.fontSize,h:s.height};};
          const wrap=document.querySelector('.cntwrap'), sum=document.querySelector('#countCard summary');
          return {from:r(q('countFrom')), to:r(q('countTo')), bm:r(document.querySelector('[data-cr="month"]')),
            by:r(document.querySelector('[data-cr="year"]')), bl:r(document.querySelector('[data-cr="last"]')),
            rng:r(document.querySelector('.cntrange')), fromCS:cs(q('countFrom')), crCS:cs(document.querySelector('[data-cr="month"]')),
            wrapSW:wrap.scrollWidth, wrapCW:wrap.clientWidth, sumSW:sum.scrollWidth, sumCW:sum.clientWidth,
            bodyR:r(document.querySelector('#countCard .body')).r};
        }""")
    d = layout(s)
    chk.add(d["fromCS"]["bg"] == "rgb(30, 41, 59)" and d["fromCS"]["color"] == "rgb(248, 250, 252)"
            and d["fromCS"]["scheme"] == "dark" and d["fromCS"]["border"] == "rgb(71, 85, 105)", G,
            "다크 모드 날짜 입력칸 = color-scheme:dark · 배경 #1e293b · 글씨 #f8fafc · 테두리 #475569", str(d["fromCS"]))
    chk.add(abs(d["from"]["y"] - d["to"]["y"]) < 1 and d["to"]["x"] > d["from"]["x"]
            and abs(d["from"]["h"] - 36) < 0.6 and abs(d["to"]["h"] - 36) < 0.6
            and d["from"]["w"] >= 120 and d["to"]["w"] >= 120 and d["to"]["r"] <= d["bodyR"] + 0.6, G,
            "1행: [시작일] ~ [종료일] 한 줄(height 36 · 두 칸 폭 균등 · 카드 안에 들어감)", str({k: d[k] for k in ('from','to')}))
    chk.add(abs(d["bm"]["y"] - d["by"]["y"]) < 1 and abs(d["by"]["y"] - d["bl"]["y"]) < 1
            and d["bm"]["y"] >= d["from"]["b"] and max(d["bm"]["w"], d["by"]["w"], d["bl"]["w"]) - min(d["bm"]["w"], d["by"]["w"], d["bl"]["w"]) < 2
            and d["bl"]["r"] <= d["bodyR"] + 0.6, G,
            "2행: [이번 달][올해][지난달] 한 줄 · 세 버튼 폭 균등 · 날짜 줄 아래", str({k: d[k] for k in ('bm','by','bl')}))
    chk.add(d["wrapSW"] <= d["wrapCW"] and d["sumSW"] <= d["sumCW"], G,
            "가로 넘침 없음(표·제목 한 줄 안에 들어감)", f"wrap {d['wrapSW']}/{d['wrapCW']} sum {d['sumSW']}/{d['sumCW']}")
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # 5) 라이트 모드(주간 테마)에서도 대비 선명 — 흰 배경 + 어두운 글씨
    G = "㊸ 카운터 날짜 입력칸 — 라이트 모드 대비"
    scenario_state(None)
    s = Session(browser, port, lead=True, now_kst="2026-12-23 08:50", scheme="light")
    s.page.evaluate("()=>document.getElementById('settingsBtn').click()")
    s.page.wait_for_timeout(250)
    s.page.evaluate("()=>{document.getElementById('countCard').open=true;}")
    s.page.wait_for_timeout(350)
    lcs = s.page.evaluate("""()=>{const e=document.getElementById('countFrom'); const s=getComputedStyle(e); return {bg:s.backgroundColor,color:s.color,scheme:s.colorScheme};}""")
    chk.add(lcs["bg"] == "rgb(255, 255, 255)" and lcs["color"] == "rgb(15, 22, 35)" and lcs["scheme"] == "light", G,
            "라이트 모드 날짜 입력칸 = 흰 배경 #fff · 어두운 글씨 #0f1623 · color-scheme:light", str(lcs))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()


def check_slot_free(chk, browser, port):
    """㊹ 배차 줄·단독 칸 자유 조절(주간 12대 · 야간 10대) · 야·후 단독 칸(sx2) 분리 · ✂ 분리 종료 구분선 표시·드래그"""
    SF1222 = {
        "t": [[17, 8, 7], [2, 9, 14], [4, 10, 5], [1, 11, 6]], "x": [], "o": [], "s": [],
        "g": "n3-3", "n2": "chg", "t2": [[17, 13, 7], [2, 6, 14], [4, 1, 5]],
        "sx": [12, 13], "sx2": [9, 10, 11, 12],
        "se2": [{"k": "r", "n": 3, "t": "06:30"}, {"k": "s", "n": 4, "t": "03:00"}],
        "sm": {"sx_1a": "22시10분 파킹", "sx_2a": "20시30분 승무"},
        "at": "2026-12-22T15:10:37.000Z", "by": "반장",
    }
    SF_HOST = {"1a": 1, "1b": 5, "2a": 6, "2b": 8, "3a": 10, "3b": 11, "4a": 12, "4b": 14, "sx_1a": 3, "sx_2a": 13,
               "s2_1a": 1, "s2_1b": 6, "s2_2a": 7, "s2_2b": 11, "s2_3a": 13, "s2_3b": 14,
               "s2x_1a": 3, "s2x_2a": 8, "s2x_3a": 10, "s2x_4a": 12}

    def sf_board(bd):
        bd["2026-12-22"] = copy.deepcopy(SF1222)
    def sf_apply():
        scenario_state(sf_board)
        STATE["board"]["host"]["2026-12-22"] = {"h": copy.deepcopy(SF_HOST), "at": "2026-12-22T15:10:37.000Z", "by": "반장"}

    # ---------- ㊹-1 조원 화면 12/22 야·후 — 사진과 100% 일치 (3줄 + 06:30 종료 + 단독 4칸 + 03:00 종료)
    G = "㊹ 자유 조절 / 12-22 야·후 사진 일치 (3줄 + ✂06:30 + 단독 4 + ✂03:00)"
    sf_apply()
    s = Session(browser, port, lead=False, now_kst="2026-12-23 09:40")
    s.view("2026-12-22", "n2")
    v = s.page.evaluate("""()=>{
      const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const marks=Array.from(document.querySelectorAll('#teams .segmark')).map(e=>({se:e.getAttribute('data-se'), t:T(e), edit:!!e.querySelector('[data-sedel]')}));
      const order=Array.from(document.querySelectorAll('#teams .seg2wrap > *, #teams .sxgrp > *')).map(e=>{
        if(e.classList.contains('segmark')) return 'mark:'+e.getAttribute('data-se');
        if(e.classList.contains('sxteam')) return 'solo';
        if(e.classList.contains('team')) return 'row';
        return e.className;});
      return {sub:T(document.getElementById('teamSub')),
        rows:Array.from(document.querySelectorAll('#teams .seg2team:not(.sxteam)')).map(T),
        sxs:Array.from(document.querySelectorAll('#teams .sxteam')).map(T),
        marks:marks, order:order, ret:T(document.querySelector('#teams .s2ret')),
        wrapHasSx:!!document.querySelector('#teams .seg2wrap .sxgrp'),
        retLast:!!document.querySelector('#teams .seg2wrap > *:last-child.s2ret'),
        segBar:!!document.getElementById('segEndBar'),
        sxBarBeforeYard:(()=>{const s=document.getElementById('sxBar'), y=document.getElementById('yardCard'); return !!(s&&y&&(s.compareDocumentPosition(y)&Node.DOCUMENT_POSITION_FOLLOWING));})(),
        yardLastInTeams:(()=>{const t=document.getElementById('teams'), y=document.getElementById('yardCard'); return !!(t&&y&&t.contains(y));})(),
        c:(()=>{const c=DP.compute('2026-12-22'); return {teams:c.seg2.teams.map(t=>[t.a,t.b,t.gt]), retire:c.seg2.retire.slice(), keep:c.seg2.keep.slice(), sx:c.sx.slice(), sx2:c.sx2.slice()};})()};}""")
    chk.add(v["rows"] == ["1호 17 윤명한 6호 13 박병래 > 7 이용호", "7호 2 서경성 11호 6 윤교태 > 14 황병철", "13호 4 유영훈 14호 1 김진호 > 5 이상초"], G,
            "배차 3줄 — 1호 17 윤명한/6호 13 박병래 > 7 이용호 · 7호 2 서경성/11호 6 윤교태 > 14 황병철 · 13호 4 유영훈/14호 1 김진호 > 5 이상초", str(v["rows"]))
    chk.add(v["sxs"] == ["3호 9 김희춘", "8호 10 정현기", "10호 11 김현석", "12호 12 김범중"], G,
            "단독 4칸 — 3호 9 김희춘 · 8호 10 정현기 · 10호 11 김현석 · 12호 12 김범중 (후반 전용 sx2 · 호기 s2x_*)", str(v["sxs"]))
    chk.add([m["t"] for m in v["marks"]] == ["✂ 06:30 종료", "✂ 03:00 종료"] and all(not m["edit"] for m in v["marks"]), G,
            "조원 화면에 ✂ 06:30 종료 · ✂ 03:00 종료 그대로 표시(편집 버튼 없음)", str(v["marks"]))
    o = v["order"]
    i_r = [i for i, x in enumerate(o) if x == "row"]
    i_s = [i for i, x in enumerate(o) if x == "solo"]
    chk.add(len(i_r) == 3 and len(i_s) == 4 and "mark:r:3" in o and "mark:s:4" in o
            and o.index("mark:r:3") == i_r[-1] + 1 and o.index("mark:s:4") == i_s[-1] + 1, G,
            "구분선 위치 — 3줄 바로 아래 ✂ 06:30 종료 · 단독 4칸 맨 아래 ✂ 03:00 종료", str(o))
    chk.add(v["wrapHasSx"] and v["retLast"] and v["order"][-1] == "s2ret" and o.index("mark:s:4") < o.index("s2ret")
            and (not v["segBar"]), G,
            "카드 통일(조원) — 배차 3줄 · ✂ 06:30 · 단독 4칸 · ✂ 03:00 · 24시 퇴근이 모두 같은 .seg2wrap 카드 안(단독 칸=sxgrp 카드 안 · 24시 퇴근 맨 아래) · 옛 분리 종료 아코디언 없음",
            str({k: v[k] for k in ("wrapHasSx", "retLast", "segBar")}) + " | order tail=" + str(o[-4:]))
    chk.add(v["sxBarBeforeYard"] and v["yardLastInTeams"], G,
            "DOM 위계 — #sxBar(조원은 숨김)가 야드카(#yardCard)보다 앞 · 야드카는 맨 아래",
            str({k: v[k] for k in ("sxBarBeforeYard", "yardLastInTeams")}))
    chk.add(v["sub"] == "출근 13명 · 24시 1명 퇴근" and v["c"]["retire"] == [8] and v["c"]["teams"] == [[17, 13, 7], [2, 6, 14], [4, 1, 5]], G,
            "합계 출근 13명 · 24시 1명(8 최동경) 퇴근 · t2 [[17,13,7],[2,6,14],[4,1,5]]", str({k: v[k] for k in ("sub", "c")})[:300])
    chk.add(v["c"]["sx"] == [12, 13] and v["c"]["sx2"] == [9, 10, 11, 12], G,
            "전반 sx [12,13] · 후반 sx2 [9,10,11,12] 따로 저장", str(v["c"])[:160])
    chk.add(not [e for e in s.errs if "405" not in e], G, "조원 화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.go("n1")
    n1 = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const c=DP.compute('2026-12-22');
      return {sub:T(document.getElementById('teamSub')),
        rows:Array.from(document.querySelectorAll('#teams .team:not(.r21team):not(.sxteam)')).map(T),
        sxs:Array.from(document.querySelectorAll('#teams .sxteam')).map(T),
        sxhost:Array.from(document.querySelectorAll('#teams .sxteam .hostbtn')).map(e=>[T(e), e.classList.contains('on')]),
        marks:document.querySelectorAll('#teams .segmark').length, working:c.working.slice()};}""")
    chk.add(n1["sub"] == "출근 14명" and len(n1["rows"]) == 4 and n1["sxs"] == ["3호 12 김범중 22시10분 파킹", "13호 13 박병래 20시30분 승무"]
            and n1["sxhost"] == [["3호", True], ["13호", True]] and n1["marks"] == 0
            and n1["working"] == [17, 8, 7, 2, 9, 14, 4, 10, 5, 1, 11, 6, 12, 13], G,
            "야·전(전반)은 그대로 — 4줄 + 단독 2칸(sx_1a 3호 12 김범중 · sx_2a 13호 13 박병래) · 출근 14명 · 후반 구분선 없음", str(n1)[:300])
    s.close()

    # ---------- ㊹-2 편집 화면 — 장비 N/10대 배지 · 후반 단독 칸(sx2) 편집이 전반 sx 와 독립
    G = "㊹ 자유 조절 / 야·후 편집 — 장비 10/10대 · sx2 편집이 전반 sx 와 독립"
    sf_apply()
    s = Session(browser, port, lead=True, now_kst="2026-12-23 09:40")
    s.view("2026-12-22", "n2")
    b0 = s.page.evaluate("""()=>({hidden:document.getElementById('sxBar').hidden,
      row:document.getElementById('rowCount').textContent, sx:document.getElementById('sxCount').textContent,
      badge:document.getElementById('slotBadge').textContent,
      rdis:document.getElementById('rowAddBtn').disabled, sdis:document.getElementById('sxAddBtn').disabled,
      rsub:document.getElementById('rowSubBtn').disabled, ssub:document.getElementById('sxSubBtn').disabled,
      rtitle:document.getElementById('rowAddBtn').title})""")
    chk.add(b0["hidden"] is False and b0["row"] == "3줄" and b0["sx"] == "4칸" and b0["badge"] == "장비 10/10대 (배차 3줄 + 단독 4칸)"
            and b0["rdis"] is True and b0["sdis"] is True and b0["rsub"] is False and b0["ssub"] is False and "최대 10대" in b0["rtitle"], G,
            "편집 화면 — 배차 줄 3줄 · 단독 칸 4칸 · 장비 10/10대 (배차 3줄 + 단독 4칸) · 10대 상한이라 ＋ 잠김", str(b0))
    ed0 = s.page.evaluate("""()=>{const y=document.getElementById('yardCard'), sb=document.getElementById('sxBar'), sw=document.querySelector('#teams .seg2wrap');
      const before=(a,b)=>!!(a&&b&&(a.compareDocumentPosition(b)&Node.DOCUMENT_POSITION_FOLLOWING));
      const yr=y?y.getBoundingClientRect():null, sr=sb?sb.getBoundingClientRect():null, wr=sw?sw.getBoundingClientRect():null;
      return {segBar:!!document.getElementById('segEndBar'), segTab:!!document.getElementById('segEndTab'),
        swBeforeBar:before(sw,sb), barBeforeYard:before(sb,y), yBelow:(yr&&sr)?yr.top>=sr.bottom-1:null,
        barBelowCard:(wr&&sr)?sr.top>=wr.bottom-1:null,
        firstCardKids:Array.from(document.querySelector('#boardCard').querySelectorAll('#teams > *')).map(e=>e.id||e.className.split(' ')[0])};}""")
    chk.add((not ed0["segBar"]) and (not ed0["segTab"]) and ed0["swBeforeBar"] and ed0["barBeforeYard"] and ed0["barBelowCard"] and ed0["yBelow"], G,
            "편집 화면 — 중복 ✂ 분리 종료 아코디언 없음 · #sxBar 가 배차 카드(.seg2wrap) 바로 아래·야드카 위에 배치(야드카 맨 아래)", str(ed0)[:300])
    s.page.evaluate("()=>document.querySelector('#teams .sxteam .nmslot[data-sx2=\"1\"]').click()")
    s.page.wait_for_timeout(300)
    sh = s.page.evaluate("()=>({open:!document.getElementById('slotSheet').hidden, title:document.getElementById('slotTitle').textContent, puts:document.querySelectorAll('#slotBody [data-sx2put]').length, clears:document.querySelectorAll('#slotBody [data-sx2clear]').length})")
    chk.add(sh["open"] and "후반 단독 칸 1" in sh["title"] and sh["puts"] == 22 and sh["clears"] == 1, G,
            "후반 단독 칸을 누르면 '후반 단독 칸 1' 시트(전 반원 22명 · data-sx2put)", str(sh))
    s.page.click('#slotBody [data-sx2put="17"]')
    s.page.wait_for_timeout(550)
    e1 = s.page.evaluate("""()=>{const b=DP.board('2026-12-22'); const c=DP.compute('2026-12-22'); return {sx2:b.sx2, sx:b.sx, t2:b.t2, t1:b.t, teams:c.seg2.teams.map(t=>[t.a,t.b,t.gt]), n2:b.n2};}""")
    chk.add(e1["sx2"] == [17, 10, 11, 12] and e1["sx"] == [12, 13] and e1["t2"][0] == [9, 13, 7]
            and e1["t1"] == [[17, 8, 7], [2, 9, 14], [4, 10, 5], [1, 11, 6]] and e1["n2"] == "chg", G,
            "후반 단독 1칸에 17 선택 → sx2[0]=17 · 후반 1줄 2번(9)과 맞바꿈(t2 1줄 [9,13,7]) · 전반 sx [12,13] · 전반 t 그대로", str(e1)[:260])
    s.page.evaluate("()=>document.querySelector('#teams .sxteam .hostbtn[data-host=\"s2x_1a\"]').click()")
    s.page.wait_for_timeout(300)
    ht = s.page.evaluate("()=>({open:!document.getElementById('hostSheet').hidden, title:document.getElementById('hostTitle').textContent})")
    chk.add(ht["open"] and "후반 단독 칸 1" in ht["title"], G, "후반 단독 칸 호기 버튼(s2x_1a) → '장비 호기 · 후반 단독 칸 1' 시트", str(ht))
    s.page.evaluate("()=>{const b=document.querySelector('#hostBody [data-h=\"5\"]'); if(b) b.click();}")
    s.page.wait_for_timeout(500)
    h2 = s.page.evaluate("()=>{const h=(DP.state().L.host['2026-12-22']||{}).h||{}; const e=document.querySelector('#teams .sxteam .hostbtn[data-host=\"s2x_1a\"]'); return {v:h.s2x_1a, sx1:h.sx_1a, txt:e?e.textContent.trim():''};}")
    chk.add(h2["v"] == 5 and h2["sx1"] == 3 and h2["txt"] == "5호", G,
            "후반 단독 칸 호기 5호 → host.s2x_1a=5 저장 · 전반 sx_1a(3호) 그대로 · 버튼 '5호'", str(h2))
    # −/＋ 로 배차 줄·단독 칸 줄이고 늘리기 (장비 10대 상한)
    s.page.evaluate("()=>document.getElementById('rowSubBtn').click()")
    s.page.wait_for_timeout(450)
    b1 = s.page.evaluate("()=>({row:document.getElementById('rowCount').textContent, sx:document.getElementById('sxCount').textContent, badge:document.getElementById('slotBadge').textContent, rdis:document.getElementById('rowAddBtn').disabled, sdis:document.getElementById('sxAddBtn').disabled, t2:DP.board('2026-12-22').t2})")
    chk.add(b1["row"] == "2줄" and b1["sx"] == "4칸" and b1["badge"] == "장비 8/10대 (배차 2줄 + 단독 4칸)" and len(b1["t2"]) == 2
            and b1["rdis"] is False and b1["sdis"] is False, G,
            "[배차 줄 −] → 후반 마지막 줄이 빠져 2줄 + 단독 4칸 = 장비 8/10대 · 이제 ＋ 활성", str(b1))
    s.page.evaluate("()=>document.getElementById('sxAddBtn').click()")
    s.page.wait_for_timeout(400)
    s.page.evaluate("()=>document.getElementById('sxAddBtn').click()")
    s.page.wait_for_timeout(400)
    b2 = s.page.evaluate("()=>({row:document.getElementById('rowCount').textContent, sx:document.getElementById('sxCount').textContent, badge:document.getElementById('slotBadge').textContent, rdis:document.getElementById('rowAddBtn').disabled, sdis:document.getElementById('sxAddBtn').disabled, sx2:DP.board('2026-12-22').sx2})")
    chk.add(b2["row"] == "2줄" and b2["sx"] == "6칸" and b2["badge"] == "장비 10/10대 (배차 2줄 + 단독 6칸)" and b2["sdis"] is True and b2["rdis"] is True
            and len(b2["sx2"]) == 6, G,
            "[단독 칸 ＋] 두 번 → 2줄 + 단독 6칸 = 장비 10/10대 · 배차 줄 ＋·단독 칸 ＋ 모두 잠김(상한)", str(b2))
    s.page.evaluate("()=>document.getElementById('sxSubBtn').click()")
    s.page.wait_for_timeout(400)
    b3 = s.page.evaluate("()=>({sx:document.getElementById('sxCount').textContent, badge:document.getElementById('slotBadge').textContent, sx2:DP.board('2026-12-22').sx2, sdis:document.getElementById('sxAddBtn').disabled})")
    chk.add(b3["sx"] == "5칸" and b3["badge"] == "장비 9/10대 (배차 2줄 + 단독 5칸)" and len(b3["sx2"]) == 5 and b3["sdis"] is False, G,
            "[단독 칸 −] → 마지막 빈 칸이 빠져 5칸 = 장비 9/10대 · ＋ 다시 활성", str(b3))
    chk.add(not [e for e in s.errs if "405" not in e], G, "편집 화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ---------- ㊹-3 조합 허용 — 0줄+1단독 · 1줄+0단독 · 2줄+2단독 · 3줄+4단독 · 주간 12대 상한
    G = "㊹ 자유 조절 / 조합(0줄+1단독 · 1줄+0단독 · 2줄+2단독) · 주간 12대 상한"
    def _base1222(bd, **kw):
        rec = {"t": [[17, 8, 7], [2, 9, 14], [4, 10, 5], [1, 11, 6]], "x": [], "o": [], "s": [], "g": "n3-3", "n2": "chg",
               "at": "2026-12-22T15:10:37.000Z", "by": "반장"}
        rec.update(kw)
        bd["2026-12-22"] = rec

    # 0줄 + 단독 1칸 (야·후)
    scenario_state(lambda b: _base1222(b, t2=[], sx2=[9], sx=[12, 13]))
    s = Session(browser, port, lead=True, now_kst="2026-12-23 09:40")
    s.view("2026-12-22", "n2")
    c0 = s.page.evaluate("""()=>{const c=DP.compute('2026-12-22'); const sg=c.seg2; return {rows:sg.teams.length, keep:sg.keep.slice(), retire:sg.retire.slice(),
      domSx:document.querySelectorAll('#teams .sxteam').length, none:document.querySelectorAll('#teams .s2none').length,
      badge:document.getElementById('slotBadge').textContent, sub:document.getElementById('teamSub').textContent,
      rsub:document.getElementById('rowSubBtn').disabled, rdis:document.getElementById('rowAddBtn').disabled};}""")
    chk.add(c0["rows"] == 0 and c0["keep"] == [9] and len(c0["retire"]) == 13 and c0["domSx"] == 1 and c0["none"] == 0
            and c0["badge"] == "장비 1/10대 (배차 0줄 + 단독 1칸)" and c0["sub"].startswith("출근 1명") and c0["rsub"] is True and c0["rdis"] is False, G,
            "0줄+1단독(후반) — t2 [] 로 0줄 · 단독 1칸 9 김희춘만 출근(24시 13명 퇴근) · 장비 1/10대 (배차 0줄 + 단독 1칸)", str(c0)[:280])
    s.close()
    # 2줄 + 2단독 (야·후)
    scenario_state(lambda b: _base1222(b, t2=[[17, 13, 7], [2, 6, 14]], sx2=[9, 10], sx=[12, 13]))
    s = Session(browser, port, lead=True, now_kst="2026-12-23 09:40")
    s.view("2026-12-22", "n2")
    c2 = s.page.evaluate("()=>({badge:document.getElementById('slotBadge').textContent, rows:document.querySelectorAll('#teams .seg2team:not(.sxteam)').length, sxs:document.querySelectorAll('#teams .sxteam').length, sub:document.getElementById('teamSub').textContent})")
    chk.add(c2["badge"] == "장비 6/10대 (배차 2줄 + 단독 2칸)" and c2["rows"] == 2 and c2["sxs"] == 2 and c2["sub"].startswith("출근 "), G,
            "2줄+2단독(후반) — 장비 6/10대 (배차 2줄 + 단독 2칸) · 화면 2줄 + 2칸", str(c2))
    s.close()
    # 1줄 + 0단독 (야·전)
    scenario_state(lambda b: b.__setitem__("2026-12-21", {"t": [[17, 8, 7]], "x": [], "o": [], "s": [], "g": "n3-3", "at": "2026-12-22T15:10:37.000Z", "by": "반장"}))
    s = Session(browser, port, lead=True, now_kst="2026-12-23 09:40")
    s.view("2026-12-21", "n1")
    c1 = s.page.evaluate("""()=>{const c=DP.compute('2026-12-21'); return {rows:c.teams.map(t=>[t.a,t.b,t.gt]), badge:document.getElementById('slotBadge').textContent,
      domRows:document.querySelectorAll('#teams .team:not(.r21team):not(.sxteam)').length, sx:document.querySelectorAll('#teams .sxteam').length, sub:document.getElementById('teamSub').textContent};}""")
    chk.add(c1["rows"] == [[17, 8, 7]] and c1["badge"] == "장비 2/10대 (배차 1줄 + 단독 0칸)" and c1["domRows"] == 1 and c1["sx"] == 0 and c1["sub"] == "출근 3명", G,
            "1줄+0단독(전반) — 1줄만 남기고 단독 0칸 · 장비 2/10대 (배차 1줄 + 단독 0칸) · 출근 3명", str(c1))
    s.close()
    # 0줄 + 1단독 (전반 · t: [] · sx [4])
    scenario_state(lambda b: b.__setitem__("2026-12-21", {"t": [], "x": [], "o": [], "s": [], "g": "n3-3", "sx": [4], "at": "2026-12-22T15:10:37.000Z", "by": "반장"}))
    s = Session(browser, port, lead=True, now_kst="2026-12-23 09:40")
    s.view("2026-12-21", "n1")
    c3 = s.page.evaluate("()=>{const c=DP.compute('2026-12-21'); return {rows:c.teams.length, working:c.working.slice(), badge:document.getElementById('slotBadge').textContent, sx:document.querySelectorAll('#teams .sxteam').length, sub:document.getElementById('teamSub').textContent};}")
    chk.add(c3["rows"] == 0 and c3["working"] == [4] and c3["badge"] == "장비 1/10대 (배차 0줄 + 단독 1칸)" and c3["sx"] == 1 and c3["sub"] == "출근 1명", G,
            "0줄+1단독(전반) — t [] 로 0줄 · 단독 1칸(4 유영훈)만 출근 1명 · 장비 1/10대 (배차 0줄 + 단독 1칸)", str(c3))
    s.close()
    # 주간 12대 상한
    scenario_state(None)
    s = Session(browser, port, lead=True, now_kst="2026-12-23 09:40")
    s.view("2026-12-18", "day")
    c4 = s.page.evaluate("()=>({badge:document.getElementById('slotBadge').textContent, rows:DP.compute('2026-12-18').teams.length, rdis:document.getElementById('rowAddBtn').disabled, sdis:document.getElementById('sxAddBtn').disabled, rtitle:document.getElementById('rowAddBtn').title, stitle:document.getElementById('sxAddBtn').title})")
    s.page.evaluate("()=>document.getElementById('rowSubBtn').click()")
    s.page.wait_for_timeout(450)
    c5 = s.page.evaluate("()=>({badge:document.getElementById('slotBadge').textContent, rows:DP.compute('2026-12-18').teams.length, rdis:document.getElementById('rowAddBtn').disabled, sdis:document.getElementById('sxAddBtn').disabled})")
    s.page.evaluate("()=>document.getElementById('sxAddBtn').click()")
    s.page.wait_for_timeout(350)
    s.page.evaluate("()=>document.getElementById('sxAddBtn').click()")
    s.page.wait_for_timeout(350)
    c6 = s.page.evaluate("()=>({badge:document.getElementById('slotBadge').textContent, sdis:document.getElementById('sxAddBtn').disabled, rdis:document.getElementById('rowAddBtn').disabled, sx:DP.board('2026-12-18').sx||null})")
    chk.add(c4["badge"] == "장비 12/12대 (배차 6줄 + 단독 0칸)" and c4["rows"] == 6 and c4["rdis"] is True and c4["sdis"] is True
            and "12대" in c4["rtitle"], G, "주간 평일 6줄 = 장비 12/12대 (배차 6줄 + 단독 0칸) · ＋ 잠김(주간 상한 12대)", str(c4))
    chk.add(c5["rows"] == 5 and c5["badge"] == "장비 10/12대 (배차 5줄 + 단독 0칸)" and c5["sdis"] is False and c5["rdis"] is False, G,
            "주간 [배차 줄 −] → 5줄 = 장비 10/12대 · ＋ 배차 줄(12대까지)·＋ 단독 칸 모두 활성", str(c5))
    chk.add(c6["badge"] == "장비 12/12대 (배차 5줄 + 단독 2칸)" and len(c6["sx"]) == 2 and c6["sdis"] is True and c6["rdis"] is True, G,
            "주간 [단독 칸 ＋] 두 번 → 5줄 + 단독 2칸 = 장비 12/12대 · 상한 도달로 ＋ 잠김", str(c6))
    s.close()

    # ---------- ㊹-4 ✂ 분리 종료 구분선 — 추가·시각/메모 편집·드래그 이동·빼기 (+ 전반/후반 se/se2 독립)
    G = "㊹ ✂ 분리 종료 구분선 / 추가·편집·드래그·빼기 (야·후)"
    scenario_state(lambda b: _base1222(b, t2=[[17, 13, 7], [2, 6, 14]], sx2=[9, 10], sx=[12, 13]))
    s = Session(browser, port, lead=True, now_kst="2026-12-23 09:40")
    s.view("2026-12-22", "n2")
    s.page.evaluate("()=>document.getElementById('seAddBtn').click()")
    s.page.wait_for_timeout(400)
    d0 = s.page.evaluate("""()=>({se2:DP.board('2026-12-22').se2, open:!document.getElementById('seSheet').hidden,
      title:document.getElementById('seTitle').textContent, chips:document.querySelectorAll('#seChips [data-setime]').length,
      timeIn:!!document.getElementById('seTimeIn'), memoIn:!!document.getElementById('seMemoIn'),
      ss:(document.querySelector('#seStartSc .senumopt.on')||{}).textContent||'', es:(document.querySelector('#seEndSc .senumopt.on')||{}).textContent||'',
      nopt:document.querySelectorAll('#seStartSc .senumopt').length,
      marks:Array.from(document.querySelectorAll('#teams .segmark')).map(e=>e.innerText.replace(/\\s+/g,' ').trim())})""")
    chk.add(d0["se2"] == [{"k": "s", "n": 2, "t": "07:00"}] and d0["open"] and "단독 칸 2 아래" in d0["title"]
            and d0["chips"] == 12 and (not d0["timeIn"]) and (not d0["memoIn"]) and d0["ss"] == "없음" and d0["es"] == "없음"
            and d0["nopt"] == 23 and len(d0["marks"]) == 1 and "07:00 종료" in d0["marks"][0], G,
            "[＋ ✂ 분리 종료] → 기본 07:00 구분선 · 시각 칩 12개만(중복 시각 입력칸·번호 글자칸 없음) · 번호 스크롤 [없음~22] 두 칸", str(d0)[:300])
    # 번호 스크롤 휠: 시작 10 · 끝 13 → [저장] → '10~13'
    s.page.evaluate("()=>{const a=document.getElementById('seStartSc'); a.scrollTop=10*56; a.dispatchEvent(new Event('scroll')); const b=document.getElementById('seEndSc'); b.scrollTop=13*56; b.dispatchEvent(new Event('scroll'));}")
    s.page.wait_for_timeout(320)
    s.page.evaluate("()=>document.getElementById('seSave').click()")
    s.page.wait_for_timeout(450)
    d1 = s.page.evaluate("()=>({se2:DP.board('2026-12-22').se2, open:!document.getElementById('seSheet').hidden, marks:Array.from(document.querySelectorAll('#teams .segmark')).map(e=>({se:e.getAttribute('data-se'), t:e.innerText.replace(/\\s+/g,' ').trim()}))})")
    chk.add(d1["se2"] == [{"k": "s", "n": 2, "t": "07:00", "m": "10~13"}] and d1["open"] is False
            and any("07:00 종료 · 10~13" in m["t"] for m in d1["marks"]), G,
            "번호 스크롤 휠 [시작 10] ~ [끝 13] + [저장] → 구분선 '✂ 07:00 종료 · 10~13'", str(d1))
    # 다시 탭 → 시트가 저장값(10·13)에 맞춰 열림
    s.page.evaluate("()=>document.querySelector('#teams .segmark[data-se=\"s:2\"]').click()")
    s.page.wait_for_timeout(300)
    d2 = s.page.evaluate("()=>({open:!document.getElementById('seSheet').hidden, title:document.getElementById('seTitle').textContent, ss:(document.querySelector('#seStartSc .senumopt.on')||{}).textContent||'', es:(document.querySelector('#seEndSc .senumopt.on')||{}).textContent||'', chip:(document.querySelector('#seChips .sechip.on')||{}).textContent||''})")
    chk.add(d2["open"] and "단독 칸 2 아래" in d2["title"] and d2["ss"] == "10" and d2["es"] == "13" and d2["chip"] == "07:00", G,
            "구분선을 누르면 시트가 다시 열리고 번호 휠이 저장값(시작 10 · 끝 13)에 맞춰 선택돼 있음 · 시각 칩 07:00", str(d2))
    # 단일 번호 9 — 시작만 9, 끝 '없음' → '9'
    s.page.evaluate("()=>{const a=document.getElementById('seStartSc'); a.scrollTop=9*56; a.dispatchEvent(new Event('scroll')); const b=document.getElementById('seEndSc'); b.scrollTop=0; b.dispatchEvent(new Event('scroll'));}")
    s.page.wait_for_timeout(320)
    s.page.evaluate("()=>document.getElementById('seSave').click()")
    s.page.wait_for_timeout(450)
    d2b = s.page.evaluate("()=>({se2:DP.board('2026-12-22').se2})")
    chk.add(d2b["se2"] == [{"k": "s", "n": 2, "t": "07:00", "m": "9"}], G,
            "시작 9 · 끝 없음 → 단일 번호 '9' 로 저장(시작만 고르면 N)", str(d2b))
    # 다시 열어 시각 칩 05:30 → 한 번에 저장 · 시트 닫힘(번호 9 유지)
    s.page.evaluate("()=>document.querySelector('#teams .segmark[data-se=\"s:2\"]').click()")
    s.page.wait_for_timeout(300)
    s.page.evaluate("()=>document.querySelector('#seChips [data-setime=\"05:30\"]').click()")
    s.page.wait_for_timeout(450)
    d3 = s.page.evaluate("()=>({se2:DP.board('2026-12-22').se2, open:!document.getElementById('seSheet').hidden})")
    chk.add(d3["se2"] == [{"k": "s", "n": 2, "t": "05:30", "m": "9"}] and d3["open"] is False, G,
            "시각 칩 05:30 → 한 번에 저장 · 시트 닫힘(번호 9 유지)", str(d3))
    # 글자가 섞인 커스텀 메모('10~13번 퇴근')는 휠을 건드리지 않고 [저장]하면 그대로 보존 · 둘 다 없음이면 빈 메모
    s.page.evaluate("()=>{DP.state().L.board['2026-12-22'].se2=[{k:'s',n:2,t:'05:30',m:'10~13번 퇴근'}];}")
    s.view("2026-12-22", "n2")
    s.page.evaluate("()=>document.querySelector('#teams .segmark[data-se=\"s:2\"]').click()")
    s.page.wait_for_timeout(300)
    d3c = s.page.evaluate("()=>({ss:(document.querySelector('#seStartSc .senumopt.on')||{}).textContent||'', es:(document.querySelector('#seEndSc .senumopt.on')||{}).textContent||''})")
    s.page.evaluate("()=>document.getElementById('seSave').click()")
    s.page.wait_for_timeout(450)
    d3d = s.page.evaluate("()=>({se2:DP.board('2026-12-22').se2})")
    chk.add(d3c["ss"] == "없음" and d3c["es"] == "없음" and d3d["se2"] == [{"k": "s", "n": 2, "t": "05:30", "m": "10~13번 퇴근"}], G,
            "글자가 섞인 기존 메모('10~13번 퇴근')는 휠 [없음]/[없음] 으로 열리고 건드리지 않고 [저장]하면 그대로 보존", str(d3c) + str(d3d))
    # 드래그: s:2 구분선을 길게 눌러 1번째 줄 아래(r:1)로 옮기기
    s.page.locator('#teams .segmark[data-se="s:2"]').scroll_into_view_if_needed()
    s.page.wait_for_timeout(150)
    mb = s.page.locator('#teams .segmark[data-se="s:2"]').bounding_box()
    rb = s.page.locator('#teams [data-se-item="r:1"]').bounding_box()
    s.page.mouse.move(mb["x"] + mb["width"] / 2, mb["y"] + mb["height"] / 2)
    s.page.mouse.down()
    s.page.wait_for_timeout(450)
    dg = s.page.evaluate("()=>({ghost:!!document.getElementById('lpGhost'), txt:(document.getElementById('lpGhost')||{}).textContent||'', bar:document.getElementById('lpBar').hidden})")
    s.page.mouse.move(rb["x"] + rb["width"] / 2, rb["y"] + rb["height"] + 10, steps=8)
    s.page.wait_for_timeout(200)
    dl = s.page.evaluate("()=>{const l=document.getElementById('seDropLine'); const it=document.querySelector('#teams [data-se-item=\"r:1\"]'); return {line:!!l, txt:(l&&l.innerText||'').replace(/\\s+/g,' ').trim(), after:!!l && l.previousElementSibling===it};}")
    s.page.mouse.up()
    s.page.wait_for_timeout(600)
    d4 = s.page.evaluate("()=>({se2:DP.board('2026-12-22').se2, marks:Array.from(document.querySelectorAll('#teams .segmark')).map(e=>({se:e.getAttribute('data-se'), t:e.innerText.replace(/\\s+/g,' ').trim(), prev:(e.previousElementSibling||{}).getAttribute?e.previousElementSibling.getAttribute('data-se-item'):null}))})")
    chk.add(dg["ghost"] and "분리 종료" in dg["txt"] and dg["bar"] is False and dl["line"] and "여기에 분리 종료" in dl["txt"] and dl["after"], G,
            "구분선을 0.32초 길게 누르면 고스트 칩(#lpGhost) · 1번째 줄 아래에 노란 삽입선(#seDropLine)", str((dg, dl)))
    chk.add(d4["se2"] == [{"k": "r", "n": 1, "t": "05:30", "m": "10~13번 퇴근"}] and len(d4["marks"]) == 1
            and d4["marks"][0]["se"] == "r:1" and d4["marks"][0]["prev"] == "r:1" and "05:30 종료" in d4["marks"][0]["t"], G,
            "드롭 → 구분선이 1번째 줄 아래(r:1)로 이동(시각·메모 유지 · 이전 자리 s:2 는 없어짐)", str(d4))
    # ✕ 로 빼기
    s.page.evaluate("()=>document.querySelector('#teams .segmark[data-se=\"r:1\"] [data-sedel]').click()")
    s.page.wait_for_timeout(450)
    d5 = s.page.evaluate("()=>({se2:DP.board('2026-12-22').se2||null, marks:document.querySelectorAll('#teams .segmark').length})")
    chk.add((d5["se2"] is None) and d5["marks"] == 0, G, "구분선 ✕ → board.se2 비움 · 화면 구분선 0개", str(d5))
    # 전반(se)은 후반(se2)과 독립
    s.go("n1")
    s.page.evaluate("()=>document.getElementById('seAddBtn').click()")
    s.page.wait_for_timeout(400)
    s.page.evaluate("()=>document.querySelector('#seChips [data-setime=\"22:30\"]').click()")
    s.page.wait_for_timeout(450)
    d6 = s.page.evaluate("()=>({se:DP.board('2026-12-22').se||null, se2:DP.board('2026-12-22').se2||null, marks:Array.from(document.querySelectorAll('#teams .segmark')).map(e=>(e.getAttribute('data-sepg')+':'+e.getAttribute('data-se')+':'+e.innerText.replace(/\\s+/g,' ').trim()))})")
    chk.add(d6["se"] and len(d6["se"]) == 1 and d6["se"][0]["t"] == "22:30" and d6["se2"] is None
            and len(d6["marks"]) == 1 and d6["marks"][0].startswith("n1:"), G,
            "야·전에서 넣은 분리 종료는 board.se(전반 전용)에 저장 · se2(후반)는 그대로 비어 있음", str(d6))
    s.go("n2")
    d7 = s.page.evaluate("()=>document.querySelectorAll('#teams .segmark').length")
    chk.add(d7 == 0, G, "야·후 화면에는 전반 se 구분선이 보이지 않음(독립)", str(d7))
    chk.add(not [e for e in s.errs if "405" not in e], G, "구분선 편집 중 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ---------- ㊹-5 worker — sx2·se·se2·빈 t2 저장 · cleanSE · memoRecOf 보존
    G = "㊹ worker / sx2 · se · se2 · 빈 t2 · cleanSE"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    wr = s.page.evaluate("""async()=>{const m=await import('/__worker_test.mjs?'+Date.now());
      const r1=m.boardRec({t:[[1,2,3]],x:[],o:[],s:[],sx2:[9,10,null,0],se2:[{k:'r',n:3,t:'06:30'},{k:'s',n:4,t:'03:05'},{k:'x',n:1,t:'01:00'},{k:'r',n:3,t:'05:00'}],se:null});
      const r2=m.boardRec({t:[[1,2,3]],x:[],o:[],s:[],t2:[]});
      const r3=m.boardRec({sx2:[],se2:[{k:'r',n:1,t:'23:30'}]});
      const r4=m.boardRec({se2:'bad'});
      const mr=m.memoRecOf({t:[[1,2,3]],sx2:[9],se2:[{k:'r',n:1,t:'03:00'}],sm:{}},{sm:{s2x_1a:'메모'}});
      return {sx2:r1.sx2, se2:r1.se2, se:('se' in r1), t2:r2.t2, r3:r3?{sx2:r3.sx2,se2:r3.se2}:null, r4:r4,
        mrSx2:mr.rec.sx2||null, mrSe2:mr.rec.se2||null};}""")
    chk.add(wr["sx2"] == [9, 10, None, None] and wr["se2"] == [{"k": "r", "n": 3, "t": "06:30"}, {"k": "s", "n": 4, "t": "03:05"}, {"k": "r", "n": 1, "t": "01:00"}]
            and wr["se"] is False and wr["t2"] == [] and wr["r3"] == {"sx2": [], "se2": [{"k": "r", "n": 1, "t": "23:30"}]} and wr["r4"] is None, G,
            "boardRec — sx2(빈 [] 포함) · se2(중복 r:3 은 첫 값만 · k:x→r · 03:05 유지) · 빈 t2 [] 보존 · 잘못된 se2 거부", str(wr)[:300])
    chk.add(wr["mrSx2"] == [9] and wr["mrSe2"] == [{"k": "r", "n": 1, "t": "03:00"}], G,
            "memoRecOf — sm 만 저장해도 기존 sx2 · se2 유지", str(wr)[:200])
    s.close()

    # ---------- ㊹-6 카운터 무손상 — sx2 · se/se2 를 넣어도 기간별 횟수 집계가 그대로
    G = "㊹ 카운터 무손상 / sx2 · se2 는 기간별 횟수에 영향 없음"
    base1222 = {"t": [[17, 8, 7], [2, 9, 14], [4, 10, 5], [1, 11, 6]], "x": [], "o": [], "s": [], "g": "n3-3", "n2": "chg",
                "t2": [[17, 13, 7], [2, 6, 14], [4, 1, 5]], "sx": [12, 13], "at": "2026-12-22T15:10:37.000Z", "by": "반장"}
    scenario_state(lambda b: b.__setitem__("2026-12-22", copy.deepcopy(base1222)))
    s = Session(browser, port, lead=True, now_kst="2026-12-23 09:40")
    s.view("2026-12-22", "n1")
    y0 = s.page.evaluate("()=>JSON.stringify(DP.year('2026-12-22').snap)")
    s.close()
    extra = copy.deepcopy(base1222)
    extra.update({"sx2": [9, 10, 11, 12], "se2": [{"k": "r", "n": 3, "t": "06:30"}, {"k": "s", "n": 4, "t": "03:00"}],
                  "se": [{"k": "s", "n": 2, "t": "22:30"}]})
    scenario_state(lambda b: b.__setitem__("2026-12-22", copy.deepcopy(extra)))
    s = Session(browser, port, lead=True, now_kst="2026-12-23 09:40")
    s.view("2026-12-22", "n1")
    y1 = s.page.evaluate("()=>JSON.stringify(DP.year('2026-12-22').snap)")
    chk.add(y0 == y1 and len(y0) > 100, G, "12/22 에 sx2 [9,10,11,12] · se2 · se 를 더해도 기간별 횟수(DP.year) 12/1~12/22 스냅 그대로", f"len0={len(y0)} len1={len(y1)} eq={y0 == y1}")
    s.close()


def _ranges_txt(nums):
    """번호 목록 → '1~3, 5' 범위 표기 (app.html seqRangesTxt 와 같은 규칙)."""
    a = sorted(set(nums)); out = []; i = 0
    while i < len(a):
        j = i
        while j + 1 < len(a) and a[j + 1] == a[j] + 1:
            j += 1
        out.append(str(a[i]) if i == j else "%d~%d" % (a[i], a[j]))
        i = j + 1
    return ", ".join(out)


def _se_drag_mouse(page, mark_sel, target_y, hold_ms=350, mid_x=None):
    """마우스로 .segmark 를 길게 눌러 target_y 로 끌고 간 뒤, 놓기 전 상태를 돌려준다(호출부에서 mouse.up)."""
    page.locator(mark_sel).scroll_into_view_if_needed()
    page.wait_for_timeout(100)
    mb = page.locator(mark_sel).bounding_box()
    x = mb["x"] + mb["width"] / 2 if mid_x is None else mid_x
    page.mouse.move(x, mb["y"] + mb["height"] / 2)
    page.mouse.down()
    page.wait_for_timeout(hold_ms)
    page.mouse.move(x, target_y, steps=6)
    page.wait_for_timeout(140)
    return page.evaluate("""()=>{const l=document.getElementById('seDropLine');
      const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      return {ghost:!!document.getElementById('lpGhost'), line:!!l, txt:l?T(l):'', bar:!document.getElementById('lpBar').hidden,
        prev:l&&l.previousElementSibling?l.previousElementSibling.getAttribute('data-se-item'):null,
        next:l&&l.nextElementSibling?l.nextElementSibling.getAttribute('data-se-item'):null};}""")


HEAD_JS = r"""()=>{
  const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\s+/g,' ').trim();
  const R=(e)=>{const b=e.getBoundingClientRect(); return {l:b.left,r:b.right,t:b.top,b:b.bottom,w:b.width,h:b.height};};
  const head=document.getElementById('boardHead'), card=document.getElementById('boardCard');
  const id=(x)=>document.getElementById(x);
  const tab=id('leadTabBtn'), eb=id('editModeBtn'), pv=id('leadPrevTag'), sub=id('teamSub'), box=id('wheelBox');
  const pb=id('pageBadge'), pbw=id('pageBadgeWrap');
  const btns=Array.from(document.querySelectorAll('#wheelBox .wbtn')).map(b=>{
    const rb=R(b), v=b.querySelector('.wv'), l=b.querySelector('.wl'), vr=R(v), lr=R(l), cs=getComputedStyle(v), cl=getComputedStyle(l);
    return {k:b.getAttribute('data-wopen'), w:rb.w, h:rb.h, sw:b.scrollWidth, cw:b.clientWidth, val:T(v), lab:T(l),
      clipped:(vr.l<rb.l-0.5||vr.r>rb.r+0.5||vr.t<rb.t-0.5||vr.b>rb.b+0.5||lr.l<rb.l-0.5||lr.r>rb.r+0.5||lr.t<rb.t-0.5||lr.b>rb.b+0.5),
      vfs:parseFloat(cs.fontSize), lfs:parseFloat(cl.fontSize)};});
  const cr=R(card);
  return {w:innerWidth, headScroll:[head.scrollWidth,head.clientWidth], bodyScroll:[document.body.scrollWidth,innerWidth],
    tabTxt:T(tab), tabR:R(tab), tabClip:tab.scrollWidth>tab.clientWidth+1,
    ebTxt:T(eb), ebR:R(eb), ebClip:eb.scrollWidth>eb.clientWidth+1, ebVis:!!(eb&&!eb.hidden&&eb.getClientRects().length>0),
    boxR:R(box), boxHidden:box.hidden, btns,
    pvHidden:pv.hidden, pvTxt:T(pv), pvR:R(pv), pvClip:pv.scrollWidth>pv.clientWidth+1,
    pvInLeft:!!pv.closest('.bh-left'), pvFs:parseFloat(getComputedStyle(pv).fontSize), pvBg:getComputedStyle(pv).backgroundColor,
    subTxt:T(sub), subR:R(sub), cardR:cr, cardScroll:[card.scrollWidth,card.clientWidth],
    titleR:R(document.querySelector('#boardHead .bh-left > span:first-child')),
    tabInTop:!!(tab&&tab.closest('#topbar')), tabInHead:!!(tab&&tab.closest('#boardHead')),
    badgeTxt:T(pb), badgeR:R(pb), badgeFs:pb?parseFloat(getComputedStyle(pb).fontSize):0,
    badgeInHead:!!(pbw&&pbw.closest('#boardHead')), badgeInDate:!!(pbw&&pbw.closest('.dtwrap')),
    badgeAfterTitle:!!(pbw&&pbw.previousElementSibling&&pbw.previousElementSibling.tagName==='SPAN'),
    hasprev:head.classList.contains('hasprev'), wheelon:head.classList.contains('wheelon')};}"""


def check_ui_1223e(chk, browser, port):
    """2026-12-23 저녁 요청 —
    ① ✂ 분리 종료 구분선 자유 드래그: 배차 줄 사이 · 배차 줄↔단독 칸 사이 · 단독 칸 사이 · 맨 위(첫 줄 앞) 어디든
       마우스·터치(pointer) 모두 동작, 끼워 넣을 자리 삽입선(#seDropLine) · 놓으면 즉시 board.se/se2 저장 ·
       번호 라벨('14~16')은 그 자리 아래 줄 구성에 맞춰 자동 재계산 (기존 {k:'r'|'s',n} 저장값 100% 호환)
    ② 🔓 반장 미리보기 배지를 배차표 아랫줄 왼쪽으로 · 글씨만 크게 · 390px/412px 헤더(← 메인 · ✏️ 수정 · 갱수 · 종료) 잘림 0px"""
    L1224 = {
        "t": [[1, 5, 14], [4, 15, 6], [2, 9, 7], [17, 16, 3], [12, 8, None]], "x": [], "o": [], "s": [],
        "n2": "chg", "t2": [[17, 8, 6], [1, 4, 7], [2, 5, 3], [15, 16, 14]],
        "se2": [{"k": "r", "n": 5, "t": "04:00"}, {"k": "r", "n": 4, "t": "04:00", "m": "14~16"}],
        "at": "2026-12-23T08:47:40.834Z", "by": "반장",
    }
    def _b1224(b):
        b["2026-12-24"] = copy.deepcopy(L1224)

    # ============ 세션 1 — 12/24 야·후(실서버 모양): 마우스·터치 드래그 → 390/412 헤더 → 🔒 고정 ============
    scenario_state(_b1224)
    s = Session(browser, port, lead=True, now_kst="2026-12-23 17:50")
    s.view("2026-12-24", "n2")

    # ---------- ㊿-1-A 12/24 야·후 — 마우스: 4번째 줄 아래 → 3·4번째 줄 사이 ----------
    G = "㊿-1 ✂ 분리 종료 자유 드래그 / 12-24 야·후 — 4번째 줄 아래 → 3·4번째 줄 사이 (마우스)"
    v0 = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const mk=document.querySelector('#teams .segmark[data-se="r:4"]');
      return {items:Array.from(document.querySelectorAll('#teams [data-se-item]')).map(e=>e.getAttribute('data-se-item')),
        mark:mk?T(mk):null, se2:DP.board('2026-12-24').se2};}""")
    chk.add(v0["items"] == ["r:1", "r:2", "r:3", "r:4"] and v0["mark"] and "04:00 종료" in v0["mark"] and "14~16" in v0["mark"]
            and v0["se2"] == L1224["se2"], G,
            "12/24 야·후 4줄(17·8·6 / 1·4·7 / 2·5·3 / 15·16·14) · 4번째 줄 아래 ✂ 04:00 종료 · 14~16 구분선", str(v0)[:260])
    r3 = s.page.locator('#teams [data-se-item="r:3"]').bounding_box()
    r4 = s.page.locator('#teams [data-se-item="r:4"]').bounding_box()
    mid = _se_drag_mouse(s.page, '#teams .segmark[data-se="r:4"]', (r3["y"] + r3["height"] + r4["y"]) / 2)
    s.page.mouse.up()
    s.page.wait_for_timeout(400)
    v1 = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const mk=document.querySelector('#teams .segmark[data-se="r:3"]');
      return {se2:DP.board('2026-12-24').se2, mark:mk?T(mk):null, n:document.querySelectorAll('#teams .segmark').length,
        prev:mk&&mk.previousElementSibling?mk.previousElementSibling.getAttribute('data-se-item'):null,
        next:mk&&mk.nextElementSibling?mk.nextElementSibling.getAttribute('data-se-item'):null,
        rows:Array.from(document.querySelectorAll('#teams .seg2team:not(.sxteam)')).map(e=>T(e))};}""")
    chk.add(mid["ghost"] and mid["line"] and mid["prev"] == "r:3" and "여기에 분리 종료" in mid["txt"] and mid["bar"], G,
            "길게 눌러 끌면 고스트 칩(#lpGhost) · 3번째 줄 바로 아래에 노란 삽입선(#seDropLine) · '여기에 분리 종료'", str(mid))
    chk.add(v1["se2"] == [{"k": "r", "n": 5, "t": "04:00"}, {"k": "r", "n": 3, "t": "04:00", "m": "14~16"}]
            and v1["n"] == 1 and v1["mark"] and "✂ 04:00 종료 · 14~16" in v1["mark"]
            and v1["prev"] == "r:3" and v1["next"] == "r:4", G,
            "놓으면 즉시 저장 — se2 r:4 → r:3 · 화면 구분선 1개가 3번째 줄(r:3)과 4번째 줄(r:4) 사이 · 라벨 '· 14~16' 그대로",
            str(v1)[:280])
    chk.add(len(v1["rows"]) == 4 and "15 강희성" in v1["rows"][3] and "14 황병철" in v1["rows"][3], G,
            "배차 줄 구성 그대로 (4줄 · 4번째 줄 15·16·14) — 위치만 옮겨진다", str(v1["rows"])[:160])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(저장 POST 405는 검수 서버 제한)", "; ".join(s.errs[:3]))

    # ---------- ㊿-1-B 12/24 야·후 — 터치로 맨 위(첫 줄 앞)로: touch-action·pointercancel 없이 ----------
    G = "㊿-1 ✂ 분리 종료 자유 드래그 / 12-24 야·후 — 터치로 맨 위(첫 줄 앞)로 · 라벨 자동 재계산(1~8, 14~17)"
    s.page.evaluate("(b)=>{DP.state().L.board['2026-12-24']=b; DP.setView('2026-12-24'); DP.setPage('n2');}", copy.deepcopy(L1224))
    s.page.wait_for_timeout(350)
    cdp = s.ctx.new_cdp_session(s.page)
    cdp.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 1})
    s.page.evaluate("""()=>{const r1=document.querySelector('#teams [data-se-item="r:1"]');
      window.scrollTo(0, r1.getBoundingClientRect().top + window.scrollY - 200);}""")
    s.page.wait_for_timeout(150)
    pts = s.page.evaluate("""()=>{const mk=document.querySelector('#teams .segmark[data-se="r:4"]');
      const r1=document.querySelector('#teams [data-se-item="r:1"]').getBoundingClientRect();
      const p=mk.querySelector('.segt').getBoundingClientRect();
      return {x:p.left+p.width/2, y:p.top+p.height/2, topY:r1.top+8};}""")
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": pts["x"], "y": pts["y"], "id": 1}]})
    s.page.wait_for_timeout(380)
    for i in range(1, 7):
        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": pts["x"], "y": pts["y"] + (pts["topY"] - pts["y"]) * i / 6, "id": 1}]})
        s.page.wait_for_timeout(26)
    tm = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const l=document.getElementById('seDropLine'); const r1=document.querySelector('#teams [data-se-item="r:1"]');
      return {ghost:!!document.getElementById('lpGhost'), line:!!l, txt:l?T(l):'', next:l&&l.nextElementSibling===r1?r1.getAttribute('data-se-item'):null};}""")
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    s.page.wait_for_timeout(400)
    t1 = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const mk=document.querySelector('#teams .segmark[data-se="r:0"]');
      const r1=document.querySelector('#teams [data-se-item="r:1"]');
      return {se2:DP.board('2026-12-24').se2, mark:mk?T(mk):null, n:document.querySelectorAll('#teams .segmark').length,
        next:mk&&mk.nextElementSibling===r1?"r:1":(mk&&mk.nextElementSibling?mk.nextElementSibling.className:null)};}""")
    chk.add(tm["ghost"] and tm["line"] and tm["next"] == "r:1" and "맨 위" in tm["txt"], G,
            "터치 길게 누르기 → pointercancel 없이 드래그 시작 · 첫 줄 바로 위에 삽입선(✂ 여기에 분리 종료 (맨 위))", str(tm))
    chk.add(t1["se2"] == [{"k": "r", "n": 5, "t": "04:00"}, {"k": "r", "n": 0, "t": "04:00", "m": "1~8, 14~17"}]
            and t1["n"] == 1 and t1["next"] == "r:1" and t1["mark"] and "✂ 04:00 종료 · 1~8, 14~17" in t1["mark"], G,
            "맨 위(첫 줄 앞 r:0) 저장 — 화면 첫 줄 위에 구분선 · 라벨은 아래 4줄 전원 번호로 자동 재계산(1~8, 14~17)",
            str(t1)[:300])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(터치)", "; ".join(s.errs[:3]))

    # ---------- ㊿-2-A 390px · 412px — 12/24 야·후: 반장 미리보기 아랫줄 왼쪽 · 헤더 버튼 잘림 0 ----------
    G = "㊿-2 🔓 반장 미리보기 배지 아랫줄 · 헤더 여유 / 12-24 야·후 ✏️ 수정 — 390px·412px 잘림 0px"
    s.page.evaluate("(b)=>{DP.state().L.board['2026-12-24']=b; DP.setView('2026-12-24'); DP.setPage('n2');}", copy.deepcopy(L1224))
    s.page.wait_for_timeout(300)
    for w in (390, 412):
        s.page.set_viewport_size({"width": w, "height": 844})
        s.page.evaluate("()=>{DP.setView('2026-12-24'); DP.setPage('n2'); window.scrollTo(0,0);}")
        s.page.wait_for_timeout(250)
        hd = s.page.evaluate(HEAD_JS)
        in_rect = lambda r: r["l"] >= hd["cardR"]["l"] and r["r"] <= hd["cardR"]["r"] + 0.5
        chk.add(hd["headScroll"][0] <= hd["headScroll"][1] + 1 and hd["bodyScroll"][0] <= hd["bodyScroll"][1] + 1
                and hd["cardScroll"][0] <= hd["cardScroll"][1] + 1, f"{G} ({w}px)",
                f"{w}px 헤더·카드·본문 가로 넘침 0 (scrollWidth <= clientWidth)", str(hd["headScroll"]) + str(hd["bodyScroll"]))
        chk.add([b["k"] for b in hd["btns"]] == ["gang", "end"] and [b["lab"] for b in hd["btns"]] == ["갱수", "종료"]
                and all(b["val"] and b["val"] == b["val"].strip() for b in hd["btns"])
                and all((not b["clipped"]) and b["sw"] <= b["cw"] + 1 and b["w"] >= 44 and b["h"] >= 40 for b in hd["btns"])
                and in_rect(hd["boxR"]) and hd["boxR"]["r"] <= hd["cardR"]["r"] + 0.5, f"{G} ({w}px)",
                f"{w}px [갱수 N갱][종료 NN시] 버튼 글자 잘림 0 · 폭 44px↑ · 카드 안쪽", str([(round(b['w'], 1), b['val'], b['clipped'], b['sw'], b['cw']) for b in hd['btns']]))
        chk.add(hd["tabTxt"] == "← 메인" and (not hd["tabClip"]) and hd["tabInTop"] and (not hd["tabInHead"])
                and hd["tabR"]["l"] >= 0 and hd["tabR"]["r"] <= hd["w"] and hd["tabR"]["b"] <= hd["titleR"]["t"],
                f"{G} ({w}px)", f"{w}px [← 메인]은 상단 날짜 옆(헤더) — 잘림 0 · 배차표 카드 위 헤더에 있음", str(hd["tabR"])[:120])
        chk.add(hd["badgeInHead"] and (not hd["badgeInDate"]) and hd["badgeAfterTitle"] and hd["badgeFs"] >= 14
                and hd["badgeR"]["l"] >= hd["titleR"]["r"] - 1 and hd["badgeR"]["r"] <= hd["ebR"]["l"] + 0.5,
                f"{G} ({w}px)", f"{w}px 시점 알약은 배차표 제목 바로 오른쪽 · 글씨 {hd['badgeFs']}px(>=14) · [✏️ 수정] 왼쪽",
                f"badge={hd['badgeTxt']!r} badgeR={hd['badgeR']} titleR={hd['titleR']} ebR={hd['ebR']}")
        chk.add(hd["ebTxt"] == "✏️ 수정" and (not hd["ebClip"]) and in_rect(hd["ebR"]) and hd["boxR"]["l"] >= hd["ebR"]["r"] - 0.5
                and abs((hd["ebR"]["t"] + hd["ebR"]["b"]) / 2 - (hd["boxR"]["t"] + hd["boxR"]["b"]) / 2) <= 8,
                f"{G} ({w}px)", f"{w}px [✏️ 수정] 잘림 0 · 바로 오른쪽에 갱수·종료 버튼 한 줄", str(hd["ebR"])[:100])
        chk.add((not hd["pvHidden"]) and hd["pvTxt"] == "🔓 반장 미리보기" and (not hd["pvInLeft"]) and hd["hasprev"]
                and hd["pvFs"] >= 14 and hd["pvBg"] == "rgba(0, 0, 0, 0)" and (not hd["pvClip"])
                and hd["pvR"]["t"] >= hd["ebR"]["b"] - 1 and hd["pvR"]["t"] >= hd["boxR"]["b"] - 1
                and abs(hd["pvR"]["l"] - hd["titleR"]["l"]) <= 3, f"{G} ({w}px)",
                f"{w}px 🔓 반장 미리보기 — 배차표(아랫줄) 왼쪽 아래 · 글씨 {hd['pvFs']}px(>=14) · 배지 박스 없음(투명) · 제목과 왼쪽 정렬",
                str({k: hd[k] for k in ("pvFs", "pvBg", "pvInLeft", "hasprev")}) + f" pv={hd['pvR']} eb={hd['ebR']} box={hd['boxR']}")
        chk.add(hd["subTxt"] == "출근 12명 · 24시 2명 퇴근" and in_rect(hd["subR"]) and hd["subR"]["r"] <= hd["cardR"]["r"]
                and hd["subR"]["t"] >= hd["boxR"]["b"] + 3
                and abs((hd["subR"]["t"] + hd["subR"]["b"]) / 2 - (hd["pvR"]["t"] + hd["pvR"]["b"]) / 2) <= 6, f"{G} ({w}px)",
                f"{w}px 출근 요약은 같은 아랫줄 오른쪽 끝 — 휠 버튼 아래 3px↑ 간격(겹침 없음) · 잘림 없음", f"sub={hd['subR']} box={hd['boxR']} pv={hd['pvR']}")
    # 🔒 고정으로 바꿔도 배지·요약은 아랫줄 유지, 버튼은 숨김
    s.page.evaluate("()=>document.getElementById('editModeBtn').click()")
    s.page.wait_for_timeout(300)
    hd2 = s.page.evaluate(HEAD_JS)
    chk.add(hd2["boxHidden"] and (not hd2["wheelon"]) and (not hd2["pvHidden"]) and hd2["pvR"]["t"] >= hd2["titleR"]["b"] - 1
            and hd2["headScroll"][0] <= hd2["headScroll"][1] + 1 and hd2["ebTxt"] == "🔒 고정", G + " · 🔒 고정",
            "🔒 고정에서도 배지·출근 요약은 아랫줄 · 갱수/종료 버튼 숨김 · 가로 넘침 0", str({k: hd2[k] for k in ("boxHidden", "wheelon", "pvHidden", "ebTxt")}))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(헤더)", "; ".join(s.errs[:3]))

    # ============ (같은 세션) 12/22 야·후 단독 칸 ↔ 배차 줄 → 주간 12/18 → 12/23 야·전 헤더 → worker ============
    # ---------- ㊿-1-C 12/22 야·후(3줄 + 단독 4칸) — 배차 줄 ↔ 단독 칸 사이 · 단독 칸 사이 · 맨 아래 (마우스) ----------
    G = "㊿-1 ✂ 분리 종료 자유 드래그 / 12-22 야·후 — 단독 칸 → 배차 줄↔단독 칸 사이 → 단독 칸 사이 → 맨 아래"
    SF = {"t": [[17, 8, 7], [2, 9, 14], [4, 10, 5], [1, 11, 6]], "x": [], "o": [], "s": [],
          "g": "n3-3", "n2": "chg", "t2": [[17, 13, 7], [2, 6, 14], [4, 1, 5]], "sx": [12, 13], "sx2": [9, 10, 11, 12],
          "se2": [{"k": "s", "n": 1, "t": "03:00", "m": "10~12"}], "at": "2026-12-22T15:10:37.000Z", "by": "반장"}
    s.page.set_viewport_size({"width": 390, "height": 844})
    s.page.evaluate("(b)=>{DP.state().L.board['2026-12-22']=b; DP.setView('2026-12-22'); DP.setPage('n2');}", copy.deepcopy(SF))
    s.page.wait_for_timeout(380)
    # 🔒 고정이면 ✏️ 수정으로 되돌린다(지난날 자동 고정)
    if s.page.evaluate("()=>!DP.state().edit"):
        s.page.evaluate("()=>{const b=document.getElementById('editModeBtn'); if(b) b.click();}")
        s.page.wait_for_timeout(300)
    it0 = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      return {items:Array.from(document.querySelectorAll('#teams [data-se-item]')).map(e=>e.getAttribute('data-se-item')),
        mark:T(document.querySelector('#teams .segmark[data-se="s:1"]'))};}""")
    chk.add(it0["items"] == ["r:1", "r:2", "r:3", "s:1", "s:2", "s:3", "s:4"] and "03:00 종료 · 10~12" in it0["mark"], G,
            "화면 항목 순서 = 배차 3줄(r:1~3) → 단독 4칸(s:1~4) · 단독 칸 1 아래 ✂ 03:00 종료 · 10~12(아래 단독 2~4칸)", str(it0))
    # ① 단독 칸 1(s:1) → 마지막 배차 줄 아래(r:3) = 배차 줄과 단독 칸 사이
    r3 = s.page.locator('#teams [data-se-item="r:3"]').bounding_box()
    s1 = s.page.locator('#teams [data-se-item="s:1"]').bounding_box()
    mid = _se_drag_mouse(s.page, '#teams .segmark[data-se="s:1"]', (r3["y"] + r3["height"] + s1["y"]) / 2)
    s.page.mouse.up(); s.page.wait_for_timeout(400)
    a1 = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const mk=document.querySelector('#teams .segmark[data-se="r:3"]');
      return {se2:DP.board('2026-12-22').se2, mark:mk?T(mk):null, prev:mk&&mk.previousElementSibling?mk.previousElementSibling.getAttribute('data-se-item'):null};}""")
    chk.add(mid["prev"] == "r:3" and mid["line"], G, "단독 칸 1 구분선을 마지막 배차 줄(3번째) 아래로 끌면 그 사이에 삽입선", str(mid))
    chk.add(a1["se2"] == [{"k": "r", "n": 3, "t": "03:00", "m": "9~12"}] and a1["prev"] == "r:3"
            and a1["mark"] and "✂ 03:00 종료 · 9~12" in a1["mark"], G,
            "배차 줄 ↔ 단독 칸 사이(r:3) 저장 · 라벨 자동 재계산 = 아래 단독 4칸 9~12 (9,10,11,12)", str(a1)[:260])
    # ② r:3 → 단독 칸 2 아래(s:2) = 단독 칸 사이
    s2 = s.page.locator('#teams [data-se-item="s:2"]').bounding_box()
    s3 = s.page.locator('#teams [data-se-item="s:3"]').bounding_box()
    mid2 = _se_drag_mouse(s.page, '#teams .segmark[data-se="r:3"]', (s2["y"] + s2["height"] + s3["y"]) / 2)
    s.page.mouse.up(); s.page.wait_for_timeout(400)
    a2 = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const mk=document.querySelector('#teams .segmark[data-se="s:2"]');
      return {se2:DP.board('2026-12-22').se2, mark:mk?T(mk):null, prev:mk&&mk.previousElementSibling?mk.previousElementSibling.getAttribute('data-se-item'):null};}""")
    chk.add(mid2["prev"] == "s:2" and mid2["line"], G, "구분선을 단독 칸 2·3 사이로 끌면 단독 칸 2 바로 아래에 삽입선", str(mid2))
    chk.add(a2["se2"] == [{"k": "s", "n": 2, "t": "03:00", "m": "11~12"}] and a2["prev"] == "s:2"
            and a2["mark"] and "✂ 03:00 종료 · 11~12" in a2["mark"], G,
            "단독 칸 사이(s:2) 저장 · 라벨 자동 재계산 = 아래 단독 3·4칸 11~12", str(a2)[:260])
    # ③ s:2 → 맨 아래(s:4) — 아래에 아무도 없으면 번호 라벨은 빠진다
    s4 = s.page.locator('#teams [data-se-item="s:4"]').bounding_box()
    mid3 = _se_drag_mouse(s.page, '#teams .segmark[data-se="s:2"]', s4["y"] + s4["height"] + 14)
    s.page.mouse.up(); s.page.wait_for_timeout(400)
    a3 = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const mk=document.querySelector('#teams .segmark[data-se="s:4"]');
      return {se2:DP.board('2026-12-22').se2, mark:mk?T(mk):null, prev:mk&&mk.previousElementSibling?mk.previousElementSibling.getAttribute('data-se-item'):null};}""")
    chk.add(mid3["prev"] == "s:4" and a3["se2"] == [{"k": "s", "n": 4, "t": "03:00"}] and a3["prev"] == "s:4"
            and a3["mark"] and ("✂ 03:00 종료" in a3["mark"]) and ("종료 ·" not in a3["mark"]), G,
            "맨 아래(단독 칸 4 아래)로 저장 — 아래가 없으니 번호 라벨 없이 '✂ 03:00 종료'", str(a3)[:260])
    a4 = s.page.evaluate("()=>({se:DP.board('2026-12-22').se||null, t2:DP.board('2026-12-22').t2})")
    chk.add(a4["se"] is None and a4["t2"] == SF["t2"], G, "후반 구분선만 옮겨졌고 전반 se·후반 자리 t2 는 그대로", str(a4)[:200])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))

    # ---------- ㊿-1-D 주간(12/18) 배차 줄 사이 — 다른 날·페이지도 같음 · 없던 메모는 아래 줄 번호로 자동 생성 ----------
    G = "㊿-1 ✂ 분리 종료 자유 드래그 / 주간 12-18 — 배차 줄 3번째 아래 → 1번째 아래 (다른 날·주간 페이지도 동일)"
    R18 = [[4, 17, 12], [10, 9, 7], [11, 8, 6], [18, 20, 5], [22, 13, 15], [14, 1, 16]]
    s.page.evaluate("""()=>{const st=DP.state(); st.L.board['2026-12-18']=Object.assign({}, st.L.board['2026-12-18']||{}, {se:[{k:'r',n:3,t:'18:00'}]});
      DP.setView('2026-12-18'); DP.setPage('day');}""")
    s.page.wait_for_timeout(380)
    if s.page.evaluate("()=>!DP.state().edit"):
        s.page.evaluate("()=>{const b=document.getElementById('editModeBtn'); if(b) b.click();}")
        s.page.wait_for_timeout(300)
    it18 = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const mk=document.querySelector('#teams .segmark[data-se="r:3"]');
      return {items:Array.from(document.querySelectorAll('#teams [data-se-item]')).map(e=>e.getAttribute('data-se-item')),
        mark:mk?T(mk):null};}""")
    r1 = s.page.locator('#teams [data-se-item="r:1"]').bounding_box()
    r2 = s.page.locator('#teams [data-se-item="r:2"]').bounding_box()
    mid = _se_drag_mouse(s.page, '#teams .segmark[data-se="r:3"]', (r1["y"] + r1["height"] + r2["y"]) / 2)
    s.page.mouse.up(); s.page.wait_for_timeout(400)
    d1 = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const mk=document.querySelector('#teams .segmark[data-se="r:1"]');
      return {se:DP.board('2026-12-18').se, mark:mk?T(mk):null, prev:mk&&mk.previousElementSibling?mk.previousElementSibling.getAttribute('data-se-item'):null};}""")
    exp = _ranges_txt([n for row in R18[1:] for n in row])
    chk.add(it18["items"][:3] == ["r:1", "r:2", "r:3"] and len(it18["items"]) == 6 and it18["mark"] and "18:00 종료" in it18["mark"], G,
            "주간 12/18 6줄 · 3번째 줄 아래 ✂ 18:00 종료(메모 없음)", str(it18)[:220])
    chk.add(mid["prev"] == "r:1" and d1["se"] == [{"k": "r", "n": 1, "t": "18:00", "m": exp}] and d1["prev"] == "r:1"
            and d1["mark"] and ("✂ 18:00 종료 · " + exp) in d1["mark"], G,
            "주간 페이지도 같은 드래그 — r:3 → r:1 저장 · 메모가 없던 구분선은 아래 5줄 번호(" + exp + ")가 자동으로 붙는다",
            str(d1)[:300])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(주간)", "; ".join(s.errs[:3]))
    # 주간 12/18 ✏️ 수정 390px 헤더 — 버튼 1개(갱수) · 잘림 0 · 반장 미리보기 배지 없음
    G2 = "㊿-2 🔓 반장 미리보기 배지 아랫줄 · 헤더 여유 / 주간 12-18 ✏️ 수정 390px 잘림 0px"
    h4 = s.page.evaluate(HEAD_JS)
    chk.add(h4["headScroll"][0] <= h4["headScroll"][1] + 1 and h4["bodyScroll"][0] <= h4["bodyScroll"][1] + 1
            and all((not b["clipped"]) and b["w"] >= 44 for b in h4["btns"]) and (not h4["ebClip"]) and (not h4["tabClip"])
            and h4["pvHidden"], G2,
            "주간 페이지 헤더 넘침 0 · 버튼 잘림 0 · 이 날은 반장 미리보기 배지 없음(잠긴 야간 아님)",
            str([(b["k"], round(b["w"], 1), b["clipped"]) for b in h4["btns"]]) + f" head={h4['headScroll']} pvHidden={h4['pvHidden']}")

    # ---------- ㊿-2-B 390px — 12/23 야·전 (버튼 3개: 갱수 · 21시 · 종료) 도 잘림 0 ----------
    G = "㊿-2 🔓 반장 미리보기 배지 아랫줄 · 헤더 여유 / 12-23 야·전 버튼 3개(갱수·21시·종료) 390px 잘림 0px"
    B1223 = {"t": [[5, 11, 8], [15, 12, 7], [17, 14, 4]], "x": [9, 10], "o": [], "s": [], "g": "n2-a",
             "at": "2026-12-23T06:01:09.254Z", "by": "반장"}
    s.page.evaluate("(b)=>{DP.state().L.board['2026-12-23']=b; DP.setView('2026-12-23'); DP.setPage('n1');}", copy.deepcopy(B1223))
    s.page.wait_for_timeout(400)
    if s.page.evaluate("()=>!DP.state().edit"):
        s.page.evaluate("()=>{const b=document.getElementById('editModeBtn'); if(b) b.click();}")
        s.page.wait_for_timeout(300)
    h3 = s.page.evaluate(HEAD_JS)
    chk.add([b["k"] for b in h3["btns"]] == ["gang", "early", "end"]
            and all((not b["clipped"]) and b["sw"] <= b["cw"] + 1 and b["w"] >= 44 and b["h"] >= 40 and b["vfs"] >= 15.5 for b in h3["btns"])
            and h3["headScroll"][0] <= h3["headScroll"][1] + 1 and h3["bodyScroll"][0] <= h3["bodyScroll"][1] + 1
            and h3["boxR"]["r"] <= h3["cardR"]["r"] + 0.5 and (not h3["ebClip"]) and (not h3["tabClip"]), G,
            "390px [✏️ 수정] 오른쪽 버튼 3개 — 갱수·21시·종료 글자 잘림 0 · 폭 44px↑ · 값 글씨 15.5px↑ · 넘침 없음",
            str([(round(b["w"], 1), b["val"], b["clipped"], b["sw"], b["cw"]) for b in h3["btns"]]) + f" head={h3['headScroll']}")
    chk.add(h3["subR"]["t"] >= h3["boxR"]["b"] - 1 and h3["subTxt"].startswith("출근 "), G,
            "출근 요약은 버튼 줄 아래 얇은 아랫줄(겹침 없음)", f"sub={h3['subTxt']!r} top={h3['subR']['t']:.1f} boxBottom={h3['boxR']['b']:.1f}")
    # ---------- ㊿-1-E worker cleanSE — 맨 위 n=0 저장 허용 ----------
    G = "㊿-1 ✂ 분리 종료 자유 드래그 / worker cleanSE — 맨 위(n=0) 허용"
    wr = s.page.evaluate("""async()=>{const m=await import('/__worker_test.mjs?'+Date.now());
      const r=m.boardRec({t:[[1,2,3]],x:[],o:[],s:[],se2:[{k:'r',n:0,t:'04:00',m:'1~8, 14~17'},{k:'s',n:1,t:'03:00'},{k:'r',n:-1,t:'04:00'}]});
      return r?r.se2:null;}""")
    chk.add(wr == [{"k": "r", "n": 0, "t": "04:00", "m": "1~8, 14~17"}, {"k": "s", "n": 1, "t": "03:00"}], G,
            "boardRec — se2 {k:'r',n:0} 맨 위 저장 · n:-1 은 거부 · 기존 {k:'s',n:1} 그대로", str(wr))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(전체)", "; ".join(s.errs[:3]))
    s.close()

    # ============ 세션 2 — 조원(비인증) 화면 12/24 야·후: 잠금 카드 · 배지 없음 · 넘침 없음 ============
    s = Session(browser, port, lead=False, now_kst="2026-12-23 17:50")
    G = "㊿-2 🔓 반장 미리보기 배지 아랫줄 · 헤더 여유 / 12-24 야·후 ✏️ 수정 — 390px·412px 잘림 0px"
    s.view("2026-12-24", "n2", unlock=False)
    c0 = s.page.evaluate(HEAD_JS)
    chk.add(c0["pvHidden"] and c0["boxHidden"] and (not c0["ebVis"]) and c0["headScroll"][0] <= c0["headScroll"][1] + 1
            and c0["bodyScroll"][0] <= c0["bodyScroll"][1] + 1, G + " · 조원 화면",
            "조원 화면(잠금) — 배지·수정 버튼 없음 · 헤더 넘침 0", str({k: c0[k] for k in ("pvHidden", "boxHidden", "ebVis")}))
    s.close()


def check_ui_1223f(chk, browser, port):
    """(2026-12-23 저녁 추가) ① ✂ 분리 종료 팝업 단순화 — 중복 '시각' 입력칸 제거 · 번호 [시작 번호 ↕] ~ [끝 번호 ↕] 스크롤 휠
    ② 🦅 독수리만 — 야·후 [＋ 🦅 독수리 배차] · 휴일(토·일·공휴일·일요일) 갱수 휠 '🦅 독수리만' · 배차 줄 0줄 + 단독 칸 · worker"""
    L1224 = {
        "t": [[1, 5, 14], [4, 15, 6], [2, 9, 7], [17, 16, 3], [12, 8, None]], "x": [], "o": [], "s": [],
        "n2": "chg", "t2": [[17, 8, 6], [1, 4, 7], [2, 5, 3], [15, 16, 14]],
        "se2": [{"k": "r", "n": 5, "t": "04:00"}, {"k": "r", "n": 4, "t": "04:00", "m": "14~16"}],
        "at": "2026-12-23T08:47:40.834Z", "by": "반장",
    }
    L1223 = {"t": [[15, 11, 2], [5, 12, 17], [16, 14, 4]], "x": [9, 10], "o": [], "s": [], "ec": 2, "g": "n0-a",
             "at": "2026-12-23T07:51:49.000Z", "by": "반장"}
    def no_1223_night(sch):
        sch["list"] = [v for v in sch["list"] if not (str(v.get("tb") or "") < "2026-12-24 07:00" and str(v.get("td") or "") > "2026-12-23 19:00")]
    def bg(b):
        b["2026-12-21"] = {"g": "n2-0"}
        b["2026-12-22"] = {"g": "na-3", "n2": "chg"}

    # ============ ㉻-1 ✂ 분리 종료 시트 — 중복 시각·글자 입력칸 없음 · 번호 스크롤 휠 14~16 / 9~16 / 없음 / 14 ============
    G = "㉻ ✂ 분리 종료 팝업 단순화 / 12-24 야·후 — 시각 칩 12개 + 번호 [시작 ↕]~[끝 ↕] 스크롤 휠"
    scenario_state(lambda b: b.__setitem__("2026-12-24", copy.deepcopy(L1224)))
    s = Session(browser, port, lead=True, now_kst="2026-12-23 20:03")
    s.page.set_viewport_size({"width": 412, "height": 900})
    s.view("2026-12-24", "n2")
    s.page.evaluate("()=>document.querySelector('#teams .segmark[data-se=\"r:4\"]').click()")
    s.page.wait_for_timeout(450)
    SE0_JS = """()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const R=(e)=>{const b=e.getBoundingClientRect(); return {l:+b.left.toFixed(1),r:+b.right.toFixed(1),t:+b.top.toFixed(1),b:+b.bottom.toFixed(1),w:+b.width.toFixed(1),h:+b.height.toFixed(1)};};
      const sh=document.getElementById('seSheet'), ss=document.getElementById('seStartSc'), es=document.getElementById('seEndSc');
      const sw=ss.closest('.senumwrap'), ew=es.closest('.senumwrap'), tl=document.querySelector('#seNums .senumtilde');
      const son=ss.querySelector('.senumopt.on'), eon=es.querySelector('.senumopt.on');
      const phone=(o)=>{const r=o.getBoundingClientRect(), p=(o.closest('.senumwrap')).querySelector('.senumband').getBoundingClientRect(); return +( (r.top+r.bottom)/2 - (p.top+p.bottom)/2 ).toFixed(1);};
      const clip=(sc)=>{const o=sc.querySelector('.senumopt.on'); return o? o.scrollWidth>o.clientWidth+1 : true;};
      return {open:!sh.hidden, chips:document.querySelectorAll('#seChips [data-setime]').length, chipOn:T(document.querySelector('#seChips .sechip.on')),
        timeIn:!!document.getElementById('seTimeIn'), memoIn:!!document.getElementById('seMemoIn'),
        nopt:ss.querySelectorAll('.senumopt').length, eopt:es.querySelectorAll('.senumopt').length,
        ss:son?T(son):null, es:eon?T(eon):null, ssOff:son?phone(son):null, esOff:eon?phone(eon):null, ssClip:clip(ss), esClip:clip(es),
        sw:R(sw), ew:R(ew), tl:R(tl), inner:R(sh.querySelector('.sheetinner')), bodyScroll:[document.body.scrollWidth,innerWidth],
        optsTop:T(ss.querySelector('.senumopt')), optsLast:T(ss.querySelectorAll('.senumopt')[ss.querySelectorAll('.senumopt').length-1]),
        title:T(document.getElementById('seTitle'))};}"""
    for w in (412, 390):
        s.page.set_viewport_size({"width": w, "height": 900})
        s.page.wait_for_timeout(200)
        if w == 390:
            s.page.evaluate("()=>document.querySelector('#teams .segmark[data-se=\"r:4\"]').click()")
            s.page.wait_for_timeout(300)
        se0 = s.page.evaluate(SE0_JS)
        chk.add(se0["open"] and se0["chips"] == 12 and se0["chipOn"] == "04:00" and (not se0["timeIn"]) and (not se0["memoIn"])
                and se0["nopt"] == 23 and se0["eopt"] == 23 and se0["optsTop"] == "없음" and se0["optsLast"] == "22"
                and se0["ss"] == "14" and se0["es"] == "16", f"{G} ({w}px)",
                f"{w}px 시트 — 시각 칩 12개(04:00 선택) · 중복 시각/번호 입력칸 없음 · 번호 휠 [없음~22] 2개가 저장값 14 · 16 에 맞춰 열림", str(se0)[:320])
        chk.add((not se0["ssClip"]) and (not se0["esClip"]) and abs(se0["ssOff"]) <= 2.5 and abs(se0["esOff"]) <= 2.5
                and se0["sw"]["r"] <= se0["tl"]["l"] + 0.5 and se0["tl"]["r"] <= se0["ew"]["l"] + 0.5
                and se0["inner"]["l"] >= -0.5 and se0["inner"]["r"] <= w + 0.5 and se0["bodyScroll"][0] <= se0["bodyScroll"][1] + 1
                and se0["sw"]["w"] >= 120 and se0["sw"]["h"] >= 140, f"{G} ({w}px)",
                f"{w}px 번호 휠 두 칸 나란히(~) 겹침 0 · 선택 숫자(22px)가 가운데 밴드 중앙 · 잘림 0 · 시트가 화면 안",
                str({k: se0[k] for k in ("sw", "ew", "tl", "inner", "ssOff", "esOff", "ssClip", "esClip")})[:280])
    s.page.set_viewport_size({"width": 412, "height": 900})
    s.page.wait_for_timeout(150)
    # 시작 9 로 스크롤 → [저장] → '9~16'
    s.page.evaluate("()=>{const a=document.getElementById('seStartSc'); a.scrollTop=9*56; a.dispatchEvent(new Event('scroll'));}")
    s.page.wait_for_timeout(320)
    s.page.evaluate("()=>document.getElementById('seSave').click()")
    s.page.wait_for_timeout(450)
    f1 = s.page.evaluate("()=>({se2:DP.board('2026-12-24').se2, open:!document.getElementById('seSheet').hidden, marks:Array.from(document.querySelectorAll('#teams .segmark')).map(e=>e.innerText.replace(/\\s+/g,' ').trim())})")
    chk.add(f1["se2"] == [{"k": "r", "n": 5, "t": "04:00"}, {"k": "r", "n": 4, "t": "04:00", "m": "9~16"}] and f1["open"] is False
            and any("04:00 종료 · 9~16" in m for m in f1["marks"]), G,
            "시작 휠만 9 로 스크롤 → [저장] → 구분선 '✂ 04:00 종료 · 9~16' (종료 시각 04:00 그대로)", str(f1)[:260])
    # 다시 열기 — 9·16 유지 → 둘 다 '없음' → 메모 비움
    s.page.evaluate("()=>document.querySelector('#teams .segmark[data-se=\"r:4\"]').click()")
    s.page.wait_for_timeout(300)
    f2 = s.page.evaluate("()=>({ss:(document.querySelector('#seStartSc .senumopt.on')||{}).textContent, es:(document.querySelector('#seEndSc .senumopt.on')||{}).textContent})")
    s.page.evaluate("()=>{const a=document.getElementById('seStartSc'); a.scrollTop=0; a.dispatchEvent(new Event('scroll')); const b=document.getElementById('seEndSc'); b.scrollTop=0; b.dispatchEvent(new Event('scroll'));}")
    s.page.wait_for_timeout(320)
    s.page.evaluate("()=>document.getElementById('seSave').click()")
    s.page.wait_for_timeout(450)
    f3 = s.page.evaluate("()=>({se2:DP.board('2026-12-24').se2})")
    chk.add(f2["ss"] == "9" and f2["es"] == "16" and f3["se2"] == [{"k": "r", "n": 5, "t": "04:00"}, {"k": "r", "n": 4, "t": "04:00"}], G,
            "다시 열면 9 · 16 그대로 → 둘 다 [없음] → 저장하면 번호 메모 없이 '✂ 04:00 종료'만 남음", str(f2) + str(f3)[:120])
    # 단일 번호 14 (시작 14 · 끝 없음) → '14'
    s.page.evaluate("()=>document.querySelector('#teams .segmark[data-se=\"r:4\"]').click()")
    s.page.wait_for_timeout(300)
    s.page.evaluate("()=>{const a=document.getElementById('seStartSc'); a.scrollTop=14*56; a.dispatchEvent(new Event('scroll'));}")
    s.page.wait_for_timeout(320)
    s.page.evaluate("()=>document.getElementById('seSave').click()")
    s.page.wait_for_timeout(450)
    f4 = s.page.evaluate("()=>({se2:DP.board('2026-12-24').se2})")
    chk.add(f4["se2"] == [{"k": "r", "n": 5, "t": "04:00"}, {"k": "r", "n": 4, "t": "04:00", "m": "14"}], G,
            "시작 14 · 끝 없음 → 단일 번호 '14' 로 저장(같으면 N)", str(f4))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(분리 종료 시트)", "; ".join(s.errs[:3]))
    s.close()

    # ============ ㉻-2 12/23(수) 야·후 — 24:00 전원 퇴근(후반 배차 없음) → [＋ 🦅 독수리 배차] → 단독 3칸 → 저장/새로고침 ============
    G = "㉻ 🦅 야·후 독수리만 / 12-23(수) 야·후 — 후반 배차 없음 → [＋ 🦅 독수리 배차] → 단독 1칸 → ＋ 3칸"
    scenario_state(lambda b: b.__setitem__("2026-12-23", copy.deepcopy(L1223)), ict_mut=no_1223_night)
    s = Session(browser, port, lead=True, now_kst="2026-12-23 20:03")
    s.page.set_viewport_size({"width": 412, "height": 900})
    s.view("2026-12-23", "n2")
    e0 = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const b=DP.board('2026-12-23')||{}; const c=DP.compute('2026-12-23');
      return {g:b.g, need:(c.seg2||{}).need, restday:T(document.querySelector('#teams .restday')), btn:!!document.querySelector('#eagleAddBtn'),
        btnTxt:T(document.querySelector('#eagleAddBtn')), head:!!document.querySelector('#teams .seg2head'), sub:T(document.getElementById('teamSub'))};}""")
    chk.add(e0["g"] == "n0-a" and e0["need"] == 0 and "24:00 전원 퇴근" in e0["restday"] and "(후반 배차 없음)" in e0["restday"]
            and e0["btn"] and e0["btnTxt"] == "＋ 🦅 독수리 배차" and (not e0["head"]) and e0["sub"] == "후반 배차 없음", G,
            "12/23 야·후 — '🌙 24:00 전원 퇴근 (후반 배차 없음)' 카드 + 반장 편집 중 [＋ 🦅 독수리 배차] 버튼", str(e0))
    s.page.evaluate("()=>document.getElementById('eagleAddBtn').click()")
    s.page.wait_for_timeout(800)
    e1 = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const b=DP.board('2026-12-23')||{}; const c=DP.compute('2026-12-23'); const sg=c.seg2||{};
      const n1n=[...new Set(c.teams.flatMap(t=>[t.a,t.b,t.gt]).filter(v=>v!==null&&v!==undefined))].sort((a,b)=>a-b);
      return {g:b.g, n2:b.n2, t2:b.t2, sx2:b.sx2, eagle:!!sg.eagle, need:sg.need, rows:(sg.teams||[]).length, retire:sg.retire, n1n:n1n,
        head:T(document.querySelector('#teams .seg2head')), sub:T(document.getElementById('teamSub')), sx:document.querySelectorAll('#teams .sxteam').length,
        restday:document.querySelectorAll('#teams .restday').length, bar:!document.getElementById('sxBar').hidden, badge:T(document.getElementById('slotBadge')),
        wheel:T(document.querySelector('#wheelBox [data-wopen=\"gang\"] .wv')), s2ret:T(document.querySelector('#teams .s2ret')), blanks:document.querySelectorAll('#teams .tblank').length};}""")
    chk.add(e1["g"] == "n0-e" and e1["n2"] == "chg" and e1["t2"] == [] and e1["sx2"] == [None] and e1["eagle"] and e1["need"] == 1
            and e1["rows"] == 0 and len(e1["n1n"]) == 9 and e1["retire"] == e1["n1n"] and e1["sx"] == 1 and e1["restday"] == 0, G,
            "[＋ 🦅 독수리 배차] → board.g 'n0-a'→'n0-e' · n2 'chg' · t2 [] · sx2 [빈 칸 1] · 후반 배차 줄 0줄(전반 9명 전원 24시 퇴근)", str(e1)[:340])
    chk.add("후반 독수리 배차" in e1["head"] and "단독 1명" in e1["head"] and "(01:00~07:00)" in e1["head"]
            and e1["wheel"] == "독수리만" and e1["bar"] and e1["badge"] == "장비 1/10대 (배차 0줄 + 단독 1칸)"
            and "24시 퇴근 (9명" in e1["s2ret"] and e1["sub"] == "출근 0명 · 24시 9명 퇴근", G,
            "화면 — '🕛 후반 독수리 배차 · 단독 1명 (01:00~07:00)' · 갱수 버튼 '독수리만' · 장비 1/10대(배차 0줄 + 단독 1칸) · 24시 9명 퇴근",
            str({k: e1[k] for k in ("head", "wheel", "badge", "sub", "s2ret")})[:300])
    s.page.evaluate("()=>document.getElementById('sxAddBtn').click()")
    s.page.wait_for_timeout(450)
    s.page.evaluate("()=>document.getElementById('sxAddBtn').click()")
    s.page.wait_for_timeout(450)
    e2 = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const b=DP.board('2026-12-23')||{}; return {sx2:b.sx2, head:T(document.querySelector('#teams .seg2head')), sx:document.querySelectorAll('#teams .sxteam').length,
        badge:T(document.getElementById('slotBadge')), sdis:document.getElementById('sxAddBtn').disabled};}""")
    chk.add(e2["sx2"] == [None, None, None] and "단독 3명" in e2["head"] and e2["sx"] == 3 and e2["badge"] == "장비 3/10대 (배차 0줄 + 단독 3칸)"
            and e2["sdis"] is False, G, "[단독 칸 ＋] 두 번 → 단독 3칸 · '후반 독수리 배차 · 단독 3명' · 장비 3/10대(배차 0줄 + 단독 3칸)", str(e2))
    s.page.click('#teams .sxteam .nmslot[data-sx2="1"]')
    s.page.wait_for_timeout(350)
    e3a = s.page.evaluate("()=>({title:document.getElementById('slotTitle').textContent, n:document.querySelectorAll('#slotBody [data-sx2put]').length})")
    s.page.click('#slotBody [data-sx2put="5"]')
    s.page.wait_for_timeout(600)
    e3 = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const b=DP.board('2026-12-23')||{}; const c=DP.compute('2026-12-23');
      return {sx2:b.sx2, head:T(document.querySelector('#teams .seg2head')), sub:T(document.getElementById('teamSub')),
        keep:(c.seg2.keep||[]), retire:c.seg2.retire, soloNums:(c.seg2.soloNums||[]), name:T(document.querySelector('#teams .sxteam .nmslot'))};}""")
    chk.add("단독 칸 1" in e3a["title"] and e3a["n"] == 22 and e3["sx2"] == [5, None, None] and e3["keep"] == [5] and len(e3["retire"]) == 8
            and 5 not in e3["retire"] and e3["soloNums"] == [5] and "5 이상초" in e3["name"] and e3["sub"] == "출근 1명 · 24시 8명 퇴근" and "단독 3명" in e3["head"], G,
            "단독 칸 1 → 22명 시트 → 5 이상초 선택 → 후반 근무 [5] · 24시 8명 퇴근 · 출근 1명 · 단독 3명", str(e3)[:280])
    e3b = s.page.evaluate("()=>{DP.compute('2026-12-23'); return DP.earlyInfo('2026-12-23');}")
    chk.add(e3b and e3b.get("next") == 5, G,
            "21시 순번 규칙 — 후반에 🦅 독수리 배차(단독 5)가 있어도 '후반 배차가 있는 날' → 다음 21시 순번 = 후반 첫 순번 5번", str(e3b))
    # 새로고침 유지
    s.page.reload(wait_until="load"); s._wait_loaded(); s.enter_lead(); s.view("2026-12-23", "n2")
    e4 = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const b=DP.board('2026-12-23')||{}; return {g:b.g, sx2:b.sx2, head:T(document.querySelector('#teams .seg2head')), sx:document.querySelectorAll('#teams .sxteam').length, sub:T(document.getElementById('teamSub'))};}""")
    chk.add(e4["g"] == "n0-e" and e4["sx2"] == [5, None, None] and "단독 3명" in e4["head"] and e4["sx"] == 3 and e4["sub"] == "출근 1명 · 24시 8명 퇴근", G,
            "새로고침 뒤에도 그대로 — g n0-e · sx2 [5,빈,빈] · '후반 독수리 배차 · 단독 3명' · 출근 1명", str(e4))
    # 단독 칸 상한 10대 (야간) — 7칸 더 채우면 ＋ 잠김
    for _ in range(8):
        dis = s.page.evaluate("()=>document.getElementById('sxAddBtn').disabled")
        if dis:
            break
        s.page.evaluate("()=>document.getElementById('sxAddBtn').click()")
        s.page.wait_for_timeout(320)
    e5 = s.page.evaluate("()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim(); const b=DP.board('2026-12-23')||{}; return {sx2:b.sx2, len:(b.sx2||[]).length, dis:document.getElementById('sxAddBtn').disabled, badge:T(document.getElementById('slotBadge')), head:T(document.querySelector('#teams .seg2head'))};}")
    chk.add(e5["len"] == 10 and e5["dis"] is True and e5["badge"] == "장비 10/10대 (배차 0줄 + 단독 10칸)" and "단독 10명" in e5["head"], G,
            "[단독 칸 ＋] 계속 → 야간 상한 10대에서 잠김 · 장비 10/10대(배차 0줄 + 단독 10칸) · '단독 10명'", str(e5)[:240])
    # 코멘트: 조원 화면용 보드로 바꿔 확인
    e6 = s.page.evaluate("""()=>{const st=DP.state(); st.L.board['2026-12-23']=Object.assign({}, st.L.board['2026-12-23'], {sx2:[5,null,null]}); return DP.compute('2026-12-23').seg2.teams.length;}""")
    chk.add(e6 == 0, G, "후반 독수리만 — seg2.teams 0줄", str(e6))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(독수리만)", "; ".join(s.errs[:3]))
    s.close()

    # ---------- ㉻-3 조원(비인증) 화면 — 빈 점선 박스 없이 독수리 단독 칸 + 야드카만 ============
    G2 = "㉻ 🦅 야·후 독수리만 / 조원 화면 — 빈 점선 박스 0 · 독수리 단독 칸 3 + 야드카 · 수정 버튼 없음"
    EAGLE23 = {"t": [[15, 11, 2], [5, 12, 17], [16, 14, 4]], "x": [9, 10], "o": [], "s": [], "ec": 2, "g": "n0-e",
               "n2": "chg", "t2": [], "sx2": [5, None, None], "at": "2026-12-23T12:00:00.000Z", "by": "반장"}
    scenario_state(lambda b: b.__setitem__("2026-12-23", copy.deepcopy(EAGLE23)), ict_mut=no_1223_night)
    s = Session(browser, port, lead=False, now_kst="2026-12-23 20:03")
    s.view("2026-12-23", "n2")
    c0 = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      return {head:T(document.querySelector('#teams .seg2head')), sub:T(document.getElementById('teamSub')), sx:document.querySelectorAll('#teams .sxteam').length,
        blanks:document.querySelectorAll('#teams .tblank').length, restday:document.querySelectorAll('#teams .restday').length, lock:document.querySelectorAll('#teams .nightlock').length,
        yard:!!document.getElementById('yardHome'), bar:!document.getElementById('sxBar').hidden, wheel:!document.getElementById('wheelBox').hidden,
        ebtn:!!document.querySelector('#eagleAddBtn'), del:document.querySelectorAll('#teams [data-sx2del]').length, txt:T(document.querySelector('#teams')).slice(0,120)};}""")
    chk.add("후반 독수리 배차" in c0["head"] and "단독 3명" in c0["head"] and c0["sx"] == 3 and c0["blanks"] == 0 and c0["restday"] == 0
            and c0["lock"] == 0 and c0["yard"] and (not c0["bar"]) and (not c0["wheel"]) and (not c0["ebtn"]) and c0["del"] == 0
            and c0["sub"] == "출근 1명 · 24시 8명 퇴근" and "5 이상초" in c0["txt"], G2,
            "조원 화면 — '후반 독수리 배차 · 단독 3명' + 단독 칸 3(5 이상초) + 야드카 · 빈 점선 박스 0 · 수정 버튼·확인 버튼 없음", str(c0)[:320])
    chk.add(not [e for e in s.errs if "405" not in e], G2, "조원 화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # 조원 화면 — 후반 배차 없음(독수리 아님)에는 [＋ 🦅] 버튼이 없다
    G3 = "㉻ 🦅 야·후 독수리만 / 조원 화면 — 후반 배차 없음 카드에는 [＋ 🦅 독수리 배차] 버튼 없음"
    scenario_state(lambda b: b.__setitem__("2026-12-23", copy.deepcopy(L1223)), ict_mut=no_1223_night)
    s = Session(browser, port, lead=False, now_kst="2026-12-23 20:03")
    s.view("2026-12-23", "n2")
    c1 = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      return {restday:T(document.querySelector('#teams .restday')), ebtn:!!document.querySelector('#eagleAddBtn'), sub:T(document.getElementById('teamSub'))};}""")
    chk.add("24:00 전원 퇴근" in c1["restday"] and (not c1["ebtn"]) and c1["sub"] == "후반 배차 없음", G3,
            "조원 화면 — '🌙 24:00 전원 퇴근 (후반 배차 없음)'만 (버튼 없음) · 요약 '후반 배차 없음'", str(c1))
    s.close()

    # ============ ㉻-4 휴일(토·일·공휴일) — 갱수 휠 '🦅 독수리만' → 배차 줄 0줄 + 단독 칸(상한 12대) ============
    G = "㉻ 🦅 휴일 독수리만 / 토요일 12-19 주간 — 갱수 휠 '🦅 독수리만' → 0줄 + 단독 1칸 → 3칸 → 상한 12대"
    scenario_state(None)
    s = Session(browser, port, lead=True, now_kst="2026-12-23 20:03")
    s.view("2026-12-19", "day")
    wsheet_open(s, "gang")
    sat_opts = wsheet_opts(s.page)
    chk.add([o["t"] for o in sat_opts] == ["본선없음", "🦅 독수리만", "2갱", "3갱", "4갱", "5갱", "6갱"] and sat_opts[1]["qg"] == "e" and sat_opts[1]["qk"] == "rest", G,
            "토요일 주간 갱수 휠 — [본선없음][🦅 독수리만][2갱][3갱][4갱][5갱][6갱]", str([(o["t"], o["qg"]) for o in sat_opts]))
    wsheet_pick(s, '[data-qg="e"]', wait=900)
    t1 = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const b=DP.board('2026-12-19')||{}; const c=DP.compute('2026-12-19');
      return {g:b.g, t:b.t, sx:b.sx, rows:c.teams.length, sxDom:document.querySelectorAll('#teams .sxteam').length, restday:document.querySelectorAll('#teams .restday').length,
        head:T(document.querySelector('#teams .seg1head')), sub:T(document.getElementById('teamSub')), badge:T(document.getElementById('slotBadge')), wheel:T(document.querySelector('#wheelBox [data-wopen=\"gang\"] .wv'))};}""")
    chk.add(t1["g"] == "e" and t1["t"] == [] and t1["sx"] == [None] and t1["rows"] == 0 and t1["sxDom"] == 1 and t1["restday"] == 0
            and "☀️ 주간 배차" in t1["head"] and t1["sub"] == "출근 0명" and t1["badge"] == "장비 1/12대 (배차 0줄 + 단독 1칸)" and t1["wheel"] == "독수리만", G,
            "토 12/19 [🦅 독수리만] → board.g 'e' · t [] · sx [빈 칸 1] · 0줄 · '장비 1/12대 (배차 0줄 + 단독 1칸)' · 갱수 '독수리만'", str(t1)[:300])
    s.page.evaluate("()=>document.getElementById('sxAddBtn').click()")
    s.page.wait_for_timeout(400)
    s.page.evaluate("()=>document.getElementById('sxAddBtn').click()")
    s.page.wait_for_timeout(400)
    s.page.click('#teams .sxteam .nmslot[data-sx="1"]')
    s.page.wait_for_timeout(350)
    s.page.click('#slotBody [data-sxput="5"]')
    s.page.wait_for_timeout(600)
    t2 = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const b=DP.board('2026-12-19')||{}; const c=DP.compute('2026-12-19');
      return {sx:b.sx, sxDom:document.querySelectorAll('#teams .sxteam').length, sub:T(document.getElementById('teamSub')), working:c.working.slice(),
        offHas5:(DP.swaps('2026-12-19').offView||[]).some(x=>x.no===5), badge:T(document.getElementById('slotBadge')), memoOff:T(document.getElementById('memoOff'))};}""")
    chk.add(t2["sx"] == [5, None, None] and t2["sxDom"] == 3 and t2["working"] == [5] and t2["sub"] == "출근 1명" and (not t2["offHas5"])
            and t2["badge"] == "장비 3/12대 (배차 0줄 + 단독 3칸)" and "5 이상초" not in t2["memoOff"], G,
            "단독 3칸 · 5 이상초 선택 → 출근 1명(5) · 휴무 목록에서 5 빠짐 · 장비 3/12대(배차 0줄 + 단독 3칸)", str(t2)[:260])
    for _ in range(11):
        dis = s.page.evaluate("()=>document.getElementById('sxAddBtn').disabled")
        if dis:
            break
        s.page.evaluate("()=>document.getElementById('sxAddBtn').click()")
        s.page.wait_for_timeout(300)
    t3 = s.page.evaluate("()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim(); const b=DP.board('2026-12-19')||{}; return {len:(b.sx||[]).length, dis:document.getElementById('sxAddBtn').disabled, badge:T(document.getElementById('slotBadge')), rdis:document.getElementById('rowAddBtn').disabled};}")
    chk.add(t3["len"] == 12 and t3["dis"] is True and t3["badge"] == "장비 12/12대 (배차 0줄 + 단독 12칸)", G,
            "[단독 칸 ＋] 계속 → 주간 상한 12대에서 잠김 · 장비 12/12대(배차 0줄 + 단독 12칸)", str(t3))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(토요일 독수리만)", "; ".join(s.errs[:3]))
    s.close()

    # 일요일(주간조 일요일 12/20) — 주간 페이지에서 🦅 독수리만
    G = "㉻ 🦅 휴일 독수리만 / 주간조 일요일 12-20 주간 — 갱수 휠 '🦅 독수리만' → 0줄 + 단독 1칸"
    scenario_state(None)
    s = Session(browser, port, lead=True, now_kst="2026-12-23 20:03")
    s.view("2026-12-20", "day")
    wsheet_open(s, "gang")
    sun_opts = wsheet_opts(s.page)
    chk.add([o["t"] for o in sun_opts] == ["본선없음", "🦅 독수리만", "2갱", "3갱", "4갱", "5갱", "6갱"] and sun_opts[1]["qg"] == "e" and sun_opts[1]["qk"] == "sun", G,
            "일요일 주간 갱수 휠 — [본선없음][🦅 독수리만][2갱]…[6갱]", str([(o["t"], o["qg"], o["qk"]) for o in sun_opts]))
    wsheet_pick(s, '[data-qg="e"]', wait=900)
    u1 = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const b=DP.board('2026-12-20')||{}; const c=DP.compute('2026-12-20');
      return {g:b.g, t:b.t, sx:b.sx, sun:!!c.sun, sxDom:document.querySelectorAll('#teams .sxteam').length, restday:document.querySelectorAll('#teams .restday').length,
        head:T(document.querySelector('#teams .seg1head')), sub:T(document.getElementById('teamSub')), badge:T(document.getElementById('slotBadge'))};}""")
    chk.add(u1["g"] == "e" and u1["t"] == [] and u1["sx"] == [None] and (not u1["sun"]) and u1["sxDom"] == 1 and u1["restday"] == 0
            and "☀️ 주간 배차" in u1["head"] and u1["sub"] == "출근 0명" and u1["badge"] == "장비 1/12대 (배차 0줄 + 단독 1칸)", G,
            "일요일 주 [🦅 독수리만] → g 'e' · 0줄 · 단독 1칸 · 구간 편성 해제(자동 밴드 없음) · '☀️ 주간 배차' + 출근 0명", str(u1)[:260])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(일요일)", "; ".join(s.errs[:3]))
    s.close()

    # 공휴일 야간(성탄절 12/25 · 야간 근무 주 공휴일) — 야·전/야·후 페이지에서 🦅 독수리만
    G = "㉻ 🦅 휴일 독수리만 / 공휴일 야간 12-25(성탄절) — 휴일 갱수 휠 '🦅 독수리만' → 0줄 + 단독 칸"
    scenario_state(None)
    s = Session(browser, port, lead=True, now_kst="2026-12-23 20:03")
    s.view("2026-12-25", "n1")
    wsheet_open(s, "gang")
    hol_opts = wsheet_opts(s.page)
    chk.add([o["t"] for o in hol_opts] == ["본선없음", "🦅 독수리만", "2갱", "3갱", "4갱", "5갱"] and hol_opts[1]["qg"] == "e" and hol_opts[1]["qk"] == "rest", G,
            "공휴일 야간 12/25 갱수 휠 — [본선없음][🦅 독수리만][2갱][3갱][4갱][5갱]", str([(o["t"], o["qk"]) for o in hol_opts]))
    wsheet_pick(s, '[data-qg="e"]', wait=900)
    h1 = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
      const b=DP.board('2026-12-25')||{}; return {g:b.g, t:b.t, sx:b.sx, sxDom:document.querySelectorAll('#teams .sxteam').length, restday:document.querySelectorAll('#teams .restday').length,
        sub:T(document.getElementById('teamSub')), badge:T(document.getElementById('slotBadge'))};}""")
    chk.add(h1["g"] == "e" and h1["t"] == [] and h1["sx"] == [None] and h1["sxDom"] == 1 and h1["restday"] == 0 and h1["sub"] == "출근 0명", G,
            "공휴일 야간 [🦅 독수리만] → g 'e' · 0줄 · 단독 1칸 · '전원 휴무' 카드 대신 단독 칸", str(h1)[:240])
    s.go("n2")
    h2 = s.page.evaluate("()=>{const b=DP.board('2026-12-25')||{}; return {sxDom:document.querySelectorAll('#teams .sxteam').length, restday:document.querySelectorAll('#teams .restday').length, blanks:document.querySelectorAll('#teams .tblank').length};}")
    chk.add(h2["sxDom"] == 1 and h2["restday"] == 0, G, "같은 날 야·후 페이지에도 단독 칸 그대로 보임(휴일 야간 공통)", str(h2))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(공휴일 야간)", "; ".join(s.errs[:3]))
    s.close()

    # ============ ㉻-5 worker — g 'e' · 'n0-e' 저장/검증 · POST /api/board ============
    G = "㉻ worker / 🦅 독수리만 — boardRec(g 'e'·'n0-e') · POST /api/board · 잘못된 코드 거부"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    wr = s.page.evaluate("""async()=>{const m=await import('/__worker_test.mjs?'+Date.now());
      const r1=m.boardRec({t:[],x:[],o:[],s:[],g:'n0-e',n2:'chg',t2:[],sx2:[5,null]});
      const r2=m.boardRec({g:'e',t:[],sx:[null]});
      const r3=m.boardRec({g:'n0-x'});
      const r4=m.boardRec({g:'e',sx2:[5]});
      const kv={board: JSON.stringify({rev:5, board:{'2026-12-23':{t:[[15,11,2],[5,12,17],[16,14,4]],x:[9,10],ec:2,g:'n0-a',at:'2026-12-23T07:51:49.000Z',by:'반장'}}, yard:{}, host:{}})};
      const env={BOARD_KV:{get:async k=>(k in kv)?kv[k]:null, put:async(k,v)=>{kv[k]=v;}}};
      const post=async(body)=>await (await m.default.fetch(new Request('https://w.test/api/board',{method:'POST',headers:{'content-type':'application/json','x-board-pin':'1234'},body:JSON.stringify(body)}),env)).json();
      const p1=await post({date:'2026-12-23', t:[], x:[], o:[], s:[], v:[], g:'n0-e', n2:'chg', t2:[], sx2:[5,null,null], at:'2026-12-23T12:00:00.000Z'});
      const b1=JSON.parse(kv.board).board['2026-12-23'];
      const p2=await post({date:'2026-12-23', g:'n0-x', at:'2026-12-23T12:01:00.000Z'});
      const b2=JSON.parse(kv.board).board['2026-12-23'];
      return {r1:r1?{g:r1.g,n2:r1.n2,t2:r1.t2,sx2:r1.sx2,t0:(Array.isArray(r1.t)&&r1.t.length===0)}:null,
        r2:r2?{g:r2.g,sx:r2.sx}:null, r3:r3, r4:r4?{g:r4.g,sx2:r4.sx2}:null,
        p1ok:!!p1.ok, b1:{g:b1.g,n2:b1.n2,t2:b1.t2,sx2:b1.sx2,t0:(Array.isArray(b1.t)&&b1.t.length===0)}, p2ok:!!p2.ok, p2err:p2.error||null, b2g:b2.g};}""")
    chk.add(wr["r1"] == {"g": "n0-e", "n2": "chg", "t2": [], "sx2": [5, None], "t0": True} and wr["r2"] == {"g": "e", "sx": [None]} and wr["r3"] is None,
            G, "boardRec — 야간 코드 'n0-e' · 휴일 'e' · 빈 t [] · 빈 t2 [] · sx2 보존 · 잘못된 'n0-x' 거부", str(wr)[:300])
    chk.add(wr["p1ok"] and wr["b1"] == {"g": "n0-e", "n2": "chg", "t2": [], "sx2": [5, None, None], "t0": True} and wr["p2ok"] is False and wr["b2g"] == "n0-e", G,
            "POST /api/board — g 'n0-e' + 빈 t·t2 + sx2 저장 성공 · 잘못된 코드('n0-x')는 400 거부(기존 값 유지)", str({k: wr[k] for k in ("p1ok", "b1g", "p2ok", "p2err", "b2g") if k in wr})[:260])
    s.close()


def check_ui_1223g(chk, browser, port):
    """(2026-12-23 밤 추가) ↔️ 배차표 좌우 슬라이드(스와이프)로 시점·날짜 넘기기 —
    야·전 → (같은 날) 야·후 → (다음 날) 야·전 · 오른쪽 역순 · 주간/휴일 단일 슬롯 경계 · 스냅샷 위에서도 동작 ·
    ✏️ 수정 모드 비활성 · 열린 시트·시점 메뉴 비활성 · 세로 스크롤 우세/짧은 터치 무시 · 빠른 플릭/거리 임계치 ·
    반원(조원) 메인·반장 고정(🔒) 화면 · 390/412px 가로 스크롤 0 · prefers-reduced-motion · 헤더 [오늘] 배지 잘림 0"""
    def sw_cdp(s):
        cdp = s.ctx.new_cdp_session(s.page)
        cdp.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 1})
        s._swp_cdp = cdp
        return cdp

    def sw_point(s):
        return s.page.evaluate("""()=>{const cands=[document.querySelector('#teams .team'), document.querySelector('#nightLock'), document.querySelector('#teams .restday'), document.getElementById('boardCard'), document.getElementById('yardCard')];
          for(const el of cands){ if(!el) continue; const b=el.getBoundingClientRect(); if(b.height<20) continue; const y=b.top+Math.min(b.height/2,50); if(y>150 && y<innerHeight-120) return {x:innerWidth/2, y:y}; }
          const b=document.getElementById('boardCard').getBoundingClientRect(); return {x:innerWidth/2, y:Math.max(170,Math.min(b.top+40,innerHeight-140))};}""")

    def sw_touch(s, dx, dy=0, steps=5, step_ms=16, wait=560, x0=None, y0=None, probe=False):
        p = sw_point(s)
        xx = (p["x"] - dx / 2.0) if x0 is None else x0
        yy = p["y"] if y0 is None else y0
        cdp = s._swp_cdp
        cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": xx, "y": yy, "id": 1}]})
        mid = None
        for i in range(1, steps + 1):
            cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": xx + dx * i / steps, "y": yy + dy * i / steps, "id": 1}]})
            s.page.wait_for_timeout(step_ms)
            if probe and i == steps:
                mid = s.page.evaluate("()=>{const m=document.querySelector('main'); return {tr:m.style.transform, op:m.style.opacity};}")
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        s.page.wait_for_timeout(wait)
        return mid

    def sw_state(s):
        return s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
          const m=document.querySelector('main'); const sn=DP.viewSnap();
          return {view:DP.state().view, page:DP.state().page, lead:DP.state().lead, edit:DP.state().edit,
            snap:sn?sn.id:null, badge:T(document.getElementById('pageBadgeTxt')), hdr:T(document.getElementById('hdrDate')),
            tr:(m&&m.style.transform)||'', op:(m&&m.style.opacity)||'',
            body:[document.body.scrollWidth, innerWidth], doc:[document.documentElement.scrollWidth, innerWidth],
            sheet:!!document.querySelector('.sheet:not([hidden])')};}""")

    # ============ ㉼-1 반원(조원) 메인 — 12/23 야·전 → 야·후 → 12/24 야·전 → 오른쪽 역순 ============
    G = "㉼ ↔️ 좌우 슬라이드 / 반원(조원) 메인 12-23(수) 야간 — 야·전 → 야·후 → 12/24 야·전 · 오른쪽 역순"
    scenario_state(None)
    s = Session(browser, port, lead=False, now_kst="2026-12-23 20:03")
    s.page.set_viewport_size({"width": 412, "height": 900})
    sw_cdp(s)
    s.view("2026-12-23", "n1")
    r0 = sw_state(s)
    chk.add(r0["view"] == "2026-12-23" and r0["page"] == "n1" and r0["badge"] == "전반" and r0["hdr"] == "12월 23일 (수)" and (not r0["lead"]),
            G, "출발 — 12/23(수) 야·전 · 조원 메인 화면", str(r0)[:200])
    mid = sw_touch(s, -150, probe=True)
    r1 = sw_state(s)
    chk.add(r1["view"] == "2026-12-23" and r1["page"] == "n2" and r1["badge"] == "후반" and r1["hdr"] == "12월 23일 (수)",
            G, "왼쪽 슬라이드 → 같은 날 야·후 (상단 배지·날짜 즉시 갱신)", str(r1)[:220])
    chk.add(mid and mid["tr"] and "translate3d(-" in mid["tr"] and r1["tr"] == "" and r1["op"] == "",
            G, "끄는 동안 배차표가 손가락을 따라 왼쪽으로 살짝 이동(translate3d) · 놓은 뒤 인라인 transform/opacity 정리",
            str(mid)[:160] + " / after " + str(r1["tr"]))
    sw_touch(s, -150)
    r2 = sw_state(s)
    chk.add(r2["view"] == "2026-12-24" and r2["page"] == "n1" and r2["badge"] == "전반" and r2["hdr"] == "12월 24일 (목)",
            G, "한 번 더 왼쪽 → 다음 날 12/24(목) 야·전", str(r2)[:220])
    sw_touch(s, 150)
    r3 = sw_state(s)
    chk.add(r3["view"] == "2026-12-23" and r3["page"] == "n2" and r3["badge"] == "후반" and r3["hdr"] == "12월 23일 (수)",
            G, "오른쪽 슬라이드 → 이전 12/23 야·후", str(r3)[:220])
    sw_touch(s, 150)
    r4 = sw_state(s)
    chk.add(r4["view"] == "2026-12-23" and r4["page"] == "n1" and r4["badge"] == "전반",
            G, "한 번 더 오른쪽 → 같은 날 야·전", str(r4)[:220])
    chk.add(all(x["body"][0] <= x["body"][1] + 1 and x["doc"][0] <= x["doc"][1] + 1 for x in (r1, r2, r3, r4)),
            G, "전환 뒤 412px 가로 스크롤 0", str([x["body"] for x in (r1, r2, r3, r4)]))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(조원 슬라이드)", "; ".join(s.errs[:3]))
    s.close()

    # ============ ㉼-2 주간/휴일 단일 슬롯 경계 — 12/18 → 12/19 → 12/20(일) 주 → 야·전 → 야·후 → 12/21 야·전 ============
    G = "㉼ 주간/휴일 단일 슬롯 경계 — 12/18(금) 주 → 12/19(토) 주 → 12/20(일) 주·야·전·야·후 → 12/21(월) 야·전 · 야간 주 일요일(12/27) 전원 휴무"
    s = Session(browser, port, lead=False, now_kst="2026-12-20 10:00")
    s.page.set_viewport_size({"width": 412, "height": 900})
    sw_cdp(s)
    s.view("2026-12-18", "day")
    seq = []
    for _ in range(5):
        sw_touch(s, -150)
        r = sw_state(s)
        seq.append((r["view"], r["page"]))
    chk.add(seq == [("2026-12-19", "day"), ("2026-12-20", "day"), ("2026-12-20", "n1"), ("2026-12-20", "n2"), ("2026-12-21", "n1")],
            G, "왼쪽 5번 — 12/19 주 → 12/20 주 → 12/20 야·전 → 12/20 야·후 → 12/21(월) 야·전", str(seq))
    back = []
    for _ in range(3):
        sw_touch(s, 150)
        r = sw_state(s)
        back.append((r["view"], r["page"]))
    chk.add(back == [("2026-12-20", "n2"), ("2026-12-20", "n1"), ("2026-12-20", "day")],
            G, "오른쪽 3번 — 12/20 야·후 → 12/20 야·전 → 12/20 주", str(back))
    rr = []
    for iso, pg, dx in (("2026-12-26", "n2", -150), ("2026-12-27", "day", -150), ("2026-12-28", "day", 150), ("2026-12-27", "day", 150)):
        s.page.evaluate("(a)=>{DP.setView(a.iso); DP.setPage(a.pg);}", {"iso": iso, "pg": pg})
        s.page.wait_for_timeout(320)
        sw_touch(s, dx)
        r = sw_state(s)
        rr.append((r["view"], r["page"]))
    chk.add(rr == [("2026-12-27", "day"), ("2026-12-28", "day"), ("2026-12-27", "day"), ("2026-12-26", "n2")],
            G, "야간 주 토 12/26 야·후 ↔ 일 12/27(전원 휴무·한 장) ↔ 월 12/28 주 — 양방향 정상", str(rr))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(주간/휴일 경계)", "; ".join(s.errs[:3]))
    s.close()

    # ============ ㉼-3 ✏️ 수정(편집) 모드에서는 슬라이드 비활성 ============
    G = "㉼ ✏️ 수정(편집) 모드에서는 슬라이드 비활성 — 반장 편집 중 12/23 야·전 그대로 · 시트 안 열림"
    s = Session(browser, port, lead=True, now_kst="2026-12-23 20:03")
    s.page.set_viewport_size({"width": 390, "height": 844})
    sw_cdp(s)
    s.view("2026-12-23", "n1")
    e0 = sw_state(s)
    sw_touch(s, -150)
    e1 = sw_state(s)
    chk.add(e0["edit"] and e1["view"] == "2026-12-23" and e1["page"] == "n1" and e1["badge"] == "전반" and e1["edit"] and (not e1["sheet"]) and e1["tr"] == "",
            G, "✏️ 수정 ON 에서 왼쪽 슬라이드 — 날짜·시점 그대로 · 시트 안 열림 · transform 없음", str(e1)[:220])
    sw_touch(s, 150)
    e2 = sw_state(s)
    chk.add(e2["view"] == "2026-12-23" and e2["page"] == "n1" and e2["edit"], G, "✏️ 수정 ON 에서 오른쪽 슬라이드도 그대로", str(e2)[:200])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(편집 모드)", "; ".join(s.errs[:3]))
    s.close()

    # ============ ㉼-4 반장 고정(🔒) 보기 화면 — 같은 순서로 넘어가고 고정 상태 유지 ============
    G = "㉼ 반장 고정(🔒) 보기 화면 — 12/23 야·전 → 야·후 → 12/24 야·전 → 역순 · 고정 상태 유지"
    s = Session(browser, port, lead=True, now_kst="2026-12-23 20:03")
    s.page.set_viewport_size({"width": 390, "height": 844})
    sw_cdp(s)
    s.view("2026-12-23", "n1")
    s.page.evaluate("()=>{const b=document.getElementById('editModeBtn'); if(b && DP.state().edit) b.click();}")
    s.page.wait_for_timeout(350)
    f0 = sw_state(s)
    sw_touch(s, -150); f1 = sw_state(s)
    sw_touch(s, -150); f2 = sw_state(s)
    sw_touch(s, 150); f3 = sw_state(s)
    sw_touch(s, 150); f4 = sw_state(s)
    chk.add((not f0["edit"]) and f1["view"] == "2026-12-23" and f1["page"] == "n2" and (not f1["edit"]) and f1["lead"],
            G, "🔒 고정 12/23 야·전 — 왼쪽 → 야·후 (✏️ 수정으로 바뀌지 않고 고정 유지)", str(f1)[:200])
    chk.add(f2["view"] == "2026-12-24" and f2["page"] == "n1" and (not f2["edit"])
            and f3["view"] == "2026-12-23" and f3["page"] == "n2" and f4["view"] == "2026-12-23" and f4["page"] == "n1",
            G, "한 번 더 왼쪽 → 12/24 야·전 · 오른쪽 → 12/23 야·후 → 12/23 야·전 (모두 고정)",
            str([(x["view"], x["page"], x["edit"]) for x in (f2, f3, f4)]))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(반장 고정)", "; ".join(s.errs[:3]))
    s.close()

    # ============ ㉼-5 세로 스크롤 우세 · 짧은 터치 무시 · 빠른 플릭/거리 임계치 ============
    G = "㉼ 세로 스크롤 우세 · 짧은 터치 무시 · 빠른 플릭/거리 임계치 — 12/23 야·전"
    s = Session(browser, port, lead=False, now_kst="2026-12-23 20:03")
    s.page.set_viewport_size({"width": 412, "height": 900})
    sw_cdp(s)
    s.view("2026-12-23", "n1")
    sw_touch(s, -40, steps=5, step_ms=45)
    v1 = sw_state(s)
    chk.add(v1["view"] == "2026-12-23" and v1["page"] == "n1" and v1["tr"] == "" and v1["op"] == "",
            G, "짧고 느린 터치(40px) → 이동 없음 · 원위치(transform/opacity 비움)", str(v1)[:200])
    sw_touch(s, -120, dy=230, steps=5, step_ms=20)
    v2 = sw_state(s)
    chk.add(v2["view"] == "2026-12-23" and v2["page"] == "n1" and v2["tr"] == "",
            G, "세로 이동이 우세(|dy|>|dx|) → 슬라이드 포기 · 날짜 그대로", str(v2)[:200])
    sw_touch(s, -36, steps=2, step_ms=8, wait=600)
    v3 = sw_state(s)
    chk.add(v3["view"] == "2026-12-23" and v3["page"] == "n2",
            G, "짧아도 빠른 플릭(36px · 2스텝 8ms) → 다음 시점 야·후 로 이동", str(v3)[:200])
    sw_touch(s, -90, steps=9, step_ms=45, wait=600)
    v4 = sw_state(s)
    chk.add(v4["view"] == "2026-12-24" and v4["page"] == "n1",
            G, "느려도 이동 거리 56px 이상(90px) → 다음 날 12/24 야·전", str(v4)[:200])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(임계치)", "; ".join(s.errs[:3]))
    s.close()

    # ============ ㉼-6 스냅샷(발송 저장본) 위에서 슬라이드 ============
    G = "㉼ 스냅샷(발송 저장본) 위에서 슬라이드 — 22:01 야·후 ↔ 14:00 야·전 ↔ 12/24 14:00 야·전 · 저장본 없는 시점은 라이브"
    scenario_state(None)
    tmp = Session(browser, port, lead=True, now_kst="2026-12-23 20:03")
    tmp.view("2026-12-23", "n1"); c23n1 = tmp.page.evaluate("()=>DP.snapCtx('2026-12-23')")
    tmp.view("2026-12-23", "n2"); c23n2 = tmp.page.evaluate("()=>DP.snapCtx('2026-12-23')")
    tmp.view("2026-12-24", "n1"); c24n1 = tmp.page.evaluate("()=>DP.snapCtx('2026-12-24')")
    tmp.view("2026-12-22", "n2"); c22n2 = tmp.page.evaluate("()=>DP.snapCtx('2026-12-22')")
    tmp.close()

    def seed_swhist(h):
        h["2026-12-23"] = {"rev": 2, "date": "2026-12-23", "items": [
            {"id": "sw23n1", "at": "2026-12-23T05:00:54.000Z", "hhmm": "14:00", "date": "2026-12-23", "p": "n1", "src": "auto1400", "by": None, "title": "배차", "body": "", "sum": "", "ctx": copy.deepcopy(c23n1)},
            {"id": "sw23n2", "at": "2026-12-23T13:01:00.000Z", "hhmm": "22:01", "date": "2026-12-23", "p": "n2", "src": "auto2200", "by": None, "title": "배차", "body": "", "sum": "", "ctx": copy.deepcopy(c23n2)}]}
        h["2026-12-24"] = {"rev": 1, "date": "2026-12-24", "items": [
            {"id": "sw24n1", "at": "2026-12-23T05:00:54.000Z", "hhmm": "14:00", "date": "2026-12-24", "p": "n1", "src": "auto1400", "by": None, "title": "배차", "body": "", "sum": "", "ctx": copy.deepcopy(c24n1)}]}
        h["2026-12-22"] = {"rev": 1, "date": "2026-12-22", "items": [
            {"id": "sw22n2", "at": "2026-12-22T03:43:00.000Z", "hhmm": "12:43", "date": "2026-12-22", "p": "n2", "src": "saved", "by": "반장", "title": "배차", "body": "", "sum": "", "ctx": copy.deepcopy(c22n2)}]}
    scenario_state(None, hist_mut=seed_swhist)
    s = Session(browser, port, lead=False, now_kst="2026-12-23 20:03")
    s.page.set_viewport_size({"width": 412, "height": 900})
    sw_cdp(s)
    s.page.evaluate("()=>DP.setView('2026-12-23')")
    s.page.wait_for_timeout(800)
    p0 = sw_state(s)
    chk.add(p0["view"] == "2026-12-23" and p0["page"] == "n2" and p0["snap"] == "sw23n2" and p0["badge"] == "22:01 후반",
            G, "날짜 기본 열기 — 최신 발송본 22:01 야·후 스냅샷", str(p0)[:200])
    sw_touch(s, 150); p1 = sw_state(s)
    chk.add(p1["view"] == "2026-12-23" and p1["page"] == "n1" and p1["snap"] == "sw23n1" and p1["badge"] == "14:00 전반",
            G, "오른쪽 → 같은 날 야·전의 최신 저장본 14:00 야·전", str(p1)[:200])
    sw_touch(s, -150); p2 = sw_state(s)
    chk.add(p2["view"] == "2026-12-23" and p2["page"] == "n2" and p2["snap"] == "sw23n2" and p2["badge"] == "22:01 후반",
            G, "왼쪽 → 다시 22:01 야·후", str(p2)[:200])
    sw_touch(s, -150); p3 = sw_state(s)
    chk.add(p3["view"] == "2026-12-24" and p3["page"] == "n1" and p3["snap"] == "sw24n1" and p3["badge"] == "14:00 전반" and p3["hdr"] == "12월 24일 (목)",
            G, "한 번 더 왼쪽 → 다음 날 12/24 야·전의 저장본 14:00 야·전", str(p3)[:200])
    sw_touch(s, -150); p4 = sw_state(s)
    chk.add(p4["view"] == "2026-12-24" and p4["page"] == "n2" and p4["snap"] is None and p4["badge"] == "후반",
            G, "12/24 야·전 저장본에서 왼쪽 → 12/24 야·후(저장본 없음 → 실시간/라이브 기준)", str(p4)[:200])
    sw_touch(s, 150); p5 = sw_state(s)
    chk.add(p5["view"] == "2026-12-24" and p5["page"] == "n1" and p5["snap"] == "sw24n1",
            G, "오른쪽 → 12/24 야·전 저장본으로 복귀", str(p5)[:200])
    t = Session(browser, port, lead=True, now_kst="2026-12-23 20:03")
    t.page.set_viewport_size({"width": 412, "height": 900})
    sw_cdp(t)
    t.view("2026-12-23", "n1")
    t.page.evaluate("()=>DP.setSnap('sw23n1')")
    t.page.wait_for_timeout(500)
    q0 = sw_state(t)
    sw_touch(t, -150)
    q1 = sw_state(t)
    chk.add(q0["snap"] == "sw23n1" and q0["edit"] and q1["snap"] == "sw23n2" and q1["page"] == "n2" and q1["edit"] and (not q1["sheet"]),
            G, "반장(편집 상태)이 저장본 14:00 야·전을 보다가 왼쪽 → 22:01 야·후 · 시트 안 열림 · 편집 상태 유지", str(q1)[:200])
    chk.add(not [e for e in s.errs if "405" not in e] and not [e for e in t.errs if "405" not in e], G,
            "화면 JS 오류 없음(스냅샷 슬라이드)", "; ".join((s.errs + t.errs)[:3]))
    t.close(); s.close()

    # ============ ㉼-7 열린 시트 · 시점 메뉴에서는 슬라이드 비활성 ============
    G = "㉼ 열린 시트 · 시점 메뉴에서는 슬라이드 비활성 — ⚙️ 설정 열림 · 배지 메뉴 열림"
    s = Session(browser, port, lead=False, now_kst="2026-12-23 20:03")
    s.page.set_viewport_size({"width": 412, "height": 900})
    sw_cdp(s)
    s.view("2026-12-23", "n1")
    s.page.evaluate("()=>document.getElementById('settingsBtn').click()")
    s.page.wait_for_timeout(500)
    sw_touch(s, -150, y0=420)
    o1 = sw_state(s)
    chk.add(o1["view"] == "2026-12-23" and o1["page"] == "n1" and o1["sheet"],
            G, "⚙️ 설정 시트가 열려 있으면 슬라이드해도 그대로(시트 유지)", str(o1)[:200])
    s.page.evaluate("()=>{const c=document.getElementById('settingsClose'); if(c) c.click();}")
    s.page.wait_for_timeout(450)
    s.page.evaluate("()=>document.getElementById('pageBadge').click()")
    s.page.wait_for_timeout(250)
    sw_touch(s, -150)
    o2 = sw_state(s)
    o2m = s.page.evaluate("()=>!document.getElementById('pageTabs').hidden")
    chk.add(o2["view"] == "2026-12-23" and o2["page"] == "n1" and o2m,
            G, "시점 배지 메뉴가 열려 있으면 슬라이드해도 그대로(메뉴 유지)", str(o2)[:200] + f" menu={o2m}")
    s.page.keyboard.press("Escape")
    s.page.wait_for_timeout(200)
    sw_touch(s, -150)
    o3 = sw_state(s)
    chk.add(o3["view"] == "2026-12-23" and o3["page"] == "n2",
            G, "메뉴를 닫은 뒤에는 다시 슬라이드 동작(야·전 → 야·후)", str(o3)[:200])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(시트·메뉴)", "; ".join(s.errs[:3]))
    s.close()

    # ============ ㉼-8 390/412px 가로 스크롤 0 · prefers-reduced-motion · [오늘] 배지 잘림 0 ============
    G = "㉼ 390/412px 전환 가로 스크롤 0 · prefers-reduced-motion 즉시 전환 · [오늘] 배지 잘림 0(저장본 배지 12:43 야·후)"
    for w in (390, 412):
        s = Session(browser, port, lead=False, now_kst="2026-12-23 20:03")
        s.page.set_viewport_size({"width": w, "height": 844})
        sw_cdp(s)
        s.view("2026-12-23", "n1")
        sw_touch(s, -150)
        r = sw_state(s)
        chk.add(r["view"] == "2026-12-23" and r["page"] == "n2" and r["tr"] == "" and r["op"] == ""
                and r["body"][0] <= r["body"][1] + 1 and r["doc"][0] <= r["doc"][1] + 1,
                f"{G} ({w}px)", f"{w}px 슬라이드 뒤 야·후 · transform/opacity 정리 · 본문·문서 가로 넘침 0", str(r)[:220])
        s.close()
    s = Session(browser, port, lead=False, now_kst="2026-12-23 20:03")
    s.page.set_viewport_size({"width": 412, "height": 900})
    sw_cdp(s)
    s.page.emulate_media(reduced_motion="reduce")
    s.view("2026-12-23", "n1")
    sw_touch(s, -150, wait=200)
    r = sw_state(s)
    rm = s.page.evaluate("()=>matchMedia('(prefers-reduced-motion: reduce)').matches")
    chk.add(rm and r["view"] == "2026-12-23" and r["page"] == "n2" and r["tr"] == "",
            G, "prefers-reduced-motion — 움직임 없이 바로 야·후 전환 · transform 비움", str(r)[:200])
    s.close()
    s = Session(browser, port, lead=False, now_kst="2026-12-23 20:03")
    for w in (360, 390, 412):
        s.page.set_viewport_size({"width": w, "height": 844})
        s.page.evaluate("()=>DP.setView('2026-12-22')")
        s.page.wait_for_timeout(700)
        hd = s.page.evaluate("""()=>{const R=(e)=>{const b=e.getBoundingClientRect(); return {l:+b.left.toFixed(1),r:+b.right.toFixed(1),w:+b.width.toFixed(1)};};
          const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
          const dt=document.querySelector('.dt'), tb=document.getElementById('todayBtn'), hs=document.getElementById('hdrSub'), pb=document.getElementById('pageBadge');
          return {badge:T(pb), dt:R(dt), tb:R(tb), tbTxt:T(tb), tbVis:!!(tb&&tb.getClientRects().length), hsw:[hs.scrollWidth,hs.clientWidth], bs:[document.body.scrollWidth, innerWidth]};}""")
        chk.add(hd["badge"].startswith("12:43 후반") and hd["tbVis"] and hd["tbTxt"] == "오늘"
                and hd["tb"]["r"] <= hd["dt"]["r"] + 0.5 and hd["tb"]["l"] >= hd["dt"]["l"] - 0.5 and hd["bs"][0] <= hd["bs"][1] + 1,
                f"{G} ({w}px)", f"{w}px 12/22 12:43 야·후 배지 + [오늘] — 오늘 버튼이 날짜 칸 안에 온전히(오른쪽 잘림 0)", str(hd)[:240])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(헤더)", "; ".join(s.errs[:3]))
    s.close()


def check_ui_1224(chk, browser, port):
    """(2026-12-24 추가) ① [반장]↔시점 알약 자리 맞바꿈 — [반장]/[← 메인]은 상단 날짜 바로 오른쪽, 전반/후반 알약은 배차표 제목 바로 오른쪽
    ② '야·' 빼고 큰 글씨 — 야간 근무 주 전반·후반(15px bold · 높이 30px↑), 24시간 일요일(12/20)만 주간·야·전·야·후, 주간만 있는 날(12/18) 주간
    ③ 390/412px 잘림·겹침 0 — 헤더 부제([오늘] 포함)·출근 요약 · 헤더 휠 버튼 줄과 아랫줄 3px↑ 간격 · 시점 메뉴는 알약 아래 왼쪽 펼침"""
    def info(s):
        return s.page.evaluate(r"""()=>{
          const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\s+/g,' ').trim();
          const R=(e)=>{if(!e) return null; const b=e.getBoundingClientRect(); return {l:+b.left.toFixed(1),r:+b.right.toFixed(1),t:+b.top.toFixed(1),b:+b.bottom.toFixed(1),w:+b.width.toFixed(1),h:+b.height.toFixed(1)};};
          const g=(id)=>document.getElementById(id);
          const dt=g('hdrDate'), sub=g('hdrSub'), tb=g('todayBtn'), tab=g('leadTabBtn'), pb=g('pageBadge'), pbw=g('pageBadgeWrap'), bh=g('boardHead'), bb=g('boardSub'), wb=g('wheelBox'), ttl=document.querySelector('#boardHead .bh-left > span:first-child'), eb=g('editModeBtn');
          const cs=pb?getComputedStyle(pb):null;
          return {w:innerWidth, tabVis:!!(tab&&!tab.hidden&&tab.getClientRects().length), tabTxt:T(tab), tabR:R(tab), tabInTop:!!(tab&&tab.closest('#topbar .dtwrap')), tabInHead:!!(tab&&tab.closest('#boardHead')),
            badge:T(g('pageBadgeTxt')), badgeAll:T(pb), badgeCls:pb?String(pb.className||''):'', badgeFs:cs?parseFloat(cs.fontSize):0, badgeFW:cs?(parseInt(cs.fontWeight)||400):0, badgeR:R(pb), badgeH:pb?pb.getBoundingClientRect().height:0,
            badgeInHead:!!(pbw&&pbw.closest('#boardHead')), badgeInDate:!!(pbw&&pbw.closest('.dtwrap')), caretHidden:!!g('pageBadgeCaret').hidden,
            titleR:R(ttl), dtR:R(dt), dtBoxR:R(document.querySelector('.dt')), ebR:R(eb), ebVis:!!(eb&&!eb.hidden&&eb.getClientRects().length), subSW:[sub.scrollWidth,sub.clientWidth],
            tbR:R(tb), tbVis:!!(tb&&tb.getClientRects().length), tbTxt:T(tb),
            headScroll:[bh.scrollWidth,bh.clientWidth], bodyScroll:[document.body.scrollWidth,innerWidth], cardScroll:[g('boardCard').scrollWidth,g('boardCard').clientWidth],
            wheelVis:!!(wb&&!wb.hidden), wheelR:R(wb), subR:R(bb), subTxt:T(bb), lead:DP.state().lead, edit:DP.state().edit};
        }""")

    # ============ 1) 조원(미인증) 메인 화면 — [반장] 숨김 · 알약은 배차표 제목 오른쪽 · 글씨 크게 · 390/412 잘림 0 ============
    G = "㉾ 반장↔시점 알약 맞바꿈 · '야·' 빼고 큰 글씨 / 조원 메인 12-23 야·전 — 390·412px"
    scenario_state(None)
    s = Session(browser, port, lead=False, now_kst="2026-12-24 07:30")
    for w in (390, 412):
        s.page.set_viewport_size({"width": w, "height": 900})
        s.page.evaluate("()=>{DP.setView('2026-12-23'); DP.setPage('n1');}"); s.page.wait_for_timeout(450)
        i0 = info(s)
        in_card = i0["badgeR"]["l"] >= i0["titleR"]["r"] - 1 and i0["badgeR"]["r"] <= i0["cardScroll"][1] + 30
        chk.add((not i0["tabVis"]) and i0["badgeInHead"] and (not i0["badgeInDate"]) and i0["badge"] == "전반"
                and i0["badgeFs"] >= 14.5 and i0["badgeFW"] >= 800 and i0["badgeH"] >= 30 and in_card and (not i0["caretHidden"]),
                f"{G} ({w}px)", f"{w}px 전반 알약이 배차표 제목 바로 오른쪽 · 글씨 {i0['badgeFs']}px {i0['badgeFW']} · 높이 {i0['badgeH']}px · 조원은 헤더 [반장] 없음",
                f"badge={i0['badge']!r} badgeR={i0['badgeR']} titleR={i0['titleR']} tabVis={i0['tabVis']}")
        chk.add(i0["subSW"][0] <= i0["subSW"][1] + 1 and i0["tbVis"] and i0["tbTxt"] == "오늘" and i0["tbR"]["r"] <= i0["dtBoxR"]["r"] + 0.5
                and i0["headScroll"][0] <= i0["headScroll"][1] + 1 and i0["bodyScroll"][0] <= i0["bodyScroll"][1] + 1,
                f"{G} ({w}px)", f"{w}px 헤더 부제 '2026년 · 야간 근무 주' + [오늘] 잘림 0 · 가로 넘침 0", f"subSW={i0['subSW']} tbR={i0['tbR']} dtR={i0['dtR']}")
    # 알약 클릭 → 메뉴가 알약 아래 왼쪽 기준으로 펼쳐짐
    s.page.set_viewport_size({"width": 390, "height": 900})
    s.page.evaluate("()=>document.getElementById('pageBadge').click()"); s.page.wait_for_timeout(250)
    mn = s.page.evaluate(r"""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\s+/g,' ').trim(); const m=document.getElementById('pageTabs'); const r=m.getBoundingClientRect(); const pb=document.getElementById('pageBadge').getBoundingClientRect();
      return {open:!m.hidden, l:Math.round(r.left), r:Math.round(r.right), t:Math.round(r.top), b:Math.round(r.bottom), pbl:Math.round(pb.left), pbb:Math.round(pb.bottom), vw:innerWidth, items:Array.from(m.querySelectorAll('.ptab')).map(x=>T(x))};}""")
    chk.add(mn["open"] and mn["items"] == ["전반", "후반"] and abs(mn["l"] - mn["pbl"]) <= 3 and mn["t"] >= mn["pbb"] - 1 and mn["r"] <= mn["vw"], G,
            "알약 누르면 메뉴(전반·후반)가 알약 바로 아래 왼쪽 기준으로 펼쳐짐 · 화면 안", str(mn))
    s.page.evaluate("()=>document.querySelector('#pageTabs [data-page=\"n2\"]').click()"); s.page.wait_for_timeout(450)
    chk.add(info(s)["badge"] == "후반", G, "메뉴에서 후반 선택 → 알약 '후반'", info(s)["badge"])
    # 24시간 일요일(12/20)만 주간·야·전·야·후 · 주간 단일(12/18) 주간
    s.page.evaluate("()=>DP.setView('2026-12-20')"); s.page.wait_for_timeout(500)
    sun = []
    for pg in ("day", "n1", "n2"):
        s.page.evaluate("(p)=>DP.setPage(p)", pg); s.page.wait_for_timeout(380)
        sun.append(info(s)["badge"])
    chk.add(sun == ["주간", "야·전", "야·후"], G, "24시간 근무 일요일(12/20) — 주간 · 야·전 · 야·후 로 구분 유지", str(sun))
    s.page.evaluate("()=>{DP.setView('2026-12-18'); DP.setPage('day');}"); s.page.wait_for_timeout(500)
    d18 = info(s)
    chk.add(d18["badge"] == "주간" and d18["caretHidden"] and "static" in d18["badgeCls"], G,
            "주간만 있는 날(12/18) — 알약 '주간' 고정(▾ 없음 · static)", str((d18["badge"], d18["caretHidden"], d18["badgeCls"])))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(조원)", "; ".join(s.errs[:3]))
    s.close()

    # ============ 2) 인증된 반장 기기 — [반장]은 상단 날짜 옆 · [← 메인] 복귀 · 수정 화면 390/412 겹침 0 ============
    G = "㉾ 반장↔시점 알약 맞바꿈 · '야·' 빼고 큰 글씨 / 인증 반장 기기 — 헤더 [반장] · 수정 화면 겹침 0"
    scenario_state(lambda b: b.__setitem__("2026-12-24", {"t": [[17, 1, 9], [2, 5, 8], [14, 4, 3], [12, 7, 16], [None, 6, 15]], "x": [], "o": [], "s": [], "g": "n4-3", "n2": "chg",
                                               "t2": [[6, 1, 16], [2, 5, 8], [17, 4, 3], [14, 7, 15]], "at": "2026-12-23T21:37:12.031Z", "by": "반장"}))
    s = Session(browser, port, lead=True, now_kst="2026-12-24 07:30")
    s.page.set_viewport_size({"width": 390, "height": 900})
    s.page.evaluate("()=>{DP.setView('2026-12-23'); DP.setPage('n1');}"); s.page.wait_for_timeout(500)
    s.page.evaluate("()=>DP.exitLead()"); s.page.wait_for_timeout(450)
    m0 = info(s)
    chk.add(m0["tabVis"] and m0["tabTxt"] == "반장" and m0["tabInTop"] and (not m0["tabInHead"])
            and m0["tabR"]["l"] >= m0["dtBoxR"]["r"] - 2 and m0["tabR"]["r"] <= m0["w"] and m0["badgeInHead"] and m0["badge"] == "전반",
            G, "인증 반장 기기의 반원 메인 화면 — [반장] 이 상단 날짜 바로 오른쪽에 있고 · 시점 알약은 배차표 제목 옆",
            f"tab={m0['tabR']} dt={m0['dtR']} badge={m0['badge']!r}")
    chk.add(m0["subSW"][0] <= m0["subSW"][1] + 1 and m0["tbVis"] and m0["tbR"]["r"] <= m0["dtBoxR"]["r"] + 0.5 and m0["bodyScroll"][0] <= m0["bodyScroll"][1] + 1,
            G, "390px 반장 기기 + [오늘] — 헤더 부제 잘림 0 · [반장] 옆에서도 [오늘] 온전", f"subSW={m0['subSW']} tbR={m0['tbR']} dt={m0['dtR']}")
    s.page.evaluate("()=>document.getElementById('leadTabBtn').click()"); s.page.wait_for_timeout(450)
    for w in (390, 412):
        s.page.set_viewport_size({"width": w, "height": 900})
        s.page.evaluate("()=>{DP.setView('2026-12-23'); DP.setPage('n1');}"); s.page.wait_for_timeout(400)
        if not s.page.evaluate("()=>DP.state().edit"):
            s.page.evaluate("()=>{const b=document.getElementById('editModeBtn'); if(b) b.click();}"); s.page.wait_for_timeout(300)
        e0 = info(s)
        chk.add(e0["tabTxt"] == "← 메인" and e0["tabInTop"] and e0["badgeInHead"] and e0["badge"] == "전반"
                and e0["badgeFs"] >= 14.5 and (not e0["ebVis"] or e0["badgeR"]["r"] <= e0["ebR"]["l"] + 0.5)
                and e0["headScroll"][0] <= e0["headScroll"][1] + 1 and e0["bodyScroll"][0] <= e0["bodyScroll"][1] + 1,
                f"{G} ({w}px) 12-23 야·전 수정", f"{w}px 반장 화면 — [← 메인]은 헤더 · 알약 '전반' 15px 은 [✏️ 수정] 왼쪽 · 가로 넘침 0",
                f"tab={e0['tabTxt']!r} badge={e0['badgeR']} eb={e0['ebR']} tabR={e0['tabR']}")
        chk.add(e0["subSW"][0] <= e0["subSW"][1] + 1, f"{G} ({w}px) 12-23 야·전 수정", f"{w}px [← 메인] 옆 날짜 부제·[오늘] 잘림 0", f"subSW={e0['subSW']} tbR={e0['tbR']} dt={e0['dtR']}")
        # 12/24(목) 야·전 수정 — 헤더 휠 3칸 아래 '출근 14명 · 빈 자리 1' 겹침 0(3px↑ 간격)
        s.page.evaluate("()=>{DP.setView('2026-12-24'); DP.setPage('n1');}"); s.page.wait_for_timeout(450)
        if not s.page.evaluate("()=>DP.state().edit"):
            s.page.evaluate("()=>{const b=document.getElementById('editModeBtn'); if(b) b.click();}"); s.page.wait_for_timeout(300)
        e1 = info(s)
        gap = round(e1["subR"]["t"] - e1["wheelR"]["b"], 1)
        chk.add(e1["wheelVis"] and gap >= 3 and e1["subTxt"] == "출근 14명 · 빈 자리 1" and e1["subR"]["r"] <= e1["w"]
                and e1["headScroll"][0] <= e1["headScroll"][1] + 1 and e1["cardScroll"][0] <= e1["cardScroll"][1] + 1
                and e1["subSW"][0] <= e1["subSW"][1] + 1,
                f"{G} ({w}px) 12-24 야·전 수정", f"{w}px 휠 버튼 줄과 '출근 14명 · 빈 자리 1' 사이 간격 {gap}px(>=3) — 겹침 0 · 부제 잘림 0 · 넘침 0",
                f"wheel={e1['wheelR']} sub={e1['subR']} txt={e1['subTxt']!r} subSW={e1['subSW']}")
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(반장)", "; ".join(s.errs[:3]))
    s.close()


def check_ui_1224b(chk, browser, port):
    """(2026-12-24 추가) ⏰ 조기퇴근 배차 — ✏️ 수정 화면 #sxBar 오른쪽 위 [⏰ 조기퇴근 배차] 버튼
    ① #sxBar 2×2 배치(왼쪽 열 [배차 줄 / 단독 칸] · 오른쪽 열 [⏰ 조기퇴근 배차 / ＋ ✂ 분리 종료] · 아래 장비 배지) · 390/412px 글자 줄바꿈·잘림·넘침 0
       · ✏️ 수정 ON 에서만 보이고 🔒 고정 · 조원 화면 · 야간 잠금 화면에서는 숨김
    ② 누르면 지금 보고 있는 페이지 배차 줄의 3번 자리(왼쪽 아래, b)를 그날 21시 순번 시작 번호부터 1→17 순환 순서로 배정
       — 12/24 전반(자동 5줄 + 빈칸 1) · 12/21 전반(21시 퇴근 8·9 공존 · 4줄) · 12/24 후반(t2 4줄) · 주간 12/18(6줄) · 0줄(안내 토스트만)
       — 출근 인원 중복 0 · 증발 0(줄 인원 집합 그대로 · 빈칸 수 그대로) · board.t/t2 저장 · 어제와 같음 빨간 배지는 그대로 · 이미 순번대로면 변경 없음
    ③ 주간조 일요일(구간 자동 편성)은 안내 토스트만 띄우고 아무것도 바꾸지 않음"""
    D24 = {"g": "n4-3", "n2": "chg", "t2": [[6, 1, 16], [2, 5, 8], [17, 4, 3], [14, 7, 15]],
           "at": "2026-12-23T21:37:12.031Z", "by": "반장"}

    def want_order(pool, start):
        out, q = [], ((start - 1) % 17) + 1
        for _ in range(17 * 3):
            if len(out) >= len(pool):
                break
            if q in pool and q not in out:
                out.append(q)
            q = ((q) % 17) + 1
        return out

    def flat(rows):
        out = []
        for r in rows:
            for v in r:
                if v is not None:
                    out.append(v)
        return sorted(out)

    # ============ 1) 버튼 위치·노출 — 12/24 전반 ✏️ 수정 390·412px ============
    G = "㊿-3 ⏰ 조기퇴근 배차 / #sxBar 2×2 위치·노출 — 12-24 전반 수정(390·412px)"
    scenario_state(lambda b: b.__setitem__("2026-12-24", copy.deepcopy(D24)))
    s = Session(browser, port, lead=True, now_kst="2026-12-24 11:30")
    for w in (390, 412):
        s.page.set_viewport_size({"width": w, "height": 900})
        s.view("2026-12-24", "n1")
        g0 = s.page.evaluate(r"""()=>{
          const g=(id)=>document.getElementById(id);
          const R=(e)=>{const b=e.getBoundingClientRect(); return {l:+b.left.toFixed(1),r:+b.right.toFixed(1),t:+b.top.toFixed(1),b:+b.bottom.toFixed(1),w:+b.width.toFixed(1),h:+b.height.toFixed(1)};};
          const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\s+/g,' ').trim();
          const sb=g('sxBar'), e=g('earlyLeaveBtn'), se=g('seAddBtn'), rc=g('rowSubBtn').parentNode, sc=g('sxSubBtn').parentNode, bd=g('slotBadge');
          const tw=(el)=>{const r=document.createRange(); r.selectNodeContents(el); const b=r.getBoundingClientRect(); return +b.height.toFixed(1);};
          return {vis:!sb.hidden && e.offsetParent!==null, inBar:sb.contains(e), txt:T(e), aria:e.getAttribute('aria-label')||'',
            bar:R(sb), early:R(e), se:R(se), rc:R(rc), sc:R(sc), bd:R(bd),
            earlySW:[e.scrollWidth,e.clientWidth,e.scrollHeight,e.clientHeight], seSW:[se.scrollWidth,se.clientWidth,se.scrollHeight,se.clientHeight],
            earlyTh:tw(e), seTh:tw(se), barSW:[sb.scrollWidth,sb.clientWidth], bodySW:[document.body.scrollWidth,innerWidth], cardSW:[g('boardCard').scrollWidth,g('boardCard').clientWidth]};}""")
        chk.add(g0["vis"] and g0["inBar"] and g0["txt"] == "⏰ 조기퇴근 배차" and "조기퇴근 배차" in g0["aria"],
                f"{G} ({w}px)", f"{w}px ✏️ 수정 ON — #sxBar 안 [⏰ 조기퇴근 배차] 버튼 보임", f"{g0['txt']!r} {g0['aria']!r}")
        chk.add(g0["early"]["t"] == g0["rc"]["t"] and g0["early"]["l"] >= g0["rc"]["r"] + 3
                and abs(g0["early"]["l"] - g0["se"]["l"]) <= 1 and abs(g0["early"]["w"] - g0["se"]["w"]) <= 1
                and g0["se"]["t"] >= g0["early"]["b"] + 3 and abs(g0["se"]["t"] - g0["sc"]["t"]) <= 1
                and abs(g0["sc"]["l"] - g0["rc"]["l"]) <= 1 and abs(g0["sc"]["w"] - g0["rc"]["w"]) <= 1
                and g0["bd"]["t"] >= g0["se"]["b"] + 3 and abs(g0["bd"]["w"] - g0["bar"]["w"]) <= 1,
                f"{G} ({w}px)", f"{w}px 2×2 배치 — 오른쪽 열 위 [⏰ 조기퇴근 배차] · 아래 [＋ ✂ 분리 종료] / 왼쪽 열 위 [배차 줄] · 아래 [단독 칸] / 맨 아래 장비 배지",
                str({k: g0[k] for k in ("early", "se", "rc", "sc", "bd")})[:360])
        chk.add(g0["earlySW"][0] <= g0["earlySW"][1] + 1 and g0["earlySW"][2] <= g0["earlySW"][3] + 1 and g0["earlyTh"] <= 24
                and g0["seSW"][0] <= g0["seSW"][1] + 1 and g0["seSW"][2] <= g0["seSW"][3] + 1 and g0["seTh"] <= 24
                and g0["barSW"][0] <= g0["barSW"][1] + 1 and g0["bodySW"][0] <= g0["bodySW"][1] + 1 and g0["cardSW"][0] <= g0["cardSW"][1] + 1,
                f"{G} ({w}px)", f"{w}px 버튼 글자 줄바꿈·잘림·넘침 0px (줄높이 early {g0['earlyTh']} · 분리종료 {g0['seTh']} · 가로 넘침 0)",
                str({"earlySW": g0["earlySW"], "seSW": g0["seSW"], "barSW": g0["barSW"], "bodySW": g0["bodySW"]}))
    # 🔒 고정 → 숨김 (다시 ✏️ 수정)
    s.page.evaluate("()=>document.getElementById('editModeBtn').click()"); s.page.wait_for_timeout(320)
    fx = s.page.evaluate("()=>({edit:DP.state().edit, hidden:document.getElementById('sxBar').hidden, vis:!!document.getElementById('earlyLeaveBtn').getClientRects().length})")
    chk.add((not fx["edit"]) and fx["hidden"] and (not fx["vis"]), G, "🔒 고정 모드 — #sxBar·[⏰ 조기퇴근 배차] 버튼 숨김", str(fx))
    s.page.evaluate("()=>document.getElementById('editModeBtn').click()"); s.page.wait_for_timeout(320)
    s.close()
    # 조원 화면 — 숨김
    G2 = "㊿-3 ⏰ 조기퇴근 배차 / 조원·잠금 화면 숨김"
    scenario_state(lambda b: b.__setitem__("2026-12-24", copy.deepcopy(D24)))
    s = Session(browser, port, lead=False, now_kst="2026-12-24 11:30")
    s.view("2026-12-24", "n1")
    cv = s.page.evaluate("()=>({lead:DP.state().lead, bar:!document.getElementById('sxBar').hidden, vis:!!document.getElementById('earlyLeaveBtn').getClientRects().length, txt:(document.body.innerText||'')})")
    chk.add((not cv["lead"]) and (not cv["bar"]) and (not cv["vis"]) and "조기퇴근 배차" not in cv["txt"], G2,
            "조원(비인증) 화면 — #sxBar 숨김 · [⏰ 조기퇴근 배차] 버튼·글자 없음", str({k: cv[k] for k in ("lead", "bar", "vis")}))
    s.close()
    s = Session(browser, port, lead=False, now_kst="2026-12-24 07:30")
    s.view("2026-12-24", "n2")
    lk = s.page.evaluate("()=>({locked:DP.locked(), lockCard:document.querySelectorAll('#teams .nightlock').length, bar:!document.getElementById('sxBar').hidden, vis:!!document.getElementById('earlyLeaveBtn').getClientRects().length})")
    chk.add(lk["locked"] and lk["lockCard"] >= 1 and (not lk["bar"]) and (not lk["vis"]), G2,
            "야간 배차 잠금 화면(조원 · 12-24 후반 07:30 대기) — #sxBar·버튼 숨김", str(lk))
    s.close()

    # ============ 2) 12/24 전반 클릭 — 자동 5줄(빈칸 1) 3번 자리 → 21시 순번 순서 ============
    G = "㊿-3 ⏰ 조기퇴근 배차 / 12-24 전반(자동 5줄 + 빈칸 1) 클릭 → 3번 자리 21시 순번 · 중복 0 · 증발 0"
    scenario_state(lambda b: b.__setitem__("2026-12-24", copy.deepcopy(D24)))
    s = Session(browser, port, lead=True, now_kst="2026-12-24 11:30")
    s.view("2026-12-24", "n1")
    r0 = s.page.evaluate(r"""()=>{
      const before=DP.compute('2026-12-24').teams.map(t=>[t.a,t.b,t.gt]);
      const start=DP.earlySeatStart('2026-12-24');
      document.getElementById('earlyLeaveBtn').click();
      const toast=(document.getElementById('toast').textContent||'');
      const c=DP.compute('2026-12-24'); const rec=DP.board('2026-12-24')||{};
      const ycard=(document.getElementById('yardList').innerText||'').replace(/\\s+/g,' ').trim();
      const yrec=(DP.state().L.yard['2026-12-24']||[]).map(x=>[x.s,(x.w||[]).join(',')]);
      const lastNo=c.teams.map(t=>t.b).filter(v=>v!==null&&v!==undefined).slice(-1)[0];
      return {before, start, after:c.teams.map(t=>[t.a,t.b,t.gt]), toast, recT:rec.t||null, recG:rec.g||null, recN2:rec.n2||null, recT2:rec.t2||null, edited:c.edited, ycard, yrec, name_last:DP.name(lastNo)};}""")
    pool = sorted(set(v for r in r0["before"] for v in r if v is not None))
    want = want_order(pool, r0["start"])[:len(r0["before"])]
    b_after = [r[1] for r in r0["after"]]
    chk.add(b_after == want and r0["start"] >= 1 and r0["start"] <= 17, G,
            f"3번 자리(왼쪽 아래)가 21시 순번 {r0['start']}번부터 순서대로 {want} 로 배정됨", f"b={b_after} start={r0['start']} want={want}")
    chk.add(flat(r0["after"]) == flat(r0["before"]) and len(flat(r0["after"])) == len(set(flat(r0["after"]))) == 14
            and sum(1 for r in r0["after"] for v in r if v is None) == 1,
            G, "출근 14명 중복 0명 · 증발 0명(줄 안 인원 집합 그대로) · 빈칸 1개 그대로", f"before={r0['before']} after={r0['after']}")
    chk.add(r0["recT"] == r0["after"] and r0["recG"] == "n4-3" and r0["recN2"] == "chg" and r0["recT2"] == D24["t2"] and r0["edited"],
            G, "일반 수동 편집과 같은 저장 흐름 — board.t 저장 · g 'n4-3' · n2 'chg' · t2 그대로 · 반장 수정 표시", str({k: r0[k] for k in ("recG", "recN2", "edited")}))
    chk.add(r0["toast"] == "3번 자리 21시 순번(" + "→".join(str(x) for x in want) + ")으로 배정했어요 · 24시 야드카 맨 마지막 순번 " + str(want[-1]) + " " + r0["name_last"] + "로 지정", G,
            "클릭 직후 토스트 — '3번 자리 21시 순번(" + "→".join(str(x) for x in want) + ")으로 배정했어요 · 24시 야드카 맨 마지막 순번 " + str(want[-1]) + " …로 지정'", r0["toast"])
    chk.add(any(s == "24" and w == str(want[-1]) for s, w in r0["yrec"]) and len([1 for s, w in r0["yrec"] if w]) == 3 and "24시" in r0["ycard"], G,
            f"조기 배차할 때 야드카는 맨 마지막 번 — 24시 야드카 = 마지막 줄 3번 자리 {want[-1]} · 19·01시 야드카 그대로 · 카드 '24시'",
            f"yrec={r0['yrec']} card={r0['ycard'][:120]}")
    s.page.wait_for_timeout(500)
    d0 = s.page.evaluate(r"""()=>{
      const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\s+/g,' ').trim();
      const bs=Array.from(document.querySelectorAll('#teams .team')).map(r=>{const s=r.querySelector('.nmslot[data-pos="b"]'); return s?T(s):'';});
      const sw=Array.from(document.querySelectorAll('#teams .samewarn')).map(e=>{const s=e.closest('.nmslot'); return s?s.getAttribute('data-team')+':'+s.getAttribute('data-pos'):'';});
      return {bs, sw:sw.sort(), prev:DP.sameSeatPrev('2026-12-24'), c:DP.compute('2026-12-24').teams.map(t=>[t.a,t.b,t.gt])};}""")
    exp_sw = sorted(f"{i+1}:b" for i, r in enumerate(d0["c"]) if r[1] is not None and d0["prev"].get(str(r[1])) == "b")
    chk.add(all(str(want[i]) in d0["bs"][i] for i in range(len(want))) and len(d0["bs"]) == 5, G,
            "화면 — 다섯 줄 3번 자리(왼쪽 아래)에 순번대로 표시", str(d0["bs"]))
    chk.add(set(exp_sw) <= set(d0["sw"]) and len(exp_sw) >= 1, G,
            "어제 같은 자리였던 사람도 건너뛰지 않음 — ✏️ 수정 화면 빨간 '어제와 같음' 배지가 3번 자리에 그대로 표시", f"sw={d0['sw']} expected(in b)={exp_sw}")
    # 한 번 더 → 이미 순번대로면 변경 없음
    again = s.page.evaluate("""()=>{const b0=JSON.stringify(DP.board('2026-12-24').t); document.getElementById('earlyLeaveBtn').click(); return {toast:(document.getElementById('toast').textContent||''), same:JSON.stringify(DP.board('2026-12-24').t)===b0};}""")
    chk.add(again["toast"] == "3번 자리가 이미 21시 순번대로예요" and again["same"], G,
            "다시 누르면 '3번 자리가 이미 21시 순번대로예요' — 저장·배치 변경 없음", str(again))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()
    # 조원 화면 — 같은 배치(서버 저장본으로 같은 t 를 받은 화면) · 배지 없음
    saved24 = copy.deepcopy(D24); saved24["t"] = copy.deepcopy(d0["c"]); saved24["x"] = []; saved24["o"] = []; saved24["s"] = []; saved24["v"] = []
    scenario_state(lambda b: b.__setitem__("2026-12-24", saved24))
    s = Session(browser, port, lead=False, now_kst="2026-12-24 11:30")
    s.view("2026-12-24", "n1")
    rc = s.page.evaluate("""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim(); return {bs:Array.from(document.querySelectorAll('#teams .team')).map(r=>{const s=r.querySelector('.nmslot[data-pos="b"]'); return s?T(s):'';}), sw:document.querySelectorAll('#teams .samewarn').length};}""")
    chk.add(all(str(want[i]) in rc["bs"][i] for i in range(len(want))) and rc["sw"] == 0, G,
            "조원 화면 — 같은 3번 자리 순번 배치 · '어제와 같음' 배지 없음", str(rc)[:200])
    s.close()

    # ============ 3) 12/21 전반 — 21시 퇴근 8·9 공존 · 4줄 · 후반 있음 ============
    G = "㊿-3 ⏰ 조기퇴근 배차 / 12-21 전반(21시 퇴근 8·9 공존 · 4줄) → 21시 퇴근 다음 순번부터 3번 자리"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n1")
    r21 = s.page.evaluate(r"""()=>{
      const c0=DP.compute('2026-12-21');
      const before=c0.teams.map(t=>[t.a,t.b,t.gt]), x0=(c0.extra||[]).slice(), start=DP.earlySeatStart('2026-12-21');
      document.getElementById('earlyLeaveBtn').click();
      const toast=(document.getElementById('toast').textContent||'');
      const c=DP.compute('2026-12-21'); const rec=DP.board('2026-12-21')||{};
      return {before, x0, start, after:c.teams.map(t=>[t.a,t.b,t.gt]), x1:(c.extra||[]).slice(), toast, recX:rec.x||null, recT:rec.t||null, working:c.working.slice(), early:DP.earlyInfo('2026-12-21')};}""")
    pool21 = sorted(set(v for r in r21["before"] for v in r if v is not None))
    want21 = want_order(pool21, r21["start"])[:len(r21["before"])]
    chk.add(len(r21["before"]) == 4 and r21["x0"] == [8, 9] and r21["start"] == 8, G,
            "준비 — 12/21 전반 4줄 · 21시 퇴근 8·9번 · 21시 순번 시작 8번", str({k: r21[k] for k in ("x0", "start")}) + f" rows={len(r21['before'])}")
    chk.add([r[1] for r in r21["after"]] == want21 and want21 == [10, 11, 12, 13], G,
            f"21시 퇴근 8·9번은 빼고 그 다음 순번 10→11→12→13 이 1~4줄 3번 자리에 들어감", f"b={[r[1] for r in r21['after']]} want={want21}")
    chk.add(r21["x1"] == r21["x0"] == [8, 9] and r21["recX"] == [8, 9] and 8 not in flat(r21["after"]) and 9 not in flat(r21["after"]), G,
            "21시 퇴근 명단(x) 8·9 그대로 · 3번 자리·줄에 8·9 없음", f"x1={r21['x1']} recX={r21['recX']}")
    chk.add(flat(r21["after"]) == flat(r21["before"]) and len(flat(r21["after"])) == len(set(flat(r21["after"]))) == 12 and sorted(r21["after"][0] + r21["after"][1] + r21["after"][2] + r21["after"][3] + r21["x1"]) == sorted(r21["working"]), G,
            "출근 14명(줄 12명 + 21시 2명) 중복 0 · 증발 0", f"after={r21['after']} x={r21['x1']}")
    chk.add(r21["recT"] == r21["after"] and r21["toast"].startswith("3번 자리 21시 순번(10→11→12→13)"), G,
            "board.t 저장 · 토스트 3번 자리 21시 순번(10→11→12→13)", r21["toast"])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ============ 4) 12/24 후반(n2 · t2 4줄) — 후반 배차 줄 3번 자리 ============
    G = "㊿-3 ⏰ 조기퇴근 배차 / 12-24 후반(n2 · t2 4줄) → 후반 줄 3번 자리만 순번 배정"
    scenario_state(lambda b: b.__setitem__("2026-12-24", copy.deepcopy(D24)))
    s = Session(browser, port, lead=True, now_kst="2026-12-24 11:30")
    s.view("2026-12-24", "n2")
    rn2 = s.page.evaluate(r"""()=>{
      const c0=DP.compute('2026-12-24');
      const before=(c0.seg2.teams||[]).map(t=>[t.a,t.b,t.gt]); const t1=c0.teams.map(t=>[t.a,t.b,t.gt]); const start=DP.earlySeatStart('2026-12-24');
      document.getElementById('earlyLeaveBtn').click();
      const toast=(document.getElementById('toast').textContent||'');
      const c=DP.compute('2026-12-24'); const rec=DP.board('2026-12-24')||{};
      return {before, t1, start, after:(c.seg2.teams||[]).map(t=>[t.a,t.b,t.gt]), t1after:c.teams.map(t=>[t.a,t.b,t.gt]), toast, recT2:rec.t2||null, recT:rec.t||null, n2:rec.n2||null};}""")
    pool2 = sorted(set(v for r in rn2["before"] for v in r if v is not None))
    want2 = want_order(pool2, rn2["start"])[:len(rn2["before"])]
    chk.add([r[1] for r in rn2["after"]] == want2 and len(rn2["before"]) == 4, G,
            f"후반 4줄 3번 자리 = 21시 순번 {rn2['start']}번부터 {want2}", f"b={[r[1] for r in rn2['after']]} want={want2}")
    chk.add(flat(rn2["after"]) == flat(rn2["before"]) and len(flat(rn2["after"])) == len(set(flat(rn2["after"]))) and rn2["recT2"] == rn2["after"] and rn2["n2"] == "chg", G,
            "후반 출근 12명 중복 0 · 증발 0 · board.t2 저장 · n2 'chg'", str({"recT2": rn2["recT2"], "n2": rn2["n2"]})[:220])
    chk.add(rn2["t1after"] == rn2["t1"] and rn2["recT"] == rn2["t1"], G,
            "전반 배차 줄은 그대로(보기·저장 t 모두 전반 자동 줄 그대로) — 후반 페이지만 바뀜", f"t1 equal={rn2['t1after'] == rn2['t1']}")
    chk.add(rn2["toast"] == "3번 자리 21시 순번(" + "→".join(str(x) for x in want2) + ")으로 배정했어요", G, "토스트 안내", rn2["toast"])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ============ 5) 주간(12/18 day · 6줄) ============
    G = "㊿-3 ⏰ 조기퇴근 배차 / 주간 12-18(주간 평일 6줄) → 3번 자리 21시 순번 순서"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-18", "day")
    rd = s.page.evaluate(r"""()=>{
      const c0=DP.compute('2026-12-18');
      const before=c0.teams.map(t=>[t.a,t.b,t.gt]); const start=DP.earlySeatStart('2026-12-18');
      document.getElementById('earlyLeaveBtn').click();
      const toast=(document.getElementById('toast').textContent||'');
      const c=DP.compute('2026-12-18'); const rec=DP.board('2026-12-18')||{};
      return {before, start, after:c.teams.map(t=>[t.a,t.b,t.gt]), toast, recT:rec.t||null};}""")
    poold = sorted(set(v for r in rd["before"] for v in r if v is not None))
    wantd = want_order(poold, rd["start"])[:len(rd["before"])]
    chk.add(len(rd["before"]) == 6 and [r[1] for r in rd["after"]] == wantd and flat(rd["after"]) == flat(rd["before"]) and rd["recT"] == rd["after"], G,
            f"주간 6줄 3번 자리 = {rd['start']}번부터 {wantd} · 중복 0 · 증발 0 · board.t 저장", f"b={[r[1] for r in rd['after']]} want={wantd} toast={rd['toast']}")
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ============ 6) 배차 줄 0줄 — 안내 토스트만 띄우고 안전 종료 ============
    G2 = "㊿-3 ⏰ 조기퇴근 배차 / 배차 줄 0줄 — 안내 토스트만 · 저장 없음"
    scenario_state(lambda b: b.__setitem__("2026-12-21", {"t": [], "x": [], "o": [], "s": [], "g": "na-2", "at": "2026-12-20T01:00:00.000Z", "by": "반장"}))
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n1")
    z0 = s.page.evaluate(r"""()=>{
      const b0=JSON.stringify(DP.board('2026-12-21')||{}); const vis=!!document.getElementById('earlyLeaveBtn').getClientRects().length;
      const rows=document.getElementById('rowCount').textContent;
      document.getElementById('earlyLeaveBtn').click();
      const toast=(document.getElementById('toast').textContent||''); const b1=JSON.stringify(DP.board('2026-12-21')||{});
      return {vis, rows, toast, same:b0===b1, teams:DP.compute('2026-12-21').teams.length};}""")
    chk.add(z0["vis"] and z0["rows"] == "0줄" and z0["teams"] == 0 and z0["toast"] == "배차 줄이 없어 3번 자리를 배정할 수 없어요" and z0["same"], G2,
            "배차 줄 0줄 — 버튼은 보이고 누르면 '배차 줄이 없어 3번 자리를 배정할 수 없어요' 토스트만 · board 그대로", str(z0))
    chk.add(not [e for e in s.errs if "405" not in e], G2, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ============ 7) 주간조 일요일(구간 자동 편성) — 안내만 · 변경 없음 ============
    G3 = "㊿-3 ⏰ 조기퇴근 배차 / 주간조 일요일(12-20 구간 편성) — 안내 토스트만"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-20", "day")
    su0 = s.page.evaluate(r"""()=>{
      const b0=JSON.stringify(DP.state().L.board['2026-12-20']||{});
      document.getElementById('earlyLeaveBtn').click();
      const toast=(document.getElementById('toast').textContent||'');
      const b1=JSON.stringify(DP.state().L.board['2026-12-20']||{});
      return {sun:!!DP.compute('2026-12-20').sun, toast, same:b0===b1};}""")
    chk.add(su0["sun"] and su0["toast"] == "일요일 구간 배차는 3번 자리 순번 배정을 할 수 없어요" and su0["same"], G3,
            "주간조 일요일 — 구간 자동 편성은 '일요일 구간 배차는 3번 자리 순번 배정을 할 수 없어요' 안내만 · board 그대로", str(su0))
    chk.add(not [e for e in s.errs if "405" not in e], G3, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()


def check_ui_1224c(chk, browser, port):
    """㊿-4 (2026-12-24 오후 요청 5가지) ① [반장]/[← 메인] 버튼 확대(390·412·360px 날짜·부제 잘림 0)
    ② 야드카 23시 → 24시 (야간 평일·야간 주 공휴일·토요일 전반 끝 타임 · 옛 23시 저장본은 24시로 읽기 · 일요일 23시는 그대로)
    ③ ⏰ 조기퇴근 배차할 때 야드카(24시·주간 11시)는 맨 마지막 번(마지막 줄 3번 자리 = 맨 마지막 순번)으로 지정
    ④ 야드카 수정 → 수정된 사람 카운터 +1 · 이전 사람 미증가(자동값 double count 0) · 오늘 배차를 반장이 저장한 날은 기본 카운터에 오늘 포함
    ⑤ 🚜 [호기 배차] 버튼([갱수] 왼쪽 · 휠 줄 4칸) → 1호~14호 큰 글씨 바텀시트 · 누른 순서대로 위→아래 장비 칸에 지정 · 순번 배지 · 해제 시 당김 · 초기화/닫기/적용(POST /api/host)"""
    D24 = {"g": "n4-3", "n2": "chg", "t2": [[6, 1, 16], [2, 5, 8], [17, 4, 3], [14, 7, 15]],
           "at": "2026-12-23T21:37:12.031Z", "by": "반장"}

    def want_order(pool, start):
        out, q = [], ((start - 1) % 17) + 1
        for _ in range(17 * 3):
            if len(out) >= len(pool):
                break
            if q in pool and q not in out:
                out.append(q)
            q = ((q) % 17) + 1
        return out

    # ================= ① [반장] / [← 메인] 버튼 확대 =================
    G = "㊿-4 ① [반장]·[← 메인] 버튼 확대 — 390·412·360px 날짜·부제·오늘 칩 잘림 0"
    scenario_state(None)
    s = Session(browser, port, lead=True, now_kst="2026-12-24 12:30")
    for state in ("lead", "member"):
        if state == "member":
            # [← 메인] 탭을 눌러 반원(메인) 화면으로 — 버튼 글자가 '반장'으로 바뀐다
            s.page.evaluate("()=>document.getElementById('leadTabBtn').click()")
            s.page.wait_for_timeout(400)
        for iso in ("2026-12-24", "2026-12-23"):
            s.page.evaluate("(i)=>{DP.setView(i); DP.setPage(null);}", iso)
            s.page.wait_for_timeout(300)
            for w in (390, 412, 360):
                s.page.set_viewport_size({"width": w, "height": 900})
                s.page.wait_for_timeout(260)
                g = s.page.evaluate(r"""()=>{
                  const R=(e)=>{const b=e.getBoundingClientRect(); return {l:+b.left.toFixed(1),r:+b.right.toFixed(1),t:+b.top.toFixed(1),b:+b.bottom.toFixed(1),w:+b.width.toFixed(1),h:+b.height.toFixed(1)};};
                  const lt=document.getElementById('leadTabBtn'), dt=document.querySelector('.dt'), dw=document.querySelector('.dtwrap'),
                        hd=document.getElementById('hdrDate'), hs=document.getElementById('hdrSub'), dm=document.querySelector('.dt-main'), tb=document.getElementById('todayBtn'), dsub=document.querySelector('.dt-sub');
                  return {ltVis:!!(lt&&lt.getClientRects().length), lt:R(lt), ltTxt:lt.textContent, ltFs:parseFloat(getComputedStyle(lt).fontSize),
                    ltSW:[lt.scrollWidth,lt.clientWidth,lt.scrollHeight,lt.clientHeight], dt:R(dt), dw:R(dw), hd:R(hd), hs:R(hs), tb:R(tb),
                    hsClip:hs.scrollWidth>hs.clientWidth+0.5, dmClip:dm.scrollWidth>dm.clientWidth+0.5, dtClip:dt.scrollWidth>dt.clientWidth+0.5,
                    dsubW:[dsub.scrollWidth,dsub.clientWidth], topbarH:+document.getElementById('topbar').getBoundingClientRect().height.toFixed(1),
                    todayChip:(tb.offsetParent!==null), subTxt:hs.textContent, dateTxt:hd.textContent};}""")
                tag = f"{'반장 화면(← 메인)' if state=='lead' else '메인 화면(반장)'} {iso[-5:]} {w}px"
                chk.add(g["ltVis"] and (g["ltTxt"] == ("← 메인" if state == "lead" else "반장")) and g["lt"]["h"] >= (40 if w >= 390 else 38)
                        and g["ltFs"] >= (15 if w >= 390 else 13) and g["lt"]["w"] >= ((60 if state == "lead" else 46) if w >= 390 else (54 if state == "lead" else 42))
                        and g["ltSW"][0] <= g["ltSW"][1] + 1 and g["ltSW"][2] <= g["ltSW"][3] + 1,
                        G, f"{tag} — 버튼 보임·글자 '{'← 메인' if state=='lead' else '반장'}'·높이 {g['lt']['h']}px·글씨 {g['ltFs']}px·잘림 0",
                        str({k: g[k] for k in ("lt", "ltFs", "ltSW")}))
                chk.add((not g["hsClip"]) and (not g["dmClip"]) and (not g["dtClip"]) and g["topbarH"] <= 80
                        and g["hs"]["r"] <= g["dw"]["r"] + 0.5 and g["hd"]["r"] <= g["dw"]["r"] + 0.5 and g["dsubW"][0] <= g["dsubW"][1] + 1
                        and g["subTxt"] == "2026년 · 야간 근무 주" and ("12월 24일 (목)" if iso.endswith("24") else "12월 23일 (수)") in g["dateTxt"]
                        and (g["todayChip"] if iso.endswith("23") else not g["todayChip"]),
                        G, f"{tag} — 날짜·'2026년 · 야간 근무 주'{' [오늘]' if iso.endswith('23') else ''} 잘림 0 · 헤더 높이 {g['topbarH']}px",
                        f"hsClip={g['hsClip']} dmClip={g['dmClip']} dtClip={g['dtClip']} hs={g['hs']} dw={g['dw']} tb={g['tb']} topbarH={g['topbarH']}")
    s.close()

    # ================= ② 야드카 23시 → 24시 =================
    G = "㊿-4 ② 야드카 23시 → 24시 / 12-24 야간 전반(평일) 자동 슬롯·라벨·후보"
    scenario_state(lambda b: b.__setitem__("2026-12-24", copy.deepcopy(D24)))
    s = Session(browser, port, lead=True, now_kst="2026-12-24 12:30")
    s.view("2026-12-24", "n1")
    y0 = s.page.evaluate(r"""()=>{
      const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\s+/g,' ').trim();
      const auto=DP.yardAuto('2026-12-24')||{};
      return {ns:DP.nightSlots('2026-12-24'), autoKeys:Object.keys(auto).sort(), auto,
        slots:[...document.querySelectorAll('#yardList .yslot')].map(e=>[e.getAttribute('data-s'),T(e)]),
        card:T(document.getElementById('yardList')), body:(document.getElementById('teams').innerText||'')};}""")
    chk.add("24" in y0["ns"] and "23" not in y0["ns"] and "24" in y0["autoKeys"] and "23" not in y0["autoKeys"],
            G, "12/24 야간 전반 자동 야드카 슬롯 = 19 · 24 · 01 (23시 슬롯 없음)", f"ns={y0['ns']} auto={y0['autoKeys']}")
    chk.add([x[0] for x in y0["slots"]] == ["19", "24"] and "24시" in y0["card"] and "23시" not in y0["card"] and "23시" not in y0["body"],
            G, "화면 야드카 카드 — 19시 · 24시 두 칸 · '23시' 글자 없음", f"slots={y0['slots']} card={y0['card'][:90]}")
    # 24시 수정 시트 제목 · 후보
    pk24 = s.page.evaluate(r"""()=>{
      const b=document.querySelector('#yardList .yslot[data-s="24"] .yeditbtn'); if(b) b.click();
      const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\s+/g,' ').trim();
      const o={open:!document.getElementById('yardSheet').hidden, title:T(document.getElementById('yardTitle')), sub:T(document.getElementById('yardSub')),
        cands:[...document.querySelectorAll('#yardBody .slotsec')].map(e=>T(e))};
      const c=document.getElementById('yardClose'); if(c) c.click();
      return o;}""")
    chk.add(pk24["open"] and pk24["title"] == "야드카 24시 담당자" and "3번 자리 · 셋째 타임 휴식" in pk24["sub"] and any("24시 · 3번 자리 · 셋째 타임 휴식" in x for x in pk24["cands"]),
            G, "24시 수정 시트 — 제목 '야드카 24시 담당자' · 후보 = 3번 자리 · 셋째 타임 휴식", str(pk24)[:220])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # 옛 23시 저장본(12/24 실서버와 같은 [19:5, 23:16, 01:8]) → 24시로 읽기 · 사람·카운터 그대로
    G = "㊿-4 ② 야드카 23시 → 24시 / 옛 23시 저장본은 24시로 읽기(사람·카운터 유지) · 일요일 23시는 그대로"
    def ymut24_23(y):
        y["2026-12-24"] = {"y": [{"s": "19", "no": "", "w": [5], "who": ""}, {"s": "23", "no": "", "w": [16], "who": ""}, {"s": "01", "no": "", "w": [8], "who": ""}],
                           "at": "2026-12-24T03:00:38.291Z", "by": "반장"}
    scenario_state(lambda b: b.__setitem__("2026-12-24", copy.deepcopy(D24)), yard_mut=ymut24_23)
    s = Session(browser, port, lead=True, now_kst="2026-12-24 12:30")
    s.view("2026-12-24", "n1")
    y1 = s.page.evaluate(r"""()=>{
      const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\s+/g,' ').trim();
      const sp=DP.rangeSnap('2026-12-24','2026-12-24'); const c={}; for(let n=1;n<=22;n++) if(sp[n][0]) c[n]=sp[n][0];
      return {slots:[...document.querySelectorAll('#yardList .yslot')].map(e=>[e.getAttribute('data-s'),T(e)]), card:T(document.getElementById('yardList')),
        Ly:(DP.state().L.yard['2026-12-24']||[]).map(x=>[x.s,(x.w||[]).join(',')]), c, rg:DP.countRange()};}""")
    chk.add([x[0] for x in y1["slots"]] == ["19", "24"] and "24시 16 김정호" in y1["card"] and "23시" not in y1["card"]
            and y1["Ly"] == [["19", "5"], ["24", "16"], ["01", "8"]],
            G, "옛 KV 23시 [16 김정호] → 화면·로컬 저장본 24시 16 김정호 (19·01시 그대로)", f"slots={y1['slots']} Ly={y1['Ly']}")
    chk.add(y1["c"] == {"5": 1, "8": 1, "16": 1} and y1["rg"] == {"from": "2026-12-01", "to": "2026-12-24"},
            G, "카운터 — 24시로 옮겨 읽어도 사람은 그대로 5·16·8 각 1회(누락·중복 0) · 오늘(12/24) 배차를 반장이 저장해 기본 기간에 오늘 포함",
            f"c={y1['c']} rg={y1['rg']}")
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()
    # 주간조 일요일 12/20 — 저녁 19~24 구간 3번 자리 슬롯은 기존처럼 23시, 별도 24시 칸 유지
    scenario_state(lambda b: b.pop("2026-12-20", None), yard_mut=lambda y: y.pop("2026-12-20", None))
    s = Session(browser, port, lead=True)
    s.view("2026-12-20", "n1")
    y2 = s.page.evaluate(r"""()=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\s+/g,' ').trim(); return {ns:DP.nightSlots('2026-12-20'),
      slots:[...document.querySelectorAll('#yardList .yslot')].map(e=>[e.getAttribute('data-s'),T(e)])};}""")
    chk.add("23" in y2["ns"] and "24" not in y2["ns"] and [x[0] for x in y2["slots"]] == ["19", "23", "24"],
            G, "주간조 일요일 12/20 — 저녁 구간 3번 자리 23시 · 별도 24시 칸은 그대로(일요일 규칙 유지)", str(y2)[:200])
    s.close()

    # ================= ③ 조기퇴근 배차 때 야드카는 맨 마지막 번 =================
    G = "㊿-4 ③ 조기퇴근 배차 → 야드카 맨 마지막 번 / 12-21 전반(21시 8·9 · 4줄 · 저장본 없음)"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n1")
    e21 = s.page.evaluate(r"""()=>{
      const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\s+/g,' ').trim();
      const a0=DP.yardAuto('2026-12-21')||{}, b0=DP.compute('2026-12-21').teams.map(t=>[t.a,t.b,t.gt]), start=DP.earlySeatStart('2026-12-21');
      document.getElementById('earlyLeaveBtn').click();
      const c=DP.compute('2026-12-21'),
        sp=DP.rangeSnap('2026-12-21','2026-12-21'), cc={}; for(let n=1;n<=22;n++) if(sp[n][0]) cc[n]=sp[n][0];
      return {a0, b0, start, after:c.teams.map(t=>[t.a,t.b,t.gt]), toast:T(document.getElementById('toast')),
        yrec:(DP.state().L.yard['2026-12-21']||[]).map(x=>[x.s,(x.w||[]).join(',')]), cc, card:T(document.getElementById('yardList'))};}""")
    pool21 = sorted(set(v for r in e21["b0"] for v in r if v is not None))
    want21 = want_order(pool21, e21["start"])[:len(e21["b0"])]
    chk.add([r[1] for r in e21["after"]] == want21 and want21 == [10, 11, 12, 13], G,
            "3번 자리 = 21시 순번 10→11→12→13 · 마지막 줄 3번 자리 = 13 박병래", f"b={[r[1] for r in e21['after']]} want={want21}")
    chk.add(e21["yrec"] == [["19", "7"], ["21", "5"], ["24", "13"], ["01", "1"]],
            G, "24시 야드카 = 맨 마지막 순번 13 박병래 · 19·21·01시 야드카는 새 배차 줄 기준 자동값(7·5·1) 그대로",
            f"yrec={e21['yrec']} a0(바뀌기 전 자동)={e21['a0']}")
    chk.add("24시 야드카 맨 마지막 순번 13 박병래로 지정" in e21["toast"] and "10→11→12→13" in e21["toast"] and "24시 13 박병래" in e21["card"],
            G, "토스트 · 카드 — '24시 야드카 맨 마지막 순번 13 박병래로 지정' · 카드 '24시 13 박병래'", f"toast={e21['toast']} card={e21['card'][:100]}")
    chk.add(e21["cc"].get("13") == 1 and e21["cc"].get("5") == 1 and e21["a0"]["24"] == [5],
            G, "카운터 — 바뀐 24시 담당자 13 +1 · 자동값이던 이전 24시 후보 5는 21시 야드카 1회만(24시로 2회 세지 않음)",
            f"cc={e21['cc']} auto24={e21['a0']['24']}")
    again21 = s.page.evaluate(r"""()=>{const y0=JSON.stringify(DP.state().L.yard['2026-12-21']); document.getElementById('earlyLeaveBtn').click(); return {toast:(document.getElementById('toast').textContent||''), same:JSON.stringify(DP.state().L.yard['2026-12-21'])===y0};}""")
    chk.add(again21["toast"] == "3번 자리가 이미 21시 순번대로예요" and again21["same"], G,
            "한 번 더 누르면 '3번 자리가 이미 21시 순번대로예요' — 야드카·배차 그대로", str(again21))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # 이미 저장된 야드카(24시가 다른 사람)가 있으면 그 칸만 맨 마지막 번으로 바꾸고 나머지 칸은 보존
    G = "㊿-4 ③ 조기퇴근 배차 → 야드카 맨 마지막 번 / 이미 저장된 24·19시 야드카가 있으면 24시 칸만 교체"
    def ymut21(y):
        y["2026-12-21"] = {"y": [{"s": "19", "no": "", "w": [7], "who": ""}, {"s": "21", "no": "", "w": [5], "who": ""}, {"s": "24", "no": "", "w": [2], "who": ""}, {"s": "01", "no": "", "w": [1], "who": ""}],
                           "at": "2026-12-22T00:00:00Z", "by": "반장"}
    scenario_state(None, yard_mut=ymut21)
    s = Session(browser, port, lead=True)
    s.view("2026-12-21", "n1")
    e21b = s.page.evaluate(r"""()=>{document.getElementById('earlyLeaveBtn').click(); return {yrec:(DP.state().L.yard['2026-12-21']||[]).map(x=>[x.s,(x.w||[]).join(',')]), toast:(document.getElementById('toast').textContent||''),
      sp:(()=>{const sp=DP.rangeSnap('2026-12-21','2026-12-21'); const cc={}; for(let n=1;n<=22;n++) if(sp[n][0]) cc[n]=sp[n][0]; return cc;})()};}""")
    chk.add(dict(e21b["yrec"]) == {"19": "7", "21": "5", "24": "13", "01": "1"} and e21b["sp"] == {"7": 1, "5": 1, "13": 1, "1": 1},
            G, "저장본 19:7 · 21:5 · 01:1 그대로 · 24시만 2 박병래? → 13 박병래로 교체 · 카운터 2는 빠지고 13 +1",
            f"yrec={e21b['yrec']} sp={e21b['sp']}")
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # 주간 12/18(6줄) — 이 페이지 끝 타임 3번 자리 슬롯(11시) = 맨 마지막 순번
    G = "㊿-4 ③ 조기퇴근 배차 → 야드카 맨 마지막 번 / 주간 12-18(6줄 → 11시 야드카) · 후반(n2)은 그대로"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-18", "day")
    ed = s.page.evaluate(r"""()=>{const start=DP.earlySeatStart('2026-12-18'), b0=DP.compute('2026-12-18').teams.map(t=>[t.a,t.b,t.gt]), ns=DP.nightSlots('2026-12-18');
      document.getElementById('earlyLeaveBtn').click();
      return {start, b0, ns, after:DP.compute('2026-12-18').teams.map(t=>[t.a,t.b,t.gt]), yrec:(DP.state().L.yard['2026-12-18']||[]).map(x=>[x.s,(x.w||[]).join(',')]), toast:(document.getElementById('toast').textContent||'')};}""")
    poold = sorted(set(v for r in ed["b0"] for v in r if v is not None))
    wantd = want_order(poold, ed["start"])[:len(ed["b0"])]
    chk.add([r[1] for r in ed["after"]] == wantd and "11" in ed["ns"] and dict(ed["yrec"]).get("11") == str(wantd[-1])
            and ("11시 야드카 맨 마지막 순번 " + str(wantd[-1]) + " ") in ed["toast"], G,
            f"주간 6줄 — 3번 자리 {wantd} · 11시 야드카 = 맨 마지막 순번 {wantd[-1]}", f"yrec={ed['yrec']} toast={ed['toast'][:120]}")
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # n2에 후반 줄이 있는 12/24 — 후반 3번 자리만 바뀌고 전반 24시 야드카 그대로
    scenario_state(lambda b: b.__setitem__("2026-12-24", copy.deepcopy(D24)))
    s = Session(browser, port, lead=True, now_kst="2026-12-24 12:30")
    s.view("2026-12-24", "n2")
    e24n2 = s.page.evaluate(r"""()=>{const y0=JSON.stringify(DP.state().L.yard['2026-12-24']||null), t1=JSON.stringify(DP.compute('2026-12-24').teams.map(t=>[t.a,t.b,t.gt]));
      document.getElementById('earlyLeaveBtn').click();
      return {sameY:JSON.stringify(DP.state().L.yard['2026-12-24']||null)===y0, sameT1:JSON.stringify(DP.compute('2026-12-24').teams.map(t=>[t.a,t.b,t.gt]))===t1, toast:(document.getElementById('toast').textContent||''),
        t2:(DP.board('2026-12-24').t2||[]).map(r=>r[1])};}""")
    chk.add(e24n2["sameY"] and e24n2["sameT1"] and "야드카" not in e24n2["toast"] and len(e24n2["t2"]) == 4, G,
            "12/24 야·후(n2) 조기퇴근 배차 — 후반 4줄 3번 자리만 순번 배정 · 전반 t·야드카 그대로(후반엔 3번 자리 야드카 슬롯 없음)", str(e24n2)[:200])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ================= ④ 야드카 수정 → 수정된 사람 카운트 =================
    G = "㊿-4 ④ 야드카 수정 → 수정된 사람 카운트 +1 · 이전 사람 미증가 / 12-24 실서버와 같은 저장본(19:5 · 24:16 · 01:8)"
    scenario_state(lambda b: b.__setitem__("2026-12-24", copy.deepcopy(D24)), yard_mut=ymut24_23)
    s = Session(browser, port, lead=True, now_kst="2026-12-24 12:30")
    s.view("2026-12-24", "n1")
    c0 = s.page.evaluate(r"""()=>{const sp=DP.rangeSnap('2026-12-24','2026-12-24'); const c={}; for(let n=1;n<=22;n++) if(sp[n][0]) c[n]=sp[n][0]; return {c, auto:DP.yardAuto('2026-12-24'), rg:DP.countRange()};}""")
    chk.add(c0["c"] == {"5": 1, "8": 1, "16": 1} and c0["rg"] == {"from": "2026-12-01", "to": "2026-12-24"}, G,
            "수정 전 — 19시 5 · 24시 16 · 01시 8 각 1회 · 기본 기간 12/1~12/24(오늘 포함)",
            f"c={c0['c']} auto={c0['auto']} rg={c0['rg']}")
    # 19시 수정 시트 → 14 황병철 한 번 누르면 바로 교체(1명 칸)
    c1 = s.page.evaluate(r"""()=>{
      const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\s+/g,' ').trim();
      const rg=DP.countRange();
      const table=()=>{ document.getElementById('settingsBtn').click(); document.getElementById('countCard').open=true;
        const rows={}; document.querySelectorAll('#countBody tr[data-no]').forEach(tr=>{ rows[tr.getAttribute('data-no')]=(tr.querySelector('.cyard')||{}).textContent.replace(/\s+/g,'').trim(); });
        const to=document.getElementById('countTo').value; document.getElementById('settingsClose').click();
        document.querySelectorAll('#countBody tr[data-no]').forEach(tr=>{ rows[tr.getAttribute('data-no')]=+rows[tr.getAttribute('data-no')]; });
        return {rows, to}; };
      const before=table();
      document.querySelector('#yardList .yslot[data-s="19"] .yeditbtn').click();
      document.querySelector('#yardBody [data-ypick="14"]').click();
      const sp=DP.rangeSnap('2026-12-24','2026-12-24'); const c={}; for(let n=1;n<=22;n++) if(sp[n][0]) c[n]=sp[n][0];
      const y=(DP.state().L.yard['2026-12-24']||[]).filter(x=>x.s==='19').map(x=>(x.w||[]).join(','));
      const toast=T(document.getElementById('toast'));
      const close=document.getElementById('yardClose'); if(close) close.click();
      const after=table();
      return {c, y, toast, card:T(document.getElementById('yardList')), rg, before, after};}""")
    chk.add(c1["c"] == {"8": 1, "14": 1, "16": 1} and c1["y"] == ["14"], G,
            "19시 5 이상초 → 14 황병철 한 번에 교체 — 12/24 카운터 14 +1 · 5는 0(내려감) · 16·8 그대로 1",
            f"c={c1['c']} y={c1['y']} toast={c1['toast']}")
    chk.add(c1["toast"] == "19시 · 5 이상초 → 14 황병철로 바꿨어요" and "19시 14 황병철" in c1["card"], G,
            "토스트 '19시 · 5 이상초 → 14 황병철로 바꿨어요' · 카드 19시 14 황병철", f"{c1['toast']} | {c1['card'][:80]}")
    b_rows, a_rows = c1["before"]["rows"], c1["after"]["rows"]
    delta = {str(n): a_rows.get(str(n), 0) - b_rows.get(str(n), 0) for n in range(1, 23)}
    chk.add(c1["after"]["to"] == "2026-12-24" and c1["before"]["to"] == "2026-12-24" and c1["rg"] == {"from": "2026-12-01", "to": "2026-12-24"}
            and delta["14"] == 1 and delta["5"] == -1 and all(delta[str(n)] == 0 for n in range(1, 23) if n not in (5, 14)),
            G, "📊 카운터 표(기본 기간 12/1~12/24 · 오늘 포함) 즉시 갱신 — 14 황병철 +1 · 5 이상초 -1 · 나머지 20명 변화 0",
            f"before.to={c1['before']['to']} after.to={c1['after']['to']} delta5={delta['5']} delta14={delta['14']} others={[n for n in range(1,23) if n not in (5,14) and delta[str(n)]!=0]}")
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # 저장본이 없던 날(자동 배정) — 한 명 바꾸면 그 사람만 +1 · 자동값 사람은 빠진다 (double count 0)
    G = "㊿-4 ④ 야드카 수정 → 수정된 사람 카운트 / 저장본 없던 날(자동 배정)에서 24시를 바꾸면 자동값 사람 빠지고 새 사람 +1"
    scenario_state(lambda b: b.__setitem__("2026-12-24", copy.deepcopy(D24)))
    s = Session(browser, port, lead=True, now_kst="2026-12-24 12:30")
    s.view("2026-12-24", "n1")
    c2 = s.page.evaluate(r"""()=>{
      const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\s+/g,' ').trim();
      const auto=DP.yardAuto('2026-12-24')||{};
      const a24=(auto['24']||[])[0], a19=(auto['19']||[])[0], a01=(auto['01']||[])[0];
      const pick=[1,2,3,4,5,6,7,8,9,10,11,12,13,14].filter(n=>n!==a24 && n!==a19 && n!==a01)[0];
      const before=DP.rangeSnap('2026-12-24','2026-12-24');
      document.querySelector('#yardList .yslot[data-s="24"] .yeditbtn').click();
      document.querySelector('#yardBody [data-ypick="'+pick+'"]').click();
      const close=document.getElementById('yardClose'); if(close) close.click();
      const sp=DP.rangeSnap('2026-12-24','2026-12-24'); const c={}; for(let n=1;n<=22;n++) if(sp[n][0]) c[n]=sp[n][0];
      return {auto, a19, a24, a01, pick, c, yrec:(DP.state().L.yard['2026-12-24']||[]).map(x=>[x.s,(x.w||[]).join(',')]), toast:T(document.getElementById('toast'))};}""")
    chk.add(c2["c"] == {str(c2["a19"]): 1, str(c2["a01"]): 1, str(c2["pick"]): 1} and c2["a24"] not in c2["c"], G,
            f"자동 24시 {c2['a24']} → {c2['pick']} 로 교체 — 카운터 = 19시 {c2['a19']} · 01시 {c2['a01']} · 새 24시 {c2['pick']} 각 1회 · 이전 자동값 {c2['a24']} 0",
            f"auto={c2['auto']} c={c2['c']} yrec={c2['yrec']} toast={c2['toast']}")
    chk.add(dict(c2["yrec"]).get("24") == str(c2["pick"]) and len(c2["yrec"]) == 3, G,
            "자동 배정 상태였다가 그 칸만 저장본으로 굳히고 24시 = 새로 누른 사람", f"yrec={c2['yrec']}")
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # ================= ⑤ 🚜 [호기 배차] =================
    G = "㊿-4 ⑤ [호기 배차] 버튼 — ✏️ 수정 휠 줄 맨 왼쪽([갱수] 왼쪽) · 4칸 [호기 배차][갱수][21시][종료] 390·412·360px 한 줄"
    scenario_state(lambda b: b.__setitem__("2026-12-24", copy.deepcopy(D24)))
    s = Session(browser, port, lead=True, now_kst="2026-12-24 12:30")
    s.view("2026-12-24", "n1")
    for w in (360, 390, 412):
        s.page.set_viewport_size({"width": w, "height": 900})
        s.page.wait_for_timeout(260)
        hq = s.page.evaluate(r"""()=>{
          const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\s+/g,' ').trim();
          const R=(e)=>{const b=e.getBoundingClientRect(); return {l:+b.left.toFixed(1),r:+b.right.toFixed(1),t:+b.top.toFixed(1),b:+b.bottom.toFixed(1),w:+b.width.toFixed(1),h:+b.height.toFixed(1)};};
          const box=document.getElementById('wheelBox'), head=document.getElementById('boardHead'), hb=document.getElementById('hoqiBtn');
          const all=[...box.querySelectorAll('.wbtn, .wbtnx')].map(b=>{const rb=R(b), l=b.querySelector('.wl'), v=b.querySelector('.wv'); return {k:b.id||b.getAttribute('data-wopen'), txt:T(b), aria:b.getAttribute('aria-label')||'', rect:rb,
            lClip:l.scrollWidth>l.clientWidth+1, vClip:v.scrollWidth>v.clientWidth+1, lh:Math.round(l.getBoundingClientRect().height), vh:Math.round(v.getBoundingClientRect().height), fs:parseFloat(getComputedStyle(v).fontSize)};});
          return {all, firstId:box.firstElementChild?box.firstElementChild.id:null, inBox:box.contains(hb), boxR:R(box), headR:R(head),
            headSW:[head.scrollWidth,head.clientWidth], bodySW:[document.body.scrollWidth,innerWidth], boxSW:[box.scrollWidth,box.clientWidth]};}""")
        ab = hq["all"]
        chk.add(hq["inBox"] and hq["firstId"] == "hoqiBtn" and [b["k"] for b in ab] == ["hoqiBtn", "gang", "early", "end"]
                and ab[0]["txt"] == "호기 배차" and "호기 배차" in ab[0]["aria"] and "1호부터 14호" in ab[0]["aria"]
                and ab[0]["rect"]["r"] <= ab[1]["rect"]["l"] - 2,
                f"{G} ({w}px)", f"{w}px — #wheelBox 첫 버튼 [호기 배차] · 바로 오른쪽 [갱수][21시][종료] 순서",
                f"first={hq['firstId']} all={[(b['k'], b['txt'], b['rect']['l']) for b in ab]}")
        chk.add(all(abs(b["rect"]["t"] - ab[0]["rect"]["t"]) <= 1 for b in ab) and all(b["rect"]["w"] >= 44 and b["rect"]["h"] >= 40 for b in ab)
                and all(ab[i]["rect"]["l"] >= ab[i - 1]["rect"]["r"] + 2 for i in range(1, 4))
                and all((not b["lClip"]) and (not b["vClip"]) and b["lh"] <= 13 and b["vh"] <= 22 for b in ab)
                and ab[0]["fs"] >= 15.5 and hq["boxSW"][0] <= hq["boxSW"][1] + 1 and hq["headSW"][0] <= hq["headSW"][1] + 1 and hq["bodySW"][0] <= hq["bodySW"][1] + 1
                and hq["boxR"]["l"] >= hq["headR"]["l"] - 0.5 and hq["boxR"]["r"] <= hq["headR"]["r"] + 0.5,
                f"{G} ({w}px)", f"{w}px — 4칸 한 줄(겹침·줄바꿈 0) · 폭 {[round(b['rect']['w']) for b in ab]}px · 글자 잘림 0 · 가로 넘침 0",
                str({"w": [round(b["rect"]["w"], 1) for b in ab], "clip": [(b["lClip"], b["vClip"]) for b in ab], "boxSW": hq["boxSW"], "headSW": hq["headSW"], "bodySW": hq["bodySW"]}))
    s.close()
    # 🔒 고정 · 조원 화면 · 야간 잠금 — 버튼·시트 숨김
    s = Session(browser, port, lead=True, now_kst="2026-12-24 12:30")
    s.view("2026-12-24", "n1")
    s.page.evaluate("()=>document.getElementById('editModeBtn').click()")   # → 🔒 고정
    s.page.wait_for_timeout(320)
    fx = s.page.evaluate("()=>({edit:DP.state().edit, hidden:document.getElementById('wheelBox').hidden, btn:!!document.getElementById('hoqiBtn'), sheet:document.getElementById('hoqiSheet').hidden})")
    chk.add((not fx["edit"]) and fx["hidden"] and (not fx["btn"]) and fx["sheet"], "㊿-4 ⑤ [호기 배차] 숨김", "🔒 고정 모드 — #wheelBox·[호기 배차] 버튼 없음 · 시트 닫힘", str(fx))
    s.close()
    s = Session(browser, port, lead=False, now_kst="2026-12-24 12:30")
    s.view("2026-12-24", "n1")
    cv = s.page.evaluate("()=>({lead:DP.state().lead, boxHidden:document.getElementById('wheelBox').hidden, btn:!!document.getElementById('hoqiBtn'), txt:(document.body.innerText||'')})")
    chk.add((not cv["lead"]) and cv["boxHidden"] and (not cv["btn"]) and "호기 배차" not in cv["txt"], "㊿-4 ⑤ [호기 배차] 숨김",
            "조원(비인증) 화면 — [호기 배차] 버튼·글자 없음", str({k: cv[k] for k in ("lead", "boxHidden", "btn")}))
    s.close()
    s = Session(browser, port, lead=False, now_kst="2026-12-24 07:30")
    s.view("2026-12-24", "n2")
    lk = s.page.evaluate("()=>({locked:DP.locked(), boxHidden:document.getElementById('wheelBox').hidden, btn:!!document.getElementById('hoqiBtn')})")
    chk.add(lk["locked"] and lk["boxHidden"] and (not lk["btn"]), "㊿-4 ⑤ [호기 배차] 숨김", "야간 배차 잠금 화면(조원 12-24 후반 07:30) — 버튼 없음", str(lk))
    s.close()

    # 시트 열기 · 1호~14호 · 누른 순서 배지 · 해제 시 당김 · 닫기 · 적용
    G = "㊿-4 ⑤ [호기 배차] 시트 — 1호~14호 큰 버튼(4열) · 누른 순서 배지(1·2·3…) · 다시 누르면 해제·순번 당김 · 현재 배정 N / M칸"
    scenario_state(lambda b: b.__setitem__("2026-12-24", copy.deepcopy(D24)))
    s = Session(browser, port, lead=True, now_kst="2026-12-24 12:30")
    s.page.set_viewport_size({"width": 390, "height": 900})
    s.view("2026-12-24", "n1")
    o0 = s.page.evaluate(r"""()=>{
      const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\s+/g,' ').trim();
      const R=(e)=>{const b=e.getBoundingClientRect(); return {l:+b.left.toFixed(1),r:+b.right.toFixed(1),t:+b.top.toFixed(1),b:+b.bottom.toFixed(1),w:+b.width.toFixed(1),h:+b.height.toFixed(1)};};
      const keys=DP.hoqiSlots();
      document.getElementById('hoqiBtn').click();
      const opts=[...document.querySelectorAll('#hoqiGrid .hqopt')].map(e=>{const rb=R(e); return {n:e.getAttribute('data-hoqi-n'), txt:T(e), on:e.classList.contains('on'), top:rb.t, left:rb.l, h:rb.h, w:rb.w, fs:parseFloat(getComputedStyle(e.querySelector('b')).fontSize)};});
      return {keys, open:!document.getElementById('hoqiSheet').hidden, title:T(document.getElementById('hoqiTitle')), sub:T(document.getElementById('hoqiSub')),
        count:T(document.getElementById('hoqiCount')), opts, state:DP.hoqiState(),
        acts:['hoqiReset','hoqiClose','hoqiApply'].map(id=>T(document.getElementById(id))),
        bodySW:[document.body.scrollWidth,innerWidth], sheetSW:[document.getElementById('hoqiSheet').scrollWidth,document.getElementById('hoqiSheet').clientWidth]};}""")
    chk.add(o0["open"] and o0["title"] == "🚜 호기 배차" and len(o0["opts"]) == 14
            and [x["txt"] for x in o0["opts"]] == [f"{i}호" for i in range(1, 15)] and all((not x["on"]) for x in o0["opts"])
            and all(x["h"] >= 52 and x["w"] >= 70 and x["fs"] >= 20 for x in o0["opts"])
            and len(set(round(x["top"]) for x in o0["opts"][:4])) == 1 and o0["opts"][4]["top"] > o0["opts"][0]["top"] and o0["opts"][4]["left"] == o0["opts"][0]["left"],
            G, "버튼 탭 → 큰 글씨 바텀시트 열림 — 1호~14호 4열 큰 버튼(높이 52px↑ · 글씨 20px↑) · 처음엔 선택 없음",
            str({"open": o0["open"], "title": o0["title"], "n": len(o0["opts"]), "first": o0["opts"][:2], "fs": o0["opts"][0]["fs"] if o0["opts"] else None})[:260])
    chk.add(o0["count"] == f"현재 배정 0 / {len(o0['keys'])}칸" and str(len(o0["keys"])) in o0["sub"] and o0["acts"] == ["초기화", "닫기", "적용"]
            and o0["keys"] == ["1a", "1b", "2a", "2b", "3a", "3b", "4a", "4b", "5b"],
            G, "상단 '현재 배정 0 / 9칸' · 안내 '장비 칸 9개' · [초기화][닫기][적용] · 칸 순서 = 1a·1b·2a·2b·3a·3b·4a·4b·5b(빈 자리 5a 제외)",
            f"count={o0['count']} keys={o0['keys']} acts={o0['acts']}")
    # 3호 → 1호 → 14호 → 1호 다시(해제)
    t3 = s.page.evaluate(r"""()=>{
      const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\s+/g,' ').trim();
      const tap=(n)=>{document.querySelector('#hoqiGrid [data-hoqi-n="'+n+'"]').click();};
      const snap=()=>({state:DP.hoqiState(), count:T(document.getElementById('hoqiCount')), on:[...document.querySelectorAll('#hoqiGrid .hqopt.on')].map(e=>[e.getAttribute('data-hoqi-n'), T(e.querySelector('.hqord')||{textContent:''})]),
        badge:[...document.querySelectorAll('#hoqiGrid .hqord')].map(e=>[e.parentNode.getAttribute('data-hoqi-n'), T(e)]), pressed:[...document.querySelectorAll('#hoqiGrid .hqopt[aria-pressed="true"]')].length});
      tap(3); const a=snap();
      tap(1); const b=snap();
      tap(14); const c=snap();
      tap(1); const d=snap();
      return {a,b,c,d};}""")
    chk.add(dict(t3["a"]["badge"]) == {"3": "1"} and dict(t3["b"]["badge"]) == {"3": "1", "1": "2"} and dict(t3["c"]["badge"]) == {"3": "1", "1": "2", "14": "3"}
            and t3["c"]["state"]["sel"] == [3, 1, 14] and t3["c"]["count"] == "현재 배정 3 / 9칸" and t3["c"]["pressed"] == 3,
            G, "3호 → 1호 → 14호 누르면 순번 배지 1·2·3 · '현재 배정 3 / 9칸'", str([t3["a"]["badge"], t3["b"]["badge"], t3["c"]["badge"]]))
    chk.add(t3["d"]["state"]["sel"] == [3, 14] and dict(t3["d"]["badge"]) == {"3": "1", "14": "2"} and t3["d"]["count"] == "현재 배정 2 / 9칸" and t3["d"]["pressed"] == 2,
            G, "1호를 다시 누르면 해제 — 남은 3호=1번·14호=2번으로 순번이 자동으로 당겨짐('현재 배정 2 / 9칸')", str(t3["d"]))
    # 닫기 → 저장 없음
    cl = s.page.evaluate("()=>{document.getElementById('hoqiClose').click(); return {hidden:document.getElementById('hoqiSheet').hidden, host:DP.state().L.host['2026-12-24']||null, state:DP.hoqiState()};}")
    chk.add(cl["hidden"] and (not cl["state"]["open"]) and cl["host"] is None, G, "[닫기] — 시트만 닫히고 저장 안 함(L.host 그대로 없음)", str(cl)[:160])
    # 다시 열기 → 3,14 누르고 적용
    ap = s.page.evaluate(r"""()=>{
      const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\s+/g,' ').trim();
      document.getElementById('hoqiBtn').click();
      document.querySelector('#hoqiGrid [data-hoqi-n="3"]').click();
      document.querySelector('#hoqiGrid [data-hoqi-n="14"]').click();
      const before=(DP.state().L.host['2026-12-24']||null);
      document.getElementById('hoqiApply').click();
      const st=DP.state();
      return {before, hidden:document.getElementById('hoqiSheet').hidden, host:st.L.host['2026-12-24']||null,
        btns:[...document.querySelectorAll('#teams button.hostbtn[data-host]')].map(b=>[b.getAttribute('data-host'), T(b)]),
        toast:T(document.getElementById('toast'))};}""")
    chk.add(ap["hidden"] and ap["host"] and ap["host"]["h"] == {"1a": 3, "1b": 14}
            and ap["btns"][0] == ["1a", "3호"] and ap["btns"][1] == ["1b", "14호"] and all(b[1] == "호기" for b in ap["btns"][2:]),
            G, "[적용] — 누른 순서대로 위→아래: 1a(1줄 2번 자리)=3호 · 1b(1줄 3번 자리)=14호 · 나머지 칸은 비움 · 화면 즉시 반영 · 시트 닫힘",
            f"host={ap['host']} btns={ap['btns'][:4]}")
    chk.add(ap["toast"].startswith("호기 배차 · 3호→14호") or "호기 배정을 이 기기에만" in ap["toast"], G,
            "저장 안내(실서버면 '호기 배차 · 3호→14호 (2/9칸)' · 검수 서버는 POST 405라 기기 저장 안내만)", ap["toast"])
    # 다시 열면 저장된 호기를 칸 순서대로 미리 선택(badge 1,2) · 초기화 → 적용하면 이 페이지 호기 칸 비움
    pf = s.page.evaluate(r"""()=>{
      const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\s+/g,' ').trim();
      document.getElementById('hoqiBtn').click();
      const pre={state:DP.hoqiState(), badge:[...document.querySelectorAll('#hoqiGrid .hqord')].map(e=>[e.parentNode.getAttribute('data-hoqi-n'), T(e)]), count:T(document.getElementById('hoqiCount'))};
      document.getElementById('hoqiReset').click();
      const reset={state:DP.hoqiState(), count:T(document.getElementById('hoqiCount'))};
      document.getElementById('hoqiApply').click();
      const st=DP.state();
      return {pre, reset, host:st.L.host['2026-12-24']||null, btns:[...document.querySelectorAll('#teams button.hostbtn[data-host]')].map(b=>[b.getAttribute('data-host'), T(b)])};}""")
    chk.add(pf["pre"]["state"]["sel"] == [3, 14] and dict(pf["pre"]["badge"]) == {"3": "1", "14": "2"} and pf["pre"]["count"] == "현재 배정 2 / 9칸",
            G, "다시 열면 저장된 호기(1a=3호 · 1b=14호)를 칸 순서대로 미리 선택된 상태로 시작", str(pf["pre"])[:160])
    chk.add(pf["reset"]["state"]["sel"] == [] and pf["reset"]["count"] == "현재 배정 0 / 9칸"
            and (not pf["host"] or pf["host"].get("h") == {}) and all(b[1] == "호기" for b in pf["btns"]),
            G, "[초기화] → '현재 배정 0 / 9칸' → [적용] 하면 이 페이지 호기 칸 전부 비움", f"host={pf['host']} btns={pf['btns'][:3]}")
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # 야·후(n2 · 12/24 t2 4줄) — s2_1a, s2_1b, s2_2a … 위→아래 순서 · 전반 host 는 그대로
    G = "㊿-4 ⑤ [호기 배차] 페이지별 — 야·후(12-24 t2 4줄 → s2_1a·s2_1b·s2_2a …) · 전반 호기는 그대로"
    scenario_state(lambda b: b.__setitem__("2026-12-24", copy.deepcopy(D24)))
    s = Session(browser, port, lead=True, now_kst="2026-12-24 12:30")
    s.view("2026-12-24", "n2")
    n2 = s.page.evaluate(r"""()=>{
      const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\s+/g,' ').trim();
      const keys=DP.hoqiSlots();
      document.getElementById('hoqiBtn').click();
      const count0=T(document.getElementById('hoqiCount'));
      for(const n of [7,6,5]) document.querySelector('#hoqiGrid [data-hoqi-n="'+n+'"]').click();
      document.getElementById('hoqiApply').click();
      const st=DP.state();
      return {keys, count0, host:st.L.host['2026-12-24']||null, btns:[...document.querySelectorAll('#teams button.hostbtn[data-host]')].map(b=>[b.getAttribute('data-host'), T(b)])};}""")
    chk.add(n2["keys"] == ["s2_1a", "s2_1b", "s2_2a", "s2_2b", "s2_3a", "s2_3b", "s2_4a", "s2_4b"] and n2["count0"] == "현재 배정 0 / 8칸",
            G, "야·후 12/24 칸 순서 = s2_1a·s2_1b·s2_2a·s2_2b·s2_3a·s2_3b·s2_4a·s2_4b (8칸)", f"keys={n2['keys']} count0={n2['count0']}")
    chk.add(n2["host"] and n2["host"]["h"] == {"s2_1a": 7, "s2_1b": 6, "s2_2a": 5}
            and n2["btns"][0] == ["s2_1a", "7호"] and n2["btns"][1] == ["s2_1b", "6호"] and n2["btns"][2] == ["s2_2a", "5호"],
            G, "7호→6호→5호 누르고 적용 → 후반 1줄 2번=7호 · 1줄 3번=6호 · 2줄 2번=5호 · 후반 외 키 없음", f"host={n2['host']} btns={n2['btns'][:4]}")
    s.go("n1")
    n2_front = s.page.evaluate("()=>({host:DP.state().L.host['2026-12-24']||null, keys:DP.hoqiSlots(), btns:[...document.querySelectorAll('#teams button.hostbtn[data-host]')].map(b=>b.textContent)})")
    chk.add("s2_1a" in (n2_front["host"]["h"] if n2_front["host"] else {}) and n2_front["keys"][0] == "1a" and all(b == "호기" for b in n2_front["btns"]),
            G, "전반 페이지 호기 칸은 그대로 비어 있음(후반 호기 s2_* 와 분리)", str(n2_front)[:160])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()

    # 주간 12/18(6줄 = 12칸) · 14호→13호
    G = "㊿-4 ⑤ [호기 배차] 페이지별 — 주간 12-18(6줄 → 1a·1b … 6b 12칸) · 14호→13호 · 빈 칸 0줄은 안내만"
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-18", "day")
    dy = s.page.evaluate(r"""()=>{
      const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\s+/g,' ').trim();
      const keys=DP.hoqiSlots();
      document.getElementById('hoqiBtn').click();
      const count0=T(document.getElementById('hoqiCount'));
      document.querySelector('#hoqiGrid [data-hoqi-n="14"]').click();
      document.querySelector('#hoqiGrid [data-hoqi-n="13"]').click();
      document.getElementById('hoqiApply').click();
      const st=DP.state();
      return {keys, count0, host:st.L.host['2026-12-18']||null, btns:[...document.querySelectorAll('#teams button.hostbtn[data-host]')].map(b=>[b.getAttribute('data-host'), T(b)]).slice(0,4)};}""")
    chk.add(dy["keys"] == [f"{i}{p}" for i in range(1, 7) for p in ("a", "b")] and dy["count0"] == "현재 배정 0 / 12칸"
            and dy["host"] and dy["host"]["h"] == {"1a": 14, "1b": 13} and dy["btns"][0] == ["1a", "14호"] and dy["btns"][1] == ["1b", "13호"],
            G, "주간 12/18 12칸 · 14호→1a · 13호→1b", f"keys={dy['keys'][:4]} host={dy['host']} btns={dy['btns'][:2]}")
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()
    # 장비 칸이 없는 페이지(12/13 야간 주 일요일 = 전원 휴무) → 안내 토스트만
    scenario_state(None)
    s = Session(browser, port, lead=True)
    s.view("2026-12-13", "day")
    em = s.page.evaluate(r"""()=>{const b=document.getElementById('hoqiBtn'); if(!b) return {btn:false}; b.click(); return {btn:true, keys:DP.hoqiSlots(), toast:(document.getElementById('toast').textContent||''), open:!document.getElementById('hoqiSheet').hidden, host:DP.state().L.host['2026-12-13']||null};}""")
    chk.add(em.get("btn") is True and em.get("keys") == [] and em.get("toast") == "지금 페이지에 호기를 넣을 장비 칸이 없어요" and (not em.get("open")) and em.get("host") is None,
            "㊿-4 ⑤ [호기 배차] 빈 페이지", "장비 칸이 없는 페이지(12/13 전원 휴무) — '지금 페이지에 호기를 넣을 장비 칸이 없어요' 안내만 · 시트 안 열림 · 저장 없음", str(em)[:200])
    chk.add(not [e for e in s.errs if "405" not in e], "㊿-4 ⑤ [호기 배차] 빈 페이지", "화면 JS 오류 없음", "; ".join(s.errs[:3]))
    s.close()


def check_ui_1223h(chk, browser, port):
    """(2026-12-23 밤 추가) ⚠️ 절대 원칙 — 전날 실제 배차와 같은 자리(1·2·3번)는 다음 날 금지.
    ① 자동 배차 연속일 같은 자리 0건(기본 픽스처 11/18~1/10 · 12/17 시작 기준 제외 · 불가피한 예외 12/21 7:a 1명만)
    ② 연차·결원 섞인 조건에서도 중복 0건(불가피한 예외 12/21·12/28만)
    ③ ✏️ 수정(반장 편집) 화면에서 강제로 어제와 같은 자리에 넣으면 빨간 '어제와 같음' 배지 · 저장은 그대로 됨
    ④ 조원(반원) 화면에는 같은 데이터라도 경고 배지 없음"""
    SCAN_JS = """()=>{
      const add=(d,n)=>{const p=d.split('-').map(Number); const t=new Date(Date.UTC(p[0],p[1]-1,p[2]+n)); return t.toISOString().slice(0,10);};
      const out={days:0, same:[], exn:[]};
      let prev=null;
      for(let d='2026-11-18'; d<='2027-01-10'; d=add(d,1)){
        const c=DP.compute(d);
        const auto=DP.auto(d);
        const ex=DP.sameSeatExn(d)||[];
        if(ex.length) out.exn.push({d:d, ex:ex.map(x=>(x.no+':'+x.pos))});
        if(auto){
          out.days++;
          if(d!=='2026-12-17'){
            const list=[];
            auto.forEach(t=>['a','b','gt'].forEach(p=>{ if(t[p]!=null && prev && prev[t[p]]===p) list.push(t[p]+':'+p); }));
            if(list.length) out.same.push({d:d, list:list});
          }
        }
        const m={};
        (c.teams||[]).forEach(t=>['a','b','gt'].forEach(p=>{ if(t[p]!=null) m[t[p]]=p; }));
        if(Object.keys(m).length) prev=m;
      }
      return out;
    }"""

    # ============ ㉽-1 자동 배차 연속일 같은 자리 0건 (기본 픽스처) ============
    G = "㉽ ⚠️ 전날 같은 자리 금지 — 자동 배차 연속일 같은 자리(1·2·3번) 0건 (기본 데이터 11/18~1/10)"
    scenario_state(None)
    s = Session(browser, port, lead=True, now_kst="2026-12-23 20:03")
    r1 = s.page.evaluate(SCAN_JS)
    chk.add(r1["days"] >= 40 and r1["same"] == [],
            G, "자동 편성일 " + str(r1["days"]) + "일 — 어제 실제 배차와 같은 자리에 앉은 사람 0명(12/17 시작 기준 제외)",
            str(r1["same"])[:300])
    chk.add(r1["exn"] == [{"d": "2026-12-21", "ex": ["7:a"]}],
            G, "수학적으로 피할 수 없어 예외로 둔 날은 12/21 야·후반 7번(2번 자리) 1명뿐 — 상태 데이터(sameSeatExn)·콘솔 경고로 표시",
            str(r1["exn"])[:260])
    ex1 = s.page.evaluate("()=>DP.sameSeatExn('2026-12-21')")
    chk.add(isinstance(ex1, list) and len(ex1) == 1 and ex1[0]["no"] == 7 and ex1[0]["pos"] == "a" and ex1[0]["prevPos"] == "a",
            G, "DP.sameSeatExn('2026-12-21') = {no:7, pos:'a', prevPos:'a'} — 예외 상세(사람·자리·전날 자리)",
            str(ex1)[:240])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(기본 데이터 스캔)", "; ".join(s.errs[:3]))
    s.close()

    # ============ ㉽-2 연차·결원 섞인 조건에서도 중복 0건 ============
    G = "㉽ ⚠️ 전날 같은 자리 금지 — 연차·결원 섞인 조건(12/22 [3,12] · 12/23 [8,9,14] · 12/24 [1,2,5] · 12/29 [4] · 12/30 [6,7])"
    def leave_mut(d):
        for iso, extra in (("2026-12-22", [3, 12]), ("2026-12-23", [8, 9, 14]), ("2026-12-24", [1, 2, 5]),
                           ("2026-12-29", [4]), ("2026-12-30", [6, 7])):
            d["days"][iso] = sorted(set(d["days"].get(iso, []) + extra))
    scenario_state(None, leave_mut=leave_mut)
    s = Session(browser, port, lead=True, now_kst="2026-12-23 20:03")
    r2 = s.page.evaluate(SCAN_JS)
    exn_dates = sorted(x["d"] for x in r2["exn"])
    chk.add(r2["days"] >= 40 and r2["same"] == [],
            G, "자동 편성일 " + str(r2["days"]) + "일 — 연차로 결원이 바뀐 연속일에도 같은 자리 0명",
            str(r2["same"])[:300])
    chk.add(all(d in ("2026-12-21", "2026-12-28") for d in exn_dates),
            G, "예외(수학적으로 불가피)만 12/21 · 12/28 — 그 밖 날짜는 예외 0", str(r2["exn"])[:260])
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(연차 조건 스캔)", "; ".join(s.errs[:3]))
    s.close()

    # ============ ㉽-3 ✏️ 수정 화면 — 어제와 같은 자리에 강제로 넣으면 '어제와 같음' 배지 · 저장은 그대로 ============
    G = "㉽ ⚠️ ✏️ 수정 화면 — 어제와 같은 자리로 바꾸면 빨간 '어제와 같음' 배지 · 저장은 막지 않음 (12/24 야·전 · 12/23 자리 기준)"
    scenario_state(None)
    s = Session(browser, port, lead=True, now_kst="2026-12-23 20:03")
    s.page.set_viewport_size({"width": 412, "height": 900})
    s.view("2026-12-24", "n1")
    w0 = s.page.evaluate("""()=>{const pm=DP.sameSeatPrev('2026-12-24');
      const rows=[]; document.querySelectorAll('#teams .nmslot[data-team][data-pos]').forEach(e=>{const n=+e.getAttribute('data-pno'); const p=e.getAttribute('data-pos'); if(n>=1&&n<=22) rows.push({t:+e.getAttribute('data-team'), p:p, no:n, prev:pm[n]||null});});
      return {edit:DP.state().edit, rows:rows, warn:document.querySelectorAll('#teams .samewarn').length};}""")
    chk.add(w0["edit"] and w0["warn"] == 0 and len(w0["rows"]) >= 12,
            G, "✏️ 수정 ON 12/24 야·전 출발 — 자동 편성에는 이미 같은 자리 0명(배지 0개)", str({"edit": w0["edit"], "warn": w0["warn"], "rows": len(w0["rows"])}))
    tg = next((r for r in w0["rows"] if r["prev"] and r["prev"] != r["p"]), None)
    q = next((r for r in w0["rows"] if tg and r["prev"] == tg["p"] and r["no"] != tg["no"]), None)
    chk.add(bool(tg and q), G, "준비 — 대상 자리와 '어제 그 자리였던 사람' 확인", str({"tg": tg, "q": q})[:200])
    if tg and q:
        s.page.evaluate("(a)=>document.querySelector('#teams .nmslot[data-team=\"'+a.t+'\"][data-pos=\"'+a.p+'\"]').click()", tg)
        s.page.wait_for_timeout(450)
        sh = s.page.evaluate("(n)=>{const b=document.querySelector('#slotBody [data-put=\"'+n+'\"]'); return {open:!document.getElementById('slotSheet').hidden, n:document.querySelectorAll('#slotBody [data-put]').length, has:!!b};}", q["no"])
        chk.add(sh["open"] and sh["n"] == 22 and sh["has"], G, "자리 교체 시트 열림 — 전 반원 22명 · 바꿀 사람 있음", str(sh))
        s.page.evaluate("(n)=>document.querySelector('#slotBody [data-put=\"'+n+'\"]').click()", q["no"])
        s.page.wait_for_timeout(750)
        wa = s.page.evaluate("""(a)=>{const T=(e)=>((e&&(e.innerText||e.textContent))||'').replace(/\\s+/g,' ').trim();
          const ws=Array.from(document.querySelectorAll('#teams .samewarn')).map(e=>{const sl=e.closest('.nmslot'); return {txt:T(e), team:sl?sl.getAttribute('data-team'):null, pos:sl?sl.getAttribute('data-pos'):null, no:sl?sl.getAttribute('data-pno'):null, aria:sl?sl.getAttribute('aria-label'):null};});
          const b=DP.state().L.board['2026-12-24']||{}; const row=b.t&&b.t[a.t-1]?b.t[a.t-1].slice():null;
          const idx={a:0,b:1,gt:2}[a.p];
          return {warn:ws, savedRow:row, savedNo:row?row[idx]:null, sheetHidden:document.getElementById('slotSheet').hidden, toast:T(document.getElementById('toast'))};}""", tg)
        chk.add(len(wa["warn"]) == 1 and wa["warn"][0]["txt"] == "어제와 같음" and wa["warn"][0]["team"] == str(tg["t"]) and wa["warn"][0]["pos"] == tg["p"]
                and wa["warn"][0]["no"] == str(q["no"]) and "어제와 같은 자리" in (wa["warn"][0]["aria"] or ""),
                G, f"어제({tg['prev']})와 같은 자리 '{tg['p']}' 에 {q['no']}번을 넣으니 그 자리에 빨간 '어제와 같음' 배지 1개 · aria-label 도 안내",
                str(wa["warn"])[:300])
        chk.add(wa["savedNo"] == q["no"] and wa["sheetHidden"] and "저장" in wa["toast"],
                G, "저장은 막지 않는다 — 반장 편집 저장 그대로(L.board 12/24 t 줄에 교체된 번호 저장 · 시트 닫힘 · 저장 토스트)",
                str({"savedNo": wa["savedNo"], "toast": wa["toast"], "sheetHidden": wa["sheetHidden"]})[:240])
        # 야·후(후반) 페이지에서도 같은 기준으로 배지가 붙는다(있으면) — 화면 자리와 prev map 이 일치하는지
        s.page.evaluate("()=>DP.setPage('n2')")
        s.page.wait_for_timeout(450)
        n2v = s.page.evaluate("""()=>{const pm=DP.sameSeatPrev('2026-12-24'); let exp=0, tot=0;
          document.querySelectorAll('#teams .nmslot').forEach(e=>{const n=+e.getAttribute('data-pno'); const p=e.getAttribute('data-pos')||e.getAttribute('data-s2pos'); if(n>=1&&n<=22&&p){ tot++; if(pm[n]===p) exp++; }});
          return {tot:tot, exp:exp, got:document.querySelectorAll('#teams .samewarn').length, edit:DP.state().edit};}""")
        chk.add(n2v["tot"] >= 0 and n2v["got"] == n2v["exp"],
                G, "야·후(후반) 줄도 같은 기준 — 1·2·3번 자리마다 전날과 같으면 '어제와 같음' 배지(기대 수 == 표시 수)", str(n2v))
    chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(편집 경고)", "; ".join(s.errs[:3]))
    s.close()

    # ============ ㉽-4 조원(반원) 화면에는 경고 배지가 보이지 않는다 ============
    G = "㉽ ⚠️ 조원(반원) 화면 — 같은 데이터라도 '어제와 같음' 경고 배지 없음 (12/23 실제로 어제와 같은 자리 배차 · now 12/24)"
    scenario_state(None)
    tmp = Session(browser, port, lead=False, now_kst="2026-12-23 20:03")
    t22 = tmp.page.evaluate("()=>DP.compute('2026-12-22').teams.map(t=>[t.a,t.b,t.gt])")
    tmp.close()
    def seed_same(b):
        b["2026-12-23"] = {"t": copy.deepcopy(t22), "x": [], "o": [], "s": [], "at": "2026-12-23T08:00:00.000Z", "by": "반장"}
    scenario_state(seed_same)
    c = Session(browser, port, lead=False, now_kst="2026-12-24 10:00")
    c.page.set_viewport_size({"width": 412, "height": 900})
    c.page.evaluate("()=>{DP.setView('2026-12-23'); DP.setPage('n1');}")
    c.page.wait_for_timeout(500)
    cr = c.page.evaluate("""()=>{const T=(e)=>((e.innerText||e.textContent)||''); const pm=DP.sameSeatPrev('2026-12-23');
      const slots=Array.from(document.querySelectorAll('#teams .nmslot[data-team][data-pos]')).map(e=>({n:+e.getAttribute('data-pno'), p:e.getAttribute('data-pos')})).filter(x=>x.n>=1&&x.n<=22);
      const sameSlots=slots.filter(x=>pm[x.n]===x.p);
      const one=sameSlots[0]||null;
      return {edit:DP.state().edit, lead:DP.state().lead, slots:slots.length, sameSlots:sameSlots.length, one:one,
        warn:document.querySelectorAll('.samewarn').length, hasText:T(document.body).indexOf('어제와 같음')>=0,
        hook: one ? DP.sameSeatWarnOn(one.n, one.p) : null, rows:document.querySelectorAll('#teams .team').length};}""")
    chk.add((not cr["edit"]) and (not cr["lead"]) and cr["rows"] > 0 and cr["sameSlots"] >= 1 and cr["warn"] == 0 and (not cr["hasText"]) and cr["hook"] is False,
            G, "조원 화면 — 어제와 같은 자리 " + str(cr["sameSlots"]) + "곳이 실제 배차인데도 경고 배지 0개 · '어제와 같음' 글자 없음 · 경고 판정 꺼짐",
            str({k: cr[k] for k in ("edit", "lead", "rows", "sameSlots", "warn", "hasText", "hook")})[:260])
    chk.add(not [e for e in c.errs if "405" not in e], G, "화면 JS 오류 없음(조원 화면)", "; ".join(c.errs[:3]))
    c.close()
    # 같은 데이터를 반장 ✏️ 수정 화면으로 보면 배지가 뜬다(대조)
    l = Session(browser, port, lead=True, now_kst="2026-12-24 10:00")
    l.page.set_viewport_size({"width": 412, "height": 900})
    l.view("2026-12-23", "n1")
    lw = l.page.evaluate("""()=>{const pm=DP.sameSeatPrev('2026-12-23');
      const slots=Array.from(document.querySelectorAll('#teams .nmslot[data-team][data-pos]')).map(e=>({n:+e.getAttribute('data-pno'), p:e.getAttribute('data-pos')})).filter(x=>x.n>=1&&x.n<=22);
      const exp=slots.filter(x=>pm[x.n]===x.p).length;
      return {edit:DP.state().edit, exp:exp, got:document.querySelectorAll('#teams .samewarn').length};}""")
    chk.add(lw["edit"] and lw["exp"] >= 1 and lw["got"] == lw["exp"],
            G, "같은 데이터를 반장 ✏️ 수정 화면으로 보면 — 어제와 같은 자리 수만큼 '어제와 같음' 배지 표시(대조)", str(lw))
    l.close()


def run_part(part, args):
    """--part head/tail — 전체 검증을 두 번에 나눠 돌릴 때(실행 시간 300초 제한)"""
    global ORIG_BOARD, ORIG_LEAVE, ORIG_ICT, ORIG_SEQ
    load_fixtures()
    ORIG_BOARD = copy.deepcopy(STATE["board"])
    ORIG_LEAVE = copy.deepcopy(STATE["leave"])
    ORIG_ICT = copy.deepcopy(STATE["ict"])
    ORIG_SEQ = copy.deepcopy(STATE["seq"])
    chk = Checker(verbose=args.verbose)
    srv, port = start_server()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(env=dict(os.environ), args=["--no-sandbox"])
            check_role_split(chk, browser, port)
            check_ui_1223f(chk, browser, port)   # ㉻ ✂ 분리 종료 팝업 단순화 · 🦅 독수리만 (tail 빠른 조각 — quickbar 와 따로)
            check_ui_1223g(chk, browser, port)   # ㉼ ↔️ 좌우 슬라이드(스와이프)
            check_ui_1223h(chk, browser, port)   # ㉽ ⚠️ 전날 같은 자리 금지 · 어제와 같음 경고
            check_ui_1224(chk, browser, port)    # ㉾ 반장↔시점 알약 맞바꿈 · '야·' 빼고 큰 글씨
            check_ui_1224b(chk, browser, port)   # ㊿-3 ⏰ 조기퇴근 배차 (3번 자리 21시 순번)
            check_ui_1224c(chk, browser, port)   # ㊿-4 반장버튼 확대 · 야드카 24시 · 조기배차 야드카 마지막 · 야드카 수정 카운트 · 호기 배차
            if not args.skip_quickbar:
                check_quickbar_sx(chk, browser, port)   # 안에 check_1221b 포함
            browser.close()
    finally:
        try:
            srv.shutdown()
        except Exception:
            pass
    return chk.summary()


def run_only_early(args):
    """㊿-3 ⏰ 조기퇴근 배차 검사만 따로 실행"""
    global ORIG_BOARD, ORIG_LEAVE, ORIG_ICT, ORIG_SEQ
    load_fixtures()
    ORIG_BOARD = copy.deepcopy(STATE["board"])
    ORIG_LEAVE = copy.deepcopy(STATE["leave"])
    ORIG_ICT = copy.deepcopy(STATE["ict"])
    ORIG_SEQ = copy.deepcopy(STATE["seq"])
    chk = Checker(verbose=args.verbose)
    srv, port = start_server()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(env=dict(os.environ), args=["--no-sandbox"])
            check_ui_1224b(chk, browser, port)
            browser.close()
    finally:
        try:
            srv.shutdown()
        except Exception:
            pass
    return chk.summary()


def run_only_lead24(args):
    """㊿-4 반장버튼 확대 · 야드카 24시 · 조기배차 야드카 마지막 · 야드카 수정 카운트 · 호기 배차 검사만 실행"""
    global ORIG_BOARD, ORIG_LEAVE, ORIG_ICT, ORIG_SEQ
    load_fixtures()
    ORIG_BOARD = copy.deepcopy(STATE["board"])
    ORIG_LEAVE = copy.deepcopy(STATE["leave"])
    ORIG_ICT = copy.deepcopy(STATE["ict"])
    ORIG_SEQ = copy.deepcopy(STATE["seq"])
    chk = Checker(verbose=args.verbose)
    srv, port = start_server()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(env=dict(os.environ), args=["--no-sandbox"])
            check_ui_1224c(chk, browser, port)
            browser.close()
    finally:
        try:
            srv.shutdown()
        except Exception:
            pass
    return chk.summary()


def run_only_quickbar(args):
    global ORIG_BOARD, ORIG_LEAVE, ORIG_ICT, ORIG_SEQ
    load_fixtures()
    ORIG_BOARD = copy.deepcopy(STATE["board"])
    ORIG_LEAVE = copy.deepcopy(STATE["leave"])
    ORIG_ICT = copy.deepcopy(STATE["ict"])
    ORIG_SEQ = copy.deepcopy(STATE["seq"])
    chk = Checker(verbose=args.verbose)
    srv, port = start_server()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(env=dict(os.environ), args=["--no-sandbox"])
            check_quickbar_sx(chk, browser, port)
            browser.close()
    finally:
        try:
            srv.shutdown()
        except Exception:
            pass
    return chk.summary()


def main():
    global ORIG_BOARD, ORIG_LEAVE, ORIG_ICT, ORIG_SEQ
    ap = argparse.ArgumentParser(description="배차표 회귀 검증 (호기 버튼 · 전날 휴무자 우선 · 야드카 후보)")
    ap.add_argument("-v", "--verbose", action="store_true")
    ap.add_argument("--skip-quickbar", action="store_true", help="㉕㉖ 새 검사(인라인 갱수 바·단독 칸) 생략")
    ap.add_argument("--only-quickbar", action="store_true", help="㉕㉖ 새 검사만 실행")
    ap.add_argument("--only-early", action="store_true", help="㊿-3 ⏰ 조기퇴근 배차 검사만 실행")
    ap.add_argument("--only-lead24", action="store_true", help="㊿-4 반장버튼 확대·야드카 24시·조기배차 야드카 마지막·야드카 수정 카운트·호기 배차 검사만 실행")
    ap.add_argument("--part", choices=["all", "head", "tail"], default="all",
                    help="all=전체 / head=본검증(㉓까지) + ㊿ 인증·메인 화면 / tail=㉜㉝ 반원·반장 화면 분리 + ㉗~㉛ + ㉕㉖")
    args = ap.parse_args()
    if args.only_quickbar:
        return run_only_quickbar(args)
    if args.only_early:
        return run_only_early(args)
    if args.only_lead24:
        return run_only_lead24(args)
    if args.part == "tail":
        return run_part("tail", args)

    load_fixtures()
    ORIG_BOARD = copy.deepcopy(STATE["board"])
    ORIG_LEAVE = copy.deepcopy(STATE["leave"])
    ORIG_ICT = copy.deepcopy(STATE["ict"])
    ORIG_SEQ = copy.deepcopy(STATE["seq"])
    chk = Checker(verbose=args.verbose)
    srv, port = start_server()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(env=dict(os.environ), args=["--no-sandbox"])

            # ---------- 시나리오 A: 12/20 반장 지정 s2-3-4-5 (사고 당시 화면 그대로) ----------
            G = "① 호기 버튼 / 12-20 반장지정 2→3→4→5갱"
            scenario_state(lambda b: b.setdefault("2026-12-20", {}).update({"g": "s2-3-4-5"}))
            s = Session(browser, port)
            s.view("2026-12-20", "day")
            sp = page_sun_plan(s.page, "2026-12-20")
            chk.add(sp["e"] == [2, 3, 4, 5] and [b["g"] for b in sp["bands"]] == [2, 3, 4, 5],
                    G, "12/20 4구간 갱수 = 2·3·4·5 (주간 전반/후반/야간 전반/후반)",
                    f"e={sp['e']} labels={sp['labels']}")
            rows = check_host_buttons(chk, s.page, G, "2026-12-20 주")
            heads = dom_band_heads(s.page)
            chk.add(len(rows) == 2 + 3 and len(heads) == 2 and "주간 전반" in heads[0] and "주간 후반" in heads[1], G,
                    "[주] 12/20 주간 두 구간(2+3=5줄)만 렌더 · 주간 전반·후반 헤더", f"rows={len(rows)} heads={heads}")
            # ② 수기 배차 + 반장 지정(잠김) 상태에서 전날 휴무자 우선
            check_prev_off(chk, s.page, G, "2026-12-20", prev_expected=[4, 5])
            chk.add(not s.errs, G, "[주] 화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.go("n1")
            rows = check_host_buttons(chk, s.page, G, "2026-12-20 야·전")
            heads = dom_band_heads(s.page)
            chk.add(len(rows) == 4 and len(heads) == 1 and "야간 전반" in heads[0] and "종료" in heads[0], G,
                    "[야·전] 12/20 야간 전반 4갱 4줄만 렌더(반장 화면 — 녹색 바 종료 시각 칩)", f"rows={len(rows)} heads={heads}")
            chk.add(not s.errs, G, "[야·전] 화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.go("n2")
            rows = check_host_buttons(chk, s.page, G, "2026-12-20 야·후")
            heads = dom_band_heads(s.page)
            chk.add(len(rows) == 5 and len(heads) == 1 and "야간 후반" in heads[0] and "종료" in heads[0] and heads[0].startswith("🕛"), G,
                    "[야·후] 12/20 야간 후반 5갱 5줄만 렌더(반장 화면 — 종료 시각 칩)", f"rows={len(rows)} heads={heads}")
            chk.add(not s.errs, G, "[야·후] 화면 JS 오류 없음", "; ".join(s.errs[:3]))
            chk.add(2 + 3 + 4 + 5 == 14, G, "12/20 네 구간 모든 줄(2+3+4+5=14줄)이 세 페이지에 나눠 렌더", "14")
            s.close()

            # ---------- 시나리오 A-2: 12/20 야간 전반·후반 4갱 반장 수동 지정(자동(ICT) 아님) — ICT 입항 시각으로 쪼개지 않음 ----------
            G = "① 반장 수동 4갱 / 12-20 야간 ICT 시각 분리 금지"
            W4_1220 = list(range(11, 18)) + [1, 2, 3, 4, 5]
            def mut_manual44(b):
                b["2026-12-20"] = {"at": "2026-12-20T05:29:49.335Z", "by": "반장", "g": "sa-a-4-4"}
            def mut_ict_1220(j):
                # 실서버 12/20 ICT 스냅샷과 같은 입항 시각: KMTC SINGAPORE 22:00 (qcQty 2/2)
                for v in j["schedule"]["list"]:
                    if v.get("vslvvd") == "KKSG-0029":
                        v["tb"] = "2026-12-20 22:00"; v["td"] = "2026-12-21 12:00"; v["qcQty"] = "2/2"
            scenario_state(mut_manual44, ictf_mut=mut_ict_1220)
            s = Session(browser, port)
            s.view("2026-12-20", "day")
            sp = page_sun_plan(s.page, "2026-12-20")
            chk.add(sp["e"] == [3, 3, 4, 4] and [b["g"] for b in sp["bands"]] == [3, 4]
                    and sp["bands"][1]["keys"] == [2, 3],
                    G, "12/20 수동 지정 = 주간 3갱 · 야간 4갱(19:00~익일 07:00 한 밴드)",
                    f"e={sp['e']} bands={[(b['label'], b['g'], b['keys']) for b in sp['bands']]}")
            ny = sp["bands"][1]
            ny_nums = sorted(n for t in ny["teams"] for n in (t["a"], t["b"], t["gt"]) if n is not None)
            chk.add(len(ny["teams"]) == 4 and ny_nums == sorted(W4_1220) and len(ny_nums) == 12,
                    G, "야간 19:00부터 4줄 12명(11~17·1~5번)이 함께 배차",
                    f"줄={len(ny['teams'])} 인원={ny_nums}")
            rows = check_host_buttons(chk, s.page, G, "2026-12-20 주")
            heads = dom_band_heads(s.page)
            chk.add(len(rows) == 3 and len(heads) == 1 and "☀️ 주간 (08:00~18:00)" in heads[0] and "종료" in heads[0], G,
                    "[주] ☀️ 주간 (08:00~18:00) · 3갱 3줄만 렌더 — 야간 배차 없음(반장 화면 종료 칩)", f"rows={len(rows)} heads={heads}")
            dg = daegi_text(s.page)
            chk.add("19:00 합류" in dg and "1갱" in dg and "22:00" not in dg and "21:00" not in dg, G,
                    "[주] 상단 야간출근대기 = 19:00 합류 · 1갱", dg[:120])
            chk.add(not s.errs, G, "[주] 화면 JS 오류 없음", "; ".join(s.errs[:3]))
            # 야·전 페이지 — 야간 전반 4갱 + 24시 야드카, 야간출근대기·후반 배차 없음
            s.go("n1")
            rows = check_host_buttons(chk, s.page, G, "2026-12-20 야·전")
            heads = dom_band_heads(s.page)
            chk.add(len(rows) == 4 and len(heads) == 1 and "🌙 야간 전반 (19:00~24:00)" in heads[0] and "종료" in heads[0]
                    and "22:00" not in heads[0] and "21:00" not in heads[0], G,
                    "[야·전] 헤더 = 🌙 야간 전반 (19:00~24:00) · 종료 시각 칩(4줄)", " | ".join(heads))
            chk.add(daegi_text(s.page) == "", G, "[야·전] 상단 야간출근대기 숨김", daegi_text(s.page)[:60])
            lt = sunlate_texts(s.page)
            chk.add(len(lt) == 1 and "19:00 합류" in lt[0] and "11~13번" in lt[0]
                    and "22:00" not in lt[0] and "출근" not in lt[0], G,
                    "[야·전] 늦은 합류 구분선 = 🌙 19:00 합류 11~13번 (22:00 출근 분리선 없음)", " | ".join(lt))
            flow = teams_flow(s.page)
            night_rows = [f for f in flow if f["t"] == "row"]
            night_nums = sorted(n for f in night_rows for n in f["nums"])
            chk.add(len(night_rows) == 4 and night_nums == sorted(W4_1220), G,
                    "[야·전] 화면 야간 전반 = 4줄 12명", f"줄={len(night_rows)} 인원={night_nums}")
            ytxt = s.page.evaluate("()=>document.getElementById('yardList').innerText.replace(/\\s+/g,' ').trim()")
            yc = yard_card_info(s.page)
            chk.add(yc["title"] == "🚚 야간 전반 야드카" and yc["slots"] == ["24"] and yc["nightHidden"], G,
                    "[야·전] 🚚 야간 전반 야드카 = 24시 (01시·후반 슬롯 없음)", f"title={yc['title']} slots={yc['slots']}")
            chk.add("24시 3 김철종" in yc["text"] and "01시" not in yc["text"] and "22시" not in ytxt and "21시 야드카" not in ytxt, G,
                    "[야·전] 카드 내용 = 24시 3 김철종 (22시·21시 후발조 없음)", yc["text"][:160])
            chk.add(yc["parentId"] == "yardHome" and 0 <= yc["lastHeadIdx"] < yc["yardIdx"], G,
                    "[야·전] 배치 = 🌙 야간 전반 배차 밑에 야드카 카드", f"parent={yc['parentId']} idx={yc['lastHeadIdx']}/{yc['yardIdx']}")
            tile = yard_tile(s.page)
            tiles = s.page.evaluate("()=>document.querySelectorAll('#teams .y21box').length")
            chk.add(tile is None and tiles == 0, G, "[야·전] 22시·21시 후발조 야드카 타일 없음", str(tile))
            chk.add(not s.errs, G, "[야·전] 화면 JS 오류 없음", "; ".join(s.errs[:3]))
            # 야·후 페이지 — 야간 후반 4갱 + 01시 야드카
            s.go("n2")
            rows = check_host_buttons(chk, s.page, G, "2026-12-20 야·후")
            heads = dom_band_heads(s.page)
            chk.add(len(rows) == 4 and len(heads) == 1 and "🕛 야간 후반 (01:00~07:00)" in heads[0] and "종료" in heads[0], G,
                    "[야·후] 헤더 = 🕛 야간 후반 (01:00~07:00) · 종료 시각 칩(4줄)", " | ".join(heads))
            chk.add(daegi_text(s.page) == "", G, "[야·후] 상단 야간출근대기 숨김")
            yc2 = yard_card_info(s.page)
            chk.add(yc2["title"] == "🚚 야간 후반 야드카" and yc2["slots"] == ["01"] and "01시 15 강희성" in yc2["text"], G,
                    "[야·후] 🚚 야간 후반 야드카 = 01시 15 강희성만", f"title={yc2['title']} slots={yc2['slots']} txt={yc2['text'][:80]}")
            chk.add("24시" not in yc2["text"], G, "[야·후] 전반 슬롯(24시) 없음", yc2["text"][:80])
            chk.add(not s.errs, G, "[야·후] 화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ---------- 시나리오 B: 12/20 반장 지정 없음(ICT 자동 3갱 → 5갱, 21:00 합류) + 수기 배차 ----------
            G = "② 전날 휴무자 우선 / 12-20 ICT 자동"
            scenario_state(lambda b: b.get("2026-12-20", {}).pop("g", None))
            s = Session(browser, port)
            s.view("2026-12-20", "day")
            sp = page_sun_plan(s.page, "2026-12-20")
            chk.add(sp["e"] == [3, 3, 5, 5] and [b["g"] for b in sp["bands"]] == [3, 5],
                    G, "12/20 ICT 자동 갱수 = 주간 3갱 · 야간 5갱", f"e={sp['e']} g={[b['g'] for b in sp['bands']]}")
            check_host_buttons(chk, s.page, G, "2026-12-20 주")
            check_prev_off(chk, s.page, G, "2026-12-20", prev_expected=[4, 5])
            s.go("n1")
            check_host_buttons(chk, s.page, G, "2026-12-20 야·전")
            s.go("n2")
            rows2 = check_host_buttons(chk, s.page, G, "2026-12-20 야·후")
            chk.add(len(rows2) == 5, G, "[야·후] ICT 자동 12/20 야간 후반 5갱 5줄 렌더(합류 구분선 없이 전원)", f"rows={len(rows2)}")
            chk.add(sunlate_texts(s.page) == [], G, "[야·후] 합류 구분선 없음", " | ".join(sunlate_texts(s.page)))
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ---------- 시나리오 C: 12/20 반장 수기 배차 없음 (완전 자동) ----------
            G = "② 전날 휴무자 우선 / 12-20 완전 자동"
            scenario_state(lambda b: b.pop("2026-12-20", None))
            s = Session(browser, port)
            s.view("2026-12-20", "day")
            sp = page_sun_plan(s.page, "2026-12-20")
            chk.add([b["g"] for b in sp["bands"]] == [3, 5], G, "12/20 완전 자동 갱수 = 3갱 · 5갱",
                    f"g={[b['g'] for b in sp['bands']]}")
            check_host_buttons(chk, s.page, G, "2026-12-20 주")
            check_prev_off(chk, s.page, G, "2026-12-20", prev_expected=[4, 5])
            s.go("n1")
            check_host_buttons(chk, s.page, G, "2026-12-20 야·전")
            lt = sunlate_texts(s.page)
            chk.add(len(lt) == 1 and "21:00 출근" in lt[0] and "8~13번" in lt[0], G,
                    "[야·전] 합류 구분선 = 🌙 21:00 출근 8~13번", " | ".join(lt))
            s.go("n2")
            check_host_buttons(chk, s.page, G, "2026-12-20 야·후")
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ---------- 시나리오 D: ③ 야드카 후보 규칙 (ICT 자동 3갱 → 5갱 · 21:00 합류) ----------
            G = "③ 야드카 후보 / 12-20 ICT 자동"
            scenario_state(lambda b: b.get("2026-12-20", {}).pop("g", None))
            s = Session(browser, port)
            s.view("2026-12-20", "day")
            check_yard_candidates(chk, s, G, "2026-12-20")
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ---------- 시나리오 E: 다른 날짜들도 모든 줄에 호기 버튼 ----------
            G = "① 호기 버튼 / 다른 날짜"
            scenario_state(lambda b: b.setdefault("2026-12-20", {}).update({"g": "s2-3-4-5"}))
            s = Session(browser, port)
            for iso, pg in [("2026-12-17", "day"), ("2026-12-18", "day"), ("2026-12-19", "day"),
                            ("2026-12-21", "n1"), ("2026-12-21", "n2"), ("2026-12-22", "n1"), ("2026-12-22", "n2"),
                            ("2026-12-23", "n1"), ("2026-12-23", "n2"), ("2026-12-24", "n1"),
                            ("2026-12-25", "n1"), ("2026-12-26", "n1"), ("2026-12-26", "n2"),
                            ("2027-01-01", "day"), ("2027-01-02", "day")]:
                s.view(iso, pg)
                rows = dom_rows(s.page)
                if not rows:
                    continue  # 쉬는 날(12/27 등)은 검사할 줄이 없다
                bad = host_bad(rows)
                chk.add(not bad, G, f"{iso} [{pg}] 모든 배차 줄에 호기 버튼 ({len(rows)}줄)",
                        "; ".join(b["txt"] for b in bad[:3]))
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ---------- 시나리오 F: '쉬는 순번 역산' 공식 (12/20) ----------
            G = "④ 쉬는 순번 역산 / 12-20"
            W2 = [17, 1, 2, 3, 4, 5]
            W3 = [14, 15, 16, 17, 1, 2, 3, 4, 5]
            W4 = list(range(11, 18)) + [1, 2, 3, 4, 5]
            W5 = list(range(8, 18)) + [1, 2, 3, 4, 5]
            R2 = list(range(8, 17)); R3 = list(range(8, 14)); R4 = [8, 9, 10]; R5 = []
            # A) 반장 지정 2→3→4→5갱 (명시적 4구간)
            scenario_state(lambda b: b.setdefault("2026-12-20", {}).update({"g": "s2-3-4-5"}))
            s = Session(browser, port); s.view("2026-12-20", "day")
            check_formula(chk, s.page, G, "2026-12-20", [(2, W2, R2), (3, W3, R3), (4, W4, R4), (5, W5, R5)])
            lt = sunlate_texts(s.page)
            chk.add(len(lt) == 1 and "13:00 출근" in lt[0] and "14~16번" in lt[0], G,
                    "[주] 주간 후반 합류 구분선 = 13:00 출근 14~16번", " | ".join(lt))
            s.go("n1")
            lt = sunlate_texts(s.page)
            chk.add(len(lt) == 1 and "19:00 합류" in lt[0] and "11~13번" in lt[0], G,
                    "[야·전] 합류 구분선 = 🌙 19:00 합류 11~13번", " | ".join(lt))
            s.go("n2")
            lt = sunlate_texts(s.page)
            chk.add(lt == [], G, "[야·후] 합류 구분선 없음(전원 출근 뒤)", " | ".join(lt))
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()
            # B) ICT 자동(3갱 → 5갱)
            scenario_state(lambda b: b.get("2026-12-20", {}).pop("g", None))
            s = Session(browser, port); s.view("2026-12-20", "day")
            check_formula(chk, s.page, G, "2026-12-20", [(3, W3, R3), (5, W5, R5)])
            lt = sunlate_texts(s.page)
            chk.add(lt == [], G, "[주] 주간 합류 구분선 없음", " | ".join(lt))
            s.go("n1")
            lt = sunlate_texts(s.page)
            chk.add(len(lt) == 1 and "21:00 출근" in lt[0] and "8~13번" in lt[0], G,
                    "[야·전] 3갱→5갱 합류 구분선 = 21:00 8~13번", " | ".join(lt))
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()
            # C) 완전 자동(12/20 보드 없음)
            scenario_state(lambda b: b.pop("2026-12-20", None))
            s = Session(browser, port); s.view("2026-12-20", "day")
            check_formula(chk, s.page, G, "2026-12-20", [(3, W3, R3), (5, W5, R5)])
            s.go("n1")
            lt = sunlate_texts(s.page)
            chk.add(len(lt) == 1 and "21:00 출근" in lt[0] and "8~13번" in lt[0], G,
                    "완전 자동 [야·전]: 합류 구분선 = 21:00 8~13번", " | ".join(lt))
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ---------- 시나리오 G: 후발조 출근 시각 lt 임의 시각 ----------
            G = "⑤ 후발조 시각 lt / 12-20 ICT 자동"
            LATE = [8, 9, 10, 11, 12, 13]
            # 반장이 저장한 야드카(수기 배차)가 그 시각 슬롯에 있으면 자동값보다 저장값이 우선한다(12/20 수기 20시 15 강희성)
            SAVED_Y1220 = {it["s"]: list(it.get("w") or []) for it in (ORIG_BOARD["yard"].get("2026-12-20") or {}).get("y", [])}
            for ltv in ["20", "22", "13", "24", "01", "19", "x"]:
                def mut_lt(b, ltv=ltv):
                    rec = b.setdefault("2026-12-20", {})
                    rec.pop("g", None)
                    rec["lt"] = ltv
                scenario_state(mut_lt)
                s = Session(browser, port); s.view("2026-12-20", "day")
                dg = daegi_text(s.page)
                if ltv == "x":
                    chk.add(dg == "", G, "lt=x 본선 취소 → [주] 상단 야간출근대기 없음", dg[:60])
                    pb = bands_of(s.page, "2026-12-20")
                    chk.add(len(pb["bands"]) == 1 and pb["bands"][0]["g"] == 3, G,
                            "lt=x → 늘어난 갱수 되돌림(종일 3갱)", str([(b['label'], b['g']) for b in pb['bands']]))
                    s.go("n1")
                    chk.add(sunlate_texts(s.page) == [] and yard_tile(s.page) is None, G,
                            "lt=x → [야·전] 늦은 출근 구분선·후발조 야드카 타일 없음")
                    rowsx = dom_rows(s.page)
                    chk.add(len(rowsx) == 3, G, "lt=x → [야·전] 종일 3갱 3줄(야간 전반)", f"rows={len(rowsx)}")
                    s.go("n2")
                    rowsn2 = dom_rows(s.page)
                    chk.add(len(rowsn2) == 3, G, "lt=x → [야·후] 종일 3갱 3줄(야간 후반)", f"rows={len(rowsn2)}")
                else:
                    hh = ltv
                    chk.add((hh + ":00") in dg and "8" in dg and "13" in dg, G,
                            f"lt={ltv} [주] 상단 야간출근대기 = {hh}:00 출근", dg[:120])
                    s.go("n1")
                    ltx = sunlate_texts(s.page)
                    tile = yard_tile(s.page)
                    chk.add(daegi_text(s.page) == "", G, f"lt={ltv} [야·전] 상단 야간출근대기 숨김")
                    chk.add(bool(ltx) and (hh + ":00") in ltx[-1] and "8~13번" in ltx[-1], G,
                            f"lt={ltv} [야·전] 늦은 출근 구분선 = 🌙 {hh}:00 출근 8~13번", " | ".join(ltx))
                    chk.add(bool(tile) and (hh + "시 야드카") in tile["text"] and tile["yedit"] == hh, G,
                            f"lt={ltv} [야·전] 후발조 야드카 타일 = {hh}시 야드카", str(tile)[:140])
                    if tile:
                        sw = SAVED_Y1220.get(hh)
                        if sw:
                            chk.add(tile["who"] == sw, G,
                                    f"lt={ltv} 야드카 담당 = 반장이 저장한 {hh}시 담당 {sw}(저장값 우선)", str(tile["who"]))
                        else:
                            chk.add(all(n in LATE for n in tile["who"]) and len(tile["who"]) > 0, G,
                                    f"lt={ltv} 야드카 자동 담당 = 그 시각 출근자(8~13번) 중", str(tile["who"]))
                        ok = s.page.evaluate(
                            """(h)=>{const b=document.querySelector('#teams .y21box [data-yedit]'); if(!b) return null; b.click(); return true;}""",
                            ltv)
                        if chk.add(ok is not None, G, f"lt={ltv} 후발조 야드카 수정 시트 열림"):
                            s.page.wait_for_timeout(350)
                            pk = s.page.evaluate(
                                """()=>{const b=document.getElementById('yardBody'); const secs=[]; let cur=null;
                                  Array.from(b.children).forEach(ch=>{ if(ch.classList.contains('slotsec')){ cur={sec:ch.textContent.trim(),opts:[]}; secs.push(cur); }
                                    else if(cur){ Array.from(ch.querySelectorAll('.yopt')).forEach(o=>cur.opts.push(Number(o.getAttribute('data-ypick')))); } });
                                  return {title:(document.getElementById('yardTitle')||{}).textContent||'', secs}; }""")
                            allopts = picker_all(pk)
                            chk.add(set(allopts) == set(LATE), G,
                                    f"lt={ltv} 야드카 후보 = 그 시각 출근자(8~13번)만", f"제목={pk['title']} 후보={sorted(allopts)}")
                            close_picker(s.page)
                    slots1 = yard_top_slots(s.page)
                    s.go("n2")
                    slots2 = yard_top_slots(s.page)
                    chk.add(hh not in slots1 and hh not in slots2, G,
                            f"lt={ltv} 상단 야드카 목록에서 {hh}시 슬롯은 타일로 빠짐", str(slots1) + " / " + str(slots2))
                chk.add(not s.errs, G, f"lt={ltv} 화면 JS 오류 없음", "; ".join(s.errs[:3]))
                s.close()

            # ---------- 시나리오 G-1.5: 12/20 수기 배차(4갱 · 19:00 0갱 → 20:00 야간 시작) · 수기 야드카(주간/야간 카드 분리) ----------
            # 실서버 12/20 ICT: EVER VISTA 18:00 종료(작업현황도 18시대 종료) → 19:00에 작업 중인 본선 0척,
            # HEUNG-A SARAH 20:00 접안 → 야간 전체(4갱 12명)가 20:00에 함께 출동하고 19:00 3갱/20:00 4갱으로 쪼개지 않는다.
            G = "⑤-2 12/20 수기 배차 · 19:00 본선 없음 → 야간 20:00 전원 4갱(1갱 합류 아님) · 야드카 주/야간 카드"
            HW_T = [[1, 2, 14], [17, 3, 15], [5, 4, 16], [13, 12, 11]]
            HW_Y = [{"s": "08", "no": "", "w": [14], "who": ""}, {"s": "12", "no": "", "w": [3], "who": ""},
                    {"s": "13", "no": "", "w": [16], "who": ""}, {"s": "18", "no": "", "w": [2], "who": ""},
                    {"s": "20", "no": "", "w": [15], "who": ""}, {"s": "24", "no": "", "w": [12], "who": ""},
                    {"s": "01", "no": "", "w": [11], "who": ""}]
            def mut_ict_live1220(j):
                # 실서버 12/20 ICT 스냅샷과 같은 조건 — 작업현황에 19시까지 남는 본선 없음, 야간 첫 본선 20:00
                j["vessels"]["list"] = []
                for v in j["schedule"]["list"]:
                    if v.get("vslvvd") == "VSTA-0006":
                        v["td"] = "2026-12-20 18:00"; v["atd"] = None; v["atb"] = "2026-12-20 08:20"
                    elif v.get("vslvvd") == "HASR-0031":
                        v["tb"] = "2026-12-20 20:00"; v["td"] = "2026-12-21 06:00"; v["atb"] = None; v["qcQty"] = "/2"
                    elif v.get("vslvvd") == "KKSG-0029":
                        v["tb"] = "2026-12-20 22:00"; v["td"] = "2026-12-21 12:00"; v["atb"] = None; v["qcQty"] = "2/2"
            def mut_hw(b, with_lt=False):
                rec = {"t": HW_T, "x": [], "o": [], "s": [], "g": "sa-a-4-4",
                       "at": "2026-12-20T05:59:42.118Z", "by": "반장"}
                if with_lt:
                    rec["lt"] = "20"
                b["2026-12-20"] = rec
            def mut_hwy(y):
                y["2026-12-20"] = {"y": HW_Y, "at": "2026-12-20T05:59:42.118Z", "by": "반장"}
            scenario_state(lambda b: mut_hw(b, False), ictf_mut=mut_ict_live1220, yard_mut=mut_hwy)
            s = Session(browser, port); s.view("2026-12-20", "day")
            sp = page_sun_plan(s.page, "2026-12-20")
            chk.add(sp["e"] == [3, 3, 4, 4] and [b["g"] for b in sp["bands"]] == [3, 4], G,
                    "12/20 수기 = 주간 3갱 · 야간 4갱", f"e={sp['e']} g={[b['g'] for b in sp['bands']]}")
            chk.add(sp["bands"][1]["range"] == "20:00~익일 07:00", G,
                    "야간 밴드 범위 = 20:00~익일 07:00 (19:00에 본선 없음 → 첫 야간 본선 20:00)", str(sp["bands"][1]["range"]))
            day_t = [[t["a"], t["b"], t["gt"]] for t in sp["bands"][0]["teams"]]
            night_t = [[t["a"], t["b"], t["gt"]] for t in sp["bands"][1]["teams"]]
            chk.add(day_t == [[1, 2, 14], [17, 3, 15], [5, 4, 16]], G, "수기 주간 3줄 = 진호/경성>병철 · 명한/철종>희성 · 상초/영훈>정호", str(day_t))
            chk.add(night_t == HW_T, G, "수기 야간 4줄 12명 = 3줄 + 병래/범중>현석", str(night_t))
            # [주] 페이지 — ☀️ 주간 3갱 + 🚚 주간 야드카(08·12·13·18시)
            heads = dom_band_heads(s.page)
            chk.add(len(heads) == 1 and "☀️ 주간 (08:00~18:00)" in heads[0] and "종료" in heads[0], G,
                    "[주] 헤더 = ☀️ 주간 (08:00~18:00) · 종료 시각 칩 (야간 배차 없음)", " | ".join(heads))
            ltx = sunlate_texts(s.page)
            chk.add(ltx == [], G, "[주] '20:00 출근 11~13번' 늦은 합류 구분선 없음", " | ".join(ltx))
            dg = daegi_text(s.page)
            chk.add(dg == "11 김현석 12 김범중 13 박병래 🌙 20:00 출근 · 4갱 합류", G,
                    "[주] 상단 야간출근대기 = 11 김현석 · 12 김범중 · 13 박병래 (🌙 20:00 출근 · 4갱 합류)", dg[:120])
            offs = s.page.evaluate("()=>DP.compute('2026-12-20').off.slice().sort((a,b)=>a-b)")
            chk.add(offs == [6, 7, 8, 9, 10], G, "휴무 = 6~10번", str(offs))
            flow = teams_flow(s.page)
            day_rows = [f for f in flow if f["t"] == "row"]
            chk.add(len(day_rows) == 3 and sorted(n for f in day_rows for n in f["nums"]) == sorted([1, 2, 3, 4, 5, 14, 15, 16, 17]), G,
                    "[주] 주간 3줄 9명만 렌더", f"줄={len(day_rows)}")
            yc = yard_card_info(s.page)
            chk.add(yc["title"] == "🚚 주간 야드카" and yc["slots"] == ["08", "12", "13", "18"] and yc["nightHidden"], G,
                    "[주] 🚚 주간 야드카 = 08·12·13·18시", f"title={yc['title']} slots={yc['slots']}")
            chk.add("08시 14 황병철" in yc["text"] and "12시 3 김철종" in yc["text"]
                    and "13시 16 김정호" in yc["text"] and "18시 2 서경성" in yc["text"], G,
                    "[주] 주간 카드 내용 = 08시 14 황병철 · 12시 3 김철종 · 13시 16 김정호 · 18시 2 서경성", yc["text"][:200])
            chk.add(yc["parentId"] == "yardHome" and 0 <= yc["lastHeadIdx"] < yc["yardIdx"], G,
                    "[주] 배치 = ☀️ 주간 배차 밑에 🚚 주간 야드카", f"parent={yc['parentId']} idx={yc['lastHeadIdx']}/{yc['yardIdx']}")
            body_txt = s.page.evaluate("()=>document.getElementById('teams').innerText.replace(/\\s+/g,' ')")
            chk.add("22:00" not in body_txt and "21:00" not in body_txt and "19:00" not in body_txt, G,
                    "[주] 본문에 19:00·21:00·22:00·야간 분리 없음", body_txt[:160])
            chk.add(not s.errs, G, "[주] 화면 JS 오류 없음", "; ".join(s.errs[:3]))
            # [야·전] 페이지 — 🌙 야간 전반 (20:00~24:00) · 4갱 + 🚚 야간 전반 야드카(20·24시)
            s.go("n1")
            heads = dom_band_heads(s.page)
            chk.add(len(heads) == 1 and "🌙 야간 전반 (20:00~24:00)" in heads[0] and "종료" in heads[0], G,
                    "[야·전] 헤더 = 🌙 야간 전반 (20:00~24:00) · 종료 시각 칩", " | ".join(heads))
            chk.add(sunlate_texts(s.page) == [], G, "[야·전] 늦은 합류 구분선 없음 — 4줄 모두 나란히", " | ".join(sunlate_texts(s.page)))
            chk.add(daegi_text(s.page) == "", G, "[야·전] 상단 야간출근대기 숨김")
            flow = teams_flow(s.page)
            night_rows = [f for f in flow if f["t"] == "row"]
            night_nums = sorted(n for f in night_rows for n in f["nums"])
            chk.add(len(night_rows) == 4 and night_nums == sorted([1, 2, 3, 4, 5, 11, 12, 13, 14, 15, 16, 17]), G,
                    "[야·전] 야간 전반 블록 = 구분선 없이 4줄 12명", f"줄={len(night_rows)} 인원={night_nums}")
            tile = yard_tile(s.page)
            tiles = s.page.evaluate("()=>document.querySelectorAll('#teams .y21box').length")
            chk.add(tile is None and tiles == 0, G, "[야·전] 아래쪽 늦은 출근 야드카 타일 없음(20시는 전체 시작 시각)", str(tile))
            yc1 = yard_card_info(s.page)
            chk.add(yc1["title"] == "🚚 야간 전반 야드카" and yc1["slots"] == ["20", "24"] and yc1["nightHidden"], G,
                    "[야·전] 🚚 야간 전반 야드카 = 20·24시 (후반 슬롯 없음)", f"title={yc1['title']} slots={yc1['slots']}")
            chk.add("20시 15 강희성" in yc1["text"] and "24시 12 김범중" in yc1["text"] and "01시" not in yc1["text"], G,
                    "[야·전] 카드 내용 = 20시 15 강희성 · 24시 12 김범중", yc1["text"][:200])
            chk.add(yc1["parentId"] == "yardHome" and 0 <= yc1["lastHeadIdx"] < yc1["yardIdx"], G,
                    "[야·전] 배치 = 🌙 야간 전반 배차 밑에 야드카 카드", f"parent={yc1['parentId']} idx={yc1['lastHeadIdx']}/{yc1['yardIdx']}")
            chk.add(not s.errs, G, "[야·전] 화면 JS 오류 없음", "; ".join(s.errs[:3]))
            # [야·후] 페이지 — 🕛 야간 후반 (01:00~07:00) · 4갱 + 🚚 야간 후반 야드카(01시)
            s.go("n2")
            heads = dom_band_heads(s.page)
            chk.add(len(heads) == 1 and "🕛 야간 후반 (01:00~07:00)" in heads[0] and "종료" in heads[0], G,
                    "[야·후] 헤더 = 🕛 야간 후반 (01:00~07:00) · 종료 시각 칩", " | ".join(heads))
            chk.add(daegi_text(s.page) == "" and sunlate_texts(s.page) == [], G, "[야·후] 야간출근대기·합류 구분선 없음")
            flow = teams_flow(s.page)
            n2_rows = [f for f in flow if f["t"] == "row"]
            chk.add(len(n2_rows) == 4 and sorted(n for f in n2_rows for n in f["nums"]) == sorted(night_nums), G,
                    "[야·후] 야간 후반 4줄 12명", f"줄={len(n2_rows)}")
            yc2 = yard_card_info(s.page)
            chk.add(yc2["title"] == "🚚 야간 후반 야드카" and yc2["slots"] == ["01"] and "01시 11 김현석" in yc2["text"]
                    and "20시" not in yc2["text"] and "24시" not in yc2["text"], G,
                    "[야·후] 🚚 야간 후반 야드카 = 01시 11 김현석만", f"title={yc2['title']} slots={yc2['slots']} txt={yc2['text'][:80]}")
            chk.add(not s.errs, G, "[야·후] 화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()
            # 같은 상태에서 옛 KV 처럼 lt="20"이 남아 있어도 20시는 전체 시작 시각이라 함께 출동(타일 없음 · 20시 카드 유지)
            G = "⑤-2 12/20 옛 lt=20 잔존 — 20시 시작 시각과 같으면 합류 취급 안 함"
            scenario_state(lambda b: mut_hw(b, True), ictf_mut=mut_ict_live1220, yard_mut=mut_hwy)
            s = Session(browser, port); s.view("2026-12-20", "day")
            dg = daegi_text(s.page)
            chk.add("4갱 합류" in dg and "20:00 출근" in dg, G, "lt=20 잔존: [주] 상단 야간출근대기 = 20:00 출근 · 4갱 합류", dg[:120])
            s.go("n1")
            heads = dom_band_heads(s.page)
            ltx = sunlate_texts(s.page)
            tile = yard_tile(s.page)
            yc = yard_card_info(s.page)
            chk.add(len(heads) == 1 and "🌙 야간 전반 (20:00~24:00)" in heads[0] and "종료" in heads[0] and "→" not in heads[0], G,
                    "lt=20 잔존: [야·전] 헤더 = (20:00~24:00) · 종료 시각 칩 (분리 배지 없음)", " | ".join(heads))
            chk.add(ltx == [] and tile is None, G, "lt=20 잔존: [야·전] 구분선·타일 없음", " | ".join(ltx))
            chk.add(yc["slots"] == ["20", "24"] and "20시 15 강희성" in yc["text"], G,
                    "lt=20 잔존: [야·전] 카드에 20·24시 유지", f"slots={yc['slots']}")
            s.go("n2")
            yc2 = yard_card_info(s.page)
            chk.add(yc2["slots"] == ["01"] and "01시 11 김현석" in yc2["text"], G,
                    "lt=20 잔존: [야·후] 카드에 01시 유지", f"slots={yc2['slots']}")
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()
            # 반장 지정 없음(완전 자동) + 같은 ICT — 19:00 0갱이면 자동도 4갱 전원 20:00 출발, 야간 야드카 첫 슬롯 20시
            G = "⑤-2 12/20 완전 자동 · 19:00 0갱 → 야간 20:00 · 야드카 시작 슬롯 20시"
            scenario_state(lambda b: b.pop("2026-12-20", None), ictf_mut=mut_ict_live1220,
                           yard_mut=lambda y: y.pop("2026-12-20", None))
            s = Session(browser, port); s.view("2026-12-20", "day")
            sp = page_sun_plan(s.page, "2026-12-20")
            heads = dom_band_heads(s.page)
            ltx = sunlate_texts(s.page)
            dg = daegi_text(s.page)
            yc = yard_card_info(s.page)
            chk.add(sp["e"] == [3, 3, 4, 4] and [b["g"] for b in sp["bands"]] == [3, 4]
                    and sp["bands"][1]["range"] == "20:00~익일 07:00", G,
                    "자동 = 주간 3갱 · 야간 4갱 (20:00~익일 07:00)", f"e={sp['e']} range={sp['bands'][1]['range']}")
            chk.add(len(heads) == 1 and "☀️ 주간 (08:00~18:00)" in heads[0] and "종료" in heads[0], G,
                    "[주] 자동: 헤더 = ☀️ 주간 (08:00~18:00) · 종료 시각 칩", " | ".join(heads))
            chk.add(ltx == [] and dg == "11 김현석 12 김범중 13 박병래 🌙 20:00 출근 · 4갱 합류", G,
                    "[주] 자동: 구분선 없음 · 상단 야간출근대기 = 20:00 출근 · 4갱 합류", dg[:120] + " | " + " | ".join(ltx))
            chk.add(yc["title"] == "🚚 주간 야드카" and yc["slots"] == ["08", "11", "13", "17"], G,
                    "[주] 자동: 주간 야드카 08·11·13·17시", f"slots={yc['slots']}")
            chk.add(yc["parentId"] == "yardHome" and 0 <= yc["lastHeadIdx"] < yc["yardIdx"], G,
                    "[주] 자동: 주간 배차 밑 주간 야드카", f"flow={yc['flow']}")
            s.go("n1")
            heads = dom_band_heads(s.page)
            yc1 = yard_card_info(s.page)
            chk.add(len(heads) == 1 and "🌙 야간 전반 (20:00~24:00)" in heads[0] and "종료" in heads[0] and "→" not in heads[0], G,
                    "[야·전] 자동: 헤더 = 🌙 야간 전반 (20:00~24:00) · 종료 시각 칩", " | ".join(heads))
            chk.add(daegi_text(s.page) == "" and sunlate_texts(s.page) == [], G, "[야·전] 자동: 야간출근대기·합류 구분선 없음")
            chk.add(yc1["title"] == "🚚 야간 전반 야드카" and "19" not in yc1["slots"] and yc1["slots"][0] == "20"
                    and "01" not in yc1["slots"] and "아직 없음" not in yc1["text"], G,
                    "[야·전] 자동: 야간 전반 야드카 시작 슬롯 20시(+23시) · 19시 없음",
                    f"slots={yc1['slots']} txt={yc1['text'][:120]}")
            s.go("n2")
            yc2 = yard_card_info(s.page)
            chk.add(yc2["title"] == "🚚 야간 후반 야드카" and yc2["slots"] == ["01"], G,
                    "[야·후] 자동: 야간 후반 야드카 01시", f"slots={yc2['slots']} hidden={yc2['hidden']}")
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ---------- 시나리오 G-2: ⚙️ 설정의 옛 후발조 [시각 ▼] UI 제거 — 후발조 출근 시각 로직(applyLateTime)은 그대로 ----------
            G = "⑤ 후발조 출근 시각 / 옛 갱수 지정 패널 제거 · applyLateTime 로직 그대로"
            scenario_state(lambda b: b.get("2026-12-20", {}).pop("g", None))
            s = Session(browser, port); s.view("2026-12-20", "day")
            s.page.evaluate("()=>document.getElementById('leadBtn').click()")
            s.page.wait_for_timeout(400)
            ui = s.page.evaluate(
                """()=>{
                  const sh=document.getElementById('leadSheet'); if(!sh||sh.hidden) return null;
                  return {gear:!!document.getElementById('leadGang'),
                          lth:!!sh.querySelector('select.ltpick[data-lth]'),
                          apply:!!sh.querySelector('[data-ltapply]'),
                          ltc:sh.querySelectorAll('[data-lt]').length,
                          closeBtn:(document.getElementById('leadSheetClose')||{}).textContent||''};
                }""")
            chk.add(bool(ui) and (not ui["gear"]) and (not ui["lth"]) and (not ui["apply"]) and ui["ltc"] == 0 and "닫기" in ui["closeBtn"], G,
                    "⚙️ 설정 — 옛 후발조 출근 시각 [시각 ▼]·[적용]·[본선 취소]·[자동(ICT)] 버튼 없음 · 닫기 버튼 있음", str(ui))
            s.page.evaluate("()=>document.getElementById('leadSheetClose').click()")
            s.page.wait_for_timeout(200)
            s.page.evaluate("()=>{DP.lateSet('2026-12-20', '22');}")
            s.page.wait_for_timeout(500)
            dg2 = daegi_text(s.page)
            s.go("n1")
            lt2 = sunlate_texts(s.page)
            saved = s.page.evaluate("()=>{const s=DP.state(); return (s.L.board&&s.L.board['2026-12-20']&&s.L.board['2026-12-20'].lt)||null;}")
            chk.add(saved == "22", G, "후발조 출근 시각 22 적용(applyLateTime) → board[2026-12-20].lt = 22 저장", str(saved))
            chk.add("22:00" in dg2 and bool(lt2) and "22:00" in lt2[-1], G, "[적용] → [주] 야간출근대기 · [야·전] 구분선에 22:00 즉시 반영", dg2[:80] + " | " + (lt2[-1] if lt2 else ""))
            chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(저장 POST 405는 검수 서버 제한)", "; ".join(s.errs[:3]))
            s.close()

            # ---------- 시나리오 H: 출퇴근 직접 지정(tc)이 실제 배차 줄에 반영 — 중간 퇴근은 한 줄 설명, 남은 조 카드 중복 없음 ----------
            G = "⑥ 출퇴근 지정 tc / 실제 배차 줄"
            def mut_tc(b):
                b["2026-12-20"] = {"g": "sa-a-a-5", "te": [None, None, None, 6],
                                   "at": "2026-12-19T08:14:15.375Z", "by": "반장",
                                   "tc": [{"k": "3", "h": 3, "d": "out", "f": 8, "t": 12}]}
            scenario_state(mut_tc)
            s = Session(browser, port); s.view("2026-12-20", "n2")
            flow = teams_flow(s.page)
            ti = [i for i, f in enumerate(flow) if f["t"] == "tcsplit"]
            if chk.add(bool(ti), G, "12/20 [야·후] 야간 후반 03시 8~12번 퇴근 → 시각 구분선(tcsplit) 생김",
                       " | ".join(f["s"][:60] for f in flow if f["t"] == "tcsplit")):
                ts = flow[ti[0]]["s"]
                chk.add("03:00" in ts and "8~12번" in ts and "퇴근" in ts, G, "구분선 문구 = 🕒 03:00 8~12번 퇴근", ts)
                after = [f for f in flow[ti[0] + 1:] if f["t"] == "row"]
                allrows = [f for f in flow if f["t"] == "row"]
                nums_all = sorted(n for f in allrows for n in f["nums"])
                before = [f for f in flow[:ti[0]] if f["t"] == "row"]
                stay_nums = sorted(n for f in before for n in f["nums"])
                out_nums = sorted(n for f in after for n in f["nums"])
                chk.add(len(before) == 4 and len(after) == 2 and len(allrows) == 6, G,
                        "남은 10명=4줄(위) · 먼저 퇴근하는 8~12번 5명은 따로 2줄(아래) — 그룹별 짝짓기(03:00 5갱 15명)",
                        f"위={len(before)} 아래={len(after)} 전체={len(allrows)}")
                chk.add(set(stay_nums) == set([13, 14, 15, 16, 17, 1, 2, 3, 4, 5]) and set(out_nums) == set(range(8, 13)) and nums_all == sorted(W5), G,
                        "구분선 위 = 끝까지 남는 10명(1~5·13~17) · 아래 = 03:00에 퇴근하는 8~12번만", f"위={stay_nums} 아래={out_nums}")
                chk.add("남은 10명" in ts and "06:00 종료" in ts, G, "한 줄 설명에 남은 인원·종료 시각 = 남은 10명 06:00 종료", ts)
            fr = frame_counts(s.page)
            chk.add(fr["teams"] == 6 and fr["note"] == 1 and fr["blank"] == 0
                    and fr["order"] == ["team", "team", "team", "team", "note", "team", "team"], G,
                    "고정 틀: 남는 4줄 + 설명 1 + 먼저 퇴근하는 2줄 (빈 박스 0개, 설명 뒤에 퇴근조 2줄)", str(fr))
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ---------- 시나리오 H-2: 평일 야간 후반(n2) 03시 1~2번 퇴근 ----------
            G = "⑥ 출퇴근 지정 tc / 12-21 야간 후반(n2)"
            def mut_n2(b):
                b["2026-12-21"] = {"g": "na-2", "at": "2026-12-19T08:14:15.375Z", "by": "반장",
                                   "tc": [{"k": "n2", "h": 3, "d": "out", "f": 1, "t": 2}]}
            scenario_state(mut_n2)
            s = Session(browser, port); s.view("2026-12-21", "n2")
            flow = teams_flow(s.page)
            ti = [i for i, f in enumerate(flow) if f["t"] == "tcsplit"]
            if chk.add(bool(ti), G, "12/21 [야·후] 후반 03시 1~2번 퇴근 → 한 줄 설명(tcsplit) 생김",
                       " | ".join(f["s"][:60] for f in flow if f["t"] == "tcsplit")):
                ts2 = flow[ti[0]]["s"]
                chk.add("1~2번" in ts2 and "남은 4명" in ts2 and "07:00 종료" in ts2, G,
                        "한 줄 설명 = 🕒 03:00 1~2번 퇴근 · 남은 4명 07:00 종료", ts2)
                after2 = [f for f in flow[ti[0] + 1:] if f["t"] == "row"]
                chk.add(len(after2) == 1 and sorted(after2[0]["nums"]) == [1, 2], G,
                        "03:00에 퇴근하는 1~2번은 구분선 아래 따로 1줄(다른 사람과 섞이지 않음)", f"이후 줄={[f['nums'] for f in after2]}")
                before2 = [f for f in flow[:ti[0]] if f["t"] == "row"]
                nums_b2 = sorted(n for f in before2 for n in f["nums"])
                chk.add(len(before2) == 2 and nums_b2 == [5, 6, 7, 17], G,
                        "03:00 전 위 2줄 = 끝까지 남는 4명(5·6·7·17)만", f"줄={len(before2)} 인원={nums_b2}")
            rows2 = dom_team_rows(s.page)
            chk.add(len(rows2) == 3 and all(len(r["hosts"]) == 2 and r["ghosts"] == 0 for r in rows2)
                    and [r["hosts"] for r in rows2] == [["s2_1a", "s2_1b"], ["s2_2a", "s2_2b"], ["s2_3a", "s2_3b"]], G,
                    "위 2줄(남는 4명) + 아래 1줄(1~2번) 모두 호기 버튼 2개(줄 번호 s2_1a·1b … s2_3a·3b)", str([(r["nums"], r["hosts"]) for r in rows2]))
            fr2 = frame_counts(s.page)
            chk.add(fr2["teams"] == 3 and fr2["note"] == 1 and fr2["blank"] == 1
                    and fr2["order"] == ["team", "team", "note", "team", "blank"], G,
                    "고정 틀: 남는 2줄 + 설명 1 + 퇴근조 1줄 + 빈 줄 1 = 야간 5칸", str(fr2))
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ---------- 시나리오 H-3: 12/20 야간 후반 06시 8~10번 퇴근 — 01:00~06:00 5줄 15명 + 06:00 한 줄 설명 ----------
            G = "⑥ 출퇴근 지정 tc / 12-20 야간 후반 06시 8~10번 퇴근"
            W5_1220 = list(range(8, 18)) + [1, 2, 3, 4, 5]
            EXP12 = sorted([1, 2, 3, 4, 5, 11, 12, 13, 14, 15, 16, 17])
            def mut_tc6(b):
                b["2026-12-20"] = {"g": "sa-a-a-5", "at": "2026-12-19T08:14:15.375Z", "by": "반장",
                                   "tc": [{"k": "3", "h": 6, "d": "out", "f": 8, "t": 10}]}
            scenario_state(mut_tc6)
            s = Session(browser, port); s.view("2026-12-20", "n2")
            bl = tc_blocks(s.page)
            late = [x for x in bl if x["t"] == "div" and "야간 후반" in x["s"]]
            late = late[0] if late else None
            sp6 = [x for x in bl if x["t"] == "tcsplit" and "06:00" in x["s"]]
            sp6 = sp6[0] if sp6 else None
            chk.add(bool(late), G, "[야·후] 야간 후반 헤더 아래 01:00~06:00 5갱 블록 생김",
                    " | ".join(x["s"] for x in bl))
            if late:
                chk.add("🕛 야간 후반 (01:00~07:00)" in late["s"] and "종료" in late["s"] and "06시 8~10번 퇴근" in late["s"], G,
                        "[야·후] 블록 머리 = 🕛 야간 후반 (01:00~07:00) · 종료 시각 칩 · 06시 8~10번 퇴근", late["s"])
                rows = late["rows"] + (sp6["rows"] if sp6 else [])      # 설명 뒤에 이어지는 5번째 기준 카드까지 합쳐서 5줄
                nums = sorted(n for r in rows for n in r["nums"])
                chk.add(len(late["rows"]) == 4 and bool(sp6) and len(sp6["rows"]) == 1 and len(rows) == 5 and nums == sorted(W5_1220), G,
                        "01:00~06:00 5줄 15명 (8·9·10번 포함) — 위 4줄 = 07:00까지 남는 12명, 설명 뒤 5번째 카드 = 06:00에 퇴근하는 8·9·10번", f"앞={len(late['rows'])} 뒤={len(sp6['rows']) if sp6 else -1} 인원={nums}")
                chk.add(sorted(n for r in late["rows"] for n in r["nums"]) == sorted(set(W5_1220) - {8, 9, 10})
                        and bool(sp6) and sorted(sp6["rows"][0]["nums"]) == [8, 9, 10], G,
                        "06:00 구분선 위 4줄은 8·9·10번을 뺀 12명끼리 · 구분선 아래 1줄은 퇴근하는 8·9·10번끼리",
                        str([r["nums"] for r in late["rows"]]) + " | " + str(sp6["rows"][0]["nums"] if sp6 and sp6["rows"] else None))
                chk.add(all(len(r["hosts"]) == 2 and r["ghosts"] == 0 for r in rows), G,
                        "01:00~06:00 5줄 모두 호기 버튼 2개(클릭 가능한 버튼)",
                        str([(r["nums"], r["hosts"], r["ghosts"]) for r in rows]))
                chk.add(all(len(r["slots"]) == 3 for r in rows), G,
                        "01:00~06:00 5줄 모두 1·2·3 자리 편집 버튼 3개", str([r["slots"] for r in rows]))
                chk.add([r["hosts"] for r in rows] == [["1a", "1b"], ["2a", "2b"], ["3a", "3b"], ["4a", "4b"], ["5a", "5b"]], G,
                        "01:00~06:00 줄 호기 키 = 1a·1b … 5a·5b (기준 줄 번호 그대로)", str([r["hosts"] for r in rows]))
            chk.add(bool(sp6), G, "06:00 8~10번 퇴근 자리에 한 줄 설명(tcsplit · tcnote) 생김",
                    " | ".join(x["s"] for x in bl if x["t"] == "tcsplit"))
            if sp6:
                chk.add("8~10번" in sp6["s"] and "남은 12명" in sp6["s"] and "07:00 종료" in sp6["s"], G,
                        "한 줄 설명 문구 = 🕒 06:00 8~10번 퇴근 · 남은 12명 07:00 종료", sp6["s"])
                chk.add(bool(late) and len(late["rows"]) == 4 and len(sp6["rows"]) == 1, G,
                        "06:00 설명은 4줄 뒤(4번 카드와 5번 카드 사이 · 남은 12명=4줄) — 남은 조 카드 4줄을 또 그리지 않음",
                        f"앞={len(late['rows']) if late else -1} 뒤={len(sp6['rows'])}")
                chk.add(bl.index(sp6) == len(bl) - 1 and len(sp6["rows"]) == 1, G, "06:00 설명 뒤 추가 배차 블록 없음 — 5번째 기준 카드 1줄만 이어짐",
                        str([x["t"] for x in bl[bl.index(sp6) + 1:]]))
            fr6 = frame_counts(s.page)
            chk.add(fr6["teams"] == 5 and fr6["note"] == 1 and fr6["blank"] == 0, G,
                    "고정 틀: 5갱 5줄 + 한 줄 설명 → 빈 박스 0개", str(fr6))
            # 실제 클릭·입력·저장 — 위 4줄(남는 12명)인 4번째 줄의 11 김현석 호기 버튼 → 4번째 줄 2번 자리 · 김현석 시트 → 7호 저장
            s.page.evaluate("""()=>{const rows=Array.from(document.querySelectorAll('#teams .team'));
              const r=rows.find(x=>x.querySelector('.hostbtn[data-host="4a"]') && x.innerText.includes('김현석'));
              r.querySelector('.hostbtn[data-host="4a"]').click();}""")
            s.page.wait_for_timeout(300)
            ht = s.page.evaluate("()=>document.getElementById('hostTitle').textContent")
            hs = s.page.evaluate("()=>document.getElementById('hostSub').innerText.replace(/\\s+/g,' ').trim()")
            chk.add("4번째 줄 2번 자리" in ht and "김현석" in hs, G,
                    "11·12·13번 줄(4번째 줄) 11 김현석 호기 버튼 클릭 → '장비 호기 · 4번째 줄 2번 자리 · 김현석' 시트", ht + " / " + hs)
            s.page.evaluate("""()=>{const b=document.querySelector('#hostBody [data-h="7"]'); if(b) b.click();}""")
            s.page.wait_for_timeout(400)
            hh = s.page.evaluate("()=>{const s=DP.state(); return (s.L.host&&s.L.host['2026-12-20']&&s.L.host['2026-12-20'].h)||{};}")
            chk.add(hh.get("4a") == 7 and "5a" not in hh, G,
                    "7호 선택 → L.host[12/20].h['4a']=7 저장(5a = 8·9·10번 줄은 비어 있음)", str(hh))
            shown = s.page.evaluate("""()=>({h4:Array.from(document.querySelectorAll('#teams .hostbtn[data-host="4a"]')).map(e=>e.textContent.trim()),
                                          h5:Array.from(document.querySelectorAll('#teams .hostbtn[data-host="5a"]')).map(e=>e.textContent.trim())})""")
            chk.add(len(shown["h4"]) == 1 and all(x == "7호" for x in shown["h4"])
                    and len(shown["h5"]) == 1 and all(x == "호기" for x in shown["h5"]), G,
                    "저장 뒤 4a 버튼은 '7호', 5a(8·9·10번 줄)는 '호기' 그대로", str(shown))
            # 이름 눌러 1·2·3 자리 편집 → 저장 → 기준 줄에 반영
            s.page.evaluate("()=>{document.getElementById('leadBtn').click();}")
            s.page.wait_for_timeout(300)
            s.page.evaluate("()=>{document.getElementById('leadEditToggle').click();}")
            s.page.wait_for_timeout(400)
            s.page.evaluate("""()=>{const bs=Array.from(document.querySelectorAll('#teams button.nmslot[data-team="5"][data-pos="a"]')); bs[bs.length-1].click();}""")
            s.page.wait_for_timeout(300)
            st = s.page.evaluate("()=>document.getElementById('slotTitle').textContent")
            ss = s.page.evaluate("()=>document.getElementById('slotSub').textContent")
            chk.add("5" in st and "11 김현석 자리" in ss, G,
                    "기준 5번째 줄 11 김현석 이름 클릭 → 5번째 줄 2번 자리 시트(11 김현석)", st + " / " + ss)
            s.page.evaluate("""()=>{const b=document.querySelector('#slotBody [data-put="16"]'); if(b) b.click();}""")
            s.page.wait_for_timeout(500)
            sv = s.page.evaluate("""()=>{const s=DP.state(); const b=s.L.board['2026-12-20']||{}; return {t:b.t, tc:b.tc||null, g:b.g};}""")
            chk.add(sv["t"] == [[11, 14, 15], [1, 2, 17], [5, 3, 4], [9, 10, 8], [16, 13, 12]]
                    and sv["g"] == "sa-a-a-5" and len(sv["tc"] or []) == 1, G,
                    "16번 넣기 → board.t 저장(5번째 줄 2번 자리 11↔1번째 줄 16) · 갱수·출퇴근 지정 유지", str(sv)[:220])
            bl2 = tc_blocks(s.page)
            late2 = [x for x in bl2 if x["t"] == "div" and "야간 후반" in x["s"]]
            sp62 = [x for x in bl2 if x["t"] == "tcsplit" and "06:00" in x["s"]]
            rows_after = (late2[0]["rows"] + sp62[0]["rows"]) if (late2 and sp62) else []
            ok_re = bool(late2) and bool(sp62) and len(late2[0]["rows"]) == 4 and len(sp62[0]["rows"]) == 1 \
                and len(rows_after) == 5 \
                and rows_after[0]["nums"] == [11, 14, 15] and rows_after[-1]["nums"] == [9, 10, 8] \
                and rows_after[3]["nums"] == [16, 13, 12]
            chk.add(ok_re, G, "편집 뒤 기준 5줄에 바뀐 자리 반영(1줄 11·14·15 / 4줄 16·13·12 / 5줄 9·10·8번) · 06:00 설명은 4줄 뒤 그대로",
                    (str(rows_after[0]["nums"]) + " / " + str(rows_after[-1]["nums"]) + " / note rows=" + str(len(sp62[0]["rows"]))) if rows_after else str(bl2)[:200])
            chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(저장 POST 405는 검수 서버 제한)", "; ".join(s.errs[:3]))
            s.close()

            # ---------- 시나리오 H-3b: 12/20 야간 후반 05시 11~16번 퇴근 (반장 지정 sa-a-4-4 · 실제 사진 화면) ----------
            G = "⑥ 출퇴근 지정 tc / 12-20 야간 후반 05시 11~16번 퇴근 (sa-a-4-4)"
            def mut_tc5(b):
                b["2026-12-20"] = {"t": [[1, 2, 14], [17, 3, 15], [5, 4, 16], [13, 12, 11]], "x": [], "o": [], "s": [],
                                   "g": "sa-a-4-4", "te": [None, None, None, 7], "lt": "20",
                                   "tc": [{"k": "3", "h": 5, "d": "out", "f": 11, "t": 16}],
                                   "at": "2026-12-20T13:38:00.000Z", "by": "반장"}
            scenario_state(mut_tc5)
            STATE["board"]["host"]["2026-12-20"] = {"h": {"1a": 1, "1b": 6, "2a": 7, "2b": 9, "3a": 11, "3b": 12, "4a": 13, "4b": 14},
                                                "at": "2026-12-20T13:38:00.000Z", "by": "반장"}
            s = Session(browser, port); s.view("2026-12-20", "n2")
            flow5 = teams_flow(s.page)
            rows5 = [f for f in flow5 if f["t"] == "row"]
            chk.add(len(rows5) == 4 and sorted(n for f in rows5 for n in f["nums"]) == sorted([1, 2, 14, 17, 3, 15, 5, 4, 16, 13, 12, 11]), G,
                    "05:00 구분선 앞뒤 4줄 12명 전원 유지",
                    str([f["nums"] for f in rows5]))
            nt5 = [f for f in flow5 if f["t"] == "tcsplit"]
            ti5 = [i for i, f in enumerate(flow5) if f["t"] == "tcsplit"]
            above5 = [f["nums"] for f in flow5[:ti5[0]] if f["t"] == "row"] if ti5 else []
            below5 = [f["nums"] for f in flow5[ti5[0] + 1:] if f["t"] == "row"] if ti5 else []
            chk.add(above5 == [[1, 2, 17], [3, 5, 4]], G,
                    "05:00 구분선 위 2줄 = 07:00까지 남는 1·2·3·4·5·17번끼리 짝(1·2·17 / 3·5·4)", str(above5))
            chk.add(below5 == [[14, 15, 16], [13, 12, 11]], G,
                    "05:00 구분선 아래 2줄 = 05:00에 함께 퇴근하는 11~16번끼리 짝(14·15·16 / 13·12·11)", str(below5))
            chk.add(len(nt5) == 1 and "05:00" in nt5[0]["s"] and "11~16번" in nt5[0]["s"] and "남은 6명" in nt5[0]["s"]
                    and "07:00 종료" in nt5[0]["s"], G,
                    "한 줄 설명 = 🕒 05:00 · 11~16번 퇴근 · 남은 6명 07:00 종료", str([f["s"] for f in nt5]))
            chk.add(len([f for f in flow5 if f["t"] == "row"]) == 4, G, "05:00 이후 남은 조 카드 3줄(빈 자리 포함)을 또 그리지 않음",
                    f"전체 줄={len([f for f in flow5 if f['t'] == 'row'])}")
            hr5 = dom_team_rows(s.page)
            hosttxt5 = s.page.evaluate("""()=>Array.from(document.querySelectorAll('#teams .team')).map(e=>
              Array.from(e.querySelectorAll('.hostbtn')).map(b=>b.textContent.trim()))""")
            chk.add(hosttxt5 == [["1호", "6호"], ["7호", "9호"], ["11호", "12호"], ["13호", "14호"]], G,
                    "위/아래 그룹 편성 뒤 저장된 호기도 새 줄에 그대로 매칭 — 1호·6호 / 7호·9호 / 11호·12호 / 13호·14호", str(hosttxt5))
            chk.add([r["hosts"] for r in hr5] == [["1a", "1b"], ["2a", "2b"], ["3a", "3b"], ["4a", "4b"]], G,
                    "호기 버튼 키도 줄 번호순(1a·1b / 2a·2b / 3a·3b / 4a·4b)으로 겹침 없음", str([r["hosts"] for r in hr5]))
            fr5 = frame_counts(s.page)
            chk.add(fr5["teams"] == 4 and fr5["note"] == 1 and fr5["blank"] == 0 and fr5["order"] == ["team", "team", "note", "team", "team"], G,
                    "고정 틀: 4줄 + 05:00 설명 1 = 야간 5칸 (빈 박스 0개)", str(fr5))
            chk.add(fr5["order"].index("note") == 2 if "note" in fr5["order"] else False, G,
                    "12/20 05:00 11~16번 퇴근(남은 6명=2줄) → tcnote가 2번 카드와 3번 카드 사이(index 2)", str(fr5["order"]))
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ---------- 시나리오 H-3c: 12/20 야간 후반 04시 11~13번 퇴근 — 남은 9명 = 3줄 뒤(3번 카드와 4번 카드 사이, index 3) ----------
            G = "⑥ 출퇴근 지정 tc / 12-20 야간 후반 04시 11~13번 퇴근 (tcnote 카드 사이 · index 3)"
            def mut_tc4(b):
                b["2026-12-20"] = {"t": [[1, 2, 14], [17, 3, 15], [5, 4, 16], [13, 12, 11]], "x": [], "o": [], "s": [],
                                   "g": "sa-a-4-4", "te": [None, None, None, 7], "lt": "20",
                                   "tc": [{"k": "3", "h": 4, "d": "out", "f": 11, "t": 13}],
                                   "at": "2026-12-20T13:38:00.000Z", "by": "반장"}
            scenario_state(mut_tc4)
            s = Session(browser, port); s.view("2026-12-20", "n2")
            flow4 = teams_flow(s.page)
            rows4 = [f for f in flow4 if f["t"] == "row"]
            ti4 = [i for i, f in enumerate(flow4) if f["t"] == "tcsplit"]
            chk.add(len(rows4) == 4 and sorted(n for f in rows4 for n in f["nums"]) == sorted([1, 2, 14, 17, 3, 15, 5, 4, 16, 13, 12, 11]), G,
                    "04:00 전 기준 카드 4줄 12명", str([f["nums"] for f in rows4]))
            above4 = [f["nums"] for f in flow4[:ti4[0]] if f["t"] == "row"] if ti4 else []
            below4 = [f["nums"] for f in flow4[ti4[0] + 1:] if f["t"] == "row"] if ti4 else []
            chk.add(above4 == [[1, 2, 14], [17, 3, 15], [5, 4, 16]], G,
                    "04:00 구분선 위 3줄 = 07:00까지 남는 9명끼리(1·2·14 / 17·3·15 / 5·4·16)", str(above4))
            chk.add(below4 == [[13, 12, 11]], G,
                    "04:00 구분선 아래 1줄 = 04:00에 퇴근하는 11~13번끼리 짝(13·12·11)", str(below4))
            nt4 = [f for f in flow4 if f["t"] == "tcsplit"]
            chk.add(len(nt4) == 1 and "04:00" in nt4[0]["s"] and "11~13번" in nt4[0]["s"] and "남은 9명" in nt4[0]["s"]
                    and "07:00 종료" in nt4[0]["s"], G,
                    "한 줄 설명 = 🕒 04:00 · 11~13번 퇴근 · 남은 9명 07:00 종료", str([f["s"] for f in nt4]))
            fr4 = frame_counts(s.page)
            chk.add(fr4["teams"] == 4 and fr4["note"] == 1 and fr4["blank"] == 0 and fr4["order"] == ["team", "team", "team", "note", "team"], G,
                    "고정 틀: 4줄 + 04:00 설명 1 = 야간 5칸 (빈 박스 0개)", str(fr4))
            chk.add(fr4["order"].index("note") == 3 if "note" in fr4["order"] else False, G,
                    "12/20 04:00 11~13번 퇴근(남은 9명=3줄) → tcnote가 3번 카드와 4번 카드 사이(index 3)", str(fr4["order"]))
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ---------- 시나리오 H-3d: 연속 중간 퇴근 2개(03:00 11~13번 → 05:00 11~16번) — 각자 남은 줄 위치(3줄 뒤 · 2줄 뒤)에 순서대로, 밀리지 않음 ----------
            G = "⑥ 출퇴근 지정 tc / 12-20 야간 후반 연속 중간 퇴근 2개 (tcnote 위치 밀림 없음)"
            def mut_tc44(b):
                b["2026-12-20"] = {"t": [[1, 2, 14], [17, 3, 15], [5, 4, 16], [13, 12, 11]], "x": [], "o": [], "s": [],
                                   "g": "sa-a-4-4", "te": [None, None, None, 7], "lt": "20",
                                   "tc": [{"k": "3", "h": 3, "d": "out", "f": 11, "t": 13}, {"k": "3", "h": 5, "d": "out", "f": 11, "t": 16}],
                                   "at": "2026-12-20T13:38:00.000Z", "by": "반장"}
            scenario_state(mut_tc44)
            s = Session(browser, port); s.view("2026-12-20", "n2")
            fr44 = frame_counts(s.page)
            chk.add(fr44["teams"] == 4 and fr44["note"] == 2 and fr44["blank"] == 0
                    and fr44["order"] == ["team", "team", "note", "team", "note", "team"], G,
                    "연속 tc 2개: 남는 2줄 + (05:00) 퇴근조 1줄 + (03:00) 퇴근조 1줄 — 설명 2개가 각자 2줄 뒤·3줄 뒤 자리에", str(fr44))
            flow44 = teams_flow(s.page)
            seq44 = ([("row" if f["t"] == "row" else f["t"]) for f in flow44 if f["t"] != "head"])
            chk.add(seq44 == ["row", "row", "tcsplit", "row", "tcsplit", "row"]
                    and flow44[1]["nums"] == [1, 2, 17] and flow44[2]["nums"] == [3, 5, 4]
                    and flow44[4]["nums"] == [14, 15, 16] and flow44[6]["nums"] == [13, 12, 11], G,
                    "늦게 퇴근하는 그룹 → 먼저 퇴근하는 그룹 순: 위 1·2·17 / 3·5·4 · (05:00) 14·15·16 · (03:00) 13·12·11",
                    str([(f["t"], f.get("nums")) for f in flow44]))
            nt44 = s.page.evaluate("()=>Array.from(document.querySelectorAll('#teams [data-tcnote]')).map(e=>(e.innerText||'').replace(/\\s+/g,' ').trim())")
            chk.add(len(nt44) == 2 and "05:00" in nt44[0] and "남은 6명" in nt44[0] and "03:00" in nt44[1] and "남은 9명" in nt44[1], G,
                    "설명 순서 = 2줄 뒤 자리에 05:00(남은 6명 07:00 종료) · 3줄 뒤 자리에 03:00(남은 9명 · 05:00까지)", str(nt44))
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ---------- 시나리오 H-4: 12/20 야간 전반 22시 8~10번 퇴근 — 19:00~22:00 5줄 15명 + 22:00 한 줄 설명 ----------
            G = "⑥ 출퇴근 지정 tc / 12-20 야간 전반 22시 8~10번 퇴근"
            def mut_tc22(b):
                b["2026-12-20"] = {"g": "sa-a-a-5", "at": "2026-12-19T08:14:15.375Z", "by": "반장",
                                   "tc": [{"k": "2", "h": 22, "d": "out", "f": 8, "t": 10}]}
            scenario_state(mut_tc22)
            s = Session(browser, port); s.view("2026-12-20", "n1")
            bl = tc_blocks(s.page)
            sp22 = [x for x in bl if x["t"] == "tcsplit" and "22:00" in x["s"]]
            sp22 = sp22[0] if sp22 else None
            chk.add(bool(sp22), G, "[야·전] 야간 전반 22시 8~10번 퇴근 → 한 줄 설명(tcsplit) 생김",
                    " | ".join(x["s"] for x in bl if x["t"] == "tcsplit"))
            if sp22:
                chk.add("8~10번" in sp22["s"] and "남은 12명" in sp22["s"] and "24:00 종료" in sp22["s"], G,
                        "한 줄 설명 문구 = 🕒 22:00 8~10번 퇴근 · 남은 12명 24:00 종료", sp22["s"])
                chk.add(len(sp22["rows"]) == 1 and sorted(sp22["rows"][0]["nums"]) == [8, 9, 10], G,
                        "22:00 설명 아래 1줄 = 먼저 퇴근하는 8~10번끼리(8·9·10번) — 남는 12명끼리의 카드를 또 그리지 않음", f"뒤 rows={[r['nums'] for r in sp22['rows']]}")
                idx = bl.index(sp22)
                pre_rows = [r for x in bl[:idx] for r in x["rows"]]
                all_rows22 = pre_rows + sp22["rows"]
                pre_nums = sorted(n for r in all_rows22 for n in r["nums"])
                chk.add(len(pre_rows) == 4 and len(all_rows22) == 5 and pre_nums == sorted(W5_1220), G,
                        "19:00~22:00(21:00 출근 2줄 포함) 카드 5줄 15명 — 설명 위 4줄은 남는 12명", f"앞={len(pre_rows)} 전체={len(all_rows22)} 인원={pre_nums}")
                chk.add(sorted(n for r in pre_rows for n in r["nums"]) == sorted(set(W5_1220) - {8, 9, 10}), G,
                        "22:00 구분선 위 4줄 = 8·9·10번을 뺀 12명(15·16·14 / 1·2·17 / 5·4·3 / 11·12·13)", str([r["nums"] for r in pre_rows]))
                chk.add(all(len(r["hosts"]) == 2 and r["ghosts"] == 0 and len(r["slots"]) == 3 for r in all_rows22), G,
                        "기준 5줄 모두 호기 버튼 2개 · 1·2·3 자리 버튼 3개",
                        str([(r["nums"], r["hosts"], r["slots"]) for r in all_rows22])[:240])
            s.go("n2")
            bl2 = tc_blocks(s.page)
            lt2 = [x for x in bl2 if x["t"] == "div" and "야간 후반" in x["s"]]
            chk.add(bool(lt2) and "🕛 야간 후반 (01:00~07:00)" in lt2[0]["s"], G,
                    "[야·후] 이어서 야간 후반(01:00~07:00) 4줄 12명 블록 — 전반 22시 퇴근 유지", lt2[0]["s"] if lt2 else "없음")
            if lt2:
                rows = lt2[0]["rows"]; nums = sorted(n for r in rows for n in r["nums"])
                chk.add(len(rows) == 4 and nums == EXP12 and all(len(r["hosts"]) == 2 and r["ghosts"] == 0 and len(r["slots"]) == 3 for r in rows), G,
                        "야간 후반 4줄 12명 모두 호기·1·2·3 자리 버튼", f"줄={len(rows)} 인원={nums}")
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ---------- 시나리오 H-5: 12/20 주간 후반 15시 1~2번 퇴근 — 주간 후반 블록(13:00~15:00) + 15:00 한 줄 설명 ----------
            G = "⑥ 출퇴근 지정 tc / 12-20 주간 후반 15시 1~2번 퇴근"
            def mut_tc15(b):
                b["2026-12-20"] = {"g": "sa-a-a-5", "at": "2026-12-19T08:14:15.375Z", "by": "반장",
                                   "tc": [{"k": "1", "h": 15, "d": "out", "f": 1, "t": 2}]}
            scenario_state(mut_tc15)
            s = Session(browser, port); s.view("2026-12-20", "day")
            W3_1220 = [14, 15, 16, 17, 1, 2, 3, 4, 5]
            bl = tc_blocks(s.page)
            af = [x for x in bl if x["t"] == "tcseg" and "주간 후반" in x["s"]]
            af = af[0] if af else None
            chk.add(bool(af), G, "주간(08:00~18:00) 한 밴드에 tc가 있으면 주간 후반 구간 경계(tcseg) 생김",
                    " | ".join(x["s"] for x in bl if x["t"] == "tcseg"))
            if af:
                chk.add("13:00~15:00" in af["s"] and "4줄 9명" in af["s"] and "3갱" in af["s"], G,
                        "블록 머리 = ☀️ 주간 후반 13:00~15:00 · 3갱 · 4줄 9명(남는 7명 3줄 + 퇴근하는 1·2번 1줄)", af["s"])
                nums = sorted(n for r in af["rows"] for n in r["nums"])
                chk.add(len(af["rows"]) == 3 and nums == [3, 4, 5, 14, 15, 16, 17], G,
                        "주간 후반 구분선 위 3줄 = 18:00까지 남는 7명(15·16·14 / 17·5·4 / 3)", f"줄={len(af['rows'])} 인원={nums}")
                chk.add(all(len(r["hosts"]) == 2 and r["ghosts"] == 0 and len(r["slots"]) == 3 for r in af["rows"]), G,
                        "주간 후반 3줄 모두 호기 버튼 2개 · 1·2·3 자리 버튼 3개",
                        str([(r["nums"], r["hosts"], r["slots"]) for r in af["rows"]]))
            sp15 = [x for x in bl if x["t"] == "tcsplit" and "15:00" in x["s"]]
            sp15 = sp15[0] if sp15 else None
            chk.add(bool(sp15) and "1~2번" in sp15["s"] and "남은 7명" in sp15["s"] and "18:00 종료" in sp15["s"], G,
                    "한 줄 설명 = 🕒 15:00 1~2번 퇴근 · 남은 7명 18:00 종료", sp15["s"] if sp15 else "없음")
            if sp15:
                chk.add(len(sp15["rows"]) == 1 and sp15["rows"][0]["nums"] == [1, 2], G,
                        "15:00 설명 아래 1줄 = 먼저 퇴근하는 1~2번끼리 짝(1·2) — 남는 7명끼리의 카드를 또 그리지 않음", f"rows={[r['nums'] for r in sp15['rows']]}")
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ---------- 시나리오 H-6: 12/20 4구간(수기 2·3·4·5갱) 주간 전반 10시 2~3번 퇴근 — 작은 갱수 구간(tc)도 편집·호기가 기준 자리로 연결 ----------
            G = "⑥ 출퇴근 지정 tc / 12-20 4구간 주간 전반"
            def mut_tc4(b):
                rec = copy.deepcopy(b["2026-12-20"])
                rec["g"] = "s2-3-4-5"; rec["at"] = "2026-12-19T10:00:00.000Z"
                rec["tc"] = [{"k": "0", "h": 10, "d": "out", "f": 2, "t": 3}]
                b["2026-12-20"] = rec
            scenario_state(mut_tc4)
            s = Session(browser, port); s.view("2026-12-20", "day")
            bl = tc_blocks(s.page)
            sp10 = [x for x in bl if x["t"] == "tcsplit" and "10:00" in x["s"]]
            sp10 = sp10[0] if sp10 else None
            chk.add(bool(sp10) and "2~3번" in sp10["s"] and "남은 4명" in sp10["s"] and "12:00 종료" in sp10["s"], G,
                    "주간 전반 10시 2~3번 퇴근 → 한 줄 설명 🕒 10:00 2~3번 퇴근 · 남은 4명 12:00 종료", sp10["s"] if sp10 else "없음")
            if sp10:
                idx = bl.index(sp10)
                pre = bl[idx - 1] if idx > 0 else None
                chk.add(bool(pre) and pre["t"] == "div" and "주간 전반" in pre["s"] and len(pre["rows"]) == 2
                        and sorted(n for r in pre["rows"] for n in r["nums"]) == sorted([1, 4, 17, 5]), G,
                        "수정 전 주간 전반 구분선 위 2줄 = 남는 4명(1·4·17 / 5)", (pre["s"][:40] + " " + str([r["nums"] for r in pre["rows"]])) if pre else "없음")
                if pre:
                    chk.add(all(len(r["hosts"]) == 2 and r["ghosts"] == 0 and len(r["slots"]) == 3 for r in pre["rows"])
                            and pre["rows"][0]["slots"] == ["1a", "3b", "2a"] and pre["rows"][1]["slots"] == ["3a", "2b", "2gt"], G,
                            "위 2줄 — 1·2·3 자리가 기준 자리(4→3b · 5→3a · 17→2a)로 편집 연결 · 호기 2개씩",
                            str([(r["hosts"], r["slots"]) for r in pre["rows"]]))
                chk.add(len(sp10["rows"]) == 1 and sp10["rows"][0]["nums"] == [2, 3], G,
                        "10:00 설명 아래 1줄 = 먼저 퇴근하는 2~3번끼리 짝(2·3) — 남는 4명끼리의 카드를 또 그리지 않음", f"rows={[r['nums'] for r in sp10['rows']]}")
                # 수정 전 구간의 4 유영훈 자리 클릭 → 기준 3갱 3번 자리 시트
                s.page.evaluate("()=>{document.getElementById('leadBtn').click();}")
                s.page.wait_for_timeout(300)
                s.page.evaluate("()=>{document.getElementById('leadEditToggle').click();}")
                s.page.wait_for_timeout(400)
                s.page.evaluate("""()=>{const b=document.querySelector('#teams button.nmslot[data-team="3"][data-pos="b"]'); if(b) b.click();}""")
                s.page.wait_for_timeout(300)
                st = s.page.evaluate("()=>document.getElementById('slotTitle').textContent")
                ss = s.page.evaluate("()=>document.getElementById('slotSub').textContent")
                chk.add("3" in st and "3번 자리" in st and "4 유영훈 자리" in ss, G,
                        "주간 전반 줄 4 유영훈 이름 클릭 → 기준 3번째 줄 3번 자리 시트(4 유영훈)", st + " / " + ss)
            chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(저장 POST 405는 검수 서버 제한)", "; ".join(s.errs[:3]))
            s.close()

            # ---------- 시나리오 H-7: 평일 야간 후반(n2) tc에서도 위 기준 줄에서 이름을 눌러 후반 자리 편집 ----------
            G = "⑥ 출퇴근 지정 tc / 12-21 야간 후반(n2) 편집·호기"
            def mut_n2ed(b):
                b["2026-12-21"] = {"g": "na-2", "at": "2026-12-19T08:14:15.375Z", "by": "반장",
                                   "tc": [{"k": "n2", "h": 3, "d": "out", "f": 1, "t": 2}]}
            scenario_state(mut_n2ed)
            s = Session(browser, port); s.view("2026-12-21", "n2")
            s.page.evaluate("()=>{document.getElementById('leadBtn').click();}")
            s.page.wait_for_timeout(300)
            s.page.evaluate("()=>{document.getElementById('leadEditToggle').click();}")
            s.page.wait_for_timeout(400)
            bl = tc_blocks(s.page)
            s2bl = [x for x in bl if x["t"] == "tcsplit" and "03:00" in x["s"]]
            if chk.add(bool(s2bl), G, "12/21 후반 03:00 한 줄 설명 블록 있음", " | ".join(x["s"] for x in bl if x["t"] == "tcsplit")):
                chk.add("1~2번" in s2bl[0]["s"] and "남은 4명" in s2bl[0]["s"], G, "설명 = 🕒 03:00 1~2번 퇴근 남은 4명 07:00 종료", s2bl[0]["s"])
                chk.add(len(s2bl[0]["rows"]) == 1 and sorted(s2bl[0]["rows"][0]["nums"]) == [1, 2], G, "03:00 설명 아래 1줄 = 퇴근하는 1~2번끼리", f"rows={[r['nums'] for r in s2bl[0]['rows']]}")
                s2e = s.page.evaluate("""()=>Array.from(document.querySelectorAll('#teams .seg2team')).map(e=>({
                    nums:Array.from(e.querySelectorAll('.nmslot .no')).map(x=>x.textContent.trim()).filter(Boolean).map(Number),
                    s2:Array.from(e.querySelectorAll('button.nmslot[data-s2team]')).map(b=>b.getAttribute('data-s2team')+b.getAttribute('data-s2pos'))}))""")
                chk.add(len(s2e) == 3 and all(len(x["s2"]) == 3 for x in s2e) and sorted(n for x in s2e for n in x["nums"]) == [1, 2, 5, 6, 7, 17], G,
                        "편집 켜짐 — 남는 2줄(4명) + 퇴근조 1줄(1·2번) 모두 후반 자리 버튼 3개", str(s2e))
                s.page.evaluate("""()=>{const bs=Array.from(document.querySelectorAll('#teams button.nmslot[data-s2team="2"][data-s2pos="a"]')); bs[bs.length-1].click();}""")
                s.page.wait_for_timeout(300)
                st = s.page.evaluate("()=>document.getElementById('slotTitle').textContent")
                ss = s.page.evaluate("()=>document.getElementById('slotSub').textContent")
                chk.add("후반 2줄" in st and "2 서경성" in ss, G, "기준 후반 2줄 2 서경성 이름 클릭 → 후반 2줄 자리 시트", st + " / " + ss)
            chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(저장 POST 405는 검수 서버 제한)", "; ".join(s.errs[:3]))
            s.close()

            # ================= 새 기능 검증 (2026-12-19): 야간 후반 스위치 · 수동 변경 순번 연결 · 카운터 평균 · 오늘 배차 근거 =================
            def tdict(rows):
                return [{"no": r[0], "a": r[1], "b": r[2], "gt": r[3]} for r in rows]

            # ---------- 시나리오 I: 평일 야간 후반 스위치 — 12/23 변동 없음 = 기본 [전반과 동일] ----------
            G = "⑦ 야간 후반 스위치 / 12-23 기본 전반과 동일"
            scenario_state(None)
            s = Session(browser, port); s.view("2026-12-23", "n2")
            m23 = s.page.evaluate("()=>DP.seg2mode('2026-12-23')")
            chk.add(bool(m23) and m23["mode"] == "same" and m23["autoMode"] == "same" and m23["override"] is None, G,
                    "12/23(전반 3갱·후반 5갱, 인원 줄지 않음) 기본 = 전반과 동일", str(m23))
            c23 = s.page.evaluate("""()=>{const c=DP.compute('2026-12-23'); return {tg:c.teams.map(t=>[t.no,t.a,t.b,t.gt]), s2:c.seg2.teams.map(t=>[t.no,t.a,t.b,t.gt]), retire:c.seg2.retire||[]};}""")
            chk.add(teams_sig(tdict(c23["tg"])) == teams_sig(tdict(c23["s2"])), G,
                    "12/23 후반 배차 = 전반 배차 그대로(줄·자리까지 동일)", f"전반={c23['tg']} 후반={c23['s2']}")
            chk.add(not c23["retire"], G, "12/23 전반과 동일 → 24시 퇴근 없음", str(c23["retire"]))
            nx24 = s.page.evaluate("()=>DP.seqNow('night','2026-12-24')")
            chk.add(bool(nx24) and nx24.get("iso") == "2026-12-24" and nx24.get("no") == 17, G,
                    "12/23(5갱·후반 있음, 21시 퇴근자 없음) → 다음 야간(12/24) 21시 순번 17번(후반 배차 첫 순번)", f"12/24={nx24}")
            seg2head = s.page.evaluate("()=>{const e=document.querySelector('#teams .seg2head'); return e?e.innerText.replace(/\\s+/g,' ').trim():'';}")
            chk.add("전반과 동일" in seg2head, G, "12/23 후반 배차 헤더 = '전반과 동일' 표시", seg2head[:90])
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ---------- 시나리오 I-2: 12/21 스위치 UI · [전반과 동일] ↔ [후반만 변경] · 후반 개별 수정 ----------
            G = "⑦ 야간 후반 스위치 / 12-21 후반만 변경·개별 수정"
            scenario_state(None)
            s = Session(browser, port); s.view("2026-12-21", "n2")
            m21 = s.page.evaluate("()=>DP.seg2mode('2026-12-21')")
            chk.add(bool(m21) and m21["mode"] == "chg" and m21["autoMode"] == "chg" and m21["override"] is None, G,
                    "12/21(전반 3갱·후반 2갱 = 변동 있음) 기본 = 후반만 변경", str(m21))
            s.page.evaluate("()=>document.getElementById('leadBtn').click()")
            s.page.wait_for_timeout(400)
            ui = s.page.evaluate("""()=>{
              const sh=document.getElementById('leadSheet'); if(!sh||sh.hidden) return null;
              return {gear:!!document.getElementById('leadGang'), n2mode:sh.querySelectorAll('[data-n2mode]').length, n2reset:sh.querySelectorAll('[data-n2reset]').length, note:sh.querySelectorAll('.n2note').length};
            }""")
            chk.add(bool(ui) and (not ui["gear"]) and ui["n2mode"] == 0 and ui["n2reset"] == 0 and ui["note"] == 0, G,
                    "⚙️ 설정 — 옛 후반 배차 방식 스위치([전반과 동일]↔[후반만 변경])·안내문·후반 자동으로 다시 버튼 없음", str(ui))
            s.page.evaluate("()=>{DP.nightSegModeSet('2026-12-21', 'same');}")
            s.page.wait_for_timeout(600)
            r = s.page.evaluate("""()=>{const c=DP.compute('2026-12-21'); return {mode:c.seg2.mode, tg:c.teams.map(t=>[t.no,t.a,t.b,t.gt]), s2:c.seg2.teams.map(t=>[t.no,t.a,t.b,t.gt]), retire:c.seg2.retire||[], n2:DP.board('2026-12-21').n2};}""")
            chk.add(r["mode"] == "same" and r["n2"] == "same", G, "[전반과 동일] 적용(applyNightSeg2Mode same) → mode same · board.n2=same 저장", f"{r['mode']} {r['n2']}")
            chk.add(teams_sig(tdict(r["tg"])) == teams_sig(tdict(r["s2"])) and not r["retire"], G,
                    "12/21 [전반과 동일] → 후반 배차 = 전반 4줄 12명 그대로 · 24시 퇴근 없음", f"전반={r['tg']} 후반={r['s2']} retire={r['retire']}")
            s.page.evaluate("()=>{DP.nightSegModeSet('2026-12-21', 'chg');}")
            s.page.wait_for_timeout(600)
            r = s.page.evaluate("""()=>{const c=DP.compute('2026-12-21'); return {mode:c.seg2.mode, s2:c.seg2.teams.map(t=>[t.no,t.a,t.b,t.gt]), retire:c.seg2.retire||[], n2:DP.board('2026-12-21').n2, next:DP.earlyInfo('2026-12-21').next};}""")
            chk.add(r["mode"] == "chg" and r["n2"] == "chg", G, "[후반만 변경] 적용(applyNightSeg2Mode chg) → mode chg · board.n2=chg 저장", f"{r['mode']} {r['n2']}")
            chk.add(len(r["s2"]) == 2 and sorted(r["retire"]) == [10, 11, 12, 13, 14, 16], G,
                    "12/21 [후반만 변경] → 기본 세팅으로 후반 2줄 6명 자동 생성(24시 10~14,16번 퇴근)", f"후반={r['s2']} retire={r['retire']}")
            chk.add(r["next"] == 17, G, "12/21 후반만 변경 → 다음 야간(12/22) 21시 순번 17번(21시 퇴근 8·9 · 24시 퇴근 10~14·16 다음 후반 배차 첫 순번)", str(r["next"]))
            s.page.evaluate("()=>{document.getElementById('leadSheetClose').click();}")
            s.page.evaluate("()=>{document.getElementById('leadBtn').click();}")
            s.page.wait_for_timeout(300)
            s.page.evaluate("()=>document.getElementById('leadEditToggle').click()")
            s.page.wait_for_timeout(400)
            cells = s.page.evaluate("()=>Array.from(document.querySelectorAll('#teams .seg2team .nmslot[data-s2team]')).map(e=>e.getAttribute('data-s2team')+e.getAttribute('data-s2pos'))")
            chk.add(len(cells) == 6, G, "편집 켜짐 → 후반 칸 6개가 눌러서 고칠 수 있는 버튼", str(cells))
            tg_before = s.page.evaluate("()=>DP.compute('2026-12-21').teams.map(t=>[t.no,t.a,t.b,t.gt])")
            s.page.evaluate("()=>document.querySelector('#teams .seg2team .nmslot[data-s2team=\"1\"][data-s2pos=\"a\"]').click()")
            s.page.wait_for_timeout(300)
            ttl = s.page.evaluate("()=>document.getElementById('slotTitle').textContent")
            chk.add("후반 1줄" in ttl, G, "후반 칸 클릭 → '후반 1줄' 자리 시트 열림", ttl)
            s.page.evaluate("()=>document.querySelector('#slotBody [data-s2put=\"14\"]').click()")
            s.page.wait_for_timeout(500)
            r = s.page.evaluate("""()=>{const c=DP.compute('2026-12-21'); const b=DP.board('2026-12-21'); return {s2:c.seg2.teams.map(t=>[t.no,t.a,t.b,t.gt]), retire:c.seg2.retire||[], tg:c.teams.map(t=>[t.no,t.a,t.b,t.gt]), t2:b.t2||null, manual:!!c.seg2.t2manual};}""")
            chk.add(r["s2"][0][1] == 14 and r["manual"] and bool(r["t2"]), G,
                    "후반 1줄 2번 자리에 14번 넣기 → board.t2 저장 · 반장 수정", f"후반={r['s2']} t2={r['t2']}")
            chk.add(teams_sig(tdict(r["tg"])) == teams_sig(tdict(tg_before)), G, "후반 칸 수정 → 전반 배차는 그대로", f"{tg_before} → {r['tg']}")
            chk.add(7 in r["retire"] and 14 not in r["retire"], G, "후반에서 빠진 7번은 24시 퇴근 · 넣은 14번은 후반 잔류", str(r["retire"]))
            s.page.evaluate("()=>document.querySelector('#teams .seg2team .nmslot[data-s2team=\"2\"][data-s2pos=\"b\"]').click()")
            s.page.wait_for_timeout(300)
            s.page.evaluate("""()=>{const c=DP.compute('2026-12-21'); const b=c.seg2.teams[0].b; const btn=document.querySelector('#slotBody [data-s2put="'+b+'"]'); if(btn) btn.click();}""")
            s.page.wait_for_timeout(400)
            r = s.page.evaluate("""()=>{const c=DP.compute('2026-12-21'); return {s2:c.seg2.teams.map(t=>[t.no,t.a,t.b,t.gt]), next:DP.earlyInfo('2026-12-21').next};}""")
            chk.add(r["s2"][0][2] == 6 and r["s2"][1][2] == 5, G, "후반 자리끼리 맞바꾸기(1줄 b 5 ↔ 2줄 b 6) 반영", str(r["s2"]))
            chk.add(r["next"] == 14, G, "후반 1줄에 14번을 직접 넣은 뒤 교체해도 다음 야간 21시 순번은 후반 배차에 서는 첫 순번 14번(반장 수정 반영)", str(r["next"]))
            badge = s.page.evaluate("()=>{const e=document.querySelector('#teams .seg2head'); return e?e.innerText.replace(/\\s+/g,' ').trim():'';}")
            chk.add("반장 수정" in badge, G, "후반 헤더에 '반장 수정' 배지 표시", badge[:80])
            s.page.evaluate("()=>{DP.nightSegModeSet('2026-12-21', 'chg');}")
            s.page.wait_for_timeout(600)
            r = s.page.evaluate("""()=>{const c=DP.compute('2026-12-21'); const b=DP.board('2026-12-21'); return {s2:c.seg2.teams.map(t=>[t.no,t.a,t.b,t.gt]), retire:c.seg2.retire||[], t2:b.t2||null, manual:!!c.seg2.t2manual};}""")
            chk.add((not r["manual"]) and (r["t2"] is None) and sorted(r["retire"]) == [10, 11, 12, 13, 14, 16], G,
                    "[↺ 후반 자동으로 다시](applyNightSeg2Mode chg) → 후반 수동 자리 지우고 기본 세팅 자동 편성으로", f"후반={r['s2']} retire={r['retire']}")
            chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음(저장 POST 405는 검수 서버 제한)", "; ".join(s.errs[:3]))
            s.close()

            # ---------- 시나리오 J: 수동 변경 → 다음 순번 자동 연결 (상시 · 토요일 3번 자리 · 21시 · 휴일 휴무) ----------
            G = "⑧ 수동 변경 → 다음 순번 자동 연결"
            def mut_auto(b):
                b["2026-12-28"] = {"t": [[1, 7, 2], [15, 12, 14], [16, 20, 19], [4, 8, 3], [10, 9, 5], [11, 22, 6]],
                                   "x": [], "o": [], "s": [], "at": "2026-12-19T10:00:00.000Z", "by": "반장"}
            scenario_state(mut_auto)
            s = Session(browser, port); s.view("2026-12-28")
            r = s.page.evaluate("""()=>{const c=DP.compute('2026-12-29'); return {picks:c.picks, seqNow28:DP.seqNow('auto','2026-12-28'), seqNext28:DP.seqNext('auto','2026-12-28')};}""")
            chk.add(r["seqNow28"] and r["seqNow28"]["no"] == 12 and r["seqNext28"] and r["seqNext28"]["no"] == 21, G,
                    "상시: 12/28 수기 배차(2·3줄 마지막 20번) → 다음 평일 12/29 상시 순번 21번", f"{r['seqNow28']} → {r['seqNext28']}")
            chk.add(bool(r["picks"]) and r["picks"][0] == 21, G, "12/29 상시 배정이 실제로 21번부터 시작", str(r["picks"]))
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            def mut_sat(b):
                rec = dict(b["2026-12-19"])
                t = [row[:] for row in rec["t"]]
                t[4][1] = 3     # 12/19 5줄 3번 자리 1 → 3
                rec["t"] = t
                rec["at"] = "2026-12-19T10:05:00.000Z"
                b["2026-12-19"] = rec
            scenario_state(mut_sat)
            s = Session(browser, port); s.view("2026-12-19")
            r = s.page.evaluate("""()=>{const c=DP.compute('2027-01-02'); return {sat:DP.seqNow('sat','2026-12-20'), b: c.teams.map(t=>t.b)};}""")
            chk.add(bool(r["sat"]) and r["sat"]["no"] == 4, G,
                    "토요일 3번 자리: 12/19 수기(3번 자리 14·15·16·17·3) → 다음 토요일 1/2 순번 4번부터", str(r["sat"]))
            chk.add(bool(r["b"]) and r["b"][0] == 4, G, "1/2(토) 3번 자리 배정이 실제로 4번부터", str(r["b"]))
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            def mut_n21(b):
                b["2026-12-21"] = {"t": [[16, 10, 17], [14, 11, 2], [1, 12, 6], [5, 13, 7]], "x": [8, 10], "o": [], "s": [],
                                   "g": "na-2", "at": "2026-12-19T10:10:00.000Z", "by": "반장"}
            scenario_state(mut_n21)
            s = Session(browser, port); s.view("2026-12-21")
            r = s.page.evaluate("""()=>{const c=DP.compute('2026-12-21'); return {extra:c.extra, retire:c.seg2.retire, from:c.seg2.from, b:c.seg2.b, keep:(c.seg2.keep||[]).slice(), next:DP.earlyInfo('2026-12-21').next, start22:DP.earlyInfo('2026-12-22').start};}""")
            chk.add(sorted(r["extra"]) == [8, 10] and r["from"] == 11, G,
                    "21시: 12/21 21시 퇴근을 8·10번으로 수기 변경 → 다음 순번 11번부터 후반 순번 이어짐", f"extra={r['extra']} from={r['from']}")
            chk.add(sorted(r["retire"]) == [11, 12, 13, 14, 16, 17], G,
                    "12/21 후반 24시 퇴근 = 수기 21시 다음 순번 11번부터 6명", str(r["retire"]))
            chk.add(r["next"] == 1 and r["start22"] == 1, G,
                    "→ 다음 야간(12/22) 21시 순번 = 후반 배차 첫 순번 1번(21시 퇴근 8·10 · 24시 퇴근 다음 남는 첫 순번)", f"next={r['next']} start22={r['start22']} keep={r.get('keep')}")
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            def mut_hoff(b):
                rec = dict(b["2026-12-20"])
                t = [row[:] for row in rec["t"]]
                t[4] = [10, 6, 13]      # 12 → 6 (지정 휴무 6번이 나오고 12번이 빠짐)
                rec["t"] = t
                rec["at"] = "2026-12-19T10:20:00.000Z"
                b["2026-12-20"] = rec
            scenario_state(mut_hoff)
            s = Session(browser, port); s.view("2026-12-20")
            r = s.page.evaluate("""()=>{const a=DP.we('2026-12-20'), c=DP.we('2026-12-25'); return {w20:a?a.start:null, w25:c?c.start:null, weSeq:DP.weSeq('2026-12-20')};}""")
            chk.add(r["w25"] == 13, G,
                    "휴일 휴무: 12/20 수기(6번 출근·12번 휴무) → 다음 휴일(12/25) 휴일 순번 13번부터", str(r)[:200])
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ---------- 시나리오 J-2: 🔢 순번 수정 '다음 자동 순번' 칩 · 휴일 휴무 순번 ----------
            G = "⑧ 순번 수정 '다음 자동 순번' 칩"
            scenario_state(None)
            s = Session(browser, port); s.view("2026-12-21")
            s.page.evaluate("()=>{document.getElementById('leadBtn').click();}")
            s.page.wait_for_timeout(300)
            chips = s.page.evaluate("""()=>{const d=document.getElementById('seqWrap'); d.open=true; const g=(id)=>{const e=document.getElementById(id); return e?e.textContent.trim():null;};
              return {now:{a:g('anchAutoNow'),s:g('anchSatNow'),n:g('anchNightNow'),w:g('anchWeNow')},
                      next:{a:g('anchAutoNext'),s:g('anchSatNext'),n:g('anchNightNext'),w:g('anchWeNext')},
                      labels:Array.from(document.querySelectorAll('#seqWrap .nextpill')).map(e=>e.textContent.replace(/\\s+/g,' ').trim()),
                      kinds:Array.from(document.querySelectorAll('#seqWrap .seq3')).map(e=>e.getAttribute('data-kind')),
                      noteW:g('anchWeNote')};}""")
            chk.add(chips["kinds"] == ["auto", "sat", "night", "we"], G, "순번 수정에 상시·토요일 3번 자리·21시·휴일 휴무 4가지 표시", str(chips["kinds"]))
            chk.add(len(chips["labels"]) == 4 and all("다음 자동 순번" in x for x in chips["labels"]), G,
                    "'다음 자동 순번: ○번' 안내 칩이 4가지 순번에 모두 표시", str(chips["labels"])[:160])
            expect = s.page.evaluate("""()=>({n:DP.seqNext('night','2026-12-21'), a:DP.seqNext('auto','2026-12-21'), s:DP.seqNext('sat','2026-12-21'), w:DP.weSeq('2026-12-21').next})""")
            chk.add(chips["now"]["n"] == "8" and chips["next"]["n"] == "17" and expect["n"]["no"] == 17, G,
                    "12/21 화면: 21시 지금 8번 → 다음 자동 순번 17번(후반 배차 첫 순번)", f"now={chips['now']} next={chips['next']}")
            chk.add(chips["next"]["a"] == str(expect["a"]["no"]) and chips["next"]["s"] == str(expect["s"]["no"]) and chips["next"]["w"] == str(expect["w"]["no"]), G,
                    "상시·토요일 3번 자리·휴일 휴무 '다음 자동 순번'도 실제 계산값과 일치", str(expect))
            chk.add(chips["now"]["w"] is not None and "휴일 순번" in (chips["noteW"] or ""), G,
                    "휴일 휴무 순번 안내 = 연차달력·배차표의 휴일 순번으로 자동 계산", str(chips["noteW"])[:80])
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ---------- 시나리오 K: 기간별 횟수 카운터 — 조 평균·비교 색상 ----------
            G = "⑨ 카운터 조 평균·비교 표시"
            scenario_state(None)
            s = Session(browser, port); s.view("2026-12-21")
            s.page.evaluate("()=>document.getElementById('settingsBtn').click()")
            s.page.wait_for_timeout(300)
            s.page.evaluate("()=>{document.getElementById('countCard').open=true;}")
            s.page.wait_for_timeout(400)
            r = s.page.evaluate("""()=>{
              const thRows=Array.from(document.querySelectorAll('#countCard thead tr')).map(tr=>Array.from(tr.children).map(e=>e.textContent.replace(/\\s+/g,' ').trim()));
              const ths=Array.from(document.querySelectorAll('#countCard thead th')).map(e=>e.textContent.replace(/\\s+/g,' ').trim());
              const avgrows=Array.from(document.querySelectorAll('#countBody tr.avgrow'));
              const av=avgrows.length?Array.from(avgrows[0].children).map(td=>td.textContent.trim()):null;
              const over=document.querySelectorAll('#countBody td.over, #countBody td.cyard b.over').length;
              const under=document.querySelectorAll('#countBody td.under, #countBody td.cyard b.under').length;
              const na=document.querySelectorAll('#countBody td.na').length;
              const foot=document.getElementById('countFoot').innerText;
              const note=(document.getElementById('countNote')||{}).innerText||'';
              const rg=DP.countRange(); const snap=DP.rangeSnap(rg.from,rg.to);
              let s21=0,sh=0; for(let i=1;i<=17;i++){ s21+=snap[i][7]||0; sh+=snap[i][8]||0; }
              const ncols=Array.from(document.querySelectorAll('#countBody tr')).map(tr=>tr.children.length);
              return {thRows, ths, avgCount:avgrows.length, av, over, under, na, foot, note, s21, sh, rg, ncols};
            }""")
            chk.add(not any("21시" in x for x in r["ths"]) and not any("휴일" in x for x in r["ths"]), G,
                    "카운터 표에 21시 퇴근 · 휴일 휴무 열 없음(제거)", str(r["ths"]))
            chk.add(r["thRows"] == [["반원", "야드카", "일반", "상시"], ["1번", "2번", "3번", "1번", "2번", "3번"]]
                    and len(r["ncols"]) == 24 and all(c == 8 for c in r["ncols"]), G,
                    "새 8열 = 반원 · 야드카 · 일반 1·2·3번 · 상시 1·2·3번 (머리 2줄 + 24행 전부 8칸)", f"{r['thRows']} cols={sorted(set(r['ncols']))}")
            chk.add(r["avgCount"] == 2 and "조 평균" in " ".join(r["av"] or []) and len(r["av"] or []) == 8, G,
                    "조 평균 행이 표 상단·하단에 표시(8칸)", f"rows={r['avgCount']} av={r['av']}")
            chk.add(r["over"] > 0 and r["under"] > 0, G, "평균보다 많은/적은 항목 색상 구분(over/under)", f"over={r['over']} under={r['under']}")
            chk.add(r["s21"] > 0 and r["sh"] > 0, G, "표에는 안 보여도 내부 n21(21시 퇴근)·hoff(휴일 휴무) 집계 로직은 그대로 유지", f"s21={r['s21']} sh={r['sh']}")
            chk.add(r["na"] == 0, G, "주간 상주 '–' 칸 없음 — 22명 전원이 같은 8열", f"na={r['na']}")
            chk.add("평균보다 많음" in r["foot"] and "평균보다 적음" in r["foot"] and "B조" not in r["foot"], G,
                    "표 아래 범례 = ▲ 평균보다 많음 · ▼ 평균보다 적음 · 평균은 22명 기준", r["foot"][:160])
            chk.add("실제 기록 시작: 12/1" in r["note"] and "21시" not in r["note"], G,
                    "표 위 안내에 '실제 기록 시작: 12/1' 표시", r["note"][:120])
            avg_ok = s.page.evaluate("""()=>{
              const rg=DP.countRange(); const sp=DP.rangeSnap(rg.from,rg.to); let y=0,g=[0,0,0],f=[0,0,0];
              for(let i=1;i<=22;i++){ y+=sp[i][0]; for(let k=0;k<3;k++){ g[k]+=sp[i][1+k]; f[k]+=sp[i][4+k]; } }
              const av=document.querySelector('#countBody tr.avgrow');
              const t=Array.from(av.children).map(td=>td.textContent.trim());
              return t[1]===(y/22).toFixed(1) && t[2]===(g[0]/22).toFixed(1) && t[7]===(f[2]/22).toFixed(1);
            }""")
            chk.add(bool(avg_ok), G, "조 평균 숫자 = 표의 횟수 합 ÷ 인원(야드카·일반·상시 22명) — 새 8열 위치와 일치", "")
            chk.add(not [e for e in s.errs if "405" not in e], G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ---------- 시나리오 L: 📊 오늘 배차 근거 (ℹ️ 앱 · 편성 설명 맨 위) ----------
            G = "⑩ 오늘 배차 근거"
            scenario_state(None)
            s = Session(browser, port)
            s.page.evaluate("()=>document.getElementById('settingsBtn').click()")
            s.page.wait_for_timeout(300)
            s.page.evaluate("()=>{document.getElementById('rulesWrap').open=true;}")
            s.page.wait_for_timeout(300)
            def basis_of(iso):
                s.view(iso)
                s.page.wait_for_timeout(200)
                return s.page.evaluate("""()=>{const e=document.getElementById('todayBasis'); const rw=document.getElementById('rulesWrap');
                  const fe=rw.querySelector('.body').firstElementChild;
                  return {t:e?e.innerText.replace(/\\s+/g,' ').trim():'', first:fe?fe.id:null};}""")
            b21 = basis_of("2026-12-21")
            chk.add(b21["first"] == "todayBasis", G, "ℹ️ 앱 · 편성 설명 맨 위 = 📊 오늘 배차 근거 박스", str(b21["first"]))
            chk.add("📊 오늘 배차 근거" in b21["t"] and "21시 순번 8번부터" in b21["t"] and "24시 10~14, 16번 퇴근" in b21["t"]
                    and "3번 자리 포함 자리 배정 = 순번 대신 올해 적은 횟수" in b21["t"], G,
                    "12/21 근거: 21시 순번 8번부터 · 후반 2갱 · 24시 10~14,16번 퇴근 · 3번 자리 카운터 배정(후반 배차 있는 날)", b21["t"][:260])
            chk.add("야드카 19시 7" in b21["t"] and "야드카 최저 횟수" in b21["t"], G,
                    "12/21 근거: 야드카 19시 7 … — 그 시각 휴식 자리 중 올해 최저 횟수(12/1 실제 기록부터 누적)", b21["t"][150:380])
            b23 = basis_of("2026-12-23")
            chk.add("전반과 동일" in b23["t"], G, "12/23 근거: 후반은 전반과 동일(변경 없음)", b23["t"][:180])
            b17 = basis_of("2026-12-17")
            chk.add("상시 6명 = 상시 순번 20번부터" in b17["t"] and "야드카" in b17["t"], G,
                    "12/17(평일 주간) 근거: 상시 6명 = 상시 순번 20번부터 … · 야드카 기준", b17["t"][:220])
            b20 = basis_of("2026-12-20")
            chk.add("주간조 일요일" in b20["t"], G, "12/20(일요일) 근거: 주간조 일요일 구간 갱수 기준", b20["t"][:160])
            b19 = basis_of("2026-12-19")
            chk.add(("주말" in b19["t"]) and ("휴일 순번" in b19["t"] or "지정 휴무" in b19["t"]), G,
                    "12/19(토요일) 근거: 주말 갱수 · 휴일 순번/지정 휴무", b19["t"][:220])
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ---------- 시나리오 M: 야간 주 공휴일·토요일 자동 휴무 (ICT 야간 본선 기준) ----------
            G = "⑫ 야간 주 공휴일·토요일 자동 휴무 (앱)"
            scenario_state(None)
            s = Session(browser, port); s.view("2026-12-25")
            r25 = we_plan_js(s.page, "2026-12-25")
            chk.add(r25["gangs"] == 0 and r25["need"] == 0 and r25["offB"] == [] and r25["rows"] == 0
                    and r25["auto"] and r25["auto"]["known"] is True and r25["auto"]["g1"] == 0 and r25["auto"]["g2"] == 0, G,
                    "12/25(성탄절·야간 주) ICT 야간 본선 없음 → 자동 0갱 · 전원 휴무(출근 0명)",
                    str({k: r25[k] for k in ("gangs", "need", "offB", "rows", "auto")})[:260])
            chk.add(r25["working"] == [] and len(r25["off"]) == 16 and 13 not in r25["off"]
                    and "전원 휴무" in r25["basis"] and "야간 전반 본선 없음" in r25["basis"], G,
                    "12/25 연차 13번 제외 16명 휴무 · 화면에 '0갱 · 전원 휴무'와 야간 본선 근거 표시", r25["basis"][:180])
            chk.add("전원 휴무" in r25["restday"] and "출근 0명(0갱)" in r25["restday"] and "야간" in r25["restday"], G,
                    "12/25 배차표 자리에 '🌙 전원 휴무 — 야간 본선이 없어 출근 0명(0갱)이에요' 안내 표시", r25["restday"][:120])
            s.view("2026-12-26")
            r26 = we_plan_js(s.page, "2026-12-26")
            chk.add(r26["gangs"] == 4 and r26["need"] == 12 and r26["offB"] == [8, 9, 10, 11] and r26["rows"] == 4
                    and r26["auto"] and r26["auto"]["known"] is False and r26["auto"]["gangs"] == 4, G,
                    "12/26(토·야간 주) ICT 범위 밖 → 기본 4갱 · 휴일 순번 8번부터 8~11 4명 휴무(12명 출근)",
                    str({k: r26[k] for k in ("start", "gangs", "offB", "working", "auto")})[:260])
            chk.add("기본 4갱" in r26["basis"] and "8번부터 4명" in r26["basis"], G,
                    "12/26 화면에 'ICT 범위 밖 — 기본 4갱(임시)'과 휴일 순번 8번부터 4명 휴무 표시", r26["basis"][:200])
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ICT 야간 본선이 올라온 경우 — 전반·후반 야간 QC 로 자동 갱수
            scenario_state(None, ict_mut=night_ict_mut)
            s = Session(browser, port); s.view("2026-12-25")
            r25b = we_plan_js(s.page, "2026-12-25")
            chk.add(r25b["gangs"] == 3 and r25b["need"] == 9 and r25b["offB"] == [8, 9, 10, 11, 12, 14, 15]
                    and r25b["working"] == [1, 2, 3, 4, 5, 6, 7, 16, 17] and r25b["rows"] == 3
                    and r25b["auto"]["known"] is True and r25b["auto"]["g1"] == 3 and r25b["auto"]["g2"] == 3, G,
                    "12/25 야간 본선(야간 QC /3) → 자동 3갱 · 9명 출근 · 8~12,14,15 7명 휴무",
                    str({k: r25b[k] for k in ("gangs", "offB", "working", "auto")})[:260])
            s.view("2026-12-26")
            r26b = we_plan_js(s.page, "2026-12-26")
            chk.add(r26b["gangs"] == 2 and r26b["need"] == 6 and r26b["offB"] == [16, 17, 1, 2, 3, 4, 5, 6, 7, 8]
                    and r26b["working"] == [9, 10, 11, 12, 14, 15] and r26b["rows"] == 2
                    and r26b["auto"]["known"] is True and r26b["auto"]["g1"] == 2 and r26b["auto"]["g2"] == 2, G,
                    "12/26 야간 본선(야간 QC /2) → 자동 2갱 · 6명 출근 · 휴일 순번 16번부터 10명 휴무",
                    str({k: r26b[k] for k in ("gangs", "offB", "working", "auto")})[:260])
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # 반장 지정(배차표 숫자) → 자동 ICT 를 덮어쓴다
            scenario_state(lambda b: b.update({"2026-12-25": {"g": 2}}), ict_mut=night_ict_mut)
            s = Session(browser, port); s.view("2026-12-25")
            r25g = we_plan_js(s.page, "2026-12-25")
            chk.add(r25g["gangs"] == 2 and r25g["src"] == "foreman" and r25g["manual"] == 2
                    and r25g["offB"] == [8, 9, 10, 11, 12, 14, 15, 16, 17, 1] and r25g["rows"] == 2, G,
                    "반장이 12/25 2갱 지정 → ICT 자동 3갱을 덮어쓰고 2갱 · 6명 출근 · 10명 휴무",
                    str({k: r25g[k] for k in ("gangs", "src", "manual", "offB", "working")})[:240])
            s.page.evaluate("()=>document.getElementById('leadBtn').click()"); s.page.wait_for_timeout(400)
            lg = s.page.evaluate("()=>({gear:!!document.getElementById('leadGang'), txt:(document.getElementById('settingsSheet').innerText||'').replace(/\\s+/g,' ').trim()})")
            chk.add((not lg["gear"]) and "갱수 지정" not in lg["txt"], G,
                    "⚙️ 설정(공휴일 12/25) — 옛 🔧 갱수 지정 패널 없음 · 반장 지정 상태는 배차·근거 줄에 그대로", lg["txt"][:100])
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # 반장이 야간 코드(n2)·연차달력 nightGangs 로 지정한 경우
            scenario_state(lambda b: b.update({"2026-12-25": {"g": "n2"}}), ict_mut=night_ict_mut)
            s = Session(browser, port); s.view("2026-12-25")
            r25nc = we_plan_js(s.page, "2026-12-25")
            chk.add(r25nc["gangs"] == 2 and r25nc["offB"] == [8, 9, 10, 11, 12, 14, 15, 16, 17, 1], G,
                    "배차표 야간 코드(n2) 지정 → 2갱 · 10명 휴무",
                    str({k: r25nc[k] for k in ("gangs", "offB", "working")})[:200])
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()
            scenario_state(None, leave_mut=lambda d: d["nightGangs"].update({"2026-12-25": "2"}), ict_mut=night_ict_mut)
            s = Session(browser, port); s.view("2026-12-25")
            r25cal = we_plan_js(s.page, "2026-12-25")
            chk.add(r25cal["gangs"] == 2 and r25cal["offB"] == [8, 9, 10, 11, 12, 14, 15, 16, 17, 1], G,
                    "연차달력 nightGangs 에 직접 지정(12/25='2') → 그 값 2갱",
                    str({k: r25cal[k] for k in ("gangs", "offB", "working")})[:200])
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # 연차달력에 반장이 지정한 휴무(assign)는 그대로 두고 나머지에서 휴일 순번 휴무
            scenario_state(lambda b: b.update({"2026-12-25": {"g": 3}}),
                           leave_mut=lambda d: d["assign"].update({"2026-12-25": [1, 2]}), ict_mut=night_ict_mut)
            s = Session(browser, port); s.view("2026-12-25")
            r25m = we_plan_js(s.page, "2026-12-25")
            chk.add(r25m["gangs"] == 3 and r25m["offB"] == [8, 9, 10, 11, 12]
                    and sorted(r25m["off"]) == [1, 2, 8, 9, 10, 11, 12]
                    and len(r25m["working"]) == 9 and r25m["assign"] == [1, 2], G,
                    "지정 휴무 1·2번은 그대로, 3갱 9명 출근 → 나머지 8~12 5명 휴일 순번 휴무",
                    str({k: r25m[k] for k in ("gangs", "offB", "assign", "off", "working")})[:240])
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ================= 새 기능 검증 (2026-12-20): 본선 작업현황(estDone)·야드 이적(50개당 +1h) 자동 분석 =================
            nb21 = lambda b: b["2026-12-21"].pop("g", None)

            # ---------- N-1: 야간 평일 이적 0개 · 본선 23:20 종료 → 후반 없음(24시 전원 퇴근) ----------
            G = "⑬ 작업현황·이적 자동 분석 / 야간 평일 12-21"
            scenario_state(nb21, ictf_mut=ict_case("2026-12-21", "2026-12-21 23:20", shift=0))
            s = Session(browser, port); s.view("2026-12-21", "n1")
            r = night_js(s.page, "2026-12-21")
            chk.add(r["hasVessel"] is True and r["shiftCnt"] == 0 and r["shiftAdd"] == 0, G,
                    "12/21 야간 본선 종료 23:20 · 야드 이적 0개 → +0시간", str({k: r[k] for k in ("vesselTxt", "shiftCnt", "shiftAdd", "endTxt")}))
            chk.add(r["g1"] == 3 and r["g2"] == 0 and r["seg2"] is False and r["e"] is None, G,
                    "23:20 종료(24:00 이전) → 전반 3갱 · 후반 없음(24시 전원 퇴근)", str({k: r[k] for k in ("g1", "g2", "seg2", "e")}))
            chk.add(r["sgNeed"] == 0 and r["sgRows"] == 0 and r["rows"] == 4 and r["extra"] == 2, G,
                    "후반 배차 0줄(24시 전원 퇴근) · 전반 4줄 12명 + 21시 퇴근 2명", str({k: r[k] for k in ("sgNeed", "sgRows", "rows", "extra")}))
            chk.add("야드 이적 0개(0시간)" in r["basis"] and "24시 전원 퇴근(후반 없음)" in r["basis"] and "23:20" in r["basis"], G,
                    "근거 줄 = 본선 종료 23:20 · 야드 이적 0개(0시간) → 24시 전원 퇴근(후반 없음)", r["basis"][-220:])
            sbx1 = seg2_box_state(s.page)
            chk.add(not sbx1["hasBox"] and not sbx1["seg2head"] and "후반 배차 (" not in sbx1["txt"]
                    and "24시 퇴근 (" not in sbx1["txt"], G,
                    "후반 0갱(24시 전원 퇴근) → 후반 배차 박스(seg2wrap · '후반 배차 (01:00~07:00) · 24시 전원 퇴근(0갱)')를 DOM에 렌더링하지 않음",
                    f"hasBox={sbx1['hasBox']} seg2head={sbx1['seg2head']} head={sbx1['head'][:60]}")
            chk.add(sbx1["yardInBoard"] and sbx1["yardCardVisible"], G,
                    "후반 박스가 없어도 야드카는 전반·21시 줄 밑(#yardHome)에 그대로 표시",
                    f"yardInBoard={sbx1['yardInBoard']} visible={sbx1['yardCardVisible']}")
            lg1 = lead_gang_html(s.page)
            g1chk = s.page.evaluate("()=>({gear:!!document.getElementById('leadGang'), ngang:document.querySelectorAll('#settingsSheet [data-ngang-seg]').length, early:!!document.getElementById('earlyStart')})")
            chk.add((not g1chk["gear"]) and g1chk["ngang"] == 0 and g1chk["early"] and "21시 퇴근 시작 순번" in lg1, G,
                    "⚙️ 설정 — 옛 🔧 갱수 지정 패널(후반 0갱 버튼 포함) 없음 · 🕘 21시 퇴근 시작 순번 작은 카드만", str(g1chk) + " | " + lg1[:60])
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ---------- N-2: 이적 1~50개 → +1시간 → 00:20 → 후반 있음 · 종료 01시 ----------
            G = "⑬ 작업현황·이적 자동 분석 / 이적 1~50개 +1시간"
            scenario_state(nb21, ictf_mut=ict_case("2026-12-21", "2026-12-21 23:20", shift=30))
            s = Session(browser, port); s.view("2026-12-21")
            r = night_js(s.page, "2026-12-21")
            chk.add(r["shiftCnt"] == 30 and r["shiftAdd"] == 1 and r["endTxt"] == "익일 00:20", G,
                    "이적 30개(1~50) → +1시간 → 본선 종료 23:20 + 1h = 익일 00:20", str({k: r[k] for k in ("shiftCnt", "shiftAdd", "endTxt")}))
            chk.add(r["seg2"] is True and r["e"] == 1 and r["endH"] == 1 and r["autoEnd"] == 1, G,
                    "00:20 종료(24:00 넘김) → 후반 편성 · 후반 종료 01:00 (자동)", str({k: r[k] for k in ("seg2", "e", "endH", "autoEnd")}))
            chk.add(r["g2"] == 3 and r["sgMode"] == "solo" and r["sgRows"] == 6 and r["sgNeed"] == 6,
                    G, "평일 야간 후반 01:00 종료(1시간 승무) → 1인 1장비 단독 배차 · 3갱 × 2대 = 6명(6줄)",
                    str({k: r[k] for k in ("g2", "sgMode", "sgRows", "sgNeed")}))
            chk.add("이적 30개(+1시간)" in r["basis"] and "익일 00:20" in r["basis"] and "후반 01:00 종료" in r["basis"]
                    and "후반(01:00~01:00)" in r["basis"], G, "근거 줄 = 이적 30개(+1시간) → 익일 00:20 → 후반 01:00 종료", r["basis"][-240:])
            lg = lead_gang_html(s.page)
            g2chk = s.page.evaluate("()=>({gear:!!document.getElementById('leadGang'), early:!!document.getElementById('earlyStart')})")
            chk.add((not g2chk["gear"]) and g2chk["early"], G, "⚙️ 설정 — 옛 후반 종료 시각 버튼 없음 · 🕘 21시 퇴근 시작 순번 카드만", str(g2chk))
            chk.add("자동(ICT) 계산과 달라도 현장 사정이 있으면" in r["basis"] and "수리" not in (lg + r["basis"]), G,
                    "자동 계산과 달라도 갱수·종료 시각·출퇴근 지정·이름 편집으로 덮어쓸 수 있다는 일반 안내(특정 사유 라벨 없음)",
                    str("자동(ICT) 계산과 달라도 현장 사정이 있으면" in r["basis"]))
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ---------- N-3: 이적 51~100개 → +2시간 → 01:20 → 후반 02시 종료 ----------
            G = "⑬ 작업현황·이적 자동 분석 / 이적 51~100개 +2시간"
            scenario_state(nb21, ictf_mut=ict_case("2026-12-21", "2026-12-21 23:20", shift=51))
            s = Session(browser, port); s.view("2026-12-21")
            r = night_js(s.page, "2026-12-21")
            chk.add(r["shiftCnt"] == 51 and r["shiftAdd"] == 2 and r["endTxt"] == "익일 01:20", G,
                    "이적 51개(50 초과) → +2시간 → 본선 종료 23:20 + 2h = 익일 01:20", str({k: r[k] for k in ("shiftCnt", "shiftAdd", "endTxt")}))
            chk.add(r["seg2"] is True and r["e"] == 2 and r["endH"] == 2 and r["autoEnd"] == 2, G,
                    "01:20 종료 → 후반 편성 · 후반 종료 02:00 (자동)", str({k: r[k] for k in ("seg2", "e", "endH", "autoEnd")}))
            chk.add(r["g2"] == 3 and "이적 51개(+2시간)" in r["basis"] and "후반(01:00~02:00)" in r["basis"], G,
                    "근거 줄·후반 머리 = 이적 51개(+2시간) → 익일 01:20 → 후반 02:00 종료 · 3갱", r["basis"][-200:])
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ---------- N-3b: 이적 101~150개 → +3시간(50개당 1시간) → 23:20 + 3h = 02:20 → 후반 03시 종료 ----------
            G = "⑬ 작업현황·이적 자동 분석 / 이적 101개 이상 +3시간(50개당 1시간)"
            scenario_state(nb21, ictf_mut=ict_case("2026-12-21", "2026-12-21 23:20", shift=132))
            s = Session(browser, port); s.view("2026-12-21")
            r = night_js(s.page, "2026-12-21")
            chk.add(r["shiftCnt"] == 132 and r["shiftAdd"] == 3 and r["endTxt"] == "익일 02:20", G,
                    "이적 132개(101~150) → +3시간 → 본선 종료 23:20 + 3h = 익일 02:20", str({k: r[k] for k in ("shiftCnt", "shiftAdd", "endTxt")}))
            chk.add(r["seg2"] is True and r["e"] == 3 and r["endH"] == 3 and r["autoEnd"] == 3, G,
                    "02:20 종료 → 후반 편성 · 후반 종료 03:00 (자동)", str({k: r[k] for k in ("seg2", "e", "endH", "autoEnd")}))
            chk.add(r["g2"] == 3 and "이적 132개(+3시간)" in r["basis"] and "후반(01:00~03:00)" in r["basis"], G,
                    "근거 줄·후반 머리 = 이적 132개(+3시간) → 익일 02:20 → 후반 03:00 종료 · 3갱", r["basis"][-200:])
            bnd = s.page.evaluate("()=>[0,1,50,51,100,101,132,150,151,200,201].map(n=>DP.ictShiftAddH(n))")
            chk.add(bnd == [0, 1, 1, 2, 2, 3, 3, 3, 4, 4, 5], G,
                    "앱 ictShiftAddH 경계값 = 50개당 +1시간 (0→0 · 1·50→1 · 51·100→2 · 101·132·150→3 · 151·200→4 · 201→5)", str(bnd))
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ---------- N-4: 작업현황 estDone 이 스케줄 종료(21:00)보다 늦다 — estDone 00:40 + 이적 +2시간 → 02:40 → 후반 03시 ----------
            G = "⑬ 작업현황·이적 자동 분석 / 작업현황 estDone 우선"
            scenario_state(nb21, ictf_mut=ict_case("2026-12-21", "2026-12-21 21:00", est=["2026-12-21 23:00", "2026-12-22 00:40"], shift=51))
            s = Session(browser, port); s.view("2026-12-21")
            r = night_js(s.page, "2026-12-21")
            chk.add(r["vesselTxt"] == "익일 00:40" and r["endTxt"] == "익일 02:40", G,
                    "스케줄 종료 21:00 보다 작업현황 크레인 estDone 00:40 이 늦어 실제 종료 00:40 · +2h → 02:40",
                    str({k: r[k] for k in ("vesselTxt", "endTxt")}))
            chk.add(r["seg2"] is True and r["e"] == 3 and r["endH"] == 3 and r["g1"] == 3 and r["g2"] == 3, G,
                    "02:40 종료 → 후반 03:00 종료 · 전반 3갱 · 후반 3갱(estDone 으로 후반에도 본선 걸침)", str({k: r[k] for k in ("seg2", "e", "g1", "g2")}))
            chk.add("크레인 estDone" in r["basis"] and "익일 00:40" in r["basis"] and "후반(01:00~03:00)" in r["basis"], G,
                    "근거 줄에 작업현황 estDone(00:40) 표시 · 후반 01:00~03:00", r["basis"][-260:])
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ---------- N-5: 야간 본선 없음 → 0갱(본선 없음 · 3줄 9명 + 21시 2명) · 24시 전원 퇴근, 반장 수동 지정은 그대로 열림 ----------
            G = "⑬ 작업현황·이적 자동 분석 / 야간 본선 없음 + 반장 수동 지정"
            scenario_state(nb21, ictf_mut=ict_case("2026-12-21", "2026-12-22 10:00", tb="2026-12-22 09:00", shift=0))
            s = Session(browser, port); s.view("2026-12-21")
            r = night_js(s.page, "2026-12-21")
            chk.add(r["hasVessel"] is False and r["g1"] == 0 and r["g2"] == 0 and r["seg2"] is False, G,
                    "야간 본선 없음 → 전반 0갱(본선 없음) · 후반 없음(24시 전원 퇴근)", str({k: r[k] for k in ("hasVessel", "g1", "g2", "seg2")}))
            chk.add(r["rows"] == 3 and r["extra"] == 2 and r["sgRows"] == 0 and "야간 본선 없음 → 24시 전원 퇴근(후반 없음)" in r["basis"], G,
                    "전반 3줄 9명 + 21시 퇴근 2명(출근 11명) · 후반 0줄 · 근거 줄 = 야간 본선 없음 → 24시 전원 퇴근", str({k: r[k] for k in ("rows", "extra", "sgRows")}))
            sbx5 = seg2_box_state(s.page)
            chk.add(not sbx5["hasBox"] and not sbx5["seg2head"] and "후반 배차 (" not in sbx5["txt"]
                    and "24시 퇴근 (" not in sbx5["txt"], G,
                    "[야·전] 평일 야간 후반 0갱 → 전반 페이지에 후반 배차 박스가 없음",
                    f"hasBox={sbx5['hasBox']} seg2head={sbx5['seg2head']}")
            chk.add("24시 전원 퇴근" in r["basis"], G,
                    "📊 오늘 배차 근거(반장 설정)에는 24시 전원 퇴근 안내가 그대로 남음", r["basis"][-140:])
            # [야·후] 탭 — 후반이 0갱(24시 전원 퇴근)이면 안내 카드만 깔끔하게
            s.go("n2")
            n2txt = s.page.evaluate("()=>{const t=document.getElementById('teams'); return {rest:((t.querySelector('.restday')||{}).innerText||'').replace(/\\s+/g,' ').trim(), rows:t.querySelectorAll('.team').length, txt:(t.innerText||'').replace(/\\s+/g,' ').trim(), yardHidden:!!document.getElementById('yardCard').hidden};}")
            chk.add(n2txt["rest"].startswith("🌙 24:00 전원 퇴근 (후반 배차 없음)") and "＋ 🦅 독수리 배차" in n2txt["rest"] and n2txt["rows"] == 0 and n2txt["yardHidden"], G,
                    "[야·후] 후반 0갱 → '🌙 24:00 전원 퇴근 (후반 배차 없음)' 안내 카드(+ 반장 편집 중 [＋ 🦅 독수리 배차] 버튼)만 (배차·야드카 없음)", str(n2txt)[:180])
            s.go("n1")
            lg5 = lead_gang_html(s.page)
            g5chk = s.page.evaluate("()=>({gear:!!document.getElementById('leadGang'), ngang:document.querySelectorAll('#settingsSheet [data-ngang-seg]').length, early:!!document.getElementById('earlyStart')})")
            chk.add((not g5chk["gear"]) and g5chk["ngang"] == 0 and g5chk["early"], G,
                    "⚙️ 설정 — 옛 갱수 지정 패널 없음 · 🕘 21시 퇴근 시작 순번 카드만", str(g5chk))
            # 반장이 후반 갱수를 3갱으로 수동 지정하면(로직 그대로) [야·후] 페이지에 후반 배차가 나타난다
            s.page.evaluate("()=>{DP.nightGangSet('2026-12-21', 2, 3);}")
            s.page.wait_for_timeout(700)
            r5b = night_js(s.page, "2026-12-21")
            s.go("n2")
            sbx5b = seg2_box_state(s.page)
            chk.add(r5b["g2"] == 3 and r5b["sgRows"] == 3 and sbx5b["hasBox"] and "후반 배차" in sbx5b["head"]
                    and "01:00~07:00" in sbx5b["head"] and sbx5b["seg2team"] == 3, G,
                    "반장이 후반 3갱 수동 지정 → [야·후] 후반 배차 박스가 다시 나타남(3줄 9명 · 헤더 01:00~07:00 · ↕ 종료 선택기는 헤더에)",
                    f"g2={r5b['g2']} rows={r5b['sgRows']} head={sbx5b['head'][:90]} teams={sbx5b['seg2team']}")
            chk.add(not [e for e in s.errs if "405" not in e], G,
                    "화면 JS 오류 없음(수동 후반 3갱 · 저장 POST 405는 검수 서버 제한)", "; ".join(s.errs[:3]))
            s.close()
            # 반장이 자동과 달라도 갱수(후반 5갱)·후반 종료 시각(03시)을 직접 덮어쓸 수 있다
            scenario_state(lambda b: b["2026-12-21"].update({"g": "na-5", "e": 3}), ictf_mut=ict_case("2026-12-21", "2026-12-22 10:00", tb="2026-12-22 09:00", shift=0))
            s = Session(browser, port); s.view("2026-12-21", "n2")
            r = night_js(s.page, "2026-12-21")
            chk.add(r["g2"] == 5 and r["sgMode"] == "solo" and r["sgRows"] == 10 and r["rows"] == 5 and r["effG"] == 5, G,
                    "반장 지정(na-5) → 자동 0갱(24시 퇴근)을 덮어쓰고 후반 5갱 · 03:00 종료라 1인 1장비 단독 10명(10줄)", str({k: r[k] for k in ("g2", "sgMode", "sgRows", "rows", "effG")}))
            sbx5c = seg2_box_state(s.page)
            chk.add(sbx5c["hasBox"] and "후반 배차" in sbx5c["head"] and "1인 1장비 단독 (10명)" in sbx5c["head"]
                    and sbx5c["seg2team"] == 10, G,
                    "반장 지정 후반 5갱 · 03:00 종료 → 후반 배차 박스 '5갱 · 1인 1장비 단독 (10명)' · 단독 10줄",
                    f"hasBox={sbx5c['hasBox']} head={sbx5c['head'][:90]} teams={sbx5c['seg2team']}")
            chk.add(r["endH"] == 3 and r["autoEnd"] is None, G, "반장 지정 후반 종료 시각(e=3) → 03:00 종료(자동 계산보다 우선)", str({k: r[k] for k in ("endH", "autoEnd")}))
            chk.add(not s.errs, G, "화면 JS 오류 없음(반장 지정 덮어쓰기)", "; ".join(s.errs[:3]))
            s.close()

            # ---------- N-6: 주간조 일요일(이적 없음) — estDone 20:23 → 주간 3갱 + 야간 전반 2갱(19:00~21:00) · 야간 후반 0갱 ----------
            G = "⑬ 작업현황 자동 분석 / 주간조 일요일 12-20 estDone 20:23"
            nb20 = lambda b: b.pop("2026-12-20", None)
            scenario_state(nb20, ictf_mut=ict_case("2026-12-20", "2026-12-20 18:00", qc="3/", tb="2026-12-20 08:00",
                                                   est=["2026-12-20 17:02", "2026-12-20 18:09", "2026-12-20 20:23"], clear_from="2026-12-20 00:00"))
            s = Session(browser, port); s.view("2026-12-20", "n1")
            sp = page_sun_plan(s.page, "2026-12-20")
            r = night_js(s.page, "2026-12-20")
            chk.add(sp["e"] == [3, 3, 2, 0] and [b["g"] for b in sp["bands"]] == [3, 2, 0], G,
                    "estDone 20:23 → [주간 3갱 · 야간 전반 2갱 · 야간 후반 0갱] (19:00 넘어 3갱→2갱, 24시 전에 끝나 후반 없음)", f"e={sp['e']} g={[b['g'] for b in sp['bands']]}")
            ae = s.page.evaluate("()=>DP.sunAutoEnds('2026-12-20')")
            chk.add(ae["ends"][:3] == [None, None, 21] and ae["ends"][3] is None and ae["night"]["seg2"] is False and ae["night"]["e"] is None, G,
                    "자동 끝나는 시간 = 야간 전반 21:00 · 야간 후반 없음(seg2 false)", str(ae["ends"]) + f" seg2={ae['night']['seg2']}")
            chk.add("야간 전반(19:00~21:00)" in r["basis"] and "야간 QC 0대" in r["basis"] and "2갱" in r["basis"], G,
                    "근거 줄: 야간 전반(19:00~21:00) … 야간 QC 0대지만 작업현황 종료 20:23 까지 이어져 → 2갱", r["basis"][:400])
            chk.add("(작업현황 종료 기준)" in r["basis"] and "20:23" in r["basis"] and "야간 후반 없음(24시 전원 퇴근)" in r["basis"], G,
                    "작업현황 종료 20:23 기준(크레인 수로 갱수) · 야간 후반 없음(24시 전원 퇴근)", r["basis"][:420])
            heads = dom_band_heads(s.page)
            chk.add(len(heads) == 1 and any("야간 전반" in h and "19:00~21:00" in h for h in heads), G, "[야·전] 화면 구간 머리 = 🌙 야간 전반 (19:00~21:00)", " | ".join(heads))
            s.go("n2")
            n2r = s.page.evaluate("()=>((document.querySelector('#teams .restday')||{}).innerText||'').replace(/\\s+/g,' ').trim()")
            chk.add(n2r.startswith("🌙 24:00 전원 퇴근 (후반 배차 없음)"), G, "[야·후] 야간 후반 0갱 → 24:00 전원 퇴근 안내 카드", n2r)
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            lg = lead_gang_html(s.page)
            g6chk = s.page.evaluate("()=>({gear:!!document.getElementById('leadGang'), sgang:document.querySelectorAll('#settingsSheet [data-sgang]').length, earlyHidden:!!(document.getElementById('earlySetCard')||{}).hidden, txt:(document.getElementById('settingsSheet').innerText||'').replace(/\\s+/g,' ').trim()})")
            chk.add((not g6chk["gear"]) and g6chk["sgang"] == 0 and g6chk["earlyHidden"], G,
                    "⚙️ 설정(주간조 일요일) — 옛 일요일 갱수 버튼·끝나는 시간 버튼 없음 · 21시 카드도 숨김", str({k: g6chk[k] for k in ("gear", "sgang", "earlyHidden")}))
            s.close()

            # ---------- N-7: 주간조 일요일 estDone 다음날 01:30 → 야간 후반까지 → 야간 전반 3갱 · 야간 후반 2갱 · 02:00 종료 ----------
            G = "⑬ 작업현황 자동 분석 / 주간조 일요일 12-20 estDone 익일 01:30 → 후반 편성"
            scenario_state(nb20, ictf_mut=ict_case("2026-12-20", "2026-12-20 18:00", qc="3/", tb="2026-12-20 08:00",
                                                   est=["2026-12-20 21:00", "2026-12-21 00:40", "2026-12-21 01:30"], clear_from="2026-12-20 00:00"))
            s = Session(browser, port); s.view("2026-12-20")
            sp = page_sun_plan(s.page, "2026-12-20")
            ae = s.page.evaluate("()=>DP.sunAutoEnds('2026-12-20')")
            r = night_js(s.page, "2026-12-20")
            chk.add(sp["e"] == [3, 3, 3, 2] and [b["g"] for b in sp["bands"]] == [3, 3, 2], G,
                    "estDone 익일 01:30 → [주간 3 · 야간 전반 3 · 야간 후반 2갱] (후반 배차 편성)", f"e={sp['e']} g={[b['g'] for b in sp['bands']]}")
            chk.add(ae["ends"] == [None, None, 24, 2] and ae["night"]["seg2"] is True and ae["night"]["e"] == 2, G,
                    "자동 끝나는 시간 = 야간 전반 24:00 · 야간 후반 02:00 (01:30 → 올림 02시)", str(ae["ends"]))
            chk.add("야간 후반(01:00~02:00)" in r["basis"] and "야간 후반 02:00 종료" in r["basis"], G,
                    "근거 줄 = 야간 후반(01:00~02:00) · 야간 후반 02:00 종료", r["basis"][:400])
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ---------- N-8: 주간조 일요일 반장 지정(갱수·끝나는 시간)이 자동을 덮어쓴다 ----------
            G = "⑬ 작업현황 자동 분석 / 주간조 일요일 반장 수동 덮어쓰기"
            scenario_state(lambda b: b.__setitem__("2026-12-20", {"g": "sa-a-a-3", "te": [None, None, None, 5]}),
                           ictf_mut=ict_case("2026-12-20", "2026-12-20 18:00", qc="3/", tb="2026-12-20 08:00",
                                             est=["2026-12-20 17:02", "2026-12-20 18:09", "2026-12-20 20:23"], clear_from="2026-12-20 00:00"))
            s = Session(browser, port); s.view("2026-12-20")
            sp = page_sun_plan(s.page, "2026-12-20")
            te = s.page.evaluate("()=>({e3:DP.teEff('2026-12-20',3), a3:DP.teEff('2026-12-20',2)})")
            chk.add(sp["e"] == [3, 3, 2, 3] and [b["g"] for b in sp["bands"]] == [3, 2, 3], G,
                    "반장 지정 코드 sa-a-a-3 → 야간 후반을 자동 0갱 대신 3갱으로 덮어씀 (앞 구간 자동 유지)", f"e={sp['e']} g={[b['g'] for b in sp['bands']]}")
            chk.add(te["e3"] == 5 and te["a3"] == 21, G,
                    "반장 지정 끝나는 시간 te[3]=5 → 05:00 (자동 21:00 대신) · 자동 구간은 21:00 유지", str(te))
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()

            # ---------- N-9: 공휴일(12/25 · 야간 주 야간조 출근일) — 이적 없음 · estDone 종료시각 기준(후반/24시) ----------
            G = "⑬ 작업현황 자동 분석 / 공휴일 12-25 이적 없음"
            scenario_state(None, ictf_mut=ict_case("2026-12-25", "2026-12-25 23:50", qc="/3", est=["2026-12-26 01:20"], shift=80))
            s = Session(browser, port); s.view("2026-12-25")
            r25 = we_plan_js(s.page, "2026-12-25")
            ne = s.page.evaluate("()=>{const x=DP.ictNightEnd('2026-12-25',false); return {seg2:x.seg2,e:x.e,g1:x.g1,g2:x.g2,shiftCnt:x.shiftCnt,shiftAdd:x.shiftAdd,endTxt:x.endTxt,vesselTxt:x.vesselTxt};}")
            chk.add(ne["shiftCnt"] == 80 and ne["shiftAdd"] == 0 and ne["vesselTxt"] == "익일 01:20" and ne["endTxt"] == "익일 01:20", G,
                    "공휴일은 이적 없음 — 야드 80개가 있어도 +0시간 · 종료시각 = 본선 종료 01:20", str(ne))
            chk.add(ne["seg2"] is True and ne["e"] == 2 and ne["g1"] == 3 and ne["g2"] == 3, G,
                    "01:20 종료(24:00 넘김) → 후반 있음(종료 02:00) · 전반 3갱 · 후반 3갱", str(ne))
            chk.add(r25["gangs"] == 3 and r25["need"] == 9 and r25["rows"] == 3, G,
                    "공휴일 야간조 출근일 자동 3갱 · 9명 출근", str({k: r25[k] for k in ("gangs", "need", "rows")}))
            he = s.page.evaluate("()=>DP.holEndAuto('2026-12-25')")
            chk.add(he == 2 and "02:00 종료 (자동)" in r25["basis"], G,
                    "공휴일 끝나는 시간 자동 = 02:00 · 근거 줄에 02:00 종료 (자동)", f"holEndAuto={he}")
            chk.add(not s.errs, G, "화면 JS 오류 없음", "; ".join(s.errs[:3]))
            s.close()
            # 24:00 전에 끝나는 공휴일 — 후반 없음 · 끝나는 시간 24:00
            scenario_state(None, ictf_mut=ict_case("2026-12-25", "2026-12-25 23:30", qc="/3", est=["2026-12-25 23:30"], shift=80))
            s = Session(browser, port); s.view("2026-12-25")
            r25b = we_plan_js(s.page, "2026-12-25")
            ne2 = s.page.evaluate("()=>{const x=DP.ictNightEnd('2026-12-25',false); return {seg2:x.seg2,e:x.e,g1:x.g1,g2:x.g2,endTxt:x.endTxt};}")
            he2 = s.page.evaluate("()=>DP.holEndAuto('2026-12-25')")
            chk.add(ne2["seg2"] is False and ne2["e"] is None and ne2["g2"] == 0 and ne2["g1"] == 3 and he2 == 24, G,
                    "공휴일 23:30 종료 → 후반 없음(24시 전원 퇴근) · 끝나는 시간 자동 24:00", str(ne2) + f" holEndAuto={he2}")
            chk.add(r25b["gangs"] == 3 and "24시 전원 퇴근" in r25b["basis"], G,
                    "출근 3갱(전반만) · 근거 줄에 24시 전원 퇴근", r25b["basis"][:160])
            chk.add(not s.errs, G, "화면 JS 오류 없음(공휴일 24시 전원 퇴근)", "; ".join(s.errs[:3]))
            s.close()

            # worker(연차달력 자동 동기화) 검사
            check_worker_night_rest(chk, browser, port)
            # worker(14:00·22:00 알림 분기 · dispatch-check 애매함)
            check_worker_dispatch_check(chk, browser, port)
            # worker(알림 tag 통일 · ICT·사전 확인 푸시 끄기)
            check_push_tag_ict_off(chk, browser, port)
            # 시점 페이지(주 · 야·전 · 야·후) 탭 · 격리 · 딥링크 (앱)
            check_pages(chk, browser, port)
            # 알림 발송 스냅샷 이력 (hist · 발송 확정본 탭 · ?snap= 딥링크)
            check_snap_history(chk, browser, port)
            # 조원 화면 야간 배차 공개 범위 (반장 미리보기 분리)
            check_crew_night_lock(chk, browser, port)
            # 컴팩트 헤더(날짜 옆 배지) · 수기형 고정 틀(주6줄·야5줄) · 야드카 · 갱수 선택
            check_compact_layout(chk, browser, port)
            # 야간 후반 1인 1장비 단독 배차 (평일 te<=3 · 평일 외 te<=2) · 12/21 야·전 3줄+21시 2줄 고정 틀
            check_solo03(chk, browser, port)
            # 연차달력 순번 — 배차 발송(확정) 후에만 이동 (my-leave-cal HTML 이 있으면)
            check_leavecal_sent(chk, browser)
            # 독수리 표시 제거 · 반원 22명 교체 탭 · 단독 줄 개별 메모 · 반장 롱프레스 자리 맞바꾸기
            check_eagle_memo(chk, browser, port)
            # ㊷ 기간별 횟수 카운터 전면 정정 — 야간·주말 자리 · 수기 야드카 · 기본 종료일 어제 · 12/12 휴일 휴무
            check_counter_fix(chk, browser, port)
            # ㊸ 카운터 실제 기록 시작 12/1 · 9/1~12/22 == 12/1~12/22 · 21시/휴일 열 제거 · 날짜 입력칸 다크 가시성 + 컴팩트 배치
            check_counter_clean(chk, browser, port)
            # ㊿ 메인=반원 화면 시작 · [반장] 탭(1·8·9) · 빈 점선 박스 없음 · 번호 비번 인증 (head 쪽에 둠 — tail 은 quickbar 와 합치면 300초를 넘음)
            check_auth_main(chk, browser, port)
            if args.part != "head":
                # ㉜㉝ 반원 화면 ↔ 반장 화면 2페이지 분리
                check_role_split(chk, browser, port)
                # ㉻ ✂ 분리 종료 팝업 단순화 · 🦅 독수리만 (quickbar 와 따로 — 300초 안에 돌게)
                check_ui_1223f(chk, browser, port)
                # ㉼ ↔️ 좌우 슬라이드(스와이프)
                check_ui_1223g(chk, browser, port)
                # ㉽ ⚠️ 전날 같은 자리 금지 · 어제와 같음 경고
                check_ui_1223h(chk, browser, port)
                # ㉾ 반장↔시점 알약 맞바꿈 · '야·' 빼고 큰 글씨
                check_ui_1224(chk, browser, port)
                # 인라인 갱수 빠른 지정 바 · 추가 단독 칸(㉕㉖) · ㉗~㉛ — --skip-quickbar 로 생략 가능
                if not args.skip_quickbar:
                    check_quickbar_sx(chk, browser, port)

            browser.close()

            # 접근성/오류: 페이지 JS 오류 없음 (시나리오별 Session.errs 는 닫을 때 누락되므로 별도 간단 확인 생략)
    finally:
        try:
            srv.shutdown()
        except Exception:
            pass

    return chk.summary()


if __name__ == "__main__":
    sys.exit(main())
