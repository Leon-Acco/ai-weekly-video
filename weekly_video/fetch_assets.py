# -*- coding: utf-8 -*-
"""③ 素材采集：为每条新闻抓取配图 / 视频片段。

采集策略（对应"图片为主 + 点缀视频"）：
- 主路径：source_url 文章页 → og:image / twitter:image meta（量子位文章必有）
- 次路径：正文第一张大 <img>（og 缺失时）
- GitHub 链接：直接用 opengraph.github.com 官方 OG 图
- 视频升级：item["video_url"] 显式配置时用 yt-dlp 截前 N 秒（后续再自动挖掘文章内嵌视频）
- 降级链：video > article_image > og_image > text_card（render 阶段排版兜底）
- 稳定性：单条失败不阻塞，幂等可重跑
"""
from __future__ import annotations

import json
import logging
import re
import subprocess
from pathlib import Path
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("fetch")

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


def _client(proxy: str | None) -> httpx.Client:
    return httpx.Client(
        headers={"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9"},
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
    """下载文件到 dest（后缀按 Content-Type 纠正；带 Referer 过图床防盗链）"""
    try:
        # 注意：图床 CDN 对浏览器 UA 返回缩略/异常响应，图片下载必须用非浏览器 UA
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
    """yt-dlp 截取视频前 N 秒（需系统已装 yt-dlp，走代理）"""
    cmd = ["uv", "run", "yt-dlp",
           "--download-sections", f"*0-{max_seconds}",
           "-f", "mp4", "--no-playlist", "-o", str(dest_mp4), video_url]
    env_extra = {"HTTPS_PROXY": proxy, "HTTP_PROXY": proxy} if proxy else {}
    import os
    env = {**os.environ, **env_extra}
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=180)
        return r.returncode == 0 and dest_mp4.exists()
    except Exception as e:  # noqa: BLE001
        log.warning(f"视频截取失败 {video_url[:80]}: {e}")
        return False


def run(out_dir: Path, force: bool = False) -> dict:
    """主入口：按 script.json 采集素材，结果回写 assets 字段"""
    import yaml
    cfg = yaml.safe_load((Path(__file__).resolve().parent.parent / "config.yaml")
                         .read_text(encoding="utf-8"))
    proxy = cfg.get("assets", {}).get("proxy")
    vmax = float(cfg.get("assets", {}).get("video_max_seconds", 5))

    script_path = out_dir / "script.json"
    script = json.loads(script_path.read_text(encoding="utf-8"))
    assets_dir = out_dir / "assets"

    used_urls: set[str] = set()   # 跨条目去重：避免多条新闻用同一张图
    for item in script["items"]:
        aid = assets_dir / item["id"]
        aid.mkdir(parents=True, exist_ok=True)
        # 已采集且非 force → 跳过（幂等）
        if item.get("assets", {}).get("mode") and not force:
            continue

        mode, img_path, vid_path, img_url = "text_card", None, None, None

        # ① 视频升级（显式配置才启用）
        vurl = item.get("video_url")
        if vurl:
            dest = aid / "clip.mp4"
            if fetch_video_clip(vurl, dest, proxy, vmax):
                mode, vid_path = "video", str(dest)
                log.info(f"  {item['id']} 视频 ✓ {vurl[:60]}")

        # ② 图片（视频成功也抓一张做封面备份）
        if mode == "text_card":
            if item.get("source_url"):
                host = urlparse(item["source_url"]).netloc
                if host.endswith("github.com"):
                    og = github_og(item["source_url"])
                    candidates = [(og, "og_image")] if og else []
                else:
                    candidates = fetch_page_images(item["source_url"], proxy)
                # 依次尝试候选：跨条目去重 + 宽度 ≥600px 才收
                for cand_url, cand_mode in candidates:
                    if cand_url in used_urls:
                        continue
                    for old in aid.glob("image.*"):
                        old.unlink(missing_ok=True)
                    if download(cand_url, aid / "image", proxy,
                                 referer=item.get("source_url")):
                        img_path = str(next(aid.glob("image.*")))
                        if image_width(Path(img_path)) >= 600:
                            mode, img_url = cand_mode, cand_url
                            used_urls.add(cand_url)
                            break
                        log.info(f"  {item['id']} 跳过小图({image_width(Path(img_path))}px)")
                        img_path = None
                if not img_path:
                    mode = "text_card"
            if img_url and download(img_url, aid / "image", proxy,
                                    referer=item.get("source_url")):
                img_path = str(next(aid.glob("image.*")))
                log.info(f"  {item['id']} 图片[{mode}] ✓ {img_url[:60]}")
            else:
                mode = "text_card"   # 降级兜底：纯排版卡
                log.info(f"  {item['id']} 降级为文字卡")

        item["assets"] = {"mode": mode, "image": img_path, "video": vid_path,
                          "image_source": img_url if mode != "text_card" else None}

    script_path.write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
    ok = sum(1 for it in script["items"] if it["assets"]["mode"] != "text_card")
    log.info(f"素材就绪 {ok}/{len(script['items'])} 条 → {assets_dir}")
    return {"with_visual": ok, "total": len(script["items"])}


if __name__ == "__main__":
    import sys
    print(run(Path(sys.argv[1])))
