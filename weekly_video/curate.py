# -*- coding: utf-8 -*-
"""① 选题编排：从一周 AI 日报提炼周报脚本 script.json。

设计要点：
- 解析每期日报的 TL;DR 区块（编号条目：**标题**（日期）——摘要 — 来源链接）
- 打分挑选 top N，生成开场/正文/结尾的播报旁白
- script.json 是人工可编辑的中间产物：已存在时跳过（除非 --force）
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

import yaml

# 加分关键词（命中标题加分，优先选"有画面感"的新闻）
HOT_WORDS = ["开源", "SOTA", "发布", "证明", "上市", "翻倍", "首例", "第一", "突破", "免费", "实测", "开源权"]
# 降分信号（纯行情细节类，画面感弱）
DOWNSIDE_WORDS = ["收盘", "盘中", "募资", "发行价", "绿鞋"]

# 内容分类关键词（对应栏目定位：突破35% / 产品30% / 商业20% / 影响15%）
CATEGORY_RULES = {
    "突破": ["模型", "SOTA", "证明", "基准", "多模态", "推理", "世界模型", "VLA",
             "机器人", "具身", "算法", "架构", "上下文"],
    "产品": ["开源", "Agent", "框架", "应用", "游戏", "产品", "工具", "平台",
             "上线", "桌面", "插件", "引擎", "客户端"],
    "商业": ["融资", "上市", "财报", "营收", "收购", "市值", "IPO", "估值", "认购", "股份"],
    "影响": ["程序员", "就业", "生活", "普通人", "职业", "取代", "工资", "开发者"],
}

# 钩子模板池（按期轮换；script.json 手改优先）
HOOK_TEMPLATES = [
    "本周 AI 圈，{n} 件大事，一件比一件疯。",
    "如果这周你只看一条 AI 新闻，就看这三条。",
    "这一周 AI 圈的 {n} 件大事，最后一件可能和你有关。",
    "AI 这周没闲着，{n} 件大事，三十秒讲清楚。",
]
# 观点模板池（栏目人格：区别于搬运号的核心；手改优先）
OPINION_TEMPLATES = [
    "我的看法是，真正值得关注的不是 AI 又变聪明了，而是它开始真正替人完成工作。",
    "我的看法是，工具越强，判断力越稀缺。",
    "我的看法是，别只盯着模型跑分，去看它替谁省了多少时间。",
]
OUTRO_TEMPLATES = [
    "下周继续，关注 AI 的下一次进化。",
    "下期见，我们盯着 AI 的下一次进化。",
]

# markdown / 符号清洗规则
RE_MD_LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")   # [文本](URL) → 文本
RE_BOLD = re.compile(r"\*\*([^*]+)\*\*")              # **加粗** → 加粗
RE_URL = re.compile(r"https?://\S+")
RE_ARROW = re.compile(r"→")
RE_DASH = re.compile(r"——")
RE_PERCENT = re.compile(r"(\d+(?:\.\d+)?)%")
RE_DATE_PAREN = re.compile(r"（[^（）]*\d{1,2}-\d{1,2}[^（）]*）")  # （11-20~21）
RE_EMOJI = re.compile(r"[\U0001F300-\U0001FAFF☀-➿⬀-⯿]")


@dataclass
class NewsItem:
    """一条候选新闻（来自某期日报 TL;DR）"""
    title: str
    summary: str
    source_url: str | None
    report_date: date
    score: float = 0.0
    category: str = "突破"   # 突破 | 产品 | 商业 | 影响
    keywords: list[str] = field(default_factory=list)


def load_config() -> dict:
    """读取项目根目录的 config.yaml"""
    cfg_path = Path(__file__).resolve().parent.parent / "config.yaml"
    with open(cfg_path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def clean_for_speech(text: str) -> str:
    """把 markdown 文本清洗成适合朗读的中文播报稿"""
    text = RE_MD_LINK.sub(lambda m: m.group(1), text)   # 链接只留文字
    text = RE_BOLD.sub(r"\1", text)
    text = RE_URL.sub("", text)
    text = RE_DATE_PAREN.sub("", text)                  # 去日期括注（周报统一说"本周"）
    text = RE_ARROW.sub("，到", text)
    text = RE_DASH.sub("。", text)
    text = RE_PERCENT.sub(r"百分之\1", text)
    text = RE_EMOJI.sub("", text)
    text = re.sub(r"[|`#>*_~\[\]]", "", text)           # 残留 markdown 符号
    text = re.sub(r"\s*/\s*", "、", text)               # 分隔斜杠
    text = re.sub(r"[，。]{2,}", "。", text)
    return text.strip()


def parse_tldr(md_text: str, report_date: date) -> list[NewsItem]:
    """解析一期日报的 TL;DR 区块，返回候选新闻列表"""
    m = re.search(r"TL;DR.*?\n(.*?)(?:\n---|\n#)", md_text, re.S)
    if not m:
        return []
    items: list[NewsItem] = []
    for line in m.group(1).splitlines():
        line = line.strip()
        if not re.match(r"^\d+\.\s", line):
            continue
        body = re.sub(r"^\d+\.\s*", "", line)
        t = RE_BOLD.search(body)
        title = t.group(1) if t else body.split("（")[0].split("——")[0]
        # 摘要：—— 之后、来源之前
        rest = RE_BOLD.sub("", body)
        part = re.split(r"——|—", rest, maxsplit=1)
        summary = part[1] if len(part) > 1 else title
        summary = summary.split(" — [")[0].split(" —[")[0]
        # 来源链接取第一个
        link = RE_MD_LINK.search(body)
        source_url = link.group(2) if link else None
        items.append(NewsItem(
            title=clean_for_speech(title),
            summary=clean_for_speech(summary),
            source_url=source_url,
            report_date=report_date,
        ))
    return items


def score_item(item: NewsItem) -> float:
    """打分：有画面感/有突破性的新闻优先"""
    s = 0.0
    for w in HOT_WORDS:
        if w in item.title:
            s += 2.0
    for w in DOWNSIDE_WORDS:
        if w in item.title or w in item.summary[:60]:
            s -= 1.5
    if len(item.title) <= 30:
        s += 1.0          # 标题精炼的优先
    if item.source_url:
        s += 0.5          # 有一手来源的优先（fetch 素材成功率高）
    return s


def smart_cut(text: str, limit: int) -> str:
    """智能截断：优先在句号处断开；去掉末尾不完整的英文词"""
    if len(text) <= limit:
        return text
    cut = text[:limit]
    # 回退到最后一个句号（保持完整句子）
    for sep in ["。", "；", "，"]:
        idx = cut.rfind(sep)
        if idx > limit // 2:
            cut = cut[:idx]
            break
    # 去掉末尾不完整的英文 token（如 "Gam" → 丢弃）
    cut = re.sub(r"[A-Za-z0-9.+-]+$", "", cut.rstrip("，。；、 "))
    return cut.rstrip("，。；、 ")


def extract_keywords(title: str) -> list[str]:
    """从标题提取素材检索关键词：英文专名优先"""
    words = re.findall(r"[A-Za-z][A-Za-z0-9.+-]{1,}", title)
    seen, out = set(), []
    for w in words:
        if w.lower() not in seen:
            seen.add(w.lower())
            out.append(w)
    return out[:4]


def find_reports(vault_daily: Path, window_start: date, window_end: date) -> list[Path]:
    """找出窗口期内的所有日报文件（按日期倒序）"""
    files = []
    for f in vault_daily.glob("AI-News-*.md"):
        try:
            d = datetime.strptime(f.stem.replace("AI-News-", ""), "%Y-%m-%d").date()
        except ValueError:
            continue
        if window_start <= d <= window_end:
            files.append((d, f))
    files.sort(key=lambda x: x[0], reverse=True)
    return [f for _, f in files]


def classify_item(item: NewsItem) -> str:
    """按关键词给新闻打内容分类标签"""
    text = item.title + item.summary[:60]
    best, best_hits = "突破", 0   # 默认归为突破
    for cat, words in CATEGORY_RULES.items():
        hits = sum(1 for w in words if w in text)
        if hits > best_hits:
            best, best_hits = cat, hits
    return best


def curate(window_end: date, max_news: int, vol: int = 1) -> dict:
    """主入口：窗口内日报 → 周报脚本 dict（钩子/概览/3条新闻/观点/收尾）"""
    window_start = window_end - timedelta(days=6)
    cfg = load_config()
    vault = Path(cfg["paths"]["vault_daily"])
    reports = find_reports(vault, window_start, window_end)
    if not reports:
        raise FileNotFoundError(f"窗口 {window_start}~{window_end} 内未找到 AI-News-*.md")

    pool: list[NewsItem] = []
    for rp in reports:
        d = datetime.strptime(rp.stem.replace("AI-News-", ""), "%Y-%m-%d").date()
        pool.extend(parse_tldr(rp.read_text(encoding="utf-8"), d))

    # 简单去重：标题前 16 字相同的视为同一事件，保留最新一期的版本
    seen, deduped = set(), []
    for it in sorted(pool, key=lambda x: x.report_date, reverse=True):
        key = it.title[:16]
        if key in seen:
            continue
        seen.add(key)
        it.score = score_item(it)
        it.category = classify_item(it)
        deduped.append(it)

    # 分类配额选择：突破 1 + 产品 1 + 商业/影响 1（不足时从高分池补齐）
    by_cat: dict[str, list[NewsItem]] = {}
    for it in sorted(deduped, key=lambda x: x.score, reverse=True):
        by_cat.setdefault(it.category, []).append(it)

    picked: list[NewsItem] = []
    for cat in ["突破", "产品"]:
        if by_cat.get(cat):
            picked.append(by_cat[cat].pop(0))
    for cat in ["商业", "影响"]:
        if len(picked) < max_news and by_cat.get(cat):
            picked.append(by_cat[cat].pop(0))
            break
    for it in sorted(deduped, key=lambda x: x.score, reverse=True):
        if len(picked) >= max_news:
            break
        if it not in picked:
            picked.append(it)

    # 播报顺序：按日期（旧→新）排，形成"本周时间线"
    picked.sort(key=lambda x: x.report_date)

    def narration_of(it: NewsItem) -> str:
        """旁白 = 标题 + 摘要首句，智能截断到完整句"""
        first_clause = re.split(r"[。；;]", it.summary)[0]
        text = f"{it.title}。{first_clause}。"
        return smart_cut(text, 110)

    top = picked[-1] if picked else deduped[0]
    hook = HOOK_TEMPLATES[(vol - 1) % len(HOOK_TEMPLATES)].format(n=len(picked))
    overview = (
        f"AI 周报，第 {vol} 期。{window_start.month} 月 {window_start.day} 日到 "
        f"{window_end.month} 月 {window_end.day} 日。"
    )
    opinion = OPINION_TEMPLATES[(vol - 1) % len(OPINION_TEMPLATES)]
    outro = OUTRO_TEMPLATES[(vol - 1) % len(OUTRO_TEMPLATES)]

    return {
        "week": f"{window_start.isoformat()}_{window_end.isoformat()}",
        "vol": vol,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "sources": [rp.name for rp in reports],
        "hook": {"id": "hook", "narration": clean_for_speech(hook)},
        "overview": {"id": "overview", "narration": clean_for_speech(overview)},
        "items": [
            {
                "id": f"n{i+1:02d}",
                "title": it.title,
                "category": it.category,
                "narration": smart_cut(narration_of(it), 58),
                "source_url": it.source_url,
                "keywords": extract_keywords(it.title),
                "report_date": it.report_date.isoformat(),
            }
            for i, it in enumerate(picked)
        ],
        "opinion": {"id": "opinion", "narration": clean_for_speech(opinion)},
        "outro": {"id": "outro", "narration": clean_for_speech(outro)},
        "timing": None,   # tts 阶段回写
    }


def run(out_dir: Path, window_end: date, force: bool = False) -> Path:
    """生成 script.json（已存在则尊重人工编辑，跳过）"""
    script_path = out_dir / "script.json"
    if script_path.exists() and not force:
        print(f"[curate] {script_path} 已存在，尊重人工编辑，跳过（--force 重新生成）")
        return script_path
    cfg = load_config()
    # 期数：已有产物目录数 + 1（force 重跑时沿用旧 vol 保持期号稳定）
    if script_path.exists():
        vol = json.loads(script_path.read_text(encoding="utf-8")).get("vol", 1)
    else:
        vol = len([d for d in out_dir.parent.glob("*") if d.is_dir()]) + 1
    script = curate(window_end, int(cfg["video"]["max_news"]), vol=vol)
    out_dir.mkdir(parents=True, exist_ok=True)
    script_path.write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[curate] 第 {vol} 期，选题 {len(script['items'])} 条 → {script_path}")
    print(f"        钩子: {script['hook']['narration']}")
    for it in script["items"]:
        print(f"        - [{it['category']}/{it['report_date']}] {it['title'][:36]}")
    print(f"        观点: {script['opinion']['narration'][:30]}")
    return script_path
