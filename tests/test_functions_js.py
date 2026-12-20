#!/usr/bin/env python3
"""💎 당신의 순위는? — Cloudflare Functions JS · 프론트엔드 코어 JS · 정적 패리티 검사 (QuickJS).

실행: python3 tests/test_functions_js.py
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

import quickjs

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))

import core_ref as PY  # noqa: E402
import build_static  # noqa: E402
import build_en  # noqa: E402

passes = 0
fails: list[str] = []


def check(name, got, want):
    global passes
    if got == want:
        passes += 1
    else:
        fails.append(name)
        print(f"  FAIL {name}: {got!r} (기대 {want!r})")


def check_true(name, cond, detail=""):
    global passes
    if cond:
        passes += 1
    else:
        fails.append(name)
        print(f"  FAIL {name}" + (f" — {detail}" if detail else ""))


def qctx():
    ctx = quickjs.Context()
    ctx.eval("var window = globalThis;")
    return ctx


def strip_exports(src: str) -> str:
    return re.sub(r"^export\s+", "", src, flags=re.M)


def main():
    fn_src = (ROOT / "functions" / "api" / "[[path]].js").read_text(encoding="utf-8")
    app_src = (ROOT / "public" / "app.js").read_text(encoding="utf-8")
    data_src = (ROOT / "public" / "data.js").read_text(encoding="utf-8")
    i18n_src = (ROOT / "public" / "i18n.js").read_text(encoding="utf-8")
    html_ko = (ROOT / "public" / "index.html").read_text(encoding="utf-8")
    html_en = (ROOT / "public" / "en" / "index.html").read_text(encoding="utf-8")
    privacy_ko = (ROOT / "public" / "privacy.html").read_text(encoding="utf-8")
    privacy_en = (ROOT / "public" / "en" / "privacy.html").read_text(encoding="utf-8")
    notfound = (ROOT / "public" / "404.html").read_text(encoding="utf-8")
    robots = (ROOT / "public" / "robots.txt").read_text(encoding="utf-8")
    sitemap = (ROOT / "public" / "sitemap.xml").read_text(encoding="utf-8")
    ads_txt = (ROOT / "public" / "ads.txt").read_text(encoding="utf-8")
    schema = (ROOT / "schema.sql").read_text(encoding="utf-8")
    data = PY.DATA

    print("\n[1. JS 문법 검사 — QuickJS]")
    for name, src in [("data.js", data_src), ("i18n.js", i18n_src), ("app.js", app_src),
                      ("functions/api/[[path]].js", strip_exports(fn_src))]:
        try:
            ctx = qctx()
            if name in ("app.js", "i18n.js"):
                ctx.eval(data_src)
            ctx.eval("(function(){ 'use strict';\n" + src + "\n})")
            check_true(f"{name} 문법", True)
        except Exception as e:  # noqa: BLE001
            check_true(f"{name} 문법", False, str(e)[:200])

    print("\n[2. Functions JS 상수 · 계약 패리티]")
    fctx = qctx()
    fctx.eval(strip_exports(fn_src))
    check("SITE_URL", fctx.eval("SITE_URL"), "https://grade.1yeol.com")
    check("ADSENSE_CLIENT", fctx.eval("ADSENSE_CLIENT"), data["adsense"]["client"])
    check("ADSENSE_ENABLED", fctx.eval("ADSENSE_ENABLED"), True)
    check("ADSENSE_SLOTS top", fctx.eval("ADSENSE_SLOTS.top"), data["adsense"]["slots"]["top"])
    check("ADSENSE_SLOTS mid", fctx.eval("ADSENSE_SLOTS.mid"), data["adsense"]["slots"]["mid"])
    check("ADSENSE_SLOTS bottom", fctx.eval("ADSENSE_SLOTS.bottom"), data["adsense"]["slots"]["bottom"])
    check("TABS", json.loads(fctx.eval("JSON.stringify(TABS)")), ["wealth", "marriage"])
    check("AGE_GROUPS", json.loads(fctx.eval("JSON.stringify(AGE_GROUPS)")), ["20s", "30s", "40s", "50s", "60s"])
    check("RATE_LIMIT_MAX", fctx.eval("RATE_LIMIT_MAX"), 30)
    check("RATE_LIMIT_WINDOW_SEC", fctx.eval("RATE_LIMIT_WINDOW_SEC"), 600)

    # validateSubmit
    vs = lambda js: json.loads(fctx.eval(f"JSON.stringify(validateSubmit({js}))"))
    check("valid wealth", vs('{tab:"wealth",tier:7,ageGroup:"30s"}'), {"tab": "wealth", "tier": 7, "ageGroup": "30s"})
    check("valid marriage", vs('{tab:"marriage",tier:10,ageGroup:"20s"}'), {"tab": "marriage", "tier": 10, "ageGroup": "20s"})
    check("extra fields ignored", vs('{tab:"wealth",tier:5,ageGroup:"40s",annual:9999,netWorth:123}'), {"tab": "wealth", "tier": 5, "ageGroup": "40s"})
    check("bad tab", vs('{tab:"other",tier:5,ageGroup:"30s"}'), None)
    check("tier 0", vs('{tab:"wealth",tier:0,ageGroup:"30s"}'), None)
    check("tier 11", vs('{tab:"wealth",tier:11,ageGroup:"30s"}'), None)
    check("tier float", vs('{tab:"wealth",tier:5.5,ageGroup:"30s"}'), None)
    check("tier string", vs('{tab:"wealth",tier:"5",ageGroup:"30s"}'), None)
    check("bad age", vs('{tab:"wealth",tier:5,ageGroup:"10s"}'), None)
    check("honeypot", vs('{tab:"wealth",tier:5,ageGroup:"30s",website:"spam"}'), {"spam": True})
    check("empty website ok", vs('{tab:"wealth",tier:5,ageGroup:"30s",website:"   "}'), {"tab": "wealth", "tier": 5, "ageGroup": "30s"})
    check("null body", vs('null'), None)

    # buildStats: seed + live rows == defaultStats + live
    seed_js = json.dumps([{"tab": "wealth", "tier": 5, "age_group": "30s", "count": 10},
                          {"tab": "marriage", "tier": 2, "age_group": "20s", "count": 4}])
    live_js = json.dumps([{"tab": "wealth", "tier": 5, "age_group": "30s", "n": 3}])
    bs = json.loads(fctx.eval(f"JSON.stringify(buildStats({seed_js}, {live_js}))"))
    check("buildStats wealth tier5", bs["wealth"]["tiers"]["5"], 13)
    check("buildStats wealth 30s", bs["wealth"]["ages"]["30s"], 13)
    check("buildStats marriage tier2", bs["marriage"]["tiers"]["2"], 4)
    check("buildStats wealth total", bs["wealth"]["total"], 13)
    check("buildStats empty zero", json.loads(fctx.eval("JSON.stringify(buildStats([], []))"))["wealth"]["total"], 0)
    check("python build_stats parity", PY_DATA_check_buildstats(seed_js, live_js), bs)

    print("\n[3. 프론트엔드 코어 JS ↔ Python 전수 패리티]")
    actx = qctx()
    actx.eval(data_src)
    actx.eval(app_src)
    check("GradeCore 노출", actx.eval("typeof window.GradeCore"), "object")

    wealth_cases = []
    for lang in ("ko", "en"):
        for ag in ("20s", "30s", "40s", "50s", "60s"):
            for hh in ("single", "dual"):
                for annual, worth in ([(0, -100), (2000, 3000), (4500, 15000), (8000, 30000), (20000, 100000), (300000, 1000000)] if lang == "ko"
                                      else [(0, -500), (30000, 20000), (60480, 15960), (90000, 135600), (250000, 800000), (5000000, 50000000)]):
                    wealth_cases.append({"lang": lang, "ageGroup": ag, "household": hh, "annual": annual, "netWorth": worth})
    mismatches = 0
    for c in wealth_cases:
        js = json.loads(actx.eval(f"JSON.stringify(GradeCore.computeWealth({json.dumps({'ageGroup': c['ageGroup'], 'household': c['household'], 'annual': c['annual'], 'netWorth': c['netWorth']})}, '{c['lang']}'))"))
        py = PY.compute_wealth(c, c["lang"])
        ok = (js["tier"]["tier"] == py["tierTier"] and abs(js["incomeTop"] - py["incomeTop"]) < 1e-9
              and abs(js["wealthTop"] - py["wealthTop"]) < 1e-9 and abs(js["combinedTop"] - py["combinedTop"]) < 1e-9
              and js["balance"]["key"] == py["balanceKey"] and js["shareCode"] == py["shareCode"])
        if not ok:
            mismatches += 1
            print("   MISMATCH", c, js["tier"]["tier"], py["tierTier"], js["incomeTop"], py["incomeTop"], js["shareCode"], py["shareCode"])
    check(f"wealth JS↔Python 패리티 {len(wealth_cases)}케이스", mismatches, 0)

    marriage_cases = []
    for lang in ("ko", "en"):
        for gender in ("M", "F"):
            for age, height in [(20, 160), (28, 180), (32, 170), (45, 175), (63, 165)]:
                for housing, job, life in [("own", "public", ["exercise", "care", "nosmoke", "drink", "cooking"]),
                                           ("jeonse", "big", ["exercise", "nosmoke"]),
                                           ("monthly", "prep", []),
                                           ("parents", "biz", ["care"])]:
                    annual, worth = (4500, 15000) if lang == "ko" else (70000, 120000)
                    marriage_cases.append({"lang": lang, "gender": gender, "age": age, "annual": annual, "netWorth": worth,
                                           "housing": housing, "height": height, "job": job, "lifestyle": life})
    mm = 0
    for c in marriage_cases:
        inp = {k: c[k] for k in ("gender", "age", "annual", "netWorth", "housing", "height", "job", "lifestyle")}
        js = json.loads(actx.eval(f"JSON.stringify(GradeCore.computeMarriage({json.dumps(inp)}, '{c['lang']}'))"))
        py = PY.compute_marriage(inp, c["lang"])
        ok = (js["grade"]["code"] == py["code"] and abs(js["total"] - py["total"]) < 1e-9 and js["shareCode"] == py["shareCode"]
              and all(js["categories"][i]["pct"] == py["pcts"][k] for i, k in enumerate(["econ", "housing", "stability", "life"])))
        if not ok:
            mm += 1
            if mm <= 3:
                print("   MISMATCH", c["gender"], c["age"], c["housing"], c["job"], js["total"], py["total"], js["shareCode"], py["shareCode"])
    check(f"marriage JS↔Python 패리티 {len(marriage_cases)}케이스", mm, 0)

    # parseShare & format
    js_code = actx.eval("GradeCore.computeWealth({ageGroup:'40s',annual:6500,netWorth:40000,household:'dual'}, 'ko').shareCode")
    parsed = json.loads(actx.eval(f"JSON.stringify(GradeCore.parseShare('{js_code}'))"))
    check("parseShare wealth tab", parsed["tab"], "wealth")
    check("parseShare wealth tier", parsed["tier"]["tier"], int(js_code.split("-")[1]))
    check("parseShare bad code → null", actx.eval("GradeCore.parseShare('x-1-2-3-4')"), None)
    check("parseShare bad tier → null", actx.eval("GradeCore.parseShare('w-11-50-50-balanced')"), None)
    check("parseShare bad balance → null", actx.eval("GradeCore.parseShare('w-5-50-50-unknown')"), None)
    mcode = actx.eval("GradeCore.computeMarriage({gender:'F',age:30,annual:70000,netWorth:120000,housing:'own',height:165,job:'mid',lifestyle:['exercise']}, 'en').shareCode")
    pm = json.loads(actx.eval(f"JSON.stringify(GradeCore.parseShare('{mcode}'))"))
    check("parseShare marriage tab", pm["tab"], "marriage")
    check("parseShare marriage gender", pm["gender"], "F")
    check("parseShare marriage pcts len", len(pm["pcts"]), 4)
    check("formatMoney ko", actx.eval("GradeCore.formatMoney(15000,'ko')"), "1억 5,000만원")
    check("formatMoney en", actx.eval("GradeCore.formatMoney(150000,'en')"), "$150,000")
    check("formatTop", actx.eval("GradeCore.formatTop(0.5)"), "0.5%")
    check("formatTop 2", actx.eval("GradeCore.formatTop(12.4)"), "12%")

    # normalizeStats
    ns = json.loads(actx.eval("JSON.stringify(GradeCore.normalizeStats({wealth:{tiers:{'10':2},ages:{}}}))"))
    check("normalizeStats 깨진 응답 → 기본값 폴백", ns["wealth"]["total"], data["defaultStats"]["wealth"]["total"])
    ns2 = json.loads(actx.eval("JSON.stringify(GradeCore.normalizeStats(null))"))
    check("normalizeStats null → 기본값", ns2["marriage"]["total"], data["defaultStats"]["marriage"]["total"])
    # valid partial stats keep values
    raw = json.dumps(data["defaultStats"])
    ns3 = json.loads(actx.eval(f"JSON.stringify(GradeCore.normalizeStats({raw}))"))
    check("normalizeStats 기본값 그대로", ns3["wealth"]["total"], data["defaultStats"]["wealth"]["total"])

    # i18n: app.js에서 쓰는 t('...') 키가 모두 사전에 존재
    any_keys_ok = True
    for m in re.finditer(r"\bt\('([a-zA-Z0-9_.]+)'", app_src):
        key = m.group(1)
        if key not in data["i18n"]["ko"]:
            any_keys_ok = False
            print("   missing i18n key in app.js:", key)
    check_true("app.js t() 키 모두 존재", any_keys_ok)

    print("\n[4. 정적 HTML · 슬롯 · SEO · 스키마 패리티]")
    for label, html in (("ko", html_ko), ("en", html_en)):
        slots_found = set(re.findall(r'data-ad-slot="(\d+)"', html))
        check(f"{label} 슬롯 3개", slots_found, set(data["adsense"]["slots"].values()))
        check(f"{label} adsbygoogle 로더 1회", html.count("adsbygoogle.js?client=ca-pub-3132562341790872"), 1)
        check(f"{label} adsbygoogle push는 app.js가 처리", "adsbygoogle = window.adsbygoogle" not in html, True)
        check(f"{label} google-adsense-account", html.count('content="ca-pub-3132562341790872"') >= 1, True)
        check(f"{label} hreflang ko", 'hreflang="ko" href="https://grade.1yeol.com/"' in html, True)
        check(f"{label} hreflang en", 'hreflang="en" href="https://grade.1yeol.com/en/"' in html, True)
        check(f"{label} hreflang x-default", 'hreflang="x-default" href="https://grade.1yeol.com/"' in html, True)
        check(f"{label} JSON-LD WebApplication", '"@type": "WebApplication"' in html, True)
        check(f"{label} JSON-LD FAQPage", '"@type": "FAQPage"' in html, True)
        check(f"{label} og-image", 'https://grade.1yeol.com/og-image.png' in html, True)
        check(f"{label} viewport", 'name="viewport"' in html, True)
        check(f"{label} data.js·i18n.js·app.js", all(s in html for s in ('/data.js', '/i18n.js', '/app.js')), True)
        check(f"{label} 탭 2개", html.count('class="tab-btn'), 2)
        check(f"{label} 결과 캔버스 1080×1350", 'width="1080" height="1350"' in html, True)
        check(f"{label} 연관 서비스 3개", all(u in html for u in ("salary.1yeol.com", "tax.1yeol.com", "type.1yeol.com")), True)
        check(f"{label} tab=marriage 직통 링크 로직", "tab') === 'marriage'" in app_src, True)

    ko_i18n = set(re.findall(r'data-i18n="([^"]+)"', html_ko))
    for label, html in (("ko", html_ko), ("en", html_en)):
        keys = set(re.findall(r'data-i18n="([^"]+)"', html))
        missing = [k for k in keys if k not in data["i18n"]["ko"]]
        check(f"{label} data-i18n 키 모두 사전에 존재", missing, [])
        attrs = []
        for spec in re.findall(r'data-i18n-attr="([^"]+)"', html):
            for pair in spec.split(";"):
                if ":" in pair:
                    attrs.append(pair.split(":", 1)[1].strip())
        missing_a = [k for k in attrs if k not in data["i18n"]["ko"]]
        check(f"{label} data-i18n-attr 키 모두 사전에 존재", missing_a, [])
    check("ko/en data-i18n 키 동일", ko_i18n, set(re.findall(r'data-i18n="([^"]+)"', html_en)))

    check("ko title 한글 브랜드", "당신의 순위는?" in html_ko.split("</title>")[0], True)
    check("en title 영문 브랜드", "What's Your Rank?" in html_en.split("</title>")[0], True)
    check("ko lang", '<html lang="ko" data-lang="ko">' in html_ko, True)
    check("en lang", '<html lang="en" data-lang="en">' in html_en, True)
    check("ko canonical", '<link rel="canonical" href="https://grade.1yeol.com/">' in html_ko, True)
    check("en canonical", '<link rel="canonical" href="https://grade.1yeol.com/en/">' in html_en, True)
    check("en 페이지 한글 0", len(re.findall(r"[가-힣]", html_en)), 0)
    check("en/privacy 한글 0", len(re.findall(r"[가-힣]", privacy_en)), 0)
    check("ko privacy → EN 링크", 'href="/en/privacy"' in privacy_ko, True)
    check("en privacy → KO 링크", 'href="/privacy"' in privacy_en, True)
    check("ko privacy 개인정보 문구", "브라우저 메모리에서만" in privacy_ko, True)
    check("en privacy 문구", "never sent to or stored on a server" in privacy_en, True)
    check("404 noindex", 'content="noindex,nofollow"' in notfound, True)
    check("404 한글 브랜드", "당신의 순위는?" in notfound, True)
    check("robots sitemap", "Sitemap: https://grade.1yeol.com/sitemap.xml" in robots, True)
    check("robots api 차단", "Disallow: /api/" in robots, True)
    check("ads.txt", ads_txt.strip(), "google.com, pub-3132562341790872, DIRECT, f08c47fec0942fa0")
    locs = re.findall(r"<loc>([^<]+)</loc>", sitemap)
    check("sitemap 4 URL", locs, ["https://grade.1yeol.com/", "https://grade.1yeol.com/en/",
                                  "https://grade.1yeol.com/privacy", "https://grade.1yeol.com/en/privacy"])
    check("sitemap hreflang ko/en", sitemap.count('hreflang="ko"') == 2 and sitemap.count('hreflang="en"') == 2, True)

    # 스키마: 결과 행에는 4개 컬럼만 + id
    results_block = schema.split("CREATE TABLE IF NOT EXISTS results")[1].split(");")[0]
    for col in ("tab", "tier", "age_group", "created_at"):
        check_true(f"results 컬럼 {col}", col in results_block)
    for bad in ("annual", "net_worth", "salary", "height", "income"):
        check_true(f"results에 {bad} 컬럼 없음", bad not in results_block)

    # data.js / en/index.html 빌드 최신성
    js_gen, sql_gen, sitemap_gen = build_static.build()
    check("data.js 최신", data_src, js_gen)
    check("seed.sql 최신", (ROOT / "seed.sql").read_text(encoding="utf-8"), sql_gen)
    check("sitemap.xml 최신", sitemap, sitemap_gen)
    check("en/index.html 최신", html_en, build_en.build())

    # og-image 1200×630
    try:
        from PIL import Image
        img = Image.open(ROOT / "public" / "og-image.png")
        check("og-image 크기", img.size, (1200, 630))
    except Exception as e:  # noqa: BLE001
        check_true("og-image 읽기", False, str(e))

    print(f"\n=== test_functions_js: {passes} PASS / {len(fails)} FAIL ===")
    if fails:
        print("FAILED:", fails)
        sys.exit(1)


def PY_DATA_check_buildstats(seed_js, live_js):
    import local_server
    seed_rows = [(r["tab"], r["tier"], r["age_group"], r["count"]) for r in json.loads(seed_js)]
    live_rows = [(r["tab"], r["tier"], r["age_group"], r["n"]) for r in json.loads(live_js)]
    return local_server.build_stats(seed_rows, live_rows)


if __name__ == "__main__":
    main()
