# SETUP · 新机部署指南

> 目标：clone 两个仓库 + 两条安装命令，就能在任何 macOS（Apple Silicon）上跑通全部流水线。
> 本文与 `AGENT_GUIDE.md`（操作契约）、`config.example.yaml`（配置模板）配合使用。

## 一、前置条件

| 依赖 | 版本要求 | 用途 | 安装 |
|---|---|---|---|
| macOS | Apple Silicon | OmniVoice 走 MPS 加速 | — |
| uv | 最新 | Python 环境与依赖管理 | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| ffmpeg | ≥ 6.1 | 音视频混流/剪辑/ loudnorm | `brew install ffmpeg` |
| Node.js | ≥ 18 | HyperFrames 渲染（npx 自动拉包，无需手动装） | `brew install node` |
| [ego lite](https://ego-browser.dev) | 最新 | 渲染浏览器 + agent 抓图（Chrome 内核） | 安装到 `/Applications/ego lite.app`（路径固定，render.py 内置） |
| 字体 | 系统内置 | 封面中文用 Hiragino Sans GB（macOS 自带，无需安装） | — |

## 二、仓库布局（同级目录约定）

```bash
mkdir -p ~/workspace/agent/projects ~/workspace/agent/open-source
cd ~/workspace/agent/projects
git clone https://github.com/Leon-Acco/ai-weekly-video.git
cd ai-weekly-video

# VoiceStudio 在 ~/workspace/agent/open-source/（仓库的上级同级，pyproject 相对路径指向这里）
cd ~/workspace/agent/open-source
git clone https://github.com/Leon-Acco/VoiceStudio.git
```

> 目录结构不是可选项：`pyproject.toml` 的 `omnivoice` 指向 `../../open-source/VoiceStudio`
>（即 `~/workspace/agent/open-source/VoiceStudio`），clone 到别处会导致 `uv sync` 失败。

## 三、安装（两条命令）

```bash
# 1. VoiceStudio 装依赖（omnivoice 的 torch 等大依赖走 uv 全局缓存，只装一次）
cd ~/workspace/agent/open-source/VoiceStudio && uv sync

# 2. 本仓库装依赖（spacy 英文模型走 GitHub release，需代理环境，见坑 #1）
cd ~/workspace/agent/projects/ai-weekly-video
HTTPS_PROXY=http://127.0.0.1:7890 uv sync
```

## 四、配置

```bash
cp config.example.yaml config.yaml
```

必改项：
- `assets.proxy`：本地代理地址（RSS 拉取 / 图片下载 / spacy 模型下载）
- `paths.vault_daily`：Obsidian 日报目录（无知识库可先建空目录，fetch-digest 会降级为纯 RSS）
- `paths.voicestudio_repo`：VoiceStudio 路径（默认同级约定即可）

可选（不配则对应功能跳过，管线不阻塞）：
- **AI 生图**：`~/workspace/python/projects/OpenMontage/.env` 里的 `TOAPIS_API_KEY / TOAPIS_BASE_URL`（抽象氛围图）
- **BGM**：同 .env 的 `ELEVENLABS_API_KEY`（定制配乐），或用本地音乐库文件
- **配音克隆**：`config.yaml` 的 `voice.ref_audio`（干净人声样本，句首开始、无 BGM）

## 五、冒烟验证

```bash
uv run weekly-video --help                          # CLI 可用
uv run weekly-video init --week 2026-12-04          # 建 episode 骨架
uv run --no-sync weekly-video render --dir <ep>     # 渲染链路（需已有 scene_plan）
uv run --no-sync weekly-video checkpoint status --dir <ep>
```

## 六、已知坑（详见 AGENT_GUIDE.md「已知坑」，此处只列环境相关的）

1. `uv sync` 下载 spacy 英文模型走 GitHub release，**无代理必超时**——先配代理再 sync
2. 渲染必须用 ego lite（render.py 已内置 PUPPETEER 路径），自带 Chrome 会挂起
3. OmniVoice 跑 MPS；TTS/图片下载需代理（config `assets.proxy`）
4. 换机器后 TTS 音色与克隆声样本（`voice/`，不入库）需手动补齐

## 七、日常命令

见 `AGENT_GUIDE.md`「工具清单」。产物不入库（`episodes/`、`knowledge/*/assets|renders`），
成片与发布包手动留存；代码、配置模板、决策记录（decision_log）全部入库。
