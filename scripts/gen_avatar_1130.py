# -*- coding: utf-8 -*-
"""gen_avatar_1130：以用户真人照片为原型生成卡通虚拟角色（topapi/gpt-image-2）。

用户定版（2026-11-30）：右下角卡通角色 = 本人的卡通化形象。
特征锁定：年轻东亚男性、黑色粗方框眼镜、黑色短发、灰白插肩 T 恤、亲和微笑。
优先走 /v1/images/edits 传原图保相似度；不支持则回退文字描述生成。
"""
import base64, json, re, sys, time
from pathlib import Path

import httpx

PROJ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ))
from weekly_video.ai_image import _toapis_creds, UA

EP = PROJ / "knowledge" / "2026-11-30-rag-kb"
PHOTO = EP / "assets" / "logo" / "portrait-src.jpg"
OUT = EP / "assets" / "logo"

STYLE = ("cute minimal flat cartoon avatar mascot, iOS app icon style, soft rounded "
         "shapes, warm friendly smile, pure white background, centered, generous "
         "margin, no text, square 1:1, professional and adorable, keep the person's "
         "likeness: young East Asian man, black thick square-frame glasses, short "
         "black slightly messy hair, gray-and-white raglan baseball tee")

CANDIDATES = {
    "avatar-bust-photo.png": ("bust portrait cartoon version of this person, head and "
                        "shoulders, big friendly eyes, " + STYLE),
    "avatar-chibi-photo.png": ("chibi full-body cartoon version of this person, big head "
                         "small body proportions, waving one hand hello, " + STYLE),
}


def poll_task(creds, task_id, out):
    headers = {"Authorization": f"Bearer {creds['key']}"}
    for _ in range(60):
        time.sleep(5)
        q = httpx.get(f"{creds['base']}/v1/tasks/{task_id}", headers=headers, timeout=60).json()
        if q.get("status") in ("completed", "SUCCEEDED") or q.get("progress") == 100:
            res = q.get("result") or q.get("data") or q.get("output") or {}
            items = res.get("data") if isinstance(res, dict) else res
            it = items[0] if items else {}
            if it.get("b64_json"):
                out.write_bytes(base64.b64decode(it["b64_json"]))
            elif it.get("url"):
                out.write_bytes(httpx.get(it["url"], headers={"User-Agent": UA}, timeout=120).content)
            else:
                m = re.search(r"https://[^\"]+\.(?:png|jpg|webp)", json.dumps(q))
                if not m:
                    return False
                out.write_bytes(httpx.get(m.group(0), timeout=120).content)
            return True
        if q.get("status") == "FAILED":
            print(f"  任务失败: {json.dumps(q, ensure_ascii=False)[:200]}", flush=True)
            return False
    return False


def try_edits(creds, prompt, out) -> bool:
    """优先：图片编辑端点（传真人照片保相似度）"""
    url = f"{creds['base']}/v1/images/edits"
    headers = {"Authorization": f"Bearer {creds['key']}"}
    try:
        with httpx.Client(timeout=180) as c:
            r = c.post(url, headers=headers,
                       data={"model": "gpt-image-2", "prompt": prompt, "size": "1:1", "n": "1"},
                       files={"image": ("portrait.jpg", PHOTO.read_bytes(), "image/jpeg")})
            if r.status_code != 200:
                print(f"  edits 端点不可用: HTTP {r.status_code} {r.text[:150]}", flush=True)
                return False
            j = r.json()
            # 同步返回 或 异步任务
            if j.get("id"):
                return poll_task(creds, j["id"], out)
            data = j.get("data") or (j.get("result") or {}).get("data") or []
            it = data[0] if data else {}
            if it.get("b64_json"):
                out.write_bytes(base64.b64decode(it["b64_json"]))
            elif it.get("url"):
                out.write_bytes(httpx.get(it["url"], timeout=120).content)
            else:
                return False
            return True
    except Exception as e:  # noqa: BLE001
        print(f"  edits 异常: {e}", flush=True)
        return False


def try_generations(creds, prompt, out) -> bool:
    """回退：纯文字生成（详细描述长相特征）"""
    url = f"{creds['base']}/v1/images/generations"
    headers = {"Authorization": f"Bearer {creds['key']}"}
    try:
        with httpx.Client(timeout=180) as c:
            r = c.post(url, headers=headers,
                       json={"model": "gpt-image-2", "prompt": prompt,
                             "size": "1:1", "n": 1})
            r.raise_for_status()
            return poll_task(creds, r.json()["id"], out)
    except Exception as e:  # noqa: BLE001
        print(f"  generations 异常: {e}", flush=True)
        return False


if __name__ == "__main__":
    creds = _toapis_creds()
    assert creds["base"] and creds["key"], "ToAPIs 未配置"
    assert PHOTO.exists(), "原型照片缺失"
    OUT.mkdir(parents=True, exist_ok=True)
    for name, prompt in CANDIDATES.items():
        print(f"[avatar] {name} ...", flush=True)
        ok = try_edits(creds, prompt, OUT / name)
        tag = "edits(照片)"
        if not ok:
            print(f"[avatar] {name} edits 失败 → 回退文字生成", flush=True)
            ok = try_generations(creds, prompt, OUT / name)
            tag = "generations(文字)"
        print(f"[avatar] {name} -> {'OK' if ok else 'FAILED'} ({tag})", flush=True)
