// 💎 당신의 순위는? / What's Your Rank? (grade.1yeol.com) — 언어 결정 · UI 문구 전환 (의존성 없음, 외부 요청 0건)
// 우선순위: 1) URL 쿼리 ?lang=ko|en  2) 경로 /en  3) localStorage(grade_lang)  4) navigator.language
(function (global) {
  'use strict';

  var DICT = (global.GRADE_DATA && global.GRADE_DATA.i18n) || { ko: {}, en: {} };
  var STORAGE_KEY = 'grade_lang';
  var current = 'ko';

  function normalizeCode(v) {
    v = String(v == null ? '' : v).trim().toLowerCase();
    if (v === 'en' || v === 'en-us' || v === 'en-gb' || v === 'english') return 'en';
    if (v === 'ko' || v === 'kr' || v === 'ko-kr' || v === 'korean') return 'ko';
    return '';
  }

  function detectLang() {
    try {
      var q = normalizeCode(new URLSearchParams(global.location.search).get('lang'));
      if (q) return q;
    } catch (e) { /* 구형 브라우저 */ }
    if (/^\/en(\/|\.html|$)/i.test(global.location.pathname)) return 'en';
    try {
      var saved = normalizeCode(global.localStorage.getItem(STORAGE_KEY));
      if (saved) return saved;
    } catch (e) { /* 저장소 차단 */ }
    var nav = (global.navigator && global.navigator.languages && global.navigator.languages[0]) ||
      (global.navigator && global.navigator.language) || '';
    return /^ko(\b|-|_|$)/i.test(nav) ? 'ko' : 'en';
  }

  function tableFor(lang) {
    return DICT[lang] || DICT.ko || {};
  }

  function t(key, vars) {
    var table = tableFor(current);
    var s = Object.prototype.hasOwnProperty.call(table, key) ? table[key] : (DICT.ko ? DICT.ko[key] : undefined);
    if (s == null) s = key;
    if (typeof s === 'string' && vars) {
      s = s.replace(/\{(\w+)\}/g, function (m, k) {
        return vars[k] != null ? String(vars[k]) : m;
      });
    }
    return s;
  }

  function getLang() { return current; }
  function localeTag() { return current === 'en' ? 'en-US' : 'ko-KR'; }

  function stripHtml(s) {
    return String(s == null ? '' : s)
      .replace(/<br\s*\/?>/gi, ' ')
      .replace(/<[^>]*>/g, '')
      .replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>')
      .replace(/&quot;/g, '"').replace(/&#39;/g, "'")
      .replace(/\s+/g, ' ').trim();
  }

  function buildLd(lang) {
    var table = tableFor(lang);
    function g(k) { return table[k] != null ? table[k] : ''; }
    var en = lang === 'en';
    var base = en ? 'https://grade.1yeol.com/en/' : 'https://grade.1yeol.com/';
    var qa = [];
    for (var i = 1; i <= 5; i++) {
      qa.push({
        '@type': 'Question',
        'name': stripHtml(g('faq.q' + i)),
        'acceptedAnswer': { '@type': 'Answer', 'text': stripHtml(g('faq.a' + i)) }
      });
    }
    return {
      '@context': 'https://schema.org',
      '@graph': [
        {
          '@type': 'WebApplication',
          '@id': base + '#app',
          'name': g('brand.name'),
          'alternateName': g('meta.title'),
          'url': base,
          'applicationCategory': 'UtilitiesApplication',
          'operatingSystem': 'Any',
          'inLanguage': en ? 'en' : 'ko-KR',
          'browserRequirements': en ? 'JavaScript-enabled browser' : 'JavaScript 지원 브라우저',
          'description': g('meta.desc'),
          'offers': { '@type': 'Offer', 'price': '0', 'priceCurrency': en ? 'USD' : 'KRW' },
          'featureList': en
            ? ['Income & Net Worth 10-tier rank', 'Marriage market grade (S+ to D)', 'PNG result card', 'Compare with friends via share link']
            : ['내 연봉·자산 10티어 측정', '결혼 시장 신랑·신부 등급 측정', '결과 카드 PNG 저장', '공유 링크로 친구와 비교'],
          'publisher': { '@type': 'Organization', 'name': '1yeol.com', 'url': 'https://1yeol.com' }
        },
        { '@type': 'FAQPage', '@id': base + '#faq', 'mainEntity': qa }
      ]
    };
  }

  function updateToggle() {
    var links = document.querySelectorAll('.lang-switch [data-lang]');
    Array.prototype.forEach.call(links, function (a) {
      var on = a.getAttribute('data-lang') === current;
      a.classList.toggle('is-on', on);
      a.setAttribute('aria-current', on ? 'true' : 'false');
    });
  }

  function apply() {
    var html = document.documentElement;
    html.setAttribute('lang', current === 'en' ? 'en' : 'ko');
    html.setAttribute('data-lang', current);

    var titleEl = document.querySelector('title');
    if (titleEl) document.title = t(titleEl.getAttribute('data-i18n') || 'meta.title');

    Array.prototype.forEach.call(document.querySelectorAll('[data-i18n]'), function (el) {
      if (el.tagName === 'TITLE') { el.textContent = t(el.getAttribute('data-i18n')); return; }
      el.innerHTML = t(el.getAttribute('data-i18n'));
    });

    Array.prototype.forEach.call(document.querySelectorAll('[data-i18n-attr]'), function (el) {
      var spec = el.getAttribute('data-i18n-attr') || '';
      spec.split(';').forEach(function (pair) {
        var i = pair.indexOf(':');
        if (i < 0) return;
        var attr = pair.slice(0, i).trim();
        var key = pair.slice(i + 1).trim();
        if (attr && key) el.setAttribute(attr, t(key));
      });
    });

    var ldEl = document.querySelector('script[type="application/ld+json"]');
    if (ldEl) ldEl.textContent = '\n' + JSON.stringify(buildLd(current), null, 2) + '\n';

    updateToggle();
  }

  function syncUrl() {
    var page = (document.body && document.body.getAttribute('data-page')) || 'home';
    var target;
    if (page === 'privacy') target = current === 'en' ? '/en/privacy' : '/privacy';
    else target = current === 'en' ? '/en/' : '/';
    var search = '';
    try {
      var u = new URLSearchParams(global.location.search);
      u.delete('lang');
      var s = u.toString();
      search = s ? '?' + s : '';
    } catch (e) { search = ''; }
    var hash = global.location.hash || '';
    var want = target + search + hash;
    try { global.history.pushState({ lang: current }, '', want); } catch (e) { /* file:// 등 */ }
  }

  function setLang(lang, opts) {
    opts = opts || {};
    var next = normalizeCode(lang) || 'ko';
    var changed = next !== current;
    current = next;
    if (opts.persist) {
      try { global.localStorage.setItem(STORAGE_KEY, current); } catch (e) { /* 저장소 차단 */ }
    }
    apply();
    if (opts.updateUrl) syncUrl();
    if (changed || opts.force) {
      try {
        document.dispatchEvent(new CustomEvent('grade:langchange', { detail: { lang: current } }));
      } catch (e) {
        var ev = document.createEvent('Event');
        ev.initEvent('grade:langchange', true, true);
        document.dispatchEvent(ev);
      }
    }
  }

  function bindToggle() {
    document.addEventListener('click', function (e) {
      var target = e.target;
      var link = null;
      while (target && target !== document) {
        if (target.getAttribute && target.getAttribute('data-lang') && target.closest && target.closest('.lang-switch')) {
          link = target; break;
        }
        target = target.parentNode;
      }
      if (!link) return;
      var lang = normalizeCode(link.getAttribute('data-lang'));
      if (!lang) return;
      e.preventDefault();
      if (lang === current) return;
      setLang(lang, { persist: true, updateUrl: true, force: true });
    });
  }

  current = detectLang();
  bindToggle();

  function boot() { apply(); }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();

  global.GradeI18N = {
    STORAGE_KEY: STORAGE_KEY,
    getLang: getLang,
    setLang: setLang,
    detectLang: detectLang,
    t: t,
    apply: apply,
    localeTag: localeTag,
    buildLd: buildLd,
    stripHtml: stripHtml,
    strings: DICT
  };
})(typeof window !== 'undefined' ? window : this);
