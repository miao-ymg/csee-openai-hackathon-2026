"use strict";

const byId = (id) => document.getElementById(id);
const snapshot = JSON.parse(byId("snapshot").textContent);
const tables = Object.fromEntries(Object.entries(snapshot).map(([name, table]) => [
  name,
  table.rows.map((row) => Object.fromEntries(table.columns.map((column, i) => [column, row[i]]))),
]));
const {inventory, tasks, recordings, families, ranked} = tables;
const pageSize = 25;
const integer = new Intl.NumberFormat("en");
const decimal = new Intl.NumberFormat("en", {maximumFractionDigits: 2});
const compareText = new Intl.Collator("en", {numeric: true, sensitivity: "base"}).compare;
const missing = /^(?:unknown|unavailable|not available|null|n\/?a|—|-)?$/i;

function isKnown(value) {
  return value !== undefined && value !== null && !missing.test(String(value).trim());
}

function count(value) {
  if (!isKnown(value)) return null;
  const cleaned = String(value).replaceAll(",", "").trim();
  return /^\d+$/.test(cleaned) ? Number(cleaned) : null;
}

function score(value) {
  if (!isKnown(value)) return null;
  const cleaned = String(value).trim();
  return /^\d+(?:\.\d+)?$/.test(cleaned) ? Number(cleaned) : null;
}

function truth(value) {
  return /^(true|yes|1)$/i.test(String(value).trim());
}

function label(value) {
  if (!isKnown(value)) return "Unknown";
  const text = String(value);
  return text.replaceAll("_", " ").replace(/^./, (letter) => letter.toUpperCase());
}

function split(value) {
  return isKnown(value) ? String(value).split(" | ").map((item) => item.trim()).filter(Boolean) : [];
}

function numberText(value) {
  return value === null || value === undefined ? "—" : integer.format(value);
}

function node(tag, className = "", text = "") {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== "") element.textContent = text;
  return element;
}

function button(text, className, action) {
  const element = node("button", className, text);
  element.type = "button";
  element.addEventListener("click", action);
  return element;
}

function groupBy(rows, key) {
  const groups = new Map();
  rows.forEach((row) => {
    const name = key(row);
    if (!groups.has(name)) groups.set(name, []);
    groups.get(name).push(row);
  });
  return groups;
}

function sumEvidence(rows, get) {
  let total = 0;
  let known = 0;
  for (const row of rows) {
    const value = get(row);
    if (value !== null) {
      total += value;
      known++;
    }
  }
  return known ? total : null;
}

const entryKey = (row) => row.task_key || JSON.stringify([row.dataset, row.configuration, row.split, row.task_id]);
const familyName = (row) => row.workflow_family || row.workflow_name || "Unclassified";
const isFamily = (name) => !/^(?:unassigned|unclassified)(?:\s*·|$)/i.test(name);
const normalizedState = (value) => isKnown(value) ? value : "Unknown";
function taskApplications(row) {
  const listed = split(row.application);
  if (!listed.length) return ["Unknown"];
  return row.dataset === "PSAI" ? listed.flatMap((name) => name.split(", ")) : listed;
}

const indexedTasks = tasks.map((row) => ({
  row,
  family: familyName(row),
  apps: taskApplications(row),
  category: normalizedState(row.category),
  difficulty: normalizedState(row.difficulty),
  feasibility: normalizedState(row.implementation_feasibility),
  environment: normalizedState(row.reproducibility_status),
  human: count(row.human_demonstrations),
  humanVideos: count(row.human_videos),
  paired: count(row.human_videos_with_interaction_logs),
  synchronized: count(row.human_synchronized_videos),
  ai: count(row.ai_demonstrations),
  crossApp: truth(row.cross_application),
  groundTruth: truth(row.objective_ground_truth),
  search: [
    row.task_id, row.task_name, row.description, row.original_description, row.dataset, row.application,
    row.category, row.subcategory, row.workflow_family, row.recording_ids,
  ].filter(Boolean).join(" ").toLocaleLowerCase(),
}));
const tasksByFamily = groupBy(indexedTasks, (task) => task.family);
const recordingsByTask = groupBy(recordings, entryKey);
const familyByName = new Map(families.map((row) => [familyName(row), row]));
const inventoryByName = new Map(inventory.map((row) => [row.dataset, row]));
const rankedByName = new Map(ranked.map((row) => [familyName(row), row]));
const sortedRanks = [...ranked].sort((a, b) => (count(a.rank) ?? Infinity) - (count(b.rank) ?? Infinity));

const filters = {
  dataset: byId("dataset-filter"),
  application: byId("application-filter"),
  category: byId("category-filter"),
  difficulty: byId("difficulty-filter"),
  feasibility: byId("feasibility-filter"),
};
const checkboxes = {
  humanVideos: byId("human-video"),
  paired: byId("paired"),
  synchronized: byId("synchronized"),
  multipleHuman: byId("multiple-human"),
  crossApp: byId("cross-application"),
  groundTruth: byId("ground-truth"),
};
const query = byId("query");
const rootDialog = byId("detail-dialog");
const dialogStack = [];
const state = {mode: "tasks", page: 0, sort: "title", direction: 1, chart: "demonstrations", family: null};

function supplyOptions(select, values, format = label) {
  const options = [...new Set(values)].sort(compareText);
  select.replaceChildren(node("option", "", "All"));
  select.options[0].value = "";
  options.forEach((value) => {
    const option = node("option", "", format(value));
    option.value = value;
    select.append(option);
  });
}

function configureFilters() {
  supplyOptions(filters.dataset, indexedTasks.map((task) => task.row.dataset));
  supplyOptions(filters.application, indexedTasks.flatMap((task) => task.apps));
  supplyOptions(filters.category, indexedTasks.map((task) => task.category));
  supplyOptions(filters.difficulty, indexedTasks.map((task) => task.difficulty));
  supplyOptions(filters.feasibility, indexedTasks.map((task) => task.feasibility));
}

function renderMetrics() {
  const metrics = [
    [inventory.length, "Sources assessed"],
    [tasks.length, "Task variants cataloged"],
    [families.filter((row) => isFamily(familyName(row))).length, "Classified workflow families"],
    [sumEvidence(inventory, (row) => count(row.human_videos)), "Human videos in inventory"],
  ];
  byId("metrics").replaceChildren(...metrics.map(([value, name]) => {
    const element = node("div", "metric");
    element.append(node("strong", "", numberText(value)), node("span", "", name));
    return element;
  }));
}

const chartViews = {
  demonstrations: {
    series: [
      ["human_demonstrations", "Human", "var(--human)"],
      ["ai_demonstrations", "AI", "var(--ai)"],
      ["synthetic_demonstrations", "Synthetic", "var(--synthetic)"],
    ],
    note: "The inventory tracks human, AI, and explicitly synthetic demonstrations separately. A dash marks an unavailable count.",
  },
  media: {
    series: [
      ["human_videos", "Human videos", "var(--human)"],
      ["ai_videos", "AI videos", "var(--ai)"],
      ["timestamped_demonstrations", "Timestamped traces", "var(--synthetic)"],
      ["video_with_interaction_logs", "Video + interaction logs", "var(--blue)"],
      ["synchronized_videos", "Confirmed synchronized", "var(--orange)"],
    ],
    note: "Media measures can overlap. A video and log can both be present without confirmed synchronization.",
  },
  tasks: {
    series: [
      ["unique_tasks", "Unique tasks", "var(--blue)"],
      ["workflow_families", "Workflow families", "var(--human)"],
    ],
    note: "Task and family counts use each dataset's inventory scope. A family may span multiple datasets.",
  },
  truth: {
    series: [
      ["unique_tasks", "Unique tasks", "var(--blue)"],
      ["objective_ground_truth_tasks", "Tasks with objective ground truth", "var(--human)"],
    ],
    note: "Ground truth covers recorded target outcomes or objective checks identified in the inventory.",
  },
};

function chartTrack(value, maximum, color) {
  const track = node("div", "series-track");
  track.setAttribute("aria-hidden", "true");
  const bar = node("i", "series-bar");
  bar.style.setProperty("--bar", `${maximum && value ? 100 * value / maximum : 0}%`);
  bar.style.setProperty("--series", color);
  track.append(bar);
  return track;
}

function renderDatasetChart() {
  const root = byId("dataset-chart");
  const {series, note} = chartViews[state.chart];
  const maximum = Math.max(0, ...inventory.flatMap((row) => series.map(([key]) => count(row[key]) ?? 0)));
  const legend = node("div", "chart-legend");
  series.forEach(([, name, color]) => {
    const item = node("span");
    const swatch = node("i", "swatch");
    swatch.style.setProperty("--series", color);
    item.append(swatch, document.createTextNode(name));
    legend.append(item);
  });
  const rows = node("div", "dataset-rows");
  let partialCoverage = false;
  inventory.forEach((dataset) => {
    const row = node("div", "dataset-row");
    const name = button(dataset.dataset, "text-button dataset-label", () => openDataset(dataset));
    name.setAttribute("aria-label", `Inspect ${dataset.dataset} coverage and sources`);
    const measures = node("div");
    series.forEach(([key, title, color]) => {
      const value = count(dataset[key]);
      const unassessed = count(dataset[key + "_unknown"]);
      const partial = value !== null && unassessed > 0;
      partialCoverage ||= partial;
      const measure = node("div", "series");
      const valueElement = node("span", value === null ? "series-value unknown" : "series-value",
        value === null && isKnown(dataset[key]) ? dataset[key] : numberText(value));
      valueElement.title = `${title} · ${value === null && !isKnown(dataset[key]) ? "Unknown" : valueElement.textContent}${partial ? ` · ${numberText(unassessed)} unknown` : ""}`;
      valueElement.setAttribute("aria-label", valueElement.title);
      if (partial) valueElement.append(node("sup", "", "*"));
      measure.append(chartTrack(value, maximum, color), valueElement);
      measures.append(measure);
    });
    row.append(name, measures);
    rows.append(row);
  });
  root.replaceChildren(legend, rows, node("p", "small-note", note + (partialCoverage ? " * Partial coverage." : "")));
}

function renderCandidate(rank) {
  const name = familyName(rank);
  const summary = familyByName.get(name);
  const row = button("", "candidate", () => openFamily(name));
  const human = count(rank.human_demonstrations || summary?.human_demonstrations);
  const feasibility = normalizedState(rank.implementation_feasibility || summary?.implementation_feasibility);
  const subtitle = [
    human === null ? "Human demos unknown" : `${numberText(human)} human demos`,
    isKnown(feasibility) ? `${label(feasibility)} feasibility` : "",
  ].filter(Boolean).join(" · ");
  const title = node("span");
  title.append(node("strong", "", name), node("small", "", subtitle));
  const rating = score(rank.weighted_score || rank.overall_score);
  const scoreElement = node("span", "score", rating === null ? "—" : decimal.format(rating));
  scoreElement.title = "Weighted score out of 100";
  scoreElement.setAttribute("aria-label", `Weighted score ${scoreElement.textContent} out of 100`);
  row.append(node("span", "ordinal", rank.rank || "—"), title, scoreElement);
  return row;
}

function renderShortlist() {
  const first = sortedRanks.slice(0, 5);
  byId("shortlist").replaceChildren(...(first.length ? first.map(renderCandidate) : [
    node("p", "empty", "No ranked candidates are available in this snapshot."),
  ]));
  byId("open-ranked").hidden = !first.length;
}

function tally(rows, values) {
  const counts = new Map();
  rows.forEach((row) => {
    for (const value of new Set(values(row))) counts.set(value, (counts.get(value) ?? 0) + 1);
  });
  return [...counts].sort((a, b) => b[1] - a[1] || compareText(a[0], b[0]));
}

function distributionCard(title, note, values, select, color) {
  const element = node("section", "distribution-card");
  element.append(node("h3", "", title), node("p", "small-note", note));
  const graph = node("div", "distribution-list");
  const maximum = Math.max(0, ...values.map(([, value]) => value));
  values.forEach(([name, value]) => {
    const row = select ? button("", "distribution-row", () => select(name)) : node("div", "distribution-row");
    const top = node("span", "row-top");
    top.append(node("span", "distribution-name", label(name)), node("strong", "", numberText(value)));
    row.append(top, chartTrack(value, maximum, color));
    graph.append(row);
  });
  if (!values.length) graph.append(node("p", "empty", "No published counts."));
  element.append(graph);
  return element;
}

function renderDistributions() {
  const leaders = families.map((row) => [familyName(row), count(row.human_demonstrations)])
    .filter(([name, value]) => isFamily(name) && value !== null && value > 0)
    .sort((a, b) => b[1] - a[1] || compareText(a[0], b[0])).slice(0, 10);
  const apps = tally(indexedTasks, (task) => task.apps).slice(0, 10);
  const categories = tally(indexedTasks, (task) => [task.category]).slice(0, 10);
  const environments = tally(indexedTasks, (task) => [task.environment]);
  const feasibilities = tally(indexedTasks, (task) => [task.feasibility]);
  byId("distribution-charts").replaceChildren(
    distributionCard("Families by human demos", "Top 10 classified workflow families.", leaders, openFamily, "var(--human)"),
    distributionCard("Applications", "Top 10 by task variants. Each listed application counts once per task.", apps, (name) => browse("application", name), "var(--blue)"),
    distributionCard("Workflow categories", "Top 10 by task variants in the full catalog.", categories, (name) => browse("category", name), "var(--blue)"),
    distributionCard("Environment reproducibility", "Task variants by environment status.", environments, null, "var(--blue)"),
    distributionCard("30-hour feasibility", "Task variants by implementation estimate.", feasibilities, (name) => browse("feasibility", name), "var(--human)"),
  );
}

const taskColumns = [
  ["title", "Task", false],
  ["dataset", "Dataset", false],
  ["app", "Application", false],
  ["category", "Category", false],
  ["human", "Human demos", true],
  ["videos", "Human videos", true],
  ["synchronized", "Synchronized", true],
  ["feasibility", "Feasibility", false],
];
const familyColumns = [
  ["title", "Workflow family", false],
  ["dataset", "Datasets", false],
  ["app", "Applications", false],
  ["variants", "Task variants", true],
  ["human", "Human demos", true],
  ["videos", "Human videos", true],
  ["synchronized", "Synchronized", true],
  ["feasibility", "Feasibility", false],
];

function taskMatches(task, terms, selected, checked) {
  return (!state.family || task.family === state.family) &&
    terms.every((term) => task.search.includes(term)) &&
    (!selected.dataset || task.row.dataset === selected.dataset) &&
    (!selected.application || task.apps.includes(selected.application)) &&
    (!selected.category || task.category === selected.category) &&
    (!selected.difficulty || task.difficulty === selected.difficulty) &&
    (!selected.feasibility || task.feasibility === selected.feasibility) &&
    (!checked.humanVideos || task.humanVideos > 0) &&
    (!checked.paired || task.paired > 0) &&
    (!checked.synchronized || task.synchronized > 0) &&
    (!checked.multipleHuman || task.human > 1) &&
    (!checked.crossApp || task.crossApp) &&
    (!checked.groundTruth || task.groundTruth);
}

function taskTableRow(task) {
  const row = task.row;
  return {
    title: row.task_name || row.task_id || "Untitled task",
    subtitle: `${row.task_id ? `#${row.task_id} · ` : ""}${task.family}`,
    dataset: row.dataset,
    app: task.apps.map(label).join(" · "),
    category: label(task.category),
    human: task.human,
    videos: task.humanVideos,
    synchronized: task.synchronized,
    feasibility: label(task.feasibility),
    inspect: () => openTask(task),
  };
}

function familyTableRow(name, group, scoped) {
  const summary = familyByName.get(name) || {};
  const aggregate = (key, field) => scoped ? sumEvidence(group, (task) => task[key]) : count(summary[field]);
  return {
    title: name,
    subtitle: rankedByName.get(name)?.rank ? `Shortlist rank ${rankedByName.get(name).rank}` : "",
    dataset: [...new Set(group.map((task) => task.row.dataset))].sort(compareText).join(" · "),
    app: [...new Set(group.flatMap((task) => task.apps))].sort(compareText).map(label).join(" · "),
    variants: group.length,
    human: aggregate("human", "human_demonstrations"),
    videos: aggregate("humanVideos", "human_videos"),
    synchronized: aggregate("synchronized", "human_synchronized_videos"),
    feasibility: [...new Set(group.map((task) => label(task.feasibility)))].sort(compareText).join(" · "),
    inspect: () => openFamily(name, scoped ? group : null),
  };
}

function applyFilters() {
  state.page = 0;
  renderCatalog();
}

function clearFilters() {
  byId("filters").reset();
  state.family = null;
  Object.values(filters).forEach((select) => { select.value = ""; });
}

function switchMode(mode) {
  state.mode = mode;
  state.sort = mode === "families" ? "human" : "title";
  state.direction = mode === "families" ? -1 : 1;
  document.querySelectorAll("[data-mode]").forEach((control) => {
    control.setAttribute("aria-pressed", control.dataset.mode === mode);
  });
  applyFilters();
}

function browse(filter, value) {
  clearFilters();
  filters[filter].value = value;
  switchMode("tasks");
  focusCatalog();
}

function focusCatalog() {
  byId("catalog-title").focus({preventScroll: true});
  byId("catalog").scrollIntoView();
}

function renderCatalog() {
  const selected = Object.fromEntries(Object.entries(filters).map(([key, control]) => [key, control.value]));
  const checked = Object.fromEntries(Object.entries(checkboxes).map(([key, control]) => [key, control.checked]));
  const terms = query.value.toLocaleLowerCase().trim().split(/\s+/).filter(Boolean);
  const scoped = Boolean(state.family || terms.length || Object.values(selected).some(Boolean) || Object.values(checked).some(Boolean));
  const matches = scoped ? indexedTasks.filter((row) => taskMatches(row, terms, selected, checked)) : indexedTasks;
  const familyMode = state.mode === "families";
  const classified = familyMode ? matches.filter((row) => isFamily(row.family)) : null;
  const columns = familyMode ? familyColumns : taskColumns;
  const rows = familyMode
    ? [...groupBy(classified, (row) => row.family)].map(([name, group]) => familyTableRow(name, group, scoped))
    : matches.map(taskTableRow);
  const numeric = columns.find(([key]) => key === state.sort)?.[2];
  rows.sort((a, b) => {
    const first = a[state.sort];
    const second = b[state.sort];
    if (first === null || second === null) return Number(first === null) - Number(second === null) || compareText(a.title, b.title);
    return (numeric ? first - second : compareText(first, second)) * state.direction || compareText(a.title, b.title);
  });
  renderHeader(columns);
  const body = byId("table-body");
  const first = state.page * pageSize;
  const batch = rows.slice(first, first + pageSize);
  body.replaceChildren(...batch.map((row) => renderRow(row, columns)));
  if (!rows.length) {
    const emptyRow = node("tr");
    const cell = node("td", "empty", "No matches for these filters.");
    cell.colSpan = columns.length;
    emptyRow.append(cell);
    body.append(emptyRow);
  }
  const result = familyMode ? `${numberText(rows.length)} families · ${numberText(classified.length)} assigned tasks` : `${numberText(rows.length)} matching tasks`;
  byId("result-count").textContent = result;
  const clearFamily = byId("clear-family");
  clearFamily.hidden = !state.family;
  clearFamily.textContent = state.family ? `${state.family} ×` : "";
  clearFamily.setAttribute("aria-label", `Remove workflow family filter${state.family ? " for " + state.family : ""}`);
  byId("page-status").textContent = rows.length
    ? `${numberText(first + 1)}–${numberText(first + batch.length)} of ${numberText(rows.length)}` : "0 results";
  byId("previous-page").disabled = state.page === 0;
  byId("next-page").disabled = first + pageSize >= rows.length;
}

function renderHeader(columns) {
  const header = node("tr");
  columns.forEach(([key, name, numeric]) => {
    const cell = node("th");
    cell.scope = "col";
    const control = button(name, "", () => {
      state.direction = state.sort === key ? -state.direction : (numeric ? -1 : 1);
      state.sort = key;
      state.page = 0;
      renderCatalog();
      byId("table-head").querySelector(`[data-sort="${key}"]`).focus();
    });
    const active = state.sort === key;
    if (active) cell.setAttribute("aria-sort", state.direction === 1 ? "ascending" : "descending");
    const indicator = node("span", "", active ? (state.direction === 1 ? "↑" : "↓") : "↕");
    indicator.setAttribute("aria-hidden", "true");
    control.append(indicator);
    control.dataset.sort = key;
    cell.append(control);
    header.append(cell);
  });
  byId("table-head").replaceChildren(header);
}

function renderRow(row, columns) {
  const element = node("tr");
  columns.forEach(([key, , numeric]) => {
    const value = row[key];
    const unknown = value === null || !isKnown(value);
    const cell = node("td", `${numeric ? "is-numeric" : ""} ${unknown ? "is-unknown" : ""}`);
    if (key === "title") {
      cell.append(button(value, "text-button", row.inspect));
      if (row.subtitle) cell.append(node("span", "task-meta", row.subtitle));
    } else {
      cell.textContent = numeric ? numberText(value) : value || "Unknown";
      if (value === null) cell.setAttribute("aria-label", "Unknown");
    }
    element.append(cell);
  });
  return element;
}

function showDetail(type, title, content) {
  dialogStack.push({type, title, content});
  renderDetail();
  if (!rootDialog.open) rootDialog.showModal();
  else byId("detail-title").focus();
}

function renderDetail() {
  const {type, title, content} = dialogStack.at(-1);
  byId("detail-type").textContent = type;
  byId("detail-title").textContent = title;
  byId("detail-title").tabIndex = -1;
  byId("detail-body").replaceChildren(content);
  byId("detail-back").hidden = dialogStack.length < 2;
  rootDialog.scrollTop = 0;
}

function paragraph(root, text, heading) {
  if (!isKnown(text)) return;
  if (heading) root.append(node("h3", "", heading));
  root.append(node("p", "", text));
}

function descriptionList(values, includeUnknown = false) {
  const details = node("dl", "detail-dl");
  values.forEach(([title, value]) => {
    if (includeUnknown || isKnown(value)) {
      details.append(node("dt", "", title), node("dd", "", isKnown(value) ? String(value) : "Unknown"));
    }
  });
  return details;
}

function kpis(values) {
  const root = node("div", "detail-kpis");
  values.forEach(([name, value]) => {
    const item = node("span");
    const valueElement = node("strong", "", typeof value === "number" ? numberText(value) : value ?? "—");
    if (value === null || value === undefined) valueElement.setAttribute("aria-label", "Unknown");
    item.append(valueElement, document.createTextNode(name));
    root.append(item);
  });
  return root;
}

function externalLinks(pairs) {
  const root = node("div", "source-list");
  const visited = new Set();
  pairs.forEach(([labelText, raw]) => {
    const urls = split(raw);
    urls.forEach((value, i) => {
      let parsed;
      try { parsed = new URL(value); } catch { return; }
      if (!["https:", "http:"].includes(parsed.protocol) || visited.has(parsed.href)) return;
      visited.add(parsed.href);
      const link = node("a", "", `${labelText}${urls.length > 1 ? ` ${i + 1}` : ""} ↗`);
      link.href = parsed.href;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      root.append(link);
    });
  });
  return root;
}

function expandable(title, content) {
  const details = node("details", "detail-block");
  details.append(node("summary", "", title), content);
  return details;
}

function openDataset(dataset) {
  const root = node("div");
  root.append(externalLinks([
    ["Original dataset", dataset.source_url],
    ["Supporting source", dataset.supporting_url],
    ["Additional sources", dataset.source_links],
  ]));
  root.append(kpis([
    ["task variants", count(dataset.unique_tasks)],
    ["human demos", count(dataset.human_demonstrations)],
    ["human videos", count(dataset.human_videos)],
    ["AI demos", count(dataset.ai_demonstrations)],
  ]));
  paragraph(root, dataset.coverage, "What was inspected");
  paragraph(root, dataset.provenance, "Evidence provenance");
  paragraph(root, dataset.limitations, "Limitations");
  root.append(descriptionList([
    ["License", dataset.license],
    ["Reproducibility", dataset.reproducibility],
  ], true));
  const loadedFields = new Set([
    "dataset", "source_url", "supporting_url", "source_links", "coverage", "provenance",
    "limitations", "license", "reproducibility",
  ]);
  root.append(expandable("Dataset inventory fields", descriptionList(
    Object.entries(dataset).filter(([field]) => !loadedFields.has(field)).map(([field, value]) => [label(field), value]),
    true,
  )));
  if (indexedTasks.some((task) => task.row.dataset === dataset.dataset)) {
    root.append(button("Browse this dataset's tasks →", "text-button", () => {
      rootDialog.close();
      browse("dataset", dataset.dataset);
    }));
  }
  showDetail("Dataset coverage", dataset.dataset, root);
}

function openMethods() {
  const root = node("div");
  paragraph(root, "The dataset comparison follows the scope of each inventory row. Select a dataset to inspect its evidence source, coverage, and limitations.", "Dataset counts");
  paragraph(root, "The task catalog represents indexed task variants. Recording entries use original IDs where available. Task and recording totals can differ from inventory figures based on the scope of the published sources.", "Catalog scope");
  paragraph(root, "The filters apply to task variants. Families shows classified workflows with matching tasks. Tasks also includes unassigned variants. Human video + log requires both artifacts. Synchronized human video requires affirmative evidence that the video aligns with the interaction log.", "Evidence filters");
  paragraph(root, "A dash indicates an unknown or unavailable count. Zero indicates an explicit recorded zero. Totals can understate availability where observations are missing. Review the coverage notes for individual sources.", "Missing evidence");
  paragraph(root, "The shortlist applies the research ranking to workflow families. Feasibility is an implementation estimate for 30 hours.", "Workflow ranking");
  showDetail("Reading the dashboard", "Counts, scope, and evidence", root);
}

function attachRecordings(root, records, fallback, section = "indexed") {
  if (!records.length) {
    if (isKnown(fallback)) paragraph(root, fallback, "Recording references");
    else paragraph(root, "There are no individual recordings indexed for this task.", "Recording references");
    return;
  }
  const referenceList = node("ul", "detail-list");
  const content = node("div");
  const more = button("Show more recordings", "text-button", () => addRecords());
  content.append(referenceList, more);
  root.append(expandable(`${numberText(records.length)} ${section} recording${records.length === 1 ? "" : "s"}`, content));
  let visible = 0;
  function addRecords() {
    records.slice(visible, visible + 12).forEach((record) => {
      const item = node("li");
      item.append(button(record.recording_id || "Recording detail", "text-button", () => openRecording(record)),
        node("span", "detail-count", ` · ${label(record.actor)}`));
      referenceList.append(item);
      visible++;
    });
    more.hidden = visible >= records.length;
  }
  addRecords();
}

function openTask(task) {
  const row = task.row;
  const root = node("div");
  root.append(kpis([
    ["human demos", task.human],
    ["human videos", task.humanVideos],
    ["human videos + logs", task.paired],
    ["confirmed synchronized", task.synchronized],
    ["AI demos", task.ai],
  ]));
  const original = row.original_description ?? row.description;
  const workflow = row.workflow_description || row.description;
  paragraph(root, original, "Original task description");
  if (workflow !== original) paragraph(root, workflow, "Workflow description");
  root.append(descriptionList([
    ["Task ID", row.task_id], ["Configuration", row.configuration], ["Split", row.split],
    ["Applications", row.application], ["OS", row.os], ["Surface", row.surface], ["Environment", row.environment],
    ["Category", row.category], ["Subcategory", row.subcategory], ["Difficulty", row.difficulty],
    ["Cross-application", row.cross_application], ["Objective ground truth", row.objective_ground_truth],
    ["Ground-truth basis", row.ground_truth], ["Expected output", row.expected_output],
    ["Expected final state", row.expected_final_state], ["Authentication", row.requires_authentication],
    ["Human video status unknown", count(row.human_video_status_unknown) || null],
    ["Human synchronization status unknown", count(row.human_sync_status_unknown) || null],
    ["Reproducibility", row.reproducibility], ["30-hour feasibility", row.implementation_feasibility],
  ]));
  root.append(externalLinks([
    ["Task source", row.source_url], ["Supporting record", row.supporting_url],
    ["Original dataset", inventoryByName.get(row.dataset)?.source_url],
  ]));
  attachRecordings(root, recordingsByTask.get(entryKey(row)) ?? [], row.recording_ids);
  root.append(expandable("Available modalities", descriptionList([
    ["Video", row.video], ["Mouse", row.mouse], ["Keyboard", row.keyboard], ["Timestamped events", row.timestamped],
    ["Screenshots", row.screenshots], ["DOM", row.dom], ["Accessibility", row.accessibility],
    ["Procedure", row.sop], ["Human explanation", row.human_explanation],
  ], true)));
  paragraph(root, row.notes, "Evidence notes");
  if (isFamily(task.family) && familyByName.has(task.family) && dialogStack.at(-1)?.type !== "Workflow family") {
    root.append(button(`Open workflow family · ${task.family}`, "text-button", () => openFamily(task.family)));
  }
  showDetail(row.dataset + " task", row.task_name || row.task_id || "Untitled task", root);
}

function openRecording(row) {
  const root = node("div");
  const eventLabel = row.metadata_url && row.event_url === row.metadata_url ? "Event metadata" : "Interaction log reference";
  root.append(externalLinks([
    ["Video reference", row.video_url], [eventLabel, row.event_url],
    ["Raw interaction log", row.raw_event_url], ["Recording folder", row.recording_folder_url],
    ["Recording metadata", row.metadata_url], ["Procedure", row.sop_url],
    ["Recording source", row.source_url], ["Original dataset", inventoryByName.get(row.dataset)?.source_url],
  ]));
  paragraph(root, row.description, "Task description");
  root.append(descriptionList([
    ["Source task", row.task_id], ["Origin", label(row.actor)], ["Anonymous demonstrator ID", row.demonstrator_id],
    ["Video", row.video], ["Mouse", row.mouse], ["Keyboard", row.keyboard], ["Timestamped events", row.timestamped],
    ["Confirmed synchronization", row.synchronized], ["Duration in seconds", row.duration_seconds],
    ["Interaction steps", row.steps], ["Video size in bytes", row.video_bytes], ["Video path", row.video_path],
    ["Interaction log path", row.event_path], ["Raw interaction log path", row.raw_event_path],
    ["Recorded result", row.result], ["Expected outcome", row.expected_outcome],
    ["Objective ground truth", row.objective_ground_truth], ["Quality classification", row.quality],
    ["Inspection scope", row.inspection],
  ]));
  paragraph(root, row.quality_basis, "Quality basis");
  paragraph(root, row.notes, "Retrieval and coverage notes");
  showDetail(row.dataset + " recording", row.recording_id || "Recording detail", root);
}

function openFamily(name, scope = null) {
  const summary = familyByName.get(name) || {};
  const ranking = rankedByName.get(name) || {};
  const members = scope ?? tasksByFamily.get(name) ?? [];
  const root = node("div");
  const evidence = (key, field) => scope ? sumEvidence(members, (task) => task[key]) : count(summary[field]);
  root.append(kpis([
    ["task variants", members.length],
    ["human demos", evidence("human", "human_demonstrations")],
    ["human videos", evidence("humanVideos", "human_videos")],
    ["human videos + logs", evidence("paired", "human_videos_with_interaction_logs")],
    ["confirmed synchronized", evidence("synchronized", "human_synchronized_videos")],
    ["AI demos", evidence("ai", "ai_demonstrations")],
  ]));
  if (scope) paragraph(root, "These counts and task examples reflect the current catalog filters.");
  paragraph(root, summary.workflow_description || summary.description);
  paragraph(root, ranking.use_case, "Use case");
  paragraph(root, ranking.build, "Prototype");
  const justification = ranking.score_justification || ranking.justification;
  if (ranking.rank) {
    const rating = score(ranking.weighted_score || ranking.overall_score);
    root.append(node("h3", "", "Shortlist assessment"));
    root.append(kpis([["shortlist rank", count(ranking.rank)], ["weighted score", rating === null ? null : `${decimal.format(rating)}/100`]]));
    paragraph(root, justification);
    const criteria = [
      "human_demonstration_evidence", "screen_recording_availability", "synchronized_trace_evidence",
      "workflow_variation", "proactive_potential", "human_ai_collaboration", "computer_use_depth",
      "objective_evaluation", "environment_reproducibility", "feasibility_within_30h", "novelty",
      "commercial_relevance", "demo_impact",
    ];
    const criterionLabels = criteria.filter((field) => score(ranking[field]) !== null)
      .map((field) => [label(field), ranking[field]]);
    if (criterionLabels.length) root.append(expandable("Criterion scores · 1–5", descriptionList(criterionLabels)));
  }
  const projectOutline = descriptionList([
    ["Learn from executions", ranking.learning],
    ["When to offer help", ranking.trigger],
    ["Human handoff", ranking.handoff],
    ["Deterministic evaluation", ranking.deterministic],
    ["Judge evaluation", ranking.judge],
    ["Estimated effort", ranking.effort || ranking.setup_and_build_estimate],
    ["Limitations", ranking.limit],
  ]);
  if (projectOutline.children.length) root.append(expandable("Prototype and evaluation", projectOutline));
  root.append(descriptionList([
    ["Source datasets", summary.dataset_sources || ranking.dataset_sources],
    ["Applications", summary.applications || ranking.applications],
    ["Known human demonstrators", summary.unique_human_demonstrators],
    ["Ground truth", summary.ground_truth],
    ["Reproducibility", summary.reproducibility || ranking.reproducibility],
    ["Implementation feasibility", ranking.implementation_feasibility || summary.implementation_feasibility],
    ["Setup complexity", ranking.setup_complexity || summary.setup_complexity],
    ["Implementation complexity", ranking.implementation_complexity || summary.implementation_complexity],
    ["Main limitations", ranking.main_limitations || ranking.limitations || summary.limitations],
    ["Representative task IDs", summary.representative_task_ids || ranking.representative_task_ids],
    ["Representative recording IDs", summary.representative_recording_ids || ranking.representative_recording_ids],
  ]));
  root.append(externalLinks([
    ["Workflow source", summary.source_links], ["Ranked evidence", ranking.source_links],
  ]));
  if (members.length) {
    const recorded = new Set(split(summary.representative_recording_ids || ranking.representative_recording_ids));
    const familyRecords = members.flatMap((task) => recordingsByTask.get(entryKey(task.row)) ?? [])
      .filter((record) => recorded.has(record.recording_id));
    if (familyRecords.length) attachRecordings(root, familyRecords, "", "representative");
    const selectedIds = new Set(split(summary.representative_task_ids || ranking.representative_task_ids));
    const representative = [...members].sort((a, b) => {
      const selected = (task) => selectedIds.has(task.row.task_id) || selectedIds.has(task.row.task_key);
      return Number(selected(b)) - Number(selected(a)) || (b.human ?? -1) - (a.human ?? -1);
    }).slice(0, 5);
    root.append(node("h3", "", "Representative tasks"));
    representative.forEach((task) => {
      const row = task.row;
      const content = node("div");
      const description = row.original_description || row.description;
      if (isKnown(description)) content.append(node("p", "", description));
      content.append(button(`Inspect task ${row.task_id || ""} · ${row.dataset}`, "text-button", () => openTask(task)));
      const title = row.task_name || row.task_id || "Untitled task";
      root.append(expandable(title, content));
    });
    root.append(button("Browse matching family tasks →", "text-button", () => {
      rootDialog.close();
      if (!scope) clearFilters();
      state.family = name;
      switchMode("tasks");
      focusCatalog();
    }));
  }
  showDetail("Workflow family", name, root);
}

byId("chart-switcher").addEventListener("click", (event) => {
  const control = event.target.closest("[data-view]");
  if (!control) return;
  state.chart = control.dataset.view;
  document.querySelectorAll("[data-view]").forEach((item) => item.setAttribute("aria-pressed", item === control));
  renderDatasetChart();
});
document.querySelectorAll("[data-mode]").forEach((control) => {
  control.addEventListener("click", () => switchMode(control.dataset.mode));
});
byId("filters").addEventListener("submit", (event) => {
  event.preventDefault();
  applyFilters();
});
byId("filters").addEventListener("change", (event) => {
  if (event.target !== query) applyFilters();
});
let searchTimer;
query.addEventListener("input", () => {
  window.clearTimeout(searchTimer);
  searchTimer = window.setTimeout(applyFilters, 90);
});
byId("reset-filters").addEventListener("click", () => {
  clearFilters();
  applyFilters();
});
byId("clear-family").addEventListener("click", () => {
  state.family = null;
  applyFilters();
});
byId("previous-page").addEventListener("click", () => {
  state.page--;
  renderCatalog();
});
byId("next-page").addEventListener("click", () => {
  state.page++;
  renderCatalog();
});
byId("open-methods").addEventListener("click", openMethods);
byId("open-ranked").addEventListener("click", () => {
  const content = node("div", "detail-ranking");
  content.append(node("p", "", "Select a family to inspect its scoring, task examples, and evidence sources."));
  content.append(...sortedRanks.map(renderCandidate));
  showDetail("Ranked workflow families", "Workflow shortlist", content);
});
byId("detail-back").addEventListener("click", () => {
  dialogStack.pop();
  renderDetail();
  byId("detail-title").focus();
});
rootDialog.addEventListener("close", () => { dialogStack.length = 0; });
byId("distributions").addEventListener("toggle", () => {
  if (byId("distributions").open && !byId("distribution-charts").children.length) renderDistributions();
});
document.querySelector('nav a[href="#distributions"]').addEventListener("click", () => {
  byId("distributions").open = true;
});

configureFilters();
renderMetrics();
renderDatasetChart();
renderShortlist();
renderCatalog();
