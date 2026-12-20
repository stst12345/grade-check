#!/usr/bin/env python3
"""💎 당신의 순위는? — Python 기준 구현(JS GradeCore와 동일 계약). 테스트 전용."""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import build_static  # noqa: E402

# data.js와 같은 형태(defaultStats 포함)의 데이터 — site_data.json + 생성된 기본 분포
_JS, _SQL, _SITEMAP = build_static.build()
DATA = json.loads(_JS.split("window.GRADE_DATA = ", 1)[1].strip().rstrip(";"))


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def round1(v):
    # JS Math.round(x*10)/10 와 같은 half-up (양수 기준)
    return int(v * 10 + 0.5) / 10 if v >= 0 else -int(-v * 10 + 0.5) / 10


def format_number(n):
    return f"{int(round(n)):,}"


def format_manwon(v):
    v = float(v or 0)
    sign = "-" if v < 0 else ""
    a = int(round(abs(v)))
    if a >= 10000:
        eok, man = divmod(a, 10000)
        if man == 0:
            return f"{sign}{eok:,}억원"
        return f"{sign}{eok:,}억 {man:,}만원"
    return f"{sign}{a:,}만원"


def format_usd(v):
    v = float(v or 0)
    sign = "-" if v < 0 else ""
    return f"{sign}${format_number(abs(round(v)))}"


def format_money(v, lang="ko"):
    return format_usd(v) if lang == "en" else format_manwon(v)


def format_top(top):
    if top < 10:
        return f"{int(top * 10 + 0.5) / 10:.1f}%"
    return f"{int(top + 0.5)}%"


def percentile_for(value, anchors, tail_alpha):
    if value is None:
        return None
    first, last = anchors[0], anchors[-1]
    if value < first["v"]:
        if value <= 0 or first["v"] <= 0:
            return 0.5
        return clamp(first["p"] * (value / first["v"]), 0.5, first["p"])
    if value >= last["v"]:
        if last["p"] >= 99.9:
            return 99.5
        top = 100 - last["p"]
        if not (tail_alpha and tail_alpha > 0):
            return clamp(last["p"], 0.5, 99.5)
        top_pct = top * (last["v"] / value) ** tail_alpha
        return clamp(100 - top_pct, last["p"], 99.5)
    for i in range(len(anchors) - 1):
        a, b = anchors[i], anchors[i + 1]
        if a["v"] <= value <= b["v"]:
            frac = (value - a["v"]) / ((b["v"] - a["v"]) or 1)
            return a["p"] + frac * (b["p"] - a["p"])
    return last["p"]


def stats_for(lang):
    return DATA["statsEn"] if lang == "en" else DATA["stats"]


def limits_for(lang):
    return DATA["limits"][lang]


def income_distribution(age_group, household, lang="ko"):
    st = stats_for(lang)
    if household == "dual":
        hi = st["householdIncome"]
        ha = hi["byAge"][age_group]
        hf = ha["median"] / hi["median"]
        return {"anchors": [{"p": a["p"], "v": a["v"] * hf} for a in hi["anchors"]],
                "tailAlpha": hi["tailAlpha"], "average": ha["average"], "median": ha["median"]}
    inc = st["income"]
    ia = inc["byAge"][age_group]
    return {"anchors": [{"p": a["p"], "v": a["v"] * ia["factor"]} for a in inc["national"]["anchors"]],
            "tailAlpha": 0, "average": ia["average"], "median": inc["national"]["median"] * ia["factor"]}


def wealth_distribution(age_group, household, lang="ko"):
    w = stats_for(lang)["wealth"]
    wa = w["byAge"][age_group]
    age_factor = wa["median"] / w["overall"]["median"]
    hh_factor = 1.0
    if household == "single":
        hh_factor = w["households"]["single"]["median"] / w["overall"]["median"]
    elif household == "dual":
        hh_factor = w["households"]["dual"]["median"] / w["overall"]["median"]
    return {"anchors": [{"p": a["p"], "v": a["v"] * age_factor * hh_factor} for a in w["overall"]["anchors"]],
            "tailAlpha": w["tailAlpha"], "average": wa["average"], "median": wa["median"] * hh_factor}


def tier_for_top(top):
    tiers = DATA["tiers"]
    for t in reversed(tiers):
        if top <= t["topMax"]:
            return t
    return tiers[0]


def balance_for(income_top, wealth_top, lang="ko"):
    key = "balanced"
    if income_top <= wealth_top - 15:
        key = "asset_light"
    elif wealth_top <= income_top - 15:
        key = "asset_strong"
    return key


def age_group_of_age(age):
    if age < 30:
        return "20s"
    if age < 40:
        return "30s"
    if age < 50:
        return "40s"
    if age < 60:
        return "50s"
    return "60s"


def compute_wealth(inp, lang="ko"):
    lim = limits_for(lang)
    age = inp.get("ageGroup")
    household = "dual" if inp.get("household") == "dual" else "single"
    annual = float(inp.get("annual"))
    worth = float(inp.get("netWorth"))
    if age not in stats_for(lang)["income"]["byAge"]:
        return None
    if not (0 <= annual <= lim["annualMax"]):
        return None
    if not (lim["worthMin"] <= worth <= lim["worthMax"]):
        return None
    inc = income_distribution(age, household, lang)
    wl = wealth_distribution(age, household, lang)
    ip = percentile_for(annual, inc["anchors"], inc["tailAlpha"])
    wp = percentile_for(worth, wl["anchors"], wl["tailAlpha"])
    inc_top = round1(clamp(100 - ip, 0.1, 99.9))
    wea_top = round1(clamp(100 - wp, 0.1, 99.9))
    comb_top = round1(clamp(100 - (0.5 * ip + 0.5 * wp), 0.1, 99.9))
    tier = tier_for_top(comb_top)
    bal = balance_for(inc_top, wea_top, lang)
    return {
        "tierTier": tier["tier"], "incomeTop": inc_top, "wealthTop": wea_top,
        "combinedTop": comb_top, "balanceKey": bal,
        "shareCode": f"w-{tier['tier']}-{max(1, int(inc_top + 0.5))}-{max(1, int(wea_top + 0.5))}-{bal}",
        "incomeP": ip, "wealthP": wp,
    }


def grade_for_score(score):
    for g in DATA["marriage"]["grades"]:
        if score >= g["minScore"]:
            return g
    return DATA["marriage"]["grades"][-1]


def age_score_for(age):
    for r in DATA["marriage"]["ageScores"]:
        if r["min"] <= age <= r["max"]:
            return r["score"]
    return 0


def compute_marriage(inp, lang="ko"):
    m = DATA["marriage"]
    lim = limits_for(lang)
    gender = inp.get("gender")
    if gender not in ("M", "F"):
        return None
    age = int(round(float(inp.get("age"))))
    annual = float(inp.get("annual"))
    worth = float(inp.get("netWorth"))
    height = int(round(float(inp.get("height"))))
    if not (20 <= age <= 69):
        return None
    if not (0 <= annual <= lim["annualMax"]) or not (lim["worthMin"] <= worth <= lim["worthMax"]):
        return None
    if not (140 <= height <= 210):
        return None
    housing = next((h for h in m["housing"] if h["key"] == inp.get("housing")), None)
    job = next((j for j in m["jobs"] if j["key"] == inp.get("job")), None)
    if not housing or not job:
        return None
    picked = set(inp.get("lifestyle") or [])
    life_items = [it for it in m["lifestyle"] if it["key"] in picked]
    ag = age_group_of_age(age)
    inc = income_distribution(ag, "single", lang)
    wl = wealth_distribution(ag, None, lang)
    inc_top = round1(clamp(100 - percentile_for(annual, inc["anchors"], inc["tailAlpha"]), 0.1, 99.9))
    wea_top = round1(clamp(100 - percentile_for(worth, wl["anchors"], wl["tailAlpha"]), 0.1, 99.9))
    econ = round1(20 * (1 - inc_top / 100) + 15 * (1 - wea_top / 100))
    stability = round1(age_score_for(age) + job["score"])
    hb = m["heightBonus"]
    frac = clamp((height - hb["base"][gender]) / hb["span"], 0, 1)
    life_check = sum(it["score"] for it in life_items)
    life = round1(life_check + frac * hb["max"])
    total = round1(econ + housing["score"] + stability + life)
    grade = grade_for_score(total)
    maxp = m["maxPoints"]
    cats = [("econ", econ), ("housing", housing["score"]), ("stability", stability), ("life", life)]
    pcts = {k: clamp(int(round(s / maxp[k] * 100 + 1e-9)), 0, 100) for k, s in cats}
    # JS Math.round: x.5 -> up
    pcts = {}
    for k, s in cats:
        raw = (s / maxp[k]) * 100
        pcts[k] = int(raw + 0.5)
    return {
        "grade": grade["grade"], "code": grade["code"], "total": total,
        "scores": {"econ": econ, "housing": housing["score"], "stability": stability, "life": life},
        "pcts": pcts,
        "shareCode": f"m-{grade['grade']}-{int(total + 0.5)}-{pcts['econ']}-{pcts['housing']}-{pcts['stability']}-{pcts['life']}-{gender}",
    }
