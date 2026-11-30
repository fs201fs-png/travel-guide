# 원스톱 여행 가이드북 (데모 v0.1)

여행 블로그 글과 앱이 **하나의 데이터 파일**에서 함께 나오는 구조를 보여 주는 웹 데모입니다.
이번 버전은 실제로 확인한 5개 코스(국내 여행 3 · 프라이빗 캠핑 2)로 채웠습니다.

- 국내 여행: 강릉 겨울바다 · 경주 천년야경 · **전주 한옥마을·남부시장**
- 프라이빗 캠핑: 포천 몽롱한 노을 · 합천 황매산 문워크

- 홈: 카테고리 필터 · 검색 · 마지막 업데이트 배지
- 코스 상세: ① 추천 이유 & 블로그 원고(복사 버튼) ② 원스톱 일정(시간대 동선·지도·체크리스트) ③ 실비 견적(1/2/4인, 이동수단, 옵션 토글)
- 헤더 `{ }` 버튼: AI 업데이트 구조와 `courses.json` 미리보기

## 실행

가장 간단한 방법은 파일을 그냥 여는 것입니다. `index.html` 은 외부 CDN·폰트·스크립트 없이 단독으로 동작합니다(데이터가 HTML 안에 심어져 있음).

```bash
# 1) 그냥 열기
open travel-guide/index.html        # macOS
xdg-open travel-guide/index.html    # Linux

# 2) 로컬 서버로 열기 (권장 · 클립보드 등 브라우저 API가 정상 동작)
cd travel-guide && python3 -m http.server 8000
# → http://localhost:8000
```

## 파일 구조

```
travel-guide/
├── index.html                  # 빌드 결과물 (단일 파일 데모, 직접 수정하지 않음)
├── data/
│   └── courses.json            # ★ 원본 데이터 (코스 5개)
├── src/
│   └── index.template.html     # 화면 템플릿 (여기에 데이터를 심어 index.html 생성)
├── scripts/
│   └── build.py                # courses.json → index.html 빌드
├── tests/
│   └── run_tests.py            # Playwright 자동 검증 + 스크린샷
├── screenshots/                # 검증 실행에서 생성된 화면 캡처
└── README.md
```

데이터를 고칠 때는 **항상 `data/courses.json` → 빌드 → 테스트** 순서입니다.
`index.html` 을 직접 고치면 다음 빌드에서 사라집니다.

```bash
python3 travel-guide/scripts/build.py          # index.html 재생성
LD_LIBRARY_PATH=/workspace/.sysroot/usr/lib/x86_64-linux-gnu \
PLAYWRIGHT_BROWSERS_PATH=/workspace/.pw-browsers \
python3 travel-guide/tests/run_tests.py        # 검증 + screenshots/ 갱신
```

> 이 환경에는 브라우저 실행에 필요한 라이브러리가 `.sysroot` 에 풀려 있어 위 두 환경변수가 필요합니다.
> 일반 PC에서는 `playwright install chromium` 후 환경변수 없이 실행하면 됩니다.

## 코스 추가·업데이트 방법

1. **사실을 먼저 확인한다.** 아래 순서로 출처를 본다.
   - 캠핑장: 고캠핑(한국관광공사) 등록정보 → 캠핏/땡큐캠핑 예약 페이지 → 캠핑장 공식 SNS·블로그
   - 사찰·유적: 해당 기관 공식 안내(예: 불국사 `bulguksa.or.kr`, 경주시 문화관광)
   - 식당·카페 영업시간: 지도 서비스 영업시간(휴무일 포함) + 최근 방문 후기 교차 확인
   - 교통: 코레일 운임표, 지도 서비스 경로(자차 소요시간)
2. `courses.json` 의 `courses` 배열에 객체를 추가한다. 필수 필드:
   `id, title, category(domestic|private-camping), region, season, duration, private_badge(캠핑만), why_recommend, blog_draft, itinerary, cost_breakdown, booking_links, verified_at, sources`
3. 프라이빗 캠핑이면 `private_badge.criteria` 4항목(팀 수 제한 / 독립 사이트·간격 / 단독 화장실 / 소수 예약제)을 **근거 문장과 함께** 채운다. 근거를 못 찾은 항목은 `met: false` 로 두고 문구를 "확인 필요"로 쓴다.
4. `cost_breakdown` 는 `transport_modes` · `lodging` · `food_items` · `admission_items` · `options` 로 나눠 넣는다. 각 항목의 `verified` 가 `true` 면 `source` 를 반드시 적는다(화면에 초록 점으로 표시됨).
5. `meta.updated_at` / `updated_label` 을 고치고 `meta.update_log` 에 한 줄 남긴다.
6. `build.py` → `run_tests.py` 를 돌린다. 테스트가 합계 계산·필터·복사·에러 0건을 확인한다.

### 값 표기 규칙

- 확인한 값: 숫자 + `verified: true` + `source`
- 확인하지 못한 값: `verified: false` + `note` 에 "추정/가정" 명시. 화면에서는 회색 점으로 구분된다.
- 아예 모르는 값: 숫자를 만들지 말고 `"확인 필요 (전화 000-0000)"` 처럼 적는다.
- 요금이 자주 바뀌는 항목은 `verified_at` 을 30일 이내로 유지한다.

## 이번 데모의 한계

- 예약·결제는 하지 않습니다. 링크는 예약처로 이동만 합니다.
- 요금은 확인일 기준이며, 실제 결제 금액은 날짜·인원·쿠폰에 따라 달라집니다.
- 사진은 넣지 않았습니다(저작권 안전을 위해 원문·블로그 이미지를 가져오지 않는 원칙).
- 5개 코스가 들어 있습니다. 코스가 늘면 홈 검색·필터가 그대로 확장됩니다.

## 원고·출처 원칙

- 모든 블로그 원고는 확인된 사실만으로 새로 썼습니다. 원문 문장을 옮기지 않았고, 사진도 사용하지 않았습니다.
- 각 코스의 출처와 확인일은 앱의 "추천 이유 · 블로그" 탭 하단과 `courses.json` 의 `sources` 에 있습니다.
- 사실(영업시간·요금·주소)은 저작권 보호 대상이 아니지만, **문장과 사진은 보호 대상**입니다. 자동 수집 시 원문 문장이 남지 않도록 반드시 재작성 단계를 거칩니다.
