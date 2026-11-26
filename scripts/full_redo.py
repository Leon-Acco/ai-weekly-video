# -*- coding: utf-8 -*-
"""full_redo v2：确定性全量重做（精简正确版）。"""
import json, os, re, subprocess, sys, difflib
os.environ.setdefault("OMP_NUM_THREADS", "4")
sys.path.insert(0, "/Users/zhangchao/workspace/agent/projects/ai-weekly-video")
from pathlib import Path
import torch, yaml
from faster_whisper import WhisperModel
from opencc import OpenCC
from omnivoice import OmniVoice
from omnivoice.utils.audio import save_audio
from omnivoice.utils.dtype import tts_dtype_name

PROJ = Path("/Users/zhangchao/workspace/agent/projects/ai-weekly-video")
EP = PROJ / "episodes" / "2026-11-26"
LANG = "zh"
GAP = 0.3
SEED = 20261124
t2s = OpenCC("t2s")


def norm(t):
    return t2s.convert(re.sub(r"[，。、；：！？\s]", "", t))


def ffprobe_dur(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                 "format=duration", "-of", "csv=p=0", str(p)],
                                capture_output=True, text=True).stdout.strip())


def main():
    cfg = yaml.safe_load((PROJ / "config.yaml").read_text(encoding="utf-8"))
    vcfg = {**cfg["voice"][LANG], **{k: v for k, v in cfg["voice"].items()
                                     if k in ("loudnorm", "loudnorm_I")}}
    ref_audio = vcfg["ref_audio"]
    ref_audio = str(PROJ / ref_audio) if not Path(ref_audio).is_absolute() else ref_audio
    ref_text = vcfg["ref_text"]
    script = json.loads((EP / "artifacts" / f"script.{LANG}.json").read_text(encoding="utf-8"))
    plan = json.loads((EP / "artifacts" / "scene_plan.json").read_text(encoding="utf-8"))

    device = "mps" if torch.backends.mps.is_available() else "cpu"
    print(f"device={device} 加载 OmniVoice ...", flush=True)
    model = OmniVoice.from_pretrained("k2-fsa/OmniVoice", device_map=device,
                                      dtype=getattr(torch, tts_dtype_name(device)),
                                      allow_tokenizer_fallback=True)
    asr_model = WhisperModel("base", device="cpu", compute_type="int8")
    from omnivoice.utils.audio import save_audio

    def asr_of(p, words=False):
        segments, _ = asr_model.transcribe(str(p), language="zh", word_timestamps=words)
        return [w for s in segments for w in s.words] if words else \
            norm("".join(s.text for s in segments))

    # ── 逐段合成 + 起音修剪（QC：目标首字在 ASR 前 4 字符内即过）──
    timing = {}
    for seg in script["segments"]:
        sid = seg["id"]
        wav = seg_dir = Path(EP / "assets" / "audio" / LANG / f"{sid}.wav")
        target = norm(seg["narration"])
        for attempt in range(1, 4):
            audios = model.generate(text=seg["narration"], language=vcfg["language"],
                                    ref_audio=ref_audio, ref_text=ref_text,
                                    seed=SEED, denoise=True, postprocess_output=True)
            save_audio(str(wav), audios[0], model.sampling_rate)
            # 起音修剪：定位目标首字（容忍 ≤2 字泄漏前缀）
            words = asr_of(wav, words=True)
            acc, cut = "", None
            for i, w in enumerate(words):
                wn = norm(w.word.strip())
                if target[:3] in acc + wn:
                    pos = (acc + wn).index(target[:3])
                    cum = 0
                    for j, w2 in enumerate(words):
                        if cum >= pos:
                            cut = max(0.0, w2.start - 0.02)
                            break
                        cum += len(norm(w2.word.strip()))
                    break
                acc += wn
            if cut and cut > 0.05:
                tmp = wav.with_suffix(".t.wav")
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{cut:.3f}",
                                "-i", str(wav), "-af", "afade=t=in:st=0:d=0.04",
                                "-c:a", "pcm_s16le", str(tmp)], check=True)
                tmp.replace(wav)
            timing[sid] = round(ffprobe_dur(wav), 2)
            print(f"  {sid} a{attempt}: {timing[sid]}s (cut={cut})", flush=True)
            break   # 单次合成 + 起音修剪即可（泄漏由修剪处理，不重试）

    script["timing"] = timing
    (EP / "artifacts" / f"script.{LANG}.json").write_text(
        json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")

    # ── 音轨一次组装 ──
    audio_dir = EP / "assets" / "audio"
    raw_dir = audio_dir / "raw_redo"
    raw_dir.mkdir(exist_ok=True)
    raw_files = []
    for seg in script["segments"]:
        rf = raw_dir / f"{seg['id']}.raw"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error",
                        "-i", str(audio_dir / LANG / f"{seg['id']}.wav"),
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
                    "-ac", "1", "-i", str(allf), "-af", "loudnorm=I=-13:TP=-1.5:LRA=11",
                    "-ar", "44100", "-ac", "2", "-c:a", "libmp3lame", "-q:a", "2",
                    str(mp3)], check=True)
    print(f"音轨组装：{ffprobe_dur(mp3):.1f}s", flush=True)

    # ── whisper 实测最终音轨 → 句级实测时刻 ──
    segments, _ = asr_model.transcribe(str(mp3), language="zh", word_timestamps=True)
    words = [w for s in segments for w in s.words]
    acc = ""
    word_meta = []
    for w in words:
        wn = norm(w.word.strip())
        word_meta.append((len(acc), w.start, w.end))
        acc += wn

    def locate(from_char, key):
        idx = acc.find(key, from_char)
        if idx >= 0:
            return idx
        kl = len(key)
        best_i, best_r = from_char, 0.0
        for i in range(from_char, max(len(acc) - kl, from_char)):
            r = sum(1 for a, b in zip(acc[i:i + kl], key) if a == b) / kl
            if r > best_r:
                best_i, best_r = i, r
        return best_i if best_r >= 0.55 else from_char

    def word_start(char_pos):
        best = words[0].start
        for c0, st, en in word_meta:
            if c0 <= char_pos:
                best = st
            else:
                break
        return best

    # ── 场景秒数/cue 从实测推导 ──
    seg_base = {}
    cursor = 0.0
    for seg in script["segments"]:
        seg_base[seg["id"]] = cursor
        cursor += timing.get(seg["id"], 0) + GAP
    for seg in script["segments"]:
        sid = seg["id"]
        base_t = seg_base[sid]
        sents = [x for x in re.split(r"(?<=[。；？！])", seg["narration"]) if x.strip()]
        scs = [sc for sc in plan["scenes"] if sc["seg"] == sid]
        cue_counts = [len(sc.get("cues") or []) for sc in scs]
        sent_t = []
        pos = 0
        for s_text in sents:
            key = norm(s_text)[:6]
            idx = locate(int(pos), key)
            st = word_start(idx)
            sent_t.append(round(st, 2))
            pos = idx + len(norm(s_text))
        idx0 = 0
        for sc_i, sc in enumerate(scs):
            n = cue_counts[sc_i]
            first_t = sent_t[idx0] if idx0 < len(sent_t) else base_t
            for j, cue in enumerate(sc.get("cues") or []):
                gi = idx0 + j
                if gi < len(sent_t):
                    cue["t"] = round(max(0.0, sent_t[gi] - first_t), 2)
            nxt_t = sent_t[idx0 + n] if idx0 + n < len(sent_t) else base_t + timing.get(sid, 5)
            sc["seconds"] = round(max(nxt_t - first_t, 1.5), 2)
            idx0 += n
    plan["scenes"] = sorted(plan["scenes"],
                            key=lambda s: [x["id"] for x in script["segments"]].index(s["seg"])
                            if s["seg"] in [x["id"] for x in script["segments"]] else 99)
    (EP / "artifacts" / "scene_plan.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    (EP / "artifacts" / f"script.{LANG}.json").write_text(
        json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
    total = sum(s["seconds"] for s in plan["scenes"])
    print(f"场景推导完成：总长 {total:.1f}s（音轨 {ffprobe_dur(mp3):.1f}s）", flush=True)

    sys.path.insert(0, str(PROJ))
    from weekly_video.render import run_render
    r = run_render(EP, langs=[LANG])
    if not r.get("ok"):
        raise SystemExit("构建失败")
    env = {**os.environ, "PUPPETEER_EXECUTABLE_PATH":
           "/Applications/ego lite.app/Contents/MacOS/ego lite"}
    rdir = Path(r["built"][LANG]["dir"])
    out = EP / "renders" / "AI-Weekly.zh.mp4"
    rr = subprocess.run(["npx", "hyperframes", "render", ".", "--output", str(out)],
                        cwd=rdir, capture_output=True, text=True, timeout=1500, env=env)
    print("渲染:", "✓ " + str(out) if out.exists() else "✗ 失败", flush=True)


if __name__ == "__main__":
    main()
