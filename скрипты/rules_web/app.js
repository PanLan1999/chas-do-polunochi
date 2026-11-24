"use strict";
const $ = (id) => document.getElementById(id);
const form = $("search");
const field = $("question");
let request;
let sequence = 0;
let loaded = false;
const number = (n) => n.toLocaleString("ru-RU");

function el(tag, content, cls) {
  const node = document.createElement(tag);
  if (content !== undefined) node.textContent = content;
  if (cls) node.className = cls;
  return node;
}
function status(text, isError = false) {
  $("status").textContent = text;
  $("status").toggleAttribute("data-error", isError);
}
function current() {
  const p = new URLSearchParams(location.search);
  return {terms: p.get("tab") === "terms", q: p.get("q") || "",
          book: p.get("book") || "", mode: p.get("mode") || "hybrid"};
}
function linkFor({terms = false, q = "", book = "", mode = "hybrid"}) {
  const p = new URLSearchParams();
  if (terms) p.set("tab", "terms");
  if (q) p.set("q", q);
  if (!terms && book) p.set("book", book);
  if (!terms && mode === "lex") p.set("mode", mode);
  return "/" + (p.size ? "?" + p : "");
}
function navigate(state) {
  const path = linkFor(state);
  if (path !== location.pathname + location.search) history.pushState({}, "", path);
  render();
}
async function getJSON(path, signal) {
  const res = await fetch(path, {signal});
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Не удалось получить ответ.");
  return data;
}
function sourceLabel(row) {
  if (row.page <= 0) return row.title + " · PDF " + row.pdf_page;
  const range = row.page_end > row.page ? "–" + row.page_end : "";
  return row.title + " · стр. " + row.page + range;
}
function resultCard(row) {
  const article = el("article");
  const heading = row.heading === "таблица" ? "Таблица" : row.heading || "Фрагмент страницы";
  article.append(el("p", sourceLabel(row), "meta"), el("h3", heading));
  const compact = row.text.replace(/\s+/g, " ").trim();
  const preview = compact.length > 330 ? compact.slice(0, 330).replace(/\s+\S*$/, "") + "…" : compact;
  const excerpt = el("p", preview, "excerpt");
  const full = el("p", row.text, "full");
  excerpt.lang = full.lang = "en";
  full.hidden = true;
  const actions = el("div", undefined, "actions");
  if (row.url) {
    const source = el("a", "Открыть PDF ↗");
    source.href = row.url;
    source.target = "_blank";
    source.rel = "noopener";
    source.setAttribute("aria-label", "Открыть " + sourceLabel(row) + " в PDF");
    actions.append(source);
  }
  if (compact.length > 330 || row.text.includes("\n")) {
    const show = el("button", "Весь фрагмент", "link-btn");
    show.setAttribute("aria-expanded", "false");
    show.onclick = () => {
      full.hidden = !full.hidden;
      excerpt.hidden = !full.hidden;
      show.textContent = full.hidden ? "Весь фрагмент" : "Свернуть";
      show.setAttribute("aria-expanded", String(!full.hidden));
    };
    actions.append(show);
  }
  article.append(excerpt, full, actions);
  return article;
}
function searchResults(data) {
  const out = $("output");
  status(data.results.length ? "" : "Совпадений нет. Уточните запрос или выберите все книги.");
  out.append(el("h2", "Найденные страницы · " + data.results.length));
  const details = [data.mode];
  if (data.translation) details.push("Перевод запроса: " + data.translation);
  details.push(...data.notes);
  out.append(el("p", details.join(" · "), "details-note"));
  const list = el("div", undefined, "results");
  for (const row of data.results) list.append(resultCard(row));
  out.append(list);
}
function termRow(item) {
  const row = el("div", undefined, "term");
  const title = el("div");
  title.append(el("strong", item.ru), el("small", item.category));
  row.append(title, el("span", item.en, "english"));
  const refs = el("div", undefined, "refs");
  for (const ref of item.links) {
    const a = el("a", ref);
    a.href = linkFor({q: ref});
    refs.append(a);
  }
  if (!item.links.length) refs.textContent = item.ref;
  row.append(refs);
  return row;
}
async function render(offset = 0) {
  if (!loaded) return;
  if (request) request.abort();
  const version = ++sequence;
  request = new AbortController();
  const state = current();
  const out = $("output");
  if (!offset) {
    out.replaceChildren();
    out.removeAttribute("aria-busy");
  }
  $("terms-tab").toggleAttribute("aria-current", state.terms);
  $("rules-tab").toggleAttribute("aria-current", !state.terms);
  (state.terms ? $("terms-tab") : $("rules-tab")).setAttribute("aria-current", "page");
  $("prompt").textContent = state.terms ? "Как называется термин?" : "Что происходит в игре?";
  field.placeholder = state.terms ? "Русское или английское название" : "Опишите ситуацию или введите ссылку, например B431";
  field.value = state.q;
  $("book").value = state.book;
  $("mode").value = state.mode;
  $("filters").hidden = state.terms;
  $("examples").hidden = state.terms || !!state.q;
  status("");
  if (!state.terms && !state.q) return;
  const params = new URLSearchParams({q: state.q});
  if (state.terms) {
    params.set("offset", offset);
    status("Открываю словарь…");
  } else {
    params.set("book", state.book);
    params.set("mode", state.mode);
    status(state.mode === "lex" ? "Ищу совпадения…" : "Ищу в книгах… При первом смысловом запросе загружаются локальные модели.");
  }
  out.setAttribute("aria-busy", "true");
  try {
    const data = await getJSON("/api/" + (state.terms ? "glossary" : "search") + "?" + params, request.signal);
    if (version !== sequence) return;
    if (!state.terms) return searchResults(data);
    status(data.total ? "" : "Таких терминов в словаре Ментора нет.");
    if (!offset) {
      out.append(el("h2", "Термины · " + number(data.total)));
      out.append(el("div", undefined, "results"));
    }
    out.querySelector(".more")?.remove();
    for (const item of data.entries) out.querySelector(".results").append(termRow(item));
    const next = offset + data.entries.length;
    if (next < data.total) {
      const more = el("button", "Показать ещё", "more");
      more.onclick = () => render(next);
      out.append(more);
    }
  } catch (err) {
    if (version === sequence && err.name !== "AbortError") status(err.message, true);
  } finally {
    if (version === sequence) out.removeAttribute("aria-busy");
  }
}
function submit() {
  const q = field.value.trim();
  if (!current().terms && !q) {
    field.focus();
    status("Введите вопрос, термин или книжную ссылку.", true);
    return;
  }
  navigate({terms: current().terms, q, book: $("book").value, mode: $("mode").value});
}
form.onsubmit = (e) => { e.preventDefault(); submit(); };
for (const id of ["book", "mode"]) $(id).onchange = () => { if (field.value.trim()) submit(); };
document.addEventListener("click", (e) => {
  const a = e.target.closest("a");
  if (a && a.origin === location.origin && a.pathname === "/" && !e.ctrlKey && !e.metaKey && !e.shiftKey && !e.altKey) {
    e.preventDefault();
    history.pushState({}, "", a.href);
    render();
  }
  const sample = e.target.closest("[data-query]");
  if (sample) navigate({q: sample.dataset.query, mode: $("mode").value, book: $("book").value});
});
window.addEventListener("popstate", () => render());
async function start() {
  try {
    const cat = await getJSON("/api/catalog");
    $("coverage").textContent = number(cat.books.length) + " книг · " + number(cat.pages) + " страниц";
    for (const b of cat.books) $("book").add(new Option(b.title, b.id));
    loaded = true;
    await render();
  } catch (err) {
    status("Справочник недоступен. " + err.message, true);
  }
}
start();
