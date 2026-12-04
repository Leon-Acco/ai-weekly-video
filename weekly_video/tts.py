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
import shutil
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



# ── ASR 逐字质检 + 自动裁剪（用户要求：旁白一字不错，零多余语音）──
_QC_MODEL = None

def _qc_model():
    global _QC_MODEL
    if _QC_MODEL is None:
        from faster_whisper import WhisperModel
        _QC_MODEL = WhisperModel("base", device="cpu", compute_type="int8")
    return _QC_MODEL

def _norm(text: str) -> str:
    """归一化：去标点空白 + 繁转简（ASR 常输出繁体）"""
    import re
    try:
        from opencc import OpenCC
        text = OpenCC("t2s").convert(text)
    except Exception:  # noqa: BLE001
        pass
    return re.sub(r"[，。、；：！？\s]", "", text)

def qc_trim(wav_path: Path, target_text: str, language: str = "zh") -> dict:
    """ASR 转写合成结果 → 定位目标正文起点 → 裁掉泄漏 → 复检。返回质检信息。"""
    import difflib
    model = _qc_model()
    target = _norm(target_text)
    # 1. 词级时间戳转写
    segments, _ = model.transcribe(str(wav_path), language=language, word_timestamps=True)
    words = [w for s in segments for w in s.words]
    if not words:
        return {"ok": False, "reason": "asr_empty"}
    # 2. 定位目标第一个词的起点（在词序列里滑窗匹配目标前 4 个字符）
    tgt4 = target[:4]
    start_t = 0.0
    # 字符偏移映射：泄漏 = 目标正文起点之前的所有字符
    # 找到目标首字在累计归一化文本中的字符偏移 pos，再映射回词序号
    acc = ""
    for i, w in enumerate(words):
        wn = _norm(w.word.strip())
        acc += wn
        if tgt4 in acc:
            pos = acc.index(tgt4)          # 目标正文首字符的偏移
            cum = 0
            cut_j = 0 if pos == 0 else i
            for j, w2 in enumerate(words):
                if cum >= pos and pos > 0:  # 该词起点 ≥ 泄漏结束 → 从此词裁
                    cut_j = j
                    break
                cum += len(_norm(w2.word.strip()))
            start_t = max(0.0, words[cut_j].start - 0.02)
            break
    # 3. 裁剪（起点前移则裁）
    if start_t > 0.05:
        shutil.copy(str(wav_path), str(wav_path) + ".bak")   # 回退备份
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{start_t:.3f}",
                        "-i", str(wav_path), "-c:a", "pcm_s16le", str(wav_path) + ".trim.wav"],
                       check=True)
        Path(str(wav_path) + ".trim.wav").replace(wav_path)
    # 4. 复检：成功判据 = 裁后 ASR 以目标前 4 字开头（同音字噪声不影响开头判定）
    segments, _ = model.transcribe(str(wav_path), language=language)
    asr = _norm("".join(s.text for s in segments))
    startswith_ok = asr.startswith(target[:4])
    if not startswith_ok and start_t > 0.05:
        shutil.copy(str(wav_path) + ".bak", wav_path)   # 裁错 → 回退原音频
        segments, _ = model.transcribe(str(wav_path), language=language)
        asr = _norm("".join(s.text for s in segments))
        startswith_ok = asr.startswith(target[:4])
        return {"ok": startswith_ok, "ratio": round(difflib.SequenceMatcher(None, asr, target).ratio(), 3),
                "asr": asr[:60], "trimmed": False, "reverted": True}
    ratio = difflib.SequenceMatcher(None, asr, target).ratio()
    return {"ok": startswith_ok, "ratio": round(ratio, 3), "asr": asr[:60],
            "trimmed": start_t > 0.05}

def clean_head_transient(wav_path: Path) -> dict:
    """克隆声线段首瞬态爆音清理（根本修复，波形层能量检测）。

    背景：克隆模式（ref_audio 续写）会在段首产生 50ms 级瞬态爆音——它不是
    可转写文本，qc_trim 的文本定位裁剪无法捕获，且每次合成都会出现。
    原理：定位"持续语音起点"（连续 3 个 10ms 窗 rms>0.06），若起点之前存在
    瞬态（任一窗 rms>0.05），将起点前的全部样本置零，并在起点处加 5ms 淡入
    防止削波咔声。干净头部（无瞬态）不动。
    """
    import numpy as np
    import soundfile as sf
    x, sr = sf.read(wav_path, dtype="float32", always_2d=True)
    mono = x[:, 0]
    win = max(1, round(0.010 * sr))            # 10ms 分析窗
    scan = min(len(mono), round(0.5 * sr))     # 只扫描前 500ms
    rms = [float(np.sqrt(np.mean(mono[i:i + win] ** 2))) for i in range(0, scan, win)]
    # 持续语音起点：连续 ≥12 窗（120ms）rms>0.04 且均值>0.08。
    # 旧版"连续 3 窗"会把 20~30ms 的爆音误判成语音起点而漏检（s5 实测踩坑）；
    # 爆音最长 ~50ms，120ms 连续阈值只有真语音能撑住。
    onset_win = None
    run_len = 12
    for i in range(len(rms) - run_len):
        run = rms[i:i + run_len]
        if min(run) > 0.04 and float(np.mean(run)) > 0.08:
            onset_win = i
            break
    if onset_win is None or onset_win == 0:
        return {"cleaned": False, "reason": "no_headroom" if onset_win == 0 else "no_onset"}
    # 攻击 spike 防护：若起点窗能量 > 起点 60~180ms 中位数的 2.5 倍，
    # 说明爆音贴着首字攻击——每次后移 1 窗（10ms）削掉，最多 5 窗。
    if onset_win + 18 < len(rms):
        med = float(np.median(rms[onset_win + 6:onset_win + 18])) or 0.08
        moved = 0
        while onset_win < len(rms) and rms[onset_win] > 2.5 * med and moved < 5:
            onset_win += 1
            moved += 1
    head = rms[:onset_win]
    if not head or max(head) < 0.02:
        return {"cleaned": False, "reason": "head_clean", "onset": round(onset_win * win / sr, 3)}
    cut = onset_win * win
    y = x.copy()
    y[:cut, :] = 0.0
    fade = min(max(1, round(0.005 * sr)), len(y) - cut)
    y[cut:cut + fade, :] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)[:, None]
    sf.write(wav_path, y, sr, subtype="PCM_16")
    return {"cleaned": True, "cut_seconds": round(cut / sr, 3),
            "onset": round(onset_win * win / sr, 3)}


def synth_segment(text: str, voice_cfg: dict, out_wav: Path, model) -> bool:
    """合成单段。返回是否成功。"""
    try:
        # 克隆模式优先（ref_audio + ref_text → 音色完全一致），否则走 instruct+seed
        ref_audio = voice_cfg.get("ref_audio")
        if ref_audio:
            rp = Path(ref_audio)
            if not rp.is_absolute():
                rp = PROJ_ROOT / rp          # 相对路径一律按项目根解析（防 cwd 陷阱）
            ref_audio = str(rp)
        if ref_audio and Path(ref_audio).exists():
            log.info(f"  clone 模式生效 ← {ref_audio}")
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
        # ASR 逐字质检：定位正文起点、裁掉参考泄漏、复检相似度
        try:
            lang_map = {"chinese": "zh", "english": "en"}
            qc = qc_trim(out_wav, text,
                         language=lang_map.get(voice_cfg.get("language"), "zh"))
            if qc["trimmed"]:
                log.info(f"  qc 裁剪泄漏 {qc['ratio']}")
            if not qc["ok"]:
                log.warning(f"  qc 相似度不足 ({qc['ratio']}): {qc['asr']}")
        except Exception as e:  # noqa: BLE001
            log.warning(f"  qc 跳过: {e}")
        # 波形层段首爆音清理（克隆模式每次都会出现的系统性瞬态）
        try:
            hc = clean_head_transient(out_wav)
            if hc.get("cleaned"):
                log.info(f"  段首爆音清理：置零前 {hc['cut_seconds']}s（语音起点 {hc['onset']}s）")
        except Exception as e:  # noqa: BLE001
            log.warning(f"  段首清理跳过: {e}")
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
        ok = False
        for attempt in range(3):   # 泄漏随机器：QC 不过就重配（最多 3 次）
            ok = synth_segment(seg["narration"], vcfg, wav, model)
            if ok:
                break
            log.warning(f"[{lang}] {seg['id']} 第 {attempt + 1} 次未过 QC，重配 ...")
        if not ok:
            silence_wav(wav, _est_seconds(seg["narration"], lang), model.sampling_rate)
            seg["tts_fallback"] = True
            fallback.append(seg["id"])
        log.info(f"  [{lang}] {seg['id']} done")

    # 时长回写
    timing = {}
    for seg in segments:
        timing[seg["id"]] = round(probe_duration(seg_dir / f"{seg['id']}.wav"), 6)
    script["timing"] = timing
    # audio_dir = ep/assets/audio → ep 目录
    script_path = audio_dir.parent.parent / "artifacts" / f"script.{lang}.json"
    script_path.write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")

    # 在 PCM 样本层拼接，避免 concat demuxer 的时间基导致段间漂移。
    import numpy as np
    import soundfile as sf
    parts = []
    sample_rate = None
    channels = None
    for index, seg in enumerate(segments):
        samples, rate = sf.read(seg_dir / f"{seg['id']}.wav", dtype="float32", always_2d=True)
        if sample_rate is None:
            sample_rate, channels = rate, samples.shape[1]
        if rate != sample_rate or samples.shape[1] != channels:
            raise ValueError("配音片段的采样率和声道数必须一致")
        if index:
            parts.append(np.zeros((round(gap * sample_rate), channels), dtype=np.float32))
        parts.append(samples)
    wav_mid = audio_dir / f"narration.{lang}.raw.wav"
    sf.write(wav_mid, np.concatenate(parts), sample_rate, subtype="PCM_16")
    mp3 = audio_dir / f"narration.{lang}.mp3"
    loud_filter = (f"loudnorm=I={vcfg.get('loudnorm_I', -13)}:TP=-1.5:LRA=11"
                   if vcfg.get("loudnorm", True) else "anull")
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav_mid),
         "-af", loud_filter, "-ar", "44100", "-ac", "2",
         "-c:a", "libmp3lame", "-q:a", "2", str(mp3)],
        check=True,
    )
    wav_mid.unlink(missing_ok=True)
    total = probe_duration(mp3)
    log.info(f"[{lang}] 旁白音轨 → {mp3}（{total:.1f} 秒）")
    return timing, fallback


def run_tts(ep_dir: Path, force: bool = False, langs: list[str] | None = None) -> dict:
    """为指定语言合成配音；默认只出中文（用户 2026-12-04 决策：en 按需显式传 --lang en），模型只加载一次。"""
    if langs is None:
        langs = ["zh"]
    if not langs or any(lang not in ("zh", "en") for lang in langs):
        raise ValueError("配音语言只支持 zh、en")
    langs = list(dict.fromkeys(langs))
    cfg = _load_cfg()
    voice_cfgs = cfg["voice"]   # {zh: {instruct, language, speed}, en: {...}}
    audio_dir = ep_dir / "assets" / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    scripts = {}
    for lang in langs:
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
    for lang in langs:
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
