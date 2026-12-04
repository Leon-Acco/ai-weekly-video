# -*- coding: utf-8 -*-
"""ai_image：AI 生成图工具（部分画面用 AI 生成补足）。

复用用户 OpenMontage 项目已配置的 API key（读取其 .env）：
- openai:  gpt-image-1（OPENAI_API_KEY）
- imagen:  Google Imagen（GOOGLE_API_KEY）
- dashscope: 通义万相（DASHSCOPE_API_KEY，国内通道）

用途边界（quality_rules）：仅用于氛围 broll、抽象概念示意、无真实截图可用的
事件配图；绝不伪造产品界面或事件现场，产物一律标注 AI-GENERATED。
"""
from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path

import httpx
import yaml

log = logging.getLogger("ai_image")

PROJ_ROOT = Path(__file__).resolve().parent.parent
UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
OM_ENV = Path(os.path.expanduser("~/workspace/python/projects/OpenMontage/.env"))

# ToAPIs：用户指定的 AI 生成统一网关（记忆 toapis-api-gateway：大陆必须用 toapis.cn）
# 密钥复用 OpenMontage/.env 的 TOAPIS_API_KEY / TOAPIS_BASE_URL；生图模型 gpt-image-2
OM_ENV = Path(os.path.expanduser("~/workspace/python/projects/OpenMontage/.env"))

def _toapis_creds() -> dict:
    creds = {}
    if OM_ENV.exists():
        for line in OM_ENV.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, _, v = line.partition("=")
                creds[k.strip()] = v.strip().strip('"')
    base = creds.get("TOAPIS_BASE_URL", "").rstrip("/")
    # 大陆网络必须用 toapis.cn（2026-11-20 实测 toapis.com 直连超时）
    base = base.replace("toapis.com", "toapis.cn")
    return {"base": base, "key": creds.get("TOAPIS_API_KEY")}

PROVIDERS = {
    "topapi": {"url": "{base}/v1/images/generations", "model": "gpt-image-2",
               "size": "9:16"},
    "openai": {"env": "OPENAI_API_KEY",
               "url": "https://api.openai.com/v1/images/generations",
               "model": "gpt-image-1", "size": "1024x1536"},
    "dashscope": {"env": "DASHSCOPE_API_KEY",
                  "url": "https://dashscope.aliyuncs.com/api/v1/services/aigc/text2image/image-synthesis",
                  "model": "wanx2.1-t2i-turbo", "size": "720*1280"},
}


def _load_keys() -> dict:
    """从 OpenMontage .env 读取已配置的 key"""
    keys = {}
    if OM_ENV.exists():
        for line in OM_ENV.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, _, v = line.partition("=")
                keys[k.strip()] = v.strip().strip('"')
    return keys


def _brand_prefix(pb: dict) -> str:
    """品牌一致性锚点：注入每次生成 prompt，保证风格统一。

    用户 2026-11-27 定版：画面禁蓝色霓虹/全息风，一律写实纪录片摄影风
    （中性炭黑/石墨灰 + 自然光，看起来像真实照片）。"""
    return (f"documentary photography still, photorealistic, neutral charcoal and "
            f"graphite palette, natural available light, muted realistic colors, "
            f"shallow depth of field, vertical 9:16 composition, no text, no logos, "
            f"no neon glow, no blue color cast, ")


def generate(prompt: str, out_path: Path, provider: str = "openai",
             style_anchor: bool = True) -> Path | None:
    """生成一张竖版图。返回输出路径（失败 None）。"""
    with open(PROJ_ROOT / "config.yaml", encoding="utf-8") as f:
        pb_style = yaml.safe_load(f)  # config 里无 playbook；读 styles
    try:
        import yaml as _y
        pb = _y.safe_load((PROJ_ROOT / "styles" / "ai-weekly.yaml").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        pb = {}
    full_prompt = (_brand_prefix(pb) + prompt) if style_anchor else prompt

    spec = PROVIDERS[provider]
    if provider == "topapi":
        creds = _toapis_creds()
        base, api_key = creds["base"], creds["key"]
        if not base or not api_key:
            log.warning("[ai_image] ToAPIs 未配置（TOAPIS_API_KEY / TOAPIS_BASE_URL）")
            return None
        url = spec["url"].format(base=base)
    else:
        keys = _load_keys()
        api_key = keys.get(spec["env"]) or os.environ.get(spec["env"])
        url = spec["url"]
        if not api_key:
            log.warning(f"[ai_image] {provider} 未配置 key（{spec['env']}）")
            return None

    try:
        if provider == "topapi":
            # ToAPIs 生图为异步任务：POST 建任务 → GET /v1/tasks/{id} 轮询
            import time
            with httpx.Client(timeout=120) as c:
                r = c.post(url, headers={"Authorization": f"Bearer {api_key}"},
                           json={"model": spec["model"], "prompt": full_prompt,
                                 "size": spec["size"], "n": 1})
                r.raise_for_status()
                task_id = r.json()["id"]
            for _ in range(60):
                time.sleep(5)
                q = httpx.get(f"{base}/v1/tasks/{task_id}",
                              headers={"Authorization": f"Bearer {api_key}"}, timeout=60).json()
                status = q.get("status")
                if status in ("completed", "SUCCEEDED") or q.get("progress") == 100:
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                    data = q.get("data") or q.get("output") or {}
                    items = data.get("data") if isinstance(data, dict) else data
                    if items and isinstance(items, list):
                        it = items[0]
                        if it.get("b64_json"):
                            import base64
                            out_path.write_bytes(base64.b64decode(it["b64_json"]))
                            break
                        if it.get("url"):
                            # 下载 CDN 要带浏览器 UA（记忆坑）
                            img = httpx.get(it["url"], headers={"User-Agent": UA}, timeout=120)
                            out_path.write_bytes(img.content)
                            break
                    # 兜底：任务体里直接找 url 字段
                    raw = json.dumps(q)
                    murl = re.search(r"https://[^\"]+\.(?:png|jpg|webp)", raw)
                    if murl:
                        img = httpx.get(murl.group(0), headers={"User-Agent": UA}, timeout=120)
                        out_path.write_bytes(img.content)
                        break
                if status == "FAILED":
                    log.warning(f"[ai_image] ToAPIs 任务失败: {json.dumps(q, ensure_ascii=False)[:300]}")
                    return None
            else:
                log.warning("[ai_image] ToAPIs 轮询超时")
                return None
            log.info(f"[ai_image] ToAPIs → {out_path}")
            return out_path
        if provider == "openai":
            with httpx.Client(timeout=180) as c:
                r = c.post(spec["url"], headers={"Authorization": f"Bearer {api_key}"},
                           json={"model": spec["model"], "prompt": full_prompt,
                                 "size": spec["size"], "n": 1})
                r.raise_for_status()
                data = r.json()["data"][0]
            out_path.parent.mkdir(parents=True, exist_ok=True)
            if data.get("b64_json"):
                import base64
                out_path.write_bytes(base64.b64decode(data["b64_json"]))
            elif data.get("url"):
                out_path.write_bytes(httpx.get(data["url"], timeout=120).content)
        elif provider == "dashscope":
            # 通义万相为异步任务接口
            with httpx.Client(timeout=60) as c:
                r = c.post(spec["url"], headers={"Authorization": f"Bearer {api_key}"},
                           json={"model": spec["model"], "input": {"prompt": full_prompt},
                                 "parameters": {"size": spec["size"], "n": 1}})
                r.raise_for_status()
                task_id = r.json()["output"]["task_id"]
            import time
            for _ in range(30):
                time.sleep(4)
                q = httpx.get(f"https://dashscope.aliyuncs.com/api/v1/tasks/{task_id}",
                              headers={"Authorization": f"Bearer {api_key}"}, timeout=30).json()
                if q["output"]["task_status"] == "SUCCEEDED":
                    url = q["output"]["results"][0]["url"]
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                    out_path.write_bytes(httpx.get(url, timeout=120).content)
                    break
                if q["output"]["task_status"] == "FAILED":
                    log.warning(f"[ai_image] dashscope 任务失败: {q['output']}")
                    return None
            else:
                return None
        else:
            return None
    except Exception as e:  # noqa: BLE001
        log.warning(f"[ai_image] {provider} 生成失败: {e}")
        return None
    log.info(f"[ai_image] {provider} → {out_path}")
    return out_path


if __name__ == "__main__":
    import sys
    out = generate(sys.argv[1], Path(sys.argv[2]),
                   provider=sys.argv[3] if len(sys.argv) > 3 else "openai")
    print(out or "生成失败")
