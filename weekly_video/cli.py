# -*- coding: utf-8 -*-
"""命令行入口：AI WEEKLY 管线的工具层。

架构纪律：这里只有工具与持久化，没有编排与判断——
阶段顺序、选题、写稿、分镜、审查由 agent 按项目声明的 pipeline_defs manifest 与 skills/ 执行。

工具清单：
  init          建 episode 目录骨架 + project.json
  fetch-digest  拉英文源 RSS + Obsidian 日报 → artifacts/news_digest.json
  tts           OmniVoice 配音（zh/en）
  assets        按 scene_plan 采集素材 → artifacts/asset_manifest.json
  render        scene_plan → HyperFrames → zh/en 成片
  publish       封面/标题/描述/来源清单 → publish/
  checkpoint    状态查询 / 推进 / 人工批准
"""
from __future__ import annotations

import argparse
import json
import logging
import os
from datetime import date, datetime, timedelta
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("cli")

PROJ_ROOT = Path(__file__).resolve().parent.parent


def _load_cfg() -> dict:
    """读 config.yaml"""
    import yaml
    return yaml.safe_load((PROJ_ROOT / "config.yaml").read_text(encoding="utf-8"))


def _apply_proxy(cfg: dict) -> None:
    """代理环境（RSS 拉取 / HF 元数据检查需要）"""
    proxy = cfg.get("assets", {}).get("proxy")
    if proxy:
        os.environ.setdefault("HTTPS_PROXY", proxy)
        os.environ.setdefault("HTTP_PROXY", proxy)


def week_window(week_arg: str | None) -> tuple[date, date]:
    """周窗口 = 窗口终点往前 7 天；终点默认最新日报日期"""
    if week_arg:
        end = datetime.strptime(week_arg, "%Y-%m-%d").date()
    else:
        vault = Path(_load_cfg()["paths"]["vault_daily"])
        dates = []
        for f in vault.glob("AI-News-*.md"):
            try:
                dates.append(datetime.strptime(f.stem.replace("AI-News-", ""), "%Y-%m-%d").date())
            except ValueError:
                continue
        if not dates:
            raise FileNotFoundError("未找到任何 AI-News-*.md 日报")
        end = max(dates)
    return end - timedelta(days=6), end


def iso_week_tag(end) -> str:
    """episode 目录名：日期制（同周多期不冲突）"""
    return f"{end.isoformat()}"


def resolve_episode(args) -> Path:
    """定位 episode 目录：--dir 优先；否则按 --week 匹配；否则取最新"""
    d = getattr(args, "dir", None)
    if d:
        p = Path(d).expanduser()
        return p if p.is_absolute() else PROJ_ROOT / p
    episodes_root = PROJ_ROOT / "episodes"
    week = getattr(args, "week", None)
    if week:
        start, end = week_window(week)
        p = episodes_root / iso_week_tag(end)
        if not (p / "project.json").exists():
            raise FileNotFoundError(f"episode 不存在: {p}（先运行 init）")
        return p
    dirs = [p for p in episodes_root.glob("*/project.json")]
    if not dirs:
        raise FileNotFoundError("episodes/ 下没有任何 episode（先运行 init）")
    return max(dirs, key=lambda p: p.parent.name).parent


# ── init ──────────────────────────────────────────────

def cmd_init(args):
    """建 episode 目录骨架 + project.json（series 归组 + 期号）"""
    start, end = week_window(args.week)
    tag = iso_week_tag(end)
    ep_dir = PROJ_ROOT / "episodes" / tag
    if (ep_dir / "project.json").exists() and not args.force:
        print(f"[init] {ep_dir} 已存在，跳过（--force 重建骨架）")
        return ep_dir
    # 期号：排除本 episode 外的已有 project.json 数 + 1（force 重建时保持期号稳定）
    vol = len([p for p in (PROJ_ROOT / "episodes").glob("*/project.json")
               if p.parent != ep_dir]) + 1
    project = {
        "project_id": tag,
        "series": "ai-weekly",
        "vol": max(vol, 1),
        "week_start": start.isoformat(),
        "week_end": end.isoformat(),
        "iso_week": tag,
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }
    for sub in ["artifacts", "assets/images", "assets/footage", "assets/audio",
                "assets/generated", "renders", "history", "publish"]:
        (ep_dir / sub).mkdir(parents=True, exist_ok=True)
    if not (ep_dir / "decision_log.json").exists():
        (ep_dir / "decision_log.json").write_text("[]", encoding="utf-8")
    (ep_dir / "project.json").write_text(
        json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[init] {project['vol']} 期 · {start}~{end} → {ep_dir}")
    return ep_dir


# ── fetch-digest ──────────────────────────────────────

def cmd_fetch_digest(args):
    """拉取三层英文源 RSS + Obsidian 日报 → 合并去重 → news_digest.json"""
    from datetime import datetime as dt
    from weekly_video import sources, digest
    from weekly_video import schemas

    ep_dir = resolve_episode(args)
    project = json.loads((ep_dir / "project.json").read_text(encoding="utf-8"))
    start = dt.fromisoformat(project["week_start"])
    end = dt.fromisoformat(project["week_end"])
    cfg = _load_cfg()
    _apply_proxy(cfg)
    proxy = cfg.get("assets", {}).get("proxy")

    pool: list[dict] = []
    sources_used = []
    # 完整采集流程：RSS 三层 + 量子位 API + GitHub Trending + HF Papers（日报 skill 方法）
    from weekly_video import collect_full
    full_pool, full_used = collect_full.collect_all(proxy, project["week_start"] + "T00:00:00")
    pool.extend(full_pool)
    sources_used.extend(full_used)
    for src in cfg.get("sources", []):
        items, ok = sources.fetch_rss(src, proxy, start)
        pool.extend(items)
        sources_used.append({"id": src["id"], "tier": src["tier"], "ok": ok, "count": len(items)})

    daily_items, has_daily = digest.collect_daily_items(
        Path(cfg["paths"]["vault_daily"]), start.date(), end.date())
    pool.extend(daily_items)
    sources_used.append({"id": "obsidian-daily", "tier": "digest",
                         "ok": has_daily, "count": len(daily_items)})

    # 跨期去重：data/seen_news.json 记录往期已报道过的 URL/标题键
    seen_path = PROJ_ROOT / "data" / "seen_news.json"
    seen = json.loads(seen_path.read_text(encoding="utf-8")) if seen_path.exists() else {}
    cur_week = project["iso_week"]

    merged = sources.merge_candidates(pool)
    candidates = []
    for it in merged:
        key = sources.normalize_url(it.get("url") or "") or f"title:{sources.title_key(it['title'])}"
        if key in seen and seen[key] != cur_week:
            continue   # 往期已报道，跳过
        seen[key] = cur_week
        candidates.append(it)
    for i, c in enumerate(candidates):
        c["id"] = f"c{i+1:03d}"
        c["first_seen"] = cur_week
        c["visual_potential"] = None   # agent 补齐判断字段

    digest_data = {
        "week": f"{project['week_start']}_{project['week_end']}",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "sources_used": sources_used,
        "candidates": candidates,
    }
    out = schemas.write_artifact(ep_dir, "news_digest", digest_data, "news_digest.json")
    seen_path.parent.mkdir(exist_ok=True)
    seen_path.write_text(json.dumps(seen, ensure_ascii=False, indent=2), encoding="utf-8")

    ok_n = sum(1 for s in sources_used if s["ok"])
    print(f"[fetch-digest] 候选 {len(candidates)} 条（{ok_n}/{len(sources_used)} 源成功）→ {out}")
    for s in sources_used:
        mark = "✓" if s["ok"] else "✗"
        print(f"  {mark} [{s['tier']:<9}] {s['id']}: {s['count']}")
    print("next: agent 按 research-director 补 visual_potential，然后写 research checkpoint")
    return out


# ── tts / assets / render ─────────────────────────────

def cmd_tts(args):
    """OmniVoice 配音（zh/en 双轨）"""
    from weekly_video import tts
    cfg = _load_cfg()
    _apply_proxy(cfg)
    ep_dir = resolve_episode(args)
    langs = args.lang.split(",") if getattr(args, "lang", None) else None
    print(tts.run_tts(ep_dir, force=args.force, langs=langs))


def cmd_assets(args):
    """按 scene_plan.asset_need 采集素材"""
    from weekly_video.fetch_assets import run_assets
    ep_dir = resolve_episode(args)
    print(run_assets(ep_dir, force=args.force))


def cmd_render(args):
    """scene_plan → HyperFrames HTML 项目；--video 时才渲染 MP4（HTML 确认后）"""
    from weekly_video import render
    ep_dir = resolve_episode(args)
    langs = args.lang.split(",") if getattr(args, "lang", None) else None
    print(render.run_render(ep_dir, force=args.force, langs=langs,
                            render_video=bool(getattr(args, "video", False))))


def cmd_knowledge(args):
    """执行知识栏目独立工具，按项目声明选择板书或历史渲染器。"""
    from weekly_video import knowledge, knowledge_board
    if args.operation == "init" and not getattr(args, "dir", None):
        raise ValueError("knowledge init 必须显式提供 --dir，避免误写旧周报目录")
    ep_dir = resolve_episode(args)
    if args.operation in ("audio-inspect", "audio-clean"):
        from weekly_video import audio_cleanup
        operation = audio_cleanup.inspect_heads if args.operation == "audio-inspect" else audio_cleanup.apply_plan
        print(operation(ep_dir))
        return
    if args.operation == "init":
        print(knowledge_board.init_episode(ep_dir, args.source, args.title, args.date))
        return
    project_path = ep_dir / "project.json"
    project = json.loads(project_path.read_text(encoding="utf-8")) if project_path.exists() else {}
    module = knowledge_board if args.operation in ("assets", "build", "cover") and project.get("pipeline") == "knowledge-daily" else knowledge
    print(getattr(module, args.operation)(ep_dir))


def cmd_publish(args):
    """生成发布审核包（封面/来源清单/package 骨架）"""
    from weekly_video.publish import run_publish
    ep_dir = resolve_episode(args)
    print(run_publish(ep_dir))


# ── checkpoint ────────────────────────────────────────

def cmd_checkpoint(args):
    """checkpoint 状态查询 / 推进 / 人工批准"""
    from weekly_video import checkpoint as ckpt
    ep_dir = resolve_episode(args)
    if args.checkpoint_cmd == "status":
        print(ckpt.status_report(ep_dir))
    elif args.checkpoint_cmd == "approve":
        path = ckpt.approve(ep_dir, args.stage, approved_by="user")
        print(f"[approve] {args.stage} → completed (human_approved) → {path}")
    elif args.checkpoint_cmd == "set":
        path = ckpt.write_checkpoint(
            ep_dir, args.stage, args.status,
            partial_progress=json.loads(args.partial) if args.partial else None,
            notes=args.notes)
        print(f"[set] {args.stage} → {args.status} → {path}")


def main():
    p = argparse.ArgumentParser(prog="weekly-video",
                                description="AI WEEKLY 内容引擎（工具层）")
    sub = p.add_subparsers(dest="cmd", required=True)

    def ep_args(sp, need_ep=True):
        sp.add_argument("--week", help="周窗口终点 YYYY-MM-DD（定位 episode）")
        sp.add_argument("--dir", help="episode 目录（优先于 --week）")

    sp = sub.add_parser("init", help="建 episode 目录骨架")
    ep_args(sp, need_ep=False)
    sp.add_argument("--force", action="store_true")
    sp.set_defaults(func=cmd_init)

    sp = sub.add_parser("fetch-digest", help="拉取信息源 → news_digest.json")
    ep_args(sp)
    sp.set_defaults(func=cmd_fetch_digest)

    def _not_ready(name):
        def f(a):
            print(f"[{name}] 该阶段工具尚未接入（对应 Phase 未实施）")
        return f

    sp = sub.add_parser("tts", help="OmniVoice 配音（zh/en）→ narration.{zh,en}.mp3")
    ep_args(sp)
    sp.add_argument("--force", action="store_true")
    sp.add_argument("--lang", help="逗号分隔语言，例如 zh,en；默认 zh（en 按需显式指定）")
    try:
        from weekly_video import tts as tts_mod
        if hasattr(tts_mod, "run_tts"):
            sp.set_defaults(func=cmd_tts)
        else:
            sp.set_defaults(func=_not_ready("tts"))
    except ImportError:
        sp.set_defaults(func=_not_ready("tts"))

    sp = sub.add_parser("assets", help="按 scene_plan 采集素材 → asset_manifest.json")
    ep_args(sp)
    sp.add_argument("--force", action="store_true")
    sp.set_defaults(func=cmd_assets)

    sp = sub.add_parser("render", help="scene_plan → HyperFrames HTML（--video 渲染 MP4）")
    ep_args(sp)
    sp.add_argument("--force", action="store_true")
    sp.add_argument("--lang", help="逗号分隔语言（默认 zh,en）")
    sp.add_argument("--video", action="store_true", help="HTML 确认后渲染 MP4")
    sp.set_defaults(func=cmd_render)

    sp = sub.add_parser("knowledge", help="知识日更：初始化、素材、对齐、板书构建与封面")
    sp.add_argument("operation", choices=["init", "assets", "audio-inspect", "audio-clean", "align", "build", "cover"])
    ep_args(sp)
    sp.add_argument("--source", help="初始化时指定本地知识文档")
    sp.add_argument("--title", help="初始化时指定主题")
    sp.add_argument("--date", help="栏目日期 YYYY-MM-DD；默认今天")
    sp.set_defaults(func=cmd_knowledge)

    sp = sub.add_parser("publish", help="发布审核包 → publish/")
    ep_args(sp)
    sp.add_argument("--force", action="store_true")
    sp.set_defaults(func=cmd_publish)

    sp = sub.add_parser("checkpoint", help="阶段状态管理")
    ep_args(sp)
    sp.add_argument("checkpoint_cmd", choices=["status", "approve", "set"])
    sp.add_argument("--stage")
    sp.add_argument("--status", choices=["in_progress", "awaiting_human", "completed", "failed"])
    sp.add_argument("--partial", help="partial_progress JSON")
    sp.add_argument("--notes")
    sp.set_defaults(func=cmd_checkpoint)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
