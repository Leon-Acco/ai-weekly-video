# research-director — research 阶段指令

目标：为本周建立一份**覆盖三层信息源、已去重、可追溯**的新闻候选池。

## 流程

1. 运行 `uv run weekly-video fetch-digest --dir <episode>`。
   工具会：拉取 config `sources` 中的 RSS（走代理，单源失败不阻塞）→ 解析本周 Obsidian 日报 TL;DR → 合并去重 → 写 `artifacts/news_digest.json` → 更新 `data/seen_news.json`。
2. 工具完成后，**你来补齐 agent 判断字段**：为每条候选标注 `visual_potential`（这个新闻能展示什么画面：产品界面/演示视频/数据图表/无）。
3. 检查去重质量：跨源报道同一事件的条目应已合并（`merged_from`），若发现漏网重复（同事件不同表述），手动合并并保留信息最全的版本。
4. 写 checkpoint（status: completed，artifacts: ["news_digest.json"]）。

## 质量标准

- 覆盖度：official / community / media / digest 四类至少各有一源成功；某层全失败时在 checkpoint notes 里说明并降级继续。
- 时间窗：只保留本周（episode 的 week 窗口）内的条目；旧闻复燃不算新事件，除非有本周新进展（在 summary 里注明）。
- 每条候选必须有 `source_tier`；digest 来源的条目（你的日报）tier=digest，它承担"人工初筛"价值，但同样要过 URL 核验。
- `visual_potential` 是后续 storyboard 的输入，务必认真标注——"无画面感"的候选在选题阶段会被压分。

## 禁止

- 不得为了凑数把重复/近似条目当多条候选。
- 不得修改 `data/seen_news.json` 的 schema 或手工伪造"已看过"记录。
