// 💎 당신의 순위는? / What's Your Rank? (grade.1yeol.com) — 프론트엔드
// 데이터: window.GRADE_DATA (data.js). 핵심 계산은 window.GradeCore로 노출한다(단위 테스트용).
// 개인정보 원칙: 사용자가 입력한 연봉·순자산·키 등은 브라우저 메모리에서만 계산하고 서버로 보내지 않는다.
(function (global) {
  'use strict';

  var DATA = global.GRADE_DATA || null;

  // ───────────────────────── 언어 헬퍼 ─────────────────────────

  function lang() {
    if (global.GradeI18N && typeof global.GradeI18N.getLang === 'function') return global.GradeI18N.getLang();
    return (global.document && document.documentElement && document.documentElement.getAttribute('data-lang')) || 'ko';
  }

  function t(key, vars) {
    if (global.GradeI18N && typeof global.GradeI18N.t === 'function') return global.GradeI18N.t(key, vars);
    var table = (DATA && DATA.i18n && (DATA.i18n[lang()] || DATA.i18n.ko)) || {};
    var s = Object.prototype.hasOwnProperty.call(table, key) ? table[key] : key;
    if (typeof s === 'string' && vars) {
      s = s.replace(/\{(\w+)\}/g, function (m, k) { return vars[k] != null ? String(vars[k]) : m; });
    }
    return s;
  }

  // 객체의 언어별 필드: en이면 base + '_en'이 있으면 그것을, 없으면 base를 반환
  function loc(obj, base, lg) {
    if (!obj) return '';
    var l = lg || lang();
    if (l === 'en' && obj[base + '_en'] != null) return obj[base + '_en'];
    return obj[base];
  }

  function statsFor(lg) {
    var l = lg || lang();
    return (l === 'en' && DATA.statsEn) ? DATA.statsEn : DATA.stats;
  }

  function limitsFor(lg) {
    var l = lg || lang();
    return (DATA.limits && DATA.limits[l]) || DATA.limits.ko;
  }

  // ───────────────────────── 공통 유틸 ─────────────────────────

  function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
  function round1(v) { return Math.round(v * 10) / 10; }

  function formatNumber(n) {
    n = Number(n) || 0;
    var neg = n < 0;
    var s = String(Math.abs(Math.round(n))).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
    return (neg ? '-' : '') + s;
  }

  // 만원 단위 숫자 → "3,500만원" / "1억 2,300만원" / "-500만원"
  function formatManwon(v) {
    v = Number(v) || 0;
    var sign = v < 0 ? '-' : '';
    var a = Math.abs(Math.round(v));
    if (a >= 10000) {
      var eok = Math.floor(a / 10000);
      var man = a % 10000;
      if (man === 0) return sign + formatNumber(eok) + '억원';
      return sign + formatNumber(eok) + '억 ' + formatNumber(man) + '만원';
    }
    return sign + formatNumber(a) + '만원';
  }

  function formatUSD(v) {
    v = Number(v) || 0;
    var sign = v < 0 ? '-' : '';
    return sign + '$' + formatNumber(Math.abs(Math.round(v)));
  }

  function formatMoney(v, lg) {
    return (lg || lang()) === 'en' ? formatUSD(v) : formatManwon(v);
  }

  function formatTop(top) {
    top = Number(top);
    if (!isFinite(top)) return '-';
    if (top < 10) return (Math.round(top * 10) / 10).toFixed(1) + '%';
    return Math.round(top) + '%';
  }

  function ageGroupOfAge(age) {
    age = Number(age);
    if (age < 30) return '20s';
    if (age < 40) return '30s';
    if (age < 50) return '40s';
    if (age < 60) return '50s';
    return '60s';
  }

  // ───────────────────────── 핵심 계산 (순수 함수) ─────────────────────────

  // anchors: [{p, v}] p=하위 누적 백분위(0~100), v=금액. value의 하위 백분위를 반환.
  // 상위 구간(tailAlpha)은 마지막 앵커 위를 로그 곡선으로 이어 추정한다.
  function percentileFor(value, anchors, tailAlpha) {
    if (typeof value !== 'number' || !isFinite(value) || !anchors || !anchors.length) return null;
    var first = anchors[0], last = anchors[anchors.length - 1];
    if (value < first.v) {
      if (value <= 0) return 0.5;
      if (first.v <= 0) return 0.5;
      return clamp(first.p * (value / first.v), 0.5, first.p);
    }
    if (value >= last.v) {
      if (last.p >= 99.9) return 99.5;
      var top = 100 - last.p;
      if (!(tailAlpha > 0)) return clamp(last.p, 0.5, 99.5);
      var topPct = top * Math.pow(last.v / value, tailAlpha);
      return clamp(100 - topPct, last.p, 99.5);
    }
    for (var i = 0; i < anchors.length - 1; i++) {
      var a = anchors[i], b = anchors[i + 1];
      if (value >= a.v && value <= b.v) {
        var frac = (value - a.v) / (b.v - a.v || 1);
        return a.p + frac * (b.p - a.p);
      }
    }
    return last.p;
  }

  function scaleAnchors(anchors, factor) {
    return anchors.map(function (a) { return { p: a.p, v: a.v * factor }; });
  }

  // 연봉 백분위 분포(하위 p) — single: 같은 연령대 개인 근로소득 / dual: 같은 연령대 가구소득
  function incomeDistribution(ageGroup, household, lg) {
    var st = statsFor(lg);
    if (household === 'dual') {
      var hi = st.householdIncome;
      var ha = hi.byAge[ageGroup];
      var hf = ha.median / hi.median;
      return {
        anchors: scaleAnchors(hi.anchors, hf),
        tailAlpha: hi.tailAlpha,
        average: ha.average,
        median: ha.median,
        label: ageGroup
      };
    }
    var inc = st.income;
    var ia = inc.byAge[ageGroup];
    return {
      anchors: scaleAnchors(inc.national.anchors, ia.factor),
      tailAlpha: 0,
      average: ia.average,
      median: inc.national.median * ia.factor,
      label: ageGroup
    };
  }

  // 순자산 백분위 분포(하위 p) — household: 'single'(1인) | 'dual'(맞벌이=2인) | null(전체)
  function wealthDistribution(ageGroup, household, lg) {
    var w = statsFor(lg).wealth;
    var wa = w.byAge[ageGroup];
    var ageFactor = wa.median / w.overall.median;
    var hhFactor = 1;
    if (household === 'single') hhFactor = w.households.single.median / w.overall.median;
    else if (household === 'dual') hhFactor = w.households.dual.median / w.overall.median;
    return {
      anchors: scaleAnchors(w.overall.anchors, ageFactor * hhFactor),
      tailAlpha: w.tailAlpha,
      average: wa.average,
      median: wa.median * hhFactor,
      label: ageGroup
    };
  }

  function tierForTop(top) {
    var tiers = DATA.tiers;
    for (var i = tiers.length - 1; i >= 0; i--) {
      if (top <= tiers[i].topMax) return tiers[i];
    }
    return tiers[0];
  }

  function balanceFor(incomeTop, wealthTop, lg) {
    var l = lg || 'ko';
    var key = 'balanced';
    if (incomeTop <= wealthTop - 15) key = 'asset_light';
    else if (wealthTop <= incomeTop - 15) key = 'asset_strong';
    var b = DATA.balance[key];
    return { key: key, title: loc(b, 'title', l), msg: loc(b, 'msg', l), tip: loc(b, 'tip', l) };
  }

  function wealthShareCode(res) {
    return 'w-' + res.tier.tier + '-' + Math.max(1, Math.round(res.incomeTop)) + '-' +
      Math.max(1, Math.round(res.wealthTop)) + '-' + res.balance.key;
  }

  function computeWealth(input, lg) {
    if (!DATA) return null;
    var l = lg || 'ko';
    var lim = limitsFor(l);
    var ageGroup = input.ageGroup;
    var household = input.household === 'dual' ? 'dual' : 'single';
    var annual = Number(input.annual);
    var netWorth = Number(input.netWorth);
    if (!statsFor(l).income.byAge[ageGroup]) return null;
    if (!isFinite(annual) || annual < 0 || annual > lim.annualMax) return null;
    if (!isFinite(netWorth) || netWorth < lim.worthMin || netWorth > lim.worthMax) return null;

    var incDist = incomeDistribution(ageGroup, household, l);
    var wlDist = wealthDistribution(ageGroup, household, l);
    var incomeP = percentileFor(annual, incDist.anchors, incDist.tailAlpha);
    var wealthP = percentileFor(netWorth, wlDist.anchors, wlDist.tailAlpha);
    var incomeTop = round1(clamp(100 - incomeP, 0.1, 99.9));
    var wealthTop = round1(clamp(100 - wealthP, 0.1, 99.9));
    var combinedTop = round1(clamp(100 - (0.5 * incomeP + 0.5 * wealthP), 0.1, 99.9));
    var tier = tierForTop(combinedTop);
    var balance = balanceFor(incomeTop, wealthTop, l);

    var hh = statsFor(l).wealth.households;
    var hhRef = household === 'single'
      ? { label: t('wr.hhRefSingle'), value: hh.single.average }
      : { label: t('wr.hhRefDual'), value: hh.dual.average };

    var res = {
      tab: 'wealth',
      lang: l,
      ageGroup: ageGroup,
      household: household,
      annual: annual,
      netWorth: netWorth,
      incomeTop: incomeTop,
      wealthTop: wealthTop,
      combinedTop: combinedTop,
      incomeP: incomeP,
      wealthP: wealthP,
      tier: tier,
      balance: balance,
      compare: {
        income: { mine: annual, average: incDist.average, median: incDist.median },
        wealth: { mine: netWorth, average: wlDist.average, median: wlDist.median, hhRef: hhRef }
      }
    };
    res.shareCode = wealthShareCode(res);
    return res;
  }

  function gradeForScore(score) {
    var grades = DATA.marriage.grades;
    for (var i = 0; i < grades.length; i++) {
      if (score >= grades[i].minScore) return grades[i];
    }
    return grades[grades.length - 1];
  }

  function ageScoreFor(age) {
    var table = DATA.marriage.ageScores;
    for (var i = 0; i < table.length; i++) {
      if (age >= table[i].min && age <= table[i].max) return table[i].score;
    }
    return 0;
  }

  function computeMarriage(input, lg) {
    if (!DATA) return null;
    var l = lg || 'ko';
    var lim = limitsFor(l);
    var m = DATA.marriage;
    var gender = input.gender === 'F' ? 'F' : (input.gender === 'M' ? 'M' : null);
    var age = Math.round(Number(input.age));
    var annual = Number(input.annual);
    var netWorth = Number(input.netWorth);
    var height = Math.round(Number(input.height));
    if (!gender) return null;
    if (!isFinite(age) || age < 20 || age > 69) return null;
    if (!isFinite(annual) || annual < 0 || annual > lim.annualMax) return null;
    if (!isFinite(netWorth) || netWorth < lim.worthMin || netWorth > lim.worthMax) return null;
    if (!isFinite(height) || height < 140 || height > 210) return null;

    var housing = null, job = null;
    for (var i = 0; i < m.housing.length; i++) if (m.housing[i].key === input.housing) housing = m.housing[i];
    for (var j = 0; j < m.jobs.length; j++) if (m.jobs[j].key === input.job) job = m.jobs[j];
    if (!housing || !job) return null;
    var picked = {};
    (input.lifestyle || []).forEach(function (k) { picked[k] = true; });
    var lifeItems = m.lifestyle.filter(function (it) { return picked[it.key]; });

    var ageGroup = ageGroupOfAge(age);
    var incDist = incomeDistribution(ageGroup, 'single', l);
    var wlDist = wealthDistribution(ageGroup, null, l);
    var incomeTop = round1(clamp(100 - percentileFor(annual, incDist.anchors, incDist.tailAlpha), 0.1, 99.9));
    var wealthTop = round1(clamp(100 - percentileFor(netWorth, wlDist.anchors, wlDist.tailAlpha), 0.1, 99.9));

    var econ = round1(20 * (1 - incomeTop / 100) + 15 * (1 - wealthTop / 100));
    var housingScore = housing.score;
    var stability = round1(ageScoreFor(age) + job.score);
    var hb = m.heightBonus;
    var heightFrac = clamp((height - hb.base[gender]) / hb.span, 0, 1);
    var lifeCheck = lifeItems.reduce(function (s, it) { return s + it.score; }, 0);
    var life = round1(lifeCheck + heightFrac * hb.max);
    var total = round1(econ + housingScore + stability + life);
    var grade = gradeForScore(total);

    var maxPts = m.maxPoints;
    var cats = [
      { key: 'econ', score: econ },
      { key: 'housing', score: housingScore },
      { key: 'stability', score: stability },
      { key: 'life', score: life }
    ].map(function (c) {
      var def = m.categories.filter(function (d) { return d.key === c.key; })[0];
      var max = maxPts[c.key];
      return {
        key: c.key,
        label: loc(def, 'label', l),
        emoji: def.emoji,
        score: round1(c.score),
        max: max,
        pct: clamp(Math.round((c.score / max) * 100), 0, 100),
        strengthMsg: loc(def, 'strength', l),
        improveMsg: loc(def, 'improve', l)
      };
    });

    var rankedDesc = cats.slice().sort(function (a, b) { return (b.pct - a.pct) || (cats.indexOf(a) - cats.indexOf(b)); });
    var rankedAsc = cats.slice().sort(function (a, b) { return (a.pct - b.pct) || (cats.indexOf(a) - cats.indexOf(b)); });
    var strengths = rankedDesc.slice(0, 2);
    var improvements = rankedAsc.filter(function (c) { return c.pct < 90; }).slice(0, 2);
    if (!improvements.length) improvements = rankedAsc.slice(0, 1);

    var res = {
      tab: 'marriage',
      lang: l,
      gender: gender,
      age: age,
      ageGroup: ageGroup,
      height: height,
      housing: housing.key,
      housingLabel: loc(housing, 'label', l),
      job: job.key,
      jobLabel: loc(job, 'label', l),
      lifestyle: lifeItems.map(function (it) { return it.key; }),
      annual: annual,
      netWorth: netWorth,
      incomeTop: incomeTop,
      wealthTop: wealthTop,
      scores: { econ: econ, housing: housingScore, stability: stability, life: life },
      categories: cats,
      total: total,
      grade: grade,
      gradeDesc: loc(grade, 'desc', l),
      strengths: strengths,
      improvements: improvements
    };
    res.shareCode = 'm-' + grade.grade + '-' + Math.round(total) + '-' + cats[0].pct + '-' +
      cats[1].pct + '-' + cats[2].pct + '-' + cats[3].pct + '-' + gender;
    return res;
  }

  // 공유 코드 파싱 — 입력값 없이 티어/등급 요약만 담는다.
  function parseShare(code) {
    if (!DATA || typeof code !== 'string') return null;
    var p = code.split('-');
    if (p[0] === 'w' && p.length === 5) {
      var tier = parseInt(p[1], 10), iTop = parseInt(p[2], 10), wTop = parseInt(p[3], 10);
      if (!(tier >= 1 && tier <= 10) || !(iTop >= 1 && iTop <= 100) || !(wTop >= 1 && wTop <= 100)) return null;
      if (!DATA.balance[p[4]]) return null;
      var t = DATA.tiers.filter(function (x) { return x.tier === tier; })[0];
      return { tab: 'wealth', tier: t, incomeTop: iTop, wealthTop: wTop, balanceKey: p[4], balance: DATA.balance[p[4]], combinedTop: null };
    }
    if (p[0] === 'm' && p.length === 8) {
      var g = parseInt(p[1], 10), total = parseFloat(p[2]);
      var pcts = [parseInt(p[3], 10), parseInt(p[4], 10), parseInt(p[5], 10), parseInt(p[6], 10)];
      var gender = p[7] === 'F' ? 'F' : (p[7] === 'M' ? 'M' : null);
      if (!(g >= 1 && g <= 10) || !(total >= 0 && total <= 100) || !gender) return null;
      for (var i = 0; i < 4; i++) if (!(pcts[i] >= 0 && pcts[i] <= 100)) return null;
      var grade = DATA.marriage.grades.filter(function (x) { return x.grade === g; })[0];
      return { tab: 'marriage', grade: grade, total: total, pcts: pcts, gender: gender };
    }
    return null;
  }

  function cloneDefaultStats() {
    var ds = DATA.defaultStats;
    return normalizeStats(ds) || JSON.parse(JSON.stringify(ds));
  }

  // 서버 통계를 안전한 형태로 정규화. 깨졌으면 기본 분포로 폴백.
  function normalizeStats(raw) {
    if (!DATA) return null;
    var ds = DATA.defaultStats;
    function ok(rawVal) {
      if (!rawVal || typeof rawVal !== 'object') return false;
      var tabs = ['wealth', 'marriage'];
      for (var i = 0; i < tabs.length; i++) {
        var tb = rawVal[tabs[i]];
        if (!tb || !tb.tiers || typeof tb.tiers !== 'object' || !tb.ages || typeof tb.ages !== 'object') return false;
      }
      return true;
    }
    var src = ok(raw) ? raw : ds;
    var out = {};
    ['wealth', 'marriage'].forEach(function (tab) {
      var tiers = {}; var total = 0;
      for (var i = 1; i <= 10; i++) {
        var n = Number(src[tab].tiers[String(i)]);
        tiers[String(i)] = isFinite(n) && n >= 0 ? Math.floor(n) : 0;
        total += tiers[String(i)];
      }
      var ages = {};
      for (var j = 0; j < DATA.ageGroups.length; j++) {
        var k = DATA.ageGroups[j].key;
        var m = Number(src[tab].ages[k]);
        ages[k] = isFinite(m) && m >= 0 ? Math.floor(m) : 0;
      }
      out[tab] = { tiers: tiers, ages: ages, total: total };
    });
    return out;
  }

  var Core = {
    clamp: clamp, round1: round1, formatNumber: formatNumber, formatManwon: formatManwon,
    formatUSD: formatUSD, formatMoney: formatMoney, formatTop: formatTop, ageGroupOfAge: ageGroupOfAge,
    percentileFor: percentileFor, scaleAnchors: scaleAnchors,
    incomeDistribution: incomeDistribution, wealthDistribution: wealthDistribution,
    tierForTop: tierForTop, balanceFor: balanceFor, wealthShareCode: wealthShareCode,
    computeWealth: computeWealth, computeMarriage: computeMarriage,
    gradeForScore: gradeForScore, ageScoreFor: ageScoreFor,
    parseShare: parseShare, normalizeStats: normalizeStats,
    statsFor: statsFor, limitsFor: limitsFor, loc: loc
  };
  if (global) global.GradeCore = Core;

  if (typeof document === 'undefined' || !DATA) return;

  // ───────────────────────── DOM 헬퍼 · 상태 ─────────────────────────

  function $(sel, root) { return (root || document).querySelector(sel); }
  function $$(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  var state = {
    tab: 'wealth',
    stats: cloneDefaultStats(),
    statsLive: false,
    statsError: false,
    wealthMode: 'annual',
    marriageMode: 'annual',
    wealthInput: null,
    marriageInput: null,
    wealthResult: null,
    marriageResult: null,
    shared: null,
    sharedCode: null,
    submitting: false,
    pendingSubmit: null
  };

  var STORE_KEY = 'grade_my_v1';

  function loadMine() {
    try {
      var raw = global.localStorage && global.localStorage.getItem(STORE_KEY);
      return raw ? JSON.parse(raw) : {};
    } catch (e) { return {}; }
  }
  function saveMine(patch) {
    try {
      if (!global.localStorage) return;
      var cur = loadMine();
      Object.keys(patch).forEach(function (k) { cur[k] = patch[k]; });
      global.localStorage.setItem(STORE_KEY, JSON.stringify(cur));
    } catch (e) { /* noop */ }
  }

  var toastTimer = null;
  function toast(msg) {
    var el = $('#toast');
    if (!el) return;
    el.textContent = msg;
    el.hidden = false;
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { el.hidden = true; }, 2800);
  }

  // ───────────────────────── 애드센스 ─────────────────────────

  var parkedAdIns = null;

  function activateAd(slotEl) {
    if (!slotEl || slotEl.getAttribute('data-ad-activated') === '1') return;
    if (!slotEl.classList.contains('ads-enabled')) return;
    var ins = $('.adsbygoogle', slotEl);
    if (!ins) return;
    slotEl.setAttribute('data-ad-activated', '1');
    try { (global.adsbygoogle = global.adsbygoogle || []).push({}); } catch (e) { /* noop */ }
  }

  function setupAds() {
    var slots = $$('.ad-slot');
    var enabled = !!(DATA.adsense && DATA.adsense.enabled);
    slots.forEach(function (slotEl) {
      var ins = $('.adsbygoogle', slotEl);
      if (ins) ins.setAttribute('data-ad-slot', DATA.adsense.slots[slotEl.getAttribute('data-slot')] || ins.getAttribute('data-ad-slot'));
      if (!enabled) return;
      slotEl.classList.add('ads-enabled');
      if (slotEl.getAttribute('data-slot') === 'mid') {
        if (ins && ins.parentNode) {
          parkedAdIns = ins;
          ins.parentNode.removeChild(ins);
        }
      } else {
        activateAd(slotEl);
      }
    });
  }

  function revealMidAd() {
    var mid = $('.ad-slot.ad-mid');
    if (!mid) return;
    if (parkedAdIns && !parkedAdIns.parentNode) {
      var ph = $('.ad-placeholder', mid);
      if (ph) mid.insertBefore(parkedAdIns, ph); else mid.appendChild(parkedAdIns);
      parkedAdIns = null;
    }
    activateAd(mid);
  }

  // ───────────────────────── 통계 로드 ─────────────────────────

  function setStatsNote() {
    var note = $('#stats-note');
    if (!note) return;
    if (state.statsError) {
      note.textContent = t('stats.fallbackNote');
      note.hidden = false;
    } else {
      note.hidden = true;
    }
  }

  function loadStats() {
    return fetch('/api/stats', { headers: { 'Accept': 'application/json' } })
      .then(function (r) { if (!r.ok) throw new Error('http ' + r.status); return r.json(); })
      .then(function (j) {
        if (!j || !j.ok || !j.stats) throw new Error('bad stats');
        state.stats = normalizeStats(j.stats);
        state.statsLive = true;
        state.statsError = false;
        setStatsNote();
        renderHeroCount();
        renderDistIfVisible();
        return state.stats;
      })
      .catch(function () {
        state.stats = cloneDefaultStats();
        state.statsLive = false;
        state.statsError = true;
        setStatsNote();
        renderHeroCount();
        renderDistIfVisible();
        return state.stats;
      });
  }

  function renderHeroCount() {
    var el = $('#hero-count');
    if (el) el.textContent = formatNumber(state.stats.wealth.total + state.stats.marriage.total);
  }

  // ───────────────────────── 탭 ─────────────────────────

  function setTab(tab, opts) {
    if (tab !== 'wealth' && tab !== 'marriage') tab = 'wealth';
    state.tab = tab;
    $$('.tab-btn').forEach(function (b) {
      var active = b.getAttribute('data-tab') === tab;
      b.classList.toggle('active', active);
      b.setAttribute('aria-selected', active ? 'true' : 'false');
      b.tabIndex = active ? 0 : -1;
    });
    $$('.tab-panel').forEach(function (p) {
      p.hidden = p.getAttribute('data-panel') !== tab;
    });
    try {
      var url = new URL(global.location.href);
      if (!url.searchParams.get('r')) url.searchParams.set('tab', tab);
      else url.searchParams.delete('tab');
      global.history.replaceState(null, '', url.pathname + (url.searchParams.toString() ? '?' + url.searchParams.toString() : '') + url.hash);
    } catch (e) { /* noop */ }
    if (opts && opts.scroll) {
      var anchor = $('#tab-anchor');
      if (anchor && anchor.scrollIntoView) anchor.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }

  // ───────────────────────── 렌더: 연봉·자산 10티어 ─────────────────────────

  function compareBarHtml(label, mine, avg, fmt) {
    var top = Math.max(Math.abs(mine), Math.abs(avg), 1);
    var minePct = clamp((Math.max(mine, 0) / top) * 100, 0, 100);
    var avgPct = clamp((Math.max(avg, 0) / top) * 100, 0, 100);
    return '<div class="cmp-row">' +
      '<div class="cmp-head"><span class="cmp-label">' + esc(label) + '</span>' +
      '<span class="cmp-mine">' + t('wr.compareMine', { v: esc(fmt(mine)) }) + '</span>' +
      '<span class="cmp-avg">' + t('wr.compareAvg', { v: esc(fmt(avg)) }) + '</span></div>' +
      '<div class="cmp-track"><div class="cmp-fill mine" style="width:' + minePct.toFixed(1) + '%"></div>' +
      '<div class="cmp-marker avg" style="left:' + avgPct.toFixed(1) + '%"></div></div>' +
      '</div>';
  }

  function renderDistribution(tab, highlightTier) {
    var el = $('.dist-chart[data-tab="' + tab + '"]');
    if (!el) return;
    var st = state.stats[tab];
    var total = st.total || 0;
    var max = 1;
    for (var i = 1; i <= 10; i++) max = Math.max(max, st.tiers[String(i)] || 0);
    var html = '';
    for (var tr = 10; tr >= 1; tr--) {
      var n = st.tiers[String(tr)] || 0;
      var pct = total ? (n / total) * 100 : 0;
      var w = total ? Math.max(2, (n / max) * 100) : 0;
      var tierDef = DATA.tiers.filter(function (x) { return x.tier === tr; })[0];
      var hi = highlightTier === tr;
      html += '<div class="dist-row' + (hi ? ' hi' : '') + '">' +
        '<span class="dist-name">' + tierDef.emoji + ' ' + esc(loc(tierDef, 'name')) + '</span>' +
        '<span class="dist-track"><span class="dist-fill" style="width:' + w.toFixed(1) + '%"></span></span>' +
        '<span class="dist-val">' + (total ? pct.toFixed(1) + '%' : '-') + '</span></div>';
    }
    el.innerHTML = html;
    var tot = $('.dist-total[data-tab="' + tab + '"]');
    if (tot) tot.textContent = formatNumber(total);
    var note = $('.dist-note[data-tab="' + tab + '"]');
    if (note) note.textContent = state.statsError
      ? t('dist.fallback')
      : (state.statsLive ? t('dist.live') : t('dist.baseline'));
  }

  function renderWealthResult(res) {
    state.wealthResult = res;
    var v = $('#wealth-result');
    if (!v) return;
    var lg = res.lang || lang();
    var fmt = function (x) { return formatMoney(x, lg); };
    $('#wr-emoji').textContent = res.tier.emoji;
    $('#wr-tier-name').textContent = loc(res.tier, 'name', lg);
    $('#wr-tier-badge').textContent = t('wr.badge', { tier: res.tier.tier });
    $('#wr-topline').textContent = t('wr.topline', { top: formatTop(res.combinedTop), label: loc(res.tier, 'topLabel', lg) });
    $('#wr-tier-desc').textContent = loc(res.tier, 'desc', lg);
    $('#wr-income-top').textContent = t('wr.top', { top: formatTop(res.incomeTop) });
    $('#wr-wealth-top').textContent = t('wr.top', { top: formatTop(res.wealthTop) });
    $('#wr-combined-top').textContent = t('wr.top', { top: formatTop(res.combinedTop) });

    $('#wr-balance-title').textContent = res.balance.title;
    $('#wr-balance-msg').textContent = res.balance.msg;
    $('#wr-balance-tip').textContent = '💡 ' + res.balance.tip;
    $('#wr-balance').setAttribute('data-balance', res.balance.key);

    var cmp = $('#wr-compare');
    cmp.innerHTML =
      compareBarHtml(t('wr.compareIncome'), res.compare.income.mine, res.compare.income.average, fmt) +
      compareBarHtml(t('wr.compareWealth'), res.compare.wealth.mine, res.compare.wealth.average, fmt);
    $('#wr-compare-note').textContent = t('wr.compareNote', {
      i: fmt(res.compare.income.median),
      w: fmt(res.compare.wealth.median),
      hhLabel: res.compare.wealth.hhRef.label,
      hhVal: fmt(res.compare.wealth.hhRef.value)
    });

    renderDistribution('wealth', res.tier.tier);
    var shareUrl = DATA.site.url + '/?tab=wealth&r=' + res.shareCode;
    $('#wr-share-url').textContent = shareUrl.replace(/^https:\/\//, '');
    var note = $('#wealth-result .result-stats-note');
    if (note && !note.textContent) note.textContent = '';

    v.hidden = false;
    $('#wealth-form-card').classList.add('has-result');
    revealMidAd();
  }

  function readWealthInput() {
    var ageGroup = $('#w-age').value;
    var rawSalary = Number(String($('#w-salary').value).replace(/[^0-9.]/g, ''));
    var rawWorth = Number(String($('#w-worth').value).replace(/[^0-9.\-]/g, ''));
    var annual = state.wealthMode === 'monthly' ? rawSalary * 12 : rawSalary;
    var household = ($('input[name="w-household"]:checked') || {}).value || 'single';
    return { ageGroup: ageGroup, rawSalary: rawSalary, rawWorth: rawWorth, annual: annual, household: household,
             salaryEmpty: $('#w-salary').value.trim() === '', worthEmpty: $('#w-worth').value.trim() === '' };
  }

  function onWealthSubmit(e) {
    e.preventDefault();
    var errEl = $('#wealth-error');
    errEl.hidden = true;
    var inp = readWealthInput();
    var lim = limitsFor(lang());
    if (!inp.ageGroup) { showErr(errEl, t('js.errAgeGroup')); return; }
    if (inp.salaryEmpty || !isFinite(inp.rawSalary)) { showErr(errEl, t('js.errSalary')); return; }
    if (inp.worthEmpty || !isFinite(inp.rawWorth)) { showErr(errEl, t('js.errWorth')); return; }
    if (inp.annual < 0 || inp.annual > lim.annualMax) { showErr(errEl, t('js.errSalaryRange')); return; }
    if (inp.rawWorth < lim.worthMin || inp.rawWorth > lim.worthMax) { showErr(errEl, t('js.errWorthRange')); return; }
    var input = { ageGroup: inp.ageGroup, annual: inp.annual, netWorth: inp.rawWorth, household: inp.household };
    var res = computeWealth(input, lang());
    if (!res) { showErr(errEl, t('js.errCheck')); return; }
    state.wealthInput = input;
    renderWealthResult(res);
    saveMine({ wealth: { tier: res.tier.tier, shareCode: res.shareCode, top: res.combinedTop } });
    submitResult('wealth', res.tier.tier, res.ageGroup);
    try { $('#wealth-result').scrollIntoView({ behavior: 'smooth', block: 'start' }); } catch (e2) { /* noop */ }
  }

  // ───────────────────────── 렌더: 결혼 시장 등급 ─────────────────────────

  function renderMarriageResult(res) {
    state.marriageResult = res;
    var v = $('#marriage-result');
    if (!v) return;
    var lg = res.lang || lang();
    $('#mr-grade-code').textContent = res.grade.code;
    $('#mr-grade-num').textContent = t('mr.badge', { grade: res.grade.grade });
    $('#mr-total').textContent = t('mr.total', { total: (Math.round(res.total * 10) / 10) });
    $('#mr-gender').textContent = res.gender === 'M' ? t('mr.groomLabel') : t('mr.brideLabel');
    $('#mr-grade-desc').textContent = res.gradeDesc || loc(res.grade, 'desc', lg);

    var bars = $('#mr-bars');
    bars.innerHTML = res.categories.map(function (c) {
      return '<div class="mr-bar-row">' +
        '<div class="mr-bar-head"><span class="mr-bar-label">' + c.emoji + ' ' + esc(c.label) + '</span>' +
        '<span class="mr-bar-score">' + t('mr.scoreOf', { score: c.score, max: c.max }) + '</span></div>' +
        '<div class="mr-track"><div class="mr-fill" style="width:' + c.pct + '%"></div></div>' +
        '<div class="mr-pct">' + c.pct + '%</div></div>';
    }).join('');

    var str = $('#mr-strengths');
    str.innerHTML = res.strengths.map(function (c) {
      return '<li><b>' + c.emoji + ' ' + esc(c.label) + ' (' + c.pct + '%)</b><span>' + esc(c.strengthMsg) + '</span></li>';
    }).join('');

    var imp = $('#mr-improvements');
    imp.innerHTML = res.improvements.map(function (c) {
      return '<li><b>' + c.emoji + ' ' + esc(c.label) + ' (' + c.pct + '%)</b><span>' + esc(c.improveMsg) + '</span></li>';
    }).join('');

    $('#mr-meta').textContent = t('mr.meta', {
      age: res.age, housing: res.housingLabel, job: res.jobLabel,
      i: formatTop(res.incomeTop), w: formatTop(res.wealthTop)
    });

    renderDistribution('marriage', res.grade.grade);
    var shareUrl = DATA.site.url + '/?tab=marriage&r=' + res.shareCode;
    $('#mr-share-url').textContent = shareUrl.replace(/^https:\/\//, '');

    v.hidden = false;
    $('#marriage-form-card').classList.add('has-result');
    revealMidAd();
  }

  function onMarriageSubmit(e) {
    e.preventDefault();
    var errEl = $('#marriage-error');
    errEl.hidden = true;
    var lg = lang();
    var lim = limitsFor(lg);
    var gender = ($('input[name="m-gender"]:checked') || {}).value || '';
    var age = Number($('#m-age').value);
    var rawSalary = Number(String($('#m-salary').value).replace(/[^0-9.]/g, ''));
    var rawWorth = Number(String($('#m-worth').value).replace(/[^0-9.\-]/g, ''));
    var mAnnual = state.marriageMode === 'monthly' ? rawSalary * 12 : rawSalary;
    var salaryEmpty = $('#m-salary').value.trim() === '';
    var worthEmpty = $('#m-worth').value.trim() === '';
    var housing = $('#m-housing').value;
    var height = Number($('#m-height').value);
    var job = $('#m-job').value;
    var lifestyle = $$('input[name="m-life"]:checked').map(function (el) { return el.value; });
    if (!gender) { showErr(errEl, t('js.errGender')); return; }
    if (!isFinite(age) || age < 20 || age > 69) { showErr(errEl, t('js.errAge')); return; }
    if (salaryEmpty || !isFinite(rawSalary)) { showErr(errEl, t('js.errSalary')); return; }
    if (worthEmpty || !isFinite(rawWorth)) { showErr(errEl, t('js.errWorth')); return; }
    if (mAnnual < 0 || mAnnual > lim.annualMax || rawWorth < lim.worthMin || rawWorth > lim.worthMax) { showErr(errEl, t('js.errRange2')); return; }
    if (!isFinite(height) || height < 140 || height > 210) { showErr(errEl, t('js.errHeight')); return; }
    if (!housing) { showErr(errEl, t('js.errHousing')); return; }
    if (!job) { showErr(errEl, t('js.errJob')); return; }
    var input = { gender: gender, age: age, annual: mAnnual, netWorth: rawWorth, housing: housing, height: height, job: job, lifestyle: lifestyle };
    var res = computeMarriage(input, lg);
    if (!res) { showErr(errEl, t('js.errCheck')); return; }
    state.marriageInput = input;
    renderMarriageResult(res);
    saveMine({ marriage: { grade: res.grade.grade, code: res.grade.code, shareCode: res.shareCode, total: res.total } });
    submitResult('marriage', res.grade.grade, res.ageGroup);
    try { $('#marriage-result').scrollIntoView({ behavior: 'smooth', block: 'start' }); } catch (e2) { /* noop */ }
  }

  function showErr(el, msg) {
    if (!el) return;
    el.textContent = msg;
    el.hidden = false;
  }

  // ───────────────────────── 익명 통계 제출 (입력값 전송 없음) ─────────────────────────

  function submitResult(tab, tier, ageGroup) {
    if (state.submitting) {
      state.pendingSubmit = { tab: tab, tier: tier, ageGroup: ageGroup };
      return;
    }
    state.submitting = true;
    var finish = function () {
      state.submitting = false;
      if (state.pendingSubmit) {
        var next = state.pendingSubmit;
        state.pendingSubmit = null;
        submitResult(next.tab, next.tier, next.ageGroup);
      }
    };
    fetch('/api/submit', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ tab: tab, tier: tier, ageGroup: ageGroup, website: '' })
    }).then(function (r) { return r.json().catch(function () { return null; }); })
      .then(function (j) {
        if (j && j.ok && j.stats) {
          state.stats = normalizeStats(j.stats);
          state.statsLive = true;
          state.statsError = false;
        }
        setStatsNote();
        renderHeroCount();
        renderDistIfVisible();
        var note = $(tab === 'wealth' ? '#wealth-result .result-stats-note' : '#marriage-result .result-stats-note');
        if (note) note.textContent = (j && j.ok) ? t('js.statsAdded') : t('js.statsPending');
        finish();
      })
      .catch(function () {
        state.statsError = true;
        setStatsNote();
        renderDistIfVisible();
        var note = $(tab === 'wealth' ? '#wealth-result .result-stats-note' : '#marriage-result .result-stats-note');
        if (note) note.textContent = t('dist.fallback');
        finish();
      });
  }

  function renderDistIfVisible() {
    if (state.shared) return;
    var wv = $('#wealth-result'), mv = $('#marriage-result');
    if (state.tab === 'wealth' && wv && !wv.hidden && state.wealthResult) renderDistribution('wealth', state.wealthResult.tier.tier);
    if (state.tab === 'marriage' && mv && !mv.hidden && state.marriageResult) renderDistribution('marriage', state.marriageResult.grade.grade);
  }

  // ───────────────────────── 공유 결과 · 친구와 비교 ─────────────────────────

  function renderShared(parsed) {
    state.shared = parsed;
    var box = $('#shared-view');
    if (!box) return;
    var lg = lang();
    var mine = loadMine();
    var html = '';
    if (parsed.tab === 'wealth') {
      var tier = parsed.tier;
      html = '<p class="shared-kicker">' + esc(t('shared.kicker')) + '</p>' +
        '<div class="shared-hero"><span class="shared-emoji">' + tier.emoji + '</span>' +
        '<h2 class="shared-title">' + esc(loc(tier, 'name', lg)) + '</h2>' +
        '<p class="shared-sub">' + esc(t('shared.wealthSub', { tier: tier.tier, i: parsed.incomeTop, w: parsed.wealthTop })) + '</p>' +
        '<p class="shared-balance">' + esc(loc(parsed.balance, 'title', lg)) + '</p></div>';
      var mw = mine.wealth;
      if (mw && mw.tier) {
        var diff = mw.tier - tier.tier;
        var msg = diff === 0 ? t('shared.sameTier') : (diff > 0 ? t('shared.myTierHigher', { d: diff }) : t('shared.friendTierHigher', { d: -diff }));
        html += '<div class="compare-box"><p class="compare-title">' + esc(t('shared.compareTitle')) + '</p>' +
          '<div class="compare-two"><div><span>' + esc(t('shared.friend')) + '</span><b>' + esc(t('shared.friendTier', { emoji: tier.emoji, tier: tier.tier })) + '</b></div>' +
          '<div class="vs">VS</div>' +
          '<div><span>' + esc(t('shared.me')) + '</span><b>' + esc(t('shared.myTier', { tier: mw.tier })) + '</b></div></div>' +
          '<p class="compare-msg">' + esc(msg) + '</p></div>';
      }
      html += '<button type="button" class="btn btn-primary btn-lg" id="go-measure">' + esc(t('shared.goMeasure')) + '</button>';
    } else {
      var g = parsed.grade;
      var catDefs = DATA.marriage.categories;
      html = '<p class="shared-kicker">' + esc(t('shared.kicker')) + '</p>' +
        '<div class="shared-hero"><span class="shared-grade">' + esc(g.code) + '</span>' +
        '<h2 class="shared-title">' + esc(t('shared.marriageTitle', { g: g.grade, code: g.code })) + '</h2>' +
        '<p class="shared-sub">' + esc(t('shared.marriageSub', { gender: parsed.gender === 'M' ? t('shared.groom') : t('shared.bride'), total: parsed.total })) + '</p>' +
        '<p class="shared-balance">' + esc(loc(g, 'desc', lg)) + '</p></div>' +
        '<div class="shared-bars">' + catDefs.map(function (c, i) {
          return '<div class="mr-bar-row"><div class="mr-bar-head"><span class="mr-bar-label">' + c.emoji + ' ' + esc(loc(c, 'label', lg)) + '</span>' +
            '<span class="mr-bar-score"><b>' + parsed.pcts[i] + '%</b></span></div>' +
            '<div class="mr-track"><div class="mr-fill" style="width:' + parsed.pcts[i] + '%"></div></div></div>';
        }).join('') + '</div>';
      var mm = mine.marriage;
      if (mm && mm.grade) {
        var gd = mm.grade - g.grade;
        var gmsg = gd === 0 ? t('shared.sameGrade') : (gd > 0 ? t('shared.myGradeHigher', { d: gd }) : t('shared.friendGradeHigher', { d: -gd }));
        html += '<div class="compare-box"><p class="compare-title">' + esc(t('shared.compareTitle')) + '</p>' +
          '<div class="compare-two"><div><span>' + esc(t('shared.friend')) + '</span><b>' + esc(t('shared.friendGrade', { code: g.code, g: g.grade })) + '</b></div>' +
          '<div class="vs">VS</div>' +
          '<div><span>' + esc(t('shared.me')) + '</span><b>' + esc(t('shared.myGrade', { code: mm.code, g: mm.grade })) + '</b></div></div>' +
          '<p class="compare-msg">' + esc(gmsg) + '</p></div>';
      }
      html += '<button type="button" class="btn btn-primary btn-lg" id="go-measure">' + esc(t('shared.goMeasure')) + '</button>';
    }
    box.innerHTML = html;
    box.hidden = false;
    var app = $('#app-section');
    if (app) app.hidden = true;
    var go = $('#go-measure');
    if (go) go.addEventListener('click', function () {
      box.hidden = true;
      if (app) app.hidden = false;
      state.shared = null;
      setTab(parsed.tab, { scroll: true });
      try {
        var url = new URL(global.location.href);
        url.searchParams.delete('r');
        url.searchParams.set('tab', parsed.tab);
        global.history.replaceState(null, '', url.pathname + '?' + url.searchParams.toString());
      } catch (e) { /* noop */ }
    });
  }

  // ───────────────────────── 공유: 링크 복사 · PNG ─────────────────────────

  function copyText(text) {
    if (global.navigator && navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text).then(function () { return true; }).catch(function () { return fallbackCopy(text); });
    }
    return Promise.resolve(fallbackCopy(text));
  }
  function fallbackCopy(text) {
    try {
      var ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed'; ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      var ok = document.execCommand('copy');
      document.body.removeChild(ta);
      return ok;
    } catch (e) { return false; }
  }

  function downloadCanvas(canvas, filename) {
    return new Promise(function (resolve) {
      if (canvas.toBlob) {
        canvas.toBlob(function (blob) {
          if (!blob) { resolve(false); return; }
          var url = URL.createObjectURL(blob);
          var a = document.createElement('a');
          a.href = url; a.download = filename;
          document.body.appendChild(a); a.click(); document.body.removeChild(a);
          setTimeout(function () { URL.revokeObjectURL(url); }, 4000);
          resolve(true);
        }, 'image/png');
      } else {
        resolve(false);
      }
    });
  }

  function roundRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  function drawCardBase(ctx, W, H, gradA, gradB, lg) {
    var g = ctx.createLinearGradient(0, 0, W, H);
    g.addColorStop(0, gradA); g.addColorStop(1, gradB);
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = 'rgba(255,255,255,0.08)';
    ctx.beginPath(); ctx.arc(W - 120, 150, 280, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.arc(80, H - 160, 220, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = 'rgba(255,255,255,0.94)';
    ctx.font = '800 46px "Noto Sans KR","Apple SD Gothic Neo",sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText(loc(DATA.site, 'name', lg), 72, 118);
    ctx.font = '600 27px "Noto Sans KR","Apple SD Gothic Neo",sans-serif';
    ctx.fillStyle = 'rgba(255,255,255,0.78)';
    ctx.fillText(loc(DATA.site, 'subtitle', lg), 72, 162);
    ctx.textAlign = 'center';
    ctx.fillStyle = 'rgba(255,255,255,0.86)';
    ctx.font = '700 30px "Noto Sans KR","Apple SD Gothic Neo",sans-serif';
    ctx.fillText('grade.1yeol.com', W / 2, H - 52);
  }

  function wrapText(ctx, text, cx, y, maxWidth, lineHeight, maxLines) {
    var words = String(text).split(' ');
    var line = '', lines = [];
    for (var i = 0; i < words.length; i++) {
      var test = line ? line + ' ' + words[i] : words[i];
      if (ctx.measureText(test).width > maxWidth && line) {
        lines.push(line); line = words[i];
        if (lines.length === maxLines) break;
      } else { line = test; }
    }
    if (lines.length < maxLines && line) lines.push(line);
    for (var j = 0; j < lines.length; j++) ctx.fillText(lines[j], cx, y + j * lineHeight);
  }

  function renderWealthCard(res) {
    var canvas = $('#result-canvas');
    if (!canvas) return Promise.resolve(false);
    var lg = res.lang || lang();
    var fmt = function (x) { return formatMoney(x, lg); };
    var ctx = canvas.getContext('2d');
    var W = 1080, H = 1350;
    var palette = { 10: ['#1b2a6b', '#6f4bd8'], 9: ['#25205e', '#8b5cf6'], 8: ['#173f6b', '#3f8bd8'], 7: ['#12483b', '#2fa57d'], 6: ['#4a3810', '#d9a21b'], 5: ['#3f4654', '#8391a6'], 4: ['#4a3223', '#b0764a'], 3: ['#204a2c', '#57a05c'], 2: ['#24422b', '#6ca86b'], 1: ['#2b3a4a', '#6a8aa6'] };
    var pal = palette[res.tier.tier] || palette[5];
    drawCardBase(ctx, W, H, pal[0], pal[1], lg);

    ctx.textAlign = 'center';
    ctx.fillStyle = 'rgba(255,255,255,0.82)';
    ctx.font = '600 32px "Noto Sans KR","Apple SD Gothic Neo",sans-serif';
    ctx.fillText(t('card.wealthKicker'), W / 2, 250);

    ctx.font = '170px sans-serif';
    ctx.fillText(res.tier.emoji, W / 2, 470);

    ctx.fillStyle = '#ffffff';
    ctx.font = '900 84px "Noto Sans KR","Apple SD Gothic Neo",sans-serif';
    ctx.fillText(loc(res.tier, 'name', lg), W / 2, 604);

    ctx.fillStyle = 'rgba(255,255,255,0.88)';
    ctx.font = '700 38px "Noto Sans KR","Apple SD Gothic Neo",sans-serif';
    ctx.fillText(t('card.tierLine', { tier: res.tier.tier, top: formatTop(res.combinedTop) }), W / 2, 680);

    var cards = [
      { label: t('card.income'), value: fmt(res.annual), top: t('card.topPrefix', { top: formatTop(res.incomeTop) }) },
      { label: t('card.wealth'), value: fmt(res.netWorth), top: t('card.topPrefix', { top: formatTop(res.wealthTop) }) },
      { label: t('card.combined'), value: t('card.topPrefix', { top: formatTop(res.combinedTop) }), top: loc(res.tier, 'topLabel', lg) }
    ];
    var cw = 296, gap = 24, sx = (W - (cw * 3 + gap * 2)) / 2, cy = 746, ch = 200;
    for (var i = 0; i < 3; i++) {
      var x = sx + i * (cw + gap);
      ctx.fillStyle = 'rgba(255,255,255,0.14)';
      roundRect(ctx, x, cy, cw, ch, 28); ctx.fill();
      ctx.fillStyle = 'rgba(255,255,255,0.75)';
      ctx.font = '600 27px "Noto Sans KR","Apple SD Gothic Neo",sans-serif';
      ctx.fillText(cards[i].label, x + cw / 2, cy + 50);
      ctx.fillStyle = '#ffffff';
      ctx.font = '800 38px "Noto Sans KR","Apple SD Gothic Neo",sans-serif';
      ctx.fillText(cards[i].value, x + cw / 2, cy + 112);
      ctx.fillStyle = 'rgba(255,255,255,0.86)';
      ctx.font = '700 26px "Noto Sans KR","Apple SD Gothic Neo",sans-serif';
      ctx.fillText(cards[i].top, x + cw / 2, cy + 160);
    }

    ctx.fillStyle = 'rgba(255,255,255,0.16)';
    roundRect(ctx, 72, 1000, W - 144, 190, 30); ctx.fill();
    ctx.fillStyle = '#ffffff';
    ctx.font = '800 42px "Noto Sans KR","Apple SD Gothic Neo",sans-serif';
    ctx.fillText(res.balance.title, W / 2, 1064);
    ctx.fillStyle = 'rgba(255,255,255,0.88)';
    ctx.font = '500 27px "Noto Sans KR","Apple SD Gothic Neo",sans-serif';
    wrapText(ctx, res.balance.msg, W / 2, 1116, W - 220, 38, 2);

    ctx.fillStyle = 'rgba(255,255,255,0.72)';
    ctx.font = '500 21px "Noto Sans KR","Apple SD Gothic Neo",sans-serif';
    ctx.fillText(t('card.sourceNote'), W / 2, H - 100);

    return downloadCanvas(canvas, 'grade-wealth-' + res.tier.tier + 'tier' + (lg === 'en' ? '-en' : '') + '.png');
  }

  function renderMarriageCard(res) {
    var canvas = $('#result-canvas');
    if (!canvas) return Promise.resolve(false);
    var lg = res.lang || lang();
    var ctx = canvas.getContext('2d');
    var W = 1080, H = 1350;
    var pal = res.gender === 'M' ? ['#3a1c4f', '#c05a9a'] : ['#4a1b3a', '#e07b6c'];
    drawCardBase(ctx, W, H, pal[0], pal[1], lg);

    ctx.textAlign = 'center';
    ctx.fillStyle = 'rgba(255,255,255,0.82)';
    ctx.font = '600 32px "Noto Sans KR","Apple SD Gothic Neo",sans-serif';
    ctx.fillText(t(res.gender === 'M' ? 'card.marriageKickerGroom' : 'card.marriageKickerBride'), W / 2, 250);

    ctx.fillStyle = '#ffffff';
    ctx.font = '900 180px "Noto Sans KR","Apple SD Gothic Neo",sans-serif';
    ctx.fillText(res.grade.code, W / 2, 462);

    ctx.font = '800 52px "Noto Sans KR","Apple SD Gothic Neo",sans-serif';
    ctx.fillText(t('card.marriageLine', { g: res.grade.grade, total: (Math.round(res.total * 10) / 10) }), W / 2, 556);

    var by = 650;
    for (var i = 0; i < res.categories.length; i++) {
      var c = res.categories[i];
      ctx.textAlign = 'left';
      ctx.fillStyle = 'rgba(255,255,255,0.92)';
      ctx.font = '700 32px "Noto Sans KR","Apple SD Gothic Neo",sans-serif';
      ctx.fillText(c.emoji + ' ' + c.label, 90, by);
      ctx.textAlign = 'right';
      ctx.fillText(c.pct + '% (' + c.score + '/' + c.max + ')', W - 90, by);
      ctx.fillStyle = 'rgba(255,255,255,0.22)';
      roundRect(ctx, 90, by + 18, W - 180, 26, 13); ctx.fill();
      ctx.fillStyle = '#ffd76a';
      roundRect(ctx, 90, by + 18, Math.max(26, (W - 180) * c.pct / 100), 26, 13); ctx.fill();
      by += 104;
    }

    ctx.textAlign = 'center';
    ctx.fillStyle = 'rgba(255,255,255,0.16)';
    roundRect(ctx, 72, 1080, W - 144, 146, 28); ctx.fill();
    ctx.fillStyle = '#ffffff';
    ctx.font = '800 38px "Noto Sans KR","Apple SD Gothic Neo",sans-serif';
    ctx.fillText(t('card.strengths', { list: res.strengths.map(function (c) { return c.label; }).join(' · ') }), W / 2, 1140);
    ctx.fillStyle = 'rgba(255,255,255,0.86)';
    ctx.font = '500 24px "Noto Sans KR","Apple SD Gothic Neo",sans-serif';
    ctx.fillText(t('card.marriageNote'), W / 2, 1192);

    return downloadCanvas(canvas, 'grade-marriage-' + res.grade.code.replace('+', 'p') + (lg === 'en' ? '-en' : '') + '.png');
  }

  // ───────────────────────── 이벤트 연결 ─────────────────────────

  function updateModeLabels(grp, mode) {
    var target = grp.getAttribute('data-target');
    var label = $(grp.getAttribute('data-label'));
    var input = $(target);
    if (input) input.placeholder = mode === 'monthly' ? t('js.placeholderMonthly') : t('js.placeholderAnnual');
    if (label) {
      var keyBase = grp.getAttribute('data-for') === 'wealth' ? 'wf.' : 'mf.';
      label.textContent = t(keyBase + (mode === 'monthly' ? 'salaryMonthly' : 'salary'));
    }
  }

  function init() {
    $$('.tab-btn').forEach(function (b) {
      b.addEventListener('click', function () { setTab(b.getAttribute('data-tab')); });
    });

    $$('.mode-toggle').forEach(function (grp) {
      var target = grp.getAttribute('data-target');
      $$('button', grp).forEach(function (btn) {
        btn.addEventListener('click', function () {
          var mode = btn.getAttribute('data-mode');
          if (grp.getAttribute('data-for') === 'wealth') state.wealthMode = mode;
          else state.marriageMode = mode;
          $$('button', grp).forEach(function (b2) {
            var on = b2 === btn;
            b2.classList.toggle('active', on);
            b2.setAttribute('aria-pressed', on ? 'true' : 'false');
          });
          var input = $(target);
          if (input) input.value = '';
          updateModeLabels(grp, mode);
        });
      });
    });

    $$('input[inputmode="decimal"], input[inputmode="numeric"]').forEach(function (inp) {
      inp.addEventListener('input', function () {
        var v = inp.value.replace(inp.getAttribute('inputmode') === 'numeric' ? /[^0-9]/g : /[^0-9.\-]/g, '');
        if (v !== inp.value) inp.value = v;
      });
    });

    var wf = $('#wealth-form-card');
    if (wf) wf.addEventListener('submit', onWealthSubmit);
    var mf = $('#marriage-form-card');
    if (mf) mf.addEventListener('submit', onMarriageSubmit);

    var saveW = $('#wr-save-png');
    if (saveW) saveW.addEventListener('click', function () {
      if (!state.wealthResult) return;
      renderWealthCard(state.wealthResult).then(function (ok) { toast(ok ? t('js.toastPngOk') : t('js.toastPngFail')); });
    });
    var saveM = $('#mr-save-png');
    if (saveM) saveM.addEventListener('click', function () {
      if (!state.marriageResult) return;
      renderMarriageCard(state.marriageResult).then(function (ok) { toast(ok ? t('js.toastPngOk') : t('js.toastPngFail')); });
    });

    var copyW = $('#wr-copy-link');
    if (copyW) copyW.addEventListener('click', function () {
      if (!state.wealthResult) return;
      var url = DATA.site.url + '/?tab=wealth&r=' + state.wealthResult.shareCode;
      copyText(url).then(function (ok) {
        toast(ok ? t('js.toastCopyOk') : t('js.copyFailLong'));
        if (ok) state.lastCopyOk = true;
      });
    });
    var copyM = $('#mr-copy-link');
    if (copyM) copyM.addEventListener('click', function () {
      if (!state.marriageResult) return;
      var url = DATA.site.url + '/?tab=marriage&r=' + state.marriageResult.shareCode;
      copyText(url).then(function (ok) {
        toast(ok ? t('js.toastCopyOk') : t('js.copyFailLong'));
        if (ok) state.lastCopyOk = true;
      });
    });

    var retryW = $('#wr-retry');
    if (retryW) retryW.addEventListener('click', function () {
      $('#wealth-result').hidden = true;
      $('#wealth-form-card').classList.remove('has-result');
      var f = $('#wealth-form-card'); if (f) f.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
    var retryM = $('#mr-retry');
    if (retryM) retryM.addEventListener('click', function () {
      $('#marriage-result').hidden = true;
      $('#marriage-form-card').classList.remove('has-result');
      var f = $('#marriage-form-card'); if (f) f.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });

    // 언어 전환 시 현재 화면을 새 언어로 다시 렌더
    document.addEventListener('grade:langchange', function () {
      setStatsNote();
      renderHeroCount();
      $$('.mode-toggle').forEach(function (grp) {
        var mode = grp.getAttribute('data-for') === 'wealth' ? state.wealthMode : state.marriageMode;
        updateModeLabels(grp, mode);
      });
      if (state.wealthInput) {
        state.wealthResult = computeWealth(state.wealthInput, lang());
        renderWealthResult(state.wealthResult);
      }
      if (state.marriageInput) {
        state.marriageResult = computeMarriage(state.marriageInput, lang());
        renderMarriageResult(state.marriageResult);
      }
      if (state.shared) renderShared(state.shared);
      else renderDistIfVisible();
    });

    var params = new URLSearchParams(global.location.search);
    var shareCode = params.get('r');
    var parsed = shareCode ? parseShare(shareCode) : null;
    if (parsed) {
      state.sharedCode = shareCode;
      renderShared(parsed);
    } else {
      setTab(params.get('tab') === 'marriage' ? 'marriage' : 'wealth');
    }

    setupAds();
    renderHeroCount();
    loadStats();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();

})(typeof window !== 'undefined' ? window : this);
