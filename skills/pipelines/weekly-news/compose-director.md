# compose-director — compose 阶段指令

目标：配音 + 渲染，产出 zh/en 双成片 `renders/AI-Weekly.{zh,en}.mp4`。

## 流程

1. **配音**：`uv run weekly-video tts --dir <episode>`
   读 script.zh.json / script.en.json → OmniVoice 分段合成（zh/en 各自 instruct/language）→ 拼接 narration.{zh,en}.mp3 → 时长回写 script。单段失败静音占位（tts_fallback 标记），检查 checkpoint notes 里有没有 fallback 段，有则人工确认是否接受。
2. **渲染**：`uv run weekly-video render --dir <episode>`
   scene_plan + playbook + asset_manifest → HyperFrames 项目 → **lint → check → render**（前两者失败即中止，修复后重跑，禁止跳过门禁）。
3. 渲染成功后核对：总长 55~65s；zh/en 各一支出片；抽查 3~4 帧确认字幕/数字/品牌元素正确（可用 render/ 目录的 HTML 在浏览器预览）。

## 失败处理

- lint/check 报错：读错误信息修 scene_plan 或素材（不修 render.py 内部门禁逻辑）。
- 渲染挂起/超时：确认 ego lite 浏览器路径存在；重跑一次；仍失败则 checkpoint status: failed 并上报。
- 完成后写 checkpoint（status: **awaiting_human**，notes 列出两支成片路径与时长）。**present and stop。**
