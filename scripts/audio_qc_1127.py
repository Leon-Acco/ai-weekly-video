# -*- coding: utf-8 -*-
"""audio_qc_1127：全片配音顺畅度排查（用户 compose 门审片意见：少部分播报不顺畅）。

三重检测，输出可疑段排名：
1. whisper 转写 vs 文稿 相似度（漏读/错读）
2. 句内长静音（>0.7s 的能量空洞，卡顿的直接证据）
3. 重复 n-gram（口吃/复读）
"""
import json, re, subprocess, difflib
from pathlib import Path
from opencc import OpenCC

EP = Path("episodes/2026-11-26")
AUDIO = EP / "assets" / "audio" / "zh"
t2s = OpenCC("t2s")


def norm(t: str) -> str:
    return t2s.convert(re.sub(r"[，。、；：！？\s—…·（）]", "", t))


def pcm(wav: Path):
    r = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(wav),
                        "-f", "s16le", "-ar", "16000", "-ac", "1", "-"],
                       capture_output=True, check=True)
    import numpy as np
    a = np.frombuffer(r.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    return a


def silences(a, sr=16000, win=0.05, thresh=0.012, min_gap=0.7):
    """句内长静音区间（排除首尾 0.5s）"""
    import numpy as np
    w = int(sr * win)
    n = len(a) // w
    rms = np.sqrt((a[:n * w].reshape(n, w) ** 2).mean(axis=1))
    quiet = rms < thresh
    gaps, start = [], None
    for i, q in enumerate(quiet):
        if q and start is None:
            start = i
        elif not q and start is not None:
            dur = (i - start) * win
            if start * win > 0.5 and (n - i) * win > 0.5 and dur >= min_gap:
                gaps.append((round(start * win, 2), round(dur, 2)))
            start = None
    if start is not None:
        dur = (n - start) * win
        if start * win > 0.5 and dur >= min_gap:
            gaps.append((round(start * win, 2), round(dur, 2)))
    return gaps


def main():
    script = json.loads((EP / "artifacts" / "script.zh.json").read_text(encoding="utf-8"))
    from faster_whisper import WhisperModel
    model = WhisperModel("base", device="cpu", compute_type="int8")
    rows = []
    for seg in script["segments"]:
        sid = seg["id"]
        wav = AUDIO / f"{sid}.wav"
        if not wav.exists():
            continue
        texts, _ = model.transcribe(str(wav), language="zh", word_timestamps=True)
        words = [w for s in texts for w in s.words]
        asr = norm("".join(w.word for w in words))
        tgt = norm(seg["narration"])
        ratio = difflib.SequenceMatcher(None, asr, tgt).ratio() if tgt else 1.0
        # 重复 n-gram（相邻词重复出现 ≥2 次）
        seq = [norm(w.word) for w in words if norm(w.word)]
        dup = []
        for i in range(len(seq) - 2):
            tri = "".join(seq[i:i + 3])
            if len(tri) >= 3 and tri in "".join(seq[i + 3:i + 12]):
                dup.append("".join(seq[i:i + 3]))
        a = pcm(wav)
        gaps = silences(a)
        dur = len(a) / 16000
        flag = (ratio < 0.90) or gaps or dup
        rows.append({"id": sid, "dur": round(dur, 1), "ratio": round(ratio, 3),
                     "gaps": gaps, "dup": dup[:3], "flag": flag})
    rows.sort(key=lambda r: (not r["flag"], r["ratio"]))
    print(f"{'段':12s} {'时长':>6s} {'相似度':>6s}  句内长静音          重复")
    for r in rows:
        mark = "⚠️" if r["flag"] else "  "
        print(f"{mark}{r['id']:10s} {r['dur']:>5.1f}s {r['ratio']:>6.3f}  "
              f"{r['gaps']!s:24s} {r['dup']}")


if __name__ == "__main__":
    main()
