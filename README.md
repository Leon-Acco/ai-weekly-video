# AI WEEKLY · 每周 AI 进化报告（ai-weekly-video）

一个可长期运营的 AI 科技媒体内容引擎：每周自动发现全球值得关注的 AI 新闻，
判断选题、生成中英双版本 60 秒视频（TikTok 竖屏），产出带配音、字幕、
真实素材配图的成片与发布审核包。

**THE FUTURE, IN 60 SECONDS.**

## 架构：Agent 主导 + 工具层持久化

采用 OpenMontage 式的 agent-first 架构——**编排与判断（选题/写稿/分镜/审查）
由 AI agent 按 markdown 指令完成，Python 只提供工具与持久化**：

```
AGENT_GUIDE.md            ← agent 操作契约（唯一权威指令集）
pipeline_defs/weekly-news.yaml   ← 阶段契约 + 人工审批门
skills/                   ← 每阶段导演指令 + 自审协议
schemas/                  ← canonical artifact JSON Schema（fail-fast）
styles/ai-weekly.yaml     ← 品牌 playbook（视觉/声音/节奏唯一事实源）
weekly_video/             ← Python 工具层（无编排逻辑）
episodes/                 ← 每期产物（artifacts/assets/renders/publish）
```

## 流水线（7 阶段 · 3 道人工审核门）

```
research  信息源采集（官方/社区/媒体 RSS + Obsidian 日报）→ news_digest.json
   ↓
select    ★门1★ agent 六维评分 + 1+1+1 选题 + 本期主题 → selected_news.json
   ↓
script    ★门2★ agent 问题→事实→演示→影响 双语脚本 → script.{zh,en}.json
   ↓
storyboard    agent 60s 主模板 + A/B/C/D 镜头语言 → scene_plan.json
   ↓
assets        素材降级链采集（video > article_image > og_image > text_card）→ asset_manifest.json
   ↓
compose   ★门3★ OmniVoice 双语配音 + HyperFrames 渲染 → AI-Weekly.{zh,en}.mp4
   ↓
publish       封面/标题/描述/hashtag/来源清单 → publish/
```

## 用法

```bash
uv sync                                    # 安装依赖（omnivoice 走本地 VoiceStudio path 依赖）

# agent 按 AGENT_GUIDE.md 执行管线；以下为底层工具：
uv run weekly-video init --week 2026-11-23          # 建episode（episodes/<ISO周>）
uv run weekly-video fetch-digest --dir episodes/…   # ① 拉信息源
uv run weekly-video checkpoint status --dir …       # 状态/断点查询
uv run weekly-video checkpoint approve --stage select --dir …   # 人工批准
uv run weekly-video tts / assets / render / publish --dir …     # ⑤⑥⑦ 阶段工具
```

生产流程、审批门协议、质量红线见 **AGENT_GUIDE.md**。

## 设计原则

1. **可信度是准入门槛**：无可靠来源不上视频；数字必须可追溯；不伪造产品界面。
2. **真实感配比**：60% 真实素材 + 25% 动态图形 + 15% AI 视觉（后者必须披露）。
3. **永不因单点失败卡死**：单源 RSS 失败降级；TTS 单段失败静音占位；素材走降级链。
4. **时长随音频自适应**：timing 回写驱动场景时长，宁缺毋滥。
5. **人工门 fail-closed**：门阶段未经 `checkpoint approve` 无法置 completed。

## 依赖底座

- 配音：本地 VoiceStudio 的 `omnivoice`（path 依赖，Apple MPS，zh/en 双语）
- 渲染：`npx hyperframes`（lint/check 硬门禁，ego lite 浏览器）
- 采集：httpx + feedparser + BeautifulSoup + yt-dlp，代理 127.0.0.1:7890
- 校验：jsonschema；封面：Pillow
