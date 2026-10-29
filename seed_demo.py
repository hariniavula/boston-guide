#!/usr/bin/env python3
"""Fill the app with demo stores and today's deals so the map isn't empty.

  python3 seed_demo.py

Every store here is a real business added as a demo listing (owner logins demo_1 ... demo_4).
None of them has joined the app, and each store's description says so. Each gets an owner account
demo_<n> with DEMO_PASSWORD below (test-only). Running it again rebuilds the demo
stores and today's deals, and leaves stores, deals and accounts made in the app alone.
"""
import secrets
from datetime import date, datetime

import auth
import market

DEMO_PASSWORD = "demo-pass-2026"  # test accounts only, never a real password

# name, type, area, address, lat, lng, pickup window,
# deals: (item, details, qty, regular, deal price, image or None)
# These are real stores listed as demo data at the user's request. None of them has joined the
# app; each store's description says so. Addresses checked 2026-10-29. Item photos from the user.
STORES = [
    ("Farmer Horse Coffee", "cafe-bakery", "Back Bay", "374 Massachusetts Ave, Boston, MA 02115",
     42.3436, -71.0851, "17:30", "19:30", [
        ("Walnut muffin", "Baked this morning, still soft. Good with a cortado.", 6, 4.50, 2.00,
         "img/walnut-muffin.jpg"),
        ("Blueberry muffin", "Sugar-topped and packed with blueberries.", 5, 4.50, 2.00,
         "img/blueberry-muffin.jpg"),
        ("Lemon poppyseed scone", "Lemon glaze on top. Warm it for a minute.", 4, 4.75, 2.00,
         "img/lemon-poppyseed.jpg"),
    ]),
    ("Stop & Shop Mission Hill", "grocery", "Mission Hill", "1620 Tremont St, Boston, MA 02120",
     42.3334, -71.1048, "19:00", "21:00", [
        ("Apples, pack of 4", "Crisp and fine for snacking or baking. A few small bruises.", 3, 5.99, 2.50, None),
        ("Ripe bananas", "Spotty and sweet. Perfect for banana bread or smoothies.", 2, 2.50, 0.99,
         "img/bananas.svg"),
    ]),
    ("Vester", "cafe-bakery", "Cambridge", "73 Ames St, Cambridge, MA 02142",
     42.3636, -71.0886, "16:30", "18:00", [  # closes 6 PM weekdays (spinach.guide)
        ("Apple cider donuts (2)", "Cake donuts rolled in cinnamon sugar. Made this morning.", 4, 7.00, 3.00,
         "img/apple-cider-donuts.webp"),
        ("Smoked salmon croissant", "Buttery croissant with smoked salmon and cream cheese.", 3, 14.00, 6.00,
         "img/smoked-salmon-croissant.jpg"),
        ("Blueberry muffins (2)", "Crumb-topped, studded with blueberries.", 5, 9.00, 4.00,
         "img/blueberry-muffins.jpg"),
    ]),
    ("Crispy Dough Pizzeria", "restaurant", "Mission Hill", "1514 Tremont St, Boston, MA 02120",
     42.3322, -71.0996, "21:30", "23:00", [  # open until 11 PM (zabihah.com)
        ("Buffalo chicken slice", "Breaded chicken, buffalo sauce, mozzarella and parsley. Big NY-style slice.",
         6, 5.50, 2.50, "img/buffalo-chicken-slice.webp"),
    ]),
]


def main() -> None:
    users, stores, deals = auth.load_users(), market.load_stores(), market.load_deals()
    today = date.today().isoformat()
    # Start the demo stores fresh each run (ids come from names, so renamed stores get clean ids).
    # Real stores and their deals are left alone; old reservations keep working without a store.
    old_ids = {s["id"] for s in stores if s["owner"].startswith("demo_")}
    stores = [s for s in stores if s["id"] not in old_ids]
    deals = [d for d in deals if d["store_id"] not in old_ids]
    for n, (name, kind, area, address, lat, lng, start, end, items) in enumerate(STORES, 1):
        username = f"demo_{n}"
        if not auth.find_user(users, username):
            auth.signup(users, username, DEMO_PASSWORD, "owner")
        store, errors = market.save_store(stores, username, {
            "name": name, "type": kind, "area": area, "address": address, "lat": lat, "lng": lng,
            "pickup_start": start, "pickup_end": end,
            "description": "Demo listing for testing. This store hasn't joined the app.",
        })
        if errors:
            raise SystemExit(f"{name}: {errors}")
        for item, details, qty, regular, price, image in items:
            deals.append({
                "id": secrets.token_hex(5), "store_id": store["id"], "name": item, "description": details or "",
                "quantity": qty, "original_price": regular, "price": price, "pickup_date": today,
                "pickup_start": start, "pickup_end": end, "image": image,
                "created": datetime.now().isoformat(timespec="seconds"),
            })
    # Drop owner accounts left over from older, longer demo lists
    users = [u for u in users if not (u["username"].startswith("demo_")
             and u["username"][5:].isdigit() and int(u["username"][5:]) > len(STORES))]
    auth.save_users(users)
    market.save_stores(stores)
    market.save_deals(deals)
    print(f"{len(STORES)} demo stores, {sum(len(s[-1]) for s in STORES)} deals for {today}. "
          f"Owner logins: demo_1 … demo_{len(STORES)} (password in seed_demo.py)")


if __name__ == "__main__":
    main()
