# -*- coding: utf-8 -*-
"""完整采集流程（对齐用户 AI 日报 skill 的四通道方法）：

1. qbitai_collect   量子位 WordPress API（资讯流，窗口内全量，含正文精读文本）
2. github_trending  GitHub Trending 榜（HTML 解析）+ API 核验总星数
3. hf_papers        HuggingFace Daily Papers（SSR data-props 提取）

三个通道均为确定性工具（无判断），候选池的判断交给 agent。
"""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime
from html import unescape
from urllib.parse import quote

import httpx
from bs4 import BeautifulSoup

log = logging.getLogger("collect_full")

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


def _client(proxy: str | None) -> httpx.Client:
    return httpx.Client(headers={"User-Agent": UA}, proxy=proxy, timeout=30,
                        follow_redirects=True)


def _strip_html(text: str) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", BeautifulSoup(text, "html.parser").get_text(" ", strip=True))


# ── 1. 量子位（WordPress REST API）─────────────────────

def qbitai_collect(proxy: str | None, window_start_iso: str,
                   limit: int = 40) -> tuple[list[dict], bool]:
    """量子位资讯流：wp-json 按时间窗取全量，content.rendered 为全文（精读层）"""
    try:
        after = quote(window_start_iso)
        with _client(proxy) as c:
            r = c.get("https://www.qbitai.com/wp-json/wp/v2/posts"
                      f"?per_page={limit}&orderby=date&order=desc&after={after}"
                      "&_fields=date,link,title,content,excerpt")
            r.raise_for_status()
            posts = r.json()
        items = []
        for p in posts:
            content = _strip_html(p.get("content", {}).get("rendered", ""))
            items.append({
                "title": unescape(p["title"]["rendered"])[:200],
                "summary": (content[:800] if content else
                            _strip_html(p.get("excerpt", {}).get("rendered", ""))[:400]),
                "url": p["link"],
                "published": p["date"][:10],
                "source_name": "量子位",
                "source_tier": "media",
                "full_text_len": len(content),
            })
        log.info(f"[量子位] {len(items)} 条（窗口 {window_start_iso[:10]} 起）")
        return items, True
    except Exception as e:  # noqa: BLE001
        log.warning(f"[量子位] 采集失败: {e}")
        return [], False


# ── 2. GitHub Trending ─────────────────────────────────

def github_trending(proxy: str | None, verify_stars: bool = True,
                    limit: int = 15) -> tuple[list[dict], bool]:
    """Trending 榜解析 + API 核验总星（对齐日报 skill 的核星纪律）"""
    import time as time_mod
    try:
        with _client(proxy) as c:
            r = c.get("https://github.com/trending")
            r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        rows = soup.select("article.Box-row")[:limit]
        items, repos = [], []
        for row in rows:
            a = row.select_one("h2 a")
            if not a:
                continue
            repo = a.get("href", "").strip("/")
            desc = row.select_one("p")
            today_star = row.select_one("span.d-inline-block-float-right")
            items.append({
                "title": repo,
                "summary": (desc.get_text(strip=True) if desc else "")[:400],
                "url": f"https://github.com/{repo}",
                "published": datetime.now().date().isoformat(),
                "source_name": "GitHub Trending",
                "source_tier": "community",
                "today_stars": (today_star.get_text(strip=True).replace(" stars today", "")
                                if today_star else None),
            })
            repos.append(repo)
        # API 核验总星
        if verify_stars:
            with httpx.Client(timeout=20) as c:   # api.github.com 不走代理直连
                for it in items:
                    try:
                        q = c.get(f"https://api.github.com/repos/{it['title']}",
                                  headers={"Accept": "application/vnd.github+json"}).json()
                        it["total_stars"] = q.get("stargazers_count")
                        time_mod.sleep(0.3)
                    except Exception:  # noqa: BLE001
                        it["total_stars"] = None
        log.info(f"[GitHub Trending] {len(items)} 仓（星数{'已' if verify_stars else '未'}核验）")
        return items, True
    except Exception as e:  # noqa: BLE001
        log.warning(f"[GitHub Trending] 采集失败: {e}")
        return [], False


# ── 3. HuggingFace Daily Papers ────────────────────────

def hf_papers(proxy: str | None, limit: int = 20) -> tuple[list[dict], bool]:
    """HF Papers SSR data-props 提取（日报 skill 同方法）"""
    try:
        with _client(proxy) as c:
            r = c.get("https://huggingface.co/papers")
            r.raise_for_status()
        papers = []
        for m in re.finditer(r'data-props="([^"]{100,})"', r.text):
            try:
                data = json.loads(unescape(m.group(1)))
            except Exception:  # noqa: BLE001
                continue
            dp = data.get("dailyPapers") or data.get("papers")
            if dp:
                papers = dp
                break
        if not papers:
            return [], False
        papers = papers[:limit]
        items = []
        for p in papers:
            paper = p.get("paper", p)
            items.append({
                "title": (paper.get("title") or "")[:200],
                "summary": (paper.get("summary") or "")[:500],
                "url": f"https://huggingface.co/papers/{paper.get('id', '')}",
                "published": (paper.get("publishedAt") or "")[:10] or None,
                "source_name": "HF Daily Papers",
                "source_tier": "community",
                "upvotes": p.get("paper", {}).get("upvotes") or paper.get("upvotes"),
            })
        items = [i for i in items if i["title"]]
        log.info(f"[HF Papers] {len(items)} 篇")
        return items, True
    except Exception as e:  # noqa: BLE001
        log.warning(f"[HF Papers] 采集失败: {e}")
        return [], False


def collect_all(proxy: str | None, window_start_iso: str) -> tuple[list[dict], list[dict]]:
    """完整采集流程。返回 (条目, sources_used)"""
    pool, used = [], []
    qb_items, ok = qbitai_collect(proxy, window_start_iso)
    pool.extend(qb_items)
    used.append({"id": "qbitai-api", "tier": "media", "ok": ok, "count": len(qb_items)})

    gh_items, ok = github_trending(proxy)
    pool.extend(gh_items)
    used.append({"id": "github-trending", "tier": "community", "ok": ok, "count": len(gh_items)})

    hf_items, ok = hf_papers(proxy)
    pool.extend(hf_items)
    used.append({"id": "hf-papers", "tier": "community", "ok": ok, "count": len(hf_items)})
    return pool, used
