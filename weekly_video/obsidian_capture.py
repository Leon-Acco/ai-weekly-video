# -*- coding: utf-8 -*-
"""原生 Obsidian 素材采集工具：录制公开窗口，原始帧留仓库外，笔记保持只读。"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def capture(ep_dir: Path) -> dict:
    """执行声明式公开文件录制请求，并将原生窗口帧编码成无声素材。"""
    request = json.loads((ep_dir/"artifacts/obsidian_capture_request.json").read_text(encoding="utf-8"))
    duration = float(request["duration"])
    fps = int(request.get("fps",20))
    if not 1 <= duration <= 60 or not 5 <= fps <= 30:
        raise ValueError("单次素材限制为1–60秒、5–30fps")
    vault_root = Path(request["vault_path"]).expanduser().resolve()
    allowed = request["allowed_files"]
    if not allowed or request["initial_file"] not in allowed:
        raise ValueError("必须提供明确的公开文件白名单")
    fingerprints = {}
    for relative in allowed:
        source = (vault_root/relative).resolve()
        if not source.is_relative_to(vault_root) or source.suffix != ".md":
            raise ValueError("仅允许指定知识库内的Markdown文件")
        fingerprints[relative] = hashlib.sha256(source.read_bytes()).hexdigest()
    raw_dir = Path(tempfile.mkdtemp(prefix="obsidian-public-capture-"))
    request["output_dir"] = str(raw_dir)
    request["fps"] = fps
    script = (ROOT/"weekly_video/static/knowledge/obsidian_capture.js").read_text(encoding="utf-8")
    code = script + "\nawait captureKnowledgeWindow(" + json.dumps(request,ensure_ascii=False) + ")"
    completed = subprocess.run(["obsidian",f'vault={request["vault"]}',"eval",f"code={code}"],
                               capture_output=True,text=True,timeout=duration+90,check=True)
    marker = completed.stdout.rfind("=> ")
    if marker < 0:
        raise RuntimeError("Obsidian未返回录制结果："+completed.stdout[-800:])
    result = json.loads(completed.stdout[marker+3:].strip())
    if not result.get("ok"):
        raise RuntimeError("原生窗口录制失败："+json.dumps(result,ensure_ascii=False))
    for relative,digest in fingerprints.items():
        if hashlib.sha256((vault_root/relative).read_bytes()).hexdigest() != digest:
            raise RuntimeError("录制前后笔记内容发生变化，需要检查")
    metadata = json.loads((raw_dir/"capture.json").read_text(encoding="utf-8"))
    frames = metadata["frames"]
    if len(frames)<2:
        raise RuntimeError("原生窗口没有获得足够帧")
    lines=[]
    for index,frame in enumerate(frames):
        if not re.fullmatch(r"frame-\d{6}\.jpg",frame["file"]):
            raise ValueError("非法帧文件名")
        start = 0 if index==0 else frame["time"]
        end = frames[index+1]["time"] if index+1<len(frames) else metadata["duration"]
        lines.extend([f"file '{frame['file']}'",f"duration {max(.005,end-start):.6f}"])
    lines.append(f"file '{frames[-1]['file']}'")
    manifest = raw_dir/"frames.ffconcat"
    manifest.write_text("\n".join(lines),encoding="utf-8")
    output=raw_dir/"capture.mp4"
    subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-f","concat","-safe","0",
                    "-i",str(manifest),"-t",str(metadata["duration"]),"-vf","scale=1920:1080",
                    "-r","30","-c:v","libx264","-preset","fast","-crf","18","-pix_fmt","yuv420p",
                    "-movflags","+faststart",str(output)],check=True)
    result.update({"raw_video":str(output),"native_fps":len(frames)/metadata["duration"],
                   "note_hashes_unchanged":True,"note_fingerprints":fingerprints,
                   "privacy":"只采独立公开窗口，无桌面或麦克风；素材仍在仓库外等待逐镜审看"})
    name=request.get("name","capture")
    if not re.fullmatch(r"[a-z0-9-]+",name):
        raise ValueError("素材名只能用英文小写、数字和连字符")
    artifact=ep_dir/"artifacts"/f"capture-{name}.json"
    artifact.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    return result
