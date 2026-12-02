(() => {
  "use strict";

  const catalog = window.archiveCatalog;
  const find = (id) => document.getElementById(id);
  const finder = find("finder");
  const query = find("query");
  const sort = find("sort");
  const series = find("series");
  const grid = find("posts");
  const title = find("library-title");
  const count = find("result-count");
  const pager = find("pagination");
  const previous = find("previous-page");
  const next = find("next-page");
  const clear = find("clear-query");
  const empty = find("empty");
  const pageLabel = find("page-label");
  const formatter = new Intl.NumberFormat("ar-EG");
  const digits = "٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹";
  const pageSize = 12;
  const scriptBase = document.currentScript.src;
  const prepared = catalog.map((post) => ({ post, title: normalize(post.title) }));
  let bodyIndex;
  let indexRequest;
  let generation = 0;
  let filters = readLocation();

  function normalize(text) {
    return text.normalize("NFKD").toLowerCase()
      .replace(/[\p{M}\u0640\u200c-\u200f\u202a-\u202e\u2066-\u2069]/gu, "")
      .replace(/[أإآٱ]/g, "ا").replace(/ى/g, "ي").replace(/ة/g, "ه")
      .replace(/[٠-٩۰-۹]/g, (character) => String(digits.indexOf(character) % 10))
      .replace(/[^\p{L}\p{N}]+/gu, " ").trim();
  }

  function readLocation() {
    const params = new URLSearchParams(location.search);
    const group = params.get("series") || "";
    const sortOrder = params.get("sort");
    return {
      query: params.get("q") || "",
      series: catalog.some((post) => post.series === group) ? group : "",
      sort: ["new", "old"].includes(sortOrder) ? sortOrder : "default",
      page: Math.max(1, Number.parseInt(params.get("page"), 10) || 1),
    };
  }

  function persist() {
    const url = new URL(location.href);
    const params = new URLSearchParams();
    if (filters.query) params.set("q", filters.query);
    if (filters.series) params.set("series", filters.series);
    if (filters.sort !== "default") params.set("sort", filters.sort);
    if (filters.page > 1) params.set("page", filters.page);
    url.search = params.toString();
    try {
      history.replaceState(null, "", url);
    } catch (error) {
      if (error.name !== "SecurityError") throw error;
    }
  }

  function updateControls() {
    if (query.value !== filters.query && document.activeElement !== query) query.value = filters.query;
    sort.value = filters.sort;
    clear.hidden = query.value.length === 0;
    for (const chip of series.querySelectorAll("[data-series]")) {
      chip.setAttribute("aria-pressed", String(chip.dataset.series === filters.series));
    }
  }

  function loadText() {
    if (indexRequest) return indexRequest;
    indexRequest = new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = new URL("search-index.js", scriptBase);
      script.onload = () => {
        bodyIndex = new Map(catalog.map(({ id }) => [id, normalize(window.archiveText[id] || "")]));
        resolve();
      };
      script.onerror = () => {
        script.remove();
        indexRequest = undefined;
        reject(new Error("The local search index could not be loaded."));
      };
      document.head.append(script);
    });
    return indexRequest;
  }

  function matchPost(entry, term, words) {
    if (filters.series && filters.series !== entry.post.series) return null;
    if (!term) return { ...entry, score: 0 };
    const body = bodyIndex?.get(entry.post.id) || "";
    const titleWords = words.filter((word) => entry.title.includes(word)).length;
    if (titleWords !== words.length && !words.every((word) => entry.title.includes(word) || body.includes(word))) {
      return null;
    }
    const score = (entry.title === term ? 180 : 0) + (entry.title.includes(term) ? 100 : 0) +
      titleWords * 15 + (body.includes(term) ? 8 : 0);
    return { ...entry, score, bodyMatch: titleWords < words.length };
  }

  function snippet(id, term, words) {
    const segments = (window.archiveText?.[id] || "").split("\n");
    let best = "";
    let bestScore = 0;
    for (const segment of segments) {
      const normalized = normalize(segment);
      const score = words.filter((word) => normalized.includes(word)).length + (normalized.includes(term) ? 10 : 0);
      if (score > bestScore) {
        best = segment;
        bestScore = score;
      }
      if (score === words.length + 10) break;
    }
    if (!best) return "";
    const tokens = [...best.matchAll(/\S+/g)];
    const matchAt = tokens.findIndex((token) => words.some((word) => normalize(token[0]).includes(word)));
    const first = tokens[Math.max(0, matchAt - 8)]?.index ?? 0;
    const slice = best.slice(first, first + 205);
    const lastSpace = slice.lastIndexOf(" ");
    const ending = first + slice.length < best.length;
    return (first ? "…" : "") + (ending && lastSpace > 120 ? slice.slice(0, lastSpace) : slice) + (ending ? "…" : "");
  }

  function element(name, className, text) {
    const node = document.createElement(name);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  function makeCard(result, term, words, position) {
    const { post } = result;
    const card = element("article", "card");
    if (post.cover) {
      const picture = element("div", "card-picture");
      const image = element("img");
      image.src = post.cover;
      image.alt = "";
      image.loading = position < 3 ? "eager" : "lazy";
      image.decoding = "async";
      picture.append(image);
      card.append(picture);
    }
    const content = element("div", "card-content");
    const group = element("p", "card-series", post.series || "مقال");
    const heading = element("h3", "card-title");
    const link = element("a", "", post.title);
    link.href = `articles/${post.id}.html`;
    heading.append(link);
    const excerpt = element("p", "card-excerpt", (result.bodyMatch && snippet(post.id, term, words)) || post.excerpt);
    excerpt.dir = "auto";
    const metadata = element("div", "card-meta");
    if (post.date) {
      const date = element("time", "", post.dateLabel);
      date.dateTime = post.date;
      metadata.append(date);
    }
    if (post.minutes) {
      const minutes = element("span");
      const clock = element("i", "clock");
      clock.setAttribute("aria-hidden", "true");
      minutes.append(clock, `${formatter.format(post.minutes)} دقيقة قراءة`);
      metadata.append(minutes);
    }
    content.append(group, heading, excerpt, metadata);
    card.append(content);
    return card;
  }

  async function render({ scroll = false, writeUrl = false } = {}) {
    const token = ++generation;
    const term = normalize(filters.query);
    const words = [...new Set(term.split(" ").filter(Boolean))];
    updateControls();
    if (term && !bodyIndex) {
      grid.setAttribute("aria-busy", "true");
      count.textContent = "جارٍ تحميل فهرس البحث…";
      try {
        await loadText();
      } catch {
        if (token !== generation) return;
        grid.removeAttribute("aria-busy");
        count.textContent = "تعذر تحميل فهرس النصوص. تعرض النتائج تطابق العناوين.";
      }
      if (token !== generation) return;
    }
    grid.removeAttribute("aria-busy");
    const results = prepared.map((entry) => matchPost(entry, term, words)).filter(Boolean);
    if (filters.sort === "old") results.sort((a, b) => a.post.date.localeCompare(b.post.date));
    if (filters.sort === "default" && term) results.sort((a, b) => b.score - a.score);
    const pages = Math.max(1, Math.ceil(results.length / pageSize));
    filters.page = Math.min(pages, filters.page);
    if (writeUrl) persist();
    const start = (filters.page - 1) * pageSize;
    const cards = results.slice(start, start + pageSize).map((result, index) => makeCard(result, term, words, index));
    grid.replaceChildren(...cards);
    title.textContent = term ? "نتائج البحث" : filters.series || (filters.sort === "old" ? "المقالات" : "أحدث المقالات");
    if (!term || bodyIndex) count.textContent = `${formatter.format(results.length)} ${term ? "نتيجة" : "مقالاً"}`;
    empty.hidden = results.length !== 0;
    pager.hidden = pages < 2;
    previous.disabled = filters.page <= 1;
    next.disabled = filters.page >= pages;
    pageLabel.textContent = `صفحة ${formatter.format(filters.page)} من ${formatter.format(pages)}`;
    if (scroll) title.focus();
  }

  let inputTimer;
  function applyQuery() {
    filters.query = query.value.trim();
    filters.page = 1;
    render({ writeUrl: true });
  }

  query.value = filters.query;
  finder.addEventListener("submit", (event) => {
    event.preventDefault();
    clearTimeout(inputTimer);
    applyQuery();
  });
  query.addEventListener("input", () => {
    clear.hidden = query.value.length === 0;
    clearTimeout(inputTimer);
    inputTimer = setTimeout(applyQuery, 170);
  });
  clear.addEventListener("click", () => {
    clearTimeout(inputTimer);
    query.value = "";
    applyQuery();
    query.focus();
  });
  series.addEventListener("click", (event) => {
    const chip = event.target.closest("button[data-series]");
    if (!chip) return;
    filters.series = chip.dataset.series;
    filters.page = 1;
    render({ writeUrl: true });
  });
  sort.addEventListener("change", () => {
    filters.sort = sort.value;
    filters.page = 1;
    render({ writeUrl: true });
  });
  previous.addEventListener("click", () => {
    filters.page -= 1;
    render({ scroll: true, writeUrl: true });
  });
  next.addEventListener("click", () => {
    filters.page += 1;
    render({ scroll: true, writeUrl: true });
  });
  window.addEventListener("popstate", () => {
    filters = readLocation();
    query.value = filters.query;
    render();
  });
  render();
})();
