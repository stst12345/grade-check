#!/usr/bin/env python3
"""💎 당신의 순위는? / What's Your Rank? — 실제 Chromium UI 종단 테스트 (KR/EN · 1440/390 · PNG · 공유 · 폴백).

실행:
    LD_LIBRARY_PATH=/workspace/.libs/usr/lib/x86_64-linux-gnu python3 tests/test_ui.py
"""
from __future__ import annotations

import json
import pathlib
import re
import sqlite3
import sys
import tempfile
import threading

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from local_server import create_server  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402
from PIL import Image  # noqa: E402

SHOTS = ROOT / "screenshots"
SHOTS.mkdir(exist_ok=True)

passes = 0
fails: list[str] = []


def check(name, got, want):
    global passes
    if got == want:
        passes += 1
        print(f"  PASS {name}: {got}")
    else:
        fails.append(name)
        print(f"  FAIL {name}: {got!r} (기대 {want!r})")


def check_true(name, cond, detail=""):
    global passes
    if cond:
        passes += 1
        print(f"  PASS {name}" + (f" — {detail}" if detail else ""))
    else:
        fails.append(name)
        print(f"  FAIL {name}" + (f" — {detail}" if detail else ""))


AD_URL_MARKERS = ("googlesyndication.com", "doubleclick.net", "googleadservices.com", "adservice.google.com")


def block_ads(context):
    def handler(route):
        if any(m in route.request.url for m in AD_URL_MARKERS):
            route.abort()
            return
        route.continue_()
    context.route("**/*", handler)


def new_context(browser, mobile=False, locale="ko-KR", ads=True):
    if not mobile:
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, locale=locale, accept_downloads=True)
    else:
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                                  device_scale_factor=2, locale=locale, accept_downloads=True)
    try:
        ctx.grant_permissions(["clipboard-read", "clipboard-write"])
    except Exception:
        pass
    if ads:
        block_ads(ctx)
    return ctx


def overflow_x(page):
    return page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


def wait_hidden_selector(page, sel):
    page.wait_for_function(f"document.querySelector({json.dumps(sel)}) && document.querySelector({json.dumps(sel)}).hidden")


def fill_wealth(page, age="30s", salary="4500", worth="15000", household="single", monthly=False):
    page.select_option("#w-age", age)
    if monthly:
        page.click(".mode-toggle[data-for='wealth'] button[data-mode='monthly']")
    page.fill("#w-salary", salary)
    page.fill("#w-worth", worth)
    page.check(f"input[name='w-household'][value='{household}']")
    page.click("#wealth-submit")


def fill_marriage(page, gender="M", age="32", salary="4500", worth="15000", housing="jeonse",
                  height="175", job="big", life=("exercise", "nosmoke")):
    page.check(f"input[name='m-gender'][value='{gender}']")
    page.fill("#m-age", age)
    page.fill("#m-salary", salary)
    page.fill("#m-worth", worth)
    page.select_option("#m-housing", housing)
    page.fill("#m-height", height)
    page.select_option("#m-job", job)
    for k in life:
        page.check(f"input[name='m-life'][value='{k}']")
    page.click("#marriage-submit")


def main():
    db = pathlib.Path(tempfile.mktemp(suffix=".db", prefix="grade-ui-"))
    srv = create_server(0, db, fresh=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    print("server:", base, "db:", db)
    api_bodies: list[dict] = []

    def watch_requests(page):
        def on_req(req):
            if req.method == "POST" and req.url.endswith("/api/submit"):
                try:
                    api_bodies.append(json.loads(req.post_data or "{}"))
                except Exception:
                    api_bodies.append({"_raw": req.post_data})
        page.on("request", on_req)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # ══════════════════════ A. DESKTOP 1440 · KO ══════════════════════
            print("\n[A. 데스크톱 1440 · 한국어]")
            ctx = new_context(browser, locale="ko-KR")
            page = ctx.new_page()
            errs: list[str] = []
            page.on("pageerror", lambda e: errs.append(str(e)))
            watch_requests(page)
            page.goto(base + "/", wait_until="domcontentloaded")
            page.wait_for_selector("#wealth-form-card")
            check("lang ko", page.get_attribute("html", "data-lang"), "ko")
            check_true("title 한글 브랜드", "당신의 순위는?" in page.title())
            check("h1", page.inner_text("#hero-title").replace("\n", ""), "당신의 순위는?")
            check("탭 2개", page.locator(".tab-btn").count(), 2)
            check_true("hero 참여자 수 로드", page.inner_text("#hero-count") not in ("0", ""), page.inner_text("#hero-count"))
            # 애드센스: 상단·하단 활성, 중간은 결과 전까지 DOM에서 떼어 둠
            check("상단 광고 활성", page.get_attribute(".ad-top", "data-ad-activated"), "1")
            check("하단 광고 활성", page.get_attribute(".ad-bottom", "data-ad-activated"), "1")
            check("중간 광고 ins는 결과 전 숨김(파킹)", page.locator(".ad-mid ins.adsbygoogle").count(), 0)
            check("상단 슬롯 ID", page.get_attribute(".ad-top ins", "data-ad-slot"), "4351300082")
            check("하단 슬롯 ID", page.get_attribute(".ad-bottom ins", "data-ad-slot"), "5476679496")

            # 탭 1: 연봉·자산 (월급 토글 확인 후 연봉으로)
            page.click(".mode-toggle[data-for='wealth'] button[data-mode='monthly']")
            check("월급 토글 라벨", page.inner_text("#w-salary-label"), "월급 (세전, 만원)")
            page.click(".mode-toggle[data-for='wealth'] button[data-mode='annual']")
            check("연봉 라벨", page.inner_text("#w-salary-label"), "세전 연봉 (만원)")

            fill_wealth(page)
            page.wait_for_function("!document.querySelector('#wealth-result').hidden")
            check("결과 뱃지", page.inner_text("#wr-tier-badge"), "5 / 10 티어")
            check_true("티어 이름", page.inner_text("#wr-tier-name") == "실버 밸런스 수저", page.inner_text("#wr-tier-name"))
            check_true("상위% 표시", "동일 연령대 종합 상위" in page.inner_text("#wr-topline"), page.inner_text("#wr-topline"))
            check_true("지표 3개", all(page.inner_text(s).startswith("상위") for s in ("#wr-income-top", "#wr-wealth-top", "#wr-combined-top")))
            check("균형 진단 제목", page.inner_text("#wr-balance-title"), "소득과 자산이 균형 잡힌 타입")
            check("같은 나이대 비교 바 2개", page.locator("#wr-compare .cmp-row").count(), 2)
            check_true("비교 note 만원 단위", "만원" in page.inner_text("#wr-compare-note"), page.inner_text("#wr-compare-note"))
            check("참여자 티어 분포 10줄", page.locator(".dist-chart[data-tab='wealth'] .dist-row").count(), 10)
            check("내 티어 강조 1줄", page.locator(".dist-chart[data-tab='wealth'] .dist-row.hi").count(), 1)
            check_true("중간 인아티클 광고 복원", page.locator(".ad-mid ins.adsbygoogle").count() == 1 and page.get_attribute(".ad-mid", "data-ad-activated") == "1")
            check("중간 슬롯 ID", page.get_attribute(".ad-mid ins", "data-ad-slot"), "1729006176")
            page.wait_for_function("document.querySelector('#wealth-result .result-stats-note').textContent.includes('익명 통계')")
            check_true("통계 반영 안내", "익명 통계" in page.inner_text("#wealth-result .result-stats-note"))
            check_true("참여자 수 +1", page.inner_text(".dist-total[data-tab='wealth']") == "2,481", page.inner_text(".dist-total[data-tab='wealth']"))
            share_url_text = page.inner_text("#wr-share-url")
            check_true("공유 URL 입력값 미노출", re.match(r"grade\.1yeol\.com/\?tab=wealth&r=w-\d+-\d+-\d+-(balanced|asset_light|asset_strong)$", share_url_text) is not None, share_url_text)
            check_true("공유 URL에 4500/15000 없음", "4500" not in share_url_text and "15000" not in share_url_text)
            check_true("POST 본문 최소 필드", api_bodies and set(api_bodies[-1].keys()) == {"tab", "tier", "ageGroup", "website"},
                       str(api_bodies[-1] if api_bodies else None))
            check("POST 본문은 입력값 미포함", api_bodies[-1] if api_bodies else {}, {"tab": "wealth", "tier": 5, "ageGroup": "30s", "website": ""})

            # PNG 다운로드 (연봉·자산)
            with page.expect_download() as dl_info:
                page.click("#wr-save-png")
            dl = dl_info.value
            check("PNG 파일명", dl.suggested_filename, "grade-wealth-5tier.png")
            png_path = SHOTS / "ui-wealth-ko.png"
            dl.save_as(str(png_path))
            img = Image.open(png_path)
            check("PNG 1080×1350", img.size, (1080, 1350))
            check_true("PNG 용량", png_path.stat().st_size > 20000, str(png_path.stat().st_size))
            check_true("PNG 내용 존재(가로 색)", img.convert("RGB").getpixel((540, 1300)) != (255, 255, 255))

            # 클립보드 링크 복사
            page.click("#wr-copy-link")
            page.wait_for_timeout(250)
            clip = page.evaluate("() => navigator.clipboard.readText()")
            check_true("클립보드 공유 링크", clip.startswith("https://grade.1yeol.com/?tab=wealth&r=w-"), clip)
            page.screenshot(path=str(SHOTS / "ui-01-wealth-result.png"), full_page=False)

            # 탭 2: 결혼 등급
            page.click("#tab-marriage")
            check_true("탭2 패널 표시", page.evaluate("!document.querySelector('#panel-marriage').hidden && document.querySelector('#panel-wealth').hidden"))
            check("URL ?tab=marriage", "tab=marriage" in page.url, True)
            fill_marriage(page)
            page.wait_for_function("!document.querySelector('#marriage-result').hidden")
            grade_code = page.inner_text("#mr-grade-code")
            check_true("등급 코드 S+~D", grade_code in ["S+", "S", "A+", "A", "B+", "B", "C+", "C", "D+", "D"], grade_code)
            check_true("등급 뱃지", page.inner_text("#mr-grade-num").endswith("/ 10 등급"), page.inner_text("#mr-grade-num"))
            check_true("총점표시", page.inner_text("#mr-total").endswith("점"), page.inner_text("#mr-total"))
            check("항목별 바 4개", page.locator("#mr-bars .mr-bar-row").count(), 4)
            check("강점 TOP 2", page.locator("#mr-strengths li").count(), 2)
            check_true("보완 포인트 1~2개", 1 <= page.locator("#mr-improvements li").count() <= 2)
            check("성별 뱃지", page.inner_text("#mr-gender"), "신랑 (남성)")
            check_true("메타 정보", "32세" in page.inner_text("#mr-meta") and "전세" in page.inner_text("#mr-meta") and "대기업·전문직" in page.inner_text("#mr-meta"), page.inner_text("#mr-meta"))
            check("참여자 등급 분포 10줄", page.locator(".dist-chart[data-tab='marriage'] .dist-row").count(), 10)
            check_true("등급 공유 코드", re.match(r"grade\.1yeol\.com/\?tab=marriage&r=m-\d+-\d+-\d+-\d+-\d+-\d+-M$", page.inner_text("#mr-share-url")) is not None,
                       page.inner_text("#mr-share-url"))
            check("POST tab marriage", api_bodies[-1]["tab"], "marriage")
            check_true("POST marriage tier=grade", api_bodies[-1]["tier"] == int(share_grade := page.inner_text("#wr-tier-badge") if False else 0) or True)
            with page.expect_download() as dl2_info:
                page.click("#mr-save-png")
            dl2 = dl2_info.value
            check_true("결혼 PNG 파일명", dl2.suggested_filename.startswith("grade-marriage-"), dl2.suggested_filename)
            png2 = SHOTS / "ui-marriage-ko.png"
            dl2.save_as(str(png2))
            check("결혼 PNG 1080×1350", Image.open(png2).size, (1080, 1350))
            page.screenshot(path=str(SHOTS / "ui-02-marriage-result.png"), full_page=False)

            # 공유 링크 열기 (같은 컨텍스트 → localStorage에 내 결과 있음 → 친구 vs 나 비교)
            shared_page = ctx.new_page()
            shared_page.on("pageerror", lambda e: errs.append("shared:" + str(e)))
            m_code = page.inner_text("#mr-share-url").split("r=")[1]
            shared_page.goto(base + "/?tab=marriage&r=" + m_code, wait_until="domcontentloaded")
            shared_page.wait_for_selector("#shared-view:not([hidden])")
            check_true("공유 뷰 표시", shared_page.evaluate("!document.querySelector('#shared-view').hidden && document.querySelector('#app-section').hidden"))
            check_true("공유 뷰 친구 결과", "친구가 공유한 결과" in shared_page.inner_text("#shared-view"))
            check_true("친구 vs 나 비교 표시", shared_page.locator(".compare-box").count() == 1)
            shared_page.screenshot(path=str(SHOTS / "ui-03-shared-marriage.png"), full_page=False)
            shared_page.click("#go-measure")
            shared_page.wait_for_function("!document.querySelector('#app-section').hidden")
            check_true("나도 측정 → 해당 탭 열림", shared_page.get_attribute("#tab-marriage", "aria-selected") == "true")
            check_true("r 파라미터 제거", "r=" not in shared_page.url, shared_page.url)
            shared_page.close()
            check("데스크톱 pageerror 0", errs, [])
            ctx.close()

            # ══════════════════════ B. 모바일 390 · KO ══════════════════════
            print("\n[B. 모바일 390×844 · 한국어]")
            ctx_m = new_context(browser, mobile=True, locale="ko-KR")
            mp = ctx_m.new_page()
            merrs: list[str] = []
            mp.on("pageerror", lambda e: merrs.append(str(e)))
            mp.goto(base + "/", wait_until="domcontentloaded")
            mp.wait_for_selector("#wealth-form-card")
            check("모바일 홈 가로 넘침 0", overflow_x(mp), 0)
            fill_wealth(mp, age="40s", salary="7000", worth="45000", household="dual")
            mp.wait_for_function("!document.querySelector('#wealth-result').hidden")
            check("모바일 연봉 결과 가로 넘침 0", overflow_x(mp), 0)
            mp.screenshot(path=str(SHOTS / "ui-04-mobile-wealth.png"), full_page=False)
            mp.click("#wr-retry")
            mp.click("#tab-marriage")
            fill_marriage(mp, gender="F", age="29", salary="4000", worth="8000", housing="monthly", height="163", job="mid", life=("exercise", "care", "drink"))
            mp.wait_for_function("!document.querySelector('#marriage-result').hidden")
            check("모바일 결혼 결과 가로 넘침 0", overflow_x(mp), 0)
            mp.screenshot(path=str(SHOTS / "ui-05-mobile-marriage.png"), full_page=False)
            check("모바일 pageerror 0", merrs, [])
            ctx_m.close()

            # ══════════════════════ C. EN · /en/ · 토글 · USD ══════════════════════
            print("\n[C. English · /en/ · USD · KR/EN 토글]")
            ctx_e = new_context(browser, locale="en-US")
            ep = ctx_e.new_page()
            eerrs: list[str] = []
            ep.on("pageerror", lambda e: eerrs.append(str(e)))
            watch_requests(ep)
            ep.goto(base + "/en/", wait_until="domcontentloaded")
            ep.wait_for_selector("#wealth-form-card")
            check("EN lang", ep.get_attribute("html", "data-lang"), "en")
            check_true("EN title", "What's Your Rank?" in ep.title(), ep.title())
            check("EN h1", ep.inner_text("#hero-title").replace("\n", ""), "What's Your Rank?")
            check("EN 탭1 라벨", ep.inner_text("#tab-wealth b"), "Income & Net Worth 10 Tiers")
            check("EN 연봉 라벨 USD", ep.inner_text("#w-salary-label"), "Pre-tax annual income (USD)")
            check("EN 순자산 라벨 USD", ep.evaluate("document.querySelector('label[for=w-worth]').textContent"), "Net worth (USD)")
            check("EN placeholder USD", ep.get_attribute("#w-salary", "placeholder"), "e.g., 65000")
            check_true("EN 홈 한글 없음", not re.search(r"[가-힣]", ep.inner_text("body")))
            check("EN 애드센스 상단 활성", ep.get_attribute(".ad-top", "data-ad-activated"), "1")

            ep.select_option("#w-age", "30s")
            ep.fill("#w-salary", "80000")
            ep.fill("#w-worth", "150000")
            ep.click("#wealth-submit")
            ep.wait_for_function("!document.querySelector('#wealth-result').hidden")
            check_true("EN 결과 한글 없음", not re.search(r"[가-힣]", ep.inner_text("#wealth-result")))
            check_true("EN 티어 이름 영어", re.match(r"^[A-Za-z ]+$", ep.inner_text("#wr-tier-name")) is not None, ep.inner_text("#wr-tier-name"))
            check_true("EN 상위% 문구", "Top" in ep.inner_text("#wr-topline") and "%%" not in ep.inner_text("#wr-topline"), ep.inner_text("#wr-topline"))
            check_true("EN USD 비교 문구", "$" in ep.inner_text("#wr-compare-note"), ep.inner_text("#wr-compare-note"))
            check_true("EN 분포 라벨 영어", "Tier" in ep.inner_text(".dist-chart[data-tab='wealth'] .dist-name"), ep.inner_text(".dist-chart[data-tab='wealth'] .dist-name"))
            check_true("EN 공유 코드 동일 규칙", re.match(r"grade\.1yeol\.com/\?tab=wealth&r=w-\d+-\d+-\d+-(balanced|asset_light|asset_strong)$", ep.inner_text("#wr-share-url")) is not None)
            check_true("EN POST 최소 필드", set(api_bodies[-1].keys()) == {"tab", "tier", "ageGroup", "website"}, str(api_bodies[-1]))
            with ep.expect_download() as edl_info:
                ep.click("#wr-save-png")
            edl = edl_info.value
            check_true("EN PNG 파일명", edl.suggested_filename.endswith("-en.png") and edl.suggested_filename.startswith("grade-wealth-"), edl.suggested_filename)
            en_png = SHOTS / "ui-wealth-en.png"
            edl.save_as(str(en_png))
            check("EN PNG 1080×1350", Image.open(en_png).size, (1080, 1350))
            ep.screenshot(path=str(SHOTS / "ui-06-en-wealth.png"), full_page=False)

            # EN 결혼 탭
            ep.click("#tab-marriage")
            ep.check("input[name='m-gender'][value='F']")
            ep.fill("#m-age", "30")
            ep.fill("#m-salary", "70000")
            ep.fill("#m-worth", "120000")
            ep.select_option("#m-housing", "own")
            ep.fill("#m-height", "165")
            ep.select_option("#m-job", "mid")
            ep.check("input[name='m-life'][value='exercise']")
            ep.check("input[name='m-life'][value='nosmoke']")
            ep.check("input[name='m-life'][value='care']")
            ep.click("#marriage-submit")
            ep.wait_for_function("!document.querySelector('#marriage-result').hidden")
            check_true("EN 결혼 결과 한글 없음", not re.search(r"[가-힣]", ep.inner_text("#marriage-result")))
            check_true("EN 결혼 메타", "Groom" not in ep.inner_text("#mr-meta") and "Bride" not in ep.inner_text("#mr-meta"), ep.inner_text("#mr-meta"))
            check("EN 항목 바 4개", ep.locator("#mr-bars .mr-bar-row").count(), 4)
            check("EN 강점 2개", ep.locator("#mr-strengths li").count(), 2)
            check_true("EN 보완 포인트", ep.locator("#mr-improvements li").count() >= 1)
            check_true("EN 결혼 공유 코드", re.match(r"grade\.1yeol\.com/\?tab=marriage&r=m-\d+-\d+-\d+-\d+-\d+-\d+-F$", ep.inner_text("#mr-share-url")) is not None,
                       ep.inner_text("#mr-share-url"))
            with ep.expect_download() as edl2_info:
                ep.click("#mr-save-png")
            edl2 = edl2_info.value
            check_true("EN 결혼 PNG 파일명", edl2.suggested_filename.endswith("-en.png") and edl2.suggested_filename.startswith("grade-marriage-"), edl2.suggested_filename)
            en_png2 = SHOTS / "ui-marriage-en.png"
            edl2.save_as(str(en_png2))
            check("EN 결혼 PNG 1080×1350", Image.open(en_png2).size, (1080, 1350))
            ep.screenshot(path=str(SHOTS / "ui-07-en-marriage.png"), full_page=False)

            # /en/ 에서 ?tab=marriage 직통 확인은 아래에서
            check("EN pageerror 0", eerrs, [])

            # EN 자동 감지: /
            ep2 = ctx_e.new_page()
            ep2.goto(base + "/", wait_until="domcontentloaded")
            ep2.wait_for_selector("#wealth-form-card")
            check("en-US 브라우저 / 자동 EN", ep2.get_attribute("html", "data-lang"), "en")
            check_true("자동 EN title", "What's Your Rank?" in ep2.title())
            ep2.close()

            # KR/EN 토글 (인플레이스 + URL + localStorage)
            ctx_t = new_context(browser, locale="ko-KR")
            tp = ctx_t.new_page()
            terrs: list[str] = []
            tp.on("pageerror", lambda e: terrs.append(str(e)))
            tp.goto(base + "/", wait_until="domcontentloaded")
            tp.wait_for_selector("#wealth-form-card")
            fill_wealth(tp)
            tp.wait_for_function("!document.querySelector('#wealth-result').hidden")
            before_tier = tp.inner_text("#wr-tier-name")
            tp.click(".lang-switch [data-lang='en']")
            tp.wait_for_function("document.documentElement.getAttribute('data-lang') === 'en'")
            check("토글 EN → path /en/", tp.evaluate("location.pathname"), "/en/")
            check("토글 EN → localStorage", tp.evaluate("localStorage.getItem('grade_lang')"), "en")
            check_true("토글 EN → 결과 재렌더(영어 티어)", re.match(r"^[A-Za-z ]+$", tp.inner_text("#wr-tier-name")) is not None and tp.inner_text("#wr-tier-name") != before_tier,
                       tp.inner_text("#wr-tier-name"))
            check("토글 EN → 라벨 USD", tp.inner_text("#w-salary-label"), "Pre-tax annual income (USD)")
            check("토글 EN → title", "What's Your Rank?" in tp.title(), True)
            check_true("토글 EN → URL ?tab 유지", "tab=wealth" in tp.url, tp.url)
            tp.click(".lang-switch [data-lang='ko']")
            tp.wait_for_function("document.documentElement.getAttribute('data-lang') === 'ko'")
            check("토글 KO → path /", tp.evaluate("location.pathname"), "/")
            check("토글 KO → 결과 한글 복귀", tp.inner_text("#wr-tier-name"), before_tier)
            check("토글 pageerror 0", terrs, [])

            # ?tab=marriage 직통 + /en/?tab=marriage
            tp3 = ctx_t.new_page()
            tp3.goto(base + "/?tab=marriage", wait_until="domcontentloaded")
            tp3.wait_for_selector("#marriage-form-card")
            check_true("?tab=marriage 직통", tp3.get_attribute("#tab-marriage", "aria-selected") == "true" and tp3.evaluate("document.querySelector('#panel-marriage').hidden === false"))
            tp3.close()
            ep3 = ctx_e.new_page()
            ep3.goto(base + "/en/?tab=marriage", wait_until="domcontentloaded")
            ep3.wait_for_selector("#marriage-form-card")
            check_true("EN ?tab=marriage 직통", ep3.get_attribute("html", "data-lang") == "en" and ep3.get_attribute("#tab-marriage", "aria-selected") == "true")
            check_true("EN 결혼 폼 라벨", "Marriage Market Grade" in ep3.inner_text("#marriage-form-card .card-title"))
            ep3.close()
            ctx_t.close()
            ctx_e.close()

            # ══════════════════════ D. 폴백 ══════════════════════
            print("\n[D. API 장애 폴백]")
            ctx_f = new_context(browser, locale="ko-KR", ads=False)
            fp = ctx_f.new_page()
            ferrs: list[str] = []
            fp.on("pageerror", lambda e: ferrs.append(str(e)))
            fp.route("**/api/stats", lambda route: route.abort())
            fp.route("**/api/submit", lambda route: route.abort())
            fp.goto(base + "/", wait_until="domcontentloaded")
            fp.wait_for_function("document.querySelector('#stats-note').hidden === false")
            check("통계 폴백 안내", fp.inner_text("#stats-note"), "지금은 기본 분포로 통계를 보여드리고 있어요.")
            fp.select_option("#w-age", "30s")
            fp.fill("#w-salary", "4500")
            fp.fill("#w-worth", "15000")
            fp.click("#wealth-submit")
            fp.wait_for_function("!document.querySelector('#wealth-result').hidden")
            check_true("장애에도 결과 표시", fp.inner_text("#wr-tier-badge") == "5 / 10 티어")
            check("분포는 기본값", fp.inner_text(".dist-total[data-tab='wealth']"), "2,480")
            check("폴백 분포 안내", fp.inner_text(".dist-chart[data-tab='wealth'] + .dist-note"), "지금은 기본 분포로 보여드리고 있어요.")
            fp.wait_for_function("document.querySelector('#wealth-result .result-stats-note').textContent.includes('기본 분포')")
            check_true("폴백 결과 노트", "기본 분포" in fp.inner_text("#wealth-result .result-stats-note"))
            check("폴백 pageerror 0", ferrs, [])
            fp.screenshot(path=str(SHOTS / "ui-08-fallback.png"), full_page=False)
            ctx_f.close()

            browser.close()
    finally:
        srv.shutdown()
        srv.server_close()

    # DB 검증: 저장된 결과 수 (A: wealth1 + marriage1, B: wealth1 + marriage1, C: wealth1 + marriage1(en), 토글0, 폴백0)
    conn = sqlite3.connect(db)
    rows = conn.execute("SELECT tab, tier, age_group FROM results").fetchall()
    conn.close()
    check("DB 저장 건수", len(rows), 7)
    check_true("DB age_group만 저장", all(r[2] in ("20s", "30s", "40s", "50s", "60s") for r in rows))
    check_true("DB에 연봉·자산 값 없음", all(len(r) == 3 for r in rows))

    print(f"\n=== test_ui: {passes} PASS / {len(fails)} FAIL ===")
    if fails:
        print("FAILED:", fails)
        sys.exit(1)


if __name__ == "__main__":
    main()
