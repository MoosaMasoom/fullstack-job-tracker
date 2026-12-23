// Vanilla JS frontend — no framework, no build step. Talks to the REST API
// with fetch(); the same component/state ideas map directly to React
// (see README "How this maps to FastAPI / React").
"use strict";
const $ = (id) => document.getElementById(id);
let applications = [];

function token() { return $("f-token").value.trim(); }

async function api(path, options = {}) {
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  if (options.method && options.method !== "GET") headers["X-Demo-Token"] = token();
  const res = await fetch(path, { ...options, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
  return data;
}

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

async function loadStats() {
  const s = await api("/api/stats");
  $("stat-total").textContent = s.total;
  $("stat-submitted").textContent = s.submitted;
  $("stat-response").textContent = `${Math.round(s.response_rate * 100)}%`;
  $("stat-interviews").textContent = s.interviews;
  $("stat-offers").textContent = s.offers;
  $("stat-by-status").textContent =
    Object.entries(s.by_status).map(([k, v]) => `${k}: ${v}`).join(" · ");
}

async function loadApplications() {
  const params = new URLSearchParams({
    q: $("filter-q").value.trim(),
    company: $("filter-company").value.trim(),
    status: $("filter-status").value,
  });
  const data = await api(`/api/applications?${params}`);
  applications = data.applications;
  $("count").textContent = `(${applications.length})`;
  $("rows").innerHTML = applications.length ? applications.map((a) => `
    <tr>
      <td>${esc(a.company)}</td><td>${esc(a.role)}</td><td>${esc(a.location)}</td>
      <td><span class="badge">${esc(a.status)}</span></td>
      <td>${esc(a.applied_date || "—")}</td>
      <td>${a.salary_min || a.salary_max ? `${a.salary_min ?? "?"}–${a.salary_max ?? "?"}` : "—"}</td>
      <td><div class="row">
        <button class="secondary" data-edit="${a.id}">Edit</button>
        <button class="danger" data-delete="${a.id}">Delete</button>
      </div></td>
    </tr>`).join("")
    : `<tr><td colspan="7">No applications match. Add one above, or clear the filters.</td></tr>`;
}

async function refresh() { await Promise.all([loadStats(), loadApplications()]); }

function resetForm() {
  $("app-form").reset(); $("f-id").value = ""; $("f-token").value = "demo-token";
  $("form-title").textContent = "Add application"; $("form-submit").textContent = "Add";
  $("form-cancel").hidden = true; $("form-msg").textContent = "";
}

function startEdit(id) {
  const a = applications.find((x) => x.id === id);
  if (!a) return;
  $("f-id").value = a.id; $("f-company").value = a.company; $("f-role").value = a.role;
  $("f-location").value = a.location; $("f-status").value = a.status;
  $("f-applied").value = a.applied_date; $("f-interview").value = a.interview_date;
  $("f-salary-min").value = a.salary_min ?? ""; $("f-salary-max").value = a.salary_max ?? "";
  $("f-source").value = a.source; $("f-notes").value = a.notes;
  $("form-title").textContent = `Edit application #${a.id}`;
  $("form-submit").textContent = "Save changes"; $("form-cancel").hidden = false;
  window.scrollTo({ top: 0, behavior: "smooth" });
}

$("app-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const num = (id) => ($(id).value === "" ? null : Number($(id).value));
  const payload = {
    company: $("f-company").value, role: $("f-role").value,
    location: $("f-location").value, status: $("f-status").value,
    applied_date: $("f-applied").value, interview_date: $("f-interview").value,
    salary_min: num("f-salary-min"), salary_max: num("f-salary-max"),
    source: $("f-source").value, notes: $("f-notes").value,
  };
  try {
    const id = $("f-id").value;
    await api(id ? `/api/applications/${id}` : "/api/applications",
      { method: id ? "PUT" : "POST", body: JSON.stringify(payload) });
    resetForm(); await refresh();
  } catch (err) { $("form-msg").textContent = err.message; }
});

$("rows").addEventListener("click", async (event) => {
  const editId = event.target.dataset.edit, deleteId = event.target.dataset.delete;
  if (editId) startEdit(Number(editId));
  if (deleteId && confirm("Delete this application?")) {
    try { await api(`/api/applications/${deleteId}`, { method: "DELETE" }); await refresh(); }
    catch (err) { $("form-msg").textContent = err.message; }
  }
});

for (const id of ["filter-q", "filter-company", "filter-status"])
  $(id).addEventListener("input", () => loadApplications().catch(() => {}));
$("filter-clear").addEventListener("click", () => {
  $("filter-q").value = ""; $("filter-company").value = ""; $("filter-status").value = "";
  loadApplications();
});
$("form-cancel").addEventListener("click", resetForm);

refresh().catch((err) => { $("rows").innerHTML = `<tr><td colspan="7">${esc(err.message)}</td></tr>`; });
