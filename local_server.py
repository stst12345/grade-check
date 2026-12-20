#!/usr/bin/env python3
"""💎 당신의 순위는? — 로컬 D1(SQLite) 에뮬레이션 + API 서버.

Cloudflare Pages Functions(`functions/api/[[path]].js`)와 같은 엔드포인트·응답 계약을
로컬 SQLite에서 그대로 구현한다. 실제 API 왕복·브라우저 UI 테스트에 사용한다.

실행:
    python3 local_server.py --port 8791 --fresh
    python3 local_server.py --db /tmp/grade-test.db --fresh
"""
from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import pathlib
import sqlite3
import threading
import urllib.parse
from datetime import datetime, timedelta, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent
PUBLIC = ROOT / "public"
DEFAULT_DB = ROOT / "local.db"
DATA = json.loads((ROOT / "data" / "site_data.json").read_text(encoding="utf-8"))

SITE_URL = DATA["site"]["url"].rstrip("/")
ADSENSE_CLIENT = DATA["adsense"]["client"]
ADSENSE_ENABLED = bool(DATA["adsense"]["enabled"])
ADSENSE_SLOTS = dict(DATA["adsense"]["slots"])

TABS = ["wealth", "marriage"]
AGE_GROUPS = ["20s", "30s", "40s", "50s", "60s"]
RATE_LIMIT_WINDOW_SEC = 600
RATE_LIMIT_MAX = 30


# ───────────────────────────── 공통 헬퍼 ─────────────────────────────

def utc_now_iso() -> str:
    dt = datetime.now(timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}Z"


def utc_iso_before(seconds: int) -> str:
    dt = datetime.now(timezone.utc) - timedelta(seconds=seconds)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}Z"


def validate_submit(body) -> dict | None:
    """제출 본문 검증: tab · tier(1~10) · ageGroup만 허용. 연봉·자산 등 다른 필드는 무시."""
    if not isinstance(body, dict):
        return None
    website = body.get("website")
    if isinstance(website, str) and website.strip() != "":
        return {"spam": True}
    tab = body.get("tab")
    tier = body.get("tier")
    age_group = body.get("ageGroup")
    if tab not in TABS:
        return None
    if isinstance(tier, bool) or not isinstance(tier, (int, float)):
        return None
    if int(tier) != tier or tier < 1 or tier > 10:
        return None
    if age_group not in AGE_GROUPS:
        return None
    return {"tab": tab, "tier": int(tier), "ageGroup": age_group}


def build_stats(seed_rows, live_rows) -> dict:
    """시드(기준 분포)와 실시간 results 행을 합쳐 탭별 tier·age 분포를 만든다(JS buildStats와 동일)."""
    out = {}
    for tab in TABS:
        tiers = {str(i): 0 for i in range(1, 11)}
        ages = {a: 0 for a in AGE_GROUPS}
        out[tab] = {"tiers": tiers, "ages": ages, "total": 0}
    for rows, count_key in ((seed_rows, "count"), (live_rows, "n")):
        for row in rows or []:
            tab, tier, age, n = row[0], row[1], row[2], int(row[3] or 0)
            if tab not in out or not n:
                continue
            try:
                tier = int(tier)
            except (TypeError, ValueError):
                continue
            if not (1 <= tier <= 10):
                continue
            out[tab]["tiers"][str(tier)] += n
            if age in out[tab]["ages"]:
                out[tab]["ages"][age] += n
            out[tab]["total"] += n
    return out


def ip_hash(ip: str) -> str:
    return hashlib.sha256(("grade-check:" + ip).encode("utf-8")).hexdigest()[:16]


def init_db(db_path: pathlib.Path, fresh: bool = True) -> None:
    if fresh and db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))
        seed = ROOT / "seed.sql"
        if seed.exists():
            conn.executescript(seed.read_text(encoding="utf-8"))
        conn.commit()
    finally:
        conn.close()


def reset_baseline(db_path: pathlib.Path) -> None:
    """results · rate_events를 비워 기준 상태(시드만)로 되돌린다."""
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("DELETE FROM results")
        conn.execute("DELETE FROM rate_events")
        conn.commit()
    finally:
        conn.close()


# ───────────────────────────── HTTP 서버 ─────────────────────────────

class GradeCheckServer(ThreadingHTTPServer):
    allow_reuse_address = True

    def __init__(self, addr, db_path: pathlib.Path, adsense_enabled: bool = True,
                 runtime: str = "local-sqlite", fail_mode: str | None = None, quiet: bool = True):
        self.db_path = db_path
        self.adsense_enabled = adsense_enabled
        self.runtime = runtime
        self.fail_mode = fail_mode  # None | 'stats' | 'submit' | 'all'
        self.quiet = quiet
        super().__init__(addr, Handler)


class Handler(SimpleHTTPRequestHandler):
    server: GradeCheckServer

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(PUBLIC), **kwargs)

    def log_message(self, fmt, *args):
        if not getattr(self.server, "quiet", True):
            super().log_message(fmt, *args)

    def _send_json(self, data: dict, status: int = 200) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _db(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.server.db_path, timeout=15)
        return conn

    def _fail(self, mode: str) -> bool:
        fm = self.server.fail_mode
        return fm == "all" or fm == mode

    def _path(self) -> str:
        return urllib.parse.urlsplit(self.path).path

    def do_GET(self):
        path = self._path()
        if path.startswith("/api/"):
            self._api_get(path[len("/api/"):].strip("/"))
            return
        self._serve_static(path)

    def do_HEAD(self):
        path = self._path()
        if path.startswith("/api/"):
            self._api_get(path[len("/api/"):].strip("/"), head=True)
            return
        self._serve_static(path, head=True)

    def do_POST(self):
        path = self._path()
        if path == "/api/submit":
            self._api_submit()
            return
        if path.startswith("/api/"):
            name = path[len("/api/"):].strip("/")
            if name in ("health", "config", "stats"):
                self._send_json({"ok": False, "error": "method_not_allowed"}, 405)
            else:
                self._send_json({"ok": False, "error": "not_found"}, 404)
            return
        self._send_json({"ok": False, "error": "not_found"}, 404)

    def _api_get(self, name: str, head: bool = False):
        if name == "health":
            try:
                if self._fail("stats"):
                    raise sqlite3.OperationalError("simulated")
                conn = self._db()
                try:
                    conn.execute("SELECT 1").fetchone()
                finally:
                    conn.close()
                self._send_json({"ok": True, "db": "ok", "runtime": self.server.runtime})
            except Exception:
                self._send_json({"ok": True, "db": "error", "runtime": self.server.runtime})
            return
        if name == "config":
            self._send_json({
                "ok": True,
                "siteUrl": SITE_URL,
                "adsense": {
                    "enabled": self.server.adsense_enabled,
                    "client": ADSENSE_CLIENT,
                    "slots": ADSENSE_SLOTS,
                },
                "turnstileEnabled": False,
            })
            return
        if name == "stats":
            try:
                if self._fail("stats"):
                    raise sqlite3.OperationalError("simulated")
                conn = self._db()
                try:
                    seed_rows = conn.execute("SELECT tab, tier, age_group, count FROM seed_stats").fetchall()
                    live_rows = conn.execute(
                        "SELECT tab, tier, age_group, COUNT(*) AS n FROM results GROUP BY tab, tier, age_group"
                    ).fetchall()
                finally:
                    conn.close()
                stats = build_stats([tuple(r) for r in seed_rows], [tuple(r) for r in live_rows])
                self._send_json({"ok": True, "stats": stats})
            except Exception:
                self._send_json({"ok": False, "error": "stats_unavailable"}, 503)
            return
        if name == "submit":
            self._send_json({"ok": False, "error": "method_not_allowed"}, 405)
            return
        self._send_json({"ok": False, "error": "not_found"}, 404)

    def _client_ip(self) -> str:
        hdr = self.headers.get("CF-Connecting-IP") or ""
        if not hdr:
            xff = self.headers.get("X-Forwarded-For") or ""
            hdr = xff.split(",")[0].strip() if xff else ""
        return hdr or self.client_address[0] or "unknown"

    def _api_submit(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length > 0 else b""
            body = json.loads(raw.decode("utf-8")) if raw else None
        except Exception:
            self._send_json({"ok": False, "error": "invalid_json"}, 400)
            return
        valid = validate_submit(body)
        if not valid:
            self._send_json({"ok": False, "error": "invalid_payload"}, 400)
            return
        if valid.get("spam"):
            self._send_json({"ok": False, "error": "spam"}, 400)
            return
        try:
            if self._fail("submit"):
                raise sqlite3.OperationalError("simulated")
            conn = self._db()
            try:
                ck = ip_hash(self._client_ip())
                cutoff = utc_iso_before(RATE_LIMIT_WINDOW_SEC)
                row = conn.execute(
                    "SELECT COUNT(*) AS n FROM rate_events WHERE client_key = ? AND created_at >= ?",
                    (ck, cutoff),
                ).fetchone()
                if row and int(row[0]) >= RATE_LIMIT_MAX:
                    self._send_json({"ok": False, "error": "rate_limited"}, 429)
                    return
                now = utc_now_iso()
                conn.execute(
                    "INSERT INTO results (tab, tier, age_group, created_at) VALUES (?, ?, ?, ?)",
                    (valid["tab"], valid["tier"], valid["ageGroup"], now),
                )
                conn.execute(
                    "INSERT INTO rate_events (client_key, created_at) VALUES (?, ?)",
                    (ck, now),
                )
                conn.commit()
                seed_rows = conn.execute("SELECT tab, tier, age_group, count FROM seed_stats").fetchall()
                live_rows = conn.execute(
                    "SELECT tab, tier, age_group, COUNT(*) AS n FROM results GROUP BY tab, tier, age_group"
                ).fetchall()
            finally:
                conn.close()
            stats = build_stats([tuple(r) for r in seed_rows], [tuple(r) for r in live_rows])
            self._send_json({
                "ok": True,
                "result": {"tab": valid["tab"], "tier": valid["tier"], "ageGroup": valid["ageGroup"]},
                "stats": stats,
            })
        except Exception:
            self._send_json({"ok": False, "error": "db_error"}, 500)

    # ── 정적 파일 ──
    def _serve_static(self, path: str, head: bool = False):
        rel = path.lstrip("/")
        if rel == "":
            rel = "index.html"
        candidates = [rel]
        if rel.endswith("/"):
            candidates = [rel + "index.html"]
        elif "." not in pathlib.Path(rel).name:
            candidates.append(rel + ".html")
            candidates.append(rel + "/index.html")
        target = None
        for cand in candidates:
            p = (PUBLIC / cand).resolve()
            if PUBLIC.resolve() in p.parents and p.is_file():
                target = p
                break
        if target is None:
            not_found = PUBLIC / "404.html"
            if not_found.is_file():
                data = not_found.read_bytes()
                self.send_response(404)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                if not head:
                    self.wfile.write(data)
                return
            self.send_response(404)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            if not head:
                self.wfile.write(b"404 Not Found")
            return
        data = target.read_bytes()
        ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json", "application/xml"):
            ctype += "; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if not head:
            self.wfile.write(data)


def create_server(port: int = 0, db_path: pathlib.Path | str | None = None, fresh: bool = True,
                  adsense_enabled: bool = True, runtime: str = "local-sqlite",
                  fail_mode: str | None = None) -> GradeCheckServer:
    db = pathlib.Path(db_path) if db_path else DEFAULT_DB
    if fresh and db.exists():
        db.unlink()
    init_db(db, fresh=True)
    srv = GradeCheckServer(("127.0.0.1", port), db, adsense_enabled=adsense_enabled,
                           runtime=runtime, fail_mode=fail_mode)
    return srv


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8791)
    ap.add_argument("--db", type=str, default=str(DEFAULT_DB))
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--no-ads", action="store_true")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()
    srv = create_server(port=args.port, db_path=args.db, fresh=args.fresh, adsense_enabled=not args.no_ads)
    srv.quiet = not args.verbose
    print(f"grade-check local server: http://127.0.0.1:{srv.server_address[1]}  db={args.db}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
