// ---------- Reveal sections on scroll ----------
const reveal = new IntersectionObserver(entries => {
  entries.forEach(entry => {
    if (entry.isIntersecting) {
      entry.target.classList.add("visible");
      reveal.unobserve(entry.target);
    }
  });
}, { threshold: 0.1 });
document.querySelectorAll(".section").forEach(sec => reveal.observe(sec));

// ---------- Smooth scroll (guarded: a missing target must never throw) ----------
document.querySelectorAll("a[href^='#']").forEach(link => {
  link.addEventListener("click", e => {
    const target = document.querySelector(link.getAttribute("href"));
    if (!target) return;
    e.preventDefault();
    target.scrollIntoView({ behavior: "smooth" });
  });
});

// ---------- Mobile menu ----------
const menuToggle = document.getElementById("menuToggle");
const navLinks = document.getElementById("navLinks");
function setMenu(open) {
  navLinks.classList.toggle("open", open);
  menuToggle.setAttribute("aria-expanded", String(open));
}
menuToggle.addEventListener("click", () => setMenu(!navLinks.classList.contains("open")));
navLinks.querySelectorAll("a").forEach(a => a.addEventListener("click", () => setMenu(false)));

// ---------- Modal ----------
const modal = document.getElementById("modal");
const modalBody = document.getElementById("modalBody");
modal.querySelector(".modal-close").addEventListener("click", () => modal.close());
modal.addEventListener("click", e => { if (e.target === modal) modal.close(); });   // click on backdrop
function openModal(...nodes) { modalBody.replaceChildren(...nodes); modal.showModal(); }

// ---------- Rendering ----------
const $ = id => document.getElementById(id);
const empty = text => h("p", { class: "empty" }, text);
const failed = () => empty("Could not load this content. Please try again later.");

function setStat(name, n) {
  const el = document.querySelector(`[data-stat="${name}"]`);
  if (el) el.textContent = n;
}

async function load(path, container, render, stat) {
  try {
    const items = await api(path);
    if (stat) setStat(stat, items.length);
    container.replaceChildren(...(items.length ? items.map(render) : [empty("Nothing published yet.")]));
  } catch (_) {
    container.replaceChildren(failed());
  }
}

const deptCard = d => h("div", { class: "dept-card" },
  h("div", { class: "dept-icon" }, d.icon), h("h3", {}, d.name), h("p", {}, d.description));

const serviceCard = s => h("div", { class: "dept-card" },
  h("div", { class: "dept-icon" }, s.icon), h("h3", {}, s.name), h("p", {}, s.description),
  h("button", { class: "btn-small", type: "button", onclick: () => openServiceForm(s) }, "Submit a request"));

const formItem = f => h("li", {},
  h("a", { href: safeUrl(f.file_url), download: true, rel: "noopener" }, "⬇ ", f.title),
  f.description ? h("span", {}, " – " + f.description) : null);

function newsCard(n) {
  const cover = safeUrl(n.cover_url);
  return h("article", { class: "news-card" },
    cover ? h("img", { src: cover, alt: "", loading: "lazy" }) : null,
    h("div", { class: "news-body" },
      h("time", { datetime: n.created_at }, fmtDate(n.created_at)),
      h("h3", {}, n.title),
      h("p", {}, n.summary),
      h("button", { class: "btn-small", type: "button", onclick: () => openNews(n) }, "Read more")));
}

function openNews(n) {
  const cover = safeUrl(n.cover_url);
  openModal(
    cover ? h("img", { class: "modal-cover", src: cover, alt: "" }) : null,
    h("time", { datetime: n.created_at }, fmtDate(n.created_at)),
    h("h3", {}, n.title),
    h("div", { class: "prewrap" }, n.body || n.summary));
}

function videoCard(m) {
  const src = safeUrl(m.url);
  return h("div", { class: "video-card" },
    src ? h("video", { controls: true, preload: "metadata", poster: safeUrl(m.poster_url) || false },
      h("source", { src })) : null,
    h("span", {}, m.title));
}

const photo = m => {
  const src = safeUrl(m.url);
  return src ? h("img", { src, alt: m.title, loading: "lazy" }) : h("span");
};

// ---------- Service request form ----------
function openServiceForm(service) {
  const status = h("p", { class: "form-status", role: "status", "aria-live": "polite" });
  const form = h("form", { class: "form-card plain", novalidate: true },
    h("h3", {}, service.name),
    h("label", {}, "Full name", h("input", { name: "name", required: true, minlength: 2, maxlength: 120 })),
    h("label", {}, "Email", h("input", { name: "email", type: "email", required: true, maxlength: 255 })),
    h("label", {}, "Phone (optional)", h("input", { name: "phone", maxlength: 40 })),
    h("label", {}, "Request details", h("textarea", { name: "details", rows: 5, required: true, minlength: 10, maxlength: 5000 })),
    h("button", { class: "btn-primary", type: "submit" }, "Submit request"),
    status);

  form.addEventListener("submit", async e => {
    e.preventDefault();
    if (!form.reportValidity()) return;
    const btn = form.querySelector("button");
    btn.disabled = true; status.className = "form-status"; status.textContent = "Sending…";
    try {
      const data = Object.fromEntries(new FormData(form));
      const res = await api("/api/service-requests", { method: "POST", body: { ...data, service_id: service.id } });
      form.replaceChildren(h("h3", {}, "Request received"),
        h("p", {}, "Your reference number is ", h("strong", {}, res.reference), ". Please keep it for follow-up."));
    } catch (err) {
      status.className = "form-status error"; status.textContent = err.status === 429
        ? "Too many requests. Please wait a few minutes and try again." : err.message;
      btn.disabled = false;
    }
  });
  openModal(form);
}

// ---------- Contact form ----------
const contactForm = $("contactForm");
contactForm.addEventListener("submit", async e => {
  e.preventDefault();
  const status = contactForm.querySelector(".form-status");
  if (!contactForm.reportValidity()) return;
  const btn = contactForm.querySelector("button");
  btn.disabled = true; status.className = "form-status"; status.textContent = "Sending…";
  try {
    const res = await api("/api/contact", { method: "POST", body: Object.fromEntries(new FormData(contactForm)) });
    contactForm.reset();
    status.className = "form-status ok"; status.textContent = res.message;
  } catch (err) {
    status.className = "form-status error";
    status.textContent = err.status === 429 ? "Too many messages. Please wait a few minutes and try again." : err.message;
  } finally { btn.disabled = false; }
});

// ---------- Load everything ----------
load("/api/departments", $("deptGrid"), deptCard, "departments");
load("/api/services", $("serviceGrid"), serviceCard, "services");
load("/api/forms", $("formList"), formItem, "forms");
load("/api/news", $("newsGrid"), newsCard, "news");
load("/api/media?kind=video", $("videoGrid"), videoCard);
load("/api/media?kind=photo", $("galleryGrid"), photo);
