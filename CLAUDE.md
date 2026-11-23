# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

AI 周报一分钟视频自动化生产线：消费 Obsidian 中一周的 AI 日报（`AI-News-*.md` 的 TL;DR 区块），产出 9:16 竖屏、约 60 秒、带配音/字幕/配图的成片。

## 常用命令

```bash
uv sync                               # 安装依赖（omnivoice 为本地 path 依赖）
uv run weekly-video make --latest     # 全流程（curate → tts → fetch-assets → render）
uv run weekly-video curate --latest   # 只生成脚本（人工可编辑）
uv run weekly-video tts               # 只配音（读 script.json）
uv run weekly-video fetch-assets      # 只采素材
uv run weekly-video render            # 只渲染
uv run weekly-video <stage> --week 2026-11-23   # 指定周窗口终点
uv run weekly-video <stage> --force   # 忽略已有产物强制重跑
```

无测试套件。验证方式：跑单个阶段检查中间产物（`output/<start>_<end>/` 下的 script.json、audio/、assets/、render/）。

## 流水线架构（5 个阶段，产物全部落盘，单阶段可独立重跑）

```
① curate.py   读 Obsidian 日报 → 打分/分类/配额选 top N → script.json
② tts.py      OmniVoice 逐段合成 audio/<id>.wav → ffmpeg 拼接 narration.mp3 → 时长回写 script.json 的 timing 字段
③ fetch_assets.py  按 source_url 抓 og:image/正文图/GitHub OG 图 → assets/<id>/image.* → 回写 script.json 的 items[].assets
④ render.py   生成 HyperFrames 项目（render/index.html + compositions/*.html）→ lint/check 门禁 → npx hyperframes render → AI-Weekly.mp4
```

关键数据流（改任何阶段前必须理解）：

- **script.json 是人工可编辑的中间产物**：已存在时 curate 跳过（尊重人工编辑），`--force` 重新生成但沿用旧 vol 保持期号稳定。
- **字段逐阶段回写**：tts 写 `timing`（各段秒数，render 靠它排布场景时长）；fetch 写 `items[].assets`（mode/image/video）。各阶段之间只通过 script.json 传递状态。
- **场景顺序固定**：hook → overview → news1..N → opinion → outro，每段 WAV 独立落盘，段间插入 `gap.wav`（`voice.gap_seconds`）后 concat 成 narration.mp3。

## 设计原则（改动必须遵守）

1. **永不因单点失败卡死**：TTS 单段失败重试 1 次后以静音占位（按 4.2 字/秒估时长，标记 `tts_fallback`）；素材走降级链 `video > article_image > og_image > text_card`（text_card 为纯排版卡，render 按有无 image 自动适配）。
2. **幂等可重跑**：各阶段检查产物已存在即跳过。
3. **时长随音频自适应**：render 按 `timing + gap` 计算场景时长，不使用硬编码总长。

## 外部依赖与坑

- **omnivoice**：本地 path 依赖（`/Users/zhangchao/workspace/agent/open-source/VoiceStudio`），TTS 跑在 Apple MPS 上；tts 阶段需代理（config.yaml `assets.proxy`，默认 `http://127.0.0.1:7890`）。
- **渲染**：`npx hyperframes`；自带 Chrome 可能启动挂起，render.py 通过 `PUPPETEER_EXECUTABLE_PATH` 指定 ego lite 浏览器。渲染前有 lint/check 两道门禁，任一失败即中止。
- **图片下载必须用非浏览器 UA**（代码中用 `curl/8.7.1`）：图床 CDN 对浏览器 UA 返回缩略图/异常响应；抓页面解析则用浏览器 UA。下载后校验宽度 ≥600px、文件 ≥8KB 才收。
- **HyperFrames 场景写法**：每个 composition 是 `<template>` 内含 `<style>` + 带 `data-composition-id` 的 `<div id="root">` + paused GSAP timeline 注册到 `window.__timelines`；元素用 `class="clip" data-start data-duration` 控制显隐；中文字体用 `@font-face local('PingFang SC')`。
- 需要 ffmpeg / ffprobe 在 PATH 中。

## 配置

所有可调参数集中在 `config.yaml`：音色 instruct/speed/响度、视频分辨率/目标时长/每期新闻数、Obsidian vault 路径、代理、素材降级链与配额。改配置即生效，无需改代码。
