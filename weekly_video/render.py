# -*- coding: utf-8 -*-
"""render：scene_plan + 品牌 playbook → HyperFrames 项目（HTML 先行，人工确认后再转视频）。

工作流（2026-11-24 用户定版）：HTML 设计 → 浏览器/Studio 预览确认 → 渲染 MP4 → 配音 → 字幕。
因此本项目阶段不依赖 TTS timing——时长用 scene_plan 的 seconds（60s 主模板）。

视觉系统（按 hyperframes 垂直规范重建）：
- 安全区：顶部 168px 留空；内容带 168~1330px；1330 以下只有纹理装饰
- 首帧即钩子（词级 blur 介入），标题落地后保持静止
- 字体：Inter/Archivo Black（bundled）；中文 PingFang SC（@font-face local）
- 动效：expo/power4 长尾落地，词间 stagger 60-80ms，禁"全员淡入上滑"
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
from pathlib import Path

import yaml

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("render")

PROJ_ROOT = Path(__file__).resolve().parent.parent
PLAYBOOK_PATH = PROJ_ROOT / "styles" / "ai-weekly.yaml"
EGO_BROWSER = "/Applications/ego lite.app/Contents/MacOS/ego lite"

W, H = 1080, 1920
BAND_TOP, BAND_BOT = 168, 1330   # 内容安全带


def load_playbook() -> dict:
    with open(PLAYBOOK_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


def css_vars(pb: dict) -> str:
    vl = pb["visual_language"]
    return "\n".join(f"    --{k.replace('_', '-')}: {v};" for k, v in {
        "bg": vl["bg"], "surface": vl["surface"], "accent": vl["accent"],
        "cyan": vl["accent_cyan"], "ink": vl["text_primary"],
        "dim": vl["text_secondary"], "faint": vl["text_dim"],
    }.items())


FONT_FACE = """
    @font-face { font-family: 'PingFangLocal'; src: local('PingFang SC'); }
    @font-face { font-family: 'PingFang SC'; src: local('PingFang SC'); }
"""

# 背景纹理：径向蓝辉光 + 细网格（装饰层，layout 忽略）
BG_DECOR = """
    <div class="bg-glow" data-layout-ignore></div>
    <div class="bg-grid" data-layout-ignore></div>
"""
BG_CSS = """
    .bg-glow { position: absolute; inset: 0;
      background: radial-gradient(720px 520px at 50% 22%, rgba(59,130,246,0.16), transparent 70%),
                  radial-gradient(560px 420px at 82% 88%, rgba(34,211,238,0.07), transparent 70%); }
    .bg-grid { position: absolute; inset: 0; opacity: 0.5;
      background-image: linear-gradient(rgba(148,163,184,0.05) 1px, transparent 1px),
                        linear-gradient(90deg, rgba(148,163,184,0.05) 1px, transparent 1px);
      background-size: 90px 90px; }
"""
BASE_CSS = f"""
    :root {{ {css_vars(load_playbook())} }}
    #root {{ position: absolute; inset: 0; background: #0a0e14;
            font-family: 'PingFangLocal', 'Noto Sans JP', sans-serif;
            color: var(--ink); overflow: hidden; }}
    .en {{ font-family: 'Inter', 'Noto Sans JP', sans-serif; }}
    .brand {{ font-family: 'Archivo Black', 'Inter', sans-serif; }}
    .mono {{ font-family: 'Space Mono', monospace; }}
{BG_CSS}
    /* 角标（各内容场景常驻品牌元素） */
    .bug {{ position: absolute; left: 60px; top: 60px; font-family: 'Archivo Black', sans-serif;
      font-size: 26px; letter-spacing: 5px; color: var(--faint); }}
    .bug b {{ color: var(--accent); }}
"""


def _tl(comp_id: str, tweens: list[str]) -> str:
    body = "\n      ".join(t for t in tweens if t)
    return f"""
    <script>
      const tl = gsap.timeline({{ paused: true }});
      {body}
      window.__timelines["{comp_id}"] = tl;
    </script>
"""


def _page(comp_id: str, style: str, body: str, tweens: list[str]) -> str:
    """场景文件骨架：<template> + style + root + paused timeline"""
    return f"""<template>
  <style>{FONT_FACE}{BASE_CSS}
    {style}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-width="{W}" data-height="{H}">
    {BG_DECOR}
    {body}
  </div>
  {_tl(comp_id, tweens)}
</template>
"""


def _words_blur(sel: str, start: float, stagger: float = 0.07, dur: float = 0.14) -> str:
    """标题词级 blur 介入（motion.md 首选入场）"""
    return (f'tl.fromTo("{sel} span", {{ opacity: 0, filter: "blur(6px)" }}, '
            f'{{ opacity: 1, filter: "blur(0px)", duration: {dur}, ease: "power3.out", '
            f'stagger: {stagger} }}, {start});')


def _claim_tokens(text: str, highlight: list[str]) -> list[tuple[str, bool]]:
    """标题分词：latin 词组为一个 token，CJK 逐字，空格保留为独立 token；highlight 整体一个 token"""
    import re as _re
    cursor = text
    kws = [k for k in highlight if k and k in cursor]
    for k in kws:
        cursor = cursor.replace(k, f"\x00{k}\x00", 1)
    tokens = []
    for part in cursor.split("\x00"):
        if not part:
            continue
        is_kw = part in kws
        for m in _re.finditer(r"[A-Za-z0-9%.\-·]+|\s+|\S", part):
            tok = m.group(0)
            tokens.append((" " if tok.isspace() else tok, is_kw and not tok.isspace()))
    return tokens


def _claim_html(idp: str, text: str, highlight: list[str], size: int, top: int) -> tuple[str, str]:
    """大标题：token 化拆 span 供词级 blur 动画；highlight 词用青色；空格保留还原词距"""
    spans = "".join(
        " " if tok == " " else
        f'<span class="{"hl" if kw else "wd"}">{tok}</span>'
        for tok, kw in _claim_tokens(text, highlight))
    html = f'<div id="{idp}-claim" class="clip" data-start="0.2" data-duration="20">{spans}</div>'
    css = (f'#{idp}-claim {{ position: absolute; left: 66px; right: 66px; top: {top}px; '
           f'font-size: {size}px; font-weight: 800; line-height: 1.32; letter-spacing: 1px; }}\n'
           f'#{idp}-claim .wd {{ display: inline-block; margin-right: 0.12em; }}\n'
           f'#{idp}-claim .hl {{ display: inline-block; margin-right: 0.12em; color: var(--cyan); }}')
    return html, css


def comp_hook(pb: dict, comp_id: str, dur: float, hook_text: str, chips: list[str],
              theme: str) -> str:
    """钩子场景：首帧即主张大字（词级介入）→ 三枚事实 chips → 栏目主题标签"""
    long_claim = len(hook_text) > 14
    size, chip_top = (72, 1070) if long_claim else (92, 940)
    claim_html, claim_css = _claim_html("hk", hook_text, ["不答题", "stopped"], size, 560)
    chips_html = "".join(
        f'<div class="chip" id="hk-chip{i}" data-start="{1.1 + i * 0.18:.2f}" data-duration="20">{c}</div>'
        for i, c in enumerate(chips))
    style = f"""
    {claim_css}
    .chip {{ position: absolute; left: 66px; top: {chip_top}px; padding: 18px 32px;
      border: 2px solid rgba(59,130,246,0.55); border-radius: 16px;
      background: rgba(59,130,246,0.10); color: var(--ink);
      font-size: 40px; font-weight: 700; letter-spacing: 2px; }}
    #hk-chip1 {{ left: auto; right: 66px; }}
    #hk-chip2 {{ top: {chip_top + 118}px; }}
    #hk-theme {{ position: absolute; left: 66px; top: 400px;
      font-family: 'Archivo Black', sans-serif; font-size: 30px; letter-spacing: 6px;
      color: var(--accent); }}
    #hk-rule {{ position: absolute; left: 66px; top: 462px; width: 0; height: 5px;
      background: var(--cyan); }}
    """
    chips_tl = "".join(
        f'tl.fromTo("#hk-chip{i}", {{ opacity: 0, y: 26, filter: "blur(5px)" }}, '
        f'{{ opacity: 1, y: 0, filter: "blur(0px)", duration: 0.3, ease: "power3.out" }}, {1.1 + i * 0.18:.2f});'
        for i in range(len(chips)))
    return _page(comp_id, style, f"""
    <div class="bug en" data-layout-ignore>AI <b>WEEKLY</b></div>
    {claim_html}
    {chips_html}
    <div id="hk-rule" class="clip" data-start="2.2" data-duration="20"></div>
    <div id="hk-theme" class="clip en" data-start="2.5" data-duration="20">{theme}</div>
""", [
        _words_blur("#hk-claim", 0.1, 0.07),
        chips_tl,
        'tl.fromTo("#hk-rule", { width: 0 }, { width: 420, duration: 0.5, ease: "power3.inOut" }, 2.2);',
        _words_blur("#hk-theme", 2.5, 0.03, 0.1),
    ])


def comp_intro(pb: dict, comp_id: str, dur: float, vol: int, date_range: str, tagline: str) -> str:
    """栏目卡：AI WEEKLY 字标 + VOL + 日期"""
    return _page(comp_id, """
    #in-wrap { position: absolute; inset: 0; display: flex; flex-direction: column;
      justify-content: center; align-items: center; }
    #in-logo { font-family: 'Archivo Black', sans-serif; font-size: 128px; letter-spacing: 4px;
      color: var(--ink); }
    #in-logo .b { color: var(--accent); }
    #in-tag { margin-top: 34px; font-family: 'Inter', sans-serif; font-weight: 700;
      font-size: 36px; letter-spacing: 12px; color: var(--cyan); }
    #in-rule { width: 0; height: 5px; background: var(--accent); margin-top: 52px; }
    #in-vol { margin-top: 44px; font-family: 'Space Mono', monospace; font-size: 46px;
      color: var(--dim); letter-spacing: 6px; }
""", f"""
    <div id="in-wrap">
      <div id="in-logo" class="clip en" data-start="0.15" data-duration="20">AI <span class="b">WEEKLY</span></div>
      <div id="in-tag" class="clip en" data-start="0.55" data-duration="20">{tagline}</div>
      <div id="in-rule" class="clip" data-start="0.4" data-duration="20"></div>
      <div id="in-vol" class="clip en" data-start="0.9" data-duration="20">VOL.{vol:02d} · {date_range}</div>
    </div>
""", [
        'tl.fromTo("#in-logo", { opacity: 0, filter: "blur(10px)", scale: 1.06 }, '
        '{ opacity: 1, filter: "blur(0px)", scale: 1, duration: 0.5, ease: "power4.out" }, 0.15);',
        'tl.fromTo("#in-tag", { opacity: 0, filter: "blur(6px)" }, '
        '{ opacity: 1, filter: "blur(0px)", duration: 0.35, ease: "power3.out" }, 0.55);',
        'tl.fromTo("#in-rule", { width: 0 }, { width: 620, duration: 0.55, ease: "power3.inOut" }, 0.4);',
        'tl.fromTo("#in-vol", { opacity: 0, y: 18 }, { opacity: 1, y: 0, duration: 0.35, ease: "power2.out" }, 0.9);',
    ])


def _story_head(idp: str, num: str, tag: str, color: str) -> tuple[str, str]:
    """故事场景公共头部：分类 chip + 序号幽灵数字"""
    html = (f'<div id="{idp}-ghost" class="clip en brand" data-start="0" data-duration="20">{num}</div>'
            f'<div id="{idp}-tagchip" class="clip" data-start="0.15" data-duration="20">{tag}</div>')
    css = (f'#{idp}-ghost {{ position: absolute; right: 44px; top: 180px; font-size: 210px;'
           f' color: rgba(242,245,249,0.10); line-height: 1; }}\n'
           f'#{idp}-tagchip {{ position: absolute; left: 66px; top: 210px; padding: 14px 30px;'
           f' border: 2.5px solid {color}; border-radius: 14px; color: {color};'
           f' font-size: 36px; font-weight: 800; letter-spacing: 4px;'
           f' font-family: "Inter", "PingFangLocal", sans-serif; }}')
    return html, css


def _story_foot(idp: str, color: str) -> tuple[str, str]:
    """故事场景公共底部：分类色进度条（1330 以下装饰带）"""
    html = f'<div id="{idp}-bar" class="clip" data-start="0" data-duration="20"></div>'
    css = f'#{idp}-bar {{ position: absolute; left: 0; bottom: 0; height: 10px; background: {color}; }}'
    return html, css


def comp_text_card(pb: dict, comp_id: str, dur: float, num: str, tag: str, color: str,
                   claim: str, highlight: list[str], sub: str | None) -> str:
    """断言卡：幽灵序号 + 分类 chip + 大字断言（≤8 字/行由文案控制）"""
    head_html, head_css = _story_head(comp_id, num, tag, color)
    foot_html, foot_css = _story_foot(comp_id, color)
    claim_html, claim_css = _claim_html(comp_id, claim, highlight, 80, 560)
    sub_html = sub_html_css = ""
    if sub:
        sub_html = (f'<div id="{comp_id}-sub" class="clip" data-start="1.1" data-duration="20">{sub}</div>')
        sub_html_css = (f'#{comp_id}-sub {{ position: absolute; left: 66px; top: 900px;'
                        f' font-size: 44px; color: var(--dim); letter-spacing: 2px; }}')
    return _page(comp_id, head_css + foot_css + claim_css + sub_html_css, f"""
    {head_html}
    {claim_html}
    {sub_html}
    {foot_html}
""", [
        f'tl.fromTo("#{comp_id}-ghost", {{ opacity: 0, x: 60 }}, {{ opacity: 1, x: 0, duration: 0.45, ease: "power3.out" }}, 0);',
        f'tl.fromTo("#{comp_id}-tagchip", {{ opacity: 0, x: -36 }}, {{ opacity: 1, x: 0, duration: 0.3, ease: "power2.out" }}, 0.15);',
        _words_blur(f"#{comp_id}-claim", 0.45, 0.08),
        f'tl.fromTo("#{comp_id}-bar", {{ scaleX: 0 }}, {{ scaleX: 1, duration: {dur}, ease: "none", transformOrigin: "left" }}, 0);',
    ])


def comp_fact_panel(pb: dict, comp_id: str, dur: float, num: str, tag: str, color: str,
                    claim: str, rows: list[dict], source: str | None,
                    panel_title: str | None = None) -> str:
    """数据面板：日报表格化——主张 + 表头 + 关键数据行（label 左 / 数值右）+ 来源标注。

    行数自适应：5 行紧凑表占满内容带（350~1330），行高与字号随之缩放。
    """
    head_html, head_css = _story_head(comp_id, num, tag, color)
    foot_html, foot_css = _story_foot(comp_id, color)
    n = max(len(rows), 1)
    top0 = 452          # 表头下的首行
    row_h = min(150, (1235 - top0) // n) if n > 4 else 165
    row_gap = 0

    # 表头（对齐日报表格列名）
    thead_text = panel_title or "KEY DATA · 关键数据/能力"
    header = (f'<div id="{comp_id}-thead" class="clip en" data-start="0.35" data-duration="20">'
              f'{thead_text}</div>')
    head_css += (f'#{comp_id}-thead {{ position: absolute; left: 66px; top: 374px;'
                 f' font-size: 26px; letter-spacing: 4px; color: var(--faint); font-weight: 700; }}'
                 f'#{comp_id}-thead-line {{ position: absolute; left: 66px; right: 66px; top: 420px;'
                 f' height: 2px; background: rgba(59,130,246,0.4); }}')
    header += f'<div id="{comp_id}-thead-line" class="clip" data-start="0.4" data-duration="20"></div>'

    row_html, row_css, row_tl = "", "", ""
    for i, r in enumerate(rows):
        top = top0 + 20 + i * row_h
        val = r["value"]
        val_cls = "num" if any(ch.isdigit() for ch in val) else "txt"
        alt = " alt" if i % 2 == 0 else ""
        row_html += (
            f'<div class="row{alt}" id="{comp_id}-r{i}" data-start="{0.5 + i * 0.28:.2f}" data-duration="20">'
            f'<div class="row-label"><span class="ridx">{i + 1:02d}</span>{r["label"]}</div>'
            f'<div class="row-value {val_cls}">{val}</div></div>')
        row_css += f'#{comp_id}-r{i} {{ top: {top}px; height: {row_h - 12}px; }}'
        row_tl += (f'tl.fromTo("#{comp_id}-r{i}", {{ opacity: 0, x: -40, filter: "blur(4px)" }}, '
                   f'{{ opacity: 1, x: 0, filter: "blur(0px)", duration: 0.3, ease: "power3.out" }}, '
                   f'{0.5 + i * 0.28:.2f});')
    src_html = src_css = ""
    if source:
        src_html = (f'<div id="{comp_id}-src" class="clip" data-start="0.6" data-duration="20">'
                    f'来源：{source.replace("已核实", "")}<span class="check">✓已核实</span></div>')
        src_css = (f'#{comp_id}-src {{ position: absolute; left: 66px; top: 1258px;'
                   f' font-size: 27px; color: var(--faint); letter-spacing: 1px; }}'
                   f'#{comp_id}-src .check {{ color: var(--cyan); }}')
    style = f"""
    {head_css}{foot_css}{row_css}{src_css}
    #{comp_id}-claim {{ position: absolute; left: 66px; top: 296px; right: 66px;
      font-size: 48px; font-weight: 800; line-height: 1.25; }}
    .row {{ position: absolute; left: 66px; right: 66px; box-sizing: border-box;
      display: flex; align-items: center; justify-content: space-between; gap: 30px;
      border-bottom: 1px solid rgba(148,163,184,0.14); }}
    .row.alt {{ background: rgba(30,41,59,0.30); }}
    .row-label {{ font-size: 31px; color: var(--dim); font-weight: 700; letter-spacing: 1px;
      white-space: nowrap; display: flex; align-items: center; gap: 16px; }}
    .row-label .ridx {{ font-family: 'Space Mono', monospace; font-size: 26px;
      color: var(--accent); font-weight: 700; }}
    .row-value {{ font-size: 40px; font-weight: 800; color: var(--ink);
      letter-spacing: 0px; font-family: 'Inter', 'PingFangLocal', sans-serif;
      text-align: right; line-height: 1.25; }}
    .row-value.num {{ color: var(--cyan); }}
    """
    return _page(comp_id, style, f"""
    {head_html}
    <div id="{comp_id}-claim" class="clip" data-start="0.25" data-duration="20">{claim}</div>
    {header}
    {row_html}
    {src_html}
    {foot_html}
""", [
        f'tl.fromTo("#{comp_id}-claim", {{ opacity: 0, y: 30, filter: "blur(5px)" }}, '
        f'{{ opacity: 1, y: 0, filter: "blur(0px)", duration: 0.35, ease: "power3.out" }}, 0.25);',
        f'tl.fromTo("#{comp_id}-thead-line", {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.4, ease: "power3.inOut", transformOrigin: "left" }}, 0.4);',
        f'tl.fromTo("#{comp_id}-thead", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.3 }}, 0.35);',
        row_tl,
        f'tl.fromTo("#{comp_id}-src", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.3 }}, 0.6);',
        f'tl.fromTo("#{comp_id}-bar", {{ scaleX: 0 }}, {{ scaleX: 1, duration: {dur}, ease: "none", transformOrigin: "left" }}, 0);',
        f'tl.fromTo("#{comp_id}-ghost", {{ opacity: 0, x: 60 }}, {{ opacity: 1, x: 0, duration: 0.45, ease: "power3.out" }}, 0);',
        f'tl.fromTo("#{comp_id}-tagchip", {{ opacity: 0, x: -36 }}, {{ opacity: 1, x: 0, duration: 0.3, ease: "power2.out" }}, 0.15);',
    ])


def comp_article_visual(pb: dict, comp_id: str, dur: float, num: str, tag: str, color: str,
                        img_src: str, claim: str, highlight: list[str], source: str | None = None) -> str:
    """图文卡：圆角图片卡（慢推）+ 底部渐隐 + 图下大字断言"""
    head_html, head_css = _story_head(comp_id, num, tag, color)
    foot_html, foot_css = _story_foot(comp_id, color)
    claim_html, claim_css = _claim_html(comp_id, claim, highlight, 64, 1120)
    style = f"""
    {head_css}{foot_css}{claim_css}
    #{comp_id}-frame {{ position: absolute; left: 60px; right: 60px; top: 380px;
      height: 660px; border-radius: 30px; overflow: hidden;
      border: 1px solid rgba(59,130,246,0.45);
      box-shadow: 0 30px 80px rgba(10,14,20,0.6); }}
    #{comp_id}-frame img {{ position: absolute; left: 0; top: 0; width: 100%; height: 100%;
      object-fit: cover; }}
    #{comp_id}-shade {{ position: absolute; left: 0; right: 0; bottom: 0; height: 200px;
      background: linear-gradient(transparent, rgba(10,14,20,0.85)); }}
    #{comp_id}-src {{ position: absolute; right: 84px; top: 1002px; font-size: 26px;
      color: var(--dim); letter-spacing: 1px; text-shadow: 0 2px 8px rgba(10,14,20,0.8); }}
    """
    return _page(comp_id, style, f"""
    {head_html}
    <div id="{comp_id}-frame" class="clip" data-start="0.25" data-duration="20">
      <img src="{img_src}" alt="">
      <div id="{comp_id}-shade"></div>
    </div>
    {f'<div id="{comp_id}-src" class="clip en" data-start="0.9" data-duration="20" data-layout-allow-overlap>{source}</div>' if source else ""}
    {claim_html}
    {foot_html}
""", [
        f'tl.fromTo("#{comp_id}-frame", {{ opacity: 0, y: 44, scale: 0.97 }}, '
        f'{{ opacity: 1, y: 0, scale: 1, duration: 0.45, ease: "power3.out" }}, 0.25);',
        f'tl.fromTo("#{comp_id}-frame img", {{ scale: 1.12 }}, {{ scale: 1.2, duration: {dur + 1}, ease: "none" }}, 0);',
        f'tl.fromTo("#{comp_id}-ghost", {{ opacity: 0, x: 60 }}, {{ opacity: 1, x: 0, duration: 0.45, ease: "power3.out" }}, 0);',
        f'tl.fromTo("#{comp_id}-tagchip", {{ opacity: 0, x: -36 }}, {{ opacity: 1, x: 0, duration: 0.3, ease: "power2.out" }}, 0.15);',
        _words_blur(f"#{comp_id}-claim", 1.0, 0.07),
        f'tl.fromTo("#{comp_id}-bar", {{ scaleX: 0 }}, {{ scaleX: 1, duration: {dur}, ease: "none", transformOrigin: "left" }}, 0);',
    ])


def comp_stat_card(pb: dict, comp_id: str, dur: float, num: str, tag: str, color: str,
                   stat_text: str, label: str | None) -> str:
    """数字卡：巨号数字（单数字时 count-up）+ 标签"""
    import re as _re
    head_html, head_css = _story_head(comp_id, num, tag, color)
    foot_html, foot_css = _story_foot(comp_id, color)
    nums = _re.findall(r"\d+(?:\.\d+)?", stat_text)
    body = f"""
    {head_html}
    <div id="{comp_id}-big" class="clip en brand" data-start="0.25" data-duration="20">{stat_text}</div>
    <div id="{comp_id}-label" class="clip" data-start="0.7" data-duration="20">{label or ""}</div>
    {foot_html}
    """
    style = f"""
    {head_css}{foot_css}
    #{comp_id}-big {{ position: absolute; left: 40px; right: 40px; top: 700px; text-align: center;
      font-size: 118px; font-weight: 900; color: var(--cyan); letter-spacing: 1px; }}
    #{comp_id}-label {{ position: absolute; left: 66px; right: 66px; top: 920px; text-align: center;
      font-size: 42px; color: var(--dim); font-weight: 700; letter-spacing: 3px; }}
    """
    tweens = [
        f'tl.fromTo("#{comp_id}-big", {{ opacity: 0, scale: 1.25, filter: "blur(8px)" }}, '
        f'{{ opacity: 1, scale: 1, filter: "blur(0px)", duration: 0.4, ease: "power4.out" }}, 0.25);',
        f'tl.fromTo("#{comp_id}-label", {{ opacity: 0, y: 20 }}, {{ opacity: 1, y: 0, duration: 0.3, ease: "power2.out" }}, 0.7);',
        f'tl.fromTo("#{comp_id}-bar", {{ scaleX: 0 }}, {{ scaleX: 1, duration: {dur}, ease: "none", transformOrigin: "left" }}, 0);',
        f'tl.fromTo("#{comp_id}-ghost", {{ opacity: 0, x: 60 }}, {{ opacity: 1, x: 0, duration: 0.45, ease: "power3.out" }}, 0);',
        f'tl.fromTo("#{comp_id}-tagchip", {{ opacity: 0, x: -36 }}, {{ opacity: 1, x: 0, duration: 0.3, ease: "power2.out" }}, 0.15);',
    ]
    # 单一数字 → count-up；多数字（如 19.6% → 41.2%）保持整体入场
    if len(nums) == 1 and len(stat_text) <= 8:
        decimals = len(nums[0].split(".")[1]) if "." in nums[0] else 0
        tweens.insert(0, (
            f'const o = {{ v: 0 }}; tl.to(o, {{ v: {nums[0]}, duration: {min(dur - 0.5, 1.1):.2f}, '
            f'ease: "power2.out", onUpdate: () => {{ document.querySelector("#{comp_id}-big").textContent = '
            f'({nums[0]} === 0) ? "{stat_text}" : "{stat_text}".replace("{nums[0]}", o.v.toFixed({decimals})); }} }}, 0.3);'
        ))
    return _page(comp_id, style, body, tweens)


def comp_insight(pb: dict, comp_id: str, dur: float, statement: str,
                 highlight: list[str]) -> str:
    """观点卡：衬线引号 + 判断文案"""
    claim_html, claim_css = _claim_html(comp_id, statement, highlight, 68, 880)
    return _page(comp_id, f"""
    {claim_css}
    #in-label {{ position: absolute; left: 66px; top: 300px; font-family: 'Inter', sans-serif;
      font-weight: 700; font-size: 34px; letter-spacing: 10px; color: var(--accent); }}
    #in-quote {{ position: absolute; left: 56px; top: 430px; font-family: 'Playfair Display', serif;
      font-size: 220px; color: var(--accent); line-height: 1; }}
    #in-rule {{ position: absolute; left: 66px; top: 780px; width: 0; height: 5px; background: var(--cyan); }}
""", f"""
    <div class="bug en" data-layout-ignore>AI <b>WEEKLY</b></div>
    <div id="in-label" class="clip en" data-start="0.15" data-duration="20">MY TAKE · 本周观点</div>
    <div id="in-quote" class="clip" data-start="0.25" data-duration="20">"</div>
    <div id="in-rule" class="clip" data-start="0.5" data-duration="20"></div>
    {claim_html}
""", [
        'tl.fromTo("#in-label", { opacity: 0, x: -30 }, { opacity: 1, x: 0, duration: 0.3, ease: "power2.out" }, 0.15);',
        'tl.fromTo("#in-quote", { opacity: 0, scale: 0.5 }, { opacity: 1, scale: 1, duration: 0.4, ease: "back.out(1.6)" }, 0.25);',
        'tl.fromTo("#in-rule", { width: 0 }, { width: 360, duration: 0.45, ease: "power3.inOut" }, 0.5);',
        _words_blur("#in-claim", 0.8, 0.08),
    ])


def comp_outro(pb: dict, comp_id: str, dur: float, text: str) -> str:
    """片尾：字标 + 收束语"""
    return _page(comp_id, """
    #ot-wrap { position: absolute; inset: 0; display: flex; flex-direction: column;
      justify-content: center; align-items: center; }
    #ot-logo { font-family: 'Archivo Black', sans-serif; font-size: 110px; letter-spacing: 4px;
      color: var(--accent); }
    #ot-text { margin-top: 46px; font-size: 52px; font-weight: 700; color: var(--ink); letter-spacing: 3px; }
""", f"""
    <div id="ot-wrap">
      <div id="ot-logo" class="clip en" data-start="0.1" data-duration="20">AI WEEKLY</div>
      <div id="ot-text" class="clip" data-start="0.4" data-duration="20">{text}</div>
    </div>
""", [
        'tl.fromTo("#ot-logo", { opacity: 0, filter: "blur(10px)", scale: 0.92 }, '
        '{ opacity: 1, filter: "blur(0px)", scale: 1, duration: 0.45, ease: "power4.out" }, 0.1);',
        'tl.fromTo("#ot-text", { opacity: 0, filter: "blur(6px)" }, '
        '{ opacity: 1, filter: "blur(0px)", duration: 0.3, ease: "power2.out" }, 0.4);',
    ])


# ── 组装 ──────────────────────────────────────────────

def _story_meta(ep_dir: Path) -> dict:
    sel_path = ep_dir / "artifacts" / "selected_news.json"
    if sel_path.exists():
        return {s["id"]: s for s in json.loads(sel_path.read_text(encoding="utf-8"))["stories"]}
    return {}


def _build_project(ep_dir: Path, pb: dict, plan: dict, scripts: dict[str, dict],
                   manifest: dict, project: dict, langs: list[str]) -> dict:
    """组装各语言 HyperFrames 项目（无音轨——配音在人工确认 HTML 后加入）"""
    results = {}
    seg_order = [s["id"] for s in scripts["zh"]["segments"]]
    asset_by_scene = {e["scene_id"]: e for e in manifest["entries"]}
    stories = _story_meta(ep_dir)
    gap = 0.1

    for lang in langs:
        script = scripts[lang]
        rdir = ep_dir / "renders" / f"hf-{lang}"
        if rdir.exists():
            shutil.rmtree(rdir)
        (rdir / "compositions").mkdir(parents=True)
        (rdir / "assets").mkdir()

        for e in manifest["entries"]:
            if e.get("path"):
                src = ep_dir / e["path"]
                if src.exists():
                    shutil.copy(src, rdir / "assets" / f"{e['scene_id']}{src.suffix}")

        scenes_by_seg: dict[str, list[dict]] = {}
        for sc in plan["scenes"]:
            scenes_by_seg.setdefault(sc["seg"], []).append(sc)
        # 段落时长 = 段内镜头 seconds 之和（60s 主模板；无 TTS 依赖）
        seg_dur = {sid: round(sum(sc["seconds"] for sc in scs), 2)
                   for sid, scs in scenes_by_seg.items()}
        theme = plan.get("theme_headline") or scripts["zh"].get("theme_headline", "")
        date_range = f"{project['week_start'][5:7]}/{project['week_start'][8:10]}-{project['week_end'][5:7]}/{project['week_end'][8:10]}"
        vl = pb["categories"]

        hosts, cursor = [], 0.0
        seg_i = 0
        for sid in seg_order:
            scs = scenes_by_seg.get(sid, [])
            seg_i += 1
            for sc in scs:
                comp_id = sc["id"]
                dur = max(sc["seconds"], 1.0)
                story = stories.get(sc["seg"]) if sc["seg"].startswith("s") else None
                if sc["seg"] == "roundup":
                    tag, color = "SIGNALS · 信号", pb["visual_language"]["accent"]
                else:
                    # 快讯段（s4/s5，selected_news 之外）按内容指定分类
                    default_cat = {"s4": "tools", "s5": "breakthrough"}.get(sc["seg"], "breakthrough")
                    cat = (story or {}).get("category", default_cat)
                    cinfo = vl.get(cat, vl["breakthrough"])
                    tag = f'{cinfo["zh"]} · {cinfo["en"]}'
                    color = cinfo["color"]
                num = sc["seg"][-1].upper() if sc["seg"].startswith("s") else ""
                ov = (sc.get(f"text_overlay_{lang}") or sc.get("text_overlay") or "")
                asset = asset_by_scene.get(comp_id)
                img = None
                if asset and asset.get("path"):
                    img = f"assets/{comp_id}{Path(asset['path']).suffix}"
                st = sc["type"]
                if st == "brand_intro":
                    html = comp_intro(pb, comp_id, dur, project["vol"], date_range,
                                      pb["identity"]["tagline"])
                elif st == "brand_outro":
                    ot = next(s for s in script["segments"] if s["id"] == "outro")
                    html = comp_outro(pb, comp_id, dur, ot.get("on_screen") or ot["narration"])
                elif st == "stat_card":
                    label = None
                    if lang == "zh" and sc["seg"] == "s2":
                        label = "Ember-0 真机 16 项双臂操作"
                    html = comp_stat_card(pb, comp_id, dur, num, tag, color, ov, label)
                elif st == "insight_card":
                    ins = next(s for s in script["segments"] if s["id"] == "insight")
                    hl = (ins["subtitles"][0].get("highlight") if ins.get("subtitles") else []) or []
                    html = comp_insight(pb, comp_id, dur, ov, hl)
                elif st == "fact_panel":
                    rows = sc.get("data_rows") or []
                    html = comp_fact_panel(pb, comp_id, dur, num, tag, color,
                                           ov, rows, sc.get("source_note"),
                                           panel_title=sc.get("panel_title"))
                elif st in ("article_visual", "product_shot") and img:
                    html = comp_article_visual(pb, comp_id, dur, num, tag, color, img, ov, [],
                                               source=sc.get("source_note"))
                elif st == "broll" and sid == "hook":
                    # 钩子主张取旁白第一分句（主题句只做小字标签）
                    hk = next(s for s in script["segments"] if s["id"] == "hook")
                    claim = hk["narration"].split("——")[0].split(".")[0]
                    chips = ["证明数学", "操作真机", "接管电脑"]
                    html = comp_hook(pb, comp_id, dur, claim, chips, theme)
                else:
                    sub = None
                    html = comp_text_card(pb, comp_id, dur, num, tag, color, ov, [], sub)
                (rdir / "compositions" / f"{comp_id}.html").write_text(html, encoding="utf-8")
                hosts.append((comp_id, round(cursor, 2), dur))
                cursor += dur + (gap if sc is not scs[-1] or seg_i < len(seg_order) else 0)

        total = round(cursor, 2)
        mounts = "\n".join(
            f'      <div id="{cid}" data-composition-id="{cid}" '
            f'data-composition-src="compositions/{cid}.html" '
            f'data-start="{start}" data-duration="{round(d, 2)}" '
            f'data-track-kind="graphics" data-width="{W}" data-height="{H}"></div>'
            for cid, start, d in hosts)
        variables = [
            {"id": "vol", "type": "number", "label": "期数", "default": project["vol"]},
            {"id": "date_range", "type": "string", "label": "日期范围", "default": date_range},
            {"id": "theme", "type": "string", "label": "本期主题", "default": theme},
        ]
        index = f"""<html data-composition-variables='{json.dumps(variables, ensure_ascii=False)}'>
  <head>
    <script src="https://cdn.jsdelivr.net/npm/gsap@3/dist/gsap.min.js"></script>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{total}"
         data-width="{W}" data-height="{H}">
{mounts}
    </div>
    <script>
      window.__timelines["main"] = gsap.timeline({{ paused: true }});
    </script>
  </body>
</html>
"""
        (rdir / "index.html").write_text(index, encoding="utf-8")
        log.info(f"[{lang}] HTML 项目 → {rdir}（{total}s，{len(hosts)} 场景，无音轨）")
        results[lang] = {"dir": str(rdir), "seconds": total, "scenes": len(hosts)}
    return results


def run_render(ep_dir: Path, force: bool = False, langs: list[str] | None = None,
               render_video: bool = False) -> dict:
    """主入口：生成 HTML 项目 + lint/check；render_video=True 才出 MP4（人工确认后）"""
    pb = load_playbook()
    from weekly_video import schemas
    plan = schemas.read_artifact(ep_dir, "scene_plan.json")
    manifest = schemas.read_artifact(ep_dir, "asset_manifest.json")
    project = json.loads((ep_dir / "project.json").read_text(encoding="utf-8"))
    langs = langs or ["zh", "en"]
    scripts = {lang: schemas.read_artifact(ep_dir, f"script.{lang}.json") for lang in langs if
               (ep_dir / "artifacts" / f"script.{lang}.json").exists()}
    if not scripts:
        raise FileNotFoundError("缺少 script.*.json（storyboard 阶段需要）")

    built = _build_project(ep_dir, pb, plan, scripts, manifest, project, langs)

    # lint + check 门禁（HTML 质量下限）
    ok = True
    for lang, info in built.items():
        rdir = Path(info["dir"])
        for cmd in (["npx", "hyperframes", "lint"], ["npx", "hyperframes", "check"]):
            r = subprocess.run(cmd, cwd=rdir, capture_output=True, text=True)
            if r.returncode != 0:
                log.error(f"[{lang}] {cmd[-1]} 未通过:\n{r.stdout[-2000:]}\n{r.stderr[-600:]}")
                ok = False
            else:
                log.info(f"[{lang}] hyperframes {cmd[-1]} ✓")

    if render_video and ok:
        env = {**os.environ, "PUPPETEER_EXECUTABLE_PATH": EGO_BROWSER}
        for lang, info in built.items():
            rdir = Path(info["dir"])
            out = ep_dir / "renders" / f"AI-Weekly.{lang}.mp4"
            r = subprocess.run(["npx", "hyperframes", "render", ".", "--output", str(out)],
                               cwd=rdir, capture_output=True, text=True, timeout=1200, env=env)
            info["video"] = str(out) if (r.returncode == 0 and out.exists()) else None
            log.info(f"[{lang}] {'成片 → ' + str(out) if info['video'] else '渲染失败'}")
    return {"ok": ok, "built": built}


if __name__ == "__main__":
    import sys
    print(run_render(Path(sys.argv[1])))
