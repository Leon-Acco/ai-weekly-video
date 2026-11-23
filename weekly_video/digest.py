# -*- coding: utf-8 -*-
"""digest：Obsidian 日报解析并入候选池（research 阶段的工具层）。

复用 curate.py 已验证的 TL;DR 解析与播报清洗函数；
日报在候选池中的角色是"人工初筛层"（tier=digest）。
"""
from __future__ import annotations

import logging
import re
from datetime import date, datetime
from pathlib import Path

from weekly_video.curate import clean_for_speech, RE_BOLD, RE_MD_LINK

log = logging.getLogger("digest")


def parse_daily_tldr(md_path: Path) -> list[dict]:
    """解析一期日报 TL;DR → 候选条目（digest tier）"""
    d = datetime.strptime(md_path.stem.replace("AI-News-", ""), "%Y-%m-%d").date()
    text = md_path.read_text(encoding="utf-8")
    m = re.search(r"TL;DR.*?\n(.*?)(?:\n---|\n#)", text, re.S)
    if not m:
        return []
    items = []
    for line in m.group(1).splitlines():
        line = line.strip()
        if not re.match(r"^\d+\.\s", line):
            continue
        body = re.sub(r"^\d+\.\s*", "", line)
        t = RE_BOLD.search(body)
        title = t.group(1) if t else body.split("（")[0].split("——")[0]
        rest = RE_BOLD.sub("", body)
        part = re.split(r"——|—", rest, maxsplit=1)
        summary = part[1] if len(part) > 1 else title
        summary = summary.split(" — [")[0].split(" —[")[0]
        link = RE_MD_LINK.search(body)
        # TL;DR 一条可能带多个来源链接（如 量子位 + 官方），全部保留备查
        all_links = [m.group(2) for m in RE_MD_LINK.finditer(body)]
        items.append({
            "title": clean_for_speech(title)[:200],
            "summary": clean_for_speech(summary)[:600],
            "url": all_links[0] if all_links else None,
            "extra_urls": all_links[1:],
            "published": d.isoformat(),
            "source_name": md_path.stem,
            "source_tier": "digest",
        })
    return items


def find_window_reports(vault_daily: Path, start: date, end: date) -> list[Path]:
    """窗口期内的日报文件（按日期倒序）"""
    files = []
    for f in vault_daily.glob("AI-News-*.md"):
        try:
            d = datetime.strptime(f.stem.replace("AI-News-", ""), "%Y-%m-%d").date()
        except ValueError:
            continue
        if start <= d <= end:
            files.append((d, f))
    files.sort(key=lambda x: x[0], reverse=True)
    return [f for _, f in files]


def collect_daily_items(vault_daily: Path, start: date, end: date) -> tuple[list[dict], bool]:
    """汇总窗口内所有日报条目。返回 (条目, 是否有日报)"""
    reports = find_window_reports(vault_daily, start, end)
    if not reports:
        log.warning("窗口内未找到 Obsidian 日报（digest 层缺位）")
        return [], False
    items: list[dict] = []
    for rp in reports:
        items.extend(parse_daily_tldr(rp))
    log.info(f"[digest] {len(reports)} 期日报，{len(items)} 条")
    return items, True
