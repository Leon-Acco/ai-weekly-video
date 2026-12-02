# -*- coding: utf-8 -*-
"""gen_mascot_1130：AI 知识系列卡通虚拟角色生成（topapi/gpt-image-2，1:1）。

用户定版（2026-11-30）：右下角标识改为卡通虚拟角色；系列永久沿用。
3 版候选（都与「知识/检索」主题绑定），iOS 图标风、白底、干净专业。
"""
import base64, json, re, sys, time
from pathlib import Path

import httpx

PROJ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ))
from weekly_video.ai_image import _toapis_creds

OUT = PROJ / "knowledge" / "2026-11-30-rag-kb" / "assets" / "logo"

CANDIDATES = {
    "mascot-owl.png": (
        "cute minimal flat cartoon mascot character, a friendly round owl with big "
        "sparkling eyes wearing a tiny graduation cap, holding an open glowing book, "
        "iOS app icon style, soft rounded shapes, deep blue and white palette with a "
        "single warm amber accent, pure white background, centered, generous margin, "
        "no text, square 1:1, professional and adorable"),
    "mascot-robot.png": (
        "cute minimal flat cartoon mascot character, a small rounded white robot with "
        "a friendly smiling face and one antenna topped with a glowing blue orb, "
        "holding a magnifying glass, iOS app icon style, soft rounded shapes, "
        "deep blue and white palette, pure white background, centered, generous "
        "margin, no text, square 1:1, professional and adorable"),
    "mascot-cat.png": (
        "cute minimal flat cartoon mascot character, a chubby rounded cat with big "
        "curious eyes wearing round glasses, peeking over a stack of colorful books, "
        "iOS app icon style, soft rounded shapes, deep blue and white palette, pure "
        "white background, centered, generous margin, no text, square 1:1, "
        "professional and adorable"),
}


def gen_one(creds: dict, prompt: str, out: Path) -> bool:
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
                    res = q.get("result") or q.get("data") or q.get("output") or {}
                    items = res.get("data") if isinstance(res, dict) else res
                    it = items[0] if items else {}
                    if it.get("b64_json"):
                        out.write_bytes(base64.b64decode(it["b64_json"]))
                    elif it.get("url"):
                        out.write_bytes(httpx.get(it["url"], timeout=120).content)
                    else:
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
        print(f"[mascot] {name} ...", flush=True)
        ok = gen_one(creds, prompt, OUT / name)
        print(f"[mascot] {name} -> {'OK' if ok else 'FAILED'}", flush=True)
