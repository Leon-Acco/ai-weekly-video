# AI WEEKLY 内容引擎

<p align="center">
  <img src="docs/images/cover-rag-dead.png" width="30%" alt="RAG 已死？成片封面">
  <img src="docs/images/cover-personal-kb.png" width="30%" alt="我的个人知识库成片封面">
  <img src="docs/images/cover-rag-kb.png" width="30%" alt="RAG 与知识库成片封面">
</p>

<p align="center"><b>双栏目 AI 内容视频生产线：周更新闻速递 × 日更知识讲解<br>零付费视频模型 · Agent 主导 · 声画逐词对齐</b></p>

---

## 这是什么

一个可长期运营的 AI 内容视频引擎：从**本地知识库**与**全球信息源**出发，由 AI Agent
主导选题、写稿、分镜与审查，自动产出**带克隆声线旁白、逐词对齐字幕、Canvas 手绘
板书动效**的成片，并以**成片审核门**兜底质量。

两条并行栏目：

| 栏目 | 形态 | 管线定义 | 产出目录 |
| --- | --- | --- | --- |
| **AI WEEKLY** · 每周 AI 进化报告 | 中英双语 60s 竖屏新闻速递 | `pipeline_defs/weekly-news.yaml` | `episodes/<ISO周>/` |
| **AI 知识日更** · 每天讲清一个 AI 概念 | 横屏 1.5–4min 概念讲解 | `pipeline_defs/knowledge-daily.yaml` | `knowledge/<日期>-<主题>/` |

## 视频演示

《RAG 已死？两场考试看懂 RAG 与 LLM Wiki》——Canvas 手绘板书引擎首期：

https://github.com/Leon-Acco/ai-weekly-video/assets/README 占位（见 `docs/demo/`）

<p align="center">
  <video src="docs/demo/RAG-vs-LLM-Wiki.zh.mp4" controls width="420"></video>
</p>

其余成片见下表（视频文件较大，仅演示期入库）：

| 期 | 主题 | 时长 | 亮点 |
| --- | --- | --- | --- |
| 知识日更 · 2026-12-02 | RAG 已死？看懂 RAG 与 LLM Wiki | 1′47″ | Canvas 手绘板书引擎首期 |
| 知识日更 · 2026-12-01 | 我的个人知识库 | 1′39″ | 用户真实录屏选段 + 板书复合视觉 |
| 知识日更 · 2026-11-30 | RAG 与知识库 | 3′40″ | 87 条逐字字幕声画零漂移 |

## 原理：它为什么能全自动产出可信的视频

### 1. Agent 主导 + 工具层持久化

编排与判断（选题、写稿、分镜、质量审查）由 AI Agent 按 markdown 导演指令完成；
Python 只提供**编译、对齐、校验等无编排逻辑的工具**。每阶段产出都是带 JSON Schema
的 canonical artifact（fail-fast 校验），阶段状态机 + 人工审核门 fail-closed——
关键阶段未经 `checkpoint approve` 无法置 completed。

### 2. Canvas 手绘板书引擎

讲稿先编译为**声明式板书**（`board_plan.json`：节点是什么、放哪里、箭头连接谁、
何时出现、数据如何流动），再由渲染器逐帧绘制：

- **seeded 确定性绘制**：所有手抖偏移来自固定种子伪随机（mulberry32），同一输入
  逐帧可复现，符合 HyperFrames 寻帧契约（动作必须是时间的函数，禁止 rAF 时钟）；
- **双笔道墨线**：方框沿周长采样 + 手抖偏移，两笔道不同透明度模拟手绘；
- **渐进呈现**：方框描边、箭头弧线、数据包流动的进度全部是
  `clamp((t - start) / dur)` 的纯函数，由 GSAP tween 的 `onUpdate` 驱动；
- **复合视觉**：Canvas 画纸层（网格纹理 + 纤维颗粒 + 墨线笔画）与 HTML 层
  （精排版文字 / 矢量图示 / 逐字字幕 / 个人标识）叠加，文字保持锐利。

### 3. VoiceStudio 克隆配音 + 声画逐词对齐

- 旁白由本地 [VoiceStudio](https://github.com/k2-fsa) 的 `omnivoice` 合成
  （Apple MPS，克隆声源 `ref_audio + ref_text`），**零 API 费用**；
- 每段合成后经 faster-whisper 词级时间戳**逐字质检**，自动裁掉克隆泄漏；
- 逐段 WAV 以 PCM 样本拼接（不走 concat demuxer，避免时间基漂移）；
- 87+ 条逐字字幕与图示动作通过字符匹配映射到真实语音起点——**声画零漂移**；
- 段前克隆残音按 5ms RMS 区间 + ASR 证据**定点静音**（幂等、样本保护、不伤首字）。

### 4. 零成本：一分钱视频模型不用花

| 环节 | 方案 | 成本 |
| --- | --- | --- |
| 视频生成 | HTML/GSAP/Canvas → HyperFrames 逐帧渲染 | **0 元**（本地 Chrome 无头渲染） |
| 旁白 | 本地 OmniVoice 克隆声线（MPS） | **0 元**（本地推理） |
| 音效/音床 | FFmpeg 程序化合成原创轻音床 | **0 元** |
| 字幕/封面 | 本地 ASR（faster-whisper）+ Pillow | **0 元** |
| 字体 | 系统自带字体，导出子集内嵌 | **0 元** |
| 图示 | 原创矢量 SVG + Canvas 笔画 | **0 元** |

没有付费视频生成模型、没有云端 TTS 账单、没有素材版权风险——整条链路跑在
本机上。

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
uv sync          # omnivoice 为本地 VoiceStudio path 依赖（见 pyproject.toml 说明）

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
```

阶段编排与质量判断由 Agent 按 `AGENT_GUIDE.md` 与 `skills/` 执行——本仓库的
CLI 只提供工具与持久化。知识日更统一制作规范见
[`docs/knowledge-pipeline.md`](docs/knowledge-pipeline.md)。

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

- 克隆声源、真人照片、私有知识库媒体文件不入库（`.gitignore` 强制）；
- 真实 `config.yaml`（含个人路径）不入库，模板见 `config.example.yaml`；
- 知识文档只在本地读取，不上传外部服务；产物中的个人路径已清洗；
- 教学示例持续标注；AI 生成素材显式声明；不作未经核验的效果承诺；
- 历史提交作者已统一为 GitHub noreply 身份，不含公司邮箱。

## 许可

代码部分暂以 **All Rights Reserved** 发布（展示优先）；如需复用请提 Issue 商议。
