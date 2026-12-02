# -*- coding: utf-8 -*-
"""make_cover_1130：AI 知识系列封面（1080×1920，浅色专业主题）。

用户定版：标题《RAG 与知识库》，下方日期 + 视频时长，主打专业；
右下角个人标识；浅色纸白主题（与正片一致，禁黑底）。
"""
import subprocess, sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PROJ = Path(__file__).resolve().parent.parent
EP = PROJ / "knowledge" / "2026-11-30-rag-kb"
W, H = 1080, 1920

PAPER = "#f5f5f7"; INK = "#1d1d1f"; BLUE = "#0071e3"; SUB = "#6e6e73"
MIST = "rgba(0,0,0,0.08)"; AMBER = "#ff9500"
FONT_ZH = "/System/Library/Fonts/Hiragino Sans GB.ttc"  # 本机无 PingFang.ttc，冬青黑体视觉接近


def probe_total() -> str:
    """从 scene_timing.json 取视频总长 → mm:ss"""
    import json
    total = json.loads((EP / "artifacts" / "scene_timing.json").read_text())["total"]
    return f"{int(total // 60):02d}:{int(round(total % 60)):02d}"


def main():
    img = Image.new("RGB", (W, H), PAPER)
    draw = ImageDraw.Draw(img)

    def font(size):
        return ImageFont.truetype(FONT_ZH, size)

    def center(text, y, f, fill):
        bb = draw.textbbox((0, 0), text, font=f)
        draw.text(((W - (bb[2] - bb[0])) / 2, y), text, font=f, fill=fill)

    # 顶部系列徽标（iOS 胶囊：淡蓝底、无边框）
    draw.rounded_rectangle([(280, 170), (800, 266)], radius=48, fill="#e8f1fc")
    center("AI 知识 3 分钟 · #02", 192, font(40), BLUE)

    # 中部大标题
    center("RAG 与知识库", 700, font(128), INK)
    center("先搜再答 —— 教大模型开卷考试", 900, font(46), BLUE)

    # 分隔细线
    draw.rounded_rectangle([(240, 1040), (840, 1046)], radius=3, fill="#d2d2d7")

    # 日期 + 时长（胶囊）
    duration = probe_total()
    pill_w, pill_h, gap = 300, 96, 40
    x0 = (W - pill_w * 2 - gap) // 2
    for i, value in enumerate(["2026-11-30", f"时长 {duration}"]):
        px = x0 + i * (pill_w + gap)
        draw.rounded_rectangle([(px, 1150), (px + pill_w, 1150 + pill_h)], radius=48,
                               fill="#ffffff", outline="#d2d2d7", width=3)
        text = value
        bb = draw.textbbox((0, 0), text, font=font(38))
        draw.text((px + (pill_w - (bb[2] - bb[0])) / 2, 1150 + (pill_h - (bb[3] - bb[1])) / 2 - bb[1]),
                  text, font=font(38), fill=INK)

    # 底部卖点行
    center("专业拆解 · 通俗讲透 · 每天一个核心概念", 1560, font(36), SUB)

    # 底部品牌色条
    draw.rectangle([(0, H - 14), (W, H)], fill=BLUE)

    # 右下角个人标识
    logo = Image.open(EP / "assets" / "logo" / "avatar-chibi-photo.png").convert("RGBA").resize((150, 150))
    card = Image.new("RGBA", (180, 180), (255, 255, 255, 235))
    card.paste(logo, (15, 15), logo)
    img.paste(card.convert("RGB"), (W - 220, H - 220))

    out = EP / "assets" / "cover" / "cover.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, quality=92)
    print(f"封面 → {out}")


if __name__ == "__main__":
    main()
