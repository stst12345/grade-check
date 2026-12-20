#!/usr/bin/env python3
"""💎 당신의 순위는? / What's Your Rank? — KR/EN 다국어 · 한글 누수 · USD 현지화 검사.

실행: python3 tests/test_i18n.py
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

import core_ref as PY  # noqa: E402
import build_en  # noqa: E402

passes = 0
fails: list[str] = []


def check(name, got, want):
    global passes
    if got == want:
        passes += 1
    else:
        fails.append(name)
        print(f"  FAIL {name}: got {got!r} (want {want!r})")


def check_true(name, cond, detail=""):
    global passes
    if cond:
        passes += 1
    else:
        fails.append(name)
        print(f"  FAIL {name}" + (f" — {detail}" if detail else ""))


def detect(pathname, search="", nav="ko-KR", saved=None):
    data_src = (ROOT / "public" / "data.js").read_text(encoding="utf-8")
    i18n_src = (ROOT / "public" / "i18n.js").read_text(encoding="utf-8")
    ctx = quickjs.Context()
    ctx.eval("var window = globalThis;")
    ctx.eval(data_src)
    ctx.eval(f"""
      var location = {{ pathname: {json.dumps(pathname)}, search: {json.dumps(search)}, hash: '' }};
      var navigator = {{ language: {json.dumps(nav)}, languages: [{json.dumps(nav)}] }};
      var localStorage = {{ getItem: function(k){{ return {json.dumps(saved)}; }}, setItem: function(){{}} }};
      var document = {{
        readyState: 'loading', title: '',
        documentElement: {{ setAttribute: function(){{}}, getAttribute: function(){{ return ''; }} }},
        querySelector: function(){{ return null; }}, querySelectorAll: function(){{ return []; }},
        addEventListener: function(){{}}, dispatchEvent: function(){{}}
      }};
      var URLSearchParams = function(s){{ this._s = String(s||'').replace(/^\?/,''); this.get=function(k){{ var parts=this._s.split('&'); for (var i=0;i<parts.length;i++){{ var kv=parts[i].split('='); if (kv[0]===k) return decodeURIComponent(kv[1]||''); }} return null; }}; this.delete=function(){{}}; this.toString=function(){{ return ''; }}; }};
    """)
    ctx.eval(i18n_src)
    return ctx.eval("window.GradeI18N.getLang()")


def main():
    data = PY.DATA
    ko, en = data["i18n"]["ko"], data["i18n"]["en"]
    html_ko = (ROOT / "public" / "index.html").read_text(encoding="utf-8")
    html_en = (ROOT / "public" / "en" / "index.html").read_text(encoding="utf-8")
    privacy_ko = (ROOT / "public" / "privacy.html").read_text(encoding="utf-8")
    privacy_en = (ROOT / "public" / "en" / "privacy.html").read_text(encoding="utf-8")
    sitemap = (ROOT / "public" / "sitemap.xml").read_text(encoding="utf-8")
    app_src = (ROOT / "public" / "app.js").read_text(encoding="utf-8")
    i18n_js = (ROOT / "public" / "i18n.js").read_text(encoding="utf-8")

    print("\n[1. 사전 무결성]")
    check("i18n ko/en 키 수 동일", len(ko), len(en))
    check("i18n ko/en 키 집합 동일", set(ko), set(en))
    check_true("빈 값 없음", all(ko[k].strip() and en[k].strip() for k in ko))
    check_true("en 값에 한글 없음", not any(re.search(r"[가-힣]", v) for v in en.values()))
    check_true("ko 값에 한글 존재", any(re.search(r"[가-힣]", v) for v in ko.values()))
    var_mismatch = [k for k in ko if set(re.findall(r"\{(\w+)\}", ko[k])) != set(re.findall(r"\{(\w+)\}", en[k]))]
    check("placeholder 보간 변수 일치", var_mismatch, [])
    check("EN 브랜드명 키", en["brand.name"], "What's Your Rank?")
    check("EN 부제 키", en["brand.sub"], "Income, Net Worth & Marriage Tier Check")
    check("KO 브랜드명 키", ko["brand.name"], "당신의 순위는?")

    print("\n[2. 언어 감지 (i18n.js · QuickJS)]")
    check("/en/ 경로 → en", detect("/en/", nav="ko-KR"), "en")
    check("/en/index.html → en", detect("/en/index.html", nav="ko-KR"), "en")
    check("/ + ko-KR → ko", detect("/", nav="ko-KR"), "ko")
    check("/ + en-US → en (navigator 자동 감지)", detect("/", nav="en-US"), "en")
    check("/ + ja-JP → en", detect("/", nav="ja-JP"), "en")
    check("?lang=ko 우선 → ko", detect("/en/", search="?lang=ko", nav="en-US"), "ko")
    check("?lang=en 우선 → en", detect("/", search="?lang=en", nav="ko-KR"), "en")
    check("localStorage en 우선 → en", detect("/", nav="ko-KR", saved="en"), "en")
    check("경로 /en/가 저장값보다 우선 → en", detect("/en/", search="?x=1", nav="en-US", saved="ko"), "en")
    check("저장값 ko, 경로 / → ko", detect("/", nav="en-US", saved="ko"), "ko")

    # t() 보간
    data_src = (ROOT / "public" / "data.js").read_text(encoding="utf-8")
    ctx = quickjs.Context()
    ctx.eval("var window = globalThis;")
    ctx.eval(data_src)
    ctx.eval("""
      var location = { pathname: '/', search: '', hash: '' };
      var navigator = { language: 'ko-KR', languages: ['ko-KR'] };
      var localStorage = { getItem: function(){ return null; }, setItem: function(){} };
      var document = { readyState: 'loading', title: '', documentElement: { setAttribute: function(){}, getAttribute: function(){ return ''; } }, querySelector: function(){ return null; }, querySelectorAll: function(){ return []; }, addEventListener: function(){}, dispatchEvent: function(){} };
      var URLSearchParams = function(s){ this.get=function(){ return null; }; this.delete=function(){}; this.toString=function(){ return ''; }; };
    """)
    ctx.eval(i18n_js)
    s = ctx.eval("GradeI18N.t('wr.top', {top: '12%'})")
    check_true("t() ko 보간", s == "상위 12%" or s == "Top 12%", s)
    check_true("buildLd en 5문항", json.loads(ctx.eval("JSON.stringify(GradeI18N.buildLd('en'))"))["@graph"][1]["mainEntity"].__len__() == 5)

    print("\n[3. KO/EN HTML i18n 속성 · 한글 누수]")
    keys_in_ko = re.findall(r'data-i18n="([^"]+)"', html_ko)
    keys_in_en = re.findall(r'data-i18n="([^"]+)"', html_en)
    check("data-i18n 개수 ko==en", len(keys_in_ko), len(keys_in_en))
    check("data-i18n 키 순서 동일", keys_in_ko, keys_in_en)
    check_true("KO HTML 키 모두 사전에 존재", all(k in ko for k in keys_in_ko),
               str([k for k in keys_in_ko if k not in ko][:5]))
    from collections import Counter
    dups = {k for k, v in Counter(keys_in_ko).items() if v > 1}
    allowed_dups = {"wf.modeAnnual", "wf.modeMonthly", "wr.distUnit", "wr.save", "wr.copy", "wr.retry", "wr.shareLabel"}
    check("KO HTML 중복 키는 공용 라벨만", dups - allowed_dups, set())
    attrs_ko = [p.split(":", 1)[1].strip() for spec in re.findall(r'data-i18n-attr="([^"]+)"', html_ko) for p in spec.split(";") if ":" in p]
    check_true("KO data-i18n-attr 키 존재", all(k in ko for k in attrs_ko), str([k for k in attrs_ko if k not in ko]))
    check("EN index 한글 0자", len(re.findall(r"[가-힣]", html_en)), 0)
    check("EN privacy 한글 0자", len(re.findall(r"[가-힣]", privacy_en)), 0)
    check("EN index lang", '<html lang="en" data-lang="en">' in html_en, True)
    check("KO index lang", '<html lang="ko" data-lang="ko">' in html_ko, True)
    check("EN og:locale", 'property="og:locale" content="en_US"' in html_en, True)
    check("KO og:locale", 'property="og:locale" content="ko_KR"' in html_ko, True)

    # EN 페이지에 KO 문자열이 들어가지 않았는지(스폿 체크)
    for kotext in ["결혼", "연봉", "순자산", "개인정보", "같은 나이대", "상위", "다시 측정"]:
        check_true(f"EN 페이지에 '{kotext}' 없음", kotext not in html_en)

    print("\n[4. EN 현지화 · USD · 출처]")
    check_true("EN 'Pre-tax annual income (USD)'", "Pre-tax annual income (USD)" in html_en)
    check_true("EN 'Net worth (USD)'", "Net worth (USD)" in html_en)
    check_true("EN placeholder USD (e.g., 65000)", "e.g., 65000" in html_en)
    check_true("EN US Census 출처", "U.S. Census" in html_en or "Census" in html_en)
    check_true("EN SCF 출처", "Survey of Consumer Finances" in html_en)
    check_true("EN CPI/CPS ASEC 문구", "CPS ASEC 2025" in html_en)
    check_true("KO 만원 단위", "세전 연봉 (만원)" in html_ko and "순자산 (만원)" in html_ko)
    check_true("KO 국세청 출처", "국세청" in html_ko)
    check_true("KO 가계금융복지조사 출처", "가계금융복지조사" in html_ko)
    check("EN i18n USD 문구(placeholder)", en["wf.salaryPlaceholder"], "e.g., 65000")
    check("EN salary label USD", en["wf.salary"], "Pre-tax annual income (USD)")
    check_true("EN JSON-LD priceCurrency USD", '"priceCurrency": "USD"' in html_en)
    check_true("KO JSON-LD priceCurrency KRW", '"priceCurrency": "KRW"' in html_ko)

    # EN 통계 단위 검증: USD 금액대(달러) — 만원 단위가 아님
    en_st = data["statsEn"]
    check_true("EN 소득 중위 $63,360", en_st["income"]["national"]["median"] == 63360)
    check_true("EN 순자산 중위 $192,900", en_st["wealth"]["overall"]["median"] == 192900)
    check_true("EN 통계는 KO와 다름", en_st["wealth"]["overall"]["median"] != data["stats"]["wealth"]["overall"]["median"])
    check("EN limits annualMax $10M", data["limits"]["en"]["annualMax"], 10000000)
    check("KO limits annualMax 30억(만원)", data["limits"]["ko"]["annualMax"], 300000)

    print("\n[5. EN 페이지 · 사이트맵 · 정적 빌드]")
    check("en/index.html == build_en 출력", html_en, build_en.build())
    check_true("EN FAQPage 5문항", html_en.count('"@type": "Question"') == 5)
    check_true("KO FAQPage 5문항", html_ko.count('"@type": "Question"') == 5)
    en_ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html_en, re.DOTALL).group(1))
    names = [q["name"] for q in en_ld["@graph"][1]["mainEntity"]]
    check("EN FAQ 첫 질문", names[0], "Is it free to check my rank?")
    locs = re.findall(r"<loc>([^<]+)</loc>", sitemap)
    check_true("sitemap /en/ 포함", "https://grade.1yeol.com/en/" in locs)
    check_true("sitemap /en/privacy 포함", "https://grade.1yeol.com/en/privacy" in locs)
    check("sitemap URL 4개", len(locs), 4)
    check_true("KO privacy EN 전환 링크", 'href="/en/privacy"' in privacy_ko)
    check_true("EN privacy KO 전환 링크", 'href="/privacy"' in privacy_en)
    check_true("EN privacy canonical", 'href="https://grade.1yeol.com/en/privacy"' in privacy_en)
    check_true("KO privacy canonical", 'href="https://grade.1yeol.com/privacy"' in privacy_ko)
    check_true("EN privacy 브라우저 전용 문구", "never sent to or stored on a server" in privacy_en)
    check_true("KO privacy 브라우저 전용 문구", "브라우저 메모리에서만" in privacy_ko)
    check_true("privacy spaced: /en/privacy clean URL", 'href="/en/privacy"' in html_en and 'href="/privacy"' not in html_en)

    print("\n[6. 데이터 EN 필드 커버리지]")
    for t in data["tiers"]:
        check_true(f"tier {t['tier']} EN 필드", bool(t.get("name_en") and t.get("desc_en") and t.get("topLabel_en")))
    for k in data["balance"]:
        check_true(f"balance {k} EN 필드", all(data["balance"][k].get(x) for x in ("title_en", "msg_en", "tip_en")))
    for h in data["marriage"]["housing"]:
        check_true(f"housing {h['key']} EN", bool(h.get("label_en")))
    for j in data["marriage"]["jobs"]:
        check_true(f"job {j['key']} EN", bool(j.get("label_en")))
    for l in data["marriage"]["lifestyle"]:
        check_true(f"lifestyle {l['key']} EN", bool(l.get("label_en")))
    for c in data["marriage"]["categories"]:
        check_true(f"category {c['key']} EN", all(c.get(x) for x in ("label_en", "strength_en", "improve_en")))
    for g in data["marriage"]["grades"]:
        check_true(f"grade {g['code']} EN", bool(g.get("desc_en")))
    for f in data["faq"]:
        check_true("faq EN", bool(f.get("q_en") and f.get("a_en")))
    for s in data["services"]:
        check_true(f"service {s['url']} EN", bool(s.get("name_en") and s.get("desc_en")))
    for a in data["ageGroups"]:
        check_true(f"age {a['key']} EN", bool(a.get("label_en")))
    for hh in data["households"]:
        check_true(f"household {hh['key']} EN", bool(hh.get("label_en") and hh.get("hint_en")))
    check_true("site EN 필드", bool(data["site"].get("name_en") and data["site"].get("subtitle_en") and data["site"].get("description_en")))

    print(f"\n=== test_i18n: {passes} PASS / {len(fails)} FAIL ===")
    if fails:
        print("FAILED:", fails)
        sys.exit(1)


if __name__ == "__main__":
    main()
