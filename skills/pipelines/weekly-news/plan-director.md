# plan-director — plan 阶段指令（生成前的制作规划）

目标：产出 `artifacts/episode_plan.json` —— 三分钟周报的完整制作规划，人工审核通过后的一切生产都以此为准（对齐 OpenMontage 的 proposal 模式）。

## 输入

news_digest.json（全部候选）+ 本周三期日报正文（TL;DR + 分区表格 + 趋势总览）。

## 规划内容（一件都不能少）

1. **事件清单**：digest 中的全部重要事件（本周 TL;DR 全集），每件：
   - `title` / `secs`（13~20s）/ `narration_chars`（= secs × 6.9，实测语速校准）
   - **叙事线**：问题→事实→影响，过程感（参考竞品：Claude 硬件实测视频的"从需求到实物"推进式讲法）
   - **画面方案**：
     - `capture`：真实文章页长截图（首选——可信度来源），标注来源 URL
     - `ai_image`：无截图可用时才用 AI 生成（抽象示意/氛围图，**绝不伪造产品界面或事件现场**，prompt 写入 plan）
2. **板块速览**：开源榜 / 论文精选 / 趋势信号（日报第 7/8/10 节），每段 12~14s
3. **时间轴预算**：hook 8s + 事件 + 板块 + insight 10s + outro 4s ≈ 185s；旁白总字数 ≈ 1350（6.9 字/s 实测校准）
4. **AI 图清单**：每张含 prompt（品牌锚点前缀自动注入，见 weekly_video/ai_image.py）+ provider（openai/imagen/dashscope，key 复用 OpenMontage .env）
5. **截图清单**：需 capture 的 URL 列表（qbitai 页可全页抓；TechCrunch 懒加载限制用 hero 帧 + 慢推降级）

## 收尾

1. 追加 decision_log（取舍：哪些事件进/出、时长分配理由）
2. 写 checkpoint（status: **awaiting_human**）。**present and stop**：
   - 事件清单 + 每件一句话讲法
   - AI 图 4~6 张的 prompt
   - 时间轴：总长 vs 185s
   - 人工确认后才进入 assets/script/html/voice

## 质量标准（对齐参考视频）

- 每件事都要"讲好"：有过程推进，不是报清单（参考：Claude 硬件实测从文字需求到实物的完整弧线）
- 信息密度由旁白承载（截图本体承载画面），数据点全部来自 digest 已核实内容
- 旁白口语化短句，连续不断（无长停顿），语速 6.5~7 字/s
