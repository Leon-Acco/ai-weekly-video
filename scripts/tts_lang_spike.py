# -*- coding: utf-8 -*-
"""OmniVoice 双语 spike：验证 zh/en 两种语言的合成质量与时长（一次性验证脚本）。"""
import os
os.environ.setdefault("OMP_NUM_THREADS", "4")
import time
from pathlib import Path

import torch

out_dir = Path("/tmp/aiweekly-tts-spike")
out_dir.mkdir(exist_ok=True)

device = "mps" if torch.backends.mps.is_available() else "cpu"
print(f"device={device}，加载 OmniVoice ...")
t0 = time.time()
from omnivoice import OmniVoice
from omnivoice.utils.dtype import tts_dtype_name
model = OmniVoice.from_pretrained(
    "k2-fsa/OmniVoice", device_map=device,
    dtype=getattr(torch, tts_dtype_name(device)),
    allow_tokenizer_fallback=True)
print(f"加载耗时 {time.time()-t0:.1f}s")

from omnivoice.utils.audio import save_audio

cases = {
    "zh": ("AI 不再只是回答问题，它开始替你干活。", "女，青年，中音调"),
    "en": ("AI is no longer just answering questions. It's starting to do the work.",
           "female, young adult, american accent, moderate pitch"),
}
for lang, (text, instruct) in cases.items():
    vc = {"zh": 1.05, "en": 1.0}[lang]
    t0 = time.time()
    audios = model.generate(text=text, instruct=instruct, speed=vc,
                            language="chinese" if lang == "zh" else "english",
                            denoise=True, postprocess_output=True)
    wav = out_dir / f"spike.{lang}.wav"
    save_audio(str(wav), audios[0], model.sampling_rate)
    dur = float(__import__("subprocess").run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(wav)],
        capture_output=True, text=True, check=True).stdout.strip())
    print(f"[{lang}] {dur:.2f}s 合成 {time.time()-t0:.1f}s → {wav}")
print("spike 完成：请人工试听 /tmp/aiweekly-tts-spike/")
