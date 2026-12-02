# 知识来源导演

1. 先阅读 `pipeline_defs/knowledge-daily.yaml` 与 `styles/ai-knowledge.yaml`。
2. 用户指定本地文档时直接读原文，不拉新闻 RSS，不伪造新闻候选、分数或多源验证。
3. 产出 `artifacts/source_review.md`：原文位置、讲解范围、关键事实、容易误解处、需要改写的绝对化说法。
4. 视频或图片先本机解析成抽帧/文字，再分析；私人消息参考的原片、音轨与抽帧只在仓库外隔离目录，不提交入库。项目只存抽象风格规则和参数。
5. 记录 provenance，不上传私有笔记或声源到外部服务。不能把文档里的旧 API、榜单和主观效果直接当当前事实。
6. agent 自审后写 research checkpoint；不在 Python 里做内容取舍。
