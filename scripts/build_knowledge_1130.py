# -*- coding: utf-8 -*-
"""build_knowledge_1130：AI 知识系列《RAG 与知识库》HyperFrames HTML 构建器。

用户定版（2026-11-30 三次迭代）：
- 苹果即视感 + 去 AI 味：排版驱动（大标题/大留白/单色强调），禁 emoji 贴纸、禁彩色大块
- 交互感：模拟光标点击/搜索框逐字输入/勾选/按钮按压；右下角卡通角色常驻（topapi 生成）
- 声音：克隆声源（与周报统一）；时长 3-5 分钟；Σ场景秒=WAV 严格成立（声画零漂移）
契约：与 weekly_video/render.py 一致（template + #root + paused GSAP + window.__timelines）
"""
import json, shutil, subprocess, sys
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent
EP = PROJ / "knowledge" / "2026-11-30-rag-kb"
OUT = EP / "render"
W, H = 1080, 1920
GAP = 0.4

# iOS 系统色板（单强调色原则：蓝为主，绿/红仅表状态，灰阶分层）
INK = "#1d1d1f"; PAPER = "#f5f5f7"; BLUE = "#0071e3"; AMBER = "#ff9500"
SUB = "#6e6e73"; FAINT = "#aeaeb2"; GREEN = "#34c759"; RED = "#ff3b30"
HAIR = "rgba(0,0,0,0.08)"; BLUE_T = "rgba(0,113,227,0.08)"; GREEN_T = "rgba(52,199,89,0.10)"


def ffprobe_dur(p: Path) -> float:
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                 "format=duration", "-of", "csv=p=0", str(p)],
                                capture_output=True, text=True).stdout.strip())


def wav_dur(sid: str) -> float:
    return ffprobe_dur(EP / "assets" / "audio" / "zh" / f"{sid}.wav")


BASE_CSS = f"""
    @font-face {{ font-family: 'PingFangLocal'; src: local('PingFang SC'); }}
    @font-face {{ font-family: 'PingFang SC'; src: local('PingFang SC'); }}
    #root {{ position: absolute; inset: 0; background: {PAPER}; color: {INK};
      font-family: 'PingFangLocal', 'PingFang SC', sans-serif; overflow: hidden;
      -webkit-font-smoothing: antialiased; }}
    /* 苹果风毛玻璃顶栏 */
    .topbar {{ position: absolute; left: 0; right: 0; top: 0; height: 130px;
      display: flex; align-items: center; justify-content: space-between;
      padding: 0 60px; box-sizing: border-box;
      background: rgba(255,255,255,0.72); backdrop-filter: blur(24px) saturate(1.6);
      border-bottom: 1px solid {HAIR}; }}
    .tb-badge {{ font-size: 26px; font-weight: 600; color: {BLUE}; letter-spacing: 1px; }}
    .tb-ep {{ font-size: 26px; font-weight: 600; color: {SUB}; letter-spacing: 0.5px; }}
    .headline {{ position: absolute; left: 60px; top: 190px; right: 60px;
      font-size: 62px; font-weight: 800; letter-spacing: 0; line-height: 1.2; }}
    .headline .hl {{ color: {BLUE}; }}
    .headline .sub {{ display: block; margin-top: 18px; font-size: 30px; font-weight: 600;
      color: {SUB}; letter-spacing: 1px; }}
    .cap {{ position: absolute; left: 40px; right: 40px; top: 1660px; min-height: 90px;
      display: flex; align-items: center; justify-content: center; }}
    .cap span {{ font-size: 38px; font-weight: 600; color: {INK}; text-align: center;
      line-height: 1.4; letter-spacing: 0.5px; }}
    .cap .em {{ color: {BLUE}; font-weight: 800; }}
    .logo {{ position: absolute; right: 40px; bottom: 40px; width: 120px; height: 120px;
      border-radius: 30px; background: #fff; box-shadow: 0 8px 30px rgba(0,0,0,0.12);
      display: flex; align-items: center; justify-content: center; overflow: hidden; }}
    .logo img {{ width: 108px; height: 108px; object-fit: contain; border-radius: 24px; }}
    .prog {{ position: absolute; left: 0; bottom: 0; width: 100%; height: 6px;
      background: rgba(0,0,0,0.06); }}
    .prog i {{ position: absolute; left: 0; top: 0; height: 6px; width: 0;
      background: {BLUE}; border-radius: 0 3px 3px 0; }}
    .cur {{ position: absolute; left: 0; top: 0; width: 54px; height: 54px; z-index: 99;
      transform: translate(-140px, -140px); }}
    .cur svg {{ filter: drop-shadow(0 3px 8px rgba(0,0,0,0.30)); }}
    /* 白卡片：无边框、大圆角、柔影 */
    .card {{ position: absolute; background: #fff; border-radius: 30px;
      box-shadow: 0 6px 28px rgba(0,0,0,0.07); box-sizing: border-box; }}
    .bub {{ position: absolute; border-radius: 28px; padding: 26px 30px; box-sizing: border-box;
      font-size: 32px; font-weight: 600; line-height: 1.45; }}
    .bub-user {{ background: {BLUE}; color: #fff; border-bottom-right-radius: 8px;
      box-shadow: 0 6px 20px rgba(0,113,227,0.28); }}
    .bub-ai {{ background: rgba(255,255,255,0.92); color: {INK};
      border-bottom-left-radius: 8px; box-shadow: 0 4px 18px rgba(0,0,0,0.06); }}
    .chip {{ display: inline-flex; align-items: center; border-radius: 999px;
      padding: 10px 24px; font-size: 26px; font-weight: 700; box-sizing: border-box; }}
"""


def page(comp_id, extra_css, body, tweens):
    tl = "\n      ".join(t for t in tweens if t)
    return f"""<template>
  <style>{BASE_CSS}
    {extra_css}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-width="{W}" data-height="{H}">
    {body}
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    {tl}
    window.__timelines["{comp_id}"] = tl;
  </script>
</template>
"""


def chrome(comp_id, prog_from, prog_to):
    return f"""
    <div class="topbar" data-layout-ignore>
      <div class="tb-badge">AI 知识 3 分钟</div>
      <div class="tb-ep">#02 · RAG 与知识库</div>
    </div>
    <div class="cap" data-layout-ignore><span id="{comp_id}-cap"></span></div>
    <div class="logo" data-layout-ignore><img src="assets/logo.png" alt=""></div>
    <div class="prog" data-layout-ignore><i id="{comp_id}-prog" style="width:{prog_from * 100:.1f}%"></i></div>
    <div class="cur" id="{comp_id}-cur" data-layout-ignore>
      <svg viewBox="0 0 24 24" width="54" height="54"><path d="M4 2 L20 13 L12.5 14.5 L9 22 Z"
        fill="#1d1d1f" stroke="#fff" stroke-width="1.6"/></svg>
    </div>
"""


def cap_tween(comp_id, text, t, dur=0.25):
    esc = text.replace('"', '\\"')
    return (f'tl.call(function() {{ document.querySelector("#{comp_id}-cap").innerHTML = "{esc}"; }}, null, {t});\n'
            f'    tl.fromTo("#{comp_id}-cap", {{ opacity: 0, y: 14 }}, '
            f'{{ opacity: 1, y: 0, duration: {dur}, ease: "power2.out" }}, {t});')


def move_cur(comp_id, x, y, t, dur=0.7, click=False):
    s = [f'tl.to("#{comp_id}-cur", {{ x: {x}, y: {y}, duration: {dur}, ease: "power2.inOut" }}, {t});']
    if click:
        s.append(f'tl.to("#{comp_id}-cur", {{ scale: 0.82, duration: 0.09 }}, {t + dur:.2f});')
        s.append(f'tl.to("#{comp_id}-cur", {{ scale: 1, duration: 0.12 }}, {t + dur + 0.09:.2f});')
    return s


# ── 场景 ──────────────────────────────────────────────────
def c_hook(cid, dur):
    css = f"""
    #{cid}-win {{ position: absolute; left: 60px; right: 60px; top: 300px; height: 860px;
      background: #fff; border-radius: 34px; box-shadow: 0 10px 40px rgba(0,0,0,0.08);
      overflow: hidden; }}
    #{cid}-q {{ position: absolute; right: 40px; top: 40px; max-width: 620px; }}
    #{cid}-a {{ position: absolute; left: 40px; top: 210px; max-width: 640px; }}
    #{cid}-flag {{ position: absolute; left: 70px; top: 500px; background: {RED}1a;
      color: {RED}; }}
    #{cid}-paper {{ position: absolute; left: 90px; right: 90px; top: 1220px; height: 330px;
      background: {BLUE}; border-radius: 34px; color: #fff; display: flex; flex-direction: column;
      align-items: center; justify-content: center; gap: 16px;
      box-shadow: 0 16px 44px rgba(0,113,227,0.30); }}
    #{cid}-paper .pt {{ font-size: 56px; font-weight: 800; letter-spacing: 2px; }}
    #{cid}-paper .s {{ font-size: 28px; font-weight: 600; opacity: 0.9; letter-spacing: 2px; }}
    """
    body = f"""
    <div id="{cid}-win" class="clip" data-start="0.2" data-duration="20">
      <div id="{cid}-q" class="bub bub-user">我们公司的年假制度是怎样的？</div>
      <div id="{cid}-a" class="bub bub-ai">根据公司规定，年假是每年 40 天，且可以折现……<br>
        <span style="color:{SUB};font-size:26px;font-weight:600;">—— 来自模型的记忆</span></div>
      <div id="{cid}-flag" class="chip">幻觉 · 查无此据</div>
    </div>
    <div id="{cid}-paper" class="clip" data-start="0" data-duration="20">
      <div class="pt">先搜，再答</div>
      <div class="s">RAG · 检索增强生成</div>
    </div>
    {chrome(cid, 0, 1/8)}
    """
    t = [f'tl.fromTo("#{cid}-win", {{ opacity: 0, y: 40 }}, {{ opacity: 1, y: 0, duration: 0.45, ease: "power3.out" }}, 0.2);']
    t += move_cur(cid, 520, 350, 0.6, 0.7)
    t += [f'tl.fromTo("#{cid}-q", {{ opacity: 0, scale: 0.9 }}, {{ opacity: 1, scale: 1, duration: 0.3, ease: "back.out(1.6)" }}, 1.3);',
          f'tl.fromTo("#{cid}-a", {{ opacity: 0, y: 24 }}, {{ opacity: 1, y: 0, duration: 0.35, ease: "power2.out" }}, 2.4);',
          f'tl.fromTo("#{cid}-flag", {{ opacity: 0, scale: 0.9 }}, {{ opacity: 1, scale: 1, duration: 0.35, ease: "back.out(1.5)" }}, 4.0);']
    t += move_cur(cid, 220, 700, 4.6, 0.6, click=True)
    t += [f'tl.to("#{cid}-win", {{ opacity: 0.25, scale: 0.96, duration: 0.4 }}, 6.2);',
          f'tl.fromTo("#{cid}-paper", {{ opacity: 0, y: 60, scale: 0.92 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.5, ease: "power3.out" }}, 6.5);']
    t.append(cap_tween(cid, '教大模型 · <span class="em">开卷考试</span>', 6.6))
    return page(cid, css, body, t)


def c_what(cid, dur):
    css = f"""
    .flow {{ position: absolute; top: 420px; left: 60px; right: 60px; display: flex;
      flex-direction: column; gap: 28px; }}
    .fstep {{ display: flex; align-items: center; gap: 30px; background: #fff;
      border-radius: 30px; padding: 34px 38px; box-shadow: 0 6px 28px rgba(0,0,0,0.07); }}
    .fnum {{ width: 84px; height: 84px; border-radius: 50%; display: flex; align-items: center;
      justify-content: center; font-size: 36px; font-weight: 800; color: {BLUE};
      background: {BLUE_T}; flex: none; }}
    .ft {{ font-size: 37px; font-weight: 800; }}
    .fd {{ font-size: 27px; color: {SUB}; margin-top: 8px; font-weight: 600; }}
    """
    steps = [("01", "你提问", "「RAG 是什么？」"),
             ("02", "先搜知识库", "从资料里翻出相关的那几页"),
             ("03", "摆进提示词", "把资料放到模型面前"),
             ("04", "照着资料答", "有据可查，幻觉退散")]
    cards = ""
    for i, (num, ft, fd) in enumerate(steps):
        cards += (f'<div class="fstep clip" data-start="{0.3 + i * 0.4:.1f}" data-duration="20" '
                  f'id="{cid}-s{i}"><div class="fnum">{num}</div>'
                  f'<div><div class="ft">{ft}</div><div class="fd">{fd}</div></div></div>')
    body = f"""
    <div class="headline clip" data-start="0.1" data-duration="20">RAG = <span class="hl">先搜，再答</span>
      <span class="sub">像学霸答题：先翻书，再开口</span></div>
    <div class="flow">{cards}</div>
    {chrome(cid, 1/8, 2/8)}
    """
    t = []
    for i in range(4):
        t.append(f'tl.fromTo("#{cid}-s{i}", {{ opacity: 0, x: -60 }}, {{ opacity: 1, x: 0, duration: 0.4, ease: "power3.out" }}, {0.3 + i * 0.4});')
    t += move_cur(cid, 430, 540, 1.0, 0.6, click=True)
    t += move_cur(cid, 430, 690, 1.9, 0.6, click=True)
    t += move_cur(cid, 430, 840, 2.8, 0.6, click=True)
    t += move_cur(cid, 430, 990, 3.7, 0.6, click=True)
    t.append(cap_tween(cid, '四个字：<span class="em">先搜再答</span>', 0.5))
    return page(cid, css, body, t)


def c_why(cid, dur):
    css = f"""
    .grid {{ position: absolute; left: 60px; right: 60px; top: 430px;
      display: grid; grid-template-columns: 1fr 1fr; gap: 30px; }}
    .pit {{ background: #fff; border-radius: 30px; padding: 38px 34px;
      box-shadow: 0 6px 28px rgba(0,0,0,0.07); height: 320px; box-sizing: border-box;
      position: relative; }}
    .pit .nn {{ font-size: 30px; font-weight: 800; color: {FAINT}; letter-spacing: 2px; }}
    .pit .tt {{ font-size: 36px; font-weight: 800; margin-top: 16px; }}
    .pit .dd {{ font-size: 26px; color: {SUB}; margin-top: 14px; line-height: 1.5; font-weight: 600; }}
    .stamp {{ position: absolute; right: 16px; top: 16px; padding: 8px 18px;
      font-size: 25px; font-weight: 800; color: {GREEN}; background: {GREEN_T};
      border-radius: 999px; transform: rotate(-4deg); opacity: 0; }}
    """
    pits = [("01", "知识过期", "记忆停在训练那天"),
            ("02", "爱编（幻觉）", "不知道也硬答"),
            ("03", "偏科", "不懂你公司的门道"),
            ("04", "记性有限", "塞不下整个文档库")]
    cards = ""
    for i, (nn, tt, dd) in enumerate(pits):
        cards += (f'<div class="pit clip" data-start="{0.2 + i * 0.35:.2f}" data-duration="20" id="{cid}-p{i}">'
                  f'<div class="nn">{nn}</div><div class="tt">{tt}</div><div class="dd">{dd}</div>'
                  f'<div class="stamp" id="{cid}-st{i}">开卷解决</div></div>')
    body = f"""
    <div class="headline clip" data-start="0.1" data-duration="20">闭卷考试的 <span class="hl">四个坑</span></div>
    <div class="grid">{cards}</div>
    {chrome(cid, 2/8, 3/8)}
    """
    t = []
    for i in range(4):
        t.append(f'tl.fromTo("#{cid}-p{i}", {{ opacity: 0, scale: 0.9, y: 30 }}, {{ opacity: 1, scale: 1, y: 0, duration: 0.35, ease: "back.out(1.4)" }}, {0.2 + i * 0.35});')
        t.append(f'tl.fromTo("#{cid}-st{i}", {{ opacity: 0, scale: 1.4 }}, {{ opacity: 1, scale: 1, duration: 0.3, ease: "power3.in" }}, {1.9 + i * 0.5:.2f});')
    t += move_cur(cid, 540, 540, 0.6, 0.6)
    t.append(cap_tween(cid, '不懂就查，查到再答，<span class="em">答必有据</span>', 1.6))
    return page(cid, css, body, t)


def c_index_a(cid, dur):
    css = f"""
    #{cid}-doc {{ position: absolute; left: 50%; top: 330px; width: 300px; height: 360px;
      margin-left: -150px; background: #fff; border-radius: 20px;
      box-shadow: 0 12px 34px rgba(0,0,0,0.12); padding: 44px 36px; box-sizing: border-box; }}
    #{cid}-doc i {{ display: block; height: 16px; border-radius: 8px; background: {HAIR};
      margin-top: 26px; }}
    #{cid}-doc i:nth-child(1) {{ width: 60%; background: {BLUE_T}; }}
    #{cid}-label {{ position: absolute; left: 0; right: 0; top: 740px; text-align: center;
      font-size: 30px; color: {SUB}; font-weight: 700; opacity: 0; }}
    .wall {{ position: absolute; left: 60px; right: 60px; top: 830px;
      display: grid; grid-template-columns: repeat(4, 1fr); gap: 20px; }}
    .pcard {{ height: 230px; background: #fff; border-radius: 20px;
      box-shadow: 0 6px 20px rgba(0,0,0,0.07); display: flex; align-items: center;
      justify-content: center; font-size: 30px; color: {SUB}; font-weight: 800; }}
    .tag {{ position: absolute; left: 60px; right: 60px; top: 1380px;
      display: flex; justify-content: center; }}
    .tag span {{ background: {BLUE_T}; color: {BLUE}; border-radius: 999px; padding: 16px 40px;
      font-size: 30px; font-weight: 800; opacity: 0; }}
    """
    wall = ""
    for i in range(8):
        wall += f'<div class="pcard clip" data-start="{0.9 + i * 0.14:.2f}" data-duration="20" id="{cid}-w{i}">块 {i + 1}</div>'
    body = f"""
    <div class="headline clip" data-start="0.1" data-duration="20">第一步 · 建库：<span class="hl">切卡片</span></div>
    <div id="{cid}-doc" class="clip" data-start="0.15" data-duration="20"><i></i><i></i><i></i><i></i></div>
    <div id="{cid}-label">整本书没法翻 —— 切成卡片才好找</div>
    <div class="wall">{wall}</div>
    <div id="{cid}-tag" class="tag clip" data-start="0" data-duration="20"><span id="{cid}-tagt">命门：太大全是噪音 · 太小答案截断</span></div>
    {chrome(cid, 3/8, 4/8)}
    """
    t = [f'tl.fromTo("#{cid}-doc", {{ opacity: 0, scale: 0.7, rotation: -4 }}, {{ opacity: 1, scale: 1, rotation: 0, duration: 0.45, ease: "back.out(1.4)" }}, 0.15);',
         f'tl.to("#{cid}-doc", {{ y: 120, scale: 0.85, duration: 0.5, ease: "power2.inOut" }}, 1.3);',
         f'tl.to("#{cid}-label", {{ opacity: 1, duration: 0.3 }}, 1.5);',
         f'tl.to("#{cid}-doc", {{ opacity: 0, scale: 0.6, duration: 0.35 }}, 2.0);']
    for i in range(8):
        t.append(f'tl.fromTo("#{cid}-w{i}", {{ opacity: 0, y: 40, scale: 0.8 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.3, ease: "back.out(1.5)" }}, {0.9 + i * 0.14:.2f});')
    t += move_cur(cid, 300, 480, 0.5, 0.5, click=True)
    t.append(f'tl.fromTo("#{cid}-tagt", {{ opacity: 0, y: 30, scale: 0.9 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.4, ease: "back.out(1.5)" }}, 3.2);')
    t.append(cap_tween(cid, '命门：<span class="em">太大全是噪音，太小答案被切断</span>', 3.3))
    return page(cid, css, body, t)


def c_index_b(cid, dur):
    css = f"""
    #{cid}-finger {{ position: absolute; left: 60px; right: 60px; top: 330px; height: 280px;
      background: #fff; border-radius: 30px; box-shadow: 0 6px 28px rgba(0,0,0,0.07);
      display: flex; align-items: center; justify-content: center; gap: 22px;
      font-size: 40px; font-weight: 700; }}
    #{cid}-finger .vec {{ color: {BLUE}; font-weight: 800; }}
    #{cid}-lib {{ position: absolute; left: 60px; right: 60px; top: 690px; height: 680px;
      background: #fff; border-radius: 34px; box-shadow: 0 6px 28px rgba(0,0,0,0.07);
      overflow: hidden; }}
    #{cid}-shelf {{ position: absolute; left: 0; right: 0; top: 60px; text-align: center;
      font-size: 38px; font-weight: 800; }}
    #{cid}-shelf2 {{ position: absolute; left: 0; right: 0; top: 120px; text-align: center;
      font-size: 27px; font-weight: 600; color: {SUB}; }}
    .dot {{ position: absolute; width: 24px; height: 24px; border-radius: 50%;
      background: {BLUE}; opacity: 0; }}
    .dot.warm {{ background: {BLUE}; opacity: 0; }}
    """
    dots = ""
    import math
    for i in range(14):
        ang = i / 14 * 6.28
        x = 240 + 380 * math.cos(ang * 1.7) * 0.42
        y = 330 + 300 * math.sin(ang) * 0.75
        dots += f'<div class="dot clip" data-start="{0.9 + i * 0.12:.2f}" data-duration="20" id="{cid}-d{i}" style="left:{x:.0f}px; top:{y:.0f}px;"></div>'
    body = f"""
    <div class="headline clip" data-start="0.1" data-duration="20">卡片 → <span class="hl">语义指纹</span></div>
    <div id="{cid}-finger" class="clip" data-start="0.15" data-duration="20">
      <span>文本</span><span style="color:{BLUE};">→</span><span class="vec">[0.23, −0.57, …]</span>
    </div>
    <div id="{cid}-lib" class="clip" data-start="0" data-duration="20">
      <div id="{cid}-shelf">向量数据库</div>
      <div id="{cid}-shelf2">不按书名找书 · 按「意思」找书的智能图书馆</div>
      {dots}
    </div>
    {chrome(cid, 3/8, 4/8)}
    """
    t = [f'tl.fromTo("#{cid}-finger", {{ opacity: 0, y: 30 }}, {{ opacity: 1, y: 0, duration: 0.4, ease: "power3.out" }}, 0.15);',
         f'tl.fromTo("#{cid}-lib", {{ opacity: 0, y: 50 }}, {{ opacity: 1, y: 0, duration: 0.45, ease: "power3.out" }}, 0.6);']
    for i in range(14):
        t.append(f'tl.fromTo("#{cid}-d{i}", {{ opacity: 0, scale: 0 }}, {{ opacity: 1, scale: 1, duration: 0.25, ease: "back.out(2)" }}, {0.9 + i * 0.12:.2f});')
    t += move_cur(cid, 540, 480, 0.4, 0.5, click=True)
    t.append(cap_tween(cid, '意思相近的文字，<span class="em">指纹也相近</span>', 1.0))
    return page(cid, css, body, t)


def c_retrieval(cid, dur):
    css = f"""
    #{cid}-search {{ position: absolute; left: 60px; right: 60px; top: 360px; height: 110px;
      background: #fff; border-radius: 28px; display: flex; align-items: center;
      padding: 0 34px; font-size: 34px; font-weight: 700;
      box-shadow: 0 6px 24px rgba(0,0,0,0.08), 0 0 0 3px {BLUE} inset; }}
    #{cid}-qtext {{ color: {INK}; }}
    #{cid}-caret {{ display: inline-block; width: 3px; height: 40px; background: {BLUE};
      margin-left: 8px; vertical-align: middle; }}
    .lane {{ position: absolute; top: 540px; width: 440px; height: 300px; background: #fff;
      border-radius: 30px; padding: 34px; box-sizing: border-box;
      box-shadow: 0 6px 28px rgba(0,0,0,0.07); }}
    .lane .lt {{ font-size: 34px; font-weight: 800; }}
    .lane .ld {{ font-size: 26px; color: {SUB}; margin-top: 14px; font-weight: 600; line-height: 1.5; }}
    #{cid}-lane1 {{ left: 60px; }}
    #{cid}-lane2 {{ right: 60px; }}
    #{cid}-merge {{ position: absolute; left: 0; right: 0; top: 900px; display: flex;
      justify-content: center; opacity: 0; }}
    #{cid}-merge span {{ background: {BLUE}; color: #fff; border-radius: 999px;
      padding: 16px 44px; font-size: 30px; font-weight: 800; }}
    #{cid}-judge {{ position: absolute; left: 60px; right: 60px; top: 1010px; height: 400px;
      background: #fff; border-radius: 30px; box-shadow: 0 6px 28px rgba(0,0,0,0.07);
      padding: 38px 42px; box-sizing: border-box; opacity: 0; }}
    .jr {{ display: flex; align-items: center; gap: 22px; margin-top: 28px; }}
    .jr .jn {{ width: 200px; font-size: 27px; font-weight: 700; color: {SUB}; }}
    .jr .bar {{ flex: 1; height: 28px; background: rgba(0,0,0,0.06); border-radius: 999px;
      overflow: hidden; }}
    .jr .bar i {{ display: block; height: 28px; width: 0; border-radius: 999px;
      background: {BLUE}; }}
    """
    body = f"""
    <div class="headline clip" data-start="0.1" data-duration="20">第二步 · 检索：<span class="hl">双管齐下</span></div>
    <div id="{cid}-search" class="clip" data-start="0.2" data-duration="20">
      <span id="{cid}-qtext"></span><i id="{cid}-caret"></i>
    </div>
    <div id="{cid}-lane1" class="lane clip" data-start="1.6" data-duration="20">
      <div class="lt">语义检索</div>
      <div class="ld">按<b>意思</b>找 —— 同义改写也逃不掉</div>
    </div>
    <div id="{cid}-lane2" class="lane clip" data-start="1.8" data-duration="20">
      <div class="lt">关键词检索</div>
      <div class="ld">按<b>字面</b>找 —— 编号、专有名词一抓一个准</div>
    </div>
    <div id="{cid}-merge" class="clip" data-start="0" data-duration="20"><span>两路召回 · 合并</span></div>
    <div id="{cid}-judge" class="clip" data-start="0" data-duration="20">
      <div style="font-size:34px;font-weight:800;">重排序 · 面试官二次筛选</div>
      <div class="jr"><div class="jn">卡片 A</div><div class="bar"><i id="{cid}-b1" style="opacity:1;"></i></div></div>
      <div class="jr"><div class="jn">卡片 B</div><div class="bar"><i id="{cid}-b2" style="opacity:0.55;"></i></div></div>
      <div class="jr"><div class="jn">卡片 C</div><div class="bar"><i id="{cid}-b3" style="opacity:0.25;"></i></div></div>
    </div>
    {chrome(cid, 4/8, 5/8)}
    """
    q = "员工年假怎么折算？"
    t = []
    for i, _ in enumerate(q):
        t.append(f'tl.call(function() {{ document.querySelector("#{cid}-qtext").textContent = "{q[:i + 1]}"; }}, null, {0.6 + i * 0.12:.2f});')
    t += [f'tl.fromTo("#{cid}-lane1", {{ opacity: 0, x: -50 }}, {{ opacity: 1, x: 0, duration: 0.4, ease: "power3.out" }}, 1.6);',
          f'tl.fromTo("#{cid}-lane2", {{ opacity: 0, x: 50 }}, {{ opacity: 1, x: 0, duration: 0.4, ease: "power3.out" }}, 1.8);',
          f'tl.to("#{cid}-merge", {{ opacity: 1, duration: 0.3 }}, 3.0);',
          f'tl.fromTo("#{cid}-judge", {{ opacity: 0, y: 40 }}, {{ opacity: 1, y: 0, duration: 0.4, ease: "power3.out" }}, 3.8);',
          f'tl.to("#{cid}-b1", {{ width: "92%", duration: 0.5, ease: "power2.out" }}, 4.2);',
          f'tl.to("#{cid}-b2", {{ width: "61%", duration: 0.5, ease: "power2.out" }}, 4.5);',
          f'tl.to("#{cid}-b3", {{ width: "23%", duration: 0.5, ease: "power2.out" }}, 4.8);']
    t += move_cur(cid, 500, 415, 0.3, 0.5, click=True)
    t.append(cap_tween(cid, '向量抓意思，关键词抓字面，<span class="em">重排序压轴</span>', 3.6))
    return page(cid, css, body, t)


def c_generation(cid, dur):
    css = f"""
    #{cid}-box {{ position: absolute; left: 60px; right: 60px; top: 360px; height: 280px;
      background: #fff; border-radius: 30px; padding: 34px 40px; box-sizing: border-box;
      box-shadow: 0 6px 28px rgba(0,0,0,0.07); }}
    #{cid}-box .bt {{ font-size: 28px; font-weight: 700; color: {SUB}; letter-spacing: 1px; }}
    #{cid}-pill {{ display: inline-block; background: {BLUE_T}; color: {BLUE};
      border-radius: 14px; padding: 14px 26px; margin: 20px 16px 0 0; font-size: 28px;
      font-weight: 700; }}
    #{cid}-pill.plain {{ background: rgba(0,0,0,0.05); color: {INK}; }}
    .rules {{ position: absolute; left: 60px; right: 60px; top: 720px;
      display: flex; flex-direction: column; gap: 28px; }}
    .rule {{ background: #fff; border-radius: 28px; padding: 34px 36px; font-size: 34px;
      font-weight: 700; display: flex; align-items: center; gap: 26px;
      box-shadow: 0 6px 28px rgba(0,0,0,0.07); }}
    .rule .box {{ width: 58px; height: 58px; border-radius: 16px; background: {BLUE_T};
      display: flex; align-items: center; justify-content: center; font-size: 36px;
      color: {GREEN}; font-weight: 900; flex: none; }}
    .rule .bx {{ opacity: 0; }}
    """
    body = f"""
    <div class="headline clip" data-start="0.1" data-duration="20">第三步 · 生成：<span class="hl">立规矩</span></div>
    <div id="{cid}-box" class="clip" data-start="0.2" data-duration="20">
      <div class="bt">提示词组装台</div>
      <span id="{cid}-pl1" class="pill" style="opacity:0;">检索片段 ×5</span>
      <span id="{cid}-pl2" class="pill plain" style="opacity:0;">用户问题</span>
      <span id="{cid}-pl3" class="pill plain" style="opacity:0;">回答要求</span>
    </div>
    <div class="rules">
      <div class="rule clip" data-start="1.6" data-duration="20"><div class="box"><span class="bx" id="{cid}-ck1">✓</span></div>只准照着资料说</div>
      <div class="rule clip" data-start="2.0" data-duration="20"><div class="box"><span class="bx" id="{cid}-ck2">✓</span></div>说的时候，标明出自哪张卡片</div>
      <div class="rule clip" data-start="2.4" data-duration="20"><div class="box"><span class="bx" id="{cid}-ck3">✓</span></div>资料里没有 —— 老实承认不知道</div>
    </div>
    {chrome(cid, 5/8, 6/8)}
    """
    t = [f'tl.fromTo("#{cid}-box", {{ opacity: 0, y: 30 }}, {{ opacity: 1, y: 0, duration: 0.4, ease: "power3.out" }}, 0.2);',
         f'tl.fromTo("#{cid}-pl1", {{ opacity: 0, scale: 0.7 }}, {{ opacity: 1, scale: 1, duration: 0.3, ease: "back.out(1.6)" }}, 0.6);',
         f'tl.fromTo("#{cid}-pl2", {{ opacity: 0, scale: 0.7 }}, {{ opacity: 1, scale: 1, duration: 0.3, ease: "back.out(1.6)" }}, 0.9);',
         f'tl.fromTo("#{cid}-pl3", {{ opacity: 0, scale: 0.7 }}, {{ opacity: 1, scale: 1, duration: 0.3, ease: "back.out(1.6)" }}, 1.2);']
    for i in range(3):
        t += move_cur(cid, 190, 800 + i * 120, 1.5 + i * 0.45, 0.4, click=True)
        t.append(f'tl.to("#{cid}-ck{i + 1}", {{ opacity: 1, scale: 1.25, duration: 0.18, ease: "back.out(2)" }}, {1.9 + i * 0.45:.2f});')
    t.append(cap_tween(cid, '三条规矩 = <span class="em">从「能说会道」到「有据可查」</span>的护栏', 1.6))
    return page(cid, css, body, t)


def c_vs(cid, dur):
    css = f"""
    .col {{ position: absolute; top: 400px; width: 440px; height: 740px; background: #fff;
      border-radius: 34px; padding: 40px 36px; box-sizing: border-box;
      box-shadow: 0 6px 28px rgba(0,0,0,0.07); }}
    #{cid}-l {{ left: 60px; }}
    #{cid}-r {{ right: 60px; }}
    #{cid}-r.win {{ box-shadow: 0 0 0 4px {GREEN} inset, 0 6px 28px rgba(0,0,0,0.07);
      background: {GREEN_T}; }}
    .col .ct {{ font-size: 40px; font-weight: 800; }}
    .col .cs {{ font-size: 26px; color: {SUB}; margin-top: 10px; font-weight: 600; }}
    .col ul {{ margin: 30px 0 0 0; padding: 0; list-style: none; }}
    .col li {{ font-size: 28px; font-weight: 700; margin-top: 26px; display: flex;
      gap: 16px; align-items: baseline; }}
    .col li::before {{ content: "·"; color: {FAINT}; font-weight: 900; }}
    #{cid}-winchip {{ position: absolute; right: 80px; top: 340px; background: {GREEN};
      color: #fff; border-radius: 999px; padding: 14px 32px; font-size: 28px; font-weight: 800;
      opacity: 0; transform: rotate(3deg); }}
    """
    body = f"""
    <div class="headline clip" data-start="0.1" data-duration="20">RAG 还是 <span class="hl">微调</span>？</div>
    <div id="{cid}-l" class="col clip" data-start="0.2" data-duration="20">
      <div class="ct">微调</div><div class="cs">送进培训班，脱产改造</div>
      <ul><li>贵：训练就要 GPU</li><li>慢：改一次一轮训练</li><li>改完就过期</li><li>强项：固定风格输出</li></ul>
    </div>
    <div id="{cid}-r" class="col clip" data-start="0.35" data-duration="20">
      <div class="ct">RAG</div><div class="cs">配一个随用随查的资料库</div>
      <ul><li>便宜：更新知识库即可</li><li>快：资料天天换都不怕</li><li>可溯源，好审计</li><li>强项：知识密集型问答</li></ul>
    </div>
    <div id="{cid}-winchip" class="clip" data-start="0" data-duration="20">知识问答 · 首选 RAG</div>
    {chrome(cid, 6/8, 7/8)}
    """
    t = [f'tl.fromTo("#{cid}-l", {{ opacity: 0, x: -50 }}, {{ opacity: 1, x: 0, duration: 0.4, ease: "power3.out" }}, 0.2);',
         f'tl.fromTo("#{cid}-r", {{ opacity: 0, x: 50 }}, {{ opacity: 1, x: 0, duration: 0.4, ease: "power3.out" }}, 0.35);']
    t += move_cur(cid, 760, 480, 1.8, 0.7, click=True)
    t += [f'tl.to("#{cid}-r", {{ backgroundColor: "{GREEN_T}", boxShadow: "0 0 0 4px {GREEN} inset, 0 6px 28px rgba(0,0,0,0.07)", duration: 0.35 }}, 2.6);',
          f'tl.fromTo("#{cid}-winchip", {{ opacity: 0, scale: 0.8 }}, {{ opacity: 1, scale: 1, duration: 0.35, ease: "back.out(1.6)" }}, 2.8);']
    t.append(cap_tween(cid, '先开卷上线，<span class="em">再按需脱产进修</span> —— 两者不冲突', 2.9))
    return page(cid, css, body, t)


def c_outro(cid, dur):
    css = f"""
    #{cid}-quote {{ position: absolute; left: 60px; right: 60px; top: 400px; text-align: center;
      font-size: 56px; font-weight: 800; line-height: 1.5; }}
    #{cid}-quote .q1 {{ color: {BLUE}; }}
    #{cid}-next {{ position: absolute; left: 180px; top: 720px;
      width: 720px; background: #fff; border-radius: 34px; padding: 44px 48px;
      box-sizing: border-box; box-shadow: 0 6px 28px rgba(0,0,0,0.07); }}
    #{cid}-next .nt {{ font-size: 26px; color: {SUB}; font-weight: 700; letter-spacing: 2px; }}
    #{cid}-next .nh {{ font-size: 44px; font-weight: 800; margin-top: 16px; }}
    #{cid}-next .nd {{ font-size: 27px; color: {SUB}; font-weight: 600; margin-top: 14px; }}
    #{cid}-follow {{ position: absolute; left: 220px; top: 1150px;
      width: 640px; height: 124px; background: {BLUE}; color: #fff; border-radius: 999px;
      display: flex; align-items: center; justify-content: center; font-size: 40px;
      font-weight: 800; letter-spacing: 3px; box-shadow: 0 14px 40px rgba(0,113,227,0.30); }}
    """
    body = f"""
    <div id="{cid}-quote" class="clip" data-start="0.15" data-duration="20">
      知识库质量决定<span class="q1">上限</span><br>检索策略决定<span class="q1">下限</span>
    </div>
    <div id="{cid}-next" class="clip" data-start="0.5" data-duration="20">
      <div class="nt">明日预告 · #03</div>
      <div class="nh">Agent 与工具调用</div>
      <div class="nd">教大模型不只查资料，还要动手干活</div>
    </div>
    <div id="{cid}-follow" class="clip" data-start="0" data-duration="20">＋ 关注 · 每天三分钟</div>
    {chrome(cid, 7/8, 1)}
    """
    t = [f'tl.fromTo("#{cid}-quote", {{ opacity: 0, y: 40 }}, {{ opacity: 1, y: 0, duration: 0.5, ease: "power3.out" }}, 0.15);',
         f'tl.fromTo("#{cid}-next", {{ opacity: 0, y: 50, scale: 0.94 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.45, ease: "power3.out" }}, 0.6);']
    t += move_cur(cid, 700, 1210, 1.6, 0.7, click=True)
    t += [f'tl.to("#{cid}-follow", {{ scale: 0.94, duration: 0.12 }}, 2.3);',
          f'tl.to("#{cid}-follow", {{ scale: 1, duration: 0.16, ease: "back.out(2)" }}, 2.42);',
          f'tl.to("#{cid}-follow", {{ scale: 1.04, duration: 0.5, yoyo: true, repeat: 3, ease: "sine.inOut" }}, 2.8);']
    t.append(cap_tween(cid, '每天三分钟，<span class="em">搞懂一个 AI 核心概念</span>', 1.0))
    return page(cid, css, body, t)


SCENES = [  # (narration id, [(builder, 时长占比), ...])——一个段一条目，段内多场景共享段长
    ("hook", [(c_hook, 1.0)]),
    ("what", [(c_what, 1.0)]),
    ("why", [(c_why, 1.0)]),
    ("indexing", [(c_index_a, 0.55), (c_index_b, 0.45)]),
    ("retrieval", [(c_retrieval, 1.0)]),
    ("generation", [(c_generation, 1.0)]),
    ("vs_ft", [(c_vs, 1.0)]),
    ("outro", [(c_outro, 1.0)]),
]


def main():
    script = json.loads((EP / "artifacts" / "script.zh.json").read_text(encoding="utf-8"))
    logo_src = EP / "assets" / "logo" / "avatar-chibi-photo.png"
    rdir = OUT
    (rdir / "compositions").mkdir(parents=True, exist_ok=True)
    (rdir / "assets").mkdir(exist_ok=True)
    shutil.copy(logo_src, rdir / "assets" / "logo.png")

    hosts, cursor = [], 0.0
    for sid, parts in SCENES:
        d = wav_dur(sid)
        seg_durs = [round(d * frac, 2) for _, frac in parts]
        off = 0.0
        for fi, (builder, _) in enumerate(parts):
            sdur = seg_durs[fi]
            cid = f"{sid}" if len(parts) == 1 else f"{sid}{chr(97 + fi)}"
            html = builder(cid, sdur)
            (rdir / "compositions" / f"{cid}.html").write_text(html, encoding="utf-8")
            hosts.append((cid, round(cursor + off, 2), sdur))
            off += sdur
        cursor += sum(seg_durs) + GAP  # 每段只推进一次：Σ场景 + 段间 gap

    total = round(cursor - GAP, 2)
    sum_scenes = sum(h[2] for h in hosts)
    sum_wav = sum(wav_dur(s["id"]) for s in script["segments"])
    assert abs(sum_scenes - sum_wav) < 0.01, f"时长校验失败 {sum_scenes} vs {sum_wav}"

    mounts = "\n".join(
        f'      <div id="{cid}" data-composition-id="{cid}" '
        f'data-composition-src="compositions/{cid}.html" '
        f'data-start="{start}" data-duration="{d}" '
        f'data-track-kind="graphics" data-width="{W}" data-height="{H}"></div>'
        for cid, start, d in hosts)
    shutil.copy(EP / "assets" / "audio" / "narration.zh.mp3", rdir / "assets" / "narration.mp3")
    index = f"""<html>
  <head>
    <script src="https://cdn.jsdelivr.net/npm/gsap@3/dist/gsap.min.js"></script>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{total}"
         data-width="{W}" data-height="{H}">
{mounts}
      <audio id="narration" class="clip" src="assets/narration.mp3" data-start="0" data-volume="1"></audio>
    </div>
    <script>
      window.__timelines["main"] = gsap.timeline({{ paused: true }});
    </script>
  </body>
</html>
"""
    (rdir / "index.html").write_text(index, encoding="utf-8")
    (EP / "artifacts" / "scene_timing.json").write_text(
        json.dumps({"total": total, "scenes": [{"id": c, "start": s, "dur": d} for c, s, d in hosts]},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"HTML 构建完成：{rdir}（{total}s，{len(hosts)} 场景）· Σ场景={sum_scenes:.2f} = ΣWAV={sum_wav:.2f}")


if __name__ == "__main__":
    main()
