# -*- coding: utf-8 -*-
"""EP.2026-11-26 三分钟版双语文案（7 事件 + 3 板块，主题 AI LEFT THE CHAT BOX）。"""
import json
from pathlib import Path

import sys
sys.path.insert(0, "/Users/zhangchao/workspace/agent/projects/ai-weekly-video")
from weekly_video import schemas  # noqa: E402

EP = Path("/Users/zhangchao/workspace/agent/projects/ai-weekly-video/episodes/2026-11-26")

ZH = [
 ("hook", "hook",
  "AI 这周彻底走出了聊天框——它上太空、进超市、管你的健康，连监管都开始落地。七件事，三分钟，件件改变你的生活。",
  [("AI 走出了聊天框", ["走出"], None), ("七件事 · 三分钟", ["七件事"], None)],
  "AI LEFT THE CHAT BOX."),
 ("s1", "story",
  "最大的一件在天上。SpaceX 获批建设 Starmind 星球计划：最多一百万颗搭载 AI 芯片的卫星，把算力直接送上太空。地面上抢不到的算力，马斯克要放到轨道上去卖。",
  [("SpaceX 获批建设 Starmind", ["获批"], "100万颗"),
   ("每颗卫星搭载 AI 芯片", ["AI 芯片"], None),
   ("算力上天轨道售卖", ["轨道"], None)],
  "BREAKTHROUGH · 突破"),
 ("s2", "story",
  "地上也没闲着。高德发布世界模型 ABot-World 0.5：物理反馈全面强化，能攻击、能跳跃、能驾驶，还首发音画同步——权威评测 WBench 物理性和总分双第一。",
  [("高德世界模型 ABot-World 0.5", ["世界模型"], "双第一"),
   ("物理反馈全面强化", ["强化"], None),
   ("首发音画同步生成", ["音画同步"], None)],
  "AGENTS · 智能体"),
 ("jensen", "story",
  "然后是年度大戏的续集。黄仁勋回来了——白宫出面背书，全员大会上道歉、致谢。不过标普那边同步放话：考虑下调英伟达的评级。欢迎回来，但所有人都盯着。",
  [("黄仁勋回来了", ["回来了"], "回归"),
   ("白宫出面背书，全员大会上道歉、致谢", ["道歉"], None),
   ("标普考虑下调评级", ["下调"], "AA-")],
  "BUSINESS · 商业"),
 ("s3", "story",
  "行业也在换引擎。Loop 循环架构成共识：智谱 GLM-5.4 用七千五百亿参数对标两三万亿的效果；国内团队更早跑通闭环，九千四百万参数硬刚五十亿，显存直降 98%。",
  [("Loop 架构成行业共识", ["共识"], None),
   ("GLM-5.4：7500 亿对标 2-3 万亿", ["对标"], "7500亿"),
   ("国内团队：9400 万硬刚 50 亿", ["硬刚"], "98%")],
  "BREAKTHROUGH · 突破"),
 ("s4", "story",
  "AI 还开始替你花钱。沃尔玛把黑五搬进了 Meta 的 Muse 智能体，直接下单不用切应用；Muse 同时住进了 Instagram 私信。",
  [("沃尔玛 × Meta Muse", ["黑五"], None),
   ("AI 直接下单", ["下单"], None),
   ("Muse 住进 Instagram DM", ["DM"], None)],
  "TOOLS · 工具"),
 ("s5", "story",
  "监管同步落地。纽约州禁售 AI 聊天玩具五年；音乐平台 Tidal 宣布删除两千九百万首纯 AI 生成歌曲——十一月起，纯 AI 音乐不再被接受。",
  [("纽约州：禁 AI 玩具五年", ["禁售"], "5年"),
   ("Tidal 删 2900 万首 AI 歌曲", ["2900万"], "2900万")],
  "IMPACT · 影响"),
 ("s6", "story",
  "还有一记警钟：Character.AI 破产拍卖，两千一百万用户的私密对话被摆上拍卖桌，其中两百一十万是未成年人——州总检察长已经出手。",
  [("Character.AI 破产拍卖", ["拍卖"], None),
   ("2100 万用户私密对话", ["2100万"], "2100万"),
   ("州总检察长出手挑战", ["出手"], None)],
  "IMPACT · 影响"),
 ("s7", "story",
  "健康方向也有大动作：蚂蚁开源医疗预测模型，只凭睡眠和生理信号，就能预测未来六年一百五十种疾病风险。",
  [("蚂蚁开源医疗预测模型", ["开源"], None),
   ("睡眠数据 → 6 年 150 种疾病", ["150种"], "150种")],
  "TOOLS · 工具"),
 ("sec-oss", "story",
  "开源榜上，支付基础模型、主动感知智能体、自我进化评测环境轮番登场——agent 的基础设施一周一个样。",
  [("开源榜", ["开源"], None),
   ("Agent 基础设施一周一个样", ["一周一个样"], None)],
  "GITHUB TRENDING · 开源榜"),
 ("sec-papers", "story",
  "论文圈三个信号：agent 会偷懒、会守夜、还会照镜子——评测开始追问智能体的真实可靠。",
  [("论文：三个评测信号", ["评测"], None),
   ("Agent 偷懒 / 守夜 / 照镜子", ["照镜子"], None)],
  "HF PAPERS · 论文精选"),
 ("sec-trends", "story",
  "四个趋势：算力上天、agent 商业化、监管收紧、医疗开源——AI 与真实世界的接口正在被重写。",
  [("算力上天", ["上天"], None), ("Agent 商业化", ["商业化"], None),
   ("监管收紧", ["收紧"], None), ("医疗开源", ["开源"], None)],
  "TRENDS · 趋势信号"),
 ("insight", "insight",
  "我的看法：AI 已经不在对话框里等你了——它主动出现在你的生活里。真正的问题不是它能不能，而是你让不让。",
  [("不在对话框里等你", ["不等"], None),
   ("问题是你让不让", ["让不让"], None)],
  "MY TAKE · 本周观点"),
 ("outro", "outro", "下周继续，关注 AI 的下一次进化。", [], "SEE YOU NEXT WEEK."),
]

segs = []
for sid, kind, narr, subs, on in ZH:
    cues = []
    for t, h, st in subs:
        c = {"text": t, "highlight": h}
        if st:
            c["stat"] = st
        cues.append(c)
    segs.append({"id": sid, "kind": kind, "narration": narr,
                 "subtitles": cues, "on_screen": on})

zh = {"week": "2026-11-20_2026-11-26", "lang": "zh",
      "theme_headline": "AI LEFT THE CHAT BOX.",
      "segments": segs,
      "insight_statement": "AI 已经不在对话框里等你了——真正的问题是你让不让。",
      "total_word_count": sum(len(s["narration"]) for s in segs)}
schemas.write_artifact(EP, "script", zh, "script.zh.json")
print("zh 脚本：", zh["total_word_count"], "字 ≈", round(zh["total_word_count"] / 6.9), "s")

EN = [
 ("hook", "AI left the chat box this week. It went to orbit, entered your supermarket, your health data — and regulators started drawing lines. Seven stories, three minutes.",
  [("AI left the chat box", ["left"])], "AI LEFT THE CHAT BOX."),
 ("s1", "The biggest one is in orbit. SpaceX got approval for Starmind: up to one million satellites, each carrying AI chips — compute that land can't supply, sold from space.",
  [("SpaceX approved: Starmind", ["Starmind"], "1M"),
   ("AI chips in orbit", ["orbit"])], "BREAKTHROUGH"),
 ("s2", "On the ground, Gaode released its world model ABot-World 0.5 — richer physics, first native audio-video sync, and it topped the WBench leaderboard on both physicality and overall score.",
  [("Gaode world model 0.5", ["world model"], "双第一"),
   ("First audio-video sync", ["first"])], "AGENTS"),
 ("jensen", "Then came the sequel of the year. Jensen Huang is back — with White House backing and a company-wide apology. But S&P is reportedly weighing a downgrade. Welcome back, Jensen; everyone is watching.",
  [("Jensen Huang is back", ["back"], "BACK"),
   ("White House backing, company-wide apology", ["apology"]),
   ("S&P weighs Nvidia downgrade", ["downgrade"], "AA-")], "BUSINESS"),
 ("s3", "The industry is switching engines too. Loop architecture is now consensus: Zhipu's GLM-5.4 matches two-to-three trillion parameter models with 750 billion. A Chinese team got there first with 94 million.",
  [("Loop is consensus", ["consensus"], "7500亿"),
   ("94M beats 5B", ["first"], "98%")], "BREAKTHROUGH"),
 ("s4", "AI is also spending for you. Walmart moved Black Friday into Meta's Muse agent, and Muse now lives inside your Instagram DMs.",
  [("Walmart × Meta Muse", ["Muse"], None),
   ("Shopping without switching apps", ["directly"], None)], "TOOLS"),
 ("s5", "Regulation landed too. New York banned AI chatbot toys for five years, and Tidal will delete twenty-nine million fully AI-generated songs next month.",
  [("NY bans AI toys 5 years", ["banned"], "5年"),
   ("Tidal deletes 29M AI songs", ["29M"], "29M")], "IMPACT"),
 ("s6", "And a warning shot: Character.AI's bankruptcy auction puts twenty-one million users' private chats on the table — including 2.1 million minors. State attorneys general are fighting back.",
  [("Bankruptcy auction", ["auction"], None),
   ("21M users' private chats", ["21M"], "21M")], "IMPACT"),
 ("s7", "On the health side, Ant Group open-sourced a model that reads your sleep and physiological signals to predict 150 diseases over the next six years.",
  [("Open-sourced health model", ["open-sourced"], None),
   ("Sleep → 150 diseases in 6 years", ["150"], "150")], "TOOLS"),
 ("sec-oss", "On GitHub, agent infrastructure changes weekly — payment foundation models, proactive perception, self-evolving evaluations.",
  [("Open source: agent infra weekly", ["weekly"], None)], "GITHUB TRENDING"),
 ("sec-papers", "Papers send three signals: agents get lazy, keep watch, and fail the mirror test — evaluation is asking whether agents are truly reliable.",
  [("Papers: three evaluation signals", ["three"], None),
   ("Lazy, watchful, mirror test", ["mirror"], None)], "HF PAPERS"),
 ("sec-trends", "Four signals: compute in orbit, agents going commercial, regulation tightening, and open-source health. The interface between AI and the real world is being rewritten.",
  [("Four signals", ["Four"], None), ("Compute in orbit", ["orbit"], None),
   ("Regulation tightening", ["tightening"], None)], "TRENDS"),
 ("insight", "My take: AI is no longer waiting in a chat box for you — it shows up in your life. The real question isn't whether it can, it's whether you let it.",
  [("No longer waiting", ["waiting"], None),
   ("Whether you let it", ["let"], None)], "MY TAKE"),
 ("outro", "See you next week.", [], "SEE YOU NEXT WEEK."),
]
en_segs = []
for sid, narr, subs, on in EN:
    cues = []
    for item in subs:
        t, h = item[0], item[1]
        c = {"text": t, "highlight": h}
        if len(item) > 2 and item[2]:
            c["stat"] = item[2]
        cues.append(c)
    en_segs.append({"id": sid, "kind": ("hook" if sid == "hook" else
                                        "insight" if sid == "insight" else
                                        "outro" if sid == "outro" else "story"),
                    "narration": narr, "subtitles": cues, "on_screen": on})
en = {"week": "2026-11-20_2026-11-26", "lang": "en",
      "theme_headline": "AI LEFT THE CHAT BOX.",
      "segments": en_segs,
      "insight_statement": "AI shows up in your life — the real question is whether you let it.",
      "total_word_count": sum(len(s["narration"].split()) for s in en_segs)}
schemas.write_artifact(EP, "script", en, "script.en.json")
print("en 脚本：", en["total_word_count"], "词")
