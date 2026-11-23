# -*- coding: utf-8 -*-
"""② 配音：OmniVoice voice design → 分段合成 → 拼接旁白音轨。

复用已验证的本地管线（VoiceStudio 仓库 + HF 本地缓存 + MPS）。
稳定性设计：单段失败重试 1 次，仍失败以静音占位（时长按字数估算），
并标记 tts_fallback=true，不阻塞流水线。
"""
from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("tts")

# 必须先于 torch/omnivoice 导入前设置的运行环境
os.environ.setdefault("OMP_NUM_THREADS", "4")

CFG = None


def _load_cfg():
    global CFG
    import yaml
    if CFG is None:
        p = Path(__file__).resolve().parent.parent / "config.yaml"
        CFG = yaml.safe_load(p.read_text(encoding="utf-8"))
    return CFG


def probe_duration(path: Path) -> float:
    """ffprobe 查音频时长（秒）"""
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return float(out)


def synth_segment(text: str, instruct: str, speed: float, out_wav: Path, model) -> bool:
    """合成单段。返回是否成功。"""
    try:
        audios = model.generate(text=text, instruct=instruct, speed=speed,
                                denoise=True, postprocess_output=True)
        from omnivoice.utils.audio import save_audio
        save_audio(str(out_wav), audios[0], model.sampling_rate)
        return True
    except Exception as e:  # noqa: BLE001
        log.error(f"合成失败({text[:24]}...): {e}")
        return False


def silence_wav(out_wav: Path, seconds: float, sr: int = 24000) -> None:
    """生成静音占位音频（降级用）"""
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi",
         "-i", f"anullsrc=r={sr}:cl=mono", "-t", f"{seconds:.2f}",
         "-c:a", "pcm_s16le", str(out_wav)],
        check=True,
    )


def run(out_dir: Path, force: bool = False) -> dict:
    """主入口：读 script.json → 逐段合成 → 拼接 narration.mp3 → 回写 timing"""
    cfg = _load_cfg()
    script_path = out_dir / "script.json"
    script = json.loads(script_path.read_text(encoding="utf-8"))
    audio_dir = out_dir / "audio"
    audio_dir.mkdir(exist_ok=True)

    segments = [script["hook"], script["overview"], *script["items"],
                script["opinion"], script["outro"]]
    vcfg = cfg["voice"]
    todo = [s for s in segments if force or not (audio_dir / f"{s['id']}.wav").exists()]
    if not todo:
        log.info("全部段落已有音频，跳过（--force 重配）")
    else:
        import torch
        from omnivoice import OmniVoice
        from omnivoice.utils.dtype import tts_dtype_name

        device = "mps" if torch.backends.mps.is_available() else "cpu"
        log.info(f"device={device}，加载 OmniVoice ...")
        model = OmniVoice.from_pretrained(
            "k2-fsa/OmniVoice", device_map=device,
            dtype=getattr(torch, tts_dtype_name(device)),
            allow_tokenizer_fallback=True,
        )
        for seg in todo:
            wav = audio_dir / f"{seg['id']}.wav"
            ok = synth_segment(seg["narration"], vcfg["instruct"],
                               float(vcfg.get("speed", 1.0)), wav, model)
            if not ok:  # 重试一次
                log.warning(f"{seg['id']} 重试 ...")
                ok = synth_segment(seg["narration"], vcfg["instruct"],
                                   float(vcfg.get("speed", 1.0)), wav, model)
            if not ok:  # 静音占位，按 4.2 字/秒估时长
                est = max(2.0, len(seg["narration"]) / 4.2)
                silence_wav(wav, est, model.sampling_rate)
                seg["tts_fallback"] = True
            log.info(f"  {seg['id']} done")

    # 时长回写 + 拼接（段间 gap）
    gap = float(vcfg.get("gap_seconds", 0.5))
    timing = {}
    for seg in segments:
        wav = audio_dir / f"{seg['id']}.wav"
        timing[seg["id"]] = round(probe_duration(wav), 2)
    script["timing"] = timing
    script_path.write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")

    # 拼接清单：open gap n01 gap ... close（末段后不加 gap）
    lst = audio_dir / "concat.txt"
    lines = []
    for i, seg in enumerate(segments):
        lines.append(f"file '{seg['id']}.wav'")
        if i < len(segments) - 1:
            lines.append("file 'gap.wav'")
    lst.write_text("\n".join(lines), encoding="utf-8")
    gap_wav = audio_dir / "gap.wav"
    first_wav = audio_dir / f"{segments[0]['id']}.wav"
    sr_probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0",
         "-show_entries", "stream=sample_rate", "-of", "csv=p=0",
         str(first_wav)], capture_output=True, text=True, check=True)
    silence_wav(gap_wav, gap, int(sr_probe.stdout.strip()))

    mp3 = out_dir / "narration.mp3"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
         "-i", str(lst), "-ar", "44100", "-b:a", "128k", str(mp3)],
        check=True, cwd=audio_dir,
    )
    total = probe_duration(mp3)
    log.info(f"旁白音轨 → {mp3}（{total:.1f} 秒）")
    return {"narration": str(mp3), "total_seconds": round(total, 1),
            "timing": timing}


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("output/latest")
    print(run(out))
