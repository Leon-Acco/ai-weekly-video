# -*- coding: utf-8 -*-
"""EP.2026-W48 scene_plan v3：按日报信息密度重排（每条新闻含 fact_panel 关键数据面板）。

一次性迁移脚本：重写 scene_plan 并同步 asset_manifest 的 scene 映射。
"""
import json
from pathlib import Path

EP = Path("/Users/zhangchao/workspace/agent/projects/ai-weekly-video/episodes/2026-W48")


def sc(i, seg, stype, secs, overlay=None, en=None, rows=None, src=None,
       need=None, sfx=None, cam="static"):
    d = {"id": f"sc{i:02d}", "seg": seg, "type": stype, "seconds": secs,
         "shot_language": {"camera_movement": cam, "lens_feel": "normal",
                           "lighting_key": "blue_glow" if stype == "broll" else "studio_dark"},
         "text_overlay": overlay, "text_overlay_en": en,
         "data_rows": rows, "source_note": src, "asset_need": need,
         "sfx_hint": sfx or ("impact" if stype == "stat_card" else "none"), "note": None}
    return d


def img_need(url, ref=None):
    return {"kind": "article_image", "url": url, "query": None,
            "story_ref": ref, "min_seconds": None}


plan = {"week": "2026-11-17_2026-11-23", "target_seconds": 62.5, "theme_headline":
        "AI IS LEARNING TO TAKE ACTION", "scenes": [
    sc(1, "hook", "broll", 5.0, "AI 这周不答题了", "AI stopped answering questions",
       cam="slow_push"),
    sc(2, "intro", "brand_intro", 4.0),

    # ── s1 黎曼猜想（lead，5 镜 17.5s）──
    sc(3, "s1", "text_card", 3.0, "黎曼猜想 · 167 年无解", "Riemann: unsolved for 167 years"),
    sc(20, "s1", "fact_panel", 5.0, "数学家声称与 Claude 联手证明", "A claimed proof, written with Claude",
       rows=[{"label": "证明篇幅", "value": "4 页 → 25 万页"},
             {"label": "形式化", "value": "14 个 Lean 包"},
             {"label": "陶哲轩", "value": "策略清楚 · 待核验"}],
       src="量子位 · 已核实"),
    sc(4, "s1", "article_visual", 4.5, "声称与 Claude 联手证明", "Claims a proof with Claude",
       need=img_need("https://www.qbitai.com/2026/11/511727.html", "s1"), cam="ken_burns",
       src="量子位 511727"),
    sc(5, "s1", "stat_card", 2.5, "940页 · 8小时", "940 pages · 8 hours",
       sfx="impact"),
    sc(6, "s1", "article_visual", 2.5, "数学界核验中", "The check is still on",
       need=img_need("https://www.qbitai.com/2026/11/511870.html", "s1"), cam="ken_burns",
       src="量子位 511870"),

    # ── s2 GPT-6.2 具身（product，4 镜 15s）──
    sc(7, "s2", "text_card", 2.5, "AI 第一次打结、叠 T 恤", "AI ties knots, folds T-shirts"),
    sc(21, "s2", "fact_panel", 4.5, "GPT-6.2 真机能力翻倍", "GPT-6.2 doubled its real-world skill",
       rows=[{"label": "综合成功率", "value": "19.6% → 41.2%"},
             {"label": "夹面包", "value": "10% → 90%"},
             {"label": "单日测试", "value": "480 场"}],
       src="量子位 · OpenAI 官方 · 已核实"),
    sc(8, "s2", "product_shot", 5.0, "真机成功率翻倍", "Real-world success doubled",
       need=img_need("https://www.qbitai.com/2026/11/511779.html", "s2"), cam="slow_push",
       src="量子位 511779"),
    sc(9, "s2", "stat_card", 3.0, "41.2%", "41.2%", sfx="impact"),

    # ── s3 Agent 入侵设备（trend，3 镜 12.5s）──
    sc(10, "s3", "text_card", 2.5, "Agent 住进你的设备", "Agents move into your devices"),
    sc(22, "s3", "fact_panel", 4.5, "三大入口同周失守", "Three entry points, one week",
       rows=[{"label": "Google", "value": "Gemini 直接操作 Mac"},
             {"label": "苹果", "value": "被曝开发 Mac agent"},
             {"label": "开源浏览器 agent", "value": "成功率 89% · 成本 1/13"}],
       src="TechCrunch · 量子位 · 已核实"),
    sc(12, "s3", "product_shot", 5.5, "从对话到代操作", "From chat to doing",
       need=img_need("https://techcrunch.com/2026/11/19/google-gives-gemini-the-ability-to-use-your-mac-for-you/"),
       cam="slow_push", src="TechCrunch"),

    sc(13, "insight", "insight_card", 6.5, "AI 的下一阶段：不是更会聊天，而是替你把事做完",
       "Next: not smarter chat — finishing the work"),
    sc(14, "outro", "brand_outro", 2.5),
]}

(EP / "artifacts" / "scene_plan.json").write_text(
    json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")

# 同步 asset_manifest：新 scene 集合里保留有图的四个场景
mf = json.loads((EP / "artifacts" / "asset_manifest.json").read_text(encoding="utf-8"))
keep = {"sc04", "sc06", "sc08", "sc12"}
mf["entries"] = [e for e in mf["entries"] if e["scene_id"] in keep]
(EP / "artifacts" / "asset_manifest.json").write_text(
    json.dumps(mf, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"scene_plan v3：{len(plan['scenes'])} 场景，总长 {sum(s['seconds'] for s in plan['scenes'])}s")
