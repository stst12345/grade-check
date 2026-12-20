// 💎 당신의 순위는? (grade.1yeol.com) — Cloudflare Pages Functions API (D1)
// 라우트: /api/*  (functions/api/[[path]].js)
// 저장 원칙: 결과 행(results)에는 tab · tier · age_group · created_at만 저장한다.
// 연봉·순자산·키 같은 입력값은 브라우저에서만 계산하며 서버로 오지 않는다.

export const SITE_URL = 'https://grade.1yeol.com';
export const ADSENSE_CLIENT = 'ca-pub-3132562341790872';
export const ADSENSE_ENABLED = true;
export const ADSENSE_SLOTS = { top: '4351300082', mid: '1729006176', bottom: '5476679496' };

export const TABS = ['wealth', 'marriage'];
export const AGE_GROUPS = ['20s', '30s', '40s', '50s', '60s'];
export const RATE_LIMIT_WINDOW_SEC = 600;
export const RATE_LIMIT_MAX = 30;

const JSON_HEADERS = {
  'Content-Type': 'application/json; charset=utf-8',
  'Cache-Control': 'no-store',
  'X-Content-Type-Options': 'nosniff',
  'Referrer-Policy': 'strict-origin-when-cross-origin',
};

export function json(data, status = 200) {
  return new Response(JSON.stringify(data), { status, headers: JSON_HEADERS });
}

// 제출 본문 검증: tab · tier(1~10) · age_group만 허용. 다른 필드(연봉·자산 등)는 무시한다.
export function validateSubmit(body) {
  if (!body || typeof body !== 'object') return null;
  if (typeof body.website === 'string' && body.website.trim() !== '') return { spam: true };
  const tab = body.tab;
  const tier = body.tier;
  const ageGroup = body.ageGroup;
  if (!TABS.includes(tab)) return null;
  if (typeof tier !== 'number' || !Number.isInteger(tier) || tier < 1 || tier > 10) return null;
  if (!AGE_GROUPS.includes(ageGroup)) return null;
  return { tab, tier, ageGroup };
}

// 시드(기준 분포) + 실시간 results 행을 합쳐 탭별 tier·age 분포를 만든다(순수 함수).
export function buildStats(seedRows, liveRows) {
  const out = {};
  for (const tab of TABS) {
    const tiers = {};
    for (let i = 1; i <= 10; i++) tiers[String(i)] = 0;
    const ages = {};
    for (const a of AGE_GROUPS) ages[a] = 0;
    out[tab] = { tiers, ages, total: 0 };
  }
  const add = (rows, countKey) => {
    for (const row of rows || []) {
      const tab = row.tab;
      if (!out[tab]) continue;
      const tier = Number(row.tier);
      const age = row.age_group;
      const n = Number(row[countKey]) || 0;
      if (!n) continue;
      if (!(tier >= 1 && tier <= 10)) continue;
      out[tab].tiers[String(tier)] += n;
      if (Object.prototype.hasOwnProperty.call(out[tab].ages, age)) out[tab].ages[age] += n;
      out[tab].total += n;
    }
  };
  add(seedRows, 'count');
  add(liveRows, 'n');
  return out;
}

export async function sha256Hex(text) {
  const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text));
  return Array.from(new Uint8Array(buf)).map((b) => b.toString(16).padStart(2, '0')).join('');
}

async function loadStats(env) {
  const seedRes = await env.DB.prepare('SELECT tab, tier, age_group, count FROM seed_stats').all();
  const liveRes = await env.DB.prepare(
    'SELECT tab, tier, age_group, COUNT(*) AS n FROM results GROUP BY tab, tier, age_group'
  ).all();
  return buildStats(seedRes.results || [], liveRes.results || []);
}

async function handleHealth(env) {
  try {
    await env.DB.prepare('SELECT 1 AS one').first();
    return json({ ok: true, db: 'ok', runtime: 'cloudflare-pages-functions' });
  } catch (e) {
    return json({ ok: true, db: 'error', runtime: 'cloudflare-pages-functions' });
  }
}

function handleConfig() {
  return json({
    ok: true,
    siteUrl: SITE_URL,
    adsense: { enabled: ADSENSE_ENABLED, client: ADSENSE_CLIENT, slots: ADSENSE_SLOTS },
    turnstileEnabled: false,
  });
}

async function handleStats(env) {
  try {
    return json({ ok: true, stats: await loadStats(env) });
  } catch (e) {
    return json({ ok: false, error: 'stats_unavailable' }, 503);
  }
}

async function handleSubmit(request, env) {
  let body;
  try {
    body = await request.json();
  } catch (e) {
    return json({ ok: false, error: 'invalid_json' }, 400);
  }
  const valid = validateSubmit(body);
  if (!valid) return json({ ok: false, error: 'invalid_payload' }, 400);
  if (valid.spam) return json({ ok: false, error: 'spam' }, 400);

  try {
    const ip = request.headers.get('CF-Connecting-IP') || 'unknown';
    const clientKey = (await sha256Hex('grade-check:' + ip)).slice(0, 16);
    const now = new Date();
    const nowIso = now.toISOString();
    const cutoffIso = new Date(now.getTime() - RATE_LIMIT_WINDOW_SEC * 1000).toISOString();

    const rl = await env.DB.prepare(
      'SELECT COUNT(*) AS n FROM rate_events WHERE client_key = ? AND created_at >= ?'
    ).bind(clientKey, cutoffIso).first();
    if (rl && Number(rl.n) >= RATE_LIMIT_MAX) {
      return json({ ok: false, error: 'rate_limited' }, 429);
    }

    await env.DB.batch([
      env.DB.prepare(
        'INSERT INTO results (tab, tier, age_group, created_at) VALUES (?, ?, ?, ?)'
      ).bind(valid.tab, valid.tier, valid.ageGroup, nowIso),
      env.DB.prepare(
        'INSERT INTO rate_events (client_key, created_at) VALUES (?, ?)'
      ).bind(clientKey, nowIso),
    ]);

    return json({
      ok: true,
      result: { tab: valid.tab, tier: valid.tier, ageGroup: valid.ageGroup },
      stats: await loadStats(env),
    });
  } catch (e) {
    return json({ ok: false, error: 'db_error' }, 500);
  }
}

export async function onRequest(context) {
  const { request, env } = context;
  const url = new URL(request.url);
  const path = url.pathname.replace(/^\/api\/?/, '').replace(/\/+$/, '');
  const method = request.method.toUpperCase();

  if (path === 'health') {
    if (method !== 'GET' && method !== 'HEAD') return json({ ok: false, error: 'method_not_allowed' }, 405);
    return handleHealth(env);
  }
  if (path === 'config') {
    if (method !== 'GET' && method !== 'HEAD') return json({ ok: false, error: 'method_not_allowed' }, 405);
    return handleConfig();
  }
  if (path === 'stats') {
    if (method !== 'GET' && method !== 'HEAD') return json({ ok: false, error: 'method_not_allowed' }, 405);
    return handleStats(env);
  }
  if (path === 'submit') {
    if (method !== 'POST') return json({ ok: false, error: 'method_not_allowed' }, 405);
    return handleSubmit(request, env);
  }
  return json({ ok: false, error: 'not_found' }, 404);
}
