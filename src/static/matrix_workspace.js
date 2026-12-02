const el = (id) => document.getElementById(id);
const endpoint = "/api/matrices";
const preferenceKey = "matrixzero.workspace.v1";
const collator = new Intl.Collator("ru", { numeric: true });
let items = [];
let selected = null;
let editing = null;
let selection = 0;

function showStatus(message, error = false) {
  const box = el("status");
  box.textContent = message;
  box.classList.toggle("error", error);
  box.hidden = !message;
}

async function api(url, options) {
  const response = await fetch(url, options);
  if (response.status === 204) return null;
  const isJson = response.headers.get("content-type")?.includes("application/json");
  const data = isJson ? await response.json() : null;
  if (!response.ok) {
    throw new Error(data?.error ?? (response.status === 413
      ? "Файл слишком большой." : "Ошибка HTTP " + response.status));
  }
  return data;
}

function readPreferences() {
  try {
    return JSON.parse(localStorage.getItem(preferenceKey) || "{}") || {};
  } catch {
    return {};
  }
}

function savePreferences() {
  try {
    localStorage.setItem(preferenceKey, JSON.stringify({
      search: el("search").value, size: el("size").value, sort: el("sort").value,
    }));
  } catch {
    // Фильтры продолжают работать, если браузер заблокировал хранилище.
  }
}

function renderList() {
  const title = el("search").value.trim().toLocaleLowerCase("ru");
  const size = el("size").value;
  const sort = el("sort").value;
  const rows = items.filter((item) =>
    item.title.toLocaleLowerCase("ru").includes(title)
      && (!size || String(item.size) === size));
  rows.sort((a, b) => {
    if (sort === "title") return collator.compare(a.title, b.title) || a.id - b.id;
    if (sort === "size") return a.size - b.size || a.id - b.id;
    return b.id - a.id;
  });
  const list = el("matrix-list");
  list.replaceChildren();
  for (const item of rows) {
    const row = list.insertRow();
    row.classList.toggle("selected", item.id === selected?.id);
    row.insertCell().textContent = item.id;
    const link = document.createElement("button");
    link.type = "button";
    link.className = "record";
    link.textContent = item.title;
    link.addEventListener("click", () => safe(() => openMatrix(item.id)));
    row.insertCell().append(link);
    row.insertCell().textContent = item.size + " × " + item.size;
  }
  el("empty").hidden = rows.length > 0;
  return rows;
}

async function loadList(size = el("size").value) {
  ({ items } = await api(endpoint));
  const select = el("size");
  const sizes = [...new Set(items.map((item) => item.size))].sort((a, b) => a - b);
  select.replaceChildren(new Option("Любой", ""));
  for (const number of sizes) {
    select.append(new Option(number + " × " + number, number));
  }
  select.value = sizes.includes(Number(size)) ? size : "";
  return renderList();
}

async function loadGallery(id) {
  const { items: images } = await api(endpoint + "/" + id + "/images");
  if (selected?.id !== id) return;
  const gallery = el("gallery");
  gallery.replaceChildren();
  el("no-images").hidden = images.length > 0;
  for (const image of images) {
    const preview = new Image();
    preview.src = image.url;
    preview.alt = image.kind;
    const link = document.createElement("a");
    link.href = image.url;
    link.target = "_blank";
    link.rel = "noopener";
    link.append(preview);
    const caption = document.createElement("figcaption");
    caption.textContent = image.kind;
    const figure = document.createElement("figure");
    figure.append(link, caption);
    gallery.append(figure);
  }
}

async function openMatrix(id) {
  const current = ++selection;
  const matrix = await api(endpoint + "/" + id);
  if (current !== selection) return;
  selected = matrix;
  el("detail-title").textContent = matrix.title;
  for (const [key, count] of Object.entries(matrix.counts)) {
    el(key).textContent = count;
  }
  const grid = el("value-grid");
  grid.replaceChildren();
  const body = grid.createTBody();
  for (const values of matrix.values) {
    const row = body.insertRow();
    for (const value of values) {
      const cell = row.insertCell();
      cell.textContent = value;
      cell.classList.toggle("zero", value === 0);
    }
  }
  el("gallery").replaceChildren();
  el("image-form").reset();
  el("detail").hidden = false;
  renderList();
  await loadGallery(id);
}

function safe(action) {
  return Promise.resolve().then(action).catch((error) => showStatus(error.message, true));
}

function resetForm() {
  editing = null;
  el("matrix-form").reset();
  el("cancel").hidden = true;
  el("editor-title").textContent = "Новая матрица";
}

function readValues() {
  return el("values").value.trim().split(/\r?\n/).map((row) =>
    row.trim().split(/\s+/).map((token) => {
      if (!/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(token)
          || !Number.isFinite(Number(token))) {
        throw new Error("Проверь, что в строках указаны числа через пробел.");
      }
      return Number(token);
    }));
}

el("matrix-form").addEventListener("submit", (event) => {
  event.preventDefault();
  safe(async () => {
    const button = el("save");
    button.disabled = true;
    try {
      const matrix = await api(editing ? endpoint + "/" + editing : endpoint, {
        method: editing ? "PUT" : "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: el("title").value, values: readValues() }),
      });
      resetForm();
      await loadList();
      await openMatrix(matrix.id);
      showStatus("Матрица сохранена.");
    } finally {
      button.disabled = false;
    }
  });
});

el("edit").addEventListener("click", () => {
  editing = selected.id;
  el("editor-title").textContent = "Редактирование матрицы";
  el("title").value = selected.title;
  el("values").value = selected.values.map((row) => row.join(" ")).join("\n");
  el("cancel").hidden = false;
  el("title").focus();
});
el("cancel").addEventListener("click", resetForm);

el("remove").addEventListener("click", () => {
  const matrix = selected;
  if (!window.confirm("Удалить матрицу «" + matrix.title + "»?")) return;
  safe(async () => {
    await api(endpoint + "/" + matrix.id, { method: "DELETE" });
    if (editing === matrix.id) resetForm();
    if (selected?.id === matrix.id) {
      selection++;
      selected = null;
      el("detail").hidden = true;
    }
    await loadList();
    showStatus("Матрица удалена.");
  });
});

el("preview").addEventListener("click", () => safe(async () => {
  const id = selected.id;
  await api(endpoint + "/" + id + "/preview", { method: "POST" });
  await loadGallery(id);
  showStatus("Схема нулей сохранена.");
}));

el("image-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const form = event.target;
  const id = selected.id;
  safe(async () => {
    await api(endpoint + "/" + id + "/images", {
      method: "POST", body: new FormData(form),
    });
    if (selected?.id === id) form.reset();
    await loadGallery(id);
    showStatus("Изображение загружено.");
  });
});

for (const [id, event] of [["search", "input"], ["size", "change"], ["sort", "change"]]) {
  el(id).addEventListener(event, () => {
    renderList();
    savePreferences();
  });
}

safe(async () => {
  const preferences = readPreferences();
  el("search").value = typeof preferences.search === "string" ? preferences.search : "";
  if (["recent", "title", "size"].includes(preferences.sort)) {
    el("sort").value = preferences.sort;
  }
  const rows = await loadList(preferences.size || "");
  if (rows.length) await openMatrix(rows[0].id);
});
