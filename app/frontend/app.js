const documentsBody = document.querySelector("#documentsBody");
const trendBody = document.querySelector("#trendBody");
const metricsGrid = document.querySelector("#metricsGrid");
const fileInput = document.querySelector("#fileInput");
const addRowButton = document.querySelector("#addRowButton");
const refreshButton = document.querySelector("#refreshButton");
const runEvaluationButton = document.querySelector("#runEvaluationButton");
const runAllEvaluationButton = document.querySelector("#runAllEvaluationButton");
const experimentSelect = document.querySelector("#experimentSelect");
const toast = document.querySelector("#toast");

const fmt = new Intl.NumberFormat("en-US", { maximumFractionDigits: 4 });

async function init() {
  await loadExperiments();
  await Promise.all([loadDocuments(), loadTrend()]);
}

async function loadExperiments() {
  const experiments = await fetchJson("/api/evaluations/experiments");
  experimentSelect.innerHTML = experiments
    .map((experiment) => `<option value="${escapeHtml(experiment.name)}">${escapeHtml(experiment.name)}</option>`)
    .join("");
  experimentSelect.value = "prompt_v3";
}

async function loadDocuments() {
  const rows = await fetchJson("/api/documents");
  renderDocuments(rows);
}

async function loadTrend() {
  const rows = await fetchJson("/api/evaluations/trend");
  renderTrend(rows);
  if (rows.length) renderMetrics(rows[rows.length - 1]);
}

function renderDocuments(rows) {
  if (!rows.length) {
    documentsBody.innerHTML = `<tr><td colspan="6" class="empty">No PDFs processed yet.</td></tr>`;
    return;
  }

  documentsBody.innerHTML = rows
    .map(
      (row) => `
      <tr>
        <td>${escapeHtml(row.filename)}</td>
        <td>${escapeHtml(row.scope_1)}</td>
        <td>${escapeHtml(row.scope_2)}</td>
        <td>${escapeHtml(row.scope_3)}</td>
        <td>${statusPill(row.status)}</td>
        <td>${traceLink(row.trace_id)}</td>
      </tr>
    `,
    )
    .join("");
}

function renderTrend(rows) {
  if (!rows.length) {
    trendBody.innerHTML = `<tr><td colspan="5" class="empty">No evaluation runs yet.</td></tr>`;
    return;
  }
  trendBody.innerHTML = rows
    .slice()
    .reverse()
    .map(
      (row, index) => `
      <tr>
        <td>${rows.length - index}</td>
        <td>${escapeHtml(row.experiment_name)}</td>
        <td>${formatMetric(row.availability_f1)}</td>
        <td>${formatMetric(row.numeric_accuracy_5pct)}</td>
        <td>${formatMetric(row.hallucination_rate)}</td>
      </tr>
    `,
    )
    .join("");
}

function renderMetrics(row) {
  const metrics = [
    ["Availability F1", row.availability_f1],
    ["Numeric Accuracy", row.numeric_accuracy_5pct],
    ["Hallucination", row.hallucination_rate],
    ["Exact Match", row.exact_or_numeric_match],
    ["Samples", row.sample_count],
  ];
  metricsGrid.innerHTML = metrics
    .map(
      ([label, value]) => `
      <div class="metric">
        <span>${escapeHtml(label)}</span>
        <strong>${formatMetric(value)}</strong>
      </div>
    `,
    )
    .join("");
}

function statusPill(status) {
  const safe = escapeHtml(status || "uploaded");
  return `<span class="pill ${safe}">${safe}</span>`;
}

function traceLink(traceId) {
  if (!traceId) return "";
  return `<a class="trace-link" href="/api/traces/${encodeURIComponent(traceId)}" target="_blank" rel="noreferrer">View</a>`;
}

function formatMetric(value) {
  if (value === null || value === undefined) return "NA";
  if (typeof value === "number") return fmt.format(value);
  return escapeHtml(String(value));
}

async function uploadFile(file) {
  const tempId = `upload-${Date.now()}`;
  prependProcessingRow(tempId, file.name);
  setUploading(true);
  try {
    const form = new FormData();
    form.append("file", file);
    const experiment = encodeURIComponent(experimentSelect.value || "prompt_v3");
    const response = await fetch(`/api/documents/upload?experiment=${experiment}`, {
      method: "POST",
      body: form,
    });
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: response.statusText }));
      throw new Error(error.detail || "Upload failed");
    }
    const payload = await response.json();
    showToast(`${payload.filename} processed`);
    await loadDocuments();
  } catch (error) {
    markProcessingRowFailed(tempId, error.message);
    showToast(error.message || "Upload failed");
  } finally {
    setUploading(false);
    fileInput.value = "";
  }
}

function prependProcessingRow(id, filename) {
  const row = document.createElement("tr");
  row.dataset.tempId = id;
  row.innerHTML = `
    <td>${escapeHtml(filename)}</td>
    <td>processing...</td>
    <td>processing...</td>
    <td>processing...</td>
    <td>${statusPill("processing")}</td>
    <td></td>
  `;
  const empty = documentsBody.querySelector(".empty");
  if (empty) documentsBody.innerHTML = "";
  documentsBody.prepend(row);
}

function markProcessingRowFailed(id, message) {
  const row = documentsBody.querySelector(`[data-temp-id="${id}"]`);
  if (!row) return;
  row.innerHTML = `
    <td>${escapeHtml(row.children[0]?.textContent || "Upload")}</td>
    <td>NA</td>
    <td>NA</td>
    <td>NA</td>
    <td>${statusPill("failed")}</td>
    <td title="${escapeHtml(message)}"></td>
  `;
}

async function runEvaluation() {
  runEvaluationButton.disabled = true;
  try {
    const experiment = encodeURIComponent(experimentSelect.value || "prompt_v3");
    const run = await fetchJson(`/api/evaluations/run?experiment=${experiment}`, { method: "POST" });
    renderMetrics({
      availability_f1: run.metrics.availability_f1,
      numeric_accuracy_5pct: run.metrics.numeric_accuracy_5pct,
      hallucination_rate: run.metrics.hallucination_rate,
      exact_or_numeric_match: run.metrics.exact_or_numeric_match,
      sample_count: run.sample_count,
    });
    await loadTrend();
    showToast(`Evaluation saved for ${run.experiment_name}`);
  } catch (error) {
    showToast(error.message || "Evaluation failed");
  } finally {
    runEvaluationButton.disabled = false;
  }
}

async function runAllEvaluations() {
  runAllEvaluationButton.disabled = true;
  runEvaluationButton.disabled = true;
  try {
    const runs = await fetchJson("/api/evaluations/run-all", { method: "POST" });
    await loadTrend();
    showToast(`Evaluation saved for ${runs.length} experiments`);
  } catch (error) {
    showToast(error.message || "Evaluation failed");
  } finally {
    runAllEvaluationButton.disabled = false;
    runEvaluationButton.disabled = false;
  }
}

function setUploading(isUploading) {
  addRowButton.disabled = isUploading;
  refreshButton.disabled = isUploading;
}

async function fetchJson(url, options = {}) {
  const response = await fetch(url, options);
  if (!response.ok) throw new Error(`${response.status} ${response.statusText}`);
  return response.json();
}

function showToast(message) {
  toast.textContent = message;
  toast.classList.add("show");
  window.setTimeout(() => toast.classList.remove("show"), 3200);
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

addRowButton.addEventListener("click", () => fileInput.click());
refreshButton.addEventListener("click", () => Promise.all([loadDocuments(), loadTrend()]));
runEvaluationButton.addEventListener("click", runEvaluation);
runAllEvaluationButton.addEventListener("click", runAllEvaluations);
fileInput.addEventListener("change", (event) => {
  const file = event.target.files?.[0];
  if (file) uploadFile(file);
});

init().catch((error) => showToast(error.message || "Failed to load app"));
