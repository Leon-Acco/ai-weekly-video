# -*- coding: utf-8 -*-
"""resmooth_tts_1127：可疑段配音重配（用户 compose 门审片意见：少部分播报不顺畅）。

对 audio_qc_1127 标记的 9 个可疑段，每段用 3 个候选种子重合成（克隆音色不变），
综合评分（whisper 相似度为主，静音空洞/复读重罚）取最优；
只有优于原音频才替换，否则保留原 WAV。产出 resmooth_report.json。
"""
import json, re, subprocess, difflib, sys
from pathlib import Path
from opencc import OpenCC

PROJ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ))
EP = PROJ / "episodes" / "2026-11-26"
AUDIO = EP / "assets" / "audio" / "zh"
CANDIDATE_SEEDS = [20261125, 20261127, 20260901]
MARGIN = 0.02  # 替换门槛：新评分须比原音频高这么多

t2s = OpenCC("t2s")


def norm(t: str) -> str:
    return t2s.convert(re.sub(r"[，。、；：！？\s—…·（）]", "", t))


def score_wav(wav: Path, tgt: str, whisper) -> dict:
    """综合评分：相似度 − 0.15×长静音数 − 0.15×复读数"""
    texts, _ = whisper.transcribe(str(wav), language="zh", word_timestamps=True)
    words = [w for s in texts for w in s.words]
    asr = norm("".join(w.word for w in words))
    ratio = difflib.SequenceMatcher(None, asr, tgt).ratio() if tgt else 1.0
    seq = [norm(w.word) for w in words if norm(w.word)]
    dup = sum(1 for i in range(len(seq) - 1) if seq[i] and seq[i] == seq[i + 1])
    import numpy as np
    r = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(wav),
                        "-f", "s16le", "-ar", "16000", "-ac", "1", "-"],
                       capture_output=True, check=True)
    a = np.frombuffer(r.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    win = 800
    n = len(a) // win
    rms = np.sqrt((a[:n * win].reshape(n, win) ** 2).mean(axis=1))
    quiet = rms < 0.012
    gaps, start = 0, None
    for i, q in enumerate(quiet):
        if q and start is None:
            start = i
        elif not q and start is not None:
            if start * 0.05 > 0.5 and (n - i) * 0.05 > 0.5 and (i - start) * 0.05 >= 0.7:
                gaps += 1
            start = None
    score = ratio - 0.15 * gaps - 0.15 * dup
    return {"score": round(score, 3), "ratio": round(ratio, 3),
            "gaps": gaps, "dup": dup}


def main():
    import torch, yaml
    from omnivoice import OmniVoice
    from omnivoice.utils.audio import save_audio
    from omnivoice.utils.dtype import tts_dtype_name
    from faster_whisper import WhisperModel

    cfg = yaml.safe_load((PROJ / "config.yaml").read_text(encoding="utf-8"))
    vcfg = {**cfg["voice"]["zh"], **{k: v for k, v in cfg["voice"].items()
                                     if k in ("seed", "loudnorm", "loudnorm_I")}}
    ref_audio = str(PROJ / vcfg["ref_audio"]) if not Path(vcfg["ref_audio"]).is_absolute() \
        else vcfg["ref_audio"]
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    print(f"device={device} 加载 OmniVoice ...", flush=True)
    model = OmniVoice.from_pretrained("k2-fsa/OmniVoice", device_map=device,
                                      dtype=getattr(torch, tts_dtype_name(device)),
                                      allow_tokenizer_fallback=True)
    whisper = WhisperModel("base", device="cpu", compute_type="int8")

    script = json.loads((EP / "artifacts" / "script.zh.json").read_text(encoding="utf-8"))
    targets = sys.argv[1].split(",") if len(sys.argv) > 1 else \
        ["s5", "s3", "s2", "s6", "s7", "sec-papers", "sec-oss", "s4", "hook"]
    report = []
    for seg in script["segments"]:
        sid = seg["id"]
        if sid not in targets:
            continue
        wav = AUDIO / f"{sid}.wav"
        if not wav.exists():
            continue
        tgt = norm(seg["narration"])
        base = score_wav(wav, tgt, whisper)
        print(f"[{sid}] 原音频 score={base['score']} ratio={base['ratio']} "
              f"gaps={base['gaps']} dup={base['dup']}", flush=True)
        best = None
        for seed in CANDIDATE_SEEDS:
            cand = AUDIO / f"{sid}.cand{seed}.wav"
            try:
                audios = model.generate(text=seg["narration"], language=vcfg["language"],
                                        ref_audio=ref_audio, ref_text=vcfg["ref_text"],
                                        speed=float(vcfg.get("speed", 1.05)),
                                        seed=seed, denoise=True, postprocess_output=True)
                save_audio(str(cand), audios[0], model.sampling_rate)
                sc = score_wav(cand, tgt, whisper)
                print(f"  seed {seed}: score={sc['score']} ratio={sc['ratio']} "
                      f"gaps={sc['gaps']} dup={sc['dup']}", flush=True)
                if sc["score"] > base["score"] + MARGIN and (best is None or sc["score"] > best[1]["score"]):
                    best = (cand, sc, seed)
            except Exception as e:  # noqa: BLE001
                print(f"  seed {seed} 失败: {e}", flush=True)
        entry = {"id": sid, "base": base, "replaced": False}
        if best:
            bak = AUDIO / f"{sid}.pre_resmooth.wav"
            subprocess.run(["cp", str(wav), str(bak)], check=True)
            subprocess.run(["mv", str(best[0]), str(wav)], check=True)
            entry.update(replaced=True, seed=best[2], new=best[1])
            print(f"  ✓ 替换 ← seed {best[2]}", flush=True)
        else:
            for seed in CANDIDATE_SEEDS:
                (AUDIO / f"{sid}.cand{seed}.wav").unlink(missing_ok=True)
            print("  保留原音频", flush=True)
        report.append(entry)
    (EP / "artifacts" / "resmooth_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"完成：替换 {sum(r['replaced'] for r in report)}/{len(report)}", flush=True)


if __name__ == "__main__":
    main()
