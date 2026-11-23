# -*- coding: utf-8 -*-
"""④ 渲染：生成 HyperFrames 项目（9:16 竖屏）并渲染成 MP4。

布局结构（60 秒版）：
  hook(4s) → overview(5s) → news×3(各~14s) → opinion(7s) → outro(3s)
视觉规范：黑底 + 科技蓝，全程字幕（重点词放大），图片 Ken Burns 慢推，
场景直接切换，中文字体用系统 PingFang SC（@font-face local）。
"""
from __future__ import annotations

import json
import logging
import shutil
import subprocess
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("render")

PROJ_ROOT = Path(__file__).resolve().parent.parent

# 分类标签配色（科技蓝基调 + 语义强调色）
CATEGORY_COLOR = {
    "突破": ("#3b82f6", "BREAKTHROUGH"),
    "产品": ("#22c55e", "PRODUCT"),
    "商业": ("#f59e0b", "BUSINESS"),
    "影响": ("#a78bfa", "IMPACT"),
}

FONT_FACE = """
    @font-face {
      font-family: 'PingFangLocal';
      src: local('PingFang SC');
    }
"""

# 各场景通用底色/文字样式
BASE_CSS = """
    #root { position: absolute; inset: 0; background: #0a0e14;
            font-family: 'PingFangLocal', 'Noto Sans JP', sans-serif; overflow: hidden; }
"""


def _timeline_js(comp_id: str, tweens: list[str]) -> str:
    """组装场景的 paused GSAP timeline 并注册"""
    body = "\n      ".join(tweens)
    return f"""
    <script>
      const tl = gsap.timeline({{ paused: true }});
      {body}
      window.__timelines["{comp_id}"] = tl;
    </script>
"""


def scene_hook(text: str) -> str:
    """钩子场景：大字快闪（0-4s）"""
    return f"""<template>
  <style>{FONT_FACE}
    {BASE_CSS}
    #hook-line {{ position: absolute; left: 90px; right: 90px; top: 760px;
      font-size: 84px; font-weight: 800; color: #f2f5f9; line-height: 1.28;
      letter-spacing: 2px; }}
    #hook-brand {{ position: absolute; left: 90px; bottom: 200px;
      font-size: 34px; letter-spacing: 10px; color: #60a5fa; font-weight: 700; }}
    #hook-bar {{ position: absolute; left: 0; top: 700px; width: 14px; height: 300px;
      background: #3b82f6; }}
  </style>
  <div id="root" data-composition-id="hook" data-width="1080" data-height="1920">
    <div id="hook-bar"></div>
    <div id="hook-line" class="clip" data-start="0.2" data-duration="3.6">{text}</div>
    <div id="hook-brand" class="clip" data-start="0.6" data-duration="3.2">AI WEEKLY</div>
  </div>
  {_timeline_js("hook", [
      'tl.fromTo("#hook-line", {opacity: 0, scale: 1.14, filter: "blur(10px)"}, {opacity: 1, scale: 1, filter: "blur(0px)", duration: 0.35, ease: "power4.out"}, 0.2);',
      'tl.fromTo("#hook-brand", {opacity: 0, x: -40}, {opacity: 1, x: 0, duration: 0.3, ease: "power2.out"}, 0.6);',
      'tl.fromTo("#hook-bar", {scaleY: 0}, {scaleY: 1, duration: 0.3, ease: "power3.out", transformOrigin: "top"}, 0.2);',
  ])}
</template>
"""


def scene_overview(vol: int, date_range: str) -> str:
    """概览场景：栏目卡 AI WEEKLY · VOL.xx + 日期（4-10s）"""
    return f"""<template>
  <style>{FONT_FACE}
    {BASE_CSS}
    #ov-wrap {{ position: absolute; inset: 0; display: flex;
      flex-direction: column; justify-content: center; align-items: center; }}
    #ov-logo {{ font-size: 110px; font-weight: 900; letter-spacing: 6px;
      color: #f2f5f9; font-family: 'Montserrat', sans-serif; }}
    #ov-vol {{ font-size: 44px; color: #60a5fa; letter-spacing: 8px;
      margin-top: 26px; font-weight: 700; }}
    #ov-date {{ font-size: 40px; color: #94a3b8; margin-top: 60px; letter-spacing: 3px; }}
    #ov-line {{ width: 0; height: 6px; background: #3b82f6; margin-top: 44px; }}
  </style>
  <div id="root" data-composition-id="overview" data-width="1080" data-height="1920">
    <div id="ov-wrap">
      <div id="ov-logo" class="clip" data-start="0.1" data-duration="4.6">AI WEEKLY</div>
      <div id="ov-vol" class="clip" data-start="0.4" data-duration="4.3">VOL. {vol:02d}</div>
      <div id="ov-line" class="clip" data-start="0.3" data-duration="4.4"></div>
      <div id="ov-date" class="clip" data-start="0.6" data-duration="4.1">{date_range}</div>
    </div>
  </div>
  {_timeline_js("overview", [
      'tl.fromTo("#ov-logo", {opacity: 0, y: 60}, {opacity: 1, y: 0, duration: 0.4, ease: "power3.out"}, 0.1);',
      'tl.fromTo("#ov-vol", {opacity: 0, y: 30}, {opacity: 1, y: 0, duration: 0.35, ease: "power2.out"}, 0.4);',
      'tl.fromTo("#ov-line", {width: 0}, {width: 640, duration: 0.5, ease: "power3.inOut"}, 0.3);',
      'tl.fromTo("#ov-date", {opacity: 0}, {opacity: 1, duration: 0.4}, 0.6);',
  ])}
</template>
"""


def scene_news(idx: int, item: dict, image_rel: str | None, caption: str) -> str:
    """新闻场景：分类标签 + 配图 Ken Burns + 大标题 + 底部字幕（每条约 14s）"""
    comp = f"news{idx}"
    color, cat_en = CATEGORY_COLOR.get(item.get("category", "突破"), CATEGORY_COLOR["突破"])
    img_tag = (f'<div id="{comp}-imgwrap" class="clip" data-start="0" data-duration="13.8">'
               f'<img id="{comp}-img" src="{image_rel}" alt=""></div>') if image_rel else ""
    img_css = (f"#{comp}-imgwrap {{ position: absolute; left: 60px; right: 60px; top: 340px; "
               f"height: 800px; border-radius: 28px; overflow: hidden; }} "
               f"#{comp}-img {{ width: 100%; height: 100%; object-fit: cover; }}") if image_rel else ""
    img_tween = (f'tl.fromTo("#{comp}-img", {{scale: 1.12}}, '
                 f'{{scale: 1.0, duration: 13.5, ease: "none"}}, 0);') if image_rel else ""
    return f"""<template>
  <style>{FONT_FACE}
    {BASE_CSS}
    #{comp}-tag {{ position: absolute; left: 60px; top: 150px; padding: 16px 34px;
      border-radius: 14px; color: {color}; border: 3px solid {color};
      font-size: 38px; font-weight: 700; letter-spacing: 4px; }}
    #{comp}-num {{ position: absolute; right: 60px; top: 130px; font-size: 100px;
      font-weight: 900; color: #1e293b; font-family: 'Montserrat', sans-serif; }}
    {img_css}
    #{comp}-title {{ position: absolute; left: 60px; right: 60px; top: 1200px;
      font-size: 58px; font-weight: 800; color: #f2f5f9; line-height: 1.3; }}
    #{comp}-cap {{ position: absolute; left: 60px; right: 60px; top: 1610px;
      font-size: 34px; color: #cbd5e1; line-height: 1.5; }}
    #{comp}-cap b {{ color: #60a5fa; font-size: 40px; }}
    #{comp}-bar {{ position: absolute; left: 0; bottom: 0; height: 10px; background: {color}; }}
  </style>
  <div id="root" data-composition-id="{comp}" data-width="1080" data-height="1920">
    <div id="{comp}-tag" class="clip" data-start="0.1" data-duration="13.7">{item.get("category", "突破")} · {cat_en}</div>
    <div id="{comp}-num" class="clip" data-start="0.2" data-duration="13.6">0{idx}</div>
    {img_tag}
    <div id="{comp}-title" class="clip" data-start="0.3" data-duration="13.5">{item["title"]}</div>
    <div id="{comp}-cap" class="clip" data-start="0.5" data-duration="13.3" data-layout-allow-caption-zone>{caption}</div>
    <div id="{comp}-bar" class="clip" data-start="0" data-duration="14"></div>
  </div>
  {_timeline_js(comp, [
      f'tl.fromTo("#{comp}-tag", {{opacity: 0, x: -50}}, {{opacity: 1, x: 0, duration: 0.3, ease: "power2.out"}}, 0.1);',
      f'tl.fromTo("#{comp}-title", {{opacity: 0, y: 50}}, {{opacity: 1, y: 0, duration: 0.35, ease: "power3.out"}}, 0.3);',
      f'tl.fromTo("#{comp}-cap", {{opacity: 0}}, {{opacity: 1, duration: 0.3}}, 0.5);',
      f'tl.fromTo("#{comp}-bar", {{scaleX: 0}}, {{scaleX: 1, duration: 13.8, ease: "none", transformOrigin: "left"}}, 0);',
      img_tween,
  ])}
</template>
"""


def scene_opinion(text: str) -> str:
    """观点场景：引号 + 观点文案（50-57s）"""
    return f"""<template>
  <style>{FONT_FACE}
    {BASE_CSS}
    #op-quote {{ position: absolute; left: 70px; top: 420px; font-size: 200px;
      color: #3b82f6; font-family: 'Playfair Display', serif; line-height: 1; }}
    #op-text {{ position: absolute; left: 90px; right: 90px; top: 720px;
      font-size: 66px; font-weight: 700; color: #f2f5f9; line-height: 1.45; }}
    #op-label {{ position: absolute; left: 90px; top: 160px; font-size: 36px;
      letter-spacing: 8px; color: #60a5fa; font-weight: 700; }}
  </style>
  <div id="root" data-composition-id="opinion" data-width="1080" data-height="1920">
    <div id="op-label" class="clip" data-start="0.1" data-duration="6.7">本周观点 · MY TAKE</div>
    <div id="op-quote" class="clip" data-start="0.2" data-duration="6.6">"</div>
    <div id="op-text" class="clip" data-start="0.3" data-duration="6.5">{text}</div>
  </div>
  {_timeline_js("opinion", [
      'tl.fromTo("#op-quote", {opacity: 0, scale: 0.6}, {opacity: 1, scale: 1, duration: 0.4, ease: "back.out(1.7)"}, 0.2);',
      'tl.fromTo("#op-text", {opacity: 0, y: 60}, {opacity: 1, y: 0, duration: 0.45, ease: "power3.out"}, 0.3);',
      'tl.fromTo("#op-label", {opacity: 0, x: -30}, {opacity: 1, x: 0, duration: 0.3}, 0.1);',
  ])}
</template>
"""


def scene_outro(text: str) -> str:
    """收尾场景：logo 尾板（57-60s）"""
    return f"""<template>
  <style>{FONT_FACE}
    {BASE_CSS}
    #ot-wrap {{ position: absolute; inset: 0; display: flex; flex-direction: column;
      justify-content: center; align-items: center; }}
    #ot-text {{ font-size: 56px; color: #f2f5f9; font-weight: 700; }}
    #ot-logo {{ font-size: 90px; font-weight: 900; color: #3b82f6; letter-spacing: 6px;
      margin-bottom: 50px; font-family: 'Montserrat', sans-serif; }}
  </style>
  <div id="root" data-composition-id="outro" data-width="1080" data-height="1920">
    <div id="ot-wrap">
      <div id="ot-logo" class="clip" data-start="0.1" data-duration="2.8">AI WEEKLY</div>
      <div id="ot-text" class="clip" data-start="0.3" data-duration="2.6">{text}</div>
    </div>
  </div>
  {_timeline_js("outro", [
      'tl.fromTo("#ot-logo", {opacity: 0, scale: 0.85}, {opacity: 1, scale: 1, duration: 0.4, ease: "power3.out"}, 0.1);',
      'tl.fromTo("#ot-text", {opacity: 0}, {opacity: 1, duration: 0.35}, 0.3);',
  ])}
</template>
"""


def hl_caption(text: str, keywords: list[str]) -> str:
    """字幕文本：关键词放大高亮"""
    out = text
    for kw in keywords:
        if kw and kw in out:
            out = out.replace(kw, f"<b>{kw}</b>", 1)
    return out


def run(out_dir: Path, force: bool = False) -> dict:
    """主入口：script.json + timing + assets → HyperFrames 项目 → MP4"""
    script = json.loads((out_dir / "script.json").read_text(encoding="utf-8"))
    timing = script.get("timing") or {}
    if not timing:
        raise RuntimeError("timing 为空：请先运行 tts 阶段")
    rdir = out_dir / "render"
    if rdir.exists() and force:
        shutil.rmtree(rdir)
    (rdir / "compositions").mkdir(parents=True, exist_ok=True)
    (rdir / "assets").mkdir(exist_ok=True)

    # 拷贝媒体素材
    shutil.copy(out_dir / "narration.mp3", rdir / "assets" / "narration.mp3")
    for item in script["items"]:
        img = (item.get("assets") or {}).get("image")
        if img:
            ext = Path(img).suffix or ".png"
            shutil.copy(img, rdir / "assets" / f"{item['id']}{ext}")

    # 场景顺序与时长（对齐旁白 timing）
    seq = [("hook", script["hook"]), ("overview", script["overview"])] + \
          [(f"news{i+1}", it) for i, it in enumerate(script["items"])] + \
          [("opinion", script["opinion"]), ("outro", script["outro"])]
    gap = 0.4
    hosts, cursor = [], 0.0
    for sid, seg in seq:
        dur = max(timing.get(seg["id"], 6.0) + gap, 2.0)
        hosts.append((sid, seg, round(cursor, 2), round(dur, 2)))
        cursor += dur
    total = round(cursor, 2)

    # 生成场景文件
    date_range = script["week"].replace("_", " ~ ").replace("2026-", "").replace("-", " / ")
    scenes = {
        "hook": scene_hook(script["hook"]["narration"]),
        "overview": scene_overview(script.get("vol", 1), date_range),
        "opinion": scene_opinion(script["opinion"]["narration"]),
        "outro": scene_outro(script["outro"]["narration"]),
    }
    for i, item in enumerate(script["items"]):
        img = (item.get("assets") or {}).get("image")
        img_rel = f"assets/{item['id']}{Path(img).suffix}" if img else None
        cap = hl_caption(item["narration"], item.get("keywords", [])[:2])
        scenes[f"news{i+1}"] = scene_news(i + 1, item, img_rel, cap)
    for name, html in scenes.items():
        (rdir / "compositions" / f"{name}.html").write_text(html, encoding="utf-8")

    # index.html：场景挂载 + 旁白音轨
    mounts = "\n".join(
        f"""      <div id="{sid}" data-composition-id="{sid}"
        data-composition-src="compositions/{sid}.html"
        data-start="{start}" data-duration="{dur}"
        data-track-kind="graphics"
        data-width="1080" data-height="1920"></div>"""
        for sid, seg, start, dur in hosts
    )
    index = f"""<html>
  <head>
    <script src="https://cdn.jsdelivr.net/npm/gsap@3/dist/gsap.min.js"></script>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{total}"
         data-width="1080" data-height="1920">
{mounts}
      <audio id="narration" class="clip" src="assets/narration.mp3"
             data-start="0" data-duration="{total}" data-volume="1"
             data-track-index="9"></audio>
    </div>
    <script>
      window.__timelines["main"] = gsap.timeline({{ paused: true }});
    </script>
  </body>
</html>
"""
    (rdir / "index.html").write_text(index, encoding="utf-8")
    log.info(f"HyperFrames 项目已生成 → {rdir}（总长 {total}s，{len(hosts)} 场景）")

    # lint + check 门禁
    for cmd in (["npx", "hyperframes", "lint"], ["npx", "hyperframes", "check"]):
        r = subprocess.run(cmd, cwd=rdir, capture_output=True, text=True)
        if r.returncode != 0:
            log.error(f"{cmd[-1]} 未通过:\n{r.stdout[-1500:]}\n{r.stderr[-500:]}")
            return {"ok": False, "stage": cmd[-1], "dir": str(rdir)}
        log.info(f"hyperframes {cmd[-1]} ✓")

    # 渲染 MP4（render 命令接收项目文件夹）
    # 注意：HyperFrames 自带 Chrome 在部分环境下启动挂起，指定 ego lite 浏览器
    import os
    env = {**os.environ,
           "PUPPETEER_EXECUTABLE_PATH": "/Applications/ego lite.app/Contents/MacOS/ego lite"}
    r = subprocess.run(["npx", "hyperframes", "render", ".",
                        "--output", "../AI-Weekly.mp4"],
                       cwd=rdir, capture_output=True, text=True, timeout=1200, env=env)
    final = out_dir / "AI-Weekly.mp4"
    if r.returncode == 0 and final.exists():
        log.info(f"成片 → {final}")
        return {"ok": True, "video": str(final), "seconds": total}
    log.error(f"渲染失败:\n{r.stdout[-1500:]}\n{r.stderr[-800:]}")
    return {"ok": False, "stage": "render", "dir": str(rdir)}


if __name__ == "__main__":
    import sys
    print(run(Path(sys.argv[1])))
