# checkpoint-protocol — 状态与断点协议

每阶段一个 `checkpoint_<stage>.json`（episode 根目录），工具：`uv run weekly-video checkpoint status|approve --dir <ep>`。

## 状态机

```
(absent) → in_progress → completed            # 普通阶段
         → in_progress → awaiting_human → completed   # 人工门阶段（select/script/compose）
         → failed（记录 error，人工介入）
```

## 规则

1. **进入阶段先写 in_progress**（用 CLI 工具或直接写文件均可；直接写时须符合 schemas/checkpoints/checkpoint.schema.json）。
2. **长阶段记录 partial_progress**：每完成一个子项就刷新，如 `{"completed_story_ids": ["s1","s2"]}`、`{"completed_scene_ids": ["sc01","sc02"]}`——恢复时跳过已完成子项。
3. **人工门**：写 `status: awaiting_human` 后 **结束回合等用户**。用户批准后运行 `checkpoint approve --stage <stage>`，工具置 `completed` + `human_approved: true`。
4. **GATE VIOLATION**：门阶段未批准就写 completed，checkpoint 工具会拒绝并报错——这是设计行为，不要绕过。
5. 旧 checkpoint 自动归档到 `history/`，可追溯版本。
6. 断点恢复：任何时刻重入，先 `checkpoint status`，工具给出下一个该做的阶段；阶段内恢复读 partial_progress。
