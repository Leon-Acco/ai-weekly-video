# -*- coding: utf-8 -*-
"""publish：生成人工发布审核包。

工具产出（确定性部分）：
- publish/{lang}/cover.png   品牌模板封面（顶部 AI WEEKLY / 中部主题 / 底部 VOL·WEEK / hero 背景）
- publish/{lang}/sources.md  来源清单（可信度底线，人工审核逐条点开）
- publish_package.{lang}.json 骨架（title/description/hashtags 由 agent 按 publish-director 完善后回写）
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("publish")

PROJ_ROOT = Path(__file__).resolve().parent.parent

# macOS 系统字体（封面渲染）
FONT_ZH = "/System/Library/Fonts/Hiragino Sans GB.ttc"
FONT_EN = "/System/Library/Fonts/Helvetica.ttc"


def _load_hero_image(ep_dir: Path, manifest: dict):
    """s1 的第一张真实素材作为封面背景（无则返回 None，纯色底）"""
    from PIL import Image
    for e in manifest["entries"]:
        if e["scene_id"].startswith("s1") and e.get("path"):
            p = ep_dir / e["path"]
            if p.exists() and p.suffix != ".mp4":
                try:
                    return Image.open(p).convert("RGB")
                except Exception:  # noqa: BLE001
                    return None
    return None


def make_cover(ep_dir: Path, project: dict, headline: str, sub_line: str,
               manifest: dict, out_path: Path, tagline: str | None = None) -> Path:
    """品牌模板封面：1080×1920"""
    from PIL import Image, ImageDraw, ImageFont, ImageEnhance

    W, H = 1080, 1920
    hero = _load_hero_image(ep_dir, manifest)
    if hero:
        # cover 裁切铺满 + 压暗（保证文字可读）
        ratio = max(W / hero.width, H / hero.height)
        hero = hero.resize((int(hero.width * ratio), int(hero.height * ratio)))
        left = (hero.width - W) // 2
        top = (hero.height - H) // 2
        img = hero.crop((left, top, left + W, top + H))
        img = ImageEnhance.Brightness(img).enhance(0.35)
    else:
        img = Image.new("RGB", (W, H), "#0a0e14")
    draw = ImageDraw.Draw(img)

    def font(size: int, zh: bool = False):
        try:
            f = ImageFont.truetype(FONT_ZH if zh else FONT_EN, size)
            return f
        except Exception:  # noqa: BLE001
            return ImageFont.load_default()

    def center(text, y, f, fill):
        bb = draw.textbbox((0, 0), text, font=f)
        draw.text(((W - (bb[2] - bb[0])) / 2, y), text, font=f, fill=fill)

    center("AI WEEKLY", 200, font(96), "#3b82f6")             # 顶部品牌
    center("GLOBAL AI INTELLIGENCE", 330, font(30), "#22d3ee")
    # 中部主题（自动换行，每行 ≤14 词符）
    f_mid = font(110, zh=any("一" <= c <= "鿿" for c in headline))
    words, lines, cur = headline.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        bb = draw.textbbox((0, 0), trial, font=f_mid)
        if bb[2] - bb[0] > W - 160 and cur:
            lines.append(cur)
            cur = w
        else:
            cur = trial
    lines.append(cur)
    y = 800 - (len(lines) - 1) * 70
    for line in lines:
        center(line, y, f_mid, "#f2f5f9")
        y += 140
    # 周数 + 该周日期范围（用户要求：封面中部标注第几周与覆盖日期）
    if tagline:
        center(tagline, y + 50, font(54, zh=True), "#cbd5e1")
    try:
        from datetime import date as _date
        ws = _date.fromisoformat(project["week_start"])
        we = _date.fromisoformat(project["week_end"])
        week_line = f"第 {we.isocalendar().week} 周 · {ws.month}.{ws.day} — {we.month}.{we.day}"
        center(week_line, y + 170, font(46, zh=True), "#4d9fff")
    except Exception:  # noqa: BLE001
        pass
    center(sub_line, H - 280, font(44), "#cbd5e1")            # 底部 VOL·WEEK
    draw.rectangle([(0, H - 12), (W, H)], fill="#3b82f6")     # 品牌色底条
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, quality=92)
    return out_path


def run_publish(ep_dir: Path) -> dict:
    """主入口：双语言审核包"""
    from weekly_video import schemas

    project = json.loads((ep_dir / "project.json").read_text(encoding="utf-8"))
    selected = schemas.read_artifact(ep_dir, "selected_news.json")
    manifest = schemas.read_artifact(ep_dir, "asset_manifest.json")
    sub_line = f"VOL. {project['vol']:02d} · {project['iso_week']}"

    outs = {}
    for lang in ("zh", "en"):
        pub = ep_dir / "publish" / lang
        pub.mkdir(parents=True, exist_ok=True)

        headline = selected["theme"]["headline"]
        # 中文封面附加一句短主张（取 one_liner 破折号后的结论短句，≤16 字）
        tagline = None
        if lang == "zh" and selected["theme"].get("one_liner"):
            tail = selected["theme"]["one_liner"].split("——")[-1]
            if len(tail) <= 18:
                tagline = tail
        cover = make_cover(ep_dir, project, headline, sub_line, manifest,
                           pub / "cover.png", tagline=tagline)

        # sources.md（来源清单——人工审核逐条核对）
        lines = [f"# Sources · {project['iso_week']} ({lang})\n"]
        for s in selected["stories"]:
            lines.append(f"## {s['id']} · {s['title_en']}")
            for u in s.get("source_urls", []):
                lines.append(f"- {u}")
            lines.append("")
        (pub / "sources.md").write_text("\n".join(lines), encoding="utf-8")

        # publish_package 骨架（title/description/hashtags 由 agent 完善）
        pkg = {
            "week": project["iso_week"],
            "lang": lang,
            "title": headline,
            "description": "",
            "hashtags": ["#AI", "#ArtificialIntelligence", "#TechNews"],
            "cover": {"path": str(cover.relative_to(ep_dir)), "headline": headline},
            "comment_question": "",
            "ai_disclosure": False,
            "sources": [
                {"story": s["id"], "title": s["title_en"], "url": s["source_urls"][0],
                 "source_name": "", "date": None}
                for s in selected["stories"] if s.get("source_urls")
            ],
        }
        schemas.write_artifact(ep_dir, "publish_package", pkg, f"publish_package.{lang}.json")
        outs[lang] = str(pub)
        log.info(f"[{lang}] 审核包 → {pub}")
    return {"ok": True, "publish_dirs": outs}


if __name__ == "__main__":
    import sys
    print(run_publish(Path(sys.argv[1])))
