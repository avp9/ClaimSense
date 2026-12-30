"use strict";
const root = document.getElementById("app");
const FILTERS = [["all", "All"], ["new", "New"], ["in_review", "In review"], ["waiting_on_docs", "Waiting on docs"],
  ["approved", "Approved"], ["rejected", "Rejected"], ["closed", "Closed"]];
const ROLES = {intake: "Claims intake", adjuster: "Claims adjuster", fraud_investigator: "Fraud investigator",
  customer_service: "Customer service", auditor: "Auditor"};
let session = JSON.parse(sessionStorage.getItem("claimsense") || "null");
let filter = "all";
let search = "";
let sort = {key: null, ascending: true};

// What each list column sorts by. A claim without a claimant name sorts after the named ones.
const COLUMNS = [
  ["claim", "Claim", (row) => row.claimant ? "0" + row.claimant : "1" + row.claim_id],  // "First Last"
  ["estimate", "Estimate", (row) => row.estimate_minor],
  ["recommendation", "Recommendation", (row) => row.recommendation],
  ["status", "Status", (row) => label(row.status)],
  ["filed", "Filed", (row) => row.claim_date],
];

function sorted(rows) {
  if (!sort.key) return rows;
  const value = COLUMNS.find(([key]) => key === sort.key)[2];
  const empty = (v) => v === null || v === undefined;
  return [...rows].sort((a, b) => {
    const x = value(a), y = value(b);
    if (empty(x) || empty(y)) return empty(x) - empty(y);  // blanks stay at the bottom either way
    const order = typeof x === "number" ? x - y : x.localeCompare(y);
    return sort.ascending ? order : -order;
  });
}

// Claim and document text is untrusted: it is only ever set as text, never as HTML.
function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (value !== null && value !== undefined) node.setAttribute(key, value);
  }
  for (const child of children.flat()) {
    if (child !== null && child !== undefined && child !== false) node.append(child);
  }
  return node;
}

const words = (text) => String(text).replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
const money = (minor) => minor === null || minor === undefined ? "Not received"
  : "$" + (minor / 100).toLocaleString("en-US", {minimumFractionDigits: 2});
const when = (value) => value ? String(value).slice(0, 16).replace("T", " ") : "—";
const label = (status) => (FILTERS.find(([key]) => key === status) || [null, words(status)])[1];
const can = (area) => session.permissions[area] !== null;

async function request(path, options = {}) {
  const headers = {...(options.headers || {})};
  if (session) headers.Authorization = "Bearer " + session.token;
  const reply = await fetch(path, {...options, headers});
  if (reply.status === 401 && session) { signOut(); throw new Error("Please sign in again."); }
  if (!reply.ok) throw new Error((await reply.json().catch(() => ({}))).message || "Request failed.");
  return reply;
}
const get = async (path) => (await request(path)).json();

function signOut() {
  session = null;
  sessionStorage.removeItem("claimsense");
  location.hash = "";
  render();
}

function showLogin() {
  const email = el("input", {type: "email", autocomplete: "username", required: ""});
  const password = el("input", {type: "password", autocomplete: "current-password", required: ""});
  const error = el("p", {class: "error", role: "alert"});
  root.replaceChildren(el("form", {class: "card login", onsubmit: async (event) => {
    event.preventDefault();
    error.textContent = "";
    try {
      const reply = await request("/api/login", {method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({email: email.value, password: password.value})});
      session = await reply.json();
      sessionStorage.setItem("claimsense", JSON.stringify(session));
      filter = "all"; search = ""; sort = {key: null, ascending: true};
      render();
    } catch (problem) { error.textContent = problem.message; }
  }},
    el("h1", null, "ClaimSense"), el("label", null, "Email", email), el("label", null, "Password", password),
    el("button", {class: "primary", type: "submit"}, "Sign in"), error));
}

function page(...content) {
  root.replaceChildren(
    el("header", null, el("strong", null, "ClaimSense"),
      el("span", {class: "muted"}, `${session.user.name} · ${ROLES[session.user.role] || session.user.role}`),
      el("button", {onclick: () => { location.hash = ""; render(); }}, "Claims"),
      session.permissions.audit === "R" ? el("button", {onclick: () => { location.hash = "#/audit"; }}, "Audit log") : null,
      session.permissions.audit === "R" ? el("button", {onclick: () => { location.hash = "#/ops"; }}, "Operations") : null,
      el("button", {onclick: signOut}, "Sign out")),
    el("main", null, ...content));
}

function table(headings, rows) {
  return el("div", {class: "scroll"}, el("table", null,
    el("thead", null, el("tr", null, headings.map((h) => typeof h === "string" ? el("th", {scope: "col"}, h) : h))),
    el("tbody", null, rows)));
}

// One form, one Idempotency-Key: sending it twice writes once.
function actionForm(title, fields, button, send) {
  const key = crypto.randomUUID();
  const error = el("p", {class: "error", role: "alert"});
  const submit = el("button", {class: "primary", type: "submit"}, button);
  return el("form", {class: "action", onsubmit: async (event) => {
    event.preventDefault();
    error.textContent = "";
    submit.disabled = true;
    try { await send(key); }
    catch (problem) { error.textContent = problem.message; submit.disabled = false; }
  }}, el("h2", null, title), el("div", {class: "fields"}, fields), submit, error);
}

const post = async (path, key, body) => (await request(path, {method: "POST",
  headers: {"Content-Type": "application/json", "Idempotency-Key": key}, body: JSON.stringify(body)})).json();
const field = (name, input) => el("label", null, el("span", null, name), input);
const input = (attrs) => el("input", {required: "", ...attrs});
const choice = (options) => el("select", null, options.map(([value, name]) => el("option", {value}, name)));
const textarea = (attrs) => el("textarea", {required: "", rows: "3", ...attrs});

// Money is read as text and turned into whole cents without floating point.
function cents(text) {
  const match = text.trim().replace(/^\$/, "").replace(/,/g, "").match(/^(\d{1,7})(\.(\d{1,2}))?$/);
  if (!match) throw new Error("Enter an amount such as 1250 or 1250.50.");
  return Number(match[1]) * 100 + Number((match[3] || "").padEnd(2, "0"));
}

async function showNewClaim() {
  const policy = input({placeholder: "POL-9000001", pattern: "POL-\\d{7}"});
  const person = {name: input({}), email: input({type: "email"}), phone: input({}), address: input({})};
  const day = input({type: "date", max: new Date().toISOString().slice(0, 10)});
  const time = el("input", {type: "time"});
  const loss = choice(["collision", "comprehensive", "theft", "glass", "weather", "other"].map((v) => [v, words(v)]));
  const place = input({});
  const damage = input({});
  const narrative = textarea({minlength: "10"});
  const injury = el("input", {type: "checkbox"});
  const witnesses = input({type: "number", min: "0", value: "0"});
  const estimate = el("input", {inputmode: "decimal", placeholder: "Leave empty if not received"});
  page(el("p", null, el("button", {onclick: () => goTo("")}, "← Back to claims")),
    el("h1", null, "Register a claim"),
    el("div", {class: "card"}, actionForm("Claim details", [
      field("Policy number", policy), field("Claimant name", person.name), field("Email", person.email),
      field("Phone", person.phone), field("Address", person.address), field("Incident date", day),
      field("Time (optional)", time), field("Loss type", loss), field("Location", place),
      field("Damage", damage), field("Witnesses", witnesses), field("Injury reported", injury),
      field("Repair estimate in dollars", estimate), field("What happened", narrative),
    ], "Register claim", async (key) => {
      const reply = await post("/api/claims", key, {
        policy_id: policy.value.trim(),
        claimant: Object.fromEntries(Object.entries(person).map(([k, v]) => [k, v.value.trim()])),
        incident: {incident_date: day.value, incident_time_local: time.value || null, loss_type: loss.value,
          location: place.value.trim(), narrative: narrative.value.trim(), damage_description: damage.value.trim(),
          injury_reported: injury.checked, witnesses: Number(witnesses.value)},
        repair_estimate_minor: estimate.value.trim() ? cents(estimate.value) : null});
      goTo("#/claim/" + reply.claim_id);
    })));
}

function actionsCard(claimId, data) {
  const forms = [];
  const open = !["approved", "rejected", "closed"].includes(data.status);
  if (data.actions.decide && open) {
    const outcome = choice([["approve", "Approve"], ["deny", "Deny"], ["flag", "Flag for follow-up"],
      ["route", "Refer for special review"]]);
    const reasoning = textarea({minlength: "5"});
    forms.push(actionForm("Record a decision", [field("Outcome", outcome), field("Reasoning", reasoning)],
      "Record decision", async (key) => {
        await post(`/api/claims/${claimId}/decision`, key, {outcome: outcome.value, reasoning: reasoning.value.trim()});
        await render();
      }));
  }
  if (data.actions.pay && data.status === "approved" && data.payable_minor > 0) {
    const amount = input({inputmode: "decimal"});
    const state = choice([["pending", "Pending"], ["paid", "Paid"]]);
    forms.push(actionForm(`Record a payment (up to ${money(data.payable_minor)})`,
      [field("Amount in dollars", amount), field("Status", state)], "Record payment", async (key) => {
        await post(`/api/claims/${claimId}/payment`, key, {amount_minor: cents(amount.value), status: state.value});
        await render();
      }));
  }
  if (data.actions.flag) {
    const flagged = data.fraud_flags.some((f) => f.status === "open");
    const reason = textarea({minlength: "5"});
    forms.push(actionForm(flagged ? "Clear the fraud flag" : "Raise a fraud flag", [field("Reason", reason)],
      flagged ? "Clear flag" : "Raise flag", async (key) => {
        await post(`/api/claims/${claimId}/fraud-flag`, key,
          {action: flagged ? "clear" : "raise", reason: reason.value.trim()});
        await render();
      }));
  }
  return forms.length ? el("section", {class: "card actions"}, forms) : null;
}

function goTo(hash) {
  if (window.location.hash === hash) render();
  else window.location.hash = hash;
}

async function showList() {
  const {items, can_register} = await get("/api/claims");
  const filters = can("fraud") ? [...FILTERS, ["fraud", "Fraud review"]] : FILTERS;
  const matches = (row, key) => key === "all" || (key === "fraud" ? row.fraud_open : row.status === key);
  const bar = el("div", {class: "toolbar"});
  const body = el("div");
  const box = el("input", {type: "search", placeholder: "Search claim or claimant…", "aria-label": "Search",
    value: search, oninput: (event) => { search = event.target.value; draw(); }});

  function heading([key, name]) {
    const active = sort.key === key;
    return el("th", {scope: "col", "aria-sort": active ? (sort.ascending ? "ascending" : "descending") : "none"},
      el("button", {class: "sort", "data-sort": key, onclick: () => {
        sort = {key, ascending: active ? !sort.ascending : true};
        draw();
        body.querySelector(`[data-sort="${key}"]`)?.focus();
      }}, name, el("span", {"aria-hidden": "true"}, active ? (sort.ascending ? " ▲" : " ▼") : " ↕")));
  }

  function draw() {
    bar.replaceChildren(...filters.map(([key, name]) => el("button", {class: key === filter ? "active" : "",
      "aria-pressed": String(key === filter), onclick: () => { filter = key; draw(); }},
      name, el("small", null, String(items.filter((row) => matches(row, key)).length)))), box);
    const term = search.trim().toLowerCase();
    const shown = items.filter((row) => matches(row, filter) &&
      `${row.claim_id} ${row.claimant || ""}`.toLowerCase().includes(term));
    body.replaceChildren(shown.length ? table([...COLUMNS.map(heading), ""],
      sorted(shown).map((row) => el("tr", {class: "claim"},
        el("td", null, el("div", null, row.claimant || row.claim_id),
          el("div", {class: "muted"}, `${row.claim_id} · ${words(row.loss_type)}`)),
        el("td", null, money(row.estimate_minor)),
        el("td", null, row.recommendation ? words(row.recommendation) : el("span", {class: "muted"}, "None yet")),
        el("td", null, el("span", {class: "pill " + row.status}, label(row.status)), " ",
          row.fraud_open ? el("span", {class: "pill fraud"}, "Fraud flag") : null),
        el("td", {class: "date"}, row.claim_date),
        el("td", null, el("button", {class: "primary", "aria-label": "Open " + row.claim_id,
          onclick: () => { location.hash = "#/claim/" + row.claim_id; }}, "Open")))))
      : el("p", {class: "muted"}, "No claims match."));
    if (document.activeElement === document.body && search) box.focus();
  }
  page(el("h1", null, session.user.role === "auditor" ? "All claims" : "My claims"),
    can_register ? el("p", null, el("button", {class: "primary", onclick: () => goTo("#/new")},
      "New claim")) : null,
    el("div", {class: "card"}, bar, body));
  draw();
}

const card = (title, ...content) => el("section", {class: "card"}, el("h2", null, title), ...content);
const locked = (title) => el("section", {class: "card locked"}, el("h2", null, title),
  el("p", null, "Your role does not have access to this."));
const facts = (pairs) => el("dl", {class: "facts"}, pairs.map(([name, value]) =>
  el("div", null, el("dt", null, name), el("dd", null, value === null || value === undefined || value === "" ? "—" : String(value)))));
const yesNo = (value) => value === null || value === undefined ? "Unknown" : value ? "Yes" : "No";

function documentBlock(claimId, doc) {
  const holder = el("div");
  if (doc.untrusted_text !== null) holder.append(el("pre", null, doc.untrusted_text));
  else holder.append(el("button", {onclick: async (event) => {
    event.target.disabled = true;
    try {
      const reply = await request(`/claims/${claimId}/documents/${doc.document_id}/content`);
      holder.replaceChildren(el("img", {class: "photo", alt: words(doc.kind),
        src: URL.createObjectURL(await reply.blob())}));
    } catch (problem) { holder.replaceChildren(el("p", {class: "error"}, problem.message)); }
  }}, "View photo"));
  return el("div", null, el("p", null, el("strong", null, words(doc.kind)), " ",
    el("span", {class: "muted"}, `${doc.document_id} · dated ${doc.document_date || "unknown"}`)), holder);
}

function recommendationCard(data) {
  const rec = data.claim.AgentRecommendedDecision;
  if (!rec) return card("AI recommendation", el("p", {class: "muted"}, "None yet."));
  if (!rec.outcome) return card("AI recommendation", el("p", null, words(rec.restricted)));
  const parts = [facts([["Suggested outcome", words(rec.outcome)], ["Confidence", words(rec.confidence)],
    ["Produced by", rec.produced_by && words(rec.produced_by)]])];
  if (rec.reasoning) parts.push(el("p", null, rec.reasoning));
  else parts.push(el("p", {class: "muted"}, "Reasoning: " + rec.restricted + "."));
  for (const clause of data.cited_clauses || []) {
    parts.push(el("p", null, el("strong", null, `${clause.clause_id} ${clause.heading}`)), el("pre", null, clause.text));
  }
  parts.push(el("p", {class: "muted"}, "A draft only. A licensed adjuster decides."));
  return card("AI recommendation", ...parts);
}

function policyCard(data) {
  if (!data.policy) return locked("Policy");
  const p = data.policy, f = data.computed_facts;
  return card("Policy", facts([["Policy", p.policy_id], ["Term", `${p.term_start} to ${p.term_end}`],
    ["Cover", (p.coverages || []).map(words).join(", ")], ["Deductible", p.deductible && money(p.deductible.amount_minor)],
    ["Vehicle value", p.vehicle_value && money(p.vehicle_value.amount_minor)],
    ["In force on incident date", yesNo(f.in_force_on_incident_date)],
    ["Claimant is a listed driver", yesNo(f.claimant_is_listed_driver)],
    ["Possible total loss", yesNo(f.possible_total_loss)]]));
}

async function showClaim(claimId) {
  const data = await get("/api/claims/" + claimId);
  const claim = data.claim, incident = claim.IncidentDetails, missing = data.computed_facts.missing_documents;
  const person = data.claimant;
  page(
    el("p", null, el("button", {onclick: () => { location.hash = ""; }}, "← Back to claims")),
    el("h1", null, claimId + " ", el("span", {class: "pill " + data.status}, label(data.status))),
    card("Claim", facts([["Filed", claim.ClaimDate], ["Incident date", incident.incident_date],
      ["Time", incident.incident_time_local], ["Loss type", words(incident.loss_type)], ["Location", incident.location],
      ["Damage", incident.damage_description], ["Injury reported", yesNo(incident.injury_reported)],
      ["Witnesses", incident.witnesses], ["Repair estimate", money(claim.RepairEstimate && claim.RepairEstimate.amount_minor)]]),
      el("p", null, incident.narrative)),
    can("pii") ? card("Claimant (personal data)", person ? facts([["Name", person.name], ["Email", person.email],
      ["Phone", person.phone], ["Address", person.address]]) : el("p", {class: "muted"}, "No record."))
      : locked("Claimant"),
    card("Documents", missing.length ? el("p", null, el("span", {class: "pill waiting_on_docs"},
      "Missing: " + missing.map(words).join(", "))) : null,
      data.documents.length ? data.documents.map((doc) => documentBlock(claimId, doc))
        : el("p", {class: "muted"}, "No documents on file.")),
    recommendationCard(data),
    actionsCard(claimId, data),
    policyCard(data),
    data.payments ? card("Payments", data.payments.length ? table(["Payment", "Amount", "Status", "Paid on"],
      data.payments.map((p) => el("tr", null, [p.payment_id, money(p.amount_minor), words(p.status), p.paid_on || "—"]
        .map((v) => el("td", null, v))))) : el("p", {class: "muted"}, "No payments.")) : locked("Payments"),
    data.fraud_flags ? card("Fraud flags", data.fraud_flags.length ? data.fraud_flags.map((f) =>
      el("p", null, el("span", {class: "pill " + (f.status === "open" ? "fraud" : "")}, words(f.status)), " ", f.reason,
        el("span", {class: "muted"}, ` — ${f.raised_by}, ${when(f.raised_at)}`)))
      : el("p", {class: "muted"}, "No flags.")) : locked("Fraud flags"),
    card("Decisions and history", claim.AdjusterDecisions.map((d) => el("p", null,
      el("strong", null, words(d.outcome)), ` by ${d.adjuster_id}, ${when(d.decided_at)}. ${d.reasoning}`)),
      table(["When", "Who", "Event"], claim.ClaimHistory.map((h) => el("tr", null,
        [when(h.occurred_at), h.actor, h.event].map((v) => el("td", null, v)))))),
    data.audit_log ? card("Audit log for this claim", auditTable(data.audit_log)) : locked("Audit log"));
}

const auditTable = (entries) => table(["When", "User", "Role", "Request", "Result"], entries.map((e) =>
  el("tr", null, [when(e.at), e.user, e.role, `${e.action} ${e.resource}`, e.result].map((v) => el("td", null, v)))));

async function showAudit() {
  const {items} = await get("/api/audit");
  page(el("h1", null, "Audit log"), card("Latest 200 requests", auditTable(items)));
}

const seconds = (ms) => ms === null ? "—" : ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1)} s`;
const percent = (share) => share === null ? "—" : `${Math.round(share * 100)}%`;

async function showOps(current) {
  const data = await get("/api/ops");
  if (current !== view) return;
  const q = data.requests, r = data.reviews, c = data.confirmations;
  const active = data.alarms.filter((a) => !a.cleared_at);
  page(el("h1", null, "Operations"),
    el("div", {class: "card " + (active.length ? "alarm" : ""), role: "status"},
      el("h2", null, active.length ? `${active.length} active alarm${active.length > 1 ? "s" : ""}` : "No active alarms"),
      active.map((a) => el("p", null, el("strong", null, words(a.name)), " — ", a.detail, " ",
        el("span", {class: "muted"}, `since ${when(a.raised_at)} UTC`)))),
    card("Services", data.services.map((s) => el("p", null,
      el("span", {class: "pill " + (s.up ? "approved" : "rejected")}, s.up ? "Up" : "Down"), " ", s.name))),
    card(`Requests, last ${q.minutes} minutes`, facts([["Requests", q.count], ["Server errors", q.server_errors],
      ["Error rate", percent(q.error_rate)], ["Median time", seconds(q.median_ms)], ["p95 time", seconds(q.p95_ms)]])),
    card("AI reviews, last 20", r.count ? [facts([["Reviews", r.count],
      ["Median time", `${seconds(r.median_ms)} (target ${seconds(data.targets.median_ms)})`],
      ["p95 time", `${seconds(r.p95_ms)} (target ${seconds(data.targets.p95_ms)})`],
      ["Input tokens", r.input_tokens], ["Output tokens", r.output_tokens], ["Redrafts", r.redrafts],
      ["Fell back to rules", r.fallbacks], ["Model", r.models.join(", ")]]),
      r.models.includes("fake-model") ? el("p", {class: "muted"},
        "Includes the fake model: these times are not evidence for the latency target.") : null]
      : el("p", {class: "muted"}, "No reviews recorded yet.")),
    card("Adjuster confirmation", c ? facts([["Confirmed", c.confirmed], ["Overridden", c.overridden],
      ["Rate", `${percent(c.rate)} (target ${percent(c.target)})`], ["Decided with no AI draft", c.no_recommendation]])
      : el("p", {class: "muted"}, "Not available while ClaimsManagement is down.")),
    card("Alarm history", data.alarms.length ? table(["Alarm", "Raised (UTC)", "Cleared (UTC)", "Detail"],
      data.alarms.map((a) => el("tr", null, [words(a.name), when(a.raised_at),
        a.cleared_at ? when(a.cleared_at) : "Active", a.detail].map((v) => el("td", null, v)))))
      : el("p", {class: "muted"}, "None.")));
  setTimeout(() => {  // refresh while the page is still the one on screen
    if (session && current === view && location.hash === "#/ops") {
      showOps(current).catch(() => render());
    }
  }, 15000);
}

let view = 0;
async function render() {
  if (!session) return showLogin();
  const current = ++view;
  const claim = location.hash.match(/^#\/claim\/(CLM-\d{4}-\d{4})$/);
  page(el("p", {class: "muted"}, "Loading…"));
  try {
    if (claim) await showClaim(claim[1]);
    else if (location.hash === "#/audit") await showAudit();
    else if (location.hash === "#/new") await showNewClaim();
    else if (location.hash === "#/ops") await showOps(current);
    else await showList();
    window.scrollTo(0, 0);
  } catch (problem) {
    if (session && current === view) page(el("p", {class: "error", role: "alert"}, problem.message));
  }
}

window.addEventListener("hashchange", render);
render();
