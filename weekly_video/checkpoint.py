# -*- coding: utf-8 -*-
"""checkpoint：episode 阶段状态机（移植 OpenMontage lib/checkpoint.py 的模式）。

职责（仅持久化与门禁，不含编排判断）：
- get_next_stage：扫描 checkpoint 文件，返回第一个未完成阶段（断点续跑的唯一依据）
- write_checkpoint：原子写 + schema 校验 + 人工门强制（门阶段 completed 必须 human_approved）
- approve：人工批准后置 completed + human_approved=True
- 旧 checkpoint 归档 history/
"""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import yaml

PROJ_ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = PROJ_ROOT / "pipeline_defs" / "weekly-news.yaml"
CKPT_SCHEMA = PROJ_ROOT / "schemas" / "checkpoints" / "checkpoint.schema.json"

# 与 manifest 对齐的阶段顺序与门（启动时加载，单一事实源在 weekly-news.yaml）
def load_manifest(ep_dir: Path | None = None) -> dict:
    """按项目显式声明读取管线；未声明时保持原周报行为。"""
    manifest_path = MANIFEST_PATH
    if ep_dir is not None and (ep_dir / "project.json").exists():
        project = json.loads((ep_dir / "project.json").read_text(encoding="utf-8"))
        pipeline = project.get("pipeline", "weekly-news")
        if pipeline not in ("weekly-news", "knowledge-daily"):
            raise ValueError(f"不支持的管线: {pipeline}")
        manifest_path = PROJ_ROOT / "pipeline_defs" / f"{pipeline}.yaml"
    with open(manifest_path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _stages(ep_dir: Path | None = None) -> list[dict]:
    """读取当前项目的阶段列表。"""
    return load_manifest(ep_dir)["stages"]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _ckpt_path(ep_dir: Path, stage: str) -> Path:
    return ep_dir / f"checkpoint_{stage}.json"


def _validate_ckpt(data: dict) -> None:
    """按 checkpoint schema 校验（fail-fast）"""
    import jsonschema
    schema = json.loads(CKPT_SCHEMA.read_text(encoding="utf-8"))
    jsonschema.validate(data, schema)


def is_gate(stage: str, ep_dir: Path | None = None) -> bool:
    """判断该阶段是否为当前项目管线的人工门。"""
    for s in _stages(ep_dir):
        if s["id"] == stage:
            return bool(s.get("human_approval_default"))
    raise KeyError(f"manifest 中不存在阶段: {stage}")


def write_checkpoint(ep_dir: Path, stage: str, status: str, *,
                     human_approved: bool | None = None,
                     artifacts: list[str] | None = None,
                     partial_progress: dict | None = None,
                     notes: str | None = None,
                     error: str | None = None) -> Path:
    """写 checkpoint（原子写 + 校验 + 门强制）"""
    # 门强制：门阶段置 completed 必须带人工批准，否则 GATE VIOLATION
    if status == "completed" and is_gate(stage, ep_dir) and not human_approved:
        raise PermissionError(
            f"GATE VIOLATION: 阶段 [{stage}] 是人工审批门，"
            f"必须经 `weekly-video checkpoint approve` 批准后才能置 completed"
        )
    data = {
        "stage": stage,
        "status": status,
        "updated_at": _now(),
        "human_approved": human_approved,
        "artifacts": artifacts or [],
        "partial_progress": partial_progress,
        "notes": notes,
        "error": error,
    }
    _validate_ckpt(data)

    ep_dir.mkdir(parents=True, exist_ok=True)
    dest = _ckpt_path(ep_dir, stage)
    # 已有 checkpoint 归档到 history/（版本可追溯）
    if dest.exists():
        hist = ep_dir / "history"
        hist.mkdir(exist_ok=True)
        ts = datetime.now().strftime("%Y%m%dT%H%M%S")
        dest.rename(hist / f"checkpoint_{stage}.{ts}.json")

    # 原子写：tmp + os.replace
    fd, tmp = tempfile.mkstemp(dir=ep_dir, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, dest)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return dest


def read_checkpoint(ep_dir: Path, stage: str) -> dict | None:
    """读某阶段 checkpoint（不存在返回 None）"""
    p = _ckpt_path(ep_dir, stage)
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def get_next_stage(ep_dir: Path) -> tuple[str, dict | None]:
    """返回 (下一个该做的阶段, 其已有 checkpoint 或 None)。

    规则：第一个没有 completed checkpoint 的阶段即断点位置；
    门阶段若停留在 awaiting_human，则返回该阶段并提示等待批准。
    """
    for s in _stages(ep_dir):
        ckpt = read_checkpoint(ep_dir, s["id"])
        if ckpt is None:
            return s["id"], None
        if ckpt["status"] == "failed":
            return s["id"], ckpt
        if ckpt["status"] != "completed":
            return s["id"], ckpt
    return "__done__", None


def approve(ep_dir: Path, stage: str, approved_by: str = "user") -> Path:
    """人工批准门阶段 → completed + human_approved=True"""
    if not is_gate(stage, ep_dir):
        raise ValueError(f"阶段 [{stage}] 不是人工门，无需批准")
    ckpt = read_checkpoint(ep_dir, stage)
    if ckpt is None:
        raise FileNotFoundError(f"阶段 [{stage}] 尚无 checkpoint，无法批准")
    return write_checkpoint(
        ep_dir, stage, "completed",
        human_approved=True, artifacts=ckpt.get("artifacts"),
        partial_progress=ckpt.get("partial_progress"),
        notes=(ckpt.get("notes") or "") + f" | approved_by: {approved_by}",
    )


def status_report(ep_dir: Path) -> str:
    """人可读的状态报告（供 agent 与用户查看）"""
    lines = [f"episode: {ep_dir.name}"]
    for s in _stages(ep_dir):
        ckpt = read_checkpoint(ep_dir, s["id"])
        gate = " [人工门]" if s.get("human_approval_default") else ""
        if ckpt is None:
            lines.append(f"  ○ {s['id']}{gate} — 未开始")
        else:
            mark = {"completed": "✓", "in_progress": "◐", "awaiting_human": "⏸",
                    "failed": "✗"}.get(ckpt["status"], "?")
            extra = f"（{ckpt['notes']}）" if ckpt.get("notes") else ""
            lines.append(f"  {mark} {s['id']}{gate} — {ckpt['status']} {extra}".rstrip())
    nxt, ckpt = get_next_stage(ep_dir)
    if nxt == "__done__":
        lines.append("→ 全部阶段完成")
    elif ckpt and ckpt["status"] == "awaiting_human":
        lines.append(f"→ 当前停在人工门 [{nxt}]，等待批准：`weekly-video checkpoint approve --stage {nxt}`")
    else:
        lines.append(f"→ 下一阶段: {nxt}")
    return "\n".join(lines)
