# -*- coding: utf-8 -*-
"""命令行入口：编排周报视频流水线的各阶段。

用法：
  weekly-video curate --latest [--force]     ① 生成周报脚本
  weekly-video tts [--force]                 ② 配音（读 output/<week>/script.json）
  weekly-video fetch-assets                  ③ 素材采集（待实现）
  weekly-video render                        ④ 渲染（待实现）
  weekly-video make --latest                 全流程
"""
from __future__ import annotations

import argparse
import os
from datetime import date, datetime, timedelta
from pathlib import Path

PROJ_ROOT = Path(__file__).resolve().parent.parent


def latest_report_date() -> date:
    """找 Obsidian 日报目录里最近一期的日期"""
    import yaml
    cfg = yaml.safe_load((PROJ_ROOT / "config.yaml").read_text(encoding="utf-8"))
    vault = Path(cfg["paths"]["vault_daily"])
    dates = []
    for f in vault.glob("AI-News-*.md"):
        try:
            dates.append(datetime.strptime(f.stem.replace("AI-News-", ""), "%Y-%m-%d").date())
        except ValueError:
            continue
    if not dates:
        raise FileNotFoundError("未找到任何 AI-News-*.md 日报")
    return max(dates)


def resolve_out_dir(args) -> Path:
    """周窗口 = 窗口终点往前 7 天；产物目录 output/<start>_<end>"""
    end = (datetime.strptime(args.week, "%Y-%m-%d").date()
           if getattr(args, "week", None) else latest_report_date())
    start = end - timedelta(days=6)
    return PROJ_ROOT / "output" / f"{start.isoformat()}_{end.isoformat()}"


def stage_curate(args):
    from weekly_video import curate
    end = (datetime.strptime(args.week, "%Y-%m-%d").date()
           if args.week else latest_report_date())
    out = resolve_out_dir(args)
    curate.run(out, end, force=args.force)


def stage_tts(args):
    from weekly_video import tts
    out = resolve_out_dir(args)
    # 代理环境（HF 元数据检查 / 首次 wheel 拉取需要）
    proxy = None
    import yaml
    cfg = yaml.safe_load((PROJ_ROOT / "config.yaml").read_text(encoding="utf-8"))
    proxy = cfg.get("assets", {}).get("proxy")
    if proxy:
        os.environ.setdefault("HTTPS_PROXY", proxy)
        os.environ.setdefault("HTTP_PROXY", proxy)
    print(tts.run(out, force=args.force))


def stage_fetch(args):
    from weekly_video import fetch_assets
    out = resolve_out_dir(args)
    print(fetch_assets.run(out, force=args.force))


def stage_render(args):
    from weekly_video import render
    out = resolve_out_dir(args)
    print(render.run(out, force=args.force))


def stage_make(args):
    stage_curate(args)
    stage_tts(args)
    stage_fetch(args)
    stage_render(args)


def main():
    p = argparse.ArgumentParser(prog="weekly-video",
                                description="AI 周报一分钟视频自动化生产线")
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp):
        sp.add_argument("--latest", action="store_true", help="使用最新日报日期（默认行为）")
        sp.add_argument("--week", help="周窗口终点 YYYY-MM-DD（默认最新日报日期）")
        sp.add_argument("--force", action="store_true", help="忽略已有产物强制重跑")

    for name, fn in [("curate", stage_curate), ("tts", stage_tts),
                     ("fetch-assets", stage_fetch), ("render", stage_render),
                     ("make", stage_make)]:
        sp = sub.add_parser(name)
        common(sp)
        sp.set_defaults(func=fn)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
