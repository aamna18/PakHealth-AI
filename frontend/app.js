"use strict";

const byId = (id) => document.getElementById(id);
const apiUrlInput = byId("api-url");
const authView = byId("auth-view");
const appView = byId("app-view");
const appMessage = byId("app-message");
const authMessage = byId("auth-message");
let currentUser = null;
let medicalRecords = [];
let currentDraftId = null;

apiUrlInput.value = sessionStorage.getItem("pakhealth-api-url") || apiUrlInput.value;
apiUrlInput.addEventListener("change", () => {
  sessionStorage.setItem("pakhealth-api-url", apiUrlInput.value.trim().replace(/\/+$/, ""));
});

function showMessage(target, message, isError = false) {
  target.textContent = message || "";
  target.classList.toggle("error", isError);
}

async function request(path, { method = "GET", body, file, authenticated = true } = {}) {
  const headers = {};
  const token = sessionStorage.getItem("pakhealth-access-token");
  if (authenticated && token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const options = { method, headers };
  if (body !== undefined) options.body = JSON.stringify(body);
  if (file) {
    const formData = new FormData();
    formData.append("file", file);
    options.body = formData;
  }
  const baseUrl = apiUrlInput.value.trim().replace(/\/+$/, "");
  let response;
  try {
    response = await fetch(`${baseUrl}${path}`, options);
  } catch (error) {
    throw new Error(`Cannot reach the API at ${baseUrl}. Check that the backend is running and CORS allows this origin.`);
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail || data);
    throw new Error(`${response.status}: ${detail || "Request failed"}`);
  }
  return data;
}

function setAuthenticated(user) {
  currentUser = user;
  authView.hidden = true;
  appView.hidden = false;
  byId("account-bar").hidden = false;
  byId("account-name").textContent = user.full_name || user.email || "Account";
  byId("welcome-title").textContent = `Welcome${user.full_name ? `, ${user.full_name}` : ""}`;
  byId("doctor-nav").hidden = user.role !== "doctor";
  byId("records-nav").hidden = user.role === "doctor";
  byId("ai-nav").hidden = user.role === "doctor";
  if (user.role === "doctor") {
    document.querySelectorAll(".nav-tab").forEach((tab) => tab.classList.toggle("active", tab.id === "doctor-nav"));
    document.querySelectorAll(".panel").forEach((panel) => { panel.hidden = panel.id !== "doctor-panel"; });
  } else {
    document.querySelectorAll(".nav-tab").forEach((tab) => tab.classList.toggle("active", tab.id === "records-nav"));
    document.querySelectorAll(".panel").forEach((panel) => { panel.hidden = panel.id !== "records-panel"; });
    loadRecords();
  }
}

function setLoggedOut() {
  sessionStorage.removeItem("pakhealth-access-token");
  sessionStorage.removeItem("pakhealth-refresh-token");
  currentUser = null;
  medicalRecords = [];
  authView.hidden = false;
  appView.hidden = true;
  byId("account-bar").hidden = true;
  showMessage(authMessage, "You are logged out.");
}

function formValues(form) {
  return Object.fromEntries(new FormData(form).entries());
}

function selectAuthTab(register) {
  byId("login-form").hidden = register;
  byId("register-form").hidden = !register;
  byId("login-tab").classList.toggle("active", !register);
  byId("register-tab").classList.toggle("active", register);
  showMessage(authMessage, "");
}

function renderRecords(records) {
  const list = byId("records-list");
  list.replaceChildren();
  byId("record-count").textContent = `${records.length} ${records.length === 1 ? "record" : "records"}`;
  if (!records.length) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.textContent = "No medical records found yet.";
    list.append(empty);
    return;
  }
  for (const record of records) {
    const article = document.createElement("article");
    article.className = "record-card";
    const head = document.createElement("div");
    head.className = "record-head";
    const copy = document.createElement("div");
    const title = document.createElement("h3");
    title.textContent = record.title || record.record_category || "Medical record";
    const description = document.createElement("p");
    description.textContent = record.description || "No description provided.";
    const meta = document.createElement("p");
    meta.className = "record-meta";
    const date = record.record_date ? new Date(record.record_date).toLocaleDateString() : "Date not provided";
    meta.textContent = `${record.record_category || "Record"} · ${record.history_layer || "unspecified"} · ${date}`;
    copy.append(title, description, meta);
    const status = document.createElement("span");
    status.className = "status-pill";
    status.textContent = record.verification_status || "pending";
    head.append(copy, status);
    article.append(head);
    list.append(article);
  }
}

async function loadRecords() {
  showMessage(appMessage, "Loading your records…");
  try {
    medicalRecords = await request("/api/medical-records/me");
    renderRecords(medicalRecords);
    showMessage(appMessage, `Loaded ${medicalRecords.length} medical records.`);
  } catch (error) {
    showMessage(appMessage, error.message, true);
  }
}

function historyForAI() {
  return medicalRecords.slice(0, 50).map((record, index) => ({
    record_id: String(record.id || `record-${index + 1}`),
    record_date: record.record_date || null,
    record_type: "medical_record",
    title: record.title || record.record_category || "Medical record",
    details: {
      category: record.record_category,
      description: record.description,
      history_layer: record.history_layer,
      verification_status: record.verification_status,
      record_data: record.record_data || {},
    },
  }));
}

byId("login-tab").addEventListener("click", () => selectAuthTab(false));
byId("register-tab").addEventListener("click", () => selectAuthTab(true));
byId("login-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  showMessage(authMessage, "Signing in…");
  try {
    const result = await request("/api/auth/login", {
      method: "POST",
      body: formValues(event.currentTarget),
      authenticated: false,
    });
    sessionStorage.setItem("pakhealth-access-token", result.access_token);
    sessionStorage.setItem("pakhealth-refresh-token", result.refresh_token);
    setAuthenticated(result.user);
    showMessage(authMessage, "");
  } catch (error) {
    showMessage(authMessage, error.message, true);
  }
});

byId("register-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const values = formValues(event.currentTarget);
  if (!values.blood_group) delete values.blood_group;
  if (!values.date_of_birth) delete values.date_of_birth;
  showMessage(authMessage, "Creating account…");
  try {
    await request("/api/patients/register", { method: "POST", body: values, authenticated: false });
    event.currentTarget.reset();
    selectAuthTab(false);
    showMessage(authMessage, "Account created. Log in with your new credentials.");
  } catch (error) {
    showMessage(authMessage, error.message, true);
  }
});

byId("logout-button").addEventListener("click", setLoggedOut);
byId("refresh-button").addEventListener("click", loadRecords);
document.querySelectorAll(".nav-tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".nav-tab").forEach((item) => item.classList.toggle("active", item === tab));
    document.querySelectorAll(".panel").forEach((panel) => { panel.hidden = panel.id !== tab.dataset.panel; });
  });
});

byId("record-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const values = formValues(event.currentTarget);
  const payload = {
    ...values,
    record_date: values.record_date ? new Date(`${values.record_date}T00:00:00Z`).toISOString() : null,
    record_data: {},
  };
  if (!payload.description) delete payload.description;
  if (!payload.record_date) delete payload.record_date;
  try {
    await request("/api/medical-records/me", { method: "POST", body: payload });
    event.currentTarget.reset();
    showMessage(appMessage, "Record saved.");
    await loadRecords();
  } catch (error) {
    showMessage(appMessage, error.message, true);
  }
});

async function changeConsent(revoke) {
  const doctorId = byId("doctor-profile-id").value.trim();
  if (!doctorId) {
    showMessage(appMessage, "Enter a doctor profile ID.", true);
    return;
  }
  try {
    const result = await request(`/api/patients/me/consents/${encodeURIComponent(doctorId)}`, {
      method: revoke ? "DELETE" : "POST",
      ...(revoke ? {} : { body: {} }),
    });
    showMessage(appMessage, `Doctor access ${result.status}.`);
  } catch (error) {
    showMessage(appMessage, error.message, true);
  }
}
byId("consent-form").addEventListener("submit", (event) => {
  event.preventDefault();
  changeConsent(false);
});
byId("revoke-consent").addEventListener("click", () => changeConsent(true));

byId("upload-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const file = new FormData(event.currentTarget).get("file");
  if (!file || !file.size) return showMessage(appMessage, "Choose a non-empty synthetic file.", true);
  showMessage(appMessage, "Extracting report…");
  byId("confirm-report").disabled = true;
  try {
    const result = await request("/api/ai/extract-report", { method: "POST", file });
    const extracted = result.draft.medical_record.record_data.extraction;
    currentDraftId = result.draft_id;
    byId("review-json").value = JSON.stringify({
      draft_id: currentDraftId,
      document_type: extracted.document_type,
      patient_name: extracted.patient_name,
      report_date: extracted.report_date,
      facility_name: extracted.facility_name,
      history_layer: "specific",
      lab_results: extracted.lab_results,
      medications: extracted.medications,
      other_fields: extracted.other_fields,
      uncertain_items: extracted.uncertain_items,
      patient_confirmed: false,
    }, null, 2);
    byId("patient-confirmed").checked = false;
    showMessage(appMessage, `Extraction ready for review. Draft expires ${new Date(result.draft_expires_at).toLocaleString()}.`);
  } catch (error) {
    showMessage(appMessage, error.message, true);
  }
});

byId("patient-confirmed").addEventListener("change", (event) => {
  byId("confirm-report").disabled = !event.currentTarget.checked || !currentDraftId;
});
byId("confirm-report").addEventListener("click", async () => {
  try {
    const review = JSON.parse(byId("review-json").value);
    review.draft_id = currentDraftId;
    review.patient_confirmed = true;
    const result = await request("/api/ai/review-report", { method: "POST", body: review });
    showMessage(appMessage, `${result.message} Record remains pending verification.`);
    byId("confirm-report").disabled = true;
    byId("patient-confirmed").checked = false;
    currentDraftId = null;
    await loadRecords();
  } catch (error) {
    showMessage(appMessage, error instanceof SyntaxError ? "Review JSON is invalid." : error.message, true);
  }
});

byId("summarize-button").addEventListener("click", async () => {
  const records = historyForAI();
  if (!records.length) return showMessage(appMessage, "Add or load at least one record before summarizing.", true);
  byId("summary-output").textContent = "Generating summary…";
  try {
    const result = await request("/api/ai/summarize-history", { method: "POST", body: { records } });
    byId("summary-output").textContent = JSON.stringify(result.summary, null, 2);
  } catch (error) {
    byId("summary-output").textContent = error.message;
  }
});

byId("assistant-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const records = historyForAI();
  if (!records.length) return showMessage(appMessage, "Add or load at least one record before asking a question.", true);
  byId("assistant-output").textContent = "Preparing response…";
  try {
    const result = await request("/api/ai/assistant", {
      method: "POST",
      body: { question: formValues(event.currentTarget).question, records },
    });
    byId("assistant-output").textContent = JSON.stringify(result.data, null, 2);
  } catch (error) {
    byId("assistant-output").textContent = error.message;
  }
});

byId("timeline-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const patientId = encodeURIComponent(formValues(event.currentTarget).patient_id);
  byId("timeline-output").textContent = "Loading timeline…";
  try {
    const result = await request(`/api/doctors/patients/${patientId}/timeline`);
    byId("timeline-output").textContent = JSON.stringify(result, null, 2);
  } catch (error) {
    byId("timeline-output").textContent = error.message;
  }
});

byId("emergency-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const token = formValues(event.currentTarget).token;
  byId("emergency-output").textContent = "Validating one-time token…";
  try {
    const result = await request("/api/emergency/access", { method: "POST", body: { token } });
    byId("emergency-output").textContent = JSON.stringify(result, null, 2);
    event.currentTarget.reset();
  } catch (error) {
    byId("emergency-output").textContent = error.message;
  }
});

if (sessionStorage.getItem("pakhealth-access-token")) {
  request("/api/auth/me").then((result) => setAuthenticated(result.user)).catch(() => setLoggedOut());
}
