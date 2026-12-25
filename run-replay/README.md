# Run Replay — 3D 운동 리플레이 PWA

삼성헬스 GPX 파일이나 실시간 GPS 기록을 **3D 위성지도 리플레이 영상**으로 만들어 주는 무료(0원) 웹앱.
달리기 · 자전거 · 하이킹 3종.

라이브: https://fs201fs-png.github.io/travel-guide/run-replay/

## 구성
- `index.html` · `css/app.css` — 화면 (리플레이 / 기록 / GPX / 보관함)
- `js/gpx.js` — GPX 파싱, 트랙 다듬기(멈춤·튐 제거, 1초 격자), 지표·요약·색 그라데이션
- `js/tiles.js` — Esri World Imagery 위성 타일 + WebGL 지면 렌더러 (쿼드트리 혼합 줌)
- `js/replay.js` — 720×1280 캔버스(지도+HUD+경로+그래프+완주 카드), 카메라, 재생, MediaRecorder 영상 저장
- `js/live.js` — 실시간 기록 (geolocation.watchPosition, Wake Lock)
- `js/app.js` — 화면·저장소(localStorage)·내보내기·PWA 연결
- `data/sample.gpx` — 내장 샘플 (삼성헬스 2026.12.24 오전 러닝, 4.88 km · 33:24)
- `sw.js` · `manifest.json` · `icons/` — 오프라인 쉘 캐시 + 홈 화면 설치

## 비용·외부 의존
- 유료 API·키 없음. 위성 타일은 Esri World Imagery 공개 타일(출처 표기), 나머지는 전부 기기 안에서 계산.
- 영상 저장: 브라우저가 `video/mp4` 녹화를 지원하면 `.mp4`, 아니면 `.webm` (MediaRecorder).

## 배포
`fs201fs-png/travel-guide` 저장소 `gh-pages` 브랜치의 `run-replay/` 폴더. (다른 앱 폴더는 건드리지 않는다)
파일을 고쳐 배포하면 `sw.js` 의 `CACHE_VERSION` 을 올린다.
