# 知识栏目语音导演

- 统一使用用户既有本地克隆声源，不随意更换声线，不克隆参考片作者。
- `uv run weekly-video tts --dir <episode> --lang zh`，新稿不得按同名段落误用旧 WAV；需要时用 --force。
- 样本层 PCM 拼接；每段 WAV 实测时长加明确段间隔，末段后不加长静音。
- `uv run weekly-video knowledge align --dir <episode>`，用本地ASR词级时间戳对齐逐字字幕，再将字幕锚点用于图示动作。
- 机器识别出现疑似重复、漏词或泄漏时由 agent 回查，不能只看成功退出码。疑似同音识别误差不直接当作配音说错。
- 未经真人听过，报告中就说自动识别与测量，不宣称已真人听审。
- 起音必须单独检查：`knowledge audio-inspect --dir <episode>` 输出正确采样率的词时间戳和5毫秒声学区间。不能把24k数组当16k识别，也不能把所有片段固定裁掉同样时长。
- agent 根据证据写 `artifacts/audio_cleanup_plan.json`，用 `knowledge audio-clean --dir <episode>` 静音明确的前导残音并加约8毫秒淡入。保留每段PCM样本数与正文位置；工具自动备份并防止重复淡入。
- 清理后重新运行 tts（不加 --force，只重拼接）及 align；检查首词没有被削掉，不能靠ASR同音字结果断言已经真人听审。
- 配音与字幕产物齐全后写 voice checkpoint，画面最终时长由音轨回填；片头封面时间由构建工具统一加在旁白、图解和字幕之前。
