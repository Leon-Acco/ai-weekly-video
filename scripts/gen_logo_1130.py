# -*- coding: utf-8 -*-
"""gen_logo_1130：AI 知识系列个人标识生成（topapi/gpt-image-2，方形 1:1）。

用户定版要求：视频右下角个人标识，本系列永久沿用；主打专业、适配浅色主题。
生成 3 版候选供用户挑选。个人代号取自 Obsidian 知识库 acho_barin → "acho"。
"""
import base64, json, sys, time
from pathlib import Path

import httpx

PROJ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ))
from weekly_video.ai_image import _toapis_creds  # 复用网关凭据

OUT = PROJ / "knowledge" / "2026-11-30-rag-kb" / "assets" / "logo"

# 三版设计方向（浅色主题友好：深色元素 + 白底，方便叠加）
CANDIDATES = {
    "logo-a-mono.png": (
        "minimalist flat vector logo mark, lowercase letter 'a' monogram built from "
        "a book page and a chat bubble merged into one shape, deep slate blue (#1e3a5f) "
        "on pure white background, geometric, professional tech education brand, "
        "clean sharp edges, generous white margin, no text besides the letter, "
        "square 1:1"),
    "logo-b-wordmark.png": (
        "minimalist flat vector logo, lowercase wordmark 'acho' in a modern grotesk "
        "font, graphite ink color on pure white background, with a small solid "
        "knowledge-node dot replacing the letter 'o', subtle underline suggesting a "
        "book spine, professional personal knowledge brand, generous white margin, "
        "square 1:1"),
    "logo-c-emblem.png": (
        "minimalist flat vector emblem logo, open book with a rising neural network "
        "node tree growing from its pages, deep slate blue and warm amber accent on "
        "pure white background, geometric and professional, knowledge education "
        "brand, generous white margin, no text, square 1:1"),
}


def gen_one(creds: dict, prompt: str, out: Path) -> bool:
    """单张生成：建任务 → 轮询 → 下载（1:1，失败重试 1024x1024）"""
    url = f"{creds['base']}/v1/images/generations"
    headers = {"Authorization": f"Bearer {creds['key']}"}
    for size in ("1:1", "1024x1024"):
        try:
            with httpx.Client(timeout=120) as c:
                r = c.post(url, headers=headers,
                           json={"model": "gpt-image-2", "prompt": prompt,
                                 "size": size, "n": 1})
                r.raise_for_status()
                task_id = r.json()["id"]
            for _ in range(60):
                time.sleep(5)
                q = httpx.get(f"{creds['base']}/v1/tasks/{task_id}",
                              headers=headers, timeout=60).json()
                if q.get("status") in ("completed", "SUCCEEDED") or q.get("progress") == 100:
                    # ToAPIs 结果在 result.data[0]（b64_json 或 url）
                    res = q.get("result") or q.get("data") or q.get("output") or {}
                    items = res.get("data") if isinstance(res, dict) else res
                    it = items[0] if items else {}
                    if it.get("b64_json"):
                        out.write_bytes(base64.b64decode(it["b64_json"]))
                    elif it.get("url"):
                        img = httpx.get(it["url"], timeout=120)
                        out.write_bytes(img.content)
                    else:
                        import re
                        m = re.search(r"https://[^\"]+\.(?:png|jpg|webp)", json.dumps(q))
                        if not m:
                            return False
                        out.write_bytes(httpx.get(m.group(0), timeout=120).content)
                    return True
                if q.get("status") == "FAILED":
                    break
        except Exception as e:  # noqa: BLE001
            print(f"  [{out.name}] size={size} 失败: {e}", flush=True)
    return False


if __name__ == "__main__":
    creds = _toapis_creds()
    assert creds["base"] and creds["key"], "ToAPIs 未配置"
    OUT.mkdir(parents=True, exist_ok=True)
    for name, prompt in CANDIDATES.items():
        print(f"[logo] {name} ...", flush=True)
        ok = gen_one(creds, prompt, OUT / name)
        print(f"[logo] {name} -> {'OK' if ok else 'FAILED'}", flush=True)
