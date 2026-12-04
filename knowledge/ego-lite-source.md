# ego-lite 源资料（AI 日报 2026-12-04 期选题）

## 一句话定位
ego-lite 是一个同时为「人」和「AI Agent」设计的 Chromium 浏览器：人可以正常浏览，AI Agent 可以接管页面完成任务，遇到需要人的环节再把控制权交还。

## 核心概念（来自 ego-browser skill guide v2.2.1，本机已装）
1. **TaskSpace 任务空间**：一个用户目标对应一个空间（带数字 id），页面、标签页跨轮次持久化；任务结束可 keep 指定页面留给用户。
2. **语义快照 snapshot()**：Agent 看到的不是像素，而是无障碍树 + 稳定引用编号（@21 这样的 ref），iframe 内容也能进入快照。
3. **语义操作**：用 ref（@21）、text=、loc=role:/css:/href: 直接点击/填表/选择，无需坐标猜测；click/fill 等动作自带可视 Agent 光标 + 动作标签。
4. **数据提取 evaluate()**：在页面内跑 JS，批量抓结构化数据（标题、链接、表格）。
5. **人机交接 handOff()**：遇到登录、验证码、2FA 等必须人来操作的环节，Agent 调 handOff 把控制权交给用户，完成后 takeOver 接管回来继续。
6. **文件流转**：setInputFiles 上传、waitForEvent("download") + saveAs 下载，等待事件先行避免竞态。
7. **反检测**：页面 console 对 CDP 隐藏，站点难以发现自动化。

## 与同类对比
- 对比 Playwright/Selenium：ego-lite 面向 Agent 的长期任务语义（空间/轮次/交接），不是测试框架；API 刻意收窄防止误用。
- 对比普通浏览器 + 截图点击：语义快照零坐标、抗 UI 变化、iframe 可及。
- 对比纯云端 Browser-use 服务：本地运行，会话与登录态留在本机。

## 演示可用公开站点
- example.com（导航/快照）
- news.ycombinator.com（列表提取）
- github.com/search（搜索填表）
- httpbin.org/forms/post（表单提交演示，公开无登录）

## 不确定点
- handOff 真实登录交接需要用户配合 10 秒（录制时可现场配合或用模拟页）
- 版本 v2.2.1，API 演进快，演示脚本按本机版本文档编写
