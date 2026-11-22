// Shared helpers for the public site and the admin panel.
// Set window.API_BASE before this script if the API lives on another origin.
const API_BASE = window.API_BASE || "";

async function api(path, { method = "GET", body, token, form } = {}) {
  const headers = {};
  if (token) headers.Authorization = "Bearer " + token;
  let payload;
  if (form) payload = form;                       // FormData: browser sets the boundary
  else if (body !== undefined) { headers["Content-Type"] = "application/json"; payload = JSON.stringify(body); }

  const res = await fetch(API_BASE + path, { method, headers, body: payload });
  if (res.status === 204) return null;
  let data = null;
  try { data = await res.json(); } catch (_) { /* non-JSON error body */ }
  if (!res.ok) {
    const err = new Error(formatError(data) || res.statusText || "Request failed");
    err.status = res.status;
    throw err;
  }
  return data;
}

function formatError(data) {
  if (!data || !data.detail) return "";
  if (typeof data.detail === "string") return data.detail;
  if (Array.isArray(data.detail)) {                // FastAPI validation errors
    return data.detail.map(d => `${(d.loc || []).slice(1).join(".")}: ${d.msg}`).join("; ");
  }
  return "";
}

// Build DOM safely: text goes through textContent, never innerHTML.
function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === false || v == null) continue;
    if (k === "class") el.className = v;
    else if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children.flat()) {
    if (c == null || c === false) continue;
    el.append(c.nodeType ? c : document.createTextNode(String(c)));
  }
  return el;
}

// Only allow same-site upload paths and https links; blocks javascript:, data: etc.
function safeUrl(u) {
  if (typeof u !== "string") return "";
  if (u.startsWith("/uploads/")) return API_BASE + u;
  try { const p = new URL(u); return p.protocol === "https:" ? p.href : ""; } catch (_) { return ""; }
}

function fmtDate(iso) {
  return new Date(iso).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}
