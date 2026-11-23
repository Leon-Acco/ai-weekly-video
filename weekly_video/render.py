# -*- coding: utf-8 -*-
"""render：scene_plan + 品牌 playbook → HyperFrames 项目 → zh/en 双成片。

架构：
- styles/ai-weekly.yaml（playbook）是视觉唯一事实源 → 编译为 CSS variables 注入所有 composition
- artifacts/scene_plan.json 决定镜头序列；script.{lang}.json 的 timing 决定段落时长（音频自适应）
- asset_manifest.json 提供每镜头素材（降级到 text_card 自动适配）
- 门禁：hyperframes lint → check → render，任一失败即中止（不可跳过）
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

# 渲染必须用 ego lite（HyperFrames 自带 Chrome 在部分环境启动挂起——已验证的坑）
EGO_BROWSER = "/Applications/ego lite.app/Contents/MacOS/ego lite"


def load_playbook() -> dict:
    """加载品牌 playbook（视觉/节奏/quality_rules 的唯一事实源）"""
    with open(PLAYBOOK_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


def css_vars(pb: dict) -> str:
    """playbook visual_language → CSS custom properties"""
    vl = pb["visual_language"]
    return "\n".join(f"    --{k.replace('_', '-')}: {v};" for k, v in {
        "bg": vl["bg"], "bg-alt": vl["bg_alt"], "surface": vl["surface"],
        "accent": vl["accent"], "accent-cyan": vl["accent_cyan"],
        "text-primary": vl["text_primary"], "text-secondary": vl["text_secondary"],
        "text-dim": vl["text_dim"], "line": vl["line"],
        "font-zh": pb["typography"]["zh"]["family"],
        "font-en": pb["typography"]["en"]["family"],
        "font-brand": pb["typography"]["brand"]["family"],
    }.items())


FONT_FACE = """
    @font-face { font-family: 'PingFangLocal'; src: local('PingFang SC'); }
    @font-face { font-family: 'PingFang SC'; src: local('PingFang SC'); }
    @font-face { font-family: 'Inter'; src: local('Inter'); }
"""


def base_css(pb: dict, extra: str = "") -> str:
    """所有 composition 共用的根样式（来自 playbook token）"""
    return f"""
    :root {{
{css_vars(pb)}
    }}
    #root {{ position: absolute; inset: 0; background: var(--bg);
            font-family: var(--font-zh); overflow: hidden; }}
{extra}
"""


def _timeline_js(comp_id: str, tweens: list[str]) -> str:
    """组装场景的 paused GSAP timeline 并注册"""
    body = "\n      ".join(t for t in tweens if t)
    return f"""
    <script>
      const tl = gsap.timeline({{ paused: true }});
      {body}
      window.__timelines["{comp_id}"] = tl;
    </script>
"""


def _entry_anim(sel: str, start: float, dur: float = 0.35) -> str:
    """playbook title_entrance 的标准实现：淡入 + 上移"""
    return (f'tl.fromTo("{sel}", {{opacity: 0, y: 50}}, '
            f'{{opacity: 1, y: 0, duration: {dur}, ease: "power3.out"}}, {start});')


def _media_element(comp: str, entry: dict, lang: str) -> tuple[str, str, str]:
    """素材 → (HTML, CSS, ken-burns tween)。无素材返回纯色面。"""
    path = entry.get("path") if entry else None
    if not path:
        return "", "", ""
    ext = Path(path).suffix
    src = f"assets/{entry['scene_id']}{ext}"
    if ext == ".mp4":
        html = (f'<video id="{comp}-media" class="clip" data-start="0" data-duration="15" '
                f'src="{src}" autoplay muted loop playsinline></video>')
        css = (f'#{comp}-media {{ position: absolute; inset: 0; width: 100%; height: 100%; '
               f'object-fit: cover; }}')
        return html, css, ""
    html = (f'<div id="{comp}-mwrap" class="clip" data-start="0" data-duration="15">'
            f'<img id="{comp}-media" src="{src}" alt=""></div>')
    css = (f'#{comp}-mwrap {{ position: absolute; inset: 60px; border-radius: 28px; '
           f'overflow: hidden; }} #{comp}-media {{ width: 100%; height: 100%; '
           f'object-fit: cover; }}')
    # playbook ken_burns: 1.12 → 1.0 慢推
    tween = (f'tl.fromTo("#{comp}-media", {{scale: 1.12}}, '
             f'{{scale: 1.0, duration: 14, ease: "none"}}, 0);')
    return html, css, tween


def _category_tag(story: dict | None, pb: dict) -> tuple[str, str]:
    """分类标签 → (中英文字, 颜色)"""
    if not story:
        return "", "var(--accent)"
    cat = story.get("category", "breakthrough")
    c = pb["categories"].get(cat, pb["categories"]["breakthrough"])
    return f'{c["zh"]} · {c["en"]}', c["color"]


INTRO_CSS = """
    #bi-logo { position: absolute; top: 700px; width: 100%; text-align: center;
      font-family: var(--font-brand); font-size: 110px; font-weight: 900;
      letter-spacing: 6px; color: var(--text-primary); }
    #bi-tag { position: absolute; top: 860px; width: 100%; text-align: center;
      font-size: 38px; letter-spacing: 10px; color: var(--accent);
      font-weight: 700; font-family: var(--font-en); }
    #bi-vol { position: absolute; top: 990px; width: 100%; text-align: center;
      font-size: 44px; color: var(--accent-cyan); letter-spacing: 8px; font-weight: 700; }
    #bi-date { position: absolute; top: 1090px; width: 100%; text-align: center;
      font-size: 40px; color: var(--text-dim); letter-spacing: 3px; }
    #bi-line { position: absolute; left: 220px; top: 960px; width: 0; height: 6px;
      background: var(--accent); }
"""


def comp_brand_intro(pb: dict, project: dict, comp_id: str, dur: float) -> str:
    """片头：AI WEEKLY + VOL + 日期 + tagline"""
    d0 = f"{project['week_start'][5:].replace('-', ' / ')} ~ {project['week_end'][5:].replace('-', ' / ')}"
    return f"""<template>
  <style>{FONT_FACE}{base_css(pb, INTRO_CSS)}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-width="1080" data-height="1920">
    <div id="bi-logo" class="clip" data-start="0.1" data-duration="{dur - 0.2}">AI WEEKLY</div>
    <div id="bi-tag" class="clip" data-start="0.4" data-duration="{dur - 0.5}">{pb['identity']['tagline']}</div>
    <div id="bi-line" class="clip" data-start="0.3" data-duration="{dur - 0.4}"></div>
    <div id="bi-vol" class="clip" data-start="0.6" data-duration="{dur - 0.7}">VOL. {project['vol']:02d}</div>
    <div id="bi-date" class="clip" data-start="0.8" data-duration="{dur - 0.9}">{d0}</div>
  </div>
  {_timeline_js(comp_id, [
      _entry_anim("#bi-logo", 0.1, 0.4),
      'tl.fromTo("#bi-line", {width: 0}, {width: 640, duration: 0.5, ease: "power3.inOut"}, 0.3);',
      _entry_anim("#bi-vol", 0.6, 0.35),
      'tl.fromTo("#bi-date", {opacity: 0}, {opacity: 1, duration: 0.4}, 0.8);',
  ])}
</template>
"""


OUTRO_CSS = """
    #bo-wrap { position: absolute; inset: 0; display: flex; flex-direction: column;
      justify-content: center; align-items: center; }
    #bo-logo { font-size: 90px; font-weight: 900; color: var(--accent);
      letter-spacing: 6px; margin-bottom: 50px; font-family: var(--font-brand); }
    #bo-text { font-size: 56px; color: var(--text-primary); font-weight: 700; }
"""


def comp_brand_outro(pb: dict, text: str, comp_id: str, dur: float) -> str:
    """片尾：logo + 收束语"""
    return f"""<template>
  <style>{FONT_FACE}{base_css(pb, OUTRO_CSS)}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-width="1080" data-height="1920">
    <div id="bo-wrap">
      <div id="bo-logo" class="clip" data-start="0.1" data-duration="{dur}">AI WEEKLY</div>
      <div id="bo-text" class="clip" data-start="0.3" data-duration="{dur - 0.3}">{text}</div>
    </div>
  </div>
  {_timeline_js(comp_id, [
      'tl.fromTo("#bo-logo", {opacity: 0, scale: 0.85}, {opacity: 1, scale: 1, duration: 0.4, ease: "power3.out"}, 0.1);',
      'tl.fromTo("#bo-text", {opacity: 0}, {opacity: 1, duration: 0.35}, 0.3);',
  ])}
</template>
"""


def comp_content(pb: dict, scene: dict, story: dict | None, asset: dict | None,
                 cue_text: str | None, lang: str, comp_id: str, dur: float) -> str:
    """内容场景：text_card / stat_card / product_shot / article_visual / broll / insight_card / comparison"""
    stype = scene["type"]
    tag_text, tag_color = _category_tag(story, pb)
    media_html, media_css, media_tween = _media_element(comp_id, asset, lang)
    # 画面文字按语言取（text_overlay_en 优先，缺省回落共享 text_overlay）
    overlay = scene.get(f"text_overlay_{lang}") or scene.get("text_overlay") or ""
    sfx = scene.get("sfx_hint") or "none"

    # 类型专属布局
    if stype == "stat_card":
        main_html = (f'<div id="{comp_id}-big" class="clip" data-start="0.2" data-duration="{dur}">'
                     f'{scene.get("text_overlay") or ""}</div>')
        main_css = (f'#{comp_id}-big {{ position: absolute; top: 760px; width: 100%; '
                    f'text-align: center; font-size: 150px; font-weight: 900; '
                    f'color: var(--accent-cyan); font-family: var(--font-en); }}')
        main_tween = ('tl.fromTo("#' + comp_id + '-big", {opacity: 0, scale: 1.3}, '
                      '{opacity: 1, scale: 1, duration: 0.4, ease: "power4.out"}, 0.2);')
    elif stype == "insight_card":
        main_html = (f'<div id="{comp_id}-quote" class="clip" data-start="0.1" data-duration="{dur}">"</div>'
                     f'<div id="{comp_id}-big" class="clip" data-start="0.3" data-duration="{dur}">{overlay}</div>')
        main_css = (f'#{comp_id}-quote {{ position: absolute; left: 70px; top: 560px; font-size: 180px; '
                    f'color: var(--accent); line-height: 1; }} '
                    f'#{comp_id}-big {{ position: absolute; left: 90px; right: 90px; top: 820px; '
                    f'font-size: 62px; font-weight: 700; color: var(--text-primary); line-height: 1.45; }}')
        main_tween = _entry_anim(f"#{comp_id}-big", 0.3, 0.45)
    else:
        # text_card / product_shot / article_visual / broll / comparison：标题叠加在媒体上
        title_y = "1160px" if media_html else "800px"
        main_html = (f'<div id="{comp_id}-title" class="clip" data-start="0.3" data-duration="{dur}">'
                     f'{overlay}</div>')
        main_css = (f'#{comp_id}-title {{ position: absolute; left: 60px; right: 60px; top: {title_y}; '
                    f'font-size: 58px; font-weight: 800; color: var(--text-primary); line-height: 1.3; '
                    f'{"text-shadow: 0 4px 24px rgba(10,14,20,0.9);" if media_html else ""}}}')
        main_tween = _entry_anim(f"#{comp_id}-title", 0.3)

    # 分类标签 + 底部进度条（品牌元素）
    tag_html = (f'<div id="{comp_id}-tag" class="clip" data-start="0.1" data-duration="{dur}">{tag_text}</div>'
                if tag_text else "")
    tag_css = (f'#{comp_id}-tag {{ position: absolute; left: 60px; top: 150px; padding: 14px 32px; '
               f'border-radius: 14px; color: {tag_color}; border: 3px solid {tag_color}; '
               f'font-size: 38px; font-weight: 700; letter-spacing: 4px; }}') if tag_text else ""
    tag_tween = (f'tl.fromTo("#{comp_id}-tag", {{opacity: 0, x: -50}}, {{opacity: 1, x: 0, duration: 0.3, ease: "power2.out"}}, 0.1);'
                 if tag_text else "")
    bar_html = (f'<div id="{comp_id}-bar" class="clip" data-start="0" data-duration="{dur}"></div>')
    bar_css = f'#{comp_id}-bar {{ position: absolute; left: 0; bottom: 0; height: 10px; background: {tag_color}; }}'
    bar_tween = (f'tl.fromTo("#{comp_id}-bar", {{scaleX: 0}}, {{scaleX: 1, duration: {dur}, ease: "none", '
                 f'transformOrigin: "left"}}, 0);')

    # 字幕 cue（最多两行，来自 script subtitles）
    cap_html = cap_css = ""
    if cue_text:
        cap_html = (f'<div id="{comp_id}-cap" class="clip" data-start="0.4" data-duration="{dur}" '
                    f'data-layout-allow-caption-zone>{cue_text}</div>')
        cap_css = (f'#{comp_id}-cap {{ position: absolute; left: 60px; right: 60px; top: 1560px; '
                   f'font-size: 34px; color: var(--text-secondary); line-height: 1.5; '
                   f'background: var(--bg); padding: 8px 16px; border-radius: 12px; }}')
    else:
        cap_html = ""

    return f"""<template>
  <style>{FONT_FACE}{base_css(pb, media_css + main_css + tag_css + bar_css + cap_css)}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-width="1080" data-height="1920">
    {media_html}
    {tag_html}
    {main_html}
    {bar_html}
    {cap_html}
  </div>
  {_timeline_js(comp_id, [
      tag_tween,
      main_tween,
      bar_tween,
      media_tween,
      'tl.fromTo("#' + comp_id + '-cap", {opacity: 0}, {opacity: 1, duration: 0.3}, 0.4);' if cue_text else "",
  ])}
</template>
"""


def _highlight_cue(cue: dict) -> str:
    """字幕 cue → HTML（highlight 词用 accent-cyan 强调）"""
    text = cue.get("text", "")
    for kw in (cue.get("highlight") or [])[:2]:
        if kw and kw in text:
            text = text.replace(kw, f'<b>{kw}</b>', 1)
    return text


def _render_project(rdir: Path, out_mp4: Path) -> dict:
    """lint → check → render（门禁，任一失败即中止）"""
    for cmd in (["npx", "hyperframes", "lint"], ["npx", "hyperframes", "check"]):
        r = subprocess.run(cmd, cwd=rdir, capture_output=True, text=True)
        if r.returncode != 0:
            log.error(f"{cmd[-1]} 未通过:\n{r.stdout[-1500:]}\n{r.stderr[-500:]}")
            return {"ok": False, "stage": cmd[-1], "dir": str(rdir)}
        log.info(f"hyperframes {cmd[-1]} ✓")
    env = {**os.environ, "PUPPETEER_EXECUTABLE_PATH": EGO_BROWSER}
    r = subprocess.run(["npx", "hyperframes", "render", ".", "--output", str(out_mp4)],
                       cwd=rdir, capture_output=True, text=True, timeout=1200, env=env)
    if r.returncode == 0 and out_mp4.exists():
        return {"ok": True, "video": str(out_mp4)}
    log.error(f"渲染失败:\n{r.stdout[-1500:]}\n{r.stderr[-800:]}")
    return {"ok": False, "stage": "render", "dir": str(rdir)}


def _build_one_language(lang: str, ep_dir: Path, pb: dict, plan: dict,
                        script: dict, manifest: dict, project: dict) -> dict:
    """单语言：组装 HyperFrames 项目 → 渲染"""
    asset_by_scene = {e["scene_id"]: e for e in manifest["entries"]}
    stories = {}   # s1/s2/s3 → selected story（标签色需要）
    sel_path = ep_dir / "artifacts" / "selected_news.json"
    if sel_path.exists():
        stories = {s["id"]: s for s in json.loads(sel_path.read_text(encoding="utf-8"))["stories"]}

    timing = script.get("timing") or {}
    if not timing:
        raise RuntimeError("script timing 为空：请先运行 tts 阶段")
    gap = float(pb["audio"].get("gap_seconds", 0.4))

    # 段落时长（timing + gap，末段不加）
    seg_ids = [s["id"] for s in script["segments"]]
    seg_dur = {}
    for i, sid in enumerate(seg_ids):
        base = timing.get(sid, 6.0)
        seg_dur[sid] = round(base + (gap if i < len(seg_ids) - 1 else 0.0), 2)

    # 段内镜头时长按 scene.seconds 等比缩放以填满段落（音频自适应）
    scenes_by_seg: dict[str, list[dict]] = {}
    for sc in plan["scenes"]:
        scenes_by_seg.setdefault(sc["seg"], []).append(sc)
    for sid, scs in scenes_by_seg.items():
        total_hint = sum(sc["seconds"] for sc in scs) or 1.0
        acc = 0.0
        for sc in scs:
            sc["_dur"] = round(sc["seconds"] / total_hint * seg_dur.get(sid, 6.0), 2)
            acc += sc["_dur"]
        scs[-1]["_dur"] = round(scs[-1]["_dur"] + (seg_dur.get(sid, 6.0) - acc), 2)  # 舍入补偿

    # 项目目录
    rdir = ep_dir / "renders" / f"hf-{lang}"
    if rdir.exists():
        shutil.rmtree(rdir)
    (rdir / "compositions").mkdir(parents=True)
    (rdir / "assets").mkdir()

    shutil.copy(ep_dir / "assets" / "audio" / f"narration.{lang}.mp3",
                rdir / "assets" / "narration.mp3")
    for e in manifest["entries"]:
        if e.get("path"):
            src = ep_dir / e["path"]
            if src.exists():
                shutil.copy(src, rdir / "assets" / f"{e['scene_id']}{src.suffix}")

    # 场景 composition + 时间轴挂载
    cues_by_seg: dict[str, list[dict]] = {}
    for seg in script["segments"]:
        cues_by_seg[seg["id"]] = seg.get("subtitles") or []

    hosts, cursor = [], 0.0
    for seg_id in seg_ids:
        scs = scenes_by_seg.get(seg_id, [])
        cues = cues_by_seg.get(seg_id, [])
        for j, sc in enumerate(scs):
            comp_id = sc["id"]
            dur = max(sc["_dur"], 1.0)
            cue = cues[j % len(cues)] if cues else None
            cue_text = _highlight_cue(cue) if cue else None
            story = stories.get(sc["seg"]) if sc["seg"].startswith("s") else None
            if sc["type"] == "brand_intro":
                html = comp_brand_intro(pb, project, comp_id, dur)
            elif sc["type"] == "brand_outro":
                outro_seg = next(s for s in script["segments"] if s["id"] == "outro")
                html = comp_brand_outro(pb, outro_seg.get("on_screen") or outro_seg["narration"],
                                        comp_id, dur)
            else:
                html = comp_content(pb, sc, story, asset_by_scene.get(comp_id),
                                    cue_text, lang, comp_id, dur)
            (rdir / "compositions" / f"{comp_id}.html").write_text(html, encoding="utf-8")
            hosts.append((comp_id, round(cursor, 2), dur))
            cursor += dur
        # 段落内无镜头（scene_plan 覆盖不全）→ 用黑场 text_card 兜底
        if not scs:
            log.warning(f"段落 {seg_id} 在 scene_plan 中无镜头，跳过挂载")
    total = round(cursor, 2)

    mounts = "\n".join(
        f"""      <div id="{cid}" data-composition-id="{cid}"
        data-composition-src="compositions/{cid}.html"
        data-start="{start}" data-duration="{dur}"
        data-track-kind="graphics"
        data-width="1080" data-height="1920"></div>"""
        for cid, start, dur in hosts)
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
    log.info(f"[{lang}] HyperFrames 项目 → {rdir}（总长 {total}s，{len(hosts)} 镜头）")

    out_mp4 = ep_dir / "renders" / f"AI-Weekly.{lang}.mp4"
    result = _render_project(rdir, out_mp4)
    result["seconds"] = total
    return result


def run_render(ep_dir: Path, force: bool = False) -> dict:
    """主入口：scene_plan + 双语 script + asset_manifest → zh/en 双成片"""
    pb = load_playbook()
    from weekly_video import schemas
    plan = schemas.read_artifact(ep_dir, "scene_plan.json")
    manifest = schemas.read_artifact(ep_dir, "asset_manifest.json")
    project = json.loads((ep_dir / "project.json").read_text(encoding="utf-8"))

    results = {}
    for lang in ("zh", "en"):
        script = schemas.read_artifact(ep_dir, f"script.{lang}.json")
        log.info(f"=== 渲染 [{lang}] ===")
        results[lang] = _build_one_language(lang, ep_dir, pb, plan, script, manifest, project)
        if not results[lang]["ok"]:
            return {"ok": False, "lang": lang, **results[lang]}
        log.info(f"[{lang}] 成片 → {results[lang]['video']}（{results[lang]['seconds']}s）")
    return {"ok": True, "languages": results}


if __name__ == "__main__":
    import sys
    print(run_render(Path(sys.argv[1])))
