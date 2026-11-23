# script-director — script 阶段指令

目标：把 selected_news 写成两套本地化脚本：`script.zh.json` + `script.en.json`。
七个段落固定：hook / intro / s1 / s2 / s3 / insight / outro。**en 是面向英文受众的本地化写作，不是翻译。**

## 叙事结构（每条新闻）：问题 → 事实 → 演示 → 影响

- **问题**：制造一个值得继续看的问题（"AI 真的能替人操作电脑了吗？"），不是播报消息（"某公司发布了…"）。
- **事实**：只讲最能改变观众认知的部分；数字必须与 selected_news.facts 一致。
- **演示**：告诉观众画面里正在展示什么（与 storyboard 的 product_shot 呼应）。
- **影响**：落到普通人（Emotional ROI）。

## 开场 hook：按新闻选型，不固定一种

| 类型 | 适用场景 | 示例 |
|---|---|---|
| 颠覆认知 | 有趋势级变化 | AI is no longer just answering questions. |
| 悬念 | 事件大但需铺垫 | Something big just happened in AI. |
| 利益驱动 | 工具类为主 | Three AI tools you should know this week. |
| 冲突 | 有争议/焦虑点 | Is AI coming for software engineers? |
| 结果展示 | 有惊艳演示 | This AI just completed a task on its own. |

## 计时表（写稿时自查）

60 秒目标：hook 5s / intro 5s / s1 15s / s2 14s / s3 12s / insight 7s / outro 2s（随音频自适应浮动）。

- **en**：全稿 115~135 词；按段落约 13/13/38/36/31/18/5 词分配。一句话 ≤20 词，日常表达，少学术词，专名准确。
- **zh**：每段 narration ≤58 字（段间由 timing 自适应），4.2~4.8 字/秒心算校验。

## 字幕（subtitles 字段）

- 与 narration 同步切分；≤2 行；en 每行 5~8 词，zh 每行 10~16 字。
- `highlight`：每条 cue 最多 1~2 个强调词（专名/数字/动词）。
- 关键数字另立 cue 并填 `stat`（大字号展示）。

## insight（本期观点）

必须是有立场的判断，不是新闻复述："AI 的下一阶段，不只是回答问题，而是开始接管任务。" 中英各自成立，不必字面对应。

## 自查清单（写完必过）

- [ ] 每条新闻四段式完整
- [ ] 所有数字/专名与 selected_news 一致
- [ ] en 词数 115~135；zh 每段 ≤58 字
- [ ] subtitles 行数/词数合规
- [ ] hook 类型与本期内容匹配
- [ ] insight 有立场
- 完成后写 checkpoint（status: **awaiting_human**）。**present and stop**（展示 zh/en 全文）。
