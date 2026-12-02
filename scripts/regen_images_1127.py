# -*- coding: utf-8 -*-
"""EP.2026-11-26 生成图写实风重生成（用户 2026-11-27 compose 门审片意见：背景禁蓝色）。

对本期在用的 8 张 AI 生成图按"写实纪录片摄影风"重出图，
走 ai_image.generate（ToAPIs/gpt-image-2，9:16），brand anchor 已改写实。
旧图已备份至 episodes/2026-11-26/history/generated-blue-20261127/。
"""
from pathlib import Path

from weekly_video.ai_image import generate

EP = Path("episodes/2026-11-26/assets/generated")

# 每张图的写实拍摄脚本（subject 与场景文案对位）
PROMPTS = {
    "hook.png": ("evening city street, pedestrians walking past a modern glass office "
                 "building with warm interior light, soft glow of screens inside, "
                 "shot on 35mm lens, urban dusk, candid"),
    "ev-jensen.png": ("technology keynote conference stage photographed from the audience, "
                      "speaker silhouette under warm spotlight, large stage screen bokeh, "
                      "press photo, realistic crowd"),
    "ev-gaode.png": ("driver point of view inside a car driving on an autumn city road, "
                     "dashboard navigation screen glowing softly, golden afternoon light "
                     "through the windshield, realistic hands on steering wheel"),
    "ev-loop.png": ("extreme macro photograph of a computer processor chip mounted on a "
                    "circuit board, metallic contacts and pins, shallow depth of field, "
                    "warm work lamp lighting"),
    "ev-walmart.png": ("shopper holding a smartphone in a bright supermarket aisle, phone "
                       "screen glow on hands, warm retail lighting, candid documentary"),
    "ev-regulate.png": ("close-up of a wooden judge gavel resting on legal documents on a "
                        "dark wooden desk, warm desk lamp light, law office atmosphere"),
    "ev-privacy.png": ("empty startup office at night, computer monitors turned off, "
                       "cardboard boxes stacked on desks, dim light through window blinds"),
    "insight-bg.png": ("silhouette of a person standing in front of a floor-to-ceiling "
                       "window overlooking a city skyline at night, natural city light, "
                       "quiet documentary mood"),
}

if __name__ == "__main__":
    for name, prompt in PROMPTS.items():
        out = EP / name
        print(f"[regen] {name} ...", flush=True)
        ok = generate(prompt, out, provider="topapi")
        print(f"[regen] {name} -> {'OK' if ok else 'FAILED'}", flush=True)
