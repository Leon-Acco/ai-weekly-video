# voice-director — voice 阶段指令（VoiceStudio 播报）

目标：按 HTML cue 时间轴合成播报，音轨回填后渲染终版——**声画同一时间轴**。

## 流程

1. `uv run --no-sync weekly-video tts --dir <episode>`
   读 script.{zh,en}.json → OmniVoice 分段合成（语言参数见 config voice.{zh,en}）→
   每段时长回写 script.timing。
2. **节拍校准**：逐段对比 narration 实测时长 vs episode_plan 的 secs 预算——
   偏差 >15% 的段：改旁白字数（不动画面），重跑 TTS。
3. 音轨回填：narration.{lang}.mp3 注入 HTML 项目 `<audio data-start="0">`，
   滚动路点/字幕 cue 与语音逐句对齐（同一条时间轴）。
4. `render --video` 重渲终版（声画一体）。
5. checkpoint（status: awaiting_human → 成片审核门）。

## 声线

- zh：OmniVoice `女，青年，中音调`（v1 已验证）；连续叙事语速 6.5~7 字/s
- en：OmniVoice `female, young adult, american accent, moderate pitch`；
  备选 ElevenLabs（OpenMontage .env 已有 ELEVENLABS_API_KEY）——zh 质量不满意时升级路径
- 参考片声音特征：连续无长停顿、重点处短停顿、语速偏快不急
