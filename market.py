"""End-of-day deals: stores, deals and pickup reservations (Python standard library only).

  data/stores.json   one store per owner account
  data/deals.json    items an owner listed for pickup today or a later day (quantity counts down as
                     people reserve)
  data/orders.json   reservations: a customer, a deal, how many, and a pickup code

Customers pay at the store when they pick up, so there is no payment code here.
"""
import base64
import json
import re
import secrets
from datetime import date, datetime, timedelta
from pathlib import Path

from validate import LAT_RANGE, LNG_RANGE, slugify

DATA_DIR = Path(__file__).parent / "data"
STORES_FILE = DATA_DIR / "stores.json"
DEALS_FILE = DATA_DIR / "deals.json"
ORDERS_FILE = DATA_DIR / "orders.json"
UPLOADS_DIR = DATA_DIR / "uploads"  # deal photos, served at /uploads/<deal id>.jpg

STORE_TYPES = ["grocery", "cafe-bakery", "restaurant"]
OLD_TYPES = {"cafe": "cafe-bakery", "bakery": "cafe-bakery"}  # merged on 2026-10-29
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")  # 24-hour "HH:MM"
MAX_QUANTITY = 99
MAX_PER_ORDER = 5
MAX_DAYS_AHEAD = 6  # owners can list deals for today and up to a week out
MAX_IMAGE_BYTES = 1_500_000  # the browser shrinks photos to ~800px JPEGs, well under this
CODE_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O or 1/I mix-ups at the counter


# ---------- files ----------

def _load(path: Path) -> list:
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _save(path: Path, items: list) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(items, f, indent=2, ensure_ascii=False)
        f.write("\n")


def load_stores() -> list:
    stores = _load(STORES_FILE)
    for s in stores:  # stores saved before cafe and bakery were merged
        s["type"] = OLD_TYPES.get(s["type"], s["type"])
    return stores
def save_stores(stores: list) -> None: _save(STORES_FILE, stores)
def load_deals() -> list: return _load(DEALS_FILE)
def save_deals(deals: list) -> None: _save(DEALS_FILE, deals)
def load_orders() -> list: return _load(ORDERS_FILE)
def save_orders(orders: list) -> None: _save(ORDERS_FILE, orders)


def find(items: list, item_id: str) -> dict | None:
    return next((i for i in items if i["id"] == item_id), None)


def store_of(stores: list, username: str) -> dict | None:
    return next((s for s in stores if s["owner"] == username), None)


# ---------- time ----------

def now_hhmm() -> str:
    return datetime.now().strftime("%H:%M")


def is_live(deal: dict) -> bool:
    """The pickup window hasn't ended yet (later today, or on a future day)."""
    today = date.today().isoformat()
    return deal["pickup_date"] > today or (deal["pickup_date"] == today and now_hhmm() < deal["pickup_end"])


def _check_date(value, errors: list) -> str | None:
    """Pickup day as "YYYY-MM-DD": today up to MAX_DAYS_AHEAD days out. Missing means today."""
    today = date.today()
    if not value:
        return today.isoformat()
    try:
        day = date.fromisoformat(str(value))
    except ValueError:
        errors.append("Pick a pickup day")
        return None
    if not today <= day <= today + timedelta(days=MAX_DAYS_AHEAD):
        errors.append(f"Pickup day must be today or within the next {MAX_DAYS_AHEAD} days")
        return None
    return day.isoformat()


def _check_window(start, end, errors: list) -> None:
    if not (isinstance(start, str) and TIME_RE.match(start) and isinstance(end, str) and TIME_RE.match(end)):
        errors.append("Pickup times must look like 19:30")
    elif start >= end:
        errors.append("Pickup must end after it starts")


def _money(value) -> float | None:
    try:
        amount = round(float(value), 2)
    except (TypeError, ValueError):
        return None
    return amount if 0 < amount <= 500 else None


# ---------- stores ----------

def save_store(stores: list, owner: str, body: dict) -> tuple[dict | None, list]:
    """Create or update the owner's store (changes stores in place; caller saves)."""
    store = store_of(stores, owner)
    new = {
        "name": str(body.get("name") or "").strip()[:80],
        "type": OLD_TYPES.get(body.get("type"), body.get("type")),
        "area": str(body.get("area") or "").strip()[:40],
        "address": str(body.get("address") or "").strip()[:120] or None,
        "description": str(body.get("description") or "").strip()[:300],
        "pickup_start": body.get("pickup_start"),
        "pickup_end": body.get("pickup_end"),
    }
    errors = []
    if not new["name"]:
        errors.append("Store name is required")
    if new["type"] not in STORE_TYPES:
        errors.append(f"Type must be one of: {', '.join(STORE_TYPES)}")
    if not new["area"]:
        errors.append("Neighborhood is required")
    try:
        new["lat"], new["lng"] = round(float(body["lat"]), 6), round(float(body["lng"]), 6)
        if not (LAT_RANGE[0] <= new["lat"] <= LAT_RANGE[1] and LNG_RANGE[0] <= new["lng"] <= LNG_RANGE[1]):
            errors.append("Location must be in the Boston area")
    except (KeyError, TypeError, ValueError):
        errors.append("Pick the store's location on the map")
    _check_window(new["pickup_start"], new["pickup_end"], errors)

    new_id = slugify(new["name"]) or "store"
    if any(s["id"] == new_id and s is not store for s in stores):
        errors.append("Another store already uses this name")
    if errors:
        return None, errors

    if store:
        store.update(new)  # id stays the same so existing deals keep pointing at it
    else:
        store = {"id": new_id, "owner": owner, **new}
        stores.append(store)
    return store, []


# ---------- deals ----------

def _decode_image(value) -> tuple[bytes | None, str | None]:
    """Optional photo sent as a JPEG/PNG data URL. Returns (bytes, None), (None, None) or (None, error)."""
    if not value:
        return None, None
    match = re.match(r"^data:image/(jpeg|png);base64,", str(value))
    if not match:
        return None, "Photo must be a JPEG or PNG"
    try:
        raw = base64.b64decode(value[match.end():], validate=True)
    except ValueError:
        return None, "Couldn't read that photo"
    if len(raw) > MAX_IMAGE_BYTES:
        return None, "Photo is too large"
    # Check the file really starts like a JPEG or PNG, not just that it says so
    if not raw.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")):
        return None, "Photo must be a JPEG or PNG"
    return raw, None


def add_deal(deals: list, store: dict, body: dict) -> tuple[dict | None, list]:
    errors = []
    name = str(body.get("name") or "").strip()[:80]
    if not name:
        errors.append("Item name is required")
    try:
        quantity = int(body.get("quantity"))
    except (TypeError, ValueError):
        quantity = 0
    if not 1 <= quantity <= MAX_QUANTITY:
        errors.append(f"Quantity must be between 1 and {MAX_QUANTITY}")
    original, price = _money(body.get("original_price")), _money(body.get("price"))
    if original is None or price is None:
        errors.append("Prices must be between $0.01 and $500")
    elif price >= original:
        errors.append("The deal price must be lower than the regular price")
    start = body.get("pickup_start") or store["pickup_start"]
    end = body.get("pickup_end") or store["pickup_end"]
    _check_window(start, end, errors)
    pickup_date = _check_date(body.get("pickup_date"), errors)
    if not errors and pickup_date == date.today().isoformat() and end <= now_hhmm():
        errors.append("That pickup window has already ended today")
    image, image_error = _decode_image(body.get("image"))
    if image_error:
        errors.append(image_error)
    if errors:
        return None, errors

    deal_id = secrets.token_hex(5)
    image_url = None
    if image:
        ext = "png" if image.startswith(b"\x89PNG") else "jpg"
        UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
        (UPLOADS_DIR / f"{deal_id}.{ext}").write_bytes(image)
        image_url = f"/uploads/{deal_id}.{ext}"
    deal = {
        "id": deal_id,
        "store_id": store["id"],
        "name": name,
        "description": str(body.get("description") or "").strip()[:200],
        "quantity": quantity,  # how many are still available
        "original_price": original,
        "price": price,
        "pickup_date": pickup_date,
        "pickup_start": start,
        "pickup_end": end,
        "image": image_url,  # or None
        "created": datetime.now().isoformat(timespec="seconds"),
    }
    deals.append(deal)
    return deal, []


# ---------- orders ----------

def reserve(deals: list, orders: list, customer: str, body: dict) -> tuple[dict | None, list]:
    deal = find(deals, str(body.get("deal_id") or ""))
    if not deal or not is_live(deal):
        return None, ["This deal isn't available anymore"]
    try:
        qty = int(body.get("qty", 1))
    except (TypeError, ValueError):
        qty = 0
    if not 1 <= qty <= MAX_PER_ORDER:
        return None, [f"You can reserve 1 to {MAX_PER_ORDER} at a time"]
    if qty > deal["quantity"]:
        left = deal["quantity"]
        return None, [f"Only {left} left" if left else "Sold out"]

    deal["quantity"] -= qty
    order = {
        "id": secrets.token_hex(5),
        "deal_id": deal["id"],
        "store_id": deal["store_id"],
        "customer": customer,
        "qty": qty,
        "item": deal["name"],  # copied so the order still reads right if the deal is removed
        "price": deal["price"],
        "pickup_date": deal["pickup_date"],
        "pickup_start": deal["pickup_start"],
        "pickup_end": deal["pickup_end"],
        "code": "".join(secrets.choice(CODE_LETTERS) for _ in range(5)),
        "status": "reserved",  # reserved -> picked_up | cancelled
        "created": datetime.now().isoformat(timespec="seconds"),
    }
    orders.append(order)
    return order, []


def cancel(deals: list, order: dict) -> None:
    """Cancel a reservation and put its items back on sale."""
    order["status"] = "cancelled"
    deal = find(deals, order["deal_id"])
    if deal and is_live(deal):
        deal["quantity"] += order["qty"]


# ---------- what the browser sees ----------

def public_market(stores: list, deals: list) -> dict:
    """All stores plus upcoming deals that still have items left."""
    return {"stores": stores, "deals": [d for d in deals if is_live(d) and d["quantity"] > 0]}


def owner_view(store: dict | None, deals: list, orders: list) -> dict:
    if not store:
        return {"store": None, "deals": [], "orders": []}
    today = date.today().isoformat()
    return {
        "store": store,
        "deals": [d for d in deals if d["store_id"] == store["id"] and d["pickup_date"] >= today],
        "orders": [o for o in orders if o["store_id"] == store["id"] and o["pickup_date"] >= today],
    }


def customer_orders(orders: list, username: str) -> list:
    mine = [o for o in orders if o["customer"] == username]
    return sorted(mine, key=lambda o: o["created"], reverse=True)[:30]
