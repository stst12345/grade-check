#!/usr/bin/env python3
"""💎 당신의 순위는? — 데이터 무결성 · 백분위 경계 · 티어 · 결혼 스코어링 단위 테스트.

실행: python3 tests/test_core.py
"""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

import core_ref as C  # noqa: E402
from core_ref import DATA  # noqa: E402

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


# ───────────────────────── 1. 데이터 무결성 ─────────────────────────

def test_data_integrity():
    print("\n[1. 데이터 무결성]")
    check("티어 10개", len(DATA["tiers"]), 10)
    check("티어 번호 1..10", [t["tier"] for t in DATA["tiers"]], list(range(1, 11)))
    tops = [t["topMax"] for t in DATA["tiers"]]
    check("tier topMax 내림차순", tops, [100, 90, 75, 60, 40, 25, 15, 7, 3, 1])
    check("티어 이름 중복 없음(ko)", len({t["name"] for t in DATA["tiers"]}), 10)
    check("티어 이름 중복 없음(en)", len({t["name_en"] for t in DATA["tiers"]}), 10)
    check("티어 10 = 로열 다이아", DATA["tiers"][-1]["name"], "로열 다이아 수저")
    check("티어 1 = 워밍업 씨앗", DATA["tiers"][0]["name"], "워밍업 씨앗 티어")
    for t in DATA["tiers"]:
        check_true(f"tier {t['tier']} emoji/desc/desc_en", bool(t["emoji"] and t["desc"] and t["desc_en"] and t["topLabel_en"]))

    # 정책 안전: 금지 표현이 없어야 한다
    blob = str(DATA)
    for bad in ["흙수저", "하류", "하등급", "개차반", "불쌍"]:
        check_true(f"금지 표현 없음: {bad}", bad not in blob)

    check("나이대 5개", len(DATA["ageGroups"]), 5)
    check("가구 형태 2개", [h["key"] for h in DATA["households"]], ["single", "dual"])

    # 통계 앵커 단조 증가
    for lang, key in (("ko", "stats"), ("en", "statsEn")):
        st = DATA[key]
        for name, anchors in [
            ("income", st["income"]["national"]["anchors"]),
            ("wealth", st["wealth"]["overall"]["anchors"]),
            ("householdIncome", st["householdIncome"]["anchors"]),
        ]:
            vs = [a["v"] for a in anchors]
            ps = [a["p"] for a in anchors]
            check_true(f"{lang} {name} anchors 값 증가", all(vs[i] < vs[i + 1] for i in range(len(vs) - 1)))
            check_true(f"{lang} {name} anchors p 증가", all(ps[i] < ps[i + 1] for i in range(len(ps) - 1)))
        check(f"{lang} 연령대 키", sorted(st["income"]["byAge"].keys()), ["20s", "30s", "40s", "50s", "60s"])
        check(f"{lang} 자산 연령대 키", sorted(st["wealth"]["byAge"].keys()), ["20s", "30s", "40s", "50s", "60s"])
        for ag in ["20s", "30s", "40s", "50s", "60s"]:
            check_true(f"{lang} {ag} 자산 중앙값>0", st["wealth"]["byAge"][ag]["median"] > 0)
            check_true(f"{lang} {ag} 소득 평균>0", st["income"]["byAge"][ag]["average"] > 0)

    # 한국 통계 기준값
    ko = DATA["stats"]
    check("국세청 중위 총급여", ko["income"]["national"]["median"], 3387)
    check("국세청 상위 10% 경계", [a["v"] for a in ko["income"]["national"]["anchors"] if a["p"] == 90][0], 8943)
    check("가계금융복지조사 중앙값(2026)", ko["wealth"]["overall"]["median"], 24260)
    check("가계금융복지조사 평균(2026)", ko["wealth"]["overall"]["average"], 49799)
    check("40대 순자산 중앙값", ko["wealth"]["byAge"]["40s"]["median"], 29686)
    check("1인 가구 순자산 중앙값", ko["wealth"]["households"]["single"]["median"], 8100)

    # 미국 통계 기준값
    en = DATA["statsEn"]
    check("US FT 중위소득", en["income"]["national"]["median"], 63360)
    check("US SCF 중위 순자산", en["wealth"]["overall"]["median"], 192900)
    check("US 45-54 중위 순자산", en["wealth"]["byAge"]["40s"]["median"], 247200)
    check_true("US income 출처 Census", "Census" in en["income"]["label"])
    check_true("US wealth 출처 SCF", "Survey of Consumer Finances" in en["wealth"]["label"])

    # 결혼 스코어링 합계 100
    mp = DATA["marriage"]["maxPoints"]
    check("결혼 배점 합 100", mp["econ"] + mp["housing"] + mp["stability"] + mp["life"], 100)
    check("경제력 35", mp["econ"], 35)
    check("주거 15", mp["housing"], 15)
    check("연령·안정성 25", mp["stability"], 25)
    check("라이프 25", mp["life"], 25)
    check("라이프 체크항목 5개", len(DATA["marriage"]["lifestyle"]), 5)
    check("라이프 체크 합 20", sum(x["score"] for x in DATA["marriage"]["lifestyle"]), 20)
    check("키 가점 최대 5", DATA["marriage"]["heightBonus"]["max"], 5)
    check("직군 최대 10", max(j["score"] for j in DATA["marriage"]["jobs"]), 10)
    check("직군 최소 3.5", min(j["score"] for j in DATA["marriage"]["jobs"]), 3.5)
    check("최대 나이 점수 15", max(r["score"] for r in DATA["marriage"]["ageScores"]), 15)
    # 나이 점수 표가 20..69 커버
    covered = set()
    for r in DATA["marriage"]["ageScores"]:
        covered.update(range(r["min"], r["max"] + 1))
    check("나이 점수 표 커버 20..69", covered, set(range(20, 70)))
    # 등급 경계
    grades = DATA["marriage"]["grades"]
    check("등급 10개", len(grades), 10)
    check("등급 코드 순서", [g["code"] for g in grades], ["S+", "S", "A+", "A", "B+", "B", "C+", "C", "D+", "D"])
    check("등급 최소점 내림차순", [g["minScore"] for g in grades], [90, 82, 74, 66, 58, 50, 42, 34, 26, 0])
    for g in grades:
        check_true(f"등급 {g['code']} 설명 ko/en", bool(g["desc"] and g["desc_en"]))

    # 애드센스 슬롯 3개
    slots = DATA["adsense"]["slots"]
    check("애드센스 슬롯 키", sorted(slots.keys()), ["bottom", "mid", "top"])
    check("애드센스 슬롯 3개 서로 다름", len(set(slots.values())), 3)
    for k, v in slots.items():
        check_true(f"슬롯 {k} 10자리 숫자", v.isdigit() and len(v) == 10)
    check("애드센스 게시자", DATA["adsense"]["client"], "ca-pub-3132562341790872")

    # 시드 합계 & 기본 분포
    ds = DATA["defaultStats"]
    check("기본 분포 wealth 합계", ds["wealth"]["total"], 2480)
    check("기본 분포 marriage 합계", ds["marriage"]["total"], 1890)
    check("기본 분포 wealth 티어 합", sum(ds["wealth"]["tiers"].values()), 2480)
    check("기본 분포 marriage 연령 합", sum(ds["marriage"]["ages"].values()), 1890)
    check("기본 분포 wealth 최고 티어 10 = 50명", ds["wealth"]["tiers"]["10"], 50)

    # 연관 서비스
    urls = [s["url"] for s in DATA["services"]]
    check("연관 서비스 3개", len(urls), 3)
    check_true("salary.1yeol.com 포함", any("salary.1yeol.com" in u for u in urls))
    check_true("tax.1yeol.com 포함", any("tax.1yeol.com" in u for u in urls))
    check_true("type.1yeol.com 포함", any("type.1yeol.com" in u for u in urls))

    # i18n 키 집합
    ko_i, en_i = DATA["i18n"]["ko"], DATA["i18n"]["en"]
    check("i18n ko/en 키 동일", set(ko_i.keys()), set(en_i.keys()))
    check_true("i18n 값 비어있지 않음", all(ko_i[k].strip() and en_i[k].strip() for k in ko_i))
    check("EN 브랜드명", DATA["site"]["name_en"], "What's Your Rank?")
    check("KO 브랜드명", DATA["site"]["name"], "당신의 순위는?")


# ───────────────────────── 2. 백분위 경계 ─────────────────────────

def test_percentile():
    print("\n[2. 백분위 경계]")
    inc = DATA["stats"]["income"]["national"]["anchors"]
    for a in inc:
        got = C.percentile_for(a["v"], inc, 0)
        want = 99.5 if a["p"] >= 99.9 else a["p"]
        check_true(f"income anchor p={a['p']}", abs(got - want) < 1e-6, f"{got} vs {want}")

    wl = DATA["stats"]["wealth"]["overall"]["anchors"]
    check("순자산 중앙값=50%", round(C.percentile_for(24260, wl, 1.32), 3), 50.0)
    check("순자산 P90 경계", round(C.percentile_for(119500, wl, 1.32), 3), 90.0)
    check("순자산 0원 → 하위 ~0.5%", C.percentile_for(0, wl, 1.32), 0.5)
    check("순자산 음수 → 0.5", C.percentile_for(-5000, wl, 1.32), 0.5)

    # 상위 10% 위 꼬리는 단조 증가 & 99.5에서 캡
    p1 = C.percentile_for(200000, wl, 1.32)
    p2 = C.percentile_for(500000, wl, 1.32)
    p3 = C.percentile_for(50000000, wl, 1.32)
    check_true("꼬리 단조 증가", 90 < p1 < p2 <= 99.5)
    check("꼬리 상한 99.5", p3, 99.5)
    # 상위 10% = 10*(P90/v)^alpha
    expect = 100 - 10 * (119500 / 200000) ** 1.32
    check_true("꼬리 공식", abs(p1 - expect) < 1e-6, f"{p1} vs {expect}")
    top_at_2x = 100 - C.percentile_for(239000, wl, 1.32)
    check_true("P90의 2배는 상위 10% 미만", 0 < top_at_2x < 10)

    # 소득 최상단 앵커 99.9 → 클램프 99.5
    check("연봉 최상단 클램프", C.percentile_for(100000, inc, 0), 99.5)
    # 하위 구간 보간
    got = C.percentile_for(365, inc, 0)
    check_true("하위 10% 미만 보간", abs(got - 5.0) < 1e-6, str(got))

    # 연령대 스케일: 30대 중위 연봉 = 3387*0.995
    dist30 = C.income_distribution("30s", "single", "ko")
    mid = dist30["anchors"][4]["v"]
    check_true("30대 중위 연봉", abs(mid - 3387 * 0.995) < 1e-6)
    check("30대 중위 → 50%", round(C.percentile_for(mid, dist30["anchors"], 0), 3), 50.0)

    # 40대 중위 순자산 → 50%
    w40 = C.wealth_distribution("40s", None, "ko")
    check("40대 중위 순자산(전체가구) → 50%", round(C.percentile_for(29686, w40["anchors"], w40["tailAlpha"]), 1), 50.0)
    # 1인 가구는 같은 금액에서 더 높은 백분위(자산이 적은 분포)
    w40s = C.wealth_distribution("40s", "single", "ko")
    check_true("1인 가구 분포가 더 낮음", w40s["median"] < w40["median"])

    # EN 통계
    en_inc = C.income_distribution("30s", "single", "en")
    check("EN 30대 중위 → 50%", round(C.percentile_for(60480, en_inc["anchors"], 0), 1), 50.0)
    en_w = C.wealth_distribution("30s", None, "en")
    check("EN 35-44 중위 순자산 → 50%", round(C.percentile_for(135600, en_w["anchors"], en_w["tailAlpha"]), 1), 50.0)
    check("EN $0 순자산 → 하위 10%", C.percentile_for(0, en_w["anchors"], en_w["tailAlpha"]), 10)
    check("EN 음수 순자산 → 0.5", C.percentile_for(-1000, en_w["anchors"], en_w["tailAlpha"]), 0.5)


# ───────────────────────── 3. 티어 경계 ─────────────────────────

def test_tiers():
    print("\n[3. 티어 경계]")
    cases = [
        (0.1, 10), (1, 10), (1.01, 9), (3, 9), (3.01, 8), (7, 8), (7.01, 7), (15, 7), (15.01, 6),
        (25, 6), (25.01, 5), (40, 5), (40.01, 4), (60, 4), (60.01, 3), (75, 3), (75.01, 2),
        (90, 2), (90.01, 1), (99.9, 1), (100, 1),
    ]
    for top, want in cases:
        check(f"top {top} → tier {want}", C.tier_for_top(top)["tier"], want)

    # 균형 진단 경계
    check("차이 14.9 → balanced", C.balance_for(30, 44.9), "balanced")
    check("차이 15.0 (소득 우위) → asset_light", C.balance_for(30, 45), "asset_light")
    check("차이 15.1 → asset_light", C.balance_for(30, 45.1), "asset_light")
    check("차이 15 (자산 우위) → asset_strong", C.balance_for(45, 30), "asset_strong")
    check("차이 0 → balanced", C.balance_for(50, 50), "balanced")


# ───────────────────────── 4. 연봉·자산 계산 ─────────────────────────

def test_compute_wealth():
    print("\n[4. 연봉·자산 계산]")
    # 30대 1인 가구, 연봉 30대 중위(3387*0.995=3369.65), 순자산 30대 1인 중위(15460*0.3338=5161)
    r = C.compute_wealth({"ageGroup": "30s", "annual": 3369.65, "netWorth": 5160.57, "household": "single"}, "ko")
    check("30대 1인 중위 연봉 → 상위 50", round(r["incomeTop"], 0), 50)
    check("30대 1인 중위 자산 → 상위 50", round(r["wealthTop"], 0), 50)
    check("종합 중위(상위 50%) → 4티어", r["tierTier"], 4)
    check("균형", r["balanceKey"], "balanced")

    # 최상위
    top = C.compute_wealth({"ageGroup": "40s", "annual": 300000, "netWorth": 1000000, "household": "single"}, "ko")
    check("초고소득 40대 → 10티어", top["tierTier"], 10)
    check("초고소득 → 연봉 0.5% 이내", top["incomeTop"], 0.5)
    check_true("공유 코드는 입력값 미노출", top["shareCode"].startswith("w-10-"), top["shareCode"])

    # 최하위
    low = C.compute_wealth({"ageGroup": "20s", "annual": 0, "netWorth": -1000, "household": "single"}, "ko")
    check("0원·음수 자산 → 1티어", low["tierTier"], 1)
    check("0원 연봉 → 99.5", low["incomeTop"], 99.5)

    # 맞벌이 vs 1인: 같은 부부합산 8000만원은 맞벌이 분포에서 더 낮은 순위
    single = C.compute_wealth({"ageGroup": "30s", "annual": 8000, "netWorth": 30000, "household": "single"}, "ko")
    dual = C.compute_wealth({"ageGroup": "30s", "annual": 8000, "netWorth": 30000, "household": "dual"}, "ko")
    check_true("맞벌이 합산 소득은 개인 기준보다 순위가 낮음", dual["incomeTop"] > single["incomeTop"])

    # 검증 실패
    check_true("음수 연봉 → None", C.compute_wealth({"ageGroup": "30s", "annual": -1, "netWorth": 0, "household": "single"}) is None)
    check_true("연봉 초과 → None", C.compute_wealth({"ageGroup": "30s", "annual": 300001, "netWorth": 0, "household": "single"}) is None)
    check_true("자산 초과 → None", C.compute_wealth({"ageGroup": "30s", "annual": 0, "netWorth": 1000001, "household": "single"}) is None)
    check_true("자산 하한 미달 → None", C.compute_wealth({"ageGroup": "30s", "annual": 0, "netWorth": -50001, "household": "single"}) is None)
    check_true("나이대 누락 → None", C.compute_wealth({"ageGroup": "10s", "annual": 0, "netWorth": 0, "household": "single"}) is None)

    # EN: USD
    en_median_single_nw = 135600 * 22700 / 192900
    en = C.compute_wealth({"ageGroup": "30s", "annual": 60480, "netWorth": en_median_single_nw, "household": "single"}, "en")
    check("EN 30대 중위 연봉 → 상위 50", round(en["incomeTop"], 0), 50)
    check("EN 30대 1인 가구 중위 자산 → 상위 50", round(en["wealthTop"], 0), 50)
    en_gen = C.compute_wealth({"ageGroup": "30s", "annual": 60480, "netWorth": 135600, "household": "general" if False else "single"}, "en")
    check_true("EN 일반가구 중위 자산(1인 비교 시) 더 높은 순위", en_gen["wealthTop"] < 50)
    en_over = C.compute_wealth({"ageGroup": "30s", "annual": 20000000, "netWorth": 0, "household": "single"}, "en")
    check_true("EN 연봉 범위(USD) 초과 → None", en_over is None)
    en_ok = C.compute_wealth({"ageGroup": "30s", "annual": 500000, "netWorth": 1000000, "household": "single"}, "en")
    check_true("EN $500k 연봉은 범위 내(상위권)", en_ok is not None and en_ok["tierTier"] >= 8)

    # 화폐 포맷
    check("ko 만원 포맷", C.format_money(15000, "ko"), "1억 5,000만원")
    check("ko 억 포맷", C.format_money(20000, "ko"), "2억원")
    check("ko 음수 포맷", C.format_money(-500, "ko"), "-500만원")
    check("en USD 포맷", C.format_money(150000, "en"), "$150,000")
    check("en USD 소수 반올림", C.format_money(63299.6, "en"), "$63,300")
    check("top 포맷 1자리", C.format_top(0.5), "0.5%")
    check("top 포맷 반올림", C.format_top(12.4), "12%")


# ───────────────────────── 5. 결혼 등급 스코어링 ─────────────────────────

def test_marriage():
    print("\n[5. 결혼 등급 스코어링]")
    base = {"gender": "M", "age": 32, "annual": 6000, "netWorth": 20000, "housing": "own", "height": 180,
            "job": "public", "lifestyle": ["exercise", "care", "nosmoke", "drink", "cooking"]}
    r = C.compute_marriage(base, "ko")
    check("만점급 나이 점수(32세) 15 + 직군 10 = 25", r["scores"]["stability"], 25)
    check("키 180 남성 = 만점 5 + 체크 20 = 25", r["scores"]["life"], 25)
    check("자가 15", r["scores"]["housing"], 15)
    inc_top = round(100 - C.percentile_for(6000, C.income_distribution("30s", "single", "ko")["anchors"], 0), 1)
    wea_top = round(100 - C.percentile_for(20000, C.wealth_distribution("30s", None, "ko")["anchors"], 1.32), 1)
    check("경제력 공식", r["scores"]["econ"], C.round1(20 * (1 - inc_top / 100) + 15 * (1 - wea_top / 100)))
    check("총점 = 항목 합", r["total"], C.round1(sum(r["scores"].values())))
    check_true("점수 범위 0..100", 0 <= r["total"] <= 100)
    check_true("등급 코드 유효", r["code"] in ["S+", "S", "A+", "A", "B+", "B", "C+", "C", "D+", "D"])

    # 나이 점수
    table = [(20, 10), (24, 10), (25, 12.5), (28, 15), (32, 15), (33, 14), (36, 12.5), (39, 11), (42, 9.5),
             (46, 7.5), (51, 6), (56, 4.5), (61, 3), (69, 3)]
    for age, want in table:
        check(f"나이 {age} → {want}", C.age_score_for(age), want)

    # 등급 경계
    for total, want in [(100, "S+"), (90, "S+"), (89.9, "S"), (82, "S"), (81.9, "A+"), (74, "A+"), (73.9, "A"),
                        (66, "A"), (65.9, "B+"), (58, "B+"), (57.9, "B"), (50, "B"), (49.9, "C+"), (42, "C+"),
                        (41.9, "C"), (34, "C"), (33.9, "D+"), (26, "D+"), (25.9, "D"), (0, "D")]:
        check(f"총점 {total} → {want}", C.grade_for_score(total)["code"], want)

    # 키 가점: 160cm 남성 0, 170 2.5, 180 5, 190 도 5(캡)
    def life_for(height, gender="M"):
        inp = dict(base, gender=gender, height=height, lifestyle=[])
        return C.compute_marriage(inp, "ko")["scores"]["life"]
    check("남 160cm 가점 0", life_for(160), 0)
    check("남 170cm 가점 2.5", life_for(170), 2.5)
    check("남 180cm 가점 5", life_for(180), 5)
    check("남 190cm 가점 캡 5", life_for(190), 5)
    check("여 150cm 가점 0", life_for(150, "F"), 0)
    check("여 160cm 가점 2.5", life_for(160, "F"), 2.5)
    check("여 170cm 가점 5", life_for(170, "F"), 5)

    # 라이프 체크 개수별 점수
    r1 = C.compute_marriage(dict(base, height=160, lifestyle=["exercise", "nosmoke"]), "ko")
    check("체크 2개(운동·금연) = 8", r1["scores"]["life"], 8)

    # 주거/직군
    for key, score in [("own", 15), ("jeonse", 11), ("monthly", 6), ("parents", 4)]:
        rr = C.compute_marriage(dict(base, housing=key), "ko")
        check(f"주거 {key} = {score}", rr["scores"]["housing"], score)
    for key, score in [("public", 10), ("big", 9.5), ("mid", 8), ("sme", 6.5), ("biz", 6), ("prep", 3.5)]:
        rr = C.compute_marriage(dict(base, job=key, age=20), "ko")
        check(f"직군 {key} + 나이 20(10) = {score + 10}", rr["scores"]["stability"], score + 10)

    # 잘못된 입력
    check_true("성별 없음 → None", C.compute_marriage(dict(base, gender=""), "ko") is None)
    check_true("나이 19 → None", C.compute_marriage(dict(base, age=19), "ko") is None)
    check_true("나이 70 → None", C.compute_marriage(dict(base, age=70), "ko") is None)
    check_true("키 139 → None", C.compute_marriage(dict(base, height=139), "ko") is None)
    check_true("키 211 → None", C.compute_marriage(dict(base, height=211), "ko") is None)
    check_true("주거 누락 → None", C.compute_marriage(dict(base, housing=""), "ko") is None)
    check_true("직군 누락 → None", C.compute_marriage(dict(base, job=""), "ko") is None)

    # EN: 같은 입력이면 같은 점수(백분위는 US 통계로 계산)
    en = C.compute_marriage(dict(base, gender="F", age=30, annual=70000, netWorth=120000, housing="jeonse",
                                 height=165, job="mid", lifestyle=["exercise", "nosmoke", "care"]), "en")
    check("EN 총점 = 항목 합", en["total"], C.round1(sum(en["scores"].values())))
    check_true("EN 등급 코드 유효", en["code"] in [g["code"] for g in DATA["marriage"]["grades"]])

    # 공유 코드 파싱 (형식 검증)
    parts = r["shareCode"].split("-")
    check("공유 코드 형식 m", parts[0], "m")
    check("공유 코드 길이 8", len(parts), 8)
    check("공유 코드 성별", parts[7], "M")
    check_true("공유 코드 숫자 유효", 1 <= int(parts[1]) <= 10 and 0 <= int(parts[2]) <= 100)


# ───────────────────────── 6. 공유 코드 & normalizeStats ─────────────────────────

def test_share_and_stats():
    print("\n[6. 공유 코드 · 통계 정규화]")
    wa = C.compute_wealth({"ageGroup": "40s", "annual": 6500, "netWorth": 40000, "household": "dual"}, "ko")
    code = wa["shareCode"]
    parts = code.split("-")
    check("wealth share 형식 w", parts[0], "w")
    check("wealth share 길이 5", len(parts), 5)
    check("wealth share 밸런스 키", parts[4] in DATA["balance"], True)
    check_true("상위% 숫자 포함", 1 <= int(parts[2]) <= 100 and 1 <= int(parts[3]) <= 100)

    # 시드 교차표 합계 검증 (defaultStats)
    for tab in ("wealth", "marriage"):
        seed = DATA["seed"][tab]
        check(f"{tab} 시드 tier 합 = age 합", sum(seed["tiers"].values()), sum(seed["ages"].values()))
        check(f"{tab} defaultStats total", DATA["defaultStats"][tab]["total"], sum(seed["tiers"].values()))

    # 통계에서 상위 % 단조성 스캔: 30s 연봉 0..20000 증가 → incomeTop 감소
    prev = 101
    ok = True
    for annual in range(0, 20001, 500):
        rr = C.compute_wealth({"ageGroup": "30s", "annual": annual, "netWorth": 0, "household": "single"}, "ko")
        if rr["incomeTop"] > prev + 1e-9:
            ok = False
            break
        prev = rr["incomeTop"]
    check_true("연봉 증가 → 상위% 단조 비증가", ok)


def main():
    test_data_integrity()
    test_percentile()
    test_tiers()
    test_compute_wealth()
    test_marriage()
    test_share_and_stats()
    print(f"\n=== test_core: {passes} PASS / {len(fails)} FAIL ===")
    if fails:
        print("FAILED:", fails)
        sys.exit(1)


if __name__ == "__main__":
    main()
