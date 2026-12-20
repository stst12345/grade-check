#!/usr/bin/env python3
"""💎 당신의 순위는? / What's Your Rank? — en/index.html 정적 영어 페이지 생성기.

public/index.html(한국어 템플릿)의 data-i18n / data-i18n-attr 위치에
data/site_data.json의 i18n.en 사전을 적용해 정적 영어 HTML을 만든다.
(런타임 전환은 public/i18n.js가 같은 사전으로 처리한다.)

사용:
  python3 tools/build_en.py          # public/en/index.html 생성
  python3 tools/build_en.py --check  # 저장된 en/ 페이지가 최신인지 확인
"""
from __future__ import annotations

import html as htmllib
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "public"
TEMPLATE = PUBLIC / "index.html"
OUT = PUBLIC / "en" / "index.html"
DATA = ROOT / "data" / "site_data.json"


def load_i18n():
    data = json.loads(DATA.read_text(encoding="utf-8"))
    ko, en = data["i18n"]["ko"], data["i18n"]["en"]
    assert set(ko) == set(en), f"ko/en 키 불일치: {sorted(set(ko) ^ set(en))}"
    return data, ko, en


def strip_html(s: str) -> str:
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.I)
    s = re.sub(r"<[^>]*>", "", s)
    s = (s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
          .replace("&quot;", '"').replace("&#39;", "'"))
    return re.sub(r"\s+", " ", s).strip()


def build_ld(en: dict) -> str:
    base = "https://grade.1yeol.com/en/"
    qa = []
    for i in range(1, 6):
        qa.append({
            "@type": "Question",
            "name": strip_html(en[f"faq.q{i}"]),
            "acceptedAnswer": {"@type": "Answer", "text": strip_html(en[f"faq.a{i}"])},
        })
    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebApplication",
                "@id": base + "#app",
                "name": en["brand.name"],
                "alternateName": en["meta.title"],
                "url": base,
                "applicationCategory": "UtilitiesApplication",
                "operatingSystem": "Any",
                "inLanguage": "en",
                "browserRequirements": "JavaScript-enabled browser",
                "description": en["meta.desc"],
                "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
                "featureList": [
                    "Income & Net Worth 10-tier rank",
                    "Marriage market grade (S+ to D)",
                    "PNG result card",
                    "Compare with friends via share link",
                ],
                "publisher": {"@type": "Organization", "name": "1yeol.com", "url": "https://1yeol.com"},
            },
            {"@type": "FAQPage", "@id": base + "#faq", "mainEntity": qa},
        ],
    }
    return json.dumps(ld, ensure_ascii=False, indent=2)


def apply_element_i18n(html: str, en: dict) -> str:
    pattern = re.compile(
        r'<([a-zA-Z][a-zA-Z0-9]*)([^>]*\sdata-i18n="([^"]+)"[^>]*)>(.*?)</\1>',
        re.DOTALL,
    )

    def repl(m):
        tag, attrs, key, _inner = m.group(1), m.group(2), m.group(3), m.group(4)
        if key not in en:
            raise KeyError(f"i18n key missing: {key}")
        return f"<{tag}{attrs}>{en[key]}</{tag}>"

    prev = None
    cur = html
    # 안쪽부터 바깥쪽까지 여러 번 적용(중첩 data-i18n 대비)
    for _ in range(6):
        cur = pattern.sub(repl, cur)
        if cur == prev:
            break
        prev = cur
    return cur


def apply_attr_i18n(html: str, en: dict) -> str:
    tag_pattern = re.compile(r'<[^>]*\sdata-i18n-attr="[^"]*"[^>]*>')

    def tag_repl(m):
        tag = m.group(0)
        spec_m = re.search(r'\sdata-i18n-attr="([^"]*)"', tag)
        spec = spec_m.group(1)
        for pair in spec.split(";"):
            pair = pair.strip()
            if ":" not in pair:
                continue
            attr, key = pair.split(":", 1)
            attr, key = attr.strip(), key.strip()
            if key not in en:
                raise KeyError(f"i18n attr key missing: {key}")
            val = htmllib.escape(en[key], quote=True)
            # attr="..." 교체 (태그 안 첫 번째 해당 속성)
            new_tag, n = re.subn(r'(\s' + re.escape(attr) + r'=")[^"]*(")', lambda mm: mm.group(1) + val + mm.group(2), tag, count=1)
            tag = new_tag
        return tag

    return tag_pattern.sub(tag_repl, html)


def build() -> str:
    data, ko, en = load_i18n()
    html = TEMPLATE.read_text(encoding="utf-8")

    html = html.replace('<html lang="ko" data-lang="ko">', '<html lang="en" data-lang="en">', 1)
    html = apply_element_i18n(html, en)
    html = apply_attr_i18n(html, en)

    # canonical · og:url · 내부 링크를 /en/ 기준으로
    html = html.replace('<link rel="canonical" href="https://grade.1yeol.com/">', '<link rel="canonical" href="https://grade.1yeol.com/en/">', 1)
    html = html.replace('<meta property="og:url" content="https://grade.1yeol.com/">', '<meta property="og:url" content="https://grade.1yeol.com/en/">', 1)
    html = html.replace('href="/privacy"', 'href="/en/privacy"')
    html = html.replace('href="/" aria-label', 'href="/en/" aria-label', 1)
    # 언어 전환 버튼 활성 상태: EN
    html = html.replace('<a class="lang-btn is-on" href="/" data-lang="ko">KR</a>', '<a class="lang-btn" href="/" data-lang="ko">KR</a>')
    html = html.replace('<a class="lang-btn" href="/en/" data-lang="en">EN</a>', '<a class="lang-btn is-on" href="/en/" data-lang="en">EN</a>')

    # 한국어 주석은 제거해 영어 페이지에 한글이 남지 않게 한다
    html = re.sub(r'[ \t]*<!--(?!\s*\[if).*?-->\n?', '', html, flags=re.DOTALL)

    # JSON-LD를 영어 FAQ로 교체
    ld = build_ld(en)
    html, n = re.subn(
        r'<script type="application/ld\+json">.*?</script>',
        lambda m: '<script type="application/ld+json">\n' + ld + '\n  </script>',
        html, count=1, flags=re.DOTALL,
    )
    assert n == 1, "JSON-LD script not found"

    return html


def main():
    out = build()
    if "--check" in sys.argv:
        cur = OUT.read_text(encoding="utf-8") if OUT.exists() else None
        ok = cur == out
        print("build_en --check:", "OK" if ok else "DIFF")
        sys.exit(0 if ok else 1)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(out, encoding="utf-8")
    hangul = re.findall(r"[가-힣]", out)
    print(f"wrote {OUT.relative_to(ROOT)} ({len(out):,} chars) · remaining Hangul chars: {len(hangul)}")
    if hangul:
        idx = out.find(hangul[0])
        print("  first Hangul context:", repr(out[max(0, idx - 60): idx + 60]))


if __name__ == "__main__":
    main()
