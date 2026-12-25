"""Build a static seven-day coverage view from the public daily snapshot files."""
import html
import json
import re
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

if __package__:
    from .selection import prior_selection_from_folder, new_selection_keys
else:
    from selection import prior_selection_from_folder, new_selection_keys

GROUPS = ("快讯", "财经深度", "AI与数据", "学术")
TOPICS = (
    ("利率与央行", r"美联储|央行|降息|加息|利率|\bfed\b|\bfomc\b|\brate (?:cut|hike)s?\b"),
    ("通胀与经济数据", r"通胀|物价|非农|\b(?:cpi|ppi|gdp|inflation|payrolls?)\b"),
    ("芯片与算力", r"芯片|算力|半导体|\b(?:gpus?|semiconductors?|nvidia|tpu)\b"),
    ("模型发布与评测", r"大模型|模型发布|基准测试|\b(?:llms?|benchmarks?|gemini|qwen|deepseek)\b"),
    ("智能体", r"智能体|\b(?:agents?|agentic)\b"),
    ("数据库与检索", r"数据库|向量检索|\b(?:databases?|retrieval|vector search)\b"),
    ("多模态与生成", r"多模态|扩散模型|文生图|\b(?:multimodal|diffusion|text.to.image)\b"),
    ("开源模型与工具", r"开源|\b(?:open[- ]source|open[- ]weights?)\b"),
)


def key(link):
    if not isinstance(link, str):
        return ""
    try:
        u = urlsplit(link)
        if u.scheme not in ("http", "https") or not u.hostname or u.username:
            return ""
        query = [(k, v) for k, v in parse_qsl(u.query, keep_blank_values=True)
                 if not k.lower().startswith("utm_") and k.lower() not in ("fbclid", "gclid")]
        return urlunsplit(("", u.netloc.lower(), u.path.rstrip("/") or "/", urlencode(sorted(query)), ""))
    except ValueError:
        return ""


def load(path):
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(doc, dict) and isinstance(doc.get("items"), list) and doc["items"]:
            return doc
    except (OSError, ValueError):
        pass
    return None


def collect(folder):
    """Count appearances by issue date; exclude cached appearances from topic signals."""
    editions = {}
    for p in sorted(folder.glob("????-??-??.json")):
        try:
            d = date.fromisoformat(p.stem)
        except ValueError:
            continue
        doc = load(p)
        if doc and str(doc.get("generated_at", ""))[:10] == p.stem:
            editions[d] = doc
    if not editions:
        return [], {}, {}, []
    end = max(editions)
    dates = [end - timedelta(days=i) for i in range(6, -1, -1)]
    days, unique = {}, {}
    tracks = {name: {"days": set(), "links": {}, "sources": set()} for name, _ in TOPICS}
    for d in dates:
        if d not in editions:
            continue
        day = days[d] = {"articles": {}, "groups": Counter(), "status": editions[d].get("source_status") or {}}
        comparison = prior_selection_from_folder(folder, d.isoformat())
        day["baseline"] = comparison[0]
        day["new_count"] = len(new_selection_keys(editions[d]["items"], comparison)) if comparison[0] else None
        day["stamp"] = editions[d]["generated_at"]
        for it in editions[d]["items"]:
            if not isinstance(it, dict):
                continue
            link = key(it.get("link"))
            if not link:
                continue
            prior = day["articles"].get(link)
            if prior is None or (prior.get("cached") and not it.get("cached")):
                day["articles"][link] = it
        for link, it in day["articles"].items():
            day["groups"][it.get("group")] += 1
            unique[link] = it
            if it.get("cached"):
                continue
            for name, pattern in TOPICS:
                if re.search(pattern, str(it.get("title", "")), flags=re.I):
                    t = tracks[name]
                    t["days"].add(d)
                    t["links"][link] = it
                    if it.get("source"):
                        t["sources"].add(it["source"])
    topics = sorted(((n, t) for n, t in tracks.items() if len(t["days"]) >= 2),
                    key=lambda p: (-len(p[1]["days"]), -len(p[1]["links"]), p[0]))
    return dates, days, unique, topics


def render(folder, archive_folder):
    dates, days, unique, topics = collect(folder)
    esc = lambda x: html.escape(str(x), quote=True)
    out = ['<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">',
           '<meta name="viewport" content="width=device-width,initial-scale=1">',
           '<title>近 7 天看板 · Free News Club</title><link rel="stylesheet" href="assets/dashboard.css">',
           '</head><body><main><header><nav aria-label="站点导航"><a href="index.html">← 今日精选</a>',
           '<a href="archive.html">历史存档</a></nav><p class="brand">FREE NEWS CLUB / WEEK IN VIEW</p>',
           '<h1>近 7 天看板</h1><p class="lead">把每天的精选放在一起，看什么话题反复出现，哪些信源在跟进。</p></header>']
    if not dates:
        out.append('<p>尚无可用存档。请先查看<a href="index.html">今日精选</a>。</p>')
    else:
        groups = Counter(it.get("group") for it in unique.values())
        sources = {it["source"] for it in unique.values() if it.get("source")}
        span = f"{dates[0]:%Y.%m.%d} 至 {dates[-1]:%Y.%m.%d} · 北京时间"
        out += [f'<section aria-label="七日摘要"><p class="eyebrow">{span}</p><dl class="kpis">',
                f'<div><dt>去重精选</dt><dd>{len(unique)}<small> 篇</small></dd></div>',
                f'<div><dt>有存档</dt><dd>{len(days)}<small> / 7 天</small></dd></div>',
                f'<div><dt>入选信源</dt><dd>{len(sources)}<small> 个</small></dd></div></dl>',
                '<ul class="totals" aria-label="各栏目独立文章数">']
        for g in GROUPS:
            out.append(f'<li>{g} <b>{groups[g]}</b></li>')
        out.append('</ul></section>')
        out += ['<section aria-labelledby="delta-title"><h2 id="delta-title">每日新增链接</h2>',
                '<p class="muted">比较各日最近一期与上一个有效日期存档。新增指当时新入选的链接，不等于当天发布；原链接修订与缓存条目不计入新增。最新日期也仅统计截至该快照，并非全天累计。</p>',
                '<ol class="delta-daily">']
        max_new = max((day["new_count"] or 0 for day in days.values()), default=1) or 1
        for d in dates:
            info = days.get(d)
            stamp = f'<time datetime="{d}">{d:%m/%d}</time>'
            if info is None:
                out.append(f'<li class="delta-row">{stamp}<span class="muted">无存档</span><span class="delta-value">—</span></li>')
                continue
            href = f'archive/{d}.html' if (archive_folder / f'{d}.html').exists() else f'data/{d}.json'
            count = info["new_count"]
            snapshot = esc(str(info["stamp"])[11:16])
            baseline = info["baseline"]
            total = len(info["articles"])
            caption = f'{snapshot} · 精选 {total} 篇'
            if baseline is None:
                value = '<span class="delta-value">—</span>'
                context = '无可比存档'
                bar = ''
            else:
                value = f'<span class="delta-value">新增 <b>{count}</b> 条</span>'
                context = f'较 {esc(baseline)}'
                bar = f'<div class="delta-track" aria-hidden="true"><span style="width:{100 * count / max_new:.3f}%"></span></div>'
            out.append(f'<li class="delta-row"><a href="{href}">{stamp}</a><div class="delta-info"><span>{caption} · {context}</span>{bar}</div>{value}</li>')
        out.append('</ol><p class="muted delta-note">各日独立比较，不能将新增数相加当作七日独立文章总数。</p></section>')
        out.append('<section><h2>连续出现的话题</h2><p class="muted">按标题关键词归类，仅列出至少两天出现的主题。展开可看原文示例和信源。</p>')
        if not topics:
            out.append('<p>本窗口还没有跨两天出现的主题。</p>')
        out.append('<div class="topics">')
        for label, t in topics:
            out += [f'<details class="topic"><summary><strong>{label}</strong>',
                    f'<span class="topic-stat">{len(t["days"])} 天 · {len(t["links"])} 篇 · {len(t["sources"])} 个信源</span>',
                    f'<span class="dots" aria-label="出现日期：{", ".join(d.isoformat() for d in sorted(t["days"]))}">']
            for d in dates:
                out.append(f'<i title="{d}" aria-hidden="true" class="{"hit" if d in t["days"] else ""}"></i>')
            out.append('</span></summary><div class="examples"><p>信源：' + esc('、'.join(sorted(t["sources"]))) + '</p><ul>')
            for it in list(t["links"].values())[-4:][::-1]:
                out.append(f'<li><a href="{esc(it["link"])}">{esc(it.get("title", "原文"))}</a> <small>{esc(it.get("source", ""))}</small></li>')
            out.append('</ul></div></details>')
        out.append('</div></section><section><h2>每日精选</h2><p class="muted">条形按栏目显示各日最近一期的入选数量。每天分别计数，重复上榜的文章可出现在不同日期。</p><ol class="daily">')
        maximum = max((len(day["articles"]) for day in days.values()), default=1) or 1
        for d in dates:
            info = days.get(d)
            if not info:
                out.append(f'<li><time datetime="{d}">{d:%m/%d}</time><span class="muted">无存档</span></li>')
                continue
            total = len(info["articles"])
            stamp = f'<time datetime="{d}">{d:%m/%d}</time>'
            path = f'{d}.html'
            href = f'archive/{path}' if (archive_folder / path).exists() else f'data/{d}.json'
            segments = ''.join(f'<span class="g{i}" style="width:{100 * info["groups"][g] / maximum:.3f}%"></span>'
                               for i, g in enumerate(GROUPS))
            breakdown = '，'.join(f'{g} {info["groups"][g]} 篇' for g in GROUPS)
            states = info["status"]
            health = f' · 信源正常 {sum(v == "ok" for v in states.values())}/{len(states)}' if isinstance(states, dict) and states else ''
            out.append(f'<li><a href="{href}">{stamp}</a><div class="track" role="img" aria-label="{breakdown}">{segments}</div><span class="daily-count">{total} 篇{health}</span></li>')
        out.append('</ol><ul class="legend">' + ''.join(f'<li><span class="g{i}"></span>{g}</li>' for i, g in enumerate(GROUPS)) + '</ul></section>')
    out.append('<footer><strong>统计口径</strong><p>仅反映本站入选内容，不代表全网热度。同一链接跨日去重，移除常见追踪参数；不同链接可能报道同一事件。同一文章可命中多个话题，缓存文章不计入话题天数。日期按入选快照计，不是文章发布日期。</p></footer></main></body></html>')
    return "".join(out)


def build(root):
    root = Path(root)
    output = root / "dashboard.html"
    rendered = render(root / "data", root / "archive")
    if not output.exists() or output.read_text(encoding="utf-8") != rendered:
        output.write_text(rendered, encoding="utf-8")
