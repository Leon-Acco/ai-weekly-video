# -*- coding: utf-8 -*-
"""humanize_1126：真人自媒体口吻文案（在 write_script_1126 之后执行覆盖）。"""
import json, sys
sys.path.insert(0, "/Users/zhangchao/workspace/agent/projects/ai-weekly-video")
from pathlib import Path
from weekly_video import schemas  # noqa: E402
EP = Path("/Users/zhangchao/workspace/agent/projects/ai-weekly-video/episodes/2026-11-26")
HUMAN = {
 "jensen": {"narration": "然后是年度大戏的续集。黄仁勋回来了——白宫出面背书，全员大会上道歉、致谢。不过标普那边同步放话：考虑下调英伟达的评级。欢迎回来，但所有人都盯着。", "subtitles": [{"text": "黄仁勋回来了", "highlight": ["回来了"], "stat": "回归"}, {"text": "白宫背书 · 全员道歉致谢", "highlight": ["道歉"], "stat": None}, {"text": "标普考虑下调评级", "highlight": ["下调"], "stat": "AA-"}]},
 "hook": {
  "narration": "AI 这周彻底走出了聊天框——它上太空、进超市、管你的健康，连监管都开始落地。七件事，三分钟，件件改变你的生活。",
  "subtitles": [
   {
    "text": "AI 走出了聊天框",
    "highlight": [
     "走出"
    ]
   },
   {
    "text": "七件事 · 三分钟",
    "highlight": [
     "七件事"
    ]
   }
  ]
 },
 "s1": {
  "narration": "最大的一件在天上。SpaceX 获批建设 Starmind 星球计划：最多一百万颗搭载 AI 芯片的卫星，把算力直接送上太空。地面上抢不到的算力，马斯克要放到轨道上去卖。",
  "subtitles": [
   {
    "text": "SpaceX 获批建设 Starmind",
    "highlight": [
     "获批"
    ],
    "stat": "100万颗"
   },
   {
    "text": "每颗卫星搭载 AI 芯片",
    "highlight": [
     "AI 芯片"
    ]
   },
   {
    "text": "算力上天轨道售卖",
    "highlight": [
     "轨道"
    ]
   }
  ]
 },
 "s2": {
  "narration": "地上也没闲着。高德发布世界模型 ABot-World 0.5：物理反馈全面强化，能攻击、能跳跃、能驾驶，还首发音画同步——权威评测 WBench 物理性和总分双第一。",
  "subtitles": [
   {
    "text": "高德世界模型 ABot-World 0.5",
    "highlight": [
     "世界模型"
    ],
    "stat": "双第一"
   },
   {
    "text": "物理反馈全面强化",
    "highlight": [
     "强化"
    ]
   },
   {
    "text": "首发音画同步生成",
    "highlight": [
     "音画同步"
    ]
   }
  ]
 },
 "s3": {
  "narration": "行业也在换引擎。Loop 循环架构成共识：智谱 GLM-5.4 用七千五百亿参数对标两三万亿的效果；国内团队更早跑通闭环，九千四百万参数硬刚五十亿，显存直降 98%。",
  "subtitles": [
   {
    "text": "Loop 架构成行业共识",
    "highlight": [
     "共识"
    ]
   },
   {
    "text": "GLM-5.4：7500 亿对标 2-3 万亿",
    "highlight": [
     "对标"
    ],
    "stat": "7500亿"
   },
   {
    "text": "国内团队：9400 万硬刚 50 亿",
    "highlight": [
     "硬刚"
    ],
    "stat": "98%"
   }
  ]
 },
 "s4": {
  "narration": "AI 还开始替你花钱。沃尔玛把黑五搬进了 Meta 的 Muse 智能体，直接下单不用切应用；Muse 同时住进了 Instagram 私信。",
  "subtitles": [
   {
    "text": "沃尔玛 × Meta Muse",
    "highlight": [
     "黑五"
    ]
   },
   {
    "text": "AI 直接下单",
    "highlight": [
     "下单"
    ]
   },
   {
    "text": "Muse 住进 Instagram DM",
    "highlight": [
     "DM"
    ]
   }
  ]
 },
 "s5": {
  "narration": "监管同步落地。纽约州禁售 AI 聊天玩具五年；音乐平台 Tidal 宣布删除两千九百万首纯 AI 生成歌曲——十一月起，纯 AI 音乐不再被接受。",
  "subtitles": [
   {
    "text": "纽约州：禁 AI 玩具五年",
    "highlight": [
     "禁售"
    ],
    "stat": "5年"
   },
   {
    "text": "Tidal 删 2900 万首 AI 歌曲",
    "highlight": [
     "2900万"
    ],
    "stat": "2900万"
   }
  ]
 },
 "s6": {
  "narration": "还有一记警钟：Character.AI 破产拍卖，两千一百万用户的私密对话被摆上拍卖桌，其中两百一十万是未成年人——州总检察长已经出手。",
  "subtitles": [
   {
    "text": "Character.AI 破产拍卖",
    "highlight": [
     "拍卖"
    ]
   },
   {
    "text": "2100 万用户私密对话",
    "highlight": [
     "2100万"
    ],
    "stat": "2100万"
   },
   {
    "text": "州总检察长出手挑战",
    "highlight": [
     "出手"
    ]
   }
  ]
 },
 "s7": {
  "narration": "健康方向也有大动作：蚂蚁开源医疗预测模型，只凭睡眠和生理信号，就能预测未来六年一百五十种疾病风险。",
  "subtitles": [
   {
    "text": "蚂蚁开源医疗预测模型",
    "highlight": [
     "开源"
    ]
   },
   {
    "text": "睡眠数据 → 6 年 150 种疾病",
    "highlight": [
     "150种"
    ],
    "stat": "150种"
   }
  ]
 },
 "sec-oss": {
  "narration": "开源榜上，支付基础模型、主动感知智能体、自我进化评测环境轮番登场——agent 的基础设施一周一个样。",
  "subtitles": [
   {
    "text": "开源榜",
    "highlight": [
     "开源"
    ]
   },
   {
    "text": "Agent 基础设施一周一个样",
    "highlight": [
     "一周一个样"
    ]
   }
  ]
 },
 "sec-papers": {
  "narration": "论文圈三个信号：agent 会偷懒、会守夜、还会照镜子——评测开始追问智能体的真实可靠。",
  "subtitles": [
   {
    "text": "论文：三个评测信号",
    "highlight": [
     "评测"
    ]
   },
   {
    "text": "Agent 偷懒 / 守夜 / 照镜子",
    "highlight": [
     "照镜子"
    ]
   }
  ]
 },
 "sec-trends": {
  "narration": "四个趋势：算力上天、agent 商业化、监管收紧、医疗开源——AI 与真实世界的接口正在被重写。",
  "subtitles": [
   {
    "text": "算力上天",
    "highlight": [
     "上天"
    ]
   },
   {
    "text": "Agent 商业化",
    "highlight": [
     "商业化"
    ]
   },
   {
    "text": "监管收紧",
    "highlight": [
     "收紧"
    ]
   },
   {
    "text": "医疗开源",
    "highlight": [
     "开源"
    ]
   }
  ]
 },
 "insight": {
  "narration": "我的看法：AI 已经不在对话框里等你了——它主动出现在你的生活里。真正的问题不是它能不能，而是你让不让。",
  "subtitles": [
   {
    "text": "不在对话框里等你",
    "highlight": [
     "不等"
    ]
   },
   {
    "text": "问题是你让不让",
    "highlight": [
     "让不让"
    ]
   }
  ]
 },
 "outro": {
  "narration": "下周继续，关注 AI 的下一次进化。",
  "subtitles": []
 }
}
script = json.loads((EP / "artifacts/script.zh.json").read_text(encoding="utf-8"))
for seg in script["segments"]:
    if seg["id"] in HUMAN:
        seg["narration"] = HUMAN[seg["id"]]["narration"]
        seg["subtitles"] = HUMAN[seg["id"]]["subtitles"]
script["total_word_count"] = sum(len(s["narration"]) for s in script["segments"])
p = EP / "artifacts" / "script.zh.json"
p.write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
print("humanize 完成：", script["total_word_count"], "字")