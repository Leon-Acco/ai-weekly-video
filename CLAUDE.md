# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 强制入口

**MANDATORY: 在回应任何用户消息、执行任何生产动作之前，先完整阅读 [AGENT_GUIDE.md](./AGENT_GUIDE.md)。本文件不包含其他规则。**

- 生产 AI 周报的一切流程、阶段、审批门、工具用法、已知坑，全部在 AGENT_GUIDE.md 与 `pipeline_defs/`、`skills/` 中。
- 修改 Python 工具代码时：遵循"工具与持久化 only，编排与判断属于 agent"的架构纪律（见 AGENT_GUIDE.md Rule Zero）。
- 常用开发命令见 AGENT_GUIDE.md「工具清单」；依赖安装 `uv sync`。
