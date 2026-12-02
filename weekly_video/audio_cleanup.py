# -*- coding: utf-8 -*-
"""旁白起音工具：输出测量证据，并按明确计划静音前导残音，保持时长不变。"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path

import numpy as np
import soundfile as sf


def _read(path: Path) -> dict:
    """读取显式工具输入。"""
    return json.loads(path.read_text(encoding="utf-8"))


def _sha(path: Path) -> str:
    """计算音频内容指纹，用于幂等和原件备份。"""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect_heads(ep_dir: Path) -> dict:
    """记录逐段词时间戳和前导声学区间，不代替 agent 判断正文起点。"""
    from faster_whisper import WhisperModel
    model = WhisperModel("small", device="cpu", compute_type="int8")
    script = _read(ep_dir / "artifacts/script.zh.json")
    report = []
    for seg in script["segments"]:
        path = ep_dir / "assets/audio/zh" / f"{seg['id']}.wav"
        samples, rate = sf.read(path, always_2d=True)
        # 传文件而非24k数组，保证Whisper按16k正确解码，时间戳不变速。
        parts, _ = model.transcribe(str(path), language="zh", word_timestamps=True,
                                    clip_timestamps="0,3")
        words = [{"text": word.word, "start": round(word.start, 4), "end": round(word.end, 4)}
                 for part in parts for word in (part.words or []) if word.start < 3]
        mono = samples[:round(rate * 1.1)].mean(axis=1)
        window = max(1, round(rate * 0.005))
        energy = np.sqrt(np.mean(mono[:len(mono)//window*window].reshape(-1, window)**2, axis=1))
        crossings = np.flatnonzero(np.diff(np.r_[False, energy > 0.008, False]))
        regions = [{"start": round(int(left)*window/rate, 5),
                    "end": round(int(right)*window/rate, 5),
                    "peak_rms": round(float(energy[left:right].max()), 6)}
                   for left, right in zip(crossings[::2], crossings[1::2])]
        report.append({"id": seg["id"], "target": seg["narration"], "sample_rate": rate,
                       "words": words, "active_regions": regions})
        print(seg["id"], words[:5], flush=True)
    output = ep_dir / "artifacts/audio-head-inspection.json"
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"inspection": str(output), "segments": len(report)}


def apply_plan(ep_dir: Path) -> dict:
    """按 agent 指定的起音边界处理WAV；不剪时长，不改变正文位置，重复执行不叠加。"""
    plan_path = ep_dir / "artifacts/audio_cleanup_plan.json"
    plan = _read(plan_path)
    plan_hash = hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()
    script = _read(ep_dir / "artifacts/script.zh.json")
    valid_ids = {segment["id"] for segment in script["segments"]}
    report_path = ep_dir / "artifacts/audio-cleanup-report.json"
    previous = _read(report_path) if report_path.exists() else {"segments": []}
    previous_rows = {row["id"]: row for row in previous["segments"]}
    rows = []
    for item in plan["segments"]:
        sid = item["id"]
        if sid not in valid_ids:
            raise ValueError(f"清理计划包含未知段落: {sid}")
        boundary = float(item.get("mute_before_seconds", 0))
        fade_ms = float(item.get("fade_ms", 8))
        if not np.isfinite(boundary) or not 0 <= boundary <= 0.8:
            raise ValueError("前导静音只允许0至0.8秒，必须由测量证据确定")
        if not np.isfinite(fade_ms) or not 0 <= fade_ms <= 40:
            raise ValueError("起音淡入只允许0至40毫秒")
        path = ep_dir / "assets/audio/zh" / f"{sid}.wav"
        current_hash = _sha(path)
        old = previous_rows.get(sid)
        if old and current_hash == old["output_sha256"] and previous.get("plan_sha256") == plan_hash:
            rows.append({**old, "already_applied": True})
            continue
        # 计划改变时从已保存的原件开始，不对上次结果反复淡入。
        source = path
        if old and current_hash == old["output_sha256"]:
            source = ep_dir / old["backup"]
        info = sf.info(source)
        samples, rate = sf.read(source, dtype="float64", always_2d=True)
        count = len(samples)
        stop = round(boundary * rate)
        ramp = round(fade_ms * rate / 1000)
        if stop + ramp >= count:
            raise ValueError("前导处理区间不得覆盖整段旁白")
        original_hash = _sha(source)
        backup = ep_dir / "history/audio-cleanup" / original_hash[:16] / f"{sid}.wav"
        backup.parent.mkdir(parents=True, exist_ok=True)
        if not backup.exists():
            shutil.copyfile(source, backup)
        before_peak = float(np.max(np.abs(samples[:stop]))) if stop else 0.0
        samples[:stop] = 0
        if ramp:
            samples[stop:stop+ramp] *= np.linspace(0, 1, ramp, dtype=np.float64)[:, None]
        staging = path.with_name(path.stem + ".head-clean.wav")
        sf.write(staging, samples, rate, subtype=info.subtype)
        if sf.info(staging).frames != count:
            raise RuntimeError("起音清理不得改变样本数量")
        os.replace(staging, path)
        rows.append({"id": sid, "mute_before_seconds": boundary, "fade_ms": fade_ms,
                     "sample_rate": rate, "frames_before": count, "frames_after": count,
                     "muted_peak_before": before_peak, "muted_peak_after": 0.0,
                     "backup": str(backup.relative_to(ep_dir)),
                     "input_sha256": original_hash, "output_sha256": _sha(path),
                     "already_applied": False, "reason": item.get("reason", "")})
    result = {"plan_sha256": plan_hash, "method": "显式前导静音+短淡入，保持PCM样本数量与正文时间位置",
              "segments": rows}
    report_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"report": str(report_path), "segments": len(rows),
            "modified": sum(not row["already_applied"] for row in rows)}
