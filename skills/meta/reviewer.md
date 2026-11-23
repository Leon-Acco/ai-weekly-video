# reviewer — 阶段自审协议

每个阶段写 checkpoint 前自审（advisory，最多 2 轮修复）。按该阶段 manifest 的 `review_focus` + director skill 的自查清单逐条过。

## 分级

- **critical**：违反 quality_rules / schema / 事实错误 / 伪造内容 → 必须修复后才能写 checkpoint。
- **suggestion**：能明显提升质量（叙事、画面价值、字幕节奏）→ 尽量修。
- **nitpick**：风格细节 → 记录即可。

## 自审输出

在 checkpoint 的 notes 里简要记录：过了哪些检查、修了什么、还剩什么 nitpick。

## 独立事实抽查（select/script/compose 三个阶段必做）

随机挑 2 个画面上会出现的事实（数字/日期/专名），回 digest 候选核对原文。对不上 = critical。

## 通用检查

- [ ] schema 校验通过（工具写入时已 fail-fast，但人工核对字段语义）
- [ ] 产物都在本 episode 目录内
- [ ] decision_log 需要的条目已追加
