#!/usr/bin/env python3
"""💎 당신의 순위는? — og-image.png (1200×630) 생성."""
from __future__ import annotations

import pathlib
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "public" / "og-image.png"
FONT = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT, size)


def main() -> None:
    W, H = 1200, 630
    img = Image.new("RGB", (W, H), "#1d3557")
    d = ImageDraw.Draw(img)
    # 배경 그라데이션
    for y in range(H):
        t = y / H
        r = int(0x14 + (0x3b - 0x14) * t)
        g = int(0x25 + (0x6a - 0x25) * t)
        b = int(0x45 + (0xa6 - 0x45) * t)
        d.line([(0, y), (W, y)], fill=(r, g, b))
    # 장식 원
    d.ellipse([W - 300, -160, W + 60, 200], fill=(255, 255, 255, 18))
    for cx, cy, rad, col in [(1010, 120, 150, "#ffffff12"), (130, 560, 190, "#ffffff10")]:
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        od.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=col)
        img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
        d = ImageDraw.Draw(img)

    d.text((64, 54), "👑", font=font(58))
    d.text((150, 58), "당신의 순위는?", font=font(66), fill="#ffffff")
    d.text((152, 140), "연봉·자산 10티어 & 결혼 등급 측정기", font=font(30), fill="#ffd76a")

    d.text((64, 232), "내 연봉·순자산, 또래 상위 몇 %일까?", font=font(42), fill="#ffffff")
    d.text((64, 292), "10단계 티어 & 결혼 시장 등급(S+~D) 무료 측정", font=font(30), fill="#d7e2f5")

    chips = ["🔒 입력값 서버 전송 0%", "🖼️ 결과 카드 PNG 저장", "🤝 친구와 비교하기"]
    x = 64
    for c in chips:
        f = font(24)
        tw = d.textlength(c, font=f)
        d.rounded_rectangle([x, 380, x + tw + 44, 440], radius=30, fill="#ffffff1f", outline="#ffffff55", width=2)
        d.text((x + 22, 392), c, font=f, fill="#ffffff")
        x += tw + 62

    d.text((64, 520), "grade.1yeol.com", font=font(34), fill="#ffd76a")
    d.text((64, 566), "통계청·국세청 공개 통계 기준 · 브라우저 전용 계산", font=font(22), fill="#b9c7de")

    img.save(OUT, "PNG", optimize=True)
    print("wrote", OUT.relative_to(ROOT), img.size)


if __name__ == "__main__":
    main()
