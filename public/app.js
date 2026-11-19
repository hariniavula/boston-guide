// Boston Last Call front end: upcoming end-of-day deals on a list + map, customer reservations,
// and the store owner's dashboard (set up store, post deals, check off pickups).

const STORE_TYPES = ["grocery", "cafe-bakery", "restaurant"];
const TYPE_LABELS = { grocery: "Grocery", "cafe-bakery": "Cafe & bakery", restaurant: "Restaurant" };
const TYPE_COLORS = { grocery: "#3f7d4e", "cafe-bakery": "#b07a2a", restaurant: "#7a2a22" };
const MAX_PER_ORDER = 5;
const TYPE_EMOJI = { grocery: "🧺", "cafe-bakery": "🥐", restaurant: "🍜" };
// First keyword found in the item name picks the emoji shown when there's no photo
const ITEM_EMOJI = [
  [/cannoli|pastr|danish|croissant/i, "🥐"], [/muffin|cupcake/i, "🧁"], [/donut|doughnut/i, "🍩"],
  [/cookie/i, "🍪"], [/cake|pie|tart/i, "🍰"], [/bread|loaf|bagel|sourdough|baguette/i, "🍞"],
  [/banana/i, "🍌"], [/apple/i, "🍎"], [/berr/i, "🫐"], [/produce|veg|salad|greens/i, "🥗"],
  [/skewer|kebab/i, "🍢"], [/flatbread|rou jia mo/i, "🫓"], [/sushi|kimbap|maki|california roll|tuna roll|salmon avocado/i, "🍣"], [/arancini/i, "🍙"],
  [/japchae/i, "🍜"], [/sticky bun/i, "🥐"], [/dumpling/i, "🥟"], [/noodle|ramen|lo mein/i, "🍜"], [/rice/i, "🍚"],
  [/pizza|slice/i, "🍕"], [/taco|burrito/i, "🌮"], [/sandwich|sub|wrap/i, "🥪"], [/soup|chowder/i, "🥣"],
  [/mac|pasta/i, "🍝"], [/chicken|wing/i, "🍗"], [/coffee|brew|latte/i, "☕"], [/milk|yogurt|dairy/i, "🥛"],
  [/cheese/i, "🧀"], [/flower|bouquet/i, "💐"], [/surprise|mystery|bag|box/i, "🎁"],
];
const itemEmoji = (d, s) => (ITEM_EMOJI.find(([re]) => re.test(d.name)) || [, TYPE_EMOJI[s.type]])[1];

let stores = [];
let deals = [];     // live deals with items left (from /api/market)
let me = null;      // logged-in profile (+ store/deals/orders for owners, orders for customers), or null
const markers = {}; // store id -> Leaflet marker

const $ = (id) => document.getElementById(id);
const map = L.map("map", { zoomControl: false }).setView([42.355, -71.065], 13);
L.control.zoom({ position: "bottomright" }).addTo(map);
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
  if (TYPE_LABELS[slug]) return TYPE_LABELS[slug];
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

const money = (n) => `$${Number(n).toFixed(2)}`;
const percentOff = (d) => Math.round((1 - d.price / d.original_price) * 100);
const storeById = (id) => stores.find((s) => s.id === id);
const isOwner = () => me?.role === "owner";

// "19:30" -> "7:30 PM"
function clock(hhmm) {
  const [h, m] = hhmm.split(":").map(Number);
  return `${(h % 12) || 12}:${String(m).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`;
}
const window_ = (x) => `${clock(x.pickup_start)}–${clock(x.pickup_end)}`;

// Compact versions for cards: "3–5 PM", "8:30–10 PM", "$14"
function shortWindow(x) {
  const part = (hhmm) => { const [h, m] = hhmm.split(":").map(Number); return [`${(h % 12) || 12}${m ? `:${String(m).padStart(2, "0")}` : ""}`, h < 12 ? "AM" : "PM"]; };
  const [a, am] = part(x.pickup_start), [b, bm] = part(x.pickup_end);
  return am === bm ? `${a}–${b} ${bm}` : `${a} ${am}–${b} ${bm}`;
}
const shortMoney = (n) => Number(n) % 1 ? money(n) : `$${Number(n)}`;

// Pickup days: "YYYY-MM-DD" in local time
const isoDay = (offset = 0) => { const d = new Date(); d.setDate(d.getDate() + offset); return d.toLocaleDateString("en-CA"); };
const isToday = (x) => x.pickup_date === isoDay(0);
function dayLabel(iso) {
  if (iso === isoDay(0)) return "Today";
  if (iso === isoDay(1)) return "Tomorrow";
  return new Date(`${iso}T12:00`).toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric" });
}
// "today" / "tomorrow" / "on Sat, Oct 31" for sentences
const dayWord = (iso) => iso === isoDay(0) || iso === isoDay(1) ? dayLabel(iso).toLowerCase() : `on ${dayLabel(iso)}`;
// "3–5 PM" for today, "Tomorrow · 3–5 PM" for later days
const whenShort = (x) => isToday(x) ? shortWindow(x) : `${dayLabel(x.pickup_date)} · ${shortWindow(x)}`;

// A little urgency: "Pickup open · 25 min left" or "Opens in 1 hr 10 min"
function countdown(d) {
  const now = new Date(), mins = (hhmm) => { const [h, m] = hhmm.split(":").map(Number); return h * 60 + m; };
  const nowMin = now.getHours() * 60 + now.getMinutes();
  const span = (n) => n >= 60 ? `${Math.floor(n / 60)} hr${n % 60 ? ` ${n % 60} min` : ""}` : `${n} min`;
  if (nowMin < mins(d.pickup_start)) return { text: `Opens in ${span(mins(d.pickup_start) - nowMin)}`, hot: false };
  const left = mins(d.pickup_end) - nowMin;
  return { text: left <= 30 ? `Last call! ${span(left)} left` : `Pickup open · ${span(left)} left`, hot: left <= 30 };
}

function thumb(d, s) {
  return d.image
    ? `<div class="thumb"><img src="${esc(d.image)}" alt="" loading="lazy"></div>`
    : `<div class="thumb emoji" style="--tint:${TYPE_COLORS[s.type]}" aria-hidden="true">${itemEmoji(d, s)}</div>`;
}

function setOptions(select, values, firstLabel) {
  const current = select.value;
  select.innerHTML = (firstLabel ? `<option value="">${esc(firstLabel)}</option>` : "") +
    values.map((v) => `<option value="${esc(v)}">${esc(label(v))}</option>`).join("");
  select.value = current;
}

// ---------- deals list + map ----------

function filtered() {
  const q = $("search").value.trim().toLowerCase();
  const type = activeType, area = $("area").value, sort = $("sort").value;
  const shown = deals.filter((d) => {
    const s = storeById(d.store_id);
    return s && (!type || s.type === type) && (!area || s.area === area) &&
      (!q || [d.name, d.description, s.name, s.area, s.type].join(" ").toLowerCase().includes(q));
  });
  const by = {
    soon: (a, b) => (a.pickup_date + a.pickup_start).localeCompare(b.pickup_date + b.pickup_start),
    price: (a, b) => a.price - b.price,
    off: (a, b) => percentOff(b) - percentOff(a),
  }[sort];
  return shown.sort(by);
}

function reserveButton(d) {
  if (isOwner()) return "";
  return `<button type="button" class="btn btn-primary btn-sm" data-reserve="${esc(d.id)}">Save it</button>`;
}

function dealCard(d) {
  const s = storeById(d.store_id);
  const clockNote = countdown(d);
  // One short line under the name; only flag what's urgent (closing soon, almost gone)
  const pickup = isToday(d) && clockNote.hot ? `<span class="urgent">${esc(clockNote.text)}</span>` : esc(whenShort(d));
  const left = d.quantity <= 2 ? `<span class="urgent">Only ${d.quantity} left</span>` : `${d.quantity} left`;
  return `
    <li class="card deal" tabindex="0" data-store="${esc(s.id)}">
      ${thumb(d, s)}
      <div class="deal-body">
        <h3>${esc(d.name)}</h3>
        <p class="meta">${esc(s.name)} · ${esc(s.area)}</p>
        <p class="pickup-line">${pickup} · ${left}</p>
        ${reserveButton(d)}
      </div>
      <div class="deal-side">
        <div class="price-row"><b>${money(d.price)}</b><s>${shortMoney(d.original_price)}</s></div>
        <span class="off">−${percentOff(d)}%</span>
      </div>
    </li>`;
}

function popupHtml(s) {
  const live = deals.filter((d) => d.store_id === s.id);
  const items = live.length
    ? `<ul class="popup-deals">${live.map((d) => `<li><span>${itemEmoji(d, s)} ${esc(d.name)} · ${d.quantity} left</span>
        <b>${money(d.price)}</b>${reserveButton(d)}</li>`).join("")}</ul>`
    : `<p class="popup-none">Nothing on the shelf yet 💤 Usual pickup ${esc(window_(s))}.</p>`;
  return `<strong>${esc(s.name)}</strong>${esc(label(s.type))} · ${esc(s.address || s.area)}
    ${s.description ? `<p class="popup-desc">${esc(s.description)}</p>` : ""}${items}`;
}

function markerStyle(s, hasDeals) {
  return hasDeals
    ? { radius: 9, color: "#fff", weight: 2, fillColor: TYPE_COLORS[s.type], fillOpacity: 0.95 }
    : { radius: 5, color: "#fff", weight: 1.5, fillColor: "#a39a90", fillOpacity: 0.8 };
}

function render() {
  const shown = filtered();
  $("count").textContent = deals.length
    ? `${shown.length} rescue${shown.length === 1 ? "" : "s"} up for grabs`
    : "Quiet shelves right now";
  // The banner sums up what the filters are showing
  const items = shown.reduce((n, d) => n + d.quantity, 0);
  const saved = shown.reduce((n, d) => n + (d.original_price - d.price) * d.quantity, 0);
  const bestOff = Math.max(0, ...shown.map(percentOff));
  const area = $("area").value;
  $("hero").hidden = !shown.length;
  $("hero-kicker").textContent = `${activeType ? label(activeType) : "Fresh finds"} · last-call prices`;
  $("hero-title").textContent = `${items} item${items === 1 ? "" : "s"} looking for a home${area ? ` in ${area}` : ""}`;
  $("hero-stats").innerHTML = `Up to <b>${bestOff}% off</b> · <b>$${Math.round(saved).toLocaleString("en-US")}</b> in savings on the table`;
  $("list").innerHTML = shown.length ? shown.map(dealCard).join("")
    : `<li class="empty-list">${deals.length ? "🔍 Nothing matches those filters. Try another area, the croissants won't wait forever."
      : "🌙 Stores post their leftovers near closing time. Check back this evening, or sign up as a store owner and post the first deal."}</li>`;

  const shownStores = new Set(shown.map((d) => d.store_id));
  const filtering = $("search").value || activeType || $("area").value;
  for (const s of stores) {
    const marker = markers[s.id];
    marker.setStyle(markerStyle(s, shownStores.has(s.id)));
    marker.setPopupContent(popupHtml(s));
    // While filtering, hide stores that don't match; otherwise show every store (grey = nothing listed)
    if (!filtering || shownStores.has(s.id)) marker.addTo(map);
    else marker.remove();
    if (shownStores.has(s.id)) marker.bringToFront();
  }
}

function focusStore(id) {
  const marker = markers[id];
  if (!marker) return;
  if (!map.hasLayer(marker)) marker.addTo(map);
  // Jump (no slide) so the map is already in place when the popup opens; Leaflet then
  // pans just enough to fit the whole popup. Opening it mid-slide left the top cut off.
  map.setView(marker.getLatLng(), 16, { animate: false });
  marker.openPopup();
}

async function loadMarket() {
  const { data } = await api("GET", "/api/market");
  stores = data.stores;
  deals = data.deals;
  for (const s of stores) {
    if (!markers[s.id]) markers[s.id] = L.circleMarker([s.lat, s.lng]).bindPopup("", { maxHeight: 340, autoPanPadding: [24, 24] });
    markers[s.id].setLatLng([s.lat, s.lng]);
  }
  const areaSelect = $("area"), currentArea = areaSelect.value;
  areaSelect.innerHTML = `<option value="">All areas</option>` +
    [...new Set(stores.map((s) => s.area))].sort().map((a) => `<option>${esc(a)}</option>`).join("");
  areaSelect.value = currentArea;
  render();
}

async function loadMe() {
  const { ok, data } = await api("GET", "/api/me");
  me = ok ? data : null;
  renderHeader();
  render();
}

function renderHeader() {
  $("logged-out").hidden = !!me;
  $("logged-in").hidden = !me;
  if (!me) return;
  $("who").textContent = `@${me.username}`;
  $("orders-btn").hidden = isOwner();
  $("store-btn").hidden = !isOwner();
  const waiting = (me.orders || []).filter((o) => o.status === "reserved").length;
  $(isOwner() ? "store-btn" : "orders-btn").textContent =
    (isOwner() ? "My store" : "My pickups") + (waiting ? ` (${waiting})` : "");
}

for (const id of ["search", "area", "sort"]) $(id).addEventListener("input", render);

// Store-type chips (replace the old type dropdown)
let activeType = "";
function renderChips() {
  const chip = (value, text) =>
    `<button type="button" class="chip${activeType === value ? " active" : ""}" data-type="${esc(value)}">${text}</button>`;
  $("chips").innerHTML = chip("", "All") +
    STORE_TYPES.map((t) => chip(t, `<span class="chip-icon" aria-hidden="true">${TYPE_EMOJI[t]}</span>${esc(label(t))}`)).join("");
}
$("chips").addEventListener("click", (e) => {
  const btn = e.target.closest("[data-type]");
  if (!btn) return;
  activeType = btn.dataset.type;
  renderChips();
  render();
});
renderChips();

$("list").addEventListener("click", (e) => {
  const card = e.target.closest(".card");
  if (card && !e.target.closest("[data-reserve]")) focusStore(card.dataset.store);
});
$("list").addEventListener("keydown", (e) => {
  const card = e.target.closest(".card");
  if (card && e.key === "Enter" && e.target === card) focusStore(card.dataset.store);
});

// ---------- accounts ----------

const authDialog = $("auth-dialog"), authForm = $("auth-form");
let authMode = "login";
let afterLogin = null; // action to retry once the user logs in

function setAuthMode(mode) {
  authMode = mode;
  for (const tab of authDialog.querySelectorAll(".tab")) tab.classList.toggle("active", tab.dataset.mode === mode);
  $("auth-submit").textContent = mode === "login" ? "Sign in" : "Create account";
  $("auth-hint").hidden = mode === "login";
  $("role-pick").hidden = mode === "login";
  $("auth-title").textContent = mode === "login" ? "Welcome back" : "Join Last Call";
  $("auth-sub").textContent = mode === "login" ? "Sign in to save tonight's deals."
    : "Good food shouldn't end up in the bin. Pick how you'll join:";
  authForm.password.autocomplete = mode === "login" ? "current-password" : "new-password";
  $("auth-errors").textContent = "";
}

function openLogin(then = null, mode = "login") {
  afterLogin = then;
  authForm.reset();
  setAuthMode(mode);
  authDialog.showModal();
}

authDialog.querySelector(".tabs").addEventListener("click", (e) => {
  if (e.target.dataset.mode) setAuthMode(e.target.dataset.mode);
});

authForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const body = { username: authForm.username.value, password: authForm.password.value };
  if (authMode === "signup") body.role = authForm.role.value;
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
  else if (isOwner() && !me.store) openStore();  // new owners go straight to store setup
});

$("login-btn").addEventListener("click", () => openLogin());
$("logout-btn").addEventListener("click", async () => {
  await api("POST", "/api/logout");
  me = null;
  closeStore();
  renderHeader();
  render();
});

// A 401 means the session is gone (e.g. server restarted): show the login dialog again
function handleAuthError(status, retry) {
  if (status !== 401) return false;
  me = null;
  renderHeader();
  for (const d of document.querySelectorAll("dialog[open]")) d.close();
  closeStore();
  openLogin(retry);
  return true;
}

// ---------- reserving (customers) ----------

const reserveDialog = $("reserve-dialog"), reserveForm = $("reserve-form");
let reserving = null; // deal being reserved

function openReserve(dealId) {
  if (!me) { openLogin(() => openReserve(dealId)); return; }
  if (isOwner()) return;
  reserving = deals.find((d) => d.id === dealId);
  if (!reserving) return;
  const s = storeById(reserving.store_id);
  $("reserve-title").textContent = reserving.name;
  // Same picture as the card: the photo, or the emoji tile when there isn't one
  $("reserve-photo").innerHTML = thumb(reserving, s);
  // Description under the title, then one labelled row each for store, pickup and price
  $("reserve-info").innerHTML = `
    ${reserving.description ? `<p class="reserve-desc">${esc(reserving.description)}</p>` : ""}
    <dl class="reserve-rows">
      <dt>Store</dt><dd><b>${esc(s.name)}</b><span>${esc(s.address || s.area)}</span></dd>
      <dt>Pickup</dt><dd><b>${esc(dayLabel(reserving.pickup_date))}</b><span>${esc(window_(reserving))}</span></dd>
      <dt>Price</dt><dd><b>${money(reserving.price)} ${/\bpack of\b/i.test(reserving.name) ? "per pack" : "each"}</b><span><s>${money(reserving.original_price)}</s> · ${percentOff(reserving)}% off</span></dd>
      <dt>Left</dt><dd><b>${reserving.quantity} in stock</b><span>${reserving.quantity > MAX_PER_ORDER
        ? `You can save up to ${MAX_PER_ORDER} per order` : reserving.quantity === 1 ? "Last one!" : "First come, first served"}</span></dd>
    </dl>`;
  const most = Math.min(reserving.quantity, MAX_PER_ORDER);
  reserveForm.qty.innerHTML = Array.from({ length: most }, (_, i) => `<option>${i + 1}</option>`).join("");
  $("reserve-errors").textContent = "";
  reserveDialog.showModal();
}

reserveForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const { ok, status, data } = await api("POST", "/api/orders", { deal_id: reserving.id, qty: Number(reserveForm.qty.value) });
  if (!ok) {
    if (handleAuthError(status, () => openReserve(reserving.id))) return;
    $("reserve-errors").textContent = (data.errors || ["Something went wrong"]).join(". ");
    return;
  }
  me = data.me;
  reserveDialog.close();
  renderHeader();
  await loadMarket();
  openOrders(data.order.id);
});

document.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-reserve]");
  if (btn) { e.stopPropagation(); openReserve(btn.dataset.reserve); return; }
  if (e.target.closest("[data-close]")) e.target.closest("dialog").close();
}, true);

function orderRow(o, forStore) {
  const s = storeById(o.store_id);
  const when = whenShort(o);
  // Only finished reservations get a status label; open ones just show their buttons
  const status = { picked_up: "Picked up", cancelled: "Cancelled" }[o.status];
  const side = o.status !== "reserved" ? `<span class="badge">${status}</span>` : forStore
    ? `<button type="button" class="btn btn-primary btn-sm" data-order="${esc(o.id)}" data-act="pickup">Picked up</button>
       <button type="button" class="btn btn-ghost btn-sm" data-order="${esc(o.id)}" data-act="cancel">No-show</button>`
    : `<button type="button" class="btn btn-ghost btn-sm" data-order="${esc(o.id)}" data-act="cancel">Cancel</button>`;
  const who = forStore ? `@${esc(o.customer)}` : esc(s ? s.name : "Store");
  return `<li class="order booking ${esc(o.status)}" data-id="${esc(o.id)}">
    <div class="code">${esc(o.code)}</div>
    <div class="order-main"><b>${o.qty} × ${esc(o.item)}</b>
      <span>${who} · ${esc(when)} · ${money(o.price * o.qty)}</span></div>
    <div class="order-side">${side}</div>
  </li>`;
}

function openOrders(highlightId = null) {
  const orders = me.orders || [];
  $("orders-list").innerHTML = orders.length ? orders.map((o) => orderRow(o, false)).join("")
    : `<li class="empty">No pickups yet. Save a deal and your pickup code shows up here. 🥡</li>`;
  const done = orders.filter((o) => o.status === "picked_up").reduce((n, o) => n + o.qty, 0);
  $("orders-cheer").textContent = highlightId
    ? "Nice! It's yours. Show this code at the counter and pay there. 🎉"
    : done ? `You've rescued ${done} item${done === 1 ? "" : "s"} from the bin so far. 🌱` : "";
  if (highlightId) $("orders-list").querySelector(`[data-id="${CSS.escape(highlightId)}"]`)?.classList.add("new");
  if (!$("orders-dialog").open) $("orders-dialog").showModal();
}
$("orders-btn").addEventListener("click", () => openOrders());

// Cancel / picked-up buttons, in either dialog
async function orderAction(id, act) {
  if (act === "cancel" && !confirm(isOwner() ? "Mark as a no-show and put the items back on sale?" : "Cancel this reservation?")) return;
  const { ok, status, data } = await api("POST", `/api/orders/${encodeURIComponent(id)}/${act}`);
  if (!ok) {
    if (!handleAuthError(status)) alert((data.errors || ["Something went wrong"]).join(". "));
    return;
  }
  me = data;
  renderHeader();
  await loadMarket();
  if (isOwner()) renderDash(); else openOrders();
}
for (const id of ["orders-list", "dash-orders"]) {
  $(id).addEventListener("click", (e) => {
    const btn = e.target.closest("[data-order]");
    if (btn) orderAction(btn.dataset.order, btn.dataset.act);
  });
}

// ---------- store dashboard (owners) ----------

const storePage = $("store-page"), storeForm = $("store-form"), dealForm = $("deal-form");
setOptions(storeForm.type, STORE_TYPES);

function showStoreForm(show) {
  $("dash").hidden = show;
  storeForm.hidden = !show;
  $("store-errors").textContent = "";
}

function fillStoreForm() {
  const s = me.store;
  $("store-form-title").textContent = s ? "Edit your store" : "Set up your store";
  $("store-cancel").textContent = s ? "Back" : "Cancel";
  if (s) for (const key of ["name", "type", "area", "address", "description", "pickup_start", "pickup_end", "lat", "lng"]) {
    storeForm[key].value = s[key] ?? "";
  }
  updatePickStatus();
}

function updatePickStatus() {
  const lat = storeForm.lat.value, lng = storeForm.lng.value;
  $("pick-status").textContent = lat ? `Location set (${Number(lat).toFixed(4)}, ${Number(lng).toFixed(4)})` : "No location yet";
}

let newOrderIds = new Set(); // reservations that arrived while the dashboard was open

// The dashboard takes over the page (filters, list and map are hidden while it's open)
const storeOpen = () => !storePage.hidden;
const dashShowing = () => storeOpen() && !$("dash").hidden;
function showStorePage(show) {
  storePage.hidden = !show;
  document.body.classList.toggle("store-mode", show);
  $("store-btn").classList.toggle("active", show);
  if (show) storePage.scrollTop = 0;
  else map.invalidateSize(); // the map was hidden, so Leaflet needs to re-measure it
}
function closeStore() {
  showStorePage(false);
  if (!picking) newOrderIds.clear();
}

function renderDash(keepErrors = false) {
  const s = me.store;
  $("dash-name").textContent = s.name;
  $("dash-meta").textContent = `${label(s.type)} · ${s.address || s.area} · usual pickup ${window_(s)}`;
  const orders = [...me.orders].sort((a, b) => (a.status === "reserved" ? 0 : 1) - (b.status === "reserved" ? 0 : 1));
  $("dash-orders").innerHTML = orders.length ? orders.map((o) => orderRow(o, true)).join("")
    : `<li class="empty">No reservations yet.</li>`;
  for (const id of newOrderIds) $("dash-orders").querySelector(`[data-id="${CSS.escape(id)}"]`)?.classList.add("new", "live");
  $("dash-deals").innerHTML = me.deals.length ? me.deals.map((d) => {
    const sold = me.orders.filter((o) => o.deal_id === d.id && o.status !== "cancelled").reduce((n, o) => n + o.qty, 0);
    return `<li class="order${d.quantity > 0 ? "" : " ended"}">
      ${d.image ? `<img class="order-thumb" src="${esc(d.image)}" alt="">` : ""}
      <div class="order-main"><b>${esc(d.name)}</b> · ${money(d.price)} <s>${money(d.original_price)}</s><br>
        <span>${esc(whenShort(d))} · ${sold} reserved · ${d.quantity} left</span></div>
      <div class="order-side">${d.quantity > 0
        ? `<button type="button" class="btn btn-ghost btn-sm" data-end="${esc(d.id)}">Stop selling</button>`
        : `<span class="badge">Closed</span>`}</div>
    </li>`;
  }).join("") : `<li class="empty">Nothing listed yet. What's left on the shelf? Post it below. 📦</li>`;
  const waiting = me.orders.filter((o) => o.status === "reserved");
  const live = me.deals.filter((d) => d.quantity > 0);
  const stats = [
    ["Waiting for pickup", waiting.reduce((n, o) => n + o.qty, 0), `${waiting.length} reservation${waiting.length === 1 ? "" : "s"}`],
    ["Items on sale", live.length, `${live.reduce((n, d) => n + d.quantity, 0)} left in stock`],
    ["Picked up", me.orders.filter((o) => o.status === "picked_up").reduce((n, o) => n + o.qty, 0), "items rescued"],
  ];
  $("dash-stats").innerHTML = stats.map(([name, value, sub]) =>
    `<div class="stat"><span>${esc(name)}</span><b>${esc(value)}</b><small>${esc(sub)}</small></div>`).join("");
  if (!keepErrors) $("deal-errors").textContent = "";
}

// Live updates for owners: check for new reservations every 15 seconds
let toastTimer = null;
function toast(text) {
  // A popover sits in the top layer, so it shows above an open dialog (re-show to stay on top)
  const el = $("toast");
  el.textContent = text;
  if (el.matches(":popover-open")) el.hidePopover();
  el.showPopover();
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.hidePopover(), 6000);
}

async function refreshOwner() {
  if (!isOwner() || !me.store || document.hidden || picking) return;
  const { ok, data } = await api("GET", "/api/me");
  if (!ok || !isOwner()) return; // logged out meanwhile: the next action will show the login dialog
  const known = new Set(me.orders.map((o) => o.id));
  const fresh = data.orders.filter((o) => !known.has(o.id) && o.status === "reserved");
  me = data;
  renderHeader();
  if (!fresh.length) {
    if (dashShowing()) renderDash(true); // cancellations, counts
    return;
  }
  for (const o of fresh) newOrderIds.add(o.id);
  if (dashShowing()) renderDash(true);
  const first = fresh[0];
  toast(fresh.length === 1
    ? `🔔 New pickup: ${first.qty} × ${first.item} (code ${first.code})`
    : `🔔 ${fresh.length} new pickups just came in`);
}
setInterval(refreshOwner, 15_000);

function openStore() {
  if (!me?.store) { storeForm.reset(); storeForm.lat.value = storeForm.lng.value = ""; }
  fillStoreForm();
  showStoreForm(!me.store);
  if (me.store) {
    renderDash();
    // Pickup day choices: today and the next 6 days
    const day = dealForm.pickup_date.value;
    dealForm.pickup_date.innerHTML = Array.from({ length: 7 }, (_, i) =>
      `<option value="${isoDay(i)}">${esc(dayLabel(isoDay(i)))}</option>`).join("");
    dealForm.pickup_date.value = day || isoDay(0);
    dealForm.pickup_start.value ||= me.store.pickup_start;
    dealForm.pickup_end.value ||= me.store.pickup_end;
  }
  showStorePage(true);
}
$("store-btn").addEventListener("click", () => { if (storeOpen()) closeStore(); else openStore(); });
$("store-back").addEventListener("click", closeStore);
$("edit-store-btn").addEventListener("click", () => { fillStoreForm(); showStoreForm(true); });
$("store-cancel").addEventListener("click", () => { if (me.store) showStoreForm(false); else closeStore(); });

// Picking the store location: hide the dashboard, wait for one map click, then bring it back
let picking = false;
function stopPicking() {
  picking = false;
  $("pick-banner").hidden = true;
  document.body.classList.remove("picking");
  showStorePage(true);
}
$("pick-btn").addEventListener("click", () => {
  picking = true;
  showStorePage(false);
  $("pick-banner").hidden = false;
  document.body.classList.add("picking");
});
$("pick-cancel").addEventListener("click", stopPicking);
map.on("click", (e) => {
  if (!picking) return;
  storeForm.lat.value = e.latlng.lat.toFixed(6);
  storeForm.lng.value = e.latlng.lng.toFixed(6);
  updatePickStatus();
  stopPicking();
});

storeForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const body = Object.fromEntries(new FormData(storeForm));
  const { ok, status, data } = await api("POST", "/api/store", body);
  if (!ok) {
    if (handleAuthError(status, openStore)) return;
    $("store-errors").textContent = (data.errors || ["Something went wrong"]).join(". ");
    return;
  }
  me = data;
  await loadMarket();
  openStore();
});

// Optional photo: shrink it in the browser (max 800px, JPEG) so uploads stay small
let dealPhoto = null; // data URL or null
function shrinkPhoto(file) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => {
      const scale = Math.min(1, 800 / Math.max(img.width, img.height));
      const canvas = document.createElement("canvas");
      canvas.width = Math.round(img.width * scale);
      canvas.height = Math.round(img.height * scale);
      canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
      URL.revokeObjectURL(img.src);
      resolve(canvas.toDataURL("image/jpeg", 0.82));
    };
    img.onerror = () => reject(new Error("Couldn't read that photo"));
    img.src = URL.createObjectURL(file);
  });
}
function clearPhoto() {
  dealPhoto = null;
  dealForm.photo.value = "";
  $("photo-preview").hidden = true;
}
dealForm.photo.addEventListener("change", async () => {
  const file = dealForm.photo.files[0];
  if (!file) { clearPhoto(); return; }
  try {
    dealPhoto = await shrinkPhoto(file);
    $("photo-preview").querySelector("img").src = dealPhoto;
    $("photo-preview").hidden = false;
    $("deal-errors").textContent = "";
  } catch (err) {
    clearPhoto();
    $("deal-errors").textContent = err.message;
  }
});
$("photo-clear").addEventListener("click", clearPhoto);

dealForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const body = Object.fromEntries(new FormData(dealForm));
  delete body.photo;
  if (dealPhoto) body.image = dealPhoto;
  const { ok, status, data } = await api("POST", "/api/deals", body);
  if (!ok) {
    if (handleAuthError(status, openStore)) return;
    $("deal-errors").textContent = (data.errors || ["Something went wrong"]).join(". ");
    return;
  }
  me = data;
  for (const key of ["name", "description", "original_price", "price"]) dealForm[key].value = "";
  clearPhoto();
  await loadMarket();
  renderDash();
});

$("dash-deals").addEventListener("click", async (e) => {
  const id = e.target.closest("[data-end]")?.dataset.end;
  if (!id || !confirm("Stop selling this item? Existing reservations stay valid.")) return;
  const { ok, status, data } = await api("POST", `/api/deals/${encodeURIComponent(id)}/end`);
  if (!ok) { if (!handleAuthError(status, openStore)) alert((data.errors || ["Something went wrong"]).join(". ")); return; }
  me = data;
  await loadMarket();
  renderDash();
});

// Keep the deals fresh: quantities change as other people reserve
setInterval(() => { if (!document.hidden && !document.querySelector("dialog[open]") && !storeOpen()) loadMarket(); }, 60_000);

loadMarket().then(loadMe);
