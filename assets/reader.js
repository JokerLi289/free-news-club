(() => {
  "use strict";

  const wrap = document.querySelector(".wrap");
  const top = wrap?.querySelector(":scope > #top");
  if (!top || wrap.querySelector(".reader-controls")) return;

  const nodes = (root, selector) => [...root.querySelectorAll(selector)];
  const value = (root, selector) => root.querySelector(selector)?.textContent.trim() ?? "";
  const normalize = (text) => text.normalize("NFKC").toLocaleLowerCase().replace(/\s+/g, " ").trim();
  const sectionGroups = { news: "快讯", finance: "财经深度", ai: "AI与数据", academic: "学术" };
  const sections = nodes(wrap, ":scope > section:not(#top)").map((el) => ({
    el,
    label: sectionGroups[el.id] || value(el, "h2"),
    count: el.querySelector(".cnt"),
    modules: nodes(el, ".submod").map((mod) => ({
      el: mod,
      source: value(mod, ".sname"),
      count: mod.querySelector(".scnt"),
      cards: nodes(mod, ".card").map((card) => ({
        el: card,
        text: [value(card, "a"), value(card, ".sum"), value(card, ".abs p")].join(" "),
      })),
    })),
  }));
  if (!sections.length) return;

  for (const section of sections) {
    for (const mod of section.modules) {
      for (const card of mod.cards) {
        card.search = normalize([card.text, section.label, mod.source].join(" "));
      }
    }
  }

  const highlights = nodes(top, ".hitem").map((el) => {
    const label = value(el, ".gtag");
    const source = value(el, ".stag");
    return {
      el,
      group: sections.find((section) => section.label === label)?.el.id,
      source,
      search: normalize([value(el, ".ht"), value(el, ".hsum"), label, source].join(" ")),
    };
  });
  const canonicalCards = new Map();
  for (const { modules } of sections) {
    for (const { cards } of modules) {
      for (const card of cards) {
        const href = card.el.querySelector("a")?.getAttribute("href");
        if (href) canonicalCards.set(href, card);
      }
    }
  }

  const delta = wrap.querySelector(".edition-delta[data-prior-day]");
  const form = document.createElement("form");
  form.className = "reader-controls";
  form.setAttribute("role", "search");
  form.setAttribute("aria-label", "筛选本期资讯");
  // These fixed strings are not sourced from RSS or reader input.
  form.innerHTML = `
    <div class="reader-label"><span class="reader-kicker" aria-hidden="true">NEWS DESK</span><strong>浏览本期</strong></div>
    <div class="reader-fields">
      <label class="reader-query">关键词
        <input name="query" type="search" placeholder="搜索标题、摘要或来源" autocomplete="off">
      </label>
      <label>栏目 <select name="group"><option value="">全部栏目</option></select></label>
      <label>来源 <select name="source"><option value="">全部来源</option></select></label>
      <button type="reset">清除筛选</button>
    </div>
    <p class="reader-status" role="status" aria-atomic="true"></p>
  `;
  if (delta) {
    const filter = document.createElement("label");
    filter.className = "reader-delta-toggle";
    filter.innerHTML = '<input name="newLinks" type="checkbox"> 较上个存档新增链接';
    form.querySelector(".reader-fields").append(filter);
    const checkbox = filter.querySelector("input");
    delta.id = "edition-delta";
    checkbox.setAttribute("aria-describedby", delta.id);
  }
  wrap.insertBefore(form, top);

  const newLinks = form.elements.namedItem("newLinks");
  const query = form.elements.namedItem("query");
  const group = form.elements.namedItem("group");
  const source = form.elements.namedItem("source");
  const status = form.querySelector(".reader-status");
  const total = sections.reduce((sum, section) => sum + section.modules.reduce((n, mod) => n + mod.cards.length, 0), 0);
  const nav = nodes(document, ".nav button[onclick]").map((el) => ({
    el, id: el.getAttribute("onclick")?.match(/goNav\(['"]([^'"]+)['"]\)/)?.[1],
  }));
  group.append(...sections.map((section) => new Option(section.label, section.el.id)));

  function refreshSources() {
    const chosen = source.value;
    const options = new Set(sections.filter((section) => !group.value || group.value === section.el.id)
      .flatMap((section) => section.modules.map((mod) => mod.source)).filter(Boolean));
    source.replaceChildren(new Option("全部来源", ""), ...[...options].map((name) => new Option(name, name)));
    if (options.has(chosen)) source.value = chosen;
  }

  function update() {
    const terms = normalize(query.value).split(" ").filter(Boolean);
    const selectedGroup = group.value;
    const selectedSource = source.value;
    const matches = (item) => terms.every((term) => item.search.includes(term));
    const onlyNew = Boolean(newLinks?.checked);
    const active = Boolean(terms.length || selectedGroup || selectedSource || onlyNew);
    let visible = 0;

    for (const section of sections) {
      let sectionCount = 0;
      let sourcesCount = 0;
      for (const mod of section.modules) {
        let count = 0;
        for (const card of mod.cards) {
          const show = (!selectedGroup || selectedGroup === section.el.id)
            && (!selectedSource || selectedSource === mod.source) && matches(card)
            && (!onlyNew || card.el.dataset.newLink === "true");
          card.el.hidden = !show;
          if (show) count += 1;
        }
        mod.el.hidden = count === 0;
        if (mod.count) mod.count.textContent = (active ? "匹配 " : "精选 ") + count + " 条";
        if (count > 0) sourcesCount += 1;
        sectionCount += count;
      }
      section.el.hidden = sectionCount === 0;
      if (section.count) section.count.textContent = (active ? "匹配 " : "精选 ") + sectionCount + " 条 · " + sourcesCount + " 个来源";
      visible += sectionCount;
    }

    let highlighted = 0;
    for (const item of highlights) {
      const card = canonicalCards.get(item.el.getAttribute("href"));
      const show = card ? !card.el.hidden : (!onlyNew && (!selectedGroup || selectedGroup === item.group)
        && (!selectedSource || selectedSource === item.source) && matches(item));
      item.el.hidden = !show;
      if (show) highlighted += 1;
    }
    top.hidden = highlighted === 0;
    for (const { el, id } of nav) {
      const target = id && document.getElementById(id);
      if (target) el.hidden = target.hidden;
    }
    const description = visible === 0 ? "没有匹配资讯。试试更短的关键词，或清除筛选。"
      : active ? `找到 ${visible} / ${total} 条资讯（重点不重复计数）` : `本期共 ${total} 条资讯`;
    if (status.textContent !== description) status.textContent = description;
    status.classList.toggle("reader-empty", visible === 0);
  }

  query.addEventListener("input", (event) => { if (!event.isComposing) update(); });
  query.addEventListener("compositionend", update);
  group.addEventListener("change", () => { refreshSources(); update(); });
  source.addEventListener("change", update);
  newLinks?.addEventListener("change", update);
  form.addEventListener("reset", (event) => {
    event.preventDefault();
    query.value = "";
    group.value = "";
    source.value = "";
    if (newLinks) newLinks.checked = false;
    refreshSources();
    update();
    query.focus();
  });
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    update();
  });
  refreshSources();
  update();
})();
