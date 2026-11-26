# -*- coding: utf-8 -*-
"""qc_len_fix：长度校验 + 不达标重配（修复克隆合成截断）。"""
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
t2s = OpenCC("t2s")
SEEDS = [20261124, 1, 42, 2024]


def norm(t):
    return t2s.convert(re.sub(r"[，。、；：！？\s]", "", t))


def ffprobe_dur(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                 "format=duration", "-of", "csv=p=0", str(p)],
                                capture_output=True, text=True).stdout.strip())


def main():
    cfg = yaml.safe_load((PROJ / "config.yaml").read_text(encoding="utf-8"))
    vcfg = cfg["voice"]["zh"]
    ref_audio = vcfg["ref_audio"]
    ref_audio = str(PROJ / ref_audio) if not Path(ref_audio).is_absolute() else ref_audio
    ref_text = vcfg["ref_text"]
    script = json.loads((EP / "artifacts" / f"script.zh.json").read_text(encoding="utf-8"))

    device = "mps" if torch.backends.mps.is_available() else "cpu"
    print(f"device={device} 加载模型 ...", flush=True)
    model = OmniVoice.from_pretrained("k2-fsa/OmniVoice", device_map=device,
                                      dtype=getattr(torch, tts_dtype_name(device)),
                                      allow_tokenizer_fallback=True)
    whisper = WhisperModel("base", device="cpu", compute_type="int8")
    from omnivoice.utils.audio import save_audio

    fixed = {}
    for seg in script["segments"]:
        sid = seg["id"]
        wav = EP / "assets" / "audio" / "zh" / f"{sid}.wav"
        target = norm(seg["narration"])
        # 现状检查
        segments, _ = whisper.transcribe(str(wav), language="zh")
        asr = norm("".join(s.text for s in segments))
        len_ratio = len(asr) / max(len(target), 1)
        if 0.82 <= len_ratio <= 1.4:
            print(f"{sid}: 现状 OK ({len_ratio:.2f})，跳过", flush=True)
            continue
        print(f"{sid}: 现状异常 ({len_ratio:.2f}) → 重配", flush=True)
        best = None
        for seed in SEEDS:
            audios = model.generate(text=seg["narration"], language="chinese",
                                    ref_audio=ref_audio, ref_text=ref_text,
                                    seed=seed, denoise=True, postprocess_output=True)
            save_audio(str(wav), audios[0], model.sampling_rate)
            segments, _ = whisper.transcribe(str(wav), language="zh")
            asr = norm("".join(s.text for s in segments))
            len_ratio = len(asr) / max(len(target), 1)
            starts = asr.startswith(target[:3]) or target[:3] in asr[:6]
            score = min(len_ratio, 1 / len_ratio) * (1.2 if starts else 1.0)
            print(f"  seed {seed}: len比={len_ratio:.2f} starts={starts} score={score:.2f}", flush=True)
            if 0.85 <= len_ratio <= 1.4 and starts:
                best = ("clean", seed)
                break
            if best is None or score > best[0]:
                best = (score, seed)
        if best and best[0] != "clean":
            # 保留最优 seed 版本
            audios = model.generate(text=seg["narration"], language="chinese",
                                    ref_audio=ref_audio, ref_text=ref_text,
                                    seed=best[1], denoise=True, postprocess_output=True)
            save_audio(str(wav), audios[0], model.sampling_rate)
        d = ffprobe_dur(wav)
        script["timing"][sid] = round(d, 2)
        fixed[sid] = {"len": round(len_ratio, 2), "seed": best[1] if best else None}
    script["timing"] = script.get("timing", {})
    (EP / "artifacts" / f"script.zh.json").write_text(
        json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
    print("长度修复完成:", json.dumps(fixed, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
