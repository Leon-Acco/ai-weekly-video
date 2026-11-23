# asset-director — assets 阶段指令

目标：为 scene_plan 的每个 asset_need 拿到真实素材，产出 `artifacts/asset_manifest.json`（含 provenance）。

## 流程

1. 运行 `uv run weekly-video assets --dir <episode>`。工具按降级链自动采集：**video > article_image > og_image > text_card**，单条失败不阻塞，结果写 asset_manifest.json。
2. 工具完成后逐条检查 manifest：
   - 每条补齐 `license_note`：官方 OG 图 / 文章官方配图（配图版权归原媒体，标注来源）/ 自制录屏 / AI 生成（须标注）。
   - `visual_potential` 高但降级成 text_card 的新闻：尝试补救——直接访问 source_url 页面找内嵌视频/更多图片；GitHub 仓库确认用了官方 OG 图。
3. **product_shot 优先自制录屏**（真实感红线）：需要真实产品界面时，可用浏览器工具访问产品官网/文档/演示页截图或录屏，存入 `assets/images/` 或 `assets/footage/`，然后在 manifest 中登记该条目（mode=article_image，license_note="自制录屏/截图，来源 <url>"）。
4. generated_visual（AI 生成画面）仅用于氛围 broll 与重大突破的示意，**绝不用于伪造产品界面或事件现场**；manifest 里 license_note 必须写明 AI-GENERATED。

## 验收

- 每个 asset_need 都有对应 entry；失败记录在 failed_attempts。
- 所有图片 ≥600px 宽（工具已校验）；视频 ≤5s 截段。
- 完成后写 checkpoint（status: completed）。

## 已知坑（工具已处理，勿绕过）

- 图片下载用非浏览器 UA（CDN 反爬）；页面抓取用浏览器 UA。
- 下载后校验宽度与体积，占位图视为失败。
