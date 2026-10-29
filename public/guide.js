// Boston Guide (guide.html): places list + map, filters, accounts (log in, profile, saved places), add form.

const CATEGORIES = ["restaurant", "cafe", "dessert", "bar", "museum", "attraction", "park",
  "photo-spot", "historic-site", "shopping", "entertainment", "activity"];

let places = [];
let me = null;      // logged-in profile {username, created, saved, added}, or null
const markers = {}; // place id -> Leaflet marker

const $ = (id) => document.getElementById(id);
const map = L.map("map", { zoomControl: false }).setView([42.355, -71.065], 13);
L.control.zoom({ position: "bottomright" }).addTo(map);

const BOOKMARK = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"
  stroke-linejoin="round" aria-hidden="true"><path d="M6 3h12v18l-6-4.5L6 21z"/></svg>`;
const MARKER_STYLE = { radius: 7, color: "#ffffff", weight: 2, fillColor: "#7a2a22", fillOpacity: 0.95 };
L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 19,
  attribution: "&copy; OpenStreetMap contributors",
}).addTo(map);

// ---------- helpers ----------

// Escape user-entered text before putting it in HTML
function esc(text) {
  const div = document.createElement("div");
  div.textContent = text ?? "";
  return div.innerHTML;
}

function label(slug) {
  return slug.replace(/-/g, " ").replace(/^\w/, (c) => c.toUpperCase());
}

async function api(method, url, body) {
  const res = await fetch(url, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  return { ok: res.ok, status: res.status, data };
}

const isSaved = (id) => !!me && me.saved.includes(id);
const placeById = (id) => places.find((p) => p.id === id);

function setOptions(select, values, firstLabel) {
  const current = select.value;
  select.innerHTML = (firstLabel ? `<option value="">${esc(firstLabel)}</option>` : "") +
    values.map((v) => `<option value="${esc(v)}">${esc(label(v))}</option>`).join("");
  select.value = current;
}

// ---------- rendering ----------

function filtered() {
  const q = $("search").value.trim().toLowerCase();
  const cat = $("category").value, area = $("area").value, price = $("price").value;
  const savedOnly = $("saved-only").checked;
  return places.filter((p) =>
    (!cat || p.category === cat) &&
    (!area || p.area === area) &&
    (!price || p.price === price) &&
    (!savedOnly || isSaved(p.id)) &&
    (!q || [p.name, p.description, p.area, ...(p.tags || [])].join(" ").toLowerCase().includes(q))
  );
}

function saveButton(p, extraClass = "save-btn") {
  const saved = isSaved(p.id);
  return `<button type="button" class="${extraClass}${saved ? " saved" : ""}" data-save="${esc(p.id)}"
    aria-label="${saved ? "Remove" : "Save"} ${esc(p.name)}" title="${saved ? "Saved" : "Save"}">${BOOKMARK}</button>`;
}

function popupHtml(p) {
  const site = p.website ? `<br><a href="${esc(p.website)}" target="_blank" rel="noopener">Website</a>` : "";
  const saved = isSaved(p.id);
  return `<strong>${esc(p.name)}</strong>${esc(p.address || p.area)}${site}<br>
    <button type="button" class="btn btn-outline popup-save" data-save="${esc(p.id)}">${saved ? "Saved" : "Save"}</button>`;
}

function render() {
  const shown = filtered();
  $("count").textContent = `${shown.length} of ${places.length} places`;

  $("list").innerHTML = shown.map((p) => `
    <li class="card" tabindex="0" data-id="${esc(p.id)}">
      ${saveButton(p)}
      <h3>${esc(p.name)}</h3>
      <p class="meta"><span class="cat">${esc(label(p.category))}</span> · ${esc(p.area)} · ${esc(p.price === "free" ? "Free" : p.price)}</p>
      ${p.description ? `<p class="desc">${esc(p.description)}</p>` : ""}
      <div class="card-foot">
        ${(p.tags || []).map((t) => `<span class="tag">${esc(label(t))}</span>`).join("")}
        ${p.verified ? "" : `<span class="status">Unverified</span>`}
      </div>
      ${p.added_by ? `<div class="added-by">Contributed by @${esc(p.added_by)}</div>` : ""}
    </li>`).join("");

  const shownIds = new Set(shown.map((p) => p.id));
  for (const [id, marker] of Object.entries(markers)) {
    marker.setPopupContent(popupHtml(placeById(id)));
    if (shownIds.has(id)) marker.addTo(map);
    else marker.remove();
  }
}

function renderHeader() {
  $("logged-out").hidden = !!me;
  $("logged-in").hidden = !me;
  if (me) $("profile-btn").textContent = `@${me.username}`;
}

function renderProfile() {
  if (!me) return;
  $("profile-name").textContent = me.username;
  $("profile-avatar").textContent = me.username[0].toUpperCase();
  const since = new Date(me.created + "T12:00:00").toLocaleDateString("en-US", { month: "long", year: "numeric" });
  $("profile-since").textContent = `Member since ${since}`;
  const list = (ids, emptyText) => ids.length
    ? ids.map((id) => placeById(id)).filter(Boolean)
        .map((p) => `<li><button type="button" data-goto="${esc(p.id)}">${esc(p.name)}</button><span>${esc(p.area)}</span></li>`).join("")
    : `<li class="empty">${esc(emptyText)}</li>`;
  $("profile-saved").innerHTML = list(me.saved, "No saved places yet. Use the bookmark icon on any place.");
  $("profile-added").innerHTML = list(me.added, "You haven't added any places yet.");
}

function focusPlace(id) {
  const marker = markers[id];
  if (!marker) return;
  if (!map.hasLayer(marker)) marker.addTo(map);
  map.setView(marker.getLatLng(), 16);
  marker.openPopup();
}

// ---------- data loading ----------

async function loadPlaces() {
  const { data } = await api("GET", "/api/places");
  places = data;
  for (const key of Object.keys(markers)) { markers[key].remove(); delete markers[key]; }
  for (const p of places) markers[p.id] = L.circleMarker([p.lat, p.lng], MARKER_STYLE).bindPopup(popupHtml(p));
  setOptions($("category"), [...new Set(places.map((p) => p.category))].sort(), "All categories");
  const areaSelect = $("area"), currentArea = areaSelect.value;
  areaSelect.innerHTML = `<option value="">All areas</option>` +
    [...new Set(places.map((p) => p.area))].sort().map((a) => `<option>${esc(a)}</option>`).join("");
  areaSelect.value = currentArea;
  render();
}

async function loadMe() {
  const { ok, data } = await api("GET", "/api/me");
  me = ok ? data : null;
  renderHeader();
  render();
}

// ---------- accounts ----------

const authDialog = $("auth-dialog"), authForm = $("auth-form");
let authMode = "login";
let afterLogin = null; // action to retry once the user logs in

function setAuthMode(mode) {
  authMode = mode;
  for (const tab of authDialog.querySelectorAll(".tab")) tab.classList.toggle("active", tab.dataset.mode === mode);
  $("auth-submit").textContent = mode === "login" ? "Sign in" : "Create account";
  $("auth-hint").hidden = mode === "login";
  authForm.password.autocomplete = mode === "login" ? "current-password" : "new-password";
  $("auth-errors").textContent = "";
}

function openLogin(then = null) {
  afterLogin = then;
  authForm.reset();
  setAuthMode("login");
  authDialog.showModal();
}

authDialog.querySelector(".tabs").addEventListener("click", (e) => {
  if (e.target.dataset.mode) setAuthMode(e.target.dataset.mode);
});

authForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const body = { username: authForm.username.value, password: authForm.password.value };
  const { ok, data } = await api("POST", `/api/${authMode}`, body);
  if (!ok) {
    $("auth-errors").textContent = (data.errors || ["Something went wrong"]).join(". ");
    return;
  }
  me = data;
  authForm.reset();
  authDialog.close();
  renderHeader();
  render();
  if (afterLogin) { const fn = afterLogin; afterLogin = null; fn(); }
});

$("login-btn").addEventListener("click", () => openLogin());
$("logout-btn").addEventListener("click", async () => {
  await api("POST", "/api/logout");
  me = null;
  $("saved-only").checked = false;
  renderHeader();
  render();
});
$("profile-btn").addEventListener("click", () => { renderProfile(); $("profile-dialog").showModal(); });

$("profile-dialog").addEventListener("click", (e) => {
  const id = e.target.dataset.goto;
  if (id) { $("profile-dialog").close(); focusPlace(id); }
});

async function toggleSave(id) {
  if (!me) { openLogin(() => toggleSave(id)); return; }
  const { ok, status, data } = isSaved(id)
    ? await api("DELETE", `/api/me/saved/${encodeURIComponent(id)}`)
    : await api("POST", "/api/me/saved", { id });
  if (ok) me = data;
  else if (status === 401) { me = null; renderHeader(); openLogin(() => toggleSave(id)); }
  render();
}

// Save buttons live in cards and map popups, so listen on the whole page
document.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-save]");
  if (btn) { e.stopPropagation(); toggleSave(btn.dataset.save); return; }
  if (e.target.closest("[data-close]")) e.target.closest("dialog").close();
}, true);

// ---------- filters & list ----------

for (const id of ["search", "category", "area", "price", "saved-only"]) {
  $(id).addEventListener("input", render);
}
$("saved-only").addEventListener("change", () => {
  if ($("saved-only").checked && !me) { $("saved-only").checked = false; openLogin(); }
});

$("list").addEventListener("click", (e) => {
  const card = e.target.closest(".card");
  if (card) focusPlace(card.dataset.id);
});
$("list").addEventListener("keydown", (e) => {
  const card = e.target.closest(".card");
  if (card && e.key === "Enter" && e.target === card) focusPlace(card.dataset.id);
});

// ---------- add a place ----------

const addDialog = $("add-dialog"), addForm = $("add-form");
setOptions(addForm.category, CATEGORIES);

function openAdd() {
  if (!me) { openLogin(openAdd); return; }
  $("form-errors").textContent = "";
  addDialog.showModal();
}
$("add-btn").addEventListener("click", openAdd);

// Click the map to drop coordinates into the form
map.on("click", (e) => {
  addForm.lat.value = e.latlng.lat.toFixed(5);
  addForm.lng.value = e.latlng.lng.toFixed(5);
  if (!addDialog.open) openAdd();
});

addForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const data = Object.fromEntries(new FormData(addForm));
  data.tags = data.tags.split(",").map((t) => t.trim().toLowerCase().replace(/\s+/g, "-")).filter(Boolean);
  data.website = data.website || null;
  data.address = data.address || null;

  const res = await api("POST", "/api/places", data);
  if (!res.ok) {
    if (res.status === 401) { me = null; renderHeader(); addDialog.close(); openLogin(openAdd); return; }
    $("form-errors").textContent = res.data.errors.join(". ");
    return;
  }
  addForm.reset();
  addDialog.close();
  await loadPlaces();
  await loadMe();
  focusPlace(res.data.id);
});

loadPlaces().then(loadMe);
