<div align="center">

# AI WEEKLY 内容引擎

**两条流水线。三支成片。零付费视频模型。**

一个 Agent 主导的 AI 内容视频生产线：本地知识库与全球信息源进，
带克隆声线旁白、逐词对齐字幕、Canvas 手绘板书动效的成片出。

[![回归测试](https://img.shields.io/badge/%E5%9B%9E%E5%BD%92%E6%B5%8B%E8%AF%95-17%20%E9%A1%B9%E9%80%9A%E8%BF%87-2ea043?style=flat-square)](tests/)
[![HyperFrames 门禁](https://img.shields.io/badge/HyperFrames-lint%2Fcheck%20%E9%9B%B6%E9%94%99%E8%AF%AF-2ea043?style=flat-square)](#它是怎么工作的)
[![视频成本](https://img.shields.io/badge/%E8%A7%86%E9%A2%91%E6%A8%A1%E5%9E%8B%E8%B4%B9%E7%94%A8-0%20%E5%85%83-bf4520?style=flat-square)](#零成本是怎么做到的)
[![许可](https://img.shields.io/badge/%E8%AE%B8%E5%8F%AF-All%20Rights%20Reserved-555555?style=flat-square)](#许可)

[演示](#视频演示) · [为什么做它](#为什么做它) · [原理](#它是怎么工作的) · [流水线](#流水线) · [快速开始](#快速开始) · [隐私](#隐私与内容边界)

<br>

<a href="https://github.com/Leon-Acco/ai-weekly-video/blob/main/docs/demo/RAG-vs-LLM-Wiki.zh.mp4">
  <img src="docs/images/cover-rag-dead.png" alt="《RAG 已死？》成片封面，点击观看演示视频" width="420">
</a>

<p><sub>▲ 点击观看演示成片《RAG 已死？两场考试看懂 RAG 与 LLM Wiki》（Canvas 手绘板书引擎）</sub></p>

<p>
  <img src="docs/images/cover-personal-kb.png" width="28%" alt="我的个人知识库成片封面">
  <img src="docs/images/cover-rag-kb.png" width="28%" alt="RAG 与知识库成片封面">
</p>

</div>

<br>

用一句话向你的 Agent 下单：

- *"根据我笔记里的《RAG 与知识库》，做一期横屏知识讲解视频，用报销制度当例子。"* →
  三天后：1′47″ 成片 + 87 条逐字对齐字幕 + 封面。
- *"把这周的 AI 新闻做成 60 秒竖屏双语周报。"* → 六维评分选题 + 素材降级链采集 + 双语配音。
- *"开头必须有封面，时长写实际长度，日期用今天。"* → 构建时按东八区取日并固化，不用墙钟。

Agent 负责选题、写稿、分镜、审查；这套仓库负责把它们变成**可审计、可复现的 MP4**。

---

## 视频演示

**《RAG 已死？两场考试看懂 RAG 与 LLM Wiki》** · 1′47″ · 1920×1080 · Canvas 手绘板书引擎首期

▶ **[点击观看：docs/demo/RAG-vs-LLM-Wiki.zh.mp4](docs/demo/RAG-vs-LLM-Wiki.zh.mp4)**（GitHub 内直接播放）

画面里发生的每一件事都由旁白驱动：手绘方框逐笔画出、数据包沿弧线流动、
标记笔划过重点、引用展开回原文——没有一段动画是"装饰"。

其余成片：

| 期 | 主题 | 时长 | 亮点 |
| --- | --- | --- | --- |
| 知识日更 · 2026-12-01 | 我的个人知识库 | 1′39″ | 用户真实录屏逐帧选段 + 板书复合视觉 |
| 知识日更 · 2026-11-30 | RAG 与知识库 | 3′40″ | 87 条逐字字幕声画零漂移 |

## 为什么做它

我有一个 Obsidian 个人知识库，学 AI 的笔记都在里面。想让这些沉淀被更多人看见，
于是做了这个引擎：**笔记 → 讲稿 → 板书 → 成片**，全自动，且每一期都过人工审核门。

做的过程中确立了三条底线：**不给付费视频模型花钱**（整条链路跑在本机）、
**声画必须逐词对齐**（不接受"差不多同步"）、**公司内容与私人素材永不入库**。

## 它是怎么工作的

### Agent 主导，工具只管执行

选题、写稿、分镜、质量审查由 AI Agent 按 markdown 导演指令（`skills/pipelines/`）
完成；Python 只提供编译、对齐、校验等**无编排逻辑**的工具。每个阶段的产出都是带
JSON Schema 的 canonical artifact，阶段状态机 + 人工审核门 fail-closed——
关键阶段未经 `checkpoint approve` 无法置 completed。

### Canvas 手绘板书引擎

讲稿先编译为**声明式板书**（`board_plan.json`：节点是什么、放哪里、箭头连接谁、
何时出现、数据如何流动），再由 seeded 确定性画笔逐帧绘制：

- 双笔道墨线方框、弧线箭头、标题手绘下划线、标记笔高亮、数据包沿曲线流动；
- 所有手抖偏移来自固定种子伪随机（mulberry32）——同一输入逐帧可复现，符合
  HyperFrames 寻帧契约（动作必须是时间的函数，禁止 rAF 时钟）；
- Canvas 画纸层（网格纹理 + 纤维颗粒）与 HTML 层（精排版文字 / 矢量图示 /
  逐字字幕 / 个人标识）叠加，文字保持锐利。

### VoiceStudio 克隆配音 + 声画逐词对齐

- 旁白由本地 VoiceStudio 的 `omnivoice` 合成（Apple MPS，克隆声源
  `ref_audio + ref_text`），每段合成后经 faster-whisper 词级时间戳**逐字质检**，
  自动裁掉克隆泄漏；
- 逐段 WAV 以 PCM 样本拼接（不走 concat demuxer，避免时间基漂移）；
- 逐字字幕与图示动作通过字符匹配映射到真实语音起点——**听到"来源"，画面就在
  展开来源**；
- 段前克隆残音按 5ms RMS 区间 + ASR 证据定点静音（幂等、样本保护、不伤首字）。

### 零成本是怎么做到的

| 环节 | 方案 | 成本 |
| --- | --- | --- |
| 视频生成 | HTML/GSAP/Canvas → HyperFrames 逐帧渲染 | **0 元**（本地 Chrome 无头渲染） |
| 旁白 | 本地 OmniVoice 克隆声线（MPS） | **0 元**（本地推理） |
| 音效/音床 | FFmpeg 程序化合成原创轻音床 | **0 元** |
| 字幕/封面 | 本地 ASR（faster-whisper）+ Pillow | **0 元** |
| 字体 | 系统自带字体导出子集内嵌 | **0 元** |
| 图示 | 原创矢量 SVG + Canvas 笔画 | **0 元** |

没有付费视频生成模型、没有云端 TTS 账单、没有素材版权风险——整条链路跑在本机上。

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

统一制作规范见 [`docs/knowledge-pipeline.md`](docs/knowledge-pipeline.md)。

## 快速开始

依赖：Python 3.11+（[uv](https://docs.astral.sh/uv/)）、FFmpeg、Node 22+、
HyperFrames（`npx hyperframes`）、Apple Silicon（OmniVoice 走 MPS）。

> **新机部署看 [SETUP.md](SETUP.md)**：clone 本仓库 + 同级 clone
> [VoiceStudio](https://github.com/Leon-Acco/VoiceStudio)（相对路径依赖，零改动）+
> `uv sync` 两条命令即可跑通；含代理、ego lite、密钥与冒烟验证全清单。
> 克隆声源样本与真实 `config.yaml`（含个人路径）不入库，模板见 `config.example.yaml`。

```bash
uv sync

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

# ── 周报管线 ──
uv run weekly-video init --week 2026-11-23
uv run weekly-video fetch-digest --dir episodes/<ISO周>
uv run weekly-video tts / assets / render / publish --dir episodes/<ISO周>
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

## 它在正常工作的标志

- [ ] 成片时长 = 音轨实测 + 尾帧对齐，不是预算拍脑袋
- [ ] 任一字幕暂停，画面正在解释这句话说的内容
- [ ] HyperFrames lint/check 零错误零警告（浏览器实际执行，非跳过）
- [ ] 每帧都有完整出处：板书来自 board_plan，字幕来自 WAV 实测，数字可回查来源
- [ ] 成片过人工验片门后才算交付

## 什么时候不该用它

- 想要**一键生成、无需审核**的视频——这套系统的价值恰恰在人工门与可追溯。
- 没有 Apple Silicon 或不愿装本地 TTS——克隆配音链路依赖本机 MPS。
- 需要**逼真实拍画面**——图解引擎强在原理讲解，不伪造实拍。

## 隐私与内容边界

- 克隆声源、真人照片、私有知识库媒体文件不入库（`.gitignore` 强制）；
- 真实 `config.yaml`（含个人路径）不入库，模板见 `config.example.yaml`；
- 知识文档只在本地读取，不上传外部服务；产物中的个人路径已清洗；
- 历史提交作者统一为 GitHub noreply 身份，不含公司邮箱；
- 教学示例持续标注；AI 生成素材显式声明；不作未经核验的效果承诺。

## 架构

```text
AGENT_GUIDE.md                ← Agent 操作契约（唯一权威指令集）
pipeline_defs/
  weekly-news.yaml            ← 周报阶段契约 + 3 道人工审批门
  knowledge-daily.yaml        ← 知识日更阶段契约 + 最终验片门
skills/pipelines/             ← 每阶段导演指令
schemas/                      ← canonical artifact JSON Schema（fail-fast）
styles/                       ← 双栏目品牌 playbook（色板/字号/动效/禁则）
weekly_video/                 ← Python 工具层（无编排逻辑）
  knowledge_board.py          ←   声明式板书编译（SVG / Canvas 双引擎）
  tts.py                      ←   OmniVoice 克隆配音 + ASR 逐字质检
  audio_cleanup.py            ←   旁白起音净化（证据驱动、幂等）
  checkpoint.py               ←   阶段状态机 + 人工门强制
docs/                         ← 制作规范 + 演示成片 + 封面
tests/                        ← 17 项回归测试
```

## 许可

代码部分暂以 **All Rights Reserved** 发布（展示优先）；如需复用请提 Issue 商议。
