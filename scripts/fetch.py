# -*- coding: utf-8 -*-
"""
Free News Club 生成器（GitHub Actions 每小时运行）
- 每源抓最新 30 条作候选 → 关键词重要性打分 → 每源配额精选 → 跨源同事件去重
- 产出：index.html（最新一期）、archive/<日期>.html（当日快照）、archive.html（存档索引）
        data/<日期>.json（当日存档）、data/latest.json
- 若同日文章和信源状态没有变化，则不重复提交
离线测试：FNC_OFFLINE_ITEMS=<items.json 路径> FNC_RAW_TOTAL=<n> python3 scripts/fetch.py
"""
import html as h
import json
import os
import re
import sys
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from time import time
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit
from urllib.request import Request, urlopen
from datetime import datetime
from zoneinfo import ZoneInfo

if __package__:
    from .provenance import REFERENCES
    from .dashboard import build as build_dashboard
else:
    from provenance import REFERENCES
    from dashboard import build as build_dashboard

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TZ = ZoneInfo("Asia/Shanghai")
FORMAT_VERSION = 3
MAX_FEED_BYTES = 8 * 1024 * 1024

FEEDS = [
    ("快讯", "华尔街见闻", "https://dedicated.wallstreetcn.com/rss.xml"),
    ("快讯", "国家统计局", "https://www.stats.gov.cn/sj/zxfb/rss.xml"),
    ("快讯", "美联储货币政策", "https://www.federalreserve.gov/feeds/press_monetary.xml"),
    ("财经深度", "Stratechery", "https://stratechery.com/feed/"),
    ("财经深度", "Not Boring", "https://www.notboring.co/feed"),
    ("财经深度", "A Wealth of Common Sense", "https://awealthofcommonsense.com/feed/"),
    ("AI与数据", "Lil'Log", "https://lilianweng.github.io/index.xml"),
    ("AI与数据", "Latent Space", "https://www.latent.space/feed"),
    ("AI与数据", "Data Engineering Weekly", "https://www.dataengineeringweekly.com/feed"),
    ("AI与数据", "Hugging Face", "https://huggingface.co/blog/feed.xml"),
    ("AI与数据", "Google DeepMind", "https://blog.google/innovation-and-ai/models-and-research/google-deepmind/rss/"),
    ("学术", "arXiv cs.LG", "https://rss.arxiv.org/rss/cs.LG"),
    ("学术", "arXiv cs.DB", "https://rss.arxiv.org/rss/cs.DB"),
]
QUOTA = {"华尔街见闻": 6, "Stratechery": 3, "Not Boring": 3, "A Wealth of Common Sense": 3,
         "Lil'Log": 2, "Latent Space": 3, "Data Engineering Weekly": 3,
         "国家统计局": 3, "美联储货币政策": 2, "Google DeepMind": 3, "Hugging Face": 2,
         "arXiv cs.LG": 5, "arXiv cs.DB": 5}
THEMES = {
    "快讯":    dict(icon="⚡", c1="#d32f2f", c2="#f4511e", tag="7×24 全球市场与政策动态", anchor="news", img="editorial-news.svg", no="01"),
    "财经深度": dict(icon="📈", c1="#16324f", c2="#b8860b", tag="长文 · Newsletter · 深度分析", anchor="finance", img="editorial-finance.svg", no="02"),
    "AI与数据": dict(icon="🤖", c1="#4527a0", c2="#00838f", tag="AI 研究 · 数据工程 · 工程实践", anchor="ai", img="editorial-ai.svg", no="03"),
    "学术":    dict(icon="🎓", c1="#004d40", c2="#689f38", tag="论文 · 预印本 · 期刊", anchor="academic", img="editorial-academic.svg", no="04"),
}
SOURCE_DESC = {
    "华尔街见闻": "全球财经快讯 · 市场与政策动态",
    "国家统计局": "中国宏观经济数据 · 官方发布",
    "美联储货币政策": "货币政策、利率与公开市场操作 · 官方发布",
    "Google DeepMind": "模型、科研与工程进展 · 官方博客",
    "Hugging Face": "模型、数据集与开源工程 · 平台博客（含客座文章）",
    "Stratechery": "Ben Thompson · 科技商业战略分析",
    "Not Boring": "Packy McCormick · 科技公司与趋势长文",
    "A Wealth of Common Sense": "Ben Carlson · 个人理财与市场常识",
    "Lil'Log": "Lilian Weng · AI 研究学习笔记",
    "Latent Space": "AI 工程师社区 · 产品动态与访谈",
    "Data Engineering Weekly": "数据工程周刊 · 工具、架构与实践",
    "arXiv cs.LG": "机器学习论文预印本",
    "arXiv cs.DB": "数据库方向论文预印本",
}
GROUP_ORDER = ["快讯", "财经深度", "AI与数据", "学术"]
GROUP_PRIOR = {"快讯": 8, "财经深度": 6, "AI与数据": 4, "学术": 0}
KW_FIN = ["央行", "美联储", "鲍威尔", "非农", "CPI", "PPI", "GDP", "降息", "加息", "通胀", "利率",
          "关税", "制裁", "出口管制", "财报", "营收", "利润", "暴涨", "暴跌", "大涨", "大跌",
          "IPO", "并购", "收购", "破产", "违约", "国债", "油价", "金价", "汇率", "Fed", "tariff",
          "earnings", "inflation", "rate cut", "rate hike", "merger", "acquisition", "antitrust", "垄断"]
KW_AI = ["LLM", "GPT", "agent", "reasoning", "benchmark", "transformer", "diffusion", "robot",
         "chip", "GPU", "neural", "inference", "multimodal", "open source", "open-source",
         "大模型", "智能体", "开源", "芯片", "机器人", "推理", "AI", "model", "learning"]
KW_PAPER = ["large language", "llm", "agent", "reasoning", "benchmark", "foundation", "multimodal",
            "diffusion", "transformer", "retrieval", "alignment", "robot", "database", "query",
            "index", "vector", "graph", "storage", "transaction", "efficient", "scaling"]

CSS = """
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{font-family:-apple-system,BlinkMacSystemFont,'PingFang SC','Hiragino Sans GB','Microsoft YaHei',sans-serif;margin:0;color:#1c2430;background:#f4f1ea;line-height:1.65}
.masthead{background:#0d1b2e;color:#fff;padding:26px 16px 22px;text-align:center}
.masthead .hero-img{width:min(1060px,100%);border-radius:12px;display:block;margin:0 auto 18px;box-shadow:0 8px 28px rgba(0,0,0,.35)}
.masthead h1{font-family:Georgia,'Times New Roman','Songti SC',serif;font-size:42px;letter-spacing:3px;margin:0}
.masthead h1 .accent{color:#e8b64c}
.masthead .rule{width:120px;height:3px;background:#c0392b;margin:12px auto 10px}
.masthead .sub{color:#aebfd6;font-size:13px;margin:0 0 14px}
.chips{display:flex;gap:8px;justify-content:center;flex-wrap:wrap}
.chip{background:rgba(255,255,255,.10);border:1px solid rgba(255,255,255,.25);color:#dbe7f5;border-radius:999px;padding:3px 12px;font-size:12px}
.chip.update{background:#c62828;border-color:#ef5350;color:#fff;font-weight:700;font-size:13px;padding:4px 16px}
.chip a{color:#dbe7f5;text-decoration:none}
.nav{position:sticky;top:0;z-index:20;background:rgba(255,255,255,.96);backdrop-filter:blur(6px);border-bottom:2px solid #0d1b2e;padding:10px 12px;display:flex;gap:8px;justify-content:center;flex-wrap:wrap}
.nav button{font-family:inherit;font-size:13px;font-weight:700;border:none;cursor:pointer;border-radius:999px;padding:7px 16px;color:#fff;box-shadow:0 2px 6px rgba(20,30,50,.15)}
.nav button:hover{filter:brightness(1.13)}
.nav button:active{transform:scale(.97)}
.wrap{max-width:1060px;margin:0 auto;padding:6px 16px 40px}
section{margin-top:32px;scroll-margin-top:76px}
.hl{background:#0d1b2e;border-radius:14px;padding:18px 20px 8px;box-shadow:0 6px 18px rgba(13,27,46,.25)}
.hl h2{color:#fff;font-family:Georgia,'Songti SC',serif;margin:0 0 4px;font-size:20px;letter-spacing:1px}
.hl .hsub{color:#9db4d0;font-size:12px;margin-bottom:10px}
.hl .hitem{display:block;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.14);border-left:4px solid #e8b64c;border-radius:8px;padding:10px 14px;margin:0 0 10px;text-decoration:none}
.hl .hitem:hover{background:rgba(255,255,255,.12)}
.hl .hitem .ht{color:#fff;font-size:15px;font-weight:700}
.hl .hsum{color:#c3d3e8;font-size:13px;margin-top:4px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.hl .hmeta{margin-top:6px;display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.hl .gtag{font-size:11px;color:#0d1b2e;background:#e8b64c;border-radius:6px;padding:1px 8px;font-weight:700}
.hl .stag{font-size:11px;color:#dbe7f5;border:1px solid rgba(255,255,255,.35);border-radius:6px;padding:1px 8px}
.hl .time{color:#8fa5c0;font-size:12px}
.shead{border-radius:14px;color:#fff;padding:14px 18px;display:flex;align-items:center;gap:14px;box-shadow:0 4px 14px rgba(20,30,50,.14)}
.shead .no{font-family:Georgia,serif;font-size:30px;font-weight:700;opacity:.55;line-height:1}
.shead img.thumb{width:62px;height:62px;object-fit:cover;border-radius:10px;border:2px solid rgba(255,255,255,.55);flex:none}
.shead h2{margin:0;font-size:21px;letter-spacing:1px}
.shead .tag{font-size:12px;opacity:.88;margin-top:2px}
.shead .cnt{margin-left:auto;font-size:12px;background:rgba(255,255,255,.18);border:1px solid rgba(255,255,255,.35);padding:3px 10px;border-radius:999px;white-space:nowrap}
.submod{margin-top:20px}
.subhead{display:flex;align-items:baseline;gap:10px;border-bottom:2px solid var(--ac);padding:0 2px 6px;flex-wrap:wrap}
.subhead .sname{font-size:17px;font-weight:800;color:#17263a;font-family:Georgia,'Songti SC',serif}
.subhead .sdesc{font-size:12px;color:#7c8798}
.subhead .scnt{margin-left:auto;font-size:12px;color:#fff;background:var(--ac);border-radius:999px;padding:1px 10px;font-weight:700}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:12px;margin-top:12px}
.card{background:#fff;border-radius:10px;padding:13px 15px 11px;border-left:5px solid var(--ac);box-shadow:0 1px 4px rgba(20,30,50,.07);transition:transform .12s,box-shadow .12s}
.card:hover{transform:translateY(-2px);box-shadow:0 6px 16px rgba(20,30,50,.13)}
.card a{color:#17263a;text-decoration:none;font-size:15px;font-weight:600;display:block}
.card a:hover{color:var(--ac)}
.sum{color:#5b6675;font-size:13px;margin:7px 0 0;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
details.abs{margin-top:7px}
details.abs summary{cursor:pointer;color:var(--ac);font-size:12px;font-weight:700}
details.abs p{color:#5b6675;font-size:13px;margin:6px 0 0}
.meta{margin-top:8px}
.time{font-size:12px;color:#8a94a3}
.feed-health{background:#fff;border:1px solid #cdd5dd;border-radius:10px;color:#304764;font-size:14px;margin:14px 0;padding:10px 14px}
.feed-health>summary{cursor:pointer;font-weight:650}
.feed-health>p{margin:8px 0 0}
.feed-health>ul{margin:6px 0;padding-left:24px;columns:2}
.feed-health>ul>li{break-inside:avoid}
@media(max-width:600px){.feed-health>ul{columns:1}}
footer{color:#8a94a3;font-size:12px;text-align:center;padding:26px 16px 34px}
@media (max-width:560px){.masthead h1{font-size:30px}.grid{grid-template-columns:1fr}.shead img.thumb{width:48px;height:48px}}
"""
JS = "function goNav(id){var e=document.getElementById(id);if(e){e.scrollIntoView({behavior:'smooth',block:'start'});}}"


def clean_text(raw, limit=None):
    t = re.sub(r"<[^>]+>", " ", raw or "")
    t = h.unescape(t)
    t = re.sub(r"\s+", " ", t).strip()
    return t[:limit] if limit else t


def kw_for(group, source):
    if source.startswith("arXiv"):
        return KW_PAPER
    if group == "AI与数据":
        return KW_AI
    return KW_FIN + KW_AI


def keyword_hit(text, kw):
    if kw.isascii():
        return bool(re.search(r"(?<![a-z0-9])" + re.escape(kw) + r"(?![a-z0-9])", text))
    return kw in text


def score(item, group, source, idx):
    text = (item["title"] + " " + (item.get("summary") or "")).lower()
    hits = sum(keyword_hit(text, kw.lower()) for kw in kw_for(group, source))
    s = hits * 10 + max(0, 10 - idx)
    if source.startswith("arXiv"):
        c = (item.get("comment") or "").lower()
        if any(v in c for v in ("accepted", "neurips", "icml", "iclr", "acl", "emnlp", "cvpr")):
            s += 15
    return s


def tokens(title):
    t = title.lower()
    words = set(re.findall(r"[a-z0-9]{3,}", t))
    zh = re.findall(r"[一-鿿]", t)
    grams = {"".join(zh[i:i + 2]) for i in range(len(zh) - 1)}
    return words | grams


def valid_link(url):
    try:
        p = urlsplit(url)
        return p.scheme.lower() in ("http", "https") and bool(p.hostname) and not p.username
    except ValueError:
        return False


def link_key(url):
    p = urlsplit(url)
    query = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
             if not k.lower().startswith("utm_") and k.lower() not in ("fbclid", "gclid")]
    return urlunsplit(("", p.netloc.lower(), p.path or "/", urlencode(sorted(query)), ""))


def fetch_feed(config):
    import feedparser
    group, source, url = config
    items = []
    try:
        request = Request(url, headers={"User-Agent": "Free-News-Club/2.0",
                                       "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*"})
        with urlopen(request, timeout=10) as response:
            raw = response.read(MAX_FEED_BYTES + 1)
            final_url = response.geturl()
            content_type = response.headers.get("Content-Type", "")
        if len(raw) > MAX_FEED_BYTES:
            raise ValueError("feed exceeds size limit")
        feed = feedparser.parse(raw, response_headers={"content-location": final_url, "content-type": content_type})
        for entry in feed.entries[:30]:
            title = clean_text(entry.get("title", ""))
            link = urljoin(final_url, entry.get("link") or "") if entry.get("link") else ""
            if not title or not valid_link(link):
                continue
            summary = clean_text(entry.get("summary", ""))
            published = entry.get("published_parsed") or entry.get("updated_parsed")
            published_at = publication_time(entry, source, published)
            items.append({
                "group": group, "source": source, "title": title, "link": link,
                "time": fmt_time(entry, published_at), "published_at": published_at,
                "summary": summary if source.startswith("arXiv") else summary[:200],
                "comment": entry.get("arxiv_comment", "") or "",
            })
        if not items:
            raise ValueError("no valid entries")
        print(f"{source}: {len(items)} candidates")
    except Exception as ex:
        print(f"[warn] {source} fetch failed: {ex}", file=sys.stderr)
        return group, source, []
    return group, source, items


def fetch_candidates(previous_items=()):
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(fetch_feed, FEEDS))
    candidates, status = {}, {}
    raw_total = 0
    for group, source, items in results:
        raw_total += len(items)
        if items:
            status[source] = "ok"
        else:
            items = [dict(it, cached=True) for it in previous_items
                     if it.get("source") == source and valid_link(it.get("link", ""))]
            status[source] = "cached" if items else "error"
        candidates[source] = (group, items)
    return candidates, raw_total, status


def publication_time(entry, source, parsed):
    if source == "国家统计局":
        raw = entry.get("published") or entry.get("updated") or ""
        if re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", raw):
            try:
                return datetime.fromisoformat(raw).replace(tzinfo=TZ).isoformat()
            except ValueError:
                return None
    if not parsed:
        return None
    try:
        return datetime(*parsed[:6], tzinfo=ZoneInfo("UTC")).isoformat()
    except ValueError:
        return None


def fmt_time(entry, published_at=None):
    if published_at:
        return datetime.fromisoformat(published_at).astimezone(TZ).strftime("%Y-%m-%d %H:%M")
    return clean_text(entry.get("published", ""))[:32]


def age_days(item, now):
    try:
        return max(0, (now - datetime.fromisoformat(item["published_at"]).timestamp()) / 86400)
    except (KeyError, TypeError, ValueError):
        return None


def select(cand, now=None):
    now = time() if now is None else now
    ranked = []
    for source, (group, items) in cand.items():
        for idx, item in enumerate(items):
            days = age_days(item, now)
            freshness = (14 if days <= 1 else 6 if days <= 7 else
                         -12 if days <= 30 else -30) if days is not None else -7
            value = score(item, group, source, idx) + freshness
            ranked.append(dict(item, score=value))
    kept, titles, links, counts = [], [], set(), {}
    ranked.sort(key=lambda it: (bool(it.get("cached")), -it["score"]))
    for it in ranked:
        src = it["source"]
        if counts.get(src, 0) >= QUOTA.get(src, 3) or not valid_link(it["link"]):
            continue
        key = link_key(it["link"])
        tk = tokens(it["title"])
        if key in links or any(len(tk & p) / (len(tk | p) or 1) >= 0.45 for p in titles):
            continue
        links.add(key)
        titles.append(tk)
        kept.append(it)
        counts[src] = counts.get(src, 0) + 1
    return kept


def highlights_of(items, now=None):
    now = time() if now is None else now
    def recent(it):
        age = age_days(it, now)
        return age is not None and age <= 7

    ranked = sorted(
        items, key=lambda it: (bool(it.get("cached")), not recent(it),
                               -(it.get("score", 0) + GROUP_PRIOR.get(it["group"], 0))))
    best_news = next((it for it in ranked if it["group"] == "快讯" and not it.get("cached")
                      and recent(it)), None)
    highlights, per = ([best_news] if best_news else []), {}
    if best_news:
        per["快讯"] = 1
    for it in ranked:
        if len(highlights) >= 5:
            break
        if it in highlights or per.get(it["group"], 0) >= 2:
            continue
        highlights.append(it)
        per[it["group"]] = per.get(it["group"], 0) + 1
    return highlights


def prior_selection(root, day):
    data = os.path.join(root, "data")
    try:
        dates = sorted((f[:-5] for f in os.listdir(data)
                        if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.json", f) and f[:-5] < day), reverse=True)
    except OSError:
        return None, set()
    for date in dates:
        try:
            with open(os.path.join(data, date + ".json"), encoding="utf-8") as file:
                rows = json.load(file)["items"]
            keys = {link_key(row["link"]) for row in rows if valid_link(row["link"])}
            if keys:
                return date, keys
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            continue
    return None, set()


def card(it, new_link=False):
    marker = ' data-new-link="true"' if new_link else ""
    s = f'<div class="card"{marker}><a href="{h.escape(it["link"])}" target="_blank" rel="noopener">{h.escape(it["title"])}</a>'
    summ = (it.get("summary") or "").strip()
    if summ:
        if it["source"].startswith("arXiv"):
            s += f'<details class="abs"><summary>展开摘要</summary><p>{h.escape(summ)}</p></details>'
        else:
            s += f'<p class="sum">{h.escape(summ)}</p>'
    try:
        parsed = urlsplit(it["link"])
        ref = REFERENCES.get(parsed.path.rstrip("/")) if parsed.hostname == "wallstreetcn.com" else None
    except ValueError:
        ref = None
    if ref:
        label, url, note = ref
        s += (f'<details class="primary-reference"><summary>核对原文</summary>'
              f'<p><a href="{h.escape(url)}" target="_blank" rel="noopener">{h.escape(label)}</a> · '
              f'{h.escape(note)}</p></details>')
    cached = " · 沿用上期" if it.get("cached") else ""
    return s + f'<div class="meta"><span class="time">{h.escape(it["time"])}{cached}</span></div></div>'


def build_html(items, raw_total, gen_time, asset_prefix="assets/", archive_href="archive.html", source_status=None, comparison=None):
    source_status = source_status or {}
    labels = {"ok": "已抓取", "cached": "暂不可用 · 沿用上期", "error": "暂不可用"}
    health = ""
    if source_status:
        ok = sum(state == "ok" for state in source_status.values())
        rows = "".join(f"<li>{h.escape(src)}：{labels[state]}</li>" for src, state in source_status.items())
        health = (f'<details class="feed-health"><summary>信源：{ok}/{len(source_status)} 正常</summary>'
                  f'<p>以下状态对应本期抓取，不代表信源此刻在线。</p><ul>{rows}</ul></details>')
    groups = OrderedDict()
    for g in GROUP_ORDER:
        bs = OrderedDict()
        for it in items:
            if it["group"] == g:
                bs.setdefault(it["source"], []).append(it)
        if bs:
            groups[g] = bs
    total = len(items)
    prior_day, prior_keys = comparison or (None, set())
    new_keys = {link_key(it["link"]) for it in items if prior_day and not it.get("cached")
                and link_key(it["link"]) not in prior_keys}
    delta = (f'<p class="edition-delta" data-prior-day="{h.escape(prior_day)}">'
             f'较 {h.escape(prior_day)} 存档新增链接：<strong>{len(new_keys)} 条</strong>。'
             '按入选链接比较，不等同于新发布；原链接内容也可能更新，不计沿用缓存的条目。</p>'
             if prior_day else "")
    o = ["<!DOCTYPE html>\n<html lang=\"zh-CN\">\n<head>\n<meta charset=\"utf-8\">",
         "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">",
         f'<title>Free News Club · {gen_time}</title><style>{CSS}</style><script>{JS}</script>'
         f'<link rel="stylesheet" href="{asset_prefix}reader.css"><link rel="stylesheet" href="{asset_prefix}editorial.css"><script defer src="{asset_prefix}reader.js"></script></head><body>',
         '<header class="masthead">',
         f'<img class="hero-img" src="{asset_prefix}editorial-hero.svg" alt="" width="470" height="255">',
         '<div class="masthead-copy"><p class="masthead-kicker">THE DAILY BRIEF</p><h1>Free News <span class="accent">Club</span></h1><div class="rule"></div>',
         '<p class="sub">全球市场 · AI 与数据 · 研究精选</p>',
         '<div class="chips">'
         f'<span class="chip update">● 已更新 {total} 条</span>'
         f'<span class="chip">从 {raw_total} 条候选中精选</span>'
         f'<span class="chip">更新时间（北京时间）：{gen_time}</span>'
         f'<span class="chip"><a href="{archive_href.replace("archive.html", "dashboard.html")}">近 7 天看板 ↗</a></span>'
         f'<span class="chip"><a href="{archive_href}">历史存档 ↗</a></span></div></div></header>']
    btns = '<button onclick="goNav(\'top\')" style="background:#0d1b2e;border:1px solid #e8b64c;color:#e8b64c">⭐ 本期重点</button>'
    btns += "".join(
        f'<button onclick="goNav(\'{THEMES[n]["anchor"]}\')" style="background:linear-gradient(120deg,{THEMES[n]["c1"]},{THEMES[n]["c2"]})">{THEMES[n]["icon"]} {n}</button>'
        for n in groups)
    o.append(f'<div class="nav">{btns}</div><div class="wrap">{health}{delta}')
    o.append('<section id="top" style="margin-top:22px"><div class="hl"><h2>⭐ 本期重点</h2>'
             '<div class="hsub">兼顾发布时间与重要性，优先展示本期抓取的内容</div>')
    for it in highlights_of(items):
        summ = (it.get("summary") or "").strip()
        sh = f'<span class="hsum">{h.escape(summ)}</span>' if summ else ""
        cached = " · 沿用上期" if it.get("cached") else ""
        o.append(f'<a class="hitem" href="{h.escape(it["link"])}" target="_blank" rel="noopener">'
                 f'<span class="ht">{h.escape(it["title"])}</span>{sh}'
                 f'<span class="hmeta"><span class="gtag">{it["group"]}</span>'
                 f'<span class="stag">{h.escape(it["source"])}</span>'
                 f'<span class="time">{h.escape(it["time"])}{cached}</span></span></a>')
    o.append("</div></section>")
    for name, by_source in groups.items():
        t = THEMES[name]
        gcount = sum(len(v) for v in by_source.values())
        o.append(f'<section id="{t["anchor"]}" style="--ac:{t["c1"]}">')
        o.append(f'<div class="shead" style="background:linear-gradient(120deg,{t["c1"]},{t["c2"]})">'
                 f'<div class="no">{t["no"]}</div><img class="thumb" src="{asset_prefix}{t["img"]}" alt="">'
                 f'<div><h2>{t["icon"]} {name}</h2><div class="tag">{t["tag"]}</div></div>'
                 f'<div class="cnt">精选 {gcount} 条 · {len(by_source)} 个子模块</div></div>')
        for source, its in by_source.items():
            o.append('<div class="submod"><div class="subhead">'
                     f'<span class="sname">{h.escape(source)}</span>'
                     f'<span class="sdesc">{h.escape(SOURCE_DESC.get(source, ""))}</span>'
                     f'<span class="scnt">精选 {len(its)} 条</span></div>')
            o.append('<div class="grid">' + "".join(card(it, not it.get("cached") and link_key(it["link"]) in new_keys) for it in its) + "</div></div>")
        o.append("</section>")
    o.append(f'</div><footer>Free News Club · 按时效与重要性精选并跨源去重，摘要来自各源 RSS，'
             f'标题链接指向原文 · <a href="{archive_href}">历史存档</a></footer>')
    o.append("</body></html>")
    return "".join(o)


def build_archive_index(dates):
    rows = "".join(
        f'<li><a href="archive/{d}.html">{d}</a> · <a href="data/{d}.json">数据 JSON</a></li>'
        for d in sorted(dates, reverse=True))
    return ("<!DOCTYPE html>\n<html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            "<title>Free News Club · 历史存档</title>"
            '<link rel="stylesheet" href="assets/archive.css"></head><body class="archive-index">'
            '<main class="archive-shell"><p class="archive-kicker">FREE NEWS CLUB / ARCHIVE</p>'
            '<h1>历史存档</h1><p>每天保留最近一期资讯。<a href="index.html">返回首页 ↗</a> · <a href="dashboard.html">近 7 天看板 ↗</a></p>'
            f'<ul>{rows}</ul></main></body></html>')


def main():
    now = datetime.now(TZ)
    gen_time = now.strftime("%Y-%m-%d %H:%M")
    day = now.strftime("%Y-%m-%d")
    offline = os.environ.get("FNC_OFFLINE_ITEMS")
    latest_path = os.path.join(ROOT, "data", "latest.json")
    try:
        with open(latest_path, encoding="utf-8") as f:
            previous = json.load(f)
    except (OSError, ValueError):
        previous = {}
    if offline:
        with open(offline, encoding="utf-8") as f:
            items = json.load(f)
        raw_total = int(os.environ.get("FNC_RAW_TOTAL", len(items)))
        source_status = {}
    else:
        cand, raw_total, source_status = fetch_candidates(previous.get("items", []))
        if not raw_total:
            print("all feeds failed; keeping the published edition", file=sys.stderr)
            return 1
        items = select(cand, now.timestamp())
    if not items:
        print("no items selected; abort without changes", file=sys.stderr)
        return 1
    payload = {"format_version": FORMAT_VERSION, "generated_at": gen_time, "raw_total": raw_total,
               "source_status": source_status, "items": items}
    if (not offline and previous.get("format_version") == FORMAT_VERSION
            and previous.get("generated_at", "")[:10] == day
            and items == previous.get("items") and source_status == previous.get("source_status")):
        build_dashboard(ROOT)
        print("no change in edition and source status; skip write")
        return 0
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "archive"), exist_ok=True)
    with open(os.path.join(ROOT, "data", f"{day}.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
    with open(latest_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
    comparison = prior_selection(ROOT, day)
    page = build_html(items, raw_total, gen_time, source_status=source_status, comparison=comparison)
    with open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)
    with open(os.path.join(ROOT, "archive", f"{day}.html"), "w", encoding="utf-8") as f:
        f.write(build_html(items, raw_total, gen_time, asset_prefix="../assets/",
                           archive_href="../archive.html", source_status=source_status, comparison=comparison))
    dates = [fn[:-5] for fn in os.listdir(os.path.join(ROOT, "data"))
             if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.json", fn)]
    with open(os.path.join(ROOT, "archive.html"), "w", encoding="utf-8") as f:
        f.write(build_archive_index(dates))
    build_dashboard(ROOT)
    print(f"done: {len(items)} items from {raw_total} candidates, day={day}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
