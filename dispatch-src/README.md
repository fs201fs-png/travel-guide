# 배차표 (`my-dispatch`)

인천 PSA ICT B조 22명의 근무 배차를 6줄 × 3자리로 자동 편성·공유하는 배차표 PWA 소스입니다.
Cloudflare Worker 하나가 화면(`app.html`)·API·Cron 알림·Web Push를 담당합니다.

소스 원본 위치: `https://github.com/fs201fs-png/travel-guide` **`main` 브랜치 `dispatch-src/`** (전용 `my-dispatch` 저장소는 아직 없음)

- 실서버: https://my-dispatch.201fs.workers.dev/
- 정적 미리보기(GH Pages): https://fs201fs-png.github.io/travel-guide/dispatch/
- 연동 API: `https://my-ict.201fs.workers.dev/api/ict`, `https://my-leave-cal.201fs.workers.dev`

## 이어받는 분은 먼저 읽을 것

**→ [`HANDOFF.md`](./HANDOFF.md)** — 프로젝트 개요, 파일 구조, 배차 규칙 요약, 데이터 구조, 수정·검증·배포 순서, 병행 작업 충돌 방지 규칙이 모두 들어 있습니다.

## 빠른 시작

```bash
python3 build.py          # app.html + manifest + sw.js + 아이콘 → worker.js
python3 verify_rules.py   # 회귀 검증 (현재 853/853)
./deploy-preview.sh       # GH Pages 정적 미리보기만 갱신 (실서버 Worker 아님)
```

실서버 Worker 배포는 Cloudflare API PUT으로 하며, 토큰·계정 정보·비밀키는 이 저장소에 넣지 않습니다. 절차는 `HANDOFF.md` §5를 따릅니다.
