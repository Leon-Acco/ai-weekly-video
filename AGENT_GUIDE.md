# AGENT_GUIDE.md — AI WEEKLY 内容引擎 · Agent 操作契约

> 本文件是 agent 在本仓库内的一切生产行为的唯一权威指令集。
> 所有规则集中于此，其他入口文件（CLAUDE.md 等）只做指针，不承载规则。

## Rule Zero：一切生产必须走管线

- 每期周报 = 一个 episode 项目（`episodes/<YYYY>-Www/`），按 `pipeline_defs/weekly-news.yaml` 推进；**AI 知识日更**独立放在 `knowledge/<日期>-<主题>/`，在 `project.json` 显式声明 `pipeline: knowledge-daily`，按 `pipeline_defs/knowledge-daily.yaml` 与 `styles/ai-knowledge.yaml` 推进。未声明管线的旧项目保持周报行为。
- **禁止** ad-hoc 脚本绕过管线直接产出成品；**禁止** 在 Python 里添加阶段编排或判断逻辑——Python 只提供工具与持久化，判断（选题/写稿/分镜/审查）由你（agent）完成。
- 每个阶段开工前：`uv run weekly-video checkpoint status --dir <episode>` 确认当前阶段；收工时写 checkpoint。
- 产物只准写进当前 episode 目录；写到别处视为无效。

## 核心循环

```
status 确认阶段 → 读该阶段 director skill → 调用 CLI 工具 → 按 meta/reviewer.md 自审
→ 写 checkpoint → 若是人工门：present and stop（等用户批准）
```

## 人工审批门（binding，不可跳过）

新闻周报的三个门：**select（新闻审核）→ script（脚本审核）→ compose（成片审核）**，原有规则不变。知识日更使用独立 manifest 的审批配置；用户已明确要求按参考统一、连续执行且不再逐段询问时，记录该授权，阶段内由 agent 自审，最终停在 compose 成片审核，不把技术通过当作用户认可。

- 到达人工门时：向用户展示该阶段产物的完整内容（评分依据、脚本全文、成片路径），然后**结束回合等待批准**。不要自行继续。
- 批准方式：用户明确同意后，`uv run weekly-video checkpoint approve --stage <stage> --dir <episode>`。
- 用户此前的"全权委托"不豁免任何门；如用户明确要求连续执行某段，把该授权追加进 `decision_log.json`。

## 决策审计（decision_log.json）

- append-only；修改决策 = 追加同 `(category, subject)` 的新条目，不改旧条目。
- 每次选题、每次更换信息源/provider、每次偏离 skill 指令，都必须记录：时间、category、subject、decision、reason、alternatives。
- 选题理由（为什么选这 3 条、为什么这个主题）是必记项——这是栏目判断力的沉淀。

## 三层知识地图（按序阅读，不要跳层）

| 层 | 位置 | 回答的问题 |
|---|---|---|
| 1 | `pipeline_defs/weekly-news.yaml` / `pipeline_defs/knowledge-daily.yaml` | 当前项目有哪些阶段、产物契约是什么 |
| 2 | `skills/` | 每个阶段怎么做好（导演指令 + 质量标准） |
| 3 | `weekly_video/` 源码 | 工具的参数与行为（仅调试/审计时读） |

开工某阶段前必须先读对应 director skill；自审前读 `skills/meta/reviewer.md`；写 checkpoint 前读 `skills/meta/checkpoint-protocol.md`。

## 工具清单（CLI）

```
uv run weekly-video init --week YYYY-MM-DD      # 建 episode 目录 + project.json
uv run weekly-video fetch-digest --dir <ep>     # 拉英文源 RSS + Obsidian 日报 → news_digest.json
uv run weekly-video tts --dir <ep>              # OmniVoice 配音（zh/en，读 artifacts/script.*.json）
uv run weekly-video assets --dir <ep>           # 按 asset_need 采集素材 → asset_manifest.json
uv run weekly-video render --dir <ep>           # scene_plan → HyperFrames → zh/en 成片（含 lint/check 门禁）
uv run weekly-video publish --dir <ep>          # 封面/标题/描述/来源清单 → publish/
uv run weekly-video checkpoint status|approve --dir <ep>
# 知识日更专用工具（stage 编排由 agent 按 knowledge-daily manifest 执行）
uv run weekly-video knowledge init --dir <ep> --source <文档> --title <主题>
uv run weekly-video knowledge assets --dir <ep>
uv run weekly-video knowledge audio-inspect --dir <ep>
uv run weekly-video knowledge audio-clean --dir <ep>
uv run weekly-video knowledge align --dir <ep>
uv run weekly-video knowledge build --dir <ep>
uv run weekly-video knowledge cover --dir <ep>
```

## 已知坑（历史验证，不要踩）

1. **图片下载必须用非浏览器 UA**（fetch_assets 已内置 `curl/8.7.1`）：图床 CDN 对浏览器 UA 返回缩略图；抓页面解析则用浏览器 UA。下载后校验宽度 ≥600px、文件 ≥8KB。
2. **渲染必须指定 ego lite 浏览器**（render.py 已内置 `PUPPETEER_EXECUTABLE_PATH`）：HyperFrames 自带 Chrome 可能启动挂起。lint/check 失败即中止，不得跳过门禁渲染。
3. **OmniVoice 跑 Apple MPS**，tts 需要代理环境（config `assets.proxy`）；OMP_NUM_THREADS=4 已内置。
4. **英文配音**：`generate(..., language="english")`，instruct 用英文描述声线（config `voice.en`）。
5. HyperFrames composition 契约：`<template>` + `<div id="root" data-composition-id>` + paused GSAP timeline 注册进 `window.__timelines`；元素用 `class="clip" data-start data-duration`。
6. RSS 拉取走代理且单源失败不阻塞（降级纪律）。

## 质量红线（summary，详见 styles/ai-weekly.yaml quality_rules）

- 可信度 <60 分的新闻禁入；无可靠来源不得上视频。
- 数字（跑分/金额/日期）必须能在 digest 中追溯来源。
- 不伪造产品界面，不把概念演示说成已上线功能。
- AI 生成画面必须标注；素材记录 provenance。
- 宁缺毋滥：某周只有 2 条重要新闻就只讲 2 条，不为凑数降标准。
- 英文稿是本地化写作，不是中文直译。
