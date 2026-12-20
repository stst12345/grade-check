#!/usr/bin/env python3
"""💎 당신의 순위는? (grade.1yeol.com) — 정적 데이터 빌드.

data/site_data.json을 단일 원본으로:
- public/data.js      : window.GRADE_DATA (통계·설정·기본 분포 포함)
- seed.sql            : D1 seed_stats 기준 분포 (tier × age_group 교차표)
- public/sitemap.xml  : 홈 + 개인정보처리방침

실행: python3 tools/build_static.py [--check]
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "site_data.json"
OUT_JS = ROOT / "public" / "data.js"
OUT_SEED = ROOT / "seed.sql"
OUT_SITEMAP = ROOT / "public" / "sitemap.xml"

AGE_KEYS = ["20s", "30s", "40s", "50s", "60s"]


def ipf_matrix(tier_marg, age_marg):
    """tier(1..10) × age(20s..60s) 정수 교차표. 행 합=연령대 합, 열 합=티어 합."""
    tiers = [str(i) for i in range(1, 11)]
    total = sum(tier_marg[str(i)] for i in range(1, 11))
    assert total == sum(age_marg[a] for a in AGE_KEYS), "seed marginals must match"
    cells = []
    row_used = {a: 0 for a in AGE_KEYS}
    col_used = {t: 0 for t in tiers}
    for a in AGE_KEYS:
        for t in tiers:
            exact = tier_marg[t] * age_marg[a] / total
            base = int(exact)
            cells.append({"t": t, "a": a, "n": base, "frac": exact - base})
            row_used[a] += base
            col_used[t] += base
    cells.sort(key=lambda c: c["frac"], reverse=True)
    remaining = total - sum(c["n"] for c in cells)
    idx = 0
    while remaining > 0 and idx < len(cells) * 4:
        c = cells[idx % len(cells)]
        if row_used[c["a"]] < age_marg[c["a"]] and col_used[c["t"]] < tier_marg[c["t"]]:
            c["n"] += 1
            row_used[c["a"]] += 1
            col_used[c["t"]] += 1
            remaining -= 1
        idx += 1
    assert remaining == 0, "floor distribution failed"
    return cells


def build():
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))

    # 기본 분포(defaultStats): seed 교차표에서 뽑은 tab별 tier·age 합계
    seed_rows = []
    default_stats = {"wealth": {"tiers": {}, "ages": {}, "total": 0},
                     "marriage": {"tiers": {}, "ages": {}, "total": 0}}
    for tab in ("wealth", "marriage"):
        s = data["seed"][tab]
        cells = ipf_matrix(s["tiers"], s["ages"])
        for c in cells:
            if c["n"] > 0:
                seed_rows.append((tab, int(c["t"]), c["a"], c["n"]))
                default_stats[tab]["tiers"][c["t"]] = default_stats[tab]["tiers"].get(c["t"], 0) + c["n"]
                default_stats[tab]["ages"][c["a"]] = default_stats[tab]["ages"].get(c["a"], 0) + c["n"]
                default_stats[tab]["total"] += c["n"]
        # 누락 키 0 채우기
        for i in range(1, 11):
            default_stats[tab]["tiers"].setdefault(str(i), 0)
        for a in AGE_KEYS:
            default_stats[tab]["ages"].setdefault(a, 0)

    data["defaultStats"] = default_stats

    # ── public/data.js ──
    js = "// 💎 당신의 순위는? (grade.1yeol.com) — data/site_data.json에서 tools/build_static.py가 생성\n"
    js += "window.GRADE_DATA = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n"

    # ── seed.sql ──
    sql_lines = ["-- 💎 당신의 순위는? (grade.1yeol.com) — D1 seed_stats 기준 분포 (tools/build_static.py 생성)",
                 "BEGIN TRANSACTION;"]
    for tab, tier, age, n in seed_rows:
        sql_lines.append(
            f"INSERT INTO seed_stats (tab, tier, age_group, count) VALUES ('{tab}', {tier}, '{age}', {n}) "
            f"ON CONFLICT(tab, tier, age_group) DO UPDATE SET count=excluded.count;"
        )
    sql_lines.append("COMMIT;")
    sql = "\n".join(sql_lines) + "\n"

    # ── sitemap.xml ──
    sitemap = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">
  <url>
    <loc>https://grade.1yeol.com/</loc>
    <xhtml:link rel="alternate" hreflang="ko" href="https://grade.1yeol.com/"/>
    <xhtml:link rel="alternate" hreflang="en" href="https://grade.1yeol.com/en/"/>
    <xhtml:link rel="alternate" hreflang="x-default" href="https://grade.1yeol.com/"/>
    <lastmod>2026-12-20</lastmod>
    <changefreq>daily</changefreq>
    <priority>1.0</priority>
  </url>
  <url>
    <loc>https://grade.1yeol.com/en/</loc>
    <xhtml:link rel="alternate" hreflang="ko" href="https://grade.1yeol.com/"/>
    <xhtml:link rel="alternate" hreflang="en" href="https://grade.1yeol.com/en/"/>
    <xhtml:link rel="alternate" hreflang="x-default" href="https://grade.1yeol.com/"/>
    <lastmod>2026-12-20</lastmod>
    <changefreq>daily</changefreq>
    <priority>0.9</priority>
  </url>
  <url>
    <loc>https://grade.1yeol.com/privacy</loc>
    <lastmod>2026-12-20</lastmod>
    <changefreq>yearly</changefreq>
    <priority>0.3</priority>
  </url>
  <url>
    <loc>https://grade.1yeol.com/en/privacy</loc>
    <lastmod>2026-12-20</lastmod>
    <changefreq>yearly</changefreq>
    <priority>0.2</priority>
  </url>
</urlset>
"""

    return js, sql, sitemap


def main():
    check = "--check" in sys.argv
    js, sql, sitemap = build()
    if check:
        ok = True
        for path, want in [(OUT_JS, js), (OUT_SEED, sql), (OUT_SITEMAP, sitemap)]:
            got = path.read_text(encoding="utf-8") if path.exists() else None
            if got != want:
                ok = False
                print(f"OUT OF DATE: {path}")
        print("build_static --check:", "OK" if ok else "DIFF")
        sys.exit(0 if ok else 1)
    OUT_JS.write_text(js, encoding="utf-8")
    OUT_SEED.write_text(sql, encoding="utf-8")
    OUT_SITEMAP.write_text(sitemap, encoding="utf-8")
    print(f"wrote {OUT_JS.relative_to(ROOT)} ({len(js):,} chars)")
    print(f"wrote {OUT_SEED.relative_to(ROOT)} ({sql.count('INSERT')} rows)")
    print(f"wrote {OUT_SITEMAP.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
