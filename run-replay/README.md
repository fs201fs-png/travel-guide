# Run Replay — 3D 운동 리플레이 PWA

삼성헬스 GPX 파일이나 실시간 GPS 기록을 **3D 위성지도 리플레이 영상**으로 만들어 주는 무료(0원) 웹앱.
달리기 · 자전거 · 하이킹 3종.

라이브: https://fs201fs-png.github.io/travel-guide/run-replay/

## 구성
- `index.html` · `css/app.css` — 화면 (리플레이 / 기록 / GPX / 보관함) · 삼성헬스 최근 운동 시트(앱에서만 보임)
- `js/gpx.js` — GPX 파싱, 트랙 다듬기(멈춤·튐 제거, 1초 격자), 지표·요약·색 그라데이션
- `js/tiles.js` — Esri World Imagery 위성 타일 + WebGL 지면 렌더러 (쿼드트리 혼합 줌)
- `js/replay.js` — 720×1280 캔버스(지도+HUD+경로+그래프+완주 카드), 카메라, 재생, MediaRecorder 영상 저장
- `js/live.js` — 실시간 기록 (geolocation.watchPosition, Wake Lock)
- `js/app.js` — 화면·저장소(localStorage)·내보내기·PWA 연결
- `js/native.js` — Android 껍데기 앱(`window.RunReplayNative`) 브리지 · Blob 청크 저장
- `js/healthconnect.js` — 삼성헬스(Health Connect) 최근 운동 목록 · GPX raw 어댑터 · 요약 기록
- `data/sample.gpx` — 내장 샘플 (삼성헬스 2026.12.24 오전 러닝, 4.88 km · 33:24)
- `sw.js` · `manifest.json` · `icons/` — 오프라인 쉘 캐시 + 홈 화면 설치

## 비용·외부 의존
- 유료 API·키 없음. 위성 타일은 Esri World Imagery 공개 타일(출처 표기), 나머지는 전부 기기 안에서 계산.
- 영상 저장: 브라우저가 `video/mp4` 녹화를 지원하면 `.mp4`, 아니면 `.webm` (MediaRecorder).

## 배포
`fs201fs-png/travel-guide` 저장소 `gh-pages` 브랜치의 `run-replay/` 폴더. (다른 앱 폴더는 건드리지 않는다)
파일을 고쳐 배포하면 `sw.js` 의 `CACHE_VERSION` 을 올린다.

## Android 앱 — 삼성헬스 연동 (Run Replay 껍데기 APK)
`/workspace/run-replay-apk/` 에서 빌드한 WebView 껍데기 앱(`kr.fs201fs.runreplay`)으로 열면 이 웹앱을 그대로 불러오면서,
앱에서만 보이는 **⌚ 삼성헬스 최근 운동 불러오기** 버튼/카드가 생긴다.

- 앱은 `window.RunReplayNative` 브리지로 Health Connect를 읽는다: 최근 30일 `ExerciseSessionRecord` +
  같은 시간대의 거리 · 칼로리 · 걸음 · 속도 · 심박 · 고도, 그리고 (있으면) `ExerciseRoute`.
- **삼성헬스는 Health Connect로 운동 경로(GPS)를 넘기지 않는다**(2026-12 기준 확인). 그래서 삼성헬스가 쓴 운동은
  경로가 없어 **요약만** 볼 수 있고, 보관함에 요약 기록으로 저장할 수 있다.
- 경로가 들어 있는 운동(경로를 쓰는 다른 앱·기기)은 GPX와 같은 `raw` 배열로 바꿔 3D 리플레이를 만든다.
- 삼성헬스에서 만든 GPX는 **삼성헬스 → 운동 기록 → ⋮ → GPX 파일로 경로 공유 → Run Replay** 로 열면
  파일을 옮기지 않고 바로 리플레이된다(`__rrNativeOpenGpx`).
- 앱 안에서는 브라우저 다운로드 대신 `RR.saveBlob`(청크)으로 기기 `Download/RunReplay` 폴더에 저장한다.
- 서비스 워커 수정과 무관하게 웹만 배포하면 앱 기능이 갱신된다(앱은 `sw.js` `CACHE_VERSION` 으로 캐시 갱신).
