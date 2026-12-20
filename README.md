# 💎 당신의 순위는? / What's Your Rank? (`grade.1yeol.com`)

내 연봉·순자산이 같은 나이대에서 상위 몇 %인지 **10단계 티어**로 알려주고, **결혼 시장 신랑·신부 등급(S+~D)** 을 재미로 측정하는 무료 웹 도구.
한국어(KR)는 통계청·국세청 공개 통계와 `만원/억원` 단위, English(EN)는 미국 Census CPS·Federal Reserve SCF 통계와 `USD($)` 단위를 사용합니다.

- 라이브: https://grade.1yeol.com · English: https://grade.1yeol.com/en/
- 저장소: https://github.com/stst12345/grade-check
- 스택: 정적 HTML/CSS/JS + Cloudflare Pages Functions(`/api/*`) + Cloudflare D1(무료 한도)
- 게시자: `ca-pub-3132562341790872` · 전용 광고 슬롯 3개(상단 디스플레이 `4351300082` / 중간 인아티클 `1729006176` / 하단 멀티플렉스 `5476679496`)

## 핵심 원칙

- **브라우저 전용 계산(개인정보 서버 전송 0%)**: 나이·연봉·순자산·주거·키·직군·라이프스타일 등 입력값은 브라우저 메모리에서만 계산하며 서버로 보내지 않습니다.
- **서버 저장 최소화**: D1 `results` 행에는 `tab`, `tier`, `age_group`, `created_at`만 저장합니다(속도 제한용 IP SHA-256 해시는 별도 `rate_events`).
- **정책 안전**: 사람을 비하하는 표현 없이 유쾌한 10단계 티어(로열 다이아 수저 ~ 워밍업 씨앗 티어)와 "재미·자기점검용 결혼 시장 종합 지수 1~10등급"으로 구성합니다.

## 기능

1. **탭 1 · 💼 내 연봉·자산 10티어** — 나이대·세전 연봉(연봉/월급 토글)·순자산·가구 형태(1인/맞벌이) → 같은 연령대 상위 %, 10단계 티어, 소득 vs 자산 균형 진단, 같은 나이대 평균 비교 바, 참여자 티어 분포.
2. **탭 2 · 💍 결혼 시장 등급 측정기** — 성별·나이·연봉·순자산·주거(자가/전세/월세/부모님)·키·직군/안정성·라이프스타일 체크 → 1~10등급(S+~D), 항목별 점수 막대(경제력 35 · 주거 15 · 연령/안정성 25 · 라이프 25), 강점 TOP 2 & 보완 포인트.
3. **공유·바이럴** — `<canvas>` 1080×1350 결과 카드 PNG 저장, 공유 링크 복사(`?tab=…&r=…`, 입력값 없이 티어/등급 요약만), 친구와 비교하기(공유 링크 + 내 결과 비교).
4. **KR / EN** — `navigator.language` 자동 감지 · 상단 `KR / EN` 토글(`localStorage grade_lang`) · 정적 `/en/` 페이지 · `hreflang` · EN은 USD와 US Census/SCF 통계.
5. **익명 실시간 통계** — Cloudflare D1(`grade-check-db`) 기준 분포 + 실시간 누적, 장애 시 내장 `defaultStats` 폴백.
6. **SEO·법적** — `privacy`·`/en/privacy`, `robots.txt`, `sitemap.xml`(4 URL), `ads.txt`, `og-image.png`(1200×630), `404.html`, JSON-LD(`WebApplication` + `FAQPage`).

## 구조

```
data/site_data.json          # 단일 원본: 한국/미국 통계, 티어·결혼 등급 정의, 시드, i18n(ko/en), 애드센스 슬롯
tools/build_static.py        # public/data.js · seed.sql · sitemap.xml 생성
tools/build_en.py            # public/en/index.html 정적 영어 페이지 생성
tools/make_og.py             # og-image.png (1200×630) 생성
public/                      # Cloudflare Pages 출력 디렉터리 (index.html, en/index.html, en/privacy.html, app.js, i18n.js ...)
functions/api/[[path]].js    # Pages Functions API: /api/health · /api/config · /api/stats · /api/submit
local_server.py              # 로컬 SQLite D1 에뮬레이션 + 동일 API 계약 서버
schema.sql / seed.sql        # D1 스키마 · 기준 분포 시드
tests/                       # core_ref.py · test_core.py · test_functions_js.py · test_i18n.py · test_api.py · test_ui.py
```

## 계산 규칙

- **연봉(한국)**: 국세청 「근로소득 백분위(천분위) 자료」 2024년 귀속(중위 3,387만원 등)을 연령대별 평균 총급여 격차로 스케일한 추정 곡선. 맞벌이는 「2026년 가계금융복지조사」 가구소득 분포를 연령대 중앙값으로 스케일.
- **순자산(한국)**: 국가데이터처·한국은행·금융감독원 「2026년 가계금융복지조사」(2026-03-31 기준) 순자산 분위 경계(P10~P90)와 연령대별 중앙값·1인/2인 가구 중앙값을 반영. 상위 10% 위는 P90 위를 로그 곡선(tailAlpha 1.32)으로 추정.
- **연봉(EN)**: U.S. Census CPS ASEC 2025(2024 소득, P60-286) full-time year-round 중위소득 $63,360 및 연령대 중위 스케일. **순자산(EN)**: Federal Reserve SCF 2022(중위 $192,900, P25~P90)와 연령대 중위(under 35 $39,000 … 65+ $404,000).
- **티어**: 종합 상위 %(연봉 50% + 순자산 50%) → 상위 1% 이내 10티어(로열 다이아) … 상위 90% 초과 1티어(워밍업 씨앗).
- **결혼 등급**: 경제력 35(연봉 순위 20 + 순자산 순위 15) + 주거 15 + 연령·안정성 25(나이 15 + 직군 10) + 라이프 25(자기관리 5개×4 + 키 가점 최대 5) = 100점 → S+~D. 성별 차별 기준 없음.

## 테스트

```
python3 tests/test_core.py
python3 tests/test_functions_js.py
python3 tests/test_i18n.py
python3 tests/test_api.py
LD_LIBRARY_PATH=/workspace/.libs/usr/lib/x86_64-linux-gnu python3 tests/test_ui.py
```
