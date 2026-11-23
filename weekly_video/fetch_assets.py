# -*- coding: utf-8 -*-
"""assets 工具：按 scene_plan 的 asset_need 采集真实素材 → asset_manifest.json。

降级链：video > article_image > og_image > text_card（永不因下载失败卡死）。
每条素材记录 provenance（source_url + license_note）——可信度底线。
product_screenshot 等 agent 自制素材由 agent 补登 manifest，工具只做自动采集部分。
"""
from __future__ import annotations

import json
import logging
import re
import subprocess
from pathlib import Path
from urllib.parse import urlparse

import httpx
import yaml
from bs4 import BeautifulSoup

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("assets")

PROJ_ROOT = Path(__file__).resolve().parent.parent
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

# license 提示语（人工审核与发布披露的依据）
LICENSE_GITHUB_OG = "GitHub 官方 OG 图（github.com 生成）"
LICENSE_ARTICLE_FMT = "文章官方配图，来源 {url}"
LICENSE_AI = "AI-GENERATED（须按平台要求披露）"


def _load_cfg() -> dict:
    with open(PROJ_ROOT / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _client(proxy: str | None) -> httpx.Client:
    return httpx.Client(
        headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8"},
        proxy=proxy, timeout=30, follow_redirects=True,
    )


def _srcset_best(srcset: str) -> tuple[str | None, int]:
    """从 srcset 里取最大宽度的版本。返回 (URL, 宽度)"""
    best, best_w = None, 0
    for part in srcset.split(","):
        seg = part.strip().split()
        if len(seg) >= 1 and seg[0].startswith("http"):
            w = int(seg[1].rstrip("wx")) if len(seg) > 1 and seg[1].rstrip("wx").isdigit() else 0
            if w >= best_w:
                best, best_w = seg[0], w
    return best, best_w


def fetch_page_images(url: str, proxy: str | None) -> list[tuple[str, str]]:
    """抓文章页，返回按优先级排序的候选图 [(URL, 模式), ...]"""
    with _client(proxy) as c:
        r = c.get(url)
        r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    candidates: list[tuple[str, int, str]] = []   # (URL, 估计宽度, 模式)

    # 1) OG / Twitter meta（logo/图标类 og 无效）
    for sel in ["meta[property='og:image']",
                "meta[name='twitter:image']",
                "meta[name='twitter:image:src']"]:
        tag = soup.select_one(sel)
        val = tag.get("content", "") if tag else ""
        if val.startswith("http") and not re.search(r"(logo|icon|avatar|qrcode|default)", val, re.I):
            candidates.append((val, 1200, "og_image"))

    # 2) 正文图：优先 srcset 最大宽度版本，其次 src
    for img in soup.find_all("img"):
        if re.search(r"(logo|icon|avatar|qrcode|share_|default|qrcode)", str(img.get("class", "")), re.I):
            continue
        srcset = img.get("srcset") or ""
        if srcset:
            best, w = _srcset_best(srcset)
            if best and w >= 600 and not re.search(r"(logo|icon|avatar|qrcode|default)", best, re.I):
                candidates.append((best, w, "article_image"))
                continue
        src = img.get("src") or img.get("data-src") or ""
        if not src.startswith("http"):
            continue
        if re.search(r"(logo|icon|avatar|qrcode|share_|default)", src, re.I):
            continue
        if "/wp-content/uploads/" not in src:
            continue   # 只信任内容上传目录
        candidates.append((src, 600, "article_image"))

    # 去重并按宽度降序
    seen, out = set(), []
    for u, w, m in sorted(candidates, key=lambda x: x[1], reverse=True):
        if u not in seen:
            seen.add(u)
            out.append((u, m))
    return out


def github_og(url: str) -> str | None:
    """GitHub 仓库链接 → 官方 OG 图"""
    m = re.match(r"https?://github\.com/([\w.-]+)/([\w.-]+)", url)
    return f"https://opengraph.github.com/{m.group(1)}/{m.group(2)}.png" if m else None


def download(url: str, dest: Path, proxy: str | None, referer: str | None = None) -> bool:
    """下载文件到 dest（后缀按 Content-Type 纠正；带 Referer 过防盗链）。

    坑（已验证）：图床 CDN 对浏览器 UA 返回缩略/异常响应，下载必须用非浏览器 UA。
    """
    try:
        headers = {"User-Agent": "curl/8.7.1", "Accept": "*/*"}
        if referer:
            headers["Referer"] = referer
        with httpx.Client(headers=headers, proxy=proxy, timeout=30,
                          follow_redirects=True) as c:
            with c.stream("GET", url) as r:
                r.raise_for_status()
                ctype = r.headers.get("content-type", "")
                if "jpeg" in ctype or "jpg" in ctype:
                    dest = dest.with_suffix(".jpg")
                elif "png" in ctype:
                    dest = dest.with_suffix(".png")
                elif "webp" in ctype:
                    dest = dest.with_suffix(".webp")
                with open(dest, "wb") as f:
                    for chunk in r.iter_bytes(65536):
                        f.write(chunk)
        # 极小文件多为占位图，视为失败
        if dest.stat().st_size < 8192:
            dest.unlink(missing_ok=True)
            return False
        return True
    except Exception as e:  # noqa: BLE001
        log.warning(f"下载失败 {url[:80]}: {e}")
        return False


def image_width(path: Path) -> int:
    """ffprobe 读图片宽度（失败返回 0）"""
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width", "-of", "csv=p=0", str(path)],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        return int(out or 0)
    except Exception:  # noqa: BLE001
        return 0


def fetch_video_clip(video_url: str, dest_mp4: Path, proxy: str | None,
                     max_seconds: float) -> bool:
    """yt-dlp 截取视频前 N 秒（走代理）"""
    cmd = ["uv", "run", "--no-sync", "yt-dlp",
           "--download-sections", f"*0-{max_seconds}",
           "-f", "mp4", "--no-playlist", "-o", str(dest_mp4), video_url]
    import os
    env_extra = {"HTTPS_PROXY": proxy, "HTTP_PROXY": proxy} if proxy else {}
    env = {**os.environ, **env_extra}
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=180)
        return r.returncode == 0 and dest_mp4.exists()
    except Exception as e:  # noqa: BLE001
        log.warning(f"视频截取失败 {video_url[:80]}: {e}")
        return False


def _candidate_images(url: str, proxy: str | None) -> list[tuple[str, str]]:
    """一个 URL 的图片候选（GitHub 走官方 OG；其余抓页面）"""
    if not url:
        return []
    host = urlparse(url).netloc
    if host.endswith("github.com"):
        og = github_og(url)
        return [(og, "og_image")] if og else []
    try:
        return fetch_page_images(url, proxy)
    except Exception as e:  # noqa: BLE001
        log.warning(f"页面解析失败 {url[:80]}: {e}")
        return []


def collect_scene_asset(scene: dict, ep_dir: Path, proxy: str | None,
                        vmax: float, used_urls: set[str]) -> tuple[dict, dict]:
    """为单个场景采集素材。返回 (manifest entry, failed_attempt 或 None)"""
    need = scene.get("asset_need") or {}
    sid = scene["id"]
    kind = need.get("kind", "article_image")
    images_dir = ep_dir / "assets" / "images"
    footage_dir = ep_dir / "assets" / "footage"
    images_dir.mkdir(parents=True, exist_ok=True)
    footage_dir.mkdir(parents=True, exist_ok=True)

    # AI 生成画面：工具不生成，登记占位交 agent
    if kind == "generated_visual":
        return ({"scene_id": sid, "mode": "generated_visual", "path": None,
                 "source_url": None, "license_note": LICENSE_AI,
                 "width": None, "duration_seconds": None}, None)

    url = need.get("url")
    # ① 视频片段
    if kind == "video_clip" and url:
        dest = footage_dir / f"{sid}.mp4"
        if fetch_video_clip(url, dest, proxy, vmax):
            return ({"scene_id": sid, "mode": "video", "path": str(dest.relative_to(ep_dir)),
                     "source_url": url, "license_note": LICENSE_ARTICLE_FMT.format(url=url),
                     "width": None, "duration_seconds": vmax}, None)
        log.info(f"  {sid} 视频失败，降级图片")

    # ② 图片：依次尝试候选（跨场景去重 + 宽度 ≥600）
    for cand_url, cand_mode in _candidate_images(url, proxy):
        if not cand_url or cand_url in used_urls:
            continue
        dest = images_dir / sid
        for old in images_dir.glob(f"{sid}.*"):
            old.unlink(missing_ok=True)
        if download(cand_url, dest, proxy, referer=url):
            actual = next(images_dir.glob(f"{sid}.*"))
            w = image_width(actual)
            if w >= 600:
                used_urls.add(cand_url)
                return ({"scene_id": sid, "mode": cand_mode,
                         "path": str(actual.relative_to(ep_dir)),
                         "source_url": cand_url,
                         "license_note": LICENSE_ARTICLE_FMT.format(url=url),
                         "width": w, "duration_seconds": None}, None)
            log.info(f"  {sid} 跳过小图({w}px)")
    # ③ 降级兜底：文字卡
    return ({"scene_id": sid, "mode": "text_card", "path": None,
             "source_url": url, "license_note": None,
             "width": None, "duration_seconds": None}, {
        "scene_id": sid, "url": url or "(无 URL)", "error": "无可采素材，降级 text_card"})


def run_assets(ep_dir: Path, force: bool = False) -> Path:
    """主入口：scene_plan.asset_need → 素材落盘 + asset_manifest.json（fail-fast 校验）"""
    from weekly_video import schemas

    cfg = _load_cfg()
    proxy = cfg.get("assets", {}).get("proxy")
    vmax = float(cfg.get("assets", {}).get("video_max_seconds", 5))

    plan = schemas.read_artifact(ep_dir, "scene_plan.json")
    existing = {}
    mf_path = ep_dir / "artifacts" / "asset_manifest.json"
    if mf_path.exists() and not force:
        existing = {e["scene_id"]: e for e in schemas.read_artifact(ep_dir, "asset_manifest.json")["entries"]}

    used_urls: set[str] = set()
    entries: list[dict] = []
    failed: list[dict] = []
    scenes = [sc for sc in plan["scenes"] if sc.get("asset_need")]
    for sc in scenes:
        if sc["id"] in existing and existing[sc["id"]]["mode"] != "text_card" and not force:
            entries.append(existing[sc["id"]])   # 幂等：已成功的跳过
            if existing[sc["id"]].get("source_url"):
                used_urls.add(existing[sc["id"]]["source_url"])
            continue
        entry, fail = collect_scene_asset(sc, ep_dir, proxy, vmax, used_urls)
        entries.append(entry)
        if fail:
            failed.append(fail)
        log.info(f"  {sc['id']}: {entry['mode']}" + (f" ← {entry['source_url'][:60]}" if entry.get("source_url") else ""))

    manifest = {"week": plan["week"], "entries": entries, "failed_attempts": failed}
    out = schemas.write_artifact(ep_dir, "asset_manifest", manifest, "asset_manifest.json")
    ok = sum(1 for e in entries if e["mode"] != "text_card")
    log.info(f"素材就绪 {ok}/{len(entries)} → {out}")
    return out


if __name__ == "__main__":
    import sys
    print(run_assets(Path(sys.argv[1])))
