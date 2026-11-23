# publish-director — publish 阶段指令

目标：产出人工发布所需的完整审核包 `publish/`（zh/en 各一套）。

## 流程

1. 运行 `uv run weekly-video publish --dir <episode>`：生成封面（品牌模板：顶部 AI WEEKLY / 中部主题 headline / 底部 VOL·WEEK / 背景 hero 图）与 publish_package 骨架。
2. **你来写文案**（工具只给骨架）：
   - `title`：有点击理由，不夸大。用主题而不是日期："AI Agents Are Changing How We Work" ✅；"AI Weekly News Nov 23" ❌。中英各一。
   - `description`：3~4 行自然语言，含本期核心关键词（AI Agents / AI Coding 等自然出现，利于搜索分类），结尾一句 follow 理由。
   - `hashtags`：3~5 个高度相关，随本期内容变化，不机械复制。
   - `comment_question`：一个真正值得讨论的问题（如 "Would you trust an AI agent to manage your work?"），不说 "Follow for more"。
3. `sources.md`：每条新闻的标题 + 原始链接 + 媒体名 + 日期——这是可信度的底线，人工审核会逐条点开。
4. 若本期含逼真 AI 生成画面：ai_disclosure=true，并在 description 末尾按平台要求加 AI 内容披露。
5. 写 checkpoint（status: completed，notes: 发布建议时间）。

## 检查

- [ ] 封面文字 ≤10 词，与 theme.headline 一致
- [ ] title/description 无夸大事实
- [ ] sources 链接与 selected_news.source_urls 一致
- [ ] zh/en 各一套齐全
