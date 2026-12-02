# -*- coding: utf-8 -*-
"""rebuild_scenes_1126：把 scene_plan 对齐到当前（humanize 后）脚本。

修复内容（保留全部视觉设计字段：type/plate/plate_frac/data_rows/text_overlay 等）：
1. 段标签：旧编号 s3..s8 → 新编号 s2..s7（humanize 版脚本重排所致）
2. 场景顺序：重排为脚本段顺序（高德 s2 在黄仁勋 jensen 之前，与音轨一致）
3. 字幕 cues：全部取自 script.zh.json 的 subtitles（HUMAN 权威文案），
   双场景段 = 定场场景 1 条 + 细节场景其余
4. 场景秒数：按段 WAV 实测时长（timing 真值）瓜分；双场景段按字幕实测起点切分
5. cue t：whisper 定位每条字幕在段 WAV 中的实测起点 → 减去所在场景的段内偏移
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

# 场景 ID → 脚本段（按内容逐一核对：sc05/06=高德、sc07/08=Loop、sc09/10=沃尔玛、
# sc11=监管、sc12=Character.AI、sc13=蚂蚁），幂等：不依赖当前标签
SCENE_SEG = {"sc01": "hook", "sc02": "s1", "sc05": "s2", "sc06": "s2",
             "sc03": "jensen", "sc04": "jensen", "sc07": "s3", "sc08": "s3",
             "sc09": "s4", "sc10": "s4", "sc11": "s5", "sc12": "s6", "sc13": "s7",
             "sc14": "sec-oss", "sc15": "sec-papers", "sc16": "sec-trends",
             "sc17": "insight", "sc18": "outro"}


def norm(t):
    """归一化：繁→简、去标点空白、小写；数字与中文数字统一为 N（whisper 常输出阿拉伯数字）"""
    t = t2s.convert(t)
    t = re.sub(r"[，。、；：！？\s·—]", "", t)
    t = t.lower()
    t = re.sub(r"\d+", "N", t)
    t = re.sub(r"[零一二两三四五六七八九十百千万亿]+", "N", t)
    return t


def ffprobe_dur(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                 "-of", "csv=p=0", str(p)], capture_output=True,
                                text=True).stdout.strip())


def fuzzy_locate(acc, key, from_pos):
    """归一化字符流中定位 key，返回 (字符位置, 相似度)（先精确，后滑动窗口）"""
    idx = acc.find(key, from_pos)
    if idx >= 0:
        return idx, 1.0
    kl = len(key)
    best_i, best_r = from_pos, 0.0
    for i in range(from_pos, max(len(acc) - kl, from_pos)):
        r = sum(1 for a, b in zip(acc[i:i + kl], key) if a == b) / kl
        if r > best_r:
            best_i, best_r = i, r
    return (best_i if best_r >= 0.55 else from_pos), best_r


def main():
    script = json.loads((EP / "artifacts" / "script.zh.json").read_text(encoding="utf-8"))
    plan = json.loads((EP / "artifacts" / "scene_plan.json").read_text(encoding="utf-8"))
    seg_dir = EP / "assets" / "audio" / LANG

    model = WhisperModel("base", device="cpu", compute_type="int8")

    # ── 1. 按内容硬映射标签 + 按脚本段顺序重排（同段内按 SCENE_SEG 定义序）──
    for sc in plan["scenes"]:
        if sc["id"] in SCENE_SEG:
            sc["seg"] = SCENE_SEG[sc["id"]]
        else:
            raise SystemExit(f"未知场景 {sc['id']}，请先补 SCENE_SEG 映射")
    order = {s["id"]: i for i, s in enumerate(script["segments"])}
    plan["scenes"].sort(key=lambda sc: (order.get(sc["seg"], 99), sc["id"]))
    # 同段内按 id 排序（sc03<sc04、sc05<sc06 等，与设计一致）

    # ── 2. 每段：whisper 实测字幕起点（段相对时间）──
    scenes_by_seg = {}
    for sc in plan["scenes"]:
        scenes_by_seg.setdefault(sc["seg"], []).append(sc)

    timing = {}
    for seg in script["segments"]:
        sid = seg["id"]
        wav = seg_dir / f"{sid}.wav"
        scs = scenes_by_seg.get(sid, [])
        if not scs:
            print(f"警告：段 {sid} 无场景，跳过")
            continue
        timing[sid] = round(ffprobe_dur(wav), 2)
        subs = seg["subtitles"]
        dur = timing[sid]

        if not subs:
            # 无字幕段（outro）：唯一场景吃满时长
            for sc in scs:
                sc["seconds"] = dur
            continue

        # whisper 词级转写该段 WAV
        segments, _ = model.transcribe(str(wav), language="zh", word_timestamps=True)
        words = [w for s in segments for w in s.words]
        acc, starts = "", []
        for w in words:
            starts.append(w.start)
            acc += norm(w.word.strip())

        # 直接按字幕定位实测起点（norm 已统一简繁/数字/大小写）；失败条目由锚点插值兜底
        raw_starts, hit = [], []
        pos = 0
        for sub in subs:
            key = norm(sub["text"])[:6]
            idx, ratio = fuzzy_locate(acc, key, pos) if key else (pos, 0.0)
            ok = key and ratio >= 0.55
            st = 0.0
            cum = 0
            for k, w in enumerate(words):
                if cum >= idx:
                    st = w.start
                    break
                cum += len(norm(w.word.strip()))
            raw_starts.append(round(st, 2))
            hit.append(bool(ok))
            pos = idx + max(len(key), 1) if ok else pos
        # 锚点插值：失败条目在前一锚点与下一锚点（或段尾）之间均匀分布
        n = len(subs)
        sub_starts = [0.0] * n
        anchor_idx = [i for i in range(n) if hit[i]]
        prev_t, prev_i = 0.0, -1
        for ai, i in enumerate(anchor_idx + [n]):
            end_t = raw_starts[i] if i < n else dur
            gap_cnt = i - prev_i - 1
            if gap_cnt > 0:
                step = (end_t - prev_t) / (gap_cnt + 1)
                for k in range(prev_i + 1, i):
                    prev_t = round(prev_t + step, 2)
                    sub_starts[k] = prev_t
            if i < n:
                sub_starts[i] = raw_starts[i]
                prev_t = raw_starts[i]
            prev_i = i
        # 单调性约束
        for k in range(1, len(sub_starts)):
            if sub_starts[k] <= sub_starts[k - 1]:
                sub_starts[k] = round(sub_starts[k - 1] + 0.9, 2)

        # ── 3. 场景瓜分：单场景全吃；双场景 = 定场 1 条 + 细节其余，按字幕起点切分 ──
        if len(scs) == 1:
            sc = scs[0]
            sc["seconds"] = dur
            offset = 0.0
            cue_starts = sub_starts
        else:
            first, second = scs[0], scs[1]
            # 第二场景起点 = 第二条字幕实测起点（定场场景覆盖第一条字幕的时段）
            split = sub_starts[1] if len(sub_starts) > 1 else round(dur * 0.35, 2)
            first["seconds"] = round(max(split, 1.5), 2)
            second["seconds"] = round(max(dur - first["seconds"], 1.5), 2)
            # 双场景段的多余场景（防御，本期不存在）吃零头
            extra_start = first["seconds"] + second["seconds"]
            for extra in scs[2:]:
                extra["seconds"] = 1.5
            cue_starts = sub_starts
            offset_map = [0.0, first["seconds"], extra_start]
        # 注意：双场景段的场景内部字幕再分配：定场 1 条，其余进细节场景
        if len(scs) == 1:
            assign = [(sc, list(range(len(subs))))]
        elif len(scs) == 2:
            assign = [(scs[0], [0]), (scs[1], list(range(1, len(subs))))]
        else:
            assign = [(scs[0], [0]), (scs[1], list(range(1, len(subs))))]
            for extra in scs[2:]:
                assign.append((extra, []))

        for sc, cue_ids in assign:
            if sc.get("cues") is None and cue_ids:
                sc["cues"] = []
            sc["cues"] = []
            for gi in cue_ids:
                sub = subs[gi]
                cue = {"text": sub["text"], "highlight": sub.get("highlight", [])}
                if sub.get("stat"):
                    cue["stat"] = sub["stat"]
                # t 相对所在场景起点
                if len(scs) == 1:
                    t = sub_starts[gi]
                elif sc is scs[0]:
                    t = sub_starts[gi]
                else:
                    t = round(sub_starts[gi] - scs[0]["seconds"], 2)
                cue["t"] = round(max(t, 0.0), 2)
                cue["dur"] = sc["seconds"]
                sc["cues"].append(cue)

    plan["target_seconds"] = round(sum(sc["seconds"] for sc in plan["scenes"]) + 0.2 * (len(plan["scenes"]) - len(script["segments"])), 1)
    script["timing"] = timing
    (EP / "artifacts" / "scene_plan.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    (EP / "artifacts" / "script.zh.json").write_text(
        json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
    total_audio = sum(timing.values()) + 0.3 * (len(timing) - 1)
    print(f"重建完成：场景总长 {sum(sc['seconds'] for sc in plan['scenes']):.1f}s · "
          f"音轨 {total_audio:.1f}s · timing {timing}")


if __name__ == "__main__":
    main()
