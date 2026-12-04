# -*- coding: utf-8 -*-
"""render v5：滚动剧场格式（参考竞品拆解后重建）。

格式（2026-11-24 用户定版）：真实文章页长截图在浏览器窗口内按旁白句节拍滚动，
数据由旁白承载 + 截图本体承载；底部逐句字幕条 + 固定品牌块；全程画面连续运动。

场景类型：
- scroll_story：浏览器窗口 + 长图滚动（waypoints 按句节拍）+ 逐句字幕
- insight_card / brand_outro：沿用但适配新背景
无音轨——配音在 HTML 确认后按 cue 时间轴合成。
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
from pathlib import Path

import yaml
from PIL import Image

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("render")

PROJ_ROOT = Path(__file__).resolve().parent.parent
PLAYBOOK_PATH = PROJ_ROOT / "styles" / "ai-weekly.yaml"
EGO_BROWSER = "/Applications/ego lite.app/Contents/MacOS/ego lite"

W, H = 1080, 1920
# 窗口几何：内容带 168~1330；窗口 240~1160；字幕带 1210~1330；品牌块 1560
WIN = {"left": 60, "right": 60, "top": 380, "bar": 56, "bottom": 1150}
CAP_TOP = 1180
BRAND_TOP = 1380
# HyperFrames 多挂载渲染的采集区比 1920 少底部 84px（未填充画布=白条，2026-12-04 定位）；
# 渲染完成后用品牌暗色覆盖（该区域本就无内容，视觉等价于根背景）
WHITE_STRIP_FIX = {"y": 1824, "h": 96, "color": "0x0a0e14"}

FONT_FACE = """
    @font-face { font-family: 'PingFangLocal'; src: local('PingFang SC'); }
    @font-face { font-family: 'PingFang SC'; src: local('PingFang SC'); }
"""


def load_playbook() -> dict:
    with open(PLAYBOOK_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _load_config() -> dict:
    """读 config.yaml（gap 等运行参数与 tts 共用同一来源）"""
    with open(PROJ_ROOT / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _tl(comp_id: str, tweens: list[str]) -> str:
    body = "\n      ".join(t for t in tweens if t)
    return f"""
    <script>
      const tl = gsap.timeline({{ paused: true }});
      {body}
      window.__timelines["{comp_id}"] = tl;
    </script>
"""


BASE_CSS = f"""
    @font-face {{ font-family: 'PingFangLocal'; src: local('PingFang SC'); }}
    @font-face {{ font-family: 'PingFang SC'; src: local('PingFang SC'); }}
    #root {{ position: absolute; inset: 0;
      background:
        radial-gradient(900px 700px at 18% 12%, rgba(52,54,58,0.9), transparent 60%),
        radial-gradient(800px 600px at 85% 30%, rgba(38,40,43,0.75), transparent 65%),
        radial-gradient(1000px 800px at 50% 95%, rgba(16,17,18,0.9), transparent 70%),
        linear-gradient(160deg, #1a1c1e 0%, #101113 55%, #141517 100%);
      font-family: 'PingFangLocal', 'Noto Sans JP', sans-serif; overflow: hidden; }}
    .en {{ font-family: 'Inter', 'Noto Sans JP', sans-serif; }}
    .brand {{ font-family: 'Archivo Black', 'Inter', sans-serif; }}
    /* 环境光斑（质感背景装饰） */
    .amb {{ position: absolute; inset: 0; }}
    .amb i {{ position: absolute; border-radius: 50%; filter: blur(60px); opacity: 0.16; }}
    /* 浏览器窗口 */
    .bwin {{ position: absolute; left: {WIN['left']}px; right: {WIN['right']}px;
      top: {WIN['top']}px; height: {WIN['bottom'] - WIN['top']}px;
      border-radius: 26px; overflow: hidden; background: #111213;
      box-shadow: 0 40px 120px rgba(0,0,0,0.65), 0 0 0 1px rgba(148,163,184,0.18); }}
    .bbar {{ position: absolute; left: 0; right: 0; top: 0; height: {WIN['bar']}px;
      background: #1d1f21; display: flex; align-items: center; padding: 0 26px; gap: 10px; }}
    .bdot {{ width: 15px; height: 15px; border-radius: 50%; }}
    .burl {{ margin-left: 16px; height: 34px; padding: 0 22px; border-radius: 10px;
      background: rgba(148,163,184,0.12); color: #8b98a9; font-size: 24px;
      display: flex; align-items: center; font-family: 'Inter', sans-serif; }}
    .bview {{ position: absolute; left: 0; right: 0; top: {WIN['bar']}px;
      bottom: 0; overflow: hidden; background: #fff; }}
    .bview img {{ position: absolute; left: 0; top: 0; width: 100%; }}
    /* 逐句字幕（电影式：轻盈底、适中字号、底部字幕带） */
    .cap {{ position: absolute; left: 130px; right: 130px; top: {CAP_TOP}px;
      min-height: 64px; display: flex; align-items: center; justify-content: center;
      padding: 10px 20px; box-sizing: border-box; }}
    .cap span {{ font-size: 34px; font-weight: 600; color: #ffffff;
      line-height: 1.3; text-align: center; letter-spacing: 1.5px;
      text-shadow: 0 2px 12px rgba(6,9,14,1), 0 0 4px rgba(6,9,14,0.9); }}
    .cap .hl {{ color: #4d9fff; font-weight: 900; }}
    /* 数据浮层（用户视角标注卡） */
    .dchip {{ position: absolute; padding: 18px 30px; border-radius: 16px;
      background: rgba(6,9,14,0.78); border-left: 5px solid #22d3ee;
      box-shadow: 0 12px 40px rgba(0,0,0,0.5); }}
    .dchip-label {{ font-size: 26px; color: #94a3b8; font-weight: 700; letter-spacing: 1px; }}
    .dchip-value {{ margin-top: 8px; font-size: 38px; font-weight: 800; color: #22d3ee;
      font-family: 'Inter', 'PingFangLocal', sans-serif; }}
    /* 固定品牌块（全程驻留） */
    .bbrand {{ position: absolute; left: 60px; right: 150px; top: {BRAND_TOP}px;
      display: flex; align-items: center; justify-content: center; gap: 22px; }}
    .bbrand .bb-logo {{ font-family: 'Archivo Black', sans-serif; font-size: 44px;
      color: #3b82f6; letter-spacing: 2px; }}
    .bbrand .bb-seg {{ font-size: 36px; font-weight: 800; color: #f2f5f9; letter-spacing: 3px; }}
"""


def _page(comp_id: str, extra_css: str, body: str, tweens: list[str]) -> str:
    return f"""<template>
  <style>{BASE_CSS}
    {extra_css}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-width="{W}" data-height="{H}">
    <div class="amb" data-layout-ignore>
      <i style="left:-120px; top:200px; width:520px; height:520px; background:#8a8d92;"></i>
      <i style="right:-140px; top:900px; width:560px; height:560px; background:#5d6065;"></i>
    </div>
    {body}
  </div>
  {_tl(comp_id, tweens)}
</template>
"""


def _brand(vol: int, seg_label: str) -> str:
    return (f'<div class="bbrand" data-layout-ignore>'
            f'<div class="bb-logo en">AI WEEKLY</div>'
            f'<div class="bb-seg">{seg_label} · VOL.{vol:02d}</div></div>')


def _cues_for(sc: dict, lang: str) -> list:
    """取该语言的逐句字幕：cues_{lang} 优先，缺省回退共享 cues。"""
    return sc.get(f"cues_{lang}") or sc.get("cues") or []


def _rich(text: str, highlights: list | None) -> str:
    """字幕关键词高亮：把 highlight 命中的词包成 .hl span（品牌蓝加粗）。"""
    import html as _html
    safe = _html.escape(text)
    for w in highlights or []:
        w = str(w).strip()
        if w and w in safe:
            safe = safe.replace(_html.escape(w), f'<span class="hl">{_html.escape(w)}</span>')
    return safe


def comp_scroll_story(pb: dict, sc: dict, comp_id: str, dur: float, vol: int,
                      seg_label: str, plate_path: Path, lang: str) -> str:
    """滚动剧场：浏览器窗口 + 长图按句节拍滚动 + 逐句字幕 + 品牌块。

    用户视角（2026-11-25 用户定版）：内容放大 1.7×——文字手机阅读级，
    滚动即"代替用户刷屏"；路点处叠加数据浮层（label+value 绿色高亮卡）。
    """
    plate_img = Image.open(plate_path)
    pw, phh = plate_img.size
    view_w = W - WIN["left"] - WIN["right"]            # 960
    view_h = WIN["bottom"] - WIN["top"] - WIN["bar"]   # 714
    # 自适应缩放：已裁正文栏（≤1500px 宽）→ 1.0× 全宽可读；
    # 未裁全宽页（>1500px）→ 1.6× 用户视角放大
    ZOOM = 1.6 if pw > 1500 else 1.0
    disp_w = view_w * ZOOM                              # 显示宽度
    disp_h = disp_w * phh / pw                          # 放大后长图高度
    scroll_range = max(disp_h - view_h, 0)
    x_off = -(disp_w - view_w) / 2                      # 水平居中（内容栏）
    # 短图（高度不足窗口）：强制铺满窗口（object-fit: cover），消灭漏底白块；
    # 不滚动，走慢推动画
    short_img = disp_h < view_h
    img_src = f"assets/{comp_id}{plate_path.suffix}"

    claim = (sc.get(f"text_overlay_{lang}") or sc.get("text_overlay")
             or sc.get("claim") or "")
    domain = sc.get("domain", "")
    cues = _cues_for(sc, lang)
    waypoints = sc.get("waypoints") or []

    body = f"""
    <div class="bwin" id="{comp_id}-win">
      <div class="bbar">
        <div class="bdot" style="background:#ff5f57;"></div>
        <div class="bdot" style="background:#febc2e;"></div>
        <div class="bdot" style="background:#28c840;"></div>
        <div class="burl">{domain}</div>
      </div>
      <div class="bview"><img id="{comp_id}-shot" src="{img_src}" alt=""
           style="{f'width: 100%; height: 100%; object-fit: cover;' if short_img else
                  f'width: {disp_w:.0f}px; height: auto; left: {x_off:.0f}px;'}"></div>
    </div>
    <div id="{comp_id}-claim" class="clip" data-start="0.15" data-duration="20">{claim}</div>
    {_brand(vol, seg_label)}
    """
    css = f"""
    #{comp_id}-claim {{ position: absolute; left: 60px; top: 300px; right: 60px;
      font-size: 44px; font-weight: 800; color: #f2f5f9; letter-spacing: 2px;
      display: flex; justify-content: space-between; align-items: flex-end; }}
    #{comp_id}-claim::after {{ content: '{(sc.get("source_note") or "")}'; font-size: 24px;
      color: #8b98a9; font-weight: 400; letter-spacing: 1px; }}
    """

    tweens = [
        f'tl.fromTo("#{comp_id}-win", {{ opacity: 0, y: 60, scale: 0.95 }}, '
        f'{{ opacity: 1, y: 0, scale: 1, duration: 0.5, ease: "power3.out" }}, 0.1);',
        f'tl.fromTo("#{comp_id}-claim", {{ opacity: 0, y: 24 }}, '
        f'{{ opacity: 1, y: 0, duration: 0.35, ease: "power3.out" }}, 0.25);',
    ]
    # 滚动路点（按句节拍滚动到文章对应位置）
    for t, frac in waypoints:
        tweens.append(
            f'tl.to("#{comp_id}-shot", {{ y: {-round(frac * scroll_range)}, '
            f'duration: 0.9, ease: "power2.inOut" }}, {t});')
    # 逐句字幕条：长句在逗号处拆分为多段，均分该句时长
    caps = []  # (t, dur, text, highlight)
    for i, cue in enumerate(cues):
        start = cue["t"] if i > 0 else 0.15
        cend = cues[i + 1]["t"] if i + 1 < len(cues) else dur
        cdur = max(round(cend - start, 2), 0.8)
        text = cue["text"].rstrip("。")
        hl = cue.get("highlight")
        if len(text) <= 19:
            caps.append((start, cdur, text, hl))
        else:
            import re as _re
            parts = [x for x in _re.split(r"(?<=[，；：])", text) if x.strip()]
            parts = [x for x in parts]
            # 二次合并过短段
            merged = []
            for x in parts:
                if merged and len(merged[-1]) + len(x) <= 19:
                    merged[-1] += x
                else:
                    merged.append(x)
            seg_d = cdur / len(merged)
            for j, x in enumerate(merged):
                caps.append((round(start + j * seg_d, 2), round(seg_d, 2),
                             x.strip("，").rstrip("。；："), hl))
    for i, (start, cdur, text, hl) in enumerate(caps):
        body += (f'<div class="cap" id="{comp_id}-cap{i}" data-start="{start}" '
                 f'data-duration="{cdur}"><span>{_rich(text, hl)}</span></div>')
        tweens.append(
            f'tl.fromTo("#{comp_id}-cap{i}", {{ opacity: 0, y: 18 }}, '
            f'{{ opacity: 1, y: 0, duration: 0.25, ease: "power2.out" }}, {start});')
    # 数据浮层：路点处的关键数据 chip（用户化标注，绿色高亮风格；限制在窗口内）
    chips = sc.get("chips") or []
    for i, (t, label, value) in enumerate(chips):
        top = WIN["top"] + 60 + i * 155
        side = "left: 110px;" if i % 2 == 0 else "right: 130px;"
        body += (f'<div class="dchip" id="{comp_id}-chip{i}" data-start="{float(t) + 0.9:.2f}" '
                 f'data-duration="2.6">'
                 f'<div class="dchip-label">{label}</div>'
                 f'<div class="dchip-value">{value}</div></div>')
        css += (f'#{comp_id}-chip{i} {{ top: {top}px; {side} }}')
        tweens.append(
            f'tl.fromTo("#{comp_id}-chip{i}", {{ opacity: 0, scale: 0.8, filter: "blur(4px)" }}, '
            f'{{ opacity: 1, scale: 1, filter: "blur(0px)", duration: 0.35, ease: "back.out(1.5)" }}, '
            f'{float(t) + 0.9:.2f});')
        tweens.append(
            f'tl.to("#{comp_id}-chip{i}", {{ opacity: 0, duration: 0.3 }}, {float(t) + 0.9 + 2.3:.2f});')

    # 短图场景：慢推（铺满后推近，无位移）
    if short_img:
        tweens.append(
            f'tl.fromTo("#{comp_id}-shot", {{ scale: 1.0 }}, {{ scale: 1.12, duration: {dur}, '
            f'ease: "none", transformOrigin: "50% 40%" }}, 0);')
    # 无路点场景（hook / 短图）：停在指定位置 + 慢推
    elif not waypoints and sc.get("plate_frac") is not None:
        tweens.append(
            f'tl.set("#{comp_id}-shot", {{ y: {-round(sc["plate_frac"] * scroll_range)} }}, 0);')
        tweens.append(
            f'tl.fromTo("#{comp_id}-shot", {{ scale: 1.0 }}, {{ scale: 1.12, duration: {dur}, '
            f'ease: "none", transformOrigin: "50% 40%" }}, 0);')
    return _page(comp_id, css, body, tweens)


def comp_insight(pb: dict, comp_id: str, dur: float, vol: int, statement: str) -> str:
    """观点：环境背景 + 大字判断"""
    return _page(comp_id, f"""
    #in-label {{ position: absolute; left: 66px; top: 500px; font-family: 'Inter', sans-serif;
      font-weight: 700; font-size: 34px; letter-spacing: 10px; color: #3b82f6; }}
    #in-quote {{ position: absolute; left: 56px; top: 600px; font-family: 'Playfair Display', serif;
      font-size: 200px; color: #3b82f6; line-height: 1; }}
    #in-rule {{ position: absolute; left: 66px; top: 900px; width: 0; height: 5px; background: #22d3ee; }}
    #in-claim {{ position: absolute; left: 66px; right: 66px; top: 990px;
      font-size: 64px; font-weight: 800; color: #f2f5f9; line-height: 1.4; }}
""", f"""
    <div id="in-label" class="clip en" data-start="0.15" data-duration="20">MY TAKE · 本周观点</div>
    <div id="in-quote" class="clip" data-start="0.25" data-duration="20">"</div>
    <div id="in-rule" class="clip" data-start="0.5" data-duration="20"></div>
    <div id="in-claim" class="clip" data-start="0.7" data-duration="20">{statement}</div>
    {_brand(vol, "本周观点")}
""", [
        'tl.fromTo("#in-label", { opacity: 0, x: -30 }, { opacity: 1, x: 0, duration: 0.3, ease: "power2.out" }, 0.15);',
        'tl.fromTo("#in-quote", { opacity: 0, scale: 0.5 }, { opacity: 1, scale: 1, duration: 0.4, ease: "back.out(1.6)" }, 0.25);',
        'tl.fromTo("#in-rule", { width: 0 }, { width: 360, duration: 0.45, ease: "power3.inOut" }, 0.5);',
        'tl.fromTo("#in-claim", { opacity: 0, filter: "blur(6px)" }, '
        '{ opacity: 1, filter: "blur(0px)", duration: 0.4, ease: "power3.out" }, 0.7);',
    ])


def comp_outro(pb: dict, comp_id: str, dur: float, vol: int, text: str) -> str:
    return _page(comp_id, """
    #ot-wrap { position: absolute; inset: 0; display: flex; flex-direction: column;
      justify-content: center; align-items: center; }
    #ot-logo { font-family: 'Archivo Black', sans-serif; font-size: 110px; letter-spacing: 4px;
      color: #3b82f6; }
    #ot-text { margin-top: 46px; font-size: 52px; font-weight: 700; color: #f2f5f9; letter-spacing: 3px; }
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



def comp_data_card(pb: dict, sc: dict, comp_id: str, dur: float, vol: int,
                   seg_label: str, lang: str, bg_image: Path | None = None) -> str:
    """数据卡：无真实截图的事件——大数字 + 关键行 + 逐句字幕（品牌块驻留）"""
    claim = sc.get(f"text_overlay_{lang}") or sc.get("text_overlay") or ""
    rows = sc.get("data_rows") or []
    stat = sc.get("stat")
    cues = _cues_for(sc, lang)
    body = ""
    bg_css = ""
    if bg_image:
        body = (f'<div class="bghold" data-layout-ignore>'
                f'<img src="assets/{comp_id}-bg{bg_image.suffix}" alt=""></div>'
                f'<div class="bgdim" data-layout-ignore></div>')
        # 真实页面底图（多为亮色白底）必须重暗化，否则白字数据卡不可读
        bg_css = """
    .bghold { position: absolute; inset: 0; overflow: hidden; }
    .bghold img { position: absolute; left: 0; top: 0; width: 100%; height: 100%;
      object-fit: cover; }
    .bgdim { position: absolute; inset: 0;
      background: linear-gradient(rgba(10,10,11,0.80), rgba(10,10,11,0.88)); }
    """
    body += f"""
    <div id="{comp_id}-claim" class="clip" data-start="0.15" data-duration="20">{claim}</div>
    {_brand(vol, seg_label)}
    """
    css = f"""
    #{comp_id}-claim {{ position: absolute; left: 60px; top: 300px; right: 60px;
      font-size: 48px; font-weight: 800; color: #f2f5f9; letter-spacing: 2px;
      display: flex; justify-content: space-between; align-items: flex-end; }}
    #{comp_id}-claim::after {{ content: '{(sc.get("source_note") or "")}'; font-size: 24px;
      color: #8b98a9; font-weight: 400; }}
    """
    css += bg_css
    tweens = [
        f'tl.fromTo("#{comp_id}-claim", {{ opacity: 0, y: 24 }}, '
        f'{{ opacity: 1, y: 0, duration: 0.35, ease: "power3.out" }}, 0.25);',
    ]
    top = WIN['top'] + 40   # claim(300) 之下，行起点
    if stat:
        body += (f'<div id="{comp_id}-stat" class="clip en brand" data-start="0.4" '
                 f'data-duration="20">{stat}</div>')
        css += (f'#{comp_id}-stat {{ position: absolute; left: 40px; right: 40px; top: {top}px;'
                f' text-align: center; font-size: 130px; font-weight: 900; color: #22d3ee; }}')
        tweens.append(
            f'tl.fromTo("#{comp_id}-stat", {{ opacity: 0, scale: 1.25, filter: "blur(8px)" }}, '
            f'{{ opacity: 1, scale: 1, filter: "blur(0px)", duration: 0.4, ease: "power4.out" }}, 0.4);')
        top += 190
    for i, row in enumerate(rows):
        rt = top + i * 120
        body += (
            f'<div class="row" id="{comp_id}-r{i}" data-start="{0.6 + i * 0.3:.2f}" data-duration="20">'
            f'<div class="row-label">{row["label"]}</div>'
            f'<div class="row-value">{row["value"]}</div></div>')
        css += (f'#{comp_id}-r{i} {{ top: {rt}px; }}')
        tweens.append(
            f'tl.fromTo("#{comp_id}-r{i}", {{ opacity: 0, x: -40, filter: "blur(4px)" }}, '
            f'{{ opacity: 1, x: 0, filter: "blur(0px)", duration: 0.3, ease: "power3.out" }}, '
            f'{0.6 + i * 0.3:.2f});')
    css += """
    .row { position: absolute; left: 60px; right: 60px; height: 100px;
      display: flex; align-items: center; justify-content: space-between; gap: 26px;
      background: rgba(20,20,22,0.55); border: 1px solid rgba(160,164,170,0.22);
      border-radius: 18px; padding: 0 36px; box-sizing: border-box; }
    .row-label { font-size: 32px; color: #94a3b8; font-weight: 700; }
    .row-value { font-size: 36px; font-weight: 800; color: #f2f5f9;
      font-family: 'Inter', 'PingFangLocal', sans-serif; text-align: right; }
    """
    # 逐句字幕
    for i, cue in enumerate(cues):
        start = cue["t"] if i > 0 else 0.15
        cend = cues[i + 1]["t"] if i + 1 < len(cues) else dur
        cdur = max(round(cend - start, 2), 0.8)
        body += (f'<div class="cap" id="{comp_id}-cap{i}" data-start="{start}" '
                 f'data-duration="{cdur}"><span>{_rich(cue["text"].rstrip("。"), cue.get("highlight"))}</span></div>')
        tweens.append(
            f'tl.fromTo("#{comp_id}-cap{i}", {{ opacity: 0, y: 18 }}, '
            f'{{ opacity: 1, y: 0, duration: 0.25, ease: "power2.out" }}, {start});')
    return _page(comp_id, css, body, tweens)



def comp_ai_visual(pb: dict, sc: dict, comp_id: str, dur: float, vol: int,
                   seg_label: str, lang: str, img_path: Path) -> str:
    """AI 生成图场景：全幅慢推 + 大字断言 + 逐句字幕（氛围/示意，标注 AI-GENERATED）"""
    img_src = f"assets/{comp_id}{img_path.suffix}"
    claim = sc.get(f"text_overlay_{lang}") or sc.get("text_overlay") or ""
    cues = _cues_for(sc, lang)
    # 片头封面卡（用户 2026-12-04 要求：居中标注"第几周"+ 该周日期范围）
    cover = ""
    if sc.get("cover_title"):
        cover_sub = sc.get("cover_sub") or ""
        cover = (f'<div id="{comp_id}-cover" class="clip" data-start="0.2" data-duration="20">'
                 f'<div class="cover-title">{sc["cover_title"]}</div>'
                 f'<div class="cover-sub">{cover_sub}</div></div>')
    body = f"""
    <div class="bghold" data-layout-ignore><img id="{comp_id}-bg" src="{img_src}" alt=""></div>
    <div class="bgdim" data-layout-ignore></div>
    {cover}
    <div id="{comp_id}-claim" class="clip" data-start="0.15" data-duration="20">{claim}</div>
    <div id="{comp_id}-tag" class="clip en" data-start="0.3" data-duration="20">AI-GENERATED</div>
    {_brand(vol, seg_label)}
    """
    css = f"""
    .bghold {{ position: absolute; inset: 0; overflow: hidden; }}
    .bghold img {{ position: absolute; left: 0; top: 0; width: 100%; height: 100%;
      object-fit: cover; }}
    .bgdim {{ position: absolute; inset: 0;
      background: linear-gradient(rgba(10,10,11,0.35), rgba(10,10,11,0.55)); }}
    #{comp_id}-claim {{ position: absolute; left: 60px; top: 300px; right: 60px;
      font-size: 56px; font-weight: 800; color: #f2f5f9; letter-spacing: 2px;
      text-shadow: 0 4px 24px rgba(10,10,11,0.8);
      display: flex; justify-content: space-between; align-items: flex-end; }}
    #{comp_id}-tag {{ position: absolute; right: 60px; top: 366px; font-size: 22px;
      letter-spacing: 4px; color: rgba(242,245,249,0.55); }}
    """
    if sc.get("cover_title"):
        css += f"""
    #{comp_id}-cover {{ position: absolute; left: 0; right: 0; top: 42%;
      display: flex; flex-direction: column; align-items: center; gap: 18px;
      text-shadow: 0 6px 30px rgba(10,10,11,0.9); }}
    #{comp_id}-cover .cover-title {{ font-size: 64px; font-weight: 800; color: #f2f5f9;
      letter-spacing: 6px; }}
    #{comp_id}-cover .cover-sub {{ font-size: 34px; font-weight: 600; color: #4d9fff;
      letter-spacing: 3px; }}
    """
        tweens = [
            f'tl.fromTo("#{comp_id}-bg", {{ scale: 1.08 }}, {{ scale: 1.18, duration: {dur}, '
            f'ease: "none" }}, 0);',
            f'tl.fromTo("#{comp_id}-cover", {{ opacity: 0, scale: 0.92 }}, '
            f'{{ opacity: 1, scale: 1, duration: 0.45, ease: "power3.out" }}, 0.2);',
            f'tl.to("#{comp_id}-cover", {{ opacity: 0, scale: 1.04, duration: 0.4, '
            f'ease: "power2.in" }}, 4.4);',
            f'tl.fromTo("#{comp_id}-claim", {{ opacity: 0, filter: "blur(8px)" }}, '
            f'{{ opacity: 1, filter: "blur(0px)", duration: 0.4, ease: "power3.out" }}, 0.15);',
            f'tl.fromTo("#{comp_id}-tag", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.3 }}, 0.3);',
        ]
    else:
        tweens = [
            f'tl.fromTo("#{comp_id}-bg", {{ scale: 1.08 }}, {{ scale: 1.18, duration: {dur}, '
            f'ease: "none" }}, 0);',
            f'tl.fromTo("#{comp_id}-claim", {{ opacity: 0, filter: "blur(8px)" }}, '
            f'{{ opacity: 1, filter: "blur(0px)", duration: 0.4, ease: "power3.out" }}, 0.15);',
            f'tl.fromTo("#{comp_id}-tag", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.3 }}, 0.3);',
        ]
    for i, cue in enumerate(cues):
        start = cue["t"] if i > 0 else 0.15
        cend = cues[i + 1]["t"] if i + 1 < len(cues) else dur
        cdur = max(round(cend - start, 2), 0.8)
        body += (f'<div class="cap" id="{comp_id}-cap{i}" data-start="{start}" '
                 f'data-duration="{cdur}"><span>{_rich(cue["text"].rstrip("。"), cue.get("highlight"))}</span></div>')
        tweens.append(
            f'tl.fromTo("#{comp_id}-cap{i}", {{ opacity: 0, y: 18 }}, '
            f'{{ opacity: 1, y: 0, duration: 0.25, ease: "power2.out" }}, {start});')
    return _page(comp_id, css, body, tweens)



def comp_window_image(pb: dict, sc: dict, comp_id: str, dur: float, vol: int,
                      seg_label: str, lang: str, img_path: Path) -> str:
    """窗口图片场景：真实文章配图在浏览器窗口内慢推 + 断言 + 逐句字幕"""
    img_src = f"assets/{comp_id}{img_path.suffix}"
    claim = sc.get(f"text_overlay_{lang}") or sc.get("text_overlay") or ""
    cues = _cues_for(sc, lang)
    body = f"""
    <div class="bwin" id="{comp_id}-win">
      <div class="bbar">
        <div class="bdot" style="background:#ff5f57;"></div>
        <div class="bdot" style="background:#febc2e;"></div>
        <div class="bdot" style="background:#28c840;"></div>
      </div>
      <div class="bview"><img id="{comp_id}-img" src="{img_src}" alt=""></div>
    </div>
    <div id="{comp_id}-claim" class="clip" data-start="0.15" data-duration="20">{claim}</div>
    {_brand(vol, seg_label)}
    """
    css = f"""
    #{comp_id}-claim {{ position: absolute; left: 60px; top: 300px; right: 60px;
      font-size: 44px; font-weight: 800; color: #f2f5f9; letter-spacing: 2px;
      display: flex; justify-content: space-between; align-items: flex-end; }}
    #{comp_id}-claim::after {{ content: '{(sc.get("source_note") or "")}'; font-size: 24px;
      color: #8b98a9; font-weight: 400; }}
    #{comp_id}-img {{ object-fit: cover; }}
    """
    tweens = [
        f'tl.fromTo("#{comp_id}-win", {{ opacity: 0, y: 50, scale: 0.96 }}, '
        f'{{ opacity: 1, y: 0, scale: 1, duration: 0.5, ease: "power3.out" }}, 0.1);',
        f'tl.fromTo("#{comp_id}-img", {{ scale: 1.05 }}, {{ scale: 1.15, duration: {dur}, ease: "none" }}, 0);',
        f'tl.fromTo("#{comp_id}-claim", {{ opacity: 0, y: 24 }}, '
        f'{{ opacity: 1, y: 0, duration: 0.35, ease: "power3.out" }}, 0.25);',
    ]
    for i, cue in enumerate(cues or []):
        start = cue["t"] if i > 0 else 0.15
        cend = (cues[i + 1]["t"] if i + 1 < len(cues) else dur)
        cdur = max(round(cend - start, 2), 0.8)
        body += (f'<div class="cap" id="{comp_id}-cap{i}" data-start="{start}" '
                 f'data-duration="{cdur}"><span>{_rich(cue["text"].rstrip("。"), cue.get("highlight"))}</span></div>')
        tweens.append(
            f'tl.fromTo("#{comp_id}-cap{i}", {{ opacity: 0, y: 18 }}, '
            f'{{ opacity: 1, y: 0, duration: 0.25, ease: "power2.out" }}, {start});')
    return _page(comp_id, css, body, tweens)


SEG_LABELS = {"hook": "一周 AI 大事", "s1": "第一件", "s2": "第二件", "s3": "第三件",
              "insight": "本周观点", "outro": "下期见"}


def run_render(ep_dir: Path, force: bool = False, langs: list[str] | None = None,
               render_video: bool = False) -> dict:
    """主入口：滚动剧场 HTML + lint/check；render_video=True 出 MP4"""
    pb = load_playbook()
    from weekly_video import schemas
    plan = schemas.read_artifact(ep_dir, "scene_plan.json")
    project = json.loads((ep_dir / "project.json").read_text(encoding="utf-8"))
    langs = langs or ["zh", "en"]
    scripts = {lang: schemas.read_artifact(ep_dir, f"script.{lang}.json") for lang in langs
               if (ep_dir / "artifacts" / f"script.{lang}.json").exists()}

    built = {}
    for lang in langs:
        script = scripts.get(lang)
        if not script:
            continue
        rdir = ep_dir / "renders" / f"hf-{lang}"
        if rdir.exists():
            shutil.rmtree(rdir, ignore_errors=True)   # 预览服务器可能占用 .hyperframes
        (rdir / "compositions").mkdir(parents=True)
        (rdir / "assets").mkdir()

        hosts, cursor = [], 0.0
        for sc in plan["scenes"]:
            comp_id = sc["id"]
            # 语言级时长：seconds_{lang} 优先（双语各自对齐实测音轨），缺省共享 seconds
            dur = sc.get(f"seconds_{lang}") or sc["seconds"]
            st = sc["type"]
            seg_label = SEG_LABELS.get(sc["seg"], "")
            if st == "scroll_story":
                plate = ep_dir / sc.get("plate")
                if not plate.exists():
                    raise FileNotFoundError(f"长截图缺失: {plate}")
                shutil.copy(plate, rdir / "assets" / f"{comp_id}{plate.suffix}")
                html = comp_scroll_story(pb, sc, comp_id, dur, project["vol"],
                                         seg_label, plate, lang)
            elif st in ("article_visual", "product_shot"):
                img = ep_dir / sc.get("plate") if sc.get("plate") else None
                if img and not img.exists():
                    img = ep_dir / "assets" / Path(sc["plate"]).name
                if img is not None and not img.exists() and (ep_dir / "assets/images" / f"{sc['id']}.png").exists():
                    img = ep_dir / "assets/images" / f"{sc['id']}.png"
                if img is None or not img.exists():
                    for cand in (ep_dir / "assets/images").glob(f"{sc['id']}.*"):
                        img = cand
                        break
                    img = None
                if img and img.exists():
                    shutil.copy(img, rdir / "assets" / f"{comp_id}{img.suffix}")
                    html = comp_window_image(pb, sc, comp_id, dur, project["vol"],
                                             seg_label, lang, img)
                else:
                    # 无图素材 → 数据卡兜底（宁要文字卡，不要空场景）
                    html = comp_data_card(pb, sc, comp_id, dur, project["vol"],
                                          seg_label, lang)
            elif st == "ai_visual":
                img = None
                if sc.get("plate"):
                    img = ep_dir / sc["plate"]
                    if not img.exists():
                        img = ep_dir / "assets" / Path(sc["plate"]).name
                if img and img.exists():
                    shutil.copy(img, rdir / "assets" / f"{comp_id}{img.suffix}")
                    html = comp_ai_visual(pb, sc, comp_id, dur, project["vol"],
                                          seg_label, lang, img)
                else:
                    html = comp_data_card(pb, sc, comp_id, dur, project["vol"],
                                          seg_label, lang)
            elif st == "data_card":
                bg = None
                if sc.get("bg_image"):
                    bg_src = ep_dir / sc["bg_image"]
                    if bg_src.exists():
                        shutil.copy(bg_src, rdir / "assets" / f"{comp_id}-bg{bg_src.suffix}")
                        bg = bg_src
                html = comp_data_card(pb, sc, comp_id, dur, project["vol"],
                                      seg_label, lang, bg_image=bg)
            elif st == "insight_card":
                html = comp_insight(pb, comp_id, dur, project["vol"],
                                    sc.get(f"text_overlay_{lang}") or sc.get("text_overlay") or "")
            elif st == "brand_outro":
                ot = next(s for s in script["segments"] if s["id"] == "outro")
                html = comp_outro(pb, comp_id, dur, project["vol"],
                                  ot.get("on_screen") or ot["narration"])
            else:
                continue
            (rdir / "compositions" / f"{comp_id}.html").write_text(html, encoding="utf-8")
            hosts.append((comp_id, round(cursor, 2), dur))
            nxt = plan["scenes"][min(plan["scenes"].index(sc) + 1, len(plan["scenes"]) - 1)]
            # 段间间隔须与音轨拼接 GAP 一致（config voice.gap_seconds），
            # 否则视频每段比音频早、累计漂移且片尾 outro 语音被截断；段内连续（音频无停顿）
            step_gap = float(_load_config().get("voice", {}).get("gap_seconds", 0.4)) \
                if nxt["seg"] != sc["seg"] else 0.0
            cursor += dur + step_gap
        total = round(cursor, 2)

        mounts = "\n".join(
            f'      <div id="{cid}" data-composition-id="{cid}" '
            f'data-composition-src="compositions/{cid}.html" '
            f'data-start="{start}" data-duration="{d}" '
            f'data-track-kind="graphics" data-width="{W}" data-height="{H}"></div>'
            for cid, start, d in hosts)
        # 旁白音轨（存在即挂载——声画一体）
        audio_tag = ""
        narration_mp3 = ep_dir / "assets" / "audio" / f"narration.{lang}.mp3"
        if narration_mp3.exists():
            shutil.copy(narration_mp3, rdir / "assets" / "narration.mp3")
            audio_tag = ('      <audio id="narration" class="clip" src="assets/narration.mp3" '
                         f'data-start="0" data-volume="1"></audio>\n')
        index = f"""<html>
  <head>
    <script src="https://cdn.jsdelivr.net/npm/gsap@3/dist/gsap.min.js"></script>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{total}"
         data-width="{W}" data-height="{H}">
{mounts}
{audio_tag}    </div>
    <script>
      window.__timelines["main"] = gsap.timeline({{ paused: true }});
    </script>
  </body>
</html>
"""
        (rdir / "index.html").write_text(index, encoding="utf-8")
        log.info(f"[{lang}] 滚动剧场 HTML → {rdir}（{total}s，{len(hosts)} 场景）")
        built[lang] = {"dir": str(rdir), "seconds": total, "scenes": len(hosts)}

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
                               cwd=rdir, capture_output=True, text=True, timeout=1500, env=env)
            info["video"] = str(out) if (r.returncode == 0 and out.exists()) else None
            log.info(f"[{lang}] {'成片 → ' + str(out) if info['video'] else '渲染失败'}")
            # 修复多挂载渲染的底部未填充白条（全局层，见 WHITE_STRIP_FIX 注释）
            if info["video"]:
                fx = out.with_suffix(".fix.mp4")
                subprocess.run(
                    ["ffmpeg", "-y", "-loglevel", "error", "-i", str(out),
                     "-vf", (f"drawbox=x=0:y={WHITE_STRIP_FIX['y']}:w=1080:h={WHITE_STRIP_FIX['h']}:"
                             f"color={WHITE_STRIP_FIX['color']}:t=fill"),
                     "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-c:a", "copy",
                     str(fx)], check=True)
                fx.replace(out)
                log.info(f"[{lang}] 底部白条已覆盖（品牌暗色）")
    return {"ok": ok, "built": built}


if __name__ == "__main__":
    import sys
    print(run_render(Path(sys.argv[1])))
