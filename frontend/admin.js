// Admin panel. The token lives in sessionStorage (cleared when the tab closes).
const TOKEN_KEY = "mps_admin_token";
let token = sessionStorage.getItem(TOKEN_KEY);
let me = null;
let current = null;

const $ = id => document.getElementById(id);
const say = (el, text, kind = "") => { el.textContent = text; el.className = "status " + kind; };
const call = (path, opts = {}) => api(path, { ...opts, token });

// Field types: text | textarea | number | check | select | upload
const RESOURCES = {
  news: {
    title: "News", path: "/api/admin/news",
    fields: [
      { name: "title", label: "Title", type: "text", required: true },
      { name: "summary", label: "Summary (shown on the card)", type: "textarea", rows: 3 },
      { name: "body", label: "Full article", type: "textarea", rows: 10 },
      { name: "cover_url", label: "Cover image", type: "upload", accept: ".jpg,.jpeg,.png,.webp" },
      { name: "published", label: "Published (visible on the website)", type: "check" },
    ],
    columns: [["title", "Title"], ["published", "Status", v => pill(v, "Published", "Draft")], ["created_at", "Created", fmtDate]],
  },
  media: {
    title: "Media", path: "/api/admin/media",
    fields: [
      { name: "kind", label: "Type", type: "select", options: ["photo", "video"] },
      { name: "title", label: "Title", type: "text", required: true },
      { name: "url", label: "File (or paste an https:// link)", type: "upload", accept: ".jpg,.jpeg,.png,.webp,.mp4,.webm", required: true },
      { name: "poster_url", label: "Video poster image (optional)", type: "upload", accept: ".jpg,.jpeg,.png,.webp" },
      { name: "published", label: "Published", type: "check", default: true },
    ],
    columns: [["kind", "Type"], ["title", "Title"], ["published", "Status", v => pill(v, "Published", "Hidden")]],
  },
  forms: {
    title: "Forms", path: "/api/admin/forms",
    fields: [
      { name: "title", label: "Title", type: "text", required: true },
      { name: "description", label: "Description", type: "text" },
      { name: "file_url", label: "File (PDF or Word)", type: "upload", accept: ".pdf,.docx", required: true },
      { name: "published", label: "Published", type: "check", default: true },
    ],
    columns: [["title", "Title"], ["description", "Description"], ["published", "Status", v => pill(v, "Published", "Hidden")]],
  },
  departments: {
    title: "Departments", path: "/api/admin/departments",
    fields: [
      { name: "name", label: "Name", type: "text", required: true },
      { name: "icon", label: "Icon (an emoji)", type: "text" },
      { name: "description", label: "Description", type: "textarea", rows: 4 },
      { name: "sort_order", label: "Display order (low first)", type: "number", default: 0 },
    ],
    columns: [["sort_order", "Order"], ["icon", ""], ["name", "Name"]],
  },
  services: {
    title: "Services", path: "/api/admin/services",
    fields: [
      { name: "name", label: "Name", type: "text", required: true },
      { name: "icon", label: "Icon (an emoji)", type: "text" },
      { name: "description", label: "Description", type: "textarea", rows: 4 },
      { name: "sort_order", label: "Display order (low first)", type: "number", default: 0 },
      { name: "is_active", label: "Active (accepting requests)", type: "check", default: true },
    ],
    columns: [["sort_order", "Order"], ["icon", ""], ["name", "Name"], ["is_active", "Status", v => pill(v, "Active", "Off")]],
  },
};

const pill = (v, on, off) => h("span", { class: "pill" + (v ? " on" : "") }, v ? on : off);

// ---------- auth ----------
$("loginForm").addEventListener("submit", async e => {
  e.preventDefault();
  const st = $("loginStatus"), btn = e.target.querySelector("button");
  btn.disabled = true; say(st, "Signing in…");
  try {
    const body = new URLSearchParams(new FormData(e.target));
    const res = await fetch(API_BASE + "/api/auth/login", { method: "POST", body });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(res.status === 429 ? "Too many attempts. Wait a few minutes." : (data.detail || "Login failed"));
    token = data.access_token;
    sessionStorage.setItem(TOKEN_KEY, token);
    e.target.reset(); say(st, "");
    await start();
  } catch (err) { say(st, err.message, "error"); }
  finally { btn.disabled = false; }
});

function logout(msg) {
  token = null; me = null; sessionStorage.removeItem(TOKEN_KEY);
  $("appView").hidden = true; $("loginView").hidden = false;
  say($("loginStatus"), msg || "");
}
$("logoutBtn").addEventListener("click", () => logout());

async function start() {
  try { me = await call("/api/auth/me"); } catch (_) { return logout(); }
  $("loginView").hidden = true; $("appView").hidden = false;
  $("whoami").textContent = `${me.full_name || me.email} (${me.role})`;
  buildTabs();
  show("messages");
}

// ---------- navigation ----------
function buildTabs() {
  const tabs = [["messages", "Messages"], ["requests", "Service requests"],
    ...Object.entries(RESOURCES).map(([k, v]) => [k, v.title])];
  if (me.role === "admin") tabs.push(["users", "Users"]);
  $("tabs").replaceChildren(...tabs.map(([key, label]) =>
    h("button", { type: "button", "data-key": key, onclick: () => show(key) }, label)));
}

async function show(key) {
  current = key;
  document.querySelectorAll("#tabs button").forEach(b => b.classList.toggle("active", b.dataset.key === key));
  $("editor").hidden = true; $("editor").replaceChildren();
  say($("viewStatus"), "");
  $("view").replaceChildren(h("p", { class: "empty" }, "Loading…"));
  const label = document.querySelector(`#tabs button[data-key="${key}"]`).textContent;
  $("viewTitle").textContent = label;
  const canCreate = RESOURCES[key] || key === "users";
  $("newBtn").hidden = !canCreate;
  $("newBtn").onclick = () => key === "users" ? userForm() : openEditor(key);
  try {
    if (key === "messages") await viewMessages();
    else if (key === "requests") await viewRequests();
    else if (key === "users") await viewUsers();
    else await viewResource(key);
  } catch (err) { handleError(err); }
}

function handleError(err) {
  if (err.status === 401) return logout("Session expired. Please sign in again.");
  say($("viewStatus"), err.message, "error");
}

const table = (headers, rows) => rows.length
  ? h("table", {}, h("thead", {}, h("tr", {}, headers.map(t => h("th", {}, t)))), h("tbody", {}, rows))
  : h("p", { class: "empty" }, "Nothing here yet.");

// ---------- generic resources ----------
async function viewResource(key) {
  const r = RESOURCES[key];
  const items = await call(r.path);
  const rows = items.map(item => h("tr", {},
    r.columns.map(([f, , fmt]) => h("td", {}, fmt ? fmt(item[f]) : String(item[f] ?? ""))),
    h("td", {}, h("div", { class: "row-actions" },
      h("button", { class: "btn small light", type: "button", onclick: () => openEditor(key, item) }, "Edit"),
      h("button", { class: "btn small danger", type: "button", onclick: () => remove(key, item) }, "Delete")))));
  $("view").replaceChildren(table([...r.columns.map(c => c[1]), ""], rows));
}

async function remove(key, item) {
  const name = item.title || item.name || "this item";
  if (!confirm(`Delete "${name}"? This cannot be undone.`)) return;
  try { await call(`${RESOURCES[key].path}/${item.id}`, { method: "DELETE" }); await show(key); }
  catch (err) { handleError(err); }
}

function openEditor(key, item) {
  const r = RESOURCES[key];
  const form = h("form", { class: "card", novalidate: true });
  const inputs = {};

  r.fields.forEach(f => {
    const val = item ? item[f.name] : f.default;
    let input;
    if (f.type === "textarea") input = h("textarea", { rows: f.rows || 4 }, val ?? "");
    else if (f.type === "select") input = h("select", {}, f.options.map(o => h("option", { value: o, selected: o === val }, o)));
    else if (f.type === "check") input = h("input", { type: "checkbox", checked: !!val });
    else if (f.type === "number") input = h("input", { type: "number", value: val ?? 0 });
    else input = h("input", { type: "text", value: val ?? "" });
    if (f.required) input.required = true;
    inputs[f.name] = input;

    if (f.type === "check") return form.append(h("label", { class: "check" }, input, f.label));
    if (f.type === "upload") {
      const btn = h("button", { class: "btn small light", type: "button" }, "Upload file");
      const file = h("input", { type: "file", accept: f.accept, hidden: true });
      btn.onclick = () => file.click();
      file.onchange = async () => {
        if (!file.files[0]) return;
        const fd = new FormData(); fd.append("file", file.files[0]);
        btn.disabled = true; btn.textContent = "Uploading…";
        try { input.value = (await call("/api/admin/upload", { method: "POST", form: fd })).url; btn.textContent = "Uploaded ✓"; }
        catch (err) { btn.textContent = "Upload file"; say(status, err.message, "error"); }
        finally { btn.disabled = false; file.value = ""; }
      };
      return form.append(h("label", {}, f.label, h("div", { class: "upload-row" }, input, btn, file)));
    }
    form.append(h("label", {}, f.label, input));
  });

  const status = h("p", { class: "status", role: "status" });
  form.append(h("div", { class: "actions" },
    h("button", { class: "btn", type: "submit" }, item ? "Save changes" : "Create"),
    h("button", { class: "btn light", type: "button", onclick: () => { $("editor").hidden = true; } }, "Cancel")), status);

  form.addEventListener("submit", async e => {
    e.preventDefault();
    if (!form.reportValidity()) return;
    const body = {};
    r.fields.forEach(f => {
      const el = inputs[f.name];
      body[f.name] = f.type === "check" ? el.checked : f.type === "number" ? Number(el.value || 0) : el.value.trim();
    });
    try {
      await call(item ? `${r.path}/${item.id}` : r.path, { method: item ? "PUT" : "POST", body });
      await show(key);
    } catch (err) { err.status === 401 ? handleError(err) : say(status, err.message, "error"); }
  });

  $("editor").replaceChildren(h("h3", {}, (item ? "Edit " : "New ") + r.title.toLowerCase()), form);
  $("editor").hidden = false;
  $("editor").scrollIntoView({ behavior: "smooth", block: "start" });
}

// ---------- inbox ----------
async function viewMessages() {
  const items = await call("/api/admin/messages");
  const rows = items.map(m => {
    const body = h("div", { class: "msg-body", hidden: true }, m.message);
    const toggle = h("button", { class: "btn small light", type: "button" }, "Open");
    const tr = h("tr", { class: m.is_read ? "" : "unread" },
      h("td", {}, h("div", {}, m.subject), body,
        h("div", {}, h("a", { href: "mailto:" + m.email }, m.email), m.phone ? " · " + m.phone : "")),
      h("td", {}, m.name), h("td", { class: "num" }, fmtDate(m.created_at)),
      h("td", {}, h("div", { class: "row-actions" }, toggle,
        h("button", { class: "btn small light", type: "button", onclick: async () => {
          try { await call(`/api/admin/messages/${m.id}/read?read=${!m.is_read}`, { method: "PATCH" }); await show("messages"); } catch (e) { handleError(e); }
        } }, m.is_read ? "Mark unread" : "Mark read"),
        h("button", { class: "btn small danger", type: "button", onclick: async () => {
          if (!confirm("Delete this message?")) return;
          try { await call(`/api/admin/messages/${m.id}`, { method: "DELETE" }); await show("messages"); } catch (e) { handleError(e); }
        } }, "Delete"))));
    toggle.onclick = async () => {
      body.hidden = !body.hidden; toggle.textContent = body.hidden ? "Open" : "Close";
      if (!body.hidden && !m.is_read) {
        try { await call(`/api/admin/messages/${m.id}/read`, { method: "PATCH" }); m.is_read = true; tr.classList.remove("unread"); } catch (_) { /* non-fatal */ }
      }
    };
    return tr;
  });
  $("view").replaceChildren(table(["Message", "From", "Date", ""], rows));
}

// ---------- service requests ----------
async function viewRequests() {
  const [items, services] = await Promise.all([call("/api/admin/service-requests"), call("/api/admin/services")]);
  const names = Object.fromEntries(services.map(s => [s.id, s.name]));
  const rows = items.map(r => {
    const sel = h("select", {}, ["new", "in_progress", "done", "rejected"].map(s => h("option", { value: s, selected: s === r.status }, s.replace("_", " "))));
    sel.onchange = async () => {
      try { await call(`/api/admin/service-requests/${r.id}/status`, { method: "PATCH", body: { status: sel.value } }); say($("viewStatus"), `${r.reference} updated`, "ok"); }
      catch (e) { handleError(e); }
    };
    return h("tr", {},
      h("td", { class: "num" }, r.reference), h("td", {}, names[r.service_id] || "—"),
      h("td", {}, h("div", {}, r.name), h("a", { href: "mailto:" + r.email }, r.email), r.phone ? h("div", {}, r.phone) : null),
      h("td", {}, h("div", { class: "msg-body" }, r.details)),
      h("td", { class: "num" }, fmtDate(r.created_at)), h("td", {}, sel));
  });
  $("view").replaceChildren(table(["Reference", "Service", "From", "Details", "Date", "Status"], rows));
}

// ---------- users (admin only) ----------
async function viewUsers() {
  const items = await call("/api/admin/users");
  const rows = items.map(u => h("tr", {},
    h("td", {}, u.email), h("td", {}, u.full_name), h("td", {}, u.role),
    h("td", {}, pill(u.is_active, "Active", "Disabled")),
    h("td", {}, u.id === me.id ? "" : h("button", { class: "btn small light", type: "button", onclick: async () => {
      try { await call(`/api/admin/users/${u.id}/active?active=${!u.is_active}`, { method: "PATCH" }); await show("users"); } catch (e) { handleError(e); }
    } }, u.is_active ? "Disable" : "Enable"))));
  $("view").replaceChildren(table(["Email", "Name", "Role", "Status", ""], rows));
}

function userForm() {
  const status = h("p", { class: "status", role: "status" });
  const form = h("form", { class: "card", novalidate: true },
    h("label", {}, "Email", h("input", { name: "email", type: "email", required: true })),
    h("label", {}, "Full name", h("input", { name: "full_name" })),
    h("label", {}, "Password (min 10 characters)", h("input", { name: "password", type: "password", required: true, minlength: 10, maxlength: 72, autocomplete: "new-password" })),
    h("label", {}, "Role", h("select", { name: "role" }, h("option", { value: "editor" }, "editor (content only)"), h("option", { value: "admin" }, "admin (content + users)"))),
    h("div", { class: "actions" }, h("button", { class: "btn", type: "submit" }, "Create user"),
      h("button", { class: "btn light", type: "button", onclick: () => { $("editor").hidden = true; } }, "Cancel")), status);
  form.addEventListener("submit", async e => {
    e.preventDefault();
    if (!form.reportValidity()) return;
    try { await call("/api/admin/users", { method: "POST", body: Object.fromEntries(new FormData(form)) }); await show("users"); }
    catch (err) { err.status === 401 ? handleError(err) : say(status, err.message, "error"); }
  });
  $("editor").replaceChildren(h("h3", {}, "New user"), form);
  $("editor").hidden = false;
}

if (token) start();
