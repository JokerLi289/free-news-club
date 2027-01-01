# Free News Club

免费的中文资讯聚合站。每小时从 13 个 RSS 源抓取候选，综合发布时间与关键词评分，跨源去重后生成静态页面。

- 🌐 站点：https://jokerli289.github.io/free-news-club/
- 🔐 [管理员入口](https://free-news-club-admin.my-name-is-li-xiao.workers.dev/)：站点所有者通过 GitHub 授权登录，查看最新一期、信源健康与更新记录，并可手动触发更新。
- 🗂 分组：快讯 / 财经深度 / AI 与数据 / 学术
- 📰 首页资讯速览：本期精选、相对上个有效存档的新增链接、信源健康、栏目分布及七日新增趋势（缺少可比存档显示 —）。独立于下方阅读筛选，不等于实时全网资讯热度。
- 🔍 输入标题或摘要关键词，并按栏目和信源筛选本期内容。不启用 JavaScript 时仍可浏览完整页面。
- 🔗 部分报道附「核对原文」，标明可核对的具体事实。新增链接筛选与上一个有效日期存档比较，默认仍展示全量；不把同一链接的修订或缓存条目算作新增。
- ⭐ 每期最多 5 条重点，优先展示近期抓取内容；arXiv 摘要可展开。
- 🏛 除原有媒体、作者与论文源外，收录[国家统计局最新发布](https://www.stats.gov.cn/sj/zxfb/)、
  [美联储货币政策公告](https://www.federalreserve.gov/newsevents/pressreleases.htm)及
  [Google DeepMind 官方博客](https://blog.google/innovation-and-ai/models-and-research/google-deepmind/)。
- ⏱ GitHub Actions 每小时更新。同日没有内容或信源状态变化时不重复提交；单个信源失败时标明是否沿用上期，全部失败时保留线上上一期。
- 📊 七日看板：`dashboard.html` 汇总最近七个日历日的每日最近一期、每日新增入选链接（与上个有效存档比较，排除缓存）、栏目分布和连续出现的标题主题；链接跨日去重，不代表全网热度。
- 📚 历史存档：`archive.html` 索引；每日最近一期快照在 `archive/`，结构化数据在 `data/<日期>.json`。

生成器在 `scripts/fetch.py`，阅读筛选器在 `assets/reader.js`，版式与原创配图在 `assets/editorial*`。摘要来自各源 RSS，标题指向原文。公共新闻站沿用仓库的 GitHub Pages，无需登录；管理员服务单独运行，配置见 `admin-worker/README.md`。

## 本地验证

```sh
python3 -m pip install feedparser
python3 -m unittest discover -s tests
python3 scripts/fetch.py
python3 -m http.server 8000
```

打开 `http://localhost:8000/` 查看。采集会重写当前工作树的生成页面和 JSON；如果只做预览，请在单独的工作树中运行。
若要用已有条目离线渲染，将其数组保存为 JSON 后设置 `FNC_OFFLINE_ITEMS`，再运行生成器。
