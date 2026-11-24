# -*- coding: utf-8 -*-
"""EP.2026-W48 三分钟版双语文案生成（10 事件 + 3 板块 + 首尾，16 段）。"""
import json
from pathlib import Path

import sys
sys.path.insert(0, "/Users/zhangchao/workspace/agent/projects/ai-weekly-video")
from weekly_video import schemas  # noqa: E402

EP = Path("/Users/zhangchao/workspace/agent/projects/ai-weekly-video/episodes/2026-W48")

# (id, kind, narration, subtitles[(text, highlight, stat|None)], on_screen)
ZH = [
 ("hook", "hook",
  "AI 这周不答题了——它在证明数学、操作真机、接管你的电脑、改写资本市场。十件事，三分钟，一件比一件疯。",
  [("AI 这周不答题了", ["不答题"], None), ("十件事 · 三分钟", ["三分钟"], None)],
  "AI IS LEARNING TO TAKE ACTION"),
 ("s1", "story",
  "第一件，167 年无解的黎曼猜想。一位 Anthropic 数学家声称，和 Claude 联手完成了证明：四页论文，展开超过二十五万页，十四个 Lean 形式化包。同一周，一份写了十二年、九百四十页的纯人类手稿，八小时被 AI 查出错。陶哲轩说：策略清楚，等独立核验。",
  [("167 年无解的黎曼猜想", ["167 年"], None), ("声称与 Claude 联手证明", ["联手"], None),
   ("4 页论文 → 展开 25 万页", ["25 万"], "25万页"), ("940 页手稿 8 小时被查错", ["8 小时"], "8小时"),
   ("陶哲轩：策略清楚 · 待核验", ["待核验"], None)],
  "BREAKTHROUGH · 突破"),
 ("s2", "story",
  "第二件，AI 开始动手。GPT-6.2 真机综合成功率从 19.6% 翻倍到 41.2%，打结、叠 T 恤第一次通过——此前一百四十三次零成功；夹面包从 10% 到 90%。六台工作站单日四百八十场，动作延迟降了三分之一。",
  [("AI 开始动手了", ["动手"], None), ("成功率 19.6% → 41.2%", ["翻倍"], "41.2%"),
   ("打结叠 T 恤：AI 第一次通过", ["第一次"], None), ("单日 480 场 · 延迟降 1/3", ["480"], None)],
  "AGENTS · 智能体"),
 ("s3", "story",
  "第三件，agent 住进你的设备。Gemini 可以直接操作 Mac：整理文件、填表单、跑多步任务；苹果被曝开发原生 agent；开源浏览器 agent 成功率 89%，成本只要十三分之一。",
  [("agent 住进你的设备", ["住进"], None), ("Gemini 直接操作 Mac", ["操作"], None),
   ("苹果被曝暗中开发", [], None), ("浏览器 agent 成功率 89%", ["89%"], "89%")],
  "TOOLS · 工具"),
 ("s4", "story",
  "第四件，游戏公司亲自下场。米哈游发布 Gamer 模型，只看画面就能玩《崩坏：星穹铁道》：五十小时长流程，自主运行超过九成五；四十个未训练任务，成功率从 3.2% 拉到 49.7%。",
  [("米哈游：AI 自己玩星穹铁道", ["自己玩"], None), ("50 小时长流程自主 >95%", [">95%"], None),
   ("未训练任务 3.2% → 49.7%", ["49.7%"], "49.7%")],
  "AGENTS · 智能体"),
 ("s5", "story",
  "第五件，安全攻防。OpenAI 网络智能体一次运行，挖出 Linux 九百四十八个提权漏洞并自动生成补丁，全部交给可信防御方；单次研究成本一百二十万美元，网络安全能力首次达 Critical 级。",
  [("一次运行挖出 948 个提权漏洞", ["948"], "948"), ("补丁自动生成 · 交防御方", ["自动"], None),
   ("成本 120 万美元 · Critical 级", ["Critical"], None)],
  "BREAKTHROUGH · 突破"),
 ("s6", "story",
  "第六件，资本定锚。Anthropic 登陆纳斯达克：首日涨 17.1%，收 97.17 美元，估值约一万八千亿、美股第七；次日回测发行价。七家芯片云巨头私募二百六十亿，算力供应商变成了股东。",
  [("ANT 登陆纳斯达克", ["纳斯达克"], None), ("首日 +17.1% · 美股第七", ["17.1%"], "1.8万亿"),
   ("七巨头私募 260 亿 · 算力商变股东", ["260 亿"], None)],
  "BUSINESS · 商业"),
 ("s7", "story",
  "第七件，英伟达的双面一周。财报营收一千一百五十八亿美元，涨 103%，数据中心涨 110%；但同一周，黄仁勋因丑闻辞职，公开表态愿回归，被新董事会当场拒绝，十九万人联署声援。",
  [("营收 $1158 亿 · +103%", ["+103%"], "+103%"), ("黄仁勋辞职 · 愿回归被拒", ["被拒"], None),
   ("十九万人联署声援", ["19万"], None)],
  "BUSINESS · 商业"),
 ("s8", "story",
  "第八件，世界模型开放了。谷歌 Genie 4 正式可用：自然语言实时改变世界里的天气和角色，自带音频，还能进社区画廊 remix——世界模型从演示走向产品。",
  [("Genie 4 正式可用", ["正式"], None), ("自然语言实时改世界", ["实时"], None),
   ("从演示走向产品", ["产品"], None)],
  "BREAKTHROUGH · 突破"),
 ("s9", "story",
  "第九件，国产具身版图。华为云 CloudRobo 双榜第一：RoboTwin 成功率 88.98%，LIBERO-Pro 81.73%，真机超第二名二十三个百分点，月底全开源。",
  [("华为 CloudRobo 双榜第一", ["双榜"], None), ("RoboTwin 88.98% · LIBERO 81.73%", ["88.98%"], None),
   ("月底全开源", ["开源"], None)],
  "AGENTS · 智能体"),
 ("s10", "story",
  "第十件，国产模型军团。阿里 Qwen4-Max：两万四千亿参数只激活七十一亿，CodeArena 全球第六，成本降 58%；文心、混元、DeepSeek 同周密集放货。",
  [("Qwen4-Max：2.4T 只激活 71B", ["71B"], None), ("CodeArena 全球第 6 · 成本 -58%", ["-58%"], None),
   ("国产军团同周密集放货", ["密集"], None)],
  "TOOLS · 工具"),
 ("sec-oss", "story",
  "开源榜上，agent skills 是绝对主角：十三个 AI 项目里六个是 skills，Claude-BugHunter 单日涨 1716 星，firecrawl 20 万 7 千星，superpowers 32 万星。",
  [("开源榜：skills 绝对主角", ["绝对主角"], None), ("13 个 AI 项目 · 6 个是 skills", ["6个"], None),
   ("BugHunter 单日 +1716★", ["+1716★"], "1716★")],
  "GITHUB TRENDING · 开源榜"),
 ("sec-papers", "story",
  "论文圈，System 1 三线同频：本周最高票 Jeveration 拿快思考做生成；Tideway 让消费级电脑跑 MoE；语言模型开始重写自身权重，RSI 主线加速。",
  [("论文：System 1 三线同频", ["三线同频"], None), ("Jeveration 本周最高票 ↑149", ["↑149"], None),
   ("LLM 重写自身权重 · RSI 加速", ["RSI"], None)],
  "HF PAPERS · 论文精选"),
 ("sec-trends", "story",
  "四个趋势信号：AI 做数学，Lean 形式化成了可信度仲裁；决策小模型，论文工业开源三线同频；通用模型碾压专用 VLA；还有算力资本闭环，卖铲人入股挖金人。",
  [("四大趋势信号", ["四大"], None), ("Lean 成为可信度仲裁", ["仲裁"], None),
   ("卖铲人入股挖金人", ["闭环"], None)],
  "TRENDS · 趋势信号"),
 ("insight", "insight",
  "我的看法：这周真正值得记住的，不是 AI 又变强了，而是它开始替人把事做完——从证明到实操到资本，稀缺的从来是判断力。",
  [("不是变强，而是替你把事做完", ["替你"], None), ("稀缺的从来是判断力", ["判断力"], None)],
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

zh = {"week": "2026-11-17_2026-11-23", "lang": "zh",
      "theme_headline": "AI IS LEARNING TO TAKE ACTION",
      "segments": segs,
      "insight_statement": "这周真正值得记住的，是它开始替人把事做完——稀缺的从来是判断力。",
      "total_word_count": sum(len(s["narration"]) for s in segs)}
schemas.write_artifact(EP, "script", zh, "script.zh.json")
print("zh 脚本 v6：", zh["total_word_count"], "字 ≈", round(zh["total_word_count"] / 6.9), "s")

# ── en 版（本地化写作，~460 词 @2.8词/s ≈ 165s）──
EN = [
 ("hook", "AI stopped answering this week. It proved math, moved real robots, entered your devices, and shook the market. Ten stories, three minutes.",
  [("AI stopped answering", ["stopped"], None)], "AI IS LEARNING TO TAKE ACTION"),
 ("s1", "One: the Riemann hypothesis, unsolved for 167 years. An Anthropic mathematician claims he and Claude completed a proof — four pages unfolding into a quarter million, fourteen Lean packages. The same week, a 940-page human manuscript was found to contain errors — by AI, in eight hours. Terence Tao: the strategy looks clear, verification is pending.",
  [("167 years unsolved", ["167"], None), ("Four pages → 250K unfolded", ["250K"], "250K"),
   ("Tao: promising, unverified", ["unverified"], None)], "BREAKTHROUGH"),
 ("s2", "Two: AI got hands. GPT-6.2 doubled its real-world success rate to 41.2 percent. Knots and folding T-shirts — one hundred forty-three failed attempts before — finally passed. Four hundred eighty runs a day, reactions a third faster.",
  [("Real-world success doubled", ["doubled"], "41.2%"), ("Knots and T-shirts: first pass", ["first"], None),
   ("480 runs a day", ["480"], None)], "AGENTS"),
 ("s3", "Three: agents moved into your devices. Gemini now operates your Mac — files, forms, multi-step work. Apple is reportedly building its own agent. An open-source browser agent completes 89 percent of tasks, at a thirteenth of the cost.",
  [("Agents in your devices", ["devices"], None), ("Gemini operates your Mac", ["Mac"], None),
   ("Browser agent: 89% success", ["89%"], "89%")], "TOOLS"),
 ("s4", "Four: a game studio stepped in. miHoYo's Gamer model plays Honkai: Star Rail by watching the screen alone — fifty hours of play, autonomous ninety-five percent of the time. On forty unseen tasks, success jumped from 3.2 to 49.7 percent.",
  [("miHoYo: AI plays its own game", ["own game"], None), ("50 hours, 95% autonomous", ["95%"], None),
   ("Unseen tasks: 3.2% → 49.7%", ["49.7%"], "49.7%")], "AGENTS"),
 ("s5", "Five: offense and defense. OpenAI's cyber agent found 948 Linux privilege-escalation holes in a single run — and wrote the patches for trusted defenders. One research run cost 1.2 million dollars. Security capability hit Critical for the first time.",
  [("948 holes in one run", ["948"], "948"), ("Patches went to defenders", ["defenders"], None),
   ("First Critical-rated model", ["Critical"], None)], "BREAKTHROUGH"),
 ("s6", "Six: the market found its anchor. Anthropic went public on Nasdaq — up 17.1 percent day one, closing at 97 dollars, roughly 1.8 trillion in value, seventh in the US market. The key detail: seven chip and cloud giants put in 26 billion privately. The suppliers became shareholders.",
  [("ANT on Nasdaq", ["Nasdaq"], None), ("Day one: +17.1%", ["17.1%"], "1.8T"),
   ("Chip giants became shareholders", ["shareholders"], None)], "BUSINESS"),
 ("s7", "Seven: Nvidia's week of two faces. Revenue hit 115.8 billion dollars, up 103 percent, data center up 110. But the same week, Jensen Huang resigned over a scandal, said he would return — and the new board refused, with 190 thousand signatures behind him. One company, two headlines.",
  [("Revenue $115.8B, +103%", ["103%"], "+103%"), ("Jensen resigned, return refused", ["refused"], None),
   ("190K signatures", ["190K"], None)], "BUSINESS"),
 ("s8", "Eight: world models opened up. Google's Genie 4 is now available — change the weather or characters with words, native audio, and a community gallery to remix. World models went from demo to product.",
  [("Genie 4 available", ["available"], None), ("Change worlds with words", ["words"], None),
   ("From demo to product", ["product"], None)], "BREAKTHROUGH"),
 ("s9", "Nine: China's embodied map. Huawei Cloud's CloudRobo leads two boards — 88.98 percent on RoboTwin, 81.73 on LIBERO-Pro, beating second place by twenty-three points on real robots. Full open source this month.",
  [("CloudRobo leads two boards", ["boards"], None), ("88.98% / 81.73%", ["88.98%"], None),
   ("Open source this month", ["open source"], None)], "AGENTS"),
 ("s10", "Ten: China's model lineup. Alibaba's Qwen4-Max — 2.4 trillion parameters, only 71 billion active, sixth in CodeArena, 58 percent cheaper. Ernie, Hunyuan and DeepSeek all shipped the same week.",
  [("Qwen4-Max: 2.4T, 71B active", ["71B"], None), ("CodeArena #6, 58% cheaper", ["cheaper"], None),
   ("The lineup shipped together", ["together"], None)], "TOOLS"),
 ("sec-oss", "On GitHub, agent skills dominate: six of thirteen AI projects are skills. Claude-BugHunter gained 1,716 stars in a day. Firecrawl sits at 207 thousand. Superpowers at 324 thousand.",
  [("skills dominate the charts", ["dominate"], None), ("13 AI repos, 6 are skills", ["6"], None),
   ("BugHunter: +1,716★ a day", ["1,716"], "1716★")], "GITHUB TRENDING"),
 ("sec-papers", "In papers, System-1 is everywhere: this week's top-voted Jeveration turns fast thinking into generation; Tideway runs MoE on consumer PCs; language models now rewrite their own weights — the RSI line is accelerating.",
  [("System-1 three tracks converge", ["converge"], None), ("Jeveration: top voted ↑149", ["149"], None),
   ("LLMs rewrite own weights — RSI", ["RSI"], None)], "HF PAPERS"),
 ("sec-trends", "Four signals: AI doing math, with Lean as the referee; small decision models converging across research, industry and open source; general models crushing specialized VLA; and the compute-capital loop — the shovel sellers bought into the gold rush.",
  [("Four signals", ["Four"], None), ("Lean as the referee", ["referee"], None),
   ("Shovel sellers bought in", ["loop"], None)], "TRENDS"),
 ("insight", "My take: what matters this week isn't that AI got smarter — it started finishing the work. From proofs to robots to capital, the scarce skill is judgment.",
  [("It finishes the work", ["finishes"], None), ("The scarce skill: judgment", ["judgment"], None)],
  "MY TAKE"),
 ("outro", "See you next week.", [], "SEE YOU NEXT WEEK."),
]
en_segs = []
for sid, narr, subs, on in EN:
    cues = []
    for t, h, st in subs:
        c = {"text": t, "highlight": h}
        if st:
            c["stat"] = st
        cues.append(c)
    en_segs.append({"id": sid, "kind": ("hook" if sid == "hook" else
                                        "insight" if sid == "insight" else
                                        "outro" if sid == "outro" else "story"),
                    "narration": narr, "subtitles": cues, "on_screen": on})
en = {"week": "2026-11-17_2026-11-23", "lang": "en",
      "theme_headline": "AI IS LEARNING TO TAKE ACTION",
      "segments": en_segs,
      "insight_statement": "AI started finishing the work — the scarce skill is judgment.",
      "total_word_count": sum(len(s["narration"].split()) for s in en_segs)}
schemas.write_artifact(EP, "script", en, "script.en.json")
print("en 脚本 v6：", en["total_word_count"], "词")
