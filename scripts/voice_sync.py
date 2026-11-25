# -*- coding: utf-8 -*-
"""voice_sync：用 TTS 实测时长重排 HTML 时间轴，并把音轨注入项目——声画同一时间轴。

步骤：
1. 读 script.zh.json 的 timing（TTS 实测每段秒数）
2. 重算 scene_plan：每场景 seconds = 实测时长 + 尾呼吸；cue 时间轴按实测比例缩放
3. 重建 HTML（render，无视频）
4. 音轨：每段 WAV 以 0.3s 尾呼吸拼接 → narration.mp3（与场景推进完全一致）→ 注入 index.html
5. 输出可渲染状态
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

PROJ = Path("/Users/zhangchao/workspace/agent/projects/ai-weekly-video")
EP = PROJ / "episodes" / "2026-W48"
LANG = "zh"
GAP = 0.3   # 段间呼吸（音频与场景共用同一值）

sys.path.insert(0, str(PROJ))


def main():
    from weekly_video import schemas
    script = schemas.read_artifact(EP, f"script.{LANG}.json")
    timing = script.get("timing") or {}
    if not timing:
        raise SystemExit("timing 为空：先跑 tts")

    plan = schemas.read_artifact(EP, "scene_plan.json")

    # 1+2. 重排场景时间轴（估算→实测 等比缩放）
    # 段内多场景：按比例分摊该段实测时长（单场景段行为不变）
    from collections import defaultdict
    seg_scenes = defaultdict(list)
    for sc in plan["scenes"]:
        seg_scenes[sc["seg"]].append(sc)
    for seg, scs in seg_scenes.items():
        actual = timing.get(seg)
        if not actual:
            continue
        est_total = sum(s["seconds"] for s in scs) or 1.0
        for sc in scs:
            factor = actual / est_total
            sc["seconds"] = round(sc["seconds"] * factor, 2)
            for cue in sc.get("cues") or []:
                cue["t"] = round(cue["t"] * factor, 2)
    schemas.write_artifact(EP, "scene_plan", plan, "scene_plan.json")
    total = sum(s["seconds"] for s in plan["scenes"])
    print(f"时间轴校准完成：总长 {total:.1f}s")

    # 3. 重建 HTML
    from weekly_video.render import run_render
    r = run_render(EP, langs=[LANG])
    if not r["ok"]:
        raise SystemExit("HTML 构建/lint/check 失败")
    rdir = Path(r["built"][LANG]["dir"])
    print(f"HTML 重建：{rdir}（{r['built'][LANG]['seconds']}s）")

    # 4. 音轨：原始 PCM 物理拼接（concat demuxer 有时长 bug，弃用）
    seg_dir = EP / "assets" / "audio" / LANG
    segs = [s["id"] for s in script["segments"]]
    audio_dir = EP / "assets" / "audio"
    raw_dir = seg_dir / "raw_sync"
    raw_dir.mkdir(exist_ok=True)
    raw_files = []
    for sid in segs:
        rf = raw_dir / f"{sid}.raw"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(seg_dir / f"{sid}.wav"),
                        "-f", "s16le", "-ar", "24000", "-ac", "1", str(rf)], check=True)
        raw_files.append(rf)
    gap_raw = raw_dir / "gap.raw"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi",
                    "-i", "anullsrc=r=24000:cl=mono", "-t", f"{GAP}",
                    "-f", "s16le", str(gap_raw)], check=True)
    allf = raw_dir / "all.raw"
    with open(allf, "wb") as out:
        for i, rf in enumerate(raw_files):
            out.write(rf.read_bytes())
            if i < len(raw_files) - 1:
                out.write(gap_raw.read_bytes())
    mp3 = audio_dir / f"narration.{LANG}.mp3"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", "24000",
                    "-ac", "1", "-i", str(allf),
                    "-af", f"loudnorm=I=-13:TP=-1.5:LRA=11",
                    "-ar", "44100", "-ac", "2", "-c:a", "libmp3lame", "-q:a", "2",
                    str(mp3)], check=True)
    shutil.copy(mp3, rdir / "assets" / "narration.mp3")
    d = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", str(mp3)], capture_output=True, text=True).stdout.strip()
    print(f"音轨：{mp3}（{float(d):.1f}s）")

    # 注入 index.html（root 末尾、main timeline 之前）
    index = rdir / "index.html"
    html = index.read_text(encoding="utf-8")
    if 'id="narration"' not in html:
        audio_tag = (f'      <audio id="narration" class="clip" src="assets/narration.mp3" '
                     f'data-start="0" data-volume="1"></audio>\n')
        html = html.replace("    </div>\n    <script>", audio_tag + "    </div>\n    <script>")
        index.write_text(html, encoding="utf-8")
        print("音轨已注入 index.html")
    print("OK：现在可运行 render --video 渲染声画一体终版")


import shutil  # noqa: E402
if __name__ == "__main__":
    main()
