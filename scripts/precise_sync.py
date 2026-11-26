# -*- coding: utf-8 -*-
"""precise_sync：whisper 实测句级时间戳 → 精确 cue 时间轴 + 场景时长（WAV 实测）。

每段：whisper 词级转写 → 按脚本句切分定位每句实测起点 → 更新场景 cues；
timing = WAV 文件实测时长（含首尾呼吸，与音轨拼接一致）。
"""
import json, re, subprocess, sys
sys.path.insert(0, "/Users/zhangchao/workspace/agent/projects/ai-weekly-video")
from pathlib import Path
from collections import defaultdict
from faster_whisper import WhisperModel
from opencc import OpenCC

PROJ = Path("/Users/zhangchao/workspace/agent/projects/ai-weekly-video")
EP = PROJ / "episodes" / "2026-11-26"
LANG = "zh"
t2s = OpenCC("t2s")


def norm(t):
    return t2s.convert(re.sub(r"[，。、；：！？\s]", "", t))


def main():
    model = WhisperModel("base", device="cpu", compute_type="int8")
    script = json.loads((EP / "artifacts" / f"script.{LANG}.json").read_text(encoding="utf-8"))
    plan = json.loads((EP / "artifacts" / "scene_plan.json").read_text(encoding="utf-8"))
    timing = {}

    for seg in script["segments"]:
        sid = seg["id"]
        wav = EP / "assets" / "audio" / LANG / f"{sid}.wav"
        segments, _ = model.transcribe(str(wav), language="zh", word_timestamps=True)
        words = [w for s in segments for w in s.words]
        # timing 必须用 WAV 文件实测时长（词尾时间不含段尾静音 → 累积漂移）
        timing[sid] = round(float(
            subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                            "-of", "csv=p=0", str(wav)], capture_output=True,
                           text=True).stdout.strip()), 2)
        sents = [x for x in re.split(r"(?<=[。；？！])", seg["narration"]) if x.strip()]
        acc, starts = "", []
        for w in words:
            starts.append(w.start)
            acc += norm(w.word.strip())
        pos, cue_t = 0, []
        for s_norm in sents:
            s_key = norm(s_norm)[:6]
            idx = acc.find(s_key, pos) if len(s_key) >= 1 else pos
            if idx < 0:
                idx = pos
            start_t = 0.0
            cum = 0
            for k, w in enumerate(words):
                if cum >= idx:
                    start_t = w.start
                    break
                cum += len(norm(w.word.strip()))
            cue_t.append(round(start_t, 2))
            pos = idx + len(s_norm)
        # 单调性约束：定位失败的句回落 0.0 会造成字幕重叠 → 强制递增
        for k in range(1, len(cue_t)):
            if cue_t[k] <= cue_t[k - 1]:
                cue_t[k] = round(cue_t[k - 1] + 0.9, 2)
        scs = [sc for sc in plan["scenes"] if sc["seg"] == sid and sc.get("cues")]
        idx0 = 0
        for sc in scs:
            cues = sc.get("cues") or []
            for j, cue in enumerate(cues):
                gi = idx0 + j
                if gi < len(cue_t):
                    cue["t"] = cue_t[gi]
                else:
                    # 字幕多于实测句：在末句时间窗内错开排布（+0.8s 步进），避免重叠
                    base = cue_t[-1] if cue_t else 0.0
                    overflow = gi - len(cue_t) + 1
                    seg_end = timing.get(sid, base + 5)
                    span = max(seg_end - base, 1.0)
                    cue["t"] = round(min(base + overflow * (span / (len(cues) + 1)),
                                         seg_end - 0.8), 2)
            idx0 += len(cues)
    script["timing"] = timing
    (EP / "artifacts" / f"script.{LANG}.json").write_text(
        json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")

    seg_scenes = defaultdict(list)
    for sc in plan["scenes"]:
        seg_scenes[sc["seg"]].append(sc)
    for seg, scs in seg_scenes.items():
        actual = timing.get(seg)
        if not actual:
            continue
        est_total = sum(s["seconds"] for s in scs) or 1.0
        for sc in scs:
            sc["seconds"] = round(sc["seconds"] / est_total * actual, 2)
    (EP / "artifacts" / "scene_plan.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"precise_sync 完成：总长 {sum(s['seconds'] for s in plan['scenes']):.1f}s", flush=True)


if __name__ == "__main__":
    main()
