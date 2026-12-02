# -*- coding: utf-8 -*-
"""知识栏目动态技术板书工具：初始化、声明式图解编译与统一封面。

内容、节点、连线及动作均来自 agent 的显式 board_plan，工具不编排阶段。
"""
from __future__ import annotations

import html
import json
import math
import shutil
import subprocess
import sys
import zlib
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from pathlib import Path

import yaml
from jsonschema import validate

ROOT = Path(__file__).resolve().parent.parent

# 原创教学图示，不复制参考片的插图或水印。
ICONS = {
    "person": '<path d="M42 218v-30c0-40 34-60 78-60s78 20 78 60v30" fill="#c9dcff"/><path d="M73 78c0-61 94-61 94 0v26c0 54-94 54-94 0Z" fill="#f3cba7"/><path d="M70 85V62c0-58 102-59 102 0v24l-21-33c-21 19-48 22-81 20" fill="#344256"/><path d="M101 146l19 23 19-23M120 170v46" fill="none"/>',
    "book": '<path d="M120 54C85 32 44 32 15 47v145c34-15 72-15 105 6 33-21 71-21 105-6V47c-29-15-70-15-105 7Z" fill="#fff6df"/><path d="M120 54v144M32 79c24-7 48-4 69 5M32 106c24-7 48-4 69 5M32 133c24-7 48-4 69 5M140 84c21-9 45-12 69-5M140 111c21-9 45-12 69-5M140 138c21-9 45-12 69-5" fill="none"/><path d="M15 192v13c42-16 73-11 105 7 32-18 63-23 105-7v-13" fill="#d7a670"/>',
    "document": '<path d="M47 15h104l42 44v166H47Z" fill="#e1f0e8"/><path d="M151 15v44h42M68 87h103M68 115h103M68 143h80M68 171h92" fill="none"/><circle cx="160" cy="197" r="12" fill="#167b6f" stroke="none"/>',
    "model": '<path d="M118 187C76 207 29 182 35 141 10 119 20 75 52 68 49 30 93 13 120 40 148 11 190 31 188 66 226 70 238 113 214 138 234 175 198 203 166 186 155 212 127 210 118 187Z" fill="#f2c6ad"/><path d="M120 40v147M54 68c29-14 49 4 45 26M35 141c13-23 38-23 58-8M60 166c5-25 29-31 46-22M188 66c-23-11-46 2-43 26M214 138c-17-20-40-22-59-5M181 167c-4-23-24-31-42-20M72 104c-4 23 16 30 30 29M166 102c10 15 1 28-15 29" fill="none"/>',
    "database": '<path d="M35 55v127c0 45 170 45 170 0V55" fill="#def0ec"/><ellipse cx="120" cy="55" rx="85" ry="31" fill="#b8ded3"/><path d="M35 98c0 43 170 43 170 0M35 140c0 43 170 43 170 0M35 182c0 43 170 43 170 0" fill="none"/>',
    "embedding": '<rect x="24" y="24" width="192" height="192" rx="24" fill="#e2edff"/><path d="M65 65l55 25 55-35M65 65l55 95 55-35M65 120l55-30 55 35M65 120l55 40 55 25M65 175l55-85M65 175l55-15 55-105" fill="none" stroke="#8aaad7"/><g fill="#1263df" stroke="none"><circle cx="65" cy="65" r="13"/><circle cx="65" cy="120" r="13"/><circle cx="65" cy="175" r="13"/><circle cx="120" cy="90" r="13"/><circle cx="120" cy="160" r="13"/><circle cx="175" cy="55" r="13"/><circle cx="175" cy="125" r="13"/><circle cx="175" cy="185" r="13"/></g>',
    "shield": '<path d="M120 20l82 33v64c0 59-35 91-82 111-47-20-82-52-82-111V53Z" fill="#e0eee9"/><path d="M77 121l29 29 61-64" fill="none" stroke="#167b6f" stroke-width="12"/>',
    "search": '<circle cx="102" cy="102" r="66" fill="#e2edff"/><path d="M152 152l65 65" stroke="#1263df" stroke-width="26"/><path d="M64 104h76M102 66v76" stroke="#1263df" stroke-width="9"/>',
}


def _load(path: Path) -> dict:
    """读取显式 JSON 输入。"""
    return json.loads(path.read_text(encoding="utf-8"))


def _dump(path: Path, payload: dict) -> None:
    """写入工具产物，不改变审批状态。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _today_in_timezone(zone: str, moment: datetime | None = None) -> str:
    """按明确时区取当天日期，避免系统时区或UTC跨日导致封面日期错误。"""
    instant = moment or datetime.now(timezone.utc)
    if instant.tzinfo is None:
        raise ValueError("封面日期必须使用带时区的时间")
    return instant.astimezone(ZoneInfo(zone)).date().isoformat()


def _cover_background(profile: dict):
    """生成预先设计的浅色知识主题背景，不调用图像模型，不包含实测数据。"""
    from PIL import Image, ImageDraw
    image = Image.new("RGB", (1920,1080), profile["cover"].get("background_color", "#edf3fc"))
    draw = ImageDraw.Draw(image)
    for x in range(0,1920,64):
        draw.line((x,0,x,1080), fill="#dfe9f6", width=1)
    for y in range(0,1080,64):
        draw.line((0,y,1920,y), fill="#dfe9f6", width=1)
    layer = Image.new("RGBA", image.size, (0,0,0,0))
    document = Image.new("RGBA", (300,410), (0,0,0,0))
    pen = ImageDraw.Draw(document)
    pen.polygon([(30,20),(210,20),(270,80),(270,380),(30,380)], fill="#f9fcff", outline="#a5bddb", width=4)
    pen.line([(210,20),(210,80),(270,80)], fill="#a5bddb", width=4)
    for y in (120,165,210,255,300):
        pen.line((65,y,230 if y!=300 else 180,y), fill="#b6cae1", width=5)
    document.putalpha(document.getchannel("A").point(lambda value: round(value*.78)))
    layer.alpha_composite(document.rotate(11,expand=True,resample=Image.Resampling.BICUBIC),(38,86))
    book = Image.new("RGBA", (450,340), (0,0,0,0))
    pen = ImageDraw.Draw(book)
    pen.polygon([(20,40),(215,70),(215,300),(20,270)], fill="#fff4dc", outline="#a9bcd3", width=4)
    pen.polygon([(215,70),(425,40),(425,270),(215,300)], fill="#fbfdff", outline="#a9bcd3", width=4)
    for y in (105,155,205):
        pen.line([(58,y),(178,y+18)], fill="#b4c3d5", width=5)
        pen.line([(255,y+18),(388,y)], fill="#b4c3d5", width=5)
    book.putalpha(book.getchannel("A").point(lambda value: round(value*.85)))
    layer.alpha_composite(book.rotate(-7,expand=True,resample=Image.Resampling.BICUBIC),(4,620))
    pen = ImageDraw.Draw(layer)
    x,y,w = 1480,135,330
    pen.rectangle((x,y+42,x+w,y+282), fill=(215,235,230,235))
    pen.ellipse((x,y+240,x+w,y+324), fill=(215,235,230,235), outline=(143,177,180,230), width=4)
    for offset in (90,166):
        pen.arc((x,y+offset,x+w,y+offset+84),0,180,fill=(143,177,180,230),width=4)
    pen.line((x,y+42,x,y+282),fill=(143,177,180,230),width=4)
    pen.line((x+w,y+42,x+w,y+282),fill=(143,177,180,230),width=4)
    pen.ellipse((x,y,x+w,y+84),fill=(203,226,220,245),outline=(143,177,180,230),width=4)
    nodes=[(1370,690),(1500,630),(1640,710),(1395,820),(1530,840),(1665,805)]
    for left,right in ((0,1),(1,2),(0,3),(1,4),(2,4),(2,5),(3,4),(4,5)):
        pen.line((nodes[left],nodes[right]), fill=(163,190,224,200), width=4)
    for cx,cy in nodes:
        pen.ellipse((cx-12,cy-12,cx+12,cy+12),fill=(139,174,220,225))
    pen.line([(400,860),(620,860),(620,930),(1280,930),(1280,785),(1365,785)],fill=(157,187,224,180),width=4)
    pen.polygon([(1365,785),(1348,775),(1348,795)],fill=(157,187,224,180))
    return Image.alpha_composite(image.convert("RGBA"),layer).convert("RGB")


def init_episode(ep_dir: Path, source: str, title: str, issue_date: str | None = None) -> dict:
    """创建知识栏目项目骨架，拒绝覆盖已有项目。"""
    if not source or not title:
        raise ValueError("knowledge init 必须提供 --source 和 --title")
    source_path = Path(source).expanduser().resolve()
    if not source_path.is_file():
        raise FileNotFoundError(source_path)
    if (ep_dir / "project.json").exists():
        raise FileExistsError("项目已存在，不覆盖；请直接查询 checkpoint status")
    for folder in ("artifacts", "assets/audio", "assets/logo", "renders", "history", "publish"):
        (ep_dir / folder).mkdir(parents=True, exist_ok=True)
    project = {"project_id": ep_dir.name, "series": "ai-knowledge", "pipeline": "knowledge-daily",
               "style": "ai-knowledge", "date": issue_date or _today_in_timezone("Asia/Shanghai"),
               "title": title, "source_doc": str(source_path),
               "visual_language": "technical-board-light", "approval_mode": "final-review",
               "format": {"width": 1920, "height": 1080, "fps": 30}}
    _dump(ep_dir / "project.json", project)
    _dump(ep_dir / "decision_log.json", [])
    return {"project": str(ep_dir), "pipeline": "knowledge-daily"}


def _text(value: str) -> str:
    """转义文字并仅保留明确的排版换行。"""
    return html.escape(value).replace("\n", "<br>")


def _when(spec: dict, seg: dict, key: str = "show") -> float:
    """将声明的字幕锚点转换为场景本地秒数。"""
    index = spec.get(key, spec.get("cue", 0))
    offset = spec.get("hide_delay", 0) if key == "hide" else spec.get("delay", 0)
    return max(0.0, seg["cues"][index]["local_start"] + offset)


def _icon(kind: str) -> str:
    """返回统一的原创 SVG 教学对象。"""
    if kind == "fragments":
        pieces = []
        for row in range(3):
            for col in range(3):
                x, y = 18 + col * 76, 12 + row * 76
                pieces.append(f'<g transform="translate({x} {y})"><path d="M0 0h46l15 15v48H0Z" fill="#e1f0e8"/><path d="M9 25h41M9 37h35M9 49h28" fill="none"/></g>')
        content = "".join(pieces)
    else:
        content = ICONS[kind]
    return f'<svg viewBox="0 0 240 240" role="img" aria-label="教学图示" stroke="#526176" stroke-width="4" stroke-linejoin="round" stroke-linecap="round">{content}</svg>'


def _node(node: dict, prefix: str, color: str) -> str:
    """把一个显式板书节点编译成可编辑元素。"""
    kind = node["kind"]
    visible = node.get("show", 0) == 0 and node.get("delay", 0) == 0
    extra = 120 if kind in ICONS or kind == "fragments" else 0
    style = f'left:{node["x"]}px;top:{node["y"]}px;width:{node["w"]}px;height:{node["h"]+extra}px;opacity:{1 if visible else 0};--role:{color}'
    label = _text(node["label"])
    body = _text(node.get("body", ""))
    if kind in ("quote", "answer"):
        content = f'<div class="paper-text" style="height:{node["h"]}px"><p class="paper-title">{label}</p><p class="paper-copy">{body}</p></div>'
    elif kind in ("label", "question"):
        content = f'<div class="board-words" style="font-size:{node.get("font_size",42)}px"><p>{body or label}</p></div>'
    else:
        content = f'<div class="node-visual" style="height:{node["h"]}px">{_icon(kind)}</div><p class="node-label">{label}</p>'
    held = " data-hold" if node.get("hold") else ""
    return f'<section id="{prefix}{node["id"]}" class="board-node" style="{style}"{held}>{content}<i id="{prefix}{node["id"]}-focus" class="focus" data-layout-ignore></i></section>'


def _anchor(node: dict, side: str) -> tuple[float, float]:
    """计算连接点，连线不穿过节点图示。"""
    x, y, w, h = (node[key] for key in ("x", "y", "w", "h"))
    return {"right": (x + w + 14, y + h / 2), "left": (x - 14, y + h / 2),
            "top": (x + w / 2, y - 14),
            "bottom": (x + w / 2, y + h + (120 if node["kind"] in ICONS or node["kind"] == "fragments" else 0) + 14)}[side]


def assets(ep_dir: Path) -> dict:
    """按显式分镜准备统一图示与本地资源，不选择素材或推进阶段。"""
    from fontTools.ttLib import TTFont
    plan = _load(ep_dir / "artifacts/board_plan.json")
    validate(plan, _load(ROOT / "schemas/artifacts/board_plan.schema.json"))
    profile = yaml.safe_load((ROOT / "styles/ai-knowledge.yaml").read_text(encoding="utf-8"))
    target = ep_dir / "assets/knowledge"
    (target / "fonts").mkdir(parents=True, exist_ok=True)
    (target / "icons").mkdir(parents=True, exist_ok=True)
    entries = []
    own_background = ep_dir / "assets/cover/background.png"
    if own_background.exists():
        shutil.copyfile(own_background, target / "cover-background.png")
    else:
        _cover_background(profile).save(target / "cover-background.png")
    entries.append({"kind":"background_image", "path":"assets/knowledge/cover-background.png",
                    "provenance":"浅色文档、知识库与连接网络主题插画；预设程序化绘制，非实测数据，不调用图像生成服务"})
    for name, key in (("regular", "regular_collection_index"), ("bold", "bold_collection_index")):
        font_path = target / "fonts" / f"{name}.ttf"
        if not font_path.exists():
            TTFont(profile["typography"]["local_source"], fontNumber=profile["typography"][key]).save(font_path)
        entries.append({"kind":"font", "path":str(font_path.relative_to(ep_dir)),
                        "provenance":"用户本机字体导出，仅本地渲染，不公开分发"})
    for filename, kind, provenance in (
        ("gsap.min.js", "runtime", "固定版HyperFrames CLI随带的GSAP，保留原许可头"),
        ("bed.mp3", "audio", "本地合成原创轻音床，不包含参考片声音")):
        shutil.copyfile(ROOT / "weekly_video/static/knowledge" / filename, target / filename)
        entries.append({"kind":kind, "path":str((target/filename).relative_to(ep_dir)), "provenance":provenance})
    own_mark = ep_dir / "assets/logo/personal-mark.png"
    shutil.copyfile(own_mark if own_mark.exists() else ROOT / "weekly_video/static/knowledge/personal-mark.png", target / "mark.png")
    entries.append({"kind":"brand_mark", "path":"assets/knowledge/mark.png",
                    "provenance":"用户提供的黑白手绘标识，仅裁边去白，不重绘，不推断AI生成来源"})
    kinds = sorted({node["kind"] for scene in plan["scenes"] for node in scene["nodes"]
                    if node["kind"] in ICONS or node["kind"] == "fragments"})
    for kind in kinds:
        icon_path = target / "icons" / f"{kind}.svg"
        icon_path.write_text(_icon(kind).replace('<svg ', '<svg xmlns="http://www.w3.org/2000/svg" ', 1), encoding="utf-8")
        entries.append({"kind":"vector_icon", "path":str(icon_path.relative_to(ep_dir)),
                        "provenance":"统一原创教学SVG图示，由声明式分镜显式引用，未复制参考片图片"})
    manifest = {"revision":"technical-board-light-v1", "entries":entries}
    validate(manifest, _load(ROOT / "schemas/artifacts/knowledge_assets.schema.json"))
    _dump(ep_dir / "artifacts/asset_manifest.json", manifest)
    return {"assets":str(target), "count":len(entries)}


def _footage(ep_dir: Path, render_assets: Path, cid: str, spec: dict, duration: float) -> tuple[str, dict]:
    """只编译已审核的本期媒体，明确静音与定长映射，不替 agent 选择镜头。"""
    source = (ep_dir/spec["path"]).resolve()
    if not source.is_relative_to(ep_dir.resolve()) or not source.is_file():
        raise ValueError("录屏素材必须是当前episode内已准备的文件")
    if spec.get("privacy_reviewed") is not True:
        raise ValueError("录屏必须先完成源画面公开边界审查")
    probe_tool = Path.home()/".claude/skills/ffmpeg-skill/scripts/probe.py"
    if not probe_tool.is_file():
        raise FileNotFoundError("录屏素材编译需要本机ffmpeg-skill的probe工具")
    probe = json.loads(subprocess.run([sys.executable,str(probe_tool),str(source),"--json"],capture_output=True,text=True,check=True).stdout)
    media_seconds = float(probe["duration"])
    media_start = float(spec.get("media_start",0))
    media_end = float(spec.get("media_end",media_seconds))
    if not 0 <= media_start < media_end <= media_seconds+0.04:
        raise ValueError("素材入点出点必须在实际媒体范围内")
    available = media_end-media_start
    rate = available/duration if spec.get("fit_duration") else float(spec.get("playback_rate",1))
    if rate <= 0 or duration*rate > available+0.08:
        raise ValueError("媒体长度不足，不能用不存在的源帧填补场景")
    filename = f"footage-{cid}.mp4"
    shutil.copyfile(source,render_assets/filename)
    viewport = spec.get("viewport",[0,0,1920,1080])
    if len(viewport)!=4 or viewport[2]<=0 or viewport[3]<=0:
        raise ValueError("媒体显示区域必须为x、y、宽、高")
    vx,vy,vw,vh = viewport
    placement = f"left:{vx}px;top:{vy}px;width:{vw}px;height:{vh}px;right:auto;bottom:auto"
    markup = f'<video id="{cid}-footage" class="clip footage-video" style="{placement}" src="assets/{filename}" data-start="0" data-duration="{duration}" data-media-start="{media_start}" data-playback-rate="{rate}" muted playsinline></video>'
    return markup,{"source":spec["path"],"media_seconds":media_seconds,"media_start":media_start,"media_end":media_end,"scene_seconds":duration,"playback_rate":rate,"viewport":viewport,"muted":True}


def build(ep_dir: Path) -> dict:
    """按专用schema编译节点、连线、数据流和实测字幕，不选择镜头。"""
    plan = _load(ep_dir / "artifacts/board_plan.json")
    validate(plan, _load(ROOT / "schemas/artifacts/board_plan.schema.json"))
    project = _load(ep_dir / "project.json")
    profile = yaml.safe_load((ROOT / "styles/ai-knowledge.yaml").read_text(encoding="utf-8"))
    alignment = _load(ep_dir / "artifacts/narration_alignment.json")
    segments = {item["id"]: item for item in alignment["segments"]}
    if [s["seg"] for s in plan["scenes"]] != [s["id"] for s in alignment["segments"]]:
        raise ValueError("板书镜头必须与本版完整配音逐段一一对应")
    rdir = ep_dir / "renders/hf-knowledge-board"
    assets, comps = rdir / "assets", rdir / "compositions"
    (assets / "fonts").mkdir(parents=True, exist_ok=True)
    comps.mkdir(parents=True, exist_ok=True)
    source_assets = ep_dir / "assets/knowledge"
    manifest = _load(ep_dir / "artifacts/asset_manifest.json")
    validate(manifest, _load(ROOT / "schemas/artifacts/knowledge_assets.schema.json"))
    for name in ("regular", "bold"):
        shutil.copyfile(source_assets / "fonts" / f"{name}.ttf", assets / "fonts" / f"{name}.ttf")
    canvas_mode = project.get("board_engine") == "canvas"
    if canvas_mode:
        shutil.copyfile(ROOT / "weekly_video/static/knowledge/board_painter.js", assets / "board_painter.js")
    for filename in ("gsap.min.js", "bed.mp3", "mark.png", "cover-background.png"):
        shutil.copyfile(source_assets / filename, assets / filename)
    shutil.copyfile(ep_dir / "assets/audio/narration.zh.mp3", assets / "narration.mp3")
    colors = profile["palette"]
    type_scale = profile["typography"]
    layout = profile["layout"]
    intro = float(profile["cover"].get("intro_seconds", 0))
    cover_zone = profile["cover"].get("timezone", "Asia/Shanghai")
    cover_date = _today_in_timezone(cover_zone) if profile["cover"].get("date_policy") == "today" else project["date"]
    zone_label = profile["cover"].get("timezone_label", "UTC+8")
    brand_height = int(profile["brand"].get("image_height", 144))
    brand_top = 1080 - layout["mark_bottom"] - brand_height - 36
    brand_markup = f'<aside class="brand"><img src="assets/mark.png" alt="acho 用户提供的个人标识"><p>{_text(profile["brand"]["name"])}</p></aside>'
    css = f'''@font-face{{font-family:KnowledgeBoard;src:url('assets/fonts/regular.ttf');font-weight:400}}@font-face{{font-family:KnowledgeBoard;src:url('assets/fonts/bold.ttf');font-weight:700}}
#root{{position:absolute;inset:0;font-family:KnowledgeBoard,sans-serif;color:{colors['ink']}}}*{{box-sizing:border-box}}p,h1{{margin:0}}.board-bg{{position:absolute;inset:0;background:{colors['background']}}}
h1{{position:absolute;left:{layout['header_x']}px;top:{layout['header_y']}px;font-size:{type_scale['title']}px;line-height:1.2;font-weight:700;width:1728px;color:{colors['primary']}}}.board-node{{position:absolute;transform-origin:center center}}.board-canvas{{position:absolute;inset:0;z-index:1}}.board-node{{z-index:2}}h1{{z-index:3}}.node-visual svg{{display:block;width:100%;height:100%}}.node-label{{margin-top:16px;text-align:center;font-size:{type_scale['node_label']}px;line-height:1.3;font-weight:700;color:var(--role);text-wrap:balance}}
.paper-text{{background:#fff;border:2px solid {colors['rule']};padding:24px;overflow:visible}}.paper-title{{font-size:{type_scale['annotation']}px;line-height:40px;color:var(--role);font-weight:700;margin-bottom:12px}}.paper-copy{{font-size:{type_scale['node_label']}px;line-height:1.2;text-wrap:pretty}}.board-words{{width:100%;height:100%;display:flex;align-items:center;justify-content:center;text-align:center;line-height:1.3;font-weight:700;color:var(--role)}}.focus{{position:absolute;inset:-12px;border:4px solid {colors['primary']};border-radius:8px;opacity:0;pointer-events:none}}
.edge-label{{position:absolute;padding:4px 12px;font-size:30px;line-height:40px;background:{colors['background']};color:{colors['muted']};white-space:nowrap;opacity:0;z-index:2}}.caption{{position:absolute;left:192px;top:886px;width:1536px;height:136px;text-align:center;display:flex;align-items:center;justify-content:center;font-size:{type_scale['subtitle']}px;line-height:1.2}}.caption strong{{color:{colors['primary']};font-weight:700}}.brand{{position:absolute;right:{layout['mark_right']}px;top:{brand_top}px;width:112px;text-align:center;font-size:30px;line-height:36px}}.brand img{{width:112px;height:{brand_height}px;display:block;margin:auto;object-fit:contain}}.teaching{{position:absolute;left:96px;top:846px;font-size:28px;line-height:36px;color:{colors['muted']}}}'''
    css += f'.footage-video{{position:absolute;inset:0;width:1920px;height:1080px;object-fit:cover}}.footage-tag{{position:absolute;left:96px;top:56px;font-size:30px;line-height:40px;color:{colors["ink"]};background:{colors["background"]};padding:8px 16px;border-radius:4px}}.caption-surface{{position:absolute;left:0;top:830px;width:1920px;height:250px;background:{colors["background"]}}}'
    hosts, scene_meta = [], []
    media_entries = []
    for index, scene in enumerate(plan["scenes"]):
        seg = segments[scene["seg"]]
        cid, prefix = scene["id"], scene["id"] + "-"
        duration = seg["duration"] + (alignment["gap_seconds"] if index < len(plan["scenes"])-1 else alignment["duration"]-alignment["audio_seconds"])
        nodes = {node["id"]: node for node in scene["nodes"]}
        if len(nodes) != len(scene["nodes"]):
            raise ValueError("节点id必须唯一")
        content, paths, labels, tweens = [], [], [], []
        paint_items = []
        rnd_seed = zlib.crc32(cid.encode())
        for node in scene["nodes"]:
            role = colors[node.get("role", "primary")]
            content.append(_node(node, prefix, role))
            when = _when(node, seg)
            if canvas_mode:
                kind = node["kind"]
                extra = 120 if kind in ICONS or kind == "fragments" else 0
                if node.get("role") != "muted" and node.get("frame", True):
                    paint_items.append({"type":"box","x":node["x"]-14,"y":node["y"]-14,
                                        "w":node["w"]+28,"h":node["h"]+extra+28,
                                        "start":round(max(0.08, when-0.55),3),"dur":0.45,"ink":colors["ink"]})
                if node.get("hold") or node.get("marker"):
                    paint_items.append({"type":"marker","x":node["x"],"y":node["y"],
                                        "w":node["w"],"h":node["h"]+extra,
                                        "start":round(max(0.3, when+0.15),3),"dur":0.4,"color":role})
            if when > 0:
                tweens.append(f'tl.fromTo("#{prefix}{node["id"]}",{{opacity:0,scale:.88}},{{opacity:1,scale:1,duration:.35,ease:"power2.out",immediateRender:false}},{when});')
            if "hide" in node:
                tweens.append(f'tl.to("#{prefix}{node["id"]}",{{opacity:0,duration:.25}},{_when(node,seg,"hide")});')
        edge_geometry = {}
        for edge in scene["edges"]:
            if edge["from"] not in nodes or edge["to"] not in nodes:
                raise ValueError(f"连线端点不存在: {edge['id']}")
            start = _anchor(nodes[edge["from"]], edge.get("from_side","right"))
            end = _anchor(nodes[edge["to"]], edge.get("to_side","left"))
            bend = 14 if (zlib.crc32(edge["id"].encode()) & 1) else -14
            edge_geometry[edge["id"]] = (start, end, bend, 10)
            color = colors[edge.get("role","primary")]
            eid = prefix + edge["id"]
            when = _when(edge, seg)
            if not canvas_mode:
                length = math.dist(start,end)
                angle = math.degrees(math.atan2(end[1]-start[1],end[0]-start[0]))
                paths.append(f'<path id="{eid}" d="M{start[0]} {start[1]}L{end[0]} {end[1]}" fill="none" stroke="{color}" stroke-width="5" stroke-dasharray="{length}" stroke-dashoffset="{length}"/>')
                paths.append(f'<path id="{eid}-head" d="M{end[0]} {end[1]}l-21 -10v20Z" fill="{color}" opacity="0" transform="rotate({angle} {end[0]} {end[1]})"/>')
                tweens.append(f'tl.fromTo("#{eid}",{{strokeDashoffset:{length}}},{{strokeDashoffset:0,duration:.55,ease:"power2.out",immediateRender:false}},{when});')
                tweens.append(f'tl.fromTo("#{eid}-head",{{opacity:0}},{{opacity:1,duration:.12,immediateRender:false}},{when+.43});')
            else:
                paint_items.append({"type":"arrow","x1":start[0],"y1":start[1],"x2":end[0],"y2":end[1],
                                    "bend":bend,"bendY":10,"start":round(when+0.1,3),"dur":0.55,"color":color})
            if edge.get("label"):
                lx = edge.get("label_x", (start[0]+end[0])/2-60)
                ly = edge.get("label_y", (start[1]+end[1])/2-58)
                labels.append(f'<p id="{eid}-label" class="edge-label" style="left:{lx}px;top:{ly}px">{_text(edge["label"])}</p>')
                tweens.append(f'tl.fromTo("#{eid}-label",{{opacity:0}},{{opacity:1,duration:.25,immediateRender:false}},{when+.15});')
            if "hide" in edge:
                end_time = _when(edge,seg,"hide")
                tweens.append(f'tl.to("#{eid},#{eid}-head,#{eid}-label",{{opacity:0,duration:.25}},{end_time});')
        for action_index, action in enumerate(scene["actions"]):
            moment = _when(action,seg,"cue")
            if action["kind"] == "travel":
                start,end,bend,bendY = edge_geometry[action["edge"]]
                if canvas_mode:
                    paint_items.append({"type":"packet","x1":start[0],"y1":start[1],"x2":end[0],"y2":end[1],
                                        "bend":bend,"bendY":bendY,"start":round(moment+0.1,3),
                                        "dur":action.get("duration",.8),"color":colors["primary"]})
                else:
                    aid = prefix + f'packet-{action_index}'
                    paths.append(f'<g id="{aid}" opacity="0"><rect x="-15" y="-10" width="30" height="20" rx="3" fill="{colors["primary"]}"/><path d="M-9 -3H9M-9 3H3" stroke="white" stroke-width="2"/></g>')
                    tweens.extend([f'tl.fromTo("#{aid}",{{x:{start[0]},y:{start[1]},opacity:0}},{{x:{start[0]},y:{start[1]},opacity:1,duration:.1,immediateRender:false}},{moment});',f'tl.to("#{aid}",{{x:{end[0]},y:{end[1]},duration:{action.get("duration",.8)},ease:"power2.inOut"}},{moment+.1});',f'tl.to("#{aid}",{{opacity:0,duration:.1}},{moment+.1+action.get("duration",.8)});'])
            else:
                if action.get("target") not in nodes:
                    raise ValueError("动作目标不存在")
                target = prefix + action["target"]
                if action["kind"] == "focus":
                    tweens.append(f'tl.fromTo("#{target}-focus",{{opacity:0}},{{opacity:1,duration:.25,immediateRender:false}},{moment});')
                elif action["kind"] == "fade":
                    tweens.append(f'tl.to("#{target}",{{opacity:{action.get("opacity",.22)},duration:.3}},{moment});')
                elif action["kind"] == "move":
                    props = {key:action[key] for key in ("x","y","scale") if key in action}
                    initial = {key:action.get("from_"+key, 1 if key=="scale" else 0) for key in props}
                    tweens.append(f'tl.fromTo("#{target}",{json.dumps(initial)},{{{",".join(f"{k}:{v}" for k,v in props.items())},duration:{action.get("duration",.65)},ease:"power2.inOut",immediateRender:false}},{moment});')
        svg = "" if canvas_mode else f'<svg width="1920" height="1080" viewBox="0 0 1920 1080" style="position:absolute;inset:0"><defs><marker id="{prefix}arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto"><path d="M0 0L10 5L0 10Z" fill="{colors["primary"]}"/></marker></defs>{"".join(paths)}</svg>'
        canvas_markup = f'<canvas id="{cid}-board" class="board-canvas" width="1920" height="1080"></canvas>' if canvas_mode else ""
        if canvas_mode:
            paint = {"seed":rnd_seed,"width":1920,"height":1080,"paper":"#f7f8fb",
                     "grid":"rgba(18,99,223,0.05)","grain":"#8fa3bd","grainDots":520,
                     "accent":colors["primary"],
                     "titleLine":{"x":layout["header_x"]+8,"y":layout["header_y"]+96,"w":420,"start":0.15,"dur":0.5},
                     "items":paint_items}
            scene_tweens = (' '.join(tweens)
                + ';const spec=' + json.dumps(paint, ensure_ascii=False)
                + f';const canvas=document.getElementById("{cid}-board");const st={{t:0}};'
                + 'const drawScene=()=>window.paintBoard(canvas,spec,st.t);'
                + f'tl.to(st,{{t:{duration},duration:{duration},ease:"none",onUpdate:drawScene}},0);drawScene();')
        else:
            scene_tweens = ' '.join(tweens)
        video_markup = ""
        title_markup = f'<h1>{_text(scene["title"])}</h1>'
        section_timing = f'class="clip" data-start="0" data-duration="{duration}"'
        media_info = None
        if scene.get("footage"):
            video_markup,media_info = _footage(ep_dir,assets,cid,scene["footage"],duration)
            tag = scene["footage"].get("source_tag","")
            title_markup = f'<p class="footage-tag">{_text(tag)}</p>' if tag else ""
            # 视频自身计时，父容器不重复计时，避免运行时双重seek。
            section_timing = 'style="position:absolute;inset:0"'
            media_entries.append({"kind":"video","path":f"renders/hf-knowledge-board/assets/footage-{cid}.mp4","provenance":"按agent明确选段裁切并审看过的素材；无原声混入","timing":media_info})
        markup = f'''<template><style>{css}</style><div id="root" data-composition-id="{cid}" data-width="1920" data-height="1080"><section id="{cid}-clip" {section_timing}><div class="board-bg"></div>{canvas_markup}{video_markup}{title_markup}{svg}{''.join(content)}{''.join(labels)}</section></div><script>const tl=gsap.timeline({{paused:true}});{scene_tweens}window.__timelines["{cid}"]=tl;</script></template>'''
        (comps / f"{cid}.html").write_text(markup,encoding="utf-8")
        hosts.append(f'<div id="{cid}" class="clip" data-composition-id="{cid}" data-composition-src="compositions/{cid}.html" data-start="{seg["start"]+intro}" data-duration="{duration}" data-track-index="1" data-track-kind="graphics" data-width="1920" data-height="1080"></div>')
        scene_meta.append({"id":cid,"seg":seg["id"],"start":seg["start"]+intro,"duration":duration,"media":media_info})
    total = alignment["duration"] + intro
    cover_seconds = math.ceil(total)
    _dump(ep_dir/"artifacts/cover_metadata.json", {"date":cover_date,"timezone":cover_zone,
          "timezone_label":zone_label,"total_seconds":total,"duration_label":f"{cover_seconds//60:02d}:{cover_seconds%60:02d}"})
    if intro > 0:
        cover_css = f'.cover-background{{position:absolute;inset:0;width:1920px;height:1080px;object-fit:cover}}.cover-series{{position:absolute;left:192px;top:240px;width:1536px;text-align:center;font-size:42px;color:{colors["muted"]}}}.cover-title{{left:192px;top:386px;width:1536px;text-align:center;font-size:128px;line-height:1.2}}.cover-meta{{position:absolute;left:192px;top:616px;width:1536px;text-align:center;font-size:42px;color:{colors["muted"]}}}'
        cover_title = _text(project.get("cover_title", project["title"]))
        (comps/"cover.html").write_text(f'<template><style>{css}{cover_css}</style><div id="root" data-composition-id="cover" data-width="1920" data-height="1080"><section id="cover-clip" class="clip" data-start="0" data-duration="{intro}" data-hold><div class="board-bg"></div><img class="cover-background" src="assets/cover-background.png" alt="文档、知识库与连接网络主题背景" data-layout-ignore><p class="cover-series">{_text(project.get("series_label","AI 知识日更"))}</p><h1 id="cover-title" class="cover-title">{cover_title}</h1><p class="cover-meta">{_text(cover_date)}（{_text(zone_label)}）　 /　 {cover_seconds//60:02d}:{cover_seconds%60:02d}</p>{brand_markup}</section></div><script>window.__timelines["cover"]=gsap.timeline({{paused:true}});</script></template>',encoding="utf-8")
        hosts.insert(0, f'<div id="cover" class="clip" data-composition-id="cover" data-composition-src="compositions/cover.html" data-start="0" data-duration="{intro}" data-track-index="1" data-track-kind="graphics" data-width="1920" data-height="1080"></div>')
    cues = []
    for seg in alignment["segments"]:
        for index,cue in enumerate(seg["cues"]):
            text = _text(cue["text"])
            for term in cue.get("highlight",[]):
                text = text.replace(html.escape(term),f'<strong>{html.escape(term)}</strong>')
            cues.append(f'<div id="cap-{seg["id"]}-{index}" class="clip caption" data-start="{cue["start"]}" data-duration="{cue["duration"]}" data-layout-allow-caption-zone><p>{text}</p></div>')
    caption_surface = '<div class="caption-surface" data-layout-ignore></div>' if project.get("render_mode") == "screen-story" else ""
    teaching = project.get("teaching_note","原理教学示意 · 非真实企业制度")
    teaching_markup = f'<p class="teaching">{_text(teaching)}</p>' if teaching else ""
    (comps/"captions.html").write_text(f'<template><style>{css}</style><div id="root" data-composition-id="captions" data-width="1920" data-height="1080">{caption_surface}{"".join(cues)}</div><script>window.__timelines["captions"]=gsap.timeline({{paused:true}});</script></template>',encoding="utf-8")
    (comps/"identity.html").write_text(f'<template><style>{css}</style><div id="root" data-composition-id="identity" data-width="1920" data-height="1080">{brand_markup}{teaching_markup}</div><script>window.__timelines["identity"]=gsap.timeline({{paused:true}});</script></template>',encoding="utf-8")
    for cid,track,z in (("captions","captions",30),("identity","graphics",40)):
        hosts.append(f'<div id="{cid}" class="clip" data-composition-id="{cid}" data-composition-src="compositions/{cid}.html" data-start="{intro}" data-duration="{alignment["duration"]}" data-track-index="{z}" data-track-kind="{track}" data-width="1920" data-height="1080" style="z-index:{z}"></div>')
    bed_seconds = profile["audio"]["bed_loop_seconds"]
    music = "".join(f'<audio id="bed-{index}" class="clip" src="assets/bed.mp3" data-start="{index*bed_seconds}" data-duration="{min(bed_seconds,total-index*bed_seconds)}" data-volume="{profile["audio"]["bgm_volume"]}" data-fade-in="1" data-fade-out="2"></audio>' for index in range(math.ceil(total/bed_seconds)))
    painter_tag = '<script src="assets/board_painter.js"></script>' if canvas_mode else ""
    root = f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>{html.escape(project["title"])} · acho</title><script src="assets/gsap.min.js"></script>{painter_tag}<style>html,body{{margin:0;background:{colors["background"]}}}#root{{position:relative;width:1920px;height:1080px;overflow:hidden}}*{{box-sizing:border-box}}</style></head><body><div id="root" data-composition-id="main" data-width="1920" data-height="1080" data-fps="30" data-start="0" data-duration="{total}">{"".join(hosts)}<audio id="narration" class="clip" src="assets/narration.mp3" data-start="{intro}" data-duration="{alignment["audio_seconds"]}" data-volume="1"></audio>{music}</div><script>window.__timelines["main"]=gsap.timeline({{paused:true}});</script></body></html>'
    (rdir/"index.html").write_text(root,encoding="utf-8")
    _dump(ep_dir/"artifacts/board_timing.json",{"duration":total,"intro_seconds":intro,"audio_start":intro,"scenes":scene_meta})
    manifest = {"revision":"reference-board-v1", "entries":[
        {"kind":"media_scene" if scene.get("footage") else "vector_scene", "path":f'renders/hf-knowledge-board/compositions/{scene["id"]}.html',
         "provenance":"agent定义的真实素材剪辑与原生字幕图示；图解不伪装成软件录屏"} for scene in plan["scenes"]]}
    manifest["entries"].extend(media_entries)
    manifest["entries"].extend([
        {"kind":"background_image","path":"renders/hf-knowledge-board/assets/cover-background.png","provenance":"浅色知识主题背景；程序化原创插画，非实测数据，未调用生图服务"},
        {"kind":"brand_mark","path":"renders/hf-knowledge-board/assets/mark.png","provenance":"用户提供的黑白手绘个人标识，仅裁边去白，不重绘，不添加AI生成字样"},
        {"kind":"font","path":"renders/hf-knowledge-board/assets/fonts/regular.ttf","provenance":"用户本机Hiragino Sans GB W3导出，仅本地渲染"},
        {"kind":"font","path":"renders/hf-knowledge-board/assets/fonts/bold.ttf","provenance":"用户本机Hiragino Sans GB W6导出，仅本地渲染"},
        {"kind":"audio","path":"renders/hf-knowledge-board/assets/narration.mp3","provenance":"本期中文口播音轨，沿用已确认声音与词级对齐"},
        {"kind":"audio","path":"renders/hf-knowledge-board/assets/bed.mp3","provenance":"本地合成原创轻音床，不含参考片音乐或声音"},
        {"kind":"runtime","path":"renders/hf-knowledge-board/assets/gsap.min.js","provenance":"固定版HyperFrames CLI随带的离线GSAP运行资源，保留原许可头"}])
    validate(manifest, _load(ROOT/"schemas/artifacts/knowledge_assets.schema.json"))
    _dump(ep_dir/"artifacts/render_asset_manifest.json", manifest)
    return {"project":str(rdir),"duration":total,"scenes":len(scene_meta),"format":[1920,1080]}


def cover(ep_dir: Path) -> dict:
    """生成居中主题、日期和含片头总时长的统一封面，保留用户原图透明度。"""
    from PIL import Image, ImageDraw, ImageFont, ImageOps
    project = _load(ep_dir/"project.json")
    alignment = _load(ep_dir/"artifacts/narration_alignment.json")
    profile = yaml.safe_load((ROOT/"styles/ai-knowledge.yaml").read_text(encoding="utf-8"))
    palette = profile["palette"]
    image = ImageOps.fit(Image.open(ep_dir/"assets/knowledge/cover-background.png").convert("RGB"), (1920,1080), method=Image.Resampling.LANCZOS)
    draw = ImageDraw.Draw(image)
    source = profile["typography"]["local_source"]
    intro = float(profile["cover"].get("intro_seconds", 0))
    seconds = math.ceil(alignment["duration"] + intro)

    def centered(text: str, y: int, size: int, color: str, bold: bool = False) -> None:
        """按画面中轴摆放封面文字。"""
        font = ImageFont.truetype(source, size, index=2 if bold else 0)
        draw.text((960,y), text, font=font, fill=color, anchor="mt")

    metadata_path = ep_dir/"artifacts/cover_metadata.json"
    metadata = _load(metadata_path) if metadata_path.exists() else {}
    cover_zone = profile["cover"].get("timezone", "Asia/Shanghai")
    display_date = metadata.get("date", _today_in_timezone(cover_zone))
    zone_label = metadata.get("timezone_label", profile["cover"].get("timezone_label", "UTC+8"))
    centered(project.get("series_label","AI 知识日更"), 240, 42, palette["muted"])
    centered(project.get("cover_title", project["title"]), 402, 128, palette["primary"], True)
    centered(f'{display_date}（{zone_label}）　 /　 {seconds//60:02d}:{seconds%60:02d}', 616, 42, palette["muted"])
    height = int(profile["brand"].get("image_height",144))
    top = 1080-profile["layout"]["mark_bottom"]-height-36
    left = 1920-profile["layout"]["mark_right"]-112
    mark = Image.open(ep_dir/"assets/knowledge/mark.png").convert("RGBA")
    mark.thumbnail((112,height), Image.Resampling.LANCZOS)
    image.paste(mark, (left+(112-mark.width)//2, top+(height-mark.height)//2), mark)
    draw.text((left+56,top+height), profile["brand"]["name"], font=ImageFont.truetype(source,30,index=0), fill=palette["ink"], anchor="mt")
    output = ep_dir/"renders/AI-Knowledge.cover.png"
    image.save(output)
    return {"cover":str(output),"duration":seconds,"intro_seconds":intro}
