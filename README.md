# 원스톱 여행 가이드북 (데모 v0.1)

여행 블로그 글과 앱이 **하나의 데이터 파일**에서 함께 나오는 구조를 보여 주는 웹 데모입니다.
이번 버전은 실제로 확인한 55개 코스(국내 여행 11 · 국외 여행 15 · 프라이빗 캠핑 9 · 아이와 함께 10 · 케이블카 10)로 채웠습니다.

- 국내 여행: 강릉 겨울바다 · 경주 천년야경 · 전주 한옥마을·남부시장 · 여수 밤바다·오동도 · 속초·양양 동해바다 · 부산 해운대·광안리 · 통영 동피랑·케이블카 · 담양 죽녹원·소쇄원 · **제주 성산일출봉·우도** · **안동 하회마을·병산서원** · **순천만습지·낙안읍성**
- 국외 여행: **도쿄 시부야·아사쿠사·긴자** · **오사카·교토 도톤보리·기요미즈데라** · **후쿠오카·유후인 온천** · **타이베이·지우펀** · **다낭·호이안 바나힐** · **방콕 왕궁·짜뚜짝** · **싱가포르 마리나베이** · **홍콩 피크·침사추이** · **나트랑 빈원더스** · **파리 에펠탑·루브르·몽마르트르** · **삿포로·오타루 설경** · **치앙마이 올드타운** · **발리 우붓·스미냑** · **세부 막탄·호핑** · **런던 대영박물관·타워브리지**
- 프라이빗 캠핑: 포천 몽롱한 노을 · 합천 황매산 문워크 · 가평 스테이지 캠핑앤풀빌라 · 양평 아늑캠핑장 · 태안 스테이태안 · 홍천 방주캠핑장 · 남해 해울림 캠핑장 · **평창 자연속쉼표** · **단양 스텔라캠프**
- 아이와 함께: **용인 에버랜드·한국민속촌** · **춘천 레고랜드·애니메이션박물관** · **서천 국립생태원·군산 근대역사박물관** · **대전 국립중앙과학관·오월드** · **평창 대관령 양떼목장·발왕산** · **잠실 롯데월드·코엑스 아쿠아리움** · **영종도 인스파이어** · **공주·부여 백제문화단지** · **고성 상족암·사천 바다케이블카** · **파주 헤이리·퍼스트가든**
- 케이블카: **춘천 삼악산 호수케이블카·스카이워크** · **제부도 서해랑 해상케이블카** · **제천 청풍호반 케이블카·비봉산** · **설악산 권금성 케이블카** · **삼척 해상케이블카·추암** · **목포 해상케이블카·유달산** · **부산 송도 해상케이블카** · **밀양 얼음골 케이블카** · **완주 대둔산 케이블카·금강구름다리** · **해남 두륜산 케이블카·땅끝마을**

- 홈: 상단 탭 **전체 · 국내 여행 · 국외 여행 · 프라이빗 캠핑 · 아이와 함께 · 케이블카** · 검색 · 마지막 업데이트 배지
- 국외 코스는 항공·환율이 들어가 이동수단이 **대중교통(항공+전철)** / **공항버스·택시** 두 가지로 나뉩니다. 국내·캠핑·아이와 함께·케이블카 코스의 대중교통/자차 계산은 그대로입니다.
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

## 홈 화면 설치(PWA) — 폰에서 앱처럼 쓰기

배포 주소: **https://fs201fs-png.github.io/travel-guide/**

`manifest.webmanifest` · `sw.js` · `icons/` 가 함께 배포되어, 주소창 없는 **전체 화면(standalone)** 앱으로 설치됩니다.

- **삼성 인터넷**: 주소창 옆 ⋮ 메뉴 → **"앱 설치"**(없으면 "홈 화면에 추가") → 설치
- **크롬**: 우상단 ⋮ → **"앱 설치"** 또는 **"홈 화면에 추가"**
- 설치하면 홈 화면에 나침반 아이콘이 생기고, 열면 주소창·탭 없이 가이드북만 뜨는니다.
- 한 번 연 코스는 **오프라인에서도** 열립니다(서비스 워커가 마지막 화면을 보관).

| 파일 | 역할 |
|---|---|
| `manifest.webmanifest` | 앱 이름·아이콘·시작 URL·standalone 설정 |
| `sw.js` | 서비스 워커 — 네트워크 우선, 끊기면 캐시로 폴백 |
| `icons/icon-192.png` · `icon-512.png` | 홈 화면 아이콘 (나침반 배지) |
| `icons/icon-512-maskable.png` | 안드로이드 적응형 아이콘 (안전 영역 80%) |
| `icons/apple-touch-icon.png` | iOS 홈 화면용 180px |

아이콘은 `scripts/make_icons.py` 로 다시 그립니다(색·모양은 #0f766e / #f7f5ef 테마에 맞춰져 있음).

> **화면을 고친 뒤** 설치된 앱에서 바로 반영되지 않으면, `sw.js` 의 `CACHE_VERSION` 을 `travel-guide-v6` 처럼 올려 다시 배포하세요. 앱을 지우고 다시 설치해도 됩니다.
> 현재 버전은 `travel-guide-v6` (전국 케이블카 10개 추가해 55개)입니다.

## 파일 구조

```
travel-guide/
├── index.html                  # 빌드 결과물 (단일 파일 데모, 직접 수정하지 않음)
├── manifest.webmanifest        # PWA 앱 정보(이름·아이콘·standalone)
├── sw.js                       # PWA 서비스 워커(오프라인 폴백)
├── icons/                      # PWA 아이콘 4종 (make_icons.py 생성물)
├── data/
│   └── courses.json            # ★ 원본 데이터 (코스 55개 = 국내 11 · 국외 15 · 캠핑 9 · 아이와 함께 10 · 케이블카 10)
│   └── batch-*.json            # 코스 조사 결과 배치(병합 전 원본, 참고용)
├── src/
│   └── index.template.html     # 화면 템플릿 (여기에 데이터를 심어 index.html 생성)
├── scripts/
│   ├── build.py                # courses.json → index.html 빌드
│   ├── make_icons.py           # 나침반 아이콘 PNG 생성
│   ├── deploy_pages.sh         # GitHub Pages 배포 (main + gh-pages)
│   ├── validate_batch.py       # 배치 파일 검증 + 병합 결과 대조
│   ├── verify_live_35.py       # 배포본의 코스 35개 시점 검증(이전 버전용, 참고)
│   └── verify_pwa_live.py      # 배포본 설치 가능성 검사
├── tests/
│   └── run_tests.py            # Playwright 자동 검증 + 스크린샷
├── screenshots/                # 검증 실행에서 생성된 화면 캡처
└── README.md
```

### 배포

```bash
bash travel-guide/scripts/deploy_pages.sh
```

`index.html` · `data/courses.json` · `manifest.webmanifest` · `sw.js` · `icons/` · `README.md` · `.nojekyll` 을 `.tmp/gh-travel-guide` 에 모아 커밋하고 `fs201fs-png/travel-guide` 의 `main` 과 `gh-pages` 에 올린 뒤, 배포 URL 에서 여섯 가지 파일이 모두 HTTP 200 인지 확인합니다.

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
   `id, title, category(domestic|overseas|private-camping|kids|cablecar), region, season, duration, private_badge(캠핑만), why_recommend, blog_draft, itinerary, cost_breakdown, booking_links, verified_at, sources`
   - 배열 순서가 홈 목록 순서입니다. **국내 여행 → 국외 여행 → 프라이빗 캠핑 → 아이와 함께 → 케이블카** 순으로 묶어 둔다.
   - 아이와 함께 코스는 `category_label` 을 `"아이와 함께"`, `private_badge` 를 `null` 로 둔다. 상단 탭에 자동으로 나타난다.
   - 케이블카 코스는 `category_label` 을 `"케이블카"`, `private_badge` 를 `null` 로 둔다. 상단 탭에 자동으로 나타난다.
   - 국외 코스는 `category_label` 을 `"국외 여행"` 으로 넣고, `transport_modes` 를 `transit`(항공+전철) / `car`(공항버스·택시) 두 가지로 만든다. 금액은 원화로 환산하고 `warnings` 에 환율 고시 시각을 남긴다.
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
- 55개 코스가 들어 있습니다(국내 11 · 국외 15 · 프라이빗 캠핑 9 · 아이와 함께 10 · 케이블카 10). 코스가 늘면 홈 검색·필터가 그대로 확장됩니다.
- 국외 코스의 항공·숙박은 조회 시점 가격이라 날짜에 따라 크게 달라집니다. 견적은 ±20% 범위로 보세요.

## 원고·출처 원칙

- 모든 블로그 원고는 확인된 사실만으로 새로 썼습니다. 원문 문장을 옮기지 않았고, 사진도 사용하지 않았습니다.
- 각 코스의 출처와 확인일은 앱의 "추천 이유 · 블로그" 탭 하단과 `courses.json` 의 `sources` 에 있습니다.
- 사실(영업시간·요금·주소)은 저작권 보호 대상이 아니지만, **문장과 사진은 보호 대상**입니다. 자동 수집 시 원문 문장이 남지 않도록 반드시 재작성 단계를 거칩니다.
