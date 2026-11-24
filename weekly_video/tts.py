# -*- coding: utf-8 -*-
"""tts：OmniVoice 双语配音（zh/en）。

读 artifacts/script.{zh,en}.json → 分段合成 assets/audio/{lang}/{id}.wav
→ 拼接 assets/audio/narration.{lang}.mp3 → 时长回写 script 的 timing 字段。

稳定性设计（沿用 v1 已验证策略）：单段失败重试 1 次，仍失败以静音占位
（时长按语言估速：zh 4.2 字/秒，en 2.4 词/秒），标记 tts_fallback=true，不阻塞流水线。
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

PROJ_ROOT = Path(__file__).resolve().parent.parent

# 语言估速（静音占位时长估算用）
EST_RATE = {"zh": 4.2, "en": 2.4}   # zh: 字/秒；en: 词/秒


def _load_cfg() -> dict:
    import yaml
    with open(PROJ_ROOT / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def probe_duration(path: Path) -> float:
    """ffprobe 查音频时长（秒）"""
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return float(out)


def _est_seconds(text: str, lang: str) -> float:
    """无 TTS 时按字/词数估时长（静音占位）"""
    if lang == "zh":
        n = len(text)
    else:
        n = len(text.split())
    return max(2.0, n / EST_RATE[lang])


def synth_segment(text: str, voice_cfg: dict, out_wav: Path, model) -> bool:
    """合成单段。返回是否成功。"""
    try:
        # 克隆模式优先（ref_audio + ref_text → 音色完全一致），否则走 instruct+seed
        ref_audio = voice_cfg.get("ref_audio")
        if ref_audio and Path(ref_audio).exists():
            audios = model.generate(
                text=text, language=voice_cfg.get("language"),
                ref_audio=ref_audio, ref_text=voice_cfg.get("ref_text"),
                denoise=True, postprocess_output=True)
        else:
            audios = model.generate(
                text=text, instruct=voice_cfg["instruct"],
                speed=float(voice_cfg.get("speed", 1.0)),
                language=voice_cfg.get("language"),
                seed=int(voice_cfg.get("seed", 20261124)),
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


def _tts_one_language(lang: str, script: dict, audio_dir: Path, vcfg: dict,
                      gap: float, force: bool, model) -> tuple[dict, list[str]]:
    """单语言配音：逐段合成 + 时长回写 + 拼接。返回 (timing, fallback 段列表)"""
    segments = script["segments"]
    seg_dir = audio_dir / lang
    seg_dir.mkdir(parents=True, exist_ok=True)

    fallback = []
    todo = [s for s in segments if force or not (seg_dir / f"{s['id']}.wav").exists()]
    if not todo:
        log.info(f"[{lang}] 全部段落已有音频，跳过")
    for seg in todo:
        wav = seg_dir / f"{seg['id']}.wav"
        ok = synth_segment(seg["narration"], vcfg, wav, model)
        if not ok:
            log.warning(f"[{lang}] {seg['id']} 重试 ...")
            ok = synth_segment(seg["narration"], vcfg, wav, model)
        if not ok:
            silence_wav(wav, _est_seconds(seg["narration"], lang), model.sampling_rate)
            seg["tts_fallback"] = True
            fallback.append(seg["id"])
        log.info(f"  [{lang}] {seg['id']} done")

    # 时长回写
    timing = {}
    for seg in segments:
        timing[seg["id"]] = round(probe_duration(seg_dir / f"{seg['id']}.wav"), 2)
    script["timing"] = timing
    # audio_dir = ep/assets/audio → ep 目录
    script_path = audio_dir.parent.parent / "artifacts" / f"script.{lang}.json"
    script_path.write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")

    # 拼接清单：段间 gap，末段后不加
    lst = seg_dir / "concat.txt"
    lines = []
    for i, seg in enumerate(segments):
        lines.append(f"file '{seg['id']}.wav'")
        if i < len(segments) - 1:
            lines.append("file 'gap.wav'")
    lst.write_text("\n".join(lines), encoding="utf-8")

    gap_wav = seg_dir / "gap.wav"
    first_wav = seg_dir / f"{segments[0]['id']}.wav"
    sr_probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0",
         "-show_entries", "stream=sample_rate", "-of", "csv=p=0",
         str(first_wav)], capture_output=True, text=True, check=True)
    silence_wav(gap_wav, gap, int(sr_probe.stdout.strip()))

    mp3 = audio_dir / f"narration.{lang}.mp3"
    # 响度标准化（EBU R128）：声音洪亮、全片电平一致
    ln = vcfg.get("loudnorm", True)
    loud_filter = (f"loudnorm=I={vcfg.get('loudnorm_I', -13)}:TP=-1.5:LRA=11"
                   if ln else "anull")
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
         "-i", str(lst), "-af", loud_filter, "-ar", "44100", "-ac", "2",
         "-b:a", "192k", str(mp3)],
        check=True, cwd=seg_dir,
    )
    total = probe_duration(mp3)
    log.info(f"[{lang}] 旁白音轨 → {mp3}（{total:.1f} 秒）")
    return timing, fallback


def run_tts(ep_dir: Path, force: bool = False) -> dict:
    """主入口：zh/en 两套 script → 双轨配音。模型只加载一次。"""
    cfg = _load_cfg()
    voice_cfgs = cfg["voice"]   # {zh: {instruct, language, speed}, en: {...}}
    audio_dir = ep_dir / "assets" / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    scripts = {}
    for lang in ("zh", "en"):
        p = ep_dir / "artifacts" / f"script.{lang}.json"
        if not p.exists():
            raise FileNotFoundError(f"缺少 script.{lang}.json：请先完成 script 阶段（含人工审核）")
        scripts[lang] = json.loads(p.read_text(encoding="utf-8"))

    need = any(force or not (audio_dir / lang / f"{seg['id']}.wav").exists()
               for lang, sc in scripts.items() for seg in sc["segments"])
    model = None
    if need:
        import torch
        from omnivoice import OmniVoice
        from omnivoice.utils.dtype import tts_dtype_name
        device = "mps" if torch.backends.mps.is_available() else "cpu"
        log.info(f"device={device}，加载 OmniVoice ...")
        model = OmniVoice.from_pretrained(
            "k2-fsa/OmniVoice", device_map=device,
            dtype=getattr(torch, tts_dtype_name(device)),
            allow_tokenizer_fallback=True)

    result = {}
    gap = float(cfg.get("voice", {}).get("gap_seconds", 0.4))
    all_fallback = []
    for lang in ("zh", "en"):
        vcfg = {**voice_cfgs.get(lang, {}), **{k: v for k, v in voice_cfgs.items()
                                               if k in ("seed", "loudnorm", "loudnorm_I")}}
        timing, fb = _tts_one_language(lang, scripts[lang], audio_dir,
                                       vcfg, gap, force, model)
        all_fallback += [f"{lang}:{s}" for s in fb]
        mp3 = audio_dir / f"narration.{lang}.mp3"
        result[lang] = {"narration": str(mp3), "total_seconds": round(probe_duration(mp3), 1)}
    if all_fallback:
        log.warning(f"静音占位段: {all_fallback}")
    return {"languages": result, "tts_fallback": all_fallback}


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else PROJ_ROOT / "episodes"
    print(run_tts(out))
