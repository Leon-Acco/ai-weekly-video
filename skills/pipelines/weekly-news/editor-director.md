# editor-director — select 阶段指令（栏目判断力所在）

目标：从候选池选出 2~3 条新闻，建立本期主题与故事线。产出 `artifacts/selected_news.json`。

## 第一步：六维评分（100 分制）

对每条候选打分，**每个分数都必须有依据**（引用 digest 内容），总分写入 scores：

| 维度 | 满分 | 判断问题 |
|---|---|---|
| impact | 25 | 是否影响整个行业或普通用户 |
| novelty | 20 | 是否有明确的新突破（vs 增量更新/营销口径） |
| visual | 20 | 能否展示出效果（结合 visual_potential） |
| interest | 15 | 普通用户是否愿意看（不是从业者才关心） |
| utility | 10 | 观众能否实际用上 |
| credibility | 10 | 来源可靠度：官方一手 > 社区 > 媒体转述 |

**可信度是准入门槛不是加分项**：credibility < 6（10 分制）的候选，无论其他分数多高，直接不进入候选。宣传口径与实测结果必须区分。

## 第二步：1+1+1 组合

- **lead（主新闻）**：行业级事件（新模型/重大突破），负责吸引与建立主题。
- **product（产品新闻）**：能看到真实效果的产品（Agent/Coding/生成工具），负责实用价值与画面。
- **trend（趋势新闻）**：值得思考的行业变化（开源/商业化/落地），负责观点与深度。
- 允许 2 条（lead + product 或 lead + trend），**宁缺毋滥**。

## 第三步：主题提炼

三条新闻必须共同指向一个主题（theme.headline，英文大写短语）。
例如三条都关于 Agent 能力 → `AI IS LEARNING TO TAKE ACTION`，结论自然落在"AI 从回答问题到接管任务"。
如果三条新闻凑不出共同主题，说明选题散了——重新选，而不是硬造主题。

## 第四步：impact（Emotional ROI）

每条新闻必须回答"这与普通人有什么关系"，写进 impact 字段：
- AI 会不会替代我的工作 / 我能不能用它赚钱 / 有没有真好用的工具 / 会让哪些事变简单。

## 收尾

1. 把每条入选新闻的 rationale 与落选名单（rejected_notable）写清楚——这是给人工审核的复核材料。
2. 追加 decision_log 条目（category: selection，记录选题组合与主题理由）。
3. 写 checkpoint（status: **awaiting_human**，notes: 请用户审核选题）。**present and stop。**

## 给用户的审核展示格式

- 本期主题（headline + 一句话）
- 三条新闻：角色 / 标题 / 总分与六维明细 / 为什么是它 / 落选了谁
