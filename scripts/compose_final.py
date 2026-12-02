# -*- coding: utf-8 -*-
"""compose_final：单遍确定性作曲器（替代所有多遍补丁）。

单一事实源 = 音频。一遍完成：
1. ffprobe 每段 WAV 实测时长（音频真值）
2. 原始 PCM 拼接 narration.mp3（一次组装，此后不再重建）
3. whisper 转写最终音轨 → 每句实测发声时刻（绝对时间轴）
4. 场景秒数/cue 全部从实测推导（段 span = WAV 时长；cue = 句起点 - 场景起点）
5. 重建 HTML → 渲染

数学保证：场景 i 的音频区间 = [Σ(wav+gap)ᵢ₋₁, +wavᵢ]，场景秒数 = 该区间，
cue t = 句实测起点 − 场景起点。声画字幕由构造即同步，无累积误差。
"""
import json, os, re, subprocess, sys
os.environ.setdefault("OMP_NUM_THREADS", "4")
sys.path.insert(0, "/Users/zhangchao/workspace/agent/projects/ai-weekly-video")
from pathlib import Path
from faster_whisper import WhisperModel
from opencc import OpenCC

PROJ = Path("/Users/zhangchao/workspace/agent/projects/ai-weekly-video")
EP = PROJ / "episodes" / "2026-11-26"
LANG = "zh"
GAP = 0.3
t2s = OpenCC("t2s")


def norm(t):
    return t2s.convert(re.sub(r"[，。、；：！？\s]", "", t))


def ffprobe_dur(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                 "-of", "csv=p=0", str(p)], capture_output=True,
                                text=True).stdout.strip())


def main():
    script = json.loads((EP / "artifacts" / f"script.{LANG}.json").read_text(encoding="utf-8"))
    plan = json.loads((EP / "artifacts" / "scene_plan.json").read_text(encoding="utf-8"))
    audio_dir = EP / "assets" / "audio"
    seg_dir = audio_dir / LANG
    raw_dir = audio_dir / "raw_sync"
    raw_dir.mkdir(exist_ok=True)

    # ── 1. 音频真值：每段 WAV 实测时长 ──
    wav_dur = {}
    for seg in script["segments"]:
        sid = seg["id"]
        wav_dur[sid] = ffprobe_dur(seg_dir / f"{sid}.wav")

    # ── 2. 组装音轨（一次）──
    raw_files = []
    for seg in script["segments"]:
        rf = raw_dir / f"{seg['id']}.raw"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error",
                        "-i", str(seg_dir / f"{seg['id']}.wav"),
                        "-af", "adeclick,afade=t=in:st=0:d=0.03",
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
                    "-af", "loudnorm=I=-13:TP=-1.5:LRA=11",
                    "-ar", "44100", "-ac", "2", "-c:a", "libmp3lame", "-q:a", "2",
                    str(mp3)], check=True)
    mp3_dur = ffprobe_dur(mp3)
    print(f"音轨组装（一次）：{mp3_dur:.1f}s", flush=True)

    # ── 3. whisper 实测最终音轨（绝对时间轴）──
    model = WhisperModel("base", device="cpu", compute_type="int8")
    segments, _ = model.transcribe(str(mp3), language="zh", word_timestamps=True)
    words = [w for s in segments for w in s.words]
    print(f"音轨实测：{len(words)} 词 · {words[-1].end:.1f}s", flush=True)
    t2s = OpenCC("t2s")

    def norm(t):
        return t2s.convert(re.sub(r"[，。、；：！？\s]", "", t))

    acc = ""
    word_meta = []
    for w in words:
        wn = norm(w.word.strip())
        word_meta.append((len(acc), w.start, w.end))
        acc += wn

    def locate(from_pos, key):
        idx = acc.find(key, from_pos)
        if idx >= 0:
            return idx
        kl = len(key)
        best_i, best_r = from_pos, 0.0
        for i in range(from_pos, max(len(acc) - kl, from_pos)):
            seg = acc[i:i + kl]
            r = sum(1 for a, b in zip(seg, key) if a == b) / kl
            if r > best_r:
                best_i, best_r = i, r
        return best_i if best_r >= 0.55 else from_pos

    def word_start(char_pos):
        best = words[0].start
        for sc, st, en in word_meta:
            if sc <= char_pos:
                best = st
            else:
                break
        return best

    # ── 4. 每段在音轨中的基准位置（WAV 时长 + GAP 累积，确定性）──
    seg_base = {}
    cursor = 0.0
    for seg in script["segments"]:
        seg_base[seg["id"]] = cursor
        cursor += wav_dur[seg["id"]] + GAP

    # ── 5. 推导场景秒数与 cue（全部从实测）──
    for seg in script["segments"]:
        sid = seg["id"]
        base = seg_base[sid]
        sents = [x for x in re.split(r"(?<=[。；？！])", seg["narration"]) if x.strip()]
        scs = [sc for sc in plan["scenes"] if sc["seg"] == sid]
        cue_counts = [len(sc.get("cues") or []) for sc in scs]
        total_cues = sum(cue_counts)
        sents_for_scenes = sents[:total_cues] if total_cues <= len(sents) else \
            sents + [""] * (total_cues - len(sents))
        # 每句实测起点（绝对）
        # 重建该段在音轨中的归一化词流（按段 base 时间过滤）
        seg_words = [(c0, st, en, norm(w.word.strip()))
                     for (c0, st, en) in word_meta
                     if base - 0.5 <= st <= base + wav_dur[sid] + 1.0]
        seg_acc = ""
        seg_map = []
        for c0, st, en, wn in seg_words:
            seg_map.append((len(seg_acc), st, en))
            seg_acc += wn
        # 段内字符流定位每句
        pos_in_seg = 0
        sent_times = []
        for s_text in sents:
            key = norm(s_text)[:6]
            idx = seg_acc.find(key, pos_in_seg)
            if idx < 0:
                idx = pos_in_seg
            st = None
            for c0, st_w, en_w in seg_map:
                if c0 <= idx < c0 + len(wn) or c0 == idx:
                    st = st_w
                    break
            if st is None:
                st = seg_map[-1][1] if seg_map else base
            sent_times.append((idx, st))
            pos_in_seg = idx + len(key)
        # 场景秒数与 cue（按场景瓜分句子）
        # 边界语义（2026-11-27 修复）：场景区间必须铺满该段音频 [base, base+wav_dur]，
        # 否则音频尾句悬空、视频比音轨短。首场景起点=base（段音频起点），
        # 中间场景起点=该场景首句实测起点，末场景终点=段音频终点。
        idx0 = 0
        bounds = []
        for sc_i, sc in enumerate(scs):
            n = cue_counts[sc_i]
            if idx0 < len(sent_times):
                bounds.append(sent_times[idx0][1])
            else:
                bounds.append(base + sc_i * 2.0)
            idx0 += n
        spans = []
        for sc_i in range(len(scs)):
            start = base if sc_i == 0 else bounds[sc_i]
            end = bounds[sc_i + 1] if sc_i + 1 < len(scs) else base + wav_dur[sid]
            spans.append(max(end - start, 1.2))
        # whisper 时间戳前压会触发下限钳制产生冗余；段内按比例回缩，
        # 保证 Σ场景秒 = WAV 时长（声画零漂移，片尾 outro 不被截断）
        tot = sum(spans)
        if tot > wav_dur[sid] and tot > 0:
            k = wav_dur[sid] / tot
            spans = [s * k for s in spans]
        starts = []
        acc = base
        for s in spans:
            starts.append(acc)
            acc += s
        for sc_i, sc in enumerate(scs):
            for j, cue in enumerate(sc.get("cues") or []):
                gi = sum(cue_counts[:sc_i]) + j
                if gi < len(sent_times):
                    cue["t"] = round(max(0.0, sent_times[gi][1] - starts[sc_i]), 2)
            sc["seconds"] = round(spans[sc_i], 2)

    (EP / "artifacts" / "scene_plan.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    (EP / "artifacts" / f"script.{LANG}.json").write_text(
        json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
    total = sum(s["seconds"] for s in plan["scenes"])
    print(f"场景推导完成：总长 {total:.1f}s（音轨 {mp3_dur:.1f}s）", flush=True)

    # ── 6. 重建 HTML ──
    sys.path.insert(0, str(PROJ))
    from weekly_video.render import run_render
    r = run_render(EP, langs=[LANG])
    if not r.get("ok"):
        raise SystemExit("HTML 构建/lint/check 失败")
    print(f"HTML 重建：{r['built'][LANG]['seconds']}s · lint/check ✓", flush=True)


if __name__ == "__main__":
    main()
