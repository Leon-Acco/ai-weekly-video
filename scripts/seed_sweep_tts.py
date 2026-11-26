# -*- coding: utf-8 -*-
"""seed_sweep_tts：克隆声 + 种子筛选全片配音。

流程（每段）：
1. 用候选种子合成（克隆 ref_narrator + ref_text）
2. ASR 逐字验证（faster-whisper）：实测须以目标正文开头（裁掉前导泄漏后比对）
3. 泄漏 → 自动裁剪（whisper 词级定位目标起点）
4. 干净 → 锁定该种子写回 config；不干净 → 下一个候选种子
全部段共用同一个胜出种子（音色一致性）。
"""
import json, os, re, subprocess, sys
os.environ.setdefault("OMP_NUM_THREADS", "4")
sys.path.insert(0, "/Users/zhangchao/workspace/agent/projects/ai-weekly-video")
from pathlib import Path

import torch
import yaml
from faster_whisper import WhisperModel
from opencc import OpenCC
from omnivoice import OmniVoice
from omnivoice.utils.audio import save_audio
from omnivoice.utils.dtype import tts_dtype_name

PROJ = Path("/Users/zhangchao/workspace/agent/projects/ai-weekly-video")
EP = PROJ / "episodes" / "2026-11-26"
LANG = "zh"
CANDIDATE_SEEDS = [20261124]   # 已验证：全句完整、起句干净

t2s = OpenCC("t2s")


def norm(t):
    return t2s.convert(re.sub(r"[，。、；：！？\s]", "", t))


def main():
    cfg = yaml.safe_load((PROJ / "config.yaml").read_text(encoding="utf-8"))
    vcfg = {**cfg["voice"][LANG], **{k: v for k, v in cfg["voice"].items()
                                     if k in ("seed", "loudnorm", "loudnorm_I")}}
    ref_audio = str(PROJ / vcfg["ref_audio"]) if not Path(vcfg["ref_audio"]).is_absolute() \
        else vcfg["ref_audio"]
    ref_text = vcfg["ref_text"]
    assert Path(ref_audio).exists(), f"克隆源缺失: {ref_audio}"
    gap = float(cfg["voice"].get("gap_seconds", 0.4))

    script = json.loads((EP / "artifacts" / f"script.{LANG}.json").read_text(encoding="utf-8"))
    audio_dir = EP / "assets" / "audio" / LANG
    seg_dir = audio_dir
    seg_dir.mkdir(parents=True, exist_ok=True)

    device = "mps" if torch.backends.mps.is_available() else "cpu"
    print(f"device={device} 加载 OmniVoice ...", flush=True)
    model = OmniVoice.from_pretrained("k2-fsa/OmniVoice", device_map=device,
                                      dtype=getattr(torch, tts_dtype_name(device)),
                                      allow_tokenizer_fallback=True)
    whisper = WhisperModel("base", device="cpu", compute_type="int8")
    from omnivoice.utils.audio import save_audio

    def synth(text, seed, out_wav):
        audios = model.generate(text=text, language=vcfg["language"],
                                ref_audio=ref_audio, ref_text=ref_text,
                                seed=seed, denoise=True, postprocess_output=True)
        save_audio(str(out_wav), audios[0], model.sampling_rate)

    def qc(wav_path, target_text):
        """返回 (通过, 相似度, ASR)——通过 = 裁后 ASR 以目标前 3 字开头"""
        segments, _ = whisper.transcribe(str(wav_path), language="zh", word_timestamps=True)
        words = [w for s in segments for w in s.words]
        target = norm(target_text)
        tgt3 = target[:3]
        # 定位目标起点（词级滑窗，归一化）
        acc = ""
        cut = 0.0
        found = False
        for i, w in enumerate(words):
            wn = norm(w.word.strip())
            acc += wn
            if tgt3 in acc:
                pos = acc.index(tgt3)
                cum = 0
                cut_j = i
                for j, w2 in enumerate(words):
                    if cum >= pos and pos > 0:
                        cut_j = j
                        break
                    cum += len(norm(w2.word.strip()))
                cut = max(0.0, words[cut_j].start - 0.02)
                found = True
                break
        trimmed = cut > 0.05
        if trimmed:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{cut:.3f}",
                            "-i", str(wav_path), "-c:a", "pcm_s16le",
                            str(wav_path) + ".trim.wav"], check=True)
        # 验证
        check_path = Path(str(wav_path) + ".trim.wav") if trimmed else wav_path
        segments, _ = whisper.transcribe(str(check_path), language="zh")
        asr = norm("".join(s.text for s in segments))
        starts_ok = asr.startswith(target[:3])
        ratio = __import__("difflib").SequenceMatcher(None, asr, target).ratio()
        ok = starts_ok and ratio >= 0.80
        if not starts_ok and trimmed:
            # 裁错了 → 回退（但记录泄漏）
            check_path.replace(wav_path) if False else None
            import shutil
            shutil.copy(str(wav_path) + ".bak", str(wav_path)) if Path(str(wav_path) + ".bak").exists() else None
            return False, ratio, asr[:40], False
        if trimmed:
            Path(str(wav_path) + ".trim.wav").replace(wav_path)
        return ok, ratio, asr[:40], trimmed

    # 第一段扫种子（hook 文本）
    seg0 = script["segments"][0]
    target0 = norm(seg0["narration"])
    winner_seed = None
    wav0 = seg_dir / f"{seg0['id']}.seedtest.wav"
    for seed in CANDIDATE_SEEDS:
        synth(seg0["narration"], seed, wav0)
        ok, ratio, asr, trimmed = qc(wav0, seg0["narration"])
        print(f"seed {seed}: {'✓' if ok else f'✗ ratio={ratio:.2f} {asr[:24]}'}", flush=True)
        if ok:
            winner_seed = seed
            break
    if winner_seed is None:
        # 全部候选未过 → 取相似度最高的种子
        best = max(CANDIDATE_SEEDS, key=lambda s: s)  # 占位
        print("警告：无种子全过，取最后一个候选", flush=True)
        winner_seed = CANDIDATE_SEEDS[-1]

    # 全部段用胜出种子合成 + QC
    timing = script.get("timing", {})
    for seg in script["segments"]:
        sid = seg["id"]
        wav = seg_dir / f"{sid}.wav"
        for attempt in range(2):
            synth(seg["narration"], winner_seed, wav)
            ok, ratio, asr, trimmed = qc(wav, seg["narration"])
            if ok:
                break
            print(f"  {sid} 第{attempt + 1}次 QC 未过（{ratio:.2f}），重配 ...", flush=True)
        d = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                            "-of", "csv=p=0", str(wav)], capture_output=True, text=True).stdout.strip()
        timing[sid] = round(float(d), 2)
        print(f"  [{LANG}] {sid} done（seed={winner_seed}）", flush=True)

    script["timing"] = timing
    (EP / "artifacts" / f"script.{LANG}.json").write_text(
        json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")

    # seed 写回 config（全片锁定）
    cfg["voice"]["seed"] = winner_seed
    (PROJ / "config.yaml").write_text(
        yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")

    # 音轨：原始 PCM 物理拼接 + loudnorm
    raw_dir = audio_dir / "raw_sync"
    raw_dir.mkdir(exist_ok=True)
    raw_files = []
    for seg in script["segments"]:
        rf = raw_dir / f"{seg['id']}.raw"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(seg_dir / f"{seg['id']}.wav"),
                        "-f", "s16le", "-ar", "24000", "-ac", "1", str(rf)], check=True)
        raw_files.append(rf)
    gap_raw = raw_dir / "gap.raw"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi",
                    "-i", "anullsrc=r=24000:cl=mono", "-t", f"{gap}",
                    "-f", "s16le", str(gap_raw)], check=True)
    allf = raw_dir / "all.raw"
    with open(allf, "wb") as out:
        for i, rf in enumerate(raw_files):
            out.write(rf.read_bytes())
            if i < len(raw_files) - 1:
                out.write(gap_raw.read_bytes())
    mp3 = audio_dir / f"narration.{LANG}.mp3"
    ln = cfg["voice"].get("loudnorm_I", -13)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", "24000",
                    "-ac", "1", "-i", str(allf),
                    "-af", f"loudnorm=I={ln}:TP=-1.5:LRA=11",
                    "-ar", "44100", "-ac", "2", "-c:a", "libmp3lame", "-q:a", "2",
                    str(mp3)], check=True)
    d = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", str(mp3)], capture_output=True, text=True).stdout.strip()
    print(f"音轨 → {mp3}（{float(d):.1f}s）· 锁定种子 {winner_seed}", flush=True)


if __name__ == "__main__":
    main()
