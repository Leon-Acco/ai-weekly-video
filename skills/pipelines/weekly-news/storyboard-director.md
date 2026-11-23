# storyboard-director — storyboard 阶段指令

目标：把脚本翻译成分镜 `artifacts/scene_plan.json`——每个镜头知道自己要表达什么。

## 60 秒镜头预算

- 总量 12~20 个镜头；重点新闻（s1）可占 3~4 镜，次要新闻 2~3 镜。
- **每次切换都必须有信息价值**：不为快而切，一个真实产品操作可持续 4~6s，一个数字只占 1~2.5s。

## 素材配比（真实感红线）

**60% 真实信息素材 + 25% 设计化动态图形 + 15% AI 电影视觉**（本期无生成预算时，动图可到 40%，AI 视觉可为 0）。

- 真实素材 = product_shot（官网/界面/演示）+ article_visual（新闻配图）。
- 报道一个软件，就必须让观众看到这个软件长什么样——禁止"说软件、放机器人宇宙大脑"。

## 场景类型 → 镜头语言（A/B/C/D）

| type | 用途 | 镜头语言 |
|---|---|---|
| brand_intro / brand_outro | 品牌动画 | static + blue_glow |
| text_card | 标题/栏目卡 | static，title_entrance |
| stat_card | 关键数字 | static + impact sfx，≤2.5s |
| product_shot | 真实界面/演示 | slow_push 或 static，≤6s |
| article_visual | 新闻配图 | ken_burns |
| comparison | 前后/对手对比 | static，分屏 |
| broll | 氛围（芯片/服务器/实验室） | slow_push / pan，用于 hook 与转场 |
| insight_card | 观点 | slow_pull + 人文/产业画面 |

## 时长与对齐

- 每个镜头挂在 seg（脚本段落）上；seg 内镜头 seconds 之和应 ≈ 该段 narration 时长（可用 4.5 字/秒 zh、2.3 词/秒 en 估算）。
- target_seconds 落在 55~65。

## asset_need 写法

- 有具体 URL（文章页/仓库/OG 图）→ 填 url，kind 给准（og_image/article_image/product_screenshot/video_clip）。
- 无 URL 但画面明确 → 填 query 检索词。
- 纯排版（text_card/stat_card/insight_card）→ asset_need: null。
- sfx_hint：标题/数字出现用 impact；界面切换用 mechanical。

完成后写 checkpoint（status: completed）。
