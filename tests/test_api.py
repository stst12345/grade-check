#!/usr/bin/env python3
"""💎 당신의 순위는? — 로컬 API(Cloudflare Pages Functions 로컬 에뮬레이션) 계약 테스트.

실행: python3 tests/test_api.py
"""
from __future__ import annotations

import json
import pathlib
import sqlite3
import sys
import threading
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import local_server as LS  # noqa: E402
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


def req(base, path, method="GET", body=None, headers=None):
    data = None
    hdrs = {"User-Agent": "grade-check-test"}
    if headers:
        hdrs.update(headers)
    if body is not None:
        if isinstance(body, (dict, list)):
            data = json.dumps(body).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/json")
        elif isinstance(body, str):
            data = body.encode("utf-8")
            hdrs.setdefault("Content-Type", "application/json")
        else:
            data = body
    r = urllib.request.Request(base + path, data=data, method=method, headers=hdrs)
    try:
        with urllib.request.urlopen(r, timeout=15) as resp:
            return resp.status, dict(resp.headers), resp.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def json_of(base, path, method="GET", body=None, headers=None):
    st, h, raw = req(base, path, method, body, headers)
    try:
        return st, json.loads(raw.decode("utf-8"))
    except Exception:
        return st, None


def main():
    db = pathlib.Path("/tmp/grade-check-test.db")
    srv = LS.create_server(port=0, db_path=db, fresh=True)
    port = srv.server_address[1]
    base = f"http://127.0.0.1:{port}"
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()

    print("\n[1. health · config · stats]")
    st, j = json_of(base, "/api/health")
    check("health 200", st, 200)
    check("health ok", j, {"ok": True, "db": "ok", "runtime": "local-sqlite"})

    st, j = json_of(base, "/api/config")
    check("config 200", st, 200)
    check("config siteUrl", j["siteUrl"], "https://grade.1yeol.com")
    check("config adsense enabled", j["adsense"]["enabled"], True)
    check("config client", j["adsense"]["client"], DATA["adsense"]["client"])
    check("config slots", j["adsense"]["slots"], DATA["adsense"]["slots"])
    check("config turnstile false", j["turnstileEnabled"], False)

    st, j = json_of(base, "/api/stats")
    check("stats 200", st, 200)
    sts = j["stats"]
    check("stats wealth total", sts["wealth"]["total"], 2480)
    check("stats marriage total", sts["marriage"]["total"], 1890)
    check("stats wealth tier sum", sum(sts["wealth"]["tiers"].values()), 2480)
    check("stats wealth age sum", sum(sts["wealth"]["ages"].values()), 2480)
    check("stats marriage tier sum", sum(sts["marriage"]["tiers"].values()), 1890)
    check("stats keys 1..10", sorted(sts["wealth"]["tiers"].keys(), key=int), [str(i) for i in range(1, 11)])
    check("stats ages keys", list(sts["wealth"]["ages"].keys()), ["20s", "30s", "40s", "50s", "60s"])
    check("stats wealth tier10", sts["wealth"]["tiers"]["10"], 50)
    check("stats marriage tier5", sts["marriage"]["tiers"]["5"], 330)

    print("\n[2. submit — 정상 · 검증]")
    st, j = json_of(base, "/api/submit", "POST", {"tab": "wealth", "tier": 7, "ageGroup": "30s"}, {"CF-Connecting-IP": "10.0.0.1"})
    check("submit 200", st, 200)
    check("submit ok", j["ok"], True)
    check("submit echo", j["result"], {"tab": "wealth", "tier": 7, "ageGroup": "30s"})
    check("submit stats +1 wealth total", j["stats"]["wealth"]["total"], 2481)
    check("submit stats tier7 +1", j["stats"]["wealth"]["tiers"]["7"], 291)
    check("submit stats age 30s +1", j["stats"]["wealth"]["ages"]["30s"], 781)

    st, j = json_of(base, "/api/submit", "POST", {"tab": "marriage", "tier": 9, "ageGroup": "20s", "annual": 99999, "netWorth": 12345, "height": 180}, {"CF-Connecting-IP": "10.0.0.1"})
    check("submit extra fields ignored 200", st, 200)
    check("submit marriage total", j["stats"]["marriage"]["total"], 1891)
    check("submit marriage tier9", j["stats"]["marriage"]["tiers"]["9"], 81)

    st, j = json_of(base, "/api/submit", "POST", {"tab": "wealth", "tier": 0, "ageGroup": "30s"})
    check("tier 0 → 400", st, 400)
    check("tier 0 error", j["error"], "invalid_payload")
    for bad in [{"tab": "x", "tier": 5, "ageGroup": "30s"}, {"tab": "wealth", "tier": 11, "ageGroup": "30s"},
                {"tab": "wealth", "tier": 5.5, "ageGroup": "30s"}, {"tab": "wealth", "tier": "5", "ageGroup": "30s"},
                {"tab": "wealth", "tier": 5, "ageGroup": "10s"}, {"tab": "wealth", "tier": True, "ageGroup": "30s"},
                {}, None]:
        st, j = json_of(base, "/api/submit", "POST", bad)
        check(f"invalid payload {str(bad)[:40]} → 400", st, 400)
    st, j = json_of(base, "/api/submit", "POST", "{bad json")
    check("invalid json → 400", (st, j["error"]), (400, "invalid_json"))
    st, j = json_of(base, "/api/submit", "POST", {"tab": "wealth", "tier": 5, "ageGroup": "30s", "website": "http://spam"})
    check("honeypot → 400 spam", (st, j["error"]), (400, "spam"))
    st, j = json_of(base, "/api/submit", "POST", {"tab": "wealth", "tier": 5, "ageGroup": "30s", "website": ""})
    check("honeypot empty ok", st, 200)

    print("\n[3. 라우팅 · 메서드 오류]")
    check("GET /api/submit → 405", json_of(base, "/api/submit")[0], 405)
    check("POST /api/health → 405", json_of(base, "/api/health", "POST", {})[0], 405)
    check("POST /api/config → 405", json_of(base, "/api/config", "POST", {})[0], 405)
    check("POST /api/stats → 405", json_of(base, "/api/stats", "POST", {})[0], 405)
    check("unknown api → 404", json_of(base, "/api/whatever")[0], 404)
    check("POST unknown api → 404", json_of(base, "/api/whatever", "POST", {})[0], 404)
    check("HEAD /api/health 200", req(base, "/api/health", "HEAD")[0], 200)

    print("\n[4. DB 저장 항목 최소화 · 속도 제한]")
    conn = sqlite3.connect(db)
    cols = [r[1] for r in conn.execute("PRAGMA table_info(results)").fetchall()]
    check("results 컬럼", cols, ["id", "tab", "tier", "age_group", "created_at"])
    rows = conn.execute("SELECT tab, tier, age_group, created_at FROM results ORDER BY id").fetchall()
    check("results 행 수", len(rows), 3)
    check("results 첫 행", rows[0][:3], ("wealth", 7, "30s"))
    check_true("results created_at ISO", rows[0][3].endswith("Z") and "T" in rows[0][3])
    rat = conn.execute("SELECT client_key, created_at FROM rate_events").fetchall()
    check("rate_events 행 수", len(rat), 3)
    check_true("client_key 해시 16자", all(len(r[0]) == 16 for r in rat))
    check_true("rate_events에 IP 원문 없음", all("10.0.0.1" not in (r[0] + r[1]) for r in rat))
    conn.close()

    # 속도 제한: 같은 IP 30건(이미 3건 제출됨 → 27건 더 보내면 다음이 429)
    ip = "10.9.9.9"
    codes = []
    for i in range(31):
        st, _ = json_of(base, "/api/submit", "POST", {"tab": "wealth", "tier": 1, "ageGroup": "60s"}, {"CF-Connecting-IP": ip})
        codes.append(st)
    check("속도제한 30건까지 200", codes[:30], [200] * 30)
    check("속도제한 31번째 429", codes[30], 429)
    st, j = json_of(base, "/api/submit", "POST", {"tab": "wealth", "tier": 1, "ageGroup": "60s"}, {"CF-Connecting-IP": "10.9.9.10"})
    check("다른 IP는 통과", st, 200)
    # X-Forwarded-For 폴백
    st, _ = json_of(base, "/api/submit", "POST", {"tab": "wealth", "tier": 1, "ageGroup": "60s"}, {"X-Forwarded-For": "10.9.9.9, 1.2.3.4"})
    check("XFF 같은 IP → 429", st, 429)

    print("\n[5. 동시성 12건]")
    results = []
    lock = threading.Lock()

    def worker(i):
        code, jj = json_of(base, "/api/submit", "POST", {"tab": "marriage", "tier": 3, "ageGroup": "40s"}, {"CF-Connecting-IP": f"10.5.0.{i}"})
        with lock:
            results.append((code, jj and jj.get("ok")))
    threads = [threading.Thread(target=worker, args=(i,)) for i in range(12)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    check("동시 12건 모두 200", sorted(results), [(200, True)] * 12)
    st, j = json_of(base, "/api/stats")
    check("동시성 후 marriage total 증가", j["stats"]["marriage"]["total"], 1890 + 1 + 12)
    check("동시성 후 marriage tier3", j["stats"]["marriage"]["tiers"]["3"], 230 + 12)

    print("\n[6. 장애 모드]")
    srv.fail_mode = "stats"
    st, j = json_of(base, "/api/stats")
    check("stats 장애 → 503", (st, j["error"]), (503, "stats_unavailable"))
    st, j = json_of(base, "/api/health")
    check("stats 장애 health db error", j["db"], "error")
    srv.fail_mode = "submit"
    st, j = json_of(base, "/api/submit", "POST", {"tab": "wealth", "tier": 2, "ageGroup": "20s"})
    check("submit 장애 → 500", (st, j["error"]), (500, "db_error"))
    srv.fail_mode = None

    print("\n[7. 정적 자산 · 404 · 클린 URL]")
    st, h, raw = req(base, "/")
    check("홈 200", st, 200)
    check_true("홈 HTML 한국어 브랜드", "당신의 순위는?" in raw.decode("utf-8"))
    st, h, raw = req(base, "/en/")
    check("/en/ 200", st, 200)
    check_true("/en/ HTML 영문 브랜드", "What's Your Rank?" in raw.decode("utf-8"))
    st, h, raw = req(base, "/privacy")
    check("/privacy 200 (클린 URL)", st, 200)
    check_true("/privacy 개인정보처리방침", "개인정보처리방침" in raw.decode("utf-8"))
    st, h, raw = req(base, "/privacy.html")
    check("/privacy.html 200", st, 200)
    st, h, raw = req(base, "/en/privacy")
    check("/en/privacy 200", st, 200)
    check_true("/en/privacy 영문", "Privacy Policy" in raw.decode("utf-8"))
    st, h, raw = req(base, "/sitemap.xml")
    check("sitemap 200", st, 200)
    check_true("sitemap /en/ 포함", b"https://grade.1yeol.com/en/" in raw)
    st, h, raw = req(base, "/robots.txt")
    check("robots 200", st, 200)
    check_true("robots Sitemap", b"Sitemap: https://grade.1yeol.com/sitemap.xml" in raw)
    st, h, raw = req(base, "/ads.txt")
    check("ads.txt 200", st, 200)
    check_true("ads.txt 게시자", b"pub-3132562341790872" in raw)
    st, h, raw = req(base, "/og-image.png")
    check("og-image 200", st, 200)
    check_true("og-image PNG magic", raw[:8] == b"\x89PNG\r\n\x1a\n")
    for path in ("/data.js", "/i18n.js", "/app.js", "/style.css"):
        check(f"static {path} 200", req(base, path)[0], 200)
    st, h, raw = req(base, "/no-such-page")
    check("없는 경로 404", st, 404)
    check_true("404.html 내용", "noindex" in raw.decode("utf-8") and "404" in raw.decode("utf-8"))
    st, h, raw = req(base, "/en/no-such-page")
    check("EN 없는 경로 404", st, 404)

    print("\n[8. 기준 상태 초기화]")
    LS.reset_baseline(db)
    st, j = json_of(base, "/api/stats")
    check("리셋 후 wealth 기준값", j["stats"]["wealth"]["total"], 2480)
    check("리셋 후 marriage 기준값", j["stats"]["marriage"]["total"], 1890)
    conn = sqlite3.connect(db)
    check("리셋 후 results 0", conn.execute("SELECT COUNT(*) FROM results").fetchone()[0], 0)
    conn.close()

    srv.shutdown()
    srv.server_close()

    print(f"\n=== test_api: {passes} PASS / {len(fails)} FAIL ===")
    if fails:
        print("FAILED:", fails)
        sys.exit(1)


if __name__ == "__main__":
    main()
