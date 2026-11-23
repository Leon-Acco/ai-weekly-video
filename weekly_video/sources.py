# -*- coding: utf-8 -*-
"""sources：英文信息源 RSS 采集（research 阶段的工具层）。

设计：
- 三层信息源（official/community/media），清单在 config.yaml `sources`
- 单源失败不阻塞（降级纪律），失败记录在返回值里
- 条目统一为 digest 候选结构；HTML 摘要清洗为纯文本
"""
from __future__ import annotations

import logging
import re
import time as time_mod
from datetime import datetime, timedelta
from urllib.parse import urlsplit, parse_qs

import feedparser
import httpx
from bs4 import BeautifulSoup

log = logging.getLogger("sources")

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


def _strip_html(text: str) -> str:
    """RSS summary 里的 HTML 清洗为纯文本"""
    if not text:
        return ""
    soup = BeautifulSoup(text, "html.parser")
    return re.sub(r"\s+", " ", soup.get_text(" ", strip=True)).strip()


def _entry_date(entry) -> datetime | None:
    """解析 feedparser 条目的发布时间（失败返回 None）"""
    for key in ("published_parsed", "updated_parsed"):
        st = entry.get(key)
        if st:
            try:
                return datetime.fromtimestamp(time_mod.mktime(st))
            except Exception:  # noqa: BLE001
                continue
    return None


def normalize_url(url: str) -> str:
    """URL 规范化：去 utm/query/fragment，用于跨源去重"""
    if not url:
        return ""
    p = urlsplit(url)
    return f"{p.netloc.lower().removeprefix('www.')}{p.path.rstrip('/')}"


def title_key(title: str) -> str:
    """标题去重键：前 48 字符小写去标点（跨源标题略有差异）"""
    t = re.sub(r"[^\w\s]", "", title.lower())
    return re.sub(r"\s+", " ", t).strip()[:48]


def fetch_rss(source: dict, proxy: str | None, window_start: datetime) -> tuple[list[dict], bool]:
    """拉取单个 RSS 源，过滤到时间窗。返回 (条目列表, 是否成功)"""
    sid = source["id"]
    try:
        headers = {"User-Agent": UA, "Accept": "application/rss+xml, application/xml, text/xml, */*"}
        with httpx.Client(headers=headers, proxy=proxy, timeout=30,
                          follow_redirects=True) as c:
            r = c.get(source["url"])
            r.raise_for_status()
        feed = feedparser.parse(r.content)
        items = []
        for e in feed.entries:
            dt = _entry_date(e)
            # 无日期条目保留（由 agent 判断时效），有日期但在窗外的丢弃
            if dt is not None and dt < window_start:
                continue
            items.append({
                "title": _strip_html(e.get("title", "")),
                "summary": _strip_html(e.get("summary", ""))[:600],
                "url": e.get("link"),
                "published": dt.date().isoformat() if dt else None,
                "source_name": sid,
                "source_tier": source["tier"],
            })
        items = [i for i in items if i["title"]]
        log.info(f"[{sid}] {len(items)} 条")
        return items, True
    except Exception as e:  # noqa: BLE001
        log.warning(f"[{sid}] 拉取失败: {e}")
        return [], False


def merge_candidates(pool: list[dict]) -> list[dict]:
    """跨源去重合并：同 URL 或同标题键视为同一事件，保留信息最全一条，记录 merged_from"""
    tier_rank = {"official": 0, "community": 1, "media": 2, "digest": 3}
    merged: dict[str, dict] = {}
    order: list[str] = []
    for it in sorted(pool, key=lambda x: tier_rank.get(x["source_tier"], 9)):
        key = normalize_url(it.get("url") or "") or f"title:{title_key(it['title'])}"
        if key in merged:
            old = merged[key]
            old.setdefault("merged_from", [old["source_name"]])
            if it["source_name"] not in old["merged_from"]:
                old["merged_from"].append(it["source_name"])
            # 摘要取更长的那个
            if len(it["summary"]) > len(old["summary"]):
                old["summary"] = it["summary"]
            continue
        it = {**it, "merged_from": [it["source_name"]]}
        merged[key] = it
        order.append(key)
    return [merged[k] for k in order]
