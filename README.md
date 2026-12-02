# AI WEEKLY 内容引擎

<p align="center">
  <img src="docs/images/cover-rag-dead.png" width="30%" alt="RAG 已死？成片封面">
  <img src="docs/images/cover-personal-kb.png" width="30%" alt="我的个人知识库成片封面">
  <img src="docs/images/cover-rag-kb.png" width="30%" alt="RAG 与知识库成片封面">
</p>

<p align="center"><b>双栏目 AI 内容视频生产线：周更新闻速递 × 日更知识讲解</b></p>

---

一个可长期运营的 AI 内容引擎：从本地知识库与全球信息源出发，由 AI Agent 主导选题、
写稿、分镜与审查，自动产出**带克隆声线旁白、逐字对齐字幕、手绘板书动效**的成片，
并以**成片审核门**兜底质量。

两条并行栏目：

| 栏目 | 形态 | 管线 | 产出 |
| --- | --- | --- | --- |
| **AI WEEKLY** · 每周 AI 进化报告 | 中英双语 60s 竖屏新闻速递 | `pipeline_defs/weekly-news.yaml` | `episodes/<ISO周>/` |
| **AI 知识日更** · 每天一个 AI 概念 | 横屏 1.5–4min 概念讲解 | `pipeline_defs/knowledge-daily.yaml` | `knowledge/<日期>-<主题>/` |

已产出成片（节选）：

| 期 | 主题 | 时长 | 亮点 |
| --- | --- | --- | --- |
| 知识日更 · 2026-12-02 | RAG 已死？两场考试看懂 RAG 与 LLM Wiki | 1′47″ | Canvas 手绘板书引擎首期 |
| 知识日更 · 2026-12-01 | 我的个人知识库 | 1′39″ | 用户真实录屏选段 + 板书复合视觉 |
| 知识日更 · 2026-11-30 | RAG 与知识库 | 3′40″ | 87 条逐字字幕声画零漂移 |

## 核心特性

- **Canvas 手绘板书引擎**：seeded 确定性绘制——纸面网格纹理、双笔道手绘方框、
  弧线墨线箭头、标题手绘下划线、标记笔高亮、数据包沿曲线流动；与 HTML 精排版
  文字复合，逐帧可复现，符合 HyperFrames 寻帧契约。
- **声画零漂移**：旁白分段合成后以 PCM 样本拼接，本地 Whisper 词级时间戳将
  逐字字幕与图示动作锚定到真实语音起点；成片时长由音轨实测回填。
- **起音净化**：逐段 5ms RMS 区间 + ASR 词时间戳定位克隆残音，按证据静音前导
  短音并加 8ms 淡入——不统一硬裁、不改正文样本位置。
- **Agent 主导 + 工具层持久化**：选题/写稿/分镜/审查由 Agent 按 markdown 导演指令
  完成；Python 只提供编译、对齐、校验等无编排逻辑的工具。
- **人工审核门 fail-closed**：关键阶段未经 `checkpoint approve` 无法置 completed。
- **隐私红线内建**：声纹样本、真人照片、私有知识库媒体不入库；自绘界面持续标注
  "教学示意"，AI 生成素材显式声明。

## 架构

```
AGENT_GUIDE.md                ← Agent 操作契约（唯一权威指令集）
pipeline_defs/
  weekly-news.yaml            ← 周报阶段契约 + 3 道人工审批门
  knowledge-daily.yaml        ← 知识日更阶段契约 + 最终验片门
skills/pipelines/             ← 每阶段导演指令（source/producer/script/board/voice/compose/package）
schemas/                      ← canonical artifact JSON Schema（fail-fast 校验）
styles/
  ai-weekly.yaml              ← 周报品牌 playbook
  ai-knowledge.yaml           ← 知识日更品牌 playbook（色板/字号/动效/禁则）
weekly_video/                 ← Python 工具层（无编排逻辑）
  tts.py                      ←   OmniVoice 克隆配音 + ASR 逐字质检
  knowledge_board.py          ←   声明式板书编译（SVG / Canvas 双引擎）
  audio_cleanup.py            ←   旁白起音净化（证据驱动、幂等、样本保护）
  checkpoint.py               ←   阶段状态机 + 人工门强制
docs/knowledge-pipeline.md    ← 知识日更统一制作规范
tests/                        ← 17 项回归测试（管线隔离/音频幂等/编译安全）
```

## 流水线

**AI WEEKLY（周报，7 阶段 · 3 道人工门）**

```text
research  信息源采集（官方/社区/媒体 RSS + Obsidian 日报）→ news_digest.json
   ↓
select    ★门★ 六维评分 + 1+1+1 选题 + 本期主题 → selected_news.json
   ↓
script    ★门★ 问题→事实→演示→影响 双语脚本 → script.{zh,en}.json
   ↓
storyboard    60s 镜头语言分配 → scene_plan.json
   ↓
assets        素材降级链采集 → asset_manifest.json
   ↓
compose   ★门★ 双语配音 + HyperFrames 渲染 → AI-Weekly.{zh,en}.mp4
   ↓
publish       封面/标题/描述/hashtag/来源清单 → publish/
```

**AI 知识日更（知识讲解，8 阶段 · 最终验片门）**

```text
research    阅读指定知识文档 → source_review.md（范围/事实/不确定性）
   ↓
plan        一个问题 + 一个贯穿例子 + 一个记忆点 → episode_plan.json
   ↓
script      先白话再术语的中文讲稿 + 逐字字幕 → script.zh.json
   ↓
storyboard  声明式图解：节点/连线/数据流 + 语音锚点 → board_plan.json
   ↓
assets      统一图示/字体/标识/音床 → asset_manifest.json
   ↓
voice       克隆配音 → 起音检查 → 残音净化 → 词级对齐 → narration_alignment.json
   ↓
compose     ★门★ 板书编译 + lint/check + 逐镜审看 + 解码验证 → MP4 + 封面
   ↓
publish     主题/日期/实测时长封面 + 标题描述 + 来源清单 → publish/
```

## 快速开始

依赖：Python 3.11+（[uv](https://docs.astral.sh/uv/)）、FFmpeg、Node 22+、
HyperFrames（`npx hyperframes`）、Apple Silicon（OmniVoice 走 MPS）。

```bash
uv sync          # 安装依赖（omnivoice 为本地 VoiceStudio path 依赖）

# ── 周报管线 ──
uv run weekly-video init --week 2026-11-23
uv run weekly-video fetch-digest --dir episodes/<ISO周>
uv run weekly-video checkpoint status --dir episodes/<ISO周>
uv run weekly-video checkpoint approve --stage select --dir episodes/<ISO周>
uv run weekly-video tts / assets / render / publish --dir episodes/<ISO周>

# ── 知识日更管线 ──
uv run weekly-video knowledge init --dir knowledge/2026-12-02-xxx \
    --source "/path/to/note.md" --title "主题"
uv run weekly-video tts --dir knowledge/2026-12-02-xxx --lang zh --force
uv run weekly-video knowledge audio-inspect --dir knowledge/2026-12-02-xxx
uv run weekly-video knowledge audio-clean   --dir knowledge/2026-12-02-xxx
uv run weekly-video knowledge align         --dir knowledge/2026-12-02-xxx
uv run weekly-video knowledge build         --dir knowledge/2026-12-02-xxx
uv run weekly-video knowledge cover         --dir knowledge/2026-12-02-xxx
uv run weekly-video checkpoint status --dir knowledge/2026-12-02-xxx
```

阶段编排与质量判断由 Agent 按 `AGENT_GUIDE.md` 与 `skills/` 执行——本仓库的
CLI 只提供工具与持久化。

## 测试

```bash
uv run python -m unittest discover -s tests -v   # 17 项回归
uv run python -m compileall -q weekly_video
```

覆盖：管线显式选择与人工门隔离、音频净化幂等与样本保护、板书编译安全
（转义/箭头初态/连线锚点）、封面时区跨日、知识项目中文默认值。

## 设计原则

1. **可信度是准入门槛**：无可靠来源不上视频；数字可追溯；不伪造产品界面。
2. **画布内容即讲解**：每个节点、连线、数据包都必须解释当前旁白，拒绝"换了皮的网页"。
3. **声画同一时间轴**：动作锚定实测语音 cue，时长由音轨回填，不做估算塞满。
4. **永不因单点失败卡死**：单源 RSS 降级、TTS 失败静音占位、素材降级链。
5. **人工门 fail-closed**：门阶段未批准即无法 completed（状态机强制）。
6. **技术门禁 ≠ 设计验收**：lint/check 全绿仍需逐镜人工审看。

## 隐私与内容边界

- 克隆声源、真人照片、私有知识库媒体文件不入库（`.gitignore` 强制）。
- 知识文档只在本地读取，不上传外部服务；产物中的个人路径已清洗。
- 教学示例持续标注；AI 生成素材显式声明；不作未经核验的效果承诺。

## 许可

代码部分暂以 **All Rights Reserved** 发布（展示优先）；如需复用请提 Issue 商议。
