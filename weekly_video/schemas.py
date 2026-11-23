# -*- coding: utf-8 -*-
"""schemas：canonical artifact 的 JSON Schema 校验（fail-fast）。

所有 artifact 写入 episodes/<ep>/artifacts/ 前必须通过对应 schema 校验。
"""
from __future__ import annotations

import json
from pathlib import Path

PROJ_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_DIR = PROJ_ROOT / "schemas" / "artifacts"

# artifact 名 → schema 文件（与 manifest 的 produces 对齐）
ARTIFACT_SCHEMAS = {
    "news_digest": "news_digest.schema.json",
    "selected_news": "selected_news.schema.json",
    "script": "script.schema.json",
    "scene_plan": "scene_plan.schema.json",
    "asset_manifest": "asset_manifest.schema.json",
    "publish_package": "publish_package.schema.json",
}


def load_schema(name: str) -> dict:
    """按 artifact 名加载 schema"""
    fname = ARTIFACT_SCHEMAS.get(name)
    if not fname:
        raise KeyError(f"未知 artifact: {name}（可选: {list(ARTIFACT_SCHEMAS)}）")
    return json.loads((SCHEMA_DIR / fname).read_text(encoding="utf-8"))


def validate(name: str, data: dict) -> None:
    """校验 artifact 数据，不合法抛 ValidationError（fail-fast）"""
    import jsonschema
    jsonschema.validate(data, load_schema(name))


def write_artifact(ep_dir: Path, name: str, data: dict, filename: str | None = None) -> Path:
    """校验并写入 artifact（唯一合法的 artifact 写入路径）"""
    validate(name, data)
    dest = ep_dir / "artifacts" / (filename or f"{name}.json")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return dest


def read_artifact(ep_dir: Path, filename: str) -> dict:
    """读 artifact"""
    return json.loads((ep_dir / "artifacts" / filename).read_text(encoding="utf-8"))
