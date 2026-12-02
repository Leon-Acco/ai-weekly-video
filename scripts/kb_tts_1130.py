# -*- coding: utf-8 -*-
"""kb_tts_1130：AI 知识系列配音（克隆声源，全系列统一音色）。

用户定版（2026-11-30 二次确认）：instruct 声线与系列克隆音色不一致，改回克隆声源
（config voice.zh：ref_narrator.wav + ref_text，与周报系列同一声源）。
QC 逐字校验自动裁起音泄漏；连续 3 次不过 QC 才中止。
合成后用 PCM 物理拼接重建 narration 音轨（绕开 concat demuxer 时长 bug，踩坑 #12）。
"""
import json, subprocess, sys
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ))
EP = PROJ / "knowledge" / "2026-11-30-rag-kb"
GAP = 0.4


def main():
    import torch, yaml
    from omnivoice import OmniVoice
    from omnivoice.utils.audio import save_audio
    from omnivoice.utils.dtype import tts_dtype_name
    from weekly_video.tts import synth_segment, probe_duration

    cfg = yaml.safe_load((PROJ / "config.yaml").read_text(encoding="utf-8"))
    # 克隆模式：与周报系列同一声源（ref_audio + ref_text），保证全系列音色统一
    vcfg = {**cfg["voice"]["zh"], **{k: v for k, v in cfg["voice"].items()
                                     if k in ("seed", "loudnorm", "loudnorm_I")}}
    assert vcfg.get("ref_audio"), "克隆声源未配置（voice.zh.ref_audio）"

    script = json.loads((EP / "artifacts" / "script.zh.json").read_text(encoding="utf-8"))
    seg_dir = EP / "assets" / "audio" / "zh"
    seg_dir.mkdir(parents=True, exist_ok=True)

    device = "mps" if torch.backends.mps.is_available() else "cpu"
    print(f"device={device} 加载 OmniVoice（instruct 模式）...", flush=True)
    model = OmniVoice.from_pretrained("k2-fsa/OmniVoice", device_map=device,
                                      dtype=getattr(torch, tts_dtype_name(device)),
                                      allow_tokenizer_fallback=True)

    for seg in script["segments"]:
        sid, wav = seg["id"], seg_dir / f"{seg['id']}.wav"
        ok = False
        for attempt in range(3):
            ok = synth_segment(seg["narration"], vcfg, wav, model)
            if ok:
                break
            print(f"  [{sid}] 第 {attempt + 1} 次未过 QC，重配 ...", flush=True)
        if not ok:
            raise SystemExit(f"{sid} 连续 3 次未过 QC，中止人工介入")
        print(f"  [{sid}] {probe_duration(wav):.1f}s ✓", flush=True)

    # PCM 物理拼接（禁 concat demuxer）+ loudnorm → narration.zh.mp3
    raw_dir = EP / "assets" / "audio" / "raw_k"
    raw_dir.mkdir(exist_ok=True)
    gap = raw_dir / "gap.raw"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi",
                    "-i", "anullsrc=r=24000:cl=mono", "-t", f"{GAP}",
                    "-f", "s16le", str(gap)], check=True)
    allf = raw_dir / "all.raw"
    with open(allf, "wb") as o:
        for i, seg in enumerate(script["segments"]):
            rf = raw_dir / f"{seg['id']}.raw"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(seg_dir / f"{seg['id']}.wav"),
                            "-af", "adeclick,afade=t=in:st=0:d=0.03",
                            "-f", "s16le", "-ar", "24000", "-ac", "1", str(rf)], check=True)
            o.write(rf.read_bytes())
            if i < len(script["segments"]) - 1:
                o.write(gap.read_bytes())
    mp3 = EP / "assets" / "audio" / "narration.zh.mp3"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", "24000", "-ac", "1",
                    "-i", str(allf), "-af", "loudnorm=I=-13:TP=-1.5:LRA=11",
                    "-ar", "44100", "-ac", "2", "-c:a", "libmp3lame", "-q:a", "2", str(mp3)], check=True)
    print(f"音轨重建完成：{probe_duration(mp3):.1f}s", flush=True)


if __name__ == "__main__":
    main()
