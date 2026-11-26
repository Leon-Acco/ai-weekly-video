# -*- coding: utf-8 -*-
"""final_sync：对最终音轨 whisper 实测 → 场景边界与字幕 cue 全部对齐实测值。

原理：不再用任何估算——直接转写最终 narration.mp3（进视频的那条音轨），
每句的实测发声时刻 = 字幕出现时刻 = 场景滚动路点时刻。声画字幕同一实测源。
"""
import json, re, subprocess, sys
sys.path.insert(0, "/Users/zhangchao/workspace/agent/projects/ai-weekly-video")
from pathlib import Path
from faster_whisper import WhisperModel
from opencc import OpenCC

PROJ = Path("/Users/zhangchao/workspace/agent/projects/ai-weekly-video")
EP = PROJ / "episodes" / "2026-11-26"
LANG = "zh"
t2s = OpenCC("t2s")


def norm(t):
    return t2s.convert(re.sub(r"[，。、；：！？\s]", "", t))


def main():
    mp3 = EP / "assets" / "audio" / f"narration.{LANG}.mp3"
    model = WhisperModel("base", device="cpu", compute_type="int8")
    segments, _ = model.transcribe(str(mp3), language="zh", word_timestamps=True)
    words = [w for s in segments for w in s.words]
    print(f"音轨实测：{len(words)} 词 · {words[-1].end:.1f}s", flush=True)

    script = json.loads((EP / "artifacts" / f"script.{LANG}.json").read_text(encoding="utf-8"))
    plan = json.loads((EP / "artifacts" / "scene_plan.json").read_text(encoding="utf-8"))

    # 逐段逐句：在实测词流中顺序模糊定位句起点
    acc = ""
    word_meta = []   # (start_char, end_char, start_time, end_time)
    for w in words:
        wn = norm(w.word.strip())
        word_meta.append((len(acc), len(acc) + len(wn), w.start, w.end))
        acc += wn

    def locate(from_pos, key):
        """从 from_pos 起模糊查找 key（容忍同音字差异：逐字匹配率 ≥2/3）"""
        idx = acc.find(key, from_pos)
        if idx >= 0:
            return idx
        # 模糊：滑窗比对
        kl = len(key)
        best_i, best_r = from_pos, 0.0
        for i in range(from_pos, max(len(acc) - kl, from_pos)):
            seg = acc[i:i + kl]
            r = sum(1 for a, b in zip(seg, key) if a == b) / kl
            if r > best_r:
                best_i, best_r = i, r
        return best_i if best_r >= 0.6 else from_pos

    def word_time(char_pos, kind="start"):
        for sc, ec, st, en in word_meta:
            if sc <= char_pos < ec:
                return st if kind == "start" else en
        return words[-1].end if char_pos >= len(acc) else words[0][0] if False else (words[0].start if word_meta else 0)

    # 逐段逐句定位实测时刻 → 更新场景
    pos = 0.0   # 当前句子的搜索起点（字符偏移）
    scene_bounds = []   # (scene_id, start_t, end_t)
    for seg in script["segments"]:
        sid = seg["id"]
        sents = [x for x in re.split(r"(?<=[。；？！])", seg["narration"]) if x.strip()]
        scs = [sc for sc in plan["scenes"] if sc["seg"] == sid]
        # 场景按 cues 数量瓜分句子
        cue_counts = [len(sc.get("cues") or []) for sc in scs]
        total_cues = sum(cue_counts)
        bounds = []   # 每场景的 (first_sentence_idx, last_sentence_idx)
        idx0 = 0
        for n in cue_counts:
            bounds.append((idx0, idx0 + n))
            idx0 += n
        # 定位每句实测起点
        sent_times = []
        for s_text in sents:
            key = norm(s_text)[:6]
            idx = locate(pos, key)
            st = word_time(idx, "start")
            sent_times.append((idx, st))
            pos = idx + len(norm(s_text))
        # 场景边界 = 其首句实测起点 / 下场景首句起点
        seg_times = []
        for sc, (a, b) in zip(scs, bounds):
            if a < len(sent_times):
                seg_times.append(sent_times[a][1])
            else:
                seg_times.append(sent_times[-1][1] if sent_times else 0)
        # 更新每个场景的 cue t（实测）与 seconds（覆盖其句子区间）
        for sc_i, sc in enumerate(scs):
            (a, b) = bounds[sc_i]
            start_t = sent_times[a][1] if a < len(sent_times) else sent_times[-1][1]
            end_t = sent_times[b - 1][1] if b - 1 < len(sent_times) else sent_times[-1][1]
            end_t2 = sent_times[b][1] if b < len(sent_times) else timing.get(sid, end_t + 2)
            for j, cue in enumerate(sc.get("cues") or []):
                gi = a + j
                if gi < len(sent_times):
                    cue["t"] = round(max(0.0, sent_times[gi][1] - start_t), 2)
            sc["seconds"] = round(max(end_t2 - start_t, 1.5), 2)
            scene_bounds.append((sc["id"], start_t, end_t2))
        # 段时长（实测音轨）
        timing[sid] = round(end_t2 if scs else sent_times[-1][1] if sent_times else 0, 2) if sents else 0

    script["timing"] = timing
    (EP / "artifacts" / f"script.{LANG}.json").write_text(
        json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
    (EP / "artifacts" / "scene_plan.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    total = sum(s["seconds"] for s in plan["scenes"])
    print(f"final_sync 完成：场景总长 {total:.1f}s（音轨实测 {words[-1].end:.1f}s）", flush=True)
    for sid, st, en in scene_bounds[:6]:
        print(f"  {sid}: {st:.1f}-{en:.1f}s", flush=True)


if __name__ == "__main__":
    main()
