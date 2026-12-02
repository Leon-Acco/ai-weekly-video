# -*- coding: utf-8 -*-
"""知识视频工具：语音时间戳对齐、声明式 HTML 编译与本地封面输出。

仅转换和持久化 agent 提供的脚本、场景及动作，不选择内容、不推进阶段。
"""
from __future__ import annotations

import difflib
import html
import json
import math
import re
import shutil
from pathlib import Path


def _read(path: Path) -> dict:
    """读取 UTF-8 JSON 产物。"""
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path: Path, payload: dict) -> None:
    """持久化可审计的工具结果。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _normal(text: str) -> str:
    """统一简繁与大小写，剔除标点以便机械对齐。"""
    from opencc import OpenCC
    return re.sub(r"[^一-鿿a-z0-9]", "", OpenCC("t2s").convert(text).lower())


def align(ep_dir: Path) -> dict:
    """按词级 ASR 时间戳将批准字幕映射到本版逐段音频。"""
    import numpy as np
    import soundfile as sf
    from faster_whisper import WhisperModel
    script = _read(ep_dir / "artifacts/script.zh.json")
    model = WhisperModel("small", device="cpu", compute_type="int8")
    gap = 0.4
    start = 0.0
    result = []
    for seg in script["segments"]:
        wav = ep_dir / "assets/audio/zh" / f"{seg['id']}.wav"
        info = sf.info(wav)
        duration = info.frames / info.samplerate
        transcript, _ = model.transcribe(str(wav), language="zh", word_timestamps=True,
                                         initial_prompt="RAG，Embedding，AI，知识库，报销。")
        letters, times, spoken = [], [], []
        for part in transcript:
            spoken.append(part.text)
            for word in part.words or []:
                normalized = _normal(word.word)
                for index, char in enumerate(normalized):
                    letters.append(char)
                    times.append(word.start + (word.end - word.start) * index / len(normalized))
        target = _normal(seg["narration"])
        recognized = "".join(letters)
        matcher = difflib.SequenceMatcher(None, target, recognized, autojunk=False)
        mapping = {0: 0.0, len(target): duration}
        for block in matcher.get_matching_blocks():
            for offset in range(block.size):
                mapping[block.a + offset] = times[block.b + offset]
        keys = sorted(mapping)
        values = np.maximum.accumulate([mapping[key] for key in keys])
        boundaries = [0]
        for cue in seg["subtitles"]:
            boundaries.append(boundaries[-1] + len(_normal(cue["text"])))
        assert boundaries[-1] == len(target), "字幕与正文必须逐字一致"
        stamps = np.interp(boundaries, keys, values).tolist()
        stamps[-1] = duration
        cues = []
        for index, cue in enumerate(seg["subtitles"]):
            local_start = max(0, stamps[index])
            local_end = max(local_start + 0.04, stamps[index + 1])
            cues.append({**cue, "local_start": round(local_start, 6),
                         "start": round(start + local_start, 6),
                         "duration": round(min(duration, local_end) - local_start, 6)})
        result.append({"id": seg["id"], "start": round(start, 6),
                       "duration": round(duration, 6), "cues": cues,
                       "asr": "".join(spoken), "match_ratio": round(matcher.ratio(), 4)})
        print(f"{seg['id']}: {duration:.3f}s, ASR 相似度 {matcher.ratio():.3f}", flush=True)
        start += duration + gap
    total = start - gap
    payload = {"revision": script["revision"], "method": "Whisper词时间戳+字符匹配；缺字区间插值",
               "gap_seconds": gap, "audio_seconds": round(total, 6),
               "duration": math.ceil(total * 30) / 30, "segments": result}
    _write(ep_dir / "artifacts/narration_alignment.json", payload)
    return {"alignment": str(ep_dir / "artifacts/narration_alignment.json"),
            "duration": payload["duration"], "ratios": {s["id"]: s["match_ratio"] for s in result}}


def _action_time(action: dict, seg: dict) -> float:
    """把明确指定的字幕锚点和偏移换成场景本地时间。"""
    return max(0.0, seg["cues"][action.get("cue", 0)]["local_start"] + action.get("offset", 0.0))


def build(ep_dir: Path) -> dict:
    """将声明式场景和实测字幕编译成可编辑的 HyperFrames 工程。"""
    design = _read(ep_dir / "artifacts/visual_design.json")
    alignment = _read(ep_dir / "artifacts/narration_alignment.json")
    plan = _read(ep_dir / "artifacts/scene_plan.json")
    project = ep_dir / "renders/hf-knowledge-v2"
    comps = project / "compositions"
    assets = project / "assets"
    comps.mkdir(parents=True, exist_ok=True)
    (assets / "fonts").mkdir(parents=True, exist_ok=True)
    shutil.copy2(ep_dir / "assets/logo/avatar-chibi-photo.png", assets / "personal-mark.png")
    shutil.copy2(ep_dir / "assets/audio/narration.zh.mp3", assets / "narration.mp3")
    font_target = assets / "fonts/chinese.ttc"
    if font_target.exists():
        font_target.chmod(0o644)
    # 系统字体含 macOS 保护标志，只复制内容，不复制系统文件属性。
    shutil.copyfile(design["font_path"], font_target)
    shutil.copy2(design["gsap_path"], assets / "gsap.min.js")
    theme = (ep_dir / "artifacts/knowledge-theme.css").read_text(encoding="utf-8")
    total = alignment["duration"]
    hosts, clicks = [], []
    for index, (scene, seg) in enumerate(zip(plan["scenes"], alignment["segments"], strict=True)):
        assert scene["seg"] == seg["id"]
        cid = scene["id"]
        spec = design["scenes"][index]
        assert spec["id"] == cid
        duration = seg["duration"] + (alignment["gap_seconds"] if index < len(plan["scenes"]) - 1 else total - alignment["audio_seconds"])
        body = spec["html"].replace("@@", cid + "-")
        for held in spec.get("holds", []):
            body = body.replace(f'id="{cid}-{held}"', f'id="{cid}-{held}" data-hold')
        for key, text in spec.get("typed", {}).items():
            glyphs = "".join(f'<span class="glyph">{html.escape(char)}</span>' for char in text)
            body = body.replace("{{" + key + "}}", glyphs)
        tweens = []
        hidden_selectors = []
        for action in spec["actions"]:
            if action["kind"] in ("reveal", "type"):
                target = f"#{cid}-{action['target']}" + (" .glyph" if action["kind"] == "type" else "")
                hidden_selectors.append(target)
        initial_css = ",".join(hidden_selectors) + "{opacity:0}" if hidden_selectors else ""
        for action in spec["actions"]:
            moment = _action_time(action, seg)
            selector = f"#{cid}-{action['target']}"
            kind = action["kind"]
            if kind == "reveal":
                tweens.append(f'tl.fromTo({json.dumps(selector)}, {{opacity:0,y:24}}, {{opacity:1,y:0,duration:.4,ease:"power3.out",immediateRender:false}}, {moment});')
            elif kind == "hide":
                tweens.append(f'tl.fromTo({json.dumps(selector)}, {{opacity:1}}, {{opacity:0,duration:.25,immediateRender:false}}, {moment});')
            elif kind == "move":
                tweens.append(f'tl.fromTo({json.dumps(selector)}, {json.dumps(action["from"])}, {{{",".join(f"{k}:{v}" for k,v in action["to"].items())},duration:.65,ease:"power3.inOut",immediateRender:false}}, {moment});')
            elif kind == "click":
                tweens.append(f'tl.fromTo({json.dumps(selector)}, {{scale:1}}, {{scale:.96,duration:.12,yoyo:true,repeat:1,ease:"power2.out"}}, {moment});')
                clicks.append(round(seg["start"] + moment, 6))
            elif kind == "type":
                tweens.append(f'tl.fromTo({json.dumps(selector+" .glyph")}, {{opacity:0}}, {{opacity:1,duration:.01,stagger:.065,immediateRender:false}}, {moment});')
            else:
                raise ValueError(f"未知动作类型 {kind}")
        pointer = '<svg class="pointer" id="'+cid+'-cursor" viewBox="0 0 32 40" aria-hidden="true" data-layout-ignore><path d="M3 2L27 23L17 25L12 37Z" fill="#1d1d1f" stroke="white" stroke-width="2"/></svg>'
        title = html.escape(spec["title"]).replace("\n", "<br>")
        markup = f'''<template><style>{theme}{initial_css}</style>
<div id="root" data-composition-id="{cid}" data-width="1080" data-height="1920">
<section id="{cid}-clip" class="clip" data-start="0" data-duration="{duration}"><div class="scene-content">
<p class="eyebrow">{html.escape(spec['eyebrow'])}</p><h1>{title}</h1>
<div class="workspace">{body}{pointer}</div></div></section></div>
<script>const tl=gsap.timeline({{paused:true}});{' '.join(tweens)}window.__timelines["{cid}"]=tl;</script></template>'''
        (comps / f"{cid}.html").write_text(markup, encoding="utf-8")
        hosts.append(f'<div id="{cid}" class="clip" data-composition-id="{cid}" data-composition-src="compositions/{cid}.html" data-start="{seg["start"]}" data-duration="{duration}" data-track-index="1" data-track-kind="graphics" data-width="1080" data-height="1920"></div>')
        scene["seconds"] = duration
    captions = []
    for seg in alignment["segments"]:
        for index, cue in enumerate(seg["cues"]):
            text = html.escape(cue["text"])
            for term in cue.get("highlight", []):
                text = text.replace(html.escape(term), f'<strong>{html.escape(term)}</strong>')
            text = text.replace("\n", "<br>")
            captions.append(f'<div id="caption-{seg["id"]}-{index}" class="clip caption" data-start="{cue["start"]}" data-duration="{cue["duration"]}" data-layout-allow-caption-zone><p>{text}</p></div>')
    (comps / "captions.html").write_text(f'<template><style>{theme}</style><div id="root" data-composition-id="captions" data-width="1080" data-height="1920">{"".join(captions)}</div><script>window.__timelines["captions"]=gsap.timeline({{paused:true}});</script></template>', encoding="utf-8")
    identity = f'''<template><style>{theme}</style><div id="root" data-composition-id="identity" data-width="1080" data-height="1920"><header class="masthead"><span>AI 知识日更</span><span>RAG 与知识库</span></header><aside class="brand-mark"><img src="assets/personal-mark.png" alt="AI 生成的个人卡通标识"><span>AI 生成</span></aside><p class="teaching-note">教学示例 · 非真实企业制度</p><p class="footer-note">acho · 每天一个问题，把 AI 讲明白</p></div><script>window.__timelines["identity"]=gsap.timeline({{paused:true}});</script></template>'''
    (comps / "identity.html").write_text(identity, encoding="utf-8")
    for cid, track in (("captions", "captions"), ("identity", "graphics")):
        hosts.append(f'<div id="{cid}" class="clip" data-composition-id="{cid}" data-composition-src="compositions/{cid}.html" data-start="0" data-duration="{total}" data-track-index="{3 if cid=="captions" else 4}" data-track-kind="{track}" data-width="1080" data-height="1920" style="z-index:{30 if cid=="captions" else 40}"></div>')
    audio = f'<audio id="voice" class="clip" src="assets/narration.mp3" data-start="0" data-duration="{alignment["audio_seconds"]}" data-volume="1"></audio>'
    if (assets / "bed.mp3").exists():
        audio += f'<audio id="bed" class="clip" src="assets/bed.mp3" data-start="0" data-duration="{total}" data-volume="0.28" data-fade-in="1" data-fade-out="2"></audio>'
    if (assets / "click.wav").exists():
        audio += "".join(f'<audio id="click-{i}" class="clip" src="assets/click.wav" data-start="{t}" data-duration="0.12" data-volume="0.18"></audio>' for i,t in enumerate(clicks))
    root = f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>RAG 与知识库 · acho</title><script src="assets/gsap.min.js"></script><style>html,body{{margin:0;background:#f5f5f7}}#root{{position:relative;width:1080px;height:1920px;overflow:hidden}}</style></head><body><div id="root" data-composition-id="main" data-width="1080" data-height="1920" data-start="0" data-duration="{total}" data-fps="30">{"".join(hosts)}{audio}</div><script>window.__timelines["main"]=gsap.timeline({{paused:true}});</script></body></html>'''
    (project / "index.html").write_text(root, encoding="utf-8")
    plan["target_seconds"] = total
    plan["timing_status"] = "已按 WAV 实测及段间 0.4 秒回填；末帧对齐 30fps"
    _write(ep_dir / "artifacts/scene_plan.json", plan)
    _write(ep_dir / "artifacts/interaction_events.json", {"click_seconds": clicks})
    return {"project": str(project), "duration": total, "scenes": len(plan["scenes"]), "captions": len(captions)}


def cover(ep_dir: Path) -> dict:
    """使用用户本机字体生成含最终实测时长的栏目封面。"""
    from PIL import Image, ImageDraw, ImageFont
    alignment = _read(ep_dir / "artifacts/narration_alignment.json")
    output = ep_dir / "renders/RAG-知识库.creator-v2.cover.png"
    image = Image.new("RGB", (1080, 1920), "#f5f5f7")
    draw = ImageDraw.Draw(image)
    font_path = "/System/Library/Fonts/Hiragino Sans GB.ttc"
    font = lambda size: ImageFont.truetype(font_path, size)
    draw.text((96, 144), "AI 知识日更", font=font(42), fill="#54545b")
    draw.text((90, 590), "RAG 与", font=font(160), fill="#0071e3")
    draw.text((90, 810), "知识库", font=font(160), fill="#1d1d1f")
    seconds = math.ceil(alignment["duration"])
    duration = f"{seconds//60:02d}:{seconds%60:02d}"
    draw.text((96, 1120), f"2026-11-30    /    {duration}", font=font(42), fill="#54545b")
    draw.text((96, 1350), "先查资料，再带着依据回答", font=font(42), fill="#1d1d1f")
    avatar = Image.open(ep_dir / "assets/logo/avatar-chibi-photo.png").convert("RGB").resize((160,160))
    image.paste(avatar, (824, 1640))
    draw.text((842, 1800), "AI 生成", font=font(24), fill="#54545b")
    draw.text((96, 1740), "acho", font=font(42), fill="#1d1d1f")
    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(output)
    return {"cover": str(output), "duration_label": duration}
