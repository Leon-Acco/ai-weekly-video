# -*- coding: utf-8 -*-
"""qc_resynth_full：全段克隆配音 + 三重 QC（起句/重复/相似度）+ 多种子重配。

每段最多 4 种子尝试：通过（起句对齐 + 无重复 + 相似度≥0.85）即锁定；
全部未过则保留相似度最高的版本。
"""
import json, os, re, subprocess, sys
os.environ.setdefault("OMP_NUM_THREADS", "4")
sys.path.insert(0, "/Users/zhangchao/workspace/agent/projects/ai-weekly-video")
from pathlib import Path
import difflib
import torch, yaml
from faster_whisper import WhisperModel
from opencc import OpenCC
from omnivoice import OmniVoice
from omnivoice.utils.audio import save_audio
from omnivoice.utils.dtype import tts_dtype_name

PROJ = Path("/Users/zhangchao/workspace/agent/projects/ai-weekly-video")
EP = PROJ / "episodes" / "2026-11-26"
LANG = "zh"
SEEDS = [20261124, 1, 42, 2024]
t2s = OpenCC("t2s")


def norm(t):
    return t2s.convert(re.sub(r"[，。、；：！？\s]", "", t))


def has_repeat(asr, target):
    """检测 ASR 中目标正文是否被重复播报（同一 4+ 字片段出现两次）"""
    if len(asr) <= len(target) * 1.15:
        return False
    for n in range(6, 3, -1):
        for i in range(len(target) - n):
            frag = target[i:i + n]
            if asr.count(frag) >= 2:
                return True
    return False


def main():
    cfg = yaml.safe_load((PROJ / "config.yaml").read_text(encoding="utf-8"))
    vcfg = {**cfg["voice"][LANG], **{k: v for k, v in cfg["voice"].items()
                                     if k in ("loudnorm", "loudnorm_I")}}
    ref_audio = str(PROJ / vcfg["ref_audio"]) if not Path(vcfg["ref_audio"]).is_absolute() \
        else vcfg["ref_audio"]
    ref_text = vcfg["ref_text"]
    script = json.loads((EP / "artifacts" / f"script.{LANG}.json").read_text(encoding="utf-8"))
    timing = script.get("timing", {})

    device = "mps" if torch.backends.mps.is_available() else "cpu"
    print(f"device={device} 加载模型 ...", flush=True)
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

    def verify(wav_path, target_text):
        """三重 QC：起句对齐 + 无重复 + 相似度"""
        segments, _ = whisper.transcribe(str(wav_path), language="zh")
        asr = norm("".join(s.text for s in segments))
        target = norm(target_text)
        starts_ok = asr.startswith(target[:3])
        dup = has_repeat(asr, target)
        ratio = difflib.SequenceMatcher(None, asr, target).ratio()
        return {"ok": starts_ok and not dup and ratio >= 0.85,
                "starts": starts_ok, "dup": dup, "ratio": ratio, "asr": asr[:36]}

    results = {}
    for seg in script["segments"]:
        sid = seg["id"]
        wav = EP / "assets" / "audio" / "zh" / f"{sid}.wav"
        best = None
        for attempt, seed in enumerate(SEEDS):
            synth(seg["narration"], seed, wav)
            qc = verify(wav, seg["narration"])
            print(f"  {sid} seed={seed}: starts={qc['starts']} dup={qc['dup']} "
                  f"ratio={qc['ratio']:.2f}", flush=True)
            if qc["ok"]:
                best = (seed, qc)
                break
            if best is None or qc["ratio"] > best[1]["ratio"]:
                best = (seed, qc)
        seed_used, qc = best
        if not qc["ok"]:
            log_note = f"（保留最高相似度版本 {qc['ratio']:.2f}）"
        else:
            log_note = ""
        print(f"{sid}: seed={seed_used} {'✓' if qc['ok'] else '⚠ ' + log_note}", flush=True)
        results[sid] = {"seed": seed_used, "ok": qc["ok"], "ratio": qc["ratio"]}
        d = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                            "-of", "csv=p=0", str(wav)], capture_output=True, text=True).stdout.strip()
        timing[sid] = round(float(d), 2)

    script["timing"] = timing
    script["voice_seeds"] = {sid: r["seed"] for sid, r in results.items()}
    (EP / "artifacts" / f"script.{LANG}.json").write_text(
        json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")

    # 音轨组装（原始 PCM + 0.3 呼吸 + loudnorm）
    audio_dir = EP / "assets" / "audio"
    raw_dir = audio_dir / "raw_sync"
    raw_dir.mkdir(exist_ok=True)
    segs = [s["id"] for s in script["segments"]]
    raw_files = []
    for sid in segs:
        rf = raw_dir / f"{sid}.raw"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error",
                        "-i", str(audio_dir / "zh" / f"{sid}.wav"),
                        "-f", "s16le", "-ar", "24000", "-ac", "1", str(rf)], check=True)
        raw_files.append(rf)
    gap_raw = raw_dir / "gap.raw"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi",
                    "-i", "anullsrc=r=24000:cl=mono", "-t", "0.3",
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
    d = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", str(mp3)], capture_output=True, text=True).stdout.strip()
    print(f"音轨 → {mp3}（{float(d):.1f}s）", flush=True)
    print("结果:", json.dumps(results, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
