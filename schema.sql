-- 💎 당신의 순위는? (grade.1yeol.com) — Cloudflare D1 스키마
-- 결과 행(results)에는 tab · tier · age_group · created_at만 저장한다(입력값·개인 식별 정보 없음).

CREATE TABLE IF NOT EXISTS results (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  tab TEXT NOT NULL CHECK (tab IN ('wealth', 'marriage')),
  tier INTEGER NOT NULL CHECK (tier BETWEEN 1 AND 10),
  age_group TEXT NOT NULL CHECK (age_group IN ('20s', '30s', '40s', '50s', '60s')),
  created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_results_tab_tier ON results(tab, tier);
CREATE INDEX IF NOT EXISTS idx_results_created ON results(created_at);

-- 기준 분포(시드): tab × tier × age_group 별 참여자 수
CREATE TABLE IF NOT EXISTS seed_stats (
  tab TEXT NOT NULL CHECK (tab IN ('wealth', 'marriage')),
  tier INTEGER NOT NULL CHECK (tier BETWEEN 1 AND 10),
  age_group TEXT NOT NULL CHECK (age_group IN ('20s', '30s', '40s', '50s', '60s')),
  count INTEGER NOT NULL DEFAULT 0 CHECK (count >= 0),
  PRIMARY KEY (tab, tier, age_group)
);

-- 속도 제한: IP를 일방향 해시(SHA-256 앞 16자)로 바꾼 키와 시각만 저장
CREATE TABLE IF NOT EXISTS rate_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  client_key TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_rate_events_key ON rate_events(client_key, created_at);
