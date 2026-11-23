# AI 周报视频工厂（ai-weekly-video）

一分钟 AI 周报视频的自动化生产线。消费 Obsidian 中已核验的 AI 日报，
产出带配音、字幕、新闻配图/视频片段的成片。

## 流水线

```
10-Daily/AI-News-*.md（一周）
   │ ① curate      提炼 5 条新闻 → script.json（人工可改，改过优先）
   │ ② tts         OmniVoice 配音 → audio/*.wav + narration.mp3（时长回写）
   │ ③ fetch       图片/视频素材采集，按降级链兜底 → assets/
   │ ④ render      HyperFrames HTML 模板渲染 → output/render.mp4
   │ ⑤ compose     （HyperFrames <audio> 直接混音，无需外部合成）
   ▼
output/AI-Weekly-<week>.mp4
```

## 设计原则

1. **稳定自动化**：阶段化、中间产物落盘、单阶段可独立重跑、素材缺失自动降级
2. **智能可调**：人工编辑过的中间产物（script.json）优先于自动生成；时长随音频自适应
3. **素材降级链**：video > article_image > og_image > text_card，永不因下载失败卡死

## 用法

```bash
uv sync                       # 首次安装（torch 走 uv 全局缓存，不重复下载）
uv run weekly-video make --latest      # 全流程，产当周成片
uv run weekly-video curate --latest    # 只出脚本（可人工编辑）
uv run weekly-video tts                # 只配音（读 script.json）
uv run weekly-video fetch-assets       # 只采素材
uv run weekly-video render             # 只渲染
```

## 依赖底座

- TTS：本地 VoiceStudio 仓库的 `omnivoice`（path 依赖，Apple MPS）
- 渲染：`npx hyperframes`（0.9.84）
- 采集：httpx + BeautifulSoup + yt-dlp，代理 127.0.0.1:7890
- 配置：`config.yaml`（音色/时长/素材策略全可调）
