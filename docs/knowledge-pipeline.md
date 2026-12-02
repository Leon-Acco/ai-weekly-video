# AI 知识日更统一制作管线

## 定位

用户提供的参考是 16:9 RAG 动态技术板书：人物、手册、片段、模型、向量库等对象，配合逐步连线、数据流和全链路回顾。知识栏目统一学习这套图解语法，不复制其灰黑底、水印、插图、音乐和声线。保留本栏目的浅色、个人形象和既有克隆音色。

**技术检查通过不是设计认可。** 已被用户否定的竖屏网页卡片版不再作为默认模板。

## 固定契约

| 项目 | 唯一入口 |
| --- | --- |
| 阶段与产物 | `pipeline_defs/knowledge-daily.yaml` |
| 色板、字号、画幅、动效 | `styles/ai-knowledge.yaml` |
| 导演操作标准 | `skills/pipelines/knowledge-daily/` |
| 项目选择 | `project.json` 的 `pipeline: knowledge-daily` |
| 图解内容与动作 | `artifacts/board_plan.json` |
| 图解结构校验 | `schemas/artifacts/board_plan.schema.json` |
| 声音 | 既有本地克隆声源、PCM拼接、本版逐词对齐 |
| 构建工具 | `weekly_video/knowledge_board.py`，只有编译和持久化 |
| 验收 | HyperFrames检查、运动断言、逐镜查看、完整解码与响度记录 |

新闻周报原有管线、默认双语和人工门不变。只有显式声明知识管线的项目采用本栏目规范与最终验片模式。

## 每期的内容生产

Agent 按 manifest 推进，不在 Python 中写“自动选题/写稿/判断好坏”的流水线。

1. 阅读本地原文，形成来源与事实边界。
2. 选择一个问题、一个贯穿例子、一个记忆点。
3. 写中文口播和逐字字幕，自审事实；不朗读工具清单。
4. 写声明式板书：节点是什么、放在哪里、箭头连接谁、何时出现、数据如何流动。
5. 原创统一图示与个人标识复用；不要把原片素材或私有消息复制进仓库。
6. 本版配音、PCM拼接、词级对齐。
7. 编译可编辑 HyperFrames，检查后直接出片；用户已明确要求连续执行时，不重复询问每个子阶段。
8. 最终交本地成片验片；未经独立授权不对外发布。

## 常用命令

```bash
uv sync

# 新建一期；日期、主题与来源显式提供
uv run weekly-video knowledge init \
  --dir knowledge/2026-12-01-agent \
  --date 2026-12-01 \
  --source "/path/to/03-Agent.md" \
  --title "Agent 与工具调用"

# 进入每个阶段前查询
uv run weekly-video checkpoint status --dir knowledge/2026-12-01-agent

# agent 完成 board_plan.json 后，先准备统一素材
uv run weekly-video knowledge assets --dir knowledge/2026-12-01-agent

# 完成本期 script.zh.json 后配音；知识管线默认仅中文
uv run weekly-video tts --dir knowledge/2026-12-01-agent --lang zh --force
uv run weekly-video knowledge audio-inspect --dir knowledge/2026-12-01-agent
# agent 根据证据填写 audio_cleanup_plan.json 后执行，不统一硬裁首字
uv run weekly-video knowledge audio-clean --dir knowledge/2026-12-01-agent
uv run weekly-video tts --dir knowledge/2026-12-01-agent --lang zh
uv run weekly-video knowledge align --dir knowledge/2026-12-01-agent

# agent 完成 board_plan.json 后编译与制作封面
uv run weekly-video knowledge build --dir knowledge/2026-12-01-agent
uv run weekly-video knowledge cover --dir knowledge/2026-12-01-agent
```

渲染使用已安装 HyperFrames 插件的固定版本 CLI 启动器，按其 lint/check/preview/render 步骤执行；不额外安装浮动 latest，也不偷偷上传项目。命令的输入输出由 agent 按当前 episode 管理。

## 图解统一规则

- 输出 1920×1080，30 fps。第一帧必须是居中主题的正式封面，下面日期和含片头实测总时长，短暂停留后再开始旁白；图解、字幕与声音统一顺延。不是把竖屏网页横向拉宽。
- 右下角固定使用用户提供的手绘纸袋人物原图（MIND），仅裁边去白，不重绘，不添加“AI生成”字样，不推断其生成来源。
- 文档、人物、模型、知识库使用同一套原创矢量图示与语义色。
- 对象出现 → 画连线 → 问题或片段沿线流动 → 结果落下。动作以实际语音 cue 为锚点。
- 局部讲解可做对象近景，随后回到完整链路。节点移动时先收起旧连线，不能把箭头留在旧位置。
- 不用网页导航、聊天应用壳、卡片列表、无意义漂浮或粒子装饰代替视频表达。
- 连线和箭头都要延时出现，不能只有线被隐藏而箭头孤零零留在画面上。
- 数字、公式、向量相似度若只是示例，明确标记，不冒充实际测量。
- 版式统一不等于所有主题套同一张图。图示和关系仍由 agent 根据具体概念设计。

## 验证

```bash
uv run python -m unittest discover -s tests -v
uv run python -m compileall -q weekly_video
git diff --check
```

同时保存完整渲染检查报告、逐镜截图、解码检查和声音测量。机器ASR与响度报告不能代替真人听感，报告须如实标记。
